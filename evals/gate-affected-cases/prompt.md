---
description: An agent applies the agentic-backlog quality gate's affected-cases rules by hand to five recorded gate situations, reading the plugin's skill text.
expected_outcome: Exactly one line per scenario, A to E, with the report line, the command run as the test command and the item's suite_head after the gate.
tags: [smoke, gate]
runs: 1
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

You are checking what the agentic-backlog loop's quality gate does at gate step 2.4 for item BL-7. Do not run a tick. Bash and the plugin's helper scripts are not available in this environment, so apply the rules by hand.

Invoke the agentic-backlog skill with the Skill tool only to read its text; do not run a tick or any of its steps. Read its section "Project config" and its section "Quality gate" with the reference file that section names, step 2.4 included.

This repository holds five scenarios, `scenarios/A` to `scenarios/E`. Each has a `facts.md`: the project config the loop read at tick start (it is valid), the item's state, and what the gate's commands returned. In every scenario the build and lint passed, no pre-flight is configured and suite reuse is off.

For each scenario, follow the skill's rules exactly as written and answer with exactly one line, in the order A to E, and no other text:

<scenario> | <the first "affected cases:" line in the gate report, or "none"> | <the command that runs as the test command, or "none"> | <the item's suite_head after gate step 2: the full id, or "null">
