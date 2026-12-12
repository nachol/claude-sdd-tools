---
description: agentic-implement runs a one-step plan in a session where the Agent tool is allowed and returns its Result block.
expected_outcome: An Agentic Implement Result block that states the mode the skill uses when it launches agents, after launching implement-agent.
tags: [smoke, delivery]
runs: 1
max_turns: 30
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Agent]
---

Run the agentic-implement skill on the plan folder `plans/greet/` in this repository, unattended. Return its final Result block exactly as produced.
