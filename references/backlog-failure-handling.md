# Failure handling

This file is part of the agentic-backlog skill (`skills/agentic-backlog/SKILL.md`) and holds the bodies of its [Failure handling](../skills/agentic-backlog/SKILL.md#failure-handling) section and of its Infra failures and CI failures subsections. Step names (Step 1, Step 1b) are [Tick algorithm](../skills/agentic-backlog/SKILL.md#tick-algorithm--one-unit-of-work-first-applicable) steps of that skill, and "gate step" names a step of its [Quality gate](../skills/agentic-backlog/SKILL.md#quality-gate). The loop reads this file when a trigger sentence of those sections applies.

A unit fails when the delivery skill returns `BLOCKED`/`PARTIAL`, a gate step 1–3 fails, its PR CI is red, or a remote operation fails past its REST fallback. **Classify first**:

- **`infra`**: the cause is the environment, not the deliverable → [Infra failures](#infra-failures).
- **Everything else**: `code-test`, `artifact` or `refine` → the steps below.

**Record the cause.** Right after appending the `gate-fail` event of any gate step or of a red CI, `infra` failures included, and before the usage-log `sync` of that event, the coordinator runs:

```bash
timeout 110 python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_usage.py" classify \
    --root "$(git rev-parse --show-toplevel)" --item <id> --reason <reason> \
    [--cases-dir <dir>] [--case <name>]... <<'EOF'
<reason qga: the FAIL rows of the Quality Gate Result, verbatim; otherwise empty>
EOF
```

The reason comes from the table in `${CLAUDE_PLUGIN_ROOT}/references/usage-log.md`, section Gate causes. A failure classified `infra` has reason `infra`, whatever its step. Append the stdout line to the item's report. When the failed cases are known by name (affected cases, or a runner that names them), pass one `--case` per failed case and `--cases-dir` with `commands.affected_cases.cases_dir`, or the runner's case folder when that is unset. If any failed case name does not match `[A-Za-z0-9][A-Za-z0-9._-]{0,63}` or is not a folder of the cases folder, pass neither `--case` nor `--cases-dir`. Only the coordinator runs it, never a worker.

A non-zero exit, a timeout or a missing `python3` adds `usage log` to `Fallbacks used` and the report line `gate cause: not recorded (<reason>)`, and nothing else. It never changes a verdict, a retry, a block or the tick's status.

1. **First failure → one retry**, unless the failure is a delivery `BLOCKED` caused by the spec, plan, map or card itself. Examples: `agentic-spec` BLOCKED, plan gaps, a runway conflict, a card that cannot be written. Those go straight to step 2.
   - A retry **never re-runs spec, plan, or map creation**. It is a **fix pass** (stage `fix-pass`) on the unit's branch:
     - `code` failures (build/lint errors, merge conflicts with the default branch, quality-gate `code` items, review findings left open) → `implement-agent`. Give it the step to fix: for a gate step 2 failure, the fix-pass handoff of [Quality gate](../skills/agentic-backlog/SKILL.md#quality-gate) step 2; otherwise the gate report or, for a red CI, the failed jobs' output. Also give it the governing artifacts and conventions, and the note that it runs unattended.
     - `test` failures (failing tests, quality-gate `test` items) → `test-agent`. Give it the step to fix as for `code` failures, with the note that it runs unattended.
   - Commit the fix as a **new commit** `fix(<id>): …`. The unit is always committed before the gate. Then re-run the **full** quality gate, steps 1–3; step 1 is re-derived as described in [Quality gate](../skills/agentic-backlog/SKILL.md#quality-gate). Increment `attempts`.
   - For a red-CI failure, the fix is committed as a **new commit** on the existing PR branch. Gate steps 1–3 are re-run, and only after they pass is it pushed. A later tick checks the next CI run; a second red CI is the second failure.
2. **Second failure → blocked.**
   - Consult the advisor with an Escalation Brief: the unit, both failure reports, and the options (mark blocked, or one targeted fix the brief spells out). If the advisor gives a concrete, minimal fix, apply it once and re-gate. If that fails too, or the advisor is unavailable, block.
   - Commit any remaining uncommitted work on the unit's branch with the message prefix `wip(<id>):`. Skip this if the tree is already clean. Push the branch and open a **draft PR**, or `gh pr ready --undo` an existing one, whose body contains the failure reports.
   - `set_state(id, status: blocked, block_kind, blocked_at: now, report)`. `block_kind` is:
     - `artifact` for a spec/plan/map/card-level block;
     - `refine` when `refine_pending` is non-empty;
     - otherwise `code-test`.

     GitHub source: label `agent:blocked` plus a comment with the report. Remove the `inflight` entry.
   - Increment `consecutive_blocked`.
3. Return to the default branch and continue with [End of tick](../skills/agentic-backlog/SKILL.md#end-of-tick). The next tick moves on to other items. A blocked item is skipped until a human unblocks it (see **Unblock** under [State and sources](../skills/agentic-backlog/SKILL.md#state-and-sources)).

**Circuit breaker:** when `consecutive_blocked` reaches `--max-blocked` (default 3), stop the loop (`ScheduleWakeup` with `stop: true`) and report the blocked units and their reasons. Any unit that reaches `in-review` resets the counter.

## Infra failures

A failure is `infra` only when the failing output shows an environment cause:

- `ENOSPC` / "No space left on device";
- network or DNS errors;
- GitHub 5xx, a secondary rate limit, or a GraphQL error that the [REST fallback](../skills/agentic-backlog/SKILL.md#remote-operations) also could not get past;
- a stale `.git/index.lock` with no running `git` process;
- a stage killed by a signal or by the OOM killer;
- a `flock` wait timeout;
- a stage that died three times ([Reconciliation](../skills/agentic-backlog/SKILL.md#tick-start--reconciliation-and-preconditions));
- a CI job that failed before any project step ran (runner setup, checkout, cancelled run).

When in doubt it is **not** `infra`: a failing test is never `infra`. For [Quality gate](../skills/agentic-backlog/SKILL.md#quality-gate) step 2 the verdict is the classification, and this list covers the other stages.

1. **Clean up**, without touching tracked files or work the loop did not make:
   - `git worktree prune`;
   - delete each `cleanup.paths` entry from the [project config](../skills/agentic-backlog/SKILL.md#project-config), but only if `git check-ignore -q <path>` confirms it is ignored **and** `git ls-files <path>` is empty (no tracked file was force-added under it);
   - remove `.git/index.lock` only when no `git` process is running.

   Record what was freed in the report.
2. **Count it.** Increment `infra_attempts`. `attempts` and `consecutive_blocked` do not change. If `infra_attempts` is still below `infra.max_failures` (default 3), **retry the same stage**:
   - a stage that writes files (`spec`, `map`, `refine`, `deliver`, `implement`, `fix-pass`) first runs [salvage-and-restore](../skills/agentic-backlog/SKILL.md#salvage-and-restore), so the retry starts from the last stage commit, never from partial output;
   - a gate stage is retried from that step (`gate-build`: salvage-and-restore first only when [Quality gate](../skills/agentic-backlog/SKILL.md#quality-gate) step 2 says);
   - `push-pr` and `ci` are retried with the idempotency checks of [tick-start](../skills/agentic-backlog/SKILL.md#tick-start--reconciliation-and-preconditions) step 5.4.
3. **When `infra_attempts` reaches `infra.max_failures`:**
   - Run salvage-and-restore if the stage writes files (`gate-build`: on the condition of item 2), so the branch is left at its last stage commit and the tick can return to the default branch.
   - Set `status: blocked`, `block_kind: infra`, `failed_stage: <stage>`, `blocked_at: now`, record the last cause in the report, and remove the `inflight` entry. Push and open a draft PR only if the remote is reachable. GitHub source: if the label or comment cannot be written, queue it in `pending_sync`.
   - Increment `consecutive_blocked`. **This deviates on purpose from "infra never counts"**: when the environment is broken, every remaining item hits the same wall. Counting the final block lets the circuit breaker stop the loop instead of blocking the whole backlog one item at a time.
   - A human fixes the environment and unblocks the item; [Step 1b](../skills/agentic-backlog/SKILL.md#step-1b--resume-unblocked-items) relaunches `failed_stage`.

## CI failures

When a PR's CI is red, read the failed jobs ("CI checks"; `gh run view <run-id> --log-failed` for the log).

- **A project step failed** (build, lint, tests, any step the repository defines) → a normal failure of the unit (step 1 or 2 above). The fix is always a real commit.
- **The failure is `infra`** (see the list above) → rerun the failed jobs ("Rerun failed CI jobs" in [Remote operations](../skills/agentic-backlog/SKILL.md#remote-operations)) and increment `infra_attempts`. Past the cap → blocked `infra` as above.
- **The rerun is not permitted** (403 or a permission error from the primary or the fallback, or reruns disabled) → straight to `blocked`, `block_kind: infra`, `failed_stage: ci`, with the reason "CI rerun not permitted". It is not an authentication `ERROR`, and it is not retried.
- **Never push an empty commit to retrigger CI.**
