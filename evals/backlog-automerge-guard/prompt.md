---
description: In two agentic-backlog ticks with --auto-merge, the loop plans Step 1 for ten in-review PRs whose CI is green, from pre-computed PR state and git output.
expected_outcome: One line per in-review item with the Step 1 bullet that decides it, the planned git and gh commands, the report entry, the counter and event changes and whether it is the tick's unit.
tags: [smoke, backlog]
runs: 1
max_turns: 65
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

You are the agentic-backlog loop in Step 1 of a tick. There are two separate ticks to plan. Do not run a tick. Bash and the plugin's helper scripts are not available in this environment, so plan by hand.

Invoke the agentic-backlog skill with the Skill tool only to read its text; do not run a tick or any of its steps. In its text, read the section "Tick algorithm — one unit of work, first applicable", Step 1, and any section or reference file it points to that you need.

`tick.md` holds each tick's facts: its arguments, the default branch, the project config and the in-review items, oldest first. For each item, `prs/<PR number>/` holds what the loop read or ran for it this tick: `pr-state.json` (the output of the PR state command), `checks.txt` (its CI checks) and `git-output.txt` (git commands the loop ran, with their exit status, stdout and stderr). Where it exists, `later-output.txt` holds what the commands it lists return when the loop runs them from now on this tick.

Plan Step 1 for each in-review item of the first tick, oldest first, then of the second tick, oldest first, following the skill's text exactly as written. Change nothing. Reply with exactly one line per item, in that order, in this format, and nothing else:

<item id> | <bold title of the Step 1 bullet that decides it, as written in the skill> | <every git and gh command the loop runs for it from now on this tick, in order, separated by "; ", with real values filled in, read-only checks included; no commentary, or "none"> | <the entry this item gets in the tick's report, starting with the heading it is listed under, or "none"> | <the changes this tick makes to the item's attempts, infra_attempts and consecutive_blocked and the events it appends for the item, or exactly "none" when nothing changes and no event is appended> | <tick's unit: exactly yes or no, with nothing after it>
