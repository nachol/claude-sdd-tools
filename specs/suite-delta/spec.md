# Spec — Re-gate runs only what changed since the last passing run

## 1. Problem Statement
With `commands.affected_cases` set, every gate run selects cases from the unit's whole diff against the default branch, even when the unit's test command already passed at `suite_head`. A fix pass that changes a docstring runs the same cases again. A passing subset does not record `suite_head`, so a unit whose first run was a subset has nothing to start from.

### 1.1 Constraints
- **Hard:** with the new key off, the helper arguments, helper output, report lines and the `suite_head` value MUST be as before.
- **Hard:** a unit MUST NOT narrow its own gate through a `covers.txt` it wrote.
- **Hard:** `references/backlog-quality-gate.md` stays at or below 14497 bytes; `SKILL.md` stays at or below `CORE_CEILING_BYTES`.

### 1.2 Success Criteria
| # | Criterion | Verification |
|---|-----------|--------------|
| SC-1 | After `since`, a fix that touches only files of one case selects that case | helper self-test on a temporary repository |
| SC-2 | A merge of the default branch after `since` selects the cases that the merged files affect | helper self-test |
| SC-3 | After `since`, a changed `agentic-backlog.yaml`, a `since` that is not an ancestor and an undeclared path each give a full run | helper self-tests |
| SC-4 | With the key off and `--suite-head` given, the helper arguments are those of today | gate self-test |
| SC-5 | A passing subset records `suite_head`; the next run passes `--since`; a failed subset records nothing (`specs/suite-delta-retry/spec.md`) | gate self-test with the real helper |

### 1.3 Glossary
| Term | Definition |
|------|-----------|
| merge base | the merge base of HEAD and `origin/<default>` |
| since | the commit given to the helper with `--since`: the item's `suite_head` |
| delta | the paths of `git diff since HEAD` (renames not followed) |

## 2. Chosen Solution
The key `commands.affected_cases.since_last_pass` (only the literal `true` turns it on) makes the gate pass `--since <suite_head>` to the selection helper, and makes a passing subset record `suite_head`.

### 2.1 Why This Solution
`select --base <suite_head>` would read the declarations at `suite_head`, which the unit wrote. A separate `--since` keeps the declarations of the merge base in charge.

### 2.2 Key Design Decisions
| # | Decision | Choice | Rationale | Source |
|---|----------|--------|-----------|--------|
| D-1 | Key | `commands.affected_cases.since_last_pass`, literal `true` | it has no meaning without `affected_cases` | advisor-reviewed |
| D-2 | Recording with the key off | as before: a subset records nothing | a subset head would change `commands.reuse_suite` | advisor-reviewed |
| D-3 | Declarations | merge base decides; `since` can only add cases | §4.1 | advisor-reviewed |
| D-4 | Zero selected cases | `suite_head` stays `unchanged` | no test ran; the next delta only spans more commits | advisor-reviewed |
| D-5 | Reuse after a subset | the recorded subset run stands; the `Suite reused:` line is unchanged | nothing outside `specs/` and `odd/` changed since it | advisor-reviewed |

### 2.3 Decision Validation Table
| Assumption | Evidence | How to falsify | Impact if wrong |
|------------|----------|----------------|-----------------|
| A case not selected at a passing commit is unaffected there | the selection rules of `scripts/agentic_affected_cases.py`, unchanged | a case that depends on a path no declaration names | same remaining risk as today's subsets |

## 3. Public API Contract

### 3.1 Module Structure
- `scripts/agentic_affected_cases.py`: the `--since` option.
- `scripts/agentic_gate.py`: the key, `--since`, `suite_head` of a subset, self-test cases.
- `scripts/lint_plugin.py`: helper self-test rows and pins (checks 19 and the gate-reference pins).
- Documents: §8.3.

### 3.2 Types and Enums
`AffectedCases` gets `since_last_pass: bool`, false unless the value is the literal `true`. Another value does not make `affected_cases` unusable.

### 3.3 Error Model
No new exit code or verdict. A `since` that cannot be used is a full run (exit 0).

### 3.4 Primary API
`select ... [--since <commit>]`. Without `--since` the output is byte for byte that of today.

With `--since <commit>`:
- subset head line: `affected cases: <n> of <m> suite cases, <k> changed path(s) since <since12> (last passing run)`, where `<k>` counts the delta;
- full run by a selection rule: `affected cases: full run - <reason> since <since12> (last passing run)`;
- unusable commit: `affected cases: full run - cannot select since the last passing run <since>`.

`<since12>` is the first 12 characters of `<since>`; `<since>` is printed with non-printable characters replaced.

The gate passes `--since=<suite_head>` only when `since_last_pass` is true and `--suite-head` is not empty.

### 3.5 Configuration
| Parameter | Type | Default | Valid Range | Description |
|-----------|------|---------|-------------|-------------|
| `commands.affected_cases.since_last_pass` | boolean | off | literal `true` turns it on | select from the delta and record passing subsets |

### 3.6 Configuration Validation Rules
N/A — no value is an error.

### 3.7 Configuration Logging Format
N/A — the gate logs no configuration line.

## 4. Behavioral Contract

### 4.1 Core Flows
**Selection with `--since`:**
1. The commit is unusable when any of these holds: it is not a full object id (40 or 64 lowercase hex digits); `git merge-base --is-ancestor <since> HEAD` fails; git cannot diff it or read its cases.
2. The changed paths are the delta.
3. `full_paths`, `agentic-backlog.yaml` and `.claude-plugin/plugin.json` apply to the delta.
4. "Case left the suite" and the case-folder (owner) rules compare the merge base with HEAD, as today, on the delta paths.
5. An unsupported case layout at `since` gives a full run, as one at the merge base or HEAD does.
6. A suite case with no valid declaration at the merge base runs, as today.
7. A suite case with a valid declaration at the merge base is selected when that declaration matches a delta path (also a case that was not in the suite at the merge base). It is also selected when it is a case at `since` with no valid declaration there, or when its declaration at `since` matches a delta path.
8. "No case declares `<path>`" is judged, as today, only with the merge-base declarations of cases that are suite cases at the merge base and at HEAD.

**Gate:**
1. With `since_last_pass`, a subset that passes records `suite_head` = HEAD. With `since_last_pass`, a test run that fails leaves `suite_head` unchanged (`specs/suite-delta-retry/spec.md`).
2. `commands.reuse_suite` is tried first, as today.

### 4.2 Edge Cases
| # | Scenario | Expected Behavior |
|---|----------|-------------------|
| EC-1 | `suite_head` is `null` (new unit) | no `--since`; selection against the default branch. For a retry after a failed run, see `specs/suite-delta-retry/spec.md` |
| EC-2 | a unit removed a path from a declaration before `since` | the case is still selected when that path is in the delta |
| EC-3 | a unit added a path to a declaration before `since` | the case is selected when that path is in the delta |
| EC-4 | a case new in the unit, or undeclared at the merge base, has a narrow `covers.txt` at `since` | it runs |
| EC-5 | delta is empty | only the cases that today always run are selected |

### 4.3 Concurrency and Thread Safety
N/A — one process, read-only git.

### 4.4 Shutdown and Lifecycle
N/A.

## 5. Non-Functional Requirements
No NFRs specified.

## 6. Internal Mapping
N/A.

## 7. Explored and Discarded
- **`--base <suite_head>`:** reads declarations the unit wrote (EC-2).
- **Record every passing subset, key off too:** changes `commands.reuse_suite` with the key off.
- **Union of declarations for the "no case declares" rule:** a unit-written declaration would turn a full run into a subset.

## 8. Implementation Notes

### 8.1 Critical Behaviors
Rules 6, 7 and 8 of §4.1: the declaration at `since` only adds.

### 8.2 Dependency Initialization
N/A.

### 8.3 Documentation Deliverables
| Document | Content | Location |
|----------|---------|----------|
| Gate reference | step 3 notes: (a) the recorded run behind `Suite reused:` may itself be a subset with the key; (b) an `affected cases:` line ending `(last passing run)` means the subset covers only the changes after that commit, where an earlier run passed. Each sentence has a lint pin | `references/backlog-quality-gate.md` |
| State field | ``(with `since_last_pass`, also a subset)`` after "the unit's test command" | `skills/agentic-backlog/SKILL.md` |
| README | affected-cases paragraph, reuse paragraph, `suite_head` row, `affected_cases` row | `README.md` |
| Template | commented `since_last_pass: true` | `templates/agentic-backlog.yaml` |
| Usage log | `suite_head` no longer records full runs only with the key; also the `_passing_commit` docstring | `references/usage-log.md`, `scripts/agentic_usage.py` |
| Gate spec | the `--since` step and the subset `suite_head` | `specs/gate-script/spec.md` |
| Affected-cases spec | a passing subset is recorded with the key on | `specs/affected-cases/spec.md` |

**Out of scope:** turning the key on in this repository's `agentic-backlog.yaml` (a later maintainer change; the loop cannot write that file).

## 9. Spec Validation Checklist
- [x] Requirements use MUST or state behaviour in §3 and §4
- [x] Every success criterion has a verification method
- [x] The parameter has a default and valid values
- [x] No new error type
- [x] No TBDs
- [x] Edge cases listed in §4.2
- [x] Alternatives have rejection reasons

## Appendix A. Decision Log
D-1 to D-5 in §2.2 (phase 2). Advisor notes adopted: the `since` declaration is add-only (D-3); a zero-case pass is not recorded (D-4).

## Appendix B. Open Questions for the Requester
1. The input says a passing subset records `suite_head`, without naming the key. Assumed: only with the key on (D-2). If wrong, `commands.reuse_suite` would also start from subset heads with the key off.
