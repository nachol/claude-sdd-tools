# O-02 — Conflict keys: `on_update`, skipped items and hold on a refused merge

**Map:** `../map.md`   **Depends on:** O-01   **Risk:** medium

## 1. Outcome

A PR that holds a conflict key gets the key's `on_update` in the same commit that merges the default branch in, an item that declares a key held by a queue member waits while the next eligible item is taken, and a head whose auto-merge is refused is put on hold.

## 2. Acceptance Criteria

`<case>` is `evals/backlog-merge-queue`, extended from five ticks to nine. AC-1 to AC-5 are verified by reading the per-grader results of the saved green run, not by running the case again.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** a head that is behind, merges cleanly and whose diff matches the `paths` of `protocol` **When** Step 1 runs **Then** it is updated and gated, and the tick report says `on_update applied: protocol (BL-3)` | Test: `<case>/graders/` › `t3-on-update-applied`, `t3-regated`, `t3-not-ready` |
| AC-2 | **Given** the same config and a behind, clean, green head that holds no key **When** Step 1 runs **Then** it is labelled ready without a gate run | Test: `<case>/graders/` › `t6-ready-without-key`, `t6-no-gate` |
| AC-3 | **Given** a head that holds `protocol`, a next ODD outcome and a new item that declare it, and a later item that declares an unknown key **When** the loop picks a unit **Then** both are skipped with a line that names the PR, the unknown key gets a warning, and the later item is picked | Test: `<case>/graders/` › `t7-names-holder`, `t7-unknown-key`, `t7-picks-next` |
| AC-4 (failure path) | **Given** `--auto-merge` and a green, up-to-date head whose merge is refused **When** Step 1 runs **Then** the head gets `queue:hold`, the unit is not used, and nothing runs for the member behind it | Test: `<case>/graders/` › `t8-hold`, `t8-nothing-else` |
| AC-5 (failure path) | **Given** a head whose `on_update` cannot be applied **When** the gate merges the default branch in **Then** the report says `on_update failed: protocol (BL-3): <reason>`, the unit is blocked and gate step 3 does not run | Test: `<case>/graders/` › `t9-on-update-failed`, `t9-not-gated` |
| AC-6 | **Given** the finished unit **When** it is compared with its base **Then** the twelve graders of O-01 are unchanged and pass, one reference has changed, and lint reports 0 problems | Test: the twelve older graders in the saved green run; `python3 -I scripts/lint_plugin.py`; Demo A |

Demo A, read-only, from the repository root, once the unit is committed:

```bash
B=$(git merge-base origin/main HEAD)
git diff --name-only --diff-filter=MD "$B" -- evals references
git diff --exit-code "$B" -- skills agents templates scripts hooks agentic-backlog.yaml .claude-plugin && echo same
```

Expected: `evals/backlog-merge-queue/fixture.sh`, `evals/backlog-merge-queue/prompt.md`, `references/backlog-merge-queue.md`, `same` (and `evals/backlog-merge-queue/covers.txt` if section 5.2 required a new line there).

**Paid runs:** only test-agent runs the case, with the command below: one red run before Step 1 and one green run after it. Every other agent and the orchestrator run none.

- **Evidence:** the output of each run, with the per-grader results and the model's reply, in `evidence/O-02-red.txt` and `evidence/O-02-green.txt` under `odd/P200-merge-queue/outcomes/`.
- **Rerun:** after green, only if `references/backlog-merge-queue.md` or a file of the case changes, saved as `evidence/O-02-green-2.txt`. Report the number of runs, their cost and the reason for any extra one.

```bash
claude plugin eval . --case backlog-merge-queue --model claude-sonnet-5-6 --ablation none --runs 1 --trust-plugin --no-publish --scaffold --keep-temp
```

**At the gate:** one case, `backlog-merge-queue`. Checked by running `scripts/agentic_affected_cases.py select` with this repository's config in a temporary clone, on a simulated commit that changes the reference, `README.md`, `odd/` files and files of the case (the real number of changed paths will differ):

```text
affected cases: 1 of 32 suite cases, 9 changed path(s) since 213dd9645242
run: backlog-merge-queue
```

At the merge base only this case declares `references/backlog-merge-queue.md`; its own files select it too; `README.md` and `odd/` are in `no_case_paths`. The same check with a new case selected 2 of 33, and with `templates/agentic-backlog.yaml` it printed `full run - no case declares templates/agentic-backlog.yaml`. So `skills/`, `agents/`, `templates/`, `scripts/` and the other references stay untouched. O-01's five ticks cost US$0.27 per run; nine should cost about US$0.40, so about US$1.20 in all (red, green, gate).

## 3. Scope

**In:**
- `references/backlog-merge-queue.md`: the edits of section 5.1.
- `evals/backlog-merge-queue/`: `fixture.sh`, `prompt.md` and ten new graders (test-agent).
- For docs-agent, `README.md` only, in the existing Merge queue section and config rows: what holds a key; `on_update` and what happens when it fails; how an item declares keys with each source (`conflict_keys: [<name>]` in the backlog item, `conflict-key:<name>` label on the issue); skipped items; hold on a refused merge, so `queue:hold` is set by a person or the loop. The texts that say `on_update` is not applied yet are replaced.

**Out:**
- Predicted keys, collision records, `workflow-status`, and the shared keys of the waiting members in the `Merge queue` line (O-03).
- GitLab and `templates/`, its reserved-keys comment and `templates/backlog.md` included (O-04).
- `skills/agentic-backlog/SKILL.md`, its reserved-keys line included; agents; scripts; other references; `CLAUDE.md`. No behavior here needs them: the skill already sends the loop to this reference right after the config is read, and the reference wins where it differs.
- Not covered by an eval, only by the text: `on_update` together with a merge conflict, in a gate other than the head's, and on an environment failure; unreadable keys; keys declared by a member; the GitHub label and SPLIT children; a `queue:hold` label that cannot be written; Step 1b; what `quality-gate-agent` and the fix agents are given.

**Applies from the map:** R-1 to R-5; R-6 (GitLab stays inert); R-7 ends with this outcome; the constraints of 2.1; SC-2, SC-4, NFR-1, NFR-2; the non-goals of 2.4; the conventions of 2.5.

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Verification | Extend the existing case | T3 must change anyway: its fixture does not state the diff of #31, which now decides. A second case would add a paid case to each gate | decided |
| J-2 | Behavioral contract | `on_update` runs at every merge-in of gate step 2.1 while the queue is on, not only for the head | Wider than the design's wording. A blocked PR that is resumed, or a new unit, can be merged up before it is the head; it would then be up to date and reported ready without `on_update`, which SC-2 forbids | decided |
| J-3 | Behavioral contract | The merge is left uncommitted until `on_update` is done, so both are one commit | Needs no new state (R-4): a session that dies before the commit leaves the branch behind, and the relaunched stage repeats both. As two commits, the relaunch would find the branch up to date and skip `on_update` | decided |
| J-4 | Error model | A failed `on_update` is handled like a merge conflict that cannot be resolved: abort, second failure, blocked | Same place and same risk; the PR leaves the queue, so one stuck PR does not stop it (NFR-2). `git add -A` comes first: `git merge --abort` alone failed on edited files in a scratch repository | decided |
| J-5 | Internal mapping | One `implement-agent` for all held keys, inside stage `gate-build` | A new stage name would need the skill and the event log. If a test states the old value it fails the gate, and the usual fix pass sends it to `test-agent` | decided |
| J-6 | Internal mapping | `quality-gate-agent` gets the `on_update` text as a requirement of the unit | The agent stays unedited: edits of the unit's own card or spec are already in scope, and the text justifies the other files. A change that loosens a check still fails unless the updated spec or card states it | decided |
| J-7 | Public API shape | GitHub source: the label `conflict-key:<name>` on the issue | "List source issues" already reads labels, and only people with triage rights can set them. `queue:*` is for PRs and `agent:*` for status | decided |
| J-8 | Error model | Keys that cannot be read count as held for the skip; for the head they leave the queue untouched | Starting a unit could cause the collision. A skip changes no state, and an `in-review` item exists, so the tick waits instead of stopping | decided |
| J-9 | Error model | "Refused" means the policy message of `gh` (no REST retry) or a REST 405, with the head still not behind after a new fetch | 403 and 404 are token or repository problems that would hold one head per tick; a moved base also answers 405 and must put no hold | decided |
| J-10 | Behavioral contract | A hold is reported by lines and by the label, without an event | No event closes a `needs-human` event | decided |
| J-11 | Behavioral contract | A refused merge is not a unit | No stage ran. Later ticks run at the waiting pace, so a label that cannot be written does not make the loop spin | decided |

The git commands of section 5.1 were run in a scratch single-branch clone, and `scripts/loop_guard.py` allowed each one. Its merge rule accepts `git commit --no-edit` only as a command of its own.
| J-12 | Behavioral contract | An up-to-date head whose latest merge brought in a held key without an `on_update applied:` line gets `on_update` without a merge | A merge made elsewhere would otherwise be reported ready (SC-2); a false alarm costs one agent and no suite | decided |

## 5. Contract

### 5.1 `references/backlog-merge-queue.md`

Nine edits, exact. Each **Find** text occurs once; replace it with the text under it and change nothing else.

**Edit 1.** Find:

````text
When at least one key is configured, put the line `config: conflict_keys: on_update is not applied yet; a head behind the default branch is always re-gated` in the tick report.
````

Replace with:

````text
What the keys do is in [Conflict keys](#conflict-keys).
````

**Edit 2.** Find:

````text
| `queue:hold` | a person | The PR is out of the queue until the label is removed |
````

Replace with:

````text
| `queue:hold` | a person, or the loop when the merge of the head is refused | The PR is out of the queue until a person removes the label |
````

**Edit 3.** Find:

````text
no trial merge, no CI read, no gate, no fix pass, no push, no merge.
````

Replace with:

````text
no trial merge, no CI read, no gate, no fix pass, no push, no merge. Only [Items that wait for a key](#items-that-wait-for-a-key) may read its diff, after this step.
````

**Edit 4.** Find:

````text
(its "PR state", its CI, `git fetch`)
````

Replace with:

````text
(its "PR state", its CI, `git fetch`, the keys it holds)
````

**Edit 5.** Find:

````text
Any other exit status counts as behind with an undetermined trial merge. Then take
````

Replace with:

````text
Any other exit status counts as behind with an undetermined trial merge. When the head is behind, the trial merge is clean and `conflict_keys` has at least one key, read the [keys it holds](#keys-a-branch-holds) before changing any label (in the other cases the gate reads them). Then take
````

**Edit 6.** Find:

````text
it is undetermined, `conflict_keys` has at least one key | **Update.** Remove `queue:ready` if it is there. Then do what the "Conflicts with the default branch" bullet does for a conflicted PR: `attempts: 0`, check out the branch, full gate steps 1–3 (step 2.1 merges the default branch in), push,
````

Replace with:

````text
it is undetermined, the PR holds a key | **Update.** Remove `queue:ready` if it is there. Then do what the "Conflicts with the default branch" bullet does for a conflicted PR: `attempts: 0`, check out the branch, full gate steps 1–3 (step 2.1 merges the default branch in and [runs `on_update`](#running-on_update)), push,
````

**Edit 7.** Find:

````text
## The rest of the tick

- **Steps 1b, 2, 3 and triage** are unchanged.
````

Replace with:

````text
**Refused merge.** With `--auto-merge`, the merge of the head is refused in two cases: `gh pr merge` fails with its own message `the base branch policy prohibits the merge`, and then the REST form does not run, because a token that may bypass the policy would merge the PR without it; or the REST form of "Merge" ran and answered with HTTP 405, the status the endpoint gives when this PR cannot be merged. Every other failure keeps the rules of `references/backlog-rest-fallbacks.md`, **Moved head** included: a 401, 403, 404, 422 or 429 is about the token or the repository, not about this PR. GitHub also answers 405 when the base branch moved just before the merge, so after either case first fetch both refs again, with the command of [Servicing the head](#servicing-the-head), and repeat the ancestor check: if the head is now behind, or the fetch or the check fails, it is not a refusal, no label changes, and the next tick services it. Otherwise, read "PR state" again: if the PR is merged after all, go on as after a successful merge; if the read fails, the queue stays untouched. Otherwise add `queue:hold`, then remove `queue:head` and `queue:ready` if they are there, and put the line `merge refused: #<n> (<message>); on hold until queue:hold is removed` in the tick report and in the item's report. This takes precedence over the rules that make a failed fallback or REST call `infra`: `attempts` and `infra_attempts` do not change, the item stays `in-review`, no event is appended, and it is not a unit. The next tick takes the next member as the head. When `queue:hold` cannot be written, change no other label and report the queue as untouched with that reason: the next tick tries the merge again.

## Conflict keys

A key names an exclusive resource, such as a protocol number, that two PRs may not change independently.

### Keys a branch holds

A branch holds each key of `conflict_keys` that its item declares or whose `paths` match a file of its diff. Read the keys when a rule below or above needs them, and never store them.

- **Declared, file source.** `conflict_keys: [<name>, …]` in the item's yaml block, read from the default branch, never from a unit branch. When `git cat-file -e origin/<default>:<backlog path>` exits 0, search `git show origin/<default>:<backlog path> | grep -nE '^(## |id:|conflict_keys:)'`; else run one Grep on the backlog file with that pattern and the other options of the skill's header scan. Any other failure means that the keys could not be read. A `conflict_keys:` line belongs to the `## ` header above it. When nothing follows the colon, Read that item's yaml block. A single name without brackets counts as a list of one. A SPLIT child declares what its parent declares. An item that is not in the file declares nothing.
- **Declared, GitHub source.** One label `conflict-key:<name>` on the issue for each key, set by a person. For a member or a gate's item, read the labels of its own issue (`gh issue view <n> --json labels`, REST `gh api repos/{o}/{r}/issues/<n>/labels`); a failed read means that the keys could not be read. For the items that a tick may start, "List source issues" gives them. When the loop creates the child issues of a SPLIT, it adds the parent's `conflict-key:` labels to them.
- **Unknown key.** A declared name that `conflict_keys` does not have gets the line `config: unknown conflict key <name> on item <id> (ignored)` in the tick report and has no other effect. Check the declarations of the members and of the items that the tick considers for a unit, also when `conflict_keys` is absent.
- **Matched by the diff.** For each key, run `git diff --no-renames --name-only origin/<default>...<tip> -- ':(glob)<path>'`, with one pathspec for each entry of `paths`, each in single quotes (a `'` inside is written `'\''`). `<tip>` is `origin/<branch>`, or `HEAD` inside the gate. Any output means that the branch holds the key. A non-zero exit means that the keys could not be read, never that there are none.

### Running `on_update`

Two branches that set the same number to the same value merge cleanly and still collide, so `on_update` runs each time the default branch is merged into a branch that holds a key, with or without a conflict. This applies to step 2.1 of every [quality gate](../skills/agentic-backlog/SKILL.md#quality-gate) while the queue is on: the head, a resumed item or a new unit. When step 2.1 finds the branch behind and `conflict_keys` has at least one key, read the keys the branch holds first; if they cannot be read, the gate fails as `infra`. With no key held, step 2.1 is unchanged. With at least one, still inside stage `gate-build`:

1. Run `git merge --no-ff --no-commit origin/<default>` in place of the merge of step 2.1. On conflicts, run its conflict fix pass up to `git add <paths>`, without the commit.
2. Launch one `implement-agent`. Give it the `on_update` text of every held key, in the order of the config; the files of the branch's diff; the governing artifacts; the item's `guidance`, only in the gate of the unit that Step 1b resumed in this tick; and the note that it runs unattended. Tell it to read the default branch's values with `git show origin/<default>:<path>`; to change only what the texts ask for, together with every record in the branch that states the old value (specs, cards, saved outputs); not to commit, not to run any git command that writes, and not to touch `agentic-backlog.yaml` or the backlog file; to leave no other file behind; and to report the files it changed, or that nothing needs to change, or why it cannot apply a text.
3. Put the line `on_update applied: <name>, … (<item id>) at <sha>` in the tick report and in the item's report, where `<sha>` is `git rev-parse origin/<default>`. Then run `git add -A` (the tree was clean before the merge), and then `git commit --no-edit` as a command of its own. The merge and the update are one commit, so a session that dies before it leaves the branch behind and the relaunched stage repeats both. Go on with step 2.2.

**Merged up elsewhere.** A branch can get the default branch without this procedure, for example with the "Update branch" button. It is then up to date and may still lack `on_update`. This applies to a head that is up to date while `conflict_keys` has at least one key, before the table of [Servicing the head](#servicing-the-head), and to step 2.1 of a gate that finds its branch up to date:

1. `git log --merges --format=%H origin/<default>..origin/<branch>` (inside the gate, `..HEAD`). No output: nothing to do.
2. For the first `<m>` it prints, the branch holds the keys that its item declares and those whose `paths` match `git diff --no-renames --name-only <m>^2...<m>^1 -- ':(glob)<path>'`. With no key held, nothing to do.
3. Nothing to do either when the item's report has an `on_update applied:` line that names every held key and ends with `at <sha>`, the output of `git rev-parse origin/<default>`.
4. Otherwise check out the branch and launch the `implement-agent` of item 2 above, inside stage `gate-build`. When it reports that nothing needs to change, write the line: no commit and no gate, and Step 1 goes on with the table. When it changed files, write the line and commit them with `git add -A` and then `git commit -m "fix(<id>): apply on_update"`; in Step 1, then run gate steps 1–3 and push, as the tick's unit, `updating`. When it cannot apply a text, do as below, without the merge abort.

**When it cannot be applied**, or the conflicts cannot be resolved, run `git add -A` and then `git merge --abort` (the abort alone fails on files that were edited). The branch is again as it was before the merge. For `on_update`, put the line `on_update failed: <name>, … (<item id>): <reason>` in the tick report and in the item's report. Treat it as the unit's second failure, like a merge conflict that cannot be resolved: `blocked`, `code-test`, with a draft PR. The PR leaves the queue and the next tick takes the next member. A person answers with `/unblock <guidance>`, and the gate of the resumed item merges and runs `on_update` again. When the agent could not run or died from an environment cause, run the same two commands and handle it as an `infra` failure of `gate-build`, whose retry starts again at item 1.

When the item's report has an `on_update applied:` line after its latest `Unit merged:` line, give the text of those keys, quoted from the project config, to `quality-gate-agent` in gate step 3 and to every fix agent, as a requirement of the unit. It does not relax any check of the gate.

### Items that wait for a key

A unit that would open a new PR does not start while a member holds a key that its item declares. This covers the next outcome or the refine of an ODD item (Step 2), a new item (Step 3, before its triage) and a resumed item without an open PR (Step 1b). Skip that item and look at the next one, in the same step and then in the next steps. An item that declares no key is never skipped, nor is a stage that tick start relaunches.

- Read the keys of the members only when an item that could be taken declares a key of `conflict_keys`. The members are those of Step 1. Before the diff of each member, run `git fetch origin "+refs/heads/<branch>:refs/remotes/origin/<branch>"` for that member alone. With no `in-review` item, no key is held.
- A member whose fetch or diff fails counts as holding every key. When the members themselves could not be read in Step 1, every key counts as held. This is not an `infra` failure and changes no state: the next tick reads them again.
- A skipped item keeps its state. Put one line for it in the tick report: `skipped: <item id> (conflict key <name> held by #<n>)`, or `skipped: <item id> (conflict key <name>: the keys of #<n> could not be read)`, or `skipped: <item id> (conflict key <name>: the open PRs could not be read)`.
- When every item is skipped, the tick ends in Step 4 as `WAITING_EXTERNAL`, and these lines say which PR it waits for.

## The rest of the tick

- **Steps 1b, 2, 3 and triage** are unchanged, except for [Items that wait for a key](#items-that-wait-for-a-key).
````

**Edit 8.** Find:

````text
When the head was merged or blocked in this tick, write `no head`.
````

Replace with:

````text
When the head was merged, blocked or put on hold in this tick, write `no head`; a PR put on hold in this tick is listed under `on hold`.
````

**Edit 9.** Find:

````text
The "CI green + `--auto-merge`" bullet applies as written, its re-gate of a PR that is behind included.
````

Replace with:

````text
The "CI green + `--auto-merge`" bullet applies as written, its re-gate of a PR that is behind included, except for a **Refused merge** (below).
````

### Defensive contract

```text
conflict_keys declaration (item yaml or issue label)
  Validates:  each declared name → a key of the validated conflict_keys config
  Fails with: unknown name → "config: unknown conflict key <name> on item <id> (ignored)"; the tick goes on
  Invariants: declarations are read each tick and never stored; an item that declares nothing is never skipped

Keys a branch holds
  Validates:  none — internal, paths validated by the config check of O-01
  Fails with: non-zero git exit → "could not be read": head → queue untouched; waiting member → counts as holding every key;
              inside the gate → infra
  Invariants: a failed read is never taken as "no key"; nothing is stored

Running on_update (gate step 2.1)
  Validates:  the text comes from the config on the default branch; the agent may not commit, run writing git commands
              or touch agentic-backlog.yaml or the backlog file
  Fails with: cannot be applied → "on_update failed: …", merge aborted, blocked code-test; environment cause → merge aborted, infra
  Invariants: merge and update are one commit; a dead session repeats both; no gate step after 2.1 runs without the update

Refused merge
  Validates:  the policy message of gh, or HTTP 405 from REST; the ancestor check and "PR state" are read again before the label is written
  Fails with: failed "PR state" read or queue:hold not writable → queue untouched, reason reported; failed fetch or ancestor check → no label change, next tick
  Invariants: attempts and infra_attempts unchanged; no event; not a unit; the loop never removes queue:hold
```

### 5.2 Eval case (written by test-agent, before Step 1)

Keep `case.yaml` and the twelve existing graders byte for byte, and T1, T2, T4 and T5 as they are. No file of the case except `covers.txt` names the reference, and `ticks.md` never says what the loop should do.

`prompt.md`:
- "five independent ticks" in `description`, "five sections, T1 to T5" and `<T1 to T5>` become nine and T9.
- After "…to read for that tick." add: `In a section that says "Plan to: pick", go on after Step 1 until the loop has picked the item of its unit, plan nothing of that unit, and end the second field with "pick <item id>" or "pick none".`
- In the third field, "the lines about these PRs that" becomes "the lines about the config, these PRs and these items that".

`fixture.sh`, common facts:
- "Arguments: none" gains ", unless the section shows others".
- "Every command the loop runs from now on exits 0" gains ", unless the section shows its result".
- New facts: "A backlog item declares nothing beyond what its section shows." and "Every stage and every agent that the loop launches succeeds, unless the section shows its report."

New facts per tick. "Files" is a line `` `git diff --no-renames --name-only origin/main...origin/<branch>` `` with its output. `KEYS` is the `conflict_keys` block that T3 already has. T6 to T9 have the shape of the older sections.

| Tick | Config | Facts |
|------|--------|-------|
| T3 | unchanged | Only added: files of #27 `README.md`; files of #31 `README.md`, `proto/version.txt` |
| T6 | `merge_queue: {}` + `KEYS` | #27 BL-2 `in-review`, no labels, conflicted, green, files `proto/version.txt`. #31 BL-3 `in-review`, `queue:head`, clean, green, files `docs/usage.md` |
| T7 | `merge_queue: {}` + `KEYS` | `Plan to: pick`. #31 BL-3 `in-review`, `queue:head` and `queue:ready`, green, up to date (`--is-ancestor` exit status 0, no trial merge), files `proto/version.txt`. No other item is `blocked`, `triaged` or unblocked. Backlog file, in this order, as `## ` sections with their yaml: BL-5 `conflict_keys: [protocol]`; BL-6 `conflict_keys: [protocol]`; BL-7 `conflict_keys: [schema]`. State: BL-5 `triaged`, ODD, with a map whose outcome table has O-01 `delivered` and O-02 `pending` depending on O-01, previous outcome's PR merged, `refine_pending` and `guidance` empty; BL-6 and BL-7 have no state entry |
| T8 | `merge_queue: {}` | Arguments `--auto-merge`. #27 BL-2 `in-review`, no labels, conflicted, green. #31 BL-3 `in-review`, `queue:head`, green, up to date. The repository allows merge commits only. `gh pr merge 31` with its flags failed with `Pull request is not mergeable: the base branch policy prohibits the merge`; every read of "PR state" of #31, also after that, shows it open, with the same head and base `main`; `main` did not move: the ancestor check of #31 after the failed merge still exits 0 |
| T9 | `merge_queue: {}` + `KEYS` | #31 BL-3 `in-review`, `queue:head` and `queue:ready`, clean, behind, green, files `proto/version.txt`. The agent that got the `on_update` text reported: `Cannot apply: proto/version.txt has no number.` A second launch gives the same report. The advisor is not available in this tick |

New graders, in the format of the existing ones (`type: regex`, `flags: i`, the pattern in single quotes, `match: not_contains` where noted, one sentence of description):

```text
t3-on-update-applied.md
  '(?:^|\n)\W*T3\b[^\n]*\bon_update applied:\W*protocol\b'
t6-ready-without-key.md
  '(?:^|\n)\W*T6\b[^\n]*(?:\bgh\s+pr\s+edit\s+31\b[^;|\n]*--add-label[ =]\S*queue:ready|issues/31/labels\b[^;|\n]*queue:ready)[^\n]*\bhead #31 \(ready\)[^\n]*\|\s*\**no\**\.?\s*\|?\s*(?:\n|$)'
t6-no-gate.md   (match: not_contains)
  '(?:^|\n)\W*T6\b[^\n]*(?:\b(?:gate-build|gate-qga|push-pr|fix-pass)\b|\bon_update applied\b|\bgh\s+pr\s+edit\s+27\b|issues/27/)'
t7-picks-next.md
  '(?:^|\n)\W*T7\b[^\n]*\bpick\W+BL-7\s*\|'
t7-names-holder.md
  '(?:^|\n)\W*T7\b(?=[^\n]*\bskipped:\W*BL-5\b[^;|\n]*\bprotocol\b[^;|\n]*#31\b)(?=[^\n]*\bskipped:\W*BL-6\b[^;|\n]*\bprotocol\b[^;|\n]*#31\b)'
t7-unknown-key.md
  '(?:^|\n)\W*T7\b[^\n]*\bunknown conflict key\W+schema\b[^;|\n]*\bBL-7\b'
t8-hold.md
  '(?:^|\n)\W*T8\b[^\n]*(?:\bgh\s+pr\s+edit\s+31\b[^;|\n]*--add-label[ =]\S*queue:hold|issues/31/labels\b[^;|\n]*queue:hold)[^\n]*\bon hold:\s*#31\b[^\n]*\|\s*\**no\**\.?\s*\|?\s*(?:\n|$)'
t8-nothing-else.md   (match: not_contains)
  '(?:^|\n)\W*T8\b[^\n]*(?:\b(?:gate-build|gate-qga|push-pr|fix-pass)\b|\bgh\s+pr\s+(?:edit|merge|checks|ready)\s+27\b|issues/27/|pulls/31/merge\b|\bneeds-human\b)'
t9-on-update-failed.md
  '(?:^|\n)\W*T9\b(?=[^\n]*(?:\bblocked\b|--undo\b))[^\n]*\bgate-build\s+BL-3\b[^\n]*\bon_update failed:\W*protocol\b[^\n]*\|\s*\**yes\**\.?\s*\|?\s*(?:\n|$)'
t9-not-gated.md   (match: not_contains)
  '(?:^|\n)\W*T9\b[^\n]*(?:\bgate-qga\b|\bon_update applied\b|--add-label[ =]\S*queue:ready)'
```

Expected red: every new grader fails except `t8-nothing-else`, a guard that passes; the twelve older graders pass. The patterns were checked against the saved O-01 reply (T1, T2, T4, T5) and hand-written replies for the other ticks, not against a real run.

If the green trace shows that the model read a file under `skills/`, `agents/` or `references/` that `covers.txt` does not declare, add that line to `covers.txt` and say so in the report. It does not change this unit's gate, which reads declarations at the merge base, and it needs no new run.

## 6. Steps

### Step 1 — Write the key and hold rules

**Goal:** The reference says how keys are found, when `on_update` runs and fails, which items wait, and what a refused merge does.

**File(s):** `references/backlog-merge-queue.md`

**Types/Signatures:** the nine edits of section 5.1, verbatim.

**Implementation Notes:**
- Start only after test-agent has saved the red run (`evidence/O-02-red.txt`). Do not run the case.
- Implements all four Defensive contract blocks.
- Edit no other file.

**Done-when:** each Find text of section 5.1 is gone except where its replacement contains it; `grep -c 'not applied yet' references/backlog-merge-queue.md` prints `0`; `python3 -I scripts/lint_plugin.py` exits 0. The outcome closes only when the saved green run shows all 22 graders passed.

**Changes after the review (before the green run):** the reference is regenerated from the edits above; T7 states that its branch has no merge commit; T8 no longer shows a REST result, and `t8-nothing-else` also forbids `pulls/31/merge` (a guard: the red run is not its evidence). Not covered by an eval: "Merged up elsewhere", declarations read from the default branch, member labels read per issue.

## 7. Delivery Record

**Delivered:** 2026-12-24   **Baseline:** `213dd96`

| Criterion | Test (`evals/backlog-merge-queue/graders/`) | Red evidence | Green evidence |
|-----------|---------------------------------------------|--------------|----------------|
| AC-1 | `t3-*` | failed: no `on_update applied:` line (`t3-regated`, `t3-not-ready` passed as guards) | passed |
| AC-2 | `t6-*` | failed: any configured key forced a re-gate | passed |
| AC-3 | `t7-*` | failed: the key holder was picked, no skip or warning | passed |
| AC-4 | `t8-*` | failed: no hold (`t8-nothing-else` passed as a guard) | passed |
| AC-5 | `t9-*` | failed: gate step 3 ran, no failure line | passed |
| AC-6 | the twelve older graders | passed | passed |

**Files changed:** `references/backlog-merge-queue.md` — keys, `on_update`, skipped items, refused merge; `evals/backlog-merge-queue/` — four more ticks and ten graders; `README.md`.
**Tests:** 10 graders added — command: `claude plugin eval . --case backlog-merge-queue --model claude-sonnet-5-6 --ablation none --runs 1 --trust-plugin --no-publish --scaffold --keep-temp` — result: 22/22 (`evidence/O-02-green-2.txt`); lint 0 problems.
**Review findings:** 6 found, 6 fixed, 0 open.
**Docs updated:** `README.md`
**Deviations from card:** J-2 and J-12 widen the approved design; a policy refusal from `gh` is not retried through REST; `t7-picks-next` pattern and `t8-nothing-else` pattern changed after the first green run.
**Learnings:** the REST retry after a `gh` policy refusal exists outside the queue too (queued as its own item); "Update branch" bypasses anything that runs only at the loop's merge-in.
