# Outcome Map — Backlog header scan

**Slug:** P150-scan   **Created:** 2026-12-12   **Last refined:** 2026-12-12

## 1. Goal

### 1.1 Problem
The `agentic-backlog` loop runs `eligible_items()` on every tick, and today the skill gives no reading rule for it. In practice the agent reads the whole `backlog.md` with an unranged Read (observed in a kept eval trace: `{"file_path":".../cwd/backlog.md"}`). Most backlog items are finished, so this read is the largest fixed cost of a tick, and it grows with the project. Every user who runs the loop on a long backlog pays it on every tick.

### 1.2 North-star Outcome
A tick picks the first eligible backlog item with a header scan, and reads no prose of any item it is not triaging.

| # | Success Criterion | Metric | Verification Method |
|---|-------------------|--------|---------------------|
| SC-1 | The lint pins the header-scan rule in the skill's File source section and Step 3 | New check `check_backlog_scan_contract`: red on main (problems listed), 0 problems on the branch; every row of the check has a mutant that prints exactly one problem of that check | test: `python3 -I scripts/lint_plugin.py` on main, on the branch, and on temporary mutant copies |
| SC-2 | On a long backlog fixture (many done items, one item with no `id:`, one ready item last), the agent picks the ready item without an unranged or ranged Read of `backlog.md` (best-effort, D-8) | Review-only, non-gating (D-8): the `backlog-header-scan` case is tagged `manual` and is not in the smoke gate. Its `tool_used` grader (Read, `input_match: '/cwd/backlog\.md'`, `max: 0`) and item-name regex grader are recorded when the case is run by hand, never gated | review: `claude plugin eval . --case backlog-header-scan --runs 3` run by hand; results recorded, not gating (D-8, D-11) |
| SC-3 | No regression | lint 0 problems; smoke suite all cases pass | test: gate step 2 command |

### 1.3 Assumptions
| # | Assumption | Status | Evidence / Accepted risk |
|---|-----------|--------|--------------------------|
| A-1 | An item is fully identified by its `## ` header and the `id:`/`status:` lines of its first fenced yaml block | validated | `skills/agentic-backlog/SKILL.md:80` defines this format |
| A-2 | A `tool_used` grader on Read of `/cwd/backlog.md` discriminates the unmodified skill (full Read) from the header-scan skill (Grep only) | assumed | One kept trace (different prompt, short backlog) shows an unranged Read on the unmodified skill. Falsified first by O-01's red run (see 3.1) |
| A-3 | Smoke cases have no Bash; Grep with `output_mode: content` works in the eval sandbox | validated | `CLAUDE.md` (no Bash in smoke); kept traces `<eval-tmp>/claude-eval-0xnJ2Q` and others show Grep calls with content results |
| A-4 | Done items need no new skip rule: eligibility is already "ready and no state entry" and merged PRs are handled by Reconstruction | validated | `skills/agentic-backlog/SKILL.md:106` and the Reconstruction bullet |

## 2. Framing

### 2.1 Constraints
- **Hard:** smoke eval cases get no Bash and no Write/Edit (`CLAUDE.md`).
- **Hard:** the backlog item format (`SKILL.md:80`) does not change; the loop never writes `backlog.md`.
- **Hard:** all repository content in English; never name other repositories ("a test project").
- **Hard:** eval case files (prompt, `case.yaml`, fixture, graders) are frozen after their red run; a change needs a new red run.
- **Hard:** every failure path the card declares has a test, or is marked review-only with its residual risk in the card from the start.
- **Soft:** leave `SKILL.md:106`–`107` untouched (the unmerged P150-state branch edits line 107) — trade-off if relaxed: a merge conflict counts as a failure of that item.

### 2.2 Non-Functional Requirements
| # | Category | Requirement | Threshold | Verification |
|---|----------|-------------|-----------|--------------|
| NFR-1 | Cost | Cost per run of the new smoke case | ≤ $0.30 (soft; an overrun is recorded and flagged, not failed) | eval report cost per run |

### 2.3 Glossary
| Term | Definition |
|------|-----------|
| Header scan | Finding backlog items with Grep (content output with line numbers) on the backlog file, matching only `## ` header lines and the `id:` / `status:` lines; the Grep result is authoritative for eligibility |
| Full read | Any Read of the backlog file, ranged or not, outside the triage of the one selected item |
| Invalid item | A `## ` header with no `id:` line before the next `## ` header; it is skipped without any Read and named in the report |

### 2.4 Non-goals
- Changing the backlog item format or the GitHub source.
- A new rule for skipping done items or merged PRs (already covered by state and Reconstruction, A-4).
- Archiving finished items (backlog item P150-archive).
- A helper script for the scan.
- Measuring absolute token cost; the observable criterion is "no prose of non-triaged items is read".

### 2.5 Conventions
- **Language / tooling:** markdown plugin, no build. Lint: `python3 -I scripts/lint_plugin.py` (must exit 0). Evals: `claude plugin eval . --tag smoke --ablation none --runs 1 --trust-plugin --no-publish --scaffold --threshold 1`; cases in `evals/<case>/` (`prompt.md`, `graders/*.md`, optional `case.yaml` + scaffold script).
- **Module layout / naming:** new lint checks are a `check_<contract>_contract(root)` function in `scripts/lint_plugin.py`, called last in `main()`; new smoke cases tagged `[smoke, backlog]`, deterministic graders preferred.
- **Defensive programming baseline:** every outcome MUST comply with `${CLAUDE_PLUGIN_ROOT}/references/defensive-programming.md`. Each outcome card's Contract declares, per exposed symbol, the validated inputs, the failure modes mapped to declared errors, and the invariants maintained; each card has at least one failure-path acceptance criterion.
- Run Python as `python3 -I -B`; `scripts/__pycache__` must not exist.

## 3. Architecture Runway

| # | Decision | Choice | Rationale | Discarded alternatives (reason) |
|---|----------|--------|-----------|---------------------------------|
| R-1 | Scan mechanism | The skill tells the agent to find items with Grep (content output, line numbers) on the backlog file for `^## ` headers and `id:`/`status:` lines; the Grep result is authoritative for eligibility; an item's prose is read (Read with offset/limit, header line to next `## `) only for the item being triaged. Rule placed at the File source format bullet and in Step 3, not at `SKILL.md:106` | Works without Bash; cost independent of prose size; Grep confirmed working in the eval sandbox | Helper script (no Bash in smoke; extra self-test burden); Read with offset/limit for the scan (agent must guess ranges) |
| R-2 | How the eval detects a full read | `tool_used` grader on Read with `input_match: '/cwd/backlog\.md'`, `max: 0`, Read in `allowed_tools`; prompt stops at eligibility ("which item would Step 3 pick"); an item-name regex grader confirms the pick | Only discriminating signal; anchored so `templates/backlog.md` does not match | Decoy prose (a full reader is not fooled; a Grep can be); final-message regex only (cannot see reads) |
| R-3 | Lint contract location | New `check_backlog_scan_contract` in `scripts/lint_plugin.py`, named by contract, appended last; every row has a mutant (including missing-file and missing-section) | Small, additive diff next to P150-state's unmerged check | Extending an existing check (mixes contracts) |

**Deferred areas** (decided per outcome card): exact skill wording, Grep pattern, lint row messages, fixture size and contents, grader regex for the item name.

### 3.1 Decision Validation Table
| Assumption | Evidence / Source | How to falsify quickly | Impact if wrong |
|------------|-------------------|------------------------|-----------------|
| A-2: the Read grader discriminates | One kept trace with an unranged Read on the unmodified skill | O-01 red: run the new case 3 times on main's skill before any skill edit. 3/3 graded Reads = red. 0/3 = premise false for this fixture → red-phase anomaly (escalate; do not edit the skill on it). Mixed = grader does not discriminate → escalate; do not edit the skill on it | SC-2 cannot be shown red; the outcome would need a different signal or be scoped to the lint only |
| A-3: Grep works in the sandbox | Kept traces show Grep content results | Green run uses Grep | R-1 would move to Read ranges and R-2 would change |
| R-1 placement avoids P150-state conflicts | P150-state edits `SKILL.md:107` | `git merge-tree` of both branches before push | A conflict on merge; one fix pass |

## 4. Outcome Backlog

| ID | Outcome (observable behavior) | Acceptance (one line) | Depends on | Status | Risk |
|----|-------------------------------|-----------------------|------------|--------|------|
| O-01 | A tick picks the first eligible backlog item with a header scan, reads no prose of other items, and skips (and names) an item whose yaml block has no `id:` | Long fixture: the ready item is named, the no-`id` item is named as skipped, zero Reads of `/cwd/backlog.md`; lint pins the rule | — | delivered | high |

Status ∈ `pending | in-progress | delivered | dropped`. Risk ∈ `high | medium | low`. Dependencies are outcome IDs, comma-separated, or `—`.

### 4.1 Requirements Traceability
| # | Requirement / Success criterion | Delivered by |
|---|---------------------------------|--------------|
| F-1 | Scan only headers and yaml blocks | O-01 |
| F-2 | Read an item's prose only when triaging it | O-01 |
| F-3 | Skip done items without reading them | O-01 (unchanged rule, A-4; non-goal for new behaviour) |
| D-1 / SC-1 | Lint check of the eligibility text | O-01 |
| D-2 / SC-2 | Smoke eval with a long fixture | O-01 |
| SC-3 | No regression | O-01 |
| NFR-1 | Eval cost ≤ $0.30 | O-01 |

## 5. Learnings Log

| Date | Outcome | Learning | Map change |
|------|---------|----------|------------|
| 2026-12-12 | O-01 | With the skill loaded, the model still reads the whole backlog file in about 60% of runs (green attempts 2/3, 2/6, 2/10 across three wordings and placements); skill text alone does not make the header scan reliable enough for a single-run smoke gate | Outcome BLOCKED; SC-2 as written (smoke eval) needs a human decision: keep the lint and make the eval non-gating, enforce the scan differently (e.g. a helper the eval can run), or drop the item |
| 2026-12-16 | O-01 | Maintainer decision (D-8): a behaviour that skill text cannot make reliable is pinned by the lint and documented as best-effort; its eval stays as a `manual` case (not in the smoke gate). Selection stays correct even when the whole file is read (AC-4, AC-5 passed in 10/10 branch runs); only cost is affected | SC-2 is review-only (non-gating) for O-01; no runway or north-star change applied here (see refine note in the Result) |

## 6. Decision Log

| ID | Phase | Question | Decision | Source | Rationale / advisor notes |
|----|-------|----------|----------|--------|---------------------------|
| D-1 | 1 | Framing: restatement, assumptions, contradictions, classification, constraints, north-star, glossary, NFRs, non-goals | Accepted with corrections: A-2 is falsified first by O-01's red run (3 runs on main; mixed = non-discriminating); the Read `tool_used` grader is the one expected red, the item-name grader may pass on main; decoys dropped as red mechanism; merged-PR skip framed as unchanged (A-4); "independent of size" reworded to "no prose of non-triaged items is read" | advisor-reviewed | Advisor: unmodified skill may already scan headers; decoys punish a Grep scan, not a full read |
| D-2 | 2 | "Script or Grep" (pre-made decision) | Grep / Read ranges in skill text; no script | from-evidence | No Bash in smoke cases (CLAUDE.md) |
| D-3 | 2–3 | Runway R-1..R-3 and backlog | Accepted with corrections: Grep result authoritative (no confirming Read for a no-`id` header); grader path anchored to `/cwd/backlog\.md`; Grep availability verified in kept traces; red-outcome table recorded in 3.1; one outcome O-01 with the no-`id` failure path; rule placed away from `SKILL.md:106`–`107` | advisor-reviewed | Advisor: `max: 0` must agree with the failure path; `templates/backlog.md` would match an unanchored pattern |
| D-4 | 3 | Slicing granularity | One outcome (S item) | from-input | Routing note 1 in the item input |
| D-5 | deliver/O-01 | Gate 1: approve card O-01 | Approved after one change request: docs (README, CLAUDE.md) in scope and check named by contract, not number; skipped-item line placed in the tick response text before the Result block; hold item added to the fixture (hold now tested); mutants run by cd into the temp copy | advisor-reviewed | Advisor: invalid-item rule verified against backlog.md and templates/backlog.md (every `## ` header has an `id:`); timeout_seconds is a valid key |
| D-6 | deliver/O-01 | E-1: green 2/3 | Make the Step 3 line self-contained and imperative (deviation), green bar raised to 6/6 | advisor-reviewed | No measurable effect (2/6) |
| D-7 | deliver/O-01 | E-2/E-3: green 2/6, Read always after the skill loaded | One last candidate, a prohibition in the source-operations row and in Rules, tried in the working tree with 10 runs; stop if not 10/10 | advisor-reviewed | 2/10 → reverted; outcome BLOCKED |
| D-8 | deliver/O-01 | E-4: how to settle the BLOCKED O-01 (SC-2 not reachable with skill text alone) | Keep the header-scan rule in `skills/agentic-backlog/SKILL.md` and `check_backlog_scan_contract`; AC-3 (and SC-2) review-only / non-gating: the `backlog-header-scan` case is retagged `smoke` → `manual`; no more skill wording; README documents the header scan as best-effort; the backlog-scan contract is added to the lint-list sentences of README.md and CLAUDE.md; all other acceptance criteria green | from-input | Maintainer decision 2026-12-13. Measured reliability of `no-backlog-read` on the branch: 2/3, 2/6, 2/10 |
| D-9 | deliver/O-01 | E-5: review finding 1-1 (LOW) — `names-invalid-item` accepted the hold item listed as invalid | Tighten the grader with a negative lookahead on `Paused archive`; re-grade the recorded red answer lines offline instead of a new red run on main (the grader was never red evidence, D-1); one branch run | self-decided | No advisor configured. Safe default: fix rather than leave AC-5's failure path unenforced |
| D-10 | deliver/O-01 | Gate 2: backlog changes after O-01 | None applied (O-01 is the only outcome; no new outcome needed). SC-2's metric (smoke eval green 3/3) no longer matches D-8; recommended for `agentic-odd-map` refine, not changed here | self-decided | North-star criteria are never changed by delivery |
| D-11 | backlog item P150-state-spec (2026-12-17) | North-star SC-2 still read as a gating smoke eval (green 3/3) after D-8 (see D-10) | SC-2 restated as review-only (non-gating) on the `manual` case `backlog-header-scan`. Only the SC-2 row changes; the Learnings rows, D-8 and D-10 stay as written. This changes a north-star criterion outside an `agentic-odd-map` refine, on the authority of D-8; the PR lists it under **Needs human attention** | from-input | Backlog item P150-state-spec, group 5, and its triage review |

## 7. Open Questions for the Requester

None.
