# Tick start — in-flight reconciliation

This file is part of the agentic-backlog skill (`skills/agentic-backlog/SKILL.md`) and holds the in-flight parts of its [Tick start — reconciliation and preconditions](../skills/agentic-backlog/SKILL.md#tick-start--reconciliation-and-preconditions) section: the live-owner rules of tick-start step 3, the sub-steps of tick-start step 5 (item n of that list is step 5.n), and [Salvage-and-restore](#salvage-and-restore). As in that section, "step" means a tick-start step, and "Step 1b" or "Step 2" means a [Tick algorithm](../skills/agentic-backlog/SKILL.md#tick-algorithm--one-unit-of-work-first-applicable) step. The stop when the owner is alive, and everything else of tick start, stays in that section. The loop reads this file when a trigger sentence of that section applies.

## Tick-start step 3 — Live owner?

   - **This session:** if `owner.pid` and `pid_start` equal this tick's own owner values, the entry is **dead**. This session survived its own stage dying, for example after `Esc`, an API error that ended the turn, or a new `/goal` turn.
   - **Same host:** otherwise, the owner is alive if a process with `owner.pid` exists and has the same `pid_start`.
   - **Different host:** the owner is alive if `heartbeat_at` is younger than `inflight.stale_after_s`.

## Tick-start step 5 — Reconcile a dead `inflight` entry

   1. **Branch.**
      - If `branch` does not exist but `prev_branch` does, the session died during a rename: finish it with `git branch -m <prev_branch> <branch>`.
      - If neither exists, drop the entry, record it in the item's report, mark the item `blocked` (`block_kind: infra`, `failed_stage: null`, reason "branch lost"), and continue with step 6.
      - If HEAD is on another branch, check out the entry's branch, but only if the tree is clean (ignoring `.agentic-backlog/`). Otherwise stop with the list of dirty files.
   2. **Dirty tree on the entry's branch.** This is the only place where the loop accepts a dirty tree. It is the dead stage's unfinished output: the unit started from a clean tree, and every finished stage was committed. Run [salvage-and-restore](#salvage-and-restore).
   3. **Already complete?** If the [stage completion test](../skills/agentic-backlog/SKILL.md#stage-commits) passes, the stage finished and only its bookkeeping was lost. Do not re-run it. Move the entry to the next stage and continue the unit from there.
      - If a delivery commit exists but its Result is missing from the report, gate step 1 is re-derived as it is after a fix pass.
   4. **Otherwise, relaunch the same stage** from its own starting point. Increment `relaunches` and take ownership. A relaunch is **not** a failure: `attempts` and `consecutive_blocked` do not change.
      - `deliver` re-creates its card from a clean tree, so the red phase is verified again.
      - `implement` reuses the committed spec and plan.
      - `gate-build` and `gate-qga` simply run again.
      - `push-pr` compares `git ls-remote origin refs/heads/<branch>` with `git rev-parse HEAD`. It pushes when they differ, and creates the PR only if "PR for a branch" (loop PRs only) finds none.
      - `ci` checks whether a rerun already started before requesting one.
   5. **Third death.** When `relaunches` would exceed 2 for the same stage, do not relaunch. Treat the unit as an `infra` failure ([Infra failures](../skills/agentic-backlog/SKILL.md#infra-failures)) with cause "stage died 3 times".
   6. **This is the tick's unit.** The resumed stage, and the rest of that unit's normal flow (the rename and `outcome` rules of Step 2 item 5, the gate, push and PR), is this tick's unit. Skip tick-start steps 6–8 and all [Tick algorithm](../skills/agentic-backlog/SKILL.md#tick-algorithm--one-unit-of-work-first-applicable) steps. Go to [End of tick](../skills/agentic-backlog/SKILL.md#end-of-tick) when the unit is done.

## Salvage-and-restore

Used for the dead stage in step 5.2, and before an `infra` retry or block of a stage that writes files ([Infra failures](../skills/agentic-backlog/SKILL.md#infra-failures)). It applies only to the unit's own branch, with an `inflight` entry naming that branch.

1. If `.git/index.lock` exists and no `git` process is running (`pgrep -x git` finds nothing), remove it.
2. `mkdir -p .agentic-backlog/salvage`.
3. `git add -A && git diff --cached --binary > .agentic-backlog/salvage/<item>-<stage>-<UTC timestamp>.patch`. Both commands must exit 0.
4. **Only if the patch is complete**, restore the branch with `git reset --hard HEAD && git clean -fd`. Complete means the patch file is non-empty and `git apply --check -R --cached <patch>` succeeds, so the patch reproduces the staged changes exactly. A patch cut short by a full disk fails this check. Never pass `-x`, so ignored files survive. If saving failed, **stop** and touch nothing: losing the output is worse than a stopped loop.
5. Record the patch path in the report.
