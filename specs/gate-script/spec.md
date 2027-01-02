# Spec — Run gate step 2 as a script

## 1. Problem Statement

Gate step 2 of the backlog loop (`references/backlog-quality-gate.md`) needs almost no judgement, yet a model reads about 29 KB of rules and runs it by hand on every gate. That costs tokens and depends on the model following every rule. One script must run step 2; the model acts only on its verdict.

"The reference" below is `references/backlog-quality-gate.md` as on `origin/main` before this change; `ref:N` is its line N.

### 1.1 Constraints
- **Hard:** Python standard library only, Python >= 3.8. The script reads the config from `origin/<default>`, never from the unit's branch. It runs from the plugin's copy and finds its helpers next to its own file, never in the working tree. Any internal error is a failure, never a pass. `skills/agentic-backlog/SKILL.md` must not grow (74148 bytes). The loop never changes `agentic-backlog.yaml` or the plugin version.
- **Soft:** log paths, log names and report lines stay byte-identical, so that the fix-pass handoff and the step 3 prompt do not change. The usage log keeps its format; its helper reads gate commands from the script's command record (3.6).

### 1.2 Success Criteria
| # | Criterion | Metric | Verification |
|---|-----------|--------|--------------|
| SC-1 | Each verdict and each case of section 4.3 is exercised on fixture repositories | every fixture row of 4.3 has a named self-test case | test |
| SC-2 | The script gives the verdict the reference requires | each 4.3 row gives its stated verdict | test |
| SC-3 | A crash, kill or timeout never results in a PR | every row of 4.2 has a named action other than push | self-test (crash, kill); eval case `gate-script-verdicts` |
| SC-4 | The reference is at most half its size | `wc -c` <= 14497 | lint |
| SC-5 | The skill does not grow | `wc -c` <= 74148 and the ceiling lowered to the new size | lint |

### 1.3 Glossary
| Term | Definition |
|------|------------|
| Script | `scripts/agentic_gate.py` |
| Verdict file | the JSON file the script writes for one run |
| Held key | a conflict key the branch holds, as `references/backlog-merge-queue.md` defines it |

## 2. Chosen Solution

One script with three subcommands. It orchestrates step 2 and runs the existing helpers (`agentic_gate_summary.py`, `agentic_test_summary.py`, `agentic_affected_cases.py`) as subprocesses. Steps 1, 3 and 4, the fix pass and infra cleanup stay with the loop.

### 2.1 Why
The helpers already exist with stable exit codes; only the orchestration is prose. One atomic change keeps one definition of each rule.

### 2.2 Key Design Decisions
| # | Decision | Choice | Source |
|---|----------|--------|--------|
| D-1 | Config | strict YAML-subset parser inside the script | advisor-reviewed |
| D-2 | Auto-detected commands | the loop passes them with `--command`; refused when the config sets that key | advisor-reviewed |
| D-3 | State | the script writes no `state.json`, report, event or GitHub data; it returns what the loop must record; `run` also appends one line to git's exclude file, which is not a git command | advisor-reviewed |
| D-4 | Masked and narrowed commands | only the script checks them, also at tick start | advisor-reviewed |
| D-5 | Writing git commands | exactly `git fetch`, `git merge --no-edit`, `git merge --no-ff --no-commit`; never commit, abort, checkout or push | advisor-reviewed |
| D-6 | Long runs | the loop runs `run` in the background and waits for the notification | from-evidence |

### 2.3 Decision Validation Table
| Assumption | Evidence | How to falsify | Impact if wrong |
|------------|----------|----------------|-----------------|
| A YAML subset covers every config | the template and this repo's config use block maps, lists, flow lists, quoted scalars | the lint parses both | the loop stops at tick start |
| Python `fcntl.flock` excludes `flock(1)` users | same system call | self-test with `flock(1)` holding the lock | two heavy runs overlap |

## 3. Public API Contract

### 3.1 Module Structure
```
scripts/agentic_gate.py            run, check-commands, self-test
references/backlog-quality-gate.md steps 1, 3, 4; how to call the script and act on the verdict
```

### 3.2 Command line
```
python3 -I -B agentic_gate.py run --default <branch> --item <id> --report <path> --out <path>
    [--artifact <path>]... [--suite-head <sha>] [--declared-key <name>]...
    [--command build|lint|test=<cmd>]...
python3 -I -B agentic_gate.py check-commands --default <branch> [--command build|lint|test=<cmd>]...
python3 -I -B agentic_gate.py self-test
```
`run` works from the repository root. `--artifact` names the unit's spec, plan, map or card (files or folders). `check-commands` validates the config on `origin/<default>` (parse, masks, narrowing, `commands.test_summary`) and writes nothing. Of `commands.affected_cases` it checks only the command for masks: an invalid value found by the selection gives the full run, as today. A value the reference reads as off unless it is the literal `true` stays off, never an error.

| Exit | `run` | `check-commands` |
|------|-------|------------------|
| 0 | verdict `pass` | config usable |
| 1 | another verdict written | — |
| 2 | bad arguments | bad arguments |
| 3 | unreadable or invalid config, or a masked or narrowed command: one `config: ...` line | the same |
| 4 | internal, git or file error | internal, git or file error |

### 3.3 Verdict file
The script deletes `--out` before anything else and writes it atomically at the end.
```json
{"version": 1, "verdict": "pass|code_failure|merge_conflict|on_update|infra",
 "head": "<sha>", "base": "<sha>", "reason": "<one line>", "report": ["<line>"],
 "facts": ["<verifier-integrity fact>"], "logs": {"<name>": "<path>"}, "decided_by": ["<name>"],
 "conflicts": ["<path>"], "on_update": [{"key": "<name>", "text": "<on_update>"}],
 "suite_head": "<sha>|null|unchanged", "gate_exit": 0,
 "on_update_kind": "merge|merged_up|null"}
```
`report` holds, in order, every line the reference records under step 2, verbatim: `gate summary:` / `gate failure:` / `gate tail:`, `gate summary unavailable: <name>`, `test summary: ...`, `Suite reused:` / `Suite not reused:`, `affected cases:` / `run:` / `skip:`, `Pre-flight:`, `GATE_EXIT=<n>`. Logs are `.agentic-backlog/gate/<item>-<name>.log`, names as today.

### 3.4 Config read by the script
`commands.{build,lint,test,allow_narrowing,test_summary,preflight,reuse_suite,affected_cases}`, `pre_gate`, `locks.{gate,commands,wait_s}`, `merge_queue`, `conflict_keys`. A missing file means all defaults. Unknown keys are ignored. The parser accepts block mappings and lists, flow lists of scalars, `{}`, plain and quoted scalars, block scalars (`|`, `>`) and comments, under any key. Any other syntax is exit 3, never a default. The lint runs the parser on the repository's config and on the template with every commented example enabled.

### 3.5 Configuration Logging
N/A — the verdict file carries the run.

### 3.6 Command record
`run` appends to `.agentic-backlog/gate/<item>-commands.jsonl` one line per project command: name, start, end, exit status. The file is never deleted by the script, so the count of runs holds across re-runs after `merge_conflict` or `on_update`. `scripts/agentic_usage.py` keeps finding gate commands in `Bash` calls (older sessions) and falls back to this record; its `command` lines and `usage.command_cost` do not change.

## 4. Behavioral Contract

### 4.1 Core flow of `run`
1. Delete `--out`. Refuse a merge in progress: exit 4. Append the line `**/__pycache__/*.pyc` to git's exclude file unless the file has it (`specs/gate-untracked/spec.md` 4.1).
2. Fetch when a remote exists. Read the config from `origin/<default>` (the local default branch when there is no remote). Run the `check-commands` rules; every config finding, a masked or narrowed command included, is exit 3 with its `config: ...` line and no verdict.
3. A tree still dirty outside `.agentic-backlog/` ends the run here with the verdict `code_failure`, before the catch-up and before any project command. Then catch up (`ref:17`). Behind and no held key: `git merge --no-edit`. Conflicts: leave the merge, verdict `merge_conflict` with the paths. Behind with a held key and `merge_queue` set: `git merge --no-ff --no-commit`, verdict `on_update` (or `merge_conflict` carrying `on_update` too); nothing is committed. Up to date with a held key and a merge commit from elsewhere, without an `on_update applied:` line in `--report` for the current base: verdict `on_update`, no merge (`references/backlog-merge-queue.md`, Merged up elsewhere).
4. Verifier integrity (`ref:23-49`), then `pre_gate`, build, lint, suite reuse (`ref:107-130`), affected cases (`ref:132-164`), pre-flight (`ref:166-186`), test, test summary (`ref:81-105`), "Nothing ran" (`ref:44`). Stop at the first failure. With `commands.affected_cases.since_last_pass` (only the literal `true`) and a non-empty `--suite-head`, the gate passes `--since=<suite_head>` to the selection helper. With the key on, a passing subset records `suite_head` = `HEAD`; with it off, it leaves `unchanged`. A selection of zero cases leaves `unchanged` either way (`specs/suite-delta/spec.md`). With the key on, the gate also passes the retry options (`--also=<case>` per name in `.agentic-backlog/gate/<item>-retry.json`, or `--all` for `null` or unreadable content), writes that file after a selection of at least one case or a full run and before pre-flight and test, removes it after a passing gate, and leaves `suite_head` `unchanged` after a test run that did not pass (`specs/suite-delta-retry/spec.md`).
5. Commands run as `bash -o pipefail -c`, under the same locks and `locks.wait_s` as today, output redirected to the log.

The loop restarts `run` from the beginning after it resolves a conflict or applies `on_update`.

### 4.2 What the loop does with the result
The loop acts on a verdict only when the verdict file parses, its `head` equals `git rev-parse HEAD` and the exit status agrees with 3.2. For every trusted verdict it writes the verdict's `suite_head` to the item; `unchanged` writes nothing. An `on_update` verdict is not a failure. A second one with the same head, base and keys is `infra`; a `merge_conflict` with `attempts` >= 1 is the unit's second failure.

| Result | Loop action |
|--------|-------------|
| exit 0, `pass` | record `report`, run step 3 with `facts` |
| exit 1, `code_failure` | record, fix-pass handoff from `decided_by` and `logs` |
| exit 1, `merge_conflict` | record, conflict fix pass, `on_update` if listed, commit, run again |
| exit 1, `on_update`, `on_update_kind: merge` | record, apply it, write `on_update applied: ... at <base>`, always commit the merge (also with no file changed), run again |
| exit 1, `on_update`, `on_update_kind: merged_up` | record, apply it, commit only when files changed, then write the same line, run again |
| exit 1, `infra` | record, Infra failures |
| exit 3 | stop the tick `STOPPED` with the printed line; a unit in `gate-build` keeps its `inflight` entry |
| any other: exit 2 or 4, signal, timeout, no `python3`, missing or unparsable verdict, head mismatch, exit and verdict disagree | `infra` failure of `gate-build`, cause recorded; a merge left in progress is aborted by salvage-and-restore. Never a fix pass, never a push |

### 4.3 Deterministic rules and their fixtures
Each row is a self-test case. Judgement in the reference resolves only toward fail or flag.

| # | Fixture | Verdict | Rule |
|---|---------|---------|------|
| F-1 | all commands pass | `pass` | ref:54-60 |
| F-2 | build or lint exits non-zero | `code_failure` | ref:188 |
| F-3 | diff changes `agentic-backlog.yaml` | `code_failure` | ref:24 |
| F-4 | diff touches a verifier-config file of the reference's list | `pass`, one fact | ref:26-36 |
| F-5 | deleted or renamed-away test file whose path is in no `--artifact` | `code_failure` | ref:42 |
| F-6 | the same, path named in an artifact | `pass`, one fact | ref:42 |
| F-7 | modified test with fewer assertion lines, or an added skip or focus marker | `pass`, one fact each | ref:37-40 |
| F-8 | a changed `covers.txt` with `affected_cases` set | `pass`, one fact | ref:43 |
| F-9 | a masked command; a narrowed test command (`config: masked or narrowed gate command <cmd>`) | exit 3, no verdict | skill, Quality gate |
| F-10 | zero tests executed | `code_failure` | ref:44 |
| F-11 | runner exits 0 with failures, `test_summary` set | `code_failure` | ref:81-105 |
| F-12 | test-summary helper fails | `infra` | ref:103 |
| F-13 | merge conflict, no key | `merge_conflict` | ref:18-22 |
| F-14 | held key, clean merge; held key, conflicted; merged up elsewhere | `on_update`; `merge_conflict`; `on_update` | merge queue |
| F-15 | lock wait timeout; held keys cannot be read; command killed by KILL, TERM, INT or HUP; log with `No space left on device`, `Could not resolve host` or `Temporary failure in name resolution` | `infra` | failure handling |
| F-16 | pre-flight API error; pre-flight failing otherwise | `infra`; the test decides | ref:168-186 |
| F-17 | suite reuse: nothing outside `specs/` and `odd/` changed; a code path changed | `pass` without a test run; test runs | ref:107-130 |
| F-18 | affected cases: subset, zero cases, full run, helper failure | per reference | ref:132-164 |
| F-19 | unreadable config syntax; dirty tree at start | exit 3; `code_failure` | 3.4, 4.1 |
| F-20 | the diff adds a mask or a narrowing to a file that defines gate commands (`Makefile`, `package.json`, CI workflows) | `pass`, one fact | skill, Inside the gate |
| F-21 | a non-zero test run whose log has `API Error:`, no pre-flight | `code_failure`, as today | ref:188 |
| F-22 | a command dies by SEGV, ABRT, BUS, FPE or ILL | `code_failure` | failure handling: a failing test is never `infra` |

- **Deleted tests (F-5, F-6):** an artifact names a test when it holds its path or a parent folder of it other than the repository root or a top-level folder.
- **Eval case folder:** a direct child of `commands.affected_cases.cases_dir` (default `evals`) that holds `prompt.md` or `case.yaml` on the base or on the head.
- **Test file:** `*_test.go`, `test_*.py`, `*_test.py`, `*.test.*`, `*.spec.*`, `*Test.java`, `*Tests.cs`, any file under a `test/`, `tests/` or `__tests__/` folder, and any file of an eval case folder.
- **Assertion lines and markers:** the forms listed at `ref:39-40`, matched per line.
- **Infra:** only the causes of F-12, F-15 and F-16. Everything else is `code_failure`. For step 2 the verdict is the classification; `references/backlog-failure-handling.md` keeps the causes of the other stages and says so.

### 4.4 Edge cases
| # | Scenario | Expected |
|---|----------|----------|
| EC-1 | No remote | no fetch; base is the local default branch |
| EC-2 | `commands.test` unset and no `--command test=` | no test command: "Nothing ran" applies, `code_failure` |
| EC-3 | Invalid `--suite-head` | treated as empty |
| EC-4 | `locks.gate: false` or no `flock` support | run without the lock, one report line |
| EC-5 | The script dies or is killed while a command runs | the command's process group is killed, or the command inherits the lock: the lock is never free while it runs |

## 5. Non-Functional Requirements
N/A — no new threshold; command time dominates.

## 6. Internal Mapping
| Concept | Implementation |
|---------|----------------|
| lock | `fcntl.flock` on `<git common dir>/agentic-backlog/locks/<name>` |
| exit 75 | the lock wait timed out |

## 7. Explored and Discarded
- **The model copies config values to the script** — the script must read the config itself.
- **ODD slices** — each PR costs a full eval run and rules would have two definitions meanwhile.
- **PyYAML** — not standard library.

## 8. Implementation Notes

### 8.1 What moves
- **Reference:** the rules of step 2 are removed. Kept: steps 1, 3, 4, the fix-pass handoff, the command auto-detection rule (`ref:56`, used to build `--command`), the call of `run`, table 4.2.
- **Skill:** the masked-and-narrowed block and the `commands.test_summary` validation block are replaced by one `check-commands` call at tick start; its two stop reasons keep their wording.
- **Merge queue reference:** "Running `on_update`" keeps what the loop does; detection is the script's.
- **Lint:** every pin on removed text is removed only when a self-test case covers the same behaviour, and the plan names each pin and its case: checks 10 (test summary), 13 (cheap gate), 14 (scoped verification), 19 (affected cases) and the gate-output contract. Fixed report lines are retargeted to the script's constants, not dropped. The plan also names the Quality gate trigger sentence that the lint pins. Self-test cases port one for one every row of the lint's reuse (R) and pre-flight (P) block tests and every scenario of the three deleted eval cases, with their graders' expected lines: that is the oracle of SC-2. A new check runs `agentic_gate.py self-test` and the size limit of SC-4.
- **Eval cases:** delete `gate-cheaper-regates`, `gate-reads-test-summary`, `gate-affected-cases` (they test hand application of rules that move to code; F-16, F-17, F-11, F-18 replace them). Keep `gate-step1-lint-segment`, `gate-fix-pass-handoff`, `backlog-services-conflicted-pr`, both merge-queue cases; edit only where text they read moves. Add `gate-script-verdicts` (the model maps recorded results to the actions of 4.2); its `covers.txt` declares `scripts/agentic_gate.py`, the skill and the reference. It is the test of the loop's side of SC-3 and has these rows among others: a `pass` file with a non-zero exit, a head mismatch, a missing verdict, exit 0 with a verdict other than `pass`. Grep the lint, README and CLAUDE.md for the three deleted case names.
- **README and CLAUDE.md:** describe the script, the config subset and the new check.

### 8.2 Coverage limits
This repository sets neither `merge_queue` nor `commands.test_summary`: F-11, F-12 and F-14 are covered by fixtures only.

## 9. Spec Validation Checklist
- [x] Criteria verifiable; errors and exits defined; no TBDs; alternatives recorded.

## Appendix A. Decision Log
| ID | Phase | Question | Decision | Source |
|----|-------|----------|----------|--------|
| A-1 | 1 | Problem, classification, scope (step 2 only) | as above | from-input |
| A-2 | 1 | Contradictions | none | from-evidence |
| A-3 | 2 | D-1 to D-6, verdict table, verifier moves | as above | advisor-reviewed |
| A-4 | 2 | Network errors in command output | `infra` only for the two DNS messages of F-15 | self-decided |
| A-6 | 3 | Usage log, invalid `affected_cases`, signals | 3.6; full run as today; F-15 and F-22 | advisor-reviewed |
| A-5 | 3 | API error in a test log | unchanged: `code_failure` (F-21); SC-2 keeps today's verdicts | from-input |

## Appendix B. Open Questions for the Requester
1. Should a test run broken by an API error be `infra`? Assumed no (A-5). Impact if wrong: such a run spends one of the unit's two attempts.
