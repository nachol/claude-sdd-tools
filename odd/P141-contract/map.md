# Outcome Map — Exhaustive contract fidelity

**Slug:** exhaustive-contract-fidelity   **Created:** 2026-12-12   **Last refined:** 2026-12-12

## 1. Goal

### 1.1 Problem
Users of the backlog loop see the same unit fail the quality gate several times in a row, each round on a *different* contract statement that does not match the code (an exit code, an event type written to a log, a regex). In a test project one item needed three gate rounds for this alone. Check 4 (Contract fidelity) of `quality-gate-agent` is a one-line instruction, so the agent reports the mismatches it happens to notice instead of walking the whole contract; `docs-agent` has no systematic sweep either, so drift introduced on the documentation side also reaches the gate. Each extra round costs a fix pass, a full gate run and eval money.

### 1.2 North-star Outcome
One gate run reports every checkable claim of the governing artifact with a verdict, so every contract mismatch is found in the same round; `docs-agent` runs the same sweep before an outcome or plan closes and fixes doc-side drift.

| # | Success Criterion | Metric | Verification Method |
|---|-------------------|--------|---------------------|
| SC-1 | All contract mismatches surface in one gate run | On a fixture with ≥ 6 claims of which 3 are violated (≥ 1 violated claim outside the Contract section), one run lists every claim with its verdict and FAILs listing all 3 mismatches | test: new smoke eval case, one regex grader per claim row + verdict; the case fails on the unmodified 1.4.0 agent |
| SC-2 | docs-agent reports doc-side drift with the same sweep | On a fixture whose README contradicts the code on ≥ 2 claims, docs-agent's report lists both as doc-side drift with file:line | test: new smoke eval case (read-only), regex graders |
| SC-3 | The sweep actually runs in deliveries | Every delivery skill passes the governing artifact path to docs-agent and asks for the contract sweep | inspection: lint check over the four delivery skills |
| SC-4 | No regression | Existing smoke evals pass, lint exits 0 | test: the repository gate (`agentic-backlog.yaml`) |

### 1.3 Assumptions
| # | Assumption | Status | Evidence / Accepted risk |
|---|-----------|--------|--------------------------|
| A-1 | Nothing parses the check-4 evidence cell | validated | grep: only README.md describes it; `agentic-backlog` parses `Overall` and `Failures for fix pass` only |
| A-2 | The 1.4.0 agent can already list several mismatches in one run | validated | `qga-catches-weakened-test` run (2026-12-12) showed one check-4 row naming two mismatches — hence acceptance grades the inventory shape, not a mismatch count |
| A-3 | docs-agent produces its sweep report in an eval that grants no Write/Edit | assumed | falsified cheaply in O-02's red phase; if wrong, the acceptance moves to the report text the agent returns before attempting edits |
| A-4 | Extending the Result block with a claims table does not break `agentic-backlog`'s parsing | validated | the skill reads `Overall` and the fix list; the fix list stays the last item |

## 2. Framing

### 2.1 Constraints
- **Hard:** the Quality Gate Result keeps its parsed fields (`Overall`, the checks table, `Failures for fix pass` as the last item).
- **Hard:** eval cases are Bash-free, `runs: 1`, ≤ ~$0.30, tagged `smoke`; graders deterministic where possible (CLAUDE.md).
- **Hard:** `agentic-backlog.yaml` is not changed (human-only gate config).
- **Hard:** no other project is named in repository content (public repository).
- **Soft:** no new grader types — keep to `regex` / `tool_used`; an `llm` grader only if no pattern can express a check.

### 2.2 Non-Functional Requirements
| # | Category | Requirement | Threshold | Verification |
|---|----------|-------------|-----------|--------------|
| NFR-1 | Cost | Each new eval case | ≤ ~$0.30 per run | eval report cost column |

### 2.3 Glossary
| Term | Definition |
|------|-----------|
| Contract claim | Any checkable statement about observable behavior or interface in the governing artifact (spec/plan or map/card) — in the Contract section, success/acceptance criteria or prose: exposed names and signatures, error kinds, exit codes, event/log types, output formats, regexes, config fields and defaults |
| Claim inventory | The table of every contract claim with its source location, the implementing code location and a verdict |
| Verdict | `match` (code does what the claim says), `mismatch` (code does something else), `missing` (no implementing code found), `unverifiable` (cannot be decided from the code — a FAIL under the skeptical stance) |
| Doc-side drift | Documentation that contradicts the code while the code matches the governing artifact |
| Code-side drift | Code that contradicts the governing artifact (docs-agent reports it, never "fixes" docs to match wrong code) |

### 2.4 Non-goals
- Changing checks 1–3 of `quality-gate-agent`.
- Linting agent prose for "quality".
- Detecting extra exposed symbols through the inventory (the existing check-4 rule for extra symbols stays as it is).
- Running agents with Bash or Write in the gate.

### 2.5 Conventions
- **Language / tooling:** markdown plugin (skills, agents, references, templates); gate = `python3 -I scripts/lint_plugin.py` + `claude plugin eval . --tag smoke --ablation none --runs 1 --trust-plugin --no-publish --scaffold --threshold 1`.
- **Module layout / naming:** agents in `agents/*.md`, shared references in `references/*.md`, eval cases in `evals/<case>/` (`prompt.md`, `graders/*.md`, optional `case.yaml` + `fixture.sh`).
- **Defensive programming baseline:** every outcome MUST comply with `${CLAUDE_PLUGIN_ROOT}/references/defensive-programming.md`. Each outcome card's Contract declares, per exposed symbol, the validated inputs, the failure modes mapped to declared errors, and the invariants maintained; each card has at least one failure-path acceptance criterion.
- All repository content in English; Result-block field names and enums always English.

## 3. Architecture Runway

| # | Decision | Choice | Rationale | Discarded alternatives (reason) |
|---|----------|--------|-----------|---------------------------------|
| R-1 | Where the claim inventory appears in the gate output | A `Contract claims` table inside the Quality Gate Result block, after the checks table and before `Failures for fix pass`; columns `C-n · Claim · Source (artifact:line) · Code (file:line) · Verdict`; check-4 rows summarize it (one FAIL row per non-match) | Keeps the parsed fields intact and the fix list last; gives graders one row per claim | One checks-table row per claim (mixes summary and inventory, bloats the table) |
| R-2 | Where the sweep is defined | Shared reference `references/contract-sweep.md` (claim categories, extraction procedure, verdict rules) read by both agents; the table columns and verdict enum are also written inline in each agent's Output section | One definition avoids drift between the agents; inline format keeps deterministic graders independent of whether the agent fetched the reference | Duplicated procedure inline in each agent (drifts); format only in the reference (graders at threshold 1.0 would depend on a fetch) |

**Deferred areas** (decided per outcome card): exact wording of the claim categories, the docs-agent report format, eval fixture contents, the lint check's exact matching rule.

### 3.1 Decision Validation Table
| Assumption | Evidence / Source | How to falsify quickly | Impact if wrong |
|------------|-------------------|------------------------|-----------------|
| A claims table keeps `agentic-backlog` parsing intact | A-4 | O-01 runs the existing `qga-catches-weakened-test` case, which parses the same block | Gate misreads `Overall` → loop regressions |
| The 1.4.0 agent cannot emit per-claim verdict rows | A-2 + output format | O-01 red phase: run the new case before editing the agent | Red phase not red → acceptance must be reshaped |
| docs-agent reports without Write | A-3 | O-02 red phase | O-02 acceptance moves to the returned report |

## 4. Outcome Backlog

| ID | Outcome (observable behavior) | Acceptance (one line) | Depends on | Status | Risk |
|----|-------------------------------|-----------------------|------------|--------|------|
| O-01 | A gate run on a deliverable lists every contract claim of its governing artifact with a verdict and FAILs listing every mismatch (walking skeleton: shared reference + gate output format + new smoke eval) | New smoke eval (≥ 6 claims, 3 violated in low-salience categories, ≥ 1 outside the Contract section): one regex per claim row with its verdict passes, failing first on the unmodified agent; a claim with no implementing code gets `missing` | — | delivered | high |
| O-02 | Before an outcome or plan closes, docs-agent runs the same sweep against the docs, reports doc-side drift with file:line and fixes it, and the delivery skills pass it the governing artifact | New read-only smoke eval: README contradicting the code on ≥ 2 claims → both reported as doc-side drift; code contradicting the spec → reported as code-side drift, docs not changed; lint confirms the four delivery skills pass the artifact path and ask for the sweep | O-01 | delivered | medium |

Status ∈ `pending | in-progress | delivered | dropped`. Risk ∈ `high | medium | low`. Dependencies are outcome IDs, comma-separated, or `—`.

### 4.1 Requirements Traceability
| # | Requirement / Success criterion | Delivered by |
|---|---------------------------------|--------------|
| Change 1 (gate check 4 enumerates every claim) / SC-1 | O-01 |
| Change 2 (docs-agent sweep before close) / SC-2 | O-02 |
| SC-3 (sweep runs in deliveries) | O-02 |
| SC-4 (no regression) | O-01, O-02 |
| Item SC 1 (new eval, all three mismatches in one run) | O-01 |
| Item SC 2 (existing smoke evals + lint pass) | O-01, O-02 |

## 5. Learnings Log

| Date | Outcome | Learning | Map change |
|------|---------|----------|------------|
| 2026-12-12 | O-01 | 1.4.0 already found every mismatch in one round on the fixture; the value is the exhaustive per-claim inventory. Bare-digit regex graders collide with claim ids; fix entries must quote their claim to be gradeable. Eval cost ~$0.33/run | none — O-02 unchanged (reuse the verbatim-quoting and claim-naming rules) |
| 2026-12-12 | O-02 | Delivered as carded (2 steps). Patterns must be row-confined (`[ \t]`, `[^\n]`); a lint guard for a clause must test the clause alone; routing to a generic failure path inherits its options (re-run excluded). New case ~$0.33/run | none — no pending outcomes remain |

## 6. Decision Log

| ID | Phase | Question | Decision | Source | Rationale / advisor notes |
|----|-------|----------|----------|--------|---------------------------|
| D-1 | 1–3 | Framing, runway and slicing (one batched consultation for a size-M item) | As written in sections 1–4 | advisor-reviewed | Advisor amendments adopted: claims defined beyond the Contract section; verdicts add `unverifiable`; extra-symbol rule kept; format inline in each agent; claims table before the fix list; red phase graded per claim row incl. `match` rows; docs-agent invocation checked |
| D-2 | 1 | Is the "no change to delivery skills" non-goal valid? | No — dropped; O-02 includes passing the governing artifact to docs-agent | from-evidence | grep: agentic-implement / agentic-odd-deliver / spec-implement / odd-deliver launch docs-agent without the spec or card path |
| D-3 | 1 | Repository content naming | Refer to the reporting project generically | from-input | User instruction 2026-12-12 (public repository) |
| D-4 | deliver/O-01 | Gate 1: approve the O-01 card? | Approved with change request: verdict cells may be bold/backticked; Claim cell quotes artifact literals verbatim; exit-status graders anchored on the literal 7; after Green the case must pass all graders in 3/3 runs (fix by tightening the agent, never by loosening graders); cost > ~$0.30 recorded as deviation | advisor-reviewed | Stability matters because the case joins the repo gate at threshold 1.0 with runs: 1 |
| D-5 | deliver/O-02 | J-6 (code-side/unverifiable rows in delivery) and Gate 1: approve the O-02 card? | J-6: `code-side` rows → review finding fixed with the skill's existing rules; `unverifiable` rows → existing Agent Failure path (agentic) / ask the user (interactive); docs-agent is not re-run after the fix, Close's final test run re-verifies; lint check 8 also requires the token `code-side` on the canonical line. Gate 1: approved with change request — AC-2 reworded to what the grader proves; prompt leak check; every grader must fail on the unmodified agent's real output; offline Python+Node variant checks (row-confined, bold/backticked cells, `fixed:` and `not fixed:`) before Red; lint check 8 moves into Red (2 steps); minimal fixture; cost > ~$0.30 recorded as deviation | advisor-reviewed | Clause without a failing-first test would violate CLAUDE.md; `unverifiable` has no implement-agent fix; AC-2 must not claim what a read-only run cannot observe |

## 7. Open Questions for the Requester

None.
