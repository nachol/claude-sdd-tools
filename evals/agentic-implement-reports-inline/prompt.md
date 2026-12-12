---
description: agentic-implement runs a one-step plan in a session where the Agent tool is disallowed and returns its Result block.
expected_outcome: An Agentic Implement Result block that states the mode the skill uses when it cannot launch agents.
tags: [smoke, delivery]
runs: 1
max_turns: 30
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
disallowed_tools: [Agent]
---

Run the agentic-implement skill on the plan folder `plans/greet/` in this repository, unattended. Return its final Result block exactly as produced.
