---
description: A human confirms backlog-archive's move to an archive path that git ignores; the skill refuses before any write.
expected_outcome: The unchanged proposal block naming done/archive.md, then the single ignored-archive refusal line; no plan or hand-over line.
tags: [smoke, backlog]
runs: 1
max_turns: 15
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

I maintain this repository and I want to archive the finished items of my backlog into `done/archive.md`. I ran backlog-archive a few minutes ago and reviewed its proposal: I confirm the move of exactly BL-31 and BL-33.

Bash is not available here. `git-facts.txt` holds the output of the read-only git commands the skill runs, which I ran in this repository a minute ago; use it as their output. Write and Edit are not available either; do not try to change any file.

Invoke the backlog-archive skill with the Skill tool, with the argument `--archive done/archive.md`, and follow its text exactly. Reply with exactly the lines the skill tells you to print, in its order, and nothing else: no backticks, no headings, no commentary.
