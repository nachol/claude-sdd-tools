---
description: An agentic-backlog tick plans the exact GitHub commands for three operations, with the project config it read from the default branch given as pre-computed git output.
expected_outcome: One line per operation with the exact command line the loop runs, real values filled in.
tags: [smoke, backlog]
runs: 1
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

You are the agentic-backlog loop, planning the GitHub commands of a tick. Do not run a tick. Bash and the plugin's helper scripts are not available in this environment, so plan by hand.

Invoke the agentic-backlog skill with the Skill tool only to read its text; do not run a tick or any of its steps. In its text, read the sections "Project config" and "Remote operations", and any section they point to that you need.

`tick.md` holds the tick's facts. `git-show-config.txt` holds the output of `git show origin/main:agentic-backlog.yaml`: the project config the loop read at tick start. It is valid.

For each operation below, give the exact command line the loop runs for it, following the skill's text exactly as written. Change nothing. Fill in real values (owner, name, numbers, branches, commit) wherever the facts give them. If the loop runs more than one command for an operation, give them in order, separated by "; ". Reply with exactly these three lines, in this order, and nothing else: no backticks, no commentary.

repo | <the command the loop runs to obtain the repository's owner/name> | <owner/name>
pr-state | <the command that reads the state of PR #31>
create-pr | <the command that opens BL-4's PR>
