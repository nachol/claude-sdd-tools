# Outcome Map — Explicit agent tools

**Slug:** P380-lean-launches-1   **Created:** 2026-12-29   **Last refined:** 2026-12-29

## 1. Goal

### 1.1 Problem

Five of the eight plugin agents under `agents/` declare no `tools` line in their frontmatter (`docs-agent`, `implement-agent`, `outcome-agent`, `plan-agent`, `test-agent`), so the Agent runtime gives each one the whole tool set of the session, the user's connectors included. A delivery launches 13 to 23 agents, so that breadth is paid many times. The lint only validates a `tools` line when one is present; it does not require one, so nothing prevents an agent from staying tool-less.

### 1.2 North-star outcome

Every agent under `agents/` declares exactly the tools its own flows use, and the deterministic lint rejects an agent without a `tools` line or with an unknown one, with no behavior change anywhere else.

| # | Success criterion | Verification |
|---|-------------------|--------------|
| SC-1 | The lint requires a `tools` line on every agent and rejects a missing or an unknown one | A self-test of the lint, red before the rule exists |
| SC-2 | Every agent declares the tools its flows actually use; the three that already declare keep their lists | Lint passes; each declaration is justified by the agent's own flows |
| SC-3 | Every existing lint contract and eval smoke case passes unchanged (no behavior change) | The full lint and the smoke suite |

### 1.3 Assumptions

- Validated: `scripts/lint_plugin.py` validates a `tools` line only when it is present (agent frontmatter check, line ~251) and requires `name`, `description`, `model` on every agent. The five tool-less agents are confirmed.
- Validated: the Agent runtime gives a tool-less agent "All tools" (the environment's agent list shows `Tools: All tools` for the five).
- Assumed: each agent's tool set can be pinned from its own flows without dropping a tool it uses. Risk if wrong: a delivery or an eval fails mid-run on a denied tool call — mitigated by deriving each list from the flows and keeping the broader set when in doubt.

## 2. Framing

### 2.1 Constraints

- **Hard:** no existing check is removed and no existing eval smoke case changes (the item: "Preserve existing behavior and all checks").
- **Hard:** a declared tool set must cover every tool call the agent's own flows make; a denied call mid-delivery is the failure this map exists to avoid.
- **Hard:** `tools` is frontmatter only — no new shared format, no behavior change beyond restricting the launches of the five agents.
- **Soft:** the per-agent lists are a card-time decision, because they are cheap to reverse (frontmatter only).

### 2.2 Non-Functional Requirements

- The lint stays deterministic and offline; the new check adds no measurable time.
- A declared list must not drop a tool any flow of that agent uses (SC-2's failure path).

### 2.3 Glossary

| Term | Meaning |
|------|---------|
| Tool-less agent | An agent whose frontmatter has no `tools` line; the runtime gives it all tools |
| The flows | The skill/agent texts that drive an agent (`agentic-*` skills, `odd-*` skills) and the tool calls they make on its behalf |

### 2.4 Non-goals

- No change to `review-agent`, `quality-gate-agent` or `triage-agent`, which already declare tools (they keep their lists).
- No new plugin agent types, no model routing, no behavior change in any delivery skill.
- The review-pass reference files and the Gate 2 empty shortcut (siblings `P380-lean-launches-2` and `-3`).

### 2.5 Conventions

- Repository content in English; frontmatter `tools` is a comma-separated list of names of `KNOWN_TOOLS` (an `mcp__*` tool is allowed).
- Tests are self-tests of the lint, offline, no sessions and no models (SC-5 of the benchmark).

## 3. Architecture Runway

| # | Decision | Choice | Rationale | Discarded alternatives |
|---|----------|--------|-----------|------------------------|
| A-1 | The tool set each of the five agents declares | Deferred to the outcome card, with a hard derivation rule: each list is built from the tools the agent's own flows call, and when in doubt the broader list is kept | The lists are cheap to reverse (frontmatter only), so the map does not freeze them; the rule that pins them — cover every tool call of the flows — is what must not be reversed | Pinning the five lists in the map (premature; the card reads the flows with the code in front of it) |

**Deferred areas:** the exact per-agent tool lists (the card derives them from the flows).

### 3.1 Decision Validation Table

| Decision | How it is falsified | When |
|----------|---------------------|------|
| A-1 (each declared set covers the agent's flows) | A smoke case or a delivery whose agent is denied a tool it calls | The delivered O-01 and the smoke suite |

## 4. Outcome Backlog

| ID | Outcome | Acceptance (one line) | Depends on | Status | Risk |
|----|---------|-----------------------|------------|--------|------|
| O-01 | The lint requires a `tools` line on every agent and rejects a missing or an unknown one, and all eight agents declare the tools their flows use | A self-test of the lint is red before the rule exists and green after; the lint reports a missing `tools` line and an unknown tool name; every agent declares its flow-derived tools; the lint passes; every existing lint contract and eval smoke case passes unchanged | — | delivered | Medium |
| O-02 | The five tool-less agents declare the tools their flows use (merged into O-01) | Delivered by O-01: a two-slice cut deadlocks the gate — O-01 alone leaves the repo lint red, so O-01 could not merge and O-02 (dependent) never started | O-01 | dropped | Medium |

### 4.1 Requirements Traceability

| Requirement of the item | Covered by |
|-------------------------|------------|
| Lint requires a `tools` line on every agent and rejects a missing or unknown one | O-01 |
| Each of the five agents declares the tools it uses | O-01 |
| Preserve every existing check and eval smoke case | O-01 |

## 5. Learnings Log

| Date | Outcome | Learning | Map change |
|------|---------|----------|------------|
| 2026-12-29 | O-01 | A two-slice cut (rule, then declarations) deadlocks the quality gate: the rule alone leaves the real-repo lint red, so the first outcome can never merge and the second never starts. The rule and the declarations must ship in one slice. | O-01 covers both; O-02 dropped |
| 2026-12-29 | O-01 | Additive test cases added at Green silently drifted the card's stated case list; the card now names the full delivered set so the governing artifact stays the source of truth. | none |

## 6. Decision Log

| ID | Phase | Question | Decision | Source | Rationale / advisor notes |
|----|-------|----------|----------|--------|---------------------------|
| D-1 | 1 | What is the goal and its success criteria? | §1 and §2: lint requires a tools line, the five agents declare their flows' tools, every existing check passes | from-input | The item and the evidence: five tool-less agents, lint validates only when present |
| D-2 | 2 | Which runway decisions must the map freeze? | Only the derivation rule of the tool lists (A-1); the lists themselves are deferred to the card | from-evidence | Frontmatter is cheap to reverse; the card reads the flows with the code in front of it |
| D-3 | 3 | How is the goal sliced? | O-01 (lint requires the tools line, self-tested red first) then O-02 (the five declarations). The five are NOT split further: one discipline, one passing criterion | advisor-reviewed | The advisor confirmed the two-outcome cut and rejected splitting the five declarations; it required each list to be derived from the agent's actual tool calls and the broader list kept when in doubt |
| D-4 | 2 | Must each declaration be justified? | Yes: the map requires each declared set to cover every tool call of the agent's own flows, verified against them; a denied call mid-delivery is the failure to avoid | advisor-reviewed | The advisor's condition for deferring the lists safely |
| D-5 | deliver/O-01 | O-01 alone cannot pass its own gate: the rule makes the real-repo lint red, and O-02 (dependent) never starts — a deadlock | Merge O-01 and O-02 into one outcome that ships the rule and all eight declarations together; O-02 dropped as delivered by O-01 | advisor-reviewed | The advisor confirmed the merge: S-sized single slice, one passing criterion, consistent with the item and the gate |
| D-6 | deliver/O-01 | Gate 1 — approve the O-01 card? | Approved with two edits: AC-6 names the full 8-path changed set (six implementation files + map.md + the card) and its red evidence is recorded as the empty diff, with AC-5's demo recorded as Given-not-yet-true; Step 2 Done-when aligned to the same set | advisor-reviewed | The advisor challenged AC-6 (the map/card land in the same end-of-unit commit) and codified the AC-5 integration-property handling; no other concerns raised |
| D-7 | deliver/O-01 | Gate 2 — which backlog changes to apply? | O-02 dropped (delivered by O-01); no other outcome changes; no runway/north-star changes | advisor-reviewed | The advisor confirmed the three proposed changes and that no requirement remains unmet; the next eligible item is the sibling P380-lean-launches-2, a separate backlog item |

## 7. Open Questions for the Requester

_None. The per-agent tool lists are decided by the O-02 card from the flows; a delivery or an eval that is denied a tool it calls would invalidate the list, not the goal._
