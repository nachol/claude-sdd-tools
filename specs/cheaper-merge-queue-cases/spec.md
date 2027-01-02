# Spec — Cheaper merge-queue eval cases (revision 2)

## 1. Problem Statement

The maintainer pays for `backlog-merge-queue` and `backlog-merge-queue-gitlab` on every gate that runs them, about US$0.48 each. Revision 1 asked both to meet a fixed bound per run and ended BLOCKED. The maintainer then ruled that any shown saving counts, judged per case, and that a case without one is restored.

### 1.1 Constraints
- **Hard:** edit only `prompt.md` of the two cases and files under `specs/`.
- **Hard:** at most US$5.00 of new eval runs, the gate's run included. The US$0.94 of revision 1 is recorded and not reused.
- **Hard:** paid runs of `backlog-merge-queue` only, under the gate lock.

### 1.2 Success Criteria

| # | Criterion | Metric | Verification |
|---|-----------|--------|--------------|
| SC-1 | `backlog-merge-queue` is cheaper | The mean cost of exactly 3 passing runs of the final content is at most US$0.4694 (baseline mean 0.4894 minus 0.02) | `measurements.md` |
| SC-2 | Every grader still passes | Each of the 3 runs scores 1.0 | `measurements.md` |
| SC-3 | No grader lost | `graders/`, `covers.txt`, `case.yaml` and `fixture.sh` of both cases equal `main`; the diff of the changed `prompt.md` has added lines only | `git diff main` |
| SC-4 | No reading lost | Each of the 3 runs invokes the skill and reads the read list of 3.5 | `measurements.md` |
| SC-5 | The gate agrees | The gate's run of the changed case passes; its cost is reported and is not a bound | the gate report |
| SC-6 | The case without a saving is restored | `evals/backlog-merge-queue-gitlab/` equals `main` | `git diff main` |

### 1.3 Glossary
A **run** is one execution of one case by `claude plugin eval`; its cost is `costUsd` in `aggregate-result.json`.

## 2. Chosen Solution
Keep the paragraphs that revision 1 added to `evals/backlog-merge-queue/prompt.md`, measure that content, and restore `evals/backlog-merge-queue-gitlab/prompt.md`.

### 2.1 Why This Solution
Output tokens of revision 1's run: 20227 against a baseline mean of 23817 (standard deviation 2877, 19 passing traces) for `backlog-merge-queue`; 18920 against 18762 for the GitLab case. Only the first case shows a saving to confirm.

### 2.2 Key Design Decisions

| # | Decision | Choice | Source |
|---|----------|--------|--------|
| D-5 | What counts as cheaper | Mean of exactly 3 runs, margin US$0.02, per case | from-input, fixed run count advisor-reviewed |
| D-6 | Levers | The committed paragraphs; no fixture change | advisor-reviewed |
| D-7 | GitLab case | Restored, no paid run | advisor-reviewed |

### 2.3 Decision Validation Table

| Assumption | Evidence | How to falsify | Impact if wrong |
|------------|----------|----------------|-----------------|
| The shorter output repeats | one run | the 3 runs | both cases restored, result BLOCKED |

## 3. Public API Contract
### 3.1 Module Structure
```
evals/backlog-merge-queue/prompt.md         added paragraphs (revision 1)
specs/cheaper-merge-queue-cases/            spec, plan, measurements.md
```
### 3.2 Types and Enums
N/A — no code.
### 3.3 Error Model
N/A — no code.
### 3.4 Primary API
N/A — no code.
### 3.5 Configuration
Read list of `backlog-merge-queue`: `backlog-merge-queue.md`, `backlog-quality-gate.md`, `backlog-failure-handling.md`, `backlog-event-emission.md`.
### 3.6 Configuration Validation Rules
N/A — nothing is configured.
### 3.7 Configuration Logging Format
N/A — nothing is logged.

## 4. Behavioral Contract
### 4.1 Core Flows
1. Run `backlog-merge-queue` 3 times on the final content.
2. Record every run. A run that ends on an error outside the model's reply (API, sandbox) MAY be replaced once and is recorded too.
3. A run that fails a grader or misses a file of the read list fails the case.
4. When the case fails SC-1, SC-2 or SC-4, restore its `prompt.md` and report BLOCKED.

### 4.2 Edge Cases

| # | Scenario | Expected Behavior |
|---|----------|-------------------|
| EC-1 | The mean is above US$0.4694 | Restore the prompt, BLOCKED |

## 5. Non-Functional Requirements
N/A — the cost rule is a success criterion.

## 6. Internal Mapping
N/A — no dependency.

## 7. Explored and Discarded
- **A new GitLab attempt by compacting `ticks.md`:** predicted about US$0.03 for about US$1.40 of measurement, and a removed fact can make a grader vacuous.
- **Thinking or effort setting:** `case.yaml` has none; `env` takes `EVAL_*` only; `--model` overrides the case.

## 8. Implementation Notes
### 8.1 Critical Behaviors
- The eval command is `claude plugin eval . --case backlog-merge-queue --model claude-sonnet-5-6 --ablation none --runs 3 --trust-plugin --no-publish --scaffold --threshold 1 --keep-temp`.
- Record run ids and costs, never a trace path or a home-directory path.
### 8.2 Dependency Initialization
N/A.
### 8.3 Documentation Deliverables
`measurements.md`: both series and the outcome.

## 9. Spec Validation Checklist
- [x] Every success criterion has a verification method
- [x] No TBD markers, no contradictions

## Appendix A. Decision Log
D-1 to D-4 of revision 1 led to BLOCKED; D-5 to D-7 are in 2.2.

## Appendix B. Open Questions for the Requester
None.
