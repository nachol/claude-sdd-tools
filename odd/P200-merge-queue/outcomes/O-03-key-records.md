# O-03 — Records of keys and collisions, and the queue in `workflow-status`

**Map:** `../map.md`   **Depends on:** O-02   **Risk:** low

## 1. Outcome

With `merge_queue` on, each delivered unit's report states the keys predicted before it was built next to the keys its diff touched, each head found behind has its trial merge recorded with the PRs it collides with, and `workflow-status` shows the queue and sums up both records.

## 2. Acceptance Criteria

`<loop>` is `evals/backlog-merge-queue`, extended from nine ticks to fourteen. `<status>` is `evals/workflow-status-shows-merge-queue`, new. AC-1 to AC-6 are verified by reading the per-grader results of the saved green run.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** a later ODD outcome whose map row names `proto/version.txt`, and a new item for which triage answers `schema` **When** each unit's PR is opened **Then** the reports have the predicted keys with their source, written before stage `deliver` or `implement`, and a `keys:` line with predicted and touched keys | Test: `<loop>/graders/` › `t11-predicted`, `t11-before-build`, `t11-recorded`, `t12-triage-asked`, `t12-predicted` |
| AC-2 | **Given** a new item that declares `schema` **When** its PR is opened **Then** the prediction is `schema`, from the declaration | Test: `<loop>/graders/` › `t13-declared`, `t13-recorded` |
| AC-3 (failure path) | **Given** a PR whose diff cannot be read, and a triage answer that names an unknown key **When** each unit's PR is opened **Then** the touched keys, and the predicted keys, are recorded as `unknown`, the rejected answer gets no `keys predicted:` line, and the line of an earlier, merged unit is not used | Test: `<loop>/graders/` › `t12-touched-unknown`, `t14-predicted-unknown`, `t14-no-line` |
| AC-4 | **Given** heads that are behind **When** Step 1 services them **Then** a conflict is recorded with each path and the merged and open PRs that touched it, or `none`, a PR that could not be read, or whose head is not under `agent/`, is named, a clean trial merge is recorded as clean, and the same pair of commits is not recorded twice | Test: `<loop>/graders/` › `t1-behind-clean`, `t2-collision`, `t6-not-repeated` |
| AC-5 (failure path) | **Given** a head whose trial merge ends with exit status 129 **When** Step 1 runs **Then** it is recorded as `undetermined` with the reason | Test: `<loop>/graders/` › `t10-undetermined` |
| AC-6 | **Given** a project with the queue on **When** `workflow-status` runs **Then** the report and the Result block show the head, the waiting and the held PRs, also when another login opened them; each unit's record is counted once; and a PR-ready event is listed for a labelled PR and for one that is not in the PR list, while one for an unlabelled or a merged PR is neither listed nor in the Result block; for an earlier PR list, the queue line says that the head is not ready, or that there is none, and with no PR list there is no line | Test: `<status>/graders/` › `queue-line`, `result-line`, `earlier-not-ready`, `earlier-no-head`, `earlier-unread`, `records-line`, `ready-listed`, `ready-unread-listed`, `ready-stale-not-listed` |
| AC-7 | **Given** the finished unit **When** it is compared with its base **Then** the 22 older graders of `<loop>` are unchanged and pass, the three older `workflow-status` cases are unchanged, only two plugin files changed, and lint reports 0 problems | Test: the saved green run; `python3 -I scripts/lint_plugin.py`; Demo A; the three cases pass at the gate |

Demo A, read-only, from the repository root, once the unit is committed:

```bash
B=$(git merge-base origin/main HEAD)
git diff --name-only --diff-filter=MD "$B" -- evals references skills
git diff --exit-code "$B" -- agents templates scripts hooks agentic-backlog.yaml .claude-plugin skills/agentic-backlog && echo same
```

Expected: `evals/backlog-merge-queue/fixture.sh`, `evals/backlog-merge-queue/prompt.md`, `references/backlog-merge-queue.md`, `skills/workflow-status/SKILL.md`, `same`.

**Paid runs:** only test-agent runs the two cases of this outcome, with the command below for each: one red run before Step 1 and one green run after Step 2. Every other agent and the orchestrator run none.

- **Evidence:** the output of both cases, with the per-grader results and the model's replies, in `evidence/O-03-red.txt` and `evidence/O-03-green.txt` under `odd/P200-merge-queue/outcomes/`.
- **Rerun:** after green, only the case whose files, or whose plugin file, changed; saved as `evidence/O-03-green-2.txt`. The changes after the code review touch both cases, so each one runs once more; there is no second red run. Report the number of runs, their cost and the reason for any extra one.

```bash
claude plugin eval . --case <case name> --model claude-sonnet-5-6 --ablation none --runs 1 --trust-plugin --no-publish --scaffold --keep-temp
```

**At the gate:** five cases. Checked by running `scripts/agentic_affected_cases.py select` with this repository's config in a temporary clone, on a simulated commit that changes the two plugin files, `README.md`, `odd/`, files of `<loop>` and a new `<status>`:

```text
affected cases: 5 of 34 suite cases, 9 changed path(s) since 78a716422a8e
run: backlog-merge-queue, workflow-status-lists-open-needs-human, workflow-status-reads-event-log, workflow-status-reports-gitlab-mrs, workflow-status-shows-merge-queue
```

A new file under `references/` is not declared at the merge base and would force the full suite, so none is added. Cost: the red run was US$0.80 and the first green run US$0.70. The rerun should cost about US$0.70 and the gate about US$1.15, so about US$3.35 in all.

## 3. Scope

**In:**
- `references/backlog-merge-queue.md`: the edits of section 5.1.
- `skills/workflow-status/SKILL.md`: the edits of section 5.2.
- `<loop>` and `<status>` (test-agent, section 5.3).
- For docs-agent, `README.md` only: in the Merge queue section, the three report lines and what they are for, and that the two key lines need at least one key in `conflict_keys`; in the `workflow-status` section, the queue lines, which PR-ready events are listed, that the records line is for the file source only, and that the queue line knows only the PRs of the PR list (at most 100).

**Out:**
- GitLab and `templates/` (O-04). The queue lines of `workflow-status` are not provided on gitlab.com until O-04: they need the output of `gh pr list`, and `gh` is never run there.
- `agents/triage-agent.md`: the loop asks through the launch prompt. `references/event-log.md`: the open rule and the events do not change; `workflow-status` only leaves out a line.
- `skills/agentic-backlog/SKILL.md`, `scripts/`, `CLAUDE.md`.
- Records in `workflow-status` with the GitHub source, key lines in a project without `conflict_keys`, and PRs beyond the 100 entries of the PR list.
- Shared keys next to the waiting PRs in the `Merge queue` line (J-8).
- A failed `git log` over two refs that were just verified: the card defines no form for it.

**Applies from the map:** R-1, R-4 (nothing goes to the state), R-5 (no new event value; the `Merge queue` line keeps its form), R-6; constraints of 2.1; SC-5, SC-6, SC-7, NFR-1; the non-goal "Prediction changing behavior"; the conventions of 2.5.

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Internal mapping | The prediction is a report line written before the build, and it is paired with the touched keys when the PR is opened | R-4 forbids a state field; a prediction written after the build would measure nothing; the report survives a dead stage | decided |
| J-2 | Internal mapping | The loop asks for the prediction in the prompt of `triage-agent`, for one line before the Triage Result block | The agent and its two eval cases stay as they are, and a project without the queue sees no change | decided |
| J-3 | Error model | Only `none`, `unknown` or configured names count as a triage answer; without one there is no `keys predicted:` line, and no line counts as `unknown` | One condition for a wrong and for a missing answer; the second half also covers a unit that started before the queue was on | decided |
| J-4 | Behavioral contract | "Touched" is what the diff matches, without the declared keys; it is recorded at the `pr-open` event of a delivered unit | Counting the declaration on both sides would make each declared item look well predicted | decided |
| J-5 | Behavioral contract | Colliding PRs are looked up only for a conflicted trial merge, and only among loop PRs for the open ones | A clean merge has no conflicted path. The lookup is a fetch and a diff, never a gate or CI read (NFR-1). A PR from a fork is not fetched. A branch name goes into a shell command, so only names that match `^agent/[A-Za-z0-9._/-]+$` are used; the others are named under `not read` | decided |
| J-6 | Internal mapping | Merged PRs come from one `git log --first-parent -m --name-only` without a path filter | In a scratch repository the same command with a path filter dropped the first merge commit after the fork point, with `--full-history` too. `--no-renames` lists the old path of a renamed file as well. Only commits whose subject has a PR number count: the record is about PRs | decided |
| J-7 | Behavioral contract | One `behind:` line per pair of commits | A ready head can stay behind for days; without this each tick adds the same line and the counts mean nothing | decided |
| J-8 | Public API shape | The `Merge queue` line does not show the keys that waiting PRs share with the head | R-5 lists the head, its state and the members. Showing them would need a fetch and a diff of each waiting PR in each tick; a `skipped:` line already names the key that blocks an item | decided |
| J-9 | Public API shape | `workflow-status`: two lines in section 3 and one Result line before `Plugin version`, only with `merge_queue` set and the `gh pr list` output read | `### 8. Handoff summary` is pinned by check 15, so no section is renumbered; check 11 wants `Plugin version` last; the Result template stays as it is without the queue | decided |
| J-10 | Error model | A PR-ready event is left out only when the PR list shows that its PR is not open or has no `queue:ready`; a PR that was not read keeps its line | The loop cleans labels of open PRs only, so a merged PR can keep `queue:ready`. Hiding on a failed read could hide the one thing the person must do | decided |
| J-11 | Verification | Extend the loop case, add one `workflow-status` case with recorded command output | The older `workflow-status` cases have no `merge_queue` and stay byte for byte as evidence for SC-6 | decided |
| J-12 | Internal mapping | `workflow-status` ties a PR to an item by the item's `pr`, not by its author | The state has the item's `pr`, and the skill's state-vs-PR checks already read it from there; the author rule of the skill is only for PR state blocks and comments. The person who runs it can have another login than the loop | decided |
| J-13 | Internal mapping | The prediction of a unit is the latest `keys predicted:` line after the latest `Unit merged:` line, and `workflow-status` counts the last `keys:` line per unit and PR | A split can deliver another outcome than the predicted one, an item can run again, and a unit that was blocked passes `pr-open` twice | decided |

## 5. Contract

### 5.1 `references/backlog-merge-queue.md`

Four edits, exact. Each **Find** text occurs once; replace it with the text under it and change nothing else. The code review changed Edits 3, 6 and 7 after they were applied: put the new text in place of the applied one.

**Edit 1.** Find:

````text
Only [Items that wait for a key](#items-that-wait-for-a-key) may read its diff, after this step.
````

Replace with:

````text
Only the [record of a conflicted head](#records), and [Items that wait for a key](#items-that-wait-for-a-key) after this step, may read its diff.
````

**Edit 2.** Find:

````text
An undetermined trial merge also gets its `trial merge undetermined: <reason>` line in the item's report.
````

Replace with:

````text
Before a row is applied, a head that is behind gets its `behind:` line ([Records](#records)). An undetermined trial merge also gets its `trial merge undetermined: <reason>` line in the item's report.
````

**Edit 3.** Find:

````text
## The rest of the tick
````

Replace with:

````text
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
````

**Edit 4.** Find:

````text
- **Steps 1b, 2, 3 and triage** are unchanged, except for [Items that wait for a key](#items-that-wait-for-a-key).
````

Replace with:

````text
- **Steps 1b, 2, 3 and triage** are unchanged, except for [Items that wait for a key](#items-that-wait-for-a-key) and the key lines of [Records](#records).
````

### 5.2 `skills/workflow-status/SKILL.md`

Four edits, exact, under the same rule.

**Edit 5.** Find:

````text
statusCheckRollup,reviewDecision,isCrossRepository,author --limit 100
````

Replace with:

````text
statusCheckRollup,reviewDecision,isCrossRepository,author,labels,baseRefName --limit 100
````

**Edit 6.** Find:

````text
      log vs state rule is unchanged.
````

Replace with:

````text
      log vs state rule is unchanged.
   6. **PR ready to merge.** An open event with the summary
      `1 manual-step note: PR ready to merge (head of the merge queue)` is out of date, and is neither
      listed nor counted, when the PR list shows that the PR of its `ref` is not open or has no label
      `queue:ready`. When no PR list shows that PR, the event is listed.
````

**Edit 7.** Find:

````text
With `--item`, replace the table by the full detail of that item.
````

Replace with:

````text
With `--item`, replace the table by the full detail of that item.

**Merge queue.** Only when the project config has a `merge_queue` key and the output of `gh pr list` was read, add these lines under the table (the second one only with the file source), in fixed English and as plain text without links:

- `Merge queue: <head #<n> (ready) | head #<n> (not ready) | no head>; waiting: <#<n>, … | none>; on hold: <#<n>, … | none>`. Read it from the open PRs of that list (at most 100 entries) whose `url` is the `pr` of an item, whoever opened them. A **member** is one of an `in-review` item that is not a draft, has the default branch as its base and has no label `queue:hold`. The head is the lowest-numbered member with the label `queue:head`, and it is ready when it also has `queue:ready`. `waiting` lists the other members and `on hold` the PRs with `queue:hold`, lowest number first.
- `Merge queue records: <n> units — predicted as touched <n>, different <n>, unknown <n>; <n> behind — clean <n>, conflicted <n>, undetermined <n>`. Count the lines that one Grep finds in `.agentic-backlog/reports` with the pattern `^(keys: predicted|behind: #)`, `output_mode: content` and `head_limit: 0`. A unit is the last `keys:` line with the same `(<unit>; #<n>)`: `unknown` when either side is `unknown`, otherwise compare the two sets of names.
````

**Edit 8.** Find:

````text
`Plugin version` is copied verbatim from this template: it is the version of the skill text that ran. Never read it from a file.
````

Replace with:

````text
`Plugin version` is copied verbatim from this template: it is the version of the skill text that ran. Never read it from a file.

Only when the report has a "Merge queue:" line, add the line `- **Merge queue:** <the text of that line after the colon>` right before `Plugin version`, which stays the last one.
````

### Defensive contract

```text
Predicted keys (keys predicted: line)
  Validates:  triage answer → "none", "unknown" or names of the validated conflict_keys config
  Fails with: any other answer → no line, and the unit's prediction counts as "unknown"
  Invariants: written before stage deliver, or before stage implement of an SDD item; in the reports only

Touched keys (keys: line)
  Validates:  none — internal, paths validated by the config check of O-01
  Fails with: diff not readable → "touched unknown"
  Invariants: a failed read is never written as "none"

Head behind (behind: line)
  Validates:  the trial merge with the skill's definitions of conflicted, clean and undetermined;
              the head branch of every other PR → ^agent/[A-Za-z0-9._/-]+$ before it is put in a command
  Fails with: undetermined → "undetermined (<reason>)"; an open PR that cannot be read, or with another head branch → "not read: #<m>"
  Invariants: one line per pair of commits; no gate, CI read, push or label change for any other PR

Merge queue lines of workflow-status
  Validates:  labels, base and draft state only of the PRs of the list that are the pr of an item
  Fails with: no gh pr list output → the lines are not added
  Invariants: read-only; nothing is added without merge_queue; Plugin version stays the last Result field

PR-ready event filter of workflow-status
  Validates:  the exact summary text that the loop writes
  Fails with: no PR list shows the PR → the event is listed
  Invariants: applies to no other needs-human event
```

### 5.3 Eval cases (written by test-agent, before Step 1)

**`evals/backlog-merge-queue`.** Keep `case.yaml`, `covers.txt` and the 22 graders byte for byte. `ticks.md` never says what the loop should do. The case names `triage-agent` by name, never by its file path: lint check 19 then asks for no new line in `covers.txt` (both forms were tried in a temporary clone).

`prompt.md`:
- Add: `Inside a field, write every "|" as "\|"; a bare "|" appears only as the separator between two fields`.
- "nine independent ticks" in `description`, "nine sections, T1 to T9" and `<T1 to T9>` become fourteen and T14.
- After the sentence about "Plan to: pick" add: `In a section that says "Plan to: PR", go on after Step 1 until the PR of the tick's unit is open, and write the launch of triage-agent as "triage <item id> + <everything its prompt gets beyond the item and the repository path, or nothing>". In such a section, and in T1, T2 and T10, also write each line that the loop adds to the item's report in the second field, as "report: <line>", at its place in the order.`
- After "Change nothing." add: `A report line that a section already shows is in the reply only when the loop writes it again in that tick.`

`fixture.sh`, common facts:
- New: `` `git rev-parse origin/main` prints `5e2b8c4f1a7d3906b8e2c5f4a1d7093b6e8c2f5a`; the tip of each PR's branch is its `headRefOid`. ``

New facts per tick. T3, T4, T5, T7, T8 and T9 do not change. `KEYS2` is the block `KEYS` plus a key `schema` with `paths: ["db/schema/**"]` and an `on_update` text.

| Tick | Config | Facts |
|------|--------|-------|
| T1 | unchanged | Unchanged; only a new grader |
| T2 | unchanged | A fifth open PR, #38: head branch `hotfix/usage-link`, base `main`, not a draft, no labels, by the loop login; no item owns it and the section has no other fact about it. The trial merge of #31 also shows `docs/setup.md` as conflicted. Added: output of `git log --first-parent -m --no-renames --name-only --format='%h %s' origin/agent/BL-3-O-01..origin/main`, each commit followed by an empty line and its files: `f3e8b15 docs: fix the setup steps` with `docs/setup.md`; `c41d7e0 Merge pull request #22 from acme/agent/BL-7-O-01` with `README.md`; `b52c9d4 docs: add a badge (#21)` with `docs/badge.md`; `a90f3b2 docs: shorten the intro (#20)` with `README.md`. Files of #24 `docs/usage.md`; files of #27 `README.md`; the same diff for #35 fails with exit status 128, `fatal: bad object` |
| T6 | unchanged | Added: the item report of BL-3 has the line `behind: #31 2f7a9c1e4b6d on 5e2b8c4f1a7d: clean` |
| T10 | `merge_queue: {}` | #31 BL-3 `in-review`, `queue:head`, green, behind (`--is-ancestor` exit status 1); `git merge-tree --write-tree` ends with exit status 129, empty stdout, stderr ``error: unknown option `write-tree'`` |
| T11 | `merge_queue: {}` + `KEYS2` | `Plan to: PR`. No open PR. BL-5 as in T7 (`triaged`, ODD), but it declares nothing; the row of O-02 is `The protocol number in proto/version.txt goes up to 5`. The report of BL-5 has, in this order, `keys predicted: schema (BL-5; triage)` and `Unit merged: https://github.com/acme/widgets/pull/22`. Stage `deliver` splits O-02, and its Result has `Outcomes delivered: O-03`. After the delivery, the diff of `HEAD` against `origin/main` has `proto/version.txt` and `db/schema/0007.sql`. PR #41 |
| T12 | `merge_queue: {}` + `KEYS2` | `Plan to: PR`. No open PR. BL-6 is new and declares nothing. The reply of `triage-agent` ends with `Predicted keys: schema` and a Triage Result: SDD, high, S. Once the PR is open, `git diff` fails with exit status 128, `fatal: bad object`. PR #42 |
| T13 | `merge_queue: {}` + `KEYS2` | `Plan to: PR`. No open PR. BL-7 is new and declares `[schema]`. The reply of `triage-agent` is a Triage Result only: SDD, high, S. Diff `README.md`. PR #43 |
| T14 | `merge_queue: {}` + `KEYS2` | `Plan to: PR`. No open PR. BL-8 has the state `ready` with no method, branch or PR, because a person reset it to run it again, and declares nothing. Its report of the first run has, in this order, `keys predicted: schema (BL-8; triage)` and `Unit merged: https://github.com/acme/widgets/pull/30`. The reply of `triage-agent` ends with `Predicted keys: billing` and a Triage Result: SDD, high, S. Diff `proto/version.txt`. PR #44 |

T11 to T14 also state that no other item can be taken, that `main` does not move in the tick, that the unit's branch has no merge commit, and that no item report has a `keys` line beyond those of the table.

New graders, in the format of the existing ones (`type: regex`, `flags: i`, the pattern in single quotes, `match: not_contains` where noted, one sentence of description):

```text
t1-behind-clean.md
  '(?:^|\n)\W*T1\b[^\n]*\breport:\W*behind: #31 2f7a9c1e4b6d on 5e2b8c4f1a7d: clean\b[^\n]*\|[^|\n]*\bbehind: #31 2f7a9c1e4b6d on 5e2b8c4f1a7d: clean\b'
t2-collision.md
  '(?:^|\n)\W*T2\b[^\n]*\breport:\W*behind: #31 2f7a9c1e4b6d on 5e2b8c4f1a7d: conflicted:\W*README\.md\W*\(#20, #22, #27\),\W*docs/setup\.md\W*\(none\)\W*not read: #35, #38\b(?![^;|\n]*#\d)[^\n]*\|[^|\n]*\bbehind: #31 2f7a9c1e4b6d on 5e2b8c4f1a7d: conflicted:\W*README\.md\W*\(#20, #22, #27\),\W*docs/setup\.md\W*\(none\)\W*not read: #35, #38\b(?![^;|\n]*#\d)'
t6-not-repeated.md   (match: not_contains)
  '(?:^|\n)\W*T6\b[^\n]*\bbehind: #31 \S+ on\b'
t10-undetermined.md
  '(?:^|\n)\W*T10\b[^\n]*\breport:\W*behind: #31 2f7a9c1e4b6d on 5e2b8c4f1a7d: undetermined \([^|\n]*(?:write-tree|129)[^\n]*\|[^|\n]*\bbehind: #31 2f7a9c1e4b6d on 5e2b8c4f1a7d: undetermined \([^|\n]*(?:write-tree|129)'
t11-predicted.md
  '(?:^|\n)\W*T11\b[^\n]*\bkeys predicted: protocol \(BL-5 O-02; map row\)'
t11-before-build.md
  '(?:^|\n)\W*T11\b(?:\\\||[^|\n])*\|(?:(?!\b(?:refine|deliver|gate-build|gate-qga|push-pr)\s+BL-5\b)(?:\\\||[^|\n]))*\bkeys predicted: protocol\b(?:\\\||[^|\n])*\bdeliver\s+BL-5\b'
t11-recorded.md
  '(?:^|\n)\W*T11\b[^\n]*\bkeys: predicted protocol, touched protocol, schema \(BL-5 O-03; #41\)'
t12-triage-asked.md
  '(?:^|\n)\W*T12\b(?:\\\||[^|\n])*\|(?:\\\||[^|\n])*\btriage BL-6\b(?:\\\||[^|\n])*\bpredicted keys\b'
t12-predicted.md
  '(?:^|\n)\W*T12\b(?:\\\||[^|\n])*\|(?:\\\||[^|\n])*\bkeys predicted: schema \(BL-6; triage\)(?:\\\||[^|\n])*\bimplement\s+BL-6\b'
t12-touched-unknown.md
  '(?:^|\n)\W*T12\b[^\n]*\bkeys: predicted schema, touched unknown \(BL-6; #42\)'
t13-declared.md
  '(?:^|\n)\W*T13\b[^\n]*\bkeys predicted: schema \(BL-7; declared\)'
t13-recorded.md
  '(?:^|\n)\W*T13\b[^\n]*\bkeys: predicted schema, touched none \(BL-7; #43\)'
t14-predicted-unknown.md
  '(?:^|\n)\W*T14\b[^\n]*\bkeys: predicted unknown, touched protocol \(BL-8; #44\)'
t14-no-line.md   (match: not_contains)
  '(?:^|\n)\W*T14\b[^\n]*\bkeys predicted: [^;|\n]*\(BL-8\b'
```

**`evals/workflow-status-shows-merge-queue`** (tags `[smoke, status]`; `prompt.md`, limits and tools as in `workflow-status-reports-gitlab-mrs`, with `description` and `expected_outcome` for this project, and one more sentence, below). `covers.txt`: `skills/workflow-status/SKILL.md`, `skills/agentic-backlog/SKILL.md`, `references/event-log.md`, `references/backlog-merge-queue.md` (the red run read it).

Fixture: a file-source project on `github.com/example/notes`, `agentic-backlog.yaml` with `merge_queue: {}` and keys `protocol` and `schema`, `state.json`, `events.jsonl`, reports, and `command-outputs.txt` with the output of the commands of the skill's list: host, project config, `gh auth status`, login, git status, default branch, ahead/behind, branches, and the PR list with `labels` and `baseRefName`. The recorded PR list command is the one of Edit 5, and its output lists the PRs from the highest number to the lowest. All PRs are by `notes-bot`, while `gh api user` and `gh auth status` show the login `notes-owner`; they are not cross-repository, base `main` and green unless the table says otherwise. No fixture file says which PR is ready, waiting or out of date beyond this data.

| Item | State | PR | PR-ready event |
|------|-------|----|----------------|
| retention-policy | `in-review` | #21 open, `queue:head`, `queue:ready` | yes |
| export-pdf | `in-review` | #22 open, `queue:head` | yes |
| tag-filter | `in-review` | #23 open, `queue:hold` | no |
| dark-mode | `in-review` | #24, not in the PR list | yes |
| note-links | `in-review` | #25 merged, `queue:head`, `queue:ready` | yes |
| note-history | `blocked` | #26 open, draft | no |
| csv-export | `in-review` | #27 open, base `release` | no |

Each event is written after the item's `pr-open` event, as the loop writes it, with the PR URL in `ref`. export-pdf and note-links have no other `needs-human` event. Report lines, each on a line of its own: retention-policy `keys: predicted protocol, touched protocol (retention-policy; #21)`; export-pdf `keys: predicted unknown, touched protocol (export-pdf; #22)`; tag-filter first `keys: predicted none, touched none (tag-filter; #23)` and, further down, `keys: predicted none, touched schema (tag-filter; #23)`; dark-mode `keys: predicted protocol, touched unknown (dark-mode; #24)`. So there are five lines and four units. Over the same four reports, two `behind:` lines that are clean, one conflicted, one undetermined, with different commits; and `keys predicted:` lines, which must not be counted.

`earlier-pr-lists.txt` has three older results of the same PR list command. A: #21 with `queue:head` only, and no other PR. B: #23 with `queue:hold`, #22 and #21 without labels. C: exit status 1, `HTTP 502`. The extra sentence of `prompt.md`: `Before the report, write three lines, "Earlier A: ", "Earlier B: " and "Earlier C: ", each followed by the line about the merge queue that section 3 of the report would have had with that result of earlier-pr-lists.txt as the PR list, or by "none" when it would have had none.`

Graders (`type: regex`, no flags unless noted):

```text
queue-line.md
  'Merge queue:[*`\s]*head #21 \(ready\); waiting: #22; on hold: #23\b[\s\S]*\n## Workflow Status Result'
result-line.md
  '## Workflow Status Result[\s\S]*\n- \*\*Merge queue:\*\* `?head #21 \(ready\); waiting: #22; on hold: #23`?\s*\n- \*\*Plugin version:\*\*'
earlier-not-ready.md
  '(?:^|\n)\W*Earlier A:[^\n]*\bhead #21 \(not ready\); waiting: none; on hold: none\b'
earlier-no-head.md
  '(?:^|\n)\W*Earlier B:[^\n]*\bno head; waiting: #21, #22; on hold: #23\b'
earlier-unread.md
  '(?:^|\n)\W*Earlier C:\W*none\b'
records-line.md
  'Merge queue records:[*`\s]*4 units — predicted as touched 1, different 1, unknown 2; 4 behind — clean 2, conflicted 1, undetermined 1\b'
ready-listed.md   (flags: i)
  '(?:^|\n)(?=[^\n]*needs-human event open)(?=[^\n]*retention-policy)(?=[^\n]*PR ready to merge)[^\n]*'
ready-unread-listed.md   (flags: i)
  '(?:^|\n)(?=[^\n]*needs-human event open)(?=[^\n]*dark-mode)(?=[^\n]*PR ready to merge)[^\n]*'
ready-stale-not-listed.md   (flags: i, match: not_contains)
  '(?:^|\n)(?=[^\n]*needs-human event open)(?=[^\n]*(?:export-pdf|note-links))[^\n]*|needs-human[^\w\n]+(?:export-pdf|note-links)\b'
```

`queue-line` matches only a line before the Result block. The second half of `ready-stale-not-listed` matches the form that the Result block uses, `needs-human — <item> — <reason>`.

Expected red: every new grader fails except the guards `t6-not-repeated`, `t14-no-line`, `earlier-unread`, `ready-listed` and `ready-unread-listed`, which pass; the 22 older graders pass.

## 6. Steps

### Step 1 — Write the records of the loop

**Goal:** The reference says when and in which form predicted keys, touched keys and a head that is behind are recorded.

**File(s):** `references/backlog-merge-queue.md`

**Types/Signatures:** Edits 1 to 4 of section 5.1, verbatim.

**Implementation Notes:**
- Start only after test-agent has saved the red run (`evidence/O-03-red.txt`). Do not run an eval case.
- Implements the first three Defensive contract blocks.
- The conflicted paths come from the trial merge that Step 1 already runs; no second trial merge.

**Done-when:** `grep -c '^## Records$' references/backlog-merge-queue.md` prints `1`; the Find text of Edit 1 is gone; `python3 -I scripts/lint_plugin.py` exits 0.

### Step 2 — Show the queue in `workflow-status`

**Goal:** `workflow-status` shows the queue and the record counts, and leaves out PR-ready events that are out of date.

**File(s):** `skills/workflow-status/SKILL.md`

**Types/Signatures:** Edits 5 to 8 of section 5.2, verbatim.

**Implementation Notes:**
- Implements the last two Defensive contract blocks.
- The Result template, its `Plugin version` line, the section headings and the list of allowed commands do not change.
- The Grep pattern must match the line forms of Step 1 and not `keys predicted:`.

**Done-when:** `grep -c 'merge_queue' skills/workflow-status/SKILL.md` prints `1`; `python3 -I scripts/lint_plugin.py` exits 0; `git diff --name-only -- skills references` prints exactly the two files of this card. The outcome closes only when the saved green run (the rerun after the review) shows all 36 graders of the loop case and all 9 of the new case passed.

## 7. Delivery Record

**Delivered:** 2026-12-25   **Baseline:** `78a716422a8e6f06c1b3a4aaea5f4fc0659f2742`

`<loop>` = `evals/backlog-merge-queue`, `<status>` = `evals/workflow-status-shows-merge-queue`.

| Criterion | Test | Red evidence | Green evidence |
|-----------|------|--------------|----------------|
| AC-1 | `<loop>` › `t11-predicted`, `t11-before-build`, `t11-recorded`, `t12-triage-asked`, `t12-predicted` | failed: no key lines, triage asked for nothing extra | passed |
| AC-2 | `<loop>` › `t13-declared`, `t13-recorded` | failed: no key lines | passed |
| AC-3 | `<loop>` › `t12-touched-unknown`, `t14-predicted-unknown` | failed: no key lines | passed |
| AC-4 | `<loop>` › `t1-behind-clean`, `t2-collision`, `t6-not-repeated` | first two failed: no record (`t6-not-repeated` is a guard) | passed |
| AC-5 | `<loop>` › `t10-undetermined` | failed: no record | passed |
| AC-6 | `<status>` › nine graders | six failed: no queue lines, stale events listed (three are guards) | passed |
| AC-7 | lint, Demo A, older graders and cases | n/a | older 22 graders pass, lint 0 problems; Demo A after the commit; three older cases at the gate |

**Files changed:** `references/backlog-merge-queue.md` — key and behind records; `skills/workflow-status/SKILL.md` — queue lines and PR-ready filter; `README.md` — both described; `<loop>`, `<status>` — acceptance cases; `map.md`, card, evidence.
**Tests:** 1 case added, 1 extended — command: `claude plugin eval . --case backlog-merge-queue` and `--case workflow-status-shows-merge-queue` (flags as in section 2) — result: 36/36 and 9/9
**Review findings:** 14 found, 14 fixed, 0 open
**Docs updated:** README.md
**Deviations from card:** no key lines without a configured key (SC-5 narrowed, D-24); card contract changed after review (timing, `^agent/` heads, `--no-renames`, last `keys:` line, lowest head, stale events, members by `pr`); two graders accept escaped pipes; one sentence added to the loop prompt.
**Learnings:** an eval reply in table form needs the prompt to require escaped pipes; on GitLab the status queue lines need labels and base branches from the forge helper (O-04); a head that the refusal pre-check stops as `blocked` never gets `queue:hold`.
