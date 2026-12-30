# Outcome Map — Empty Gate 2 shortcut

**Slug:** P380-lean-launches-3   **Created:** 2026-12-30   **Last refined:** 2026-12-30

## 1. Goal

### 1.1 Problem

Every agentic ODD delivery writes a Backlog Change Brief and consults the advisor at Gate 2, even when the delivery proposes no backlog change. The brief and the consultation cost tokens and decide nothing.

### 1.2 North-star Outcome

A Gate 2 with no proposed backlog change is recorded `from-evidence` in the map's Decision Log with no brief and no consultation, while a Gate 2 with proposed changes behaves as today.

| # | Success Criterion | Metric | Verification Method |
|---|-------------------|--------|---------------------|
| SC-1 | No-change Gate 2 writes no Backlog Change Brief and consults nobody | 0 briefs, 0 consultations | test: eval case on the no-change branch |
| SC-2 | No-change Gate 2 is still recorded | 1 Decision Log row with source `from-evidence` | test: eval case on the no-change branch |
| SC-3 | Gate 2 with proposed changes still writes the brief and consults | behavior unchanged | test: eval case on the change branch |
| SC-4 | Existing checks and formats are preserved | lint exit 0; Result block format unchanged | inspection and `python3 -I scripts/lint_plugin.py` |

### 1.3 Assumptions

| # | Assumption | Status | Evidence / Accepted risk |
|---|------------|--------|--------------------------|
| A-1 | No lint check pins the Gate 2 text | validated | `scripts/lint_plugin.py` pins only the Result heading and the `Tests:` line of `agentic-odd-deliver` |
| A-2 | The `decision` event for `deliver` is unaffected | validated | `references/backlog-event-emission.md` point 13 reads only the Result's `Escalations` field |
| A-3 | No existing eval case grades the Gate 2 consultation | validated | no match for `Gate 2` or `Backlog Change Brief` under `evals/` |

## 2. Framing

### 2.1 Constraints

- **Hard:** only the agentic variant changes; the interactive `/odd-deliver` Gate 2 keeps asking the user.
- **Hard:** the Result block format and every existing lint check, event rule and eval case are preserved.
- **Hard:** the unit starts from `main` and does not depend on unmerged sibling work.
- **Hard:** no private usage data or environment identifiers in repository artifacts.

### 2.2 Non-Functional Requirements

No NFRs specified.

### 2.3 Glossary

| Term | Definition |
|------|-----------|
| No proposed change | Gate 2 has no backlog change to apply and no refine recommendation to list |

### 2.4 Non-goals

- Changing Gate 1, the interactive skill, or the consultation when changes are proposed.
- Measuring the token saving (a human follow-up).

### 2.5 Conventions

- **Language / tooling:** English Markdown skills; lint `python3 -I scripts/lint_plugin.py`; eval cases under `evals/<case>/` with `covers.txt`. Paid evals need approval.
- **Defensive programming baseline:** every outcome MUST comply with `${CLAUDE_PLUGIN_ROOT}/references/defensive-programming.md`, with at least one failure-path acceptance criterion.

## 3. Architecture Runway

| # | Decision | Choice | Rationale | Discarded alternatives (reason) |
|---|----------|--------|-----------|---------------------------------|
| R-1 | N/A | No expensive-to-reverse decision | A skill-text change with no API, configuration, error or concurrency surface | — |

**Deferred areas** (decided per outcome card): behavioral wording, edge cases, eval case shape.

### 3.1 Decision Validation Table

| Assumption | Evidence / Source | How to falsify quickly | Impact if wrong |
|------------|-------------------|------------------------|-----------------|
| The shortcut is observable in a delivery run | Gate 2 writes to the map and the response | The O-01 eval case | No acceptance coverage for the branch |

## 4. Outcome Backlog

| ID | Outcome (observable behavior) | Acceptance (one line) | Depends on | Status | Risk |
|----|-------------------------------|-----------------------|------------|--------|------|
| O-01 | A no-change Gate 2 is recorded `from-evidence` without a brief or consultation; with proposed changes it consults as today | A smoke eval case covers both branches and fails before the change | — | delivered | low |

### 4.1 Requirements Traceability

| # | Requirement / Success criterion | Delivered by |
|---|---------------------------------|--------------|
| R-1 / SC-1, SC-2 | No-change branch | O-01 |
| R-2 / SC-3 | Change branch preserved | O-01 |
| R-3 / SC-4 | Checks and formats preserved; acceptance coverage | O-01 |

## 5. Learnings Log

| Date | Outcome | Learning | Map change |
|------|---------|----------|------------|
| 2026-12-30 | O-01 | Whether a completed map (nothing `pending`) counts as "no eligible outcome" is ambiguous in the text that predates this outcome. Earlier final deliveries recorded `Map refine recommended: none`, and under that reading the last outcome takes the shortcut; under the literal reading it consults. | none |

## 6. Decision Log

| ID | Phase | Question | Decision | Source | Rationale / advisor notes |
|----|-------|----------|----------|--------|---------------------------|
| D-1 | 1 | Framing and success criteria | §1 and §2 as written | from-input | The requester agreed with the consolidated proposal |
| D-2 | 2 | Runway | No runway decision; the listed areas are deferred to the card | from-input | Agreed by the requester |
| D-3 | 3 | Slicing | One outcome, O-01, covering both branches | from-input | Agreed by the requester |
| D-4 | deliver/O-01 | Gate 1: approve the O-01 card? | Approved with one change: graders tolerate markup after `brief=` and `consult=`; static red made concrete | advisor-reviewed | A "no eligible outcome" entry keeps consulting; see the Learnings Log |
| D-5 | deliver/O-01 | Gate 2: any backlog change? | No backlog change; the only outcome is delivered and no runway or north-star change is needed | advisor-reviewed | Consulted under the plugin text loaded in this run |

## 7. Open Questions for the Requester

None.
