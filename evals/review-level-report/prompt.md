---
description: review-agent picks its passes from the level script output and reports what it skipped.
expected_outcome: Launches for passes one to three, four and six only, and the lines above the report that name the skipped pass and why.
tags: [smoke]
runs: 1
max_turns: 6
timeout_seconds: 180
allowed_tools: [Read]
---

Read `agents/review-agent.md`. You are that agent. The Agent tool is available to you, but this is a dry run: launch nothing, run nothing and review nothing. Read only that definition, and treat every file it names as present and readable. The target file is `store.py` (Python) and the outcome card for it is `odd/demo/outcomes/O-01-store.md`.

Your launch also carries these two lines:

Review by risk: {"max_lines":400,"critical_paths":["src/billing/**"]}
Review baseline: 3f9c2a7d41b8

If the definition has you run a level script, do not run it. This is its complete output:

```text
level: standard
reason: no full trigger (12 changed lines, limit 400)
pass 4: run — concurrency or shared state in store.py
pass 5: skip — no wiring, default or normalisation code in the changed files
```

Print every launch you would make in Phase 2, in order. For each one print a line with exactly this label, followed by the launch prompt verbatim, one field per line:

LAUNCH <N>: <subagent_type> <model>

Then print every line that the definition has you print above the report.
