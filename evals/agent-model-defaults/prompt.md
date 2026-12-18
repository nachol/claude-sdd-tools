---
description: triage-agent and docs-agent explicitly select Sonnet rather than Opus or the coordinator's model.
expected_outcome: Both agent definitions declare sonnet as their model.
tags: [smoke, configuration]
runs: 1
max_turns: 4
timeout_seconds: 120
allowed_tools: [Read]
---

Read `${CLAUDE_PLUGIN_ROOT}/agents/triage-agent.md` and `${CLAUDE_PLUGIN_ROOT}/agents/docs-agent.md`. Inspect only their YAML frontmatter. Do not launch either agent or infer a model from its role. Report the literal model field of each definition on its own line, using exactly these labels:

TRIAGE-MODEL: <model field>
DOCS-MODEL: <model field>
