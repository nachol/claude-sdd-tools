# Parallel delivery

This file is part of the agentic-backlog skill (`skills/agentic-backlog/SKILL.md`): below, "this skill" means that skill, and "Step" names a step of its [Tick algorithm](../skills/agentic-backlog/SKILL.md#tick-algorithm--one-unit-of-work-first-applicable). The loop reads this file at tick-start step 3, right after the [project config](../skills/agentic-backlog/SKILL.md#project-config), when `max_parallel` is above 1, `worker_for_one` is set, or `inflight` has an entry with `"worker": true`. When the key is not on, nothing in this file applies because of it, except the warning. Where this file differs from this skill or from its other reference files, this file wins; whatever it does not mention is unchanged. With `max_parallel` 1 and the key not on, make no selection: finish the worker entries, if any; otherwise the tick runs as it does without this file.

Only delivery runs in parallel: a **worker**, a sub-agent in its own git worktree, runs the delivery stages of one unit. This thread is the **coordinator**. It is the only writer of `state.json`, the event log, the dependency map and the item reports, and it runs the gate, the push and the PR of one unit at a time. The loop still merges one PR at a time and never writes the backlog file.

It replaces these rules by name:

- "One unit of work per tick": the units of a batch are together the tick's unit.
- "Delivery skills run in this thread": a worker invokes them with the Skill tool in its own thread. `quality-gate-agent` is still launched by the coordinator only.
- In [Inflight registry](../skills/agentic-backlog/SKILL.md#inflight-registry), one entry per unit of the batch, with `"worker": true` and `"handoff": "<absolute path>"` added, and `"launched": true` once its agent is launched; `stage` is `implement` (SDD) or `deliver` (ODD) for as long as the worker runs.
- In `references/backlog-inflight-reconciliation.md`, "This session: the entry is dead" and step 5, for an entry with `"worker": true`: see [Worker entries at tick start](#worker-entries-at-tick-start).

## Selection

`worker_for_one` takes the literal `true` or `false`; any other value gets the report line `config: invalid worker_for_one (<value>); using false`. The key is on only when it is the literal `true` and the tick runs under `/loop` or `/goal`.

Select after Step 1 and Step 1b, when neither used the tick's unit.

1. The candidates are the items that Step 2 may take, in order, then those that Step 3 may take, in order, under the unchanged rules for eligibility, dependencies, keys held by a member of the merge queue, and `status`. The Step 3 candidates start with each item of state `triaged` that has no `branch`, no map in `artifacts` and no `inflight` entry: a session died between its triage and its branch. Such an item needs no `deps: eligible` line, as it passed that check before its triage. It is not triaged again: it goes on at Step 3 item 2 with its stored Triage Result (`triage`). A stored `NEEDS_INPUT` or `SPLIT` verdict is handled as item 4 below handles a new one, so it does not end the tick.

   When the dependency check of `references/backlog-dependencies.md`, run first by Step 3, fails, add no Step 3 candidate, copy its lines as that file says, and still deliver the Step 2 candidates. End `STOPPED`, with the stop reason that file gives, only when there is none.
2. Read the conflict keys that each candidate declares, as the "Declared" bullets of [Keys a branch holds](backlog-merge-queue.md#keys-a-branch-holds) say, with or without `merge_queue`. Names are compared as written, also those that the config does not have. A declaration that could not be read is `null`; no declaration is `[]`.
3. Run the helper with `max` = `max_parallel`. Each `id` is a JSON string, an issue number too (`"12"`):

   ```bash
   timeout 60 python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_parallel.py" select <<'EOF'
   {"max": 2, "candidates": [{"id": "BL-1", "keys": ["protocol"]}, {"id": "BL-2", "keys": []}]}
   EOF
   ```

   It goes through the candidates in order. The first one gets `parallel: run <id>`. A later one gets the first line that applies: `parallel: wait <id> (full)` when `max` units already run; `parallel: wait <id> (keys unreadable)` when its keys or those of the first one are `null`; `parallel: wait <id> (conflict key <k> with <id>)` when a unit that runs declares the same key; else `parallel: run <id>`.
4. Triage the new items that got `run`, in that order and one at a time. After a `NEEDS_INPUT` or `SPLIT` verdict, or a proposed dependency that makes the item wait, persist it as this skill says, take the item out of the candidates and run `select` again before the next triage. This does not end the selection.
5. Copy the `parallel: wait` lines of the last run into the tick report. A waiting item is not triaged and gets no state entry.

With the key on, a batch of one unit gets a worker, whatever `max_parallel` is; otherwise it runs as today, without a worker. When `select` exits with a status other than 0, report `parallel: selection failed (exit <n>)` and deliver the first candidate as today, also with the key on.

## Launch

1. Make sure that `.claude/worktrees/` is in `.git/info/exclude`.
2. For each unit, in order: choose the branch name (`agent/<id>` or `agent/<id>-next-<n>`), create it with `git branch --no-track <branch> origin/<default>` (`<default>` when there is no remote), set the item fields that Step 2 item 1 or Step 3 sets, write the input file, create an empty hand-off file `.agentic-backlog/workers/<id>.md`, and write the `inflight` entry. Persist it before the launch. At each launch and relaunch, `touch` the hand-off file just before the Agent call, so that `status` sees a fresh time. Before each launch and relaunch persist the entry without `launched`.
3. Launch the workers in one message, one `general-purpose` agent per unit, each with `isolation: "worktree"`. Right after the Agent call, write `"launched": true` to each launched entry and persist.
4. The brief of a worker holds:
   - the absolute paths of the main checkout, the input file and the hand-off file, and the branch;
   - first command: `git switch <branch>`; if it fails, stop, and write nothing but that error to the hand-off file;
   - the stages to run, in order, each with the Skill tool in its own thread: `agentic-spec` with `--then plan`, then `agentic-implement` on its plan; or, for a new ODD item, `agentic-odd-map <input file> --out odd/<id>/ --then none`, then `agentic-odd-deliver <map path> --next`, with the map path from the `Map:` field of the map Result; for a later outcome, `agentic-odd-deliver <map path> --next`, with the refine `agentic-odd-map <map path> --then none` first when `refine_pending` or `guidance` is non-empty (give both texts). Never leave out `--then none`: without it the map skill delivers an outcome itself. After a `BLOCKED` spec or map, or a refine that leaves no eligible outcome, run no further stage;
   - in every Result block, write paths relative to the repository root;
   - after each stage, append its Result block to the hand-off file as the skill printed it, with a quoted Bash heredoc (`<<'HANDOFF_END'`; take another delimiter if the block has that line), and then make one stage commit with the message of [Stage commits](../skills/agentic-backlog/SKILL.md#stage-commits);
   - run every build, lint and test command under the gate lock, in the form that [Project config](../skills/agentic-backlog/SKILL.md#project-config) gives (unless `locks.gate` is `false`), with the absolute path of the lock file; the `locks.commands` rules apply too, whatever `locks.gate` is, so give their `match` and `lock` pairs and `locks.wait_s`. Start a locked command with `run_in_background` and wait for it, because the lock wait can be longer than the Bash tool's 600 s limit. Exit status 75 or a lock timeout is never a test failure. Pass all of this on to the role agents;
   - when no stage is left, also after `BLOCKED` or `PARTIAL`, append `worker: done` as the last line;
   - use absolute paths, because a `cd` does not persist between Bash calls;
   - The worker must not push, fetch, open a PR, launch `quality-gate-agent`, or write the state, the event log, the dependency map (`.agentic-backlog/map.md`), the backlog file or `agentic-backlog.yaml`. The delivery skills update the ODD outcome map in the worktree as they do today.
5. If the harness refuses `isolation: "worktree"`, launch no worker. Keep the first unit and undo the others: remove their `inflight` entries, delete their new branches (`git branch -d`), remove the state entry of an item that was new, SDD or ODD (GitHub source: also its `agent:*` label), and return an ODD item that already had a map to `triaged`. Delete every hand-off file of the batch. Remove `worker` and `handoff` from the first entry, check out its existing branch, deliver that unit as today, and report `parallel: isolation unavailable`.

## Waiting

When the Agent calls return with the workers finished, go on with [Worker entries at tick start](#worker-entries-at-tick-start) at once. When they run in the background:

- Under `/loop`, end the tick `WAITING_BACKGROUND` with one `ScheduleWakeup` of at most 900 seconds. The completion notification of a worker, or the wakeup, starts the next tick with the same arguments.
- Under `/goal` or in a single tick, wait inside the turn with one bounded Bash command, run with the Bash tool's timeout set to 600000 ms, that polls `status` every 30 seconds until no worker is `running`, for at most `ci.watch_timeout_s`. Workers still running then: end the turn `WAITING_BACKGROUND`.

Refresh `heartbeat_at` of each running entry before the tick ends and after such a wait.

## Worker entries at tick start

The owner check of tick-start step 3 comes first and is unchanged for an owner that is another live process: `STOPPED`. For the other entries with `"worker": true`, first finish an interrupted branch rename as step 5.1 of `references/backlog-inflight-reconciliation.md` says (no `branch` but a `prev_branch`: `git branch -m <prev_branch> <branch>`), before any `status` or `release`. Then run from the repository root, right after reading this file:

```bash
timeout 120 python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_parallel.py" status --handoff "<handoff>" --branch "<branch>" --repo "<root>" --stale-after <s>
```

`<s>` is the larger of `inflight.stale_after_s` and `locks.wait_s` + 3600, so that a worker that waits for the gate lock is not stale. An exit status other than 0 ends the tick `ERROR` with the printed line as the stop reason, and changes nothing.

| Line | Owner is this session | Owner process is dead |
|------|-----------------------|-----------------------|
| `worker: done <branch>` | Ready for post-delivery | Ready for post-delivery |
| `worker: running <branch>` | Leave it. Never treat a running worker of this session as dead | Dead |
| `worker: stale <branch>` | Stop the agent if it is still listed, then dead. If it cannot be stopped, leave it for the next tick | Dead |

When the owner is this session, an agent is known to have ended when its completion notification came or its Agent call returned with the worker finished. A worker whose agent is known to have ended, or is missing from a listing of the running agents that you actually read, without `worker: done` is dead, whatever `status` prints. When the agents cannot be listed (after a compaction there may be no list and no stored id), `status` decides. An entry without `"launched": true` was never launched: it is dead, unless `status` prints `worker: done`.

After the old owner of each entry has been judged, set `owner` to this tick's values and `heartbeat_at` to now on every entry that this tick takes over, and persist before acting on any of them.

**A dead worker.** Run `release` as [Post-delivery](#post-delivery) item 1 says. Then infer the next stage from the commits of the branch, with the list of tick-start step 6, except when the branch has no commit and `artifacts` has a map: the stage is then `refine` when `refine_pending` or `guidance` is non-empty, else `deliver`, never `map`. A branch that already has a delivery commit is ready for post-delivery. Otherwise increment `relaunches` and launch a worker again for the stages that are left, with the same hand-off file, after tick-start steps 4, 7 and 8. When `relaunches` would exceed 2, do not relaunch: the unit is an `infra` failure with cause "worker died 3 times" and that stage as `failed_stage`, handled in post-delivery.

**While a worker runs**, the tick does only this section, the relaunch of a dead worker included: no Step of the Tick algorithm, no new unit, no PR. Refresh the heartbeats and wait as in [Waiting](#waiting).

**When no worker runs**, first reconcile an entry without `"worker": true` with the unchanged rules of step 5 (its unit is part of the batch: do not end the tick there), then run post-delivery for the others.

## Post-delivery

A path taken from a hand-off file can start with `…/.claude/worktrees/agent-*/`: strip that prefix before you record it or pass it on, to a relaunched worker too.

Run tick-start steps 4, 7 and 8 first. Then, for each unit, in item order, on its own:

1. Before every `release`, a dead worker's and Step 1b's included: a dead worker can leave `index.lock` in its worktree, so when the branch has a worktree and no `git` process is running (`pgrep -x git` finds nothing), remove the file that `git -C <worktree> rev-parse --git-path index.lock` names, if it exists; otherwise leave it, and `release` may keep the worktree. Then run `release` from the repository root:

   ```bash
   timeout 600 python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_parallel.py" release --repo "<root>" --branch "<branch>" --salvage "<root>/.agentic-backlog/salvage"
   ```

   Exit 0 (`release: removed`, `release: none` or `release: main`): go on, and record the line, with the patch path if it has one, in the report. Any other exit status (3 is `release: kept <branch> (<reason>)`) blocks the unit as `infra` with that line as the cause and leaves the worktree. Never remove a worktree in another way, and never with `--force`.

   For a unit blocked in this way, or by the refused checkout of item 2, set `failed_stage` from the commits of its branch: `gate-build` when it has a delivery commit, else the stage that [a dead worker](#worker-entries-at-tick-start) would run next. Put the line and the worktree path, if it has one (from `git worktree list`), in the report. Its hand-off file stays. When a human unblocks it, Step 1b runs `release` before it checks out the branch. On `release: kept`, set the item `blocked` again with `blocked_at` now, report that line, and take the next unblocked item. Otherwise, while the hand-off file exists, do item 2 below and delete the file after that write. Then, for `failed_stage: gate-build`, go on with items 3 and 4 instead of relaunching it, so that an ODD unit gets its `outcome` and its branch name; relaunch any other stage as Step 1b says. In both cases, when the item already has a `pr` (its branch was pushed as a draft PR), set `outcome`, skip the rename, and on a gate pass push and mark that PR ready, as Step 1b item 4 says, instead of creating one.
2. Check out the branch in the main checkout; if git refuses, block the unit as `infra`. Copy the Result blocks of the hand-off file into the item's report, record `artifacts` from the Spec or Map Result, clear `refine_pending` and `guidance` after a refine that is not `BLOCKED` (when this item runs from Step 1b, clear only `refine_pending` and keep `guidance`, which the human may have written after `blocked_at`), and append the `stage-end` and `decision` events of each stage.
3. Apply the first case that fits the way the delivery ended:
   - a worker that died more than 2 times: block the unit as `infra` at once, with no gate and no retry, remove its entry (with `worker`, `handoff` and `launched`) and delete its hand-off file;
   - a spec or map `BLOCKED`: an artifact block, with no retry and no fix pass;
   - a refine that leaves no eligible outcome: Step 2 item 3 (the refine PR or `needs-input`);
   - otherwise: for ODD the `outcome`, `refine_pending` and rename rules of Step 2 item 5, then gate steps 1–3, [Failure handling](../skills/agentic-backlog/SKILL.md#failure-handling), and [Push and PR](../skills/agentic-backlog/SKILL.md#push-and-pr). A hand-off file with `worker: done` and no delivery Result fails gate step 1. A dead worker's delivery commit without a Result follows step 5.3.

   When the entry moves on to its next stage, remove `worker`, `handoff` and `launched` from it in the same write, and delete the hand-off file only after that write. A retry of a stage then runs in the main checkout, as today. A unit that ends without moving to a next stage (a spec or map `BLOCKED`, a `needs-input`) has its hand-off file deleted in the same way, after the write that ends it; a unit that item 1 or the checkout of item 2 blocked as `infra` keeps it, because its Results are not in the report yet.
4. Return to the default branch.

A unit that ends `blocked` does not stop the next one. `consecutive_blocked` counts each unit, and the circuit breaker is checked after the last unit. The PRs of a batch are merged by later ticks under Step 1, one per tick.

## Result

The [Result](../skills/agentic-backlog/SKILL.md#result) block names every unit of the batch in `Item`, `Unit outcome` and `PR`, in the same order, separated by `; `. `Unit processed`, `Method`, `Verdict`, `Gate result` and `Failure class` follow the same order and separator. A tick that ends `WAITING_BACKGROUND` lists the running units in `Item`, with `n/a` as their outcome and `none` as their PR.
