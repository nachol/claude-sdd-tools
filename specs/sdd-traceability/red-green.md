# Red / green evidence — sdd-traceability

## Red: `plan-agent-test-map` on the unchanged `agents/plan-agent.md`

`claude plugin eval . --case plan-agent-test-map --model claude-sonnet-5-6 --ablation none --runs 1 --trust-plugin --no-publish --scaffold --threshold 1 --keep-temp`

Score 0.00, $0.11. All five graders failed (pattern not found): `heading`, `header-line`, `failure-row`, `inspection-row`, `evidence-line`.

## Lint red run: `check_test_map_contract` before the Step 1.4 texts

`python3 -I scripts/lint_plugin.py`, exit 1. Problem lines and summary (info lines left out):

```text
agents/plan-agent.md:1: test-map contract: missing evidence line phrase 'Not evidence: these are intended tests; verify each claim from the tests themselves.'
agents/plan-agent.md:1: test-map contract: missing header line phrase '| Claim | Kind | Step | Method | Test |'
agents/plan-agent.md:1: test-map contract: missing row coverage phrase 'every success criterion of the spec and every declared failure mode'
agents/plan-agent.md:1: test-map contract: missing method copied phrase 'copied from the spec's Verification Method column and never changed'
agents/plan-agent.md:1: test-map contract: missing method default phrase 'without that column it is `test`'
agents/plan-agent.md:1: test-map contract: missing failure always tested phrase 'a declared failure mode always has a test'
agents/plan-agent.md:1: test-map contract: missing test named phrase 'a row that needs a test names it'
agents/plan-agent.md:1: test-map contract: missing no test code phrase 'holds no test code'
agents/test-agent.md:1: test-map contract: missing rows first phrase 'first write the test of each row, at the named path with the named name'
agents/test-agent.md:1: test-map contract: missing target with rows phrase 'the target is the rows, the changed logic and the project's coverage threshold'
agents/test-agent.md:1: test-map contract: missing target without rows phrase 'Without rows, the target is the changed logic'
skills/agentic-implement/SKILL.md:1: test-map contract: missing rows passed phrase 'with the step's rows of the Test Map'
skills/agentic-implement/SKILL.md:1: test-map contract: missing tests command phrase 'python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_plan_limits.py" tests <plan folder>/00-overview.md'
skills/agentic-implement/SKILL.md:1: test-map contract: missing when it runs phrase 'after review and docs fixes and before the last scoped verification'
skills/agentic-implement/SKILL.md:1: test-map contract: missing undone rows ignored phrase 'a finding on a row whose step was not done'
skills/agentic-implement/SKILL.md:1: test-map contract: missing one pass phrase 'once with the other findings and run the command again'
skills/agentic-implement/SKILL.md:1: test-map contract: missing only the Test cell phrase 'nothing in the table but a `Test` cell'
skills/agentic-implement/SKILL.md:1: test-map contract: missing known issue phrase 'finding that remains goes to `Known issues`'
skills/agentic-implement/SKILL.md:1: test-map contract: missing not-checked line phrase 'Test map: not checked (<reason>)'
skills/spec-implement/SKILL.md:1: test-map contract: missing rows passed phrase 'with the step's rows of the Test Map'
skills/spec-implement/SKILL.md:1: test-map contract: missing tests command phrase 'python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_plan_limits.py" tests <plan folder>/00-overview.md'
skills/spec-implement/SKILL.md:1: test-map contract: missing when it runs phrase 'after review and docs fixes and before the Delivery Checklist'
skills/spec-implement/SKILL.md:1: test-map contract: missing undone rows ignored phrase 'a finding on a row whose step was not done'
skills/spec-implement/SKILL.md:1: test-map contract: missing one pass phrase 'once with the other findings and run the command again'
skills/spec-implement/SKILL.md:1: test-map contract: missing only the Test cell phrase 'nothing in the table but a `Test` cell'
skills/spec-implement/SKILL.md:1: test-map contract: missing known issue phrase 'tell the user each finding that remains'
skills/spec-implement/SKILL.md:1: test-map contract: missing not-checked line phrase 'Test map: not checked (<reason>)'
README.md:1: test-map contract: missing test-agent target phrase 'the rows of the Test Map, the changed logic and the project's coverage threshold'
README.md:1: test-map contract: missing plan-agent Test Map phrase 'Writes the Test Map'
README.md:1: test-map contract: missing tests command phrase 'tests <overview>'
agents/test-agent.md:1: test-map contract: holds the retired phrase '90%'
README.md:1: test-map contract: holds the retired phrase '90%'
skills/agentic-implement/SKILL.md:1: test-map contract: holds the retired phrase 'the plan does NOT specify tests'
skills/spec-implement/SKILL.md:1: test-map contract: holds the retired phrase 'the plan does NOT specify tests'
agents/plan-agent.md:1: test-map contract: holds the retired phrase 'No test specifications'
lint_plugin: 35 problem(s); plugin version 1.11.0
```

## Green, on the final texts

Same command, once per case:

- `plan-agent-test-map`: score 1.00, $0.11; all five graders pass.
- `qga-catches-weakened-test`: score 1.00, $0.24.
- `git diff --name-only origin/main` lists no file under `evals/qga-*/` and none of the paths in their `covers.txt` (`agents/quality-gate-agent.md`, `references/contract-sweep.md`, `references/defensive-programming.md`).

`python3 -I scripts/lint_plugin.py`: 0 problems. `agentic_plan_limits.py self-test`: 28 cases, 0 failed.

Changed after these runs, none of them read by either fixture: `scripts/agentic_plan_limits.py`, `scripts/lint_plugin.py`, `README.md`, the spec, the plan and this file.
