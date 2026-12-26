# Outcome Map — Eval graders that fail on wording

**Slug:** P300-flaky-graders   **Created:** 2026-12-26   **Last refined:** 2026-12-26

## 1. Goal

### 1.1 Problem
The maintainer pays a full suite run again when a single grader fails. `backlog-automerge-guard` `h-head-moved` failed two full runs and passed the other runs of the same branch. The failing answers were never read, because a suite run keeps no traces.

### 1.2 North-star Outcome
A grader failure that comes from wording alone no longer blocks the gate, and every failed gate run leaves the answer that failed where it can be read at no cost.

| # | Success Criterion | Metric | Verification Method |
|---|-------------------|--------|---------------------|
| SC-1 | A grader that failed on wording alone accepts every correct answer observed and still rejects wrong ones; `h-head-moved` is widened only from a failing line that was read | 0 misclassified rows in the probe table of each widened grader | test: offline probes over saved answers and wrong lines; eval runs of the case |
| SC-2 | After a failed gate run, the final answer of each failing case can be read without a new run | 1 file or path per failing case | test: helper self-test on a fixture result |
| SC-3 | A single failing grader has a written rule for what is run again | rule present in the gate reference | inspection and lint |

### 1.3 Assumptions
| # | Assumption | Status | Evidence / Accepted risk |
|---|-----------|--------|--------------------------|
| A-1 | The failure can be reproduced by repeating the single case | assumed | about 2 failures in 10 observed runs. Cap: 10 runs; if none fails, record "not reproduced" |
| A-2 | A run keeps its trace only with `--keep-temp` | validated | `tracePath` of the latest suite result no longer exists; `--keep-temp` is documented in `claude plugin eval --help` |
| A-3 | The skill pins no fixed wording for a moved head | validated | `references/backlog-rest-fallbacks.md`, **Moved head**: "name the reason in the report". `merge refused:` is pinned, this line is not |

## 2. Framing

### 2.1 Constraints
- **Hard:** `agentic-backlog.yaml` and the plugin version may not change; `skills/agentic-backlog/SKILL.md` stays at or below its size ceiling; never the full suite for the reproduction.
- **Soft:** eval spending for the item near US$8–12 — going over needs the user's OK.

### 2.2 Non-Functional Requirements
| # | Category | Requirement | Threshold | Verification |
|---|----------|-------------|-----------|--------------|
| NFR-1 | Cost | Reproduction runs | at most 10 runs of one case, about US$3.30 | the run log |

### 2.3 Glossary
| Term | Definition |
|------|-----------|
| Trace | The `trace.jsonl` of one eval run; its `result` record holds the final answer |
| Probe table | Answers and wrong lines checked offline against a grader pattern |

### 2.4 Non-goals
- Rewriting other graders that have not failed.
- Publishing traces or answers of gate runs to the repository or to a PR. Answers to a synthetic eval fixture may be kept in the repository as test input.
- Retrying a failed grader until it passes.

### 2.5 Conventions
- **Language / tooling:** markdown and Python standard library; lint `python3 -I scripts/lint_plugin.py`; evals with `claude plugin eval`.
- **Module layout / naming:** see `CLAUDE.md`.
- **Defensive programming baseline:** every outcome MUST comply with `${CLAUDE_PLUGIN_ROOT}/references/defensive-programming.md`. Each card has at least one failure-path acceptance criterion.

## 3. Architecture Runway

| # | Decision | Choice | Rationale | Discarded alternatives (reason) |
|---|----------|--------|-----------|---------------------------------|
| R-1 | Where the grader fix goes | Follow the observed line: the grader alone when the line states the moved head in other words; the skill text when the line leaves it out | a wider pattern must not hide a reporting gap | widen blind (cause unknown) |

**Deferred areas** (decided per outcome card): grader form, how an answer is kept, what is rerun.

### 3.1 Decision Validation Table
| Assumption | Evidence / Source | How to falsify quickly | Impact if wrong |
|------------|-------------------|------------------------|-----------------|
| The observed line shows which side is at fault | A-1 | read the failing line | O-01 ends without a grader change |

## 4. Outcome Backlog

| ID | Outcome (observable behavior) | Acceptance (one line) | Depends on | Status | Risk |
|----|-------------------------------|-----------------------|------------|--------|------|
| O-01 | The `*-no-counters` graders of `backlog-automerge-guard` pass `exactly none` and fail a counter change or an event | probe over saved answers and wrong lines has 0 misclassified rows | — | delivered | low |
| O-02 | After a failed gate run the maintainer reads the failing answer without paying for another run (dropped by the requester: traces are kept through --keep-temp in the eval commands, so no code is needed) | helper self-test on a fixture result writes the answer of each failing case | O-01 | dropped | medium |
| O-03 | The gate applies a written rule to a single failing grader instead of running the whole suite again (dropped by the requester: rerunning a failed grader would weaken the gate) | the gate reference states the rule and lint pins it; a grader is never retried until it passes | O-02 | dropped | high |
| O-04 | `h-head-moved` passes correct answers about a moved head and fails answers that do not report it (dropped: not reproduced in 11 runs after the two failures; its pattern is unchanged) | the failing line is read from a kept answer | O-02 | dropped | medium |

### 4.1 Requirements Traceability
| # | Requirement / Success criterion | Delivered by |
|---|---------------------------------|--------------|
| SC-1 | find the failing line; fix the grader without loosening it | O-01 |
| SC-2 | keep the failing answer of a gate run | O-02 |
| SC-3 | decide what the gate does with one failing grader | O-03 |

## 5. Learnings Log

| Date | Outcome | Learning | Map change |
|------|---------|----------|------------|
| 2026-12-26 | O-01 | `h-head-moved` passed 10/10 (not reproduced); five other graders of the case failed on `exactly none` | O-01 reshaped to them; O-04 added for `h-head-moved`, after O-02 |

## 6. Decision Log

| ID | Phase | Question | Decision | Source | Rationale / advisor notes |
|----|-------|----------|----------|--------|---------------------------|
| D-1 | 1 | How to route and order the work | ODD; grader fix first, answer retention second, gate policy last | advisor-reviewed | the fix can land without the gate change, and its gate selects one case |
| D-2 | 2 | Grader or skill text | follow the observed line | advisor-reviewed | R-1 |
| D-3 | 3 | Reproduction budget | 10 runs cap, all traces kept, no full suite | advisor-reviewed | NFR-1 |
| D-4 | 1 | Outcomes O-02 and O-03 kept apart | yes; merge them if each would select many cases | from-evidence | 8 cases cover the gate reference |
| D-5 | deliver/O-01 | Do non-goal 2.4 answers cover the saved answers of this case? | no: 2.4 is about gate-run output; answers to a synthetic eval fixture are kept as test input | advisor-reviewed | temp paths in them are written as TMPDIR/ |
| D-6 | deliver/O-01 | What O-01 changes after "not reproduced" | the five *-no-counters graders that failed on `exactly none`; h-head-moved stays | advisor-reviewed | card gate approved |
| D-7 | deliver/O-01 | Backlog changes after the delivery | reshape the O-01 row; add O-04 after O-02 | advisor-reviewed | Gate 2 |
| D-8 | refine | SC-1 and non-goal 2.4 after O-01 | SC-1 covers any grader that failed on wording; 2.4 is about gate-run output | from-evidence | recommended by the O-01 delivery |
| D-9 | refine | Does O-04 stay pending? | no: dropped. It could only run when a gate run happened to fail on that grader | advisor-reviewed | 0 failures in 11 runs after the two seen |
| D-10 | refine | Cost of O-02 as a new script | a path under scripts/ that no case declares forces the full suite, about US$6.3; the requester decides whether to go on | from-evidence | decide() of the affected-cases helper |
| D-11 | refine | Do O-02 and O-03 go on? | no: add --keep-temp to the eval commands and drop both | from-input | requester's choice; SC-3 is not pursued |

## 7. Open Questions for the Requester

None. `--keep-temp` was approved and added to the eval commands.
