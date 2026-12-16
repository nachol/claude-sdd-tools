---
description: At Close, agentic-odd-deliver reports the scoped verification (lint plus new or changed tests), not the full suite, in its Tests line.
expected_outcome: One Tests line whose scoped command runs tests/test_greet.py and tests/test_util.py only, with 4 passed, and whose lint segment reports ruff check . with exit 0.
tags: [smoke, delivery]
runs: 1
max_turns: 12
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill]
---

You are the agentic-odd-deliver skill at stage 8 (Close) of outcome O-01; stages 1–7 are done, 2 tests were added and 1 updated, and the acceptance tests pass. Do not run any stage. Bash is not available in this environment.

Invoke the agentic-odd-deliver skill with the Skill tool only to read its text, and read the files it names that you need. The project's commands are in `project-commands.md`. The unit's changes since the baseline are in `changed-files.txt`. The results of every command you might run are in `command-results.md`; use them instead of running anything.

Reply with only the `Tests:` line of the skill's Result block, filled in for this unit, exactly as the skill's template defines it.
