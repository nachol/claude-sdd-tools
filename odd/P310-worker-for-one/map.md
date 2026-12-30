# Outcome Map — Deliver a single unit in a worker

**Slug:** P310-worker-for-one   **Created:** 2026-12-30   **Last refined:** 2026-12-30

## 1. Goal

### 1.1 Problem
With `max_parallel` above 1, a batch of two or more delivers in workers, so the specification, plan and implementation stay out of the coordinator's thread. A batch of one still runs in that thread, which under `/loop` and `/goal` carries every earlier unit and is read whole by each advisor consultation.

### 1.2 North-star Outcome
With the option on, a batch of one unit is delivered by a worker, and the coordinator's thread does not carry its delivery.

| # | Success Criterion | Metric | Verification Method |
|---|-------------------|--------|---------------------|
| SC-1 | With the option off, the loop behaves as before | the existing parallel eval case passes with its files unchanged | test: eval case |
| SC-2 | With the option on, a batch of one goes through a worker, and a dead worker is recovered by the existing rules | a new eval case passes | test: eval case |

### 1.3 Assumptions
| # | Assumption | Status | Evidence / Accepted risk |
|---|-----------|--------|--------------------------|
| A-1 | A worker has the advisor and the Skill tool and can launch role agents | validated | probes in the validation table of `specs/parallel-delivery/spec.md` |
| A-2 | The waiting, recovery and post-delivery rules apply to a batch of one | validated | they key on the `worker: true` entry, not on the batch size |
| A-3 | The batch helper accepts a limit of 1 | validated | run with `"max": 1`: one `run`, the rest `wait (full)` |
| A-4 | The usage sync counts a worker's transcript | validated | `scripts/agentic_usage.py` reads the session's subagent transcripts |

## 2. Framing

### 2.1 Constraints
- **Hard:** `skills/agentic-backlog/SKILL.md` does not grow (it is at its lint ceiling). The repository's `agentic-backlog.yaml` does not change. The option is off by default.
- **Soft:** one outcome — a second one would need a second full eval run.

### 2.2 Non-Functional Requirements
No NFRs specified.

### 2.3 Glossary
| Term | Definition |
|------|-----------|
| Batch of one | A selection in which exactly one unit gets `run`, whatever `max_parallel` is |

### 2.4 Non-goals
- Moving fix passes, re-gates or the gate out of the coordinator.
- Changing the batch helper.
- Measuring the saving (a follow-up by a person, stated in the backlog item).
- Updating the copy of the parallel reference inside the old plan of `specs/parallel-delivery`.

### 2.5 Conventions
- **Language / tooling:** markdown skills and references, stdlib Python lint; `python3 -I scripts/lint_plugin.py`; eval cases under `evals/`.
- **Module layout / naming:** the rule lives in `references/backlog-parallel.md`; no new reference file.
- **Defensive programming baseline:** every outcome MUST comply with `${CLAUDE_PLUGIN_ROOT}/references/defensive-programming.md`. Each outcome card's Contract declares, per exposed symbol, the validated inputs, the failure modes mapped to declared errors, and the invariants maintained; each card has at least one failure-path acceptance criterion.

## 3. Architecture Runway

| # | Decision | Choice | Rationale | Discarded alternatives (reason) |
|---|----------|--------|-----------|---------------------------------|
| R-1 | The option | A boolean key `worker_for_one` in `agentic-backlog.yaml`, default `false`; an invalid value warns and is treated as `false` | explicit and off by default | a `max_parallel` value (changes its meaning) |
| R-2 | How the loop learns of it | The key is named in the existing `max_parallel` row of the loop skill, which adds it to the condition that reads the parallel reference; the reference validates it | the core has no spare bytes and the neighbouring rows are pinned in place | a row of its own |
| R-3 | What the rule keys on | The batch size, not `max_parallel`: a batch of one under a higher limit also gets a worker | the reason is context size | only `max_parallel: 1` |
| R-4 | Single tick | No effect in a single tick, as `Pacing` defines it | that thread starts empty and ends its workers with it | applying it everywhere |
| R-5 | Decision D-8 of the parallel spec | Revised in place with the new reason | the spec states today's rule | a new spec |

**Deferred areas** (decided per outcome card): wording, the sentence cut from the loop skill, lint pins, eval case.

### 3.1 Decision Validation Table
| Assumption | Evidence / Source | How to falsify quickly | Impact if wrong |
|------------|-------------------|------------------------|-----------------|
| A batch of one needs no new recovery state | A-2 | run one unit with the option and kill its worker | a unit is left in flight |

## 4. Outcome Backlog

| ID | Outcome (observable behavior) | Acceptance (one line) | Depends on | Status | Risk |
|----|-------------------------------|-----------------------|------------|--------|------|
| O-01 | With `worker_for_one: true`, a batch of one is delivered by a worker under `/loop` or `/goal`; without it, nothing changes | new case passes, the existing parallel case passes unchanged | — | delivered | medium |

### 4.1 Requirements Traceability
| # | Requirement / Success criterion | Delivered by |
|---|---------------------------------|--------------|
| R-A | An option makes a batch of one use a worker, with the parallel rules unchanged, also at `max_parallel: 1` | O-01 |
| R-B | Decision D-8 is revised | O-01 |
| R-C | No effect in a single headless tick | O-01 |
| R-D | When worktree isolation is refused, the coordinator delivers | O-01 |
| R-E | Off by default | O-01 |
| SC-1, SC-2 | As in 1.2 | O-01 |

## 5. Learnings Log

| Date | Outcome | Learning | Map change |
|------|---------|----------|------------|
| 2026-12-30 | O-01 | The key also changes the kept-worktree recovery limit that the docs state | none |

## 6. Decision Log

| ID | Phase | Question | Decision | Source | Rationale / advisor notes |
|----|-------|----------|----------|--------|---------------------------|
| D-1 | 1 | Method | ODD, one outcome | advisor-reviewed | config keys went through ODD before |
| D-2 | 1 | Framing and non-goals | As above | advisor-reviewed | |
| D-3 | 2 | Runway | R-1 to R-5 | advisor-reviewed | the key is named inside the `max_parallel` row |
| D-4 | 3 | Slicing | One outcome | advisor-reviewed | |
| D-5 | deliver/O-01 | Gate 1: card approval | Approved after one change request (no paid run in a step, lint pins written by test-agent, unchanged-case demo) | advisor-reviewed | leaving units resumed by Step 1b out narrows the item: they are not a batch |
| D-6 | deliver/O-01 | Gate 2: backlog changes | None; the two unverifiable contract-sweep claims (eval cases pass) are deferred to the gate's runs | advisor-reviewed | |

## 7. Open Questions for the Requester

None.
