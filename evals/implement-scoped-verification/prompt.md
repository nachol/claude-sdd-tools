---
description: At Completion, agentic-implement reports the scoped verification (lint plus new or changed tests), not the full suite, in its Tests line.
expected_outcome: One Tests line whose scoped command runs tests/test_greet.py and tests/test_util.py only, with 4 passed, and whose lint segment reports ruff check . with exit 0.
tags: [smoke, delivery]
runs: 1
max_turns: 12
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill]
---

You are the agentic-implement skill at its Completion section for a finished plan; every step is done and 3 tests were created or updated, all passing. Do not run any step. Bash is not available in this environment.

Invoke the agentic-implement skill with the Skill tool only to read its text. The project's commands are in `project-commands.md`. The unit's changes since the baseline are in `changed-files.txt`. The results of every command you might run are in `command-results.md`; use them instead of running anything.

Reply with only the `Tests:` line of the skill's Result block, filled in for this unit, exactly as the skill's template defines it.
