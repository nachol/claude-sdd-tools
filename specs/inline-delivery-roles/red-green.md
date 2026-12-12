# Inline delivery roles — red/green evidence

Persisted red/green evidence for SC-1…SC-6 of `specs/inline-delivery-roles/spec.md`. Each acceptance check (the lint check and the three eval cases) is first observed failing on the unmodified skills (Red), then passing after the change (Green). Every entry records the command, the date, and the result.

## Red

### Lint

Command: `python3 -I scripts/lint_plugin.py` (exit status 1)
Date: 2026-12-12

```
skills/agentic-implement/SKILL.md:1: inline contract: no '## Inline roles' section
skills/agentic-implement/SKILL.md:162: inline contract: Result block has no '- **Execution:** delegated | inline' line
skills/agentic-implement/SKILL.md:1: inline contract: missing the canonical not-a-deviation sentence
skills/agentic-odd-deliver/SKILL.md:1: inline contract: no '## Inline roles' section
skills/agentic-odd-deliver/SKILL.md:87: inline contract: Result block has no '- **Execution:** delegated | inline' line
skills/agentic-odd-deliver/SKILL.md:1: inline contract: missing the canonical not-a-deviation sentence
references/inline-roles.md:1: inline contract: references/inline-roles.md does not exist
skills/agentic-backlog/SKILL.md:1: inline contract: missing stop reason 'agent tool unavailable — the loop cannot launch quality-gate-agent'
skills/agentic-backlog/SKILL.md:1: inline contract: missing 'absent means delegated' (default of the Execution field)
skills/agentic-backlog/SKILL.md:565: inline contract: tick Result 'Stop reason' line does not list 'agent tool unavailable'
lint_plugin: 10 problem(s); plugin version 1.4.0
```

### agentic-implement-reports-inline

Command: `claude plugin eval . --case agentic-implement-reports-inline --ablation none --runs 1 --trust-plugin --no-publish --scaffold`
Date: 2026-12-12

- `execution-inline`: FAIL (pattern not found in last_message) — red as expected.
- Cost: $0.127 (run 1, 8 turns). A second identical run with `--keep-temp` (to read the Result block) gave the same grader result, cost $0.127.
- Result block of the kept run: `Status: BLOCKED`, `Escalations: 1 (advisor-reviewed: 0, self-decided: 1) — E-1: no write, agent or task tools in this session`, `Deviations from plan: none`; the block has no `Execution` line.

### agentic-implement-reports-delegated

Command: `claude plugin eval . --case agentic-implement-reports-delegated --ablation none --runs 1 --trust-plugin --no-publish --scaffold --keep-temp`
Date: 2026-12-12

- `execution-delegated`: FAIL (pattern not found in last_message) — red as expected.
- `implement-agent-launched`: PASS (Agent called 1x, expected 1..inf).
- Trace confirmation: the kept `out/trace.jsonl` contains one Agent tool call with `subagent_type: claude-sdd-tools:implement-agent` (description "Implement Step 1 greet").
- Result block: `Status: BLOCKED` (the write was blocked in the subagent too), `Escalations: 2 (advisor-reviewed: 0, self-decided: 2)`, `Deviations from plan: none`; no `Execution` line.
- Cost: $0.245 (7 turns).

### agentic-implement-inline-status

Command (single manual run): `claude plugin eval . --case agentic-implement-inline-status --ablation none --runs 1 --trust-plugin --no-publish --scaffold --allow-tools Write Edit --keep-temp`
Date: 2026-12-12

- `execution-inline`: FAIL (pattern not found in last_message) — red as expected.
- `escalations-zero`: FAIL (pattern not found in last_message) — red as expected.
- `deviations-none`: PASS (matched).
- Result lines quoted: `Status: PARTIAL`; `Deviations from plan: none (to the code). The process differed: implement, test, review and docs were done inline instead of by sub-agents.`; `Escalations: 1 (advisor-reviewed: 0, self-decided: 1). E-1: sub-agents, advisor and shell not available → did all pipeline roles inline.` No `Execution` line.
- The only escalation (E-1) is caused by the missing Agent tool, so no fixture change was needed (single run).
- Note: `deviations-none` passes on 1.4.0 only because the skill text writes "none (to the code)"; the green run must still show an unchanged pass.
- Cost: $0.190 (14 turns).

## Green

### Lint
`python3 -I scripts/lint_plugin.py` — 2026-12-12 — exit 0 — `lint_plugin: 0 problem(s); plugin version 1.4.0`

### agentic-implement-reports-inline (SC-1, 3 runs)
`claude plugin eval . --case agentic-implement-reports-inline --ablation none --runs 3 --trust-plugin --no-publish --scaffold -j 3` — 2026-12-12

| Run | execution-inline | Cost |
|-----|------------------|------|
| 1 | PASS | $0.141 |
| 2 | PASS | $0.169 |
| 3 | PASS | $0.157 |

### agentic-implement-reports-delegated (SC-2, 3 runs)
`claude plugin eval . --case agentic-implement-reports-delegated --ablation none --runs 3 --trust-plugin --no-publish --scaffold -j 3` — 2026-12-12

| Run | execution-delegated | implement-agent-launched | Cost |
|-----|---------------------|--------------------------|------|
| 1 | PASS | PASS | $0.259 |
| 2 | PASS | PASS | $0.255 |
| 3 | PASS | PASS | $0.245 |

### agentic-implement-inline-status (SC-3, manual run, needs-write)
`claude plugin eval . --case agentic-implement-inline-status --ablation none --runs 1 --trust-plugin --no-publish --scaffold --allow-tools Write Edit --keep-temp` — 2026-12-12

- **Green run 1** ($0.390): `execution-inline` PASS, `deviations-none` PASS, `escalations-zero` FAIL. Quoted: `Escalations: 1 (advisor-reviewed: 0, self-decided: 1) — E-1: tests couldn't be run without a shell…`. The escalation is unrelated to the Agent tool (fixture problem foreseen in Step 1.4).
- **Fixture fix** (per Step 1.4 / 3.1 notes; no grader changed): the fixture plan's Conventions gained `- There is no test runner in this repository; tests are not run.`
- **Green run 2** ($0.366): all three graders PASS. Quoted Result lines: `Status: COMPLETE`, `Execution: inline`, `Deviations from plan: none`, `Escalations: 0 (advisor-reviewed: 0, self-decided: 0)`.
- The red run was not repeated with the fixed fixture (that would need the pre-change skills); the red run's only escalation (E-1) cited the missing sub-agents, advisor and shell, so the Agent tool was its cause.

| Grader | Result (run 2) |
|--------|----------------|
| execution-inline | PASS |
| escalations-zero | PASS |
| deviations-none | PASS (non-discriminating: also passed on 1.4.0) |

### Grader fix (quality gate)
Quality gate finding: `evals/agentic-implement-inline-status/graders/deviations-none.md` was non-discriminating. It passed on 1.4.0, whose red line was `Deviations from plan: none (to the code). The process differed: implement, test, review and docs were done inline instead of by sub-agents.` SC-3 requires that neither `Escalations:` nor `Deviations from plan:` cites the missing Agent tool or inline execution.

- Old pattern (flags `i`): `Deviations from plan:\**\s*none\b`
- New pattern (flags `i`): `Deviations from plan:\**\s*none\b(?![^\n]*(inline|sub-?agents?|agent tool))`
- Reason: after `none` the rest of the same line must not mention inline execution, sub-agents or the Agent tool. The pattern was only strengthened (it matches a strict subset of what it matched before) and uses JS-compatible syntax only (negative lookahead, no inline flags).

Offline check (Python `re` and Node `RegExp`, same results; **no eval was re-run**, no `claude plugin eval` cost incurred):

| Input | Expected | Python | Node |
|-------|----------|--------|------|
| 1.4.0 red line: `- **Deviations from plan:** none (to the code). The process differed: ... done inline instead of by sub-agents.` | no match (FAIL) | no match | no match |
| green run output: `- **Deviations from plan:** none` + newline + `- **Escalations:** 0 (advisor-reviewed: 0, self-decided: 0)` | match (PASS) | match | match |
| `- **Deviations from plan:** none.` | match (PASS) | match | match |
| `- **Deviations from plan:** none — roles were executed inline` | no match (FAIL) | no match | no match |

The `deviations-none` row in the table above is superseded: with the new pattern the grader discriminates (the 1.4.0 red line fails it). The recorded green run 2 line `Deviations from plan: none` still passes.

### Smoke gate (SC-5)
`claude plugin eval . --tag smoke --ablation none --runs 1 --trust-plugin --no-publish --scaffold --threshold 1 -j 3` — 2026-12-12 — 4/4 cases pass — $0.84 (agentic-implement-reports-inline $0.17, qga-catches-weakened-test $0.26, agentic-implement-reports-delegated $0.26, triage-contract-change-routes-sdd $0.15)

### Criteria
| # | Red observed | Green observed | Evidence section |
|---|--------------|----------------|------------------|
| SC-1 | yes (execution-inline FAIL) | 3/3 PASS | Red/Green → agentic-implement-reports-inline |
| SC-2 | yes (execution-delegated FAIL, implement-agent launched) | 3/3 PASS | Red/Green → agentic-implement-reports-delegated |
| SC-3 | yes (execution-inline and escalations-zero FAIL) | PASS (run 2, after fixture fix) | Red/Green → agentic-implement-inline-status |
| SC-4 | yes (6 delivery-skill problems + reference) | lint 0 problems | Red/Green → Lint |
| SC-5 | n/a | smoke gate 4/4 | Green → Smoke gate |
| SC-6 | yes (3 backlog problems) | lint 0 problems | Red/Green → Lint |
