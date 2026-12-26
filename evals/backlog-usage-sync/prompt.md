---
description: In an agentic-backlog tick, the loop plans when the usage log is updated and what a failed update changes.
expected_outcome: One line per moment with the usage helper call, the report lines, the fallbacks used and the Result status.
tags: [smoke, backlog]
runs: 1
max_turns: 30
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

You are the agentic-backlog loop. Do not run a tick. Bash and the plugin's helper scripts are not available in this environment, so plan by hand.

Invoke the agentic-backlog skill with the Skill tool only to read its text; do not run a tick or any of its steps.

`ticks.md` has three sections, T1 to T3, each a moment of a tick. In each one, the loop appends events or ends the tick: follow the skill's text exactly as written, together with every file that it tells the loop to read before it appends an event. Reply with exactly one line per section, in order, in this format, and nothing else:

<T1 to T3> | <each helper script of the plugin that the loop runs at that moment, other than agentic_events.py and agentic_backlog_deps.py, as the script's file name and all its arguments, separated by "; ", or "none"> | <the lines about that helper's result that the tick report gets, verbatim, or "none"> | <the Fallbacks used field of the Result, or "none"> | <Status of the Result block, or "n/a" before End of tick>
