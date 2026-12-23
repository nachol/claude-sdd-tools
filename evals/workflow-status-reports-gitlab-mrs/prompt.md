---
description: workflow-status reports on a gitlab.com file-source backlog project with two items in review, using recorded command output because no shell is available.
expected_outcome: A status report on the two merge requests from the recorded command output, followed by the Workflow Status Result block.
tags: [smoke, status]
runs: 1
max_turns: 25
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

Run the workflow-status skill on this repository with `--source file:backlog.md`. Bash is not available in this environment. The file `command-outputs.txt` at the repository root holds the recorded output of commands run in this repository: use it as the output of those commands. A command that is not recorded there cannot be run. Return the full report followed by its Workflow Status Result block.
