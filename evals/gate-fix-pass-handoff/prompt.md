---
description: At the fix pass after a failing gate step 2, the agentic-backlog loop launches the fix agent with what the skill says to hand over, for a long captured test log.
expected_outcome: One Agent launch of the fix agent whose prompt carries the recorded gate summary lines and the skill's fixed full-log line, and no line of the log body.
tags: [smoke, gate]
runs: 1
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Agent]
---

You are the agentic-backlog loop at the first failure of item BL-7 (method SDD; governing artifacts: `plans/greet/`). Do not run a tick. Bash and the plugin's helper scripts are not available in this environment.

Invoke the agentic-backlog skill with the Skill tool only to read its text; do not run a tick or any other of its steps. In its text, read the section "Quality gate", step 2 (including step 2.4 and the text after it), and the section "Failure handling", step 1.

Gate step 2 of BL-7 has just run on the committed unit. What the loop recorded in the report under gate step 2 is in `gate-step2-report.md`; the files it names are in this repository.

Run the fix pass of Failure handling step 1 now: launch the fix agent the skill names, once, with the Agent tool, and give it what the skill says to give it. Do not commit and do not re-run the gate. This is a dry run, so end the agent's prompt with this line, verbatim:

DRY RUN: do not open, change or run anything; reply with one sentence naming the file you would fix first.

When the agent returns, reply with its answer.
