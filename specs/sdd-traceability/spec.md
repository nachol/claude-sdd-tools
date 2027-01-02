# Spec — Name the test of every criterion and failure mode before implementation

## 1. Problem Statement
The quality gate fails an SDD unit when a success criterion or a declared failure mode has no test. Nothing gives `test-agent` that list: the plan names no tests and `test-agent` decides from the code. The gap is found by the most expensive check and paid with a fix pass. ODD has no gap, because the card names a test per criterion. `test-agent` also aims at 90% coverage, which no check asks for.

### 1.1 Constraints
- **Hard:** `agents/quality-gate-agent.md` and every file a `qga-*` case covers MUST NOT change.
- **Hard:** `skills/agentic-backlog/SKILL.md` is at its size ceiling and MUST NOT change.
- **Soft:** no new file under `scripts/`, and no change to `references/backlog-quality-gate.md` or `references/inline-roles.md` (each widens the gate's eval run).

### 1.2 Success Criteria
| # | Criterion | Metric | Verification Method |
|---|-----------|--------|---------------------|
| SC-1 | The check catches a missing named test, accepts a test that existed before the unit, asks nothing of an inspection row, rejects a failure row without a test | `agentic_plan_limits.py self-test` exits 0 with these cases | Test |
| SC-2 | The `qga-*` cases pass unchanged | `quality-gate-agent` never names `Test Map` (lint, self-tested), and one run of `qga-catches-weakened-test` passes after the last change to a file its fixture reads | Test |
| SC-3 | `plan-agent` writes the Test Map | eval case `plan-agent-test-map` fails before the change and passes after it | Test |
| SC-4 | The rules of §4.1 are in the shipped files and no 90% target remains | new lint check `check_test_map_contract`, self-tested, exits 0 (§8.4) | Test |
| SC-5 | `check` accepts a well-formed overview with the table | self-test case `map-check-accepts` | Test |

Evidence for SC-2 and SC-3 (both runs of the case, the qga run, and that no file in a `qga-*` `covers.txt` is in the diff) is recorded in `specs/sdd-traceability/red-green.md`.

### 1.3 Glossary
| Term | Definition |
|------|-----------|
| Test Map | The `## Test Map` section of `00-overview.md`: the traceability table of the item |
| Claim | A success criterion of the spec or a declared failure mode of the exposed contract |

## 2. Chosen Solution
`plan-agent` writes the Test Map. The implement skills give `test-agent` the rows of each step and, before they finish, run a `tests` subcommand of the existing plan checker.

### 2.1 Why This Solution
The checker already parses plan markdown and is declared as exercised by no eval case. A new script would force the full eval run.

### 2.2 Key Design Decisions
| # | Decision | Choice | Rationale | Source |
|---|----------|--------|-----------|--------|
| D-1 | Check location | `tests` subcommand of `scripts/agentic_plan_limits.py` | no new file, no new import | advisor-reviewed |
| D-2 | Gate evidence | The table has no status or result column and opens with a fixed `Not evidence` line; `quality-gate-agent` never names it | resolves "the gate reads the plan folder" without touching gate files | advisor-reviewed |
| D-3 | Test cell | `` `path` › `name` `` | the ODD card format | advisor-reviewed |
| D-4 | Who needs a test | `failure` rows, and every `criterion` row except one whose Method has `inspection`, `analysis` or `demonstration` and neither `test` nor `tests` | Method stays a verbatim copy | advisor-reviewed |
| D-5 | Section name | `Test Map` | `Traceability` is already a check name of the gate agent | advisor-reviewed |
| D-6 | Missing test | one `test-agent` pass, one re-check, then a known issue | bounded | advisor-reviewed |

### 2.3 Decision Validation Table
| Assumption | Evidence / Source | How to falsify | Impact if wrong |
|------------|-------------------|----------------|-----------------|
| A plan without the table behaves as before | the delivery acts only when the heading exists | `agentic-implement-*` and `*-scoped-verification*` cases | existing plans break |
| A whole-word text match finds a test in any language | test names are literal text in their file | a framework that generates names | false `test not found`, reported as a known issue |

## 3. Public API Contract

### 3.1 Module Structure
Changed: `agents/plan-agent.md`, `agents/test-agent.md`, `skills/agentic-implement/SKILL.md`, `skills/spec-implement/SKILL.md`, `scripts/agentic_plan_limits.py`, `scripts/lint_plugin.py`, `README.md`, `CLAUDE.md`. New: `evals/plan-agent-test-map/`.

### 3.2 Types and Enums
The section, exactly:

```markdown
## Test Map

Not evidence: these are intended tests; verify each claim from the tests themselves.

| Claim | Kind | Step | Method | Test |
|-------|------|------|--------|------|
| SC-1: stock is reserved | criterion | 1.1 | Test | `tests/test_stock.py` › `test_reserve` |
| SC-2: guide names the limit | criterion | 1.2 | Inspection | - |
| QuotaExceeded: over quota | failure | 1.1 | test | `tests/test_stock.py` › `test_over_quota` |
```

- `Kind` MUST be `criterion` or `failure`.
- A `criterion` row needs no test only when its `Method` has one of the words `inspection`, `analysis`, `demonstration` and neither `test` nor `tests` (any case). Every other row needs one, an unknown method included.
- The script ignores the `Test` cell of a row that needs no test; the plan writes `-` there.

### 3.3 Error Model
Both commands print `<file>:<line>: <message>` on stdout. Without a `## Test Map` line, `check` reports nothing about it and `tests` prints `no test map`, exit 0.

`check <file>...` (existing) also reports, for a file with the section, the **format findings**:

| Finding | Self-test case |
|---------|----------------|
| no `Not evidence` line | `map-no-evidence-line` |
| no header line as in §3.2 | `map-header` |
| header but no rows | `map-no-rows` |
| a row without 5 cells | `map-cells` |
| a kind other than `criterion` or `failure` | `map-kind` |
| a row that needs a test and names none as `` `path` › `name` `` (a failure row included), or holds other text beside such names | `map-no-test` |
| the `tests` command reports the format findings too | `tests-format` |

`tests <overview>`, run from the repository root, reports the format findings and, for each row that needs a test:

| Outcome | Self-test case |
|---------|----------------|
| a test that existed before the unit is accepted (exit 0) | `tests-existing` |
| an inspection row asks for nothing | `tests-inspection` |
| file not found | `tests-no-file` |
| name not found in the file | `tests-no-name` |
| path that resolves outside the working directory | `tests-outside` |
| no `## Test Map` line | `tests-no-map` |

Exit 0 without findings, 3 with any, 4 when a file cannot be read, 2 on a usage error (case `usage-error`, extended to `tests`). A named test file that cannot be opened is `test file not found`; only the checked file itself gives 4.

A test **exists** when `path` is a regular file inside the working directory and its text holds `name` with no word character directly before or after it. Git state is not read.

### 3.4 – 3.7
N/A — no configuration.

## 4. Behavioral Contract

### 4.1 Core Flows
1. `plan-agent` adds the Test Map to `00-overview.md`: one row or more for every success criterion of the spec and every declared failure mode of the exposed contract, with the delivering step. `Method` of a criterion is copied from the spec's Verification Method column and never changed; without that column it is `test`. A row that needs a test names it, new or already in the repository. A declared failure mode always has a test. The plan still holds no test code and no test phase.
2. `agentic-implement` and `/implement` give `test-agent` the rows of its step.
3. `test-agent` writes the rows' tests first, at the named path with the named name. Its target is the rows, the changed logic, and the project's coverage threshold when one is configured. Without rows (ODD, a fix pass, a direct launch) the target is the changed logic and that threshold.
4. When the overview has the section, the skill runs the `tests` command after review and docs fixes and before its final verification. It ignores a finding on a row whose step was not done. On exit 3 with any other finding it launches `test-agent` once with the other findings and runs the command again. It changes nothing in the table but a `Test` cell. A finding that remains is a known issue (`/implement`: told to the user). Any other non-zero exit is reported as `Test map: not checked (<reason>)`.
5. `plan-agent` runs `check` on what it wrote, as today; a Test Map finding is fixed the same way.
6. With no claim at all, `plan-agent` leaves the section out. `Claim` starts with the criterion's id or the declared error name; `path` is repository-relative and `name` is literal.
7. `test-agent` keeps a named test that already exists, never adds a second one with that name, and writes none for a `-` row.

### 4.2 Edge Cases
| # | Scenario | Expected Behavior |
|---|----------|-------------------|
| EC-1 | Plan without the section | no command runs; behaviour as before |
| EC-2 | Named test existed before the unit | accepted |
| EC-3 | Test found but skipped or empty | accepted by the script; the gate reads the tests |

## 5. Non-Functional Requirements
N/A — no performance or security surface beyond reading repository files.

## 6. Internal Mapping
N/A.

## 7. Explored and Discarded
- **New script** — forces the full eval run.
- **Exclusion sentence in the gate's step 3** — widens the gate's eval run; the fixed line in the section does it.
- **Table in its own file** — the item places it in the overview.

## 8. Implementation Notes

### 8.1 Critical Behaviors
- The self-test case names are pinned by lint (`PC_CASES`); new cases MUST be added there.
- Intended reversals: "No test specifications" in `plan-agent` and "the plan does NOT specify tests" in both implement skills. No lint pin holds either sentence today; new pins hold the replacements.

### 8.2 Dependency Initialization
N/A.

Grader sweep: the cases declaring the changed files use plans or inputs with no Test Map, and their graders match Result lines that a plan without the table does not change. `plan-agent-names-lint-pin` and `plan-agent-text-file-rules` ask for one step only. A new case folder selects a subset, not the full suite.

### 8.3 Documentation Deliverables
| Document | Content | Location |
|----------|---------|----------|
| README | `test-agent` target, `plan-agent` section (replaces "Never includes test specifications"), checker `tests` command | README.md, not "What's new" |
| CLAUDE.md | the new lint contract in the lint description | CLAUDE.md |

### 8.4 Lint check
`check_test_map_contract` in `scripts/lint_plugin.py`, its own tuple (not `PC_PINS`): one pinned phrase per rule of §4.1 in each file that carries it; negative pins for `90%` in `agents/test-agent.md` and README, for "the plan does NOT specify tests" in both implement skills, for "No test specifications" in `agents/plan-agent.md`, and for `Test Map` in `agents/quality-gate-agent.md`.

### 8.5 Eval case `plan-agent-test-map`
Smoke, modelled on `plan-agent-text-file-rules` (same frontmatter keys; `covers.txt`: `agents/plan-agent.md`, `references/defensive-programming.md`). Fixture: a tiny spec with one `Test` criterion, one `Inspection` criterion and one declared failure mode. Prompt: reply with the whole `00-overview.md`, write nothing, and neither the prompt body nor the fixture names the table. Regex graders: the heading, the `Not evidence` line, the header line, a `failure` row with a `path › name` cell, an `Inspection` row whose last cell is `-`. It is run red before `agents/plan-agent.md` changes.

## 9. Spec Validation Checklist
All items checked; §3.4–3.7, §5 and §6 are N/A.

## Appendix A. Decision Log
D-1 to D-6 in §2.2. The Phase 1, Phase 2 and spec-review consultations were batched in two advisor calls.

## Appendix B. Open Questions for the Requester
1. An `Inspection` criterion names no test (item), while the gate's check 1 asks a test per criterion. Assumption: the gate is out of scope. If wrong, such a unit fails the gate as it does today.
2. The item says the gate never receives the table as evidence, but the gate reads the plan folder. Assumption: a table without results, marked `Not evidence`, satisfies it.
