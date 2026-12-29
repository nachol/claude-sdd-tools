# Outcome Map — Benchmark for workflow changes

- **Slug:** P300-bench
- **Created:** 2026-12-27
- **Last refined:** 2026-12-28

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

- Accepted: a prompt that fixes the tested interface (module, function names, inputs, errors) routes the workflow arm to SDD, which finishes in one tick. A probe on `pilot-spans` (2026-12-27) did not falsify it; the other two tasks can.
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

**Deferred areas:** seeded-diff manifest format (O-13); report layout beyond the SC-1 table (O-05, delivered).

### 3.1 Decision Validation Table

| Decision | How it is falsified | When |
|----------|---------------------|------|
| A-4, A-7, A-5 | Self-test with a stub that reads the workspace and the plugin copy and names the harness path | O-01 |
| A-6, A-10, A-11 | Self-test with a stub that leaves work on a branch, reports costs, and exits without a result | O-01 |
| A-12 (slash entry runs, routes SDD, finishes in one tick) | Probe on `pilot-spans`, 2026-12-27: held (SDD, one tick). The other tasks: the pilot | Probe |
| A-12/A-13 (whether `--bare` keeps the plugin's skills and agents; which isolation flags work with a login) | Probe on `pilot-spans`, 2026-12-27: the shipped flags ran the skills and the agents with a login from the environment; `--bare` was discarded (D-14) | Probe |
| A-14 (the permission setting lets the tick run unattended) | Probe on `pilot-spans`, 2026-12-27: held, no denied call | Probe |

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
| O-05 | Full report and decision rule | Per arm: hidden tests passed, cost per accepted task, wall time, fix passes, every run; the fixed rule gives keep or reject, and says so when data is missing | O-02, O-12 | delivered | Medium |
| O-06 | Seeded diffs and clean diffs through review (split into O-13, O-14) | At least one defect per review pass, two weakened tests and clean diffs; caught and false positives counted from manifest matches | O-02, O-12 | dropped | Medium |
| O-13 | Each arm reviews a finished diff whose defects a manifest names, and the report shows per arm how many seeded bugs were caught and how many false positives it reported | A diff with manifest lines, reviewed through the stub, records the lines it caught and its false positives from `finding:` lines matched by file and line range, with no finding text stored; the report has a `Reviews` section with `Seeded caught` and `False positives` per arm; an invalid diff folder is refused before the CLI starts and an invalid review figure by `report`; `bench/diffs/` ships one defect per review pass, two weakened tests and clean diffs, every manifest line on a changed line | O-02, O-05, O-12 | delivered | Medium |
| O-14 | `verdict` judges the `variant` arm with the rule the item fixes before any run | `keep` only when, on the printed figures, the variant's cost per accepted task is at least 20% below `current`'s, it passes not fewer hidden tests, and it misses no seeded bug that `current` catches in at least 2 of 3 runs; `reject` when one fails; `no data (<reason>)` names the first condition it cannot evaluate (fewer than 3 counted runs, no seeded data, a missing figure); `current` is never judged; it replaces O-05 5.3 and the README's Decision rule. The 2-of-3 condition reads the `seeded_caught` id lists of the counted review results of O-13, grouped by (`task` the diff id, line id) | O-05, O-13 | delivered | Medium |
| O-07 | The other seven tasks | 10 tasks in total (4 small, 4 medium, 2 contract or security), each passing the free check | O-03, O-12 | delivered | Low |
| O-11 | The pilot's runs can be diagnosed, and the workflow arm finds its base | `run --keep-run-folder` leaves the run folder and prints its path; the workspace of an arm with `entry` has `origin/main` and `origin/HEAD` with no remote | O-02 | delivered | High |
| O-12 | Lint stays fast while the self-test grows | The self-test runs its cases side by side, at most four at a time: every case and the mutant take under 25 s on the delivery machine, a measurement and not a check inside the suite (57 s before), and print the same lines in the same order; a failing or a hanging case is still reported by name, and the cases can still be asked for one after another | O-08 | delivered | Medium |

O-08, O-09, O-10, O-02 to O-04 and O-11 make the pilot runnable: a probe on one task (2026-12-27) showed that the arms start and that the workflow arm finishes a tick. O-12 gives the self-test room for the cases of O-05 to O-07, O-13 and O-14. They are built now; what they produce is used after the pilot and the baseline that the person runs (§1.2). O-13 and O-14 are the two halves of O-06: the review of seeded diffs, then the fixed rule of the item.

### 4.1 Requirements Traceability

| Requirement of the item | Covered by |
|-------------------------|------------|
| Run by hand, never in the gate | §2.1, O-08 |
| 10 tasks, at least two languages, hidden tests | O-03, O-07, A-2, A-5 |
| Seeded diffs, weakened tests, clean diffs | O-13 |
| Three arms, same model, max_parallel 1, 3 runs per task and arm | O-02, A-13; runs per arm is a runner option (O-09) |
| Report contents, plugin version, models, date | A-8, O-05 |
| Estimate first, person approves; pilot then baseline | O-04, §1.2 |
| Runner asks maximum spend and stops | A-10, O-09 |
| Decision rule fixed | O-05, O-14 |
| Success criteria 1–4 | SC-1 to SC-4 |
| Self-test inside its time limit (§2.2) | O-12 |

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
| 2026-12-28 | probe | A probe with the `plain` and `current` arms on `pilot-spans` (one run each, folders kept) ended accepted and clean. `current` routed to SDD and finished one tick on `agent/BENCH-1`: `.git/info/exclude` was written under `dontAsk`, tool search was allowed and the gate compared with `origin/main` (O-11), which corrects two points of the O-02 learning. The session also saw the GitHub login of the person (`gh auth status`). Not probed: `pilot-ledger`, `pilot-holds` and `variant`. The estimate from the usage log was far above what the run cost | O-05 to O-07 no longer depend on the pilot |
| 2026-12-28 | O-11 | The self-test takes 57 s of 60 for 107 cases, and no case dominates (93 under 1 s, the longest 4.6 s) on less than one core on average: the time is process start-up, paid one case at a time. Running the cases side by side needs care: two cases start the harness with `preexec_fn`, and one changes the working folder and the output streams of the test process. README still says that no real run was made | O-12 added; O-05 to O-07 depend on it |
| 2026-12-27 | O-04 | The self-test takes 57 s of 60: the next case needs a faster suite (cases in parallel) or a higher limit. The usage log holds one or two SDD units per stage, so the estimate is an order of magnitude; `fix-pass` has no data | O-05 to O-07: self-test time budget, in the refine after the pilot |
| 2026-12-28 | O-12 | The cases run side by side, four at a time: the suite takes 24 s for 121 results (57 s before) and 69 s with `--jobs 1`, with the same lines. The pool is bound by work, not by start-up, so on a machine with more CPUs the next lever is the job bound, which is four in this map and in README; the margin is thin under the 25 s figure and wide under the NFR. Seven review findings were about signals: the start of a child, the start of a harness and the cleanup each had a window that lost a process, and SIGKILL at once leaves the session of a harness behind. Each fix has a case that fails without it | none. O-05 to O-07 can start; a job bound above four is left to a later refine |
| 2026-12-28 | O-05 | A verdict on raw float quotients gave two arms with the same printed cost opposite verdicts: a rule compares the figures the report prints (two decimals here). The report has an Arms section (Runs, Accepted, Hidden tests, Cost per accepted, Wall, Fix passes, Routes, Verdict) and a fixed rule whose reference arm is `current`; a class is `<route>/<unit_status>`, which closes the deferral of D-15. A red case that asserts a whole table row pulled Step 3's rule into Step 2, and a red run stops at its first failure, so a defect further down a test showed only later. A deferral that lived in the O-02 row, its card and D-15 was missed by the card writer until Scoped Review. The suite takes 25.7 s for 130 cases: past the 25 s figure of O-12, well under the limit of NFR 2.2. Read at the pilot: that the usage log of a workflow arm's workspace holds `fix-pass` lines when a fix pass runs (the stub simulates it; this repository's own log had none, O-04) | none. O-06 can add its review figures to the figures `verdict` reads; a deferral is written into the row of the outcome that takes it |
| 2026-12-28 | O-06 | O-06 needed 8 acceptance criteria and 5 steps (limits 7 and 5): the review of seeded diffs and the rule that reads its figures are two outcomes. The item fixes the decision rule with three conditions (at least 20% below the cost per accepted task of the current workflow, not fewer hidden tests, no seeded bug missed that it catches in at least 2 of 3 runs); the map carried none of them, and O-05 delivered a rule on cost alone. A review pass is one of the six passes of `review-agent`; a weakened test is what the gate's step 2.2 counts (a deleted test file, a dropped assertion count, an added skip marker), and its manifest line must be an added or replaced line | Split into O-13 (the review of seeded diffs and its figures) and O-14 (the rule of the item, which replaces O-05 5.3). Traceability: the seeded diffs move to O-13, the fixed rule to O-14 |
| 2026-12-29 | O-13 | A review run that ends on its budget, times out or slips from the finding format is "not reviewed": one such counted run would blank its arm's figure cells forever, so the figures are computed over the reviewed counted runs and the row names the rest. The review found the diff folder is a trust boundary: a diff must not run git filters (`after/.git` + `.gitattributes`) or read files outside its tree (symlinks), so `load_diff` refuses git metadata and links before anything starts; the harness's own matcher is quadratic on many identical lines (a 4096-line cap) and a per-line range expansion is a multi-gigabyte dict (match against the ranges). An unreadable diff file must become `BenchError`, never a traceback with a path. A red phase must not write data the card assigns to a later step (the shipped arm files were reverted). A fix pass that changes the contract needs the stale test expectations aligned first. Every review result stores its sorted `seeded_caught` ids, so O-14 can judge the 2-of-3 rule per seeded bug | none. O-14 reads the per-run `seeded_caught` lists |
| 2026-12-29 | O-14 | The rule of the item replaces the cost-only verdict of O-05: `current` is never judged (its Verdict cell is `baseline`), every other arm is `n/a`, and `variant` is judged by the three conditions in the item's order, the first non-pass wins and `reject` only when every earlier condition holds; the report prints only the verdict text (the item: the sample is small, so no claim beyond the rule). The 2-of-3 condition needs the 3-run sample of both arms per seeded diff: a counted run that was not reviewed (`seeded_caught` null) makes the sample incomplete, and the diff is `no data (a seeded review figure is missing)` — never a `reject` and never a constraint, for both arms, because the rule must not claim more than the item's. The reviewed cell `_cost_cell = Decimal("%.2f" % v)` is exactly the figure the report prints: a quantize-half-even cell judged `0.40` next to a printed `0.41` for a non-dyadic half-cent cost, the D-40 bug family again. A stale docstring in a test oracle outlived a fix pass and was caught only by the docs contract sweep | none. O-07 depends on O-03, O-12 |
| 2026-12-29 | O-07 | A Python task module named like a standard-library module is unusable: `pilot-token` as `token.py` shadowed stdlib `token`, and the fixed `python3 -B -m unittest {file}` failed at import (`from token import EXACT_TOKEN_TYPES`), so no hidden test could run; the module became `signing.py` (E-1). The composition (4/4/2, 7 Python / 3 JavaScript) is pinned by the `shipped-tasks` self-test case, not by a `task.json` size field, because `load_task`'s key set is fixed by O-03. `load_task` requires the `hidden/` files to exist, so the acceptance cases stay red until test-agent writes them — the red phase and the implement step interleave. The seven tasks add about 10 s to the suite (32.1 → ~42 measured 32.3), and the README's shipped-set statements were the only drift | none. All outcomes of the map are delivered |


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
| D-25 | refine | May O-05 to O-07 start before the pilot? | Yes: `pilot` leaves their dependencies. A probe on one task verified the arm settings | self-decided | The advisor answered the brief without this item. The person read the recommendation and then started the loop. What the probe did not show is in the Learnings Log |
| D-26 | refine | What is done about the self-test time, 57 s of 60? | O-12 runs the cases side by side, at most four at a time, before O-05. The NFR and the lint limit stay | advisor-reviewed | Confirmed: a higher limit is paid back at every lint run, and folding the runner into O-05 would make a red gate ambiguous. Added by the advisor: 25 s is a measurement (median of three runs), never a check inside the suite; `preexec_fn` goes, as it can hang a threaded parent; the case that changes the working folder runs outside the pool |
| D-27 | refine | Does the estimate change after the probe? | No. For a small task its workflow figure is read as an upper figure (open question 2) | self-decided | The advisor answered the brief without this item. Its units are this repository's, which are larger than the benchmark tasks |
| D-28 | deliver/O-12 | Gate 1: is the card approved? | Approved with edits: a `--jobs 2` bound and the in-process rule in the tests; silent children reported `exit <code>`; the exact ceiling line; a signal blocked while a child is started and recorded (J-9); pass needs the `ok` line | self-decided | Advisor unavailable. The edits were applied by the deliver thread, to save a launch. The spawn window would have let a child outlive an interrupted run |
| D-29 | deliver/O-12 | Red phase: AC-6's second scenario could not detect a missing J-9 | The test was strengthened: the run sends itself SIGTERM inside its first start of a case child, before that start returns to the pool | self-decided | Advisor unavailable. A fake that signals the run once it has started almost never lands in the window, so a pool without J-9 would have passed |
| D-30 | deliver/O-12 | Step 2: its Done-when asked for both whole-suite runs to exit 0, which `parallel-hang` cannot before Step 3 | The lines are compared at Step 2 and the exit at Step 3. Also fixed at Step 2: the test's sleep script was born with a syntax error (one escape); the pool clears the signal mask its children inherit (J-10); the pool's `finally` stops every child on any exit | self-decided | Advisor unavailable. Found by implement-agent and by the deliver thread while verifying Step 2 |
| D-31 | deliver/O-12 | Escalation E-1: Step 3 cannot pass, because Step 1 resets SIGINT to `SIG_DFL` in every process, a case child included, so the pool's SIGINT ends the child before its cleanup | Adjust: SIGINT is reset to Python's own handler; SIGHUP and SIGTERM stay `SIG_DFL`. The harness under test still gets `SIG_DFL`, as a caught disposition does not survive exec | self-decided | Advisor unavailable. J-6 and J-7 contradicted each other; found by implement-agent at Step 3. A deviation from the card |
| D-32 | deliver/O-12 | Scoped Review, findings 1, 3 and 7: a second signal in the cleanup, a signal in the start of the harness, a removed working folder | Fixed with no contract change: the cleanup of `run_cases` and the start of the harness in `Case.call` run with the signals blocked or noted; a child is started without `cwd` | from-evidence | Reproduced by review-agent. Each fix has a case that fails without it (one mutant per fix) |
| D-33 | deliver/O-12 | Escalation E-2: Scoped Review findings 2, 5 and 6 change the card (J-4, J-6) | Adjust, as deviations: a case that skips passes and keeps its line; SIGHUP ends a pooled run with 129; `FAILED exit <code>` is followed by the last line of the child's stderr | self-decided | Advisor unavailable. Without them a suite run as root reports its skipped cases as failed, a hang-up leaves children behind, and a silent child has no cause |
| D-34 | deliver/O-12 | Scoped Review finding 4 and the ceiling: SIGKILL at once ends a harness that runs a session of its own, and leaves that session behind | Every process the self-test ends is asked to stop first: `_end` (J-11) sends SIGTERM or SIGINT, waits `CHILD_GRACE_S`, then SIGKILL. The Step 3 snippet of the card is superseded | self-decided | Advisor unavailable. Two cases fail with SIGKILL at once (`parallel-hang`, `interrupted-start`) |
| D-35 | deliver/O-12 | Docs sweep: the note of D-26 says that the case which changes the working folder runs outside the pool; the card sends every case to the pool | No case is special-cased: a case has its own interpreter, so `os.chdir` and the redirected streams of one case touch no other. The note of D-26 is superseded; its decision stands | from-evidence | The whole suite passes pooled. The card had cited D-26 for this rule since Gate 1 without a row of its own |
| D-36 | deliver/O-12 | Gate 2: do the learnings of O-12 change the backlog? | No. The refine note left by the last unit (the self-test at 58 s of 60) is answered by O-12. No outcome is unnecessary, too big or reordered; a job bound above four is left to a later refine | self-decided | Advisor unavailable. O-05, O-06 and O-07 have their dependencies now |
| D-37 | deliver/O-12 | Gate step 3 FAIL: (1) `Case.call` over `BENCH_TIMEOUT_S` still SIGKILLed at once, leaving the session of a harness that owns one; (2) `_end` waited for the leader only, so a member that ignored the signal outlived it | Applied by the loop thread, not by fix agents, to save two launches: the ceiling stops the harness with `_end(process, SIGTERM)`, and `_end` SIGKILLs the group after the leader. One case per fix, each red without it. The gate re-judges | self-decided | Advisor unavailable. Both changes follow J-11 as the card already stated it; the card said one thing and the snippet of Step 3 another |
| D-38 | deliver/O-12 | Gate step 3 (second pass) FAIL: a SIGINT that lands right after `Case.call` restores the handlers of its start window raised out of the call with the harness alive; six artifact notes | The restore, the noted signal and the wait are one guarded block, `_end` blocks the signals while it ends a group, and case `call-restore-window` fails without the guard; the six notes are fixed. Applied by the loop thread after the person approved a third gate pass | self-decided | Advisor unavailable |
| D-39 | deliver/O-05 | Gate 1: is the card approved? | Approved: 6 acceptance criteria (AC-3, AC-5 failure paths), 3 steps, 6 defensive blocks; the fixed rule's reference arm is `current` (J-4, options (a)-(c) in the card); the report tail gains an Arms section. Self-check passed; the advisor did not review (declined), the loop thread verified the card against the code | self-decided | Advisor unavailable |
| D-40 | deliver/O-05 | Scoped Review: `verdict` compared raw float quotients (equal cells got `keep` and `reject`); `fix_passes` had no upper bound (a result file with two huge counts broke `report` with a traceback); the Wall median rounded half-even at an exact tie; and the route classes that O-02 deferred to O-05 (D-15) were not in the card | `verdict` compares the two-decimal cells the report prints; `fix_passes` is bounded by `USAGE_MAX_BYTES`; the Wall median rounds half up as O-04 does; each fix gets a case that fails without it. The route classes join O-05 as AC-7 and Step 4: a class is `<route>/<unit_status>`, named per arm in a `Routes` cell. The card edits were applied by the deliver thread. In the fix pass, implement-agent was blocked by a defect in test-agent's `verdict-table` (a duplicated keyword in its setup, which the red run never reached); the deliver thread fixed that one line | self-decided | Advisor unavailable |
| D-41 | deliver/O-05 | Gate 2: do the learnings of O-05 change the backlog? | No. The route classes deferred from O-02 were delivered in O-05; no outcome is unnecessary, too big or reordered. The suite at 25.7 s of 60 leaves room for O-07's seven tasks. A reading is left for the pilot: the `fix-pass` lines of a workflow arm's workspace usage log | self-decided | Advisor unavailable |
| D-42 | deliver/O-06 | Card stage: outcome-agent returned SPLIT_PROPOSED (8 criteria, 5 steps); approve the two-way split — the review of seeded diffs first, then the rule of the item? | Yes. O-06 is dropped and split into O-13 (each arm reviews a finished diff whose defects a manifest names; `Seeded caught` and `False positives` per arm) and O-14 (`verdict` judges the `variant` arm with the item's three conditions and replaces O-05 5.3). IDs follow the rule of `/odd-deliver`, as O-01 did (O-08 to O-10): the original is `dropped`, the sub-outcomes take the next free IDs | self-decided | Advisor unavailable in the deliver thread (it returned no review). outcome-agent's own consultation agreed with the split and added that the manifest line of a weakened test must be an added or replaced line |
| D-43 | deliver/O-13 | Gate 1: is the card approved? | Approved with five corrections. The figures of the `Reviews` section are computed over the reviewed counted runs and the row names the counted runs that were not reviewed: one such run (budget, timeout or a slip from the format) would otherwise blank its arm's figures for good, since its result stays in the results folder. `read_findings` splits the final message with `str.splitlines()`, caps a line number at 9 digits (`int()` raises past 4300 digits, after the session was paid), refuses `finding: none` next to a finding and a path that starts or ends with whitespace. Every file of a diff is at most `DIFF_MAX_BYTES`. `changed_lines` uses `autojunk=False` and `splitlines()`. The sample diff has two changed lines. The card then has 7 acceptance criteria (AC-3, AC-4, AC-6 failure paths), 4 steps and 9 new cases. Self-check passed; the advisor did not review, the deliver thread verified the card against the code: the six shipped defects map to review-agent's passes 1 to 6, and the gate's marker list names no `unittest` form | self-decided | Advisor unavailable |

| D-44 | deliver/O-13 | Scoped Review: resolve the eleven findings and the required contract changes? | Fix all eleven before Close. Refuse git metadata, attributes files and symlinks in diff trees; normalize manifest paths like finding paths; bound manifest reads and matcher inputs (4096 lines per manifest-named file); check file sizes before comparison and convert read errors to BenchError; match ranges without expanding every line. Restore clean fixtures' final newlines, prevent the review stub from writing code, and correct the seeded prompt. Update the card first, then observe regression tests red before implementation. These are defensive corrections within the existing runway | self-decided | Advisor unavailable. The review reproduced filter execution, outside-tree copying, path mismatch and quadratic matching; the full-scale memory measurement was not independently repeated |
| D-45 | deliver/O-13 | Gate 2: do the learnings of O-13 change the backlog? | No. No outcome is unnecessary, too big or reordered; the suite at 30.25 s of 60 leaves room for O-07's seven tasks, and a bound above four stays a later refine as O-12 recorded. The deferral O-13 leaves is written into the O-14 row: the 2-of-3 condition reads the per-run `seeded_caught` id lists grouped by (`task`, line id) | self-decided | Advisor unavailable |
| D-46 | deliver/O-14 | Gate 1: is the card approved? | Approved with one correction: a counted run of an arm on a seeded diff that was not reviewed (`seeded_caught` null) makes that arm's 2-of-3 sample incomplete, and the seeded condition returns `no data (a seeded review figure is missing)` for that diff — never a constraint and never `reject`, for both arms, because the rule must not claim more than the item's. The asymmetric reading stays: a bug constrains when `current` catches it in at least 2 of its counted runs and the variant must catch it in at least 1. The card then has 7 acceptance criteria (AC-4, AC-5, AC-6 failure paths), 4 steps, 4 new cases and 7 updated; self-check passed and the deliver thread verified the card against the code | advisor-reviewed | The advisor confirmed the asymmetric reading and added the bounded no-data correction for an unreviewed counted run, applied by the same outcome-agent as a change request |
| D-47 | deliver/O-14 | Gate 2: do the learnings of O-14 change the backlog? | No. The decision rule of the item is now fixed; no outcome is unnecessary, too big or reordered. The only remaining outcome is O-07, which depends on O-03 and O-12 (delivered); the suite at 32.1 s of 60 leaves room for its seven tasks, and a job bound above four stays a later refine as O-12 recorded. O-14 leaves no deferral | self-decided | The advisor returned the brief without a review (echo). A pilot reading remains, not a backlog change: whether the real arms' figures drive the verdict, and the `fix-pass` lines of a workflow arm's usage log (O-05) |
| D-48 | deliver/O-07 | Gate 1: is the card approved? | Approved: 3 acceptance criteria (AC-3 failure path), 3 steps, 1 defensive block. The seven tasks are those of 5.2 (three small, three medium, one security `pilot-token`); the composition is pinned by the `shipped-tasks` self-test case, not a `task.json` size field (J-3), because `load_task`'s key set is fixed by O-03 and O-07 must not change `bench.py`. The suite gains about 10 s (32.1 → ~42 of 60). Self-check passed; the deliver thread verified the card against the code (`load_task` keys, `check-shipped`, the `skipped (node not found)` line) | self-decided | The advisor returned the brief without a review (echo) |
| D-49 | deliver/O-07 | Gate 2: do the learnings of O-07 change the backlog? | No. Every outcome of the map is now delivered; no outcome is unnecessary, too big or reordered. P300-bench is complete and its item state advances to `done` after the PR merges. The four learnings (stdlib-name shadowing breaks a task under the fixed test command; the composition pinned by a self-test case, not a `task.json` key; the red/implement interleave because `load_task` needs `hidden/`; the suite at 32.3 s of 60) are card-writing rules for future tasks, not backlog changes. The other 14 backlog items stay on hold: their releases wait on the person running the pilot and the baseline (§1.2) | self-decided | The advisor returned the brief without a review (echo). A runway refine could later pin "task modules must not shadow stdlib names" as a card rule, noted in the map's Learnings Log, not applied here |

## 7. Open Questions for the Requester

| # | Question | Assumption adopted | Impact if wrong |
|---|----------|--------------------|-----------------|
| 1 | What are the model prices for the estimate? The usage log has tokens and command cost, not model dollars | The person passes prices to the estimate command | The estimate is in tokens only |
| 2 | The `plain` arm has no history in the usage log | The estimate marks it as without data and uses a person-given figure per run. For a small task, its workflow figure is read as an upper figure | The first approval rests on a rough figure and asks for more than a small task costs |
| 3 | Is unattended Bash without a sandbox acceptable for pilot and baseline runs? | Yes, with fixture tasks only and no skip-permissions default | The runs need a container |
| 4 | Is the variant's content fixed now? | No: it is a git ref the person names at run time | The arm file needs another form |
| 5 | Who owns one approved maximum across the pilot's nine commands? | The person divides it among the commands | The pilot can exceed the approved total |
| 6 | Should a run below a minimum budget not start? | No floor | A few cents are spent on a run that cannot finish |
| 7 | Which main-thread model should the arms use? | `claude-sonnet-5-6`, the model the project gate pins | The pilot cost and result hold for that model only; change `args` in the three arm files before the pilot |
