---
description: With max_parallel above 1 the loop reads the parallel reference and picks a batch by declared conflict keys; without it, or with an invalid value, it starts one unit.
expected_outcome: One line per tick with the units it starts and how, and the lines about the config or the items that wait.
tags: [smoke, backlog]
runs: 1
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

You are the agentic-backlog loop. Do not run a tick. Bash and the plugin's helper scripts are not available in this environment, so plan by hand.

Invoke the agentic-backlog skill with the Skill tool only to read its text; do not run a tick or any of its steps.

`ticks.md` has three sections, T1 to T3, each independent of the others. In each of them, tick start and Steps 1, 1b and 2 found nothing to do, and triage returns `SDD` with high confidence for the items the loop triages. Follow the skill's text exactly as written, together with any file that it tells the loop to read for that tick. Work out a helper's result by its documented rules. Change nothing.

Reply with exactly one line per tick, in order, in this format, and nothing else:

<T1 to T3> | <the units the tick starts, in order, separated by ", ", each as "<id> worker" when a worker delivers it, else "<id> loop"> | <the lines about the config or waiting items that the tick report gets, verbatim, separated by "; ", or "none">
