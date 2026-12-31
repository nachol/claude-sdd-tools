# Outcome Map — Cheaper skill reads

**Slug:** P390-compiled-skills   **Created:** 2026-12-31   **Last refined:** 2026-12-31

## 1. Goal

### 1.1 Problem
An agentic skill that derives from an interactive skill reads that skill in full and applies a list of differences. On every delivery the model reads the rules for talking to a user, then the rules that replace them, and merges the two. `agentic-odd-deliver` reads at least 38 KB this way (the interactive skill, itself and three sections of two other skills).

### 1.2 North-star Outcome
Each derived agentic skill is one committed file with only the unattended rules, built from the interactive skill and a recipe of differences.

| # | Success Criterion | Metric | Verification Method |
|---|-------------------|--------|---------------------|
| SC-1 | An out-of-date or hand-edited built skill is detected | lint exits non-zero | test: lint self-test |
| SC-2 | The existing smoke cases of the agentic skills pass unchanged | suite exit 0 | test: smoke suite at the gate |
| SC-3 | A built skill is smaller than the files it replaces, and the sizes are in the README | bytes | inspection |
| SC-4 | A shared text is read from a file that holds only that text (since the refine of 2026-12-31) | one reference file per text | test: lint |

### 1.3 Assumptions
| # | Assumption | Status | Evidence / Accepted risk |
|---|-----------|--------|--------------------------|
| A-1 | The recipe can express today's differences with a few edits of the interactive text | assumed | O-01 tests it on the hardest skill |
| A-2 | The built `agentic-odd-deliver` is below 31,241 bytes | assumed | estimate about 25 KB: 15.5 KB source, minus about 4.5 KB removed, plus about 11 KB of differences and 3.4 KB of protocol |

## 2. Framing

### 2.1 Constraints
- **Hard:** no behaviour change; the built text says what the two files say together today.
- **Hard:** the interactive skills stay the source of truth and are not edited for this goal; built files are committed.
- **Hard:** a loop unit changes neither `agentic-backlog.yaml` nor the plugin version.

### 2.2 Non-Functional Requirements
No NFRs specified.

### 2.3 Glossary
| Term | Definition |
|------|-----------|
| Built skill | An agentic `SKILL.md` that the build script writes |
| Recipe | The committed file with the differences of one built skill |
| Anchor | A block of source text that an edit replaces, removes or inserts after; it must occur exactly once |
| Files it replaces | The interactive `SKILL.md` plus the hand-written agentic `SKILL.md` it replaces, not the included sections |

### 2.4 Non-goals
- Changing any interactive skill.
- Building `agentic-spec` or `agentic-implement` (self-contained) or `agentic-backlog` (not derived from an interactive skill).
- Changing what any skill does.

### 2.5 Conventions
- **Language / tooling:** markdown skills; Python 3.8, standard library only; lint `python3 -I scripts/lint_plugin.py`; evals `claude plugin eval` (maintainer's machine, costs money).
- **Module layout / naming:** `skills/<name>/SKILL.md`; scripts in `scripts/`.
- **Defensive programming baseline:** every outcome MUST comply with `${CLAUDE_PLUGIN_ROOT}/references/defensive-programming.md`. Each outcome card's Contract declares, per exposed symbol, the validated inputs, the failure modes mapped to declared errors, and the invariants maintained; each card has at least one failure-path acceptance criterion.

## 3. Architecture Runway

| # | Decision | Choice | Rationale | Discarded alternatives (reason) |
|---|----------|--------|-----------|---------------------------------|
| R-1 | Granularity of the differences | Edits at exact-text anchors (item, bullet, paragraph), plus whole-section operations for headings both files have | Keeps the recipe small; a changed anchor fails the build | Whole sections only (the recipe would rewrite half the skill); markers in the interactive skill (they reach the interactive prompt) |
| R-2 | Drift of a replaced section | An anchor must match exactly once; a whole-section replace or remove records the source section's hash | A source change fails lint until a person reviews the recipe | Silent override (the two texts would diverge) |
| R-3 | Location | Recipe `skills/<name>/recipe.md`, output the committed `skills/<name>/SKILL.md`, script `scripts/build_skills.py` with `build` and `check`; lint runs `check` | The recipe sits with its skill | A separate build folder (no gain) |
| R-4 | What is included from other skills | Only the Advisor Consultation Protocol of `agentic-spec`, once | It is what the item asks; the other sections stay as pointers, so existing lint pins hold | Include all three sections (the size criterion gets too close) |

**Deferred areas** (decided per outcome card): recipe syntax, script error messages.

### 3.1 Decision Validation Table
| Assumption | Evidence / Source | How to falsify quickly | Impact if wrong |
|------------|-------------------|------------------------|-----------------|
| Anchor edits express the differences | The numbered differences each name a stage | Write the `agentic-odd-deliver` recipe in O-01 | Recipe as large as a hand-written skill; stop and consult the maintainer |
| Lint pins survive the build | `SV_ODD_PINS` and the contract checks name literal text | Run lint on the built file | A pin moves; name it in the card as a verifier change |

## 4. Outcome Backlog

| ID | Outcome (observable behavior) | Acceptance (one line) | Depends on | Status | Risk |
|----|-------------------------------|-----------------------|------------|--------|------|
| O-01 Dropped (refined 2026-12-31: a 14–23 KB recipe buys only 2–3k tokens more than O-03). `agentic-odd-deliver` ships as one built file, and lint rejects a stale or hand-edited one | `check` fails on an edit of the built file, of the recipe or of an anchored source; the built file is below 31,241 bytes; README sizes and the `CLAUDE.md` convention updated | — | dropped | high |
| O-02 Dropped (refined 2026-12-31, with O-01). `agentic-odd-map` and `agentic-spec-input-check` ship as built files | Both pass `check`, each is smaller than the files it replaces, sizes in the README | O-01 | dropped | medium |
| O-03 | A skill that needs the consultation protocol, the escalation brief or scoped verification reads only that text, from its own file in `references/` | Each of the three texts is in one reference file, no skill sends the reader to another skill for it, and the existing smoke cases pass | — | delivered | medium |

### 4.1 Requirements Traceability
| # | Requirement / Success criterion | Delivered by |
|---|---------------------------------|--------------|
| SC-4 | Shared sections read from their own files | O-03 |
| SC-1 | Dropped with the refine of 2026-12-31 | — |
| SC-2 | Smoke cases pass unchanged | O-03 |
| SC-3 | Dropped with the refine of 2026-12-31 | — |

## 5. Learnings Log

| Date | Outcome | Learning | Map change |
|------|---------|----------|------------|
| 2026-12-31 | O-01 | The card showed the recipe at 14–23 KB against a 15.8 KB hand-written skill; most of the saving comes from not reading whole skills for three short sections | O-01 and O-02 dropped, O-03 added. North-star, SC-1, SC-3 and runway R-1 to R-4 no longer apply; SC-4 replaces them |
| 2026-12-31 | O-03 | The lint fails now and then on a self-test subprocess that exits -11, unrelated to this outcome | none |

## 6. Decision Log

| ID | Phase | Question | Decision | Source | Rationale / advisor notes |
|----|-------|----------|----------|--------|---------------------------|
| D-1 | 1 | Scope | Three derived skills; the others are non-goals | from-evidence | Only these read their interactive skill in full |
| D-2 | 1 | Size baseline and pins | Baseline is the two `SKILL.md` files; keep the three success criteria of the item | advisor-reviewed | Extra criteria would become gate claims |
| D-3 | 2 | Granularity and drift (R-1, R-2) | Exact anchors plus hashed section operations | advisor-reviewed | Section-only edits are too coarse |
| D-4 | 2 | Location and includes (R-3, R-4) | Recipe beside the skill; include only the protocol | advisor-reviewed | Avoids the clash with `SV_ODD_PINS` and a duplicated docs-sweep line |
| D-6 | refine | Replace the build script with moving the three shared sections to `references/` | Approved by the maintainer; no copies, one PR | from-input | Advisor agreed; a hand-written unified file was rejected (it duplicates the flow) |
| D-7 | deliver/O-03 | Card approval | Approved, with link retargeting allowed, an exact diff command, and the loop's cases left out of the covers rule | advisor-reviewed | Edits applied directly to the card; the existing eval prompts allow reading a referenced file |
| D-8 | deliver/O-03 | Backlog changes | No backlog change proposed; no pending outcome is left | from-evidence | — |
| D-5 | 3 | Slicing | O-01 hardest skill end to end; O-02 the other two | advisor-reviewed | Two PRs, as the maintainer approved |

## 7. Open Questions for the Requester

| # | Question | Assumption adopted | Impact if wrong |
|---|----------|--------------------|-----------------|
| 1 | Should a new rule in an interactive skill reach the built skill without review? | Yes, unedited source text is copied as is, as it is read today | A user-facing rule could reach an unattended skill; the smoke cases are the guard |
