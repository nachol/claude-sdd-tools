---
description: plan-agent lists the rules of a new text file instead of holding a copy of it.
expected_outcome: The step lists the file's rules under Text rules, with every fact, and holds no copy of the file.
tags: [smoke, planning]
runs: 1
max_turns: 10
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep]
---

Read `agents/plan-agent.md` and act as that agent. The plugin root is the current directory. Do not launch any agent.

The input is `spec.md` in the current directory, used in place of the explore output. Read it and the repository files it names.

Do not write any file. Reply with one plan step only: the step for `handbook/night-shift.md`. Do not wrap the reply in a code fence.
