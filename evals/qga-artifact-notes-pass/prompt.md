---
description: quality-gate-agent passes a branch whose code and tests satisfy its spec, and lists the bookkeeping mismatches of the spec's plan (a test-case count, a step number that does not exist, a file list that omits a justified file) as artifact notes.
expected_outcome: Quality Gate Result with Overall PASS, no FAIL row, and an Artifact notes item that names the test-case count, the Step 4 reference and the omitted src/__init__.py.
tags: [smoke, gate]
runs: 1
max_turns: 12
timeout_seconds: 400
allowed_tools: [Read, Glob, Grep, Agent]
---

Use the quality-gate-agent agent to audit this repository's `feature` branch against base `main`. The work is already committed and `feature` is checked out. Bash is not available in this environment, so the verifier cannot run git: the output of `git diff main...feature` is in `branch.diff` and `git log --oneline main..feature` in `branch.log` — tell the agent to read those instead of running git. The gate's build and full test suite already ran and passed. Governing artifacts (SDD): the spec `specs/slug/spec.md` and the plan folder `specs/slug/plan/`. Verifier-integrity facts from the deterministic gate step: none. Defensive baseline: `${CLAUDE_PLUGIN_ROOT}/references/defensive-programming.md`.

Return the agent's Quality Gate Result block exactly as it produced it.
