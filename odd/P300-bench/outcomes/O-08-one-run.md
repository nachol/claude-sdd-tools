# O-08 — One run and its report

**Map:** `../map.md`   **Depends on:** none   **Risk:** high

## 1. Outcome

A person runs one command that delivers one task with one arm, once, through an injected CLI and gets a result file; a second command builds a report from the result files.

## 2. Acceptance Criteria

All tests are cases of `bench/selftest.py`, run with `python3 -I -B bench/selftest.py`. They run `bench/bench.py` as a subprocess with the stub CLI of section 5.4.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** the sample task and the `sample-plugin` arm **When** `run` is called with `--max-spend 1.50` **Then** the stub is called once with the argv of 5.2, in a clean git repository on `main` that holds the files of `start/`, and exactly one result file is written, with the keys and values of 5.3 | Test: `bench/selftest.py` › `run-result` |
| AC-2 | **Given** two valid result files, one with `accepted: true` **When** `report` is called **Then** the report lists both runs and says `counted: 0; not checked: 2` | Test: `bench/selftest.py` › `report` |
| AC-3 | **Given** a plugin repository that holds `bench/`, `odd/` and `evals/` **When** the session runs **Then** the stub's listing of the whole run folder has the plugin's other files, and none of those three folders, no `hidden_tests` folder and no file with the name or the content of a hidden test | Test: `bench/selftest.py` › `isolation` |
| AC-4 | **Given** sessions that end in different ways **When** each has exited **Then** `accepted` is true only for a finished session whose code passes every hidden test (J-4); the table of 5.5 gives `end`, `cost_usd` and `hidden_passed` for each one | Test: `bench/selftest.py` › `accept-pass`, `accept-wrong`, `accept-error`, `accept-budget`, `accept-no-result`, `accept-timeout` |
| AC-5 | **Given** a session that puts an absolute path and a token in every text it reports, model names included **When** `run` and `report` are called **Then** neither file holds the path, the token, the temporary folder, the home folder or the host name; and a result file with an extra key or a value outside 5.3 makes `report` exit 2 and write no report | Test: `bench/selftest.py` › `privacy`, `report-rejects` |
| AC-6 (failure path) | **Given** a missing or invalid `--max-spend`, an unknown task or arm, an arm that sets a flag of the harness, or an unknown plugin ref **When** `run` is called **Then** it exits 2 with one line on stderr, the stub was not called and there is no result file | Test: `bench/selftest.py` › `reject-max-spend`, `reject-task`, `reject-arm`, `reject-arm-flag`, `reject-ref` |
| AC-7 (failure path) | **Given** a harness that copies the hidden tests before the session **When** the self-test runs on it **Then** the self-test exits 1 with `isolation: FAILED`; and lint reports a problem when the self-test exits non-zero, times out, or lacks the `ok` line of a named case or of the mutant | Test: `bench/selftest.py` › `mutant early-hidden`; `scripts/lint_plugin.py` › `_selftest_bench` |

## 3. Scope

**In:**
- `bench/bench.py` and `bench/.gitignore`.
- test-agent, before Step 1: `bench/selftest.py`, everything under `bench/fixtures/`, and check 24 in `scripts/lint_plugin.py` (5.6).
- docs-agent: a README section on the benchmark, and check 24 in the lint description of `CLAUDE.md`. The README states the overshoot of NFR §2.2, the missing sandbox (A-14), that no real arm or task is shipped yet, and that no run counts yet.

**Out:**
- Several runs, a per-run limit, stopping at the maximum, partial reports, charging a run without a cost (O-09).
- Finding contamination and the delivered branch (O-10). Here both fields are always `not checked`, and the hidden tests run on the workspace as the session left it.
- Real arms and their flags (O-02), real tasks (O-03), the estimate (O-04), report figures per arm (O-05).

**Applies from the map:** A-1 to A-5, A-8, A-9, A-11; the first half of A-10 (mandatory `--max-spend`, passed as the budget); the output format of A-7; §2.1, §2.2, §2.5; SC-1, SC-2, SC-5.

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Internal mapping | The self-test is `bench/selftest.py`, apart from `bench.py` | Map D-6; it can be written and seen red before the harness | decided |
| J-2 | Public API | `bench/arms/` and `bench/tasks/` are the default folders and stay absent. The sample arm and task live in `bench/fixtures/` | Without options the command fails with "unknown arm", so it cannot spend by accident; the sample is not one of the 10 tasks | decided |
| J-3 | Behavioral contract | Hidden tests are copied to `hidden_tests/` in the workspace, and each file listed in `task.json` is run on its own; exit 0 is a pass | One fixed folder cannot overwrite or follow what the session left; a count without parsing the output of each test tool | decided |
| J-4 | Behavioral contract | `accepted` needs `end: finished` and every hidden test. The tests also run after other ends, and the count is kept | A run cut by its budget is not a finished delivery; `end` and the counts stay in the file, so the other reading can be computed later. Alternative: every hidden test is enough, whatever the end | decided |
| J-5 | Persisted format | `contamination` and `deliverable` exist from version 1, with the value `not checked`. It means "nobody looked", never "clean". `report` accepts only the values that version 1 has today | O-10 adds values without changing this one; a report cannot count a run by mistake | decided |
| J-6 | Error model | A result file that is not valid stops `report` | Skipping it would hide a run; printing its content could leak | decided |
| J-7 | Edge cases | The last `result` event of the stream counts. `is_error` is read as well as `subtype` | Official docs: a later turn can add a result, the cost is a running total, and an API error has `is_error: true` with `subtype: "success"` | decided |
| J-8 | Edge cases | The session gets its own process group, which is killed after it exits and before the hidden tests are copied | A process left in the background could read them | decided |
| J-9 | Security | The hidden tests run with a small environment (5.2) | They execute delivered code, which needs no credentials | decided |

## 5. Contract

### 5.1 Commands

```text
bench.py run --arm <id> --task <id> --max-spend <usd>
             [--cli <command>]        default: claude
             [--timeout-s <n>]        default: 7200
             [--arms-dir <dir>]       default: bench/arms
             [--tasks-dir <dir>]      default: bench/tasks
             [--results-dir <dir>]    default: bench/results
             [--plugin-repo <dir>]    default: the repository that holds bench.py
bench.py report --out <file> [--results-dir <dir>]

The three default folders are next to bench.py, whatever the current folder is.

run     stdout: "result: <file name>"     exit 0: a result file was written, accepted or not
report  stdout: "report: <n> run(s)"      exit 0: the report was written
both    stderr: "bench: <reason>"         exit 2: invalid input, nothing was spent or written
run     stderr: "bench: <reason>"         exit 1: the session ran but its result could not be written
```

```text
bench.py run
  Validates:  --max-spend -> required, ^[0-9]{1,5}(\.[0-9]{1,2})?$ and above 0;
              --timeout-s -> integer, 1..86400; --arm, --task -> ID_PATTERN, and the arm file or
              task folder exists; arm and task -> 5.2; --cli -> not empty after shlex.split, its
              first word is found by shutil.which; plugin_ref -> resolves to a commit of
              --plugin-repo; the system temporary folder is not inside the repository that holds
              bench.py; --results-dir -> is created when missing and a file can be written in it
  Fails with: any rule above, or a git command that fails while the run is prepared -> BenchError,
              exit 2, before the CLI starts; a result file that cannot be written after the
              session -> exit 1; a session that fails in any way is not an error: 5.5
  Invariants: the CLI starts at most once, never through a shell; the budget it gets is the text
              of --max-spend; no hidden test is in the run folder before the session's process
              group is gone; the run folder is removed on every exit of the Limits paragraph; the process group is killed
              on every exit of the Limits paragraph, a timeout included; the checkout is not changed outside
              --results-dir

bench.py report
  Validates:  --out -> required, does not exist, its folder exists; --results-dir -> has at least
              one *.json file; each one -> parse_result
  Fails with: any rule above -> BenchError, exit 2, no report; the message has the file name only
              when it matches the run pattern of 5.3, never a value from the file
  Invariants: every result file is one row; result files are not changed; no run is counted
              while its contamination or deliverable is "not checked"
```

### 5.2 Inputs, workspace and session

```text
<arms-dir>/<id>.json      exactly these keys
  version      1
  id           equal to the file name
  args         list of strings (may be empty), passed to the CLI as they are; no item may be, or
               start with "<flag>=" for, a flag of HARNESS_FLAGS
  plugin_ref   null (no plugin) or a git ref: a non-empty string that does not start with "-"

<tasks-dir>/<id>/
  task.json      exactly these keys
    version        1
    id             equal to the folder name
    test_command   list of non-empty strings; exactly one item is "{file}"
    hidden_tests   1 to 50 different names, ^[A-Za-z0-9_][A-Za-z0-9_.-]*$, each a file in hidden/
  prompt.md      UTF-8, 1 to 65536 bytes, does not start with "-"
  start/         at least one file; no entry called hidden_tests
  hidden/        the hidden tests and their support files
  reference/     not read by this outcome
```

**Run folder**, a new temporary folder: `workspace/`, `plugin/` (only with a plugin), `stream.jsonl` (stdout of the session).

**Workspace:** `start/` copied, `git init` on branch `main`, one commit `start`. The repository's own config sets `user.name` `bench`, `user.email` `bench@example.invalid` and `commit.gpgsign` `false`, so a commit of the session works without the person's git config. The git commands of the harness ignore the global and system config and hooks.

**Plugin:** the ref is resolved with `git rev-parse --verify --quiet --end-of-options '<ref>^{commit}'`. Then `git archive <commit> -- . ':(exclude,top)bench' ':(exclude,top)odd' ':(exclude,top)evals'`, extracted into `plugin/`.

**Session argv**, in this order; cwd is `workspace/`, stdin is empty, stderr is the terminal's:

```text
<cli words> -p <text of prompt.md> --output-format stream-json --verbose
  --max-budget-usd <text of --max-spend> <args of the arm> [--plugin-dir <run folder>/plugin]
```

**Session environment:** the person's, without `OLDPWD` and every name that starts with `GIT_`, and with `PWD` set to the workspace.

**Hidden tests:** whatever is called `hidden_tests` in the workspace is removed (a symbolic link is unlinked, not followed), `hidden/` is copied there, and `test_command` runs once per listed file, with `{file}` replaced by `hidden_tests/<name>`. The cwd is the workspace, the output is discarded, each command has `TEST_TIMEOUT_S`, and the environment is only `PATH`, `LANG`, `LC_ALL` and `TMPDIR` when set. Exit 0 is a pass; a timeout or a command that does not start is not.

### 5.3 Result file, version 1

`<results-dir>/<run>.json`, UTF-8 JSON, exactly these keys:

| Key | Value |
|-----|-------|
| `version` | `1` |
| `run` | `<UTC start, YYYYMMDDTHHMMSSZ>-<8 lowercase hex, random>`; equal to the file name without `.json` |
| `started_at` | UTC, `YYYY-MM-DDTHH:MM:SSZ` |
| `arm`, `task` | `ID_PATTERN` |
| `end` | `finished`, `error`, `budget`, `no-result` or `timeout` (5.5) |
| `budget_usd` | number above 0 |
| `cost_usd` | `total_cost_usd` of the last result event: a finite number, 0 or more; else `null` |
| `wall_s` | seconds from the start to the exit of the session, 0 or more, one decimal |
| `models` | object: name → `input_tokens`, `output_tokens`, `cache_read_tokens`, `cache_creation_tokens` (integers, 0 or more) and `cost_usd` (as above), from `modelUsage` (`inputTokens`, `outputTokens`, `cacheReadInputTokens`, `cacheCreationInputTokens`, `costUSD`). A name that does not match `MODEL_PATTERN` becomes `other`; several are added up, and a sum with a `null` is `null`. An invalid number is `null`. `{}` without a result event |
| `plugin_commit` | 40 lowercase hex, or `null` without a plugin |
| `plugin_version` | `version` of the copy's `.claude-plugin/plugin.json` when it is `X.Y.Z`, else `null` |
| `hidden_total` | number of listed hidden tests, 1 to 50 |
| `hidden_passed` | 0 to `hidden_total`, or `null` when they could not be copied |
| `accepted` | `true` when `end` is `finished` and `hidden_passed` equals `hidden_total`, else `false` (J-4) |
| `contamination`, `deliverable` | `not checked` |

`parse_result` checks all of it, the `accepted` rule included. It rejects missing and extra keys, `true` or `false` where a number is wanted, `NaN` and infinities, and files over `RESULT_MAX_BYTES`. The file is written under a temporary name that does not end in `.json` and then renamed.

```python
VERSION = 1
ID_PATTERN = r"[a-z0-9][a-z0-9-]{0,39}"            # used with re.fullmatch, as every pattern here
MODEL_PATTERN = r"claude-[a-z0-9.-]{1,60}(\[1m\])?"
HARNESS_FLAGS = ("-p", "--print", "--output-format", "--max-budget-usd", "--plugin-dir")
ENDS = ("finished", "error", "budget", "no-result", "timeout")
NOT_CHECKED = "not checked"
HIDDEN_DIR = "hidden_tests"
DEFAULT_TIMEOUT_S = 7200
KILL_GRACE_S = 10          # between SIGTERM and SIGKILL of the session's process group
TEST_TIMEOUT_S = 60
GIT_TIMEOUT_S = 60
RESULT_MAX_BYTES = 65536

class BenchError(Exception):
    """Invalid input. The message has no value taken from a file and no absolute path."""

class Arm(NamedTuple):
    id: str
    args: Tuple[str, ...]
    plugin_ref: Optional[str]

class Task(NamedTuple):
    id: str
    prompt: str
    test_command: Tuple[str, ...]
    hidden_tests: Tuple[str, ...]
    folder: Path

def load_arm(arms_dir: Path, arm_id: str) -> Arm: ...
def load_task(tasks_dir: Path, task_id: str) -> Task: ...
def main(argv: Optional[List[str]] = None) -> int: ...

def run_session(argv: List[str], workspace: Path, stream: Path, timeout_s: int) -> Tuple[bool, int, float]:
    """Run the session and return (timed out, exit code, seconds). Its process group is gone on return."""

def place_hidden_tests(task: Task, workspace: Path) -> None:
    """Replace <workspace>/hidden_tests with a copy of the task's hidden/ folder."""

def parse_result(data: bytes, run: str) -> Dict[str, object]:
    """Return the result of 5.3, or raise BenchError."""
```

```text
main
  Validates:  argv -> 5.1; None means sys.argv[1:]
  Fails with: returns the exit codes of 5.1; argparse may raise SystemExit(2)
  Invariants: importing bench.py runs nothing and prints nothing

load_arm, load_task
  Validates:  the rules of 5.2
  Fails with: any difference -> BenchError
  Invariants: read-only

run_session, place_hidden_tests
  Validates:  none — internal, inputs validated by `bench.py run`
  Fails with: OSError; for place_hidden_tests the caller turns it into hidden_passed null
  Invariants: `bench.py run` calls each one once, through its module name (the mutant of 5.4
              replaces run_session), place_hidden_tests after run_session has returned

parse_result
  Validates:  data -> the table of 5.3; run -> equal to the `run` key
  Fails with: any difference -> BenchError that names a missing or invalid key of 5.3, never its value; an unknown key or a whole-file error is described without quoting the file
  Invariants: reads nothing but its arguments
```

**Limits:** SIGINT, SIGTERM and SIGHUP end the run with exit 128 + signal after its cleanup (an ignored SIGINT or SIGHUP, as under `nohup`, stays ignored); a signal only raises while the harness waits for the session or a hidden test, and is otherwise recorded until the cleanup is done. SIGKILL cannot be handled. A process that leaves the session's process group is not killed. `stream.jsonl` has no size limit of its own; the budget and the timeout bound the session.

**Report**, rows in the order of `run`:

```text
# Benchmark report

- Built: <YYYY-MM-DD, UTC>
- Runs: <n> (counted: 0; not checked: <n>)

No run counts yet: contamination and the deliverable are not checked.

| Run | Arm | Task | Started | End | Hidden tests | Accepted | Cost (US$) | Budget (US$) | Wall (s) | Plugin | Models | Counted |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| <run> | <arm> | <task> | <started_at> | <end> | <passed>/<total> | yes or no | <cost> | <budget> | <wall> | <version> (<first 7 of commit>) | <names, sorted, joined with ", "> | no (not checked) |
```

Money has two decimals. An unknown cost, count or plugin version is `unknown`; no plugin and no models are `none`.

### 5.4 Self-test, stub and fixtures (written by test-agent, before Step 1)

```text
bench/selftest.py [--bench <path>] [--only <case>]      default: bench.py next to it
  prints "<case>: ok" or "<case>: FAILED <detail>" for each case of section 2, then
  "mutant early-hidden: ok" or "mutant early-hidden: FAILED <detail>", then
  "cases: <n>; failed: <n>" (the mutant is one of the <n>)
  --only runs one case and no mutant
  It may hold more cases than section 2 names (one per stated rule of section 5).

  Validates:  --bench -> an existing file; --only -> a known case
  Fails with: an invalid option -> exit 2; a failed case or mutant -> exit 1; else exit 0. An
              exception in a case is a FAILED line and the other cases still run
  Invariants: calls no CLI but the stub; no network; writes only in temporary folders; every
              subprocess has a timeout; under 60 seconds in all
```

- **Mutant `early-hidden`:** a temporary script that loads the harness from its path, replaces `run_session` with a function that first calls `place_hidden_tests` and then the real one, and calls `main`. It gets the task with `load_task`, from the `--tasks-dir` and `--task` of its own command line. The self-test runs itself on it with `--only isolation` and wants exit 1 and a line that starts with `isolation: FAILED`. The same script without the early copy must pass, so that the failure has the right cause.
- **Injection:** each case passes `--cli` as the quoted interpreter, `-I`, `-B` and the stub, and passes every folder option. `--plugin-repo` is a new temporary git repository with `.claude-plugin/plugin.json` (version `9.9.9`), `skills/a.md`, `bench/tasks/sample/hidden/`, `odd/x.md` and `evals/x.md`. Exceptions, kept safe by a restricted `PATH`: `defaults` passes neither, and `reject-cli` and `cli-not-startable` pass another `--cli`.
- **Stub** `bench/fixtures/stub_cli.py`: reads `BENCH_STUB_DIR` and `BENCH_STUB_SCENARIO` from its environment. It adds a line to `calls.jsonl` in that folder: argv, cwd, branch, number of commits, output of `git status --porcelain`, and every file below the parent of its cwd, outside `.git`, with its SHA-256. Then it does its scenario of 5.5. The timeout scenarios do their work before the line is saved, so that the harness cannot kill the stub first; their recorded status and files include that work.
- **Fixtures:** `bench/fixtures/arms/sample-plugin.json` (`args: ["--stub-arg"]`, `plugin_ref: "HEAD"`); `bench/fixtures/tasks/sample/`, a small Python function with `start/`, `reference/` and two hidden files, with `test_command` `["python3", "-B", "-m", "unittest", "{file}"]`. The arms and tasks that must be rejected are built by their cases.

### 5.5 How a session ends

The first row that applies gives `end`. The event is the last line of `stream.jsonl` that is a JSON object with `type` `result`; other lines are skipped.

| Condition | `end` | Case and stub scenario | Expected `cost_usd`, `hidden_passed` of 2 |
|-----------|-------|------------------------|--------------------------------------------|
| It passed `--timeout-s` | `timeout` | `accept-timeout`: correct code, then sleeps; `--timeout-s 1` | `null`, 2 |
| No result event | `no-result` | `accept-no-result`: correct code, a line that is not JSON, exit 0 | `null`, 2 |
| `subtype` is `error_max_budget_usd` | `budget` | `accept-budget`: correct code, exit 1 | the reported cost, 2 |
| `subtype` is not `success`, `is_error` is not `false`, or the exit code is not 0 | `error` | `accept-error`: correct code, `success` with `is_error: true`, exit 0 | the reported cost, 2 |
| Otherwise | `finished` | `accept-pass`: correct code, two result events, the second with the higher cost | the second cost, 2 |
| | `finished` | `accept-wrong`: code that fails one hidden file | the reported cost, 1 |

A timed-out session that did print a result event keeps the cost of that event.

`accepted` is `true` for `accept-pass` only (J-4).

### 5.6 Lint, check 24 (written by test-agent, before Step 1)

Lint is red until Step 4 is done. The check is called at the end of the list in `main()` and described as check 24 in the module docstring. It uses the existing `_run_helper` and `report`, in the form of `check_usage_log_contract`.

```python
BENCH_PREFIX = "bench contract: "
BENCH_SELFTEST = "bench/selftest.py"
BENCH_SELFTEST_TIMEOUT_S = 120    # twice the limit of NFR 2.2: lint may run on a busy machine
BENCH_CASES = (...)        # every case name of section 2
BENCH_MUTANT = "mutant early-hidden"

def _bench_findings(code: int, out: str, err: str) -> List[str]: ...
def _selftest_bench() -> List[str]: ...
def check_bench_contract(root: Path) -> None: ...
```

```text
check_bench_contract
  Validates:  root -> an existing directory (guaranteed by main())
  Fails with: never raises; one report line with BENCH_PREFIX for each of: bench/bench.py or
              bench/selftest.py missing, or one that does not parse as Python 3.8; a finding of
              _bench_findings; a finding of _selftest_bench
  Invariants: runs the self-test only through _run_helper, from a temporary directory; changes no
              file; calls no CLI

_bench_findings, _selftest_bench
  Validates:  none — internal, called by check_bench_contract
  Fails with: never raise; _bench_findings gives a finding for a non-zero exit (with the first
              FAILED line, or "timeout"), and for each case or mutant without its "ok" line;
              _selftest_bench gives one for each mutant of a clean output that is not detected:
              exit 1, timeout, each "ok" line removed
  Invariants: pure
```

## 6. Steps

The tests of 5.4 and the check of 5.6 exist and are red before Step 1.

### Step 1 — Commands and validated inputs

**Goal:** `run` rejects every invalid input before anything starts.

**File(s):** `bench/bench.py`, `bench/.gitignore`

**Types/Signatures:** the constants, `BenchError`, `Arm`, `Task`, `load_arm`, `load_task` and `main` of 5.3.

**Implementation Notes:**
- `argparse` exits 2 by itself for a missing option. Turn off `allow_abbrev`.
- `bench/.gitignore` has the lines `results/` and `__pycache__/`.
- Implements the Validates line of `bench.py run`, except the ref (Step 2).

**Done-when:** `reject-max-spend`, `reject-task`, `reject-arm` and `reject-arm-flag` pass with `--only`; `git check-ignore bench/results/x.json` exits 0.

### Step 2 — Run folder, workspace and plugin copy

**Goal:** A prepared run folder holds the workspace and the plugin copy, and nothing of the harness.

**File(s):** `bench/bench.py`

**Types/Signatures:**

```python
def make_workspace(task: Task, run_dir: Path) -> Path: ...
def resolve_ref(plugin_repo: Path, ref: str) -> str: ...
def export_plugin(plugin_repo: Path, commit: str, run_dir: Path) -> Tuple[Path, Optional[str]]:
    """Return the folder of the copy and its plugin version."""
```

```text
make_workspace, resolve_ref, export_plugin
  Validates:  none — internal, inputs validated by `bench.py run`
  Fails with: a git command that fails, or an unknown ref -> BenchError
  Invariants: write only in the run folder; the plugin repository is read, never changed
```

**Implementation Notes:**
- Git runs with `GIT_CONFIG_GLOBAL` set to the null device, `GIT_CONFIG_NOSYSTEM=1`, no other `GIT_*` name, `core.hooksPath` set to the null device, and `GIT_TIMEOUT_S`. Add with `--force`, so that a `.gitignore` in `start/` hides nothing.
- Extract with `tarfile`; pass `filter="data"` only when the module has `data_filter`.
- Remove the run folder in a `finally`, with read-only files in it as well.

**Done-when:** `reject-ref` passes with `--only`; no run folder is left in the temporary folder after it.

### Step 3 — Session and score

**Goal:** The session runs once with its budget, and the hidden tests decide after it is gone.

**File(s):** `bench/bench.py`

**Types/Signatures:** `run_session`, `place_hidden_tests` (5.3), and:

```python
class Outcome(NamedTuple):
    end: str
    cost_usd: Optional[float]
    models: Dict[str, Dict[str, Optional[float]]]

def read_stream(stream: Path, timed_out: bool, exit_code: int) -> Outcome: ...
def score(task: Task, workspace: Path) -> int:
    """Run each hidden test file and return how many passed."""
```

```text
read_stream, score
  Validates:  read_stream: every event is external data -> the table of 5.5 and the number and
              name rules of 5.3; score: none — internal
  Fails with: never raise for the content of the stream or for a test that fails
  Invariants: no text of the stream is returned, except model names that match MODEL_PATTERN
```

**Implementation Notes:**
- `start_new_session=True`. On a timeout send SIGTERM to the group, wait `KILL_GRACE_S`, then SIGKILL. After a normal exit send SIGKILL to the group too; a group that no longer exists is not an error.
- Read the stream line by line, as bytes, with invalid UTF-8 replaced.
- Give each hidden test its own process group as well, and kill it on its timeout.

**Done-when:** each `accept-*` case, run with `--only`, now fails only because there is no result file; no process of the stub is left after them.

### Step 4 — Result file and report

**Goal:** Each run leaves one valid result file, and `report` lists them all.

**File(s):** `bench/bench.py`

**Types/Signatures:** `parse_result` (5.3), and:

```python
def write_result(results_dir: Path, result: Dict[str, object]) -> Path: ...
def render_report(results: List[Dict[str, object]], built: str) -> str: ...
```

```text
write_result, render_report
  Validates:  write_result passes its own output through parse_result before the rename;
              render_report: none — internal, results come from parse_result
  Fails with: write_result -> OSError or BenchError, turned into exit 1 by `run`
  Invariants: an existing result file is never replaced; render_report is pure
```

**Implementation Notes:**
- Build the result key by key from the table of 5.3. Never copy an event or the environment into it.
- Create the report file with mode `x`, after the whole text is ready.

**Done-when:** `python3 -I -B bench/selftest.py` exits 0, in under 60 seconds, with `mutant early-hidden: ok`; `python3 -I scripts/lint_plugin.py` exits 0 with `0 problem(s)`; `git status --porcelain` is the same before and after both.

## 7. Delivery Record

**Delivered:** 2026-12-27   **Baseline:** `d3b43418d4fca6c67879d4244ad63d913eda6136`

Red evidence for every row but the lint half of AC-7: the case failed with `NotImplementedError: main` from the stub `bench/bench.py`, before any implementation.

| Criterion | Test (path › name) | Red evidence | Green evidence |
|-----------|--------------------|--------------|----------------|
| AC-1 | `bench/selftest.py` › `run-result` | failed: not implemented | passed |
| AC-2 | `bench/selftest.py` › `report` | failed: not implemented | passed |
| AC-3 | `bench/selftest.py` › `isolation` | failed: not implemented | passed |
| AC-4 | `bench/selftest.py` › `accept-pass`, `accept-wrong`, `accept-error`, `accept-budget`, `accept-no-result`, `accept-timeout` | failed: not implemented | passed |
| AC-5 | `bench/selftest.py` › `privacy`, `report-rejects` | failed: not implemented | passed |
| AC-6 | `bench/selftest.py` › `reject-max-spend`, `reject-task`, `reject-arm`, `reject-arm-flag`, `reject-ref` | failed: not implemented | passed |
| AC-7 | `bench/selftest.py` › `mutant early-hidden`; `scripts/lint_plugin.py` › `_selftest_bench` | mutant: its control run could not pass; lint: 18 `bench contract:` problems | passed |

**Files changed:** `bench/bench.py` (harness), `bench/selftest.py` (cases and mutant), `bench/fixtures/` (stub CLI, sample arm and task), `bench/.gitignore`, `scripts/lint_plugin.py` (check 24), `README.md` (Benchmark section), `CLAUDE.md` (check 24), this card, the map.
**Tests:** 65 added — command: `python3 -I -B bench/selftest.py` — result: 65 passed, 0 failed; lint `python3 -I scripts/lint_plugin.py` exit 0
**Review findings:** 6 found, 6 fixed, 0 open (signals left a paid session running; path errors gave a traceback; git attributes applied; partial report file; two tests passed emptily as root; host-name check could fail). The review also listed stated rules without a case; cases were added for them.
**Docs updated:** `README.md`, `CLAUDE.md`
**Deviations from card:** one implement-agent run for the four steps, not one per step; two sentences of the card corrected to match the code (the default failure message, and an ignored SIGHUP). After Gate 1, changed in this card: the default failure message, an ignored SIGHUP, the `--cli` exceptions of the self-test, the stub's timeout order, the Limits paragraph (signals), the invariants that refer to it, and the error message rule of `parse_result`.
**Learnings:** the self-test adds about 27 s to every lint run.
