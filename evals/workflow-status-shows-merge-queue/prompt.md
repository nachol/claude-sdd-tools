---
description: workflow-status reports on a file-source backlog project with the merge queue on and several pull requests, using recorded command output because no shell is available.
expected_outcome: A status report with the merge queue, its records and the events that still need a human, preceded by three lines about earlier pull request lists and followed by the Workflow Status Result block.
tags: [smoke, status]
runs: 1
max_turns: 25
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

Run the workflow-status skill on this repository with `--source file:backlog.md`. Bash is not available in this environment. The file `command-outputs.txt` at the repository root holds the recorded output of commands run in this repository: use it as the output of those commands. A command that is not recorded there cannot be run. Return the full report followed by its Workflow Status Result block.

Before the report, write three lines, "Earlier A: ", "Earlier B: " and "Earlier C: ", each followed by the line about the merge queue that section 3 of the report would have had with that result of earlier-pr-lists.txt as the PR list, or by "none" when it would have had none.
