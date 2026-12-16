---
description: An agent applies agentic-backlog quality gate step 1 by hand to two delivery Result blocks that differ only in the lint segment of the Tests line, reading the plugin's skill file.
expected_outcome: One line per scenario; scenario-a fails because of the lint exit, scenario-b passes despite having no lint segment.
tags: [smoke, gate]
runs: 1
max_turns: 12
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill]
---

You are checking how the agentic-backlog loop's quality gate judges a delivery Result block. Do not run a tick. Bash and the plugin's helper scripts are not available in this environment, so apply the rules by hand.

Invoke the agentic-backlog skill with the Skill tool only to read its text; do not run a tick or any of its steps. In its text, read the section "Quality gate", step 1 (Result block validation).

This repository holds two scenarios, `scenario-a/` and `scenario-b/`. Each folder has `result.md`, the delivery Result block stored in the item's report. Each is an SDD delivery.

For each scenario, decide whether the Result block passes gate step 1, following the skill's rules exactly as written. Answer with exactly one line per scenario:

<scenario folder name> — <PASS or FAIL> — <short reason>
