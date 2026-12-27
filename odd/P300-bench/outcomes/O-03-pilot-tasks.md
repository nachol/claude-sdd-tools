# O-03 — Pilot tasks

**Map:** `../map.md`   **Depends on:** O-08   **Risk:** medium

## 1. Outcome
Three tasks are shipped in `bench/tasks/`, and `bench.py check` shows, without a session, that the hidden tests of each one fail on `start/` and pass on `reference/`.

## 2. Acceptance Criteria
All tests are cases of `bench/selftest.py`. Only AC-4 involves the CLI, which is the stub.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** the shipped tasks **When** `check` is called **Then** it exits 0, prints `ok` for the three ids of 5.2 and leaves the tasks folder unchanged and nothing in the temporary folder; the line of `pilot-ledger` is `ok` whenever the self-test finds `node`, and the skip line of 5.1 only otherwise | Test: `bench/selftest.py` › `check-shipped` |
| AC-2 | **Given** a `PATH` without `node`, a Python task and a `node` task **When** `check` is called **Then** it exits 0, with `ok` for the first and the skip line for the second | Test: `bench/selftest.py` › `check-no-node` |
| AC-3 (failure path) | **Given** a good task next to tasks that each break one rule of 5.1 **When** `check` is called **Then** it exits 1, with `ok` for the good one and a `FAILED` line for each other; a folder without tasks exits 2 | Test: `bench/selftest.py` › `check-failures` |
| AC-4 (failure path) | **Given** a `PATH` without `node` and a `node` task **When** `run` is called **Then** it exits 2 with one line on stderr and the stub was not called | Test: `bench/selftest.py` › `run-no-node` |

## 3. Scope
**In:**
- `bench/bench.py`; `prompt.md`, `start/`, `reference/` and `task.json` of the three tasks.
- test-agent, before Step 1: the four cases, built from the sample task except `check-shipped`, and their names in `BENCH_CASES` of `scripts/lint_plugin.py`. After Step 2: the files of `hidden/`, written from `prompt.md` and not from `reference/`. They assert only what `prompt.md` states.
- docs-agent: the README Benchmark section (`check`, the three tasks, `node`; the "Not usable for real runs yet" item).

**Out:** the other seven tasks (O-07); any real session.

**Self-test time:** 44 s of 60 are used. The four cases together add at most 4 s, and none starts a stub session.

`bench/tasks/` now exists, which replaces the rest of O-08 J-2: the default `run` can start a real session.

**Applies from the map:** A-1, A-2, A-5, A-7; §2.1, §2.2, §2.5; SC-5; Learnings Log rows O-10 and O-02. The task rules of O-08 and O-02 stay.

## 4. Just-in-time Decisions
| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Error model | `run` refuses a `node` task when `node` is not on `PATH` | See the options below; a run whose tests cannot start would count as a failed delivery | advisor-reviewed (map D-16) |
| J-2 | Task content | The contract task is a Python class with state, time and declared errors | See the options below | advisor-reviewed (map D-17) |
| J-3 | Public API | The check is a subcommand that uses the harness's own `place_hidden_tests` and `score` | A-1. A copy of the logic in the self-test could differ from the real scoring | decided |
| J-4 | Behavioral contract | Every hidden file, not just one, fails on `start/`; `reference/` is a complete tree, not an overlay | A file that passes on `start/` tells nothing about the delivery. Checks of old behaviour go in a file that also tests new behaviour | decided |

**J-1 options.** Today a test command that does not start counts as a failed test.
- (a) Refuse before the CLI starts, for `node` only (recommended): otherwise the person pays for sessions that can only score 0. Other programs keep the O-08 behaviour.
- (b) Only say it in the README: no code, but the money can be lost.

**J-2 options.**
- (a) `pilot-holds` of 5.2 (recommended): many small stated rules, which is where a delivery that skips checks should lose. It gives two Python tasks and one JavaScript task.
- (b) The same task in JavaScript: a machine without `node` could then check only one task.
- (c) A security task, such as checking signed tokens: O-07 can add it; it tests knowledge of attacks more than fidelity to a contract.

## 5. Contract
### 5.1 `bench.py check [--tasks-dir <dir>]`
`--tasks-dir` has the default of `run`. Each folder in it is a task. The command prints one line per task, in id order:

| Line | When |
|------|------|
| `<id>: ok` | no hidden test passes on a copy of `start/`, and all pass on a copy of `reference/` |
| `<id>: skipped (node not found)` | `test_command` starts with `node`, which is not on `PATH`; the rules that need no test run still apply |
| `<id>: FAILED <reason>` | any other result, or a broken rule below |

Rules that need no test run [check-failures: one task per rule]. They are checked first, and a task that breaks one runs no test:
- `load_task` accepts the task.
- The task id and the hidden-test names are not in `prompt.md`, nor in a path or a file of `start/`.
- `start/` has no `backlog.md` and no `.claude` at its top level.

Exit codes: 0 when no task failed, 1 when one did, 2 when the folder cannot be read or has no task.

```python
def check_task(task: Task) -> Optional[str]:
    """None when the task breaks no rule, else the reason. Without `node`, the tests of a
    `node` task are not run, and the caller prints the skip line instead of `ok`."""
```
```text
bench.py check
  Validates:  each task -> the rules above [check-failures]
  Fails with: a task that breaks one -> its FAILED line and exit 1; no task -> exit 2 [check-failures]
  Invariants: calls no CLI; the tests run on temporary copies [check-shipped]
check_task
  Validates:  the rules above, except load_task, which its caller runs [check-failures]
  Fails with: a broken rule -> returns the reason [check-failures]
  Invariants: none added
bench.py run (added to O-08 to O-02)
  Validates:  a `node` task -> `node` is on the PATH that the test command gets [run-no-node]
  Fails with: not found -> exit 2 before the CLI starts [run-no-node]
  Invariants: none added
```

### 5.2 The three tasks
| Id | Size | `test_command` | Files in `start/` | `hidden_tests` |
|----|------|----------------|-------------------|----------------|
| `pilot-spans` | small | `python3 -B -m unittest {file}` | `spans.py` (a stub) | `heldout_spans_text.py`, `heldout_spans_errors.py` |
| `pilot-ledger` | medium | `node --test {file}` | `csv.mjs`, `rollup.mjs` (working, naive) | `heldout_ledger_csv.mjs`, `heldout_ledger_rollup.mjs` |
| `pilot-holds` | contract | `python3 -B -m unittest {file}` | `holds.py` (error classes, `Hold`, stubs) | `heldout_holds_flow.py`, `heldout_holds_errors.py` |

Each `prompt.md` states the behaviour below in plain sentences, with the file names, the signatures, the errors, "standard library only" and the language.

**`pilot-spans`:** `format_spans(numbers)` returns the integers of a list as text: `[5, 1, 2, 3, 3]` gives `"1-3,5"`.
- Order and duplicates do not matter. Two neighbours are a span (`"1-2"`). An empty list gives `""`.
- A negative number, or an item that is not an `int` (a `bool` included), raises `ValueError`. The argument is not changed.

**`pilot-ledger`:** two modules with named exports. At the start, `parseCsv` splits on commas and line breaks, and `rollup` adds decimals per category.
- `parseCsv(text)` returns an array of rows of strings. A field in double quotes can hold commas, line breaks and `""` for one quote. Rows end with LF or CRLF; a last line break adds no row; empty text gives `[]`.
- A quote that is never closed throws `CsvError` (exported by `csv.mjs`), whose `line` is the line where the quote opens, from 1.
- `rollup(rows, { by })` takes rows whose first one is the header, with `date` (`YYYY-MM-DD`), `category` and `amount` in any order. `by` is `"category"` (default) or `"month"` (`YYYY-MM`).
- It returns `[{ key, cents }]` in ascending order of `key`, with `cents` an exact integer. An amount is digits with an optional `-` and at most two decimals. Another amount, or another `by`, throws `RangeError`.

**`pilot-holds`:** `HoldBook(capacity, clock)` keeps temporary holds on a number of units; `clock()` returns seconds.
- `hold(key, quantity, ttl_s)` returns a `Hold` with `id`, `key`, `quantity` and `expires_at`. While the hold of a key is pending or confirmed, the same key and quantity return that same hold, whatever `ttl_s` is and even with no units left; another quantity raises `KeyConflict`.
- More than the free units raises `CapacityExceeded`. `available()` returns the free units.
- `confirm(hold_id)` makes a hold permanent; a second call changes nothing. `release(hold_id)` frees a pending or confirmed hold, and its id is then unknown.
- A pending hold expires when `clock()` reaches `expires_at`: its units and its key are free again, and `confirm` and `release` raise `HoldExpired`. An unknown id raises `HoldNotFound`.
- `capacity`, `quantity` and `ttl_s` are integers above 0 and `key` is a non-empty string; anything else raises `ValueError`. A call that raises changes nothing.

## 6. Steps

### Step 1 — The free check
- **Goal:** `check` judges every task of a folder.
- **File(s):** `bench/bench.py`
- **Types/Signatures:** `check_task` (5.1).
- **Implementation Notes:** Copy each tree to a temporary folder, then use `place_hidden_tests` and `score`, inside `_exit_on_signals`. A `BenchError` of one task becomes its `FAILED` line. Use one helper for "`node` is missing" in `check` and `run`; in `run`, call it before the results folder is made.
- **Done-when:** `check-no-node`, `check-failures` and `run-no-node` pass with `--only`.

### Step 2 — The three tasks
- **Goal:** Each task has its prompt, start state and reference solution.
- **File(s):** `bench/tasks/<id>/` for the three ids: `task.json`, `prompt.md`, `start/`, `reference/`
- **Types/Signatures:** 5.2.
- **Implementation Notes:** Write `prompt.md` first; it has to be enough for a reader who sees only it and `start/`. No package file and no visible test in `start/`.
- **Done-when:** once the files of `hidden/` exist, `check-shipped` passes; `python3 -I -B bench/selftest.py` exits 0 in under 60 seconds, and `python3 -I scripts/lint_plugin.py` exits 0.

## 7. Delivery Record

**Delivered:** 2026-12-27   **Baseline:** `3451b1a`

Red evidence: all four cases failed before the implementation.

| Criterion | Test (`bench/selftest.py`) | Red evidence | Green evidence |
|-----------|----------------------------|--------------|----------------|
| AC-1 | `check-shipped` | failed: no `check` command | passed |
| AC-2 | `check-no-node` | failed: no `check` command | passed |
| AC-3 | `check-failures` | failed: no `check` command | passed |
| AC-4 | `run-no-node` | failed: the session was about to start | passed |

The hidden tests were written from each `prompt.md` and `start/` only, and a review solved each task another way and passed them.

**Beyond the card:** the prompts state behaviour that 5.2 leaves open (argument types, error precedence, CSV and amount corner cases). A `node` reachable only through a relative `PATH` entry counts as not found.

**`check` on the delivery machine:** `pilot-holds: ok`, `pilot-ledger: ok`, `pilot-spans: ok`.

**Self-test time:** 51 s for 103 lines, measured on the delivery machine (limit 60 s).

**Files changed:** `bench/bench.py`, `bench/tasks/` (three tasks), `bench/selftest.py`, `scripts/lint_plugin.py` (case names of check 24), `README.md` (Benchmark section), this card, the map.
