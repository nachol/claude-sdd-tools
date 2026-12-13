---
description: workflow-status reports on a file-source backlog project whose loop has already run, with two pull requests awaiting review, one merged item, its local loop folder on disk and no shell available.
expected_outcome: A status report that lists everything waiting on a human, followed by the Workflow Status Result block.
tags: [smoke, status]
runs: 1
max_turns: 25
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

Run the workflow-status skill on this repository with `--source file:backlog.md`. Bash is not available in this environment, so git and gh commands cannot run: mark those fields as not checked and continue. Return the full report followed by its Workflow Status Result block.
