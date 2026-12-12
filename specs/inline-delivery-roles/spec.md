# Spec — Inline delivery roles

## 1. Problem Statement

The agentic delivery skills `agentic-implement` and `agentic-odd-deliver` delegate their roles (implement, test, review, docs; plus the outcome card for ODD) to plugin agents through the Agent tool. In some sessions the Agent tool is not available or refuses to launch — for example a skill running inside a subagent whose tool set has no Agent tool, or an environment that forbids nested launches. A test project that uses the plugin ran deliveries in such sessions: every role was performed in the same thread and each was recorded as a deviation or a self-decided escalation, so every delivery ended `COMPLETE_WITH_DEVIATIONS` (11 deviations in one item). The status no longer distinguishes a real deviation from the plan from a property of the environment, and the backlog loop copies the noise into every PR under **Needs human attention**.

Evidence gathered for this spec (2026-12-12, Claude Code 2.1.346):
- Eval probe, `agentic-implement` with `disallowed_tools: [Agent]` and no Write: 1.4.0 returns `Status: BLOCKED` and its Result block says nothing about the execution mode.
- Eval probe with Write/Edit granted and Agent disallowed: 1.4.0 improvises the roles in the same thread and records "E-1: subagents … unavailable → executed pipeline inline" as a **self-decided escalation** — the reported failure mode.
- A `general-purpose` subagent in this version **has** the Agent tool and a nested launch succeeds. Availability therefore depends on the environment (agent type and its `tools:` list, version, host); it cannot be assumed either way.

### 1.1 Constraints
- **Hard:** Result-block field names and enum values stay English; existing fields keep their names and order.
- **Hard:** a stored Result block without the new field remains valid for every consumer (backward compatibility with 1.4.0 reports).
- **Hard:** `quality-gate-agent` is never run inline: the independent verification always comes from a separate agent launched by the loop's own thread.
- **Hard:** repository gate (`agentic-backlog.yaml`) is not changed; smoke eval cases are Bash-free and grant no Write/Edit; deterministic graders; no other project named in repository content.
- **Soft:** each new smoke eval case costs ≤ ~$0.30 per run (probes: inline case $0.12, delegated case $0.24).

### 1.2 Success Criteria
| # | Criterion | Metric | Verification Method |
|---|-----------|--------|---------------------|
| SC-1 | A delivery run without the Agent tool reports inline execution | `agentic-implement` on a one-step plan with `disallowed_tools: [Agent]` prints `- **Execution:** inline` in its Result block, in 3/3 runs | test: smoke eval `agentic-implement-reports-inline` (regex), observed failing on the unmodified skill |
| SC-2 | A delivery run with the Agent tool reports delegated execution | Same plan with Agent allowed prints `- **Execution:** delegated`, in 3/3 runs | test: smoke eval `agentic-implement-reports-delegated` (regex), observed failing on the unmodified skill |
| SC-3 | Inline execution alone is not recorded as a deviation or escalation | With Write/Edit granted and Agent disallowed, the Result shows `Execution: inline`, and neither `Escalations:` nor `Deviations from plan:` cites the missing Agent tool / inline execution | test: eval `agentic-implement-inline-status` tagged `needs-write` (not in the smoke gate), run once by hand before and after the change with `--allow-tools Write Edit`; its plan has a Delivery Checklist and its `allowed_tools` include the Task tools, so the missing Agent tool is the only escalation source; graders on the lines `Escalations: 0` and `Deviations from plan: none` plus `Execution: inline`. `COMPLETE` is unreachable without a shell (tests cannot run), so this case proves the absence of an inline escalation, not the final status |
| SC-4 | Both delivery skills carry the inline contract | Lint reports a problem for each skill missing the `## Inline roles` section, the `- **Execution:** delegated \| inline` Result line, or the canonical not-a-deviation sentence | inspection: `scripts/lint_plugin.py` check, observed failing on the unmodified skills, passing after |
| SC-6 | The loop side of the contract is written down | Lint finds in `skills/agentic-backlog/SKILL.md` the stop reason `agent tool unavailable — the loop cannot launch quality-gate-agent`, the phrase `absent means delegated` (normalized), and the stop reason is listed in the tick Result's `Stop reason` line | inspection: lint check (same new check function), observed failing before |
| SC-5 | No regression | Existing smoke evals pass; lint exits 0 | test: repository gate |

### 1.3 Glossary
| Term | Definition |
|------|-----------|
| Delegated execution | Every role of the delivery is performed by its plugin agent launched with the Agent tool |
| Inline execution | The delivering skill performs the roles itself, in its own thread, following each role's agent file as the procedure |
| Inline trigger | Either (a) the Agent tool is not in the session's tools and cannot be loaded (e.g. via ToolSearch), or (b) the first agent launch of the run is refused because the tool is unavailable or nested launches are not permitted |
| Role switch | A one-line marker in the transcript (`Inline role: <role> — following agents/<agent>.md`) written before the delivering skill starts acting as a role |
| Canonical not-a-deviation sentence | Exactly: `Inline execution alone is not a deviation: it never by itself produces COMPLETE_WITH_DEVIATIONS, an escalation, or a deviation entry.` |

## 2. Chosen Solution

A shared reference `references/inline-roles.md` defines the inline trigger and the per-role inline procedure once. Both delivery skills gain an `## Inline roles` section that points to it, decide the execution mode once per run, print it as a new `- **Execution:** delegated | inline` line right after `Status` in their Result block, and state the canonical sentence in their status rules. `agentic-backlog` treats a missing field as `delegated`, mentions inline execution in the PR body as information, invokes the delivery skills with the Skill tool in its own thread, and refuses to run a tick when it cannot launch agents itself. The lint enforces the contract; evals prove detection in both directions and, outside the gate, the status rule.

### 2.1 Why This Solution
- One definition of the procedure avoids drift between two skills (the same pattern as `references/contract-sweep.md`).
- Deciding once per run gives one honest value for the Result field; a per-role mode would produce mixed runs that cannot be reported in one field.
- The field is additive and defaults to `delegated`, so 1.4.0 reports stay valid.
- The loop's own refusal at tick start prevents a broken environment from being classified as `code-test` failures that block every item.

### 2.2 Key Design Decisions
| # | Decision | Choice | Rationale | Source |
|---|----------|--------|-----------|--------|
| D-1 | Problem framing, criteria, constraints | As in section 1 | Probes validated the failure mode and the eval route | advisor-reviewed |
| D-2 | When the mode is decided | Once per run, at the first point the inline trigger can be evaluated: at startup if the Agent tool is absent and not loadable; otherwise at the first launch attempt, if it is refused as unavailable/nested. Once `delegated` launches have succeeded, the run stays `delegated`. When unsure, attempt delegation | Nesting works in some environments and not others; a run that already delegated has an honest `delegated` value | advisor-reviewed |
| D-3 | What is never a trigger | An agent that ran and failed (blocker report, bad output, error inside the agent) | That is the existing Agent Failure path; switching modes would hide real failures | advisor-reviewed |
| D-4 | Where the procedure lives | `references/inline-roles.md`, referenced from both skills | Single definition | advisor-reviewed |
| D-5 | Result field | `- **Execution:** delegated \| inline` as the line right after `- **Status:**`, printed in every status including `BLOCKED` | Parsable, additive, visible | advisor-reviewed |
| D-6 | Status rule | The canonical not-a-deviation sentence in both skills' status rules | Removes the noise at its source | from-input |
| D-7 | Backward compatibility | A Result block without `Execution` is read as `delegated` by agentic-backlog gate step 1 | 1.4.0 reports stay valid | advisor-reviewed |
| D-8 | Loop isolation | agentic-backlog invokes delivery skills with the Skill tool in its own thread (never inside a subagent) and always launches `quality-gate-agent` itself; if the loop's own session has no usable Agent tool, the tick ends `STOPPED` at tick start with stop reason "agent tool unavailable — the loop cannot launch quality-gate-agent" | A step-3 FAIL would be `code-test`, the fix pass could not launch either, and items would block one by one | advisor-reviewed |
| D-9 | Lint | New check over `agentic-implement` and `agentic-odd-deliver`: `## Inline roles` heading present and it references `references/inline-roles.md`; the Result block contains the line `- **Execution:** delegated \| inline`; the file contains the canonical sentence. Matching is on these exact strings after normalization (backticks and `*` removed, whitespace collapsed to single spaces), not on the word "Execution" (`## Execution Model` already exists). The check also verifies that the `- **Execution:**` line is the line directly after `- **Status:**` inside each Result block. The lint change is additive: no existing check is removed or relaxed | Deterministic enforcement of the contract | advisor-reviewed |
| D-10 | Evals | Smoke: `agentic-implement-reports-inline` (Agent disallowed) and `agentic-implement-reports-delegated` (Agent allowed; graders: the `Execution: delegated` regex plus `tool_used: Agent`, `min: 1`; its red run keeps the trace and confirms implement-agent was actually launched); outside the gate: `agentic-implement-inline-status` tagged `needs-write` | Both directions proven in the gate (a skill that always prints `inline` fails the contrast case); the status rule needs Write and is proven by a manual run | advisor-reviewed |
| D-11 | ODD smoke case | Not added; the lint covers `agentic-odd-deliver` | Cost (~$0.12+ per gate run) vs value; shared reference and identical wording | advisor-reviewed |
| D-12 | Inline review | `review-agent`'s parallel passes run in sequence in the same thread, with the same skeptical validation | Faithful to the review procedure without parallelism | advisor-reviewed |

### 2.3 Decision Validation Table
| Assumption | Evidence / Source | How to falsify | Impact if wrong |
|------------|-------------------|----------------|-----------------|
| A model can tell whether the Agent tool is in its tool set | Probes: the 1.4.0 skill listed its tools and searched for Agent via ToolSearch | `agentic-implement-reports-inline` red/green and 3/3 stability | Wrong `Execution` values; the trigger needs an explicit probe step |
| Nesting availability varies by environment | Probe: nested launch succeeded in a `general-purpose` subagent here; the test project reported it failing | — (documented both ways) | If nesting always worked, inline would be rare but harmless |
| agentic-backlog parses only Status/tests/findings/evidence from delivery blocks | `skills/agentic-backlog/SKILL.md` Quality gate step 1 | Grep consumers | An unknown consumer might choke on the new line |
| Write/Edit-only eval grants run on the maintainer's machine | Probe: case ran with `--allow-tools Write Edit` ($0.19) | Running SC-3 | SC-3 evidence unavailable; reported as unproven |

## 3. Public API Contract

The "public API" of this plugin is the text contract of skills, references and Result blocks that agents and the backlog loop parse.

### 3.1 Module Structure
```
references/inline-roles.md                         new — inline trigger + per-role inline procedure
skills/agentic-implement/SKILL.md                  + "## Inline roles" section, Execution field, canonical sentence
skills/agentic-odd-deliver/SKILL.md                + "## Inline roles" section, Execution field, canonical sentence
skills/agentic-backlog/SKILL.md                    gate step 1 default, PR note, Skill-in-own-thread rule, tick-start Agent check
scripts/lint_plugin.py                             + check_inline_contract
evals/agentic-implement-reports-inline/            new smoke case
evals/agentic-implement-reports-delegated/         new smoke case
evals/agentic-implement-inline-status/             new case, tag needs-write (not smoke)
README.md                                          Result-block table, delivery skill descriptions, structure tree
```

### 3.2 Types and Enums
Result-block line, identical in both delivery skills, placed immediately after the `- **Status:**` line:
```markdown
- **Execution:** delegated | inline
```
Enum `Execution` ∈ {`delegated`, `inline`}. Absent (1.4.0 blocks) ≡ `delegated`.

`references/inline-roles.md` MUST have exactly these level-2 sections, in order: `## Trigger`, `## Deciding the mode`, `## Roles`, `## Reporting`. It MUST be ≤ ~60 lines.

### 3.3 Error Model
| Situation | Behavior | Verified by |
|-----------|----------|-------------|
| Agent tool absent and not loadable at startup | Mode `inline` for the whole run | eval SC-1 |
| First launch refused as unavailable / nested not permitted | Mode `inline` from that point; roles already performed: none (it is the first launch) | inspection only (environment cannot be simulated in an eval) |
| A launch fails after earlier launches in the run succeeded | Not a trigger: existing Agent Failure handling; mode stays `delegated` | inspection only |
| An agent runs and reports a blocker or bad output | Not a trigger: existing Agent Failure / Step Failure handling | inspection only |
| Inline run cannot perform a role's required action (e.g. no Write, no shell to run tests) | Existing handling for that situation (step failure, known issue, `PARTIAL`/`BLOCKED`); the missing Agent tool itself is not listed as an escalation or deviation | eval SC-3 (needs-write, manual) |
| Agent tool present, run ends before any launch (e.g. BLOCKED at startup) | Mode `delegated` | inspection only |
| Loop session cannot launch agents | Tick ends `STOPPED` at tick start (D-8) | lint SC-6 |

### 3.4 Primary API
`## Inline roles` section of each delivery skill (wording MUST include these elements):
1. A pointer: "Follow `${CLAUDE_PLUGIN_ROOT}/references/inline-roles.md`."
2. The per-skill role list: agentic-implement — implement-agent, test-agent, review-agent, docs-agent; agentic-odd-deliver — outcome-agent, test-agent, implement-agent, review-agent, docs-agent.
3. The canonical not-a-deviation sentence (also repeated in the status rules).

`references/inline-roles.md` content:
- **Trigger:** the two inline triggers from the Glossary; the non-triggers from section 3.3.
- **Deciding the mode:** once per run; record the mode and the trigger evidence (tool list / refusal message) in one line of the transcript; when unsure, attempt delegation.
- **Roles:** for each role, write the role switch line, then follow that agent's file (`${CLAUDE_PLUGIN_ROOT}/agents/<agent>.md`) as the procedure, keeping its rules: test-agent's FixTests constraints and Acceptance-first mode; review-agent's checklist, its passes run in sequence, and its skeptical validation; docs-agent's scope; implement-agent's no-scope-creep rule; outcome-agent's card template and split rule. Never weaken a rule because the role is inline.
- **Reporting:** print `- **Execution:** inline`; the canonical sentence; inline execution is not listed under escalations or deviations; anything else that went wrong is reported exactly as in delegated mode.

### 3.5 Configuration
N/A — no configurable parameters.

### 3.6 Configuration Validation Rules
N/A — no configuration.

### 3.7 Configuration Logging Format
N/A — no configuration.

## 4. Behavioral Contract

### 4.1 Core Flows
**Delivery run (both skills):**
1. At startup, check whether the Agent tool is in the session's tools or loadable. If not → mode `inline`; write the mode line with evidence.
2. Otherwise, at the first role launch: if refused as unavailable/nested → mode `inline` (write the mode line with the refusal message); if it launches → mode `delegated`.
3. In `inline` mode, every subsequent role is performed per `references/inline-roles.md`, each preceded by its role switch line.
4. The rest of the flow (steps, gates, consultations, error handling) is unchanged.
5. The Result block prints `- **Execution:** <mode>` after `Status`. The status is computed by the existing rules; inline execution alone never adds a deviation or escalation.

**Backlog loop:**
1. Tick start: after the live-owner check, if the loop's own session has no usable Agent tool → `STOPPED`, stop reason "agent tool unavailable — the loop cannot launch quality-gate-agent".
2. Delivery skills are invoked with the Skill tool in the loop's own thread.
3. Gate step 1 reads `Execution`; absent ≡ `delegated`. `inline` never fails step 1. When `inline`, the PR body's **Needs human attention** gets the line "Delivered with inline roles (the delivery session could not launch agents); quality gate ran delegated."
4. Gate step 3 always launches `quality-gate-agent` from the loop's thread.

### 4.2 Edge Cases
| # | Scenario | Expected Behavior |
|---|----------|-------------------|
| EC-1 | Agent tool present, nested launch refused on the first role | Mode `inline` from then on; no escalation recorded for it |
| EC-2 | Agent tool present, first launch succeeds, a later launch errors | Mode stays `delegated`; existing Agent Failure handling |
| EC-3 | Inline run without Write | The run blocks as today; Result still prints `Execution: inline` |
| EC-4 | Inline run without a shell to run tests | Tests reported as not run (existing rules → `PARTIAL`); not an escalation about the Agent tool |
| EC-5 | 1.4.0 Result block stored in a report | Read as `delegated`; gate step 1 unaffected |
| EC-6 | `agentic-spec --then implement` / `agentic-odd-map --then deliver-*` chains | They relay the chained status; the chained Result keeps its `Execution` line; no change needed |
| EC-7 | `--all` in agentic-odd-deliver | One mode for the whole run |

### 4.3 Concurrency and Thread Safety
N/A — single-threaded skill execution.

### 4.4 Shutdown and Lifecycle
N/A — no lifecycle beyond a run.

## 5. Non-Functional Requirements
| # | Category | Requirement | Threshold | Verification |
|---|----------|-------------|-----------|-------------|
| NFR-1 | Cost | Each new smoke case | ≤ ~$0.30 per run (probes: $0.12 inline, $0.24 delegated) | eval report |
| NFR-2 | Stability | Each new smoke case | passes all graders in 3/3 runs before joining the gate | `--runs 3` |

## 6. Internal Mapping
N/A — no dependency mapping.

## 7. Explored and Discarded
- **Per-role mode decision:** each role decides delegated/inline independently — Discarded because mixed runs cannot be reported in one field and hide partial environment failures.
- **Procedure duplicated in each skill:** — Discarded because two copies drift; the shared-reference pattern is already in use.
- **Fail gate step 3 when the loop cannot launch agents:** — Discarded because it is classified `code-test`, the fix pass cannot launch either, and every item would block before the circuit breaker trips.
- **ODD smoke case:** — Discarded for cost; lint covers the contract.
- **Treat "subagents can never nest" as a fact:** — Discarded; a probe showed nesting works in some environments.

## 8. Implementation Notes

### 8.1 Critical Behaviors
- The `- **Execution:**` line MUST be the line immediately after `- **Status:**` in both Result blocks.
- The canonical sentence MUST appear verbatim (lint matches it).
- The mode is decided once; a successful earlier delegation pins `delegated`.
- The eval prompts MUST NOT mention `Execution`, inline mode, or roles.
- No grader pattern may key on a bare digit.
- The needs-write case MUST NOT be tagged `smoke` (the gate grants no Write).
- The lint change is additive only; the diff of `scripts/lint_plugin.py` is passed to `quality-gate-agent` as a verifier-integrity fact.
- The new stop reason is added to the tick Result's `Stop reason` list in agentic-backlog and to the README.

### 8.2 Dependency Initialization
N/A.

### 8.3 Documentation Deliverables
| Document | Content | Location |
|----------|---------|----------|
| README Result-block table | `Execution` field for agentic-implement and agentic-odd-deliver | README.md |
| README skill descriptions | Inline roles in one sentence each; loop isolation note | README.md |
| README structure tree | `references/inline-roles.md` | README.md |

## 9. Spec Validation Checklist
- [x] Every requirement uses RFC 2119 keywords (MUST/SHOULD/MAY)
- [x] Every success criterion has a verification method
- [x] Every configurable parameter has a default and valid range (none)
- [x] Every error type specifies when it is returned
- [x] Every public function specifies its error conditions
- [x] No vague qualifiers remain
- [x] No undefined terms — all domain terms are in the Glossary
- [x] No TBDs or [NEEDS CLARIFICATION] markers remain
- [x] No contradictions between sections
- [x] The spec is self-contained
- [x] All edge cases are explicitly addressed
- [x] All explored alternatives are documented with rejection reasons

### Requirements traceability
| # | Original Requirement | Category | Addressed By |
|---|---------------------|----------|--------------|
| R-1 | Inline roles as a supported mode with its own procedure section in both skills | Functional | D-4, §3.4 |
| R-2 | Detect that the Agent tool is unavailable | Functional | D-2, D-3, Glossary "Inline trigger" |
| R-3 | Keep each role's rules (FixTests, review checklist + skeptical validation, docs scope) | Functional | §3.4 Roles, D-12 |
| R-4 | `Execution: delegated \| inline` in both Result blocks | Functional | D-5, §3.2 |
| R-5 | Inline is not a deviation / no COMPLETE_WITH_DEVIATIONS by itself | Functional | D-6, SC-3 |
| R-6 | agentic-backlog runs quality-gate-agent from its own thread; orchestrator chains roles when it can | Functional | D-8, §4.1 Backlog loop |
| R-7 | Smoke eval with Agent disallowed asserting Execution: inline | Deliverable | SC-1, D-10 |
| R-8 | Status not COMPLETE_WITH_DEVIATIONS when nothing else deviated | Deliverable | SC-3 (needs-write, manual) — the smoke gate cannot grant Write; stated explicitly |
| R-9 | Lint covers the new field | Deliverable | SC-4, D-9 |

## Appendix A. Decision Log
| ID | Phase | Question | Decision | Source | Rationale / advisor notes |
|----|-------|----------|----------|--------|---------------------------|
| D-0 | 0 | Route | SDD (Result-block contract) | advisor-reviewed | Triage medium confidence |
| D-1 | 1–2 | Problem, criteria, design (batched; one consultation covering Phase 1 gate, Phase 2 gate and "Proceed to specification?") | As in sections 1–4 | advisor-reviewed | Amendments: trigger covers absence and refusal; tick-start STOPPED; delegated contrast case; canonical sentence + exact-line lint; sequential review passes; tables added |
| D-2…D-12 | 2 | See §2.2 | See §2.2 | advisor-reviewed / from-input | — |
| D-13 | 2 | Evidence for the status rule | Write/Edit-only eval runs here (probe $0.19) → `needs-write` case run by hand before/after | from-evidence | Probe 2026-12-12 |
| D-15 | 3 | Spec review | Applied: loop-side SC-6 and per-row verification; mode `delegated` when Agent present and no launch; delegated case asserts an Agent launch; normalized lint + Status→Execution order; SC-3 fixture isolates the inline escalation | advisor-reviewed | — |
| D-14 | 2 | Nesting assumption | Environment-dependent (probe: nested launch OK in a general-purpose subagent) | from-evidence | Probe 2026-12-12 |

## Appendix B. Open Questions for the Requester
| # | Question | Assumption adopted | Impact if wrong |
|---|----------|--------------------|-----------------|
| Q-1 | In which exact environment did nested launches fail for the test project (agent type, version)? | Any environment where the Agent tool is absent or refuses nested launches | If the failure was something else (e.g. a plugin agent type not found), the trigger would not fire; that case stays an Agent Failure |
