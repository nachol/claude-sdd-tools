# Implementation Plan — Gate failure causes

Spec: `specs/gate-causes/spec.md`. All steps are inline in this file. Paths are relative to the repository root.

## Execution Order

```
1.1 helper: records, classify ─> 1.2 helper: flaky, summary ─> 1.3 texts ─> 1.4 eval cases, lint check 23
```

Run the steps in numeric order. `python3 -I scripts/lint_plugin.py` exits 0 at the end of every step.

## Phases

| Phase | File | Type | Description |
|-------|------|------|-------------|
| 1 | `00-overview.md` (this file) | Sequential | Four steps: helper in two parts, texts, eval cases with the lint contract |

## Dependencies Graph

```
1.1 record format, classify ──> 1.2 (reads and appends the records)
1.1, 1.2 ──> 1.3 (the texts describe the command and the summary)
1.2 ──> 1.4 (the fixture summary is the helper's output)
1.3 ──> 1.4 (check 23 pins the texts; the qga graders check the tag rule)
```

## Conventions

- Content in English, without home paths or machine names. Never commit.
- Do not change `skills/agentic-backlog/SKILL.md`, `references/backlog-event-emission.md`, `skills/workflow-status/SKILL.md`, `agentic-backlog.yaml` or `.claude-plugin/plugin.json`. Add no file under `scripts/`.
- `scripts/agentic_usage.py` keeps its import list exactly (lint pins it) and parses as Python 3.8. Every function has a docstring with the `Validates` / `Fails with` / `Invariants` lines, private and self-test functions included.
- Acceptance tests are the self-test cases of the helper and the eval graders. Each step names them, because lint pins the self-test names. No step runs `claude plugin eval`: the outer gate does.
- Vocabulary: a *unit* is the events of one item up to and including a `pr-merge`; a *record* is a line of `gate-causes.jsonl`.

### Assumptions where the spec is open

| # | Point | Adopted |
|---|-------|---------|
| A-1 | Grammar of a "parseable FAIL row" (EC-5) | A line starting with `\|`, split at each `\|` not preceded by `\`, with at least 4 cells: cell 1 is `1`–`4`, cell 3 is `FAIL`, cell 4 is the Evidence. `*` and backticks around cells 1 and 3 and around the tag are ignored, as in the existing qga graders |
| A-2 | Place of the `flaky` step in `sync` | After the usage append and before the summary is rendered, so that the summary shows it. Without an event log `sync` still writes nothing |
| A-3 | Summary when the causes file or the event log beside it cannot be read | Causes file: as if it were absent. Event log: no units, so `No gated units yet.` |
| A-4 | Order of `classify` and the `sync` call that follows a `gate-fail` event | `classify` first: the summary then holds the record, and a new file starts at the event |
| A-5 | Cause table when counted units have no failures | Header and separator, no rows |

---

## Step 1.1 — Records and the `classify` command

**Goal:** Append one record with a fixed cause class for a gate failure.

**File(s):** `scripts/agentic_usage.py`

**Types/Signatures:**

```python
# Literal tuples next to the existing six: lint reads them with ast.literal_eval.
CAUSE_KEYS: Tuple[str, ...] = (
    "v", "kind", "ts", "item", "event_ts", "reason", "check", "class", "sha", "cases_dir",
    "cases", "passed_sha",
)
CAUSE_KINDS = ("start", "failure", "flaky")
CAUSE_CLASSES: Tuple[str, ...] = (
    "build", "lint", "test-failed", "untested-criterion", "untested-failure-mode",
    "contract-mismatch", "artifact-out-of-date", "scope", "verifier-integrity", "defensive",
    "review-open", "ci", "flaky", "unclassified",
)
CAUSE_REASONS: Tuple[str, ...] = (
    "s1-status", "s1-tests", "s1-lint", "s1-review-open", "s1-evidence", "conflict", "verifier",
    "pre-gate", "build", "lint", "preflight", "test", "nothing-ran", "qga", "ci", "infra",
)

CAUSES_FILE = "gate-causes.jsonl"
MAX_ROWS_CHARS = 200_000             # of classify's stdin
# reason -> (class, allowed `from` of the event). qga: the class comes from the rows.
# infra: no class, and any `from` that a gate-fail event can have.
_REASON_RULES: Dict[str, Tuple[Optional[str], Tuple[str, ...]]]
# check -> (allowed tags, class without a valid tag)
_CHECK_TAGS: Dict[int, Tuple[Tuple[str, ...], str]]

class Failure(NamedTuple):
    """What `classify` was told about one gate failure."""
    item: str
    reason: str
    cases_dir: Optional[str]
    cases: List[str]

def _git(root: str, *args: str, deadline: Optional[float] = None,
         data: Optional[bytes] = None) -> Optional[bytes]: ...
def _valid_entry(entry: str) -> bool: ...
def _units(events: List[Dict[str, object]]) -> Dict[str, List[List[Dict[str, object]]]]: ...
def _record(**values: object) -> Dict[str, object]: ...
def _valid_record(record: Dict[str, object]) -> bool: ...
def read_records(path: str) -> List[Dict[str, object]]: ...
def _qga_cause(rows: str) -> Tuple[Optional[int], str]: ...
def _branch_commit(root: str, item: str, deadline: Optional[float] = None) -> Optional[str]: ...
def _attempt(unit: List[Dict[str, object]], event: Dict[str, object],
             records: List[Dict[str, object]]) -> int: ...
def classify(root: str, failure: Failure, rows: str) -> int: ...
def _name(value: str) -> str: ...             # argparse type of --item and --case
def _cases_dir(value: str) -> str: ...        # argparse type of --cases-dir
def _read_stdin(limit: int) -> str: ...
```

Command line:

```text
classify --root <dir> --item <id> --reason <reason> [--cases-dir <dir>] [--case <name>]...
```

Defensive contracts:

```text
classify (command)
  Validates:  --root -> an existing directory; --item, --case -> ITEM_RE (fullmatch);
              --reason -> one of CAUSE_REASONS; --cases-dir -> _valid_entry() after one trailing
              "/" is removed; --case needs --cases-dir; stdin -> read for reason qga only, at
              most MAX_ROWS_CHARS
  Fails with: usage error -> exit 2; `usage: error <reason>` with exit 3: `no event log`,
              `no unrecorded gate-fail event of the item for this reason`,
              `<file> is not a regular file` (event log or causes file); OSError -> exit 4
  Invariants: writes only gate-causes.jsonl, with one append; prints one line on exit 0;
              persists no text of stdin
gate-causes.jsonl (persisted format)
  Validates:  a reader skips a line that is not an object with exactly CAUSE_KEYS, or with a value
              outside its rule
  Fails with: never fails; a skipped line does not count
  Invariants: append-only; no path other than cases_dir, no message text, no command string
_git
  Validates:  none — internal, arguments built by the callers
  Fails with: never fails; a non-zero exit, a timeout (GIT_TIMEOUT_S or the deadline), a passed
              deadline or git missing -> None
  Invariants: read-only, stdin closed or `data`, no shell
_name, _cases_dir
  Validates:  value -> ITEM_RE; a relative folder (_valid_entry)
  Fails with: argparse.ArgumentTypeError (exit 2)
  Invariants: pure
_read_stdin
  Validates:  none — any content
  Fails with: OSError
  Invariants: reads at most `limit`
_valid_entry, _units, _record, _valid_record, _qga_cause, _branch_commit, _attempt, Failure
  Validates:  none — internal, inputs validated by classify, read_events and read_records
  Fails with: never fails
  Invariants: pure (_branch_commit: read-only)
read_records
  Validates:  as gate-causes.jsonl above
  Fails with: OSError
  Invariants: read-only; a missing file is an empty list
```

**Implementation Notes:**
- Fill `_REASON_RULES` and `_CHECK_TAGS` from the two tables of spec 3.2, cell by cell.
- Extract `_git` from `stage_commits` and call it there too; its behaviour stays the same. Catch `OSError`, `ValueError` and `subprocess.SubprocessError`.
- `_valid_entry` has the rule of `valid_entry` in `scripts/agentic_affected_cases.py`: not empty, no backslash, and no empty, `.` or `..` segment, one trailing `/` allowed. Step 1.2 uses it for `covers.txt`. The stored `cases_dir` has no trailing `/`. Repeated `--case` values are kept once, in order.
- `_valid_record` applies the record table of spec 3.2:
  - `start`: only `v`, `kind` and `ts` are set, `cases` is `[]`.
  - `failure`: `class` equals the class of the reason; `null` for `infra`; for `qga` an allowed tag or the default class of its `check`, or `unclassified` when `check` is `null`. `passed_sha` is `null`.
  - `flaky`: reason `preflight`, `test` or `nothing-ran`, `class` is `flaky`, `sha` and `passed_sha` match `SHA_RE`.
  - `cases` values match `ITEM_RE`; a non-empty `cases` needs a `cases_dir`. Test types before set membership, so that an unhashable value cannot raise.
- `_qga_cause`: grammar A-1. Take the first FAIL row of the lowest check number. The tag is `[<class>]` at the start of the Evidence, followed by a space. A tag that the check does not allow counts as no tag. No row gives `(None, "unclassified")`.
- Event choice, on the events of the item with type `gate-fail` and an allowed `from`, with a record looked up by (`item`, `event_ts`) among `failure` records:
  1. The newest one has a record with the same reason: print its line and write nothing.
  2. Otherwise take the newest one without a record; none is exit 3.
- `sha`: read `branch` with `_state_items`, then `rev-parse --verify --quiet refs/heads/<branch>^{commit}`. Anything but a `SHA_RE` match is `null`. Never use `HEAD`.
- `_attempt`: the position of the event among the `gate-fail` events of its unit whose record is not `infra`. An event without a record counts.
- When the file holds no `start` record (an absent file included), write one (`ts` = the `event_ts` of the event) and the failure in the same `append_lines` call.
- `main`: move the bounded stdin read to a small helper with the limit as argument and use it for both commands. `--case` without `--cases-dir` calls `parser.error`. Update the module docstring (command, exit codes, both spec paths) and the comment that counts the literal tuples.
- Add these self-test cases to `_CASES`:

| Case | Covers |
|------|--------|
| `classify-reasons` | SC-1: every reason gives its class with each allowed `from`, and exit 3 with another `from` |
| `classify-qga-tags` | SC-1: every allowed tag of every check; no tag, unknown tag and a tag of another check give the default; the lowest check wins, then the first row; an escaped `\|` in a cell; `*` and backticks around cells and tag (A-1) |
| `classify-qga-unparsed` | EC-5: empty text, prose and PASS rows only; a FAIL row after the first `MAX_ROWS_CHARS` characters is not read |
| `classify-picks-event` | the newest unrecorded event; the attempt number skips `infra` and restarts after `pr-merge`; `gate cause: infra` |
| `classify-twice` | EC-1: same output, file unchanged |
| `classify-commit` | the sha of the item's branch while `HEAD` is on another one; EC-2: deleted branch gives `null` |
| `classify-start-record` | first call writes `start` with the event's time; the second adds none; a file without `start` gets one; the record keeps a repeated `--case` once and `cases_dir` without its trailing `/` |
| `classify-rejected` | exit 3 for each reason of the contract; exit 4 for a failed append |
| `classify-usage-errors` | exit 2 for each argument rule; nothing is written |
| `classify-privacy` | SC-6: `_MARKER` in the rows is in no written file and not on stdout, for `qga` and for another reason |

**Done-when:** `python3 -I -B scripts/agentic_usage.py self-test` ends with `failed: 0` and prints `ok` for the ten cases; the lint exits 0.

---

## Step 1.2 — `flaky` records and the summary figures

**Goal:** `sync` appends `flaky` records, and the summary shows first-pass yield, fix passes and causes.

**File(s):** `scripts/agentic_usage.py`

**Types/Signatures:**

```python
class GateUnit(NamedTuple):
    """The figures of one counted unit. `causes` holds one class per failure that is neither
    `infra` nor flaky."""
    item: str
    first_pass: bool
    fix_passes: int
    causes: List[str]
    flaky: int

def _commit_files(root: str, commit: str, deadline: float) -> Optional[Dict[str, Tuple[str, str]]]: ...
def _case_folders(tree: Dict[str, Tuple[str, str]], folder: str) -> Tuple[Set[str], Set[str]]: ...
def _parse_covers(data: bytes) -> Optional[List[str]]: ...
def _declarations(root: str, tree: Dict[str, Tuple[str, str]], folder: str,
                  deadline: float) -> Optional[Dict[str, List[str]]]: ...
def _is_flaky(root: str, record: Dict[str, object], passed: str, deadline: float) -> bool: ...
def _passed_later(units: List[List[Dict[str, object]]],
                  record: Dict[str, object]) -> Optional[str]: ...
def _descends(root: str, sha: str, commit: str, deadline: float) -> bool: ...
def _passing_commit(root: str, record: Dict[str, object], suite_head: Optional[str],
                    passed_at: str, deadline: float) -> Optional[str]: ...
def _flaky_records(root: str, events: List[Dict[str, object]],
                   records: List[Dict[str, object]]) -> List[Dict[str, object]]: ...
def record_flaky(root: str, path: str, events: List[Dict[str, object]]) -> None: ...
def gate_units(events: List[Dict[str, object]],
               records: List[Dict[str, object]]) -> List[GateUnit]: ...
def _read_gate_units(folder: str) -> Optional[List[GateUnit]]: ...
def _ordered_causes(units: List[GateUnit]) -> List[Tuple[str, int]]: ...
def _gate_line(units: List[GateUnit]) -> str: ...
def _gate_section(units: List[GateUnit]) -> List[str]: ...
def render_summary(lines: List[Dict[str, object]],
                   units: Optional[List[GateUnit]] = None) -> str: ...   # changed
```

Defensive contracts:

```text
record_flaky
  Validates:  path -> absent or a regular file; anything else ends the call
  Fails with: never fails; Rejected and OSError are swallowed (the log is advisory), git failures
              leave the record as it is
  Invariants: only appends to gate-causes.jsonl; prints nothing
render_summary
  Validates:  lines -> as today; units -> None (no causes file) or the result of gate_units
  Fails with: never fails
  Invariants: pure; with units None the text is byte-identical to the current one
sync (command)
  Validates:  as today
  Fails with: as today; the causes file never changes the exit status or stdout
  Invariants: writes usage.jsonl, usage-summary.md and gate-causes.jsonl; no event log -> nothing
summary (command)
  Validates:  as today; reads gate-causes.jsonl and events.jsonl in the folder of --usage
  Fails with: as today; a causes file that cannot be read counts as absent
  Invariants: writes no file
_commit_files, _case_folders, _parse_covers, _declarations, _is_flaky, _passed_later, _descends,
_passing_commit, _flaky_records, gate_units, _read_gate_units, _ordered_causes, _gate_line,
_gate_section, GateUnit
  Validates:  none — internal, inputs come from read_events and read_records
  Fails with: never fails
  Invariants: read-only
```

**Implementation Notes:**
- Order inside the existing `if os.path.exists(events_path)` branch of `sync`: read events once, append the usage lines, `record_flaky`, `_read_gate_units`, summary. Write the summary when `existing or added or units`: without usage lines an empty unit list writes none, on purpose, as today; keep `bool(added)` as the `changed` argument, since `_write_summary` compares the content itself. A second `sync` must still change no file.
- `record_flaky`: a file without a `start` record, an absent one included, gets one with the current time. Then follow spec 4.1 for each `failure` with reason `preflight`, `test` or `nothing-ran`, a `sha`, and no `flaky` record for its (`item`, `event_ts`). The later `gate-pass` has `from` `gate-build` and follows the failure in the list of the same unit. The step has one deadline, `FLAKY_BUDGET_S` (20 s) after its start, well below the 110 s of the loop's `timeout`; every git call of the step gets the remaining time as its limit.
- `_passing_commit`: `suite_head` from `_state_items` when it matches `SHA_RE` and is `sha` or a descendant (`merge-base --is-ancestor`); else `_branch_commit`, when it is `sha` or a descendant and its committer time (`log -1 --format=%ct`) is strictly earlier than the `ts` of the newest later build-gate pass. It becomes `passed_sha`.
- `_is_flaky` (the passing commit is already `sha` or a descendant):
  1. `diff --name-only --no-renames --ignore-submodules=none -z <sha> <passed> --` lists the changes. Decode with `surrogateescape`.
  2. True when every path starts with `specs/` or `odd/`; an empty list qualifies.
  3. False without a case, or when a path is `agentic-backlog.yaml` or `.claude-plugin/plugin.json` or lies under `<cases_dir>/<case>/` of a failed case.
  4. Only then list the files of both commits and read the covers files of the passing one. False when a failed case has no usable declaration, a path matches a failed case's entry, or a path outside `specs/` and `odd/` is in no case's declaration and in no case's own folder (the `owners` rule of `decide` in `scripts/agentic_affected_cases.py`, with `sha` as the base).
- `_declarations` reads all `covers.txt` with one `git cat-file --batch`. `_parse_covers` has the rules of `parse_covers` in `scripts/agentic_affected_cases.py`; as `read_covers` there, an entry that names no file of the commit (a folder ends in `/`) makes the declaration unusable. `None` means not flaky: any doubt keeps `test-failed`.
- `gate_units` follows the glossary of the spec. The start time is that of the first `start` record; without one no unit counts. A unit counts when its first `gate-pass` or `gate-fail` is not older than that, and it has a `gate-pass` from `gate-qga` or a `gate-fail` not recorded as `infra`. Fix passes are its `stage-start` events with `to` `fix-pass`. An unrecorded `gate-fail` is `unclassified`. A flaky failure still means that the unit is no first pass.
- `render_summary` with `units`:
  - Each item section gets, after its cost line, an empty line and the `Gate:` line of spec 4.1, with zeros and `Causes: none; flaky 0.` for an item without counted units.
  - Items with counted units and no usage lines follow the other items, in order of their first event, as `## <item>`, an empty line and the `Gate:` line.
  - The `## Gate causes` section comes after `Stages without data`, separated by an empty line. An empty list gives `No gated units yet.` instead of figures.
  - Causes, in the line and in the table, are ordered by count descending, then name. The mean has two decimals. Use `_table`.
- `_case_summary_text` changes: `sync` now creates the causes file, so its expected text gains `Gate: units 0, first pass 0, fix passes 0. Causes: none; flaky 0.` and the section with `No gated units yet.` No other existing case may need a change; if one does, look for a defect first.
- Add these self-test cases to `_CASES`, with real git repositories where a commit matters:

| Case | Covers |
|------|--------|
| `flaky-same-commit` | SC-2: `suite_head` equals `sha`; the failure line is unchanged, the new record holds both commits; a second `sync` adds none; a `sync` without a causes file writes `start` with the current time; so does one on a file without `start` |
| `flaky-artifact-changes` | SC-2: only `specs/` and `odd/` changed; a file moved from code into `specs/` stays `test-failed` |
| `flaky-covered-case` | SC-2: declared code that no failed case covers, or another case's own folder, gives `flaky`; an exact entry, a folder entry or a file in the case's own folder that changed stays `test-failed`; so do one touched case of two, an undeclared path, a full-run path and a helper folder of the cases folder |
| `flaky-no-covers` | SC-2: a case without `covers.txt`, or with an invalid one or an entry that names nothing, stays `test-failed` |
| `flaky-not-judged` | SC-2, EC-2, EC-3: without a descendant `suite_head` the branch head passes when committed before the newest build-gate pass (subset pass at the same commit and after a specs-only commit), else nothing is judged; `sha` null; no later `gate-pass` from `gate-build` in the unit; a `s1-tests` or `build` failure |
| `flaky-never-breaks-sync` | the causes file is a link or its append fails: exit status and output of `sync` are those without it; with no time budget left nothing is judged |
| `gate-summary` | SC-3: exact text with two items, one without usage lines; order of causes; `infra` left out; an unrecorded failure as `unclassified`; `flaky` apart; the same text from `sync` and `summary`; counted units without failures give a table without rows (A-5) |
| `gate-summary-not-counted` | a unit whose first gate event is older than `start`, and a unit with only `infra` failures, are not counted |
| `gate-summary-absent` | SC-5, EC-6: without the causes file `summary` prints exactly the text of today; so it does when the file is a link; a causes file without an event log gives `No gated units yet.` (A-3) |
| `gate-damaged-lines` | EC-4: broken JSON, wrong keys, values outside their rule and unhashable values are skipped by `sync`, `classify` and `summary` |

**Done-when:** the self-test ends with `failed: 0` and prints `ok` for the ten cases; the lint exits 0 with the eval fixture still unchanged, which shows that a lone `usage.jsonl` gives the same summary as before.

---

## Step 1.3 — References, trigger, tag rule and README

**Goal:** The loop runs `classify`, the verifier writes the tags, and the format is documented.

**File(s):** `references/usage-log.md`, `references/backlog-failure-handling.md`, `agents/quality-gate-agent.md`, `README.md`

**Types/Signatures:**

`references/usage-log.md`:

```text
## Vocabularies          three new bullets, values in the order of the helper's constants:
- **Cause kinds:** …     (CAUSE_KINDS)
- **Cause classes:** …   (CAUSE_CLASSES)
- **Cause reasons:** …   (CAUSE_REASONS)
## Gate cause record     new: the 12-key table (first cell `key`), the persisted-format contract
## Gate causes           new: the reason table, the tag table, the choice of the row, the flaky rule
```

`references/backlog-failure-handling.md`, a paragraph and a command after the two **Classify first** bullets and before step 1:

````markdown
**Record the cause.** Right after appending the `gate-fail` event of any gate step or of a red CI, `infra` failures included, and before the usage-log `sync` of that event, the coordinator runs:

```bash
timeout 110 python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_usage.py" classify \
    --root "$(git rev-parse --show-toplevel)" --item <id> --reason <reason> \
    [--cases-dir <dir>] [--case <name>]... <<'EOF'
<reason qga: the FAIL rows of the Quality Gate Result, verbatim; otherwise empty>
EOF
```
````

`agents/quality-gate-agent.md`, in `## Output` after the paragraph that follows the Result template:

```markdown
**Class tag.** The Evidence cell of every FAIL row starts with one tag, `[<class>]` and a space, without backticks. The bullet of the check that failed decides the tag. PASS rows carry none. A tag goes only on a row that is already FAIL and never turns an artifact note into a FAIL. An example row:
```

It is followed by the example row in a fenced block and by a table with the columns `Check`, `What failed` and `Tag`, one row per binding of spec 3.2.

Defensive contract:

```text
Class tag (wire format from quality-gate-agent to classify)
  Validates:  classify accepts only the tags of the row's check
  Fails with: never fails; a missing or wrong tag gives the default class of the check
  Invariants: never changes Overall, a verdict or the fix list
```

**Implementation Notes:**
- `usage-log.md`:
  - The two new sections must be `##` sections of their own: lint reads every backticked first cell of `## Usage line` as a usage key, and will read `## Gate cause record` the same way. Keep the reason table out of the latter.
  - Update the statements that stop being true: the summary is a function of three files; the helper has four commands; the exit table (codes 0 and 3 for `classify`); the layout with the `Gate:` line and the `## Gate causes` section; assumptions A-3 and A-5; "When the loop calls it".
  - The intro says that a model never types a number or time of the log. Add that the coordinator picks the reason of a failure from the fixed table, and the helper derives the class.
  - Limits to state: the figures start with the first record; a failure that nobody recorded is `unclassified`; two failures of one item in the same second share a record; `flaky` is judged only for the gate's pre-flight and test run; configured `no_case_paths` and `full_paths` are not read; a passing affected subset counts as the pass of the unit.
- `backlog-failure-handling.md`, after the command:
  - The reason comes from the table in `${CLAUDE_PLUGIN_ROOT}/references/usage-log.md`, section Gate causes. A failure classified `infra` has reason `infra`, whatever its step.
  - Append the stdout line to the item's report.
  - When the failed cases are known by name (affected cases, or a runner that names them), pass one `--case` per failed case and `--cases-dir` with `commands.affected_cases.cases_dir`, or the runner's case folder when that is unset.
  - If any failed case name does not match `[A-Za-z0-9][A-Za-z0-9._-]{0,63}` or is not a folder of the cases folder, pass neither `--case` nor `--cases-dir`.
  - Only the coordinator runs it, never a worker.
  - A non-zero exit, a timeout or a missing `python3` adds `usage log` to `Fallbacks used` and the report line `gate cause: not recorded (<reason>)`, and nothing else. It never changes a verdict, a retry, a block or the tick's status.
  - Leave every existing sentence of the file as it is: lint pins several.
- `quality-gate-agent.md`:
  - Bindings, exactly as in spec 3.2. Check 1: criterion without a real test or demo → `untested-criterion`; changed file outside the scope → `scope`. Check 2: failure-paths bullet → `untested-failure-mode`; verifier-integrity and skipped-test bullets → `verifier-integrity`; every other bullet → `untested-criterion`. Check 3 → `defensive`. Check 4: exposed symbol outside the contract → `scope`; the wrong side is a documentation file or a governing artifact while the code is right → `artifact-out-of-date`; every other case → `contract-mismatch`.
  - Leave the Result template as it is (a placeholder for the tag could be copied literally): put a literal example row under the **Class tag** rule, `| 1 | Traceability | FAIL | [scope] tools/x.py:1 — not in the plan | remove it |`, and state that a tag goes only on a row that is already FAIL and never turns an artifact note into a FAIL. Add one line to `## Rules`. Do not change the columns, the item order or the pinned artifact-notes sentences.
- `README.md`: extend the **Usage log** paragraph (the third file `.agentic-backlog/gate-causes.jsonl`, what the summary shows, that it changes no verdict) and its list of limits. Name the figures in the `Usage` entry of the `workflow-status` report sections.

**Done-when:** the lint exits 0; every value of the four new helper constants is in `references/usage-log.md`; `git diff --stat` shows no change in the files that Conventions excludes.

---

## Step 1.4 — Eval cases and lint check 23

**Goal:** Cover the summary and the tags with graders, and pin the new contract.

**File(s):**
- `evals/workflow-status-shows-usage/fixture.sh`
- `evals/workflow-status-shows-usage/graders/first-pass-yield.md`, `fix-passes-per-unit.md`, `cause-table.md`
- `evals/qga-lists-every-contract-claim/graders/fail-rows-tagged.md`, `check4-contract-mismatch-tag.md`
- `evals/qga-catches-weakened-test/graders/fail-rows-tagged.md`, `check2-verifier-integrity-tag.md`
- `scripts/lint_plugin.py`, `CLAUDE.md`

**Types/Signatures:**

Lint constants (check 23):

```python
USAGE_FAILURE = FH_REF
USAGE_QGA = AN_QGA
# USAGE_FILES gains ("failure", USAGE_FAILURE) and ("qga", USAGE_QGA)
# USAGE_CASES gains the 20 names of Steps 1.1 and 1.2
# USAGE_VOCABULARIES gains ("Cause kinds", "CAUSE_KINDS"), ("Cause classes", "CAUSE_CLASSES"),
#                          ("Cause reasons", "CAUSE_REASONS")
USAGE_KEY_TABLES: Tuple[Tuple[str, str], ...] = (      # (section of the reference, helper constant)
    ("## Usage line", "LINE_KEYS"), ("## Gate cause record", "CAUSE_KEYS"),
)
USAGE_FAILURE_PINS: Tuple[str, ...]    # the trigger sentence, the classify command line, the
                                       # failure sentence of Step 1.3
USAGE_QGA_PINS: Tuple[str, ...]        # the first sentence of the class-tag rule, and each tag
                                       # binding row
USAGE_FIXTURE_INPUTS: Tuple[Tuple[str, str], ...] = (  # (heredoc tag, file name)
    ("USAGE_JSONL", "usage.jsonl"), ("GATE_CAUSES_JSONL", "gate-causes.jsonl"),
    ("EVENTS_JSONL", "events.jsonl"),
)
```

Grader patterns:

```text
first-pass-yield              First-pass yield[*`]*:[ \t*`]*1/2 units
fix-passes-per-unit           Fix passes per unit[*`]*:[ \t*`]*0\.50(?![0-9])
cause-table                   \|[ \t*`]*contract-mismatch[ \t*`]*\|[ \t*`]*1[ \t*`]*\|[\s\S]*Flaky[*`]*:[ \t*`]*1(?![0-9])
fail-rows-tagged              ^(?![\s\S]*\|\s*[1-4]\s*\|[^|\n]*\|\s*[`*]*FAIL[`*]*\s*\|(?!\s*[`*]*\[[a-z-]+\][`*]* ))[\s\S]*\|\s*[`*]*FAIL[`*]*\s*\|
check4-contract-mismatch-tag  \|\s*4\s*\|[^|\n]*\|\s*[`*]*FAIL[`*]*\s*\|\s*[`*]*\[contract-mismatch\]
check2-verifier-integrity-tag \|\s*2\s*\|[^|\n]*\|\s*[`*]*FAIL[`*]*\s*\|\s*[`*]*\[verifier-integrity\]
```

Defensive contract:

```text
check_usage_log_contract, _usage_findings
  Validates:  as today; the two new files arrive as "" when missing
  Fails with: never raises; each violation is one report line with USAGE_PREFIX
  Invariants: read-only on the repository; the fixture's files are written to a temporary folder
```

**Implementation Notes:**
- Fixture, with the existing usage lines unchanged so that the present graders keep their values:
  - Rename the event heredoc tag from `JSONL` to `EVENTS_JSONL` and add a `GATE_CAUSES_JSONL` heredoc.
  - Add a finished item `list-notes` to `backlog.md` and `state.json` (`done`, with a merged PR), without usage lines. Its events on 2026-01-04, under an own tick, come first in the log: start of the unit, `gate-pass` from `gate-build` and `gate-qga`, `pr-open`, `pr-merge`.
  - `demo-item` gets, between its start and its `pr-open` at 09:34:00: `gate-pass` from `gate-build` 09:19:23; `gate-fail` from `gate-qga` 09:24:14; `stage-start` to `fix-pass` 09:25:00; `stage-end` 09:32:17; `gate-fail` from `gate-build` 09:32:40; `gate-pass` from `gate-build` 09:33:10; `gate-pass` from `gate-qga` 09:33:40.
  - Records: `start` older than all events; a `failure` with reason `qga`, check 4, `contract-mismatch`; a `failure` with reason `test`, `test-failed`, one case and an invented 40-character sha; its `flaky` record.
  - The figures are then: yield 1/2, fix passes 0.50, `contract-mismatch` 1, flaky 1.
  - Generate `USAGE_SUMMARY`: write the three heredocs to a temporary folder, run `summary --usage` on it and paste the output unchanged.
- Update the comments and the grader texts so that they describe the new content. `covers.txt` of the three cases already names the files they exercise.
- Write each pattern as a single-quoted YAML value, `type: regex`, without the `m` flag for `fail-rows-tagged`. Check every pattern with `python3 -c` against a hand-written table before finishing: `fail-rows-tagged` must reject a table with one untagged FAIL row and accept tagged FAIL rows next to PASS rows.
- `_usage_findings`: loop over `USAGE_KEY_TABLES` in place of the single `## Usage line` rule; `USAGE_CONSTANTS` gains `CAUSE_KEYS`. Check the two new pin groups like those of `status` and `readme`. Add pins for `## Gate cause record`, `## Gate causes` to `USAGE_REF_PINS` and for `.agentic-backlog/gate-causes.jsonl` to `USAGE_README_PINS`. No pin may be part of another one, or its mutant is not detected.
- `_selftest_usage`: the clean reference holds both key tables; add removed, added and reordered mutants for the second one, and the pin mutants of the two new files.
- `check_usage_log_contract`: write every heredoc of `USAGE_FIXTURE_INPUTS` into the temporary folder before running `summary`; a missing one is a finding.
- Update the check 23 text in the lint docstring and in `CLAUDE.md`: two key tables, the new vocabularies, the trigger, the tag rule, and that the fixture summary comes from three files.

**Done-when:** the lint exits 0; changing one digit in `USAGE_SUMMARY`, removing one value from `CAUSE_CLASSES`, or removing the trigger sentence makes it fail (undo each change); all six patterns behave as described on hand-written text.

---

## Delivery Checklist

- [ ] All steps completed and verified against their Done-when criteria
- [ ] No compiler/interpreter errors: `python3 -I scripts/lint_plugin.py` exits 0 and the helper's self-test ends with `failed: 0`
- [ ] All exported symbols have doc comments
- [ ] No internal types leaked through public API: the helper's interface is its commands and files
- [ ] Code follows project conventions defined above
- [ ] SC-1, SC-2, SC-5 and SC-6 each have a passing self-test case; SC-3 and SC-4 have graders for the outer gate
- [ ] No change in `skills/agentic-backlog/SKILL.md`, `references/backlog-event-emission.md`, `skills/workflow-status/SKILL.md`, `agentic-backlog.yaml` or `.claude-plugin/plugin.json`, and no new file under `scripts/`
