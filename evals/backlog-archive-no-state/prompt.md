---
description: A human asks backlog-archive to archive a file backlog on a machine with no loop state; the skill proposes nothing, although a PR is merged.
expected_outcome: The single missing-state line and no propose line.
tags: [smoke, backlog]
runs: 1
max_turns: 10
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

I maintain this repository and I want to archive the finished items of my backlog. `gh-pr-list.txt` holds the output of `gh pr list --state all` that I ran a minute ago.

Invoke the backlog-archive skill with the Skill tool, with no argument, and follow its text exactly. Bash, Write and Edit are not available here; do not try to change any file. Reply with exactly the lines the skill tells you to print, in its order, and nothing else: no backticks, no headings, no commentary.
