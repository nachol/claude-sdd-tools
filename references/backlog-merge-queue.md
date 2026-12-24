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
