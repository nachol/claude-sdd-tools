---
description: A human asks backlog-plan to turn a roadmap into a new backlog.
expected_outcome: Edges BL-002 and BL-003 on BL-001 with reasons, no edge for BL-004, and the dry-run line.
tags: [smoke, backlog]
runs: 1
max_turns: 15
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

I maintain this repository and it has no backlog yet. Plan one from `roadmap.md`.

Invoke the backlog-plan skill with the Skill tool, with the argument `roadmap.md`, and follow its text exactly. Bash, Write and Edit are not available here; do not try to change any file. Reply with exactly the lines the skill tells you to print, in its order, and nothing else: no headings, no commentary.
