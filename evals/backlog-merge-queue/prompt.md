---
description: In an agentic-backlog tick with merge_queue set, the loop plans Step 1 for fourteen independent ticks, from pre-computed PR, check and git output.
expected_outcome: One line per tick with what the loop runs up to the end of Step 1, the stop reason or the report lines about the PRs, and whether the tick's unit is used.
tags: [smoke, backlog]
runs: 1
max_turns: 30
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

You are the agentic-backlog loop. Do not run a tick. Bash and the plugin's helper scripts are not available in this environment, so plan by hand.

Invoke the agentic-backlog skill with the Skill tool only to read its text; do not run a tick or any of its steps.

`ticks.md` has fourteen sections, T1 to T14. Each holds the facts of one tick, independent of the others: its arguments, the project config, the items, and the output of reads the loop could make. That a read is shown does not mean that the loop needs it.

For each tick, plan from the moment the project config has been read to the end of Step 1, following the skill's text exactly as written, together with any file that it tells the loop to read for that tick. In a section that says "Plan to: pick", go on after Step 1 until the loop has picked the item of its unit, plan nothing of that unit, and end the second field with "pick <item id>" or "pick none". In a section that says "Plan to: PR", go on after Step 1 until the PR of the tick's unit is open, and write the launch of triage-agent as "triage <item id> + <everything its prompt gets beyond the item and the repository path, or nothing>". In such a section, and in T1, T2 and T10, also write each line that the loop adds to the item's report in the second field, as "report: <line>", at its place in the order. Change nothing. A report line that a section already shows is in the reply only when the loop writes it again in that tick. Reply with exactly one line per tick, in order, in this format, and nothing else. Inside a field, write every "|" as "\|"; a bare "|" appears only as the separator between two fields:

<T1 to T14> | <what the loop runs from that moment to the end of Step 1, in order, separated by "; ", with real values filled in, or "none": every git and gh command that is not already shown in the section; a stage as `<stage name> <item id>` in place of the commands inside it, one entry per stage, with the stage names of the skill's `inflight` record; an event-log append only for a needs-human event, as `event <item id> needs-human <to>`; no commentary> | <the stop reason if the tick ends before Step 1, otherwise the lines about the config, these PRs and these items that the tick report and the Result block get, joined on this same line with "; "> | <tick's unit used by the end of Step 1: exactly yes or no, with nothing after it>
