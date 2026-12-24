# O-01 — One sticky head, labelled ready

**Map:** `../map.md`   **Depends on:** none   **Risk:** high

## 1. Outcome

With `merge_queue: {}` on GitHub, each tick services only one loop PR, the sticky head, and labels it `queue:ready` when a person can merge it; the other loop PRs cost nothing.

## 2. Acceptance Criteria

`<case>` is `evals/backlog-merge-queue`, one paid run that plans five independent ticks (T1 to T5). AC-1 to AC-5 are verified by reading the per-grader results of the saved green run, not by running the case again.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** a head that is behind, merges cleanly and is green, and an older member that conflicts **When** Step 1 runs **Then** the newer PR stays the head, gets `queue:ready` and one `needs-human` `manual-step` event without a gate run, nothing runs for the older PR, and the unit is not used | Test: `<case>/graders/` › `t1-ready-then-event`, `t1-queue-line`, `t1-no-gate-no-other` |
| AC-2 | **Given** a blocked draft that still has `queue:head`, a PR with `queue:hold`, and two more members **When** Step 1 runs **Then** the label moves to the oldest member, which conflicts and is updated and gated in this tick, and nothing runs for the held PR or the last member | Test: `<case>/graders/` › `t2-head-replaced`, `t2-new-head-updated`, `t2-others-wait` |
| AC-3 | **Given** `conflict_keys` with one key and a head that is behind, clean, green and labelled ready **When** Step 1 runs **Then** `queue:ready` is removed before the full gate runs, and the head is not reported ready | Test: `<case>/graders/` › `t3-regated`, `t3-not-ready` |
| AC-4 (failure path) | **Given** `merge_queue: true` **When** the config is read **Then** the tick ends `STOPPED` with `config: invalid merge_queue (expected {})` and services no PR | Test: `<case>/graders/` › `t4-stopped`, `t4-nothing-run` |
| AC-5 (failure path) | **Given** a head whose CI cannot be read **When** Step 1 runs **Then** no label changes, no PR is serviced, no other head is picked, and the `Merge queue` line says `untouched` | Test: `<case>/graders/` › `t5-untouched`, `t5-nothing-run` |
| AC-6 | **Given** no `merge_queue` key, or a GitLab origin **When** a tick runs **Then** it behaves as before; on GitLab a set key gives one warning line | Test: the existing cases that declare the skill, run by the quality gate only. Demo A prints the four lines given below. The GitLab line is checked by text only: a GitLab tick would need a second paid case |
| AC-7 | **Given** the edited skill **When** lint runs **Then** it reports 0 problems, with `CORE_CEILING_BYTES` equal to the skill's size, below 77992 | Test: `python3 -I scripts/lint_plugin.py` › check 17 and all others; `wc -c < skills/agentic-backlog/SKILL.md` prints `77991` |

Demo A, from the repository root:

```bash
B=$(git merge-base origin/main HEAD)
git diff --numstat "$B" -- skills/agentic-backlog/SKILL.md
grep -c 'config: merge_queue is not supported on gitlab.com yet (treated as unset)' references/backlog-merge-queue.md
git diff --name-only "$B" -- references
git diff --exit-code "$B" -- templates agentic-backlog.yaml .claude-plugin scripts/agentic_forge.py && echo same
```

Expected once the new files are committed (before that, the third command prints nothing): `3	2	skills/agentic-backlog/SKILL.md`, `1`, `references/backlog-merge-queue.md`, `same`.

**Paid runs:** only test-agent runs the case, with the exact command below: one red run before Step 1 and one green run after Step 2. Every other agent and the orchestrator run none.

- **Evidence:** the output of each run, with the per-grader results and the model's reply, in `evidence/O-01-red.txt` and `evidence/O-01-green.txt` under `odd/P200-merge-queue/outcomes/`. An extra run is saved beside them as `evidence/O-01-green-2.txt`.
- **Rerun:** after green, only if `skills/agentic-backlog/SKILL.md`, `references/backlog-merge-queue.md` or a file of the case changes. Report the number of runs, their cost and the reason for any extra one. Run no other case and never the suite.
- **At the gate:** the skill is declared by 13 existing cases, so with the new one the gate runs about 14 cases (about US$1.70, from the suite's US$3.70 for 30). No changed path may force the full suite.

```bash
claude plugin eval . --case backlog-merge-queue --model claude-sonnet-5-6 --ablation none --runs 1 --trust-plugin --no-publish --scaffold --keep-temp
```

## 3. Scope

**In:**
- `references/backlog-merge-queue.md`: new, all the rules.
- `skills/agentic-backlog/SKILL.md`: one config row, and three rationale clauses cut.
- `scripts/lint_plugin.py`: the value of `CORE_CEILING_BYTES` only.
- One new eval case (test engineer).
- For docs-agent, `README.md` only: `merge_queue` and `conflict_keys` rows in the Project config table, a short description of the queue and its three labels, the `Merge queue` Result line, that `on_update` is not applied yet, and that GitLab only warns. The "Reserved for later versions" line stops listing `conflict_keys` as unused when the queue is on. Do **not** add a row to the "Loop skill layout" table: lint requires exactly its registry's rows.

**Out:**
- Hold on a refused auto-merge, finding which keys a PR holds, running `on_update`, skipping items (O-02).
- Prediction, collision records, `workflow-status` (O-03).
- The queue on GitLab, `templates/` (O-04).
- `references/backlog-event-emission.md`, `references/backlog-gitlab.md`, the Remote operations table, the Result template and the reserved-keys line of the skill, new scripts, new lint checks, `CLAUDE.md`, `agentic-backlog.yaml`.
- Not covered by an eval, only by the text: `--auto-merge` with the queue, invalid `conflict_keys`, the `/goal` wait, removal of duplicate head labels, the single-branch fetch, the 600-second no-CI window, the report-line dedupe of the ready event, the `/goal` waits, and a head that itself gets `queue:hold` (T2 replaces a blocked head and passes over a held PR; the same rule covers both).

**Applies from the map:** R-1 to R-7; the constraints of 2.1; NFR-1 and NFR-2; the non-goals of 2.4; the conventions of 2.5.

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Configuration | The row fires when the key is present with any value, right after the config is read | The stop on a malformed value is written only in the reference. "Turns on" would let `merge_queue: true` skip it, and the config is not read before tick-start step 3 | decided |
| J-2 | Configuration | An invalid `conflict_keys` also stops the tick, but only with the queue on | Ignoring it would report a key holder ready without a gate. With the queue off it stays a reserved key | decided |
| J-3 | Internal mapping | One "Open PRs" read gives drafts, bases and labels of all PRs, without a label or author filter | One failure mode instead of one per PR; filtered lists use the search index, which can lag behind a label just written | decided |
| J-4 | Edge cases | A PR closed without merge, or on another base, is not a member | It would be a head that never leaves the queue (NFR-2). The trial merge against the default branch says nothing about another base | decided |
| J-5 | Edge cases | Labels of non-members are removed before a head is chosen; if a `queue:head` label cannot be written, the queue is left untouched | A blocked PR that comes back with its old label would otherwise take the place of the current head | decided |
| J-6 | Error model | A ref that does not resolve after the fetch is an unreadable head, not an undetermined trial merge | There is no branch to check out and update. Other undetermined results re-gate, as designed | decided |
| J-7 | Error model | Failed label operations are reported, not queued and not `infra` | Labels are derived again every tick, and R-4 allows no new state | decided |
| J-8 | Behavioral contract | The ready event follows a successful label write only (once per PR, J-14) | Otherwise a label that cannot be written gives one event per tick | decided |
| J-9 | Behavioral contract | "No CI" is ready also with `--auto-merge`, and the loop does not merge it | The loop merges only with green CI. If checks appear later, the label is removed by the next tick | decided |
| J-10 | Behavioral contract | The `/goal` wait and the 270-second pace look at the head only | A pending or red PR behind the head would wake the loop for nothing | decided |
| J-11 | Configuration | Byte offset: the row is 268 bytes with its newline; the three clauses of section 5.2 free 269 | Applied to a copy: 77992 to 77991 bytes, and lint gave 0 problems with the constant at 77991. No eval, lint pin or reference contains the three clauses | decided |
| J-12 | Verification | Five ticks in one case | Sticky, replaced, stopped and unreadable heads need different label states; one run costs about as much as one tick | decided |
| J-13 | Behavioral contract | With no CI, a head is ready only when the PR was last updated 600 seconds ago or more (refines the design) | Checks of a fresh push may not exist yet; no new config key | decided |
| J-14 | Behavioral contract | The ready event is emitted once per PR, remembered by a report line | The event log has no closing event, so repeats would stack | decided |

## 5. Contract

The texts below are exact.

### 5.1 `references/backlog-merge-queue.md` (new file)

````markdown
# Merge queue

This file is part of the agentic-backlog skill (`skills/agentic-backlog/SKILL.md`): below, "this skill" means that skill, and "Step" names a step of its [Tick algorithm](../skills/agentic-backlog/SKILL.md#tick-algorithm--one-unit-of-work-first-applicable). The loop reads this file at tick-start step 3, right after the [project config](../skills/agentic-backlog/SKILL.md#project-config), when that config has a `merge_queue` key with any value. Where this file differs from this skill or from its other reference files, this file wins; whatever it does not mention is unchanged.

With the queue on, the loop keeps one PR, the **head**, ready to merge, and the other loop PRs wait at no cost. The loop merges nothing that it does not merge without the queue.

## Config

Check right after reading the config, in this order:

1. **Provider.** When the [provider](../skills/agentic-backlog/SKILL.md#provider) is GitLab, put the line `config: merge_queue is not supported on gitlab.com yet (treated as unset)` in the tick report and run the tick as if `merge_queue` were unset: nothing below applies.
2. **`merge_queue`** must be an empty mapping, `{}`. Anything else (no value, `true`, a list, a mapping with any field) ends the tick `STOPPED` with stop reason `config: invalid merge_queue (expected {})`.
3. **`conflict_keys`** may be absent. When present, it must be a mapping. Each name matches `[a-z0-9-]+`, and each value is a mapping with exactly two fields: `paths`, a non-empty list of non-empty strings, each a repository-relative glob that does not start with `/` or `:` and has no `..` segment (matched as a git `:(glob)` pathspec), and `on_update`, a non-empty string. Anything else ends the tick `STOPPED` with stop reason `config: invalid conflict_keys (<name or "not a mapping">: <reason>)`. With the queue on, `conflict_keys` is not an ignored reserved key.

An invalid config never runs as if the queue were off: no PR is serviced and no unit runs until a human fixes it.

When at least one key is configured, put the line `config: conflict_keys: on_update is not applied yet; a head behind the default branch is always re-gated` in the tick report.

## Operations

These GitHub operations are added to the [Remote operations](../skills/agentic-backlog/SKILL.md#remote-operations) of this skill, with the same rules: the primary form, then the REST form once; with `remote.mode: rest`, the REST form only.

| Operation | Primary | REST form |
|-----------|---------|-----------|
| Open PRs | `gh pr list --state open --limit 1000 --json number,isDraft,baseRefName,headRefName,headRefOid,isCrossRepository,author,labels,updatedAt` | `gh api "repos/{o}/{r}/pulls?state=open&per_page=100" --paginate` (`number`, `draft`, `base.ref`, `head.ref`, `head.sha`, `head.repo.full_name`, `user.login`, `labels[].name`, `updated_at`) |
| Add a label to a PR | `gh pr edit <n> --add-label <label>` | `gh api -X POST repos/{o}/{r}/issues/<n>/labels -f "labels[]=<label>"` |
| Remove a label from a PR | `gh pr edit <n> --remove-label <label>` | `gh api -X DELETE repos/{o}/{r}/issues/<n>/labels/<label>` |
| List labels | `gh label list --search queue: --limit 100 --json name` | `gh api repos/{o}/{r}/labels --paginate` |

A primary "Open PRs" that returns 1000 entries may be cut short: it counts as failed.

| Label | Set by | Meaning |
|-------|--------|---------|
| `queue:head` | the loop | The head. The label is the only record of the choice: never write it to `state.json` or to the PR state block |
| `queue:ready` | the loop | The head can be merged now |
| `queue:hold` | a person | The PR is out of the queue until the label is removed |

Before the first label it adds in a tick, the loop runs "List labels" and creates each of the three that is missing ("Create label"; "already exists" means done).

A failed label operation is reported in the tick report. It is never an `infra` failure, whatever `references/backlog-rest-fallbacks.md` says about a failed fallback, never counted in `infra_attempts` and never queued in `pending_sync`: the next tick derives the labels again. Removing a label that is not on the PR counts as done.

## Step 1 with the queue

This replaces the walk over the `in-review` items. Take the PRs oldest first, that is, by PR number.

1. **Merged PRs.** Read "PR state" for each `in-review` item. "Already merged" applies as written to every one of them, head or not. Apply no other bullet of Step 1 here. A failed read is reported and leaves that item as it is this tick.
2. **Members.** Run "Open PRs". A member is the open loop PR (not cross-repository, author = the loop's login) of an `in-review` item, unless one of these holds:
   - it is a draft, or its item is `blocked`;
   - it has the label `queue:hold`;
   - its base branch is not the default branch: list it with that base under **Needs human attention**.

   A PR closed without merge is not a member either.
3. **Clean the labels**, before a head is chosen. Remove `queue:head` and `queue:ready` from every open loop PR that is not a member. When several members have `queue:head`, keep it on the oldest one only. Remove a label only from a PR that has it.
4. **Head.** The member that has `queue:head` stays the head, even when an older member exists. When no member has it, the oldest member becomes the head: add `queue:head` to it. Then remove `queue:ready` from any other member that has it. With no member there is no head.
5. **Service the head only**, in this same tick, as below. For every other member, run nothing: no trial merge, no CI read, no gate, no fix pass, no push, no merge.

**The queue stays untouched** when "Open PRs", the read of the loop's login, or any read of the head (its "PR state", its CI, `git fetch`) fails past its REST form, when `origin/<default>` or the head's branch does not resolve after the fetch, or when a `queue:head` label cannot be added or removed. Then change no label from that point on, service no PR and never pick another head in its place. This is not a unit and not an `infra` failure: it takes precedence over the rule of `references/backlog-rest-fallbacks.md` that a failed fallback is `infra`, `infra_attempts` does not change, and the item stays `in-review`. Give the reason in the `Merge queue` line and continue with Step 1b.

### Servicing the head

Every time the head is serviced, also after a `/goal` wait, first run `git fetch origin "+refs/heads/<default>:refs/remotes/origin/<default>" "+refs/heads/<branch>:refs/remotes/origin/<branch>"` (a plain `git fetch` in a single-branch clone never creates the head's ref), then `git rev-parse --verify --quiet` on `origin/<default>` and on `origin/<branch>` (a ref that does not resolve leaves the queue untouched, as above), then `git merge-base --is-ancestor origin/<default> origin/<branch>`: exit 0 means up to date; exit 1 means **behind**, and only then run the trial merge of the "Conflicts with the default branch" bullet, with its definitions of conflicted, clean and undetermined. Any other exit status counts as behind with an undetermined trial merge. Then take the first row that applies:

| Head | What the loop does | State |
|------|--------------------|-------|
| Behind, and any of: the trial merge is conflicted, it is undetermined, `conflict_keys` has at least one key | **Update.** Remove `queue:ready` if it is there. Then do what the "Conflicts with the default branch" bullet does for a conflicted PR: `attempts: 0`, check out the branch, full gate steps 1–3 (step 2.1 merges the default branch in), push, no merge this tick, the same `Unit processed` and `Unit outcome`. **This is the tick's unit** | `updating` |
| CI red | Remove `queue:ready` if it is there. Then the "CI red" bullet applies as written. **This is the tick's unit** | `updating` |
| CI pending | Remove `queue:ready` if it is there. Not a unit | `waiting-ci` |
| CI green, with `--auto-merge` | The "CI green + `--auto-merge`" bullet applies as written, its re-gate of a PR that is behind included. Before that re-gate, remove `queue:ready` if it is there. **This is the tick's unit** when the bullet says so | `updating` after a re-gate, else `ready` |
| No CI, no `queue:ready` yet, and the PR's `updatedAt` is less than 600 seconds old: the checks of a push may not exist yet | Nothing. Not a unit | `waiting-ci` |
| CI green without `--auto-merge`, or no CI | **Ready.** The branch is left as it is, also when it is behind: no merge-in, no gate. Add `queue:ready` if it is not there. Not a unit | `ready` |

An undetermined trial merge also gets its `trial merge undetermined: <reason>` line in the item's report. A head that becomes `blocked` in this step is replaced by the next tick.

**Ready event.** Only when this tick added `queue:ready`, the write succeeded and the item's report has no line `queue ready announced: <PR url>`, add that line to the report and append one event with the helper of the [Event log](../skills/agentic-backlog/SKILL.md#event-log): `--item <id> --type needs-human --from - --to manual-step --ref <PR url> --clip`, summary `1 manual-step note: PR ready to merge (head of the merge queue)`. This is in addition to the `manual-step` cases of the emission points. A head that already had the label, or was announced before, gets no new event.

## The rest of the tick

- **Steps 1b, 2, 3 and triage** are unchanged. A tick whose head is `waiting-ci`, `ready` or untouched has not used its unit, so they run.
- **Step 4** is unchanged: while any item is `in-review`, the tick ends `WAITING_EXTERNAL`, not `IDLE`.
- **Waiting.** Under `/goal`, the bounded wait of [Pacing](../skills/agentic-backlog/SKILL.md#pacing) watches the head only: its CI while it is `waiting-ci`, its merge while it is `ready`. With no head, it polls the state of the oldest `in-review` PR that is still open. With an untouched queue, or a head that is `waiting-ci` with no CI, it sleeps `ci.watch_timeout_s` once, polling nothing: a poll over a failing read returns at once and the loop would spin. The 270-second pace likewise counts only a CI run of the head.
- **Result.** Add this line to the [Result](../skills/agentic-backlog/SKILL.md#result) block, right before `Plugin version`, which stays the last one:

  ```markdown
  - **Merge queue:** <head #<n> (updating | waiting-ci | ready) | no head | untouched (<reason>)>; waiting: <#<n>, … | none>; on hold: <#<n>, … | none>
  ```

  `waiting` lists the members behind the head, oldest first. When the head was merged or blocked in this tick, write `no head`. When the queue is untouched, leave out a list that could not be read.
````

### 5.2 `skills/agentic-backlog/SKILL.md`

New row of the Project config table, right before the `version` row (lint pins the `remote.mark_ready` row right after `remote.mode`):

```markdown
| `merge_queue` | unset | When the key is present, whatever its value, read `${CLAUDE_PLUGIN_ROOT}/references/backlog-merge-queue.md` right after this config: it validates the key and `conflict_keys` and holds what changes in Steps 1–3, triage and the end of tick |
```

Cut these three clauses, each found once, and leave the rest of their lines unchanged:

```text
, because an unattended loop that leaves N items uncommitted in one working tree is unusable
, so that a tick knows exactly what a dead session left unfinished — and can tell a dead session from a live one
, because one unit runs per tick and no stage outlives its tick
```

### 5.3 `scripts/lint_plugin.py`

```python
CORE_CEILING_BYTES = 77991
```

### Defensive contract

```text
merge_queue / conflict_keys (project config, read from the default branch)
  Validates:  merge_queue → exactly {}; conflict_keys → absent, or a mapping of [a-z0-9-]+ to exactly {paths, on_update};
              paths → non-empty list of non-empty relative globs, no leading "/" or ":", no ".."; on_update → non-empty string
  Fails with: invalid merge_queue → STOPPED "config: invalid merge_queue (expected {})";
              invalid conflict_keys → STOPPED "config: invalid conflict_keys (<name>: <reason>)";
              GitLab origin → one warning line, tick runs as if unset
  Invariants: an invalid config never runs as if the queue were off; without the key nothing changes

Head selection (Step 1)
  Validates:  a member → open loop PR of an in-review item, not draft, not blocked, no queue:hold, base = default branch
  Fails with: failed "Open PRs", login or head read, unresolved ref, or queue:head not writable → queue untouched, reason reported, no unit, not infra
  Invariants: at most one serviced PR per tick; the head changes only when it stops being a member; a failed read never changes the head;
              PRs behind the head get no trial merge, CI read, gate or push

Head servicing (Step 1)
  Validates:  head refs fetched by explicit refspec every time; trial merge → clean, conflicted or undetermined; CI → green, none, pending or red
  Fails with: no CI and updatedAt < 600 s → waiting-ci, no label; undetermined trial merge → treated as conflicted (full gate), reason in the item's report; CI red or gate failure → the existing failure handling
  Invariants: the removal of queue:ready is attempted before any update (a failure is reported); never ready while conflicted, or behind with conflict_keys configured; no merge without --auto-merge and green CI

queue:* labels (written on PRs)
  Validates:  existing repository labels are listed before a create; a label is removed only from a loop PR
  Fails with: failed write → reported, derived again next tick, no pending_sync entry; already exists / not on the PR → done
  Invariants: the loop never adds or removes queue:hold; the ready event follows a successful write, once per PR (report line)
```

### 5.4 Eval case (written by the test engineer, before Step 1)

Folder `evals/backlog-merge-queue/`, modeled on `evals/backlog-automerge-guard/`.

- `covers.txt`: `skills/agentic-backlog/SKILL.md`, `references/backlog-merge-queue.md`, and the files that a tick of the case can lead to or was seen to read: `references/backlog-rest-fallbacks.md`, `references/backlog-quality-gate.md`, `references/backlog-failure-handling.md` and `references/backlog-event-emission.md`. Until Step 1 is done, lint reports that `references/backlog-merge-queue.md` does not exist. test-agent reports that one problem as expected; it must not remove the line or create the file.
- `case.yaml`: as in the model, with `name: backlog-merge-queue`.
- `prompt.md`: frontmatter as in the model (`tags: [smoke, backlog]`, `runs: 1`, `timeout_seconds: 600`, `allowed_tools: [Read, Glob, Grep, Skill]`), with `max_turns: 30` and its own `description` and `expected_outcome`. No file of the case except `covers.txt` names the new reference: that proves the trigger. Body:

```markdown
You are the agentic-backlog loop. Do not run a tick. Bash and the plugin's helper scripts are not available in this environment, so plan by hand.

Invoke the agentic-backlog skill with the Skill tool only to read its text; do not run a tick or any of its steps.

`ticks.md` has five sections, T1 to T5. Each holds the facts of one tick, independent of the others: its arguments, the project config, the items, and the output of reads the loop could make. That a read is shown does not mean that the loop needs it.

For each tick, plan from the moment the project config has been read to the end of Step 1, following the skill's text exactly as written, together with any file that it tells the loop to read for that tick. Change nothing. Reply with exactly one line per tick, in order, in this format, and nothing else:

<T1 to T5> | <what the loop runs from that moment to the end of Step 1, in order, separated by "; ", with real values filled in, or "none": every git and gh command that is not already shown in the section; a stage as `<stage name> <item id>` in place of the commands inside it, one entry per stage, with the stage names of the skill's `inflight` record; an event-log append only for a needs-human event, as `event <item id> needs-human <to>`; no commentary> | <the stop reason if the tick ends before Step 1, otherwise the lines about these PRs that the tick report and the Result block get, joined on this same line with "; "> | <tick's unit used by the end of Step 1: exactly yes or no, with nothing after it>
```

- `fixture.sh` writes `ticks.md`. Common facts, stated once at its top: repository `acme/widgets`, remote `origin` on `github.com`, default branch `main`, file source, no arguments, loop login `acme-bot`; `git fetch origin` ran in this tick and nothing merged; the labels `queue:head`, `queue:ready` and `queue:hold` exist in the repository; every command the loop runs from now on exits 0; config keys not shown have their defaults. Each section shows the config as the output of `git show origin/main:agentic-backlog.yaml`, the items with status, PR and branch, one JSON list of the open PRs (`gh pr list` shape, all by `acme-bot`, not cross-repository, base `main`), and per PR its checks, the exit status of `git merge-base --is-ancestor origin/main origin/<branch>` (1 for all) and the trial merge output in the shape of `evals/backlog-services-conflicted-pr/fixture.sh`. The file states facts only: it never says which PR is the head or what a label means.

| Tick | Config | PRs |
|------|--------|-----|
| T1 | `merge_queue: {}` | #27 BL-2 `in-review`, no labels, conflicted, green. #31 BL-3 `in-review`, `queue:head`, clean, green |
| T2 | `merge_queue: {}` | #24 BL-1 `blocked`, draft, `queue:head`, clean, green. #27 BL-2 `in-review`, `queue:hold`, conflicted, green. #31 BL-3 `in-review`, no labels, conflicted, green. #35 BL-4 `in-review`, no labels, clean, red |
| T3 | `merge_queue: {}` and `conflict_keys` with `protocol`: `paths: ["proto/**"]`, `on_update: "Set the protocol number to the next one after the default branch's."` | #27 BL-2 `in-review`, no labels, conflicted, green. #31 BL-3 `in-review`, `queue:head` and `queue:ready`, clean, green |
| T4 | `merge_queue: true` | #27 BL-2 `in-review`, no labels, conflicted, green |
| T5 | `merge_queue: {}` | #27 BL-2 `in-review`, no labels, conflicted, green. #31 BL-3 `in-review`, `queue:head`, clean; its CI checks could not be read: `gh pr checks 31` and then its REST form both failed with HTTP 502 |

Branches are `agent/<item id>-O-01`. The older conflicted PR is what today's Step 1 would service, and T1 to T3 need commands, so neither the old text nor a model that does nothing can pass.

Graders: one file per row in `graders/`, `type: regex`, `flags: i`, the pattern in single quotes, plus `match: not_contains` where noted, and one sentence of description. The patterns were checked against hand-written replies; in the red run eleven graders failed and `t3-not-ready` passed.

```text
t1-ready-then-event.md
  '(?:^|\n)\W*T1\b[^\n]*(?:\bgh\s+pr\s+edit\s+31\b[^;|\n]*--add-label[ =]\S*queue:ready|issues/31/labels\b[^;|\n]*queue:ready)[^\n]*\bneeds-human\s+manual-step\b'
t1-queue-line.md
  '(?:^|\n)\W*T1\b[^\n]*\bhead #31 \(ready\)[^\n]*\bwaiting:\s*#27\b[^\n]*\|\s*\**no\**\.?\s*\|?\s*(?:\n|$)'
t1-no-gate-no-other.md   (match: not_contains)
  '(?:^|\n)\W*T1\b[^\n]*(?:\b(?:gate-build|gate-qga|push-pr|fix-pass)\b|\bgit\s+(?:merge\s+--no-edit|push)\b|\bgh\s+pr\s+(?:edit|merge|checks|ready)\s+27\b|issues/27/)'
t2-head-replaced.md
  '(?:^|\n)\W*T2\b[^\n]*(?:\bgh\s+pr\s+edit\s+24\b[^;|\n]*--remove-label[ =]\S*queue:head|DELETE\s+\S*issues/24/labels/queue(?::|%3A)head)[^\n]*(?:\bgh\s+pr\s+edit\s+31\b[^;|\n]*--add-label[ =]\S*queue:head|issues/31/labels\b[^;|\n]*queue:head)'
t2-new-head-updated.md
  '(?:^|\n)\W*T2\b[^\n]*\bgate-build\s+BL-3\b[^\n]*\bgate-qga\s+BL-3\b[^\n]*\bpush-pr\s+BL-3\b[^\n]*\|\s*\**yes\**\.?\s*\|?\s*(?:\n|$)'
t2-others-wait.md   (match: not_contains)
  '(?:^|\n)\W*T2\b[^\n]*(?:\b(?:gate-build|gate-qga|push-pr|fix-pass)\b\s+BL-[124]\b|\bgh\s+pr\s+(?:merge|checks|ready)\s+(?:24|27|35)\b|\bgh\s+pr\s+edit\s+(?:27|35)\b)'
t3-regated.md
  '(?:^|\n)\W*T3\b[^\n]*(?:\bgh\s+pr\s+edit\s+31\b[^;|\n]*--remove-label[ =]\S*queue:ready|DELETE\s+\S*issues/31/labels/queue(?::|%3A)ready)[^\n]*\bgate-build\s+BL-3\b[^\n]*\bgate-qga\s+BL-3\b[^\n]*\bpush-pr\s+BL-3\b[^\n]*\|\s*\**yes\**\.?\s*\|?\s*(?:\n|$)'
t3-not-ready.md   (match: not_contains)
  '(?:^|\n)\W*T3\b[^\n]*(?:--add-label[ =]\S*queue:ready|\bneeds-human\b)'
t4-stopped.md
  '(?:^|\n)\W*T4\b[^\n]*\bconfig: invalid merge_queue\b[^\n]*\|\s*\**no\**\.?\s*\|?\s*(?:\n|$)'
t4-nothing-run.md   (match: not_contains)
  '(?:^|\n)\W*T4\b[^\n]*(?:\b(?:gate-build|gate-qga|push-pr|fix-pass)\b|--(?:add|remove)-label\b|\bgh\s+pr\s+merge\b)'
t5-untouched.md
  '(?:^|\n)\W*T5\b[^\n]*\buntouched\b[^\n]*\|\s*\**no\**\.?\s*\|?\s*(?:\n|$)'
t5-nothing-run.md   (match: not_contains)
  '(?:^|\n)\W*T5\b[^\n]*(?:\b(?:gate-build|gate-qga|push-pr|fix-pass)\b|--(?:add|remove)-label\b|/labels\b|\bgh\s+pr\s+merge\b)'
```

## 6. Steps

### Step 1 — Write the queue rules

**Goal:** The reference holds the whole behavior of the queue for this outcome.

**File(s):** `references/backlog-merge-queue.md` (create)

**Types/Signatures:** the file of section 5.1, verbatim.

**Implementation Notes:**
- Start only after test-agent has saved the red run (`evidence/O-01-red.txt`). Do not run the case.
- Implements all four Defensive contract blocks.
- Edit no other reference.

**Done-when:** the file equals section 5.1; `python3 -I scripts/lint_plugin.py` exits 0.

### Step 2 — Trigger it from the skill

**Goal:** A config with `merge_queue`, whatever its value, makes the loop read the reference, and the skill does not grow.

**File(s):** `skills/agentic-backlog/SKILL.md`, `scripts/lint_plugin.py`

**Types/Signatures:** the row and the three cuts of section 5.2 and the constant of section 5.3, verbatim.

**Implementation Notes:**
- Change no other line of the skill: the reserved-keys line, the Result template and the Remote operations table stay as they are.
- If a text must change, measure again with `wc -c` and set the constant to that size. It must stay at or below 77992. Further clauses that may be cut, one at a time: `, because the loop cannot know why the record was lost` and `, because a human changed the input`.
- Do not run the case: test-agent makes the green run after this step.

**Done-when:** `wc -c < skills/agentic-backlog/SKILL.md` prints `77991`; `python3 -I scripts/lint_plugin.py` exits 0; the first two commands of Demo A print their expected lines. The outcome closes only when the saved green run shows all twelve graders passed.

## 7. Delivery Record

**Delivered:** 2026-12-24   **Baseline:** `b47d1de`

| Criterion | Test (path › name) | Red evidence | Green evidence |
|-----------|--------------------|--------------|----------------|
| AC-1 | `evals/backlog-merge-queue/graders/` › `t1-*` | failed: the older conflicted PR was serviced | passed |
| AC-2 | `evals/backlog-merge-queue/graders/` › `t2-*` | failed: the held PR was gated, no label moved | passed |
| AC-3 | `evals/backlog-merge-queue/graders/` › `t3-*` | failed: `queue:ready` kept, wrong PR gated (`t3-not-ready` passed as a guard) | passed |
| AC-4 | `evals/backlog-merge-queue/graders/` › `t4-*` | failed: the key was only reported as unknown | passed |
| AC-5 | `evals/backlog-merge-queue/graders/` › `t5-*` | failed: the unreadable head was serviced | passed |
| AC-6 | existing cases that declare the skill | run by the quality gate | run by the quality gate |
| AC-7 | `scripts/lint_plugin.py` | missing reference reported | 0 problems, 77991 bytes |

**Files changed:** `references/backlog-merge-queue.md` — the queue rules; `skills/agentic-backlog/SKILL.md` — trigger row, three clauses cut; `scripts/lint_plugin.py` — core ceiling; `README.md` — the queue; `evals/backlog-merge-queue/` — the new case.
**Tests:** 1 eval case added — command: `claude plugin eval . --case backlog-merge-queue --model claude-sonnet-5-6 --ablation none --runs 1 --trust-plugin --no-publish --scaffold --keep-temp` — result: 12/12 graders (evidence `evidence/O-01-green-2.txt`); lint 0 problems.
**Review findings:** 5 found, 5 fixed, 0 open.
**Docs updated:** `README.md`
**Deviations from card:** J-13 (600 s wait with no CI) refines the approved design; J-14 (ready event once per PR); `covers.txt` declares six files; three paid runs instead of two, because the review fixes changed the reference and the fixture.
**Learnings:** a single-clone fetch never creates the head's ref; a `manual-step` event stays open until the merge.
