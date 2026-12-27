# O-09 — Many runs within a maximum

**Map:** `../map.md`   **Depends on:** O-08   **Risk:** medium

## 1. Outcome
One `run` command delivers a task with an arm several times, gives each run what the approved maximum still allows, and stops when nothing is left; the report marks that batch as partial.

## 2. Acceptance Criteria
All tests are cases of `bench/selftest.py` with the stub CLI.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** sessions that cost 0.30 each **When** `run` is called with `--runs 3 --run-limit 0.50 --max-spend 1.00` **Then** the stub gets the budgets 0.50, 0.50 and 0.40, each in its own workspace, there are three result files, and the report shows the batch as `complete` | Test: `bench/selftest.py` › `batch-budgets` |
| AC-2 | **Given** a first session that costs 0.42 and a second that ends `budget` with a cost of 1.10 **When** `run` is called with `--runs 3 --max-spend 1.50` **Then** the stub is called twice (the second with budget 1.08), the exit code is 0, stdout ends with the `stopped:` line, and the report shows the batch as partial and the second run as cut by the maximum | Test: `bench/selftest.py` › `batch-stops` |
| AC-3 | **Given** sessions that report no cost **When** `run` is called with `--runs 3 --run-limit 0.50 --max-spend 1.00` **Then** the stub is called twice, and the report lists both runs with cost `unknown` and 1.00 charged | Test: `bench/selftest.py` › `batch-no-cost` |
| AC-4 (failure path) | **Given** a batch whose second session is running **When** the harness gets SIGTERM **Then** it exits 143, only the first run has a result file, and the report lists the second as `no result file`, charges its whole budget and shows the batch as partial | Test: `bench/selftest.py` › `batch-interrupted` |
| AC-5 (failure path) | **Given** an invalid `--runs` or `--run-limit` **When** `run` is called **Then** it exits 2 with one line on stderr, the stub was not called and the results folder has no file | Test: `bench/selftest.py` › `reject-batch-options` |

## 3. Scope
**In:**
- docstrings of `bench.py` that restate a replaced O-08 rule (5.1).
- `bench/bench.py`.
- test-agent, before Step 1: the cases named in this card; the stub change and helper changes of 5.4; the cases of section 2 added to `BENCH_CASES` in `scripts/lint_plugin.py`.
- docs-agent: the README Benchmark section (several runs, the two new options, the batch record, partial batches; `--max-spend` is per command).

**Out:** several arms or tasks in one command, parallel runs, resuming a batch, a maximum across commands; counting runs (O-10); the estimate (O-04); figures per arm (O-05).

**Applies from the map:** A-8, A-9, A-10, A-11; the overshoot of §2.2; SC-3, SC-5. The contract of O-08 stays, except what 5.1 replaces.

## 4. Just-in-time Decisions
| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Persisted format | A batch record `<batch>.batch` next to the result files, written before each session starts (5.2). Result files stay as they are | `report` must know how many runs were asked for and which one was interrupted. Alternative: new keys in the result file; simpler, but an interrupted run leaves no trace and version 1 changes | decided |
| J-2 | Behavioral contract | An interrupted run is listed from the record and charged its whole budget; the command ends as in O-08 | Follows the map row: a run without a cost is charged and listed | decided |
| J-3 | Edge cases | A run that ended `timeout` or `error` is charged the larger of its budget and its cost | Its last reported cost can be older than the kill or the failure; the reason of A-10 applies | decided |
| J-4 | Public API | `--runs` defaults to 1 and `--run-limit` to the maximum | The O-08 command line keeps its meaning | decided |
| J-5 | Error model | A failure after the first session has started ends the batch with exit 1 | In O-08, exit 2 means that nothing was spent | decided |

## 5. Contract
### 5.1 Command
```text
bench.py run ... [--runs <n>]         default: 1
                 [--run-limit <usd>]  default: the value of --max-spend

stdout: one "result: <file name>" line per run; then, when the maximum ended the batch early,
        "stopped: <done> of <n> runs, nothing left of --max-spend"        exit 0
```

This replaces two O-08 rules: the CLI starts at most once per run, not per command; and its budget is the amount of `next_budget`, not always `--max-spend`; an amount equal to `--run-limit` or `--max-spend` keeps the text that was typed [budget-text].

```text
bench.py run (added to O-08)
  Validates:  --runs -> integer, 1..MAX_RUNS; --run-limit -> the rule of --max-spend [reject-batch-options]
  Fails with: a preparation or CLI start that fails after an earlier session -> exit 1 [batch-late-failure]; a result that cannot be written -> exit 1, no further session [batch-result-not-written]; a record that cannot be written -> exit 2 before the first session, exit 1 later, and that session does not start [batch-record-fails]
  Invariants: the record names a run while its session is running [batch-interrupted]; a run whose session did not start (the CLI could not start, or a signal arrived between runs) is not in the record, and a record without runs is removed [batch-start-fails]; when that removal fails, one more stderr line says so, the exit code does not change, and the run stays listed and charged [batch-withdraw-fails]

bench.py report (added to O-08)
  Validates:  each *.batch file -> parse_record [batch-record-rejects]; a folder with a record and no result file is accepted [report-record-only]
  Fails with: an invalid record -> exit 2, no report [batch-record-rejects]
  Invariants: result files without a record give the O-08 report [report]
```

### 5.2 Batch record, version 1
`<results-dir>/<batch>.batch`, UTF-8 JSON, exactly these keys. `<batch>` is the name of the first run.

| Key | Value |
|-----|-------|
| `version` | `1` |
| `arm`, `task` | `ID_PATTERN` |
| `planned` | integer, 1 to `MAX_RUNS` |
| `max_spend_usd`, `run_limit_usd` | number above 0 |
| `runs` | 1 to `planned` objects with exactly `run` (the run pattern of O-08, all different, the first equal to `<batch>`) and `budget_usd` (number above 0) |

```python
MAX_RUNS = 20
def next_budget(limit: Decimal, maximum: Decimal, charged: Decimal) -> Optional[Decimal]:
    """The smaller of `limit` and what is left, rounded down to the cent; None below 0.01."""
def charge(budget: Decimal, result: Optional[Dict[str, object]]) -> Decimal:
    """The cost of the run; the budget without a result or a cost; J-3 for a timeout or an error."""
def parse_record(data: bytes, batch: str) -> Dict[str, object]:
    """Return the record of 5.2, or raise BenchError."""
```

```text
parse_record
  Validates:  data -> the table of 5.2, at most RESULT_MAX_BYTES [batch-record-rejects]
  Fails with: any difference -> BenchError without a value of the file [batch-record-rejects]
  Invariants: none
next_budget, charge
  Validates:  none — internal, inputs validated by `bench.py run` or parse_record
  Fails with: no declared error
  Invariants: none
```

### 5.3 Report
A batch is `partial` when it has fewer result files than `planned` [batch-stops], or when a run ended `budget` with a budget below `run_limit_usd` [batch-cut-last: `--runs 2 --max-spend 1.00`, a first cost of 0.60, a second that ends `budget`; two result files, `partial`, no `stopped:` line]; else it is `complete` [batch-budgets]. `report: <n> run(s)` uses the same total as the `Runs` line [report-record-only]. Changes to the O-08 report:

- when a record names a run without a result file, the `Runs` line ends with `; no result file: <m>)`, and those runs are part of its total;
- when a batch is partial, the next line is `- Partial: <p> of <b> batch(es)`, partial batches of all batches;
- when a run ended `budget` with a budget below `run_limit_usd`, its End is `budget (maximum)`;
- when a record names a run without a result file, it has a row in the order of `run`, `<started>` taken from the time in the run name: `| <run> | <arm> | <task> | <started> | no result file | unknown | no | unknown | <budget> | unknown | unknown | unknown | no (no result file) |`;
- when there is a record, the report ends with an empty line and this section, one row per record in the order of `<batch>`:

```text
## Batches

| Batch | Arm | Task | Results | Maximum (US$) | Run limit (US$) | Charged (US$) | State |
|---|---|---|---|---|---|---|---|
| <batch> | <arm> | <task> | <result files>/<planned> | <max> | <limit> | <charged> | complete or partial |
```

### 5.4 Self-test changes (test-agent, before Step 1)
- `BENCH_STUB_SCENARIO` may be a comma-separated list: call n uses item n, and the last item repeats.
- `Case.result_files` lists `*.json` only. `refused_run` and `cli-not-startable` check that the results folder has no file at all. `privacy` also reads the record.
- `batch-amounts` probes `next_budget` and `charge` with a table: a cost with more than two decimals, 0.01 and 0.009 left, a cost above the budget, a timeout with a lower cost.
- At most three sessions per case; the whole self-test stays within §2.2 of the map.

## 6. Steps
All three change only `bench/bench.py`.

### Step 1 — Options and amounts
- **Goal:** The new options are validated and the amounts are computed.
- **Types/Signatures:** `MAX_RUNS`, `next_budget`, `charge` (5.2).
- **Implementation Notes:** Use `Decimal`, built from the option text or from `repr` of a parsed number. An amount that is not rounded keeps its text (`budget-text`).
- **Done-when:** `reject-batch-options` and `batch-amounts` pass with `--only`.

### Step 2 — Batch and record
- **Goal:** `run` repeats the O-08 run within the maximum and keeps the record.
- **Types/Signatures:** `parse_record` (5.2); `write_record(results_dir: Path, record: Dict[str, object]) -> None`, internal, raises OSError or BenchError.
- **Implementation Notes:** Write the record after the preparation of a run and before its session, with a rename. One signal scope covers the whole batch. Resolve the plugin ref once.
- **Done-when:** `batch-budgets`, `batch-late-failure`, `batch-result-not-written`, `batch-record-fails`, `batch-start-fails` and the O-08 cases pass with `--only`.

### Step 3 — Report
- **Goal:** The report lists every run of the records and marks partial batches.
- **Types/Signatures:** `render_report(results: List[Dict[str, object]], built: str, records: Sequence[Tuple[str, Dict[str, object]]] = ()) -> str`, internal; each record comes with its batch name.
- **Implementation Notes:** Compute the charged amount with `charge`, as `run` does.
- **Done-when:** `python3 -I -B bench/selftest.py` and `python3 -I scripts/lint_plugin.py` exit 0.

## 7. Delivery Record

**Delivered:** 2026-12-27   **Baseline:** `6c133cabc134cab4baf2610b10acc1f2ce8440f9`

Red evidence: each case failed before the implementation (`unrecognized arguments` for `--runs`, a report without a batch section, or `NotImplementedError`); 14 of 79 lines.

| Criterion | Test (`bench/selftest.py`) | Red evidence | Green evidence |
|-----------|----------------------------|--------------|----------------|
| AC-1 | `batch-budgets` | failed: no `--runs` | passed |
| AC-2 | `batch-stops` | failed: no `--runs` | passed |
| AC-3 | `batch-no-cost` | failed: no `--runs` | passed |
| AC-4 | `batch-interrupted` | failed: the second session never started | passed |
| AC-5 | `reject-batch-options` | failed: the valid call was refused | passed |

**Files changed:** `bench/bench.py` (batches, record, report), `bench/selftest.py` and `bench/fixtures/stub_cli.py` (cases, scenario lists), `scripts/lint_plugin.py` (case names of check 24), `README.md` (Benchmark section), this card, the map.
**Tests:** 18 cases added — command: `python3 -I -B bench/selftest.py` — result: 80 passed, 0 failed; lint `python3 -I scripts/lint_plugin.py` exit 0
**Review findings:** 5 found, 5 fixed, 0 open (a failed removal from the record was not stated or tested; a failed session was charged its last reported cost; row order, budget text and the report count had no test that could fail).
**Docs updated:** `README.md`
**Deviations from card:** J-3 widened after Gate 1: a run that ended `error` is charged like a timeout. Card wording changed after Gate 1 for the budget text, a failed removal and the report count.
**Learnings:** `--max-spend` bounds one command, so a pilot of several arms and tasks needs its approved total divided among the commands; a run that starts on very little money likely buys nothing.
