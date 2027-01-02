# Usage log

`.agentic-backlog/usage.jsonl` at the repository root is the append-only record of the tokens, duration and command cost of each stage of the agentic-backlog loop. Its only writer is `scripts/agentic_usage.py`. The helper derives every line from files that machines wrote: the event log, the Claude Code transcripts, the gate logs and the gate's [command record](#command-record). A model never writes, types or estimates a number, a time or an agent id that the log uses. For a gate failure the coordinator picks the reason from a [fixed table](#gate-causes), and the helper derives the class. The helper also writes the causes of gate failures to `.agentic-backlog/gate-causes.jsonl` (see [Gate cause record](#gate-cause-record)). The log is advisory: it never affects a unit. The folder is git-excluded, so the log is local to one machine.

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
- **Cause kinds:** `start`, `failure`, `flaky`
- **Cause classes:** `build`, `lint`, `test-failed`, `untested-criterion`, `untested-failure-mode`, `contract-mismatch`, `artifact-out-of-date`, `scope`, `verifier-integrity`, `defensive`, `review-open`, `ci`, `flaky`, `unclassified`
- **Cause reasons:** `s1-status`, `s1-tests`, `s1-lint`, `s1-review-open`, `s1-evidence`, `conflict`, `verifier`, `pre-gate`, `build`, `lint`, `preflight`, `test`, `nothing-ran`, `qga`, `ci`, `infra`

## Command record

`.agentic-backlog/gate/<item>-commands.jsonl` is one more machine-written source. Its only writer is `scripts/agentic_gate.py`, which appends one line for each project command it runs, with exactly the keys `name`, `start`, `end` (UTC, `YYYY-MM-DDTHH:MM:SSZ`) and `exit` (the exit status, 0 to 255).

`sync` uses the record for a command name only when no `Bash` call in the run's window redirects to that name's log, so the two sources are never mixed for one name and window. A recorded run follows the same window, cost and `log overwritten` rules as a `Bash` call. It has its own `end` and `duration_s`, and its `exit` is `0` for a recorded 0, else `null`. A damaged line is skipped.

## Gate cause record

`.agentic-backlog/gate-causes.jsonl` holds one JSON object per line, UTF-8, with exactly these keys in this order:

| Key | Value |
|-----|-------|
| `v` | `1` |
| `kind` | one of the cause kinds |
| `ts` | time of writing, UTC `YYYY-MM-DDTHH:MM:SSZ`; a `start` record that `classify` writes has the `ts` of the event it classifies then |
| `item` | item id; `null` for `start` |
| `event_ts` | `ts` of the classified `gate-fail` event; `null` for `start` |
| `reason` | one of the cause reasons; `null` for `start` |
| `check` | `1` to `4` for `qga` with a FAIL row, else `null` |
| `class` | one of the cause classes; `null` for `start` and for the reason `infra` |
| `sha` | commit of the item's branch at the time of `classify`, or `null` |
| `cases_dir` | relative folder without a trailing `/`, or `null` |
| `cases` | array of case names; not empty only with a `cases_dir` |
| `passed_sha` | commit of the later pass in a `flaky` record, else `null` |

A `start` record sets only `v`, `kind` and `ts`, and its `cases` is empty. The figures of the summary begin at the first one. A `flaky` record repeats `item`, `event_ts`, `reason`, `sha`, `cases_dir` and `cases` of its failure, with `class` `flaky`. The failure record keeps `class` `test-failed`, so both classes and both commits are on file.

Contract of the persisted file:

```text
gate-causes.jsonl (persisted format)
  Validates:  a reader skips a line that is not an object with exactly the 12 top-level keys, or with a value outside its rule
  Fails with: never fails; a skipped line does not count
  Invariants: append-only; no path other than cases_dir, no message text and no command string
```

## Gate causes

The coordinator records one cause for each `gate-fail` event with `classify`, as [failure handling](backlog-failure-handling.md) says. The reason names the gate path that failed. The reason and the `from` of the event must fit:

| Reason | Gate path | Class | Event `from` |
|--------|-----------|-------|--------------|
| `s1-status` | step 1, `Status` is `BLOCKED` or `PARTIAL` | `unclassified` | `implement`, `deliver`, `fix-pass` |
| `s1-tests` | step 1, tests not passing, acceptance or red phase not met | `test-failed` | as `s1-status` |
| `s1-lint` | step 1, lint exit not 0 | `lint` | as `s1-status` |
| `s1-review-open` | step 1, open review findings | `review-open` | as `s1-status` |
| `s1-evidence` | step 1, missing evidence | `unclassified` | as `s1-status` |
| `conflict` | step 2.1, merge conflict | `unclassified` | `gate-build` |
| `verifier` | step 2.2, verifier integrity FAIL, or a dirty tree at the start of step 2 | `verifier-integrity` | `gate-build` |
| `pre-gate` | a `pre_gate` command | `build` | `gate-build` |
| `build` | build command | `build` | `gate-build` |
| `lint` | lint command | `lint` | `gate-build` |
| `preflight` | pre-flight, not an API error | `test-failed` | `gate-build` |
| `test` | test command or test summary rule | `test-failed` | `gate-build` |
| `nothing-ran` | the "Nothing ran" check | `test-failed` | `gate-build` |
| `qga` | step 3 | from the FAIL rows | `gate-qga` |
| `ci` | red PR CI | `ci` | `ci` |
| `infra` | any failure classified `infra` | none (`null`) | any of the above |

For `qga` the standard input holds the FAIL rows of the Quality Gate Result; only its first 200000 bytes are read. A FAIL row is a line that starts with `|`, split at each `|` without a backslash before it, with at least four cells: check `1` to `4`, name, `FAIL` and Evidence. `*` and backticks around the check, the result and the tag are ignored. The record takes the first FAIL row of the lowest check number. Its class is the tag `[<class>]` at the start of the Evidence cell, followed by a space, when the check allows that tag:

| Check | Allowed tags | Without a valid tag |
|-------|--------------|---------------------|
| 1 | `untested-criterion`, `scope` | `unclassified` |
| 2 | `untested-failure-mode`, `untested-criterion`, `verifier-integrity` | `unclassified` |
| 3 | `defensive` | `defensive` |
| 4 | `contract-mismatch`, `scope`, `artifact-out-of-date` | `contract-mismatch` |

Without a FAIL row, `check` is `null` and the class is `unclassified`. No text of the standard input is written to a file.

**Flaky.** Only `sync` sets `flaky`, afterwards. It judges a failure record with class `test-failed`, reason `preflight`, `test` or `nothing-ran`, a `sha` and no `flaky` record for its item and `event_ts`, when all of these hold:

- its event is in the item's latest unit (the events up to and including a `pr-merge` are one unit), because `suite_head` belongs to that unit;
- that unit has a later `gate-pass` from `gate-build`;
- there is a passing commit, the `sha` or a descendant of it. It is the item's `suite_head` in `state.json` when that is one. Else it is the head of the item's branch, when its committer time is strictly earlier than the newest of those passes: without `commands.affected_cases.since_last_pass`, `suite_head` records full runs only, so it says nothing about a passing [affected subset](../scripts/agentic_gate.py). A commit made at or after the pass is not judged.

The failure is then `flaky` when nothing that changed from `sha` to the passing commit can explain it. Every changed path is under `specs/` or `odd/` (an empty list qualifies), or all of these hold:

- `cases` is not empty, and every failed case is a folder of `cases_dir` with a `prompt.md` or `case.yaml` and a usable `covers.txt` at the passing commit;
- no changed path is `agentic-backlog.yaml` or `.claude-plugin/plugin.json`, lies under `<cases_dir>/<case>/` of a failed case or matches an entry of its `covers.txt`;
- every changed path outside `specs/` and `odd/` matches an entry of some case's usable `covers.txt`, or lies in the own folder of a case (not of a helper folder that became a case).

A `covers.txt` is not usable when it is not UTF-8, has no entry, has an invalid one or has one that names no file of the passing commit (a folder ends in `/`). An entry ending in `/` matches by prefix, another entry matches exactly. These are the path rules of the [affected cases](../scripts/agentic_affected_cases.py) selection. The whole step has a budget of 20 seconds per `sync`; a failure not judged within it stays `test-failed`. Any doubt keeps `test-failed`. The passing commit is the `passed_sha` of the record.

## Summary file

`.agentic-backlog/usage-summary.md` is a pure function of three files, `usage.jsonl`, `gate-causes.jsonl` and `events.jsonl`, written only by the helper. The last two are read in the folder of `usage.jsonl`. Its layout:

```text
# Usage summary

Written by the usage-log helper. Do not edit.

## <item>

| Stage | Agents | Input | Output | Cache read | Cache write | Duration | Command cost |
|-------|--------|-------|--------|------------|-------------|----------|--------------|
| <stage> | <n> | <n> | <n> | <n> | <n> | <n> s | $<n.nnnn> |

Model cost: n/a (not reported per message). Command cost: $<n.nnnn>.

Gate: units <n>, first pass <n>, fix passes <n>. Causes: <class> <n>, …; flaky <n>.

## Coordinator

| Ticks | Input | Output | Cache read | Cache write | Duration |
|-------|-------|--------|------------|-------------|----------|
| <n> | <n> | <n> | <n> | <n> | <n> s |

Stages without data: <n>

## Gate causes

First-pass yield: <k>/<n> units. Fix passes per unit: <x.xx>.

| Class | Failures |
|-------|----------|
| <class> | <n> |

Flaky: <n>
```

- Items are in order of first appearance. Stages follow the event-log order, with `fix-pass` as its own row. A `worker` line gives a row `worker (not split)` after the stages.
- Token cells sum every model and every line of the row.
- A cell with only `null` values is `n/a`; with some `null` values it is `<sum> (+<k> n/a)`; a stage without a command line has `-` as its command cost. The item's command cost follows the same rules.
- Durations are stage durations, rounded to whole seconds. Command durations stay in the log only.
- With no coordinator line, the section holds `No coordinator data.` instead of the table.
- `Stages without data` counts `stage` lines whose `models` is `null`.
- Without `gate-causes.jsonl`, or when it is not a regular file or cannot be read, there is no `Gate:` line and no `## Gate causes` section. When the event log cannot be read, there are no units.
- A counted unit is one whose first `gate-pass` or `gate-fail` event is not older than the first `start` record, and that has a `gate-pass` from `gate-qga` or a `gate-fail` not recorded as `infra`. A first pass is a counted unit with no `gate-fail` other than `infra` ones and no `stage-start` of `fix-pass`. Fix passes are those `stage-start` events.
- An item with counted units and no usage lines gets a section with the `Gate:` line only, after the other items. An item without counted units has zeros and `Causes: none; flaky 0.`.
- Causes are ordered by count, highest first, then by class name. A flaky failure is not in the causes and counts only as flaky, but its unit is no first pass. A `gate-fail` of a counted unit without a record counts as `unclassified`.
- With no counted unit the section holds `No gated units yet.` instead of the figures. With counted units and no causes, the class table has no rows.

## Running the helper

The helper is `${CLAUDE_PLUGIN_ROOT}/scripts/agentic_usage.py`, standard library only, run isolated. It has four commands:

```bash
python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_usage.py" sync --root <repo root> [--close-tick <tick>] [--transcripts <dir>] <<'EOF'
<usage.command_cost pattern, or empty>
EOF
python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_usage.py" summary --usage <usage.jsonl>
python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_usage.py" classify --root <repo root> --item <id> --reason <reason> [--cases-dir <dir>] [--case <name>]... <<'EOF'
<for reason qga: the FAIL rows of the Quality Gate Result, otherwise empty>
EOF
python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_usage.py" self-test
```

- `sync` appends the lines that are not yet in `usage.jsonl`, rewrites `usage-summary.md` and prints `usage: <n> lines added`. `--transcripts` overrides the transcript folder, which is `<config>/projects/<root with every character outside [A-Za-z0-9] replaced by '-'>`, with `<config>` from `CLAUDE_CONFIG_DIR` or `~/.claude`.
- The pattern on the standard input of `sync` is one line, a Python `re` with a group `cost`, compiled with `re.MULTILINE`; one trailing newline is stripped, and empty means unset. An invalid pattern prints `config: invalid usage.command_cost (<reason>)` on stderr, with `contains a newline`, `does not compile` or `no group cost` as the reason, and never the pattern. The exit status stays 0, and the gate command lines say `invalid cost pattern`.
- `sync` also appends the due [`flaky` records](#gate-causes) to `gate-causes.jsonl`; a file without a `start` record, an absent one included, first gets one of the current time. Without an event log it writes nothing. A problem with the causes file never changes its exit status or its output.
- `summary` prints the summary of a usage file and writes nothing.
- `classify` appends one record for the newest `gate-fail` event of the item whose `from` the reason allows and that has no record yet. When the newest allowed event already has a record with the same reason, it prints the same line and writes nothing. A causes file without a `start` record, an absent one included, gets one with the time of the event. It prints `gate cause: <class> (attempt <n>)`, or `gate cause: infra` for the reason `infra`; `<n>` is the position of the event among the `gate-fail` events of its unit that are not recorded as `infra`. `--item` and `--case` match `[A-Za-z0-9][A-Za-z0-9._-]{0,63}`, `--cases-dir` is a relative folder without `.` or `..` segments, and `--case` needs `--cases-dir`.
- `self-test` runs the built-in cases in a temporary directory.

| Exit | Meaning | stdout |
|------|---------|--------|
| 0 | Done, also with degraded lines | `usage: <n> lines added` (`sync`), the summary (`summary`), `gate cause: …` (`classify`) |
| 1 | A self-test case failed | the case lines |
| 2 | Usage error | none; the message is on stderr |
| 3 | The event log or a usage file is not a regular file; for `classify`, the event log or causes file is not one, there is no event log, or there is no unrecorded `gate-fail` event of the item for the reason | `usage: error <reason>` |
| 4 | I/O error | `usage: error <reason>` |

## When the loop calls it

The loop calls the helper's `sync` command:

- after appending a `stage-end`, `gate-pass` or `gate-fail` event, before a later command can overwrite a gate log; once after the last event when several are appended together;
- at End of tick, with `--close-tick <tick>`.

It calls `classify` right after appending a `gate-fail` event, before the `sync` call of that event, so that the summary holds the record. That call is defined in [failure handling](backlog-failure-handling.md).

It passes `usage.command_cost` on stdin, copied as [Usage log](backlog-event-emission.md#usage-log) says. Only the coordinator calls `sync` and `classify`; a worker never does. A failure adds `usage log` to `Fallbacks used` and one report line, and nothing else. `sync` adds only the lines that are not yet in the file, so a missed call is repaired by the next one. The `sync` call itself is defined in `references/backlog-event-emission.md`.

The tick in `state.json` is the running one: its session is `CLAUDE_CODE_SESSION_ID`, so its stages are counted however a command wrote the tick id.

## Degradation

- A missing number is `null`, with a reason in `reasons`; it is never 0. The only zero cost is that of a reused suite. `exit` alone can be `null` without a reason of its own; so can the `end`, `duration_s` and `exit` of a reused suite, which ran nothing.
- A gate event whose `from` is not the open stage (the gate stage's own events are missing) ends that stage's line there, with `stage not split`; when that `from` is `gate-build` or `gate-qga`, the gate command lines of the window are written under that stage.
- Lines are final: a line with `null` values is never rewritten.
- The log never affects a unit: a usage-log failure never fails, blocks or retries a unit, and never changes a tick's status.

## Limits

- Totals are a lower bound: some Claude Code background calls are in no transcript.
- The gate figures start with the first record of `gate-causes.jsonl`; earlier failures are not counted.
- A failure that nobody recorded is `unclassified`.
- Two failures of one item in the same second share a record.
- `flaky` is judged only for the gate's pre-flight and test run (not for CI or step 1 failures), and only for failures of the item's latest unit.
- `sync` gets no project config, so it does not know `commands.affected_cases.no_case_paths` or `full_paths`, nor the `tag`. A change of a `no_case_paths` file that no case declares keeps `test-failed`; a configured full path counts like any other path; a declaration of a case outside the suite counts.
- A passing affected subset is taken as the pass of the unit; `sync` does not check that it ran the failed case again.
- `sync` checks each unjudged failure with git again at every call. Only a failure of the latest unit with a later build-gate pass reaches git, within the budget of the step.
- Work started by hand is not counted.
- There are no dollars per stage.
- The transcript format is not a public contract.
- Sub-agents launched outside every stage window (triage, for example) are not counted: the coordinator line is main thread only.
- A run whose latest worker tree never reaches `finished: true` gives no line until a later run of the item has a finished tree. A dead tree counts once a later one finished.
- A fix pass has no delivery command lines.
- Delivery command lines are written only when the latest delivery Result block of the report can be tied to the run: its heading matches the run's stage, the run was not ended by `relaunch` or `infra-retry`, and no later delivery run of the item exists (for a worker's stages, no later `fix-pass` run). A `sync` that comes late therefore writes none for the earlier run.
- A gate command that a `Bash` call ran has `exit` `0` only when the redirect to its log ends the command, so it is `null` in most real gates.
- A `Bash` call that writes several gate logs gives no `end` or `duration_s` for those commands.
- A session found only by the tick id (no call of the event helper names it) can be the wrong one when another session named that tick within 10 minutes of its last event.
- A prompt typed while a turn is running opens no turn of its own; it counts with that turn.
- Rows between a worker stage's end and its commit count to that stage.
- A session started outside the repository root is not found.
- Depth-3 agents are assumed to link through `parentAgentId`.
- A stage run that is open when its item is blocked holds no rows: its line has `null` models and agents, and the sub-agents it launched are counted nowhere. Of its main-thread rows, only those of loop turns that come after the session's last coordinator line reach a coordinator line (or another window that holds them counts them); rows of a tick that closed while the run was open were held then and are in no line.
- A delivery command is found by its text, so a `Bash` call that only quotes the command (one that writes a report, for example) counts as a run.
