# Implementation Plan — Benchmark history across versions

Governing spec: `specs/bench-history/spec.md`. "Spec N" below is a section of that file; S, H, SC, EC and NFR ids are its rules.

## Execution Order

```
Step 1 (history command) --> Step 2 (case names and lint pin)
```

## Phases

| Phase | File | Type | Description |
|-------|------|------|-------------|
| 1 | `00-overview.md` | Sequential | The `history` command, then its six self-test names and their lint pin |

## Dependencies Graph

```
bench/bench.py <-- bench/selftest.py (CASES) <-- scripts/lint_plugin.py (BENCH_CASES)
```

## Conventions

- Python 3.8, standard library only, no new import needed. Run Python with `-I -B`.
- Every refusal is a `BenchError`; `main` already turns it into one `bench:` line and exit 2. No message holds a path.
- Patterns are used with `re.fullmatch` and `[0-9]`, never `$` or `\d`.
- Never run `bench.py run`: it spends money. `history` and the self-test are free.
- Do not create or commit `bench/history.md`.
- README text (spec 8.3) belongs to `docs-agent` and has no step here.

---

## Step 1 — The `history` command

**Goal:** `bench.py history` appends one row for one plugin commit, or refuses and changes nothing.

**File(s):** `bench/bench.py`

**Types/Signatures:**

Constants, next to the related ones: `HISTORY_MAX_BYTES = 1048576`; `_NO_DATA = "no data"`; `_HISTORY_HEADER` (str, the header of spec 4.1); `_HISTORY_ROW_PATTERN` (str, one row of H2 without its `\n`, with a group for the commit).

```python
def _select_history(results: List[Dict[str, object]], version: str,
                    commit: Optional[str]) -> List[Dict[str, object]]: ...
def _history_row(selected: List[Dict[str, object]], version: str) -> str: ...
def _read_history(path: Path) -> Optional[bytes]: ...
def _write_history(path: Path, data: bytes) -> None: ...
def _history(options: argparse.Namespace) -> int: ...
```

```text
_select_history
  Validates:  none — internal, results come from parse_result; version and commit are
              checked by _history; commit None means any commit
  Fails with: no selected result, or two or more plugin commits -> BenchError
  Invariants: pure; the result is not empty and has one plugin_commit
_history_row
  Validates:  none — internal, inputs validated by _select_history
  Fails with: never fails
  Invariants: pure, no clock; changes no result; returns one line without "\n" that matches
              _HISTORY_ROW_PATTERN
_read_history
  Validates:  path -> existing folder; missing, or a regular file that is not a link, at most
              HISTORY_MAX_BYTES, UTF-8, exact header, then only rows (H2)
  Fails with: any difference, or a file that cannot be read -> BenchError
  Invariants: read-only; None means that the file is missing
_write_history
  Validates:  none — internal, data is built by _history
  Fails with: OSError of any step -> BenchError "the history cannot be written"
  Invariants: the file is replaced whole or not changed; a temporary file it created is not left
bench.py history (_history)
  Validates:  --plugin-version -> _PLUGIN_VERSION_PATTERN; --plugin-commit -> absent, or
              _COMMIT_PATTERN; --results-dir -> a readable folder whose *.json files all pass
              parse_result; --history -> _read_history
  Fails with: every refusal of S1, S3, S4 and H2 to H4 -> BenchError (exit 2)
  Invariants: calls no model and no CLI; reads no clock; old bytes are a prefix of the new file
```

Messages (S1 reuses those of `report`):

| Refusal | Message |
|---|---|
| version outside the pattern | `--plugin-version must be <x.y.z>` |
| commit outside the pattern | `--plugin-commit must be 40 lowercase hex characters` |
| no selected result | `no counted result matches the plugin version and commit` |
| several commits (S3) | `the results have more than one plugin commit: ` and the full commits, sorted, joined with `, `, then `; choose one with --plugin-commit` |
| folder of `--history` missing | `the folder of --history does not exist` |
| link or not a regular file | `--history is not a regular file` |
| too large, not UTF-8, wrong header or wrong row | `--history is not a benchmark history` |
| repeated commit (H3) | `the history already has a row for commit ` and the full commit |

**Implementation Notes:**
- Cells and their `no data` conditions: the row table of spec 4.1; the notes below say only how to get them.
- Order of checks: version, commit, result files, no selected result, several commits, history file (H2), repeated commit, write.
- Results: list the folder under `_path_check("--results-dir")` as `_report` does, keep the names ending in `.json`, and read them with `_read_inputs` and its `result file` kind. Do not read `.batch` files. An empty folder gives the "no selected result" refusal.
- Selection (S2): apply the version, `--plugin-commit` and `_counted` filters before the commits are compared (S3), so that a plain file or a filtered commit never counts as a second one.
- Figures: `arm_figures` and `review_figures` group by arm, so pass shallow copies with one common arm name. `arm_figures` does not filter by kind: give it only the `task` results. Without runs of a kind the function returns no item: handle that (EC-2).
- In review: count it from the delivery runs; no figure function has it.
- Seeded caught: `review_figures` leaves unreviewed runs out, so the cell is `no data` when there is no item or `not_reviewed` is not 0 (D-5).
- Cost: `cost_per_accepted`, printed with `%.2f` as `report` does.
- Median wall: quantize `Decimal(repr(wall))` to `_TENTH` with `ROUND_HALF_UP`, print with `format(..., "f")`, inside a `localcontext` set as in `render_report`. The default context fails on a very large wall.
- Date: the first 10 characters of the greatest `started_at`; the fixed format makes text order time order.
- History read: check the parent folder and the link (a dangling one too) before the file is opened; opening a pipe would block. Wrap path checks in `_path_check("--history")`. Read at most `HISTORY_MAX_BYTES + 1` bytes.
- History parse: compare the header as bytes, then split the rest on `\n` only. An empty rest is valid; otherwise it ends in `\n` and every line matches the pattern. `splitlines()` accepts other line breaks: do not use it to split. The date is checked by its pattern only, and the characters a cell must not hold are those of H2; a cell is not empty.
- Write: the temporary name is the whole file name plus `.tmp` (not `with_suffix`), opened with mode `xb`, then `os.replace`. Remove it on failure only if this call created it, and let a failed removal not hide the refusal, as `_report` does. A `.tmp` file that already exists makes the write fail and stays.
- Parser: a `history` subparser with `allow_abbrev=False`, the options and defaults of spec 3.5 built on `_HERE`; name the command in the parser description too.
- Print the success line of spec 3.4 only after the rename.
- Module docstring: add the usage line of spec 3.4 and mention the command in the summary.
- `BenchError` docstring: it says that a message has no value taken from a file; state the exception for the commit ids of `history`.

**Done-when:** in a temporary folder with one counted result file, a first call exits 0, prints the success line and creates the header and one row; the same call again exits 2 and leaves the bytes unchanged. `python3 -I -B bench/bench.py history` exits 2 with one `bench:` line. `python3 -I -B bench/selftest.py` still exits 0.

---

## Step 2 — The six case names and their lint pin

**Goal:** the self-test has the six cases of spec 1.2, and lint check 24 requires each of them.

**File(s):** `bench/selftest.py`, `scripts/lint_plugin.py`

**Types/Signatures:**

Six functions `case_history_*(case: Case) -> None` with entries in `CASES`, and the same six names in `BENCH_CASES`: `history-row`, `history-missing`, `history-mixed`, `history-repeated`, `history-file`, `history-rejects`.

```text
case_history_* and the BENCH_CASES entries
  Validates:  none — internal, called by the self-test runner and by check_bench_contract
  Fails with: a broken rule -> Failed, which the runner prints as a FAILED line
  Invariants: write only below the temporary folder of the case
```

This step delivers the six cases complete, not only their names. Each rule has one case that proves it:

| Case | Rules it covers |
|---|---|
| `history-row` | SC-1, H1, EC-1, EC-4, EC-5, NFR-1; a task run three times counts 3; models sorted without repeats; a median that ends in an exact tie rounds up; results of two arms in one row; the defaults of spec 3.5 |
| `history-missing` | SC-2, EC-2; fixtures F1 to F7 of spec 4.1, one results folder and one history file each, the whole row compared |
| `history-mixed` | SC-3, EC-6; the message names both full commits and `--plugin-commit`; the row made with `--plugin-commit` has only the figures of that commit; a plain file is not a second commit |
| `history-repeated` | SC-4; another commit with the same first 7 characters is accepted |
| `history-file` | SC-5, EC-7; each refusal of EC-8, and a dangling link, an empty file, an empty cell and a `\r` in a cell; a `.tmp` that was there stays; H4: a write that fails midway leaves the old bytes and no `.tmp` |
| `history-rejects` | SC-6, EC-3; each refusal of S4, a commit that no result has included; a missing folder of `--history`; no message holds the path of the case |

**Implementation Notes:**
- Every refusal compares the whole `bench:` line with the message table of Step 1. An exit code alone proves nothing: without the command, argparse also exits 2 with one line.
- No CLI: call with `cli=None`, so that `claude` on PATH is the stub, and check that `case.calls()` is empty.
- The two files change together: lint fails on a pinned name without an `ok` line.
- Build result files with `make_result` and `make_review_result`. Their default `contamination` is not counted: set `contamination` to `clean`, and for a delivery run also a `deliverable` other than `not checked`. A figure for In review or Fix passes needs `route` and `unit_status` set together, and `fix_passes`; all three are null by default.
- Every call passes `--results-dir` and `--history` below `case.root`, so that no case touches `bench/history.md`. Check the defaults through `case.probe` on the parser, without running the command.
- For the write that fails midway use the file size limit of `case_report_write_fails`.
- The expected texts are written in the cases, not built with functions of the harness.

**Done-when:** `python3 -I -B bench/selftest.py` exits 0 within 120 s with `<name>: ok` for the six names; each of the six prints `FAILED` when run with `--only <name> --bench <file>`, where the file is a copy of `bench/bench.py` from before Step 1, kept outside the repository; `python3 -I -B scripts/lint_plugin.py` exits 0; `git status` shows no `bench/history.md`.

---

## Delivery Checklist

- [ ] All steps completed and verified against their Done-when criteria
- [ ] No compiler/interpreter errors
- [ ] All exported symbols have doc comments
- [ ] No internal types leaked through public API
- [ ] Code follows project conventions defined above
