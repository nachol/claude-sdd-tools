# O-10 — PR servicing on demand

**Map:** `../map.md`   **Depends on:** O-09   **Risk:** medium

## 1. Outcome

A tick with no `in-review` item no longer loads the PR-servicing rules: they live in `references/backlog-pr-servicing.md`, which the loop reads through a lint-pinned trigger sentence kept under "Step 1 — Service open PRs", and PRs are serviced exactly as before.

## 2. Acceptance Criteria

Notation:
- **Baseline:** commit `e7c70d2`. Its core is 77,984 bytes, with `CORE_CEILING_BYTES = 77991`. Line numbers refer to that core.
- **Core:** `skills/agentic-backlog/SKILL.md`. **PS:** `references/backlog-pr-servicing.md`. **Lint:** `python3 -I -B scripts/lint_plugin.py [<root>]`.
- **Runner:** `odd/P160-context-diet/outcomes/evidence/mut_pr_servicing_ondemand.py`. **Verbatim script:** `verbatim_pr_servicing.py`, same folder. Both take `<repo> <scratch>` and follow their O-09 counterparts (`mut_failure_handling.py`, `verbatim_failure_handling.py`): constants come from the branch's lint module, a missing prerequisite is `PENDING` and counts as failed, and each mutant row requires exit 1 plus the message at the named file.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** the finished branch **When** Lint runs **Then** it prints `0 problem(s)` and exits 0; `CORE_CEILING_BYTES` equals the core's `wc -c` and is ≤ 74,400 | Test: Runner › `B0 baseline`, `B1 ceiling equals size`, `B2 ceiling at most 74400` |
| AC-2 | **Given** a copy with one on-demand mutation (**failure path**) **When** Lint runs **Then** it exits 1 with the `on-demand contract: ` message: T1 trigger deleted, T2 trigger moved below `### Step 1b — Resume unblocked items`, T3 stub heading renamed (all at the core); T4 PS deleted (at PS); T5 README row deleted, T6 its third cell changed (at `README.md`). The trigger names a relaunched stage of this step's re-gate as its first case | Test: Runner › `T1`–`T6` |
| AC-3 | **Given** a copy whose core is one byte above the ceiling (**failure path: limit exceeded**) **When** Lint runs **Then** it exits 1 with the `core-ceiling contract: ` size message | Test: Runner › `C1` |
| AC-4 | **Given** a copy with one PR-servicing mutation (**failure path**) **When** Lint runs **Then** it exits 1 with the `pr-servicing contract: ` message at PS: P1 conflicts bullet moved after the CI green + `--auto-merge` bullet, P2 moved before the Already-merged bullet → out of order; P3 conflicts bullet deleted from PS and added to the core's Step 1 → missing bullet (binding row); P4 the pinned Quality gate link changed back to `](#quality-gate)` → missing phrase. A rule that moved out of the core is still caught: PS naming `backlog-plan` (N1) → `backlog-dependencies contract: ` message, PS naming `references/backlog-parallel.md` (N2) → `parallel contract: ` message. The existing `odd/P150-behind/outcomes/evidence/mut_pr_servicing.py`, unedited, prints `rows: 22; ok: 22; failed: 0; pending: 0` | Test: Runner › `P1`–`P4`, `N1`, `N2`; `mut_pr_servicing.py` › all rows |
| AC-5 | **Given** the finished branch **When** the Verbatim script runs **Then** it prints `verbatim: ok`: `ps-ref` (PS is the section 5 layout with lines 355–364, only link targets changed), `core-diff` (the core differs from the baseline only by lines 355–364 → the trigger line), `lint-diff` (by `ast`, only the changes that section 5 lists), `evals-scope` (under `evals/`, only the five `covers.txt` files of J-5 differ, each by the one added line) | Test: Verbatim script › the four checks |
| AC-6 | **Given** the finished branch **When** the six earlier P160 runners (`mut_*.py` of O-01 – O-04, O-08, O-09) run **Then** the only rows that are not `ok` are the historical `mut_quality_gate.py` G8 and `mut_registry_negative_pins.py` B1 | Test: the six runners › all rows; output in `evidence/runners-regression-o10.txt` |
| AC-7 | **Given** no `prompt.md`, grader, fixture or `case.yaml` changed **When** the full smoke suite of the quality gate runs on the finished branch **Then** the five cases of J-5 pass, and `backlog-services-conflicted-pr` costs ≤ $0.45 (**failure path: limit exceeded**). Each cost is recorded next to its baseline cost, taken from the suite run of the 1.8.0 release, whose tree equals the baseline's. A regression guard: green on the baseline by design | Test: `evals/<case>/graders/*`; output in `evidence/eval-baseline-o10.txt`, `evidence/eval-green-o10.txt` |

## 3. Scope

**In:**
- Core lines 355–364 move to PS. One stub trigger, one registry entry and one README layout row.
- `check_pr_servicing_contract` reads PS. The ceiling goes down.
- Five `covers.txt` files declare PS.
- The lint bullets of `CLAUDE.md` and `README.md` say where the conflicts bullet now is (docs stage).

**Out:**
- Rewording any rule, the merge-queue, GitLab or parallel references, or "Pacing".
- Changing prompts, graders, `max_turns` or `allowed_tools`; editing delivered runners.
- Step 1b, Step 2 and the other sections of O-11.

**Applies from the map:** R-1 – R-4; NFR-1 – NFR-3; the hard constraints "lint pins are moved, never dropped" and "existing eval cases are not loosened"; D-22 (every-tick text stays), D-28 and D-40 (registry-derived scans cover PS with no edit), D-48 (historical rows); section 2.5.

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Internal mapping (what moves) | Move 355–364 as one block, 4,269 bytes: Already merged, Conflicts, CI green + `--auto-merge`, "Advancing an item" with its two bullets, CI green without `--auto-merge`, CI red, CI pending. Keep 351–354 (heading, intro) and 365–366 ("go to End of tick") | Every moved line is read only when an `in-review` or merged item exists. Since O-09, other features added no line here: P180 only rewrote the auto-merge bullet, which is still a servicing bullet. The merge-queue, GitLab and parallel rules already live in their own references. Keeping "Advancing an item" would leave the core above 74,400 | decided |
| J-2 | Behavioral contract (trigger) | One trigger, text in section 5. It fires before any decision about an `in-review` item and before Reconstruction advances a merged item | Call sites outside Step 1: the `/goal` wait (core 515; `backlog-gitlab.md` 54), the merge queue and GitLab rules that apply bullets by name (`backlog-merge-queue.md` "Step 1 with the queue" and "Servicing the head"; `backlog-gitlab.md` "In-review MRs"), and Reconstruction "advanced as in Step 1" (core 129, 132), which runs before Step 1. Their links target the kept heading, so no reference is edited | decided |
| J-3 | Internal mapping (lint pins) | `PS_SKILL` keeps its name and points at PS. `PS_SECTION` becomes PS's `## ` heading. The one phrase with a link is link-rewritten. All 14 phrases and the order rule stay | In a scratch copy with only the text moved, Lint reported one problem: the pr-servicing check. No merge-queue, forge, parallel, loop-state or hook pin reads these lines (`FG_RULES` and `PAR_REF_PINS` pin their own references). Keeping the names lets `mut_pr_servicing.py` follow unedited (22/22 in the scratch copy). Checks 21 and 22 read only the core, so moved rules would escape their name bans: as D-28, both also require zero occurrences (`backlog-plan`; `references/backlog-parallel.md`) in every `OD_SCAN_FILES` entry except the core, which keeps its own rule (none; exactly once). Rows N1 and N2 prove it | decided |
| J-4 | Configuration (ceiling) | Set to the measured size. The scratch copy gave 74,239 bytes with 0 lint problems; the re-gate case added to the trigger in review makes the final size 74,298 (102 under the target) | Map R-4. Baseline has 7 bytes of slack, so the "ceiling equals size" rows of the earlier runners are red there and green again after this outcome | decided |
| J-5 | Edge cases (eval coverage and cost) | Add PS to `covers.txt` of `backlog-services-conflicted-pr`, `backlog-automerge-guard`, `backlog-merge-queue`, `backlog-merge-queue-gitlab` and `backlog-dependencies`, and run all five. Only the first has a fixed cost bound. If another costs more than ~$0.30, NFR-2 applies: record both costs and decide in a Decision Log row | These five plan Step 1 for `in-review` or merged items. The last four are newer than the map, so NFR-2 names no bound for them. `backlog-reconstructs-from-pr-block` has no merged PR, and `backlog-remote-mode-routing` plans only commands, so neither needs PS | decided |

## 5. Contract

Trigger, the line that replaces 355–364 in the core:

```markdown
Before you decide anything about an `in-review` item (when a relaunched stage belongs to a re-gate of this step, also when a `/goal` turn, the merge queue or the GitLab rules apply a bullet of this step), and before [Reconstruction](#file-source) advances a merged item, read `${CLAUDE_PLUGIN_ROOT}/references/backlog-pr-servicing.md`, because it holds the bullets of this step in order (already merged, conflicts with the default branch, CI green with and without `--auto-merge`, CI red, CI pending), which of them are the tick's unit, and how an item advances after its PR merged.
```

PS layout (in moved lines, `](#x)` becomes `](../skills/agentic-backlog/SKILL.md#x)`; nothing else changes):

```markdown
# PR servicing

This file is part of the agentic-backlog skill (`skills/agentic-backlog/SKILL.md`) and holds the bullets of its [Step 1](../skills/agentic-backlog/SKILL.md#step-1--service-open-prs). Other step names are [Tick algorithm](../skills/agentic-backlog/SKILL.md#tick-algorithm--one-unit-of-work-first-applicable) steps of that skill, and "gate step" names a step of its [Quality gate](../skills/agentic-backlog/SKILL.md#quality-gate). The loop reads this file when the trigger sentence of Step 1 applies.

## Step 1 — Service open PRs

⟨baseline lines 355–364⟩
```

README row, last in the `### Loop skill layout` table:

```markdown
| Step 1 — Service open PRs | `references/backlog-pr-servicing.md` | Before deciding anything about an `in-review` item (a `/goal` turn included); before Reconstruction advances a merged item |
```

`scripts/lint_plugin.py`, the only changes:

```python
PS_REF = "references/backlog-pr-servicing.md"
PS_SKILL = PS_REF                              # was the core
PS_SECTION = "## Step 1 — Service open PRs"
# PS_PHRASES: only the "run the full [Quality gate](…), steps 1–3" entry changes, link target only
# check_pr_servicing_contract: docstring and comments name the reference; no logic change
# check_backlog_dependencies_contract, check_parallel_contract: one loop each over OD_SCAN_FILES[1:],
#   reporting a reference that names DEP_PLAN_NAME, resp. PAR_REF; nothing else
# OD_SECTIONS: one entry appended: heading "### Step 1 — Service open PRs", reference PS_REF,
#   trigger = the core line above, when = the README row's third cell, character for character
CORE_CEILING_BYTES = ...                       # the measured wc -c of the core
```

### Defensive contract

```text
check_pr_servicing_contract(root: Path) -> None
  Validates:  root → an existing directory (guaranteed by main())
  Fails with: never raises; PS unreadable → "file does not exist"; section, bullet or phrase absent, or bullet
              out of order → the existing message; all reported at PS (lint exit 1)
  Invariants: reads PS only; appends to `problems` only; every baseline assertion kept

OD_SECTIONS entry "### Step 1 — Service open PRs"
  Validates:  by check 16: stub heading, trigger inside the stub, PS exists, README row equal
  Fails with: each violation → its existing "on-demand contract: …" message (lint exit 1)
  Invariants: earlier entries unchanged and first; D-28/D-40 scans include PS

CORE_CEILING_BYTES
  Validates:  core size, by check 17
  Fails with: core above it → "core-ceiling contract: …" (lint exit 1)
  Invariants: only goes down; equals the core size after this outcome

Trigger sentence (loop text; trust boundary: PR and CI state from the forge)
  Validates:  an `in-review` or merged item → PS is read before any decision about it
  Fails with: PS cannot be read → no new rule; lint guarantees that PS ships with the plugin
  Invariants: servicing rules, their order and what counts as a unit are unchanged
```

## 6. Steps

### Step 1 — Create the PR-servicing reference

**Goal:** PS exists with the moved rules, word for word.

**File(s):** `references/backlog-pr-servicing.md`

**Types/Signatures:**

```text
PS = title, bridge paragraph, "## Step 1 — Service open PRs", baseline lines 355–364 (section 5)
```

**Implementation Notes:**
- Copy the lines from `git show e7c70d2:skills/agentic-backlog/SKILL.md`; do not retype them.
- Five links are rewritten. End the file with one newline.

**Done-when:** Verbatim `ps-ref` is ok and Lint exits 0 (the core is unchanged so far).

### Step 2 — Cut the core and move its pins

**Goal:** The core keeps the stub, and Lint enforces the new location and size.

**File(s):** `skills/agentic-backlog/SKILL.md`, `scripts/lint_plugin.py`, `README.md`

**Types/Signatures:**

```python
PS_REF: str; PS_SKILL: str; PS_SECTION: str; PS_PHRASES: Tuple[str, ...]
OD_SECTIONS: Tuple[OnDemandSection, ...]; CORE_CEILING_BYTES: int
```

**Implementation Notes:**
- Make all changes together: Lint is red in between.
- `PS_REF` must be defined before `OD_SECTIONS` uses it. Set the ceiling last, from `wc -c`.
- Implements the three lint blocks and the trigger block of the Defensive contract.

**Done-when:** Lint exits 0, the Runner prints `failed: 0`, `mut_pr_servicing.py` prints `ok: 22`, Verbatim `core-diff` and `lint-diff` are ok, and AC-6 holds.

### Step 3 — Declare the eval coverage

**Goal:** A later change to PS selects the cases that exercise it.

**File(s):** `evals/backlog-services-conflicted-pr/covers.txt`, `evals/backlog-automerge-guard/covers.txt`, `evals/backlog-merge-queue/covers.txt`, `evals/backlog-merge-queue-gitlab/covers.txt`, `evals/backlog-dependencies/covers.txt`

**Types/Signatures:**

```text
references/backlog-pr-servicing.md
```

**Implementation Notes:**
- Append the line once to each file and change nothing else under `evals/`.

**Done-when:** Lint exits 0 (check 19), the Verbatim script prints `verbatim: ok`, and AC-7 holds.

## 7. Delivery Record

**Delivered:** 2026-12-25   **Baseline:** `e7c70d2`

| Criterion | Test | Red evidence | Green evidence |
|-----------|------|--------------|----------------|
| AC-1 | `mut_pr_servicing_ondemand.py` B0–B2 | B1 failed, B2 pending (ceiling 77991) | ok |
| AC-2 | same, T1–T6 | pending: no registry entry | ok |
| AC-3 | same, C1 | passed on the baseline (regression row) | ok |
| AC-4 | same, P1–P4, N1, N2; `mut_pr_servicing.py` | P1–P4 pending: no reference; N1, N2 were added with the review fix and are not in the saved red run | ok; 22/22 |
| AC-5 | `verbatim_pr_servicing.py` | four checks failed | `verbatim: ok` |
| AC-6 | six earlier runners | not run | only G8 and B1 not ok |
| AC-7 | five J-5 eval cases | green on the baseline by design | recorded by the gate in `evidence/eval-green-o10.txt` |

**Files changed:** `skills/agentic-backlog/SKILL.md` (bullets replaced by the trigger), `references/backlog-pr-servicing.md` (new), `scripts/lint_plugin.py` (pins moved, scans widened, ceiling), `README.md` and `CLAUDE.md` (layout row, lint wording), five `covers.txt`, this card, its two runners, the evidence files under `evidence/` and the map.
**Runner method:** five of the six earlier runners ran from temporary copies with `max_workers=1`, see `evidence/runners-regression-o10.txt`.
**Tests:** 16 runner rows and 4 verbatim checks added — command: `python3 -I -B odd/P160-context-diet/outcomes/evidence/mut_pr_servicing_ondemand.py <repo> <scratch>` — result: 16 passed, 0 failed; lint 0 problems.
**Review findings:** 2 found, 2 fixed, 0 open — the backlog-plan and parallel-reference scans did not cover the moved rules; a relaunched re-gate could skip the new file.
**Docs updated:** `README.md`, `CLAUDE.md`
**Deviations from card:** the trigger also names a relaunched re-gate; the two scans now cover every reference; the core is 74,298 bytes, not 74,239. Card sections 5, AC and J rows were updated to match. Steps 1–3 were implemented in one implement-agent launch.
**Learnings:** (1) A move can silently narrow a "must not name" check that reads only the core: the next move must scan for them. (2) Six concurrent lints make the forge self-test pass its timeout, so the older runners fail their clean rows even on an idle machine; with one worker they pass.
