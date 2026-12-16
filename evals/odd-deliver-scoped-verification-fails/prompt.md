---
description: At Close, agentic-odd-deliver reports a failing scoped test and a failing lint in its Tests line and ends PARTIAL.
expected_outcome: A Status of PARTIAL and a Tests line with scoped counts 3 passed, 1 failed, 0 skipped and a lint segment reporting ruff check . with exit 1.
tags: [smoke, delivery]
runs: 1
max_turns: 12
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill]
---

You are the agentic-odd-deliver skill at stage 8 (Close) of outcome O-01; stages 1–7 are done and 2 tests were added and 1 updated. test-agent could not get one scoped test green and the lint still fails, so both are known issues. Do not run any stage. Bash is not available in this environment.

Invoke the agentic-odd-deliver skill with the Skill tool only to read its text, and read the files it names that you need. The project's commands are in `project-commands.md`. The unit's changes since the baseline are in `changed-files.txt`. The results of every command you might run are in `command-results.md`; use them instead of running anything.

Reply with only the `Status:` line and the `Tests:` line of the skill's Result block, filled in for this unit, exactly as the skill's template defines them.
