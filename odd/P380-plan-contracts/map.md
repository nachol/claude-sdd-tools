# Outcome Map — Plans declare contracts, not file contents

**Slug:** P380-plan-contracts   **Created:** 2026-12-30   **Last refined:** 2026-12-30

## 1. Goal

### 1.1 Problem
A plan or card can hold the whole text of a file it asks for. Each sentence of the copy is a claim the gate compares with the code, so a later fix of the file leaves the plan out of date and costs a fix pass. Every agent that reads the plan also reads the copy. The plan of `specs/parallel-delivery` carries the full text of a reference in one fenced block.

### 1.2 North-star Outcome
A plan or card written by `plan-agent` or `outcome-agent` declares contracts (names, signatures, values, formats, messages, rules, Done-when) and does not contain the text of the files it asks for.

| # | Success Criterion | Metric | Verification Method |
|---|-------------------|--------|---------------------|
| SC-1 | The limit check accepts signatures and short literals and rejects a whole file in a fence | self-test cases pass, including a file copy with nested fences | test: script self-test, run by the lint |
| SC-2 | Asked for a step whose text a lint check pins, `plan-agent` names the rule and the check and does not quote the text | new smoke case passes | test: eval case |
| SC-3 | Asked for a step that creates a reference file, `plan-agent` returns rules and no copy of the file | new smoke case passes | test: eval case |
| SC-4 | No existing gate behaviour changes | every `qga-*` case passes unchanged | test: eval cases |

### 1.3 Assumptions
| # | Assumption | Status | Evidence / Accepted risk |
|---|-----------|--------|--------------------------|
| A-1 | The copy in the cited plan was written by the plan writer | validated | the block is already in the spec-and-plan commit `febf6d4`; the delivery commit extended it |
| A-2 | Neither writer agent asks for file text today | validated | `agents/plan-agent.md` and `agents/outcome-agent.md` step formats ask for types and signatures; no rule forbids file text |
| A-3 | Plans and cards that exceed the limits are acceptable to reject at write time only | assumed | no rework data per file; the check never runs on existing files in lint |

## 2. Framing

### 2.1 Constraints
- **Hard:** the gate does not change. Python 3.8, standard library only. `skills/agentic-backlog/SKILL.md` is not touched. Existing over-limit plans must not turn lint red.
- **Soft:** one outcome — a second one would need a second full eval run.

### 2.2 Non-Functional Requirements
No NFRs specified.

### 2.3 Glossary
| Term | Definition |
|------|-----------|
| Fenced block | The lines between an opening fence of three or more backticks or tildes and the first later fence of the same character with at least that length. Shorter or other fences inside it are content |
| Step | A `## Step N.M` section of a plan or a `### Step N` section of a card |
| Pinned text | Text that a lint check requires word for word |

### 2.4 Non-goals
- Changing the quality gate.
- Rewriting existing plans or cards.
- How a delivery records an approved deviation.
- The after-delivery measurement in the README (a follow-up by a person).
- Changes to the delivery skills.

### 2.5 Conventions
- **Language / tooling:** markdown agents and stdlib Python helpers; `python3 -I scripts/lint_plugin.py`; eval cases under `evals/`.
- **Module layout / naming:** helpers in `scripts/`; each new smoke case has `covers.txt`; the new lint contract is named without a check number and described in the `CLAUDE.md` lint paragraph.
- **Defensive programming baseline:** every outcome MUST comply with `${CLAUDE_PLUGIN_ROOT}/references/defensive-programming.md`. Each outcome card's Contract declares, per exposed symbol, the validated inputs, the failure modes mapped to declared errors, and the invariants maintained; each card has at least one failure-path acceptance criterion.

## 3. Architecture Runway

| # | Decision | Choice | Rationale | Discarded alternatives (reason) |
|---|----------|--------|-----------|---------------------------------|
| R-1 | Where the limit is checked | A new helper in `scripts/` that measures lines per fenced block and per step, run by each writer agent on the plan or card file it wrote | the item asks for a check at write time | a gate step (the gate does not change) |
| R-2 | Lint's part | Runs only the helper's self-tests and pins the agents' rules | old plans must stay green | scanning `specs/` and `odd/` in lint (turns existing files red) |
| R-3 | Run condition | The helper runs only on a file the agent wrote; a reply-only run does not call it | smoke cases have no Bash or Write | running it on reply text |
| R-4 | Over the limit | One rewrite as rules; if still over, or if the helper cannot run, the agent says so in its report. Neither is a deviation, a pending decision or a blocker | bounded and does not change delivery status | looping until it passes; failing the delivery |

**Deferred areas** (decided per outcome card): limit values, helper interface and messages, self-test cases.

### 3.1 Decision Validation Table
| Assumption | Evidence / Source | How to falsify quickly | Impact if wrong |
|------------|-------------------|------------------------|-----------------|
| One block limit rejects the cited copy and accepts signature blocks | the copy is 117 lines; the median largest block per file is far smaller | measure all plans and cards with the helper | the limit needs a per-step rule too, or a different value |
| `${CLAUDE_PLUGIN_ROOT}` resolves in agent bodies | observed with an agent launch in this repository | launch the writer agent and read the command it runs | the agent cannot find the helper and only reports it |

## 4. Outcome Backlog

| ID | Outcome (observable behavior) | Acceptance (one line) | Depends on | Status | Risk |
|----|-------------------------------|-----------------------|------------|--------|------|
| O-01 | The writer agents write rules instead of file text, and a helper rejects a plan or card that holds a whole file in a fence | helper self-tests and two new smoke cases pass; `qga-*` cases pass unchanged | — | delivered | medium |

### 4.1 Requirements Traceability
| # | Requirement / Success criterion | Delivered by |
|---|---------------------------------|--------------|
| R-A | Agents declare what a step must make true and do not write the file; short contract literals are quoted | O-01 |
| R-B | One place per literal; pinned text is named by rule and check | O-01 |
| R-C | Limit per fenced block and per step, checked by script at write time | O-01 |
| R-D | A plan or card is not edited after delivery to copy what shipped | O-01, partly: see Open Question 1 |
| R-E | A step for a text file lists checkable rules | O-01 |
| SC-1 to SC-4 | As in 1.2 | O-01 |

## 5. Learnings Log

| Date | Outcome | Learning | Map change |
|------|---------|----------|------------|
| 2026-12-30 | O-01 | The 80-line block limit rejects 22 of 110 existing plans and cards; how often writers need the one rewrite is not measured | none |

## 6. Decision Log

| ID | Phase | Question | Decision | Source | Rationale / advisor notes |
|----|-------|----------|----------|--------|---------------------------|
| D-1 | 1 | Method and size | ODD, one outcome | advisor-reviewed | triage |
| D-2 | 1 | Are the delivery skills in scope | No; rules go in the two writer agents | advisor-reviewed | the plan writer is the origin (A-1); a ban in delivery with no way to record a deviation is unsafe |
| D-3 | 1 | Edit ban against the unchanged gate | No shipped text is pasted into a plan or card; the card change-request route stays as it is | advisor-reviewed | needs no gate change |
| D-4 | 1 | "Plans that caused no rework pass" against "the cited copy must fail" | The cited copy must fail; other existing files may be rejected | advisor-reviewed | no rework data per file |
| D-5 | 2 | Runway | R-1 to R-4 | advisor-reviewed | cannot-run and still-over stay report lines so existing cases do not change status |
| D-6 | 3 | Slicing | One outcome | advisor-reviewed | a split means a second full eval run |

| D-7 | deliver/O-01 | Gate 1: card approval | Approved after one change request (lint contract moved out of the steps, Step 1 done condition, mixed-file case) | advisor-reviewed | the card's step definition (`Step` headings of level 2 or 3) is a superset of the Glossary's |
| D-8 | deliver/O-01 | Block limit | 80 lines | from-evidence | blocks of 81 to 116 lines are mostly file or test-script text, including file copies of 87 and 98 lines; two contract blocks (83, 87) are also rejected and can be split per step |

| D-9 | deliver/O-01 | Contract change after Gate 1: two fence rules (list-item opener, backtick info string) and three self-test cases | Kept | advisor-reviewed | reviewed after the fact; came from the scoped review and the green stage |
| D-10 | deliver/O-01 | Gate 2 backlog changes | None | advisor-reviewed | the only outcome is delivered |

## 7. Open Questions for the Requester

| # | Question | Assumption adopted | Impact if wrong |
|---|----------|--------------------|-----------------|
| 1 | A plan edit made during delivery does not pass through `plan-agent`, so the writer rules do not reach it. Is that acceptable? | Yes for this item; how a delivery records a deviation is its own item | a plan can still receive pasted text at delivery |
| 2 | Is it acceptable that the limits reject some existing plans that caused no rework? | Yes, they are never re-checked | a new plan like them must be rewritten as rules |
