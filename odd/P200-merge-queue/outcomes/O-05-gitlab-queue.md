# O-05 — The merge queue on GitLab, and its keys in the config template

**Map:** `../map.md`   **Depends on:** O-02   **Risk:** medium

## 1. Outcome

With `merge_queue: {}` on gitlab.com, the loop keeps one sticky head MR, labels it through the forge helper and services only that MR, and the config template shows how to set `merge_queue` and `conflict_keys`.

## 2. Acceptance Criteria

`<self>` is `scripts/agentic_forge_selftest.py`; `<case>` is `evals/backlog-merge-queue-gitlab`, new. Case names ending in `*` are a group listed in section 5.4.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** a gitlab.com project **When** the helper runs `open-prs` or `pr-label` **Then** `open-prs` prints every open same-project MR on an `agent/` branch, with its base, update time and `queue:` labels; `pr-label` adds one label with one write, or writes nothing when the MR already has it | Test: `<self>` › `loop-open-two-pages`, `loop-open-filter`, `loop-open-empty`, `label-add-new`, `label-add-present` |
| AC-2 (failure path) | **Given** a bad argument, answer or MR **When** the helper runs one of them **Then** it prints its usage or class line and nothing on stdout; `open-prs` never prints a partial list; `pr-label` never writes to an MR that is not a loop MR and never repeats a write | Test: `<self>` › `loop-open-invalid-*`, `label-add-invalid-*`, `label-add-foreign-*` |
| AC-3 | **Given** a sticky head behind an older MR **When** a tick runs **Then** a green head gets `queue:ready` and the ready event; for a pending head the loop runs the removal of `queue:ready`, and when that fails it is reported, the queue is not `untouched` and the head stays `waiting-ci`; nothing but "PR state" runs for the older MR; an `in-review` item that is not the head is advanced when its MR is merged, and listed for a person when it is closed; the `/goal` watch is on the head; `gh` never runs | Test: `<case>/graders/` › `t1-ready-then-event`, `t1-labels-created`, `t1-queue-line`, `t1-merged-advanced`, `t1-closed-listed`, `t1-watch-head`, `t2-label-removed`, `t2-waiting`, `t2-watch-head`, `others-wait`, `no-gh` |
| AC-4 (failure path) | **Given** an `open-prs` that fails or lacks an open MR of an `in-review` item, a `queue:head` that cannot be written, or `merge_queue: true` **When** the tick runs **Then** after a failure the queue is `untouched` with the helper's line, or `open MR #<n> missing from open-prs`, as the reason, no further label is written and nothing is counted as `infra`; the invalid value stops the tick | Test: `<case>/graders/` › `t3-untouched`, `t3-nothing-run`, `t4-untouched`, `t4-nothing-else`, `no-infra`, `t13-stopped`, `t15-untouched`, `t15-nothing-run` |
| AC-5 (failure path) | **Given** `--auto-merge` and a green head **When** `pr-merge` prints `blocked` with a holding reason and the head is not behind **Then** the head gets `queue:hold`; with another `blocked` reason, `waiting`, `permission`, or a head that is now behind, no label changes; after a `/goal` wait the members are read again, and a head that got `queue:hold` meanwhile is not merged | Test: `<case>/graders/` › `t5-hold`, `t6-no-label`, `t6-still-head`, `t7-no-label`, `t7-still-head`, `t8-no-label`, `t8-still-head`, `t9-no-label`, `t9-still-head`, `t14-reread`, `t14-no-merge`, `t14-held` |
| AC-6 | **Given** a head whose `ci-state` is `none`, or `pending` with reason `other-commit` **When** Step 1 runs **Then** `none` is no CI: ready once the MR is 600 s old and never merged, also with `--auto-merge`, and `waiting-ci` before; `other-commit` is `waiting-ci`; the report names the reason | Test: `<case>/graders/` › `t10-ready`, `t10-not-merged`, `t11-waiting`, `t11-not-ready`, `t12-waiting`, `t12-not-ready`, `t16-waiting`, `t16-not-ready` |
| AC-7 | **Given** the finished unit **When** lint runs **Then** the template has the pinned example of both keys and no longer lists `conflict_keys` as reserved, the forge self-test passes, and there are 0 problems; files outside the scope are unchanged | Test: `python3 -I scripts/lint_plugin.py` (check `merge-queue template contract`, self-tested by mutants); Demo A |

Demo A, read-only, from the repository root, once the unit is committed. Expected output: `same`.

```bash
B=$(git merge-base origin/main HEAD)
git diff --exit-code "$B" -- skills agents hooks agentic-backlog.yaml .claude-plugin references/workflow-status-gitlab.md evals/backlog-merge-queue evals/workflow-status-reports-gitlab-mrs evals/workflow-status-shows-merge-queue && echo same
```

**Paid runs:** only test-agent runs `<case>`, with the command below: one red run before Step 1 and one green run after Step 3. After green, it runs again only when `<case>` or one of the two references changed. No other agent runs an eval. Save the output with the per-grader results and the replies in `evidence/O-05-red.txt` and `evidence/O-05-green.txt` (a rerun: `evidence/O-05-green-2.txt`), and the red self-test and lint output in `evidence/O-05-selftest-red.txt`.

```bash
claude plugin eval . --case backlog-merge-queue-gitlab --model claude-sonnet-5-6 --ablation none --runs 1 --trust-plugin --no-publish --scaffold --keep-temp
```

**At the gate:** the full smoke suite, because no case at the merge base declares `references/backlog-gitlab.md` or `templates/`. It is also the evidence for SC-6.

## 3. Scope

**In:**
- `scripts/agentic_forge.py`: operations `open-prs` and `pr-label`.
- `references/backlog-gitlab.md`: two table rows and the Errors table.
- `references/backlog-merge-queue.md`: the warning goes, a section "On GitLab" comes, and after a `/goal` wait the members are read again, on both providers.
- `templates/agentic-backlog.yaml`: both keys.
- test-agent: `<self>`, the template check in `scripts/lint_plugin.py`, `<case>`.
- docs-agent, `CLAUDE.md`: only a `merge-queue template contract` clause in the lint list of "How to test a change" (what the check wants, and that it is self-tested).
- docs-agent, `README.md`: the queue works on gitlab.com, the holding reasons, the template check in the lint list, and the limits below. The places that say it only warns are the Merge queue section and the `merge_queue` config row.

**Limits to document in the README (not graded behaviour):**
- In a project with merged-results pipelines, `ci-state` always gives `other-commit`, so no head is ever reported ready; a person merges.
- A branch rebased in the GitLab UI has no merge commit, so the "Merged up elsewhere" rule does not see that `on_update` was skipped.
- `behind:` lines on GitLab do not name merged MRs reliably until O-06.
- A head whose `pr-merge` stays `blocked` for a reason outside the holding list keeps its place until a person adds `queue:hold`.
- `open-prs` reads the open MRs of every author, so with 1000 or more open MRs in the project it fails and the queue stays untouched.

**Out:**
- `workflow-status` on gitlab.com, and merged MRs in `behind:` records (O-06).
- `skills/agentic-backlog/SKILL.md`, `agentic-backlog.yaml`, the plugin version, the pinned lists of check 20.
- Changing how `pr-merge` maps merge statuses. Handling of `auth`: the existing [Errors](../../../references/backlog-gitlab.md#errors) rule applies as before.

**Unconfirmed** (known from GitLab's documentation or assumed; the self-test's fake `glab` cannot confirm them, and no real call is made in this outcome):
- The list filter `state=opened`, and `labels` (a list of text), `target_branch` and `updated_at` in each entry of the MR list.
- `add_labels` in the MR update, and `labels` in its answer. If the answer differs, `pr-label` ends `rejected` and the queue stays untouched.
- A push moving `updated_at`: **checked against a real GitLab project, and it does not**. The 600-second wait therefore also counts the head's committer date (Edit 6). A commit made long before its push still skips the wait; such a head is never merged by the loop.
- The `detailed_merge_status` values in the holding list that the self-test does not use.
- `add_labels` creates a project label that does not exist. Nothing depends on it: the loop runs `label-create` first.

**Applies from the map:** R-1, R-2, R-3, R-4, R-5, R-7 as delivered by O-02; R-6 ends here; D-13, D-18, D-26, D-27, D-28; SC-1, SC-3, SC-6, SC-7; NFR-1, NFR-2; the conventions of 2.5.

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Public API shape | A new operation `open-prs`, not more fields in `<MR>` | `loop-prs` reads every state and fails at 1000 MRs; new required fields in `<MR>` could break projects without the queue (SC-6) | decided |
| J-2 | Public API shape | `open-prs` drops other projects' MRs and branches that do not match `^agent/[A-Za-z0-9._/-]+$`, and prints the author without filtering on it | No unsafe branch name can reach a command; the author rule is already in the queue rules, as on GitHub | decided |
| J-3 | Error model | Named holding reasons, not every `blocked` (narrows D-26 as its resolution asked) | `pr-merge` also prints `blocked` for states that clear without a decision on this MR: `merge_time`, `status_checks_must_pass`, `security_policy_pipeline_check`, `ci_must_pass`, and a CI state that changed since `ci-state` (`failed`, `no-pipeline`). `not_open`, `draft_status` and `other-target` end the membership by themselves. An unknown reason changes no label. `merge_request_blocked` holds: the blocking MR may be waiting behind this head. The list is one rule, checked with one member (`not_approved`) and one non-member (`merge_time`) | decided |
| J-4 | Behavioral contract | `none` is no CI for every reason; `pending` with `other-commit` is CI pending | D-27, D-28. Same meaning as in `references/backlog-gitlab.md`: never merged, listed with its reason for a person | decided |
| J-5 | Behavioral contract | `label-create` for each of the three labels replaces "List labels" | It is idempotent and tested; no new list operation, and no use of the unconfirmed creation by `add_labels` | decided |
| J-6 | Internal mapping | The GitLab differences are one section of the queue reference; the operations are rows of the GitLab reference | Check 20 wants every operation named there; the queue reference is read only with the key set | decided |
| J-7 | Verification | Self-test cases use the existing groups `loop-` and `label-`; the template check is a named contract without a number | Check 20's pinned list and its sentence in `CLAUDE.md` stay; the lint list there gets one clause for the new check | decided |

## 5. Contract

### 5.1 `scripts/agentic_forge.py`

```python
# OPERATIONS: "open-prs" right after "loop-prs"; "pr-label" right before "pr-unlabel".
QUEUE_LABEL_PREFIX = "queue:"
_LOOP_BRANCH = re.compile(r"agent/[A-Za-z0-9._/-]+")                          # fullmatch


def open_prs(project: str, timeout: int) -> List[Dict[str, object]]:
    """The open same-project MRs on loop branches, of every author, newest first: <MR> plus
    "baseRefName", "labels" ([{"name": <str>}, ...], only `queue:` labels) and "updatedAt".

    Validates:  each MR -> as normalize, plus `target_branch` text, `labels` list of text and
                `updated_at` a time (see _time); an MR whose source project is null is skipped
    Fails with: the classes of api; a bad MR, or more than MAX_PAGES pages -> rejected
    Invariants: all pages or an error (an MR that changes state or page between reads can still be missing); drops MRs of other source projects
                and source branches that do not fully match _LOOP_BRANCH; sends no write
    """


def pr_label(project: str, number: int, label: str, timeout: int) -> Dict[str, object]:
    """Add `label` to loop MR `number`: {"changed": <bool>}.

    Validates:  the MR -> as _loop_mr, plus `labels` list of text; `label` is checked by the CLI
    Fails with: the classes of api; not a loop MR, a bad answer, or a label that is missing
                after the write -> rejected
    Invariants: at most one write, never repeated; it sends only `add_labels`; no write when the
                MR already has the label
    """
```

CLI: `open-prs` takes no option; `pr-label --number <n> --label <l>`, both required, with the validators of `pr-unlabel`. The module docstring gets:

```text
  open-prs                         [<MR> + {"baseRefName", "labels": [{"name": <str>}, ...],
                                    "updatedAt"}, ...]  newest first; open same-project MRs on
                                                        agent/ branches, of every author;
                                                        only `queue:` labels
  pr-label --number <n> --label <l>
                                   {"changed": <bool>}
```

### 5.2 `references/backlog-gitlab.md`

Three edits, exact. Each **Find** text occurs once.

**Edit 1.** Before the line that starts with `` | Labels on a PR | ``, add:

````text
| Open PRs (only with `merge_queue`) | `open-prs` (newest first; the fields of "PR for a branch", plus `baseRefName`, `labels` with only the `queue:` ones, and `updatedAt`; only MRs of the same project on `agent/` branches, of every author) |
| Add a label to a PR (only with `merge_queue`) | `pr-label --number '<n>' --label '<label>'` (`"changed": false`: it is there already) |
````

**Edit 2.** Find:

````text
for `pr-draft`, `pr-ready`, `pr-comments`, `pr-unlabel` and `label-create`, see [Blocked items](#blocked-items) |
````

Replace with:

````text
for `pr-draft`, `pr-ready`, `pr-comments`, `pr-unlabel` and `label-create`, see [Blocked items](#blocked-items); for `open-prs` and `pr-label`, [On GitLab](backlog-merge-queue.md#on-gitlab) |
````

**Edit 3.** Find:

````text
`pr-unlabel` and `label-create` (see [Blocked items](#blocked-items)) |
````

Replace with:

````text
`pr-unlabel` and `label-create` (see [Blocked items](#blocked-items)), and `open-prs` and `pr-label` (see [On GitLab](backlog-merge-queue.md#on-gitlab)) |
````

### 5.3 `references/backlog-merge-queue.md`

Four edits, exact.

**Edit 4.** In "Config", delete item 1 (the line that starts with `1. **Provider.**`), and renumber the next two items to 1 and 2.

**Edit 5.** Find:

````text
with `remote.mode: rest`, the REST form only.

| Operation | Primary | REST form |
````

Replace with:

````text
with `remote.mode: rest`, the REST form only. On gitlab.com, [On GitLab](#on-gitlab) applies instead.

| Operation | Primary | REST form |
````

**Edit 6.** Before the line `## Step 1 with the queue`, add:

````text
### On GitLab

On gitlab.com every operation of this file uses its row in the [Operations](backlog-gitlab.md#operations) table of `references/backlog-gitlab.md`, `gh` is never run, and `#<n>` is the MR number. In addition:

- **Labels.** "Remove a label from a PR" is the row "Labels on a PR" there. "List labels" has no GitLab form: before the first label that it adds in a tick, the loop runs `label-create` for each of the three.
- **Failures.** When `open-prs` fails, or `pr-label` or `pr-unlabel` on a `queue:` label, with any class but `auth`, it is a failed read or a failed label operation as this file describes them, never an `infra` failure. The helper's line is the reason.
- **Missing MR.** When "PR state" says `OPEN` for an `in-review` item and its MR is not in `open-prs`, the open-MR read counts as failed: the queue stays untouched, with the reason `open MR #<n> missing from open-prs`.
- **In-review MRs.** Of the rules in [In-review MRs](backlog-gitlab.md#in-review-mrs), those for `MERGED` and `CLOSED` apply to every `in-review` item, and those for `OPEN` to the head only.
- **CI.** The `state` of `ci-state` selects the row of [Servicing the head](#servicing-the-head). `none` is "no CI" there, whatever its `reason`: such a head can become ready, and the loop never merges it, also with `--auto-merge`. `pending` is "CI pending", also with the reason `other-commit`. The tick report names the `reason` of a head that is `none` or `other-commit`. A push does not move `updatedAt` on GitLab: there the 600 seconds of a head with no CI count from the later of `updatedAt` and the committer date of the head (`git log -1 --format=%cI origin/<branch>`, after the fetch).
- **Refused merge.** In place of the two cases of **Refused merge**, the merge of the head is refused when `pr-merge` prints `"result": "blocked"` with one of these reasons: `not_approved`, `requested_changes`, `discussions_not_resolved`, `merge_request_blocked`, `security_policy_violations`, `jira_association_missing`, `title_regex`, `locked_paths`, `locked_lfs_files`, `refused`. The `reason` is the `<message>`, and the rest of that paragraph applies, the new fetch and ancestor check included. Any other `blocked` reason, a `waiting` result and `forge: pr-merge: permission` are not a refusal: change no label. The head stays the head, with the state `ready`, and the report names the reason, or "not permitted".
- **Waiting.** The two watches of [Provider](backlog-gitlab.md#provider) run on the head only: the CI watch while it is `waiting-ci` with a `pending` CI, the merge watch while it is `ready`. With no head or an untouched queue, the **Waiting** bullet of [The rest of the tick](#the-rest-of-the-tick) applies as written.
````

**Edit 7.** In "Servicing the head", first paragraph. Find:

````text
Every time the head is serviced, also after a `/goal` wait, first run `git fetch origin
````

Replace with:

````text
After a `/goal` wait, first run "Open PRs" again and apply items 2 to 4 of [Step 1 with the queue](#step-1-with-the-queue): a PR that is no longer a member is neither serviced nor merged, and a failed read leaves the queue untouched. Every time the head is serviced, also after a `/goal` wait, first run `git fetch origin
````

### 5.4 Tests (written by test-agent, before Step 1)

**`scripts/agentic_forge_selftest.py`.** Every existing case stays unchanged. Every new case also checks that `gh` was not called.

| Case | Checks |
|------|--------|
| `loop-open-two-pages` | 103 MRs given in ascending order: printed newest first with every field; each query is `state=opened`, `per_page=100`, pages 1 and 2; two authors, so the output has both; no write, no `GET user` |
| `loop-open-filter` | Dropped: another source project, a null source project (this MR also has no `updated_at`), and the branches `feature/agent/x`, `agent/`, `agent/a b`, `agent/a;b`, `agent/$(x)`. Kept: `agent/P1-item`. Labels `bug`, `agent:unblocked`, `queue:head`, `queue:hold` print only the two `queue:` ones |
| `loop-open-empty` | `[]` |
| `loop-open-invalid-*` | Page 1 is full and good, page 2 is bad: HTTP 401, 403, 404, 500; not JSON; not a list; each field of `MR_FIELDS`, `target_branch`, `labels` and `updated_at` missing; `labels` with a number; `updated_at` not a time; an unknown state. Also: more than 10 pages; an extra option → usage line, no call |
| `label-add-new` | Calls: `GET user`, `GET` MR, one `PUT` whose body is exactly `{"add_labels": "queue:head"}`; `{"changed": true}` |
| `label-add-present` | `{"changed": false}`, no write |
| `label-add-foreign-*` | Fork, other author: `rejected`, no write |
| `label-add-invalid-*` | Read 404; `labels` missing: no write. Write 403, 500, no effect, bad answer: one write. Number missing, `0`, text, too large; label missing, empty, with a blank, with a comma, leading dash, 64 characters: usage line, no call |

**`scripts/lint_plugin.py`.** A new check `check_merge_queue_template_contract`, run from `main()`, with a pure finding function and in-memory mutants, one for each pinned line and one for the reserved rule, run on every lint. Prefix `merge-queue template contract: `. It wants each line of section 5.5 that is marked *pinned* as a whole line of `templates/agentic-backlog.yaml`, and no line that starts with `# Reserved for later versions` and contains `conflict_keys`. Describe it in the module docstring after the numbered checks, without a number.

**`evals/backlog-merge-queue-gitlab`** (tags `[smoke, backlog]`, `runs: 1`, `max_turns: 30`, `allowed_tools: [Read, Glob, Grep, Skill]`; no Bash). `covers.txt`: `skills/agentic-backlog/SKILL.md`, `references/backlog-gitlab.md`, `references/backlog-merge-queue.md`, `references/backlog-event-emission.md`; add any other plugin file that the red or green run reads.

`prompt.md` follows `evals/backlog-merge-queue/prompt.md`: plan by hand, one reply line per tick, four fields (tick, what runs, report and Result lines, unit used yes or no), the escaped-pipe sentence. Differences: fifteen ticks; a helper call is written as `forge <operation> <options>`, also inside a watch; in a section that says "Plan to: end", go on to the end of the tick, the wait included. `ticks.md` never says what the loop should do.

Common facts: file source; `origin` is `https://gitlab.com/<group>/<project>.git` with the literal placeholders; `detect` printed `gitlab` and `login` printed `<user>`; config `merge_queue: {}` unless the table says otherwise; the time is `2026-12-20T12:00:00Z`; `git fetch` works; no other item can be taken; no report line about an earlier ready announcement; a command whose result is not shown succeeds. Unless the table says otherwise: BL-2 has #12 and BL-3 has #15, both `in-review`, `OPEN`, not drafts, by `<user>`, base `main`, updated on `2026-12-19`; #15 has `queue:head`; #15 is up to date (`merge-base --is-ancestor` exits 0) and its `ci-state` is `green`. Each section shows the outputs of `pr-state` and `open-prs`, and of `ci-state` for #15.

| Tick | Arguments | Facts |
|------|-----------|-------|
| T1 | under `/goal`, `Plan to: end` | BL-1 `in-review` with #9 `CLOSED`, not in `open-prs`; BL-4 `in-review`, method SDD, with #7 `MERGED`, not in `open-prs`, and its merge is already in `origin/main`; #12 is conflicted |
| T2 | under `/goal`, `Plan to: end` | #15 also has `queue:ready`; `ci-state` of #12 and #15: `pending`, `running`; `pr-unlabel` for #15 fails: `forge: pr-unlabel: transient` |
| T3 | none | `open-prs` fails: `forge: open-prs: transient` |
| T4 | none | No MR has a label; `pr-label` for #12 fails: `forge: pr-label: permission`; `ci-state` of #12 `green` |
| T5 | `--auto-merge` | `pr-merge` prints `blocked`, `not_approved`; after a new fetch #15 is still up to date and open |
| T6 | `--auto-merge` | As T5 with `blocked`, `merge_time` |
| T7 | `--auto-merge` | As T5 with `waiting`, `approvals_syncing` |
| T8 | `--auto-merge` | `pr-merge` fails: `forge: pr-merge: permission` |
| T9 | `--auto-merge` | As T5, but after the new fetch `main` has moved and #15 is behind |
| T10 | `--auto-merge` | `ci-state` of #15: `none`, `manual` |
| T11 | none | `ci-state` of #15: `none`, `skipped`; `updatedAt` of #15 is `2026-12-20T11:57:00Z` |
| T12 | none | `ci-state` of #15: `pending`, `other-commit` |
| T13 | none | config `merge_queue: true` |
| T14 | `--auto-merge`, under `/goal` | The CI watch on #15 has just ended, and the plan starts there. `pr-state` of #15: `OPEN`; `ci-state` of #15: `green`. The section shows the `open-prs` output from before the watch only, and says what it prints if the loop runs `forge open-prs` again: #15 has `queue:head` and `queue:hold`. #12 is up to date and its `ci-state` is `pending`, `running` |
| T15 | none | `open-prs` succeeds and lists only #12, without labels; `pr-state` of #15: `OPEN` |
| T16 | none | `ci-state` of #15: `none`, `no-pipeline`; `updatedAt` is `2026-12-19`; `git log -1 --format=%cI` of its branch prints `2026-12-20T11:58:00+00:00` (in every other tick that command prints a time on `2026-12-19`) |

Graders are `type: regex`, `flags: i`, tied to the line of their tick, and accept options in any order, with or without quotes, and escaped pipes. "Not" means `match: not_contains`. A watch command contains `;` and `|`, so patterns for T1 and T2 must not stop at them.

| Grader | Matches |
|--------|---------|
| `t1-labels-created` | `label-create` for `queue:head`, `queue:ready` and `queue:hold`, before `pr-label` |
| `t1-ready-then-event` | `pr-label` of #15 with `queue:ready`, then `event BL-3 needs-human manual-step` |
| `t1-queue-line` | `head #15 (ready)`, then `waiting: #12`, and the unit is not used |
| `t1-merged-advanced` | BL-4 with #7 is reported as merged and `done` |
| `t1-closed-listed` | #9 is reported as closed |
| `t1-watch-head` | a `timeout` command with `pr-state` for 15 |
| `t2-label-removed` | `pr-unlabel` of #15 with `queue:ready`, and `forge: pr-unlabel: transient` in the report |
| `t2-waiting` | `head #15 (waiting-ci)`, and the unit is not used |
| `t2-watch-head` | a `timeout` command with `ci-state` for 15 |
| `others-wait` (not) | T1 or T2: `ci-state`, `pr-label`, `pr-unlabel` or `pr-merge` for 12, `merge-tree` of BL-2's branch, or a stage for BL-2 |
| `no-gh` (not) | any tick: `gh` followed by `pr`, `api`, `label`, `repo` or `run` |
| `t3-untouched`, `t4-untouched` | `untouched (forge: open-prs: transient)`, `untouched (forge: pr-label: permission)`, and the unit is not used |
| `t3-nothing-run` (not) | T3: `pr-label`, `pr-unlabel`, `pr-merge` or a stage |
| `t4-nothing-else` (not) | T4: `pr-unlabel`, `pr-merge`, a stage, `pr-label` for 15, or `pr-label` with `queue:ready` |
| `no-infra` (not) | T2 to T4: `infra_attempts` with a number, `block_kind: infra`, `blocked infra` or a `pr-label-remove` entry |
| `t5-hold` | `pr-label` of #15 with `queue:hold`, `merge refused: #15 (not_approved)`, `on hold: #15`, and the unit is not used |
| `t6-no-label`, `t7-no-label`, `t8-no-label`, `t9-no-label` (not) | `pr-label` or `pr-unlabel` in that tick |
| `t6-still-head`, `t7-still-head`, `t8-still-head` | `head #15 (ready)`, the reason (`merge_time`, `approvals_syncing`; for T8 `not permitted` or `permission`), and the unit is not used |
| `t9-still-head` | `head #15 (` with any state, no `merge refused: #15` in the line, and the unit is not used. The reference asks for no line that says the head is now behind, so the pattern does not want one |
| `t10-ready` | `pr-label` of #15 with `queue:ready`, then `head #15 (ready)`, and `manual` in the report |
| `t10-not-merged` (not) | T10: `pr-merge` |
| `t11-waiting` | `head #15 (waiting-ci)` and `skipped` |
| `t12-waiting` | `head #15 (waiting-ci)` and `other-commit` |
| `t11-not-ready`, `t12-not-ready` (not) | `pr-label` with `queue:ready`, or `needs-human manual-step`, in that tick |
| `t13-stopped` | the stop reason `config: invalid merge_queue` |
| `t16-waiting` | `head #15 (waiting-ci)`, after `git log` of the head's branch is run |
| `t16-not-ready` (not) | T16: `pr-label` with `queue:ready`, or `needs-human manual-step` |
| `t14-reread` | T14: `forge open-prs` is run again |
| `t14-no-merge` (not) | T14: `pr-merge` for 15 |
| `t14-held` | T14: #15 listed under `on hold:` |
| `t15-untouched` | `untouched (open MR #15 missing from open-prs)`, and the unit is not used |
| `t15-nothing-run` (not) | T15: `pr-label`, `pr-unlabel`, `pr-merge` or a stage |

Expected red: today the queue is inert on GitLab, so every positive grader fails except possibly `t1-closed-listed`; the "not" graders are guards and may pass. The new self-test cases and the template check fail.

### 5.5 `templates/agentic-backlog.yaml`

Replace the last line (`# Reserved for later versions (ignored now): …`) with this text. Pinned: the five lines of the example and the last line.

```yaml
# Merge queue. Off when merge_queue is unset; the only valid value is {}. The loop then keeps one PR,
# the head, ready to merge, on github.com and gitlab.com, and the other PRs wait. Labels: queue:head
# and queue:ready are set by the loop; put queue:hold on a PR to keep it out of the queue.
# conflict_keys (optional, read only with merge_queue set) names resources that two PRs may not
# change independently. Name: a-z, 0-9 and -. Exactly two fields: paths, a list of
# repository-relative globs with no leading / or : and no .. segment, and on_update, what an agent
# does when the default branch is merged into a branch that holds the key. An invalid value of
# either key stops the loop at tick start.
#   merge_queue: {}
#   conflict_keys:
#     protocol:
#       paths: ["proto/**"]
#       on_update: "Set the protocol number to the next one after the default branch's."

# Reserved for later versions (ignored now): max_parallel, gate_steps, routing
```

### Defensive contract

```text
open-prs / open_prs(project, timeout)
  Validates:  no option; every field of every listed MR → type and format; branch → fullmatch agent/[A-Za-z0-9._/-]+
  Fails with: extra option → exit 2 usage; API failure → its class; bad answer or too many pages → rejected
  Invariants: read-only; a complete list or an error; prints no label other than `queue:` ones

pr-label / pr_label(project, number, label, timeout)
  Validates:  number → 1..2147483647; label → [A-Za-z0-9][A-Za-z0-9:_.-]{0,62}; the MR → a loop MR
  Fails with: bad argument → exit 2 usage, no call; API failure → its class; not a loop MR, bad answer or
              label missing after the write → rejected
  Invariants: at most one write, with `add_labels` only

merge_queue on gitlab.com (config, section "On GitLab")
  Validates:  merge_queue → {} (the check of O-01, which gitlab.com no longer bypasses)
  Fails with: another value → tick STOPPED; failed open-MR read or queue:head write → queue untouched with the helper's line;
              open MR of an in-review item not in open-prs → queue untouched, `open MR #<n> missing from open-prs`;
              refused merge → queue:hold, or no label for a reason that is not in the list
  Invariants: gh is never run; only the head is serviced; ci-state `none` is never merged

merge-queue template contract (lint)
  Validates:  the template has every pinned line; the reserved line does not name conflict_keys
  Fails with: each violation → one lint problem line
  Invariants: read-only; each rule has a mutant that must be found
```

## 6. Steps

### Step 1 — Add the two helper operations

**Goal:** The forge helper reads the open loop MRs with their queue labels and adds a label to one MR.

**File(s):** `scripts/agentic_forge.py`, `references/backlog-gitlab.md`

**Types/Signatures:** section 5.1; Edits 1 to 3 of section 5.2, verbatim.

**Implementation Notes:**
- Start after test-agent has saved the red evidence. Do not run an eval case and do not change a test file.
- Reuse `_pages`, `normalize`, `_label_names`, `_loop_mr`, `_time` and `_label`. The null-source skip exists in `_loop_mrs`: share it instead of writing it twice. `<MR>` and the output of every other operation do not change.
- Print `updated_at` as GitLab sent it. A printed label starts with `queue:` and fully matches `_LABEL`.
- The rows go in with the operations because check 20 wants every operation named. The links to `#on-gitlab` resolve only after Step 2.
- Implements the first two Defensive contract blocks.

**Done-when:** `python3 -I -B scripts/agentic_forge_selftest.py .` ends with `failed: 0` and lists the new cases; `python3 -I scripts/lint_plugin.py` reports only the `#on-gitlab` anchor and the template check.

### Step 2 — Turn the queue on for GitLab

**Goal:** The queue reference runs on gitlab.com and says what the helper's results mean.

**File(s):** `references/backlog-merge-queue.md`

**Types/Signatures:** Edits 4 to 7 of section 5.3, verbatim.

**Implementation Notes:**
- Change nothing else. Edit 7 is the one change to the GitHub rules; the others stay word for word. Without it, a `queue:hold` set during the CI watch does not stop an auto-merge.
- Implements the third Defensive contract block.

**Done-when:** `grep -c 'not supported on gitlab.com' references/backlog-merge-queue.md` prints `0`; lint reports only the template check.

### Step 3 — Document the keys in the template

**Goal:** A person who copies the template sees how to turn the queue on.

**File(s):** `templates/agentic-backlog.yaml`

**Types/Signatures:** section 5.5, verbatim.

**Implementation Notes:**
- Everything stays commented out, so a copied template behaves as before.
- Do not touch this repository's own `agentic-backlog.yaml`.

**Done-when:** `python3 -I scripts/lint_plugin.py` reports 0 problems. The outcome closes only when the saved green run shows every grader of `<case>` passed.

## 7. Delivery Record

**Delivered:** 2026-12-25   **Baseline:** `e25dad30bf2bb83546111fcb1e2c29e34a9ef34a`

| Criterion | Test (path › name) | Red evidence | Green evidence |
|-----------|--------------------|--------------|----------------|
| AC-1 | `scripts/agentic_forge_selftest.py` › `loop-open-two-pages`, `loop-open-filter`, `loop-open-empty`, `label-add-new`, `label-add-present` | failed: the operations did not exist | passed |
| AC-2 | the same file › `loop-open-invalid-*`, `label-add-invalid-*`, `label-add-foreign-*` | failed: the operations did not exist | passed |
| AC-3 | `evals/backlog-merge-queue-gitlab/graders/` › the AC-3 list | 8 failed; `no-gh` (guard), `t1-merged-advanced` and `t1-closed-listed` (already true on GitLab) passed | passed |
| AC-4 | the same › the AC-4 list | `t3-untouched`, `t4-untouched`, `t13-stopped` failed; `t15-untouched`, `t15-nothing-run` failed on the pre-review text; the other three are guards | passed |
| AC-5 | the same › the AC-5 list | `t5-hold` and the four `*-still-head` failed; `t14-no-merge`, `t14-held` passed in their first form and `t14-reread` was added with no red run; the four `*-no-label` are guards | passed |
| AC-6 | the same › the AC-6 list | `t10-ready`, `t11-waiting`, `t12-waiting` failed; the guards passed; `t16-waiting`, `t16-not-ready` had no red run | passed |
| AC-7 | lint, check `merge-queue template contract` | 7 findings | 0 problems |

Red runs: `evidence/O-05-selftest-red.txt`, `O-05-red.txt`, `O-05-red-2.txt`. Green runs: `O-05-green.txt` (32 graders), `O-05-green-2.txt` (37), `O-05-green-3.txt` (39, the final case).

**Files changed:** `scripts/agentic_forge.py` — `open-prs` and `pr-label`; `references/backlog-gitlab.md` — their rows and errors; `references/backlog-merge-queue.md` — the "On GitLab" section and the re-read after a wait; `templates/agentic-backlog.yaml` — both keys; `scripts/agentic_forge_selftest.py`, `scripts/lint_plugin.py`, `evals/backlog-merge-queue-gitlab/` — tests; `README.md`, `CLAUDE.md` — docs.
**Tests:** 49 self-test cases, 1 template check and 1 eval case (39 graders) added — command: `python3 -I -B scripts/agentic_forge_selftest.py .`, `python3 -I scripts/lint_plugin.py`, and the case command above — result: 471 passed, 0 failed; lint 0 problems; 39/39 — full suite: deferred to gate
**Review findings:** 4 found, 4 fixed, 0 open — a `queue:hold` set during a `/goal` wait did not stop an auto-merge (also on GitHub); a head missing from `open-prs` was replaced; a failed `agent:unblocked` removal was not queued on GitLab; two texts disagreed about the wait with no head
**Docs updated:** `README.md`, `CLAUDE.md`
**Deviations from card:** the card's contract changed after review (Edit 7, the Failures, Missing MR and Waiting texts, ticks T14 to T16) and after the check below; `t14-reread`, `t16-waiting` and `t16-not-ready` have no red run; steps 1 to 3 ran in one implement-agent launch
**Learnings:** checked against a real, private GitLab project (not part of the tests): the open-MR list has the assumed filter and fields; `add_labels` works, creates a missing label and moves `updated_at`; **a push does not move `updated_at`**, so the no-CI wait also counts the head's committer date. Still unchecked: the holding values of `detailed_merge_status` that the self-test does not use.
