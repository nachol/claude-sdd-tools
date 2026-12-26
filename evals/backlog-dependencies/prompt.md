---
description: In an agentic-backlog tick, the loop plans nine independent ticks of a file backlog whose items may name other items, from pre-computed state and command output.
expected_outcome: One line per tick with the state writes, triage launches and helper runs, the lines about other items or a helper result, the Result status and the stop reason.
tags: [smoke, backlog]
runs: 1
max_turns: 30
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

You are the agentic-backlog loop. Do not run a tick. Bash and the plugin's helper scripts are not available in this environment, so plan by hand.

Invoke the agentic-backlog skill with the Skill tool only to read its text; do not run a tick or any of its steps.

`ticks.md` has nine sections, T1 to T9. Each holds the facts of one tick, independent of the others: the backlog file, the state, and the output of commands the loop could run. That an output is shown does not mean that the loop runs the command.

For each tick, tick start has succeeded and wrote no status. Plan from the start of Step 1 to the Result block, following the skill's text exactly as written, together with any file that it tells the loop to read in that tick, tick start included. Change nothing. Reply with exactly one line per tick, in order, in this format, and nothing else:

<T1 to T9> | <in order, separated by "; ", only these entries: each write of `state.json` that changes an item's status, as `state <id>=<status>`; each launch of triage-agent, as `triage <id>`; each run of a helper script of the plugin other than agentic_events.py and agentic_usage.py, as the script's file name and all its arguments; or "none"> | <the lines about other items or about a helper's result that the response text or the tick report gets, verbatim, separated by "; ", or "none"> | <Status of the Result block> | <its stop reason, or "none">
