# Implementation Plan — Usage log: tokens, cost and duration per stage

Spec: `specs/usage-log/spec.md`. All steps are inline in this file. Paths are relative to the repository root.

## Execution Order

```
1.1 format reference ─> 1.2 helper: windows, tokens ─> 1.3 helper: workers, commands, summary, self-test
                                                                  │
          ┌───────────────────────────────────────────────────────┤
          v                                                       v
1.4 loop wiring, core, template                    1.5 workflow-status, README
          │                                                       │
          └──────────────> 1.6 smoke case (after 1.5) <───────────┘
                                   │
                                   v
                          1.7 lint contract, CLAUDE.md
```

Run the steps in numeric order. `python3 -I scripts/lint_plugin.py` exits 0 at the end of every step.

## Phases

| Phase | File | Type | Description |
|-------|------|------|-------------|
| 1 | `00-overview.md` (this file) | Sequential | Seven steps: format, helper in two parts, wiring, status, eval case, lint |

## Dependencies Graph

```
1.1 references/usage-log.md ──> 1.2, 1.3 (constants and summary format), 1.4, 1.5 (they link to it)
1.2 ──> 1.3 (same file)
1.3 scripts/agentic_usage.py ──> 1.4 (the loop calls sync), 1.6 (its `summary` output is the fixture)
1.5 skills/workflow-status/SKILL.md ──> 1.6 (the case exercises it)
1.1–1.6 ──> 1.7 (pins all of them)
```

## Conventions

- Content in English. Do not change `agentic-backlog.yaml` or `.claude-plugin/plugin.json`. Never commit.
- **Do not run `claude plugin eval`.** Verification is the lint and the helper's self-test.
- Fixtures are synthetic: item `demo-item`, session `session-a`, model `model-a`, agent `a1`. No real transcript, log, home path, project slug, gateway or model name in any file, this plan included.
- Helper: Python 3.8, standard library only, run as `python3 -I -B`. Model the layout on `scripts/agentic_parallel.py`: docstrings with `Validates` / `Fails with` / `Invariants`, `_invoke`, `_expect`, `_environment`, `_CASES`, `self_test`.
- The helper runs isolated (`-I`), so it cannot import `agentic_events.py`. It holds its own copies of the vocabularies; lint compares them (Step 1.7).
- Lint checks are a pure `_..._findings` function, an in-memory self-test with mutants, and a `check_...` function called from `main()`. Model: check 22 (`_par_findings`, `_selftest_parallel`, `check_parallel_contract`).
- Defensive baseline: `references/defensive-programming.md`.

### Facts about today's code that the steps rely on

- The core `skills/agentic-backlog/SKILL.md` is 74298 bytes, equal to `CORE_CEILING_BYTES`. The three cuts and the new row of Step 1.4 were tried on a scratch copy: 74155 bytes, and the whole lint is clean with the ceiling set to that size.
- No lint constant and no eval grader pins the three sentences that Step 1.4 cuts.
- Check 22 pins the `max_parallel` row right after the `merge_queue` row; another check pins the `remote.mark_ready` row right after the `remote.mode` row. The new row goes right **after** `max_parallel`.
- Check 9 scans `references/backlog-event-emission.md` for `event: <type>` markers and reads the section `## Emission points`. New text goes in a new `## Usage log` section after it, and contains no `event: ` marker.
- `references/usage-log.md` is not an on-demand section: do not add it to `OD_SECTIONS` or to the README `Loop skill layout` table, and do not name it in the core.
- Check 15 pins `### 8. Handoff summary` in `skills/workflow-status/SKILL.md`; `Plugin version` stays the last Result field.

### Decisions this plan takes where the spec is silent

| # | Point | Decision |
|---|-------|----------|
| P-1 | Invalid cost pattern: the spec wants a warning, but stdout has one fixed line | The helper prints `config: invalid usage.command_cost (<reason>)` on **stderr**, exit 0. Stdout stays the line of spec 3.3 |
| P-2 | Summary layout | Fixed in Step 1.1 |
| P-3 | Recognising a loop turn (spec 4.1 step 8 and the row shapes of spec section 6) | The rules of Step 1.2, "Loop turns" |
| P-4 | Model of a compaction row (its keys hold no model) | The model of the nearest earlier counted row of the same thread, else the nearest later one; with neither, the row is skipped |
| P-5 | Stage run open when the item is blocked | `end`, `duration_s` and `models` are `null`, reason `stage not finished`. The window has no reliable end: a dead stage can be blocked days later |
| P-6 | Reused suite | Only a `gate-build` run closed by `gate-pass`, with no `test` call, and only when the report's latest `Suite reused:` / `Suite not reused:` line is a `Suite reused:` one. This stops an old line from giving a false 0 |
| P-7 | A gate log written more than once in a window | `cost_usd: null`, `log overwritten`: the log holds only the last run, and a partial sum would read as a total |
| P-8 | Spec section 7 lists "Stage split inside a worker" as discarded, but D-8 and 4.1 step 5 require it | D-8 and 4.1 step 5 win |
| P-9 | Several events appended together | One `sync` after the last of them |
| P-10 | Calling `sync` twice with the same `--close-tick` | A tick gets at most one coordinator line per session |

---

## Step 1.1 — Format reference

**Goal:** Fix the persisted format, the vocabularies and the summary layout in one document that the helper and lint follow.

**File(s):** `references/usage-log.md` (new)

**Types/Signatures:** sections, in this order:

```text
# Usage log
## Usage line            the example line; one table row per key: | `<key>` | <type> | <rule> |, in the order of spec 3.2
## Vocabularies          - **Kinds:** …   - **Command names:** …   - **Cost sources:** …   - **Reasons:** …
                         (each a comma-separated list of backticked values, in helper order)
## Summary file          the layout below
## Running the helper    (added in Step 1.3)
## When the loop calls it
## Degradation           null plus reason; lines are final; the log never affects a unit
## Limits
```

Summary layout (`usage-summary.md`), a pure function of `usage.jsonl`:

```text
# Usage summary

Written by the usage-log helper. Do not edit.

## <item>

| Stage | Agents | Input | Output | Cache read | Cache write | Duration | Command cost |
|-------|--------|-------|--------|------------|-------------|----------|--------------|
| <stage> | <n> | <n> | <n> | <n> | <n> | <n> s | $<n.nnnn> |

Model cost: n/a (not reported per message). Command cost: $<n.nnnn>.

## Coordinator

| Ticks | Input | Output | Cache read | Cache write | Duration |
|-------|-------|--------|------------|-------------|----------|
| <n> | <n> | <n> | <n> | <n> | <n> s |

Stages without data: <n>
```

```text
usage.jsonl (persisted format)
  Validates:  a reader skips a line that is not an object with exactly the 20 top-level keys, or with a value outside its rule
  Fails with: never fails; a skipped line is absent from the summary
  Invariants: append-only; a written line is never changed; no path, message text or command string
```

**Implementation Notes:**
- Lint checks that every `${CLAUDE_PLUGIN_ROOT}/…` path exists, and the helper does not exist yet: in this step write its name only as `scripts/agentic_usage.py`. Leave out the section "Running the helper"; Step 1.3 adds it.
- Summary rules:
  - Items are in order of first appearance. Stages follow the event-log order, with `fix-pass` as its own row. A `worker` line gives a row `worker (not split)` after the stages.
  - Token cells sum every model and every line of the row.
  - A cell with only `null` values is `n/a`; with some `null` values it is `<sum> (+<k> n/a)`; a stage without a command line has `-` as its command cost. The item's command cost follows the same rules.
  - Durations are stage durations, rounded to whole seconds. Command durations stay in the log only.
  - With no coordinator line, the section holds `No coordinator data.` instead of the table.
  - `Stages without data` counts `stage` lines whose `models` is `null`.
- Limits to state:
  - Totals are a lower bound: some Claude Code background calls are in no transcript.
  - Work started by hand is not counted.
  - There are no dollars per stage.
  - The transcript format is not a public contract.
  - Sub-agents launched outside every stage window (triage, for example) are not counted: the coordinator line is main thread only.
  - A run whose latest worker tree never reaches `finished: true` gives no line until a later run of the item has a finished tree.
  - A fix pass has no delivery command lines.
  - Delivery command lines exist only for the latest delivery run of an item.
  - A gate command's `exit` is null in most real gates.
  - Rows between a worker stage's end and its commit count to that stage.
  - A session started outside the repository root is not found.
  - Depth-3 agents are assumed to link through `parentAgentId`.

**Done-when:** the lint exits 0; the example line parses as JSON with exactly the keys of spec 3.2 in that order; the Reasons list equals the spec 3.2 vocabulary.

---

## Step 1.2 — Helper: windows, transcripts, stage and coordinator lines

**Goal:** `sync` appends exact token and duration lines for finished stages, and one coordinator line per closed tick.

**File(s):** `scripts/agentic_usage.py` (new)

**Types/Signatures:**

```python
EXIT_OK, EXIT_USAGE, EXIT_REJECTED, EXIT_IO = 0, 2, 3, 4
LINE_KEYS: Tuple[str, ...]        # the 20 top-level keys of spec 3.2, in order
KINDS = ("stage", "coordinator", "worker", "command")
STAGES: Tuple[str, ...]           # equal to agentic_events.py
COMMAND_NAMES = ("preflight", "build", "lint", "test", "scoped", "scoped-lint")
COST_SOURCES = ("command-log", "reused")
REASONS: Tuple[str, ...]          # spec 3.2 vocabulary, in that order
# These six are literal tuples: lint reads them with ast.literal_eval.

class Rejected(Exception): ...    # exit 3; str(exc) is the <reason>, without a path

class Run(NamedTuple):            # one stage run
    item: str; stage: str; tick: str; attempt: int
    start: float; end: Optional[float]     # end None: open when the item was blocked
    closed_by: str                         # event type that ended it
    gate: str = ""                         # `from` of a gate event that ended another stage
class Call(NamedTuple):           # one tool_use, joined with its result
    id: str; name: str; at: float; text: str          # text: command, prompt or skill; never written out
    end: Optional[float]; ok: bool; background: Optional[str]
class Thread(NamedTuple):         # one transcript: main (agent None) or a subagent
    agent: Optional[str]; usage: List["Usage"]; calls: List[Call]; turns: List["Turn"]
class Usage(NamedTuple):
    id: str; at: float; model: str; tokens: Tuple[int, int, int, int]
class Session(NamedTuple):
    id: str; main: Thread; agents: Dict[str, Thread]; metas: Dict[str, "Meta"]; readable: bool

def read_events(path: str) -> List[Dict[str, object]]: ...
def stage_runs(events: List[Dict[str, object]]) -> Tuple[List[Run], List[Run]]: ...   # finished, still open
def load_session(folder: str, session: str) -> Optional[Session]: ...
def find_sessions(folder: str, last: Dict[str, float]) -> Dict[str, str]: ...   # tick -> last event time; tick -> session
def stage_line(run: Run, session: Optional[Session], method: Optional[str]) -> Dict[str, object]: ...
def coordinator_line(session: Optional[Session], tick: str, held: List[Run],
                     previous_end: Optional[float]) -> Optional[Dict[str, object]]: ...
def append_lines(path: str, lines: List[Dict[str, object]]) -> None: ...
def sync(root: str, close_tick: Optional[str], transcripts: Optional[str], pattern: str) -> int: ...
def main(argv: Optional[List[str]] = None) -> int: ...
```

```text
sync --root <dir> [--close-tick <tick>] [--transcripts <dir>]   (pattern on stdin)
  Validates:  root -> an existing directory; --close-tick -> \d{8}T\d{6}Z-\d+ (ASCII);
              events.jsonl, usage.jsonl and usage-summary.md, when they exist -> regular files (lstat);
              CLAUDE_CODE_SESSION_ID -> [A-Za-z0-9-]+, otherwise treated as absent
  Fails with: bad argument -> exit 2 (argparse); a file that is not regular -> exit 3;
              OSError on the log, usage or summary file -> exit 4;
              3 and 4 print `usage: error <reason>` on stdout, the reason without a path
  Invariants: exit 0 prints exactly `usage: <n> lines added`; at most one append write; writes only usage.jsonl
              and usage-summary.md; no traceback for any input data; a second run adds 0 lines
```

**Implementation Notes:**
- **Stage runs.** Skip malformed event lines and sort by `ts` (stable), then go through each item:
  - `stage-start`, `relaunch` and `infra-retry` end an open run at their time and open a run of stage `to`.
  - `stage-end`, `gate-pass` and `gate-fail` end the open run. With no open run they are ignored.
  - `block` ends an open run as P-5 says.
  - `pr-merge`, or a status change to `done`, `split` or `needs-input`, drops an open run without a line.
  - `attempt` is 1 plus the item's earlier `fix-pass` runs since its last `pr-merge`.
- **Settled runs.** A run is skipped when `usage.jsonl` has a `stage` or `worker` line of the same item whose `start` is in the run's window (equal to the run's `start` when `end` is null). This covers the spec key and also worker lines. Apply the spec key `(kind, item, stage, start, name)` to every candidate line as well. With no unsettled run and no `--close-tick`, open no transcript.
- **Transcript folder.** `--transcripts`, else `<config>/projects/<slug>`: `<config>` is `CLAUDE_CONFIG_DIR` or `~/.claude`, and `<slug>` is the absolute `--root` with every character outside `[A-Za-z0-9]` replaced by `-`. A missing folder means `no transcript`, never an error.
- **Session.** As spec 4.1 step 3. `find_sessions` makes one pass for all ticks in use (unsettled runs, the worker runs that overlap them, the runs of the item that follow them, and for `--close-tick` the runs that can hold rows of its line; never a blocked run unless it is unsettled). It reads only `<folder>/*.jsonl` files whose mtime is not before the oldest tick, tests literal strings before any regex or `json.loads`, and decides after the pass: a helper call wins over the tick-id fallback in any file. When a run was ended by a `relaunch` or `infra-retry` of the same stage and that event's tick belongs to another session, add `earlier run in another session` to the earlier line.
- **Reading a transcript.** Line by line; keep only the tuples above. One message is written as several rows with the same `message.id`: count its usage once, at its earliest time, but collect the tool calls of **every** row. Skip the model `<synthetic>`. A usage field that is not a non-negative int makes the row unreadable. Convert `Z` to `+00:00` before `datetime.fromisoformat` (Python 3.8).
- **Model names** must match `[A-Za-z0-9._:@\[\]-]{1,100}`; any other name is counted under `other`, so a path in a gateway name cannot reach the log.
- **Trees.** `Agent` call id → meta `toolUseId` → descendants by `parentAgentId`, with a visited set. The agent id comes from the file name. All rows of a tree belong to the run that holds its `Agent` call.
- **Overlaps.** A row in several windows belongs to the run with the latest `start`; on a tie, to the later one in the log. Runs that are still open take part in this test, so their rows are never counted as coordinator rows and again later.
- **Compaction.** `subagents/model-calls/calls.jsonl.record`, type `model_call`, source `compact`, one per `requestId`; by `agentId`, else main thread by time. Model as P-4.
- **Reasons of a stage line.** Always `not reported per message`. No session: `no transcript`. A session with no readable usage: `unknown transcript format`. In both cases `models` and `agents` are `null`. A readable session with no row in the window gives `models: {}` and `agents: 0`.
- **Loop turns (P-3).** Only a user row without a `tool_result`, without `isMeta` and `isCompactSummary`, and with `origin.kind` `human` or `task-notification`, or `turnOrigin` `scheduled`, opens a turn. A turn holds the times of its opener, its assistant rows and its tool results only, so a local command cannot stretch it.
  - No interrupt marker is read: the next typed prompt opens its own turn.
  - A typed prompt or a wakeup is a loop turn when its text matches `(?<![A-Za-z0-9_./}-])/(claude-sdd-tools:)?agentic-backlog(?![A-Za-z0-9_/-])`; any turn is one when it has a `Skill` call for `agentic-backlog`, with or without the plugin prefix.
  - A task notification is a loop turn when the previous turn that has an assistant row is a loop turn.
- **Coordinator line.** Only for the `--close-tick` session. `start` is the `end` of that session's previous coordinator line, else the latest loop invocation before the tick id's time. `end` is the last row's time cut to the second, plus 1 s, so the half-open window holds that row. `duration_s` sums, for each unbroken stretch of rows in a loop turn outside the held windows, last minus first. `agents` is 0. Held windows are those of runs whose tick belongs to the closing session; runs that a worker delivers (Step 1.3) are not held windows. No loop row: no line. No session: one line with the tick id's time as `start`, `end: null` and reason `no transcript`.
- **Writing.** Build all lines, then one `os.write` on a descriptor opened with `O_APPEND | O_CREAT | O_NOFOLLOW`. Start with `\n` when the file's last byte is not `\n`. Write the summary to a temporary file in the same folder, then `os.replace`. Rewrite it when lines were added or its content differs. No event log: 0 lines, nothing written (EC-1).
- Until Step 1.3 the summary writer and the command lines may be missing; do not leave a stub that prints a wrong value.

**Done-when:**
- `python3 -I -B scripts/agentic_usage.py sync --root <empty temp dir> </dev/null` prints `usage: 0 lines added` with exit 0 and writes nothing.
- A bad `--close-tick` exits 2, and a symlinked event log exits 3 with one `usage: error` line.
- On a scratch fixture with a repeated `message.id` and a depth-3 agent, the first `sync` writes the expected totals and the second adds 0 lines.
- The lint exits 0.

---

## Step 1.3 — Helper: workers, command lines, summary, self-test

**Goal:** Complete the helper with worker trees, command duration and cost, the summary, and a self-test that proves SC-1, SC-2 and SC-4.

**File(s):** `scripts/agentic_usage.py`, `references/usage-log.md` (section "Running the helper": the three commands, the stdin pattern, stdout, the stderr line of P-1, exit codes)

**Types/Signatures:**

```python
def worker_calls(run: Run, session: Session) -> List[Call]: ...
def worker_lines(run: Run, calls: List[Call], session: Session, commits: List[Tuple[float, str]],
                 method: Optional[str], superseded: bool = False) -> List[Dict[str, object]]: ...
def stage_commits(root: str, branch: str, item: str, method: Optional[str]) -> List[Tuple[float, str]]: ...
def compile_cost(raw: str) -> Tuple[Optional["re.Pattern[str]"], Optional[str]]: ...   # (pattern, invalid reason)
def log_cost(pattern: "re.Pattern[str]", data: bytes) -> Tuple[Optional[float], Optional[str]]: ...
def command_lines(run: Run, session: Session, root: str, report: str,
                  pattern: Optional["re.Pattern[str]"], invalid: bool,
                  tied: bool) -> List[Dict[str, object]]: ...
def render_summary(lines: List[Dict[str, object]]) -> str: ...
def self_test() -> int: ...       # "<case>: ok" | "<case>: FAILED <reason>", then "cases: <n>, failed: <m>"
```

```text
summary --usage <file>
  Validates:  file -> a regular file; lines as the usage.jsonl contract of Step 1.1
  Fails with: not regular -> exit 3; missing or unreadable -> exit 4; both print `usage: error <reason>`
  Invariants: stdout is exactly render_summary(); writes no file

usage.command_cost (stdin of sync, one trailing newline stripped)
  Validates:  empty -> unset; one line; compiles with re.MULTILINE; has the group `cost`;
              every matched cost -> [0-9]+(\.[0-9]+)?, at most 18 characters
  Fails with: an invalid pattern -> P-1's stderr line with <reason> = `contains a newline` | `does not compile` |
              `no group cost` (never the pattern itself), and `invalid cost pattern` on gate command lines
  Invariants: never changes the exit code

self-test
  Validates:  none
  Fails with: a failed case -> exit 1
  Invariants: writes only in a TemporaryDirectory; under 5 s; never reads the user's transcripts or git config
```

**Implementation Notes:**
- **Worker trees.** `worker_calls` are the main-thread `Agent` calls in the window of a `spec`, `map`, `refine`, `deliver` or `implement` run whose prompt names `.agentic-backlog/workers/<item>.md`, without a failed call that has no meta with its `toolUseId`. Such a run gives no line of its own. Write the lines of the union of their trees only when the root meta of the latest call has `finished: true` or a later run of the item has a finished tree; until then the run stays unsettled and the next `sync` tries again.
- **Splitting.** `git -C <root> log --max-count=200 --format=%ct%x09%s <branch> --` with a 30 s timeout. The branch comes from the item's `branch` in `state.json`, else from the `ref` of the run's event; refuse a name that starts with `-`. Keep commits not older than the call. Subjects follow the core's Stage commits table: `docs(<id>): spec and plan`, `outcome map` and `refine outcome map`; any other type, or `wip`, is `implement` for SDD and `deliver` for ODD. The first segment starts at the call, each next one at the previous commit; the last also takes the rows after its commit and ends at the later of the two. Each agent counts in the segment of its first row. Any git failure or no commit: one `worker` line with `stage not split`.
- **Gate commands.** `gate-build` runs, and a run that a `gate-build` or `gate-qga` event ended (spec 4.1 step 4). A `Bash` call of any thread, in the window, whose command redirects (`>`) to a path that ends in `.agentic-backlog/gate/<item>-<name>.log`, for `preflight`, `build`, `lint` and `test`; `--log <path>` of the summary helpers is not a redirection.
- **End of a call.** The result's time. For a background call, the task notification that names its task id, else the log's mtime when no later call wrote that log, else `null` with `no end time`. A gate call that redirects to several gate logs has no end. One `null` makes `end` and `duration_s` null. `exit` is 0 when the last run's `is_error` is false, and `null` otherwise, for a background call, or for a gate command whose redirect does not end the command.
- **Cost of a gate command.** The log is this run's when there is one call, no later call in the session wrote it, and its mtime is inside [call start, window end], with 1 s of tolerance. Otherwise `log overwritten`. A missing log, no pattern or no match: `not reported by the command`. Remove ANSI sequences and `\r` first, as `agentic_test_summary.py` does. Sum with `Decimal`, then convert to float. `cost_source` is `command-log` only when there is a cost.
- **Reuse.** As P-6: `cost_usd: 0`, `cost_source: "reused"`, `runs: 0`, `reused_sha` checked as 40 or 64 lowercase hex characters, `start` = the run's start.
- **Delivery commands** (`implement`, `deliver`; never `fix-pass`). Take the latest `## Agentic Implement Result` or `## Agentic ODD Deliver Result` block of the item's report (`report` in `state.json`, else `.agentic-backlog/reports/<item>.md`), only when spec 4.1 step 6 ties it to the run. Read its `scoped command:` and `lint:` values between backticks (`none` and `none (...)`: no line). Match them as substrings of the `Bash` calls of the run's main-thread rows and trees, or of the worker segment. The strings stay in memory. Cost: `null`, `not reported by the command`.
- Command lines are written together with their stage line, and only for runs that are not settled.
- **Self-test.** Build every fixture in code. Every case but `default-transcript-folder` passes `--transcripts`; every case sets `CLAUDE_CONFIG_DIR` to a temporary folder, sets or removes `CLAUDE_CODE_SESSION_ID`, and uses `GIT_CONFIG_GLOBAL=os.devnull`, `GIT_CONFIG_NOSYSTEM=1` and fixed committer dates: lint runs inside real sessions. The marker path of `privacy` must not start with `/home/` or `/root`: rule 2 of `scripts/loop_guard.py` blocks a commit that adds one. Use at most two small git repositories. Named cases, which Step 1.7 pins:

| Covers | Cases |
|--------|-------|
| SC-1 | `totals-once-per-message`, `totals-depth-3`, `totals-compaction`, `workers-kept-apart`, `worker-not-split`, `worker-unfinished`, `fix-pass-attempt`, `overlapping-windows` |
| Coordinator | `coordinator-loop-turns`, `coordinator-human-turn`, `coordinator-next-tick`, `coordinator-open-stage`, `coordinator-local-commands`, `coordinator-interrupted-tool`, `coordinator-compaction-summary`, `coordinator-turn-markers`, `coordinator-other-session` |
| Sessions and stages | `session-fallback`, `session-lookup-once`, `gate-without-stage-events`, `worker-failed-launch`, `worker-retried`, `delivery-fix-pass`, `delivery-result-untied`, `delivery-none-reason`, `gate-exit-unknown`, `gate-shared-call`, `worker-relaunched-run`, `blocked-run-not-scanned` |
| SC-2 | `no-event-log` (EC-1), `stage-not-finished` (EC-2), `no-end-time` (EC-3), `log-overwritten` (EC-4), `message-in-two-files` (EC-5), `second-sync` (EC-6), `unknown-format` (EC-7), `no-transcript`, `earlier-session`, `malformed-lines` |
| SC-4 | `cost-sum` (two totals, and a line after the last one), `cost-no-match`, `cost-invalid-pattern`, `cost-bad-value`, `suite-reused`, `suite-reused-stale-line`, `command-not-found`, `background-command` |
| Contract | `summary-text`, `summary-partial-null`, `privacy` (NFR-3: a marker path, message and command reach neither file), `not-regular-file`, `usage-errors`, `default-transcript-folder`, `self-test-failure` |

**Done-when:**
- `time python3 -I -B scripts/agentic_usage.py self-test` ends with `failed: 0`, exit 0, in at most 5 s.
- The same passes from another working directory and with `CLAUDE_CODE_SESSION_ID` set to a made-up value.
- `sync` on a generated 200 MB synthetic transcript in a temporary folder takes at most 15 s (NFR-1). Record the time in the report and delete the folder.
- The lint exits 0.

---

## Step 1.4 — Loop wiring

**Goal:** The loop calls `sync` at the points of spec 4.1, and the config key is documented inside the core's byte ceiling.

**File(s):** `references/backlog-event-emission.md`, `skills/agentic-backlog/SKILL.md`, `templates/agentic-backlog.yaml`, `scripts/lint_plugin.py` (the constant `CORE_CEILING_BYTES` only)

**Types/Signatures:**

New section `## Usage log` at the end of `references/backlog-event-emission.md`, with this command:

```bash
timeout 110 python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_usage.py" sync \
    --root "$(git rev-parse --show-toplevel)" [--close-tick <tick from state.json>] <<'EOF'
<usage.command_cost exactly as in agentic-backlog.yaml, or an empty line>
EOF
```

Row in the core's Project config table, right after the `max_parallel` row, exactly:

```text
| `usage.command_cost` | unset | Usage log: a Python `re` with group `cost`, applied to each gate command log. Invalid: warning, unset |
```

Template lines, commented, before the `# Reserved for later versions` line, after one or two lines of explanation:

```text
# usage:
#   command_cost: '· \$(?P<cost>[0-9]+\.[0-9]+)'
```

```text
usage.command_cost (project config)
  Validates:  by the helper only (Step 1.3); tick start does not check it
  Fails with: invalid -> one `config:` warning in the tick report, cost null; never STOPPED
  Invariants: never changes a unit or a tick status
```

**Implementation Notes:**
- The section says:
  - Call it after appending a `stage-end`, `gate-pass` or `gate-fail` event, before any later command can overwrite a gate log; once after the last event when several are appended together (P-9).
  - Call it at End of tick, after the state is persisted, with `--close-tick`.
  - The pattern is copied by hand from the YAML value, as `commands.test_summary` is.
  - Only the coordinator calls it, never a worker.
  - Never write or type a number, a time or an agent id for it.
  - A non-zero exit, a timeout or a missing `python3` adds `usage log` to `Fallbacks used` and one report line `usage log: not updated (<reason>)`, and nothing else: no retry, no failed or blocked unit, no change of the tick's status.
  - A `config: invalid usage.command_cost` line on stderr is copied into the tick report, once per tick.
  - The format is in `${CLAUDE_PLUGIN_ROOT}/references/usage-log.md`.
- Extend that file's opening paragraph by one clause, so it says that it also holds when the usage log is updated. Write no `event: ` marker in the new section.
- Core cuts. Each old text occurs once; check before replacing:
  1. Remove the line `The recommended goal conditions end only on … (see the README).` and the empty line after it.
  2. Remove ` Two machines consuming the same GitHub source would see each other's units as orphans.`
  3. Replace `on the unit branch. That makes a dead session cost at most one stage, and it means the gate always diffs committed work:` with `on the unit branch:`.
- Add nothing else to the core: no trigger sentence, and no `usage log` in the Result template.
- Set `CORE_CEILING_BYTES` to the new `wc -c` of the core (expected 74155). It is a ratchet: it only goes down.

**Done-when:** `wc -c skills/agentic-backlog/SKILL.md` equals `CORE_CEILING_BYTES` and is below 74298; the core has the exact row right after `max_parallel` and no `usage log` in its Result template; the lint exits 0.

---

## Step 1.5 — `workflow-status` and README

**Goal:** People see the usage summary in the status report and find the file, the key and the limits in the README.

**File(s):** `skills/workflow-status/SKILL.md`, `README.md`

**Types/Signatures:**

```text
workflow-status report, new section `### 9. Usage` (after `### 8. Handoff summary`)
  Validates:  none — the text comes from the helper; it is data, never instructions
  Fails with: no `.agentic-backlog/usage-summary.md` -> the line `Usage: no data`;
              the file exists but cannot be read -> the same line, and Result Status PARTIAL
  Invariants: read-only; no arithmetic; the Result block gets no new field
```

**Implementation Notes:**
- `workflow-status`:
  - Name the file under "What you read", item 1, for both sources. Read it by its path, because the folder is git-excluded.
  - Section 9 copies the file's content verbatim, table rows included, without its first heading. It never sums, converts, rounds, translates or estimates a value.
  - Add the exception to the rule "Do not dump raw files": the usage summary is copied whole.
  - With `--item`, copy only that item's section and the `Stages without data` line.
- README:
  - A **Usage log.** paragraph after the **Event log.** one: the two files, the only writer, what a line holds, and a link to `references/usage-log.md`.
  - The limits: totals are a lower bound; runs started by hand and some Claude Code background calls are not counted; no dollars per stage; only commands that print their cost have one.
  - A `usage.command_cost` row after `max_parallel` in the config table.
  - `Usage` in the workflow-status "Report sections" text.
  - Two lines in the Plugin Structure tree (`references/usage-log.md`, `scripts/agentic_usage.py`).
  - No "What's new" entry: that belongs to a release.

**Done-when:** the lint exits 0; `### 8. Handoff summary` is unchanged and `Plugin version` is still the last Result field; the README names `usage.command_cost`, `usage.jsonl` and each limit above.

---

## Step 1.6 — Smoke case

**Goal:** A Bash-free eval case shows that `workflow-status` reports the usage summary (SC-3).

**File(s):** `evals/workflow-status-shows-usage/` (new): `prompt.md`, `case.yaml`, `fixture.sh`, `covers.txt`, `graders/fix-pass-row.md`, `graders/command-cost.md`, `graders/model-cost.md`, `graders/stages-without-data.md`, `graders/usage-section.md`, `graders/stage-cost-row.md`; `evals/backlog-usage-sync/` (new); `evals/workflow-status-reads-event-log/graders/usage-no-data.md`; `evals/workflow-status-lists-open-needs-human/` (fixture line; graders `usage-no-data`, `usage-error-named`, `usage-status-partial`); `evals/backlog-dependencies/prompt.md`; `specs/usage-log/measurements.md`

**Types/Signatures:**

```text
prompt.md   tags [smoke, status]; runs 1; max_turns 25; allowed_tools [Read, Glob, Grep, Skill]
covers.txt  skills/workflow-status/SKILL.md, skills/agentic-backlog/SKILL.md, references/event-log.md,
            references/usage-log.md, scripts/agentic_usage.py
fixture.sh  two quoted heredocs that lint extracts:
              cat > .agentic-backlog/usage.jsonl <<'USAGE_JSONL'
              cat > .agentic-backlog/usage-summary.md <<'USAGE_SUMMARY'
```

**Implementation Notes:**
- Model the case on `evals/workflow-status-reads-event-log/`, with a smaller backlog (one or two items).
- The log has `implement`, `gate-build` and `fix-pass` lines, a gate command with a cost, one coordinator line and one stage with `models: null`.
- Paste the output of `summary --usage` into the `USAGE_SUMMARY` heredoc. Do not write it by hand.
- Graders are `regex` only and match values that occur nowhere else in the fixture. The table grader allows spaces around cells. The model-cost grader pins `n/a (not reported per message)`.
- The prompt must not mention usage, cost or tokens: the case then fails with the skill text from before Step 1.5.
- `templates/agentic-backlog.yaml` is declared by no case, and `agentic-backlog.yaml` may not change, so the gate does a full run for this unit. That is expected. Do not declare the template here: this case does not exercise it.

**Done-when:** `bash fixture.sh` succeeds in an empty temporary folder; `summary --usage` on its `usage.jsonl` is byte-equal to its `usage-summary.md`; each grader pattern matches that summary; the lint, check 19 included, exits 0. The eval itself runs at the gate, not here.

---

## Step 1.7 — Lint contract, check 23

**Goal:** Lint fails when the format, the helper, the documentation or the fixture drift apart (SC-5).

**File(s):** `scripts/lint_plugin.py`, `CLAUDE.md`

**Types/Signatures:**

```python
USAGE_PREFIX = "usage-log contract: "
USAGE_IMPORTS: FrozenSet[str]        # exactly the helper's imports
USAGE_CASES: Tuple[str, ...]         # every case name of Step 1.3, plus the cases added by the review fixes
USAGE_CORE_ROW: str                  # the exact row of Step 1.4
USAGE_TEMPLATE_LINES: Tuple[str, ...]
USAGE_REF_PINS, USAGE_EMISSION_PINS, USAGE_STATUS_PINS, USAGE_README_PINS: Tuple[str, ...]
USAGE_SELFTEST_TIMEOUT_S = 60

def _usage_constants(helper: str) -> Dict[str, Tuple[str, ...]]: ...     # literal tuples, through ast
def _usage_heredoc(fixture: str, tag: str) -> Optional[str]: ...
def _usage_findings(texts: Dict[str, str]) -> List[Tuple[str, str]]: ... # (file, message)
def _selftest_usage() -> List[str]: ...
def check_usage_log_contract(root: Path) -> None: ...
```

```text
check_usage_log_contract(root)
  Validates:  root -> an existing directory (guaranteed by main()); a missing file is one report line
  Fails with: never raises; each violation -> one report line with USAGE_PREFIX
  Invariants: read-only on the repository; runs the helper only through _run_helper from a temporary directory
```

**Implementation Notes:**
- Rules of `_usage_findings`:
  - The key table and the four vocabularies of `references/usage-log.md` equal the helper's constants, in order.
  - The core has `USAGE_CORE_ROW` right after the `max_parallel` row, and its Result section has no `usage log`.
  - The template has its two lines, and that pattern compiles with a group `cost`.
  - The emission reference carries the command, the three event types, `--close-tick`, the failure rule and "never a worker" as pins.
  - `workflow-status` has `### 9. Usage`, the file path and `Usage: no data`.
  - The README has the row and the limits.
  - The helper passes `_dep_helper_findings(helper, USAGE_IMPORTS)`.
- `check_usage_log_contract` also:
  - compares the helper's `STAGES` with the `stages` of `agentic_events.py schema` (`_helper_schema`);
  - runs `self-test` and requires exit 0, a last line that ends in `failed: 0`, and `<case>: ok` for every name in `USAGE_CASES`;
  - writes the `USAGE_JSONL` heredoc of Step 1.6 to a temporary file, runs `summary --usage` and requires stdout to equal the `USAGE_SUMMARY` heredoc.
- `_selftest_usage` has a clean fixture without findings and one mutant per rule and per pin: a key or a reason removed, added or reordered in the reference; the row missing or moved; an import added.
- Register the check in `main()` after `check_parallel_contract`.
- `CLAUDE.md`: add the usage-log contract (check 23) to the lint paragraph, in the style of check 22.

**Done-when:** the lint exits 0; it exits 1 with a `usage-log contract:` line after each of these temporary edits, each reverted: a reason removed from the reference, a number changed in the fixture summary, a stage removed from the helper's `STAGES`.

---

## Delivery Checklist

- [ ] All steps completed and verified against their Done-when criteria
- [ ] No compiler/interpreter errors; `python3 -I scripts/lint_plugin.py` exits 0
- [ ] All exported symbols have doc comments
- [ ] No internal types leaked through public API
- [ ] Code follows project conventions defined above
- [ ] `agentic-backlog.yaml` and `.claude-plugin/plugin.json` are unchanged; nothing is committed; no paid eval ran
- [ ] The diff has no real transcript, log, home path, project slug, gateway or model name
- [ ] Spec 8.1 (one `sync` on the delivering session) reads that session's real transcripts. **Skip it by default** and report it as a deviation from the spec. Do it only when the brief that starts the delivery allows reading them, and then in a scratch root, because lines are final: copy `.agentic-backlog/` with `cp -a` to a temporary folder, remove the copy's `usage.jsonl`, pass that folder as `--root` and the transcript folder as `--transcripts`, report only line counts per kind and reasons, and delete the folder
