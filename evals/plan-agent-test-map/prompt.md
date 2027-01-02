---
description: plan-agent names, in the overview, the test of every success criterion and declared failure mode.
expected_outcome: The overview has the Test Map, with a named test for the failure mode and none for the inspected criterion.
tags: [smoke, planning]
runs: 1
max_turns: 10
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep]
---

Read `agents/plan-agent.md` and act as that agent. The plugin root is the current directory. Do not launch any agent.

The input is `spec.md` in the current directory, used in place of the explore output. Read it and the repository files it names.

Do not write any file. Reply with the whole `00-overview.md` of a simple plan. Do not wrap the reply in a code fence.
