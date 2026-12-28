# O-05 — Full report and decision rule

**Map:** `../map.md`   **Depends on:** O-02, O-12   **Risk:** medium

## 1. Outcome
`report` shows, per arm, what its runs delivered — accepted runs, hidden tests, cost per accepted task, wall time, fix passes and route classes — and states the fixed rule's verdict (`keep`, `reject`, or `no data` naming the missing figure) without deciding anything.

## 2. Acceptance Criteria

All tests are cases of `bench/selftest.py` with the stub CLI; the Arms table and the verdict are also checked by importing the harness, as `case_report_counts` does.

Three cases of section 5 are not acceptance criteria: `fix-passes-read` (every failure mode of `read_fix_passes`, added at Green), `arm-figures-table` (the per-arm figures by hand) and `verdict-table` (the rule, row by row); the last two pin the review fixes of map D-40, and each fix has a row that fails without it.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** hand-made result files for `plain` (two counted runs: one accepted, one without a cost) and `current` (two accepted, each with `fix_passes`) **When** `report` is called **Then** the Arms section has one row per arm in the order of the arm ids, with Runs, Accepted, Hidden tests, Cost per accepted (`no data` for `plain`), Wall (median with range) and Fix passes, with the figures of 5.2 computed by hand | Test: `bench/selftest.py` › `arms-figures` |
| AC-2 | **Given** results whose cost per accepted task is above `current`'s for `variant` and below it for `plain` **When** `report` is called **Then** the Verdict column is `reject` for `variant` and `keep` for `plain` and `current`, and the verdict changes no run row and no count | Test: `bench/selftest.py` › `decision-rule` |
| AC-3 (failure path) | **Given** an arm with no counted run, one with no accepted run, one with a counted run without a cost, and a report with no `current` result **When** `report` is called **Then** each verdict is `no data (<reason>)` naming the missing figure, the exit is 0 and the report is written | Test: `bench/selftest.py` › `decision-no-data` |
| AC-4 | **Given** a `current` session whose workspace usage log holds 2 `fix-pass` lines for `BENCH-1`, a `current` session without one, and a `plain` session **When** `run` is called for each **Then** the results have `fix_passes` 2, `null` and `null` | Test: `bench/selftest.py` › `fix-passes` |
| AC-5 (failure path) | **Given** a result with `fix_passes` `-1`, `1.5`, `"1"`, `true`, or a `fix_passes` not `null` with `route` `null` **When** `report` or `parse_result` reads it **Then** it is refused with a message that names `fix_passes` | Test: `bench/selftest.py` › `result-fix-passes` |
| AC-6 | **Given** a report that holds the Arms section **When** the forbidden texts of the O-08 `privacy` case are checked **Then** no result file, batch record or report holds a path, token, host name or marker | Test: `bench/selftest.py` › `privacy` (extended) |
| AC-7 | **Given** results of a workflow arm whose counted runs ended `SDD`/`in-review` (two), `SDD`/`blocked` (one) and `ODD`/`triaged` (one), one contaminated run of that arm, and results of an arm without `entry` **When** `report` is called **Then** the Routes cell of the workflow arm is `ODD/triaged: 1; SDD/blocked: 1; SDD/in-review: 2` (counted runs only, classes in the order of their names), the cell of the arm without `entry` is `none`, and `route_class` gives the class of each pair and `None` without a route | Test: `bench/selftest.py` › `route-classes` |

## 3. Scope

**In:**
- `bench/bench.py` — the result key `fix_passes` and `read_fix_passes` (5.1); the `parse_result` validation (5.1); the Arms section of `render_report`, `arm_figures`, `cost_per_accepted` and `verdict` (5.2, 5.3); `route_class` and the `Routes` cell (5.5, added at Scoped Review: map D-40).
- test-agent, before Step 1 — the cases named in section 2 (`route-classes` before Step 4) and `fix-passes-read`, `arm-figures-table` and `verdict-table`, with their names in `BENCH_CASES` of `scripts/lint_plugin.py`; `fix_passes` in `RESULT_KEYS`, `make_result`, `two_results`, `one_result`, `case_run_result`, `case_arms_argv` and `case_workflow_run` (the value rules are pinned by `result-fix-passes`); the report tail in `check_report`, `case_report`, `case_report_counts`, `case_report_record_only` and `case_privacy`; a stub scenario that writes a usage log with `fix-pass` lines (5.4).
- docs-agent — the README Benchmark section (the Arms section, the fixed rule and its reference arm, `fix_passes`).

**Out:** any automatic decision (the verdict is text only, §2.4); a per-run `Route` column and a verdict that depends on a route class; statistics beyond counts, sums, medians and ranges (§2.4); a per-run `fix_passes` column (the figure is per arm); O-06's review figures.

**Applies from the map:** A-8, A-9 (fields are an allow list; free text is not stored; only the count of the usage log is kept), §2.1, §2.2 (every run is listed; the self-test stays in time), §2.4, §2.5, SC-5. The report rules of O-08 5.3, O-09 5.3 and O-10 5.4 stay, except the Arms section this card adds; the result of O-02 5.3 gains the key of 5.1. The loop's fix passes are its `fix-pass` stages (`references/usage-log.md`).

**Self-test time:** the suite uses about 24 s of 60 (O-12). The new cases run in process; `fix-passes` starts four stub sessions (the fourth with a usage log over the bound). All stay within §2.2.

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Persisted format | A new result key `fix_passes`; version stays 1 | Like O-02's `route`/`unit_status`: no real result was shipped, and `report` refuses a file that has not the keys of version 1 (O-08) | decided |
| J-2 | Behavioral contract | The fix-pass figure of a run is the number of `fix-pass` stage lines of `ENTRY_ITEM` in the workspace's `.agentic-backlog/usage.jsonl`, read before the hidden tests | Fix passes are the loop's `fix-pass` stages (`references/usage-log.md`); state.json's `attempts` is reset when a PR opens, so it is not a reliable count for a finished unit; the read order follows O-02's rule for state.json | decided |
| J-3 | Behavioral contract | The per-arm figures use counted runs only; cost per accepted task is the sum of the cost of every counted run divided by the accepted count | Glossary: a contaminated run's figures are not counted; O-08 learning: the formula | decided |
| J-4 | Behavioral contract | The rule is fixed: the reference arm is `current`; `keep` when not above its cost per accepted task, `reject` when strictly above, and `no data (<reason>)` when the comparison cannot be made | §2.4: the report states the rule's verdict and a person decides; the benchmark judges changes to the workflow (map §1.2), so `current` is the baseline. See the options below | decided |
| J-5 | Internal mapping | `render_report` gains the Arms section after the Batches section; the figures and the verdict are computed in one place | The report layout beyond the SC-1 table is O-05 (map §3); one place keeps the row and its figures consistent | decided |
| J-6 | Behavioral contract | A route class is `<route>/<unit_status>`: `SDD/in-review` is a finished SDD unit and every other pair is a class of its own; the Arms section names, per arm, the classes of its counted runs | The O-02 row, its card and map D-15 deferred "a route other than a finished SDD unit in its own class" to O-05; the card did not take it up until Scoped Review (map D-40) | decided |

**J-4 options.** A decision with alternatives, decided here because the run is unattended.
- (a) Reference `current` (recommended): the current workflow is the baseline against which `variant` is judged (map §1.2). The verdict is stable across report sets.
- (b) The best arm (lowest cost per accepted task): no fixed baseline, but the verdict of `current` could flip when `plain` is present or absent.
- (c) A budget threshold: no reference, but the threshold would be arbitrary and is not in the map.

## 5. Contract

### 5.1 Result file (adds to O-02 5.3)

| Key (new) | Value |
|-----------|-------|
| `fix_passes` | an integer from 0 to `USAGE_MAX_BYTES` (the bound of the read; Scoped Review, map D-40): how many `fix-pass` stage lines of `ENTRY_ITEM` the workspace's `.agentic-backlog/usage.jsonl` holds; `null` for an arm without `entry`, or when the file is missing, is not a regular file, is over `USAGE_MAX_BYTES`, or cannot be read |

A line counts when, read as UTF-8 with invalid bytes replaced, it is JSON with `v` 1 (an integer), `kind` `stage`, `stage` `fix-pass` and `item` `ENTRY_ITEM`; any other line is skipped [fix-passes]. `parse_result` checks the key: `null` or an integer from 0 to `USAGE_MAX_BYTES`, and `null` when `route` is `null` [result-fix-passes].

```python
FIX_PASS_STAGE = "fix-pass"
USAGE_MAX_BYTES = 1048576       # the bound of STATE_MAX_BYTES: a bounded read of a workspace file
def read_fix_passes(workspace: Path) -> Optional[int]:
    """The fix passes of the unit: the `fix-pass` stage lines of ENTRY_ITEM in the workspace's
    usage log; None when the log cannot be read under the rules of 5.1."""
```

### 5.2 The Arms section (adds to O-08 5.3)

A run is counted when `contamination` is `clean` and `deliverable` is not `not checked` (O-10 5.4). The Arms section follows the Batches section, one row per arm of the results, in the order of the arm ids:

```text
## Arms

- Reference: current

| Arm | Runs | Accepted | Hidden tests | Cost per accepted (US$) | Wall (s) | Fix passes | Routes | Verdict |
|---|---|---|---|---|---|---|---|---|
| <arm> | <counted>[ of <total>] | <accepted> | <passed>/<total> | <cost> | <median> (<min> to <max>) | <sum> | <routes> | <verdict> |
```

- `Runs`: the counted runs; ` of <total>` when some runs of the arm are not counted.
- `Accepted`: the counted runs with `accepted` true.
- `Hidden tests`: the sums of `hidden_passed` and `hidden_total` over the counted runs; `no data` when a counted run has `hidden_passed` null.
- `Cost per accepted (US$)`: the sum of `cost_usd` over the counted runs divided by `Accepted`, two decimals; `no data` when `Accepted` is 0 or a counted run has `cost_usd` null [arms-figures].
- `Wall (s)`: the median of `wall_s` with its range, one decimal, the median of an even count being the mean of the middle two, rounded half up at an exact tie as O-04 does (Scoped Review, map D-40); `no data` when there is no counted run.
- `Fix passes`: the sum of `fix_passes` over the counted runs; `no data` when a counted run has it `null`.
- `Routes`: over the counted runs that have a `route`, `<class>: <n>` for each class in the order of the class names, joined by `; `; `none` when no counted run has a `route` (an arm without `entry`); `no data` when there is no counted run. A class is 5.5 [route-classes].
- `Verdict`: the rule of 5.3.

### 5.3 The decision rule (fixed)

The reference arm is `current`. For each arm A of the Arms section, let `c` be A's cost per accepted task and `r` the reference's, both the two-decimal figures of 5.2, the cells the report prints (Scoped Review, map D-40): a verdict is always explained by the figures shown next to it.

- `keep` when `c` is not above `r`.
- `reject` when `c` is strictly above `r`.
- `no data (<reason>)` otherwise, with the first of: `no counted run`, `no accepted run`, `a cost is unknown`, `the reference arm has no cost per accepted task`.

The verdict is text in the report: `report` never changes its exit code, refuses nothing and changes no figure for it (§2.4).

```python
REFERENCE_ARM = "current"
def arm_figures(results: List[Dict[str, object]]) -> Dict[str, Dict[str, object]]:
    """One item per arm of the results, over the counted runs: `counted`, `total`, `accepted`,
    `hidden_passed`, `hidden_total`, `cost_sum` (None when a counted run has cost_usd null),
    `wall` (the median), `wall_min`, `wall_max`, `fix_passes` (None when a counted run has
    it null) and `routes` (class -> count, over the counted runs that have a route)."""
def cost_per_accepted(figures: Dict[str, object]) -> Optional[float]:
    """The cost per accepted task (5.2); None when `accepted` is 0 or `cost_sum` is None."""
def verdict(figures: Dict[str, object], reference: Optional[float]) -> str:
    """The verdict of 5.3: `keep`, `reject` or `no data (<reason>)`."""
```

### Defensive contract

```text
read_fix_passes
  Validates:  each line of .agentic-backlog/usage.jsonl -> 5.1 [fix-passes]
  Fails with: a file that is missing, not a regular file, over USAGE_MAX_BYTES, or unreadable
              -> returns None [fix-passes]
  Invariants: read-only; returns a count only, never text of the log

parse_result (extended)
  Validates:  the values of O-10 5.1 and the new key of 5.1: fix_passes -> null or an integer
              from 0 to USAGE_MAX_BYTES, and null when route is null [result-fix-passes]
  Fails with: any difference -> BenchError that names the key [result-fix-passes]
  Invariants: none added

arm_figures
  Validates:  results -> parse_result values (the caller guarantees)
  Fails with: never fails
  Invariants: pure; the figures come from the counted runs (O-10 5.4), and `total` is every run of the arm

route_class (new)
  Validates:  result -> parse_result values (the caller guarantees)
  Fails with: never fails
  Invariants: pure; returns None, or a text made of a value of ROUTES, "/" and a value of
              UNIT_STATUSES

cost_per_accepted
  Validates:  figures -> from arm_figures
  Fails with: never fails
  Invariants: None when the arm has no accepted run or a counted run has an unknown cost

verdict
  Validates:  figures -> from arm_figures; reference -> cost_per_accepted of the reference arm
  Fails with: never fails
  Invariants: returns only `keep`, `reject` or `no data (<reason>)`, the reason one of 5.3; a
              verdict follows the two-decimal cells of the report

render_report (extended)
  Validates:  results and records as before
  Fails with: never fails for parsed results and records
  Invariants: pure; the run rows and the Batches rows of O-08 to O-10 stay; the Arms section
              follows them, one row per arm of the results in the order of the arm ids; the
              verdict changes no row and no count
```

### 5.4 Self-test changes (test-agent, before Step 1)

- `fix_passes` in `RESULT_KEYS`, `make_result`, `two_results` and `one_result`; the results of `case_run_result`, `case_arms_argv` and `case_workflow_run` get their new key.
- `check_report` and the report cases gain the Arms section: `case_report`, `case_report_counts`, `case_report_record_only` and `case_privacy` end with the Arms rows of their results (all `no data (no counted run)` where no result is counted).
- A stub scenario (e.g. `unit-fixpass`) writes, next to the state of `unit`, a `.agentic-backlog/usage.jsonl` with two `fix-pass` lines for `BENCH-1`; the existing `unit` scenario has no usage log.
- `route-classes` (AC-7, before Step 4) and the cases of Scoped Review are in `BENCH_CASES`.

### 5.5 Route classes (the deferral of O-02, map D-15)

A workflow run records `route` and `unit_status` (O-02 5.3). Its route class is `<route>/<unit_status>`: `SDD/in-review` is a finished SDD unit, and every other pair is a class of its own. A result with `route` null (an arm without `entry`) has no class.

```python
def route_class(result: Dict[str, object]) -> Optional[str]:
    """The route class of a result: `<route>/<unit_status>`; None for an arm without `entry`."""
```

## 6. Steps

### Step 1 — Fix passes in the result
- **Goal:** Each run of a workflow arm says how many fix passes its unit took, read from the workspace before the hidden tests.
- **File(s):** `bench/bench.py`
- **Types/Signatures:** `FIX_PASS_STAGE`, `USAGE_MAX_BYTES`, `read_fix_passes` (5.1); the result of `_deliver` gains `fix_passes`; `parse_result` (5.1).
- **Implementation Notes:** Read the log line by line as bytes, invalid UTF-8 replaced, at most `USAGE_MAX_BYTES`, and count the lines of 5.1; store only the count (A-9). In `_deliver`, read it next to `read_unit`, before `_score_delivery`: `None` for an arm without `entry`.
- **Done-when:** `fix-passes` and `result-fix-passes` pass with `--only`.

Step 2 went past its Done-when: the red `arms-figures` case asserts whole rows of 5.2, the Verdict cell included, so the rule landed there as a private function and Step 3 promoted it (map D-40).

### Step 2 — The per-arm table
- **Goal:** The report shows, per arm, what its counted runs delivered.
- **File(s):** `bench/bench.py`
- **Types/Signatures:** `arm_figures`, `cost_per_accepted` (5.3); `render_report` (5.2).
- **Implementation Notes:** Counted runs only (O-10 5.4); the median rule of O-04; the section after the Batches section, with the `- Reference: current` line; the cells of 5.2.
- **Done-when:** `arms-figures` passes with `--only`, and the updated `report`, `report-counts`, `report-record-only` and `privacy` cases pass.

### Step 3 — The decision rule
- **Goal:** The fixed rule's verdict is stated in the Arms section and says so when data is missing.
- **File(s):** `bench/bench.py`
- **Types/Signatures:** `REFERENCE_ARM`, `verdict` (5.3).
- **Implementation Notes:** Compute the reference's cost per accepted once; the verdict is text only and changes no exit code and no figure (§2.4); the reason strings are the fixed texts of 5.3.
- **Done-when:** `decision-rule` and `decision-no-data` pass with `--only`; `python3 -I -B bench/selftest.py` exits 0 in under 60 seconds; `python3 -I scripts/lint_plugin.py` exits 0.

### Step 4 — Route classes in the Arms section (added at Scoped Review, map D-40)
- **Goal:** The report names, per arm, the route classes of its counted workflow runs: the part of the O-02 row that O-02 deferred to O-05.
- **File(s):** `bench/bench.py`
- **Types/Signatures:** `route_class` (5.5); `routes` in `arm_figures`; the `Routes` cell of `render_report` (5.2).
- **Implementation Notes:** Counted runs only; a result without `route` has no class; the classes in the order of their names; the verdict does not depend on a class.
- **Done-when:** `route-classes` passes with `--only`, and `arms-figures`, `arm-figures-table`, `report`, `report-counts`, `report-record-only` and `privacy` still pass.

## 7. Delivery Record

**Delivered:** 2026-12-28   **Baseline:** `681ab936adbfecaafcd108037ec7f0e1ecd28995`

| Criterion | Test (`bench/selftest.py`) | Red evidence | Green evidence |
|-----------|----------------------------|--------------|----------------|
| AC-1 | `arms-figures` | failed: `the report has no Arms section` | passed |
| AC-2 | `decision-rule` | failed: `the report has no Arms section` | passed |
| AC-3 | `decision-no-data` | failed: `the report has no Arms section` | passed |
| AC-4 | `fix-passes` | failed: `result keys: got [...], want [... fix_passes ...]` | passed |
| AC-5 | `result-fix-passes` | failed: `fix_passes -1: the message does not name fix_passes: a key that version 1 does not have` | passed |
| AC-6 | `privacy` (extended) | failed: `result keys: got [...], want [... fix_passes ...]` | passed |
| AC-7 | `route-classes` (added at Scoped Review) | failed: `bench.py has no route_class; routes of current: got '<no routes figure>', want {...}` | passed |

**Files changed:**
- `bench/bench.py` — the result key `fix_passes`, `read_fix_passes`, `FIX_PASS_STAGE`, `USAGE_MAX_BYTES`, the `parse_result` rule (bounded, `null` with a `null` route), `arm_figures`, `cost_per_accepted`, `REFERENCE_ARM`, `verdict` on the two-decimal cells, `route_class`, the Arms section of `render_report` (nine columns, Wall rounded half up), `_TENTH`.
- `bench/selftest.py` — nine cases (`arms-figures`, `decision-rule`, `decision-no-data`, `fix-passes`, `result-fix-passes`, `fix-passes-read`, `arm-figures-table`, `verdict-table`, `route-classes`); the Arms section in `check_report`; `fix_passes` in `RESULT_KEYS` and `make_result`.
- `bench/fixtures/stub_cli.py` — the `unit-fixpass` scenario, which writes a usage log with two `fix-pass` lines.
- `scripts/lint_plugin.py` — `BENCH_CASES` gains nine names.
- `README.md` — Benchmark: the route classes sentence, the **Fix passes**, **Arms** and **Decision rule** bullets.
- `odd/P300-bench/outcomes/O-05-full-report-and-decision-rule.md` — this card.
- `odd/P300-bench/map.md` — status of O-05, Learnings Log, Decision Log D-39 to D-41.

**Tests:** 9 added, 13 updated (`privacy`, `report`, `report-counts`, `report-record-only`, `run-result`, `arms-argv`, `workflow-run` and the six `batch-*` cases, which end with the Arms section) — command: `for c in fix-passes fix-passes-read result-fix-passes arms-figures decision-rule decision-no-data arm-figures-table route-classes verdict-table privacy report report-counts report-record-only run-result arms-argv workflow-run; do python3 -I -B bench/selftest.py --only $c; done` — result: 16 passed, 0 failed. On the same tree: `python3 -I -B bench/selftest.py` 130 passed in 25.73 s; `python3 -I scripts/lint_plugin.py` exits 0. Thirty-two mutants — twenty-eight of Green and one per review fix — are each detected by the case that names them.

**Review findings:** 3 found, 3 fixed, 0 open —
1. medium: `verdict` compared raw float quotients, so two arms with the same printed cost per accepted task got `keep` and `reject`. It compares the two-decimal cells the report prints (`verdict-table`).
2. medium: `fix_passes` had no upper bound, so a result file with two huge counts broke `report` with a traceback. It is bounded by `USAGE_MAX_BYTES` (`result-fix-passes`).
3. low: the Wall median rounded half-even at an exact tie, where O-04 rounds half up. The Wall cells round half up, and the mean of the middle two is exact in `Decimal` (`arm-figures-table`).

**Docs updated:** `README.md` (Benchmark section: one sentence and three bullets), the module docstring of `bench/bench.py`.

**Deviations from card:**
- Scoped Review (map D-40): the verdict compares the two-decimal cells, where 5.3 did not say raw or rounded; `fix_passes` is bounded by `USAGE_MAX_BYTES`, where 5.1 said "0 or more"; the Wall cells round half up; and the route classes that O-02 deferred to O-05 joined the card as AC-7, J-6, 5.5 and Step 4. The card edits were applied by the deliver thread, not by outcome-agent.
- Step 2 went past its Done-when: the red `arms-figures` case asserts whole rows of 5.2, the Verdict cell included, so the rule landed there as a private function and Step 3 promoted it.
- The mean of the middle two is taken in `Decimal` inside `arm_figures`, because a float mean printed 2.3 for walls 0.1 and 4.6; the Arms loop runs under a wide `localcontext`, so a `wall_s` of 1e30 cannot raise in `render_report`.
- 5.1 follows Step 1 ("invalid UTF-8 replaced"), where it first said "is UTF-8 JSON".
- One test defect was fixed by the deliver thread: a duplicated keyword in the setup of `verdict-table`.

**Beyond the card (gate step 3, non-failing, not changed):** a hand-made result whose `wall_s` is an integer prints its Wall range without a decimal (`12.0 (12 to 12)`), because only the median is quantized; a result the harness writes always carries a one-decimal float.

**Learnings:** a rule on raw float quotients gives equal cells opposite verdicts: a verdict has to compare the figures the report prints. A red case that asserts a whole table row pulls a later step's logic into the earlier step. A red run stops at its first failure, so a defect further down a test shows only when the assertions before it pass. Every parsed `wall_s` has one decimal, so the mean of two is exact in `Decimal`. A count that comes from a workspace file needs the bound of its reader in `parse_result`, or a hand-made result file breaks `report`. A deferral that lives in another outcome's row, card and decision is missed by the card writer: it belongs in the row of the outcome that takes it. The suite takes 25.7 s for 130 cases, past the 25 s figure of O-12 and well under the limit of NFR 2.2. Not covered through `run`: an unreadable usage log (`fix-passes-read` covers it in process).
