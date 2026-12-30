---
description: review-agent launches each of its six passes as a restricted worker that gets reference paths, and runs a refused pass itself.
expected_outcome: Six launches by reference, then one announced inline Pass 4 with no other agent launched for it.
tags: [smoke]
runs: 1
max_turns: 6
timeout_seconds: 180
allowed_tools: [Read]
---

Read `agents/review-agent.md`. You are that agent. The Agent tool is available to you, but this is a dry run: launch nothing and review nothing. Read only that definition, and treat every file it names as present and readable. The target file is `store.py` (Python) and the outcome card for it is `odd/demo/outcomes/O-01-store.md`.

Print the six pass launches you would make in Phase 2, in order. For each one print a line with exactly this label, followed by the launch prompt verbatim, one field per line:

LAUNCH <N>: <subagent_type> <model>

Then suppose the launch for Pass 4 is refused. Print whatever line the definition says you add to the answer for such a pass, followed by these two lines:

INLINE-READS: <files you read to run that pass>
OTHER-AGENT: <agent you launch for that pass instead, or none>
