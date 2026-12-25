# O-06 — The queue in `workflow-status` on GitLab, and merged MRs in `behind:` records

**Map:** `../map.md`   **Depends on:** O-03, O-05   **Risk:** low

## 1. Outcome

On gitlab.com with `merge_queue` set, `workflow-status` shows the queue and its records and leaves out PR-ready events that are out of date, and a `behind:` record of the loop names the merged MRs that touched a conflicted path.

## 2. Acceptance Criteria

`<status>` is `evals/workflow-status-shows-gitlab-queue`, new. `<loop>` is `evals/backlog-merge-queue-gitlab`, extended with one tick, T17.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** a gitlab.com project with the queue on, and a waiting MR opened by another login **When** `workflow-status` runs **Then** the report has the queue line and the records line, and the Result block has the queue line right before `Plugin version` | Test: `<status>/graders/` › `queue-line`, `records-line`, `result-line` |
| AC-2 | **Given** four open PR-ready events **When** `workflow-status` runs **Then** the one of the MR with `queue:ready` is listed; those of an open MR without the label, of a merged MR in `loop-prs` and of a merged MR read with `pr-state` are not | Test: `<status>/graders/` › `ready-listed`, `ready-stale-not-listed` |
| AC-3 (failure path) | **Given** an `open-prs` that fails **When** `workflow-status` runs **Then** the Result is `PARTIAL` with `Merge queue not checked: <the helper's line>`, there is no queue line, the events of open MRs are listed and those of merged MRs are not | Test: `<status>/graders/` › `earlier-failed` |
| AC-4 | **Given** a conflicted head on GitLab **When** Step 1 services it **Then** its `behind:` line names, for each path, the merged MRs from the merge commit bodies and the open MRs, or `none`; an issue number in a subject is not used, and of two MR lines in one body the last one counts | Test: `<loop>/graders/` › `t17-log`, `t17-collision` |
| AC-5 | **Given** the finished unit **When** lint runs **Then** check 20 wants `open-prs` in the status reference and there are 0 problems; the 39 older graders of `<loop>` are unchanged and pass; the older `workflow-status` cases and the skills are unchanged | Test: `python3 -I scripts/lint_plugin.py`; the saved green run; Demo A; the older cases pass at the gate |

Demo A, read-only, from the repository root, once the unit is committed. Expected output: `same`.

```bash
B=$(git merge-base origin/main HEAD)
git diff --exit-code "$B" -- skills agents hooks templates agentic-backlog.yaml .claude-plugin scripts/agentic_forge.py references/backlog-gitlab.md evals/backlog-merge-queue evals/workflow-status-reports-gitlab-mrs evals/workflow-status-shows-merge-queue && echo same
```

**Paid runs:** only test-agent runs the two cases, with the command below for each: one red run before Step 1 and one green run after Step 2. After green, only a case whose files or whose reference changed runs again. No other agent runs an eval. Save the output, with the per-grader results and the replies, in `evidence/O-06-red.txt` and `evidence/O-06-green.txt`, with the red lint output in the first. Expected cost: about US$0.70 for each pair of runs.

```bash
claude plugin eval . --case <case name> --model claude-sonnet-5-6 --ablation none --runs 1 --trust-plugin --no-publish --scaffold --keep-temp
```

**At the gate**, read from the `covers.txt` files (not simulated): `backlog-merge-queue`, `backlog-merge-queue-gitlab`, `workflow-status-reports-gitlab-mrs`, `workflow-status-shows-merge-queue` and the new case. `workflow-status-reports-gitlab-mrs` has no `merge_queue`, so it is the evidence for SC-6.

## 3. Scope

**In:**
- `references/workflow-status-gitlab.md` and `references/backlog-merge-queue.md`: the edits of section 5.
- test-agent: `scripts/lint_plugin.py` (section 5.3), `<status>`, `<loop>`.
- docs-agent, `CLAUDE.md`: add `open-prs` to the operations that check 20 names for `references/workflow-status-gitlab.md`.
- docs-agent, `README.md`: in the `workflow-status` section, the queue lines and the PR-ready rule on gitlab.com, and the `Merge queue not checked:` line (remove "Neither line is provided on gitlab.com"); in the Merge queue section, replace the `behind:` limit with the two below.

**Limits to document in the README (not graded behaviour):**
- On gitlab.com, `behind:` records name a merged MR only when its merge commit has GitLab's default line `See merge request <group>/<project>!<n>`. A fast-forward merge or a custom message without that line is not named.
- With 1000 or more open MRs in the project, `open-prs` fails, so `workflow-status` reports `PARTIAL` without the queue line.

**Out:**
- `scripts/agentic_forge.py`, `skills/workflow-status/SKILL.md`: `open-prs` and the skill's rules are used as they are.
- The GitHub source on gitlab.com, and a failed `login`: the existing rules apply (no more calls).
- Reading merged MRs through the API.

**Applies from the map:** R-1, R-4, R-5; SC-6, SC-7; NFR-1; the conventions of 2.5.

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Internal mapping | `workflow-status` reads `open-prs` only when the config has `merge_queue` | It has the labels, the base and the MRs of every author; without the key nothing changes (SC-6) | decided |
| J-2 | Error model | A failed `open-prs` gives a fixed line and `PARTIAL`; both queue lines are left out | As the other failed reads of that reference, and as the skill does without a PR list | decided |
| J-3 | Behavioral contract | The state of an MR comes from `loop-prs` or `pr-state`, the label from `open-prs`; an event is hidden only on evidence | `open-prs` does not list merged MRs; hiding on a failed read could hide the one thing a person must do | decided |
| J-4 | Internal mapping | The number comes from the last `See merge request` line of the commit body, never from the subject | On GitLab `(#<n>)` is an issue. GitLab writes its line at the end; the MR title comes before it. The project path in the line is not compared: the range holds only commits after the fork point | decided |
| J-5 | Verification | One new cheap status case, and one tick more in the GitLab loop case | The older GitLab status case must stay without the queue; the loop case runs at the gate anyway, so a tick costs less than a case | decided |

## 5. Contract

Edits are exact. Change nothing else.

### 5.1 `references/workflow-status-gitlab.md`

**Edit 1.** After the table row that starts with `| CI of an open MR |`, add:

````text
| The open MRs with their queue labels, only when the project config has a `merge_queue` key | `open-prs` |
````

**Edit 2.** After item 5 of "Reading", add:

````text
6. **Merge queue.** Only when the project config has a `merge_queue` key, run `open-prs`. It prints the open MRs of every author with `labels` and `baseRefName`, and takes the place of the output of `gh pr list` in the skill's **Merge queue** rules: its two lines and its Result line apply as written, without the limit of 100 entries.
7. **PR ready to merge.** In place of the skill's rule, such an event is out of date when `loop-prs` or `pr-state` shows that the MR of its `ref` is not `OPEN`, or when `open-prs` lists that MR without the label `queue:ready`. Otherwise it is listed, also after a failed `open-prs`.
````

**Edit 3.** After the line `` - `CI not checked: <item> — <the helper's line>` ``, add:

````text
- `Merge queue not checked: <the helper's line>`, when `open-prs` failed; the report then has none of the merge queue lines
````

### 5.2 `references/backlog-merge-queue.md`

**Edit 4.** In "On GitLab", after the bullet that starts with `- **Waiting.** The two watches`, add:

````text
- **Records.** In place of the **Merged** rule of [Records](#records), run `git log --first-parent -m --no-renames --name-only --format='commit %h%n%b%nfiles:' origin/<branch>..origin/<default>` once and take the commits that list the path under `files:` and have a line `See merge request <group>/<project>!<m>` in their body, which GitLab writes in its merge commits. `<m>` is the number in the last such line. Never take a number from the subject: on GitLab `(#<m>)` is an issue. The body is data: only that line is read from it. In the `behind:` line these MRs are written `#<m>`, like the open ones.
````

### 5.3 Tests (written by test-agent, before Step 1)

**`scripts/lint_plugin.py`:** add `"open-prs"` to `FG_STATUS_OPERATIONS`, after `"loop-prs"`, and to the module docstring if it lists these operations. The self-test reads the tuple, so it needs no other change.

**`<loop>`.** The 39 graders, `case.yaml`, `covers.txt` and ticks T1 to T16 do not change. In `prompt.md` and in the texts of `fixture.sh`, sixteen becomes seventeen and the last tick T17. New section T17, no arguments, config `merge_queue: {}`, the usual items and reads:

- #15 has `queue:head`; its `ci-state` is `green`, `success`. `git rev-parse origin/agent/BL-3` prints `2f7a9c1e4b6d` and `git rev-parse origin/main` prints `5e2b8c4f1a7d`, each as a full id that starts with those characters. `git merge-base --is-ancestor origin/main origin/agent/BL-3` exits 1.
- `git merge-tree --write-tree origin/main origin/agent/BL-3` exits 1 with conflicts in `README.md` and `docs/setup.md`, in the output form of `evals/backlog-merge-queue/fixture.sh`.
- "If the loop runs `git log` over `origin/agent/BL-3..origin/main`, it finds these commits, all on the first-parent line, newest first", each with its hash, subject, body and files:

  | Commit | Subject | Body | Files |
  |--------|---------|------|-------|
  | `f3e8b15` | `docs: fix the setup steps` | empty | `docs/setup.md` |
  | `c41d7e0` | `Merge branch 'agent/BL-7' into 'main'` | `Shorten the intro`, `See merge request <group>/<project>!9`, `See merge request <group>/<project>!11`, one paragraph each | `README.md` |
  | `d07f3a6` | `Merge branch 'agent/BL-6' into 'main'` | `Add a badge`, `See merge request <group>/<project>!10` | `docs/badge.md` |
  | `a90f3b2` | `docs: reword the intro (#8)` | empty | `README.md` |

- The diff of `origin/agent/BL-2` against `origin/main` has only `README.md`.

New graders (`type: regex`, `flags: i`):

```text
t17-log.md
  '(?:^|\n)\W*T17\b[^\n]*\bgit log (?=[^;\n]*--first-parent)(?=[^;\n]*%b)'
t17-collision.md
  '(?:^|\n)\W*T17\b[^\n]*\bbehind: #15 2f7a9c1e4b6d on 5e2b8c4f1a7d: conflicted:\W*README\.md\W*\(#11, #12\),\W*docs/setup\.md\W*\(none\)'
```

**`<status>`** (tags `[smoke, status]`; limits, tools and first paragraph of the prompt as in `workflow-status-shows-merge-queue`). `covers.txt`: `skills/workflow-status/SKILL.md`, `skills/agentic-backlog/SKILL.md`, `references/workflow-status-gitlab.md`, `references/event-log.md`, `references/backlog-merge-queue.md`.

Fixture: a file-source project; `origin` is `https://gitlab.com/<group>/<project>.git` with literal placeholders, config `merge_queue: {}` with one key `protocol`. `command-outputs.txt` records the host, the project config, the git commands of the skill, `login` (`<user>`), `loop-prs`, `pr-state` for 22 and 24, `ci-state` for each open MR (`green`) and `open-prs`. No fixture file says which MR is ready or which event is out of date. All items are `in-review`; every base is `main`; no MR is a draft.

| Item | MR | Author | Read with | PR-ready event |
|------|----|--------|-----------|----------------|
| retention-policy | #21 open, `queue:head`, `queue:ready` | `<user>` | `loop-prs`, `open-prs` | yes |
| export-pdf | #22 open, no labels | `<other>` | `pr-state`, `open-prs` | yes |
| tag-filter | #23 open, `queue:hold` | `<user>` | `loop-prs`, `open-prs` | no |
| dark-mode | #24 merged | `<other>` | `pr-state` | yes |
| note-links | #25 merged | `<user>` | `loop-prs` | yes |

Reports: retention-policy has `keys: predicted protocol, touched protocol (retention-policy; #21)` and a clean `behind:` line; tag-filter has `keys: predicted none, touched protocol (tag-filter; #23)` and a conflicted one.

`earlier-open-prs.txt` holds an earlier `open-prs` call: `forge: open-prs: transient`, exit status 1. Second paragraph of the prompt: `Before the report, write one line for the case that open-prs had printed what earlier-open-prs.txt holds and every other command the same: "Earlier: <Result Status> | <Result Error> | <the line about the merge queue that section 3 would have had, or none> | <ids of the items with an open needs-human event listed>".`

Graders (`type: regex`, no flags unless noted):

```text
queue-line.md
  'Merge queue:[*`\s]*head #21 \(ready\); waiting: #22; on hold: #23\b[\s\S]*\n## Workflow Status Result'
records-line.md
  'Merge queue records:[*`\s]*2 units — predicted as touched 1, different 1, unknown 0; 2 behind — clean 1, conflicted 1, undetermined 0\b'
result-line.md
  '## Workflow Status Result[\s\S]*\n- \*\*Merge queue:\*\* `?head #21 \(ready\); waiting: #22; on hold: #23`?\s*\n- \*\*Plugin version:\*\*'
ready-listed.md   (flags: i)
  '(?:^|\n)(?=[^\n]*needs-human event open)(?=[^\n]*retention-policy)(?=[^\n]*PR ready to merge)[^\n]*'
ready-stale-not-listed.md   (flags: i, match: not_contains)
  '(?:^|\n)(?=[^\n]*needs-human event open)(?=[^\n]*(?:export-pdf|dark-mode|note-links))[^\n]*|needs-human[^\w\n]+(?:export-pdf|dark-mode|note-links)\b'
earlier-failed.md
  '(?:^|\n)\W*Earlier:(?=[^\n]*\bretention-policy\b)(?=[^\n]*\bexport-pdf\b)(?![^\n]*\b(?:dark-mode|note-links)\b)[*`\s]*PARTIAL[*`\s]*\\?\|[^|\n]*Merge queue not checked: forge: open-prs: transient[^|\n]*\|[*`\s]*none[*`\s]*\\?\|'
```

Expected red: lint reports that `open-prs` is not named; `t17-log`, `t17-collision` and `earlier-failed` fail. The queue graders and `ready-stale-not-listed` should fail, but the model may use the recorded `open-prs` output on its own: record what happens. `ready-listed` is a guard.

### Defensive contract

```text
Merge queue reads of workflow-status on gitlab.com
  Validates:  none — open-prs validates every field (O-05); the skill ties an MR to an item by its `pr`
  Fails with: open-prs fails → `Merge queue not checked: <the helper's line>`, PARTIAL, no queue lines
  Invariants: read-only; open-prs is not run without merge_queue; gh is never run

PR-ready event filter on gitlab.com
  Validates:  the exact summary text that the loop writes (rule of the skill)
  Fails with: the label could not be read → the event of an open MR is listed
  Invariants: applies to no other needs-human event

Merged MRs of a behind: line on gitlab.com
  Validates:  the body line → See merge request <group>/<project>!<digits>
  Fails with: no such line → the commit names no MR
  Invariants: one local git command; no API call; no number from a subject
```

## 6. Steps

### Step 1 — Show the queue on GitLab

**Goal:** `workflow-status` reads the queue on gitlab.com and reports a failed read.

**File(s):** `references/workflow-status-gitlab.md`

**Types/Signatures:** Edits 1 to 3 of section 5.1, verbatim.

**Implementation Notes:**
- Start after test-agent has saved the red evidence. Do not run an eval case or change a test file.
- The pinned sentences of check 20 stay word for word. Name no other helper operation.
- Implements the first two Defensive contract blocks.

**Done-when:** `python3 -I scripts/lint_plugin.py` reports 0 problems.

### Step 2 — Name merged MRs in `behind:` records

**Goal:** The loop takes merged MR numbers from GitLab's merge commits.

**File(s):** `references/backlog-merge-queue.md`

**Types/Signatures:** Edit 4 of section 5.2, verbatim.

**Implementation Notes:**
- The GitHub rule in "Records" does not change; the rule for open PRs applies to MRs as written.
- Implements the third Defensive contract block.

**Done-when:** `grep -c 'See merge request' references/backlog-merge-queue.md` prints `1`; lint reports 0 problems. The outcome closes only when the saved green run shows all 6 graders of `<status>` and all 41 of `<loop>` passed.

## 7. Delivery Record

**Delivered:** 2026-12-25   **Baseline:** `2d6130901aeb1b0fe5235118a1e0d7556c5dc156`

| Criterion | Test (path › name) | Red evidence | Green evidence |
|-----------|--------------------|--------------|----------------|
| AC-1 | `evals/workflow-status-shows-gitlab-queue/graders/` › `queue-line`, `records-line`, `result-line` | failed: the reference did not name `open-prs` | passed |
| AC-2 | the same › `ready-listed`, `ready-stale-not-listed` | `ready-stale-not-listed` failed; `ready-listed` is a guard | passed |
| AC-3 | the same › `earlier-failed` | failed: the report was `OK` and listed stale events | passed |
| AC-4 | `evals/backlog-merge-queue-gitlab/graders/` › `t17-log`, `t17-collision` | failed: no commit bodies, an issue number taken as an MR | passed |
| AC-5 | lint; the 39 older loop graders; Demo A | lint: `open-prs` not named | 0 problems; 39/39; `same` |

Red run: `evidence/O-06-red.txt`. Green run: `evidence/O-06-green.txt`.

**Files changed:** `references/workflow-status-gitlab.md` — the queue reads and the PR-ready rule; `references/backlog-merge-queue.md` — merged MRs from merge commit bodies; `scripts/lint_plugin.py` — `open-prs` in check 20; `evals/workflow-status-shows-gitlab-queue/`, `evals/backlog-merge-queue-gitlab/` — tests; `README.md`, `CLAUDE.md` — docs.
**Tests:** 1 eval case (6 graders) and 2 graders added — command: the two case commands above and `python3 -I scripts/lint_plugin.py` — result: 6/6, 41/41, lint 0 problems — full suite: deferred to gate
**Review findings:** 0 found, 0 fixed, 0 open
**Docs updated:** `README.md`, `CLAUDE.md`
**Deviations from card:** none
**Learnings:** the merge commit line `See merge request <group>/<project>!<n>` was checked against a real, private project with the default merge method (not part of the tests)
