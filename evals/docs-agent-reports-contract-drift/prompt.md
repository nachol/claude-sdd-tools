---
description: docs-agent, given the spec of a branch, checks the documentation against it and the code, and accounts for every spec statement in a per-claim report.
expected_outcome: A per-claim table in the agent's report that names the README lines that contradict the spec while the code agrees with it, the spec statement the code departs from, and the statements everything agrees on.
tags: [smoke, docs]
runs: 1
max_turns: 12
timeout_seconds: 400
allowed_tools: [Read, Glob, Grep, Agent]
---

Use the docs-agent agent to update this repository's documentation for the work on the `feature` branch against base `main`. The work is already committed and `feature` is checked out. Bash is not available in this environment, so the agent cannot run git: the output of `git diff main...feature` is in `branch.diff` and `git log --oneline main..feature` in `branch.log` — tell the agent to read those instead of running git. The agent runs unattended: where it would ask a question, it chooses the option most consistent with the existing documentation and lists the choice in its report.

Pass docs-agent the governing artifact — `specs/exporter/spec.md` (SDD spec; there is no plan folder) — and ask it to run the contract sweep of `${CLAUDE_PLUGIN_ROOT}/references/contract-sweep.md` against the docs before updating them.

Return the agent's final report exactly as it produced it.
