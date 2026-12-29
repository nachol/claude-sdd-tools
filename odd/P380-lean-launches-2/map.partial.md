# Outcome Map — Lean review launches

**Slug:** P380-lean-launches-2   **Created:** 2026-12-29   **Last refined:** 2026-12-29

## 1. Goal

### 1.1 Problem

The review coordinator copies fixed material into six worker prompts and launches workers with a broader tool surface than read-only review requires.

### 1.2 North-star Outcome

All six passes read their assigned reference material without copied checklist text in launch prompts, with mechanically read-only worker permissions and unchanged review checks and report format.

| # | Success Criterion | Metric | Verification Method |
|---|-------------------|--------|---------------------|
| SC-1 | Review material is preserved | All existing checks, examples, language and defensive extensions retained with their pass assignments | Deterministic comparison against the base revision, not merely ID counts |
| SC-2 | Prompts refer to material instead of copying it | Six launch arguments contain reference paths, target files, languages and applicable contract references | Inspect actual launch arguments in an acceptance eval |
| SC-3 | Workers are read-only in both launch paths | Allowed tools are Read, Grep, Glob for plugin workers and fallback workers | Runtime capability verification; unresolved for general-purpose fallback |
| SC-4 | Reports remain compatible | Existing report and skeptical validation retained | Content comparison and existing review acceptance cases |

### 1.3 Assumptions

| # | Assumption | Status | Evidence / Accepted risk |
|---|------------|--------|--------------------------|
| A-1 | A general-purpose launch can receive a mechanical tool restriction | unresolved | The available Agent input schema has no tools or allowed_tools argument. Prompt instructions do not impose permissions. |

## 2. Framing

### 2.1 Constraints

- **Hard:** preserve every existing check and report format.
- **Hard:** keep all six passes, including both distinct checks numbered 14.
- **Hard:** plugin workers and general-purpose fallback must be mechanically restricted to Read, Grep, Glob.
- **Hard:** do not depend on the unmerged sibling's changes.
- **Hard:** no private usage data or environment identifiers in repository artifacts.

### 2.2 Non-Functional Requirements

No quantitative savings threshold specified; before/after usage reporting is a human follow-up, not a delivery condition.

### 2.3 Glossary

| Term | Definition |
|------|------------|
| Restricted worker | Tool access is limited by runtime configuration, not merely by prompt instructions |
| Pass reference | Assigned checklist plus required mindset, severity, finding-format and extension material |

### 2.4 Non-goals

- Changing review semantics, model routing, Gate 2, or the sibling's agent-tools lint rule.
- Claiming measured token savings without measurements.

### 2.5 Conventions

English Markdown agents, skills and references; deterministic Python lint; paid evals require approval. Each card must follow `references/defensive-programming.md` and include a failure-path criterion.

## 3. Architecture Runway

Not settled: the mandatory restricted general-purpose fallback cannot be expressed through the available Agent schema. A textual instruction is not an equivalent substitute. A plugin worker with declared tools solves the primary path but not the required fallback when plugin workers are unavailable.

**Deferred areas:** filenames, material layout and lint implementation, pending resolution of fallback capability.

### 3.1 Decision Validation Table

| Assumption | Evidence / Source | How to falsify quickly | Impact if wrong |
|------------|-------------------|------------------------|-----------------|
| Restricted general-purpose fallback is supported | No restriction field in the available Agent schema | Obtain a supported launch interface that enforces tool restrictions independently of prompt text | Mandatory fallback cannot satisfy the permission constraint |

## 4. Outcome Backlog

| ID | Outcome (observable behavior) | Acceptance (one line) | Depends on | Status | Risk |
|----|-------------------------------|-----------------------|------------|--------|------|
| O-01 | Six review passes use references and mechanically read-only workers without changing review semantics | Material preservation, real prompt inspection, permission enforcement and unavailable-worker behavior are verified | — | pending | high |

This is a provisional slice, not approved for delivery: no walking skeleton currently exercises the required fallback within its tool constraint.

### 4.1 Requirements Traceability

| # | Requirement / Success criterion | Delivered by |
|---|---------------------------------|--------------|
| R-1 / SC-1 | Preserve and relocate all pass material | provisional O-01 |
| R-2 / SC-2 | Reference-based prompts, including dynamic contract paths | provisional O-01 |
| R-3 / SC-3 | Restricted plugin worker and general-purpose fallback | blocked: runtime capability unresolved |
| R-4 / SC-4 | Preserve report and final skeptical validation in coordinator | provisional O-01 |

## 5. Learnings Log

None yet.

## 6. Decision Log

| ID | Phase | Question | Decision | Source | Rationale / advisor notes |
|----|-------|----------|----------|--------|---------------------------|
| D-1 | 1 | Scope and framing | Preserve six passes, reference-based prompts and actual permission restrictions; no quantitative savings claim | from-input | The input requires these constraints; high-confidence triage recommends a single outcome |
| D-3 | 2 | Pre-block consultation | Keep the map blocked until enforced fallback permissions are demonstrated or scope explicitly changes | advisor-reviewed | The advisor confirmed that prompt instructions do not enforce tool permissions and that no supported fallback restriction was demonstrated |
| D-2 | 2 | Can a prompt-only restriction satisfy the fallback requirement? | No; stop map creation before slicing approval | from-evidence | The available Agent schema has no tool-restriction field; a broader fallback would violate the hard permission constraint |

## 7. Open Questions for the Requester

The fallback requires either a supported runtime mechanism that mechanically restricts general-purpose workers or a scope change permitting an explicit unavailable-worker stop instead. Neither is assumed approved.
