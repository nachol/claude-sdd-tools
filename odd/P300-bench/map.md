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
| O-01 | One command runs one arm on one sample task with a stub CLI and another writes a report | Result file and report exist; hidden tests absent from workspace and plugin copy; `--max-spend` stops and marks partial; contaminated and result-less runs are recorded as such; lint runs the self-test and a broken harness fails it | — | pending | High |
| O-02 | The three arms are data and produce the right command line | `plain`, `current`, `variant` build the expected argv and environment; a ref that does not exist fails before spending; route and end state of a workflow run are recorded, a route other than a finished SDD unit in its own class | O-01 | pending | High |
| O-03 | The three pilot tasks (small, medium, contract) | A free check shows hidden tests fail on `start/` and pass on `reference/` for both languages; without `node` it prints a fixed skip line | O-01 | pending | Medium |
| O-04 | Cost estimate from the usage log before spending | With a fixture log, a figure per stage, the number of units behind it and the range; the runner prints it before asking for the maximum | O-01 | pending | Medium |
| O-05 | Full report and decision rule | Per arm: hidden tests passed, cost per accepted task, wall time, fix passes, every run; the fixed rule gives keep or reject, and says so when data is missing | O-02 | pending | Medium |
| O-06 | Seeded diffs and clean diffs through review | At least one defect per review pass, two weakened tests and clean diffs; caught and false positives counted from manifest matches | O-02 | pending | Medium |
| O-07 | The other seven tasks | 10 tasks in total (4 small, 4 medium, 2 contract or security), each passing the free check | O-03 | pending | Low |

O-01 to O-04 make the pilot runnable. O-05 to O-07 rest on arm settings that only the pilot verifies.

### 4.1 Requirements Traceability

| Requirement of the item | Covered by |
|-------------------------|------------|
| Run by hand, never in the gate | §2.1, O-01 |
| 10 tasks, at least two languages, hidden tests | O-03, O-07, A-2, A-5 |
| Seeded diffs, weakened tests, clean diffs | O-06 |
| Three arms, same model, max_parallel 1, 3 runs per task and arm | O-02, A-13; runs per arm is a runner option (O-01) |
| Report contents, plugin version, models, date | A-8, O-05 |
| Estimate first, person approves; pilot then baseline | O-04, §1.2 |
| Runner asks maximum spend and stops | A-10, O-01 |
| Decision rule fixed | O-05, O-06 |
| Success criteria 1–4 | SC-1 to SC-4 |

## 5. Learnings Log

None.

## 6. Decision Log

| ID | Phase | Question | Decision | Source | Rationale / advisor notes |
|----|-------|----------|----------|--------|---------------------------|
| D-1 | 1 | What is accepted as framing and constraints? | §1 and §2 | from-input | Item text and map constraints |
| D-2 | 1 | "Same model" against agents that pin models | A-13 | advisor-reviewed | Contradiction resolved; agent frontmatter checked |
| D-3 | 2 | Runway, including the workflow arm | A-1 to A-14 | advisor-reviewed | Added: deliverable branch from state, route classes, mandatory maximum in O-01, output allow list |
| D-4 | 2 | Test runners | `unittest`, `node --test` | from-evidence | No third-party test package is assumed |
| D-5 | 3 | Outcomes and order | §4 | advisor-reviewed | Export, late copy and contamination check moved into O-01; spend cap no longer follows real arms |

## 7. Open Questions for the Requester

| # | Question | Assumption adopted | Impact if wrong |
|---|----------|--------------------|-----------------|
| 1 | What are the model prices for the estimate? The usage log has tokens and command cost, not model dollars | The person passes prices to the estimate command | The estimate is in tokens only |
| 2 | The `plain` arm has no history in the usage log | The estimate marks it as without data and uses a person-given figure per run | The first approval rests on a rough figure |
| 3 | Is unattended Bash without a sandbox acceptable for pilot and baseline runs? | Yes, with fixture tasks only and no skip-permissions default | The runs need a container |
| 4 | Is the variant's content fixed now? | No: it is a git ref the person names at run time | The arm file needs another form |
