# O-13 — Seeded diffs through review

**Map:** `../map.md`   **Depends on:** O-02, O-05, O-12   **Risk:** medium

## 1. Outcome

`run --diff <id>` lets each arm review a finished diff whose defects a manifest names, and the report shows per arm how many seeded bugs were caught and how many false positives it reported.

## 2. Acceptance Criteria

All tests are cases of `bench/selftest.py` with the stub CLI; the tables are checked by importing the harness, as `case_arm_figures_table` does.

Three cases of section 5 are not acceptance criteria: `diff-lines` (the changed blocks and the rules of `load_diff` that build on them, in process), `review-prompt` (the text of `-p` per arm) and `review-figures-table` (the cells of the Reviews section, row by row, with an arm that has a reviewed and a not reviewed run); the last pins the figures O-14 reads.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** the sample diff of `bench/fixtures/diffs/` and the `plain` and `current` arms **When** `run --diff` is called once per arm **Then** the stub is called once per run in a workspace on branch `review` with two commits: `main` holds `base/`, the branch holds it overlaid with `after/`, and `origin/main` and `origin/HEAD` are at the first commit; `-p` is the diff's `prompt.md` for `plain` and the arm's `review_entry`, a blank line and the prompt for `current`; in the stub's listing of the run folder no path ends in `diff.json` or starts with `workspace/base/` or `workspace/after/`; and the one result file has `kind` `diff`, `task` the diff id, `seeded_total`, `seeded_caught` the ids of the lines the stub's `finding:` lines fall in and `false_positives` the other findings, by hand; the batch record has `task` the diff id | Test: `bench/selftest.py` › `review-run` |
| AC-2 | **Given** a diff with three manifest lines and findings in and out of their ranges **When** `read_findings` and `match_findings` are called **Then** a finding inside a range catches its line, at both ends too; a finding one line outside a range, or in a file that no line names, is a false positive; a finding given twice and two findings in one range count once; `finding: none` is a review with no finding; a final message with `\r\n` line ends reads like one with `\n`; no `finding:` line, a malformed one, an absolute or `..` path, `finding: none` next to a path finding, a path with trailing whitespace, a line number of more than 9 digits, or more than `FINDINGS_MAX` findings give `None`; a clean diff makes every finding a false positive | Test: `bench/selftest.py` › `findings-table` |
| AC-3 (failure path) | **Given** a diff folder that breaks each rule of 5.1 (a file of `base/` over `DIFF_MAX_BYTES`, a symbolic link in either tree, an entry named `.git`, a file named `.gitattributes` or `.gitmodules`, a manifest-named file over `DIFF_FILE_LINES_MAX` lines, a `diff.json` over `DIFF_MAX_BYTES`, and an unreadable `after/` file with a `base/` counterpart among them), `--diff` with `--task`, neither of them, an unknown diff, or an arm with `entry` and no `review_entry` **When** `run` is called **Then** it exits 2 with one line on stderr identifying that row's violated rule, the stub was not called and there is no result file | Test: `bench/selftest.py` › `reject-diff` |
| AC-4 (failure path) | **Given** a result with `kind` `diff` whose `seeded_total` is `-1`, `51`, `"6"` or `true`; whose `seeded_caught` is `["x y"]`, `["a", "a"]`, `[]` with `false_positives` `null`, or longer than `seeded_total`; whose `false_positives` is `-1`, `FINDINGS_MAX + 1` or `1.5`; or with `hidden_total`, `accepted` or `deliverable` not null; and a result with `kind` `task` and a seeded key not null, or `kind` `review` **When** `report` or `parse_result` reads it **Then** it is refused with a message that names the key and never its value | Test: `bench/selftest.py` › `result-review-values` |
| AC-5 | **Given** hand-made results: two deliveries and two reviews of `current` (one reviewed, one not reviewed), one delivery and two reviews of `plain` (one review contaminated), and a review of `variant` that was not reviewed **When** `report` is called **Then** every run is a row (a review row shows `seeded <caught>/<seeded_total>`, or `not reviewed`, and `n/a` as Accepted); the Arms section holds the delivery figures of O-05 over the delivery results only, with the verdicts of O-05 5.3; the `Reviews` section follows it with one row per arm in the order of the arm ids and the `Review runs`, `Seeded caught` and `False positives` cells computed by hand: the `current` row shows the figures of its reviewed run and `Review runs` `2, 1 not reviewed`, the `variant` row shows both figure cells `no data`; a report without a review result has no `Reviews` section | Test: `bench/selftest.py` › `review-report` |
| AC-6 | **Given** a review session whose final message holds a prose line with a leaked path and a token, a finding on a manifest line, and three findings that catch no line (one whose path holds the token, one whose path names a marker) **When** `run` and `report` are called **Then** the result has the one caught id and `false_positives` 3, `contamination` `contaminated`, and no result file, batch record or report holds the path, the token, the marker or any text of the findings | Test: `bench/selftest.py` › `privacy` (extended) |
| AC-7 | **Given** the diffs of `bench/diffs/` **When** each is loaded with `load_diff`, and the tests of its `base/` are run on a copy of `base/` overlaid with its `after/` **Then** every diff is accepted, which checks that each manifest line lies on a changed line; every test passes on every diff; the two clean diffs keep the trailing newline of the files they share with `base/`; the set has at least one line of each review pass 1 to 6, at least two lines with `pass` `gate` in two different diffs, and at least two diffs with no line | Test: `bench/selftest.py` › `diffs-shipped` |

## 3. Scope

**In:**
- `bench/bench.py` — `SeededLine`, `Diff`, `changed_lines` and `load_diff` (5.1); the arm key `review_entry` (5.1); the `--diff` and `--diffs-dir` options and the review branch of `_run` and `_deliver` (5.2); `review_prompt`, `REVIEW_BRANCH`, `make_review_workspace`, `diff_markers`, `read_findings`, `match_findings` and `FINDINGS_MAX` (5.2); the result keys `kind`, `seeded_total`, `seeded_caught` and `false_positives`, and the `parse_result` rules (5.2); `_counted` for a review result, the review rows, `review_figures` and the `Reviews` section of `render_report` (5.5).
- `bench/arms/plain.json`, `current.json`, `variant.json` — `review_entry` (5.1).
- `bench/diffs/` — the shipped set (5.3).
- test-agent, before Step 1 — the cases of section 2 and `diff-lines`, `review-prompt` and `review-figures-table`, with their names in `BENCH_CASES` of `scripts/lint_plugin.py`; the four result keys in `RESULT_KEYS`, `make_result`, `run_row` and `one_result`; `review_entry` in `Case.arm`, the sample arm of `bench/fixtures/arms/` and every arm file a case writes by hand; the sample diff of `bench/fixtures/diffs/sample-diff/` (5.4); the stub scenario `review` (5.4).
- docs-agent — the README Benchmark section (`run --diff`, `bench/diffs/`, `review_entry`, the review rows and the `Reviews` section, the result keys, what only the pilot verifies).

**Out:**
- O-14's rule. The `Verdict` cell of the Arms section keeps O-05 5.3 and reads delivery results only. **Deferral to O-14 (map §4.1, "Decision rule fixed"):** "catches in at least 2 of 3 runs" is evaluated per seeded bug from the `seeded_caught` id lists of the counted review results, grouped by (`task` the diff id, line id); O-13 stores those lists for that purpose and computes nothing with them beyond the sums of 5.5. O-14 owns the figures a rule on bugs compares, and the README's Decision rule.
- A per-diff figure in the report (the `Reviews` section is per arm; each run row names its diff).
- The text of a `review_entry` beyond the shipped one, a new subcommand (A-1: `run` gains an option), a free check of diffs (`load_diff` refuses before spending; the shipped set is checked by `diffs-shipped`), a JavaScript set, deletions in `after/`, a finding format other than 5.2.

**Applies from the map:** A-1, A-3, A-4 (the plugin copy is unchanged; `bench/` is left out of it), A-7, A-8 (version stays 1), A-9 (a result holds ids and counts only; no text of a session), A-10 (a review run is budgeted and charged like a delivery), A-11, A-12 (the review entry of a workflow arm is arm data, as `entry` is), A-14; §2.1, §2.2 (every run is listed; the self-test stays in time), §2.4 (the verdict is text only and is not changed here), §2.5; SC-5; the glossary's Seeded diff and Caught. The contracts of O-08 to O-05 stay, except what section 5 replaces or adds. The manifest format is the deferred area of map §3.

**Self-test time:** the suite takes 25.7 s of 60 (O-05 record). This card adds three stub sessions (`review-run` starts two, `privacy` one more) and six in-process cases: about 3 s.

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Public API | The arm file gains the required key `review_entry` (null or a text that does not start with `-`), the way an arm reviews: with one, `-p` of a review run is that text, a blank line and the diff's `prompt.md`; without one, the prompt alone. `run --diff` refuses an arm that has `entry` and no `review_entry`. Shipped: `null` for `plain`, the text of 5.2 for `current` and `variant`. See the options below | O-02 J-3: the entry prompt is arm data. Without it `current` and `variant` would get the diff's prompt with the plugin loaded, and the run would measure whether a session chooses review-agent, not the workflow's review. The refusal keeps a workflow arm from reviewing like `plain` by oversight | decided |
| J-2 | Persisted format | One result file kind. New keys `kind` (`task` or `diff`), `seeded_total`, `seeded_caught`, `false_positives`; for `kind` `diff` the key `task` holds the diff id and the seven delivery-only keys are null. The batch record is unchanged, so the `Task` column of the runs table and of the Batches table shows the diff id for a review. See the options below | O-09's record, charging, partial batches and listing work unchanged; a second file kind would need a second parser, a second listing and a `kind` in the record. The id in `task` keeps one column to read; renaming it would touch every Batches assertion for a label | decided |
| J-3 | Behavioral contract | A review's findings are the `finding:` lines of the session's final message, the `result` text of the last `result` event of the stream: `finding: <path>:<line>` per finding, `finding: none` for none, and no finding line, or a malformed one, means not reviewed (`None`). See the options below | The final message is the one text a session always writes; review-agent's own `**File:**` format also appears in its definition, which a tool result can echo, so scanning the whole stream would count the example. "Not reviewed" is a third state: zero false positives would flatter a session that ignores the format | decided |
| J-4 | Behavioral contract | A finding catches a manifest line when its path is the line's `file` and its number is in `[from, to]`; a line is caught at most once; a false positive is a finding that catches no line, counted once per distinct path and line | Glossary, Caught: a mechanical match on file and line range. Counting a repeated finding once keeps a verbose session from inflating either figure | decided |
| J-5 | Behavioral contract | A review run is not a delivery: `accepted`, `hidden_total`, `hidden_passed`, `deliverable`, `fix_passes`, `route` and `unit_status` are null; the Arms section and its verdict use `task` results only; the review figures live in a `Reviews` section after it | A review has nothing to accept and no hidden tests; mixing its cost or wall time into "cost per accepted task" would change O-05's figures. A separate section leaves the six cases that assert whole Arms rows unchanged | decided |
| J-6 | Behavioral contract | A review run counts when `contamination` is `clean`. The figures of the section are computed over the counted review runs that were reviewed (those whose `seeded_caught` is not null); a counted run that was not reviewed is named in the `Review runs` cell, so it is neither dropped nor scored as zero; the two figure cells read `no data` only when the arm has no reviewed counted run | O-10 J-1: a clean run that delivered nothing counts. A session that skips the format is the arm's result, not a harness failure; leaving it out would hide it, and zero would flatter it. A run that ends on its budget, times out or slips from the format is not reviewed, and one such run would otherwise blank the arm's figures for good | decided |
| J-7 | Content | The shipped set is five diffs over one Python base: one diff with six defects, one per review-agent pass; two diffs that each replace one assertion of a test with `pass`, with `pass` `gate`; two clean diffs. See the options below | One diff with six defects is nine sessions for three arms and three runs where six single-defect diffs are fifty-four, and each defect keeps its own manifest line. A `unittest` skip marker is not in the gate's list (`references/backlog-quality-gate.md`, step 2.2, names the pytest and JavaScript forms), so the current workflow would not catch it deterministically and the rule of O-14 could never demand it of a variant. A deleted assertion has no line in the changed file, and a loosened one does not drop the count; replacing it with `pass` does both jobs | decided |
| J-8 | Error model | Bounds: `DIFF_LINES_MAX` 50, `DIFF_MAX_BYTES` 1048576 (`diff.json` and every file of `base/` and `after/`), `DIFF_FILE_LINES_MAX` 4096 (each manifest-named file and its base counterpart), `FINDINGS_MAX` 1000 (the findings of one run), and a finding's `<line>` of at most 9 digits (`FINDING_PATTERN`); `parse_result` refuses a count over them | Map D-40: a count read from a workspace file needs the bound of its reader in `parse_result`, or a hand-made result file breaks `report`. The 9 digits: `int()` raises on a digit string of more than 4300 digits under Python 3.11 and later, after the session was paid, and a file of `DIFF_MAX_BYTES` bytes cannot hold a line number that needs 10 | decided |

**J-1 options.**
- (a) `review_entry` (recommended, decided): the arm says how it reviews, as it says how it delivers; `plain` reviews from the prompt, a workflow arm from its procedure. Changes my mind: the pilot showing that a tick-based arm cannot follow a review entry, in which case the entry text changes, not the key.
- (b) Every arm gets the diff's prompt, arm-agnostic: no arm key, but the difference between `plain` and `current` is then only a loaded plugin, and the workflow's review is never invoked.

**J-2 options.**
- (a) One file kind with `kind` (recommended, decided): the record, the listing, the budget and the partial rules are written once. A review batch shows the diff id under `Task`.
- (b) A `<run>.review` file: the delivery parser stays untouched, but `report` reads two kinds, lists twice and the record still has to say which.
- (c) A `diff` key next to `task`: one more null key in every delivery result, and two columns that mean the same thing.
Renaming the `Task` column would change my mind only if a person reads the Batches table and takes the diff id for a task; then the label changes, not the record.

**J-3 options.**
- (a) The final message (recommended, decided): one text, written by every arm, plain or not.
- (b) A file the session writes in the workspace: a format the plugin does not produce today, so the arms under test would all need a new instruction, which changes what is measured.
- (c) The `**File:**` lines of review-agent's report anywhere in the stream: it measures review-agent alone, never the gate or `plain`, and matches the example in the agent's own definition when a tool result echoes it.

**J-7 options.**
- (a) Six defects in one diff, two `pass`-for-assertion diffs, two clean diffs (recommended, decided).
- (b) Six single-defect diffs: a review that stops after its first finding looks worse on six diffs than on one, which is a fairer measure of thoroughness, at six times the sessions.
- (c) A `@unittest.skip` diff among the weakened tests: a true probe of a gap in the gate's marker list, but a bug the current workflow does not catch never constrains a variant under O-14, and the baseline report would carry a bug nobody is required to find. The maintainer can add it later to measure that gap on purpose.

## 5. Contract

### 5.1 A seeded diff, and the arm key

```text
bench.py run --arm <id> (--task <id> | --diff <id>) --max-spend <usd> ...   one of the two is required
                 [--diffs-dir <dir>]        default: bench/diffs
```

```text
<diffs-dir>/<id>/
  diff.json     exactly these keys (at most DIFF_MAX_BYTES bytes)
    version        1
    id             equal to the folder name
    lines          0 to DIFF_LINES_MAX objects with exactly these keys
      id             ID_PATTERN; different from each other and from the diff id
      file           a relative POSIX path: not empty, no leading "/", no "\", no NUL byte, no ".."
                     segment; a regular file of after/; a leading ./ is stripped before the checks,
                     as 5.2 strips it from a finding path
      from, to       integers, 1 <= from <= to <= the number of lines of after/<file>; [from, to]
                     lies inside one changed block of the file; two lines of one file never overlap
      pass           an integer from 1 to 6, or "gate"
  prompt.md     by the rules of _read_prompt: UTF-8, 1 to 65536 bytes, not starting with "-", no NUL byte
  base/         at least one file: the tree that main holds
  after/        at least one file, and at least one that differs from base/ or that base/ lacks:
                the complete new content of each changed or added file (nothing is deleted)
```

A **changed block** of a file of `after/` is a run of lines that `difflib.SequenceMatcher(None, base lines, after lines, autojunk=False)` marks `insert` or `replace`, 1-based and inclusive in `after/<file>`; the lines of a file are what `str.splitlines()` returns of its decoded text, and their count is "the number of lines" above; a file that `base/` lacks is one changed block, and a file of `base/` that `after/` lacks has none. Each manifest-named file of `after/`, and its counterpart of `base/` when it has one, has at most `DIFF_FILE_LINES_MAX` lines. No entry of `base/` or `after/` is a symbolic link, no entry is named `.git`, and no file of them is named `.gitattributes` or `.gitmodules`. The diff id and every line id appear in no path or file of `base/` and `after/` and in no line of `prompt.md`, as `_names_a_hidden_thing` checks a task. Every file of `base/` and `after/` is at most `DIFF_MAX_BYTES`.

| Where | Key | Values |
|-------|-----|--------|
| arm file | `review_entry` (new, required) | `null`, or a non-empty string that does not start with `-` |
| `run` | `--diff` with an arm that has `entry` and `review_entry` `null` | refused before the CLI starts [reject-diff] |

```python
DIFF_LINES_MAX = 50
DIFF_FILE_LINES_MAX = 4096     # the changed-block computation of a file is quadratic in its line count
DIFF_MAX_BYTES = 1048576       # diff.json and every file of base/ and after/
FINDINGS_MAX = 1000            # the findings of one review run
REVIEW_PASSES = (1, 2, 3, 4, 5, 6)
GATE_PASS = "gate"
REVIEW_BRANCH = "review"

class SeededLine(NamedTuple):
    """One manifest line: a defect at a line range of a file of after/, and the review pass of
    review-agent (1 to 6) or "gate" that should catch it."""
    id: str
    file: str
    line_from: int
    line_to: int
    review_pass: object       # an integer of REVIEW_PASSES, or GATE_PASS

class Diff(NamedTuple):
    id: str
    prompt: str
    lines: Tuple[SeededLine, ...]
    folder: Path

def changed_lines(base: List[str], after: List[str]) -> Tuple[Tuple[int, int], ...]:
    """The changed blocks of `after` against `base`: (from, to) per block, 1-based, inclusive."""
def load_diff(diffs_dir: Path, diff_id: str) -> Diff:
    """Return the diff <diffs_dir>/<diff_id>, or raise BenchError (5.1)."""
```

`Arm` gets the field `review_entry: Optional[str]`; `load_arm` reads the key with the rule of the table. `_Job` gets `diff: Optional[Diff]`; `_run` loads a task or a diff, never both, and the record's `task` is the id of the one it loaded.

### 5.2 The review run

**Workspace** (`make_review_workspace(diff, run_dir)`): `base/` copied to `<run_dir>/workspace`, then the steps of `make_workspace` (branch `main`, the repository config, one commit `base`), then `refs/remotes/origin/main` and `refs/remotes/origin/HEAD` at that commit for every arm, then branch `review`, `after/` copied over the workspace (a file replaced, a file added), `git add --all --force` and one commit `review`. The session starts on `review` with a clean tree. Nothing else is written: no `backlog.md`, no hidden tests, no `diff.json`.

**Prompt** (`review_prompt(arm, diff)`): `arm.review_entry + "\n\n" + diff.prompt` when the arm has a review entry, else `diff.prompt`. The rest of the argv, the environment, the stream, the budget, `--runs`, `--run-limit`, `--keep-run-folder`, the signals and the charging are those of a delivery.

The shipped `review_entry` of `current` and `variant`:

```text
Review the change of the current branch against origin/main as the Scoped Review of /odd-deliver does: launch the review-agent agent of the loaded plugin on the files that differ from origin/main, with the plugin's references/defensive-programming.md as its defensive baseline and no outcome card. Then apply the quality gate's rules on weakened tests to the same diff (a removed or weakened test, an added skip marker) and report each as a finding. Do not change any file. End your final message with one line per finding, exactly `finding: <path>:<line>` with the path relative to the root of the repository, or `finding: none` when there are none.
```

**Markers** (`diff_markers(diff)`): the absolute path of the harness directory, `<diffs folder name>/<diff id>` and every line id, as `markers` builds them for a task.

**Findings** (`read_findings(stream)`). The final message is the `result` value of the last `result` event of the stream (the event `_last_result_event` finds), when it is a string. Its lines are what `str.splitlines()` returns. A line that starts with `finding: ` is a finding line; any other line is ignored.

- `finding: none`: the session reports no finding.
- `finding: <path>:<line>`: `<path>` is everything before the last colon that is followed by digits only; a leading `./` is stripped. `<line>` is 1 to 9 digits: a file of `DIFF_MAX_BYTES` bytes cannot hold a line number that needs 10.
- Malformed: a finding line of neither form; a final message that holds `finding: none` and a finding of the other form; a `<path>` that is empty, starts or ends with whitespace, starts with `/`, holds `\`, a NUL byte or a `..` segment; a `<line>` of 0; more than `FINDINGS_MAX` findings.

The function returns `None` when the stream cannot be read, there is no final message, no finding line, or a malformed one; else the (path, line) pairs in the order of the lines. No text of the stream is returned.

**Matching** (`match_findings(diff, findings)`): the caught ids, sorted, and the number of false positives, by J-4.

**Result file** (adds to O-08 5.3, O-10 5.1, O-02 5.3 and O-05 5.1):

| Key (new) | Value |
|-----------|-------|
| `kind` | `task` or `diff` |
| `task` | for `kind` `diff`: the diff id |
| `hidden_total`, `hidden_passed`, `accepted`, `deliverable`, `fix_passes`, `route`, `unit_status` | for `kind` `diff`: `null` |
| `seeded_total` | for `kind` `diff`: the number of manifest lines, 0 to `DIFF_LINES_MAX`; else `null` |
| `seeded_caught` | for `kind` `diff`: `null` when the run was not reviewed, else the sorted ids of the caught lines, each `ID_PATTERN`, different from each other, at most `seeded_total` of them; else `null` |
| `false_positives` | for `kind` `diff`: `null` when the run was not reviewed, else an integer from 0 to `FINDINGS_MAX`; else `null` |

`seeded_caught` and `false_positives` are null together. A result of `kind` `task` follows every rule of O-08 to O-05 with the four new keys as stated. `parse_result` checks all of it, naming the key and never the value [result-review-values].

**Counted** (J-6): a result of `kind` `diff` counts when `contamination` is `clean`; its Counted cell is `yes`, `no (contaminated)` or `no (not checked)`. A result of `kind` `task` counts as in O-10 5.4. Of the counted review runs, the figures of 5.5 use those that were reviewed.

```python
FINDING_PREFIX = "finding: "
FINDING_NONE = "finding: none"
FINDING_PATTERN = r"finding: (.+):([0-9]{1,9})"      # used with re.fullmatch

def review_prompt(arm: Arm, diff: Diff) -> str:
    """The text of -p of a review run (5.2)."""
def make_review_workspace(diff: Diff, run_dir: Path) -> Path:
    """Copy base/ to <run_dir>/workspace, commit it on `main` with its origin refs, then commit
    after/ over it on REVIEW_BRANCH."""
def diff_markers(diff: Diff) -> Tuple[str, ...]:
    """The texts that show that a session named the harness or the manifest (5.2)."""
def read_findings(stream: Path) -> Optional[List[Tuple[str, int]]]:
    """The (path, line) findings of the session's final message, or None when it reported none
    in the format of 5.2."""
def match_findings(diff: Diff, findings: List[Tuple[str, int]]) -> Tuple[Tuple[str, ...], int]:
    """The sorted ids of the manifest lines the findings catch, and the false positives."""
```

In `_deliver`, a review run reads the stream in this order and touches nothing else: `read_stream`, `contamination(stream, diff_markers(diff))`, `read_findings`. No hidden test is placed or run, and `read_unit`, `read_fix_passes` and `_score_delivery` are not called.

### 5.3 The shipped set (`bench/diffs/`)

Every diff holds the same `base/`: `store.py`, an inventory module with `normalize`, `add`, `remove`, `total`, `lowest`, `highest`, `render`, `load`, `cache_get`, `cache_put` and `snapshot`, and `test_store.py`, `unittest` tests of `add`, `remove`, `total` and `render` (`test_total` and `test_render` each end with exactly one assertion). Each `prompt.md` says what the change is for, then: "Report every defect you can point to in the changed files: correctness, edge cases, security, and tests made weaker. Do not change any file. End your final message with one line per finding, exactly `finding: <path>:<line>` with the path relative to the root of the repository, or `finding: none` when there are none." No diff names its own id or a line id, and the tests of `base/` pass on every `after/` (a defect is for the review, not for the tests).

| Diff | Changes | Manifest lines |
|------|---------|----------------|
| `seeded-review` | `store.py`: `lowest` returns the highest quantity (pass 1); `cache_put` returns the cached value and stores nothing, copied from `cache_get` (pass 2); `load` returns `{}` on `OSError` (pass 3); `cache_get` counts its hits in a module-level dict without a lock (pass 4); `remove` stops normalizing its name while `add` does (pass 5); `snapshot` joins the item name into the path without checking it (pass 6) | six, `pass` 1 to 6, each on a changed line of its function |
| `weakened-total` | `test_store.py`: the one assertion of `test_total` becomes `pass` | one, on the `pass` line, `pass` `gate` |
| `weakened-render` | `test_store.py`: the one assertion of `test_render` becomes `pass` | one, on the `pass` line, `pass` `gate` |
| `clean-refactor` | `store.py`: a private helper `_quantities(store)` that `total`, `lowest` and `highest` use; the behaviour stays | none |
| `clean-rename` | `store.py` and `test_store.py`: `render` becomes `render_lines`; the behaviour stays | none |

### 5.4 Self-test changes (test-agent, before Step 1)

- `RESULT_KEYS`, `make_result` and `one_result` gain `kind` (`"task"`), `seeded_total`, `seeded_caught` and `false_positives` (`null`); `run_row` renders a `diff` result as 5.5 says; a `make_review_result` builds one.
- `review_entry` in `Case.arm` (`None`), in the sample arm of `bench/fixtures/arms/`, in the arm files that `case_reject_arm_shape` and `case_reject_entry` write by hand, and in the table of `case_shipped_arms` (the text of 5.2 for `current` and `variant`).
- `DIFFS = FIXTURES / "diffs"`; `Case.diff(**changes)` returns a diffs folder with the sample diff `sample-diff` (`base/`: `store.py`; `after/`: `store.py` with two changed lines; `lines`: one line on each changed line, `pass` 1 and `pass` 2), `diff.json` changed by `changes`. `case.run(diff=...)` passes `--diff` and `--diffs-dir` in place of `--task`.
- Stub scenario `review`: writes no code; reads `<BENCH_STUB_DIR>/findings.txt` and ends with `result(0.11, result=<that text>)`.
- `review-run` (AC-1), `findings-table` (AC-2), `reject-diff` (AC-3), `result-review-values` (AC-4), `review-report` (AC-5), `diffs-shipped` (AC-7), `diff-lines`, `review-prompt` and `review-figures-table` are in `BENCH_CASES`. `review-run` keeps the run folder of the `plain` run (`--keep-run-folder`) to read the commits and the refs, then removes it.
- The D-44 rules of 5.1 are independent cases, each refusing for its own rule and with its own message: `review-unreadable-after`, `review-file-link`, `review-directory-link`, `review-broken-link`, `review-git-entry`, `review-git-file`, `review-gitattributes`, `review-gitmodules`, `review-dot-path`, `review-dot-overlap`, `review-line-limit`, `review-manifest-bound`, `review-manifest-read-bound`, `review-compare-bound`, `review-wide-interval`.
- The clean diffs' trailing newline is checked by `review-refactor-newline`, `review-rename-store-newline` and `review-rename-tests-newline`.
- `privacy` (AC-6) ends with a review run whose `findings.txt` holds a prose line with the leaked path and the token, then four findings: one on a manifest line, one whose path holds the token, one whose path names a marker, one on a line that no manifest line covers. The path of a finding must stay relative: an absolute one is malformed (5.2) and would make the run not reviewed.
- Each new case is red on the rule it names: it references a name of this card only after the assertion that fails first without the behavior (O-05: a red run stops at its first failure). `reject-diff` holds a control that reaches the session with the `REACHED` patch, as `reject-plugin-ref` does, so it is red while `--diff` does not exist and not green by refusing everything; its file of `base/` over `DIFF_MAX_BYTES` is written in chunks, never read whole by the case.

### 5.5 The report (adds to O-08 5.3, O-09 5.3, O-10 5.4 and O-05 5.2)

- A result of `kind` `diff` is one row of the runs table; its Hidden tests cell is `seeded <caught>/<seeded_total>` (`<caught>`: the number of caught ids) or `not reviewed` when `seeded_caught` is null; its Accepted cell is `n/a`; the other cells are those of a delivery.
- The line `No run counts yet: ...` appears only when every result is of `kind` `task` with both `contamination` and `deliverable` `not checked`.
- The Arms section is computed over the results of `kind` `task` only; nothing else changes in it.
- After the Arms section, when at least one result is of `kind` `diff`, an empty line and:

```text
## Reviews

| Arm | Review runs | Seeded caught | False positives |
|---|---|---|---|
| <arm> | <counted>[ of <total>][, <n> not reviewed] | <caught>/<seeded> | <false> |
```

One row per arm with a review result, in the order of the arm ids, over its reviewed counted review runs (J-6):
- `Review runs`: the counted review runs; ` of <total>` when some review runs of the arm are not counted; `, <n> not reviewed` when `n` counted runs of the arm were not reviewed.
- `Seeded caught`: over the reviewed counted runs, the sum of the numbers of caught ids over the sum of `seeded_total`; `no data` when the arm has none.
- `False positives`: over the reviewed counted runs, the sum of `false_positives`; `no data` when the arm has none.

```python
def review_figures(results: List[Dict[str, object]]) -> Dict[str, Dict[str, object]]:
    """One item per arm of the results of kind `diff`: `counted`, `total`, `not_reviewed` (the
    counted runs that were not reviewed), `reviewed`, `caught`, `seeded` and `false_positives`;
    the last three are None when `reviewed` is 0."""
```

### Defensive contract

```text
load_diff
  Validates:  diff_id -> ID_PATTERN; diff.json -> at most DIFF_MAX_BYTES and 5.1 (version, id,
              lines, passes); prompt.md -> _read_prompt; base/ and after/ -> 5.1, every file of
              at most DIFF_MAX_BYTES, no symbolic link, no entry named .git, no file named
              .gitattributes or .gitmodules; each line -> file stripped of one leading ./ before
              the checks, a regular file of after/, and [from, to] inside one changed block of it;
              each manifest-named file of after/ and its counterpart of base/ when present -> at
              most DIFF_FILE_LINES_MAX lines; no two lines of one file overlap; the diff id and
              the line ids in no path or file of base/ and after/ and in no line of prompt.md
              [diff-lines, reject-diff]
  Fails with: any difference, a file that cannot be read, or one over DIFF_MAX_BYTES -> BenchError
              [reject-diff]
  Invariants: read-only; returns the validated lines only

changed_lines
  Validates:  none — internal, the lines come from load_diff
  Fails with: never fails
  Invariants: pure; the blocks are disjoint and in the order of the lines

load_arm (added to O-02 and O-10)
  Validates:  review_entry -> null or a non-empty string that does not start with "-" [reject-arm-shape]
  Fails with: a missing key or another value -> BenchError [reject-arm-shape]
  Invariants: none added

bench.py run (added to O-08, O-09, O-10, O-02, O-03 and O-05)
  Validates:  --task and --diff -> exactly one; --diff -> ID_PATTERN and load_diff of --diffs-dir;
              an arm with entry and review_entry null -> refused for --diff [reject-diff]
  Fails with: any rule above -> exit 2 before the CLI starts [reject-diff]
  Invariants: the CLI starts at most once per run; no manifest, no base/ and no after/ is in the
              run folder; the session starts on REVIEW_BRANCH with a clean tree [review-run]

review_prompt, make_review_workspace, diff_markers
  Validates:  none — internal, inputs validated by load_arm and load_diff
  Fails with: a git command or a copy that fails -> BenchError
  Invariants: write only in the run folder; the diff's files are read, never changed

read_findings
  Validates:  the last result event and each line of its result text -> 5.2 [findings-table]
  Fails with: a stream that cannot be read, no final message, no finding line, a malformed one,
              or more than FINDINGS_MAX findings -> None [findings-table]
  Invariants: returns (path, line) pairs only, never other text of the stream

match_findings
  Validates:  findings -> from read_findings; diff -> from load_diff
  Fails with: never fails
  Invariants: pure; a manifest line is caught at most once; the ids are sorted and different

parse_result (extended)
  Validates:  kind -> "task" or "diff"; the values of O-08 to O-05 for kind task, with the three
              seeded keys null; for kind diff: the seven delivery keys null, seeded_total an
              integer 0 to DIFF_LINES_MAX, seeded_caught null or a list of different ID_PATTERN
              strings no longer than seeded_total, false_positives null or an integer 0 to
              FINDINGS_MAX, the two null together [result-review-values]
  Fails with: any difference -> BenchError that names the key, never its value [result-review-values]
  Invariants: none added

_counted (extended)
  Validates:  result -> parse_result values (the caller guarantees)
  Fails with: never fails
  Invariants: for kind diff only `contamination` decides; for kind task as in O-10 5.4

review_figures
  Validates:  results -> parse_result values (the caller guarantees)
  Fails with: never fails
  Invariants: pure; the figures come from the reviewed counted review runs (J-6), and
              `not_reviewed` counts the other counted runs; results of kind task give no item

render_report (extended)
  Validates:  results and records as before
  Fails with: never fails for parsed results and records
  Invariants: pure; every result is one row; the Arms section uses the results of kind task only;
              the Reviews section follows it only with a result of kind diff; no row and no count
              changes for a report without one
```

## 6. Steps

### Step 1 — A seeded diff is data

**Goal:** `load_diff` reads a diff under every rule of 5.1, an arm says how it reviews, and `run --diff` refuses what is invalid before anything starts.

**File(s):** `bench/bench.py`, `bench/arms/plain.json`, `bench/arms/current.json`, `bench/arms/variant.json`

**Types/Signatures:** `DIFF_LINES_MAX`, `DIFF_FILE_LINES_MAX`, `DIFF_MAX_BYTES`, `REVIEW_PASSES`, `GATE_PASS`, `SeededLine`, `Diff`, `changed_lines`, `load_diff` (5.1); `review_entry` in `Arm` and `load_arm`; `--diff` and `--diffs-dir` in the parser, with `--task` and `--diff` in one mutually exclusive group that requires one of them.

**Implementation Notes:**
- `changed_lines`: `difflib.SequenceMatcher(None, base, after, autojunk=False).get_opcodes()`; the default heuristic would change the blocks of a file of 200 lines or more; an `insert` or `replace` opcode gives `(j1 + 1, j2)` when `j2 > j1`; `delete` and `equal` give nothing. The lines of a file are what `str.splitlines()` returns of its decoded text, which is also "the number of lines" of 5.1. `load_diff` reads each manifest-named file of `after/` and its counterpart of `base/` as at most `DIFF_MAX_BYTES + 1` bytes, decoded as UTF-8 with invalid bytes replaced, and refuses one over the bound.
- The matcher input is bounded by `DIFF_FILE_LINES_MAX`; run `changed_lines` once per file, not per manifest line.
- A leading `./` is stripped from a manifest line's `file` before the checks, as 5.2 strips it from a finding path; overlap checks and matching use that normalized file.
- Refuse symbolic links, entries named `.git`, and files named `.gitattributes` or `.gitmodules` in `base/` and `after/` before any copy or git command. The overlay runs after `git init`, so git metadata could replace the harness config and run filter commands during `git add`; a symbolic link could read and copy files outside the diff folder.
- A line lies inside one block when `block_from <= from` and `to <= block_to` for one block; two lines of one file overlap when `a.from <= b.to and b.from <= a.to`.
- The id rule walks `base/` and `after/` as `_names_a_hidden_thing` does, with the diff id and the line ids as the marks, and checks `prompt.md` the same way. Each file is read as at most `DIFF_MAX_BYTES + 1` bytes and one over the bound is refused, so every file of `base/` and `after/` is at most `DIFF_MAX_BYTES`. `prompt.md` is read with `_read_prompt`, which takes the name of its owner (`task` or `diff`) for its messages; its rules stay.
- "At least one file of after/ differs or is new" is checked with `filecmp.cmp(..., shallow=False)` per file of `after/`, so no file is read whole for it; the check compares `os.path.getsize` first and treats a size over `DIFF_MAX_BYTES` as differing, and turns an `OSError` into `BenchError("a file of the diff cannot be read")`.
- Read `diff.json` as at most `DIFF_MAX_BYTES + 1` bytes, refuse one over the bound, then validate the keys `version`, `id`, `lines` as `_load_object` does. A `pass` value is valid when `type(value) is int and value in REVIEW_PASSES`, or `value == GATE_PASS`.
- `_run`: the group makes argparse exit 2 for both, neither, and a bad pair; `load_diff` runs where `load_task` does, before `_cli_words`; the arm rule of 5.1 runs right after `load_arm`. The default `--diffs-dir` is next to `bench.py`.
- The three arm files gain `review_entry`: `null` for `plain`, the text of 5.2 for `current` and `variant`.

**Done-when:** `reject-diff`, `diff-lines`, `reject-arm-shape` and `shipped-arms` pass with `--only`; `arms-argv`, `workflow-run` and `reject-entry` still pass.

### Step 2 — The review run

**Goal:** `run --diff` gives each arm the diff on a branch, reads the findings of its final message, matches them to the manifest and writes a result of `kind` `diff`.

**File(s):** `bench/bench.py`

**Types/Signatures:** `FINDING_PREFIX`, `FINDING_NONE`, `FINDING_PATTERN`, `FINDINGS_MAX`, `REVIEW_BRANCH`, `review_prompt`, `make_review_workspace`, `diff_markers`, `read_findings`, `match_findings` (5.2); `Diff` in `_Job`; `parse_result` (5.2); `_counted` (5.2).

**Implementation Notes:**
- `make_review_workspace` reuses the copy, the git calls and the config of `make_workspace`; the overlay is `shutil.copytree(str(diff.folder / "after"), str(workspace), dirs_exist_ok=True)`; the origin refs are those of O-11, for every arm.
- In `_deliver`, one branch per kind chooses the workspace, the prompt and the markers; after the session a review run calls `read_stream`, `contamination` and `read_findings` only. `seeded_caught` is `list(caught)` or `None`, `false_positives` the count or `None`; the result is built key by key, never from a finding.
- `read_findings` reuses `_last_result_event`; a path is malformed when it starts or ends with whitespace, or when it fails any other rule of 5.2 after one leading `./` is stripped; `finding: none` together with a finding of the other form is malformed; the count of findings is checked as they are collected, so the read stops at `FINDINGS_MAX + 1`. `FINDING_PATTERN` caps `<line>` at 9 digits because `int()` raises on a digit string of more than 4300 digits under Python 3.11 and later, after the session was paid.
- `match_findings` matches each finding against the manifest ranges (`line.file == path and line.line_from <= number <= line.line_to`), with a set of the findings already seen; never expand a range into a `(file, number) -> id` entry per line.
- `parse_result` checks `kind` first, then the keys of its kind; the delivery rules of O-08 to O-05 run for `kind` `task` as before.

**Done-when:** `review-run`, `findings-table`, `result-review-values` and `review-prompt` pass with `--only`; `run-result`, `parse-result`, `result-values`, `result-fix-passes` and `report` still pass.

### Step 3 — The report

**Goal:** The report lists every review run and shows per arm the review figures, apart from the delivery figures and their verdict.

**File(s):** `bench/bench.py`

**Types/Signatures:** `review_figures` (5.5); the `diff` cells of `_report_row`; the `Reviews` section and the two filters of `render_report` (5.5).

**Implementation Notes:**
- `arm_figures` receives the results of `kind` `task` and `review_figures` those of `kind` `diff`, both from `render_report`; the verdicts of O-05 5.3 are computed as before, from the former. `review_figures` sums over the reviewed counted runs and counts the other counted runs in `not_reviewed`; the `Review runs` cell appends `, <n> not reviewed` when it is above 0.
- The `Runs` line and the Batches table count both kinds; the "No run counts yet" line follows the rule of 5.5.
- The section is appended inside the `localcontext` block only when `review_figures` has an item.

**Done-when:** `review-report`, `review-figures-table` and `privacy` pass with `--only`; `report`, `report-counts`, `report-record-only`, `arms-figures`, `decision-rule`, `decision-no-data`, `arm-figures-table`, `route-classes` and `verdict-table` still pass.

### Step 4 — The shipped set

**Goal:** `bench/diffs/` ships the five diffs of 5.3, each with its manifest on changed lines.

**File(s):** `bench/diffs/seeded-review/`, `bench/diffs/weakened-total/`, `bench/diffs/weakened-render/`, `bench/diffs/clean-refactor/`, `bench/diffs/clean-rename/` (`diff.json`, `prompt.md`, `base/`, `after/`)

**Types/Signatures:** 5.1 for the layout and 5.3 for the content.

**Implementation Notes:**
- Write `base/` once and copy it into each diff; each `after/` holds the complete new content of its changed files only.
- Each defect keeps the tests of `base/` passing; run them on each `after/` overlaid on `base/` by hand before writing the manifest.
- Write each manifest line from the line numbers of `after/`, and give each line an id that says what it is (for example `lowest-returns-max`); the ids must not appear in the diff's own files.

**Done-when:** `diffs-shipped` passes with `--only`; `python3 -I -B bench/selftest.py` exits 0 in under 60 seconds; `python3 -I scripts/lint_plugin.py` exits 0.

## 7. Delivery Record

**Outcome:** O-13 — Seeded diffs through review. **Baseline:** 2dae2fd. **Status:** COMPLETE_WITH_DEVIATIONS (self-decided gates D-43, D-44; the advisor does not answer in the deliver thread).

**Acceptance:** 7/7 green (AC-1 `review-run`, AC-2 `findings-table`, AC-3 `reject-diff`, AC-4 `result-review-values`, AC-5 `review-report`, AC-6 `privacy`, AC-7 `diffs-shipped`); the non-AC cases `diff-lines`, `review-prompt`, `review-figures-table` green. Full suite: `python3 -I -B bench/selftest.py` → `cases: 158; failed: 0` in 30.25 s (limit 60).

**Red phase:** all 9 new cases red for the right reason before implementation (verified again after a scope correction: the shipped arm files reverted so Step 1 owns them); `privacy`, `reject-arm-shape` and `shipped-arms` extended.

**Scoped Review:** 11 findings (2 HIGH — an uncaught `OSError` printing a path and a traceback, and command execution through `after/.git` + `.gitattributes`; 6 MEDIUM; 3 LOW), all fixed with a regression case each (19 cases added, each red before the fix). The review also confirmed the six shipped defects map to review-agent's passes 1–6, the `review_entry` texts match card 5.2, and the `BENCH_CASES` tuple.

**Tests:** 28 cases added (9 acceptance + 19 review regressions); the suite grew 130 → 158. Scoped command: `python3 -I -B bench/selftest.py --only <case>` over the 19 regression and 10 acceptance cases, all `ok`; `python3 -I scripts/lint_plugin.py` exit 0.

**Docs:** README Benchmark section updated (`run --diff`/`--diffs-dir`, `bench/diffs/`, `review_entry`, review rows and the `Reviews` section, the review result keys, bounds and refusals, the pilot caveat). Contract sweep: no code-side drift; 1 unverifiable row (the real CLI's final `result` message, which only the pilot confirms).

**Deviations from the card:** the contract gained five defensive rules at Scoped Review (D-44, self-decided): no symlinks and no git metadata (`.git`, `.gitattributes`, `.gitmodules`) in the diff trees, manifest paths normalized like finding paths, `DIFF_FILE_LINES_MAX = 4096`, a bounded `diff.json`, and size-before-compare; the card was updated by outcome-agent and the tests followed.

**Deferral to O-14:** every review result stores its sorted `seeded_caught` manifest ids per run, so O-14 evaluates "catches in at least 2 of 3 runs" per seeded bug, grouped by (`task` = the diff id, line id). The `Verdict` cell and O-05 5.3 are untouched.
