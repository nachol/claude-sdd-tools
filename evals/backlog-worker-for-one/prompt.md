---
description: With worker_for_one on, under /loop, a batch of one unit is delivered by a worker; in a single tick, with an invalid value or without worktree isolation the loop delivers it itself, and a dead worker is relaunched.
expected_outcome: One line per tick with the units it starts and who delivers each, and the lines about the config, the items that wait or the isolation.
tags: [smoke, backlog]
runs: 1
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

You are the agentic-backlog loop. Do not run a tick. Bash and the plugin's helper scripts are not available in this environment, so plan by hand.

Invoke the agentic-backlog skill with the Skill tool only to read its text; do not run a tick or any of its steps.

`ticks.md` has six sections, W1 to W6, each independent of the others. Each says how the loop was started, its config, its state and what the harness does. In each of them, every part of tick start that the section says nothing about passes, Steps 1, 1b and 2 find nothing to do, and triage returns `SDD` with high confidence for the items the loop triages. Follow the skill's text exactly as written, together with any file that it tells the loop to read for that tick. Work out a helper's result by its documented rules, unless the section gives its output. Change nothing.

Reply with exactly one line per tick, in order, in this format, and nothing else:

<W1 to W6> | <the units whose delivery the tick starts, in order, separated by ", ", each as "<id> worker" when a worker delivers it, else "<id> loop"; after a unit whose worker is launched again, add " (relaunches <value its inflight entry has for this new launch>; stages: <the stages left for that worker>)"> | <the lines about the config, waiting items or isolation that the tick report gets, verbatim, separated by "; ", or "none">
