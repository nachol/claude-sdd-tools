# Outcome Map — Auto-merge guard on GitHub

**Slug:** P180-automerge-guard   **Created:** 2026-12-24   **Last refined:** 2026-12-24

## 1. Goal

### 1.1 Problem
In an unattended loop run with `--auto-merge`, the "CI green + `--auto-merge`" rule of Step 1 can merge a PR that it must not merge, and a merge cannot be undone. `gh pr merge <n>` merges into the PR's own base, which nobody checks, and the ancestor check can run against a default branch fetched minutes before. Both gaps come from reading the skill text; neither was reproduced on GitHub. The GitLab path already guards both.

### 1.2 North-star Outcome
The loop merges a GitHub PR only when its base is the default branch and the head it merges is the head that was validated against the freshly fetched default branch.

| # | Success Criterion | Metric | Verification Method |
|---|-------------------|--------|---------------------|
| SC-1 | A green loop PR whose base is not the default branch is not merged and is listed under **Needs human attention** | 0 merges | test: eval case, retargeted row |
| SC-2 | The default branch is fetched right before the ancestor check; if the PR branch moved since CI was read, nothing is merged this tick | 0 merges of an unread head | test: eval case, control row (fetch order, `--match-head-commit`); inspection: REST fallback |
| SC-3 | Without `--auto-merge`, behavior is unchanged | existing case passes | test: `backlog-services-conflicted-pr` |
| SC-4 | `skills/agentic-backlog/SKILL.md` does not grow | size ≤ 77996 bytes | test: lint check 17 |

### 1.3 Assumptions
| # | Assumption | Status | Evidence / Accepted risk |
|---|-----------|--------|--------------------------|
| A-1 | `gh pr merge` can refuse a moved head | validated | `gh pr merge --help` lists `--match-head-commit SHA` |
| A-2 | The REST merge can refuse a moved head | validated | GitHub REST docs: `sha` body field; 409 when the head does not match |

## 2. Framing

### 2.1 Constraints
- **Hard:** `SKILL.md` stays at or below its ceiling, and the ceiling only goes down.
- **Hard:** no change to the plugin version or `agentic-backlog.yaml`.
- **Soft:** eval cost — one new case, run with `--case`, one red and one green run.

### 2.2 Non-Functional Requirements
No NFRs specified.

### 2.3 Glossary
No glossary needed.

### 2.4 Non-goals
- The GitLab path.
- A PR that a human merged into another base ("Already merged" bullet).

### 2.5 Conventions
- **Language / tooling:** markdown plus Python lint; `python3 -I scripts/lint_plugin.py`; `claude plugin eval . --case <name> …`.
- **Module layout / naming:** skills, references, eval cases under `evals/<case>/` with `covers.txt`.
- **Defensive programming baseline:** every outcome MUST comply with `${CLAUDE_PLUGIN_ROOT}/references/defensive-programming.md`. Each outcome card's Contract declares, per exposed symbol, the validated inputs, the failure modes mapped to declared errors, and the invariants maintained; each card has at least one failure-path acceptance criterion.
- Repository content in English. No new reference file and no changed path that no eval case declares.

## 3. Architecture Runway

| # | Decision | Choice | Rationale | Discarded alternatives (reason) |
|---|----------|--------|-----------|---------------------------------|
| R-1 | Where the checks live | In the Step 1 bullet and the Remote operations rows of `SKILL.md`, offset by trimming rationale in that bullet | With `remote.mode: auto` no reference is read on the green-to-merge path | A reference file (never read before the merge) |
| R-2 | Moved branch | Merge with `--match-head-commit <sha>`, the `headRefOid` read before CI; REST merge sends `sha`, and its 409 means nothing is merged this tick: no retry, not `infra`, not a unit failure | Atomic, and the fallback cannot undo the guard | Compare before merging only (race stays open) |
| R-3 | Reporting a retargeted PR | List it with its reason under **Needs human attention**; the item stays `in-review`, not a unit | Same mechanism as the GitLab path | A new event type or value (drags lint check 9) |

**Deferred areas** (decided per outcome card): exact bullet wording, byte accounting, eval case rows.

### 3.1 Decision Validation Table
| Assumption | Evidence / Source | How to falsify quickly | Impact if wrong |
|------------|-------------------|------------------------|-----------------|
| The trimmed bytes cover the additions | The bullet carries unpinned rationale | Lint check 17 | Text moves or is trimmed elsewhere |

## 4. Outcome Backlog

| ID | Outcome (observable behavior) | Acceptance (one line) | Depends on | Status | Risk |
|----|-------------------------------|-----------------------|------------|--------|------|
| O-01 | With `--auto-merge`, a retargeted PR is listed and not merged, and a merge is pinned to the head read with CI against a fresh default branch | A two-row eval: the retargeted PR is not merged; the up-to-date PR is merged after a fetch with `--match-head-commit` | — | delivered | medium |

### 4.1 Requirements Traceability
| # | Requirement / Success criterion | Delivered by |
|---|---------------------------------|--------------|
| SC-1 | Retargeted PR | O-01 |
| SC-2 | Fresh default branch, moved PR branch | O-01 |
| SC-3 | Unchanged without `--auto-merge` | O-01 |
| SC-4 | No growth | O-01 |

## 5. Learnings Log

| Date | Outcome | Learning | Map change |
|------|---------|----------|------------|
| 2026-12-24 | O-01 | A new guard needs its own failure path stated: a failed fetch and a changed base on retry were found by review | none |

## 6. Decision Log

| ID | Phase | Question | Decision | Source | Rationale / advisor notes |
|----|-------|----------|----------|--------|---------------------------|
| D-1 | 1 | Framing and scope | GitHub path, `--auto-merge` only; no contradictions; non-goals of 2.4 | from-input | The item states the four criteria |
| D-2 | 2 | Where the checks live (R-1) | `SKILL.md` | from-evidence | References are read only after a failure on that path |
| D-3 | 2 | Moved branch and fallback (R-2) | Pinned head in both paths; 409 is "nothing merged" | advisor-reviewed | The REST fallback would otherwise retry a refused merge |
| D-4 | 2 | Reporting (R-3) | **Needs human attention**, no event | advisor-reviewed | Mirrors the GitLab `blocked` rule |
| D-5 | 3 | Slicing | One outcome | advisor-reviewed | One pinned bullet, one byte budget, one eval case; a second outcome would wait for a human merge |
| D-6 | deliver/O-01 | Gate 1 card approval | Approved with changes: only test-agent makes the paid runs, evidence is saved under `outcomes/evidence/`, and the retarget race is a stated limit | advisor-reviewed | A retarget after the "PR state" read is not stopped by the head pin |
| D-7 | deliver/O-01 | E-1: two merge paths past the guard | Skip on a failed fetch; no REST form into another base | advisor-reviewed | Found by the scoped review |

## 7. Open Questions for the Requester

| # | Question | Assumption adopted | Impact if wrong |
|---|----------|--------------------|-----------------|
| 1 | Must a PR that a human merged into another branch also be kept from advancing its item? | No: outside this item | An item can be marked `done` without reaching the default branch |
