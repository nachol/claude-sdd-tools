# Outcome Map — Benchmark for workflow changes

- **Slug:** P300-bench
- **Created:** 2026-12-27
- **Last refined:** 2026-12-27

## 1. Goal

### 1.1 Problem

A change to the workflow (another model for an agent, a shorter pipeline, fewer review passes) cannot be judged today: there is no way to show that it costs less without delivering worse work or letting more bugs through. The maintainer decides on such changes and needs measured evidence.

### 1.2 North-star

Three arms (`plain`, `current`, `variant`) can be compared on the same work, by hand, with a spend the person approves before it starts.

| # | Success criterion | Verification |
|---|-------------------|--------------|
| SC-1 | One command runs one arm on one task and writes a result file; another command builds the report from result files | Test with a stub CLI |
| SC-2 | The hidden tests are not in the delivering session's workspace, nor in the plugin copy it loads | Test with a stub CLI that lists both |
| SC-3 | The runner stops at the maximum spend and marks the report partial | Test with a stub CLI that reports costs |
| SC-4 | The cost-estimate command works on a fixture log and gives a figure per stage | Test with a fixture |
| SC-5 | No test and no agent of this delivery calls a model | Inspection: the CLI command is injected in every test |

After delivery a person approves the estimate, runs the pilot (3 tasks, 1 run per arm), approves again, runs the baseline and commits the reports. Items that depend on this one stay on hold until the baseline report exists.

### 1.3 Assumptions

- Accepted: a prompt that fixes the tested interface (module, function names, inputs, errors) routes the workflow arm to SDD, which finishes in one tick. Only the pilot can falsify this.
- Accepted: plain `claude -p` and the workflow can both deliver a task from the same prompt text.
- Validated: the headless CLI reports cost, usage per model and turns in its final result, and accepts a per-run budget (official CLI reference; flags present in `claude --help`).
- Validated: the plugin's agents pin their own models in their frontmatter (`opus` or `sonnet`).

## 2. Framing

### 2.1 Constraints

- **Hard:** the benchmark is never part of the gate or of lint beyond its own offline self-test.
- **Hard:** every harness file lives under `bench/`; outside it only `README.md`, `CLAUDE.md` and `scripts/lint_plugin.py` change.
- **Hard:** results and reports hold no absolute path, host name, token or environment value. A person commits them, outside the loop's privacy check, so the harness guarantees it.
- **Hard:** authentication comes only from the environment of the person who runs it.
- **Hard:** `agentic-backlog.yaml` and the plugin version do not change.
- **Soft:** Python tasks use `unittest`, JavaScript tasks use `node --test`; no third-party package.

### 2.2 NFRs

- The offline self-test runs in under 60 seconds and needs no network.
- A run can exceed its budget by the response in progress when the budget is reached; the README states this overshoot.
- Every run is listed in the report, failed and invalid ones included.

### 2.3 Glossary

| Term | Meaning |
|------|---------|
| Arm | A way of delivering: CLI flags, entry prompt, where the deliverable ends up, and (when it loads the plugin) the git ref of the plugin |
| Task | A start state, a prompt, hidden acceptance tests and a reference solution |
| Run | One arm on one task, one time |
| Accepted | The run ended with a deliverable and every hidden test passes on it |
| Seeded diff | A finished diff with a known defect named in a manifest, or a clean diff used to count false positives |
| Caught | A review finding that matches a manifest line mechanically (file and line range) |
| Contaminated | A run whose session named a path of the harness; its figures are not counted |

### 2.4 Non-goals

- No automatic schedule, no CI job, no gate step.
- No sandbox: the harness cannot stop a session from reading files, it only detects it.
- No language beyond Python and JavaScript.
- No statistics beyond counts, sums, medians and ranges.
- No decision is applied automatically; the report states the rule's verdict and a person decides.

### 2.5 Conventions

- Python standard library only; parses as Python 3.8.
- Repository content in English.
- Defensive baseline: `${CLAUDE_PLUGIN_ROOT}/references/defensive-programming.md`.
- Tests never spend: they run a stub in place of the CLI.

## 3. Architecture Runway

| # | Decision | Choice | Rationale | Discarded alternatives |
|---|----------|--------|-----------|------------------------|
| A-1 | Code | One entry script `bench/bench.py` with subcommands | One place to document and to self-test | Shell scripts; a script per command |
| A-2 | Task layout | `bench/tasks/<id>/`: `task.json`, `prompt.md`, `start/`, `hidden/`, `reference/` | A free check can run the hidden tests on `start/` (must fail) and `reference/` (must pass) | One archive per task; fixtures built by shell script |
| A-3 | Workspace | A new temporary directory, `start/` copied and committed on `main`, same test command for every arm | Same conditions for every arm | Worktrees of this repository (would expose `bench/`) |
| A-4 | Plugin copy | `git archive <ref>` into a temporary directory, without `bench/`, `odd/` and `evals/` | The working tree is never loaded and the harness is not reachable from the plugin root | Pointing `--plugin-dir` at the checkout |
| A-5 | Hidden tests | Copied into the workspace only after the delivering process has exited; run there on the deliverable | SC-2 | Tests present but ignored |
| A-6 | Deliverable location | Arm data: the workspace's `HEAD` and files, or the branch named in the workspace's `.agentic-backlog/state.json` | A tick ends on the default branch, so `main` does not hold the workflow's code | Always testing `main` |
| A-7 | Contamination | Output in `stream-json`; a session that names the harness directory makes the run invalid | Without a sandbox, detection is what is possible | Trusting the workspace layout alone |
| A-8 | Result file | One JSON per run with a `version` field, under `bench/results/`, ignored by `bench/.gitignore`; reports committed under `bench/reports/` | Reports are the record; raw runs stay local | One append-only log |
| A-9 | Privacy of outputs | Fields are an allow list; paths relative; model names must match a fixed pattern; free text is not stored | Guarantees the hard constraint by construction | Scrubbing text afterwards |
| A-10 | Spend control | `--max-spend` is mandatory; each run gets `--max-budget-usd` = min(per-run limit, what is left); a run that reports no cost is charged its whole budget | The bound holds when a run is killed | Checking the total only after runs |
| A-11 | CLI command | Injected (option with default `claude`), so tests use a stub | SC-5 | Mocking inside the process |
| A-12 | Workflow arm entry | One `agentic-backlog` tick on a one-item file backlog in the workspace, with no remote | Runs the gate and records fix passes | Invoking `agentic-spec` directly (skips the gate) |
| A-13 | Same model | The same `--model` for the main thread in every arm; agents keep their pinned models; `modelUsage` is recorded | Pinned models are part of the workflow being measured | Overriding agent models |
| A-14 | Permissions | The same permission setting for every arm, kept in the arm file; skipping permissions is never a default | Unattended Bash runs without a sandbox; the README states the risk | A setting per arm |

**Deferred areas:** seeded-diff manifest format (O-06); report layout beyond the SC-1 table (O-05).

### 3.1 Decision Validation Table

| Decision | How it is falsified | When |
|----------|---------------------|------|
| A-4, A-7, A-5 | Self-test with a stub that reads the workspace and the plugin copy and names the harness path | O-01 |
| A-6, A-10, A-11 | Self-test with a stub that leaves work on a branch, reports costs, and exits without a result | O-01 |
| A-12 (slash entry runs, routes SDD, finishes in one tick) | First pilot run | Pilot |
| A-12/A-13 (whether `--bare` keeps the plugin's skills and agents; which isolation flags work with a login) | First pilot run; the flags are arm data | Pilot |
| A-14 (the permission setting lets the tick run unattended) | First pilot run | Pilot |

## 4. Outcome Backlog

| ID | Outcome | Acceptance (one line) | Depends on | Status | Risk |
|----|---------|-----------------------|------------|--------|------|
| O-01 | One command runs one arm on one sample task with a stub CLI and another writes a report (split into O-08, O-09, O-10) | Superseded by the three rows below | — | dropped | High |
| O-08 | One command runs one arm once on one sample task with an injected CLI and another builds a report | Result and report hold only allowed fields and no absolute path; no hidden test in workspace or plugin copy; hidden tests decide `accepted` after the session exits; missing `--max-spend` or unknown task fails before the CLI starts; lint runs the self-test and a harness that copies the tests early fails it | — | delivered | High |
| O-09 | One command runs an arm several times within the approved maximum | Each run gets min(per-run limit, what is left); the runner stops at `--max-spend` and the report is marked partial; a run without a cost is charged its whole budget and listed | O-08 | delivered | Medium |
| O-10 | A run counts only when it stayed away from the harness, scored on the delivered code | A session naming the harness directory is contaminated and not counted; work on the branch named in `state.json` is what is tested; a missing state or branch is "no deliverable" | O-08 | delivered | Medium |
| O-02 | The three arms are data and produce the right command line | `plain`, `current`, `variant` build the expected argv and environment; a ref that does not exist fails before spending; route and end state of a workflow run are recorded, a route other than a finished SDD unit in its own class | O-09, O-10 | delivered | High |
| O-03 | The three pilot tasks (small, medium, contract) | A free check shows hidden tests fail on `start/` and pass on `reference/` for both languages; without `node` it prints a fixed skip line | O-08 | delivered | Medium |
| O-04 | Cost estimate from the usage log before spending | With a fixture log, a figure per stage, the number of units behind it and the range; `bench.py estimate` prints it, and `run` without a maximum names that command | O-09 | delivered | Medium |
| O-05 | Full report and decision rule | Per arm: hidden tests passed, cost per accepted task, wall time, fix passes, every run; the fixed rule gives keep or reject, and says so when data is missing | O-02, pilot | pending | Medium |
| O-06 | Seeded diffs and clean diffs through review | At least one defect per review pass, two weakened tests and clean diffs; caught and false positives counted from manifest matches | O-02, pilot | pending | Medium |
| O-07 | The other seven tasks | 10 tasks in total (4 small, 4 medium, 2 contract or security), each passing the free check | O-03, pilot | pending | Low |
| O-11 | The pilot's runs can be diagnosed, and the workflow arm finds its base | `run --keep-run-folder` leaves the run folder and prints its path; the workspace of an arm with `entry` has `origin/main` and `origin/HEAD` with no remote | O-02 | delivered | High |

O-08, O-09, O-10, O-02 to O-04 and O-11 make the pilot runnable. O-05 to O-07 rest on arm settings that only the pilot verifies. They depend on the pilot: a run that the person starts and pays, then a note of its result here.

### 4.1 Requirements Traceability

| Requirement of the item | Covered by |
|-------------------------|------------|
| Run by hand, never in the gate | §2.1, O-08 |
| 10 tasks, at least two languages, hidden tests | O-03, O-07, A-2, A-5 |
| Seeded diffs, weakened tests, clean diffs | O-06 |
| Three arms, same model, max_parallel 1, 3 runs per task and arm | O-02, A-13; runs per arm is a runner option (O-09) |
| Report contents, plugin version, models, date | A-8, O-05 |
| Estimate first, person approves; pilot then baseline | O-04, §1.2 |
| Runner asks maximum spend and stops | A-10, O-09 |
| Decision rule fixed | O-05, O-06 |
| Success criteria 1–4 | SC-1 to SC-4 |

## 5. Learnings Log

| Date | Outcome | Learning | Map change |
|------|---------|----------|------------|
| 2026-12-27 | O-01 | The skeleton needs at least 10 criteria, over the card limit | Split into O-08, O-09, O-10. A-4, A-5 and A-11 are checked in O-08; A-10 in O-09; A-6 and A-7 in O-10 |
| 2026-12-27 | O-08 | Notes for later cards: a run ending `budget` below the per-run limit was cut by the total (O-09 lists it, it does not count against its arm); cost per accepted task divides the cost of every run by the accepted count (O-05); an installed plugin copy may also hold `bench/`, so contamination must match hidden-test paths and names (O-10) | none |
| 2026-12-27 | O-08 | The harness self-test adds about 27 s to every lint run, so later cases must stay cheap; an interrupted run leaves no result file (O-09 decides how to charge it) | none |
| 2026-12-27 | O-09 | `--max-spend` bounds one command, not the whole pilot; a failed session is charged at least its budget; the self-test now takes about 45 s of its 60 | Open questions 5 and 6 |
| 2026-12-27 | O-10 | Contamination markers have no left boundary, so a session's own file with a hidden-test name counts: task ids and hidden-test names must be distinctive and absent from `prompt.md` and `start/` (O-03). Every arm file needs `deliverable`; the workflow arm uses `state-branch` (O-02). The check is tested with the stub only: the pilot's first real streams must be read for false `contaminated` (O-04). A session that replaces its stream with a named pipe would hang the harness | none |
| 2026-12-27 | O-02 | Check at the pilot (O-04 and the first real run): `dontAsk` may deny writes under `.git`, which the first tick needs for `.git/info/exclude`; the quality gate compares with `origin/<default>`, which a workspace without a remote lacks; tools outside the allow list (task tracking, tool search) are denied; `plain` must load no plugin; a login set in user settings is not read. O-03: no `.claude/` in `start/`. A finished SDD unit is `SDD` with `in-review`; naming the other route classes is O-05 | none |
| 2026-12-27 | O-03 | The self-test takes 51 s of 60, and O-07 adds seven tasks to `check-shipped` (about 1 s each with `node --test`): O-07 needs a cheaper shipped-task check or a higher limit. Whether the three pilot tasks tell the arms apart is known only after the pilot | O-07: self-test time budget |
| 2026-12-27 | O-04 | The self-test takes 57 s of 60: the next case needs a faster suite (cases in parallel) or a higher limit. The usage log holds one or two SDD units per stage, so the estimate is an order of magnitude; `fix-pass` has no data | O-05 to O-07: self-test time budget, in the refine after the pilot |


## 6. Decision Log

| ID | Phase | Question | Decision | Source | Rationale / advisor notes |
|----|-------|----------|----------|--------|---------------------------|
| D-1 | 1 | What is accepted as framing and constraints? | §1 and §2 | from-input | Item text and map constraints |
| D-2 | 1 | "Same model" against agents that pin models | A-13 | advisor-reviewed | Contradiction resolved; agent frontmatter checked |
| D-3 | 2 | Runway, including the workflow arm | A-1 to A-14 | advisor-reviewed | Added: deliverable branch from state, route classes, mandatory maximum in O-01, output allow list |
| D-4 | 2 | Test runners | `unittest`, `node --test` | from-evidence | No third-party test package is assumed |
| D-5 | 3 | Outcomes and order | §4 | advisor-reviewed | Export, late copy and contamination check moved into O-01; spend cap no longer follows real arms |
| D-6 | deliver/O-01 | Split the walking skeleton? | O-08, O-09, O-10; self-test in `bench/selftest.py` | advisor-reviewed | The dependencies of O-02 keep any real arm behind the spend cap and the contamination check |
| D-7 | deliver/O-08 | Does `accepted` need a finished session? (card J-4) | Yes: `end: finished` and every hidden test | advisor-reviewed | A run cut by its budget has a truncated cost and would make its arm look cheaper |
| D-8 | deliver/O-08 | Gate 1: card approved? | Yes, with J-4 decided, extra self-test cases allowed and the Ctrl-C rule dropped | advisor-reviewed | Edits applied by the deliver thread, not a new outcome-agent launch, to save cost |
| D-9 | deliver/O-09 | How does `report` learn that a batch was cut or a run interrupted? (card J-1) | A batch record `<batch>.batch` next to the result files, written before each session | advisor-reviewed | A harness that dies still leaves its run listed and charged; the result format does not change |
| D-10 | deliver/O-09 | Gate 1: card approved? | Yes, with the partial rule testable on both halves and the report lines tightened | advisor-reviewed | Edits applied by the deliver thread to save cost |
| D-11 | deliver/O-10 | Does a clean run without a deliverable count? | Yes, as not accepted | advisor-reviewed | Delivering nothing is a result of the arm; leaving it out would hide the workflow arm's failures |
| D-12 | deliver/O-10 | Gate 1: is the card approved? | Approved with edits: a test for J-6, A-9, J-4, each rule of 5.3 and contaminated-wins; a `clean` row with the run's workspace path | advisor-reviewed | The workspace is a system temporary folder, outside the harness directory, so its path is no marker |
| D-13 | deliver/O-02 | Which permission setting do the arms share (A-14)? | `dontAsk` with an explicit allow list that includes `Bash`; no bypass flag, no opt-in to skip | advisor-reviewed | Unattended Bash without a sandbox, as A-14 states; no real session before the person approves a spend |
| D-14 | deliver/O-02 | How are the arms isolated from the person's setup? | `--setting-sources project --strict-mcp-config` | advisor-reviewed | `--bare` skips plugin hooks; `--safe-mode` disables skills and agents |
| D-15 | deliver/O-02 | Gate 1: is the card approved? | Approved with edits: AC-5 through `run`, model `claude-sonnet-5-6`, route classes deferred to O-05, a test for the read order | advisor-reviewed | Flags checked in `claude --help` 2.1.358; combined behaviour only at the pilot |
| D-16 | deliver/O-03 | Does `run` refuse a `node` task without `node`? | Yes, before the CLI starts, for `node` only | advisor-reviewed | A run whose tests cannot start would be recorded as a failed delivery and paid for |
| D-17 | deliver/O-03 | What is the contract task? | `pilot-holds`, a Python class with state, time and declared errors | advisor-reviewed | Many small stated rules; a security task can come with O-07 |
| D-18 | deliver/O-03 | Gate 1: is the card approved? | Approved with edits: `check-shipped` requires `node` when the machine has it, tagged invariant, static rules first | advisor-reviewed | The self-test PATH hides `node`; both test-file names were run by `unittest` and `node --test` |
| D-19 | deliver/O-04 | How does the estimate come before the maximum? | A separate `estimate` command; `run` without `--max-spend` refuses and names it. The O-04 row is reworded at close | advisor-reviewed | `--max-spend` is mandatory (A-10) and nothing is asked |
| D-20 | deliver/O-04 | Which log lines count? | SDD stage lines and the coordinator lines of their ticks | advisor-reviewed | The expected route of the workflow arm; a stage without data is shown as such |
| D-21 | deliver/O-04 | How do prices arrive? | Repeated `--price` options; a model without one gives `no price` | advisor-reviewed | No file format; token figures stay useful |
| D-22 | deliver/O-04 | Gate 1: is the card approved? | Approved with edits: the committed usage fixture must be accepted, only the keys read are required, no `push-pr` row, the sums say how many stages they cover | advisor-reviewed | A hand-written fixture would only prove the card's reading of the format |
| D-23 | deliver/O-04 | Gate 2: may O-05 to O-07 start now? | No: they depend on the pilot, which the person runs | advisor-reviewed | The map already says they rest on settings that only the pilot verifies |
| D-24 | refine | What must be in place before the pilot spends? | O-11: keep the run folder on request, and an `origin/main` tracking ref in the workflow arm's workspace | advisor-reviewed | The harness deleted the session stream; the quality gate compares with `origin/<default>`, which a workspace without a remote lacks |

## 7. Open Questions for the Requester

| # | Question | Assumption adopted | Impact if wrong |
|---|----------|--------------------|-----------------|
| 1 | What are the model prices for the estimate? The usage log has tokens and command cost, not model dollars | The person passes prices to the estimate command | The estimate is in tokens only |
| 2 | The `plain` arm has no history in the usage log | The estimate marks it as without data and uses a person-given figure per run | The first approval rests on a rough figure |
| 3 | Is unattended Bash without a sandbox acceptable for pilot and baseline runs? | Yes, with fixture tasks only and no skip-permissions default | The runs need a container |
| 4 | Is the variant's content fixed now? | No: it is a git ref the person names at run time | The arm file needs another form |
| 5 | Who owns one approved maximum across the pilot's nine commands? | The person divides it among the commands | The pilot can exceed the approved total |
| 6 | Should a run below a minimum budget not start? | No floor | A few cents are spent on a run that cannot finish |
| 7 | Which main-thread model should the arms use? | `claude-sonnet-5-6`, the model the project gate pins | The pilot cost and result hold for that model only; change `args` in the three arm files before the pilot |
