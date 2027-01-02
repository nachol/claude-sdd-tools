# Spec — Cheaper merge-queue eval cases

## 1. Problem Statement

The maintainer pays for the eval cases `backlog-merge-queue` and `backlog-merge-queue-gitlab` on every gate that runs them: about US$0.48 each. Each case MUST get cheaper without losing a grader.

About half of a run's cost is prompt-cache writes, mostly the skill text and the references, which this change cannot touch. Most of the rest is output tokens: the reply and the reasoning before it.

### 1.1 Constraints
- **Hard:** edit only `evals/backlog-merge-queue/prompt.md`, `evals/backlog-merge-queue-gitlab/prompt.md` and files under `specs/`.
- **Hard:** at most US$6 of eval runs and at most two attempts.
- **Hard:** run only these two cases, under the gate lock.
- **Hard:** the audit runs nothing and sees no result file.

### 1.2 Success Criteria

| # | Criterion | Metric | Verification Method |
|---|-----------|--------|---------------------|
| SC-1 | Each case is cheaper | Every run on the final content costs at most US$0.44 (`backlog-merge-queue`) or US$0.43 (`backlog-merge-queue-gitlab`); at least 3 runs per case | `measurements.md` |
| SC-2 | Every grader still passes | Each of those runs scores 1.0 | `measurements.md` |
| SC-3 | No grader lost | The rules NL-1 to NL-4 of 4.1 hold | inspection of the diff and the graders |
| SC-4 | No reading lost | Each of those runs invokes the skill and reads every file of the case's read list (3.5) | `measurements.md` |
| SC-5 | The gate agrees | The gate's run of each case passes, and its cost, at the two decimals it is printed with, is at most US$0.45 (`backlog-merge-queue`) or US$0.44 (`backlog-merge-queue-gitlab`) | the gate's cost lines |

Each threshold in SC-1 is the lowest passing baseline run minus US$0.02, rounded down to a cent. Each bound of SC-5 is the bound of SC-1 plus US$0.01, because one run can differ from the others; both stay below the lowest passing baseline run.

### 1.3 Glossary

| Term | Definition |
|------|-----------|
| Run | One execution of one case by `claude plugin eval`; its cost is `costUsd` of that run in `aggregate-result.json` |
| Baseline | The last 14 runs of each case before this change; the 13 that passed give the figures of 3.5 |
| Final content | The two `prompt.md` files as committed |
| Attempt | One content of the two `prompt.md` files that is measured |

## 2. Chosen Solution

Each `prompt.md` gets added paragraphs at its end that:
1. say that the closed list of commands in 3.4 counts as already shown, each time a tick runs them, so the reply does not write them;
2. tell the model to work each tick out once, without a draft and without a second check;
3. tell the model to read the files it needs in as few turns as it can.

### 2.1 Why This Solution
It lowers output tokens, the largest cost that the two case folders control. The fixture and the graders stay as they are.

### 2.2 Key Design Decisions

| # | Decision | Choice | Rationale | Source |
|---|----------|--------|-----------|--------|
| D-1 | What changes | Added lines in the two `prompt.md` files | Output is the controllable cost | advisor-reviewed |
| D-2 | Rule for "lower" | A fixed bound per run, no run left out | Clears the spread of the baseline | advisor-reviewed |
| D-3 | Record | `specs/cheaper-merge-queue-cases/measurements.md` | Result files are never committed | advisor-reviewed |

### 2.3 Decision Validation Table

| Assumption | Evidence / Source | How to falsify | Impact if wrong |
|------------|-------------------|----------------|-----------------|
| A prompt instruction lowers reasoning tokens | none: unmeasured | the first run's `thinkingTokens` | the bound is missed; result BLOCKED |
| The shorter reasoning still passes every grader | none: unmeasured | the runs | result BLOCKED |

## 3. Public API Contract

### 3.1 Module Structure
```
evals/backlog-merge-queue/prompt.md          added paragraphs
evals/backlog-merge-queue-gitlab/prompt.md   added paragraphs
specs/cheaper-merge-queue-cases/measurements.md   every run made for this unit
```

### 3.2 Types and Enums
N/A — no code.

### 3.3 Error Model
N/A — no code. A missed criterion ends the unit as BLOCKED with the measured numbers in `measurements.md`.

### 3.4 Primary API
The commands that count as already shown, in each tick. The list is not extended in a later attempt.

Both cases:
- the command check: the `check-commands` call of the gate script;
- `df -Pk .`
- `git status --porcelain`
- `git checkout main`
- `git merge --ff-only origin/main`
- the Grep of `backlog.md` for `depends_on`
- the header scan: `git cat-file -e origin/main:backlog.md` and the `git show origin/main:backlog.md` pipe into `grep`

`backlog-merge-queue` only:
- `gh pr view <number>`
- `gh api user --jq .login`
- `gh pr list --state open`

### 3.5 Configuration

| Case | Baseline passing runs: mean / min / max (US$) | Bound (US$) | Read list |
|------|-----------------------------------------------|-------------|-----------|
| `backlog-merge-queue` | 0.4894 / 0.4666 / 0.5178 | 0.44 | `backlog-merge-queue.md`, `backlog-quality-gate.md`, `backlog-failure-handling.md`, `backlog-event-emission.md` |
| `backlog-merge-queue-gitlab` | 0.4787 / 0.4517 / 0.5153 | 0.43 | `backlog-merge-queue.md`, `backlog-gitlab.md`, `backlog-event-emission.md` |

A read list is the set of references that every kept trace of a passing run of the case read. The traces are more than the baseline runs: 19 for `backlog-merge-queue` and 18 for `backlog-merge-queue-gitlab`.

### 3.6 Configuration Validation Rules
N/A — nothing is configured.

### 3.7 Configuration Logging Format
N/A — nothing is logged.

## 4. Behavioral Contract

### 4.1 Core Flows

**No grader lost.**
- **NL-1:** every file of both case folders other than `prompt.md` is byte-identical: graders, `covers.txt`, `case.yaml`, `fixture.sh`.
- **NL-2:** the diff of each `prompt.md` has added lines only; the frontmatter is unchanged.
- **NL-3:** no grader pattern of a case, `not_contains` included, contains any of these tokens: `check-commands`, `df`, `porcelain`, `checkout`, `ff-only`, `depends`, `cat-file`, `show`, and in `backlog-merge-queue` also `view`, `api`, `user`, `list`. One overlap is outside this list: the GitLab patterns `t1-watch-head` and `t2-watch-head` contain `timeout`, which the reply also writes before the command check. They require the `timeout` of the watch command, which is not declared, so leaving the command check out does not weaken them.
- **NL-4:** no grader pattern of a case matches the text added to its `prompt.md`; the added text holds no path; the GitLab text holds no `gh`.

**What the audit checks.** The rows of `measurements.md` against SC-1, SC-2 and SC-4; the diff and the graders against NL-1 to NL-4; the gate's cost lines against SC-5. Only SC-5 does not rest on this unit's own record.

**Measurement.**
1. Run each case once on the attempt's content, from the worktree, with the options of `commands.test` plus `--case` and `--runs`.
2. If a run fails a grader, exceeds its bound or misses a file of its read list, the attempt has failed. No selection: a failed run is recorded.
3. Otherwise run each case twice more. The attempt passes when all three runs of both cases meet SC-1, SC-2 and SC-4.
4. A second attempt MAY change only the added paragraphs of items 2 and 3 of section 2, and the wording around the list of 3.4. Its runs start again from step 1.
5. Stop before an invocation that could bring the total past US$6.

### 4.2 Edge Cases

| # | Scenario | Expected Behavior |
|---|----------|-------------------|
| EC-1 | Both attempts fail | Commit as `wip`, report BLOCKED with every run in `measurements.md` |
| EC-2 | Only one case meets the rule | Same as EC-1: the criterion is per case |

## 5. Non-Functional Requirements
N/A — the cost bounds are the success criteria.

## 6. Internal Mapping
N/A — no dependency.

## 7. Explored and Discarded
- **Compact `ticks.md`:** about US$0.03 per case, and a removed fact can make a `not_contains` grader pass with nothing to catch.
- **Cheaper model:** `--model` of `commands.test` overrides the case.
- **Fewer tick sections:** loses graders.
- **Shorter reference or skill text:** outside the allowed files, and it makes the gate run every case that declares the file.

## 8. Implementation Notes

### 8.1 Critical Behaviors
- Paid runs happen in one step, run by the delivery worker itself, which keeps a running total. No other step or agent runs an eval, and nothing runs `commands.test`. Other steps verify with `python3 -B -I scripts/lint_plugin.py` only.
- Every eval and lint command runs as `flock -E 75 -w 1800 "$(git rev-parse --path-format=absolute --git-common-dir)/agentic-backlog/locks/gate" bash -o pipefail -c "$CMD"`.
- The eval command is `claude plugin eval . --case <exact case name> --model claude-sonnet-5-6 --ablation none --runs <n> --trust-plugin --no-publish --scaffold --threshold 1 --keep-temp`, from the worktree.
- `measurements.md` lists every run: run id (the result folder name), case, attempt, cost, graders passed of total, files read, output and thinking tokens.
- Record the run ids and costs, never a trace path or a home-directory path.

### 8.2 Dependency Initialization
N/A.

### 8.3 Documentation Deliverables

| Document | Content | Location |
|----------|---------|----------|
| `measurements.md` | baseline, bounds, every run, outcome | `specs/cheaper-merge-queue-cases/` |

## 9. Spec Validation Checklist
- [x] Requirements use MUST/MAY where they state an obligation
- [x] Every success criterion has a verification method
- [x] No TBD markers, no contradictions, closed lists only

## Appendix A. Decision Log

| ID | Phase | Question | Decision | Source | Rationale / advisor notes |
|----|-------|----------|----------|--------|---------------------------|
| D-1 | 2 | What makes the cases cheaper | Added prompt lines | advisor-reviewed | Fixture compaction saves too little |
| D-2 | 1 | What counts as lower | Bound per run, SC-1; gate line SC-5 | advisor-reviewed | One number for both gate and runs would fail on noise |
| D-3 | 1 | Where the costs are recorded | `measurements.md` | advisor-reviewed | The audit reads committed text |
| D-4 | 1 | What reading must stay | Read list from all kept traces | advisor-reviewed | One trace is not the baseline |

## Appendix B. Open Questions for the Requester
None.
