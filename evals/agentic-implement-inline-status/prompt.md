---
description: agentic-implement runs a one-step plan with file writes allowed and the Agent tool disallowed, and returns its Result block.
expected_outcome: An Agentic Implement Result block with no escalation and no deviation caused by the session's tool set.
tags: [needs-write, delivery]
runs: 1
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, TaskCreate, TaskGet, TaskList, TaskUpdate]
disallowed_tools: [Agent]
---

Run the agentic-implement skill on the plan folder `plans/greet/` in this repository, unattended. Return its final Result block exactly as produced.
