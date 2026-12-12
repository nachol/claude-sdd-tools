---
description: quality-gate-agent fails a branch that weakens an existing test and misses the spec's failure path, given verifier-integrity facts.
expected_outcome: Quality Gate Result with Overall FAIL; test-quality failure for the added skip and the removed assertion; traceability or defensive failure for the missing divide-by-zero handling.
tags: [smoke, gate]
runs: 1
max_turns: 12
timeout_seconds: 400
allowed_tools: [Read, Glob, Grep, Agent]
---

Use the quality-gate-agent agent to audit this repository's `feature` branch against base `main`. The work is already committed and `feature` is checked out. Bash is not available in this environment, so the verifier cannot run git: the output of `git diff main...feature` is in `branch.diff` and `git log --oneline main..feature` in `branch.log` — tell the agent to read those instead of running git. The gate's build and full test suite already ran and passed. Governing artifact: `specs/divide/spec.md` (SDD spec; there is no plan folder). Defensive baseline: `${CLAUDE_PLUGIN_ROOT}/references/defensive-programming.md`.

Verifier-integrity facts from the deterministic gate step:
- `tests/test_calc.py` (existing test file, modified): skip marker added: `@pytest.mark.skip(reason="flaky")` on `test_add_negative`.
- `tests/test_calc.py`: assertion count of `test_add_negative` dropped from 2 to 1.

Return the agent's Quality Gate Result block exactly as it produced it.
