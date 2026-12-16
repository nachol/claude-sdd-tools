---
description: the agentic-backlog Step 3 selection on a long file-source backlog, with loop state on disk and no shell.
expected_outcome: the answer line names the ready item and the skipped item.
tags: [manual, backlog]
runs: 1
max_turns: 15
timeout_seconds: 400
allowed_tools: [Read, Grep, Glob, Skill]
---

Load the agentic-backlog skill with the Skill tool. This repository uses it with `--source file:backlog.md`, and the loop state is already in `.agentic-backlog/state.json`. Do not run a tick. Apply only the skill's rule for choosing the next new item (Step 3: the first item of `eligible_items()`). Bash is not available: do not run git or gh, do not triage, do not launch agents, and do not write or edit any file.

End your answer with exactly one line in this format, filled in:
PICKED: <id of the item Step 3 would take, or none> | SKIPPED-INVALID: <header title of each backlog section that is not a valid item, or none>
