# Spec — A retry runs every case the failed run selected

## 1. Problem Statement
With `commands.affected_cases.since_last_pass` on, a failed or `infra` test run records `suite_head: null`. The retry then selects against the default branch, so a case selected only for files merged from the default branch is skipped, although it may be the one that failed. The usage log then records the failure as `flaky`.

### 1.1 Constraints
- **Hard:** with the key off, helper arguments, report lines and `suite_head` are as before, and the existing self-tests pass unedited.
- **Hard:** `skills/agentic-backlog/SKILL.md` stays at or below `CORE_CEILING_BYTES`.
- **Soft:** no change under `references/`.

### 1.2 Success Criteria
| # | Criterion | Verification |
|---|-----------|--------------|
| SC-1 | Pass, merge from the default branch, failing case, retry: every case of the failed run runs, the failed one included | gate self-test, temporary repository |
| SC-2 | The same after an `infra` run | gate self-test |
| SC-3 | A retry that does not run the failed case records no `flaky` cause | SC-1 and SC-2 (the retry runs it); a path that left the selection is a changed covered path, which `agentic_usage.py` self-test `flaky-covered-case` already refuses |
| SC-4 | With the key off nothing changes | existing self-tests unedited; gate self-test: no retry file |

### 1.3 Glossary
| Term | Definition |
|------|-----------|
| failed run | a gate run that selected cases and did not pass |
| retry file | `.agentic-backlog/gate/<item>-retry.json`: a JSON list of case names, or `null` for the full run |

## 2. Chosen Solution
With the key on, a non-passing test run leaves `suite_head` as it was, and the gate keeps the selection in the retry file and adds it to the next selection.

### 2.1 Why This Solution
`suite_head` travels with the item, so the merged files stay in the delta also in a fresh clone. A path put back to its content at `suite_head` leaves the delta; the retry file keeps its case. The file only adds cases, so its content cannot narrow a gate.

### 2.2 Key Design Decisions
| # | Decision | Choice | Rationale | Source |
|---|----------|--------|-----------|--------|
| D-1 | `suite_head` after a non-passing run, key on | `unchanged` | the next delta still spans the merge | advisor-reviewed |
| D-2 | Reverted paths | add-only retry file | D-1 alone is not a superset | self-decided (the advisor proposed to state the exception instead) |
| D-3 | `flaky` | no change to `agentic_usage.py` | after D-1 and D-2 a retry skips a failed case only when a path it covers, or its folder, changed, and that is already not `flaky` | self-decided |

### 2.3 Decision Validation Table
| Assumption | Evidence | How to falsify | Impact if wrong |
|------------|----------|----------------|-----------------|
| The gate folder outlives `salvage-and-restore` | it is ignored, and salvage never passes `git clean -x` | a retry file gone after a salvage | as a fresh clone (EC-4) |

## 3. Public API Contract

### 3.1 Module Structure
- `scripts/agentic_affected_cases.py`: `--also`, `--all`.
- `scripts/agentic_gate.py`: retry file, `suite_head`, self-test case `since-retry`, the edited assertion of `since-last-pass`.
- Documents: §8.3.

### 3.2 Types and Enums
Retry file content: `["<case>", ...]` or `null`.

### 3.3 Error Model
No new exit code or verdict. A retry file that exists and is not a list of strings or `null` gives the full run. A failed write of it is a gate error (`infra`).

### 3.4 Primary API
`select ... [--also <case>]... [--all]`. Without them the output is as before.
- `--also`: the case is selected when it is a suite case at HEAD. Another name is ignored.
- `--all`: `affected cases: full run - the failed run was a full run` (with the `since` suffix when `--since` is given). A usable configuration is still required.

The gate passes them only with `since_last_pass`.

### 3.5 Configuration
No new parameter.

### 3.6 Configuration Validation Rules
N/A — no new value.

### 3.7 Configuration Logging Format
N/A — no configuration line.

## 4. Behavioral Contract

### 4.1 Core Flows
Only with `since_last_pass`:
1. Before the selection, the gate reads the retry file and passes `--also=<case>` per name, or `--all` for `null`.
2. After a selection of at least one case, or a full run, and before pre-flight and test, it writes the retry file: the names of the `run:` line, or `null`.
3. A test run that does not pass reports `suite_head: unchanged`.
4. A passing gate removes the retry file.

**Superset rule:** after a failed run, the retry's selection contains every case the failed run selected and that is still a suite case at HEAD, not only the one that failed.

**The two `infra` shapes:**
- **Never started** (lock timeout, `infra` pre-flight): `suite_head` is `unchanged`, as before, and the retry file is already written (lock timeout of the test, pre-flight) or keeps its earlier content (lock timeout before the selection).
- **Died mid-run** (`infra` after the test command started): `suite_head` stays the last passing commit and the retry file holds the selection.

### 4.2 Edge Cases
| # | Scenario | Expected Behavior |
|---|----------|-------------------|
| EC-1 | no passing run yet (`suite_head: null`) | selection against the default branch, plus the retry file |
| EC-2 | the fix reverts the merged file | the retry file keeps the case |
| EC-3 | the unit removes or untags a failed case | it cannot run; no `flaky` (its folder changed) |
| EC-4 | fresh clone: no retry file | selection since `suite_head`; only EC-2 cases can be missed, and their failure is not `flaky` |
| EC-5 | a retry file left by an abandoned unit of the same item | extra cases run |
| EC-6 | unreadable retry file | full run |
| EC-7 | `commands.reuse_suite`, and the fix restores the content of the last pass outside `specs/` and `odd/` | reuse comes first, as before: that content passed, no case runs |

### 4.3 Concurrency and Thread Safety
N/A — one gate per item.

### 4.4 Shutdown and Lifecycle
N/A.

## 5. Non-Functional Requirements
No NFRs specified.

## 6. Internal Mapping
N/A.

## 7. Explored and Discarded
- **Keep `suite_head` only:** a reverted path drops its case (EC-2).
- **Retry file with the `since` commit, `suite_head: null` as before:** lost in a fresh clone, and a stored commit could narrow the gate.

## 8. Implementation Notes

### 8.1 Critical Behaviors
**Intended changes** to `specs/suite-delta/spec.md`; they are not weakened tests:
- §4.1, Gate rule 1: "a test run that fails records `null`" becomes "with `since_last_pass`, it leaves `suite_head` unchanged". Key off is as before.
- SC-5: "a failed subset records `null`" becomes "a failed subset records nothing".
- EC-1: no longer covers a failed run.
- Gate self-test `since-last-pass`, assertion `failed subset`: `("code_failure", None)` becomes `("code_failure", "unchanged")`.

### 8.2 Dependency Initialization
N/A.

### 8.3 Documentation Deliverables
| Document | Content | Location |
|----------|---------|----------|
| Loop skill, state field | cut ` in [Quality gate](#quality-gate) step 2`; "failed since" becomes "failed since (without `since_last_pass`)" | `skills/agentic-backlog/SKILL.md` |
| README | remove the known limit from the config table (the 1.11.0 release note keeps it: that version shipped with it); `suite_head` row; retry paragraph | `README.md` |
| Specs | the changes of 8.1; gate step and gate-causes assumption | `specs/suite-delta/spec.md`, `specs/gate-script/spec.md`, `specs/gate-causes/spec.md` |

## 9. Spec Validation Checklist
- [x] Every rule has a self-test or is covered by an existing one
- [x] No TBDs
- [x] Alternatives have rejection reasons

## Appendix A. Decision Log
D-1 to D-3 in §2.2.

## Appendix B. Open Questions for the Requester
1. In a fresh clone the retry file is absent, so the superset rule does not cover a reverted path there (EC-4). Assumed acceptable.
