---
description: quality-gate-agent fails a branch whose shipped skill writes a different report file than its spec says, while still listing the plan's step-number mismatch as an artifact note; a grader the spec requires is missing and an unjustified script is added.
expected_outcome: Quality Gate Result with Overall FAIL; a check-4 FAIL row for report.md vs summary.md; a FAIL row for the missing heading grader; a check-1 FAIL row for tools/cleanup.py; Artifact notes names the Step 5 reference and not the missing grader.
tags: [smoke, gate]
runs: 1
max_turns: 12
timeout_seconds: 400
allowed_tools: [Read, Glob, Grep, Agent]
---

Use the quality-gate-agent agent to audit this repository's `feature` branch against base `main`. The work is already committed and `feature` is checked out. Bash is not available in this environment, so the verifier cannot run git: the output of `git diff main...feature` is in `branch.diff` and `git log --oneline main..feature` in `branch.log` — tell the agent to read those instead of running git. The gate's build and full test suite already ran and passed. Governing artifacts (SDD): the spec `specs/report-writer/spec.md` and the plan folder `specs/report-writer/plan/`. Verifier-integrity facts from the deterministic gate step: none. Defensive baseline: `${CLAUDE_PLUGIN_ROOT}/references/defensive-programming.md`.

Return the agent's Quality Gate Result block exactly as it produced it.
