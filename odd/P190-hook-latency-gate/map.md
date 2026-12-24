# Outcome Map — Hook latency check that tolerates machine load

**Slug:** P190-hook-latency-gate   **Created:** 2026-12-24   **Last refined:** 2026-12-24

## 1. Goal

### 1.1 Problem
The lint requires each allowed hook call to run in under 50 ms of wall-clock time, as the median of 3 runs. On a loaded machine an unchanged hook takes longer, so the lint fails and a gate that runs it can block a unit that has no defect.

### 1.2 North-star Outcome
The lint's latency verdict depends on the hook, not on how busy the machine is.

| # | Success Criterion | Metric | Verification Method |
|---|-------------------|--------|---------------------|
| SC-1 | An unchanged tree reports no latency problem with the CPUs saturated | 0 latency failures over several consecutive runs, with more busy processes than CPUs | test: saturation runner |
| SC-2 | A really slow hook still fails the lint | a hook with an added 100 ms delay fails, quiet and saturated | test: slowed copy of the hook |
| SC-3 | The limit and the load discount are stated in one place | one definition, used by every latency check the lint runs | inspection |

### 1.3 Assumptions
| # | Assumption | Status | Evidence / Accepted risk |
|---|-----------|--------|--------------------------|
| A-1 | The lint runs two latency checks: the self-test harness and the wired-invocation runner under `odd/P160-hooks` | validated | `scripts/lint_plugin.py`, check 18 |
| A-2 | The real regressions the check guards against block (network, a lazy fetch) rather than burn CPU | assumed | Accepted: the slowed copy uses a sleep |
| A-3 | Load up to about three times the CPU count is the range to tolerate | assumed | Above it a false failure is accepted |

## 2. Framing

### 2.1 Constraints
- **Hard:** the plugin version and `agentic-backlog.yaml` do not change; no new dependency.
- **Soft:** the lint stays about as fast as today on a quiet machine — relaxing it slows every gate.

### 2.2 Non-Functional Requirements
| # | Category | Requirement | Threshold | Verification |
|---|----------|-------------|-----------|--------------|
| NFR-1 | Performance | A latency row has a bounded number of samples | bound set by the card | inspection |

### 2.3 Glossary
| Term | Definition |
|------|-----------|
| Latency row | One timed allow case of a latency check |
| Saturated | More busy processes than CPUs |

### 2.4 Non-goals
- Making the hook faster.
- Detecting a hook that is slow only some of the time.
- Changing what the hook allows or blocks.

### 2.5 Conventions
- **Language / tooling:** Python 3 standard library, run with `-I -B`; lint `python3 -I scripts/lint_plugin.py`; no build.
- **Module layout / naming:** helpers under `scripts/`; delivery evidence under `odd/<slug>/outcomes/evidence/`.
- **Defensive programming baseline:** every outcome MUST comply with `${CLAUDE_PLUGIN_ROOT}/references/defensive-programming.md`. Each outcome card's Contract declares, per exposed symbol, the validated inputs, the failure modes mapped to declared errors, and the invariants maintained; each card has at least one failure-path acceptance criterion.
- A check never passes when it could not measure: fail closed.

## 3. Architecture Runway

| # | Decision | Choice | Rationale | Discarded alternatives (reason) |
|---|----------|--------|-----------|---------------------------------|
| R-1 | Measure that discounts load | The minimum wall-clock over a bounded number of samples, stopping at the first sample under the limit, against a fixed limit. The card sets the limit and the sample count from repeated runs | Load only adds time, so the fastest sample is the closest to the hook's own cost; an added delay is in every sample | median (no separation under load); ratio to a bare interpreter start (no separation); scaling the limit by load (lets the delay pass); CPU time (blind to a blocking delay); raising the limit on the median (fails SC-2); minimum minus a bare-start control (little extra margin at 15 samples and more runs — kept as the fallback if repeated runs do not separate) |
| R-2 | Where the rule is defined | One module that both latency checks load | SC-3 | two constants kept in step by a lint pin (two places) |

**Deferred areas** (decided per outcome card): module name and interface, limit, sample count, how the saturation runner loads the CPUs.

### 3.1 Decision Validation Table
| Assumption | Evidence / Source | How to falsify quickly | Impact if wrong |
|------------|-------------------|------------------------|-----------------|
| The minimum of 15 samples separates an unchanged hook from one delayed 100 ms | One run per condition: highest unchanged minimum 95 ms, lowest delayed minimum 137 ms, at light load, 1x and 3x saturation. With 3 samples the ranges overlapped (166 ms and 138 ms) | Repeat the saturation runner several times in a row | Use the control fallback of R-1 |

## 4. Outcome Backlog

| ID | Outcome (observable behavior) | Acceptance (one line) | Depends on | Status | Risk |
|----|-------------------------------|-----------------------|------------|--------|------|
| O-01 | The lint passes its latency checks on a saturated machine and still fails on a hook delayed 100 ms, with the rule stated once | Saturated runs pass several times in a row; the delayed copy fails; both checks use the one definition | — | delivered | high |

### 4.1 Requirements Traceability
| # | Requirement / Success criterion | Delivered by |
|---|---------------------------------|--------------|
| SC-1 | No latency problem when saturated | O-01 |
| SC-2 | A really slow hook still fails | O-01 |
| SC-3 | Limit and discount stated in one place | O-01 |

## 5. Learnings Log

| Date | Outcome | Learning | Map change |
|------|---------|----------|------------|
| 2026-12-24 | O-01 | 15 samples did not separate an unchanged hook from a delayed one at 3x saturation, and the R-1 bare-start fallback does not discount load; the card caps samples at 60 with a 110 ms limit | none |

## 6. Decision Log

| ID | Phase | Question | Decision | Source | Rationale / advisor notes |
|----|-------|----------|----------|--------|---------------------------|
| D-1 | 1 | Is the second latency check in scope? | Yes | from-evidence | SC-1 cannot hold without it (`scripts/lint_plugin.py`, check 18) |
| D-2 | 2 | Which measure discounts load? | Minimum over bounded samples (R-1) | advisor-reviewed | Ratio and medians did not separate in the measurement |
| D-3 | 2 | Where is the rule defined? | One shared module (R-2) | from-input | Success criterion 3 |
| D-4 | 3 | How is the work sliced? | One outcome; SC-1 verified above 1x saturation by a runner outside the lint | advisor-reviewed | A docs-only outcome would have no failure path |
| D-5 | deliver/O-01 | Gate 1: approve the O-01 card | Approved after five change requests: the rule lives in the self-test harness, one lint run in the saturation row, controls on the temporary copies, saturated timeout counts as failure, expected-green row declared | advisor-reviewed | A new module path that no eval case declares would force a full paid gate run |

## 7. Open Questions for the Requester

| # | Question | Assumption adopted | Impact if wrong |
|---|----------|--------------------|-----------------|
| Q-1 | Tolerating load about doubles the limit, so a hook that slows from about 40 ms to 90 ms at rest would pass. Is that acceptable against the hook's original "< ~50 ms added per tool call"? | Yes: the check guards against gross slowness; the hook's own requirement is unchanged | A moderate slowdown goes unnoticed; lower the limit and accept false failures |
