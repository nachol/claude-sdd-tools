# Outcome Map — Merge queue

**Slug:** P200-merge-queue   **Created:** 2026-12-24   **Last refined:** 2026-12-24

## 1. Goal

### 1.1 Problem
With several loop PRs open they can collide: two take the same protocol or version number, or edit the same area, and a person has to order them, update each one and re-check it by hand. It happens today with one unit per tick, because a new item starts from the default branch while earlier PRs are unmerged.

### 1.2 North-star Outcome
The loop keeps at most one PR ready to merge, the person only merges, and no collision on a declared resource reaches the default branch.

| # | Success Criterion | Metric | Verification Method |
|---|-------------------|--------|---------------------|
| SC-1 | With several open PRs only the head is merged up or gated, and it stays the head when an older PR becomes a member again | 0 gate runs on non-head PRs | test: eval case |
| SC-2 | A behind head that merges cleanly and holds no key is reported ready without a gate run; with a key, `on_update` runs and the gate passes before it is ready | 0 ready reports on a key holder without `on_update` | test: eval case |
| SC-3 | A held or blocked head is replaced by the next member | next tick | test: eval case |
| SC-4 | An item that declares a held key is skipped and the next eligible item is taken | 0 units started on a held key | test: eval case |
| SC-5 | Each delivered unit has its predicted and touched keys in its report | every unit | test: eval case |
| SC-6 | A project without `merge_queue` behaves as before, on GitHub and GitLab and with both backlog sources | existing cases pass | test: affected cases |
| SC-7 | `skills/agentic-backlog/SKILL.md` does not grow | ≤ 77992 bytes | test: lint check 17 |

### 1.3 Assumptions
| # | Assumption | Status | Evidence / Accepted risk |
|---|-----------|--------|--------------------------|
| A-1 | The bytes fit without moving a section | validated | Measured on a copy: a 251-byte trigger row against 469 bytes of unpinned rationale; lint only reports the missing reference |
| A-2 | `gh pr edit` can add a label | validated | `gh pr edit --help` lists `--add-label` |
| A-3 | Two clean-merging changes rarely break together | assumed | Accepted: it shows in the default branch's CI |

## 2. Framing

### 2.1 Constraints
- **Hard:** the loop merges nothing it does not merge today; without `--auto-merge` it never merges.
- **Hard:** `SKILL.md` stays at or below its ceiling; new rules go in a reference read only when the queue is on.
- **Hard:** both providers and both backlog sources.
- **Hard:** config is read from the default branch.
- **Hard:** "Already merged" advances any PR, not only the head; every item skipped while members are in review is `WAITING_EXTERNAL`, not `IDLE`; a moved head (P180) puts no hold.
- **Soft:** eval cost — full-suite paths are grouped in one outcome.

### 2.2 Non-Functional Requirements
| # | Category | Requirement | Threshold | Verification |
|---|----------|-------------|-----------|--------------|
| NFR-1 | Cost | Waiting members cost no gate run | 0 | test: eval case |
| NFR-2 | Availability | One stuck PR does not stop the queue | next member taken | test: eval case |

### 2.3 Glossary
| Term | Definition |
|------|-----------|
| Member | Loop PR of an `in-review` item that is not a draft, blocked or on hold |
| Head | The one member being serviced; sticky until it merges, blocks or is held |
| Key | A named exclusive resource in `conflict_keys` that needs `on_update` |
| Ready | The head with green or no CI that needs no update |

### 2.4 Non-goals
- Running units in parallel, worktrees, several `inflight` entries, resource classes, lane routing.
- A "pre-existing failure" category; checking the default branch's CI before dispatch.
- A cap on waiting members.
- Prediction changing behavior.

### 2.5 Conventions
- **Language / tooling:** markdown plus Python; `python3 -I scripts/lint_plugin.py`; `claude plugin eval . --case <name> …`.
- **Module layout / naming:** skills, references, eval cases under `evals/<case>/` with `covers.txt`.
- **Defensive programming baseline:** every outcome MUST comply with `${CLAUDE_PLUGIN_ROOT}/references/defensive-programming.md`. Each outcome card's Contract declares, per exposed symbol, the validated inputs, the failure modes mapped to declared errors, and the invariants maintained; each card has at least one failure-path acceptance criterion.
- Repository content in English. Delivery agents run only the new case of their outcome.

## 3. Architecture Runway

| # | Decision | Choice | Rationale | Discarded alternatives (reason) |
|---|----------|--------|-----------|---------------------------------|
| R-1 | Where the rules live | `references/backlog-merge-queue.md`, triggered by one config row in `SKILL.md` covering Steps 1–3, triage and end of tick | Read only when the queue is on; later outcomes need not edit the skill | Rules in `SKILL.md` (over the ceiling) |
| R-2 | Config shapes | `merge_queue: {}` (any other value is malformed and stops the tick at tick start). `conflict_keys: {<name>: {paths: [<glob>], on_update: <text>}}`, `<name>` `[a-z0-9-]+`, globs as git `:(glob)` pathspecs. An item declares `conflict_keys: [<name>]` (issue-source form decided in the O-02 card) | Approved design | Per-item declarations only (a forgotten one causes the collision) |
| R-3 | Labels | `queue:head`, `queue:ready`, `queue:hold`, created if missing; added and removed with the forms written in the reference | The choice survives a rebuilt state | A state field (lost with the state) |
| R-4 | State | Keys are computed each tick from the diff plus declarations, never stored; no new `state.json` or state-block field | Approved design | Stored keys (stale after a merge) |
| R-5 | Reporting | Ready uses `needs-human` `manual-step`, only when the ready label is first added; the head, its state (`updating`, `waiting-ci`, `ready`) and the members are a `Merge queue` line the reference adds to the Result block | No new event value | A new reason (drags lint check 9) |
| R-6 | Rollout on GitLab | Until O-04, a GitLab project with `merge_queue` gets a warning and runs as if unset; O-04 adds the label operation | The forge helper cannot add a label today, and its reference forces the full suite | Doing it in O-01 (a second full suite) |
| R-7 | Keys before O-02 | O-01 validates the whole config; with any `conflict_keys` configured, a behind head is always re-gated | Never reports a key holder ready without its `on_update` | Ignoring keys until O-02 |

**Deferred areas** (decided per outcome card): the issue-source key label, exact wording, the Result line format, the failed-read behavior per operation, record formats of the report, eval case rows.

### 3.1 Decision Validation Table
| Assumption | Evidence / Source | How to falsify quickly | Impact if wrong |
|------------|-------------------|------------------------|-----------------|
| A config row is trigger enough | Same pattern as the Provider routing | O-01 eval case | A stub section, offset elsewhere |
| A reference can add a Result line | Result contract pins the last field only | Lint check 11 | Report as tick response text |

## 4. Outcome Backlog

| ID | Outcome (observable behavior) | Acceptance (one line) | Depends on | Status | Risk |
|----|-------------------------------|-----------------------|------------|--------|------|
| O-01 | With `merge_queue` on GitHub, only a sticky head is serviced and it is labelled ready when it can be merged | Non-head PRs cost nothing; a clean head is ready without a gate; a held or blocked head is replaced; a malformed `merge_queue` stops the tick | — | delivered | high |
| O-02 | A head holding a key is updated with `on_update` and gated; an item declaring a held key is skipped; a refused auto-merge puts the head on hold | `on_update` runs on a clean merge; the next eligible item is taken; an unknown key warns | O-01 | delivered | medium |
| O-03 | Each unit's report records predicted and touched keys and the head's collisions, and `workflow-status` shows the queue | Report lines and status output in eval cases; an undetermined trial merge is recorded as such; a PR-ready event shows only while the PR is labelled ready | O-02 | delivered | low |
| O-04 | The queue works on GitLab and the config template documents it (split into O-05, O-06) | Label operation in the forge helper; template keys; a label that cannot be written leaves the queue unchanged | O-02 | dropped | low |
| O-05 | With `merge_queue` set on gitlab.com the loop keeps one sticky head MR, labels it and services only it, and the config template documents the keys | A green head is labelled ready; a failed open-MR read or label write leaves the queue unchanged; a refused merge holds the head; template keys pinned by lint | O-02 | delivered | medium |
| O-06 | On gitlab.com `workflow-status` shows the queue and its records, and a `behind:` record names the merged MRs | Queue and Result lines; stale PR-ready events hidden; a failed read gives `PARTIAL`; merged MR numbers from the merge commit body | O-03, O-05 | delivered | low |

### 4.1 Requirements Traceability
| # | Requirement / Success criterion | Delivered by |
|---|---------------------------------|--------------|
| SC-1 | Only the head, sticky | O-01 |
| SC-2 | Ready without gate; `on_update` with a key | O-01, O-02 |
| SC-3 | Held or blocked head replaced | O-01 |
| SC-4 | Skip on a held key | O-02 |
| SC-5 | Predicted and touched keys | O-03 |
| SC-6 | Unchanged without the key | O-01, O-02, O-03, O-05, O-06 |
| SC-7 | No growth | O-01 |
| Item | Unreadable head leaves the queue untouched; ready label removed when no longer ready | O-01 |
| Item | Refused auto-merge puts the hold label; unknown key on an item warns | O-02 |
| Item | Collision records of the head | O-03 |
| GitLab | Both providers | O-05, O-06 |

## 5. Learnings Log

| Date | Outcome | Learning | Map change |
|------|---------|----------|------------|
| 2026-12-24 | O-01 | A label-based queue needs its own fetch refspec and a no-CI grace period; a `manual-step` event has no closing event | O-03 also filters stale PR-ready events |
| 2026-12-24 | O-02 | A branch merged up outside the loop keeps its key values, and `gh`'s policy refusal must not fall back to REST | none (the second is its own backlog item) |
| 2026-12-25 | O-03 | Branch names need a pattern before they reach a command; status queue lines on GitLab need labels and base branches from the forge helper; a head stopped as `blocked` before the REST merge never gets `queue:hold` | none (the first two belong to O-04; the third is a separate item to decide) |
| 2026-12-25 | O-04 | Too big for one card: about 11 criteria and 5 steps | Split into O-05 and O-06 |
| 2026-12-25 | O-05 | On GitLab a push does not move an MR's `updated_at`; a `queue:hold` set during a `/goal` wait did not stop an auto-merge on either provider | Both fixed in O-05; O-06 is unchanged |
| 2026-12-25 | O-06 | The GitLab merge commit line was confirmed against a real project | none |

## 6. Decision Log

| ID | Phase | Question | Decision | Source | Rationale / advisor notes |
|----|-------|----------|----------|--------|---------------------------|
| D-1 | 1 | Framing, behavior and errors | As the item and the approved design state them | from-input | No contradiction |
| D-2 | 2 | R-1 and the byte offset | Reference plus config row | from-evidence | Measured on a copy |
| D-3 | 2 | R-2, R-4 | Shapes and computed keys | from-input | Approved design |
| D-6 | 2 | Label names, strict `{}`, glob semantics | `queue:*`, empty mapping only, git `:(glob)` | advisor-reviewed | Left to the builder by the design; `agent:*` is the status space |
| D-4 | 2 | R-5, R-6, R-7 | See the runway | advisor-reviewed | Reuse pinned contracts; group full-suite paths |
| D-5 | 3 | Slicing | Four outcomes | advisor-reviewed | O-01 thin; full-suite paths only in O-04 |
| D-7 | deliver/O-01 | When the reference is read (J-1) | Key present with any value, right after the config is read | advisor-reviewed | The malformed-value stop lives only in the reference |
| D-8 | deliver/O-01 | Invalid `conflict_keys` (J-2) | Stops the tick, only with the queue on | advisor-reviewed | Not stated by the design |
| D-9 | deliver/O-01 | Membership (J-4) | A PR closed without merge, or on another base, is not a member | advisor-reviewed | It would never leave the head |
| D-10 | deliver/O-01 | No CI with `--auto-merge` (J-9) | Reported ready, not merged | advisor-reviewed | The loop merges only with green CI |
| D-11 | deliver/O-01 | What waiting watches (J-10) | The head only | advisor-reviewed | PRs behind the head would wake the loop for nothing |
| D-12 | deliver/O-01 | Gate 1 | Approved with one edit: both refs are verified before `merge-base` | advisor-reviewed | No split, no runway conflict |
| D-13 | deliver/O-01 | Head with no CI yet (J-13) | Ready only 600 s after the PR's last update | advisor-reviewed | Refines the design: a fresh push may have no checks yet; found by the scoped review |
| D-14 | deliver/O-02 | Where `on_update` runs (J-2) | Every gate merge-in while the queue is on, not only the head | advisor-reviewed | Widens the design: a PR merged up before it is head would skip `on_update` (SC-2) |
| D-15 | deliver/O-02 | Failed `on_update` (J-4) | Merge aborted, blocked `code-test` | advisor-reviewed | One stuck PR does not stop the queue |
| D-16 | deliver/O-02 | GitHub declaration form (J-7) | Issue label `conflict-key:<name>` | advisor-reviewed | Set only by people with triage rights |
| D-17 | deliver/O-02 | Unreadable keys (J-8) | Held for the skip; queue untouched for the head | advisor-reviewed | A skip changes no state |
| D-18 | deliver/O-02 | What a refused merge is (J-9) | REST 405 with the head not behind after a new fetch | advisor-reviewed | A moved head or a token problem puts no hold |
| D-19 | deliver/O-02 | Gate 1 | Approved with two edits (D-18 and two fixture facts) | advisor-reviewed | No split |
| D-20 | deliver/O-02 | Branch merged up elsewhere (J-12) | `on_update` runs without a merge | advisor-reviewed | SC-2 |
| D-21 | deliver/O-02 | `gh` refuses on branch policy | Refused; the REST form does not run | advisor-reviewed | A bypass token could merge an unreviewed PR |
| D-22 | deliver/O-03 | Gate 1 | Approved after one change request: every declared behaviour graded or dropped; queue lines not provided on gitlab.com until O-04 | advisor-reviewed | No split, no runway conflict; shared keys of waiting PRs left out (R-5) |
| D-23 | deliver/O-03 | Scoped review (14 findings) | Fix all in one pass: each fix is exercised by an existing tick or narrows the claim; no split | advisor-reviewed | No new untested condition |
| D-24 | deliver/O-03 | SC-5 without `conflict_keys` | No key lines are written when no key is configured (nothing to measure) | advisor-reviewed | Deviation from SC-5 "every unit" |
| D-25 | deliver/O-04 | Split | O-05 (queue on GitLab and template) and O-06 (`workflow-status`, merged MRs) | advisor-reviewed | Both full-suite paths stay in O-05 |
| D-26 | deliver/O-05 | Which merge results hold the head | Every `blocked` result while the head is not behind; `waiting` and `permission` change no label | advisor-reviewed | As the GitHub refusal |
| D-27 | deliver/O-05 | Pipeline state `none` | Counts as no CI: ready after the grace period, never merged by the loop | advisor-reviewed | One meaning with D-10 |
| D-28 | deliver/O-05 | Pipeline pending on another commit | Waiting, never ready; documented as a limit | advisor-reviewed | No ready report without a green result |
| D-29 | deliver/O-05 | D-26 narrowed by the card (J-3) | Only named holding reasons put the head on hold; an unknown reason changes no label | advisor-reviewed | Some `blocked` results clear without a decision on this MR |
| D-30 | deliver/O-05 | Gate 1 | Card approved with four changes: AC-3 matches T2, a merged non-head MR in T1, a positive grader for T9, `CLAUDE.md` names the template check | advisor-reviewed | No frozen file pins the old warning; a ready head with no CI is not re-timed by the existing table |
| D-31 | deliver/O-06 | Gate 1 | Card approved with three changes: merged MRs written `#<m>` and the body treated as data, T17 gives the two commit ids, the earlier-failed grader accepts escaped pipes | advisor-reviewed | The merge commit line was checked against a real project |

## 7. Open Questions for the Requester

| # | Question | Assumption adopted | Impact if wrong |
|---|----------|--------------------|-----------------|
| 1 | May GitLab arrive last (O-04), inert with a warning until then? | Yes | A GitLab user waits for the queue |
| 2 | May `templates/` be added to `no_case_paths`? It is the user's change to `agentic-backlog.yaml` | Not assumed: the template edit pays the full suite | About US$4 once |
