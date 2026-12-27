# O-04 — Cost estimate

**Map:** `../map.md`   **Depends on:** O-09   **Risk:** medium

## 1. Outcome
`bench.py estimate` prints, without a session, what one run is likely to cost: a figure per stage from the usage log, with the number of units behind it and their range.

## 2. Acceptance Criteria
All tests are cases of `bench/selftest.py`. The fixture log is written by the test with invented, distinctive values.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** a log with every situation of 5.2 and a price for each model **When** `estimate` is called **Then** it exits 0 and prints exactly the text of 5.3 with the figures computed by hand in the test; no item id, session id, tick or invalid model name of the log, nor the path of the log, is in the output | Test: `bench/selftest.py` › `estimate`, which also has `read_usage` accept every line of the committed usage log of `evals/workflow-status-shows-usage/fixture.sh` |
| AC-2 | **Given** the same log **When** `estimate` is called without prices, and with a price for only some models **Then** the token figures are those of AC-1, each US$ figure that needs a missing price is `no price`, and the models without a price are listed | Test: `bench/selftest.py` › `estimate-no-price` |
| AC-3 (failure path) | **Given** a log that is missing, is not a regular file or has no usable line, or an invalid `--price` or `--plain-run` **When** `estimate` is called **Then** it exits 2 with one line on stderr that holds no path and no typed value, and nothing on stdout | Test: `bench/selftest.py` › `estimate-rejects` |
| AC-4 (failure path) | **Given** a valid arm and task **When** `run` is called without `--max-spend` **Then** it exits 2 with one line on stderr that names `bench.py estimate`, and the stub was not called | Test: `bench/selftest.py` › `run-asks-estimate` |

## 3. Scope
**In:**
- `bench/bench.py`.
- test-agent, before Step 1: the four cases, and their names in `BENCH_CASES` of `scripts/lint_plugin.py`.
- docs-agent: the README Benchmark section (`estimate`, its options and limits; replaces "No cost estimate is offered yet").

**Out:** any real session, and the pilot checks that the Learnings Log assigns to O-04 (the person does them in the first paid run); totals for several runs; `command` lines (paid commands of this repository, which a benchmark workspace does not run).

**Self-test time:** 51 s of 60 are used. The four cases add at most 3 s together: they run in-process or are refused, and none starts a session.

**Applies from the map:** A-1, A-9, A-10; §2.1, §2.4, §2.5; SC-4, SC-5; open questions 1 and 2. The log format is `references/usage-log.md`.

## 4. Just-in-time Decisions
| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Public API | `estimate` is its own command; `run` without `--max-spend` still refuses, and its message names `estimate` | See the options below | advisor-reviewed (map D-19) |
| J-2 | Behavioral contract | Only `SDD` stage lines count, and the `coordinator` lines of their ticks | See the options below | advisor-reviewed (map D-20) |
| J-3 | Public API | Prices are repeated `--price` options; a model without one gives `no price`, not a refusal | See the options below | advisor-reviewed (map D-21) |
| J-4 | Behavioral contract | A unit is one item in one tick; its lines of one stage are added up | A workflow run is one tick (A-12), and the log has no unit id | decided |
| J-5 | Behavioral contract | `plain` has no history: its figure is `--plain-run`, else `no data` | Open question 2 | decided |

**J-1 options.** The map says the runner prints the estimate "before asking for the maximum", but nothing is asked: `--max-spend` is mandatory (A-10).
- (a) As decided above (recommended): `run` keeps its options and its contract. The person has to run a second command.
- (b) `run` without `--max-spend` prints the estimate and then refuses: closer to the map's words, but `run` needs the log, price and plain options too.
- (c) An interactive question: it hangs when nobody answers.

**J-2 options.** Few SDD units may have data.
- (a) SDD only (recommended): the workflow arm is expected to route to SDD (§1.3), and a stage without data is shown as such.
- (b) Also count ODD lines for the stages both methods share: more units, but for work of another size.

**J-3 options.**
- (a) As decided above (recommended): no file format, and the token figures stay useful without prices.
- (b) A JSON price file: shorter command lines, one more format to validate.
- (c) Refuse when a model has no price: no incomplete figure, but no estimate until every price is known.

## 5. Contract
### 5.1 Command
```text
bench.py estimate --usage <file>        a usage log, such as .agentic-backlog/usage.jsonl
                  [--price <model>=<input>,<output>,<cache read>,<cache write>]...   US$ per million tokens
                  [--plain-run <usd>]
exit 0: printed      exit 2: invalid input
```
```text
bench.py estimate
  Validates:  --usage -> a regular file with at least one usable line; --price -> a model that
              matches MODEL_PATTERN, once each, and four amounts of 0 or more, with at most 5 digits
              and 4 decimals; --plain-run -> the rule of --max-spend [estimate-rejects]
  Fails with: any difference -> exit 2 [estimate-rejects]
  Invariants: calls no CLI and writes no file; no price is in the code [estimate, estimate-no-price]
bench.py run (added to O-08 to O-03)
  Validates:  none added
  Fails with: no --max-spend -> exit 2, naming `bench.py estimate` [run-asks-estimate]
  Invariants: none added
```

### 5.2 Which lines count
Each rule is a situation of the fixture of `estimate`.
- A line is usable when it is an object with `v` 1 and the keys `kind`, `stage`, `method`, `item`, `tick` and `models`, which follow the rules of `references/usage-log.md`; other keys are ignored. `models` is `null` or an object whose values hold exactly `input`, `output`, `cache_read` and `cache_write`, integers of 0 or more. Any other line is skipped.
- `stage` lines with method `SDD` count for their stage, by unit (J-4). A `coordinator` line counts for the row `coordinator`, by tick, when its tick has such a stage line. Other usable lines are ignored.
- A unit with a line whose `models` is `null` is "without data" for that stage: it is counted there and never taken as 0.
- A model name that does not match `MODEL_PATTERN` is `other`, which has no price and is listed under `Models without a price`.

### 5.3 Output
```text
Estimate of one run, from the usage log

| Stage | Units | Without data | Tokens | US$ |
|---|---|---|---|---|
| <stage> | <n> | <n> | <median> (<min> to <max>) | <median> (<min> to <max>) |

Workflow run, tokens: <sum of medians> (<sum of minimums> to <sum of maximums>), <k> of 6 stages
Workflow run, US$: <the same sums>, <k> of 6 stages
Stages without data: <stages in row order, or none>
Models without a price: <names in ascending order, or none>
Plain run: <US$ amount (given, not measured) | no data>
```
- The rows are always `spec`, `implement`, `fix-pass`, `gate-build`, `gate-qga` and `coordinator`, in this order; `<k>` is the number of rows with data. A benchmark workspace has no remote, so `push-pr` lines are ignored.
- `Units` are the units with data. Without any, both figures are `no data`, and the stage is left out of the sums and named in `Stages without data`.
- Tokens add the four kinds of every model. The median of an even number of units is the mean of the middle two; the fixture has such a stage. Tokens are printed as integers and US$ with two decimals, rounded half up, only when printed.
- A stage that uses a model without a price has `no price` as its US$ cell, and so has the workflow run. When no stage has data, both workflow figures are `no data`.

```python
def read_usage(path: Path) -> List[Dict[str, object]]:
    """The usable lines of a usage log (5.2)."""
def render_estimate(lines: List[Dict[str, object]], prices: Dict[str, Tuple[Decimal, ...]],
                    plain_run: Optional[Decimal]) -> str:
    """The text of 5.3."""
```
```text
read_usage
  Validates:  each line -> 5.2 [estimate]
  Fails with: not a regular file, cannot be read, or no usable line -> BenchError [estimate-rejects]
  Invariants: read-only
render_estimate
  Validates:  none — internal, inputs validated by `bench.py estimate`
  Fails with: never fails
  Invariants: pure
```

## 6. Steps
Both change only `bench/bench.py`.

### Step 1 — Read and compute
- **Goal:** A usage log becomes the text of 5.3.
- **Types/Signatures:** `read_usage`, `render_estimate` (5.3).
- **Implementation Notes:** Read line by line and check for a regular file before opening it, because a pipe would block. Use `Decimal` for US$ and reuse `_count`. Do not import `scripts/agentic_usage.py`.
- **Done-when:** `python3 -I -B bench/selftest.py --only import-quiet` passes, and `estimate` fails only because the command does not exist.

### Step 2 — Commands
- **Goal:** `estimate` is a command, and `run` points to it.
- **Types/Signatures:** `_estimate(options: argparse.Namespace) -> int`, internal, the handler of 5.1.
- **Implementation Notes:** Make `--max-spend` optional for argparse only, and refuse its absence first in `_run`. Error messages name the option, never its value.
- **Done-when:** the four cases and `reject-max-spend` pass with `--only`; `python3 -I -B bench/selftest.py` exits 0 in under 60 seconds and `python3 -I scripts/lint_plugin.py` exits 0.

## 7. Delivery Record

**Delivered:** 2026-12-27   **Baseline:** `afc8f7d`

Red evidence: all four cases failed before the implementation.

| Criterion | Test (`bench/selftest.py`) | Red evidence | Green evidence |
|-----------|----------------------------|--------------|----------------|
| AC-1 | `estimate` | failed: no `read_usage`, `render_estimate` | passed |
| AC-2 | `estimate-no-price` | failed: no `estimate` command | passed |
| AC-3 | `estimate-rejects` | failed: no `estimate` command | passed |
| AC-4 | `run-asks-estimate` | failed: the refusal did not name `estimate` | passed |

**Beyond the card:** only a stage line that counts for a row marks its tick for `coordinator`, so a `ci` or `push-pr` line does not. A log line has no size limit.

**Self-test time:** 57 s for 107 lines, measured on the delivery machine (limit 60 s).

**Files changed:** `bench/bench.py`, `bench/selftest.py`, `scripts/lint_plugin.py` (case names of check 24), `README.md` (Benchmark section), this card, the map.
