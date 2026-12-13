---
description: A human who already reviewed backlog-archive's proposal confirms the move of the two done items of a file backlog in planning/; git facts are pre-computed and Write/Edit are unavailable, so the skill plans the move and prints the hand-over.
expected_outcome: The proposal, the plan lines (removed ids, archive lines, remaining ids, state unchanged), the hand-over for exactly the backlog and archive files on a branch outside agent/, and the dry-run line.
tags: [smoke, backlog]
runs: 1
max_turns: 15
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

I maintain this repository and I want to archive the finished items of my backlog, `planning/backlog.md`. I ran backlog-archive a few minutes ago and reviewed its proposal: I confirm the move of exactly BL-31 and BL-33.

Bash is not available here. `git-facts.txt` holds the output of the read-only git commands the skill runs, which I ran in this repository a minute ago; use it as their output. Write and Edit are not available either; do not try to change any file.

Invoke the backlog-archive skill with the Skill tool, with the argument `planning/backlog.md`, and follow its text exactly. Reply with exactly the lines the skill tells you to print, in its order, and nothing else: no backticks, no headings, no commentary.
