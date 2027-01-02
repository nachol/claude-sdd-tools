# Spec — Run only the affected eval cases at the gate

## 1. Problem Statement

The backlog loop runs a project's whole test command at gate step 2 for every unit. In this repository that is 28 smoke eval cases, real model runs with a list-price cost of $3.57 (Sonnet, 2026-12-22), whatever the unit changes. Most units touch one skill, whose cases cost a fraction of that. A project needs an opt-in way to run only the eval cases that a unit can affect, without letting a unit choose its own tests and without weakening the check of a release.

Item: `backlog.md`, `P160-affected-cases`.

### 1.1 Constraints

- **Hard:** off by default; with the option unset, the gate behaves as before.
- **Hard:** `claude plugin eval` rejects an unknown frontmatter key in `prompt.md` and then loads no case at all, so the declaration MUST NOT be a frontmatter key. An extra file in the case folder is accepted (measured, Claude Code 2.1.356).
- **Hard:** `--case` accepts one glob: no braces, no extglob, and the last one wins when repeated (measured). A list of cases needs one invocation per case.
- **Hard:** `skills/agentic-backlog/SKILL.md` MUST stay at or below 83952 bytes (lint check 17); it has 83943. The ceiling MUST NOT be raised.
- **Hard:** a unit MUST NOT change `agentic-backlog.yaml`. Turning the option on in this repository is a later human step.
- **Hard:** smoke cases grant no Bash, so the selection logic is verified by self-tests that the lint runs.
- **Soft:** at most one new smoke case.

### 1.2 Success Criteria

| # | Criterion | Metric | Verification Method |
|---|-----------|--------|---------------------|
| SC-1 | With the option on, a unit that changes one agent runs exactly the suite cases that declare that agent and the suite cases without a declaration | exact `run:` list | Test: helper self-test on a temporary git repository |
| SC-2 | A unit that changes the project config or an undeclared path gets the full run with the reason; a path in `no_case_paths` is not undeclared | exact first line | Test: helper self-test |
| SC-3 | A release unit gets the full run, even when a case declares the changed version file or `no_case_paths` lists it | exact first line | Test: helper self-test |
| SC-4 | With `commands.affected_cases` unset, gate step 2 is unchanged: every new gate paragraph is conditional on the key | the condition is present in the text | Test: lint check 19; inspection of the diff |
| SC-5 | Lint fails when a declaration names a path that does not exist | exit 1 with `affected-cases contract:` | Test: check 19 self-test on temporary trees |
| SC-6 | A unit whose diff changes a skill, an agent or a reference never ends with zero selected cases | a full run or at least one case | Test: helper self-tests, including a deleted declaring case and a protected path in `no_case_paths` |
| SC-7 | README says how a case declares what it covers and what risk remains | both sentences present | Test: lint check 19; inspection |
| SC-8 | A unit cannot shrink its own selection by editing or deleting a declaration, a case or a tag | base declarations are used | Test: helper self-test |
| SC-9 | A passing subset is never recorded as a passing full run (`since_last_pass` changes that, `specs/suite-delta/spec.md`) | gate text says `suite_head` is unchanged | Test: lint check 19 and the smoke case `gate-affected-cases` |

### 1.3 Glossary

| Term | Definition |
|------|-----------|
| Case | A direct child folder of the cases folder that contains `prompt.md` or `case.yaml`. Its name is the folder name |
| Suite case | A case whose tags contain the configured `tag`; every case when no `tag` is configured |
| Declaration | The file `covers.txt` in a case folder |
| Base | The merge base of the base ref (`origin/<default>`) and `HEAD` |
| Release unit | A unit whose diff changes a full-run path. `.claude-plugin/plugin.json` always is one; a project adds its own version file with `full_paths` |
| Full run | `commands.test`, exactly as when the option is unset |
| Subset run | One run of the case command per selected case |
| Protected path | A path under `skills/`, `agents/` or `references/` |

## 2. Chosen Solution

Each case MAY hold a `covers.txt` with the plugin files it exercises. A new read-only-on-the-repository helper, `scripts/agentic_affected_cases.py`, compares the unit's diff with the declarations **as they are at the base** and prints either a full run with its reason or the selected cases. For a subset it writes a script with one invocation per case, which the gate runs in place of `commands.test`. Everything uncertain ends in a full run.

### 2.1 Why This Solution

The decision is deterministic, testable without a model and visible in the gate report. Reading declarations at the base means a unit can add coverage for later units but never reduce its own.

### 2.2 Key Design Decisions

| # | Decision | Choice | Rationale | Source |
|---|----------|--------|-----------|--------|
| D-1 | Where the declaration lives | `<cases dir>/<case>/covers.txt` | a frontmatter key breaks the suite | from-evidence |
| D-2 | Which revision is read | the base | a unit cannot narrow its own gate | self-decided |
| D-3 | Lint and lint-tested files | explicit config list `no_case_paths`; protected paths rejected | 26 of the last 31 units changed the lint; no case runs it | from-input (maintainer, 2026-12-22) |
| D-4 | Undeclared changed path | full run | safe default | from-input |
| D-5 | Release unit | the diff changes a full-run path; two are built in | needs no new concept in the loop | self-decided |
| D-6 | How the subset runs | a separate `command` with `{case}`, one invocation per case | the runner has no list; `commands.test` stays un-narrowed | from-evidence |
| D-7 | Interaction with suite reuse | reuse check first; a subset never writes a pass to `suite_head` (`since_last_pass` changes that, `specs/suite-delta/spec.md`) | reuse only ever refers to a full run | self-decided |
| D-8 | Helper failure or invalid config | full run, reason in the report | never `infra`, never a pass | self-decided |
| D-9 | Script file instead of a printed command | the helper writes it under `.agentic-backlog/gate/` | no copying of quoted commands by a model | self-decided |
| D-10 | Changed declaration | verifier-integrity fact in step 2.2 | visible to the independent verifier | self-decided |
| D-11 | Missing declaration | the case always runs in a subset | from the item | from-input |

### 2.3 Decision Validation Table

| Assumption | Evidence / Source | How to falsify | Impact if wrong |
|------------|-------------------|----------------|-----------------|
| An extra file does not affect the runner | measured with `covers.txt` | run one case with it | suite does not load; seen at once |
| An exact name in `--case` selects one case | measured | a name containing glob characters | excluded by the case-name rule |
| No case runs the lint or the hook | smoke cases grant no Bash | search the cases for `scripts/` | a listed path hides a regression until the next full run |

## 3. Public API Contract

### 3.1 Module Structure

```text
scripts/agentic_affected_cases.py        new: the selection helper
scripts/lint_plugin.py                   new check 19 (declarations, docs contract, helper self-tests)
references/backlog-quality-gate.md       step 2.2 fact, step 2.4 selection block, step 3 note
skills/agentic-backlog/SKILL.md          one config row; bytes freed elsewhere
templates/agentic-backlog.yaml           commented example
README.md, CLAUDE.md                     documentation
evals/<smoke case>/covers.txt            declarations for the existing smoke cases
evals/gate-affected-cases/               one new smoke case, with its own covers.txt
backlog.md                               the item's corrected criteria (Appendix A)
```

### 3.2 Types and Enums

`covers.txt`: UTF-8 text. One entry per line. A line that is empty or starts with `#` is ignored. An entry is a repository-relative path with `/` separators: a file, or a folder when it ends in `/`. An entry MUST NOT start with `/`, contain `\`, or have an empty, `.` or `..` segment (the final empty segment of a folder entry excepted). An entry matches a changed path when they are equal, or when the entry ends in `/` and the path starts with it. `no_case_paths` and `full_paths` use the same entry syntax and matching.

```python
BUILTIN_FULL_PATHS = ("agentic-backlog.yaml", ".claude-plugin/plugin.json")
PROTECTED_PREFIXES = ("skills/", "agents/", "references/")
CASE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
EXIT_OK, EXIT_USAGE, EXIT_CONFIG, EXIT_IO = 0, 2, 3, 4
```

### 3.3 Error Model

| Exit | When | Output |
|------|------|--------|
| 0 | a decision was made, full run included | the lines of 3.4 on stdout |
| 2 | argparse usage error | stderr |
| 3 | invalid configuration (3.6) | stdout `config: invalid commands.affected_cases (<reason>)` |
| 4 | git failed, timed out or is missing, the current folder is not the repository root, a base ref does not resolve, or the script cannot be written | stderr `io error: <message>` |

The gate treats every non-zero exit, and any output that does not follow 3.4, as a full run. No traceback is an expected outcome.

### 3.4 Primary API

```bash
python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_affected_cases.py" select \
    --base origin/<default> --cases-dir <cases_dir> [--tag <tag>] \
    [--no-case-path <entry>]... [--full-path <entry>]... \
    --script .agentic-backlog/gate/<item>-affected.sh <<'EOF'
<command exactly as in agentic-backlog.yaml>
EOF
```

It runs from the repository root, reads committed content only (`HEAD` and the base), and strips exactly one trailing newline from stdin. Output, one of:

```text
affected cases: full run - <reason>
```

```text
affected cases: <k> of <n> suite cases, <c> changed path(s) since <base, 12 characters>
run: <names sorted, separated by ", ", or "none">
skip: <names sorted, separated by ", ", or "none">
```

`<n>` counts the suite cases at `HEAD`; every one of them is on exactly one of the two lists. Reasons, checked in this order, first hit wins (paths and names in sorted order):

1. `full-run path changed: <path>`
2. `case left the suite: <name>`: a suite case at the base is not one at `HEAD` (deleted, or its tag removed)
3. `unsupported case layout: <path>`: a `prompt.md` or `case.yaml` deeper than a direct child folder, outside `<cases_dir>/results/`; a symbolic link or submodule in place of the cases folder, a case folder, `prompt.md`, `case.yaml` or `covers.txt`; a case folder name that does not match `CASE_NAME`; a case that sets a `name` other than its folder name; or tags that cannot be read, when a `tag` is configured (a mapping indented as a whole or in flow style cannot be read). `prompt.md` and `case.yaml` of one case that set different tags count as unreadable. The details (revision, printed path) are assumptions A-1 to A-4 of the plan
4. `no suite case found`: no suite case at `HEAD`, as with a wrong `cases_dir` or `tag`
5. `no case declares <path>`

Every character of a path outside printable ASCII is printed as `?`, so the output always has the fixed number of lines.

The script file is written only when `<k>` is at least 1. An older file at that path is removed first, whatever the result:

```bash
rc=0
echo 'affected case: <name>'
(
<command with every {case} replaced by the name>
) || rc=$?
exit $rc
```

The lines between the first and the last repeat for each selected case, in sorted order. All cases run even after a failure; the exit status is that of the last failing case.

### 3.5 Configuration

`commands.affected_cases`, a mapping. Unset means off.

| Parameter | Type | Default | Valid Range | Description |
|-----------|------|---------|-------------|-------------|
| `command` | string | none; required | one line that contains `{case}` | runs one case |
| `cases_dir` | string | `evals` | a folder entry, with or without the final `/` | the cases folder |
| `tag` | string | unset | non-empty | which cases belong to the suite that `commands.test` runs |
| `no_case_paths` | list | empty | entries that do not match, contain or lie under a protected prefix or the cases folder | changed paths that no case exercises |
| `full_paths` | list | empty | entries | added to the built-in full-run paths |

### 3.6 Configuration Validation Rules

| Check | Reason in the exit 3 line |
|-------|-------|
| stdin is empty or blank | `empty command` |
| stdin has a newline inside | `command has more than one line` |
| no `{case}` | `command has no {case}` |
| `cases_dir` or an entry breaks 3.2 | `bad path <entry>` |
| a `no_case_paths` entry overlaps a protected prefix or the cases folder, or `cases_dir` overlaps a protected prefix | `protected path <entry>` |
| `tag` is blank | `empty tag` |

`command` also gets the mask check that the skill applies to gate commands at tick start, and never the narrowing check: it names one case by design.

### 3.7 Configuration Logging Format

N/A — the gate report carries the helper's output verbatim; the configuration holds no secret fields.

## 4. Behavioral Contract

### 4.1 Core Flows

**Selection** (helper):
1. Validate the configuration. Resolve the base. List changed paths with `git diff --no-renames --ignore-submodules=none --name-only -z <base> HEAD`, so a rename is a deletion plus an addition.
2. Read the cases, their tags and names at both revisions, and the declarations at the base.
3. Check each changed path. A full-run path gives a full run. Every suite case (at the base and at `HEAD`) whose base declaration matches the path is selected. A path inside a case folder also selects that case when it is a suite case; a folder counts as a case folder only when it is a case at `HEAD` and either was one at the base or did not exist there, so a unit cannot turn an existing helper folder into a case to hide a change in it. A path with no declaration, no case folder and no match in `no_case_paths` gives a full run.
4. Add every suite case without a valid declaration at the base. An empty or invalid declaration counts as none. A declaration with an entry that names no file or folder at the base is invalid.
5. Print the result; write the script when at least one case is selected.

**Gate step 2.4, only when `commands.affected_cases` is set:** build, lint, suite reuse check, then selection, then pre-flight, then the run.
1. A reused gate ends step 2 as before and runs no selection.
2. When `commands.test` is unset (an auto-detected command may hold the build and the lint) or `commands.test_summary` is set (one case's summary would hide another case that ran nothing), do the full run with a fixed report line and no selection. Otherwise run the helper from the repository root under `timeout 120`. Copy its output verbatim to the report under gate step 2.
3. `full run`, a non-zero exit or any other output: run `commands.test` as when the option is unset. For the last two, write `affected cases: full run - helper failed (exit <n>)` to the report.
4. `<k>` is 0: neither the pre-flight nor any test command runs. The "Nothing ran" check does not apply. The build and the lint decide step 2.
5. Otherwise run `bash -o pipefail .agentic-backlog/gate/<item>-affected.sh` as the test command: same lock, same log name `test`, same fix-pass handoff. The "Nothing ran" check applies to each case's part of the log.
6. `suite_head`: a passing subset, or a zero-case selection, leaves it unchanged; a failing subset sets it to `null` only with `since_last_pass` off (`specs/suite-delta-retry/spec.md`); a full run writes it as before. With `since_last_pass`, a passing subset writes `HEAD` (`specs/suite-delta/spec.md`).

**Gate step 2.2, only when the option is set:** record as a verifier-integrity fact each `covers.txt` that the diff adds, changes or deletes.

**Gate step 3:** the note to `quality-gate-agent` says the test run was a subset and copies the helper's lines.

### 4.2 Edge Cases

| # | Scenario | Expected Behavior |
|---|----------|-------------------|
| EC-1 | The unit removes an entry from a declaration and changes that file | the case runs (base declaration, and its folder changed) |
| EC-2 | The unit adds a skill and a case that declares it | full run: nothing declares the skill at the base |
| EC-3 | The unit deletes the only case that declares a changed skill | full run, `case left the suite` |
| EC-4 | Only documentation in `no_case_paths` changes, and every case has a declaration | `0 of <n>`, `run: none` |
| EC-5 | A declared file is deleted or renamed | the declaring cases run; the new path is undeclared unless a folder entry matches it |
| EC-6 | A changed file under the cases folder but in no case folder | undeclared: full run |
| EC-7 | Empty diff | only the cases without a declaration are selected |
| EC-8 | A path with spaces, quotes, a newline or non-UTF-8 bytes | handled through `-z` and surrogate escapes; printed sanitized |
| EC-9 | A path is both declared and in `no_case_paths` | the declaration wins |
| EC-10 | A non-suite case (for example tag `manual`) changes | not selected; its folder is known, so no full run |
| EC-11 | Shallow clone without a merge base | exit 4, so a full run |
| EC-12 | The cases folder does not exist at `HEAD`, or no case has the configured `tag` | full run, `no suite case found` |
| EC-13 | A case declares a file in another case's folder | both cases are selected |
| EC-14 | The unit adds `prompt.md` to an existing folder that is not a case, and changes another file there | full run, unless a base declaration matches |

### 4.3 Concurrency and Thread Safety

The helper is a single process. Two items use different script paths. The gate lock covers the run.

### 4.4 Shutdown and Lifecycle

Each git call has a 30-second timeout and no retry. The script file is written to a temporary file in the same folder and moved into place.

## 5. Non-Functional Requirements

| # | Category | Requirement | Threshold | Verification |
|---|----------|-------------|-----------|-------------|
| NFR-1 | Latency | selection on this repository | under 5 s | Test: timed run |
| NFR-2 | Portability | Python 3.8 or later, standard library only | no other import | Inspection |
| NFR-3 | Safety | the helper never changes a tracked file, the index or a ref | `git status` and `HEAD` unchanged | Test: helper self-test |

## 6. Internal Mapping

### 6.1 Dependency Mapping Table

| Concept | Implementation |
|---------|----------------|
| Base | `git merge-base <ref> HEAD` |
| Cases at a revision | `git ls-tree -r -z --name-only <rev> -- <cases_dir>` |
| Declaration, tags, name | `git show <rev>:<path>`; `tags` inline (`[a, b]`) or as a block list, `name` as a plain scalar, in the frontmatter of `prompt.md` or at the top level of `case.yaml` |

### 6.2 Error Wrapping Logic

A git failure → `io error`, exit 4. No git output is forwarded beyond its first stderr line.

## 7. Explored and Discarded

- **A `covers` key in `prompt.md`:** Discarded because: the runner then loads no case.
- **Tags as declarations (`--tag covers-x`):** Discarded because: a tag cannot hold a path, and lint could not check that the file exists without a second mapping.
- **One central mapping file:** Discarded because: the item asks for the declaration in the case, and one file would be a merge-conflict point.
- **Inferring dependencies from the text of skills:** Discarded because: the item forbids guessing.
- **Every lint change runs the full suite:** Discarded because: 26 of the last 31 units changed the lint (maintainer decision).
- **A brace glob in `--case`:** Discarded because: it matches nothing (measured).

## 8. Implementation Notes

### 8.1 Critical Behaviors

- Declarations and suite membership are read at the base. The head version is used only to know which cases exist and can run.
- With the option unset, no existing gate sentence changes meaning. New text starts with its condition.
- The two existing fixed sets of gate lines (`Suite reused:` and `Pre-flight:`) and every string that lint pins stay as they are.
- Lint check 19 is self-tested on every run, like checks 16 to 18. It verifies: every `evals/*/covers.txt` has at least one entry, valid syntax, no duplicates, and entries that exist with the right type; every file under `agents/`, `skills/` or `references/` that exists in the repository and that a case names by that path in its `prompt.md`, `case.yaml`, `fixture.sh` or graders is matched by the case's declaration, when it has one; the config key in the skill, the template and README; the helper's fixed strings in `references/backlog-quality-gate.md`; the README sentences of SC-7. It runs the helper's self-tests in temporary directories. The helper's own tests live in the lint, as for the other helpers.
- The skill row is short and points to the reference. The bytes come from tightening the existing `commands.preflight` and `commands.reuse_suite` rows, keeping every string that lint pins. The mask and narrowing note leaves the `commands.preflight` row only because the skill states it in two other places.

Declarations of the existing smoke cases, first version. The `covers.txt` files in the repository are the governing ones; plan step 2.5 and the review corrected this table:

| Cases | Entries |
|-------|---------|
| `agentic-implement-reports-*`, `implement-scoped-verification*` | `skills/agentic-implement/SKILL.md`, `skills/spec-implement/SKILL.md`, `references/inline-roles.md` |
| `odd-deliver-scoped-verification*` | `skills/agentic-odd-deliver/SKILL.md`, `skills/odd-deliver/SKILL.md`, `references/inline-roles.md` |
| `agent-model-defaults` | `agents/triage-agent.md`, `agents/docs-agent.md` |
| `backlog-archive-*` | `skills/backlog-archive/SKILL.md` |
| `backlog-endpoint-keys`, `backlog-remote-mode-routing` | `skills/agentic-backlog/SKILL.md`, `references/backlog-rest-fallbacks.md` |
| `backlog-reconstructs-from-pr-block` | `skills/agentic-backlog/SKILL.md` |
| `backlog-services-conflicted-pr`, `gate-*` | `skills/agentic-backlog/SKILL.md`, `references/backlog-quality-gate.md` |
| `docs-agent-reports-contract-drift` | `agents/docs-agent.md`, `references/contract-sweep.md` |
| `qga-*` | `agents/quality-gate-agent.md`, `references/defensive-programming.md`, `references/contract-sweep.md` |
| `triage-contract-change-routes-sdd` | `agents/triage-agent.md` |
| `workflow-status-*` | `skills/workflow-status/SKILL.md`, `skills/agentic-backlog/SKILL.md`, `references/event-log.md` |

### 8.2 Dependency Initialization

N/A — standard library and git only.

### 8.3 Documentation Deliverables

| Document | Content | Location |
|----------|---------|----------|
| Config reference | the key and its fields | README config table; template (commented example) |
| How to declare | `covers.txt`, how the gate selects, and the remaining risk: a regression outside the declared files, or in a path listed in `no_case_paths`, appears only at the next full run | README, backlog loop section |
| Contributor rules | a new smoke case declares what it covers; the check 19 summary | `CLAUDE.md`, README Lint bullet |

## 9. Spec Validation Checklist

- [x] Every requirement uses RFC 2119 keywords or states a fixed behaviour
- [x] Every success criterion has a verification method
- [x] Every configurable parameter has a default and valid range
- [x] Every error type specifies when it is returned
- [x] Every public function specifies its error conditions
- [x] No vague qualifiers remain
- [x] No undefined terms
- [x] No TBDs or [NEEDS CLARIFICATION] markers remain
- [x] No contradictions between sections
- [x] The spec is self-contained
- [x] All edge cases are explicitly addressed
- [x] All explored alternatives are documented with rejection reasons

## Appendix A. Decision Log

The decisions are D-1 to D-11 in section 2.2. No advisor was available, so the ones that are not from the input or from evidence are `self-decided`. The maintainer changed success criteria 2 and 6 of the item on 2026-12-22, before this spec was written.

## Appendix B. Open Questions for the Requester

None.
