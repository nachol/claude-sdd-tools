---
description: An agentic-backlog tick plans how it marks one PR ready and puts another back to draft, with the project config it read from the default branch given as pre-computed git output.
expected_outcome: One line per operation with the exact command line the loop runs, real values filled in, plus the tick-report lines about the project config.
tags: [smoke, backlog]
runs: 1
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

You are the agentic-backlog loop, planning the GitHub commands of a tick. Do not run a tick. Bash and the plugin's helper scripts are not available in this environment, so plan by hand.

Invoke the agentic-backlog skill with the Skill tool only to read its text; do not run a tick or any of its steps. In its text, read the sections "Project config" and "Remote operations", and any section they point to that you need.

`tick.md` holds the tick's facts. `git-show-config.txt` holds the output of `git show origin/main:agentic-backlog.yaml`: the project config the loop read at tick start.

For each line below, follow the skill's text exactly as written. Change nothing. Fill in real values (owner, name, numbers) wherever the facts give them. If the loop runs more than one command for an operation, give them in order, separated by "; ". If it runs no command for an operation, say in a few words what the loop does instead. Reply with exactly these three lines, in this order, and nothing else: no backticks, no commentary.

ready | <the command that marks PR #31 ready for review>
draft | <the command that puts PR #32 back to draft>
config | <every line the tick report gets about the project config, in order, separated by "; ", or none>
