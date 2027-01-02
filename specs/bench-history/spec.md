# Spec — Benchmark history across versions (P400-bench-history)

## 1. Problem Statement
`bench/results/` is git-ignored and a report covers the result files of one machine, so two versions of the plugin cannot be compared later. The maintainer needs one versioned row per measured plugin commit.

### 1.1 Constraints
- **Hard:** `history` calls no model and no CLI; Python 3.8, standard library only; lint check 24 limits the self-test to 120 s; no real benchmark row is committed (result files are not committed, so a row could not be checked).
- **Soft:** reuse the figure functions of `report`.

### 1.2 Success Criteria
| # | Criterion | Metric | Verification Method |
|---|-----------|--------|---------------------|
| SC-1 | A row with every figure | whole file equal to an expected text | self-test `history-row` |
| SC-2 | A missing figure is `no data` | whole row equal | self-test `history-missing` |
| SC-3 | Two commits are never mixed | exit 2, nothing written | self-test `history-mixed` |
| SC-4 | A repeated commit is refused | exit 2, bytes unchanged | self-test `history-repeated` |
| SC-5 | Existing rows are kept, a bad file is refused | old bytes are a prefix; bad file unchanged | self-test `history-file` |
| SC-6 | Invalid input writes nothing | exit 2 | self-test `history-rejects` |

### 1.3 Glossary
| Term | Definition |
|------|-----------|
| Counted | the `Counted` cell of `report` is `yes` (`_counted`) |
| Selected | a result that rule S2 of 4.1 takes |
| Delivery run / review run | a selected result of `kind` `task` / `diff` |

## 2. Chosen Solution
A fifth command of `bench/bench.py`, `history`, reads the result files, selects the results of one plugin version, and appends one row to a Markdown file.

### 2.1 Why This Solution
`parse_result`, `arm_figures`, `review_figures` and `cost_per_accepted` already define every figure; the row reuses them.

### 2.2 Key Design Decisions
See Appendix A.

### 2.3 Decision Validation Table
| Assumption | Evidence / Source | How to falsify | Impact if wrong |
|---|---|---|---|
| Result files record how a unit ended | `unit_status` in `_RESULT_KEYS`; `parse_result` refuses a file without it | read a result file | `run` would have to write it |
| A plain result has no plugin commit | `plugin_commit: null` in the pilot's plain files | read a plain file | plain runs would enter rows |

## 3. Public API Contract

### 3.1 Module Structure
- `bench/bench.py` — the command.
- `bench/selftest.py` — the six cases.
- `scripts/lint_plugin.py` — the six names in `BENCH_CASES`.
- `README.md` — the command and the release step.
- `bench/history.md` — **not committed**; the first successful call creates it.

### 3.2 Types and Enums
N/A — no new type.

### 3.3 Error Model
Every refusal is a `BenchError`: one `bench:` line on stderr, exit 2, no history file written or changed. A message holds no absolute path; it may hold commit ids (S3, H3). An invalid result file is reported with the message `report` uses.

### 3.4 Primary API
```
bench.py history --plugin-version <x.y.z> [--plugin-commit <40 hex>] [--results-dir <dir>] [--history <file>]
```
Success: exit 0, one stdout line `history: added <x.y.z> <first 7 of the commit>`.

### 3.5 Configuration
| Parameter | Type | Default | Valid Range | Description |
|---|---|---|---|---|
| `--plugin-version` | text | required | `_PLUGIN_VERSION_PATTERN` | which results make the row |
| `--plugin-commit` | text | none | `_COMMIT_PATTERN` | keeps only the results of this commit |
| `--results-dir` | path | `bench/results` | a readable folder | as in `report` |
| `--history` | path | `bench/history.md` | a missing or regular file in an existing folder | the history file |

### 3.6 Configuration Validation Rules
See S4 and H1–H3 in 4.1.

### 3.7 Configuration Logging Format
N/A — the command logs no configuration.

## 4. Behavioral Contract

### 4.1 Core Flows
**Selection**
- **S1.** The command reads the entries of `--results-dir` whose name ends in `.json`, and passes each through `parse_result` as `report` does. One invalid entry refuses the command. No other entry is read (`.batch` files and subfolders are not).
- **S2.** A result is selected when all hold: `plugin_commit` is not null; `plugin_version` equals `--plugin-version`; `plugin_commit` equals `--plugin-commit` when that is given; it is Counted. The arm plays no part. A plain-arm file has `plugin_commit` null, so it is never selected and never counts as a second commit.
- **S3.** Selected results with two or more different `plugin_commit` values refuse the command; the message names each full commit and `--plugin-commit`.
- **S4.** A `--plugin-version` or `--plugin-commit` outside its pattern, a `--results-dir` that cannot be read, or no selected result refuses the command.

**Row** — `| Date | Plugin | Commit | Models | Tasks run | Accepted | In review | Hidden tests | Cost per accepted (US$) | Median wall (s) | Fix passes | Seeded caught |`

| Cell | Value | `no data` when |
|---|---|---|
| Date | the UTC date of the latest `started_at` of the selected results | never |
| Plugin | `--plugin-version` | never |
| Commit | the full 40 hex characters of `plugin_commit` | never |
| Models | the names in `models` of the selected results, sorted, without repeats, joined with `, ` | no selected result names a model |
| Tasks run | the number of delivery runs (a task run three times counts 3) | never |
| Accepted | the delivery runs with `accepted` true | never |
| In review | the delivery runs with `unit_status` `in-review` | no delivery run, or one has `unit_status` null |
| Hidden tests | `<passed>/<total>` summed over the delivery runs | no delivery run, or one has `hidden_passed` null |
| Cost per accepted (US$) | summed `cost_usd` of the delivery runs / Accepted, printed as `report` prints it (`%.2f`) | Accepted is 0, or a delivery run has `cost_usd` null |
| Median wall (s) | median `wall_s` of the delivery runs, one decimal, half up | no delivery run |
| Fix passes | summed `fix_passes` of the delivery runs | no delivery run, or one has `fix_passes` null |
| Seeded caught | `<caught>/<seeded>` summed over the review runs | no review run, or one has `seeded_caught` null |

**Fixtures of `history-missing`** (one folder each, the whole row compared)

| Fixture | Results | Cells that are `no data` |
|---|---|---|
| F1 | one reviewed review run | In review, Hidden tests, Cost, Median wall, Fix passes; Tasks run and Accepted are `0` |
| F2 | one delivery run with `models` empty | Models, Seeded caught |
| F3 | one delivery run with `route`, `unit_status` and `fix_passes` null | In review, Fix passes, Seeded caught |
| F4 | one `in-review` delivery run with `fix_passes` null | Fix passes, Seeded caught |
| F5 | one delivery run with `deliverable` `none` and `hidden_passed` null | Hidden tests, Cost (Accepted `0`), Seeded caught |
| F6 | one accepted delivery run with `cost_usd` null | Cost, Seeded caught |
| F7 | an accepted delivery run, a reviewed review run and a review run with `seeded_caught` null | Seeded caught |

**History file**
- **H1.** A missing file is created as the header below followed by the row.
- **H2.** An existing file must be: not a symbolic link, a regular file, at most 1048576 bytes, UTF-8, the header byte for byte, then zero or more rows. The file is split on `\n` only. A row ends in `\n` and is: `| `, a date `[0-9]{4}-[0-9]{2}-[0-9]{2}`, `_PLUGIN_VERSION_PATTERN`, `_COMMIT_PATTERN`, then nine non-empty cells without `|`, `\r` or `\n`, all separated by ` | `, then ` |`. Anything else refuses the command.
- **H3.** A row of the file with the same 40-hex commit refuses the command.
- **H4.** The new content is the old bytes plus the row and `\n`, written to `<history>.tmp` and renamed over the file. A write that fails refuses the command (`the history cannot be written`).

Header (each line ends in `\n`):
```
# Benchmark history

One row per plugin commit, added by `bench.py history`.

| Date | Plugin | Commit | Models | Tasks run | Accepted | In review | Hidden tests | Cost per accepted (US$) | Median wall (s) | Fix passes | Seeded caught |
|---|---|---|---|---|---|---|---|---|---|---|---|
```

### 4.2 Edge Cases
| # | Scenario | Expected Behavior | Case |
|---|----------|-------------------|------|
| EC-1 | plain, contaminated and other-version files, a `.batch` file and a subfolder with an old-format `.json` next to the selected ones | left out of every figure, no refusal | `history-row` |
| EC-4 | the CLI stub | records no call | `history-row` |
| EC-5 | a successful call | prints the line of 3.4 | `history-row` |
| EC-6 | two commits of one version; then `--plugin-commit` with one of them | refusal that names both; then that commit's row | `history-mixed` |
| EC-7 | header only | a row is appended | `history-file` |
| EC-8 | a symbolic link; a folder; over 1048576 bytes; not UTF-8; wrong header; bad row; no final newline; `<history>.tmp` already there (the write fails) | refused, the file unchanged | `history-file` |
| EC-2 | only review runs selected | delivery cells as in the table; Tasks run and Accepted `0` | `history-missing` |
| EC-3 | a result file without a key of version 1 | refused as by `report` | `history-rejects` |

### 4.3 Concurrency and Thread Safety
N/A — a hand-run command; two calls at once are not supported.

### 4.4 Shutdown and Lifecycle
N/A — one short process.

## 5. Non-Functional Requirements
| # | Category | Requirement | Threshold | Verification |
|---|----------|-------------|-----------|-------------|
| NFR-1 | Determinism | the row MUST NOT depend on the clock | same files, same bytes | `history-row` compares the whole file with fixed dates of 2026 |
| NFR-2 | Compatibility | Python 3.8 | parses | lint check 24 |

## 6. Internal Mapping
Figures: `arm_figures` over the delivery runs with one common arm name; `review_figures` over the review runs, likewise, and the Seeded caught cell is `no data` when its `not_reviewed` is above 0; `cost_per_accepted`.

## 7. Explored and Discarded
- **`--commit` as the only selector** — discarded: a release is named by its version; the commit only narrows it.
- **Committing a header-only file** — discarded: the create path needs no shipped state.
- **A new result key for the end state** — discarded: `unit_status` already holds it.

## 8. Implementation Notes
### 8.1 Critical Behaviors
S2 leaves plain files out before S3 looks at commits. H2 is checked before anything is written.

### 8.2 Dependency Initialization
N/A — no dependency.

### 8.3 Documentation Deliverables
| Document | Content | Location |
|---|---|---|
| README | the command line; the columns; that `--plugin-commit` picks one commit when several carry the version; the release step: run the tasks with `--arm variant --plugin-ref v<x.y.z>`, then `history --plugin-version <x.y.z>`, then commit `bench/history.md` (named in backticks, not linked: the file is not shipped) | `### Benchmark` |
| Module docstring | the usage line | `bench/bench.py` |

## 9. Spec Validation Checklist
- [x] Every success criterion has a verification method
- [x] Every parameter has a default and a valid range
- [x] Every refusal states when it happens
- [x] No TBD, no contradiction between sections

## Appendix A. Decision Log
| ID | Phase | Question | Decision | Source | Rationale / advisor notes |
|----|-------|----------|----------|--------|---------------------------|
| D-1 | 1 | Must `run` record the end state? | No; `unit_status` exists | from-evidence | advisor agrees |
| D-2 | 2 | What selects the results? | `--plugin-version`; plugin commit not null; Counted; any arm | advisor-reviewed | a selector is needed once two versions share the folder |
| D-3 | 2 | Runs or distinct tasks? | delivery runs | advisor-reviewed | matches Accepted and the cost figure |
| D-4 | 2 | Commit identity | full 40 hex in the row | advisor-reviewed | exact match, no prefix |
| D-5 | 2 | Figures with a missing value | one `no data` rule per cell, table in 4.1 | advisor-reviewed | `report` leaves unreviewed runs out of its seeded figure; the row does not, so that a partial sum never looks whole |
| D-6 | 2 | Ship the file or create it? | create on first call | advisor-reviewed | |
| D-7 | 2 | `--history` option | yes | advisor-reviewed | tests and a trial outside the repository |
| D-8 | 3 | How are two commits of one version told apart without moving files? | optional `--plugin-commit` | advisor-reviewed | `current` runs `main`, so this is the normal state |

## Appendix B. Open Questions for the Requester
None.
