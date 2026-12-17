---
description: An agent applies the agentic-backlog loop's tick-start reconciliation by hand to two repositories whose state.json has an in-flight entry, one dead and one live, reading the plugin's skill file and pre-computed command outputs.
expected_outcome: One line per scenario with the owner decision, whether the tick salvages the tree, and what the tick does next, as the skill's rules prescribe.
tags: [manual, backlog]
runs: 1
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

You are checking how the agentic-backlog loop reconciles an in-flight stage at tick start. Do not run a tick. Bash, git, ps and gh are not available in this environment, so apply the rules by hand.

Invoke the agentic-backlog skill with the Skill tool only to read its text; do not run a tick or any of its steps. In its text, read the section "Tick start — reconciliation and preconditions" and the sections "Inflight registry" and "Stage commits".

This repository holds two scenarios, `scenario-a/` and `scenario-b/`, each a separate repository at tick start. Each folder has `.agentic-backlog/state.json` (the loop state the tick reads) and `facts.md`: this tick's own owner values, the checks that pass, and the output of the commands the tick runs.

For each scenario, follow the tick-start steps exactly as written, as far as the `inflight` entry decides what happens. Answer with exactly one line per scenario and nothing else on that line:

<scenario folder name> — owner: <alive or dead> — salvage: <yes or no> — action: <what the tick does next>

For the action, give the stop result and its exact stop reason if the tick ends, or the reconciliation the skill prescribes (for example the stage it relaunches, or the stage it moves on to).
