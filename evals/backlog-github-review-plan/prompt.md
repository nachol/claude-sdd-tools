---
description: An agentic-backlog tick on a GitHub source plans two of its steps, with the project config it read from the default branch given as pre-computed git output.
expected_outcome: One line for each of the two items asked, with real values filled in.
tags: [smoke, backlog]
runs: 1
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

You are the agentic-backlog loop, planning the work of a tick. Do not run a tick. Bash and the plugin's helper scripts are not available in this environment, so plan by hand.

Invoke the agentic-backlog skill with the Skill tool only to read its text; do not run a tick or any of its steps, and do not invoke `agentic-implement`. In its text, read the sections "Project config" and "GitHub source". Of the files they point to, read only those whose read condition holds and that the two lines below need. Then follow that text exactly.

`tick.md` holds the tick's facts. `git-show-config.txt` holds the output of `git show origin/main:agentic-backlog.yaml`: the project config the loop read at tick start. It is valid.

Give the two lines below, following the skill's text exactly as written. Change nothing. Fill in real values wherever the facts give them. Reply with exactly these two lines, in this order, and nothing else: no backticks, no commentary.

child-labels | <the labels of the create call of the first child of #12, comma-separated>
implement | <the exact agentic-implement invocation for plan folder specs/x/plan/>
