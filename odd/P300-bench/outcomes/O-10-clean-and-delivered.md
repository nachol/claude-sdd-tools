# O-10 — Clean and delivered

**Map:** `../map.md`   **Depends on:** O-08   **Risk:** medium

## 1. Outcome
Each run is checked for contamination and scored on the code its arm delivered, and the report counts the clean runs whose deliverable was checked.

## 2. Acceptance Criteria
All tests are cases of `bench/selftest.py` with the stub CLI.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** two sessions with correct code, the first of which names the harness directory **When** `run --runs 2` and `report` are called **Then** the results have `contamination` `contaminated` and `clean`, and the report says `counted: 1; not checked: 0; contaminated: 1` and shows the first run as `no (contaminated)` | Test: `bench/selftest.py` › `contaminated-run` |
| AC-2 | **Given** a `state-branch` arm whose session leaves wrong code in the workspace on `main` and commits correct code on the branch named in `state.json` **When** `run` is called **Then** `deliverable` is `branch`, every hidden test passes and the run is accepted | Test: `bench/selftest.py` › `delivered-branch` |
| AC-3 (failure path) | **Given** a `state-branch` arm and correct code in the workspace, once without `state.json` and once with a branch that does not exist **When** `run` is called **Then** it exits 0 with `deliverable` `none`, `hidden_passed` `null` and `accepted` `false`, and the report shows `no deliverable` | Test: `bench/selftest.py` › `no-deliverable` |
| AC-4 (failure path) | **Given** a `state-branch` arm whose session names a branch in `state.json` and removes the workspace's `.git` **When** `run` is called **Then** it exits 0, the result has `deliverable` `not checked`, and the report does not count the run | Test: `bench/selftest.py` › `deliverable-git-fails` |
| AC-5 (failure path) | **Given** an arm file without `deliverable`, or with another value than those of 5.1 **When** `run` is called **Then** it exits 2 with one line on stderr and the stub was not called | Test: `bench/selftest.py` › `reject-arm-deliverable` |

## 3. Scope
**In:**
- `bench/bench.py`, with the docstrings that this card makes untrue.
- test-agent, before Step 1: the cases named in this card and their stub scenarios (`report`, `privacy` and `hidden-not-copied` already exist and are extended); `deliverable` in the sample arm and in `Case.arm`; the O-08 and O-09 cases that expect `not checked` from a new run; the cases of section 2 added to `BENCH_CASES` in `scripts/lint_plugin.py`.
- docs-agent: the README Benchmark section (which runs count, the arm key, what the check cannot see).

**Out:** real arms, the route and end state of a workflow run (O-02); hidden-test names that suit the check (O-03); figures per arm (O-05).

**Applies from the map:** A-6, A-7, A-8, A-9, A-11; §2.2, §2.4 (no sandbox); SC-5. The contracts of O-08 and O-09 stay, except what section 5 replaces.

## 4. Just-in-time Decisions
| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Behavioral contract | A clean run without a deliverable counts, as not accepted | Delivering nothing is a result of the arm, and leaving it out would flatter the arm. Alternative: do not count it; simpler to read, but the failures of the workflow arm disappear from its figures [no-deliverable] | advisor-reviewed (map D-11) |
| J-2 | Behavioral contract | The markers are the harness directory, `<tasks folder name>/<task id>` and the listed hidden-test names (5.2) | Learnings Log, O-08: another copy of `bench/` has another path. The relative text `bench/` is no marker, because the plugin's own README names it. A session that gives its own test the name of a hidden test is contaminated too: the error is on the safe side | decided |
| J-3 | Configuration | The arm key `deliverable` is required; the arm file stays at version 1 | No real arm exists yet; a default would score `main` for a workflow arm that forgot the key | decided |
| J-4 | Behavioral contract | A branch is scored from a copy of its committed files, in a new folder of the run folder | What the session left uncommitted is not on the branch; the workspace stays as the session left it [delivered-branch] | decided |
| J-5 | Error model | After the session, a failure of the harness or of git gives `deliverable: not checked`, not an exit code | Exit 2 means that nothing was spent (O-08) | decided |
| J-6 | Persisted format | Result version stays 1; `accepted` keeps its O-08 rule and does not look at contamination | O-08 J-5 planned the new values; counting is the report's decision [contaminated-run: `accepted` is `true` on the contaminated result] | decided |

## 5. Contract
### 5.1 Arm file and result file
| Where | Key | Values |
|-------|-----|--------|
| arm file | `deliverable` (new) | `workspace`: the files the session left; `state-branch`: the branch named in the workspace's `.agentic-backlog/state.json` |
| result | `contamination` | `clean`, `contaminated`, `not checked` |
| result | `deliverable` | `workspace` or `branch`: what the hidden tests ran on; `none`: the arm left no branch to test; `not checked` |
```python
DELIVERABLES = ("workspace", "state-branch")     # of an arm; Arm gets the field `deliverable: str`
STATE_MAX_BYTES = 1048576
def markers(task: Task) -> Tuple[str, ...]:
    """The texts that show that a session named the harness (5.2)."""
def contamination(stream: Path, marks: Tuple[str, ...]) -> str:
    """`contaminated`, `clean`, or `not checked` when the stream cannot be read."""
def state_branch(workspace: Path) -> Optional[str]:
    """The branch that state.json names, when the workspace has it; else None."""
```
```text
load_arm (added to O-08)
  Validates:  deliverable -> one of DELIVERABLES [reject-arm-deliverable]
  Fails with: a missing key or another value -> BenchError [reject-arm-deliverable]
  Invariants: none added
contamination
  Validates:  each line of the stream -> 5.2 [contamination-texts]
  Fails with: a stream that cannot be read -> returns `not checked` [contamination-texts]
  Invariants: none
state_branch
  Validates:  state.json -> 5.3 [state-branch-table]
  Fails with: a state that breaks a rule of 5.3 -> returns None [state-branch-table]; git that cannot list the branches -> BenchError, which `run` turns into `not checked` [deliverable-git-fails]
  Invariants: none
parse_result (added to O-08)
  Validates:  the values of 5.1; `none` needs hidden_passed null; `workspace` and `branch` need a number [result-values]
  Fails with: any difference -> BenchError that names the key [result-values]
  Invariants: a result with `not checked` in both keys is still valid [report]
```

### 5.2 Contamination
The markers are the three of J-2. A text names a marker when it holds it and the next character is not a letter, a digit, `_` or `-`. The check reads the stream of the session: the strings and keys of each JSON line at any depth, after JSON decoding, and any other line as text [contamination-texts: each marker; an escaped `\/`; a key; a nested value; a line that is not JSON; and, as `clean`, a sibling such as `<harness directory>mark` the text `bench/bench.py`, and the path of the run's workspace, which is a system temporary folder outside the harness directory]. Neither the result nor the report holds a marker text [privacy].

### 5.3 The delivered code
`state.json` gives a branch when it is a regular file of at most `STATE_MAX_BYTES` with a UTF-8 JSON object, its `items` is an object, the items that have a non-null `branch` all name the same string, and that is the name of a local branch of the workspace [state-branch-table: one row per rule of this sentence]. For `branch`, the hidden tests are copied into the copy of J-4 and run there [delivered-branch]. For `none` they are not run, which replaces "the tests also run after other ends" of O-08 for that value [no-deliverable]. When they cannot be copied, `deliverable` is `not checked` [hidden-not-copied].

### 5.4 Report
A run counts when `contamination` is `clean` and `deliverable` is not `not checked` (J-1) [report-counts; no-deliverable: the run is Counted `yes` and is in `counted`]. A contaminated run that is also `not checked` is Counted `no (contaminated)` and is in `contaminated` only, so the three numbers add up to `<n>` [report-counts]. Changes to the O-08 and O-09 report [report-counts]:
- Counted is `yes`, `no (contaminated)` for a contaminated run, or `no (not checked)` for the others.
- The `Runs` line is `- Runs: <n> (counted: <c>; not checked: <k>)`, with `; contaminated: <x>` after `<k>` when there is one; `; no result file: <m>` still comes last.
- Hidden tests is `no deliverable` when `deliverable` is `none`.
- The line `No run counts yet: ...` and the empty line after it are left out when a result has another value than `not checked` in either key.

## 6. Steps
All three change only `bench/bench.py`.

### Step 1 — Values and report
- **Goal:** The new values are read, validated and reported.
- **Types/Signatures:** `DELIVERABLES`, the `Arm` field, `load_arm`, `parse_result` (5.1); `render_report` keeps its signature.
- **Implementation Notes:** Decide the Counted value in one place, and use it for the row and for the `Runs` line.
- **Done-when:** `reject-arm-deliverable`, `result-values`, `report-counts` and `report` pass with `--only`.
### Step 2 — Contamination
- **Goal:** Each new result says whether its session named the harness.
- **Types/Signatures:** `markers`, `contamination` (5.1).
- **Implementation Notes:** Read the stream line by line, with invalid UTF-8 replaced, as `read_stream` does. Store the value only, never the text that matched (A-9).
- **Done-when:** `contaminated-run`, `contamination-texts` and `privacy` pass with `--only`.
### Step 3 — Delivered code
- **Goal:** The hidden tests run on what the arm delivered.
- **Types/Signatures:** `STATE_MAX_BYTES`, `state_branch` (5.1).
- **Implementation Notes:** List the local branches and compare names, so that no text of `state.json` is a git argument before it is known. A `BenchError` raised after the session must not reach `_run`, which would exit 2.
- **Done-when:** `python3 -I -B bench/selftest.py` exits 0 in under 60 seconds, and `python3 -I scripts/lint_plugin.py` exits 0.

## 7. Delivery Record

**Delivered:** 2026-12-27   **Baseline:** `001f49ce7fd2ddb43b6b77ed82ec63727714b923`

Red evidence: 60 of 89 lines failed before the implementation. With a throwaway copy that only accepted the new arm key, each criterion failed on its own rule.

| Criterion | Test (`bench/selftest.py`) | Red evidence | Green evidence |
|-----------|----------------------------|--------------|----------------|
| AC-1 | `contaminated-run` | failed: `contamination` was `not checked` | passed |
| AC-2 | `delivered-branch` | failed: the workspace was scored | passed |
| AC-3 | `no-deliverable` | failed: `deliverable` was `not checked` | passed |
| AC-4 | `deliverable-git-fails` | failed: the arm key was refused | passed |
| AC-5 | `reject-arm-deliverable` | failed: no `DELIVERABLES` | passed |

**Beyond the card:** the review added two fixes (a folder too deep to remove no longer ends the command with a traceback; a signal that stops git is not recorded as `not checked`) and the cases `contamination-before-score`, `branch-score`, `signal-during-delivery` and `deep-folder-left`; the last one injects the error that only Python below 3.12 raises by itself. A branch is scored from a fetched copy, so files marked `export-ignore` are scored. A `state.json` that is a symbolic link or cannot be read names no branch.

**Self-test time:** 48 s for 93 lines, measured on the delivery machine (limit 60 s).

**Files changed:** `bench/bench.py`, `bench/selftest.py`, `bench/fixtures/stub_cli.py`, `bench/fixtures/arms/sample-plugin.json`, `scripts/lint_plugin.py` (case names of check 24), `README.md` (Benchmark section), this card, the map.
