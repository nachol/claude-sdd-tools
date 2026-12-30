# Spec — Parallel delivery in the backlog loop

## 1. Problem Statement

The backlog loop delivers one unit per tick. A backlog with several independent items waits for each delivery (spec, plan, implementation, tests, review) in turn, although nothing orders them. The person who runs the loop wants independent items delivered at the same time, without weakening the quality gate, the recovery after a dead session, or the behaviour of a project that does not opt in.

### 1.1 Constraints

- **Hard:** with `max_parallel` absent or 1 and `worker_for_one` not on, the loop behaves exactly as before, with two exceptions: guard rule 4 also covers `agent-*` worktrees at any value, and an invalid `worker_for_one` gets its warning.
- **Hard:** every unit passes the same quality gate; the loop merges one PR at a time; the loop never writes the human-authored backlog file.
- **Hard:** GitHub and GitLab, file source and GitHub source.
- **Hard:** `skills/agentic-backlog/SKILL.md` stays at or below `CORE_CEILING_BYTES`.
- **Hard:** no change to the root `agentic-backlog.yaml` and no plugin version change.
- **Soft:** helpers use the Python 3.8 standard library only.

### 1.2 Success Criteria

| # | Criterion | Metric | Verification Method |
|---|-----------|--------|---------------------|
| SC-1 | `max_parallel` defaults to 1, and 1 with `worker_for_one` not on changes nothing but guard rule 4, which covers `agent-*` worktrees at any value, and the warning for an invalid `worker_for_one` | The new rules are reached only through one config row that requires a value above 1, `worker_for_one` set or an existing worker entry; a key that is set but not on applies none of them because of the key, except its warning | Lint pin on the row; inspection |
| SC-2 | Two units run together only when they declare no common conflict key | `select` returns the chosen set for a candidate list | Self-test |
| SC-3 | One writer of state, events and map; serial merge; same gate | The reference states it; delivery is the only parallel phase | Lint pins on the reference |
| SC-4 | A dead session loses no work | `release` removes a worktree only after a verified patch, or when it is clean | Self-test on temporary repositories |
| SC-5 | A blocked unit does not stop the others; the breaker counts all units | The reference states it | Lint pin |
| SC-6 | The guard hook protects the backlog file and the config inside a loop worktree | A write there is blocked while a stage runs | Guard self-test fixtures |

### 1.3 Glossary

| Term | Definition |
|------|-----------|
| Unit | One SDD item, or one outcome of an ODD item, delivered on one branch |
| Batch | The units that one tick selects for delivery: two or more run at the same time, each in a worker; a batch of one goes to a worker only with `worker_for_one` on |
| Coordinator | The loop's own thread |
| Worker | A sub-agent that runs the delivery stages of one unit in its own git worktree |
| Hand-off file | `.agentic-backlog/workers/<id>.md` in the main checkout, written by one worker |

## 2. Chosen Solution

Only delivery runs in parallel. The coordinator selects a batch, launches one worker per unit with `isolation: "worktree"` (none for a batch of one without `worker_for_one`), and waits. When the workers end, it takes the units one at a time back into the main checkout and runs the existing gate, push, PR and merge rules on each.

### 2.1 Why This Solution

The delivery skills, the gate, both providers and both sources are reused unchanged. Heavy test runs stay one at a time. No branch is ever checked out in two places at the moment a loop step needs it.

### 2.2 Key Design Decisions

| # | Decision | Choice | Rationale | Source |
|---|----------|--------|-----------|--------|
| D-1 | Approach | One coordinator, one sub-agent per unit, each in its own worktree | Approved by the user | from-input |
| D-2 | What runs in parallel | Delivery stages only | Gate and merge rules stay as they are | advisor-reviewed |
| D-3 | Worktree creation | Harness `isolation: "worktree"`; the worker switches to the loop's branch | A nested agent of an isolated worker starts in the same worktree (probed); a coordinator-made worktree would leave nested agents in the main checkout (documented) | advisor-reviewed |
| D-4 | Finding a worktree | By branch, from `git worktree list --porcelain` | Survives a dead session and a compaction; no stored path | advisor-reviewed |
| D-5 | Waiting | The tick ends `WAITING_BACKGROUND` with one fallback wakeup | A stalled worker cannot leave the loop without a pulse | advisor-reviewed |
| D-6 | Liveness and Results | A hand-off file per unit | Durable, readable after compaction, needs no agent id | advisor-reviewed |
| D-7 | Selection | Declared conflict keys only; a helper decides | No diff exists before delivery; predicted keys are a measurement, not a promise | advisor-reviewed |
| D-8 | A batch of one | Runs as today, without a worker, unless `worker_for_one` is on: then a worker delivers it | Off: no new risk when there is nothing to parallelize. On: the delivery stays out of the coordinator's context, which carries every earlier unit | self-decided |
| D-9 | Stage names | A worker's entry uses `implement` (SDD) or `deliver` (ODD) plus `worker: true` | No event vocabulary change | self-decided |
| D-10 | Invalid `max_parallel` | Warning, treated as 1 | The safe value is today's behaviour | advisor-reviewed |

### 2.3 Decision Validation Table

| Assumption | Evidence / Source | How to falsify | Impact if wrong |
|------------|-------------------|----------------|-----------------|
| A worker can launch role agents and they work in its worktree | Probe: nested agent reported the worker's worktree and branch | Run a batch and check the commits' branches | Changes land in the main checkout; the clean-tree check stops the loop |
| A worker has the advisor, the Skill tool and resolved plugin paths | Probe: all three confirmed | Read a worker's Result | Deliveries resolve `self-decided` |
| Nesting allows coordinator → worker → role agent → sub-agent | Claude Code sub-agents docs: three layers by default | Set depth 1 and run | The worker performs roles inline, as the delivery skills already do |
| Workers do not outlive the coordinator's process | Not documented; treated as dead when the owner process is dead | Kill a session mid-batch and look for later commits | A relaunch finds the branch busy; `release` refuses or saves first |

## 3. Public API Contract

### 3.1 Module Structure

| File | Change |
|------|--------|
| `references/backlog-parallel.md` | new: every rule of this spec that the loop follows |
| `scripts/agentic_parallel.py` | new: `select`, `release`, `status`, `self-test` |
| `scripts/loop_guard.py`, `odd/P160-hooks/outcomes/evidence/files_hook_contract.py`, `hooks/fixtures/cases/` | rule 4 covers loop worktrees |
| `skills/agentic-backlog/SKILL.md` | one `max_parallel` row in the Project config table (it is the trigger), the Reserved line without `max_parallel` and `conflict_keys`, a cut that pays for the rest |
| `skills/workflow-status/SKILL.md` | several `inflight` entries; a `worker` entry |
| `templates/agentic-backlog.yaml` | commented `max_parallel` example, Reserved line |
| `README.md` | section, config row, Reserved line |
| `scripts/lint_plugin.py`, `CLAUDE.md` | new pins and their description |
| `evals/backlog-parallel-wiring/` | new: the loop reads the reference when `max_parallel` is above 1; tagged `smoke`, like the existing loop-trigger case `backlog-merge-queue` |

### 3.2 Types and Enums

The `inflight` entry keeps its fields and gains three, for a worker only: `"worker": true`, `"handoff": "<absolute path>"` and, once its agent is launched, `"launched": true`. `inflight` MAY hold several entries, one per unit of the batch.

Hand-off file: the worker appends each delivery Result block as the skill prints it, and its last line is `worker: done` (also after `BLOCKED` or `PARTIAL`).

### 3.3 Error Model

`scripts/agentic_parallel.py` exit status: 0 done; 2 usage or invalid input; 3 `release` kept the worktree; 4 a git command or a file read failed (`release` answers 3 once it has found the worktree).

### 3.4 Primary API

```
python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_parallel.py" select        # JSON on stdin
python3 -I -B ".../agentic_parallel.py" release --repo <root> --branch <b> --salvage <dir>
python3 -I -B ".../agentic_parallel.py" status --handoff <file> --branch <b> --repo <root> --stale-after <s>
python3 -I -B ".../agentic_parallel.py" self-test
```

- `select` input: `{"max": <int ≥ 1>, "candidates": [{"id": "<id>", "keys": ["<name>", …] | null}, …]}`; every `id` is a JSON string, issue numbers included. It prints one line per candidate, in order: `parallel: run <id>`, or `parallel: wait <id> (full)`, `parallel: wait <id> (conflict key <k> with <id>)`, `parallel: wait <id> (keys unreadable)`. The first candidate always runs. `keys: null` means unreadable: such a unit runs only as the first one, and then alone.
- `release` finds the worktree of the branch. No worktree prints `release: none <branch>`; the main checkout prints `release: main <branch>`; both exit 0 and change nothing. With uncommitted changes (tracked or untracked, not ignored) it writes `<dir>/<branch with / as ->-<UTC>.patch`, checks it with `git apply --check -R --cached`, and only then restores the worktree with `git reset --hard HEAD` and `git clean -fd` inside it. It unlocks a locked worktree, runs `git worktree remove` without `--force`, and then deletes the harness's placeholder branch `worktree-<worktree folder name>` with `git branch -d` when it exists. It prints `release: removed <branch>`, plus ` (saved <patch>)` when it wrote one, or `release: kept <branch> (<reason>)` with exit 3. Ignored files are removed with the worktree. It keeps the worktree (exit 3), before touching the index, when it cannot save what is there: a file hidden from git status, staged content that differs from the working tree, a submodule folder or a nested repository.
- `status` prints `worker: done <branch>` when the hand-off file's last non-empty line is `worker: done`; `worker: stale <branch>` when neither the hand-off file, the worktree's files nor the branch head changed for `--stale-after` seconds; `worker: running <branch>` otherwise; `worker: error <branch> (<reason>)` with exit 4 when it cannot read what it needs.

### 3.5 Configuration

| Parameter | Type | Default | Valid Range | Description |
|-----------|------|---------|-------------|-------------|
| `max_parallel` | integer | 1 | ≥ 1 | Largest number of units in one batch |
| `worker_for_one` | boolean | `false` | `true`, `false` | Under `/loop` or `/goal`, a worker also delivers a batch of one |

`conflict_keys` in an item (file: its yaml block; GitHub source: `conflict-key:<name>` labels) is read for selection as `references/backlog-merge-queue.md` reads it, with or without `merge_queue`. Names are compared as written; the config's `conflict_keys` mapping is not needed for selection.

### 3.6 Configuration Validation Rules

| Check | Error |
|-------|-------|
| `max_parallel` is not an integer ≥ 1 | `config: invalid max_parallel (<value>); using 1` in the tick report |
| `worker_for_one` is not `true` or `false` | `config: invalid worker_for_one (<value>); using false` in the tick report |

### 3.7 Configuration Logging Format

N/A — the loop has no configuration log line.

## 4. Behavioral Contract

### 4.1 Core Flows

**Trigger.** The `max_parallel` row of the Project config table is the trigger: with a value above 1, with `worker_for_one` set, or with a `worker: true` entry in `inflight`, the loop reads `references/backlog-parallel.md` right after the project config at tick-start step 3. Where the reference differs from the skill or another reference, the reference wins; whatever it does not mention is unchanged. Over `backlog-merge-queue.md` it differs only in selection: selection compares key names as written, while the queue's own rules keep ignoring unknown names.

**Selection** happens after Step 1 and Step 1b, when neither used the unit.

1. Candidates are the Step 2 items in order, then the Step 3 items in order, under today's eligibility, dependency, merge-queue key and `status` rules. The Step 3 candidates start with each `triaged` item without a branch, map or `inflight` entry (a session died during selection): it needs no `deps: eligible` line and goes on from its stored Triage Result; a stored `NEEDS_INPUT` or `SPLIT` verdict is handled like a new one and does not end the tick. When the dependency check (`backlog-dependencies.md`) fails, no Step 3 candidate is added and the Step 2 ones are still delivered; the tick ends `STOPPED` only when there is none.
2. Keys are the declared ones, so selection needs no triage. The loop runs `select` over the candidates and triages only new items that got `run`. A `NEEDS_INPUT` or `SPLIT` verdict is persisted, frees its slot and does not end the selection: `select` runs again without that candidate. A waiting candidate is not triaged, gets no state entry and gets its helper line in the tick report.
3. With `worker_for_one` on (the literal `true`, in a tick under `/loop` or `/goal`), a batch of one unit gets a worker, whatever `max_parallel` is; otherwise it runs as today, without a worker. When the key is not on, it changes nothing but its warning.

**Launch.**

1. The coordinator ensures `.claude/worktrees/` is in `.git/info/exclude`.
2. For each unit, in order: it chooses the branch name (`agent/<id>` or `agent/<id>-next-<n>`), creates it with `git branch --no-track <branch> origin/<default>` (`<default>` when there is no remote), sets the item `in-progress`, writes the input file, creates an empty hand-off file, and writes the `inflight` entry without `launched`.
3. It launches all workers in one message, each with `isolation: "worktree"`, and right after the Agent call writes `launched: true` to each launched entry. A relaunch persists the entry without `launched` first.
4. The brief of a worker holds: the absolute paths of the main checkout, the input file and the hand-off file; the branch; the instruction to run `git switch <branch>` first and to stop if it fails; the stages to run with the Skill tool in its own thread, with `--then none` on every `agentic-odd-map` call (new item: `<input file> --out odd/<id>/ --then none`; refine: `<map path> --then none`; then `agentic-odd-deliver <map path> --next`); repository-relative paths in every Result block; one stage commit per stage with the skill's stage messages; every build, lint and test command under the gate lock and the `locks.commands` rules, locked commands in the background, a lock timeout never counting as a test failure; append each Result block to the hand-off file with a quoted heredoc and end it with `worker: done`. The worker MUST NOT push, fetch, open a PR, launch `quality-gate-agent`, or write the state, the event log, the dependency map, the backlog file or `agentic-backlog.yaml` (an ODD unit's own `map.md` is part of its delivery).
5. If the harness refuses `isolation: "worktree"`, the loop launches no worker. It keeps the first unit and undoes the others: it deletes their new branches and `inflight` entries, removes the state entry of an item that was new, SDD or ODD (GitHub source: also its `agent:*` label; it is triaged again later), returns an ODD item that already had a map to `triaged`, and deletes all hand-off files. It checks out the existing branch of the first unit, delivers it as today and reports `parallel: isolation unavailable`.

**Waiting.** When the Agent calls return inline, the coordinator goes on at once. When they run in the background:

- under `/loop`, the tick ends `WAITING_BACKGROUND` with one fallback `ScheduleWakeup` of at most 900 seconds, and refreshes `heartbeat_at` of each running entry; a worker's completion notification or the wakeup resumes it;
- under `/goal` or a single tick, it waits inside the turn, polling `status` (Bash timeout 600000 ms), bounded by `ci.watch_timeout_s` per turn.

**Worker entries at tick start.** These rules replace the live-owner decision and step 5 for an entry with `worker: true`.

The coordinator touches a hand-off file at each launch and relaunch. It first finishes an interrupted branch rename (tick-start step 5.1) for worker entries, before `status` or `release`. After judging the old owner, it rewrites `owner` and `heartbeat_at` on every entry it takes over and persists before acting. In the same session, an agent is known to have ended when its completion notification came or its Agent call returned with the worker finished. A worker whose agent is known to have ended, or is missing from a listing of the running agents that was actually read, is dead unless `done`. When agents cannot be listed (for example after a compaction), `status` decides. A same-session entry without `launched: true` was never launched and is dead unless `done`.

`--stale-after` is the larger of `inflight.stale_after_s` and `locks.wait_s` + 3600, so a worker that waits for the gate lock is not stale.

1. Owner is another live process → `STOPPED`, as today.
2. Owner is this session → `status` decides: `done` → post-delivery; `running` → leave it; `stale` → stop the agent if it is still listed, then treat it as dead.
3. Owner process is dead → `status` `done` → post-delivery; otherwise dead.
4. A dead worker: `release` (post-delivery step 1), then infer the next stage from the branch's commits with the orphan rule of tick-start step 6; with no commit and a map in `artifacts` the stage is `refine` when `refine_pending` or `guidance` is set, else `deliver`, never `map`. A branch that already has a delivery commit goes to post-delivery. Otherwise increment `relaunches` and launch a worker again. More than 2 relaunches → `infra` failure of that unit.
5. While any worker entry is `running`, the tick starts no other unit and services no PR: it relaunches dead workers, refreshes heartbeats and waits (`WAITING_BACKGROUND` under `/loop`, inside the turn under `/goal` or a single tick).

Any path taken from a hand-off file has a `.../.claude/worktrees/agent-*/` prefix stripped before it is recorded or passed on, to a relaunched worker too.

**Post-delivery**, when no worker is running. For each unit, in item order, on its own:

1. `release` its branch. Before every `release` (a dead worker's and Step 1b's included), its worktree's `index.lock` is removed when no `git` process is running. `release: kept` blocks the unit as `infra` and leaves the worktree; for this block and for a checkout refused in step 2, `failed_stage` is set from the commits (`gate-build` when a delivery commit exists) and the report names the worktree, if any. When the item is unblocked, Step 1b runs `release` before the checkout and leaves it `blocked` if the worktree is still kept; otherwise it does step 2 below once, deletes the hand-off file, and for `gate-build` goes on with steps 3 and 4 instead of relaunching the stage. When the item already has a `pr` (its branch was pushed as a draft PR), it sets `outcome`, skips the rename and, on a gate pass, pushes and marks that PR ready instead of creating one.
2. Check out the branch in the main checkout. Copy the Result blocks from the hand-off file into the item's report, record `artifacts` from the Spec or Map Result, clear `refine_pending` and `guidance` after a refine that is not `BLOCKED` (from Step 1b only `refine_pending`; `guidance` may have been written after `blocked_at`), and emit each stage's `stage-end` and decision events. Delete the hand-off file after the write that moves the unit on or ends it; a unit blocked as `infra` keeps it.
3. Apply today's rules for the way the delivery ended:
   - a worker that died more than 2 times → blocked `infra`, with no gate and no retry; its entry and hand-off file are removed;
   - a spec or map `BLOCKED` → an artifact block, with no retry and no fix pass;
   - a refine that leaves no eligible outcome → Step 2 item 3 (refine PR or `needs-input`);
   - a delivery Result, or none → ODD outcome, `refine_pending` and rename (Step 2 item 5), gate steps 1–3, failure handling, push and PR, events.
4. Return to the default branch.

A hand-off file with `worker: done` and no Result block is a delivery without a Result: gate step 1 fails as it does today.

The batch is the tick's unit. A unit that ends `blocked` does not stop the next one. `consecutive_blocked` counts each unit, and the circuit breaker is checked after the last unit. The Result block names every unit of the batch in `Item`, `Unit outcome` and `PR`, in the same order, separated by `; `.

**PRs of a batch** are merged by later ticks under today's Step 1 rules, one per tick.

### 4.2 Edge Cases

| # | Scenario | Expected Behavior |
|---|----------|-------------------|
| EC-1 | Only one candidate is free | With `worker_for_one` on, a worker delivers it; otherwise it runs as today, without a worker |
| EC-2 | Two candidates share a key | The second waits and is reported |
| EC-3 | A worker reports an error and no `worker: done` | Dead worker: released, relaunched, at most twice |
| EC-4 | The session dies during post-delivery | The entry in a gate or push stage follows today's rules; the others keep `worker: true` and follow the worker rules; entries in today's stages are reconciled first |
| EC-5 | Two entries are dead | Both are reconciled in the same tick |
| EC-6 | The second unit is behind after the first is merged | Gate step 2.1 or Step 1 merges the default branch in, as today |
| EC-7 | The patch of a dead worker cannot be verified | The worktree stays; the unit is blocked `infra` |
| EC-8 | `max_parallel` is lowered to 1 while worker entries exist | The loop still reads the reference, because a `worker: true` entry exists, and finishes them |
| EC-9 | A unit is blocked with a kept worktree, `max_parallel` is back to 1, `worker_for_one` is not on (a single tick counts as not on) and no worker entry is left | Known limit: the reference is not read, or is read but not applied, so the unit cannot be resumed. A person removes the worktree after saving its work, sets `max_parallel` back above 1, or runs the loop under `/loop` or `/goal` with `worker_for_one: true` |

### 4.3 Concurrency and Thread Safety

The coordinator is the only writer of `state.json`, the event log, the map and the reports. A worker writes its own worktree, its branch and its own hand-off file. Project commands run under the gate lock, which linked worktrees share. Git serializes ref updates.

### 4.4 Shutdown and Lifecycle

A worktree lives from the worker's launch to `release`. The harness MAY remove a clean worktree without commits on its own; `release` then prints `release: none`.

## 5. Non-Functional Requirements

N/A — no thresholds beyond the success criteria.

## 6. Internal Mapping

| Concept | Implementation |
|---------|----------------|
| Worktree of a branch | `git worktree list --porcelain` |
| Lock shared by worktrees | `$(git rev-parse --git-common-dir)/agentic-backlog/locks/gate` |
| Guard rule 4 in a worktree | a path below `<root>/.claude/worktrees/agent-*/` (the folders the harness makes for sub-agents) is judged as the same relative path below `<root>`; other worktrees are unchanged |

## 7. Explored and Discarded

- **One `claude -p` process per unit** — supervision, permissions and cleanup would have to be built.
- **A workflow script** — fixed fan-out that depends on each user's plan and settings.
- **Coordinator-run `git worktree add`** — agents launched by a worker would start in the main checkout.
- **Parallel gates** — the gate's tests would contend for the same lock and resources; checkouts would collide.
- **Predicted conflict keys for selection** — a prediction that is wrong would start two units that collide, and the gate catches collisions only after the fact either way.

## 8. Implementation Notes

### 8.1 Critical Behaviors

- A tick MUST NOT treat a running worker of this session as dead.
- `release` MUST NOT delete anything it has not saved and verified, ignored files excepted.
- A `cd` does not persist between a sub-agent's Bash calls: the worker brief gives absolute paths.

### 8.2 Dependency Initialization

N/A.

### 8.3 Documentation Deliverables

| Document | Content | Location |
|----------|---------|----------|
| README | `Parallel delivery` section with its limits | `README.md` |
| Template | commented example | `templates/agentic-backlog.yaml` |

Limits the README states: only delivery runs in parallel; keys are only the declared ones; a worker's ignored files are removed with its worktree; no end-to-end eval runs a batch; a unit blocked with a kept worktree cannot be resumed once `max_parallel` is 1, `worker_for_one` is not on (a single tick counts as not on) and no worker entry is left (EC-9).

### Changed lint pins

| Pin | Change | Justification |
|-----|--------|---------------|
| Merge-queue template contract: the template's `Reserved for later versions` line | `max_parallel` leaves the line | The key is no longer reserved |
| `SKILL.md` and `README.md` Reserved lines | `max_parallel` (and in the skill `conflict_keys`) leave them | Both keys are read now; the template and README already omit `conflict_keys` |
| Check 18 rule-4 fixtures | fixtures added for a worktree path; none removed | SC-6 |
| `CORE_CEILING_BYTES` | unchanged or lower | the trigger is paid for by a cut |

## 9. Spec Validation Checklist

- [x] Requirements use RFC 2119 keywords where an obligation can be misread
- [x] Every success criterion has a verification method
- [x] Every configurable parameter has a default and valid range
- [x] Every error says when it is returned
- [x] No TBDs remain
- [x] Edge cases addressed; alternatives documented

## Appendix A. Decision Log

See 2.2; D-2 to D-7 and D-10 were reviewed by the advisor before writing.

## Appendix B. Open Questions for the Requester

1. Is a `max_parallel` upper bound wanted? Assumption: none; the harness limits concurrency. Impact: a very large value spends tokens fast.
