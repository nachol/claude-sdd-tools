# O-02 — GitLab merge detection and reconstruction

**Map:** `../map.md`   **Depends on:** O-01   **Risk:** medium

## 1. Outcome

On gitlab.com, a tick sees that a human merged an item's MR and advances the item, and an item whose local state is lost is rebuilt from the state block of its loop MR, even when the source branch was deleted.

## 2. Acceptance Criteria

Self-test: `scripts/agentic_forge_selftest.py`, run by `python3 -I scripts/lint_plugin.py` (check 20), with the fake `glab` and `gh` of O-01. Every new case also checks that no write was sent and that `gh` was not called.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** an MR that is `opened` (draft or not), `locked`, `merged` or `closed` **When** `pr-state --number 7` runs **Then** it prints one `<MR>` with `state` `OPEN`, `OPEN`, `MERGED` or `CLOSED`, and the `isDraft`, `headRefOid` and `mergedAt` of that MR, after exactly one GET of `merge_requests/7` (no branch is read); the raw output of an open MR contains `"state": "OPEN"` and that of the others does not | Test: self-test › `state-open`, `state-draft`, `state-locked`, `state-merged`, `state-closed` |
| AC-2 | **Given** two pages of the loop user's MRs with source branches `agent/…`, in every state **When** `loop-prs` runs **Then** it prints the MRs of both pages as `<MR>`, highest number first, each with its own `headRefName`; every list call has `state=all`, the quoted login as `author_username`, and `per_page=100`; no MR gives `[]` | Test: self-test › `loop-two-pages`, `loop-empty` |
| AC-3 | **Given** a list that also holds a fork MR, an MR whose fork was deleted, another author's MR (all with an `agent/…` branch), and a loop-user MR on `feature/agent/x` **When** `loop-prs` runs **Then** none of these is printed | Test: self-test › `loop-only` |
| AC-4 (failure path) | **Given** a `glab` that answers 401, 404 or 500 or hangs, or an MR with a missing field or an unknown state **When** `pr-state` runs **Then** it exits 1 with empty stdout and exactly `forge: pr-state: <class>` (`auth`, `not-found`, `transient`, `transient`, `rejected`, `rejected`); a missing, zero or non-numeric `--number` exits 2 with no call | Test: self-test › `state-401`, `state-404`, `state-500`, `state-hang`, `state-invalid-*` |
| AC-5 (failure path) | **Given** a full first page that holds a loop MR **When** page 2 is a 500, not JSON, or holds a malformed loop MR, or when there are more than 10 full pages **Then** `loop-prs` exits 1 with empty stdout and `forge: loop-prs: transient` (500) or `forge: loop-prs: rejected` (the others), never a partial list | Test: self-test › `loop-invalid-*` |
| AC-6 | **Given** the GitLab reference **When** lint runs **Then** it names both new operations and carries the merge-watch and closed-MR rules of section 5; a reference that lacks one of them, or that still has the retired `/goal` stop reason, gives a finding | Test: `python3 -I scripts/lint_plugin.py` › check 20 (0 problems) and its in-memory mutants `rule-missing`, `rule-retired` |
| AC-7 | **Given** the finished branch **When** the loop skill and the GitHub fallbacks are compared with the base branch **Then** they are byte-identical | Demo (a comparison with the base commit cannot be a lasting test): the command below prints only `same` |

AC-7 demo:

```bash
git diff --exit-code "$(git merge-base origin/main HEAD)" -- skills/agentic-backlog/SKILL.md references/backlog-rest-fallbacks.md && echo same
```

The sandbox demonstration of SC-2 (a human merge that deletes the source branch, a tick that advances the item, then a tick with `state.json` removed) is run by the orchestrator and recorded, sanitized, in the Delivery Record.

## 3. Scope

**In:**
- Helper operations `pr-state` and `loop-prs`, and their self-test cases.
- `references/backlog-gitlab.md`: the two rows, and the rules for `in-review` MRs and for `/goal`.
- Lint check 20: the new case groups and the pinned rules.

**Out:**
- CI state, logs and reruns (O-03); any merge, also with `--auto-merge` (O-04); draft/ready toggle, labels, notes and Step 1b's unblocking from the MR (O-05); `workflow-status` and `backlog-archive` (O-06).
- The loop skill: Step 1 "Already merged", "Advancing an item" and Reconstruction already read these fields. No text is added there.
- Deleting local or remote branches; new eval cases.

**Applies from the map:** R-1, R-2, R-3, R-6; NFR-1, NFR-3; SC-2, SC-5, SC-7; glossary "Loop MR"; the privacy, ceiling and unchanged-GitHub constraints of 2.1; conventions 2.5.

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Public API shape | `pr-state` prints the full `<MR>`, not only the four fields of the "PR state" row | One `normalize` for all reads; a superset keeps the names of R-3 | decided |
| J-2 | Internal mapping | `loop-prs` asks GitLab for the login's MRs (`author_username`), then filters locally: loop MR and source branch starting with `agent/`. More than 10 pages is `rejected` | The server filter keeps the list short; only the local filter is trusted. An incomplete list could restore an old outcome, and a failed trust read is already handled | decided |
| J-3 | Edge cases | A merge is detected by MR number, or by "PR for a branch" when the item has no `pr`; never from the existence of the branch | GitLab can delete the source branch on merge; the MR keeps its number, `source_branch`, `sha` and description | decided |
| J-4 | Behavioral contract | An open MR: the "Conflicts with the default branch" bullet of Step 1 applies as written; the CI bullets do not run. The item stays `in-review` and the report says that its CI was not checked | The conflict check uses only `git`, and its push goes to the existing MR. The CI bullets need O-03 | decided |
| J-5 | Behavioral contract | Under `/goal`, the tick runs the skill's bounded merge watch with `pr-state` on the oldest open in-review MR, and ends `WAITING_EXTERNAL` if nothing changed. The `STOPPED` rule of O-01 is removed | Its reason no longer holds: a wait can now show a merge. Interval (60 s) and bound (`ci.watch_timeout_s`) are the skill's | decided |
| J-6 | Error model | A failed `pr-state` follows the existing Errors table; the item is never advanced on a failed read. A failed `loop-prs` is a failed trust read | R-6: no new failure handling | decided |
| J-7 | Edge cases | What Step 1 does with an MR closed without merge (the skill has no bullet for it). Recommended: leave the item `in-review`, run no Step 1 bullet, list it under **Needs human attention**; under `/goal`, end `STOPPED` when no in-review MR is open, because a watch would return at once and spin | It invents no status and reopening the MR just works. Alternatives: block the item (counts toward the circuit breaker, and its block kinds do not fit), or `needs-input` | decided (D-14) |

## 5. Contract

```text
  pr-state --number <n>            <MR>
  loop-prs                         [<MR>, ...]          newest first; loop MRs whose headRefName starts with "agent/"
```

`<MR>`, exit statuses and error lines are those of the O-01 card.

```python
OPERATIONS: Tuple[str, ...] = ("detect", "login", "pr-state", "pr-for-branch", "loop-prs", "pr-create",
                               "pr-body", "pr-edit-body")
LOOP_BRANCH_PREFIX = "agent/"

def pr_state(project: str, number: int, timeout: int) -> Dict[str, object]:
    """MR `number`, in any state."""

def loop_prs(project: str, timeout: int) -> List[Dict[str, object]]:
    """The loop MRs on `agent/` branches, in every state, newest first."""

def _loop_mrs(project: str, query: str, login: str, timeout: int) -> List[Dict[str, object]]:
    """All pages of the MR list for `query`, reduced to loop MRs, newest first.
    `query` is already quoted and has no page fields."""
```

Text pinned in `references/backlog-gitlab.md` (each on one line):

```text
An open `in-review` MR: the "Conflicts with the default branch" bullet of Step 1 applies; its CI bullets do not run
```
```text
An `in-review` MR closed without merge: leave the item `in-review`
```
```bash
timeout <s> bash -c 'while python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_forge.py" pr-state --number <n> | grep -q "\"state\": \"OPEN\""; do sleep 60; done'
```

### Defensive contract

```text
pr-state
  Validates:  --number → integer 1..2147483647; the MR → every field that normalize reads, with its type
  Fails with: bad --number → exit 2, no call; the classes of api; a bad MR → rejected
  Invariants: one read (repeated once when transient); needs no branch; sends no write

loop-prs
  Validates:  no options; each MR → every field that normalize reads, with its type
              (an MR whose source project is null is skipped)
  Fails with: the classes of api; a bad MR, or more than MAX_PAGES pages → rejected
  Invariants: returns only MRs with source project = target project, author = the `GET user` login and
              a source branch starting with LOOP_BRANCH_PREFIX; all pages or an error; sends no write
```

## 6. Steps

### Step 1 — Helper operations

**Goal:** The helper reads one MR by number and lists all loop MRs.

**File(s):** `scripts/agentic_forge.py`

**Types/Signatures:** `OPERATIONS`, `LOOP_BRANCH_PREFIX`, `pr_state`, `loop_prs` and `_loop_mrs` as in section 5; `pr_for_branch` keeps its signature.

**Implementation Notes:**
- Move the paging loop and the loop-MR filter of `pr_for_branch` into `_loop_mrs`; both callers read the login once and pass it. The behavior and calls of `pr-for-branch` do not change.
- `loop_prs` queries `state=all&author_username=<quoted login>`, then keeps the MRs whose `headRefName` starts with `LOOP_BRANCH_PREFIX`.
- `pr_state` is `normalize` of `GET _mr_path(project, number)`. It does not apply the loop-MR filter: the number comes from the loop's own state.
- Register both parsers (`--number` as in `pr-body`), dispatch them in `_run`, and add them to the module docstring.
- Implements the `pr-state` and `loop-prs` blocks.

**Done-when:** `state-*` and `loop-*` pass, and every O-01 case still passes unchanged.

### Step 2 — GitLab reference

**Goal:** A loop on gitlab.com knows how to service an `in-review` MR, wait for a merge and rebuild lost state.

**File(s):** `references/backlog-gitlab.md`

**Types/Signatures:**

```markdown
| PR state | `pr-state --number '<n>'` (the fields of "PR for a branch"; `<n>` is the last path segment of `pr`) |
| Loop PRs | `loop-prs` (newest first, same fields, already filtered to loop MRs on `agent/` branches); read a body with `pr-body` |
```

**Implementation Notes:**
- Replace the two `not available yet` rows with the rows above.
- Replace the `STOPPED` bullet for `/goal` with the merge watch of section 5: it takes the place of both watch commands of Pacing, on the oldest open in-review MR, with the skill's `<s>`. After it, read `pr-state` once more and service a change as Step 1 would; otherwise end `WAITING_EXTERNAL`. A failed read ends the watch, and the second read then follows Errors.
- Replace the "An `in-review` item stays as it is" bullet with a short section **In-review MRs**:
  - `MERGED` → "Already merged" in Step 1 applies as written, also with `--auto-merge`. GitLab may have deleted the source branch: this is normal, and never read as a lost branch.
  - open → J-4, starting with the pinned text. No CI watch and no merge runs; the report says that CI was not checked. If the re-gate fails and blocks the item, its MR cannot be turned into a draft yet: record it in the report.
  - closed → J-7, starting with the pinned text.
- "PR labels and comments" still counts as a failed trust read; remove "Loop PRs" from that bullet.
- State that Reconstruction applies as written, with "Loop PRs" and "PR body" from the table.

**Done-when:** The reference has no `MR state is not available on GitLab yet`, names both operations, and lint reports no broken link.

### Step 3 — Lint pins

**Goal:** Lint keeps the helper, its cases and the reference rules in step.

**File(s):** `scripts/lint_plugin.py`

**Types/Signatures:**

```python
FG_CASE_PREFIXES: Tuple[str, ...] = ("detect-", "login-", "create-", "body-", "branch-", "state-", "loop-")
FG_RULES: Tuple[str, ...] = (...)       # the three pinned texts of section 5
FG_RETIRED: Tuple[str, ...] = ("MR state is not available on GitLab yet",)
```

**Implementation Notes:**
- `_forge_findings` adds, for the reference, `lacks the rule '<text>'` for each missing `FG_RULES` entry and `has the retired text '<text>'` for each `FG_RETIRED` entry present.
- Extend the clean fixture of `_selftest_forge` with the rules, and add the mutants `rule-missing` and `rule-retired`.
- `check_forge_contract` keeps its O-01 defensive contract: it never raises and each violation is one report line.

**Done-when:** `python3 -I scripts/lint_plugin.py` prints 0 problems and exits 0, and the AC-7 demo prints `same`.

## 7. Delivery Record

**Delivered:** 2026-12-23   **Baseline:** `4dc96bb`

| Criterion | Test | Red evidence | Green evidence |
|-----------|------|--------------|----------------|
| AC-1, AC-4 | self-test › `state-*` | failed: unknown operation | passed |
| AC-2, AC-3, AC-5 | self-test › `loop-*` | failed: unknown operation | passed |
| AC-6 | lint check 20 and its mutants | not run red (lint pins are step 3) | 0 problems apart from the check 18 latency limit under load |
| AC-7 | `git diff --exit-code` demo | n/a | `same` |

**Files changed:** `scripts/agentic_forge.py` — `pr-state`, `loop-prs`; `scripts/agentic_forge_selftest.py` — cases; `references/backlog-gitlab.md` — In-review MRs, merge watch, reconstruction; `scripts/lint_plugin.py` — check 20; `README.md`, `CLAUDE.md` — descriptions.
**Tests:** 42 added — command: `python3 -I -B scripts/agentic_forge_selftest.py .` — result: 114 passed, 0 failed.
**Sandbox (sanitized):** an MR merged with source-branch deletion was read as `MERGED` with its branch name and commit kept, and its state block survived. One tick (Sonnet) on a fresh clone with no `state.json` rebuilt the item from the block and marked it `done`, with no call to `gh` (SC-2). The path with an existing `in-review` state entry uses the same read and was not run separately.
**Smoke evals:** not run, by the requester's decision: no case reads any changed file; they run before the release.
**Review findings:** 4 found, 4 fixed, 0 open (D-16).
**Docs updated:** `README.md`, `CLAUDE.md`
**Deviations from card:** J-6 narrowed by D-16 (a failed `in-review` read never blocks); the doc sweep ran inside the review pass.
**Learnings:** a merged MR keeps `source_branch` and `sha` after its branch is deleted; the `author_username` filter works.
