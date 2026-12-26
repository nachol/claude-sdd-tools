# Usage log

`.agentic-backlog/usage.jsonl` at the repository root is the append-only record of the tokens, duration and command cost of each stage of the agentic-backlog loop. Its only writer is `scripts/agentic_usage.py`. The helper derives every line from files that machines wrote: the event log, the Claude Code transcripts and the gate logs. A model never writes, types or estimates a number, a time or an agent id that the log uses. The log is advisory: it never affects a unit. The folder is git-excluded, so the log is local to one machine.

## Usage line

One JSON object per line, UTF-8, with exactly these keys in this order:

```json
{"v": 1, "kind": "stage", "session": "session-a", "item": "demo-item", "stage": "implement", "method": "SDD", "tick": "20260101T000000Z-1", "attempt": 1, "name": null, "start": "2026-01-01T00:00:00Z", "end": "2026-01-01T00:05:00Z", "duration_s": 300, "runs": null, "exit": null, "agents": 1, "models": {"model-a": {"input": 100, "output": 20, "cache_read": 300, "cache_write": 40}}, "cost_usd": null, "cost_source": null, "reused_sha": null, "reasons": ["not reported per message"]}
```

| Key | Type | Rule |
|-----|------|------|
| `v` | integer | `1` |
| `kind` | string | one of the kinds below |
| `session` | string or `null` | Claude Code session id |
| `item` | string or `null` | item id; `null` only for `coordinator` |
| `stage` | string or `null` | event-log stage name; `null` for `coordinator` and `worker` |
| `method` | string or `null` | `SDD` or `ODD` |
| `tick` | string | tick id |
| `attempt` | integer or `null` | 1 + earlier `fix-pass` stage runs of the unit, counted since the item's last `pr-merge` event |
| `name` | string or `null` | `command` lines only: one of the command names below |
| `start` | string | UTC, `YYYY-MM-DDTHH:MM:SSZ` |
| `end` | string or `null` | UTC, `YYYY-MM-DDTHH:MM:SSZ` |
| `duration_s` | number or `null` | `stage`, `worker`: `end` - `start`; `coordinator`: sum of its spans; `command`: sum over its runs |
| `runs` | integer or `null` | `command` lines only |
| `exit` | integer or `null` | `command` lines only: the last run |
| `agents` | integer or `null` | subagents attributed to the line |
| `models` | object or `null` | per model name: `{"input": int, "output": int, "cache_read": int, "cache_write": int}` |
| `cost_usd` | number or `null` | command cost; a stage line has none |
| `cost_source` | string or `null` | one of the cost sources below |
| `reused_sha` | string or `null` | head of the reused suite run |
| `reasons` | array of strings | values from the reasons below |

Contract of the persisted file:

```text
usage.jsonl (persisted format)
  Validates:  a reader skips a line that is not an object with exactly the 20 top-level keys, or with a value outside its rule
  Fails with: never fails; a skipped line is absent from the summary
  Invariants: append-only; a written line is never changed; no path, message text or command string
```

## Vocabularies

- **Kinds:** `stage`, `coordinator`, `worker`, `command`
- **Command names:** `preflight`, `build`, `lint`, `test`, `scoped`, `scoped-lint`
- **Cost sources:** `command-log`, `reused`
- **Reasons:** `not reported per message`, `not reported by the command`, `no transcript`, `unknown transcript format`, `earlier run in another session`, `no end time`, `log overwritten`, `invalid cost pattern`, `stage not finished`, `command not found`, `stage not split`

## Summary file

`.agentic-backlog/usage-summary.md` is a pure function of `usage.jsonl`, written only by the helper. Its layout:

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

- Items are in order of first appearance. Stages follow the event-log order, with `fix-pass` as its own row. A `worker` line gives a row `worker (not split)` after the stages.
- Token cells sum every model and every line of the row.
- A cell with only `null` values is `n/a`; with some `null` values it is `<sum> (+<k> n/a)`; a stage without a command line has `-` as its command cost. The item's command cost follows the same rules.
- Durations are stage durations, rounded to whole seconds. Command durations stay in the log only.
- With no coordinator line, the section holds `No coordinator data.` instead of the table.
- `Stages without data` counts `stage` lines whose `models` is `null`.

## Running the helper

The helper is `${CLAUDE_PLUGIN_ROOT}/scripts/agentic_usage.py`, standard library only, run isolated. It has three commands:

```bash
python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_usage.py" sync --root <repo root> [--close-tick <tick>] [--transcripts <dir>] <<'EOF'
<usage.command_cost pattern, or empty>
EOF
python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_usage.py" summary --usage <usage.jsonl>
python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_usage.py" self-test
```

- `sync` appends the lines that are not yet in `usage.jsonl`, rewrites `usage-summary.md` and prints `usage: <n> lines added`. `--transcripts` overrides the transcript folder, which is `<config>/projects/<root with every character outside [A-Za-z0-9] replaced by '-'>`, with `<config>` from `CLAUDE_CONFIG_DIR` or `~/.claude`.
- The pattern on the standard input of `sync` is one line, a Python `re` with a group `cost`, compiled with `re.MULTILINE`; one trailing newline is stripped, and empty means unset. An invalid pattern prints `config: invalid usage.command_cost (<reason>)` on stderr, with `contains a newline`, `does not compile` or `no group cost` as the reason, and never the pattern. The exit status stays 0, and the gate command lines say `invalid cost pattern`.
- `summary` prints the summary of a usage file and writes nothing.
- `self-test` runs the built-in cases in a temporary directory.

| Exit | Meaning | stdout |
|------|---------|--------|
| 0 | Done, also with degraded lines | `usage: <n> lines added` (`sync`), the summary (`summary`) |
| 1 | A self-test case failed | the case lines |
| 2 | Usage error | none; the message is on stderr |
| 3 | The event log or a usage file is not a regular file | `usage: error <reason>` |
| 4 | I/O error | `usage: error <reason>` |

## When the loop calls it

The loop calls the helper's `sync` command:

- after appending a `stage-end`, `gate-pass` or `gate-fail` event, before a later command can overwrite a gate log; once after the last event when several are appended together;
- at End of tick, with `--close-tick <tick>`.

It passes `usage.command_cost` on stdin, copied as `commands.test_summary` is. Only the coordinator calls `sync`; a worker never does. A failure adds `usage log` to `Fallbacks used` and one report line, and nothing else. `sync` adds only the lines that are not yet in the file, so a missed call is repaired by the next one. The call itself is defined in `references/backlog-event-emission.md`.

The tick in `state.json` is the running one: its session is `CLAUDE_CODE_SESSION_ID`, so its stages are counted however a command wrote the tick id.

## Degradation

- A missing number is `null`, with a reason in `reasons`; it is never 0. The only zero cost is that of a reused suite. `exit` alone can be `null` without a reason of its own; so can the `end`, `duration_s` and `exit` of a reused suite, which ran nothing.
- A gate event whose `from` is not the open stage (the gate stage's own events are missing) ends that stage's line there, with `stage not split`; when that `from` is `gate-build` or `gate-qga`, the gate command lines of the window are written under that stage.
- Lines are final: a line with `null` values is never rewritten.
- The log never affects a unit: a usage-log failure never fails, blocks or retries a unit, and never changes a tick's status.

## Limits

- Totals are a lower bound: some Claude Code background calls are in no transcript.
- Work started by hand is not counted.
- There are no dollars per stage.
- The transcript format is not a public contract.
- Sub-agents launched outside every stage window (triage, for example) are not counted: the coordinator line is main thread only.
- A run whose latest worker tree never reaches `finished: true` gives no line until a later run of the item has a finished tree. A dead tree counts once a later one finished.
- A fix pass has no delivery command lines.
- Delivery command lines are written only when the latest delivery Result block of the report can be tied to the run: its heading matches the run's stage, the run was not ended by `relaunch` or `infra-retry`, and no later delivery run of the item exists (for a worker's stages, no later `fix-pass` run). A `sync` that comes late therefore writes none for the earlier run.
- A gate command's `exit` is `0` only when the redirect to its log ends the command, so it is `null` in most real gates.
- A call that writes several gate logs gives no `end` or `duration_s` for those commands.
- A session found only by the tick id (no call of the event helper names it) can be the wrong one when another session named that tick within 10 minutes of its last event.
- A prompt typed while a turn is running opens no turn of its own; it counts with that turn.
- Rows between a worker stage's end and its commit count to that stage.
- A session started outside the repository root is not found.
- Depth-3 agents are assumed to link through `parentAgentId`.
- A stage run that is open when its item is blocked holds no rows: its line has `null` models and agents, and the sub-agents it launched are counted nowhere. Of its main-thread rows, only those of loop turns that come after the session's last coordinator line reach a coordinator line (or another window that holds them counts them); rows of a tick that closed while the run was open were held then and are in no line.
- A delivery command is found by its text, so a `Bash` call that only quotes the command (one that writes a report, for example) counts as a run.
