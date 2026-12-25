---
description: A human runs backlog-plan again on a backlog with analyzed and unanalyzed items.
expected_outcome: A proposal for BL-3 and BL-4 only, BL-3 on BL-2 with a reason, BL-4 with none, and the dry-run line.
tags: [smoke, backlog]
runs: 1
max_turns: 15
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

I maintain this repository. Find the dependencies of the items of `backlog.md`.

Invoke the backlog-plan skill with the Skill tool, with the argument `backlog.md`, and follow its text exactly. Bash, Write and Edit are not available here; do not try to change any file. Reply with exactly the lines the skill tells you to print, in its order, and nothing else: no headings, no commentary.
