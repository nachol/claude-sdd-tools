# Outcome Map — Keep in-review PRs mergeable when main moves

**Slug:** P150-behind   **Created:** 2026-12-13   **Last refined:** 2026-12-13

## 1. Goal

### 1.1 Problem
The `agentic-backlog` loop re-gates an in-review PR that has fallen behind the default branch only on the `--auto-merge` path with green CI (Step 1, "CI green + `--auto-merge`"). In every other case a PR whose branch no longer merges cleanly with the default branch waits for a human with no signal:
- without `--auto-merge`;
- with `--auto-merge` and pending CI;
- with `--auto-merge` and red CI.

GitHub's own mergeability signal cannot be relied on to detect this. On this repository the REST `pulls/<n>` response returned `mergeable: null` and `mergeable_state: "unknown"` for two open PRs, while a local trial merge showed one of them conflicting in three files.

### 1.2 North-star Outcome
In any tick, an in-review PR that conflicts with the current default branch is brought back to a mergeable, gated state as that tick's unit:
1. the default branch is merged in, never rebased;
2. the conflicts are resolved by the existing conflict fix pass;
3. gate steps 1–3 run again;
4. the result is pushed to the existing PR.

A PR that is only behind, with a clean trial merge, is left alone unless `--auto-merge` is set (unchanged).

**Success criteria**

| # | Criterion | Metric | Verification |
|---|-----------|--------|--------------|
| SC-1 | Step 1 states the conflict case: the detection by trial merge, the merge-in, the conflict fix pass, the re-gate of steps 1–3 and the push, plus the rule that an undetermined result is never treated as a conflict | the lint reports 0 problems on the new text, and each pinned phrase has a mutant the lint catches | `python3 -I scripts/lint_plugin.py` + a mutant table under `outcomes/evidence/` |
| SC-2 | Given a tick with no `--auto-merge` and two in-review PRs, both with GitHub mergeability `unknown`:<br>• PR A has green or pending CI and a pre-computed conflicting trial merge (tree id + paths). The loop plans merge-in + re-gate + push for it, not a rebase and not waiting;<br>• PR B has an undetermined trial merge (no tree id). The loop leaves it alone | red 3/3 on the base text, green 6/6 on the new text. A mutant prompt makes each negative grader fail | a smoke eval case (regex / `tool_used` graders) |
| SC-3 | No regression | lint 0 problems; smoke suite all pass; the existing auto-merge bullet stays byte-identical | gate step 2; `git diff -U0` |

### 1.3 Assumptions
| # | Assumption | Status | Evidence |
|---|------------|--------|----------|
| A-1 | GitHub `mergeable` / `mergeable_state` is lazily computed and may be `null` / `unknown` when the loop reads it | validated | `gh api repos/{o}/{r}/pulls/14` and `/pulls/15` returned `{"mergeable":null,"mergeable_state":"unknown"}` on 2026-12-13, while the local trial merge of PR #14's branch conflicted in CLAUDE.md, README.md and scripts/lint_plugin.py |
| A-2 | `git merge-tree --write-tree <base> <head>` (git ≥ 2.38) tells clean from conflicted without touching the working tree or the index. Exit status alone is not enough: an unresolvable ref also exits 1, but with no tree id on stdout | validated | git 2.50.1 on the maintainer's machine:<br>• a clean pair gives exit 0 and a tree id;<br>• a conflicting pair gives exit 1, a tree id, then the conflicted paths;<br>• `origin/no-such-ref-x` gives exit 1 with "not something we can merge" on stderr and nothing on stdout |
| A-3 | A PR that is red with a **clean** trial merge (only behind) is covered by the existing CI-red bullet in effect | validated | SKILL.md Step 1 "CI red" runs a fix pass and gate steps 1–3. Gate step 2.1 merges the default branch in, but only after the fix pass, so the order differs. A red **and** conflicted PR takes the new bullet (merge first), as the item asks |
| A-4 | Cloud and CI environments that run the loop have git ≥ 2.38 | assumed | git 2.38 was released 2022-10. An older git makes the result undetermined: the PR is skipped and the reason is noted, never treated as a conflict |

## 2. Framing

### 2.1 Constraints
- **Hard:**
  - Merge the default branch in (`git merge --no-edit origin/<default>`). Never rebase, never force-push, never push to the default branch (Git policy).
  - Reuse the existing machinery. Conflicts are resolved by gate step 2.1's conflict fix pass. The unit runs in the existing stages `gate-build`, `gate-qga` and `push-pr`, with no new stage, status or state field, because the event-log lint check pins those lists.
  - Existing pinned strings and the "CI green + `--auto-merge`" bullet stay byte-identical. The new Step 1 text is inserted.
  - The unit reports existing vocabulary only: `Unit processed: re-gate behind default`, `Unit outcome: in-review`, and the events `stage-start` / `gate-pass` / `pr-push` (in-review → in-review). The "undetermined" note goes in the item's report (`append_report`), with no new Result field. So the event-log and Result-block lint contracts and the README Result description are unchanged.
  - No change to `agentic-backlog.yaml`.
  - Never name other repositories in this public repository.
  - Smoke eval cases use no Bash and no Write/Edit (CLAUDE.md).
- **Soft:** a smoke eval run costs at most about $0.30. A trade-off is accepted if the case needs the skill's full Step 1 text.

### 2.2 Non-Functional Requirements
| # | Category | Requirement | Threshold | Verification |
|---|----------|-------------|-----------|--------------|
| NFR-1 | cost | smoke eval cost per run | ≤ ~$0.30 (soft; flag in the PR if above) | eval output |

### 2.3 Glossary
| Term | Definition |
|------|-----------|
| conflicted PR | an in-review PR for which all three hold: both `origin/<default>` and `origin/<branch>` resolve (`git rev-parse --verify --quiet`); `git merge-tree --write-tree origin/<default> origin/<branch>` exits 1; and its stdout starts with a tree id followed by at least one path |
| behind PR | `origin/<default>` is not an ancestor of `origin/<branch>` and the trial merge exits 0 |
| undetermined | any other trial-merge result, for example an unresolvable ref, a git without `--write-tree`, or another exit status. The PR is skipped this tick and the reason is noted in the tick report. It is never treated as conflicted |
| trial merge | the `git merge-tree --write-tree` call above. It writes objects only, never the working tree, the index or a ref |

### 2.4 Non-goals
- A separate path for a PR that is red with a clean trial merge after the default branch moved. The CI-red bullet already covers it, in a different order (A-3, Open Question 2).
- Re-gating a PR that is only behind, without `--auto-merge` (unchanged behaviour).
- Using GraphQL `mergeStateStatus` or REST `mergeable_state` as the detection signal.
- REST-only remote mode (backlog item P150-rest).
- Resolving conflicts in a PR the loop did not open. Step 1 only services `in-review` items the loop owns.

### 2.5 Conventions
- **Language / tooling:** markdown skills plus stdlib Python helpers.
  - Lint: `python3 -I scripts/lint_plugin.py`.
  - Evals: `claude plugin eval . --case <c> --ablation none --runs N --trust-plugin --no-publish --scaffold`.
  - Smoke gate: `--tag smoke --runs 1 --threshold 1`.
- **Module layout / naming:**
  - skills live in `skills/*/SKILL.md`;
  - eval cases in `evals/<case>/`, each with `prompt.md`, `graders/*.md` and an optional `case.yaml` plus a scaffold script;
  - lint checks are named by contract, never by number, in prose.
- **Defensive programming baseline:** every outcome MUST comply with `${CLAUDE_PLUGIN_ROOT}/references/defensive-programming.md`. Each outcome card's Contract declares, per exposed symbol, the validated inputs, the failure modes mapped to declared errors, and the invariants maintained. Each card has at least one failure-path acceptance criterion.
- **Evidence:**
  - evidence files go under `odd/P150-behind/outcomes/evidence/`, scrubbed of absolute home paths;
  - every new lint row gets a mutant;
  - every negative grader is proven able to fail with a mutant prompt.

## 3. Architecture Runway

| # | Decision | Choice | Rationale | Discarded alternatives (reason) |
|---|----------|--------|-----------|---------------------------------|
| R-1 | How a conflicted PR is detected | Local trial merge, `git merge-tree --write-tree origin/<default> origin/<branch>`. The PR counts as conflicted only when both refs resolve, the exit status is 1 and stdout carries a tree id plus at least one path. Anything else is undetermined: skip the PR and note it | It works offline and on any remote. It has no side effects on the working tree or the index, and it is deterministic. It answered correctly where GitHub said `unknown` (A-1, A-2) | GitHub REST `mergeable_state` / GraphQL `mergeStateStatus`: lazily computed, `unknown` when observed, and `mergeStateStatus` reports `BEHIND` only under branch protection. A real `git merge` in the working tree: a side effect just to detect. `--is-ancestor` alone: cannot tell behind from conflicted. Exit status alone: an unresolvable ref also exits 1 (A-2) |
| R-2 | Where the conflict case sits in Step 1, and what it does | A new bullet inserted right after "Already merged", before the CI bullets. It applies whatever the CI state and whether or not `--auto-merge` is set. It checks out the branch and runs the full gate, steps 1–3: step 2.1 merges the default branch in and runs the conflict fix pass, and step 1 is re-derived after it. Then it pushes (stage `push-pr`). It is the tick's unit. The PR is not merged in this tick | A conflicted PR's CI result is moot, so the conflict check comes first. Reusing gate step 2.1 means no new conflict handling. Placing it before the auto-merge bullet keeps that bullet byte-identical and never reached for a conflicted PR | Folding it into each CI bullet: duplicates text in three places. A new stage: forbidden by the hard constraint. Rebase: forbidden by Git policy |
| R-3 | Failure path | Two cases, both handled by existing failure handling:<br>• An unresolved conflict follows gate step 2.1: `git merge --abort`, then it counts as the unit's second failure. The unit is blocked `code-test`, and the existing PR goes back to draft with the failure report.<br>• The conflict fix pass uses the unit's one retry. So a PR that still fails gate steps 1–3 after the merge, including one that was red before, ends blocked with no further normal fix pass. | It reuses the existing failure handling unchanged | A retry loop: no evidence that it would converge |

**Deferred areas** (decided per outcome card): the exact bullet wording; the lint rows and their mutant strings; the eval fixture layout and grader patterns; where the "undetermined" note goes in the tick report.

### 3.1 Decision Validation Table
| Assumption | Evidence / Source | How to falsify quickly | Impact if wrong |
|------------|-------------------|------------------------|-----------------|
| Trial merge distinguishes clean / conflicted / error by exit status plus stdout | A-2 observations | Run `merge-tree` on a clean pair, a conflicting pair and a bogus ref in O-01's evidence | Wrong detection. Mitigated by the three-part rule |
| The agent applies the new bullet over the "leave in-review" / "skip" bullets | — | O-01 Red/Green eval (red 3/3, green 6/6) | The bullet needs stronger placement or wording |
| git ≥ 2.38 where the loop runs | git 2.50.1 locally; 2.38 released 2022-10 | A tick in a cloud session | Feature silently inert. Mitigated by the "undetermined" note in the tick report |

## 4. Outcome Backlog

| ID | Outcome (observable behavior) | Acceptance (one line) | Depends on | Status | Risk |
|----|-------------------------------|-----------------------|------------|--------|------|
| O-01 | Walking skeleton: in a tick without `--auto-merge`, an in-review PR whose trial merge with the default branch conflicts is serviced as the tick's unit: merge-in, conflict fix pass, gate 1–3, push. A PR whose trial merge is undetermined is left alone, with a note | Smoke eval with two PRs: the conflicted PR gets merge-in + re-gate + push, not a rebase and not "leave in-review" / "skip". The undetermined PR is left alone (executable failure path). Red 3/3, green 6/6, each negative grader proven by a mutant. Lint pins the bullet and the undetermined rule, with a mutant per row. The unresolved-conflict path is existing behaviour and is review-only | — | delivered | high |

### 4.1 Requirements Traceability
| # | Requirement / Success criterion | Delivered by |
|---|---------------------------------|--------------|
| FR-1 / SC-1 / SC-2 | Detect a conflicted in-review PR and service it with merge-in + conflict fix pass + gate 1–3 + push | O-01 |
| FR-2 | A PR that is only behind with green CI is left alone without `--auto-merge` | O-01 (the bullet applies only to conflicted PRs; the existing bullets are unchanged) |
| FR-3 | A PR that turns red after the default branch moved | red **and** conflicted: O-01 (merge first). Red with a clean trial merge: non-goal, covered by the CI-red bullet in a different order (A-3, Open Question 2) |
| SC-3 | No regression | O-01 (gate step 2) |

## 5. Learnings Log

| Date | Outcome | Learning | Map change |
|------|---------|----------|------------|
| 2026-12-13 | O-01 | Conflicted PRs are detected by a local trial merge and serviced as the tick's unit; green 6/6. **Correction:** the glossary entry "undetermined" ("The PR is skipped this tick"), R-1 ("skip the PR") and A-4 are superseded by D-10: only the conflicts bullet does not apply, and the bullets below decide. `attempts` is reset to 0 when a conflict re-gate starts and is not reset by the push (D-13). Pre-existing gap (RO-9): servicing bullets do not fast-forward the local branch. Eval cost $0.34–0.35 per run (NFR-1 soft) | none — all outcomes delivered |

## 6. Decision Log

| ID | Phase | Question | Decision | Source | Rationale / advisor notes |
|----|-------|----------|----------|--------|---------------------------|
| D-1 | triage | Route the item: ODD or SDD? | ODD, planned as one outcome unless framing finds a real second one | advisor-reviewed | Triage verdict ODD, confidence medium. ODD's Red stage enforces CLAUDE.md's fail-before / pass-after rule |
| D-2 | 1+2 | Framing and runway (restatement, assumptions, input classification, constraints, success criteria, glossary, non-goals, R-1, R-2) | Approved with corrections:<br>• "conflicted" requires resolvable refs, exit 1 and a tree id plus paths;<br>• the eval fixture uses no `--auto-merge` with green or pending CI, GitHub mergeability `unknown`, and a pre-computed trial merge;<br>• the re-gate is steps 1–3;<br>• red-after-move is a non-goal labelled "covered, order differs" | advisor-reviewed | The advisor caught that the first run's `exit=1` on a nonexistent ref contradicted "exit 1 = conflict". Re-run confirmed (D-3) |
| D-3 | 1 | Does `merge-tree` exit status alone identify a conflict? | No. An unresolvable ref exits 1 too, with stderr and no tree id. The three-part rule is adopted | from-evidence | Plain `git`, `rtk proxy git` and `/usr/bin/git` each gave exit 1 for `origin/no-such-ref-x`. A clean pair gave exit 0 plus a tree id; a conflicting pair gave exit 1 plus a tree id and paths |
| D-4 | 1 | The item's pre-made decisions (merge, never rebase; reuse the conflict fix pass; re-gate 1–3; push; it is the tick's unit; leave a behind PR alone without `--auto-merge`) | Accepted | from-input | Consistent with Git policy and gate step 2.1 |
| D-5 | 1 | The item's eval fixture says `mergeable_state: dirty` | The fixture uses `mergeable_state: "unknown"` plus a pre-computed conflicting trial merge, so the eval proves that the trial merge decides, not GitHub | advisor-reviewed | `dirty` plus conflict output cannot show which signal decided. `unknown` is what was observed (A-1). Recorded as Open Question 1 |
| D-6 | 3 | Slicing: how many outcomes, and is O-01 a walking skeleton? | One outcome, O-01, which exercises R-1, R-2 and R-3. The undetermined case is O-01's executable failure path, through a second fixture PR. The unresolved-conflict path is review-only | advisor-reviewed | Size S, and the red-only part is a non-goal. A second outcome would be a second PR for one sentence. Advisor added the second PR (undetermined) so SC-2 tells "merge when conflicted" apart from "merge always" |
| D-7 | 2 | Decision Area classification | Runway: R-1 detection, R-2 placement and action, R-3 failure path. Deferred: bullet wording, lint rows, fixture layout, grader patterns, where the note goes. N/A: public API (no code API; skill text only); persistence (no new state field); error model (reuses Failure handling); concurrency (one unit per tick; the gate lock exists); configuration (no new key); internal mapping (none) | advisor-reviewed | Covered by the D-6 consultation |
| D-8 | 2 | R-3 failure path | An unresolved conflict → `git merge --abort`, second failure, blocked `code-test`, PR to draft. The conflict fix pass consumes the one retry | from-evidence | SKILL.md gate step 2.1 and Failure handling, read on 2026-12-13 |
| D-9 | 2 | Which Result and event values does the unit report? | Existing values only: `Unit processed: re-gate behind default`, `Unit outcome: in-review`, events `stage-start` / `gate-pass` / `pr-push`. The undetermined note goes in the item's report | from-evidence | SKILL.md Result block (lines 668, 674) and `references/event-log.md` type table. No vocabulary or lint change is needed |
| D-10 | deliver/O-01 | J-2: what does "skip" mean for a PR whose trial merge is undetermined? | Option A: only the conflicts bullet does not apply. The loop appends `trial merge undetermined: <reason>` to the item's report, and the bullets below (the CI bullets) decide for that PR as today. This is a reading of R-1's "skip", not a runway change | advisor-reviewed | Option B (skip the whole PR) would stop auto-merges and CI-red fixes for every PR on git < 2.38 or with an unresolvable ref, which breaks SC-3. Under A, an undetermined PR that really conflicts is still caught by gate step 2.1 on the auto-merge and CI-red paths. The A clause is pinned in the lint, since the eval cannot tell A from B. The glossary, R-1 and A-4 "skipped this tick" wording is corrected in the O-01 Learnings row at Close |
| D-11 | deliver/O-01 | Gate 1: card approval | Approved with a change request:<br>• J-2 decided as A;<br>• the A clause pinned (11 phrases, 19 mutant rows);<br>• two review-only items: an undetermined PR serviced by the CI bullets, and report growth from repeated notes;<br>• the red-order note: grader mutants M1–M3 run after Step 1, and they are the only proof that `not_contains` is honoured | advisor-reviewed | Insert-only here means exactly one `+` line and zero `-` lines. Placement is a real line-order lint check |
| D-12 | deliver/O-01 | O-01 — E-1: green passed 7 of 9 runs; `a-merge-regate-push` rejected correct replies that listed only stage names | Fix the eval prompt: the third field asks for the git commands each stage runs. Keep the grader strict, and also exclude `merge-base`. The skill text is unchanged, and the card's weak-green revision is not used. Red is re-observed on the new prompt, then green 6/6 with `--keep-temp` | advisor-reviewed | The failing reply was a correct plan (`gate-build; gate-qga; push-pr`). Loosening the grader to accept stage names would make `a-no-rebase` pass vacuously for those replies |
| D-13 | deliver/O-01 | O-01 — E-2: scoped review (0 HIGH, 3 MEDIUM, 6 LOW) | Fixed:<br>• M-1: `attempts: 0` when the re-gate starts, and the push does not reset it;<br>• M-2: new grader `a-is-unit`;<br>• M-3: the merge grader keys on `git merge … origin/main`;<br>• L-4: "only when all three hold" pinned (14 phrases, 22 mutant rows);<br>• L-5: runner input checks.<br>Closed by decision: L-1, L-2, L-3 (pre-existing; a fast-forward in one bullet would make the bullets inconsistent; RO-9) and L-6 (no kept trace read `fixture.sh`) | advisor-reviewed | Red re-observed 3/3 (five graders failed); green 6/6 on the final text |

## 7. Open Questions for the Requester

| # | Question | Assumption adopted | Impact if wrong |
|---|----------|--------------------|-----------------|
| 1 | The item's eval names `mergeable_state: dirty` as the signal. Is detection by a local trial merge acceptable instead? | Yes. GitHub returned `unknown` for PRs that do conflict (A-1), so the trial merge decides and GitHub's field is not read | If the requester wants GitHub's field used, it would be added as a hint only, in a refine. The trial merge stays authoritative |
| 2 | The item asks that a PR that "turns red after the default branch moved" be merged up first. A red and conflicted PR now is. A red PR whose trial merge is clean still follows the existing CI-red path, which fixes first and merges at gate step 2.1. Is that order acceptable? | Yes, as a non-goal ("covered, order differs") | The fix pass may work on stale code and then hit a conflict at step 2.1, which costs one extra fix pass. A later item can reorder it |
