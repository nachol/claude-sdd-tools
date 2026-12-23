# O-06 — GitLab status and archive

**Map:** `../map.md`   **Depends on:** O-02   **Risk:** low

## 1. Outcome

On a gitlab.com repository, `workflow-status` reports the state and CI of the loop's MRs without running `gh` or writing anything, names every MR it could not read as "not checked", and `backlog-archive` hands over with wording that fits a merge request.

## 2. Acceptance Criteria

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** a gitlab.com project whose `in-review` item `retention-policy` has an MR read as `MERGED` **When** `workflow-status` runs **Then** the report says that the MR is merged while the state says `in-review` | Test: `evals/workflow-status-reports-gitlab-mrs/graders/merged-reported.md` |
| AC-2 (failure path) | **Given** the same project, where the MR of the `in-review` item `export-pdf` cannot be read **When** `workflow-status` runs **Then** it prints `MR not checked: export-pdf — forge: pr-state: transient`, its Backlog row says `not checked`, and the Result `Status` is `PARTIAL` | Test: same case › `graders/unreadable-line.md`, `unreadable-row.md`, `status-partial.md` |
| AC-3 (failure path) | **Given** the status skill and its GitLab reference **When** lint runs **Then** a missing route, a missing pinned rule, a needed operation that is not named, or any other helper operation named in the reference gives a finding | Test: `python3 -I scripts/lint_plugin.py` › check 20 and its mutants |
| AC-4 | **Given** a confirmed archive move **When** `backlog-archive` prints its hand-over **Then** the `open \|` line also names a merge request on GitLab, and every other line is unchanged | Test: `evals/backlog-archive-moves-done-items/graders/handover-open.md`, with the case's existing graders |
| AC-5 | **Given** a project that is not on gitlab.com **When** either skill runs **Then** it behaves as before | Test: the existing `workflow-status-*` and `backlog-archive-*` cases, graders unchanged. Demo for the text, because a comparison with the base commit cannot be a lasting test: the command below prints only `same` |

```bash
git diff --exit-code "$(git merge-base origin/main HEAD)" -- skills/agentic-backlog/SKILL.md references/backlog-gitlab.md references/backlog-rest-fallbacks.md scripts/agentic_forge.py && echo same
```

The orchestrator also runs `workflow-status` once on the sandbox, with a `gh` that fails, and records the sanitized result in the Delivery Record. The evals have no Bash, so they cannot show which commands run.

## 3. Scope

**In:**
- `skills/workflow-status/SKILL.md`: one routing paragraph and the allowed-commands line.
- `references/workflow-status-gitlab.md` (new).
- `skills/backlog-archive/SKILL.md`: the `open |` line only.
- One new smoke case, one new grader, and lint check 20.

**Out:**
- New helper operations; MR approvals, titles and labels in the report.
- MRs opened by a login other than the current one, unless an item's state names them.
- Any change to the loop skill, its references, the Result block, or the `done` rule of `backlog-archive`.

**Applies from the map:** R-1, R-2, R-3, R-6; NFR-1, NFR-2; SC-7; the unchanged-GitHub and privacy constraints of 2.1; the non-goals; conventions 2.5.

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Internal mapping | A new reference file, not `backlog-gitlab.md` | That file is the loop's: every GitLab tick loads it, and it holds write operations | decided |
| J-2 | Behavioral contract | Route only when the host of `origin` is `gitlab.com` | It is the only supported GitLab host. GitHub Enterprise and SSH aliases keep today's text and cost | decided |
| J-3 | Public API shape | No new operation: `login`, `loop-prs`, `pr-state`, `pr-body` and `ci-state` suffice | They send only reads. `loop-prs` already applies the trust filter for state blocks | decided |
| J-4 | Edge cases | An item's MR that is not in `loop-prs` is read with `pr-state`, and its `url` must equal the item's `pr` | `loop-prs` lists only the current login's MRs, and the reader may not be the loop's user. A number alone could name an MR of another project | decided |
| J-5 | Error model | Every failure, `not-found` included, is "not checked" and makes the Result `PARTIAL`; it is never an inconsistency | GitLab also answers 404 when access is missing | decided |
| J-6 | Edge cases | With no state entry and a failed `loop-prs` or `pr-body`, an item is "not checked", never "ready" | It may already be delivered (map learning of O-02) | decided |
| J-7 | Behavioral contract | `backlog-archive` prints one text for both providers | It needs no new command or precondition. The line is advice for a human | decided |

## 5. Contract

Routing paragraph in `skills/workflow-status/SKILL.md`, on one line, just before the numbered list of "What you read":

```text
**GitLab.** Run `git remote get-url origin | sed -E 's#^[A-Za-z+]+://##; s#^[^/]*@##; s#[:/].*##'` first: it prints only the host of `origin`, because the URL can hold a credential. Only when that host is `gitlab.com`, read `${CLAUDE_PLUGIN_ROOT}/references/workflow-status-gitlab.md` before the list below: it replaces every `gh` command of this skill, and `gh` is never run.
```

Hand-over line in `skills/backlog-archive/SKILL.md`:

```text
open | a pull request from <branch> into <default> (gh pr create, the REST API or the web UI; on GitLab, a merge request in the web UI)
```

Rules pinned in `references/workflow-status-gitlab.md`, each on one line:

```text
Run no other operation of the helper: the others can write or are not needed here
```
```text
MR not checked: <item> — <the helper's line>
```
```text
Never guess the state or the CI of an MR that was not read
```
```text
an item with no state entry is "not checked", never "ready"
```

Lint, `scripts/lint_plugin.py`:

```python
FG_STATUS_SKILL = "skills/workflow-status/SKILL.md"
FG_STATUS_REF = "references/workflow-status-gitlab.md"
FG_STATUS_ROUTE = "..."                          # the routing paragraph above, verbatim
FG_STATUS_RULES: Tuple[str, ...] = (...)         # the four pinned rules above
FG_STATUS_OPERATIONS: Tuple[str, ...] = ("login", "loop-prs", "pr-state", "pr-body", "ci-state")

def _forge_status_findings(skill: str, reference: str, operations: Tuple[str, ...]) -> List[Tuple[str, str]]:
    """(file, message) pairs for the GitLab part of workflow-status, [] when clean."""
```

### Defensive contract

```text
workflow-status on gitlab.com
  Validates:  host of origin → exactly `gitlab.com`; an item's `pr` → its last path segment is a number,
              and the `url` that pr-state returns equals `pr`; `--source github:<label>` → refused
  Fails with: a helper line, no `python3`, or a `url` that differs → "not checked" with the reason,
              Result `PARTIAL`; the rest of the report continues
  Invariants: runs only FG_STATUS_OPERATIONS; never runs `gh`; writes nothing except `--out`;
              the origin URL is never printed

backlog-archive hand-over
  Validates:  none — internal, inputs validated by steps 1 to 8 of the skill
  Fails with: never fails (printed text only)
  Invariants: runs no new command; done items come only from the loop's state

_forge_status_findings
  Validates:  none — internal, texts read by check_forge_contract (unreadable text arrives as "")
  Fails with: never raises; every violation → one (file, message) pair
  Invariants: pure
```

## 6. Steps

### Step 1 — Status on GitLab

**Goal:** `workflow-status` reads MR and CI facts through the helper on gitlab.com.

**File(s):** `skills/workflow-status/SKILL.md`, `references/workflow-status-gitlab.md`

**Types/Signatures:** the routing paragraph and pinned rules of section 5, plus this table in the reference:

```markdown
| Needed | Operation |
|--------|-----------|
| The current login | `login` |
| The loop's MRs, in every state | `loop-prs` |
| One MR that the list does not have | `pr-state --number '<n>'` (`<n>` is the last path segment of `pr`) |
| The PR state block | `pr-body --number '<n>'`, only for an MR of `loop-prs` |
| CI of an open MR | `ci-state --number '<n>' --head '<headRefOid>'` |
```

**Implementation Notes:**
- Skill: add the paragraph. In the "Allowed" line, add `git remote get-url origin` and "on gitlab.com, the helper operations of the GitLab reference". Change nothing else, the Result block included.
- Reference: start with one line saying which skill reads it and when, then the helper call form of `backlog-gitlab.md` (`python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_forge.py" <operation> [options]`, from the repository root). Keep it to about 40 lines.
- Order: `login`, then `loop-prs`. A failed `login`, or no `python3`: make no more calls; every MR and CI field is "not checked: <reason>".
- `loop-prs` lists only MRs opened by the current login: say so in the report, and never read an absent MR as "no MR".
- Items: use the listed MR whose `url` equals `pr`. If there is none, run `pr-state` for an item that is not `done`; for a `done` item, show "not checked" without a call.
- CI values: `green`, `red`, `pending`, `none`. Show `reason` for `none` and `other-commit`. Failure: `CI not checked: <item> — <the helper's line>`. Review decision: always "not checked".
- The two "not checked" lines are fixed English. They go under Needs human attention and in the Result `Error`, and the Result `Status` is `PARTIAL`. If `loop-prs` failed, the Result `PRs` line is `not checked: <the helper's line>`.
- State blocks: the skill's File source rule applies, with `loop-prs` in place of its author and fork checks. After a failed `loop-prs` or `pr-body`, apply the fourth pinned rule and leave the item out of the `ready` count.
- Source: `--source github:<label>` gives "backlog not checked: github source on a gitlab.com repository" and `PARTIAL`. With no `--source` and no `backlog.md`, there is no backlog section.
- Inconsistencies: a missing branch is normal when its MR is `MERGED`; a `not-found` MR is "not checked", not a missing PR.
- Unblock action by comment: `/unblock <guidance>` from a member with Developer access or higher; the label works as on GitHub.
- In the reference, never name another helper operation, `glab mr` or `glab ci`.

**Done-when:** Both files hold the texts of section 5, and lint reports 0 problems.

### Step 2 — Archive hand-over

**Goal:** The hand-over also fits a GitLab user.

**File(s):** `skills/backlog-archive/SKILL.md`

**Types/Signatures:** the `open |` line of section 5.

**Implementation Notes:**
- Replace that one line in step 11 of the skill. Its `gh` mentions in the rules stay: they say what is never done.
- For the test engineer, new case `workflow-status-reports-gitlab-mrs` (`[smoke, status]`, `runs: 1`, tools Read, Glob, Grep, Skill):
  - Model it on `workflow-status-lists-open-needs-human`, with a much shorter event log or none.
  - Its fixture adds `command-outputs.txt`, which holds the outputs of `git remote get-url origin`, `login`, `loop-prs` (the merged MR only) and `pr-state` for `export-pdf` (exit 1, `forge: pr-state: transient`). The prompt says to use that file as command output, and does not say what to report.
  - Use `<group>/<project>` and `<user>` literally as placeholders.
  - `covers.txt`: `skills/workflow-status/SKILL.md`, `skills/agentic-backlog/SKILL.md`, `references/workflow-status-gitlab.md`, and `references/event-log.md` if the fixture has a log.
- `handover-open.md` is a `regex` grader for an `open |` line that holds `merge request`. All graders are deterministic.

**Done-when:** `git diff` shows one changed line in the skill, and lint reports 0 problems.

### Step 3 — Lint pins

**Goal:** Lint keeps the route, the rules and the read-only set in step.

**File(s):** `scripts/lint_plugin.py`

**Types/Signatures:** the constants and `_forge_status_findings` of section 5.

**Implementation Notes:**
- Findings: route absent from the skill; each pinned rule absent; each name of `FG_STATUS_OPERATIONS` absent from the reference (same code-span test as `_forge_findings`) or from `operations`; any other name of `operations` present in the reference as a whole word; each `FG_FORBIDDEN` phrase present.
- `check_forge_contract` calls it with the `commands` output it already has. `_selftest_forge` gets a clean fixture and one mutant per kind of finding, with one per rule.
- Update the check 20 text in the module docstring.

**Done-when:** `python3 -I scripts/lint_plugin.py` prints 0 problems and exits 0, and the AC-5 demo prints `same`.

## 7. Delivery Record

**Baseline:** `ad2392d`  **Status:** delivered.

**Done:** steps 1 to 3; new smoke case `workflow-status-reports-gitlab-mrs`; grader `handover-open.md`; lint check 20 extended.

**Tests:** scoped command: `claude plugin eval . --case 'backlog-archive-*'` and `--case 'workflow-status-*'` (`--model claude-sonnet-5-6 --runs 1 --scaffold --threshold 1`) — 8 passed, 0 failed, 0 skipped (US$0.67) — lint: `python3 -I scripts/lint_plugin.py` — exit 0. AC-3 by the lint mutants; AC-5 demo prints `same`.

**Sandbox run (`workflow-status`, failing `gh` on PATH, US$0.20):** no `gh` call; only `login`, `loop-prs` and `pr-state` from the helper; working tree and `state.json` unchanged; a merged MR was reported against `in-review`; an unknown MR gave `MR not checked: T1 — forge: pr-state: not-found` and `PARTIAL`. Note: under "Needs human attention" the model paraphrased that line; the exact line is in the Result `Error`.

**Demo (read-only, sandbox):** `login`, `loop-prs` and `pr-state` returned the shapes the reference expects (merged MR read as `MERGED`; an unknown number gives `forge: pr-state: not-found`); the host-only origin command printed `gitlab.com`.

**Review:** 3 findings, 3 fixed: items without `pr` were reported as failed reads; the origin URL reached the tool output (now host only); another login's delivered item showed as plain `ready`.

**Deviations:** the routing command prints only the host, not the URL.
