# Outcome Map — Lean review launches

**Slug:** P380-lean-launches-2   **Created:** 2026-12-29   **Last refined:** 2026-12-30

## 1. Goal

### 1.1 Problem

The review coordinator copies fixed material into six worker prompts and launches workers with a broader tool surface than read-only review requires.

### 1.2 North-star Outcome

All six passes read their assigned reference material instead of receiving copied checklist text, launched workers are restricted to read-only tools, and review checks and report format are unchanged.

| # | Success Criterion | Metric | Verification Method |
|---|-------------------|--------|---------------------|
| SC-1 | Review material is preserved | All checks, examples, language and defensive extensions retained with their pass assignments; every reader of the moved sections still resolves | inspection: deterministic comparison against `origin/main` |
| SC-2 | Prompts refer to material instead of copying it | Six launch arguments carry reference paths, target files, languages and applicable contract references | test: eval case that prints the launch arguments without launching |
| SC-3 | Launched workers are read-only; no generic fallback | Every launched worker is a plugin agent declaring `tools: Read, Grep, Glob`; when it cannot be launched, the coordinator runs that pass itself from the same reference and states it outside the pinned report format | test: lint on the frontmatter; eval case on the unavailable-worker path |
| SC-4 | Reports remain compatible | Report format and skeptical validation unchanged | inspection and existing review eval cases |

### 1.3 Assumptions

| # | Assumption | Status | Evidence / Accepted risk |
|---|------------|--------|--------------------------|
| A-1 | A sub-agent can launch a plugin agent with declared tools | validated | A probe from `review-agent` launched a plugin agent and a general agent; both replied |
| A-2 | A plugin agent body can name a reference file by absolute path | validated | A probe showed `${CLAUDE_PLUGIN_ROOT}` resolved inside an agent body |
| A-3 | No lint check pins checklist text today | validated | Search of `scripts/lint_plugin.py` found none |

## 2. Framing

### 2.1 Constraints

- **Hard:** preserve every existing check and the report format.
- **Hard:** keep all six passes, including both distinct checks numbered 14.
- **Hard:** launched workers are restricted to Read, Grep, Glob, declared in frontmatter and pinned by lint (not verified at runtime); no general-purpose fallback.
- **Hard:** a pass whose worker cannot be launched or returns `BLOCKED` is run inline per pass; the run-wide trigger of `references/inline-roles.md` is cited by reference, without restating it.
- **Hard:** no private usage data or environment identifiers in repository artifacts.

### 2.2 Non-Functional Requirements

No quantitative savings threshold specified; before/after usage reporting is a human follow-up, not a delivery condition.

### 2.3 Glossary

| Term | Definition |
|------|------------|
| Restricted worker | Tool access limited by the agent's declared tools, not by prompt instructions |
| Pass reference | The checklist and extensions assigned to one pass |

### 2.4 Non-goals

- Changing review semantics, model routing (workers stay on `sonnet`), Gate 2, or the agent-tools lint rule.
- Claiming measured token savings without measurements.

### 2.5 Conventions

- English Markdown agents, skills and references; lint `python3 -I scripts/lint_plugin.py`; paid evals need approval.
- **Defensive programming baseline:** every outcome MUST comply with `${CLAUDE_PLUGIN_ROOT}/references/defensive-programming.md`, with at least one failure-path acceptance criterion.

## 3. Architecture Runway

| # | Decision | Choice | Rationale | Discarded alternatives (reason) |
|---|----------|--------|-----------|---------------------------------|
| R-1 | Worker type | One plugin agent with declared tools, parameterized by reference paths; no generic launch | The only way found to restrict tools mechanically | Six agents (duplicated frontmatter); general-purpose with prompt-only restriction (not enforced) |

**Deferred areas** (decided per outcome card): file names, where shared mindset, severity and format live, lint implementation.

### 3.1 Decision Validation Table

| Assumption | Evidence / Source | How to falsify quickly | Impact if wrong |
|------------|-------------------|------------------------|-----------------|
| Nested plugin launches work | Probe from `review-agent` | Launch the new agent from `review-agent` | The inline path becomes the normal path and passes lose independence |
| The plugin root resolves in agent bodies | Probe from `review-agent` | Ask the agent to quote its path | Workers would review without a checklist |

## 4. Outcome Backlog

| ID | Outcome (observable behavior) | Acceptance (one line) | Depends on | Status | Risk |
|----|-------------------------------|-----------------------|------------|--------|------|
| O-01 | The six review passes use reference files and restricted plugin workers, with an inline pass when a worker cannot be launched, and unchanged review semantics | Material preservation, launch arguments, declared worker tools and the unavailable-worker path are verified | — | delivered | medium |

### 4.1 Requirements Traceability

| # | Requirement / Success criterion | Delivered by |
|---|---------------------------------|--------------|
| R-1 / SC-1 | Preserve and relocate all pass material | O-01 |
| R-2 / SC-2 | Reference-based prompts, including contract paths | O-01 |
| R-3 / SC-3 | Restricted workers and the unavailable-worker path | O-01 |
| R-4 / SC-4 | Preserve report and skeptical validation in the coordinator | O-01 |

## 5. Learnings Log

| Date | Outcome | Learning | Map change |
|------|---------|----------|------------|
| 2026-12-30 | O-01 | A launched worker can also fail by returning BLOCKED, and an unreadable contract file blocks the inline run too; both needed their own rule. A refused pass launch is handled per pass, narrower than the run-wide inline trigger of `references/inline-roles.md`. | none |

## 6. Decision Log

| ID | Phase | Question | Decision | Source | Rationale / advisor notes |
|----|-------|----------|----------|--------|---------------------------|
| D-1 | 1 | Scope and framing | Preserve six passes, reference-based prompts and actual permission restrictions; no quantitative savings claim | from-input | The input requires these constraints; high-confidence triage recommends a single outcome |
| D-2 | 2 | Can a prompt-only restriction satisfy the fallback requirement? | No; stop map creation before slicing approval | from-evidence | The available Agent schema has no tool-restriction field; a broader fallback would violate the hard permission constraint |
| D-3 | 2 | Pre-block consultation | Keep the map blocked until enforced fallback permissions are demonstrated or scope explicitly changes | advisor-reviewed | The advisor confirmed that prompt instructions do not enforce tool permissions |
| D-4 | 1 | Who settles the scope change? | The requester delegated the choice, asking for the best quality/cost trade-off | from-input | The delegation; the choice itself is D-6 |
| D-5 | 1 | Can a sub-agent launch plugin agents and do their paths resolve? | Yes to both | from-evidence | Two probes from `review-agent` |
| D-6 | 1 | Framing gate: what replaces the generic fallback? | No generic fallback; inline pass from the same reference, stated outside the report format | advisor-reviewed | Keeps every check and adds no permission; rare path |
| D-7 | 2 | Runway | One restricted plugin worker agent; layout deferred | advisor-reviewed | Layout is cheap to reverse |
| D-8 | 3 | Slicing | One outcome, O-01 | advisor-reviewed | The parts are not independently useful |
| D-9 | deliver/O-01 | Gate 1: approve the O-01 card? | Approved with changes: stronger preservation checks, red evidence, a "pass not run" failure path, more tolerant graders | advisor-reviewed | Preservation by the same ranges alone would prove only that nothing was retyped |
| D-10 | deliver/O-01 | Review fixes changed card behaviour: keep the code? | Yes; card and the inline constraint aligned, recorded as deviations | advisor-reviewed | The run-wide inline trigger does not cover a single refused pass |
| D-11 | deliver/O-01 | Gate 2: any backlog change? | No; no runway or north-star change | advisor-reviewed | The only outcome is delivered |

## 7. Open Questions for the Requester

| # | Question | Assumption adopted | Impact if wrong |
|---|----------|--------------------|-----------------|
| Q-1 | Is an inline pass acceptable when a plugin worker cannot be launched? | Yes (chosen under delegation) | Replace the inline path with a defined stop |
| Q-2 | "Move the lint contracts with the checklist text": no lint pin exists today | The new layout gets a lint contract | A pin outside `scripts/lint_plugin.py` would be missed |
