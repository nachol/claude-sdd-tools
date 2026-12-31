# Merge queue

This file is part of the agentic-backlog skill (`skills/agentic-backlog/SKILL.md`): below, "this skill" means that skill, and "Step" names a step of its [Tick algorithm](../skills/agentic-backlog/SKILL.md#tick-algorithm--one-unit-of-work-first-applicable). The loop reads this file at tick-start step 3, right after the [project config](../skills/agentic-backlog/SKILL.md#project-config), when that config has a `merge_queue` key with any value. Where this file differs from this skill or from its other reference files, this file wins; whatever it does not mention is unchanged.

With the queue on, the loop keeps one PR, the **head**, ready to merge, and the other loop PRs wait at no cost. The loop merges nothing that it does not merge without the queue.

## Config

Check right after reading the config, in this order:

1. **`merge_queue`** must be an empty mapping, `{}`. Anything else (no value, `true`, a list, a mapping with any field) ends the tick `STOPPED` with stop reason `config: invalid merge_queue (expected {})`.
2. **`conflict_keys`** may be absent. When present, it must be a mapping. Each name matches `[a-z0-9-]+`, and each value is a mapping with exactly two fields: `paths`, a non-empty list of non-empty strings, each a repository-relative glob that does not start with `/` or `:` and has no `..` segment (matched as a git `:(glob)` pathspec), and `on_update`, a non-empty string. Anything else ends the tick `STOPPED` with stop reason `config: invalid conflict_keys (<name or "not a mapping">: <reason>)`. With the queue on, `conflict_keys` is not an ignored reserved key.

An invalid config never runs as if the queue were off: no PR is serviced and no unit runs until a human fixes it.

What the keys do is in [Conflict keys](#conflict-keys).

## Operations

These GitHub operations are added to the [Remote operations](../skills/agentic-backlog/SKILL.md#remote-operations) of this skill, with the same rules: the primary form, then the REST form once; with `remote.mode: rest`, the REST form only. On gitlab.com, [On GitLab](#on-gitlab) applies instead.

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
| `queue:hold` | a person, or the loop when the merge of the head is refused | The PR is out of the queue until a person removes the label |

Before the first label it adds in a tick, the loop runs "List labels" and creates each of the three that is missing ("Create label"; "already exists" means done).

A failed label operation is reported in the tick report. It is never an `infra` failure, whatever `references/backlog-rest-fallbacks.md` says about a failed fallback, never counted in `infra_attempts` and never queued in `pending_sync`: the next tick derives the labels again. Removing a label that is not on the PR counts as done.

### On GitLab

On gitlab.com every operation of this file uses its row in the [Operations](backlog-gitlab.md#operations) table of `references/backlog-gitlab.md`, `gh` is never run, and `#<n>` is the MR number. In addition:

- **Labels.** "Remove a label from a PR" is the row "Labels on a PR" there. "List labels" has no GitLab form: before the first label that it adds in a tick, the loop runs `label-create` for each of the three.
- **Failures.** When `open-prs` fails, or `pr-label` or `pr-unlabel` on a `queue:` label, with any class but `auth`, it is a failed read or a failed label operation as this file describes them, never an `infra` failure. The helper's line is the reason.
- **Missing MR.** When "PR state" says `OPEN` for an `in-review` item and its MR is not in `open-prs`, the open-MR read counts as failed: the queue stays untouched, with the reason `open MR #<n> missing from open-prs`.
- **In-review MRs.** Of the rules in [In-review MRs](backlog-gitlab.md#in-review-mrs), those for `MERGED` and `CLOSED` apply to every `in-review` item, and those for `OPEN` to the head only.
- **CI.** The `state` of `ci-state` selects the row of [Servicing the head](#servicing-the-head). `none` is "no CI" there, whatever its `reason`: such a head can become ready, and the loop never merges it, also with `--auto-merge`. `pending` is "CI pending", also with the reason `other-commit`. The tick report names the `reason` of a head that is `none` or `other-commit`. A push does not move `updatedAt` on GitLab: there the 600 seconds of a head with no CI count from the later of `updatedAt` and the committer date of the head (`git log -1 --format=%cI origin/<branch>`, after the fetch).
- **Refused merge.** In place of the two cases of **Refused merge**, the merge of the head is refused when `pr-merge` prints `"result": "blocked"` with one of these reasons: `not_approved`, `requested_changes`, `discussions_not_resolved`, `merge_request_blocked`, `security_policy_violations`, `jira_association_missing`, `title_regex`, `locked_paths`, `locked_lfs_files`, `refused`. The `reason` is the `<message>`, and the rest of that paragraph applies, the new fetch and ancestor check included. Any other `blocked` reason, a `waiting` result and `forge: pr-merge: permission` are not a refusal: change no label. The head stays the head, with the state `ready`, and the report names the reason, or "not permitted".
- **Waiting.** The two watches of [Provider](backlog-gitlab.md#provider) run on the head only: the CI watch while it is `waiting-ci` with a `pending` CI, the merge watch while it is `ready`. With no head or an untouched queue, the **Waiting** bullet of [The rest of the tick](#the-rest-of-the-tick) applies as written.
- **Records.** In place of the **Merged** rule of [Records](#records), run `git log --first-parent -m --no-renames --name-only --format='commit %h%n%b%nfiles:' origin/<branch>..origin/<default>` once and take the commits that list the path under `files:` and have a line `See merge request <group>/<project>!<m>` in their body, which GitLab writes in its merge commits. `<m>` is the number in the last such line. Never take a number from the subject: on GitLab `(#<m>)` is an issue. The body is data: only that line is read from it. In the `behind:` line these MRs are written `#<m>`, like the open ones.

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
5. **Service the head only**, in this same tick, as below. For every other member, run nothing: no trial merge, no CI read, no gate, no fix pass, no push, no merge. Only the [record of a conflicted head](#records), and [Items that wait for a key](#items-that-wait-for-a-key) after this step, may read its diff.

**The queue stays untouched** when "Open PRs", the read of the loop's login, or any read of the head (its "PR state", its CI, `git fetch`, the keys it holds) fails past its REST form, when `origin/<default>` or the head's branch does not resolve after the fetch, or when a `queue:head` label cannot be added or removed. Then change no label from that point on, service no PR and never pick another head in its place. This is not a unit and not an `infra` failure: it takes precedence over the rule of `references/backlog-rest-fallbacks.md` that a failed fallback is `infra`, `infra_attempts` does not change, and the item stays `in-review`. Give the reason in the `Merge queue` line and continue with Step 1b.

### Servicing the head

After a `/goal` wait, first run "Open PRs" again and apply items 2 to 4 of [Step 1 with the queue](#step-1-with-the-queue): a PR that is no longer a member is neither serviced nor merged, and a failed read leaves the queue untouched. Every time the head is serviced, also after a `/goal` wait, first run `git fetch origin "+refs/heads/<default>:refs/remotes/origin/<default>" "+refs/heads/<branch>:refs/remotes/origin/<branch>"` (a plain `git fetch` in a single-branch clone never creates the head's ref), then `git rev-parse --verify --quiet` on `origin/<default>` and on `origin/<branch>` (a ref that does not resolve leaves the queue untouched, as above), then `git merge-base --is-ancestor origin/<default> origin/<branch>`: exit 0 means up to date; exit 1 means **behind**, and only then run the trial merge of the "Conflicts with the default branch" bullet, with its definitions of conflicted, clean and undetermined. Any other exit status counts as behind with an undetermined trial merge. When the head is behind, the trial merge is clean and `conflict_keys` has at least one key, read the [keys it holds](#keys-a-branch-holds) before changing any label (in the other cases the gate reads them). Then take the first row that applies:

| Head | What the loop does | State |
|------|--------------------|-------|
| Behind, and any of: the trial merge is conflicted, it is undetermined, the PR holds a key | **Update.** Remove `queue:ready` if it is there. Then do what the "Conflicts with the default branch" bullet does for a conflicted PR: `attempts: 0`, check out the branch, full gate steps 1–3 (step 2.1 merges the default branch in and [runs `on_update`](#running-on_update)), push, no merge this tick, the same `Unit processed` and `Unit outcome`. **This is the tick's unit** | `updating` |
| CI red | Remove `queue:ready` if it is there. Then the "CI red" bullet applies as written. **This is the tick's unit** | `updating` |
| CI pending | Remove `queue:ready` if it is there. Not a unit | `waiting-ci` |
| CI green, with `--auto-merge` | The "CI green + `--auto-merge`" bullet applies as written, its re-gate of a PR that is behind included, except for a **Refused merge** (below). Before that re-gate, remove `queue:ready` if it is there. **This is the tick's unit** when the bullet says so | `updating` after a re-gate, else `ready` |
| No CI, no `queue:ready` yet, and the PR's `updatedAt` is less than 600 seconds old: the checks of a push may not exist yet | Nothing. Not a unit | `waiting-ci` |
| CI green without `--auto-merge`, or no CI | **Ready.** The branch is left as it is, also when it is behind: no merge-in, no gate. Add `queue:ready` if it is not there. Not a unit | `ready` |

Before a row is applied, a head that is behind gets its `behind:` line ([Records](#records)). An undetermined trial merge also gets its `trial merge undetermined: <reason>` line in the item's report. A head that becomes `blocked` in this step is replaced by the next tick.

**Ready event.** Only when this tick added `queue:ready`, the write succeeded and the item's report has no line `queue ready announced: <PR url>`, add that line to the report and append one event with the helper of the [Event log](../skills/agentic-backlog/SKILL.md#event-log): `--item <id> --type needs-human --from - --to manual-step --ref <PR url> --clip`, summary `1 manual-step note: PR ready to merge (head of the merge queue)`. This is in addition to the `manual-step` cases of the emission points. A head that already had the label, or was announced before, gets no new event.

**Refused merge.** With `--auto-merge`, the merge of the head is refused in two cases: `gh pr merge` fails with its own message `the base branch policy prohibits the merge`, and then the REST form does not run, because a token that may bypass the policy would merge the PR without it; or the REST form of "Merge" ran and answered with HTTP 405, the status the endpoint gives when this PR cannot be merged. Every other failure keeps the rules of `references/backlog-rest-fallbacks.md`, **Moved head** included: a 401, 403, 404, 422 or 429 is about the token or the repository, not about this PR. GitHub also answers 405 when the base branch moved just before the merge, so after either case first fetch both refs again, with the command of [Servicing the head](#servicing-the-head), and repeat the ancestor check: if the head is now behind, or the fetch or the check fails, it is not a refusal, no label changes, and the next tick services it. Otherwise, read "PR state" again: if the PR is merged after all, go on as after a successful merge; if the read fails, the queue stays untouched. Otherwise add `queue:hold`, then remove `queue:head` and `queue:ready` if they are there, and put the line `merge refused: #<n> (<message>); on hold until queue:hold is removed` in the tick report and in the item's report. This takes precedence over the rules that make a failed fallback or REST call `infra`: `attempts` and `infra_attempts` do not change, the item stays `in-review`, no event is appended, and it is not a unit. The next tick takes the next member as the head. When `queue:hold` cannot be written, change no other label and report the queue as untouched with that reason: the next tick tries the merge again.

## Conflict keys

A key names an exclusive resource, such as a protocol number, that two PRs may not change independently.

### Keys a branch holds

A branch holds each key of `conflict_keys` that its item declares or whose `paths` match a file of its diff. Read the keys when a rule below or above needs them, and never store them.

- **Declared, file source.** `conflict_keys: [<name>, …]` in the item's yaml block, read from the default branch, never from a unit branch. When `git cat-file -e origin/<default>:<backlog path>` exits 0, search `git show origin/<default>:<backlog path> | grep -nE '^(## |id:|conflict_keys:)'`; else run one Grep on the backlog file with that pattern and the other options of the skill's header scan. Any other failure means that the keys could not be read. A `conflict_keys:` line belongs to the `## ` header above it. When nothing follows the colon, Read that item's yaml block. A single name without brackets counts as a list of one. A SPLIT child declares what its parent declares. An item that is not in the file declares nothing.
- **Declared, GitHub source.** One label `conflict-key:<name>` on the issue for each key, set by a person. For a member or a gate's item, read the labels of its own issue (`gh issue view <n> --json labels`, REST `gh api repos/{o}/{r}/issues/<n>/labels`); a failed read means that the keys could not be read. For the items that a tick may start, "List source issues" gives them. When the loop creates the child issues of a SPLIT, it adds the parent's `conflict-key:` labels to them.
- **Unknown key.** A declared name that `conflict_keys` does not have gets the line `config: unknown conflict key <name> on item <id> (ignored)` in the tick report and has no other effect. Check the declarations of the members and of the items that the tick considers for a unit, also when `conflict_keys` is absent.
- **Matched by the diff.** For each key, run `git diff --no-renames --name-only origin/<default>...<tip> -- ':(glob)<path>'`, with one pathspec for each entry of `paths`, each in single quotes (a `'` inside is written `'\''`). `<tip>` is `origin/<branch>`, or `HEAD` inside the gate. Any output means that the branch holds the key. A non-zero exit means that the keys could not be read, never that there are none. The gate's script applies the same rule.

### Running `on_update`

Two branches that set the same number to the same value merge cleanly and still collide, so `on_update` runs each time the default branch is merged into a branch that holds a key, with or without a conflict. This applies to step 2.1 of every [quality gate](../skills/agentic-backlog/SKILL.md#quality-gate) while the queue is on: the head, a resumed item or a new unit. The gate's script reads the keys the branch holds and merges: this procedure starts from a verdict that lists `on_update`, still inside stage `gate-build`:

1. With `on_update_kind: merge`, the script has merged `origin/<default>` into the branch and left the merge uncommitted. On a `merge_conflict` verdict, run the [conflict fix pass](backlog-quality-gate.md) up to `git add <paths>`, without the commit. With `merged_up`, there is no merge.
2. Launch one `implement-agent`. Give it the `on_update` text of every held key, in the order of the config; the files of the branch's diff; the governing artifacts; the item's `guidance`, only in the gate of the unit that Step 1b resumed in this tick; and the note that it runs unattended. Tell it to read the default branch's values with `git show origin/<default>:<path>`; to change only what the texts ask for, together with every record in the branch that states the old value (specs, cards, saved outputs); not to commit, not to run any git command that writes, and not to touch `agentic-backlog.yaml` or the backlog file; to leave no other file behind; and to report the files it changed, or that nothing needs to change, or why it cannot apply a text.
3. The line to write is `on_update applied: <name>, … (<item id>) at <sha>`, in the tick report and in the item's report, where `<sha>` is the verdict's `base`. In the item's report it is a line of its own that starts at the first column and ends with the full `<sha>`: the gate's script searches for it there. Commit as `on_update_kind` says, and run the gate's script again.
   - `merge`: write the line, run `git add -A` (the tree was clean before the merge), and then `git commit --no-edit` as a command of its own, also when no file changed. The merge and the update are one commit, so a session that dies before it leaves the branch behind and the relaunched stage repeats both.
   - `merged_up`: commit only when files changed, with `git add -A` and then `git commit -m "fix(<id>): apply on_update"`; write the line after that.

**Merged up elsewhere.** A branch can get the default branch without this procedure, for example with the "Update branch" button. It is then up to date and may still lack `on_update`. Inside a gate the script detects it. Without a gate, this applies to a head that is up to date while `conflict_keys` has at least one key, before the table of [Servicing the head](#servicing-the-head):

1. `git log --merges --format=%H origin/<default>..origin/<branch>`. No output: nothing to do.
2. For the first `<m>` it prints, the branch holds the keys that its item declares and those whose `paths` match `git diff --no-renames --name-only <m>^2...<m>^1 -- ':(glob)<path>'`. With no key held, nothing to do.
3. Nothing to do either when the item's report has an `on_update applied:` line that names every held key and ends with `at <sha>`, the output of `git rev-parse origin/<default>`.
4. Otherwise check out the branch and launch the `implement-agent` of item 2 above, inside stage `gate-build`. When it reports that nothing needs to change, write the line: no commit and no gate, and Step 1 goes on with the table. When it changed files, commit them with `git add -A` and then `git commit -m "fix(<id>): apply on_update"`, then write the line and run gate steps 1–3 and push, as the tick's unit, `updating`. When it cannot apply a text, do as below, without the merge abort.

**When it cannot be applied**, or the conflicts cannot be resolved, run `git add -A` and then `git merge --abort` (the abort alone fails on files that were edited). The branch is again as it was before the merge. With `on_update_kind: merged_up` there is no merge: run no merge abort. For `on_update`, put the line `on_update failed: <name>, … (<item id>): <reason>` in the tick report and in the item's report. Treat it as the unit's second failure, like a merge conflict that cannot be resolved: `blocked`, `code-test`, with a draft PR. The PR leaves the queue and the next tick takes the next member. A person answers with `/unblock <guidance>`, and the gate of the resumed item merges and runs `on_update` again. When the agent could not run or died from an environment cause, handle it as an `infra` failure of `gate-build`, whose retry runs the gate's script again: with `merge`, run the same two commands first; with `merged_up`, run no merge abort, and [salvage-and-restore](../skills/agentic-backlog/SKILL.md#salvage-and-restore) if the tree is dirty.

When the item's report has an `on_update applied:` line after its latest `Unit merged:` line, give the text of those keys, quoted from the project config, to `quality-gate-agent` in gate step 3 and to every fix agent, as a requirement of the unit. It does not relax any check of the gate.

### Items that wait for a key

A unit that would open a new PR does not start while a member holds a key that its item declares. This covers the next outcome or the refine of an ODD item (Step 2), a new item (Step 3, before its triage) and a resumed item without an open PR (Step 1b). Skip that item and look at the next one, in the same step and then in the next steps. An item that declares no key is never skipped, nor is a stage that tick start relaunches.

- Read the keys of the members only when an item that could be taken declares a key of `conflict_keys`. The members are those of Step 1. Before the diff of each member, run `git fetch origin "+refs/heads/<branch>:refs/remotes/origin/<branch>"` for that member alone. With no `in-review` item, no key is held.
- A member whose fetch or diff fails counts as holding every key. When the members themselves could not be read in Step 1, every key counts as held. This is not an `infra` failure and changes no state: the next tick reads them again.
- A skipped item keeps its state. Put one line for it in the tick report: `skipped: <item id> (conflict key <name> held by #<n>)`, or `skipped: <item id> (conflict key <name>: the keys of #<n> could not be read)`, or `skipped: <item id> (conflict key <name>: the open PRs could not be read)`.
- When every item is skipped, the tick ends in Step 4 as `WAITING_EXTERNAL`, and these lines say which PR it waits for.

## Records

These lines measure whether independence can be predicted. Put each one in the tick report and in the item's report, exactly in the form shown. In the item's report each one is a line of its own that starts at the first column: `workflow-status` searches for them there.

The two key lines are written only when `conflict_keys` has at least one key.

**Predicted keys**, before stage `deliver`, or before stage `implement` of an SDD item: `keys predicted: <keys> (<unit>; <source>)`. `<keys>` is a list of names separated by `, `, or `none`, or `unknown`. `<unit>` is the item id, followed by the outcome id when the map already has it; in a `keys:` line, by the id of the delivered outcome. Take the first source that applies:

1. `declared`: the item declares at least one key of `conflict_keys` (see [Keys a branch holds](#keys-a-branch-holds)). The keys are the declared ones.
2. `triage`: a new item (Step 3). Add to the prompt of `triage-agent` the names and `paths` of `conflict_keys`, and ask for one more line, right before its `## Triage Result` block: `Predicted keys: ` and the names of the keys whose files the item will change, or `none`, or `unknown` when the description and the linked files do not tell. Only an answer that is `none`, `unknown` or names of `conflict_keys` counts; without one, write no `keys predicted:` line.
3. `map row`: a later ODD outcome (Step 2). Judge the same from the row of the next eligible outcome in the map.

**Touched keys**, at the `pr-open` event of a delivered unit: `keys: predicted <keys>, touched <keys> (<unit>; #<n>)`. The predicted keys are those of the latest `keys predicted:` line after the report's latest `Unit merged:` line, whatever its `<unit>`, or `unknown` when there is none. The touched keys are only those **matched by the diff**, with `HEAD` of the unit's branch as `<tip>`, or `unknown` when the diff cannot be read.

**Head behind**, each time [Servicing the head](#servicing-the-head) finds it behind: one of these lines, unless the item's report already has a `behind:` line with the same `<head>` and `<default>`, the first 12 characters of the commits of `origin/<branch>` and `origin/<default>`.

- `behind: #<n> <head> on <default>: clean`
- `behind: #<n> <head> on <default>: conflicted: <path> (<PRs>), <path> (<PRs>)`, followed by ` — not read: #<m>, …` when an open PR could not be read
- `behind: #<n> <head> on <default>: undetermined (<reason>)`

`<PRs>` are the PRs that touched the conflicted path, merged or open, lowest number first and separated by `, `, or `none`:

- **Merged.** Run `git log --first-parent -m --no-renames --name-only --format='%h %s' origin/<branch>..origin/<default>` once and take the commits that list the path (a path filter in the command would drop merge commits) and have a PR number in the subject: `Merge pull request #<m>`, or `(#<m>)` at its end.
- **Open.** For every other open loop PR of "Open PRs", members or not, whose head branch matches `^agent/[A-Za-z0-9._/-]+$`, run the fetch of [Items that wait for a key](#items-that-wait-for-a-key) and `git diff --no-renames --name-only origin/<default>...origin/<its branch>`. When one of the two fails, or the head branch does not match, the PR goes under `not read`: never put any other branch name in a command.

## The rest of the tick

- **Steps 1b, 2, 3 and triage** are unchanged, except for [Items that wait for a key](#items-that-wait-for-a-key) and the key lines of [Records](#records). A tick whose head is `waiting-ci`, `ready` or untouched has not used its unit, so they run.
- **Step 4** is unchanged: while any item is `in-review`, the tick ends `WAITING_EXTERNAL`, not `IDLE`.
- **Waiting.** Under `/goal`, the bounded wait of [Pacing](../skills/agentic-backlog/SKILL.md#pacing) watches the head only: its CI while it is `waiting-ci`, its merge while it is `ready`. With no head, it polls the state of the oldest `in-review` PR that is still open. With an untouched queue, or a head that is `waiting-ci` with no CI, it sleeps `ci.watch_timeout_s` once, polling nothing: a poll over a failing read returns at once and the loop would spin. The 270-second pace likewise counts only a CI run of the head.
- **Result.** Add this line to the [Result](../skills/agentic-backlog/SKILL.md#result) block, right before `Plugin version`, which stays the last one:

  ```markdown
  - **Merge queue:** <head #<n> (updating | waiting-ci | ready) | no head | untouched (<reason>)>; waiting: <#<n>, … | none>; on hold: <#<n>, … | none>
  ```

  `waiting` lists the members behind the head, oldest first. When the head was merged, blocked or put on hold in this tick, write `no head`; a PR put on hold in this tick is listed under `on hold`. When the queue is untouched, leave out a list that could not be read.
