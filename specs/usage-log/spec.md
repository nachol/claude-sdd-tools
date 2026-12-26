# Spec — Usage log: tokens, cost and duration per stage

## 1. Problem Statement

The backlog loop records what happened to an item, not what it cost. `events.jsonl` has no tokens, cost or duration, so nobody can say which stage or command is expensive, or whether a change saved anything. The other efficiency items of the group are judged with these numbers.

### 1.1 Constraints

- **Hard:** helper is Python 3.8, standard library only, run as `python3 -I -B`.
- **Hard:** a usage-log failure never fails, blocks or retries a unit, and never changes a tick's status.
- **Hard:** a model never writes, types or estimates a number, a timestamp or an agent id that the log uses.
- **Hard:** the delivery does not change `agentic-backlog.yaml` or the plugin version.
- **Hard:** `skills/agentic-backlog/SKILL.md` stays at or below `CORE_CEILING_BYTES` (74,298; it is at that size).
- **Hard:** fixtures are synthetic. No real transcript, log, home path, project slug or gateway name enters the repository.
- **Hard:** smoke eval cases have no Bash.
- **Soft:** no new trigger sentence in the core.

### 1.2 Success Criteria

| # | Criterion | Metric | Verification |
|---|-----------|--------|--------------|
| SC-1 | Fixture transcripts give exact totals | Each message counted once; subagents to depth 3 included; two parallel units kept apart | helper self-test |
| SC-2 | Missing or malformed input degrades | `null` plus reason, exit 0 | helper self-test |
| SC-3 | `workflow-status` shows cost per item and per stage | Model cost and command cost apart; fix passes apart; count of stages without data | smoke case on a summary file that lint proves equal to the helper's output |
| SC-4 | Command cost from a `claude plugin eval` style log | Sums all matches; `null` without a match | helper self-test |
| SC-5 | Format, helper and documentation cannot drift | Lint fails on a difference | lint self-test |

### 1.3 Glossary

| Term | Definition |
|------|------------|
| Stage run | One execution of a stage of one item: from a `stage-start`, `relaunch` or `infra-retry` event to the next `stage-end`, `gate-pass`, `gate-fail` or stage-moving event of that item |
| Window | The half-open interval `[start, end)` of a stage run or a tick |
| Coordinator line | Main-thread usage of the loop turns of one tick outside every stage window of its session |
| Worker line | Usage of one parallel worker's whole agent tree |
| Attributed | Assigned to a line. Some Claude Code calls are not (section 2.3) |

## 2. Chosen Solution

A new append-only file `.agentic-backlog/usage.jsonl` and one helper, `scripts/agentic_usage.py`, its only writer. The command `sync` derives everything from files that machines wrote: the event log (which stage runs exist, their times and tick), the Claude Code transcripts (tokens, agents, command start and end) and the gate logs (command cost). It appends the lines that are not yet in the file and rewrites `.agentic-backlog/usage-summary.md`.

### 2.1 Why This Solution

The event helper already stamps every stage boundary with a time and a tick id, so no model has to pass a number. `sync` is idempotent, so a missed call or a dead session is repaired by the next one.

### 2.2 Key Design Decisions

| # | Decision | Choice | Rationale | Source |
|---|----------|--------|-----------|--------|
| D-1 | Method | SDD | Closed persisted format | advisor-reviewed |
| D-2 | Token source | Session and subagent transcripts | The only per-message source | from-evidence |
| D-3 | Cost per stage | `cost_usd: null`, reason `not reported per message`. No price table | Claude Code reports a session total only; a price table is out of scope and goes stale | advisor-reviewed |
| D-4 | No session-total line | Dropped | Written rarely and includes work outside the loop | advisor-reviewed |
| D-5 | Windows | From `events.jsonl` | No model-typed time | advisor-reviewed |
| D-6 | Session lookup | The transcript that ran `agentic_events.py … --tick <tick>` | Works after a relaunch and needs no stored id | from-evidence |
| D-7 | Agent trees | `Agent` tool call id → subagent meta `toolUseId` → `parentAgentId` descendants | No id copied by a model | advisor-reviewed |
| D-8 | Parallel | The worker tree is found by the `Agent` call whose prompt names the unit's hand-off file, and is split into stages at the committer dates of its stage commits | Git writes the dates; a later item makes every delivery a worker | advisor-reviewed |
| D-9 | Compaction | `subagents/model-calls` rows count, by `agentId`, else by timestamp | Measured: they explain part of the gap | from-evidence |
| D-10 | Command duration | Bash `tool_use` to its result; a background command ends at its completion notification, else at the gate log's mtime when no later run overwrote it | A full eval suite runs in the background | advisor-reviewed |
| D-11 | Command cost key | `usage.command_cost`, outside `commands.` | The tick-start mask check never reads a regex | advisor-reviewed |
| D-12 | `workflow-status` | Reads `usage-summary.md`, adds no arithmetic | Works without Bash | advisor-reviewed |

### 2.3 Decision Validation Table

| Assumption | Evidence / Source | How to falsify | Impact if wrong |
|------------|-------------------|----------------|-----------------|
| Messages repeat one `id` with equal `usage` | Claude Code 2.1.358 transcript: 3766 rows, 1692 ids, 0 differences | Count differing duplicates | Wrong totals |
| Transcript rows are written while the session runs | A marker row was present during its own command | Same probe | Last stage undercounted |
| Subagent meta has `toolUseId`, `spawnDepth`, `parentAgentId` | 284 metas; depth 2 observed | Inspect a meta | Tree undercounted |
| Depth 3 links the same way | **Not observed** | Run a depth-3 chain | Review sub-agents missed |
| The transcript format is not a public contract | No documented schema relied on | A Claude Code upgrade | Lines degrade to `null` with a reason |
| Unattributed calls exist | Transcripts plus compaction miss about 9% of cache reads and one background model against the session total | Compare with `cost-state` | Totals are a lower bound; the README says so |

## 3. Public API Contract

### 3.1 Module Structure

```
scripts/agentic_usage.py                     # helper: sync, self-test
references/usage-log.md                      # format, vocabularies, rules, limits
references/backlog-event-emission.md         # calls sync (new paragraph)
skills/agentic-backlog/SKILL.md              # one Project config row; three rationale sentences cut
skills/workflow-status/SKILL.md              # usage section
templates/agentic-backlog.yaml, README.md    # key and limits
scripts/lint_plugin.py                       # contract check and self-tests
evals/workflow-status-shows-usage/           # smoke case with covers.txt
evals/backlog-usage-sync/                    # smoke case: when sync runs and what a failure changes
evals/workflow-status-reads-event-log/       # grader: no usage summary
evals/workflow-status-lists-open-needs-human/  # unreadable usage summary: fixture line and graders
evals/backlog-dependencies/prompt.md         # its plan lines leave the usage sync out
specs/usage-log/measurements.md              # the measured time limits
CLAUDE.md                                    # names lint check 23
```

### 3.2 The line format

One JSON object per line, UTF-8, with exactly these keys in this order:

```
{"v": 1,
 "kind": "stage" | "coordinator" | "worker" | "command",
 "session": string | null,        // Claude Code session id
 "item": string | null,          // null only for coordinator
 "stage": string | null,         // event-log stage name; null for coordinator and worker
 "method": "SDD" | "ODD" | null,
 "tick": string,
 "attempt": integer | null,      // 1 + earlier fix-pass stage runs of the unit (since the item's last pr-merge event)
 "name": string | null,          // command: "preflight"|"build"|"lint"|"test"|"scoped"|"scoped-lint"
 "start": string, "end": string | null,   // UTC, YYYY-MM-DDTHH:MM:SSZ
 "duration_s": number | null,    // stage, worker: end - start; coordinator: sum of its spans; command: sum over runs
 "runs": integer | null,         // command only
 "exit": integer | null,         // command only: last run
 "agents": integer | null,       // subagents attributed to the line
 "models": {"<model>": {"input": int, "output": int, "cache_read": int, "cache_write": int}} | null,
 "cost_usd": number | null,
 "cost_source": "command-log" | "reused" | null,
 "reused_sha": string | null,
 "reasons": [string]}
```

`reasons` vocabulary (lint-pinned): `not reported per message`, `not reported by the command`, `no transcript`, `unknown transcript format`, `earlier run in another session`, `no end time`, `log overwritten`, `invalid cost pattern`, `stage not finished`, `command not found`, `stage not split`.

A line with `null` values is final: `sync` never rewrites a line.

A line never holds a path, message text or a command string.

### 3.3 Error Model

| Exit | Meaning | stdout |
|------|---------|--------|
| 0 | Done, also with degraded lines | `usage: <n> lines added` |
| 2 | Usage error | argparse |
| 3 | An existing usage file or the event log is rejected (not regular file) | `usage: error <reason>` |
| 4 | I/O error | `usage: error <reason>` |

The helper never raises a traceback for bad input data. A broken line of an input file is skipped.

### 3.4 Primary API

```
python3 -I -B scripts/agentic_usage.py sync --root <repo root> [--close-tick <tick>] [--transcripts <dir>] <<'EOF'
<usage.command_cost pattern, or empty>
EOF
python3 -I -B scripts/agentic_usage.py summary --usage <usage.jsonl>   # prints the summary, writes nothing
python3 -I -B scripts/agentic_usage.py self-test
```

- `--transcripts` overrides the transcript directory (self-tests). Default: `${CLAUDE_CONFIG_DIR:-~/.claude}/projects/<root with every character outside [A-Za-z0-9] replaced by '-'>`.
- `--close-tick` also writes the coordinator line of that tick.

### 3.5 Configuration

| Parameter | Type | Default | Valid Range | Description |
|-----------|------|---------|-------------|-------------|
| `usage.command_cost` | Python `re`, single-quoted in YAML | unset | has a named group `cost` | Applied to each gate command log. Compiled with `re.MULTILINE`; every match in the whole log is summed |

`templates/agentic-backlog.yaml` shows it commented: `# usage:` / `#   command_cost: '· \$(?P<cost>[0-9]+\.[0-9]+)'`. It has no `$` anchor, and the SC-4 fixture has a line after the total.

### 3.6 Configuration Validation Rules

| Check | Result |
|-------|--------|
| Pattern does not compile or lacks `cost` | Reason `invalid cost pattern`, one `config:` warning in the tick report, cost `null`. Never `STOPPED` |
| A matched `cost` is not a non-negative decimal | That command's cost is `null`, reason `invalid cost pattern` |

### 3.7 Configuration Logging Format

N/A — the only output is the stdout line of 3.3.

## 4. Behavioral Contract

### 4.1 Core Flows

**When the loop calls `sync`** (rule in `references/backlog-event-emission.md`): it MUST call it after appending a `stage-end`, `gate-pass` or `gate-fail` event (before a later command can overwrite a gate log), and at End of tick with `--close-tick <tick>`. It passes `usage.command_cost` on stdin, copied as `commands.test_summary` is. A failure adds `usage log` to `Fallbacks used` and one report line, and nothing else.

**`sync`:**
1. It MUST read `events.jsonl` and build the stage runs per item (glossary), ordered by timestamp.
2. It MUST skip a run already in `usage.jsonl`. Key: `(kind, item, stage, start, name)`.
3. Session of a run: for the tick given by `--close-tick` and for the running tick (`tick` of `state.json`), `CLAUDE_CODE_SESSION_ID` from its own environment. For another tick, the session with a `Bash` `tool_use` whose command contains `agentic_events.py` and that tick. When no transcript has one (older ticks wrote the helper command through variables): the session with a `Bash` `tool_use` whose command contains the tick id and whose time is between the tick id's time and the tick's last event plus 10 minutes. With several matches, the earliest call wins. One pass over the transcripts finds the sessions of all ticks in use; a run closed by `block` has no window and needs no session, except for its own line. None: `models: null`, reason `no transcript`. A unit's stage seen in two sessions adds `earlier run in another session` to the earlier line.
4. Stage line: main-thread assistant rows in the window, deduplicated by `message.id`, excluding the model `<synthetic>`; every subagent tree whose `Agent` call is a main-thread row in the window; compaction rows (by `agentId`, else by timestamp; deduplicated by `requestId`). A `gate-pass` or `gate-fail` whose `from` is a string other than the open stage ends that stage's line at the gate event, with its tokens and time and the reason `stage not split`; a `from` of `null` matches the open stage.
5. Worker: a main-thread `Agent` call in the window whose prompt names a hand-off file under `.agentic-backlog/workers/` of an item starts a worker tree; a call whose result is an error and that has no subagent meta with its `toolUseId` is ignored. The trees of all such calls of the run count as one. `sync` MUST write their lines only when the meta of the latest call's tree has `finished: true`, or when a later run of the item (a relaunch, in the same or another session) has a finished tree; an unfinished tree counts then too. It splits the rows at the committer dates of that unit's stage commits (`git log` of the unit branch, subjects of the loop's Stage commits table): rows up to the first commit belong to the first stage, and so on; rows after the last commit join the last stage. These are `stage` lines. With no readable stage commit it writes one `worker` line with reason `stage not split`. The trees are excluded from every other line, and the coordinator's events for those delivery stages give no line. Gate and push stages of that item run in the main thread and follow step 4.
6. Command lines, one per name and stage run.
   - **Gate commands** of a `gate-build` run, and of a run that a `gate-build` or `gate-qga` event ended without its own stage events (these lines keep the run's own stage): `Bash` calls (any thread) in the window whose command redirects to `.agentic-backlog/gate/<item>-<name>.log` (`preflight`, `build`, `lint`, `test`). Cost: the pattern over the log. `exit` is `0` only when the redirect ends the command (nothing after the path but a closing quote and `2>&1`) and the last call did not fail and was not in the background; else `null`. A call that redirects to more than one gate log has no end of its own: `end` and `duration_s` are `null`, reason `no end time`.
   - **Delivery commands** of an `implement` or `deliver` run: `Bash` calls of the tree whose command contains the `scoped command:` or `lint:` string of the latest delivery Result block in the item's report (`scoped`, `scoped-lint`); a value `none`, or one that starts with `none (`, gives no line; a string found in no call gives `runs: 0`, reason `command not found`; cost `null`. The block is tied to the run only when its heading is that of the run's stage (`Agentic Implement Result` for `implement`, `Agentic ODD Deliver Result` for `deliver`), the run was not ended by `relaunch` or `infra-retry`, and no later delivery run of the item (`implement`, `deliver`, `fix-pass`) exists; for a worker's stages, no later `fix-pass` run. Otherwise there is no line.
   - A `fix-pass` run has no delivery command lines.
7. Reuse: a `gate-build` window closed by `gate-pass` with no `test` call, in an item whose report's latest `Suite reused:` / `Suite not reused:` line is `Suite reused: <suite_head> (gate head <head>) - …`, gives a `test` line with `cost_usd: 0`, `cost_source: "reused"`, `reused_sha: <suite_head>` of the latest such line, `runs: 0`.
8. `--close-tick`: a coordinator line for the session. It covers the main-thread rows of **loop turns** that no stage window or worker tree of a run whose tick belongs to this session holds, from the end of the session's previous coordinator line (first line of a session: the latest loop invocation before the tick id's time) to the last written row. A turn opens only on a `user` row without a `tool_result` that is a typed prompt or typed slash command (`origin.kind: "human"`), a task notification (`origin.kind: "task-notification"`) or a scheduled wakeup (`turnOrigin` `scheduled`). A row with `isMeta` or `isCompactSummary`, a local-command row, a row without these markers and a `queued_command` attachment open and classify no turn. A typed prompt or a wakeup is a loop turn when its text invokes the loop skill; a task notification is one when the previous turn with an assistant row is; a `Skill` call for the loop marks its turn. A tick that never calls `sync` is covered by the next one.
9. It MUST append the new lines in one write, then rewrite `usage-summary.md` atomically.

**The summary** (`usage-summary.md`) is a pure function of `usage.jsonl`, written only by the helper: a header line; per item a table with one row per stage (`fix-pass` as its own row) and columns agents, input, output, cache read, cache write, duration, command cost; then the coordinator totals; then `Stages without data: <n>`. Model cost shows `n/a (not reported per message)`.

**`workflow-status`** MUST read `.agentic-backlog/usage-summary.md` and copy it into its report under a `Usage` heading; with no file it writes `Usage: no data`. It computes nothing.

### 4.2 Edge Cases

| # | Scenario | Expected Behavior |
|---|----------|-------------------|
| EC-1 | No event log | 0 lines, exit 0, no summary change |
| EC-2 | Stage run with no end event | No line; reason `stage not finished` is used only for a run whose item is `blocked` |
| EC-3 | Background command without notification, log overwritten | `duration_s: null`, `no end time` |
| EC-4 | Log overwritten before `sync` read it | `cost_usd: null`, `log overwritten` |
| EC-5 | Same `message.id` in two files | Counted once |
| EC-6 | `sync` run twice | Second run adds 0 lines |
| EC-7 | Unknown transcript rows or fields | Ignored; a transcript with no readable `usage` gives `unknown transcript format` |
| EC-8 | GitHub or GitLab source | Same behaviour: everything is local |
| EC-9 | A gate event without the stage events of its gate stage | The open stage's line ends there, `stage not split`; gate command lines are written |
| EC-10 | A worker `Agent` call failed and started no agent | Ignored |
| EC-11 | A worker tree died and a later call for the same run finished | The lines cover both trees |
| EC-12 | Local commands, a compaction summary or a prompt after an interrupted tool between loop turns | No turn opens on the first two; the typed prompt opens its own turn |

### 4.3 Concurrency and Thread Safety

Only the coordinator calls `sync`, as with `state.json`. Workers never call it. One `O_APPEND` write per call.

### 4.4 Shutdown and Lifecycle

N/A — one-shot process.

## 5. Non-Functional Requirements

| # | Category | Requirement | Threshold | Verification |
|---|----------|-------------|-----------|--------------|
| NFR-1 | Performance | `sync` MUST read transcripts line by line | ≤ 15 s for 200 MB of JSONL (a long session here has a 58 MB main file) | manual measurement, not in lint |
| NFR-2 | Lint time | Helper self-tests MUST stay small | ≤ 5 s alone | measurement |
| NFR-3 | Privacy | No line or summary holds a path, message text or command string | 0 | self-test |

## 6. Internal Mapping

Input shapes observed on Claude Code 2.1.358. Only these keys are used; fixtures MUST use them. Other keys are ignored.

| Input | File | Keys used |
|-------|------|-----------|
| Assistant row | `<project>/<session>.jsonl` | `type: "assistant"`, `timestamp`, `message.id`, `message.model`, `message.usage.{input_tokens,output_tokens,cache_read_input_tokens,cache_creation_input_tokens}`, `message.content[]` |
| Tool call | in `message.content[]` | `type: "tool_use"`, `id`, `name` (`Bash`, `Agent`, `Skill`), `input.command`, `input.prompt`, `input.skill` |
| Tool result | `type: "user"` row | `timestamp`, `message.content[].{type: "tool_result", tool_use_id, is_error}`, `toolUseResult.backgroundTaskId` (only on a background call) |
| Background end | `type: "user"` row | `origin.kind: "task-notification"`, `timestamp`, `message` naming the task id |
| Typed prompt or slash command | `type: "user"` row | no `tool_result`, `origin.kind: "human"`, no `isMeta`; a typed slash command's content is a string that starts `<command-message>` |
| Skill body | `type: "user"` row | `isMeta: true`, no `origin` |
| Local commands | `type: "user"` rows | `<local-command-caveat>` (`isMeta: true`); `<command-name>` and `<local-command-stdout>` (no `isMeta`, no `origin`) |
| Task notification | `type: "user"` row | `origin.kind: "task-notification"` |
| Scheduled wakeup | `type: "user"` row | `turnOrigin: "scheduled"` (a string or `{kind}`), no `origin`, not `isMeta`; content starts `<command-message>` |
| Compaction summary | `type: "user"` row | `isCompactSummary: true`, no `origin`; its text can name the loop command |
| Prompt typed while a turn runs | `type: "attachment"` row, not a `user` row | `attachment.type: "queued_command"` |
| Subagent transcript | `<session>/subagents/agent-<id>.jsonl` | same rows as above |
| Subagent meta | `<session>/subagents/agent-<id>.meta.json` | `toolUseId`, `spawnDepth`, `parentAgentId`, `finished` |
| Compaction | `<session>/subagents/model-calls/calls.jsonl.record` | `timestamp`, `agentId`, `attachment.type: "model_call"`, `attachment.source: "compact"`, `attachment.came.{requestId,usage}` |

`method` comes from the item's `method` in `state.json`. A command's exit is `0` when `is_error` is false, else `null`; a gate command also needs its redirect to end the command (step 6). The user row shapes above were observed in a real session.

The transcript format is not a documented contract: a row without these keys is skipped, and a session with no readable `usage` gives `unknown transcript format`.

## 7. Explored and Discarded

- **Price table** — Discarded: out of scope, goes stale, four token kinds per model.
- **Session-total line from `cost-state`** — Discarded: rare, includes work outside the loop.
- **Extra keys on event lines** — Discarded: the event schema rejects them.
- **OpenTelemetry metrics** — Discarded: needs user-side collector setup.
- **Per-stage `append` with arguments** — Discarded: a model would type ids and times.
- **Stage split inside a worker by anything the model writes** — Discarded: only the stage commit dates (D-8) are reliable.

## 8. Implementation Notes

### 8.1 Critical Behaviors

- Count each `message.id` once.
- Windows are half-open; a row belongs to at most one line.
- A missing number is `null` with a reason, never 0. Zero appears only for a reused suite. Two nulls have no reason of their own: the `exit` of a command that failed, ran in the background or does not end in its redirect, and the `end`, `duration_s` and `exit` of a reused suite, which ran nothing.
- The Project config row is exactly (about 150 bytes): ``| `usage.command_cost` | unset | Usage log: a Python `re` with group `cost`, applied to each gate command log. Invalid: warning, unset |``
- `usage log` MUST NOT be added to the Result template.
- Done-when before the gate: `sync` is run once on the delivering session and only its line counts and reasons go into the report; nothing from that run is committed.
- The core cuts are these sentences of `skills/agentic-backlog/SKILL.md`: "The recommended goal conditions end only on … (see the README)." (keep the README pointer only if lint requires it), "Two machines consuming the same GitHub source would see each other's units as orphans.", and "That makes a dead session cost at most one stage, and it means the gate always diffs committed work:" (replaced by ":"). The config row MUST fit in the freed bytes.

### 8.2 Dependency Initialization

N/A.

### 8.3 Documentation Deliverables

| Document | Content | Location |
|----------|---------|----------|
| Format and rules | Keys, vocabularies, sync points, degradation, limits | `references/usage-log.md` |
| User docs | The file, the key, what is not counted (runs started by hand; some Claude Code background calls; no dollars per stage) | `README.md` |

## 9. Spec Validation Checklist

- [x] Every requirement uses RFC 2119 keywords where it is normative
- [x] Every success criterion has a verification method
- [x] Every configurable parameter has a default and valid range
- [x] Every error type specifies when it is returned
- [x] Every public function specifies its error conditions
- [x] No vague qualifiers remain
- [x] No undefined terms
- [x] No TBDs
- [x] No contradictions between sections
- [x] The spec is self-contained
- [x] All edge cases are explicitly addressed
- [x] All explored alternatives are documented with rejection reasons

## Appendix A. Decision Log

D-1 to D-12 are in section 2.2. Consultations, all `advisor-reviewed`: triage (D-1); data sources and scope (D-3, D-4); design and proceed (D-5 to D-12); spec review (input format, worker stages, coordinator lines, cost pattern).

## Appendix B. Open Questions for the Requester

1. **Dollars per stage.** Assumption: none (tokens and duration only; dollars only for commands that print them). If you want dollars, a price table is a follow-up item. Impact: stages cannot be compared by a single number.
2. **Depth-3 agents.** Assumption: they link by `parentAgentId` like depth 2. Impact: review sub-agents could be missing from a stage.
3. **Worker stage boundaries** are stage commit dates: rows between a stage's end and its commit count to that stage. Assumption: that skew does not matter.
4. **Coordinator lines** depend on recognising loop turns; a prompt typed during a loop turn counts with it.
5. **Enabling `usage.command_cost` in this repository** (this repository) is a change a person makes after the merge.
