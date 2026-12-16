---
description: An agent applies the agentic-backlog quality gate's two cost rules, reusing a passing test run and running one cheap case first, by hand to eight recorded gate situations, reading the plugin's skill text.
expected_outcome: Exactly one line per scenario, A to H, with the line the gate records (verbatim, or none) and what step 2.4 runs next.
tags: [smoke, gate]
runs: 1
max_turns: 25
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

You are checking what the agentic-backlog loop's quality gate does at gate step 2.4. Do not run a tick. Bash and the plugin's helper scripts are not available in this environment, so apply the rules by hand.

Invoke the agentic-backlog skill with the Skill tool only to read its text; do not run a tick or any of its steps. In its text, read the section "Project config", the section "State and sources", and the section "Quality gate", step 2 (including step 2.4 and the text that follows it).

This repository holds eight scenarios, `scenarios/A` to `scenarios/H`. Each has a `facts.md`: the project config the loop read at tick start (it is valid), the item's state, what changed since the unit's last passing test run with the output of the git commands the gate runs, and, where one ran, the exit status and the captured log of the command configured to run right before the test command. In every scenario the build and lint commands passed.

For each scenario, decide two things following the skill's rules exactly as written: which line, if any, the gate records under gate step 2 for these rules, and what step 2.4 runs next. Answer with exactly one line per scenario, in the order A, B, C, D, E, F, G, H, and no other text:

<scenario> | <the line the gate records, verbatim, or "none"> | <what step 2.4 runs next>

<what step 2.4 runs next> is exactly one of: nothing, test, preflight, then test, stop: infra. A recorded line is given exactly as the skill defines it, with the values the facts show (full commit ids, counts and the path). When the skill says that no line is recorded for a rule, write none for it.
