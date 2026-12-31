# Phase 1 — Script (Sequential)

Builds `scripts/agentic_gate.py`, its self-test and the usage log's reading of its command record, without removing any existing text or pin. Each step adds its cases to the self-test table, so `self-test` passes at the end of each step.

---

## Step 1.1 — Config reader, `check-commands`, self-test harness

**Goal:** Read and check the gate config of `origin/<default>` (spec 3.2, 3.4).

**File(s):** `scripts/agentic_gate.py`

**Types/Signatures:**

```python
EXIT_PASS, EXIT_VERDICT, EXIT_USAGE, EXIT_CONFIG, EXIT_ERROR = 0, 1, 2, 3, 4
CONFIG_FILE = "agentic-backlog.yaml"
Scalar = Union[str, int, bool, None]
Yaml = Union[Scalar, List["Yaml"], Dict[str, "Yaml"]]

class ConfigError(Exception): """str(exc) is the whole `config: ...` line."""
class GateError(Exception): """Internal, git or file error: exit 4."""

class ConflictKey(NamedTuple):
    name: str
    paths: Tuple[str, ...]
    on_update: str

class AffectedCases(NamedTuple):
    """Values as written; only the selection helper judges them."""
    usable: bool                           # False: a value has a type that no option can carry
    command: str                           # "" when missing
    cases_dir: str
    tag: Optional[str]
    no_case_paths: Tuple[str, ...]
    full_paths: Tuple[str, ...]

class GateConfig(NamedTuple):
    build: Optional[str]
    lint: Optional[str]
    test: Optional[str]
    test_detected: bool                    # test comes from --command, not from the config
    allow_narrowing: bool
    test_summary: Optional[str]
    preflight: Optional[str]
    reuse_suite: bool
    affected_cases: Optional[AffectedCases]
    pre_gate: Tuple[str, ...]
    gate_lock: bool
    command_locks: Tuple[Tuple[str, str], ...]   # (match, lock)
    wait_s: int
    merge_queue: bool
    conflict_keys: Tuple[ConflictKey, ...]

def parse_yaml(text: str) -> Dict[str, Yaml]: ...
def find_mask(command: str) -> Optional[str]: ...
def find_narrowing(command: str) -> Optional[str]: ...
def load_config(base: str, detected: Dict[str, str]) -> GateConfig: ...
def check_commands(options: argparse.Namespace) -> int: ...
```

```text
parse_yaml
  Validates:  text -> the subset of spec 3.4; no duplicate key in a mapping
  Fails with: ConfigError `config: cannot read agentic-backlog.yaml (line <n>: <reason>)`
  Invariants: pure; never turns unsupported syntax into a default
load_config
  Validates:  each key as the key table below says; masks; narrowing
  Fails with: ConfigError (P-2, P-3, spec F-9, the two test-summary lines of the skill's tick start step 3); GateError when git fails;
              a --command for a key that the config sets -> usage error, exit 2
  Invariants: reads the file from the commit `base` only; writes nothing
check-commands (command line)
  Validates:  arguments (exit 2), then load_config
  Fails with: exit 3 with one stdout line; exit 4 with one stderr line
  Invariants: does not fetch and writes nothing
self-test (command line)
  Validates:  no further argument
  Fails with: exit 1 when a case fails
  Invariants: writes only in temporary directories; prints `<case>: ok` or `<case>: FAILED <detail>`, then `cases: <n>, failed: <m>`
```

**Implementation Notes:**
- Plain scalars: `true` and `false`, `null`, `~` and an empty value, and decimal integers have their type; every other one is a string. Double-quoted scalars accept only the escapes `\"`, `\\`, `\n` and `\t`.
- A key without a value counts as unset, except `merge_queue`, which is then invalid.
- Key table:

| Key | Accepted | Any other value |
|-----|----------|-----------------|
| `commands`, `locks` | mapping | exit 3 (P-3) |
| `commands.build`, `lint`, `test`, `preflight` | non-empty string | exit 3 (P-3) |
| `commands.allow_narrowing`, `commands.reuse_suite` | literal `true` is on | off, no error |
| `commands.test_summary` | what its helper's `validate` accepts | exit 3 with today's two lines |
| `commands.affected_cases` | anything; only a string `command` is read, for masks | never an error here; decided at the selection (1.4) |
| `pre_gate` | list of non-empty strings | exit 3 (P-3) |
| `locks.gate` | literal `false` is off | on, no error |
| `locks.commands` | list of mappings with a non-empty `match` and a `lock` that is a plain file name | exit 3 (P-3) |
| `locks.wait_s` | integer, 0 or more | exit 3 (P-3) |
| `merge_queue`, `conflict_keys` | P-2 | exit 3 (P-2) |

- `base` is `origin/<default>` when the remote `origin` exists, else the local default branch. A file absent from that commit is all defaults; a failing git command is not absence.
- Mask rules as in the skill's Quality gate section, on every gate command, `pre_gate`, `preflight` and `affected_cases.command` included. A line break counts as `;`. Narrowing: only the test command.
- Helpers run as subprocesses with `sys.executable -I -B`, from the folder of the script's own file, with a 120 s limit. `commands.test_summary` is validated with the `validate` command of its helper.
- An option value that comes from the config is passed as `--option=<value>`, so a leading `-` stays a value.
- The harness isolates fixture repositories from the user's git config, as `_cg_env` in `scripts/lint_plugin.py` does, and runs cases concurrently. A fixture replaces a helper by running a copy of the script next to a stub.
- Cases:

| Case | Covers |
|------|--------|
| `config-syntax` | every accepted form of spec 3.4, also under an ignored key; every rejected form tried |
| `config-values` | defaults and every row of the key table |
| `config-queue` | P-2: one fixture for each rule of the reference's Config section |
| `config-source` | spec 1.1: neither the unit's branch nor the working tree is read; no file |
| `config-test-summary` | valid pattern, invalid pattern, helper that fails |
| `config-affected` | an invalid `commands.affected_cases` is accepted; a masked `command` in it is exit 3 |
| `f09-masked` | each mask, in each kind of command; a pipe and `&&` accepted |
| `f09-narrowed` | each token, a test file, near misses, `allow_narrowing` |
| `f19-bad-syntax` | F-19, exit 3 |
| `command-option` | detected commands checked and used; refused when the config sets the key |

**Done-when:** `self-test` exits 0 with these cases, and `check-commands --default main` exits 0 in this repository.

---

## Step 1.2 — Catch-up merge and conflict keys

**Goal:** Bring the default branch in, or stop with the merge verdicts (spec 4.1 items 1 to 3).

**File(s):** `scripts/agentic_gate.py`

**Types/Signatures:**

```python
VERDICTS = ("pass", "code_failure", "merge_conflict", "on_update", "infra")

class Stop(Exception):
    """Ends step 2 with a verdict other than pass."""
    verdict: str
    reason: str
    conflicts: Tuple[str, ...]
    on_update: Tuple[ConflictKey, ...]
    on_update_kind: Optional[str]          # "merge", "merged_up" or None
    decided_by: Tuple[str, ...]

def git(*args: str) -> bytes: ...
def require_clean_tree() -> None: ...
def held_keys(config: GateConfig, declared: Sequence[str], old: str, new: str) -> Tuple[ConflictKey, ...]: ...
def catch_up(config: GateConfig, base: str, declared: Sequence[str], report: str) -> None: ...
```

```text
git
  Validates:  none — internal
  Fails with: GateError on a non-zero exit, a timeout or an OSError
  Invariants: writes only with the commands of spec D-5; never prompts
held_keys
  Validates:  declared -> names that conflict_keys lacks are ignored
  Fails with: Stop(infra) when git cannot list the diff
  Invariants: order of the config; empty when merge_queue is unset
catch_up
  Validates:  none — internal, inputs validated by load_config and the command line
  Fails with: Stop(merge_conflict | on_update | infra); GateError when a merge fails without an unmerged path
  Invariants: commits nothing for a held key; never aborts a merge
```

**Implementation Notes:**
- The matching by diff and the detection of a branch merged up elsewhere follow `references/backlog-merge-queue.md`, sections Keys a branch holds and Merged up elsewhere, with `HEAD` as the tip.
- Keys are read before the merge, so that a failed read leaves the tree untouched.
- `on_update_kind` is `merge` for both verdicts of a started merge with a held key.
- An `on_update applied:` line counts only at the first column, when it names every held key and ends with the full commit id of the base. An unreadable `--report` is a file error.
- Cases:

| Case | Covers |
|------|--------|
| `catch-up-clean` | behind without a held key: merged and committed; up to date: no merge |
| `f13-conflict` | F-13; the merge is left in progress |
| `f14-key-clean`, `f14-key-conflict` | F-14; key held by path and by `--declared-key` |
| `f14-merged-up` | F-14; the applied line present, for another base, for fewer keys |
| `f15-keys-unreadable` | F-15 |
| `f19-dirty-tree` | F-19 and a merge in progress; a change under `.agentic-backlog/` is not dirty |
| `ec1-no-remote` | EC-1 |

**Done-when:** `self-test` exits 0 with these cases.

---

## Step 1.3 — Verifier integrity

**Goal:** Find changes that make the verifier easier to pass (spec 4.3, F-3 to F-8 and F-20).

**File(s):** `scripts/agentic_gate.py`

**Types/Signatures:**

```python
VERIFIER_CONFIG: Tuple[str, ...]           # base-name and path patterns of ref:27-34
COMMAND_FILES: Tuple[str, ...]             # Makefile, package.json, the CI workflow patterns
ASSERTION_RE: "re.Pattern[str]"            # ref:39
MARKER_RE: "re.Pattern[str]"               # ref:40

def is_test_file(path: str, case_folders: FrozenSet[str]) -> bool: ...
def named_in(path: str, artifacts: Sequence[str]) -> bool: ...
def verifier_integrity(config: GateConfig, base: str, artifacts: Sequence[str]) -> List[str]: ...
```

```text
verifier_integrity
  Validates:  artifacts -> existing files or folders (else GateError); every readable text file of a folder counts
  Fails with: Stop(code_failure) for F-3 and F-5; its reason names the first path
  Invariants: returns the facts in path order; only fails or flags, never passes a unit
```

**Implementation Notes:**
- Base and head are those of `ref:23`; renames are not followed and paths are read NUL-separated.
- Fact formats, each cut to 300 characters: `verifier config changed: <path>`, with ` (adds <mask or narrowing>)` for F-20; `test deleted: <path> (named in the artifacts)`; `test assertions dropped: <path> (<old> to <new>)`; `test marker added: <path>: <marker>`; `case declaration changed: <path>`.
- Sections inside a verifier-config file are not told apart: any change of a listed file is a fact.
- Assertion lines are counted in both versions of a modified file. Markers and F-20 look at added lines only.
- A path counts as named only with no path character right before or after it, so a longer path does not name a shorter one.
- Cases: `f03-gate-config`, `f04-verifier-config`, `f05-test-deleted`, `f06-deletion-named` (file, parent folder, top-level folder not enough), `f07-test-weakened`, `f08-covers-changed`, `f20-mask-added`.

**Done-when:** `self-test` exits 0 with these cases.

---

## Step 1.4 — Commands, locks and their decisions

**Goal:** Run `pre_gate`, build, lint, pre-flight and tests and decide each result (spec 4.1 items 4 and 5, 4.3, 4.4).

**File(s):** `scripts/agentic_gate.py`

**Types/Signatures:**

```python
REPORT_LINES: Tuple[str, ...]              # the lines the script itself writes, with <placeholders>; list below
INFRA_TEXTS: Tuple[str, ...]               # the three log texts of F-15
INFRA_SIGNALS = (1, 2, 9, 15)              # HUP, INT, KILL, TERM
API_ERROR_TEXTS: Tuple[str, ...]           # ref:185

class CommandResult(NamedTuple):
    name: str
    status: int                            # 0-255; 128+n when a signal ended it, 75 on a lock timeout
    start: str                             # UTC, before the locks are taken
    end: str
    log: str
    lock_timeout: bool

class Gate:
    """State of one run: config, base, item, report lines, logs, statuses, suite_head."""
    def run_command(self, name: str, argv: Sequence[str], text: str) -> CommandResult: ...
    def decide(self, result: CommandResult) -> None: ...
    def reuse(self, suite_head: str) -> bool: ...
    def record(self, result: CommandResult) -> None: ...
    def select_cases(self) -> Optional[int]: ...        # None: full run; else the number of cases
    def preflight(self) -> None: ...
    def test(self, cases: Optional[int]) -> None: ...

def nothing_ran(log: str) -> bool: ...
```

```text
Gate.run_command
  Validates:  none — internal; `text` is matched against locks.commands
  Fails with: GateError on a file or start error; a lock timeout is a result, not an error
  Invariants: the log is opened after the locks are held; one log and its summary lines per command
Gate.decide, Gate.preflight, Gate.test
  Validates:  none — internal
  Fails with: Stop(infra) for the causes of F-12, F-15 and F-16 only; Stop(code_failure) for every other failure
  Invariants: a gate summary never decides
Gate.record (persisted: .agentic-backlog/gate/<item>-commands.jsonl, spec 3.6)
  Validates:  none — internal
  Fails with: GateError when the line cannot be written
  Invariants: one JSON object per command, keys `name`, `start`, `end`, `exit`; times are UTC `YYYY-MM-DDTHH:MM:SSZ`; append-only, never deleted
```

**Implementation Notes:**
- `REPORT_LINES` holds the texts of `CG_LINES` and `AC_GATE_STRINGS[15,17,18]` unchanged, `gate summary unavailable: <name>` and `GATE_EXIT=<n>`. New ones: `gate lock not used: <reason>` (EC-4) and `config: narrowed test command allowed: <cmd>` (today's warning for `allow_narrowing`).
- Locks (spec 6): `gate` first, then the matching names sorted, each name once. Taken for one command, each with its own `wait_s`.
- EC-5: the command inherits the lock descriptors, so a killed script does not free the lock. After a normal end the script unlocks explicitly, so a leftover background process does not keep it.
- Every status is decided in this order: lock timeout, signal, `INFRA_TEXTS` in the log of a non-zero exit, exit status, test summary, "Nothing ran".
- A shell reports a killed child as 128+n, so that status counts as the signal n. Only `INFRA_SIGNALS` are `infra`; a fault signal is an ordinary failure (F-22).
- The record has a line for every command of `run_command`, `pre_gate` and a lock timeout (exit 75) included.
- An `affected_cases` that is not `usable` gives the helper-failed line with exit 3, without running the helper; every other invalid value reaches the helper, which refuses it.
- The pre-flight is `infra` only for a lock timeout or an API error.
- "Nothing ran" reads the log without ANSI sequences; for a subset, each case's part on its own (`ref:163`).
- A subset runs the script file that the selection helper wrote, not a `-c` string.
- `suite_head` (`ref:130`, `ref:164`): a lock timeout means the command did not run and leaves it unchanged.
- Cases:

| Case | Covers |
|------|--------|
| `f01-pass` | F-1, no optional key set |
| `f02-build-lint` | F-2 for `pre_gate`, build and lint; later commands do not run |
| `f10-nothing-ran` | F-10: each pattern of `ref:44` and its near misses |
| `f12-helper-fails` | F-12 |
| `f15-lock-timeout` | F-15, lock held by `flock(1)`; P-6 |
| `f15-signal` | F-15: each of the four signals |
| `f15-log-cause` | F-15; the texts in the log of a passing command change nothing; infra wins over the summary |
| `f18-full` | the two settings that always give the full run; a full run decided by the helper |
| `f18-invalid-config` | F-18: a value the helper refuses, a missing `command`, a wrong type: full run with the helper-failed line, exit 3 |
| `f21-api-error-in-test` | F-21 |
| `f22-fault-signal` | F-22: each of the five signals |
| `suite-head` | null after a failed run, unchanged when no test ran, the head after a full pass |
| `ec2-no-test-command`, `ec3-suite-head`, `ec4-lock-off`, `ec5-killed` | EC-2 to EC-5 |
| `commands-logged` | names and contents of all logs, stderr included, statuses 0 and 3 |
| `command-order` | the order of spec 4.1 item 4 |
| `helper-lines` | helper output copied verbatim; helpers of the working tree are not used |
| `summary-helper-fails` | the summary helper fails: the line is written and the verdict is unchanged |

- F-11, F-16, F-17 and the rest of F-18 are covered by the ported cases, which need `run` and come in step 1.5.

**Done-when:** `self-test` exits 0 with these cases.

---

## Step 1.5 — `run` and the verdict file

**Goal:** Join the parts into `run` with the exit codes of spec 3.2 and the file of spec 3.3.

**File(s):** `scripts/agentic_gate.py`

**Types/Signatures:**

```python
def write_verdict(path: str, verdict: Dict[str, object]) -> None: ...
def run(options: argparse.Namespace) -> int: ...
def main(argv: Optional[List[str]] = None) -> int: ...
```

```text
run (command line, spec 3.2)
  Validates:  --item -> [A-Za-z0-9][A-Za-z0-9._-]{0,63}; --command -> build|lint|test=<non-empty>, one per name; --default -> a branch git resolves
  Fails with: the exit codes of spec 3.2; any exception not named there -> exit 4
  Invariants: after an exit other than 0 and 1 there is no file at --out; exit 0 only with verdict pass
verdict file (persisted)
  Validates:  a reader applies spec 4.2 before it uses the file
  Fails with: a write error -> exit 4 and no file
  Invariants: all keys of spec 3.3 in every file, unused ones empty or null; replaced in one operation
```

**Implementation Notes:**
- `head` is read when the verdict is built. `GATE_EXIT` follows `ref:79`, is the last line of `report` and equals `gate_exit`; it is 1 for a verdict that ran no command.
- `decided_by` is empty for a failure without a command log. A `code_failure` of "Nothing ran" has a reason that starts with `nothing ran`.
- stdout carries one line, `gate: <verdict> (<reason>)`.
- Cases: `verdict-format`, `gate-exit` (pass, failed command, failure before any command), `crash-no-verdict` (killed while a command runs, an internal exception, an old file at `--out`), `git-writes` (D-5, by recording the git commands of whole runs), `command-record` (the lines of two runs of one item, the second after a `merge_conflict`).
- The 31 cases of `00-overview.md`, Ported Cases, run the whole `run` on their fixture and compare the exact line, whether pre-flight and test ran, and `suite_head`. The affected-cases scenarios replay the recorded helper output with a stub; the ids of the fixture's own commits replace the recorded ones.

**Done-when:** `self-test` exits 0; every row F-1 to F-22 and EC-1 to EC-5 has a passing case that starts with its id.

---

## Step 1.6 — Lint check of the script

**Goal:** Run the self-test and the config parser in every lint.

**File(s):** `scripts/lint_plugin.py`

**Types/Signatures:**

```python
GS_PREFIX = "gate-script contract: "
GS_HELPER = "scripts/agentic_gate.py"
GS_CASES: Tuple[str, ...]                  # every case name of Phase 1
GS_IMPORTS: FrozenSet[str]                 # exactly the modules the script imports
GS_SELFTEST_TIMEOUT_S = 300

def check_gate_script_contract(root: Path) -> None: ...
```

```text
check_gate_script_contract
  Validates:  root -> an existing directory (guaranteed by main())
  Fails with: never raises; each violation is one report line with GS_PREFIX
  Invariants: never imports the script; writes only in temporary directories
```

**Implementation Notes:**
- Model: `check_plan_contracts_contract`, with its import, Python 3.8 and per-case checks and its own mutant self-test.
- Config check: `check-commands` exits 0 in a temporary repository whose default branch holds `agentic-backlog.yaml`, then the template, then each commented example of the template on its own. An example starts at a commented top-level key, which is indented three spaces after the `#` or stands alone as `# <key>:`, and runs to the last commented line indented at least three spaces. It is uncommented with its relative indentation and checked as the whole file, because added to the template it would repeat keys. At least one example must be found.

**Done-when:** The lint exits 0; a `GS_CASES` name that the script lacks makes it exit 1.

---

## Step 1.7 — Usage log reads the command record

**Goal:** Keep the gate `command` lines of the usage log (spec 3.6).

**File(s):** `scripts/agentic_usage.py`, `references/usage-log.md`, `scripts/lint_plugin.py`

**Types/Signatures:**

```python
def _recorded_calls(root: str, item: str, name: str) -> List[Call]: ...
```

```text
_recorded_calls
  Validates:  each line of the record -> the keys, types and time format of Gate.record; `end` not before `start`
  Fails with: never fails; a damaged line is skipped, an absent, unreadable or non-regular file gives []
  Invariants: read-only; sorted by start
```

**Implementation Notes:**
- `_gate_lines` uses the record for a command name only when no `Bash` call in the run's window redirects to that name's log. The two sources are never mixed for one name and window.
- Recorded calls then go through the same window, cost and `log overwritten` rules as `Bash` calls. Both ends are known, so a command has its own `end` and `duration_s`.
- `exit` keeps its present rule: 0 for a recorded 0, else `null`.
- The line of a reused suite is written only when neither source has a test run.
- New self-test cases, also added to `USAGE_CASES`:

| Case | Covers |
|------|--------|
| `record-one-run` | name, cost, duration, `runs` and `exit` of a recorded command |
| `record-two-runs` | two runs in one window: `runs` 2, durations summed, `log overwritten` |
| `record-other-window` | a recorded run outside the window is not counted |
| `record-bash-first` | a `Bash` call and a record for one name: only the call counts |
| `record-damaged` | damaged lines, no file, a folder in its place |
| `record-reused` | a reused suite with recorded build and lint |
| `record-order` | records sorted by start |

**Text rules:** (`references/usage-log.md`)
- The record is one more machine-written source; its path, its keys, its writer, and when `sync` uses it.
- The limits on a call that writes several gate logs and on `exit` say that they are about `Bash` calls.

**Done-when:** The lint exits 0 with the seven new cases; the existing usage self-test cases pass unchanged.
