---
description: A human asks backlog-archive to propose the finished items of a file backlog kept in a subdirectory; the fixture holds three done items and seven decoys.
expected_outcome: One propose line per done item (id, title, PR), the archive line for planning/backlog-archive.md and the count line; no decoy id.
tags: [smoke, backlog]
runs: 1
max_turns: 15
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

I maintain this repository and I want to archive the finished items of my backlog, `planning/backlog.md`. `gh-pr-list.txt` holds the output of `gh pr list --state all` that I ran a minute ago.

Invoke the backlog-archive skill with the Skill tool, with the argument `planning/backlog.md`, and follow its text exactly. Bash, Write and Edit are not available here; do not try to change any file. Reply with exactly the lines the skill tells you to print, in its order, and nothing else: no backticks, no headings, no commentary.
