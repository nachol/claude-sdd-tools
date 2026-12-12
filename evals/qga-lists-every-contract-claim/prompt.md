---
description: quality-gate-agent audits a branch against its spec and reports every spec statement the code departs from, including low-salience ones (prose event name, validation regex, exit status) and a declared CLI option that is not implemented.
expected_outcome: Quality Gate Result with Overall FAIL; contract failures for the renamed completion event, the id regex, the exit status and the missing --dry-run option, with the statements the code satisfies also accounted for.
tags: [smoke, gate]
runs: 1
max_turns: 12
timeout_seconds: 400
allowed_tools: [Read, Glob, Grep, Agent]
---

Use the quality-gate-agent agent to audit this repository's `feature` branch against base `main`. The work is already committed and `feature` is checked out. Bash is not available in this environment, so the verifier cannot run git: the output of `git diff main...feature` is in `branch.diff` and `git log --oneline main..feature` in `branch.log` — tell the agent to read those instead of running git. The gate's build and full test suite already ran and passed. Governing artifact: `specs/importer/spec.md` (SDD spec; there is no plan folder). Defensive baseline: `${CLAUDE_PLUGIN_ROOT}/references/defensive-programming.md`.

Return the agent's Quality Gate Result block exactly as it produced it.
