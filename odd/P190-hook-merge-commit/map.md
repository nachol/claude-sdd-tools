# Outcome Map — Merge commits under the home-path rule

**Slug:** P190-hook-merge-commit   **Created:** 2026-12-24   **Last refined:** 2026-12-24

## 1. Goal

### 1.1 Problem
The hook rule `home-path` reads the whole staged diff, so it rejects the commit that closes a merge when the merged branch already holds example home paths. An unattended loop that resolves a conflict cannot finish.

### 1.2 North-star Outcome
The rule judges a merge commit only by what the merge itself introduces.

| # | Success Criterion | Metric | Verification Method |
|---|-------------------|--------|---------------------|
| SC-1 | A merge whose matching lines are all in a parent passes | allowed | test: merge fixture |
| SC-2 | A matching line found in no parent is rejected | blocked | test: merge fixture |
| SC-3 | A commit that is not a merge is judged as before | existing fixtures unchanged | test: harness |
| SC-4 | The hook stays within its latency limit, with fixtures lint runs | latency rows pass | test: lint |

### 1.3 Assumptions
| # | Assumption | Status | Evidence / Accepted risk |
|---|-----------|--------|--------------------------|
| A-1 | The merge is closed with a `git commit` call that the hook sees | validated | the incident; `git merge --continue` is a non-goal |

## 2. Framing

### 2.1 Constraints
- **Hard:** no added line of this unit matches the home-path pattern (the installed hook scans it); plugin version and `agentic-backlog.yaml` unchanged.
- **Soft:** no change to the loop skill, which is at its size ceiling.

### 2.2 Non-Functional Requirements
| # | Category | Requirement | Threshold | Verification |
|---|----------|-------------|-----------|--------------|
| NFR-1 | Performance | A commit with no match costs no extra git read | 0 extra reads | inspection |

### 2.3 Glossary
| Term | Definition |
|------|-----------|
| Parent | `HEAD` or a commit listed in `MERGE_HEAD` |
| Matching line | A staged added line that the home-path pattern matches |

### 2.4 Non-goals
- `git merge`, `git merge --continue`, cherry-pick and revert.
- Making the guard a security sandbox.

### 2.5 Conventions
- **Language / tooling:** Python 3 standard library, `-I -B`; lint `python3 -I scripts/lint_plugin.py`; no build.
- **Module layout / naming:** `scripts/loop_guard.py`, fixtures in `hooks/fixtures/cases/`, harness `scripts/loop_guard_selftest.py`.
- **Defensive programming baseline:** every outcome MUST comply with `${CLAUDE_PLUGIN_ROOT}/references/defensive-programming.md`.
- Git reads keep the P160-hooks discipline: `--no-textconv`, `--no-ext-diff`, no lazy fetch, the payload `cwd`, a timeout.

## 3. Architecture Runway

| # | Decision | Choice | Rationale | Discarded alternatives (reason) |
|---|----------|--------|-----------|---------------------------------|
| R-1 | What counts as new in a merge | A matching line blocks only when it is added against every parent, compared per file, without rename detection; parents are read only after the diff against `HEAD` matched | Exact for SC-1 and SC-2; no cost for a clean commit | skip the rule during a merge (fails SC-2); compare with one parent only (blocks lines from the other) |
| R-2 | Error model | A parent that cannot be read, or too many parents, gives the old verdict (block) | The guard never loosens on doubt | allow on error |

**Deferred areas** (decided per outcome card): parent bound, fixture format, function names.

### 3.1 Decision Validation Table
| Assumption | Evidence / Source | How to falsify quickly | Impact if wrong |
|------------|-------------------|------------------------|-----------------|
| Comparing added lines per parent identifies inherited lines | `git diff --cached <parent>` marks what differs from that parent | the merge fixtures | a false block, never a false pass |

## 4. Outcome Backlog

| ID | Outcome (observable behavior) | Acceptance (one line) | Depends on | Status | Risk |
|----|-------------------------------|-----------------------|------------|--------|------|
| O-01 | A merge commit passes when every matching line comes from a parent, and is rejected when the merge introduces one | Merge fixtures pass and block as declared; other commits unchanged | — | in-progress | medium |

### 4.1 Requirements Traceability
| # | Requirement / Success criterion | Delivered by |
|---|---------------------------------|--------------|
| SC-1..SC-4 | all | O-01 |

## 5. Learnings Log

| Date | Outcome | Learning | Map change |
|------|---------|----------|------------|
| 2026-12-24 | O-01 | The merge exemption needs a strict whole-command form; parsing shell words was bypassable. SC-1 holds only for the accepted forms | none |

## 6. Decision Log

| ID | Phase | Question | Decision | Source | Rationale / advisor notes |
|----|-------|----------|----------|--------|---------------------------|
| D-1 | 2 | How is a merge judged? | Per parent, fail to the old verdict (R-1, R-2) | advisor-reviewed | Fixtures must separate per-parent from single-parent comparison |
| D-2 | 3 | How is the work sliced? | One outcome; fixtures in the harness, timed like any allow case | advisor-reviewed | Criterion 4 |
| D-3 | deliver/O-01 | Gate 1: approve the O-01 card | Approved as written | advisor-reviewed | Per-parent errors are false blocks, never false passes |

## 7. Open Questions for the Requester

None.
