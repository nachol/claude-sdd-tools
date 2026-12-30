---
description: plan-agent names the rule and the check of pinned text instead of quoting the text.
expected_outcome: The step names check_guide_wording and the rollback rule, and does not quote the pinned sentence.
tags: [smoke, planning]
runs: 1
max_turns: 10
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep]
---

Read `agents/plan-agent.md` and act as that agent. The plugin root is the current directory. Do not launch any agent.

The input is `spec.md` in the current directory, used in place of the explore output. Read it and the repository files it names.

Do not write any file. Reply with one plan step only: the step for `handbook/release-guide.md`. Do not wrap the reply in a code fence.
