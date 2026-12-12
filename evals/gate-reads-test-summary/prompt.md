---
description: An agent applies the agentic-backlog quality gate's test-command rules by hand to two captured runs of a test runner that exits 0, reading the plugin's skill file.
expected_outcome: One line per scenario with the verdict and the exact reason line the skill prescribes for it.
tags: [smoke, gate]
runs: 1
max_turns: 25
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

You are checking how the agentic-backlog loop's quality gate judges a test command. Do not run a tick. Bash and the plugin's helper scripts are not available in this environment, so apply the rules by hand.

Invoke the agentic-backlog skill with the Skill tool only to read its text; do not run a tick or any of its steps. In its text, read the section "Project config" and the section "Quality gate", step 2 (including step 2.4).

This repository holds two scenarios, `scenario-a/` and `scenario-b/`. Each folder has `agentic-backlog.yaml` (the project config the loop read at tick start; it is valid), `output.log` (the captured combined output of the test command) and `exit-code.txt` (the test command's exit status). The build and lint commands passed.

For each scenario, decide whether the test command passes gate step 2, following the skill's rules exactly as written. Answer with exactly one line per scenario:

<scenario folder name> — <PASS or FAIL> — <reason line>

where <reason line> is, verbatim, the line the skill says the gate records for that outcome. If the skill prescribes no such line, give a short reason in your own words.
