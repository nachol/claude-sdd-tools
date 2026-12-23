# Outcome Map — GitLab support in the backlog loop

**Slug:** P170-gitlab   **Created:** 2026-12-23   **Last refined:** 2026-12-23

## 1. Goal

### 1.1 Problem
`agentic-backlog` only works on GitHub: every PR, CI, label and comment operation uses `gh`, and `remote.mode: rest` is `gh api`. On a repository hosted on gitlab.com the push would succeed, PR creation would fail, be classified `infra` and trip the circuit breaker. Nobody on GitLab can use the loop. Source: backlog item `P170-gitlab`.

### 1.2 North-star Outcome
On a gitlab.com repository, the loop takes a file-source item through the same life cycle it has on GitHub (open MR, CI, merge, block, unblock), and nothing changes for GitHub users.

| # | Success Criterion | Metric | Verification Method |
|---|-------------------|--------|---------------------|
| SC-1 | One tick takes a file item to an open MR with the state block in its description | 1 MR, 1 state block line, 0 calls to `gh` | demonstration: sandbox run with a `gh` on `PATH` that fails; test: helper self-test with a fake `glab` |
| SC-2 | A later tick detects a merge done by a human and advances the item | item advanced in one tick | demonstration: sandbox run; test: MR state normalization |
| SC-3 | A red pipeline is classified as project failure or `infra` and handled as on GitHub | both classes; a stale pipeline is never read as green | test: fake `glab` cases; demonstration: a failing pipeline in the sandbox |
| SC-4 | A blocked draft MR is resumed by the `agent:unblocked` label or by an `/unblock` note from an authorized member | other notes ignored: 0 resumes | test: access-level and date cases; demonstration: sandbox run |
| SC-5 | Without `--auto-merge`, no MR is merged or set to merge when the pipeline succeeds | 0 merge requests sent | test: the helper sends no merge call and never sets merge-when-pipeline-succeeds |
| SC-6 | On an unsupported host the tick stops at start with a clear reason | 0 branches, 0 commits | test: temporary repository with a foreign `origin` |
| SC-7 | GitHub behavior is unchanged | the `gh` commands of "Remote operations" are unchanged | inspection: diff; test: lint and affected evals |

### 1.3 Assumptions
| # | Assumption | Status | Evidence / Accepted risk |
|---|-----------|--------|--------------------------|
| A-1 | `glab api` covers commit status, MR create, draft, description, labels, notes, members, pipeline, jobs and job log | validated | Probe on a private sandbox project, 2026-12-23: every call succeeded |
| A-2 | A `Draft: ` title prefix creates a draft MR, and editing the title toggles it | validated | Same probe: `draft` true, false, true |
| A-3 | `glab` subcommands are unsafe or unparseable for this use | validated | glab 1.53.0 help: `mr merge --auto-merge` defaults to true; `mr view` and `mr list` list no JSON flag |
| A-4 | A new MR is not set to merge when the pipeline succeeds | validated | Probe: `merge_when_pipeline_succeeds` false |
| A-5 | Failed jobs expose a `failure_reason` that separates script failures from runner failures | assumed | Probe showed `script_failure`; runner failure values come from GitLab documentation, not observed |
| A-6 | `head_pipeline` can lag behind the last push | assumed | Not observed; handled by NFR-2 |
| A-7 | The sandbox account's role (Owner) is enough to test trust rules; lower roles are tested with fakes only | assumed | No second user will be added to the sandbox |

## 2. Framing

### 2.1 Constraints
- **Hard:** GitHub behavior does not change.
- **Hard:** no real GitLab account, group, project or user name in repository content, commit messages or PR text; fixtures use placeholders such as `<group>/<project>`, and saved tool output is sanitized.
- **Hard:** one GitLab test project only, private.
- **Hard:** `skills/agentic-backlog/SKILL.md` does not grow past the lint ceiling.
- **Hard:** file source on gitlab.com, using `glab`.
- **Soft:** low eval cost — relaxing it means full smoke runs on every slice.
- **Soft:** no release until O-06 is delivered — releasing earlier ships partial GitLab support.

### 2.2 Non-Functional Requirements
| # | Category | Requirement | Threshold | Verification |
|---|----------|-------------|-----------|--------------|
| NFR-1 | Security | No token or credential appears in helper output or errors | 0 occurrences | test: fake `glab` that echoes a token on stderr |
| NFR-2 | Correctness | A pipeline counts as green only if its commit is the MR head | 100% | test: stale pipeline case |
| NFR-3 | Robustness | Every network call is bounded and paginated lists are read in full | timeout ≤ 60 s per call | test: hanging and two-page fake |

### 2.3 Glossary
| Term | Definition |
|------|-----------|
| MR | GitLab merge request; what the loop text calls a PR |
| Provider | `github` or `gitlab`, decided from `origin` once per tick |
| Forge helper | The script that performs the GitLab form of each remote operation |
| Loop MR | An MR of the same project (`source_project_id == target_project_id`) authored by the loop's own user |

### 2.4 Non-goals
- A `gitlab:<label>` issue source.
- Self-managed GitLab hosts (they stop as unsupported).
- Moving GitHub operations into the helper.
- Running ticks inside GitLab CI.
- Creating or configuring GitLab projects, runners or protected branches.

### 2.5 Conventions
- **Language / tooling:** markdown plus Python 3 standard library; `python3 -I scripts/lint_plugin.py`; helper self-tests run by lint in a temporary directory; `claude plugin eval` for behavior that needs no Bash.
- **Module layout / naming:** helpers in `scripts/agentic_*.py`, shared text in `references/`.
- **Defensive programming baseline:** every outcome MUST comply with `${CLAUDE_PLUGIN_ROOT}/references/defensive-programming.md`. Each outcome card's Contract declares, per exposed symbol, the validated inputs, the failure modes mapped to declared errors, and the invariants maintained; each card has at least one failure-path acceptance criterion.
- Merge only, never rebase or force-push; one PR per outcome; a fix pass is a new commit.
- Before every commit and PR, search the diff, messages and PR body for the private terms kept in an untracked local file.

## 3. Architecture Runway

| # | Decision | Choice | Rationale | Discarded alternatives (reason) |
|---|----------|--------|-----------|---------------------------------|
| R-1 | Where the GitLab forms live | A Python helper, one subcommand per "Remote operations" row, plus a short reference that maps row to subcommand; loaded only on GitLab | Testable for free with a fake `glab`; keeps the skill under its ceiling | A command table in markdown (path encoding, JSON and draft handling untestable, evals cannot run a tick); a helper for both providers (breaks the unchanged-GitHub constraint) |
| R-2 | Transport | `glab api` only | Stable JSON; no hidden defaults | `glab mr` / `glab ci` subcommands (auto-merge on by default, no JSON) |
| R-3 | Data shape | The helper returns the field names the loop already reads (`state` OPEN/MERGED/CLOSED, `isDraft`, `headRefOid`, `isCrossRepository`); same state block, labels and `state.json`; `pr` holds the MR URL | The loop's rules stay written once | GitLab-named fields (every rule written twice) |
| R-4 | Provider detection | By `origin` host: `github.com` and `gitlab.com`; no `origin` or a local path keeps today's behavior; any other host is `github` if `gh repo view` succeeds, otherwise the tick stops | Keeps GitHub Enterprise and SSH aliases working | Host list only (breaks GitHub Enterprise); a config key (not needed yet) |
| R-5 | Trust | Own MRs only; `/unblock` notes need project access level Developer (30) or higher, the note is not a system note and is newer than `blocked_at` | Developer is the level that can push | Any member (lets read-only roles steer the loop) |
| R-6 | Errors | The helper exits non-zero with one fixed line naming the operation and the class (auth, permission, not found, transient); the loop applies its existing failure handling | One error model for both providers | Passing `glab` output through (leaks and unstable wording) |

**Deferred areas** (decided per outcome card): exact subcommand signatures, merge method and squash choice from project settings, pipeline status mapping, watch interval, `failure_reason` to `infra` mapping, documentation wording.

### 3.1 Decision Validation Table
| Assumption | Evidence / Source | How to falsify quickly | Impact if wrong |
|------------|-------------------|------------------------|-----------------|
| The skill can route to the helper with a few lines | Same pattern as `backlog-rest-fallbacks.md` | O-01: wire it and run lint | R-1 needs more skill text cut first |
| Normalized fields are enough for every loop rule | "Remote operations" table | O-01 and O-02 sandbox runs | R-3 grows per-provider rules |
| A model following the skill uses the helper and never `gh` on GitLab | none yet | O-01 sandbox tick with a failing `gh` | The routing text needs to be stronger, or the helper must cover both providers |

## 4. Outcome Backlog

| ID | Outcome (observable behavior) | Acceptance (one line) | Depends on | Status | Risk |
|----|-------------------------------|-----------------------|------------|--------|------|
| O-01 | On gitlab.com a tick ends with an open MR carrying the state block; on an unsupported host it stops at start | MR with block and no `gh` call; foreign host leaves no branch or commit; missing `glab` auth stops with a reason | — | delivered | high |
| O-02 | A later tick sees a human merge and advances the item; lost local state is rebuilt from the loop's MRs | item advances; a fork MR or another author's MR is ignored | O-01 | delivered | medium |
| O-03 | Pipeline results drive the item: green, pending, project failure, `infra` retry | stale pipeline is not green; a refused retry blocks as `infra` | O-01 | delivered | high |
| O-04 | With `--auto-merge` a green MR is merged; without it nothing is merged | moved head refuses the merge; no merge-when-pipeline-succeeds ever | O-03 | delivered | high |
| O-05 | A failed unit leaves a draft MR that an authorized person resumes by label or `/unblock` | notes below Developer, system notes and old notes are ignored | O-02 | delivered | medium |
| O-06 | `workflow-status` and `backlog-archive` work on a GitLab repository | MR states are reported; an unreadable MR is reported, not guessed | O-02 | delivered | low |

### 4.1 Requirements Traceability
| # | Requirement / Success criterion | Delivered by |
|---|---------------------------------|--------------|
| R-1 / SC-1 | File item to open MR with state block | O-01 |
| R-2 / SC-2 | Detect a human merge | O-02 |
| R-3 / SC-3 | Classify red pipelines, read logs, retry | O-03 |
| R-4 / SC-4 | Unblock by label or note; membership-level trust | O-05 |
| R-5 / SC-5 | No merge without `--auto-merge` | O-04 |
| R-6 / SC-6 | Stop on unsupported host | O-01 |
| R-7 / SC-7 | GitHub unchanged | O-01 to O-06 (every slice) |
| R-8 | Provider detection with nested group paths | O-01 |
| R-9 | `glab auth status` check | O-01 |
| R-10 | Every "Remote operations" row has a GitLab form | O-01 to O-05 |
| R-11 | `workflow-status`, `backlog-archive` | O-06 |
| R-12 | Lint pins updated with the text | O-01 to O-06 |

## 5. Learnings Log

| Date | Outcome | Learning | Map change |
|------|---------|----------|------------|
| 2026-12-23 | O-01 | A tick following the skill used the helper and no `gh` on gitlab.com (third row of 3.1). The Claude Code CLI itself runs `gh pr view` after a push, so a `gh` stub must tell the two apart. Only a `gh` message naming an unknown host is safe evidence to stop. Note texts need the quick-action escaping | none (O-05 carries the escaping) |
| 2026-12-23 | O-02 | A merged MR keeps its branch name and commit after branch deletion; the MR list is the only record of a delivered item then, so no new item may start without it | none |
| 2026-12-23 | O-03 | A retry keeps the pipeline id and creation time and adds new jobs; GitLab masks its own tokens in traces | none |
| 2026-12-23 | O-04 | Right after a push the pipeline may not exist yet; the GitHub merge rule checks neither the PR target branch nor refetches after a watch | candidate backlog item for GitHub |
| 2026-12-23 | O-05 | Internal notes are visible to members only, so quoting one in the public MR description would leak it | none |
| 2026-12-23 | end-to-end (after O-05) | Five ticks on a private sandbox with Sonnet (about $3.8): item to open MR; green pipeline waits; red pipeline read from its log and fixed, then blocked by the quality gate with a draft MR; resumed by a `/unblock` note and marked ready; merged with `--auto-merge`. No call to `gh` by the loop (the Claude Code CLI itself runs `gh pr view` after a push) | none |
| 2026-12-23 | O-06 | A read-only status run on gitlab.com needed no new helper operation; the model keeps a pinned line exact in the Result `Error` but may paraphrase it elsewhere | none |

## 6. Decision Log

The advisor was unavailable: every consultation below is `self-decided`.

| ID | Phase | Question | Decision | Source | Rationale / advisor notes |
|----|-------|----------|----------|--------|---------------------------|
| D-1 | 1 | Scope | File source on gitlab.com; issue source out | from-input | Backlog item |
| D-2 | 1 | Privacy and test project | One private sandbox; nothing identifying in the repository | from-input | Requester |
| D-3 | 1 | Priority | Before the remaining hook outcome of `P160-hooks` | from-input | Requester |
| D-4 | 2 | Placement of the GitLab forms | R-1 | self-decided | Testability and ceiling |
| D-5 | 2 | Transport | R-2 | from-evidence | glab 1.53.0 help and probe |
| D-6 | 2 | Data shape | R-3 | self-decided | One set of loop rules |
| D-7 | 2 | Detection | R-4 | self-decided | Do not break existing GitHub setups |
| D-8 | 2 | Trust level | R-5 | self-decided | Conservative |
| D-9 | 2 | Error model | R-6 | self-decided | Reuse existing handling |
| D-10 | 3 | Slicing and order | O-01 to O-06, risk first within dependencies | self-decided | Each slice is observable and has a failure path |
| D-11 | deliver/O-01 | With `remote.mode: rest`, how is a host other than gitlab.com classified? | As `github`, without a probe (refines R-4) | self-decided | The probe is forbidden in REST mode and would stop loops that work today |
| D-12 | deliver/O-01 | Gate 1: approve the card (7 criteria, 4 steps) | Approved as written | self-decided | Failure paths present, no horizontal step, skill stays under its ceiling |
| D-13 | deliver/O-01 | Review: a single failed `gh repo view` would stop working GitHub loops (refines R-4) | Stop as unsupported only when `gh` says the host is unknown; loopback hosts stay `github` | self-decided | GitHub behavior is a hard constraint |
| D-14 | deliver/O-02 | What does the loop do with an `in-review` MR closed without merge? | Leave it `in-review`, list it under Needs human attention; under `/goal` stop when no in-review MR is open | self-decided | No new status; reopening just works; GitHub has the same gap |
| D-15 | deliver/O-02 | Gate 1: approve the card (7 criteria, 3 steps) | Approved | self-decided | Failure paths present; loop skill untouched |
| D-16 | deliver/O-02 | Review: failed reads could block a healthy item, or re-deliver a merged one when the list fails | A failed `in-review` read never blocks; no new item starts without the loop-MR list | self-decided | GitLab deletes source branches on merge, so the list is the only record |
| D-17 | deliver/O-03 | Merged-results pipelines run on a temporary commit: how are they read? | NFR-2 stays literal: `pending` with reason `other-commit`, named in the report | self-decided | Premium, opt-in per project; accepting a parent match widens NFR-2 |
| D-18 | deliver/O-03 | Gate 1: approve the card (7 criteria, 4 steps) | Approved | self-decided | Four failure paths; loop skill untouched |
| D-19 | deliver/O-03 | Review: a log that never downloads blocks the fix pass | After a second try with a longer timeout, the fix pass runs without the log | self-decided | A real failure must still get fixed or block |
| D-20 | deliver/O-04 | Gate 1: approve the card (7 criteria, 3 steps) | Approved | self-decided | Four failure paths; no pending decision |
| D-21 | deliver/O-04 | Review: a retargeted MR would merge into another branch | `pr-merge` requires `--base` and blocks on another target | self-decided | A merge cannot be undone |
| D-22 | deliver/O-05 | Gate 1: approve the card (7 criteria, 4 steps); no operation posts a note | Approved | self-decided | The file source writes reports to the MR description only; fewer write paths |

## 7. Open Questions for the Requester

| # | Question | Assumption adopted | Impact if wrong |
|---|----------|--------------------|-----------------|
| Q-1 | Is self-managed GitLab needed? | No | A config key or host list in a later item |
| Q-2 | Should the helper scripts be listed in `commands.affected_cases.no_case_paths` (a separate configuration PR)? No eval can execute them | Resolved 2026-12-23: the requester approved it; merged before O-01 | none |
| Q-3 | Is Developer the right minimum role for `/unblock`? | Yes | Trusted reporters cannot resume items by note |
