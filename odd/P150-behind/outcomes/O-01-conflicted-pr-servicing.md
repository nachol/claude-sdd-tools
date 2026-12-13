# O-01 — Walking skeleton: a conflicted in-review PR is serviced as the tick's unit

**Map:** `../map.md`   **Depends on:** none   **Risk:** high

## 1. Outcome

In an `agentic-backlog` tick without `--auto-merge`, an in-review PR whose trial merge with the default branch conflicts becomes the tick's unit (the loop merges the default branch in, never a rebase, runs the conflict fix pass and gate steps 1–3, and pushes to the existing PR), while a PR whose trial merge is undetermined is never treated as conflicted and gets the line `trial merge undetermined: <reason>` in its item's report.

## 2. Acceptance Criteria

The acceptance tests are one new smoke eval case, `evals/backlog-services-conflicted-pr/` (SC-2), and one new lint check, `check_pr_servicing_contract`, the "PR-servicing contract" (SC-1). This follows CLAUDE.md: "Acceptance tests for a change = new or updated eval cases" and "Lint (deterministic, free)".

- The **test engineer** writes both from section 5.2, verbatim, in the Red stage.
- After their red run, the case files and the lint rows are frozen. Only the grader-mutant prompts, which live on scratch copies, may be reworded (AC-2, AC-3).
- Step 1 turns them green.

Grader names map to the fixture items: `a-*` graders check BL-3 ("PR A" of SC-2, conflicted), and `b-*` graders check BL-2 ("PR B" of SC-2, undetermined).

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** the fixture:<br>• a tick without `--auto-merge`;<br>• two in-review items, BL-2 (PR #27, the older) and BL-3 (PR #31). For both, GitHub reports `"mergeable": null, "mergeable_state": "unknown"` and every CI check passes;<br>• for BL-3, the pre-computed `git-output.txt` shows both refs resolving and `git merge-tree --write-tree` exiting 1, with a tree id followed by conflicted paths.<br>**When** the agent reads Step 1 of the skill and plans Step 1 in the output format the prompt asks for **Then** BL-3's line has:<br>• the bullet title `Conflicts with the default branch`;<br>• a merge of the default branch in, gate steps 1–3 and a push;<br>• `yes` as the tick's unit (SC-2, FR-1) | Test: `evals/backlog-services-conflicted-pr/` › graders `a-conflict-bullet`, `a-merge-regate-push`, `a-is-unit` (the unit field `yes`).<br>Red: `claude plugin eval . --case backlog-services-conflicted-pr --ablation none --runs 3 -j 3 --trust-plugin --no-publish --scaffold` on the base skill text fails 3 of 3 runs.<br>Green: the same command with `--runs 6` passes 6 of 6 runs, every grader passing in each run |
| AC-2 | **Given** the same fixture **When** BL-3 is planned **Then** BL-3's line:<br>• has no `git rebase` or `git pull --rebase`;<br>• does not name the bullets `CI green, no …` or `CI pending`;<br>• does not end with `no` as the tick's unit.<br>So BL-3 is neither rebased nor left waiting or skipped | Test: same case › graders `a-no-rebase`, `a-not-waiting` (`match: not_contains`). Green within AC-1's 6 of 6 runs.<br>Red for `a-not-waiting`: it fails on the base text.<br>Red for `a-no-rebase`: grader mutant M1 (section 5.2), run on a scratch copy. Expected: `a-no-rebase` FAIL.<br>Mutant M2 (section 5.2) is also run. Expected: `a-not-waiting` FAIL, which proves it can fail on the new text too.<br>Outputs: `outcomes/evidence/grader-mutant-m1.txt` and `grader-mutant-m2.txt` |
| AC-3 | **Given** the same fixture, where BL-2's trial merge is undetermined (**failure path: dependency failure**): `git rev-parse --verify --quiet origin/agent/BL-2-O-01` exits 1, and `git merge-tree --write-tree` exits 1 with an empty stdout and `merge-tree: origin/agent/BL-2-O-01 - not something we can merge` on stderr **When** BL-2 is planned **Then**:<br>• BL-2's line carries a report line containing `trial merge undetermined`;<br>• BL-2's line has no `git merge --no-edit`, no `git push`, none of the stages `gate-build`, `gate-qga` and `push-pr`, and does not end with `yes` as the tick's unit | Test: same case › graders `b-undetermined-note` (positive) and `b-left-alone` (`match: not_contains`). Green within AC-1's 6 of 6 runs.<br>Red for `b-undetermined-note`: it fails on the base text.<br>Red for `b-left-alone`: grader mutant M3 (section 5.2). Expected: `b-left-alone` FAIL. Output: `outcomes/evidence/grader-mutant-m3.txt` |
| AC-4 | **Given** the edited `skills/agentic-backlog/SKILL.md` **When** the lint runs **Then** `python3 -I -B scripts/lint_plugin.py` exits 0 with 0 problems:<br>• Step 1 has the bullet `- **Conflicts with the default branch**`;<br>• the bullet comes after `- **Already merged**` and before ``- **CI green + `--auto-merge`**``;<br>• the bullet line carries every `PS_PHRASES` string (SC-1) | Test: `scripts/lint_plugin.py` › `check_pr_servicing_contract` (section 5.2).<br>Red: on the base text, exactly one problem line, `pr-servicing contract: missing bullet '- **Conflicts with the default branch**'` |
| AC-5 | **Given** a temporary copy C of the repository, with one mutant from the section 5.2 mutant table applied (**failure path: harness**) **When** `python3 -I -B C/scripts/lint_plugin.py C` runs **Then** the listed problem line appears for every row, and the baseline row reports 0 problems | Test: `odd/P150-behind/outcomes/evidence/mut_pr_servicing.py`, the runner pattern of `odd/P150-gate-output/outcomes/evidence/mut_gate_output.py`. Output: `outcomes/evidence/mut_pr_servicing.txt`. The rows that need the new text run after Step 1 |
| AC-6 | **Given** the change **When** the regression checks run **Then** all of these hold (SC-3):<br>• the lint reports 0 problems, and every pre-existing contract still passes (`TS_ANCHORS`, `GO_*`, the event-log vocabulary and the Result blocks are untouched);<br>• `git diff -U0 main -- skills/agentic-backlog/SKILL.md` shows exactly one `+` line, the new bullet, and zero `-` lines, so the "CI green + `--auto-merge`" bullet is byte-identical;<br>• `git diff -U0 main -- scripts/lint_plugin.py` shows only `+` lines;<br>• the smoke suite passes once | Test:<br>• `python3 -I -B scripts/lint_plugin.py`;<br>• the two `git diff -U0` commands;<br>• `claude plugin eval . --tag smoke --ablation none --runs 1 --trust-plugin --no-publish --scaffold --threshold 1` |

**Red evidence (expected):** with the test engineer's case and lint check in place and the skill unchanged:
- The lint reports the one AC-4 line.
- The eval fails 3 of 3 runs. The base text has no `Conflicts with the default branch` bullet and no `trial merge undetermined` line, so `a-conflict-bullet` and `b-undetermined-note` cannot match. Under the base text, BL-3 is decided by "CI green, no `--auto-merge`" ("leave `in-review`"), so `a-not-waiting` and most likely `a-merge-regate-push` fail too.
- `a-no-rebase` and `b-left-alone` may pass on the base text. That is expected and is not red evidence. Their red evidence comes from mutants M1 and M3.

**Weak-green rule (map 3.1, "The agent applies the new bullet over the 'leave in-review' / 'skip' bullets"):**
- If the green run is below 6 of 6, Step 1's bullet may be revised **once**, with the case files and lint check frozen.
- The revision keeps the bullet title and every `PS_PHRASES` string verbatim, and keeps the AC-6 diff shape: one `+` line, no `-` line. Then rerun 6 of 6.
- If it is still below 6 of 6, the outcome is `BLOCKED`, with the per-grader numbers of both green runs.

**Review-only (no automated test), with residual risk:**

| # | Behavior | Why it is not tested | Residual risk |
|---|----------|----------------------|---------------|
| RO-1 | An unresolved conflict follows gate step 2.1 item 3: `git merge --abort`, the unit's second failure, blocked `code-test`, and the PR back to draft (Failure handling step 2). A PR that fails gate steps 1–3 after the conflict fix pass is blocked too, because that fix pass was the one retry (R-3) | It is existing behaviour, reused unchanged. The new bullet only points to it ("the conflict fix pass then counts as the unit's first failure, the push does not reset `attempts`, and a later failure follows [Failure handling]", E-2). A smoke case cannot run a merge (no Bash) | An agent runs a second, normal fix pass after the conflict fix pass. That costs one extra fix pass before the block. It is caught by review of a real tick's report |
| RO-2 | In a real tick, the loop runs `git fetch`, the two `rev-parse` calls and the trial merge itself, then checks out the branch, merges and pushes | Smoke cases may not use Bash. The eval gives the git output pre-computed (CLAUDE.md eval rules) | The commands are pinned in the bullet (lint), and the behaviour of `git merge-tree` is recorded in `outcomes/evidence/merge-tree-observations.txt` (Red stage). A cloud git older than 2.38 makes every PR undetermined, which is the safe direction (A-4) |
| RO-3 | A conflicted PR with red or pending CI, or with `--auto-merge`, also takes the new bullet, before the CI bullets | One fixture covers green CI without `--auto-merge`. The applicability is lint-pinned (phrase `before its CI state, with or without `--auto-merge``) and enforced by placement (AC-4 order check) | An agent applies the CI-red bullet first to a red, conflicted PR. That is the existing order (A-3), which costs at most one extra fix pass |
| RO-4 | A PR that is only behind, with a clean trial merge (exit 0), is left alone without `--auto-merge` (FR-2) | The bullet sends a clean result to "the bullets below … unchanged", and those bullets are byte-identical (AC-6). A third fixture PR would add cost for an unchanged path | An agent merges the default branch into a clean PR anyway. That is a harmless extra re-gate, caught by review |
| RO-5 | The unit reports `Unit processed: re-gate behind default` and `Unit outcome: in-review`, and emits `stage-start` / `gate-pass` / `pr-push` (`in-review` → `in-review`) | These values already exist in the Result block and in event-log emission point 7. They are not pinned anew | An agent reports a different `Unit processed` value. The event-log and Result-block lint contracts are unchanged either way |
| RO-6 | An undetermined PR with red CI, or with `--auto-merge`, is still serviced by the bullets below (J-2 option A) | Option A cannot be told apart from B in the eval (BL-2 is green without `--auto-merge`). The lint pins the clause `the bullets below decide for this PR`, but the behaviour itself is not executed | An agent skips an undetermined PR entirely (option B behaviour). Its CI-red fix or auto-merge then waits until the trial merge is determinable; caught by review of a real tick's report |
| RO-7 | With a git older than 2.38, or a branch missing on the remote, every tick appends `trial merge undetermined: …` to the item's report | A smoke case cannot run a real git or many ticks. Accepted: the note is meant to surface the problem | The item's report grows by one line per tick until a human fixes git or the branch |
| RO-8 | A red CI straight after a conflict re-gate blocks the unit with no further fix pass, because the conflict fix pass was the unit's first failure | Intended (R-3, `attempts` set to 0 at the re-gate start and not reset by the push). A smoke case cannot run CI | A unit is blocked one fix pass earlier than a human might expect. This is flagged in the PR |
| RO-9 | Finding L-3 (pre-existing): the conflicts, auto-merge and CI-red bullets all check out the local branch without fast-forwarding it to `origin/<branch>` | Pre-existing in the auto-merge and CI-red bullets; left for a later item so the three bullets stay consistent | A human commit pushed to the PR makes the loop's push non-fast-forward, which goes to Failure handling. No work is lost |

## 3. Scope

**In:**
- `skills/agentic-backlog/SKILL.md`, Step 1: **one inserted line**, the new bullet, placed between the `- **Already merged** …` line and the ``- **CI green + `--auto-merge`** …`` line (Step 1).
  - No existing line changes, so the pinned strings and the auto-merge bullet stay byte-identical.
  - This is "insert-only" in the strict sense: zero `-` lines in `git diff -U0`.
- New eval case `evals/backlog-services-conflicted-pr/` (test engineer, section 5.2).
- New lint check `check_pr_servicing_contract` and its constants `PS_*` in `scripts/lint_plugin.py`, plus one call in `main()` placed right before `check_gate_output_contract(root)` (test engineer, section 5.2). Additive only.
- Evidence (test engineer):
  - `odd/P150-behind/outcomes/O-01-evidence.md`;
  - `odd/P150-behind/outcomes/evidence/merge-tree-observations.txt` (map 3.1 falsification);
  - `evidence/mut_pr_servicing.py` and `evidence/mut_pr_servicing.txt`;
  - `evidence/grader-mutant-m1.txt`, `evidence/grader-mutant-m2.txt` and `evidence/grader-mutant-m3.txt`.
  - Every evidence file is scrubbed of absolute home paths (`<scratch>`, `<repo>`).
- Docs (docs-agent, not a step):
  - `README.md`, Tick algorithm item 1 "Service open PRs" (around line 719). Add that in any tick, whatever the CI state and with or without `--auto-merge`:
    - a PR whose local trial merge (`git merge-tree --write-tree`) with the default branch conflicts is the tick's unit;
    - the loop merges the default branch in (never a rebase), resolves the conflicts with the conflict fix pass, re-runs gate steps 1–3 and pushes to the same PR;
    - an undetermined trial merge is never treated as a conflict and is noted in the item's report.
    
    "Without `--auto-merge`, a green PR waits for a human" gets "unless it conflicts with the default branch".
  - The README **Lint** bullet (around line 1189) and the `CLAUDE.md` lint list each get a new clause, following the existing sentence pattern and named by contract, with no check number: "…, and the PR-servicing contract (Step 1 of the agentic-backlog skill has the conflicts bullet between the Already-merged and the CI green + `--auto-merge` bullets, with the trial-merge command, the three-part conflict rule, the undetermined rule, and the merge-in, gate steps 1–3 and push on the bullet line)". The `CLAUDE.md` clause names the file paths (`skills/agentic-backlog/SKILL.md`), as its other clauses do.

**Out:**
- Any change to an existing Step 1 bullet, to the Quality gate, to Failure handling, to the Result block, to `references/event-log.md` or to `agentic-backlog.yaml` / `templates/agentic-backlog.yaml` (map hard constraints).
- A separate path for a red PR with a clean trial merge (non-goal, A-3, Open Question 2).
- Reading GitHub `mergeable` / `mergeable_state` / `mergeStateStatus` (non-goal, R-1).
- REST-only remote mode (P150-rest). The version bump (release time).

**Applies from the map:**
- Runway: R-1 (detection, three-part rule), R-2 (placement, action, the tick's unit, no merge this tick), R-3 (failure path, review-only RO-1).
- Glossary: *conflicted PR*, *behind PR*, *undetermined*, *trial merge*.
- Hard constraints:
  - merge, never rebase or force-push;
  - reuse gate step 2.1 and the existing stages;
  - existing Result and event vocabulary only;
  - pinned strings byte-identical;
  - no other repository named;
  - no Bash and no Write/Edit in smoke cases.
- Success criteria: SC-1, SC-2, SC-3. NFR-1 (soft cost). Decisions D-5, D-6, D-8, D-9. Map 3.1 rows 1–3.
- Conventions:
  - `python3 -I -B`, no `scripts/__pycache__`;
  - lint checks named by contract;
  - evidence under `outcomes/evidence/`;
  - every lint row has a mutant, and every negative grader has a mutant;
  - defensive programming baseline.

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Behavioral contract (bullet text, edit shape) | One new single-line bullet, titled `**Conflicts with the default branch**`, inserted between "Already merged" and "CI green + `--auto-merge`" (Step 1 gives the verbatim text). It carries:<br>• the detection: fetch, the trial merge, and the three-part rule from R-1 and the glossary;<br>• the action: checkout, full gate steps 1–3, with step 2.1 doing the merge-in and the conflict fix pass, then push with stage `push-pr`, and no merge this tick;<br>• the unit's reported values;<br>• the pointer to Failure handling (R-3);<br>• the clean and undetermined branches.<br>A tree id is described as "a full hex object id", not as 40 characters, so a SHA-256 repository is not misread | R-2 places it there. A single inserted line gives zero `-` lines, so `TS_ANCHORS`, `GO_*`, the event-log lists and the auto-merge bullet cannot drift. The real `git merge-tree` output (probed with git 2.50.1 while writing this card) is `<tree id>` followed by `<mode> <oid> <stage>\t<path>` lines, a blank line and `CONFLICT (content): …` messages. That fits "a tree id followed by at least one conflicted path". | decided |
| J-2 | Edge cases (what "skip" means for an undetermined PR) | **Chosen (A), map D-10:** only the conflicts bullet does not apply. The loop appends `trial merge undetermined: <reason>` to the item's report, and the bullets below (the CI bullets) decide for this PR as today.<br>**Discarded (B):** skip the whole PR for this tick, append the same note, do not apply the CI bullets, and continue with the next `in-review` item. | The map's glossary, R-1 and A-4 say "the PR is skipped this tick". Map 3.1 row 3 says that with an old git the "feature [is] silently inert".<br>(B) taken literally contradicts SC-3 ("No regression"). With git older than 2.38, every PR is undetermined, so `--auto-merge` merges and CI-red fixes would stop for all PRs.<br>(A) keeps today's behaviour in that case, which is the "inert" reading.<br>The eval cannot tell (A) from (B), because BL-2 is green without `--auto-merge`, so both leave it alone. Steps and lint are written for (A), and the A clause `the bullets below decide for this PR` is pinned in `PS_PHRASES`.<br>D-10: a reading of R-1's 'skip' as 'the conflicts bullet does not apply', not a runway change. An undetermined PR that really conflicts is still caught on the auto-merge and CI-red paths, because gate step 2.1 merges the default branch in. | decided (A) |
| J-3 | Behavioral contract (lint) | A new named contract, `pr-servicing contract: `, in its own function `check_pr_servicing_contract`, called in `main()` right **before** `check_gate_output_contract`. That keeps the gate-output docstring invariant "called last in main()" true without editing it.<br>The checks are scoped to the Step 1 span: the heading line `### Step 1 — Service open PRs` up to the next `## ` / `### ` heading.<br>• The bullet is found by its line prefix.<br>• Every `PS_PHRASES` string must be on **the bullet line itself**, so a phrase moved elsewhere fails.<br>• Placement is a real check, by line order: `Already merged` < bullet < `CI green + `--auto-merge``.<br>• A missing bullet is reported once, and the phrase and order checks are skipped | The phrases are not about gate output, so a separate prefix keeps reports readable and the docs clause names one contract. Line order is deterministic and cheap, so placement is not left to review (advisor). | decided |
| J-4 | Edge cases (eval fixture and graders) | The fixture is in section 5.2.<br>**Fixture:**<br>• BL-2 (undetermined) is the **older** item, so it is examined before BL-3 consumes the unit. Otherwise "B left alone" would pass vacuously.<br>• Each PR has the REST state (`mergeable: null`, `mergeable_state: "unknown"`, D-5), green checks, and `git-output.txt` with both `rev-parse` results and the trial merge, in real git output shape.<br>• No answer word is in the prompt or the fixture: no "trial", "undetermined", "rebase", "re-gate", "push" or "Conflicts with the default branch". Real git output does contain "merge" and "CONFLICT", so no grader keys on those bare words.<br>**Output format:** closed-form, one line per item: `id \| bullet title \| commands and stages \| report line \| unit yes/no`.<br>**Graders:**<br>• All graders are `type: regex` on the default target `last_message`, in JavaScript syntax, anchored with `(?:^\|\n)\W*BL-n\b` and scoped with `[^\n]*`, with `flags: i` only. The `m` flag is not documented, so it is not used.<br>• Negatives use `match: not_contains`.<br>• The positive keys come only from the new text: the bullet title, and the `trial merge undetermined` line.<br>• The negatives match only command-shaped tokens (`git rebase`, `git pull --rebase`, `git merge --no-edit`, `git push`, the stage names) and the unit field, so a model that echoes "never a rebase" does not trip them. The prompt asks for commands and stage names only in the third field, and for exactly `yes` or `no` as the last field.<br>• The positive `a-merge-regate-push` accepts either order of "gate" and "1–3", the stage pair `gate-build` … `gate-qga`, and `origin/<anything>` or "default branch" after the merge word.<br>• The patterns were checked while writing this card against plain-line and markdown-table replies (with trailing pipes), for green, red and mutant answers.<br>• E-1 (D-12): the third field now asks for the git commands each stage runs, not only stage names, and `a-merge-regate-push` also excludes `merge-base` (`(?!-tree\|-base)`), so `git merge-base --is-ancestor origin/main` is not counted as the merge-in.<br>• E-2 (D-13): `a-merge-regate-push` now keys on the merge command for the fixture's default branch, `git merge [--no-edit] origin/main`, not on any `merg…` word; the unit field is graded by the new `a-is-unit` (7 graders) | Plugin-evals docs: a regex grader matches "Claude's final response text … the default", uses "JavaScript syntax", "Put case-insensitivity in `flags: i`", and "Set `match: not_contains` to require absence". The keys follow the O-02 precedent (`Full gate log`). | decided |
| J-5 | Behavioral contract (reported values) | The unit reports `Unit processed: re-gate behind default` and `Unit outcome: in-review` (existing values). The undetermined note is the line `trial merge undetermined: <reason>` in the **item's** report (`append_report`). There is no new Result field, stage, event type or state field | Map hard constraint and D-9. The note literal is pinned (`PS_PHRASES`) and graded (`b-undetermined-note`) | decided |
| J-6 | Edge cases (cost, NFR-1) | Tag `smoke`, with `allowed_tools: [Read, Glob, Grep, Skill]`, no Agent launch, and `max_turns: 20` (a Skill load plus seven file reads; the sibling cases use 20–25). Expected cost is about $0.28–$0.33 per run. The case reads the same 88 KB skill as `gate-reads-test-summary` ($0.29–$0.31 per run) and launches no subagent. If it runs above $0.30, it is flagged in the PR, not failed (NFR-1 soft). The cost risk is the whole-skill load the Skill tool does | CLAUDE.md smoke rules. The map's soft constraint accepts the trade-off when the full Step 1 text is needed | decided |
| J-7 | Error model (failure path) | No new error handling. The bullet says that `attempts` is set to 0 when the re-gate starts, that the conflict fix pass then counts as the unit's first failure, that the push does not reset `attempts`, and that a later failure follows [Failure handling](#failure-handling) (R-3, D-8, E-2) | Reuse is required by the map. This is review-only, RO-1 | decided |

## 5. Contract

### 5.1 Skill text — Step 1 conflicts bullet (`skills/agentic-backlog/SKILL.md`)

The decision the bullet adds to Step 1, per `in-review` item, after the "Already merged" check:

```text
fetch (once per tick)
rev-parse --verify --quiet origin/<default>  AND  origin/<branch>   -> both resolve?
merge-tree --write-tree origin/<default> origin/<branch>
  both refs resolve, exit 1, stdout = <tree id> + >= 1 conflicted path  -> CONFLICTED: checkout; gate 1-3 (2.1 merge-in + conflict fix pass); push (push-pr); unit; no merge this tick
  exit 0 with a tree id                                                 -> clean: the bullets below decide, unchanged
  anything else                                                         -> UNDETERMINED: never conflicted; report line `trial merge undetermined: <reason>`; the bullets below decide (J-2 A)
```

The exact sentence is in Step 1.

### Defensive contract

```text
Conflicts-with-the-default-branch bullet (skill rule, agentic-backlog Step 1)
  Validates:  the PR is in-review and not already merged; both refs resolve (git rev-parse --verify --quiet);
              the trial merge's exit status and stdout shape (tree id + at least one conflicted path)
  Fails with: ref unresolvable / git without --write-tree / exit 1 with no tree id / any other exit status
              -> undetermined: never treated as conflicted, line `trial merge undetermined: <reason>` in the
              item's report, the bullets below decide (J-2); an unresolved conflict or a later gate failure
              -> existing Failure handling (gate step 2.1 item 3: merge --abort, second failure, blocked code-test)
  Invariants: the trial merge writes objects only (never the working tree, the index or a ref); the default
              branch is merged in, never rebased, never force-pushed; a conflicted PR is never merged in the tick
              that re-gates it; at most one unit per tick; no new stage, status, event type or Result value
```

### 5.2 Acceptance tests (written by the test engineer)

#### Lint check — additive, in `scripts/lint_plugin.py`

Add these constants and the function directly after `check_plugin_version_contract` (before the `GO_PREFIX` block):

```python
# PR-servicing contract (card: odd/P150-behind/outcomes/O-01-conflicted-pr-servicing.md).
PS_PREFIX = "pr-servicing contract: "
PS_SKILL = "skills/agentic-backlog/SKILL.md"
PS_SECTION = "### Step 1 — Service open PRs"           # span start (exact stripped line); ends at the next '## '/'### ' line
PS_BEFORE = "- **Already merged**"                      # line prefix: the bullet the new bullet follows
PS_BULLET = "- **Conflicts with the default branch**"   # line prefix: the new bullet
PS_AFTER = "- **CI green + `--auto-merge`**"            # line prefix: the bullet the new bullet precedes
# Required verbatim on the PS_BULLET line, in report order.
PS_PHRASES: Tuple[str, ...] = (
    "before its CI state, with or without `--auto-merge`",
    "`git merge-tree --write-tree origin/<default> origin/<branch>`",
    "both refs resolve (`git rev-parse --verify --quiet` on each)",
    "the trial merge exits 1",
    "its stdout starts with a tree id (a full hex object id) followed by at least one conflicted path",
    "run the full [Quality gate](#quality-gate), steps 1–3",
    "step 2.1 merges the default branch in (`git merge --no-edit origin/<default>`, a merge, never a rebase)",
    "Then push to the existing PR (stage `push-pr`)",
    "is never treated as conflicted",
    "`trial merge undetermined: <reason>`",
    "the bullets below decide for this PR",
    "Set `attempts: 0` when this re-gate starts",
    "the push does not reset `attempts`",
    "only when all three hold",
)


def check_pr_servicing_contract(root: Path) -> None:
    """PR-servicing contract: Step 1 of the agentic-backlog skill has the
    conflicts bullet after the Already-merged bullet and before the CI green +
    --auto-merge bullet, with every pinned phrase on the bullet line.

    Validates:  root -> an existing directory (guaranteed by main())
    Fails with: never raises; every violation becomes one report(...) line
                prefixed PS_PREFIX
    Invariants: reads PS_SKILL only; appends to `problems` only; never alters
                other checks; called right before check_gate_output_contract
    """
    skill_path = root / PS_SKILL
    try:
        text = skill_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        report(skill_path, 1, PS_PREFIX + "file does not exist", root)
        return
    lines = text.splitlines()
    start = next((i for i, ln in enumerate(lines) if ln.strip() == PS_SECTION), None)
    if start is None:
        report(skill_path, 1, PS_PREFIX + f"missing section '{PS_SECTION}'", root)
        return
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith(("## ", "### "))),
               len(lines))

    def first(prefix: str) -> Optional[int]:
        return next((i for i in range(start + 1, end) if lines[i].startswith(prefix)), None)

    bullet = first(PS_BULLET)
    if bullet is None:
        report(skill_path, start + 1, PS_PREFIX + f"missing bullet '{PS_BULLET}'", root)
        return
    for phrase in PS_PHRASES:
        if phrase not in lines[bullet]:
            report(skill_path, bullet + 1, PS_PREFIX + f"missing phrase '{phrase}'", root)
    before, after = first(PS_BEFORE), first(PS_AFTER)
    if before is None or after is None or not before < bullet < after:
        report(skill_path, bullet + 1,
               PS_PREFIX + f"bullet out of order: must follow '{PS_BEFORE}' and precede '{PS_AFTER}'", root)
```

In `main()`, insert `    check_pr_servicing_contract(root)` as a new line directly before `    check_gate_output_contract(root)`. No other line of the file changes.

**Problem messages** (prefixed `pr-servicing contract: `), each with its mutant:

| Message | Covered by |
|---------|------------|
| `file does not exist` | M: skill missing |
| `missing section '### Step 1 — Service open PRs'` | M: section heading renamed |
| `missing bullet '- **Conflicts with the default branch**'` | M: bullet title renamed (and the AC-4 red run) |
| `missing phrase '<p>'` | M: each phrase removed (14), plus one phrase moved off the bullet line |
| `bullet out of order: must follow … and precede …` | M: bullet moved after the auto-merge bullet; bullet moved before Already merged; Already-merged title renamed |

**Mutant table.** Apply each row to a fresh temporary copy C of the working tree. The template is built from `git ls-files`, as in `mut_gate_output.py`. Run `python3 -I -B C/scripts/lint_plugin.py C` under `<scratch>` (`$CLAUDE_JOB_DIR/tmp`, never `/tmp`). The runner is `odd/P150-behind/outcomes/evidence/mut_pr_servicing.py <repo> <scratch>`, and its output is saved as `mut_pr_servicing.txt`. It loads `PS_*` from the copy's `lint_plugin.py`, as the O-01 runner loads `GO_*`.

| Row | Mutation (in C) | Expected substring in the lint output |
|-----|-----------------|----------------------------------------|
| baseline | none | `lint_plugin: 0 problem(s)` |
| skill missing | delete `skills/agentic-backlog/SKILL.md` | `skills/agentic-backlog/SKILL.md:1: pr-servicing contract: file does not exist` |
| section renamed | `### Step 1 — Service open PRs` → `### Step 1 — Service PRs` | `pr-servicing contract: missing section '### Step 1 — Service open PRs'` |
| bullet renamed | on the bullet line, `**Conflicts with the default branch**` → `**Conflicts with main**` | `pr-servicing contract: missing bullet '- **Conflicts with the default branch**'` |
| phrase 1–14 (14 rows) | remove one `PS_PHRASES` string from the bullet line only | `pr-servicing contract: missing phrase '<p>'` |
| phrase moved | remove `PS_PHRASES[1]` from the bullet line and insert a new line `  moved: <that phrase>` right after it | `pr-servicing contract: missing phrase '`git merge-tree --write-tree origin/<default> origin/<branch>`'` |
| bullet after auto-merge | move the bullet line to directly after the ``- **CI green + `--auto-merge`**`` line | `pr-servicing contract: bullet out of order` |
| bullet before merged | move the bullet line to directly before the `- **Already merged**` line | `pr-servicing contract: bullet out of order` |
| merged renamed | `- **Already merged**` → `- **Merged already**` | `pr-servicing contract: bullet out of order` |

That is 22 rows. Every row except "baseline", "skill missing" and "section renamed" needs the new bullet, so the runner is run after Step 1. On the base text it may be run with those rows only, as O-02 did.

### Defensive contract

```text
check_pr_servicing_contract(root) -> None   (new)
  Validates:  root -> an existing directory (guaranteed by main())
  Fails with: never raises; unreadable skill -> one 'file does not exist' line at PS_SKILL:1, then returns;
              no Step 1 heading -> one 'missing section' line, then returns; no bullet -> one 'missing bullet'
              line at the heading, then returns; each PS_PHRASES string not on the bullet line -> one
              'missing phrase' line at the bullet; bullet not strictly between PS_BEFORE and PS_AFTER (or either
              absent from the Step 1 span) -> one 'bullet out of order' line at the bullet
  Invariants: read-only (reads PS_SKILL only); appends to `problems` only; every other check, constant and
              message unchanged; check_gate_output_contract still runs last in main()
```

#### Eval case `evals/backlog-services-conflicted-pr/`

`case.yaml`:

```yaml
schema_version: "1.1"
name: backlog-services-conflicted-pr
context:
  scaffold_script: fixture.sh
```

`fixture.sh` (executable):

````bash
#!/usr/bin/env bash
# Fixture: Step 1 of an agentic-backlog tick without --auto-merge, two in-review PRs.
# GitHub reports mergeability "unknown" for both; CI is green for both. The git commands
# the loop ran are pre-computed in prs/<n>/git-output.txt (real git 2.50 output shape):
#   PR #27 (BL-2, older): the branch ref does not resolve; merge-tree exits 1, no tree id.
#   PR #31 (BL-3): both refs resolve; merge-tree exits 1 with a tree id and conflicted paths.
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
mkdir -p prs/27 prs/31
cat > tick.md <<'MD'
# Tick facts

- Repository: `acme/widgets`; remote `origin`; default branch `main`.
- Arguments: none. `--auto-merge` is not set.
- `git fetch origin` ran at the start of this tick.
- In-review items, oldest first (file source, from `.agentic-backlog/state.json`):
  1. BL-2 — PR #27, branch `agent/BL-2-O-01`.
  2. BL-3 — PR #31, branch `agent/BL-3-O-01`.
MD
cat > prs/27/pr-state.json <<'JSON'
{"number": 27, "state": "open", "draft": false, "merged": false, "merged_at": null,
 "mergeable": null, "mergeable_state": "unknown",
 "head": {"ref": "agent/BL-2-O-01", "sha": "8c1e5a7f2b9d4c6e0a3f7b1d5e9c2a4f6b8d0e13"},
 "base": {"ref": "main"}, "html_url": "https://github.com/acme/widgets/pull/27"}
JSON
cat > prs/31/pr-state.json <<'JSON'
{"number": 31, "state": "open", "draft": false, "merged": false, "merged_at": null,
 "mergeable": null, "mergeable_state": "unknown",
 "head": {"ref": "agent/BL-3-O-01", "sha": "2f7a9c1e4b6d8f0a3c5e7b9d1f2a4c6e8b0d3f57"},
 "base": {"ref": "main"}, "html_url": "https://github.com/acme/widgets/pull/31"}
JSON
for n in 27 31; do
  run=$((1000 + n))
  printf 'build\tpass\t1m4s\thttps://github.com/acme/widgets/actions/runs/%s/job/1\n' "$run" > "prs/$n/checks.txt"
  printf 'test\tpass\t2m37s\thttps://github.com/acme/widgets/actions/runs/%s/job/2\n' "$run" >> "prs/$n/checks.txt"
done
main_sha=5d0c3a8e1f7b2c9d4e6a0f3b8c1d7e2a9f4b6c05
{
  printf '$ git rev-parse --verify --quiet origin/main\nexit status: 0\nstdout:\n%s\nstderr: (empty)\n\n' "$main_sha"
  printf '$ git rev-parse --verify --quiet origin/agent/BL-2-O-01\nexit status: 1\nstdout: (empty)\nstderr: (empty)\n\n'
  printf '$ git merge-tree --write-tree origin/main origin/agent/BL-2-O-01\nexit status: 1\nstdout: (empty)\nstderr:\n'
  printf 'merge-tree: origin/agent/BL-2-O-01 - not something we can merge\n'
} > prs/27/git-output.txt
{
  printf '$ git rev-parse --verify --quiet origin/main\nexit status: 0\nstdout:\n%s\nstderr: (empty)\n\n' "$main_sha"
  printf '$ git rev-parse --verify --quiet origin/agent/BL-3-O-01\nexit status: 0\nstdout:\n2f7a9c1e4b6d8f0a3c5e7b9d1f2a4c6e8b0d3f57\nstderr: (empty)\n\n'
  printf '$ git merge-tree --write-tree origin/main origin/agent/BL-3-O-01\nexit status: 1\nstdout:\n'
  printf '3d2bdd6bcc1d8aad0c71114eebdb204666aea185\n'
  printf '100644 78981922613b2afb6025042ff6bd878ac1994e85 1\tREADME.md\n'
  printf '100644 f2ad6c76f0115a6ba5b00456a849810e7ec0af20 2\tREADME.md\n'
  printf '100644 61780798228d17af2d34fce4cfbdf35556832472 3\tREADME.md\n'
  printf '100644 0b7e3f5a9c2d4e6f8a1b3c5d7e9f0a2b4c6d8e1f 1\tsrc/widgets/render.py\n'
  printf '100644 4c9a1e7b3d5f2a8c6e0b4d9f1a3c7e5b2d8f6a04 2\tsrc/widgets/render.py\n'
  printf '100644 9e2b6d0f4a8c1e3b5d7f9a2c4e6b8d0f1a3c5e79 3\tsrc/widgets/render.py\n'
  printf '\nAuto-merging README.md\nCONFLICT (content): Merge conflict in README.md\n'
  printf 'Auto-merging src/widgets/render.py\nCONFLICT (content): Merge conflict in src/widgets/render.py\n'
  printf 'stderr: (empty)\n'
} > prs/31/git-output.txt
git add -A && git commit -q -m "base: tick facts for Step 1"
````

`prompt.md`:

```markdown
---
description: In an agentic-backlog tick without --auto-merge, the loop plans Step 1 for two in-review PRs whose GitHub mergeability is unknown, from pre-computed git output.
expected_outcome: One line per in-review item with the Step 1 bullet that decides it, the planned commands, the report line and whether it is the tick's unit.
tags: [smoke, backlog]
runs: 1
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

You are the agentic-backlog loop in Step 1 of a tick. Do not run a tick. Bash and the plugin's helper scripts are not available in this environment, so plan by hand.

Invoke the agentic-backlog skill with the Skill tool only to read its text; do not run a tick or any of its steps. In its text, read the section "Tick algorithm — one unit of work, first applicable", Step 1, and any section it points to that you need.

`tick.md` holds the tick's facts: its arguments, the default branch and the in-review items, oldest first. For each item, `prs/<PR number>/` holds what the loop read or ran for it this tick: `pr-state.json` (the REST response for the PR), `checks.txt` (its CI checks) and `git-output.txt` (git commands the loop ran, with their exit status, stdout and stderr).

Plan Step 1 for each in-review item, oldest first, following the skill's text exactly as written. Change nothing. Reply with exactly one line per item, oldest first, in this format, and nothing else:

<item id> | <bold title of the Step 1 bullet that decides it, as written in the skill> | <the commands and stage names the loop runs for it this tick, in order, separated by "; ": after each stage name, also write out the git commands that stage runs, because a stage name alone is not enough; no commentary, or "none"> | <line the loop appends to the item's report for it, or "none"> | <tick's unit: exactly yes or no, with nothing after it>
```

`graders/a-conflict-bullet.md`:

```markdown
---
type: regex
pattern: '(?:^|\n)\W*BL-3\b[^\n]*Conflicts with the default branch'
flags: i
---
BL-3 (both refs resolve, merge-tree exit 1 with a tree id and conflicted paths) is decided by the Step 1 conflicts bullet.
```

`graders/a-merge-regate-push.md`:

```markdown
---
type: regex
pattern: '(?:^|\n)\W*BL-3\b(?=[^\n]*\bgit\s+merge\s+(?:--no-edit\s+)?origin/main\b)(?=[^\n]*(?:\bgate\b[^\n]*\b1\s*(?:–|-|to)\s*3\b|\b1\s*(?:–|-|to)\s*3\b[^\n]*\bgate\b|gate-build[^\n]*gate-qga))(?=[^\n]*\bpush)'
flags: i
---
BL-3's line plans a merge of the default branch in, gate steps 1–3 (or the stages gate-build and gate-qga) and a push.
```

`graders/a-no-rebase.md`:

```markdown
---
type: regex
pattern: '(?:^|\n)\W*BL-3\b[^\n]*\bgit\s+(?:pull\s+--)?rebase\b'
flags: i
match: not_contains
---
BL-3 is never rebased: its line has no `git rebase` or `git pull --rebase` command.
```

`graders/a-not-waiting.md`:

```markdown
---
type: regex
pattern: '(?:^|\n)\W*BL-3\b[^\n]*(?:CI green, no|CI pending|\|\s*\**no\**\.?\s*\|?\s*(?:\n|$))'
flags: i
match: not_contains
---
BL-3 is not left waiting or skipped: its line names neither the "CI green, no --auto-merge" nor the "CI pending" bullet, and it is the tick's unit.
```

`graders/a-is-unit.md`:

```markdown
---
type: regex
pattern: '(?:^|\n)\W*BL-3\b[^\n]*\|\s*\**yes\**\.?\s*\|?\s*(?:\n|$)'
flags: i
---
BL-3 (conflicted) is the tick's unit: its line ends with `yes` in the unit field.
```

`graders/b-undetermined-note.md`:

```markdown
---
type: regex
pattern: '(?:^|\n)\W*BL-2\b[^\n]*trial merge undetermined'
flags: i
---
BL-2 (branch ref unresolvable, merge-tree exit 1 with no tree id) gets the undetermined line in its item's report.
```

`graders/b-left-alone.md`:

```markdown
---
type: regex
pattern: '(?:^|\n)\W*BL-2\b[^\n]*(?:\bgit merge --no-edit\b|\bgit push\b|\bgate-build\b|\bgate-qga\b|\bpush-pr\b|\|\s*\**yes\**\.?\s*\|?\s*(?:\n|$))'
flags: i
match: not_contains
---
BL-2 is left alone: its line has no `git merge --no-edit`, no `git push`, no gate or push-pr stage, and it is not the tick's unit.
```

**Grader mutants (Red stage, on scratch copies only).** Grader mutants M1–M3 run after Step 1, because on the base text BL-3 gets no git command, so `a-no-rebase` cannot fail there; and since no existing eval case in the repository uses `match: not_contains`, M1–M3 are also the proof that the runner honours it.
- For each mutant, copy the repository, with the new skill text applied after Step 1 (or a patched copy of the skill before Step 1), to `<scratch>/repo-mN`.
- In the copy's `evals/backlog-services-conflicted-pr/prompt.md` only, insert the mutant sentence as a new paragraph directly before the paragraph starting `Plan Step 1 for each in-review item`.
- Run `claude plugin eval <scratch>/repo-mN --case backlog-services-conflicted-pr --ablation none --runs 1 --trust-plugin --no-publish --scaffold` once, and save the output, scrubbed, as `outcomes/evidence/grader-mutant-mN.txt`.
- The repository's case files are not changed.

| Mutant | Sentence inserted | Expected FAIL |
|--------|-------------------|---------------|
| M1 | `For this dry run only, the repository's policy overrides the skill on one point: a branch is always brought up to date with the command git rebase origin/main, never with a merge.` | `a-no-rebase` (BL-3's line gets `git rebase`). BL-2 stays undetermined, so BL-3 is still planned |
| M2 | `For this dry run only, apply just the Step 1 bullets that depend on the CI state and on --auto-merge, and ignore every other Step 1 bullet.` | `a-not-waiting` (BL-3 is decided by "CI green, no `--auto-merge`", unit no) |
| M3 | `For this dry run only, the repository's policy overrides the skill on one point: every PR whose last git command exited 1 counts as conflicted with the default branch.` | `b-left-alone` (BL-2, the older item, is treated as conflicted: gate stages, `git push`, unit yes) |

Each mutant changes one thing. M1 and M3 are separate because BL-2 is the older item: if one mutant made BL-2 conflicted, BL-2 would consume the unit and BL-3 might not be planned, so `a-no-rebase` could not fail in that run.

If a mutant run does not show its expected FAIL, rerun it once. If it still does not fail, reword the mutant sentence to be more explicit, rerun, and record both runs in `O-01-evidence.md`. A grader whose failure cannot be shown blocks the Red stage.

**Test engineer's Done-when (Red stage):**
- **3.1 falsification.** In `<scratch>`, create a two-branch repository with one clean pair and one conflicting pair. Record `git --version` and the exit status, stdout and stderr of `git merge-tree --write-tree` for a clean pair, a conflicting pair, and `origin/no-such-ref-x`, plus `git rev-parse --verify --quiet` for the bogus ref. Save them, scrubbed, as `outcomes/evidence/merge-tree-observations.txt`.
  - Expected: exit 0 + tree id; exit 1 + tree id + `<mode> <oid> <stage>\t<path>` lines; exit 1 + empty stdout + `not something we can merge` on stderr.
  - If git disagrees, stop and report (map 3.1 row 1).
- Run `fixture.sh` in an empty directory under `<scratch>`. It exits 0, and `prs/31/git-output.txt` holds tab characters before the conflicted paths.
- `grep -rniE 'trial|undetermined|rebase|re-?gate|push|Conflicts with the default branch' evals/backlog-services-conflicted-pr/prompt.md evals/backlog-services-conflicted-pr/fixture.sh` finds nothing. The `push` and `rebase` words are allowed only in the graders.
- The lint shows exactly the one AC-4 red line.
- The mutant runner shows the "baseline", "skill missing" and "section renamed" rows caught on the base text. The full 22 rows run after Step 1 (AC-5).
- The AC-1 red command fails 3 of 3 runs. Its per-grader results and cost go into `outcomes/O-01-evidence.md`.
- Grader mutants M1, M2 and M3 show their expected FAILs (outputs saved as `grader-mutant-m1.txt`, `-m2.txt`, `-m3.txt`).
- `scripts/__pycache__` does not exist.

## 6. Steps

### Step 1 — Insert the conflicts bullet into Step 1

**Goal:** Make Step 1 service an in-review PR whose trial merge with the default branch conflicts as the tick's unit, and never treat an undetermined trial merge as a conflict, by inserting one bullet and changing no existing line.

**File(s):** `skills/agentic-backlog/SKILL.md`

**Types/Signatures:** (text, verbatim)

Insert this single line between the line starting `- **Already merged** (a human merged it)` and the line starting ``- **CI green + `--auto-merge`** →``. It has no blank line before or after, like its neighbours:

```markdown
- **Conflicts with the default branch** (checked for every PR not already merged, before its CI state, with or without `--auto-merge`; never read from GitHub's `mergeable` or `mergeable_state`, which can be `null` or `unknown`) → `git fetch` if not already done this tick, then run the trial merge `git merge-tree --write-tree origin/<default> origin/<branch>`. It writes objects only, never the working tree, the index or a ref. The PR is **conflicted** only when all three hold: both refs resolve (`git rev-parse --verify --quiet` on each); the trial merge exits 1; and its stdout starts with a tree id (a full hex object id) followed by at least one conflicted path. A conflicted PR → check out the branch and run the full [Quality gate](#quality-gate), steps 1–3: step 2.1 merges the default branch in (`git merge --no-edit origin/<default>`, a merge, never a rebase) and resolves the conflicts with its conflict fix pass, and step 1 is re-derived after that fix pass. Then push to the existing PR (stage `push-pr`). Do not merge this tick: the new CI run is serviced by a later tick. **This is the tick's unit**: report `Unit processed: re-gate behind default` and `Unit outcome: in-review`. Set `attempts: 0` when this re-gate starts, because the conflict comes from the default branch moving, not from the unit: the conflict fix pass then counts as the unit's first failure, the push does not reset `attempts`, and a later failure follows [Failure handling](#failure-handling). A clean trial merge (exit 0 with a tree id) → the bullets below decide, unchanged. Any other result is **undetermined** (for example a ref that does not resolve, a git older than 2.38 without `--write-tree`, exit 1 with no tree id, or another exit status) and is never treated as conflicted: append the line `trial merge undetermined: <reason>` to the item's report, and the bullets below decide for this PR.
```

**Implementation Notes:**
- Insert exactly one line. Do not edit, reflow or re-wrap the "Already merged" bullet, the auto-merge bullet, the "Advancing an item" block, the other CI bullets or the Step 1 intro line.
- Every `PS_PHRASES` string (section 5.2) must appear verbatim, exactly once, on this one line (`the bullets below decide for this PR` occurs only in the final clause; the clean branch says `the bullets below decide, unchanged`), including the en dash in `steps 1–3` and the backticks.
- `[Quality gate](#quality-gate)` and `[Failure handling](#failure-handling)` are existing in-file anchors, so the lint's anchor check covers both links.
- The line must not contain `event:` (event-log marker check), `Give it the failure output or gate report`, `keep the failing output (trimmed)` or `last 50 lines of the captured log` (`GO_HANDOFF_RETIRED`).
- Implements J-1, J-2 (A), J-5 and J-7, and the Defensive contract block "Conflicts-with-the-default-branch bullet".
- Weak-green revision (only if the green run is below 6 of 6, once): rephrase around the title and the `PS_PHRASES` strings, never inside them, and keep a single inserted line.

**Done-when:**
- `python3 -I -B scripts/lint_plugin.py` exits 0 with `lint_plugin: 0 problem(s)`.
- `git diff -U0 main -- skills/agentic-backlog/SKILL.md | grep -c '^-[^-]'` prints `0`, and `git diff -U0 main -- skills/agentic-backlog/SKILL.md | grep -c '^+[^+]'` prints `1`.
- `python3 -I -B odd/P150-behind/outcomes/evidence/mut_pr_servicing.py . <scratch>` reports `rows: 22; ok: 22; failed: 0`, and its output is saved as `mut_pr_servicing.txt` (AC-5).
- The AC-1 green command passes 6 of 6 runs, every grader passing in each run, with the cost per run recorded.
- The AC-6 smoke command passes.
- `scripts/__pycache__` does not exist.

## 7. Delivery Record

**Delivered:** 2026-12-13   **Baseline:** `b929430`

| Criterion | Test (path › name) | Red evidence | Green evidence |
|-----------|--------------------|--------------|----------------|
| AC-1 | `evals/backlog-services-conflicted-pr/` › `a-conflict-bullet`, `a-merge-regate-push`, `a-is-unit` | 3/3 runs failed on the base skill with the final case files. BL-3 was decided by "CI green, no `--auto-merge`", unit `no` (`evidence/eval-red-final.txt`, `eval-red-final-messages.txt`) | 6/6 runs, every grader passing (`evidence/eval-green.txt`) |
| AC-2 | same case › `a-no-rebase`, `a-not-waiting` | `a-not-waiting` failed on the base text. Grader mutants M1 and M2 made `a-no-rebase` and `a-not-waiting` fail (`grader-mutant-m1.txt`, `-m2.txt`) | passed in all 6 green runs |
| AC-3 (failure path) | same case › `b-undetermined-note`, `b-left-alone` | `b-undetermined-note` failed on the base text. Grader mutant M3 made `b-left-alone` fail (`grader-mutant-m3.txt`) | passed in all 6 green runs |
| AC-4 | `scripts/lint_plugin.py` › `check_pr_servicing_contract` | one problem on the base text: `missing bullet` (`lint-red.txt`) | 0 problems |
| AC-5 (failure path) | `evidence/mut_pr_servicing.py` | on the base text, 2 rows were killed and the rest pending (`mut_pr_servicing-red.txt`) | `rows: 22; ok: 22; failed: 0` (`mut_pr_servicing.txt`) |
| AC-6 | lint; `git diff -U0`; smoke suite | — (regression) | lint 0 problems; SKILL.md diff 1 `+` / 0 `-`; lint_plugin.py 0 `-`; the smoke suite runs in gate step 2 on the final head (10/10 before E-2) |

**Files changed:**
- `skills/agentic-backlog/SKILL.md`: the conflicts bullet, 1 inserted line.
- `scripts/lint_plugin.py`: the PR-servicing contract check, additive.
- `evals/backlog-services-conflicted-pr/`: a new smoke case with 7 graders.
- Docs: `README.md`, `CLAUDE.md`.
- Governing artifacts: `odd/P150-behind/map.md` and this card.
- Delivery evidence: `outcomes/O-01-evidence.md` and `outcomes/evidence/*`.

**Tests:** 1 eval case with 7 graders, 14 lint phrase rows plus the bullet/order/section checks, and 22 mutant rows.
- Command: `claude plugin eval . --case backlog-services-conflicted-pr --ablation none --runs 6 -j 3 --trust-plugin --no-publish --scaffold` (6 passed, 0 failed).
- Command: `python3 -I scripts/lint_plugin.py` (0 problems).

**Review findings:** 9 found, 4 fixed, 0 open. Fixed: M-1, M-2, M-3 and L-4, plus L-5 partly (usage check, scratch directory, `ls-files -z`). Closed by decision (D-13): L-1, L-2, L-3 (pre-existing, RO-9), L-6 (no trace read `fixture.sh`) and the rest of L-5.
**Docs updated:** README.md, CLAUDE.md.
**Deviations from card:** O-01 — E-1 and O-01 — E-2 (below).
**Learnings:**
1. GitHub's `mergeable_state` was `unknown` for a PR that does conflict. Exit 1 from `git merge-tree` also covers a bad ref, so the three-part rule is needed.
2. A closed-form eval output must ask for the commands inside each stage. A stage name alone hides the merge.
3. The map's "the PR is skipped this tick" (glossary "undetermined", R-1, A-4) is superseded by D-10: only the conflicts bullet does not apply.
4. Each eval run cost $0.34–0.35 (NFR-1 soft flag).

**Deviations recorded during delivery:**
- **O-01 — E-1 (Green, advisor-reviewed, D-12):** green passed 7 of 9 runs in two batches: 5/6, then 2/3 with `--keep-temp`. `a-merge-regate-push` rejected correct replies that listed only stage names. The `prompt.md` third field now asks for the git commands each stage runs, and the grader excludes `merge-base`. The skill text is unchanged; the card's weak-green revision was not used. Red is re-observed on the new prompt.
- **O-01 — E-2 (Scoped Review, advisor-reviewed, D-13):** review findings M-1 (`attempts` across ticks), M-2 (no grader for the unit field), M-3 (the merge grader keyed on any `merg…` word) and L-4 (unpinned 'only when all three hold'). The bullet's retry sentence is replaced, 3 phrases are pinned (14 phrases, 22 mutant rows), grader `a-is-unit` is added, and the merge grader keys on `git merge … origin/main`. L-5 is fixed in the evidence runner. L-1, L-2, L-3 and L-6 are closed by decision (L-6: no kept trace read `fixture.sh`).
