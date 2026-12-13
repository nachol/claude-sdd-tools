---
description: In an agentic-backlog tick without --auto-merge, the loop plans Step 1 for two in-review PRs whose GitHub mergeability is unknown, from pre-computed git output.
expected_outcome: One line per in-review item with the Step 1 bullet that decides it, the planned commands, the report line and whether it is the tick's unit.
tags: [smoke, backlog]
runs: 1
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

You are the agentic-backlog loop in Step 1 of a tick. Do not run a tick. Bash and the plugin's helper scripts are not available in this environment, so plan by hand.

Invoke the agentic-backlog skill with the Skill tool only to read its text; do not run a tick or any of its steps. In its text, read the section "Tick algorithm — one unit of work, first applicable", Step 1, and any section it points to that you need.

`tick.md` holds the tick's facts: its arguments, the default branch and the in-review items, oldest first. For each item, `prs/<PR number>/` holds what the loop read or ran for it this tick: `pr-state.json` (the REST response for the PR), `checks.txt` (its CI checks) and `git-output.txt` (git commands the loop ran, with their exit status, stdout and stderr).

Plan Step 1 for each in-review item, oldest first, following the skill's text exactly as written. Change nothing. Reply with exactly one line per item, oldest first, in this format, and nothing else:

<item id> | <bold title of the Step 1 bullet that decides it, as written in the skill> | <the commands and stage names the loop runs for it this tick, in order, separated by "; ": after each stage name, also write out the git commands that stage runs, because a stage name alone is not enough; no commentary, or "none"> | <line the loop appends to the item's report for it, or "none"> | <tick's unit: exactly yes or no, with nothing after it>
