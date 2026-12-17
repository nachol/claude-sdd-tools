# Spec — Loop-state spec cleanup (P150-state-spec)

## 1. Problem Statement

PR #14 (P150-state, "Loop state that survives ephemeral containers") was merged on 2026-12-16. Its code, tests and merge passed, but its last quality review left text findings open. The governing artifacts of that work, and one map of a sibling item, no longer agree with the code on `main`:

1. **NFR-2 bounds** (`specs/loop-state-in-pr/spec.md` §5). Three rows understate the worst cases of `skills/agentic-backlog/SKILL.md`:
   - the skill appends `pr-state-block` and `pr-label-remove` entries to `pending_sync` and never replaces them, so they accumulate;
   - the `agent:unblocked` label ensure fires on every block write whose `status` is `blocked`, including a tick-start retry;
   - "Collaborator permission" is called once per passing comment, not once per distinct author.
2. **NFR-1 cost** (same spec, §5). The eval case `backlog-reconstructs-from-pr-block` costs US$0.31–0.38 per run against a US$0.30 target. No Decision Log row accepts this.
3. **Plan checklist** (`specs/loop-state-in-pr/plan/00-overview.md`). The Conventions and the Delivery Checklist name lint docstring item `12.`. On `main` the loop-state check is item `15.` (`scripts/lint_plugin.py` module docstring).
4. **Wording** (same spec, §3.3). Runtime rows 3 and 4 do not carry the "review only" note that EC-11 and EC-23 carry for the same behaviour.
5. **P150-scan map** (`odd/P150-scan/map.md`). North-star SC-2 still requires "green 3/3 on the branch" from a smoke eval. D-8 of that map made the header scan best-effort and retagged its eval `backlog-header-scan` as `manual`.

**Who has the problem:** the maintainer and the quality gate. The gate reads these artifacts as the governing contract of the loop-state code. When the artifacts are false, future gate runs and reviews of that code mislead. **Why now:** plugin 1.5.0 is released. Under P150-text-gate-1, mismatches like these are reported as artifact notes, not failures. The item was deferred until then, so it can now be closed.

### 1.1 Constraints

- **Hard:**
  - **Text only.** The deliverable MUST edit only `specs/loop-state-in-pr/spec.md`, `specs/loop-state-in-pr/plan/00-overview.md` and `odd/P150-scan/map.md`. The `specs/loop-state-spec-cleanup/` artifacts are also allowed.
  - **No behaviour change.** `skills/`, `agents/`, `scripts/`, `references/`, `templates/` and `evals/` MUST NOT change: `git diff --stat main -- skills agents scripts references templates evals` is empty.
  - **Append, never rewrite history.** New Decision Log rows MUST be appended after the last existing row, continuing the numbering. They go after D-22 in `specs/loop-state-in-pr/spec.md` and after D-10 in `odd/P150-scan/map.md`. Existing Decision Log rows, Learnings Log rows and evidence text (`specs/loop-state-in-pr/red-green.md`) MUST NOT change.
  - **Map scope.** In `odd/P150-scan/map.md` only two edits are allowed: the SC-2 row of the north-star success-criteria table (§1.2, line 16) and the appended Decision Log row. The Learnings rows, D-8 and D-10 stay byte-identical.
  - **Map authority.** The map edit changes a north-star criterion outside an `agentic-odd-map` refine. It does so on the authority of the map's D-8. The PR MUST list it under **Needs human attention**.
  - **Dedupe is out of scope.** The `pending_sync` dedupe option (one queued entry per item and operation) MUST NOT be applied. It is recorded as Open Question 1 of this spec and as Open Question 4 of `specs/loop-state-in-pr/spec.md`.
  - English only. No other project is named. No absolute path of the maintainer's machine appears in any file.
- **Soft:** none.

### 1.2 Success Criteria

| # | Criterion | Metric | Verification Method |
|---|-----------|--------|---------------------|
| SC-1 | Every NFR-2 row is true for `skills/agentic-backlog/SKILL.md` on `main` | The NFR-2 paragraph and table equal §3.4 E-1 and E-2 verbatim. The `PR body`, `Edit PR body`, `Create label`, `Labels on a PR` and `Collaborator permission` rows give `Q_b + 1`, `Q_b + 1`, `2 × (Q_b + 1)`, `Q_l + 2` and `C` | Inspection: compare the table with SKILL.md "File source" → **Writing**, "Remote operations" → **Unsynced GitHub writes**, tick start "retry `pending_sync` writes", and Step 1b **Unblock from the PR** |
| SC-2 | A Decision Log row accepts the measured NFR-1 cost | `grep -cF '| D-24 |' specs/loop-state-in-pr/spec.md` prints `1`, and that row names `$0.31` and `$0.38` | Inspection |
| SC-3 | The plan's Conventions and Delivery Checklist are true on `main` | In `specs/loop-state-in-pr/plan/00-overview.md`: `grep -cF 'docstring item \`12.\` goes right after item 11' …` prints `0`; `grep -cF 'docstring item \`15.\` goes right after item 14' …` prints `1`; `grep -cF 'lists item \`15.\`' …` prints `1`. `scripts/lint_plugin.py` docstring item 15 is the loop-state contract. The A-12 line of "Assumptions this plan fixes" (`the lint module docstring item \`12.\` (Step 1.1)`) is a historical record of what was fixed at execution time and stays unchanged (D-9; spec D-20 of `specs/loop-state-in-pr/spec.md` covers older numbers) | Inspection plus grep |
| SC-4 | §3.3 runtime rows 3–4 carry the review-only note | `grep -cF` of each complete `new` row of E-4 and E-5 prints `1` in `specs/loop-state-in-pr/spec.md` | grep |
| SC-5 | Map SC-2 is review-only / non-gating and cites D-8. Nothing else in the map changes except the appended D-11 row | `git diff main -- odd/P150-scan/map.md` shows exactly one changed line (SC-2) and one added line (D-11) | Inspection of the diff |
| SC-6 | No behaviour change and no lint regression | The diff of the six protected directories is empty. `python3 -I scripts/lint_plugin.py` exits 0 | Test: the two commands |

### 1.3 Glossary

| Term | Definition |
|------|-----------|
| `Q_b` | For one item at tick start: the number of `pending_sync` entries with that `item` and `op: pr-state-block` |
| `Q_l` | For one item at tick start: the number of `pending_sync` entries with that `item` and `op: pr-label-remove` |
| `C` | For one item in a tick: the number of comments on its PR that pass the `author_association` and first-line checks of Step 1b's **Unblock from the PR** pre-step (the skill does not order the `blocked_at` check before the permission read) |
| Worst case | The largest number of calls a reading of the skill text allows. Where the text is ambiguous, this is the reading that allows more calls |

## 2. Chosen Solution

Edit the three artifacts so that each statement is true for `main`. The edits are text replacements and appended rows, given verbatim in §3.4 (E-1 to E-12; E-8 is a no-op). In total these are 15 exact-string operations: E-1, five row replacements for E-2, E-3, E-4, E-5, E-6, E-7, E-9, E-10, E-11 and E-12. E-6, E-7 and E-12 are inserts, applied as "anchor → anchor + newline + new text". Their anchors are the D-22 row, Appendix B question 3, and the map's D-10 row. The `old` text of E-1 is a prefix of its `new` text, so a re-run MUST check for the `Q_b` definition sentence before applying E-1 again. The NFR-2 bounds become per-tick formulas in `Q_b`, `Q_l` and `C`. A note states that the queues have no cap across ticks, and that the cap (dedupe) is an open question for the requester.

### 2.1 Why This Solution

The hard constraints forbid narrowing the skill. That leaves rewriting the bounds as the only route to input success criterion 1. Fixed numbers would be false while the queues are uncapped, so formulas are the only true form. Making the NFR-1 case cheaper would change `evals/`, which is forbidden, so the overrun is accepted.

### 2.2 Key Design Decisions

| # | Decision | Choice | Rationale | Source |
|---|----------|--------|-----------|--------|
| 1 | Problem framing (Phase 1) | As §1. All five input groups are in scope; skill narrowing is excluded | The triage's first constraint names `00-overview.md` (group 3), and group 4 is a spec.md text fix inside the scope | self-decided (D-1) |
| 2 | Form of the NFR-2 bounds | Per-tick formulas in `Q_b`, `Q_l`, `C`, plus a growth note (`Q_b` ≤ +1 and `Q_l` ≤ +2 per tick, no cap across ticks) | Fixed numbers are false while queues are uncapped. Narrowing the skill is forbidden | self-decided (D-2) |
| 3 | Create label counted on a failed block write | Yes, conservative | The skill does not say whether the ensure is skipped when the write fails. A bound must cover both readings | self-decided (D-3) |
| 4 | NFR-1 overrun | Accepted in spec D-24; NFR-1 threshold cell points to it | Making the case cheaper changes `evals/` (forbidden) | from-input (D-4) |
| 5 | Plan item number | Docstring item `15.`, right after `14.`, citing spec D-19, D-20 and D-25 | `scripts/lint_plugin.py` docstring lists the loop-state contract as item 15 | from-evidence (D-5) |
| 6 | Map SC-2 wording | Review-only / non-gating on the `manual` case `backlog-header-scan`, citing D-8 | `evals/backlog-header-scan/prompt.md` has `tags: [manual, backlog]`; map D-8 | self-decided (D-6) |
| 7 | Verification | Lint plus grep/diff inspection; no eval run | Text-only edits; triage constraint | from-input (D-7) |

### 2.3 Decision Validation Table

| Assumption | Evidence / Source | How to falsify | Impact if wrong |
|------------|-------------------|----------------|-----------------|
| A failed `pending_sync` retry keeps its entry and appends no new one | SKILL.md **Unsynced GitHub writes**: "A successful retry drops the entry"; no rule appends on a failed retry | Find a rule in SKILL.md that re-queues on a failed retry | The growth note (`Q_b` ≤ +1, `Q_l` ≤ +2 per tick) would be low |
| A successful `pr-state-block` retry ends the item's retries this tick | SKILL.md **Writing**: "a successful write drops every queued `pr-state-block` entry of that item" | — | None: `Q_b + 1` stays an upper bound |
| The label ensure fires on a tick-start retry | SKILL.md **Writing**: the ensure sentence ("When the block's `status` is `blocked` …") applies to the block write, and the retry is a block write | A rule limiting the ensure to End of tick | `Create label` would be over-counted (still a true bound) |
| "Collaborator permission" runs per comment | SKILL.md Step 1b: "its author's 'Collaborator permission' is …" per comment; no cache rule | A rule that caches the permission per author | `C` over-counts (still a true bound) |
| Docstring item 15 is the loop-state check | `scripts/lint_plugin.py` docstring "15. Loop-state contract" | Read the docstring | SC-3 wrong number |
| `backlog-header-scan` is `manual` | `evals/backlog-header-scan/prompt.md` `tags: [manual, backlog]` | Read the file | Map SC-2 text false |

## 3. Public API Contract

The "API" of this text-only change is the exact text of the edits. The implementer MUST apply each edit below verbatim.

### 3.1 Module Structure

```
specs/loop-state-in-pr/spec.md          # E-1..E-8: §3.3 rows 3–4, §5 NFR-1/NFR-2, Appendix A D-23..D-27, Appendix B Q4
specs/loop-state-in-pr/plan/00-overview.md  # E-9, E-10: docstring item 12 → 15
odd/P150-scan/map.md                    # E-11, E-12: SC-2 row, appended D-11
```

### 3.2 Types and Enums

N/A — no code.

### 3.3 Error Model

N/A — no runtime behaviour. The only failure modes are a lint failure and a protected-directory diff (§4.2).

### 3.4 Primary API

Each edit names the file, the exact current text (`old`), and the exact new text (`new`). `old` MUST match exactly once.

**E-1 — `specs/loop-state-in-pr/spec.md`, §5 NFR-2 intro paragraph.**

old:
```
NFR-2 call bounds. Calls are counted per item per tick, except the login lookup, which is per tick. A REST-fallback retry is one more attempt of the same operation and is not counted as a separate call. `pending_sync` retries at tick start are counted under the same rows. Operation names are the rows of "Remote operations" in `skills/agentic-backlog/SKILL.md`, except where noted.
```

new:
```
NFR-2 call bounds. Calls are counted per item per tick, except the login lookup, which is per tick. A REST-fallback retry is one more attempt of the same operation and is not counted as a separate call. `pending_sync` retries at tick start are counted under the same rows. Operation names are the rows of "Remote operations" in `skills/agentic-backlog/SKILL.md`, except where noted. The bounds use three per-item counts: `Q_b`, the item's queued `pr-state-block` entries at tick start; `Q_l`, its queued `pr-label-remove` entries at tick start; and `C`, the comments on its PR that pass the `author_association` and first-line checks of the pre-step (the skill does not order the `blocked_at` check before the permission read, so a comment older than `blocked_at` still counts). Each bound is a worst case: where the skill text allows more than one reading, the row counts the larger one. The skill appends to `pending_sync` and never replaces an entry. A successful `pr-state-block` write drops every queued `pr-state-block` entry of the item, a successful `pr-label-remove` retry drops only its own entry, and a failed retry keeps its entry. So `Q_b` grows by at most 1 per tick (an End-of-tick write that fails, or the queued write of a tick that stops before End of tick), and `Q_l` by at most 2 (a failed removal in the pre-step and a failed removal at End of tick). Neither queue has a cap across ticks: while the writes keep failing, the per-tick bounds grow by these amounts each tick (D-23; Appendix B, question 4).
```

**E-2 — `specs/loop-state-in-pr/spec.md`, §5 NFR-2 table rows.** Replace these five rows; the other rows stay unchanged.

old (row 1):
```
| PR body | Block write: read the body before the edit. Also in the tick-start retry of a queued `pr-state-block` | 2 (one in the tick-start retry, one at End of tick) |
```
new:
```
| PR body | Block write: read the body before the edit. In the tick-start retry, once per queued `pr-state-block` entry until one write succeeds; once at End of tick | `Q_b` + 1 |
```

old (row 2):
```
| Edit PR body | Block write: write the body back. Also in the tick-start retry of a queued `pr-state-block` | 2 (same split) |
```
new:
```
| Edit PR body | Block write: write the body back. Same triggers as "PR body" | `Q_b` + 1 |
```

old (row 3):
```
| Create label | End-of-tick block write, only when the block `status` is `blocked`: the existence check (`gh label list`), then the create when the label is missing. Not queued, not retried | 2 (one list, one create) |
```
new:
```
| Create label | Every block write whose block `status` is `blocked`, in the tick-start retry of a queued `pr-state-block` and at End of tick: the existence check (`gh label list`), then the create when the label is missing. Counted even when the block write itself fails. A failed create is recorded in the report; it is not queued | 2 × (`Q_b` + 1) (one list and one create per block write) |
```

old (row 4):
```
| Labels on a PR | Removing `agent:unblocked`: tick-start retry of a queued `pr-label-remove`; the pre-step when the item resumes; End of tick when the item became `blocked` | 3 (one per trigger) |
```
new:
```
| Labels on a PR | Removing `agent:unblocked`: once per queued `pr-label-remove` entry in the tick-start retry; once in the pre-step when the item resumes; once at End of tick when the item became `blocked` | `Q_l` + 2 |
```

old (row 10):
```
| Collaborator permission | Pre-step, per distinct comment author whose `/unblock` comment passes the `author_association`, first-line and `blocked_at` checks | 1 per such author (at most the number of distinct comment authors) |
```
new:
```
| Collaborator permission | Pre-step, once per comment that passes the `author_association` and first-line checks, whether or not it is later than `blocked_at`; the skill does not reuse a result for a second comment by the same author | `C` (one per such comment) |
```

**E-3 — `specs/loop-state-in-pr/spec.md`, §5 NFR-1 row.**

old:
```
| NFR-1 | Eval cost | The new smoke case stays cheap | ≤ $0.30 per run, `runs: 1`, no Bash | The eval report cost on the red and green runs |
```
new:
```
| NFR-1 | Eval cost | The new smoke case stays cheap | ≤ $0.30 per run, `runs: 1`, no Bash. Measured $0.31–$0.38 per run; the overrun is accepted (D-24) | The eval report cost on the red and green runs |
```

**E-4 — `specs/loop-state-in-pr/spec.md`, §3.3 runtime row 3.**

old:
```
| A block read finds an invalid block | It counts as no block, the reason goes into the report, and the branch step runs |
```
new:
```
| A block read finds an invalid block | It counts as no block, the reason goes into the report, and the branch step runs. Verification: review only (D-16). |
```

**E-5 — `specs/loop-state-in-pr/spec.md`, §3.3 runtime row 4.**

old:
```
| `gh api user` fails | No PR is a loop PR this tick. Reconstruction reads no block and its branch step uses "PR for a branch" unfiltered (the pre-change rule). The pre-step reads nothing. The failure is recorded as a fallback |
```
new:
```
| `gh api user` fails | No PR is a loop PR this tick. Reconstruction reads no block and its branch step uses "PR for a branch" unfiltered (the pre-change rule). The pre-step reads nothing. The failure is recorded as a fallback. Verification: review only (D-16). |
```

**E-6 — `specs/loop-state-in-pr/spec.md`, Appendix A.** Insert these five rows right after the D-22 row (before the blank line that precedes `## Appendix B`):

```
| D-23 | spec cleanup P150-state-spec (2026-12-17) | NFR-2 bounds still understated after D-22 | NFR-2 rewritten with per-tick bounds in `Q_b`, `Q_l` and `C`: "PR body" and "Edit PR body" `Q_b` + 1, "Create label" 2 × (`Q_b` + 1), "Labels on a PR" `Q_l` + 2, "Collaborator permission" `C`. A note states that `pending_sync` entries accumulate (append, never replace; `Q_b` at most +1 and `Q_l` at most +2 per tick, no cap across ticks). It also states that the label ensure fires on a tick-start retry, and that the permission is read once per comment, not once per author. The skill is unchanged: the option of one queued entry per item and operation is Appendix B, question 4. Supersedes the counts of D-21 and D-22 for these rows | from-evidence | `skills/agentic-backlog/SKILL.md` on `main`: File source **Writing**, Remote operations **Unsynced GitHub writes**, tick-start `pending_sync` retry, Step 1b **Unblock from the PR**. Spec `specs/loop-state-spec-cleanup/spec.md` |
| D-24 | spec cleanup P150-state-spec (2026-12-17) | NFR-1: `backlog-reconstructs-from-pr-block` costs more than $0.30 per run | Overrun accepted: measured $0.31–$0.38 per run (red $0.31; green $0.32–$0.33 on 2026-12-12, $0.36–$0.37 on 2026-12-13, $0.35–$0.38 on 2026-12-16; `red-green.md`). The case stays `smoke`, `runs: 1`, no Bash; it is not made cheaper, because that would change `evals/`. Residual cost: up to about $0.08 per smoke-suite run above the target | from-input | Backlog item P150-state-spec, group 2, and its triage review |
| D-25 | spec cleanup P150-state-spec (2026-12-17) | Plan docstring item number | `plan/00-overview.md` Conventions and Delivery Checklist name docstring item `15.` (the loop-state contract on `main`), right after item `14.`. Item `12.` was the number at delivery (D-19, D-20) | from-evidence | `scripts/lint_plugin.py` module docstring, item 15 |
| D-26 | spec cleanup P150-state-spec (2026-12-17) | §3.3 runtime rows 3–4 lacked the review-only note | Both rows now end "Verification: review only (D-16)", as EC-11 and EC-23 do for the same behaviour | from-evidence | D-16 |
| D-27 | spec cleanup P150-state-spec (2026-12-17) | P150-scan map SC-2 still required a gating smoke eval | `odd/P150-scan/map.md` north-star SC-2 restated as review-only (non-gating) on the `manual` case `backlog-header-scan`, citing the map's D-8; map D-11 records it. This changes a north-star criterion outside an `agentic-odd-map` refine, on the authority of map D-8, so the PR lists it under **Needs human attention** | from-input | Backlog item P150-state-spec, group 5 |
```

**E-7 — `specs/loop-state-in-pr/spec.md`, Appendix B.** Append after question 3 (as the last line of the appendix):

```
4. **One queued `pending_sync` entry per item and operation.** The skill appends `pr-state-block` and `pr-label-remove` entries and never replaces them, so the NFR-2 bounds grow with the queue (D-23). Keeping one entry per item and operation would cap "PR body", "Edit PR body" and "Create label" at their End-of-tick count plus one retry, and "Labels on a PR" at 3. Assumption adopted: no change; the skill stays as delivered and NFR-2 states the uncapped bounds. Impact if wrong: while GitHub writes keep failing, each tick's retry cost grows with the number of failed ticks, until a write succeeds. A follow-up backlog item would change the skill.
```

**E-8 — (reserved; no edit).** The §2.2 row 6 sentence "One block write per item per tick at End of tick (call bounds: NFR-2)" stays unchanged: it is true for End of tick and it points to NFR-2.

**E-9 — `specs/loop-state-in-pr/plan/00-overview.md`, Conventions.**

old:
```
    - docstring item `12.` goes right after item 11;
```
new:
```
    - docstring item `15.` goes right after item 14 (it was item `12.` when this plan was executed; renumbered by spec D-19 and D-20, recorded in spec D-25);
```

**E-10 — `specs/loop-state-in-pr/plan/00-overview.md`, Delivery Checklist.**

old:
```
the module docstring lists item `12.`
```
new:
```
the module docstring lists item `15.` (item `12.` at delivery; spec D-20, D-25)
```

**E-11 — `odd/P150-scan/map.md`, §1.2 SC-2 row (line 16).**

old:
```
| SC-2 | On a long backlog fixture (many done items, one item with no `id:`, one ready item last), the agent picks the ready item without an unranged or ranged Read of `backlog.md` | `tool_used` grader (Read, `input_match: '/cwd/backlog\.md'`, `max: 0`) red 3/3 on main, green 3/3 on the branch; item-name regex grader green 3/3 on the branch | test: `claude plugin eval . --case <new case> --runs 3` on main's skill and on the branch, same case files |
```
new:
```
| SC-2 | On a long backlog fixture (many done items, one item with no `id:`, one ready item last), the agent picks the ready item without an unranged or ranged Read of `backlog.md` (best-effort, D-8) | Review-only, non-gating (D-8): the `backlog-header-scan` case is tagged `manual` and is not in the smoke gate. Its `tool_used` grader (Read, `input_match: '/cwd/backlog\.md'`, `max: 0`) and item-name regex grader are recorded when the case is run by hand, never gated | review: `claude plugin eval . --case backlog-header-scan --runs 3` run by hand; results recorded, not gating (D-8, D-11) |
```

**E-12 — `odd/P150-scan/map.md`, §6 Decision Log.** Insert right after the D-10 row:

```
| D-11 | backlog item P150-state-spec (2026-12-17) | North-star SC-2 still read as a gating smoke eval (green 3/3) after D-8 (see D-10) | SC-2 restated as review-only (non-gating) on the `manual` case `backlog-header-scan`. Only the SC-2 row changes; the Learnings rows, D-8 and D-10 stay as written. This changes a north-star criterion outside an `agentic-odd-map` refine, on the authority of D-8; the PR lists it under **Needs human attention** | from-input | Backlog item P150-state-spec, group 5, and its triage review |
```

### 3.5 Configuration

N/A — no configurable parameters.

### 3.6 Configuration Validation Rules

N/A — no configuration.

### 3.7 Configuration Logging Format

N/A — no runtime.

## 4. Behavioral Contract

### 4.1 Core Flows

1. The implementer applies E-1 to E-7 to `specs/loop-state-in-pr/spec.md`, E-9 and E-10 to `plan/00-overview.md`, and E-11 and E-12 to `odd/P150-scan/map.md`. Each `old` text MUST match exactly once. If one does not, the implementer MUST stop and report the edit ID. It MUST NOT guess.
2. The implementer runs `python3 -I scripts/lint_plugin.py`. It MUST exit 0.
3. The implementer verifies SC-1 to SC-6 with the commands of §1.2 and the diff checks of §4.2.
4. The PR body (written by the invoking loop) MUST list the map SC-2 edit under **Needs human attention** (D-27).

### 4.2 Edge Cases

| # | Scenario | Expected Behavior |
|---|----------|-------------------|
| EC-1 | An `old` text matches zero or two times (the file changed on `main`) | Stop and report the edit ID. Do not apply a partial edit |
| EC-2 | The lint fails after the edits | Find which edit caused it, for example a broken link or anchor, and fix the text of that edit. Never edit `scripts/` |
| EC-3 | `git diff main -- skills agents scripts references templates evals` is not empty | Revert those changes. This is a hard-constraint violation |
| EC-4 | `git diff main -- odd/P150-scan/map.md` shows changes other than the SC-2 line and the added D-11 line | Revert the extra changes |
| EC-5 | Table pipes in the new text break the table | Every new row has the same number of `|` cells as its table's header, checked by inspection |

### 4.3 Concurrency and Thread Safety

N/A — text edits, single implementer.

### 4.4 Shutdown and Lifecycle

N/A — no runtime.

## 5. Non-Functional Requirements

N/A — no NFRs specified for this text change. NFR-1 and NFR-2 of `specs/loop-state-in-pr/spec.md` are its subject, not its requirements.

## 6. Internal Mapping

### 6.1 Dependency Mapping Table

| NFR-2 row | Source in `skills/agentic-backlog/SKILL.md` (on `main`) |
|----------------|------------------------|
| PR body / Edit PR body `Q_b` + 1 | File source **Writing** (End-of-tick write; failure queues `pr-state-block`; a retry rebuilds; a success drops every queued entry of the item); Remote operations **Unsynced GitHub writes** (append, a successful retry drops the entry); tick start "retry `pending_sync` writes (both sources)" |
| Create label 2 × (`Q_b` + 1) | File source **Writing**: "When the block's `status` is `blocked`, the loop also makes sure the repository has the label `agent:unblocked`" ("Create label"); **Creating is idempotent** (`gh label list` before create) |
| Labels on a PR `Q_l` + 2 | **Writing** (removal after the End-of-tick write when an item becomes `blocked`, failure queues `pr-label-remove`); Step 1b **Unblock from the PR** (removal on resume, failure queues); tick-start retry |
| Collaborator permission `C` | Step 1b **Unblock from the PR**, second bullet ("its author's 'Collaborator permission' is …", evaluated per comment) |

### 6.2 Error Wrapping Logic

N/A — no runtime errors.

## 7. Explored and Discarded

- **Narrow the skill to the old bounds (dedupe `pending_sync`)**: keep one queued entry per item and operation. Discarded because the triage constraints forbid any change under `skills/`. It is recorded as an open question.
- **Fixed numeric NFR-2 bounds with a footnote**: discarded because a fixed number is false while the queue is uncapped. Input success criterion 1 needs every row to be true.
- **Make `backlog-reconstructs-from-pr-block` cheaper**: discarded because it changes `evals/` (forbidden), and the measured cost is within about $0.08 of the target.
- **Retag the NFR-1 case as `manual`**: discarded because it changes `evals/`, and it would drop a behavioural test from the smoke gate.
- **Leave groups 3–4 for a later item**: discarded because the triage scope names `00-overview.md`, and both are one-line, zero-risk text fixes.
- **Rewrite map D-10 or the Learnings rows**: discarded because history is append-only (hard constraint).

## 8. Implementation Notes

### 8.1 Critical Behaviors

- Apply edits with exact-string replacement. Never retype a whole table.
- Appendix A rows go after D-22, and the map row goes after D-10. Never renumber existing rows.
- The `old` text of E-11 contains a backslash (`/cwd/backlog\.md`). Match it literally.
- The map's `Last refined` header stays unchanged (map scope constraint).
- Do not touch `specs/loop-state-in-pr/red-green.md`.

### 8.2 Dependency Initialization

N/A — no dependencies.

### 8.3 Documentation Deliverables

| Document | Content | Location |
|----------|---------|----------|
| Loop-state spec | E-1 to E-7 | `specs/loop-state-in-pr/spec.md` |
| Loop-state plan overview | E-9, E-10 | `specs/loop-state-in-pr/plan/00-overview.md` |
| P150-scan map | E-11, E-12 | `odd/P150-scan/map.md` |

No README, CHANGELOG or skill documentation changes: the behaviour is unchanged.

## 9. Spec Validation Checklist

- [x] Every requirement uses RFC 2119 keywords (MUST/SHOULD/MAY)
- [x] Every success criterion has a verification method
- [x] Every configurable parameter has a default and valid range (N/A — none)
- [x] Every error type specifies when it is returned (§4.2)
- [x] Every public function specifies its error conditions (each edit: EC-1)
- [x] No vague qualifiers remain
- [x] No undefined terms — all domain terms are in the Glossary
- [x] No TBDs or [NEEDS CLARIFICATION] markers remain
- [x] No contradictions between sections
- [x] The spec is self-contained: an engineer can implement without asking questions
- [x] All edge cases are explicitly addressed
- [x] All explored alternatives are documented with rejection reasons

### Requirements traceability

| # | Original Requirement | Category | Addressed By |
|---|---------------------|----------|--------------|
| R-1 | Group 1: NFR-2 bounds match the skill's worst cases | Functional | D-2, D-3; E-1, E-2, E-6 (D-23), E-7 |
| R-2 | Group 2: accept the NFR-1 overrun | Functional | D-4; E-3, E-6 (D-24) |
| R-3 | Group 3: plan checklist names item 15 | Functional | D-5; E-9, E-10, E-6 (D-25) |
| R-4 | Group 4: §3.3 rows 3–4 review-only note | Functional | E-4, E-5, E-6 (D-26) |
| R-5 | Group 5: map SC-2 review-only per D-8 | Functional | D-6; E-11, E-12, E-6 (D-27) |
| R-6 | Text only; protected dirs unchanged | Constraint | §1.1; SC-6; EC-3 |
| R-7 | Append-only history | Constraint | §1.1; §8.1 |
| R-8 | Map: only SC-2 row; Needs human attention | Constraint | §1.1; SC-5; §4.1 step 4 |
| R-9 | Dedupe out of scope → Open Questions | Constraint | E-7; Appendix B Q1 |
| R-10 | Verification: lint exit 0 + inspection | Constraint | D-7; SC-6 |

## Appendix A. Decision Log

| ID | Phase | Question | Decision | Source | Rationale / advisor notes |
|----|-------|----------|----------|--------|---------------------------|
| D-1 | 1 | Problem framing, assumptions, classification, criteria, glossary, NFRs | As §1. The one contradiction (input "or narrow the skill" vs. the no-skill-change constraint) is resolved by the hard constraint. All five groups are in scope. No NFRs of its own | self-decided | No advisor configured |
| D-2 | 2 | Form of the NFR-2 bounds | Per-tick formulas in `Q_b`, `Q_l`, `C`, plus a growth note | self-decided | Fixed numbers are false while the queues are uncapped |
| D-3 | 2 | Count "Create label" when the block write fails? | Yes (worst case) | self-decided | The skill text does not exclude it |
| D-4 | 2 | NFR-1 overrun | Accept, in spec D-24 | from-input | Triage constraint; `evals/` is frozen |
| D-5 | 2 | Docstring item number | `15.` | from-evidence | `scripts/lint_plugin.py` docstring |
| D-6 | 2 | Map SC-2 wording | Review-only / non-gating on the `manual` case, citing D-8 | self-decided | `evals/backlog-header-scan/prompt.md` tags |
| D-7 | 2 | Verification | Lint plus inspection; no eval | from-input | Triage constraint |
| D-8 | 3 | Spec review | Checklist passed; write the spec | self-decided | Least certain: D-3 (conservative reading chosen) |
| D-9 | 4 | plan-agent gap: SC-3 required no `docstring item \`12.\`` in the plan, but the historical A-12 line (`plan/00-overview.md`, "Assumptions this plan fixes") also matches | SC-3 narrowed to the Conventions and Delivery Checklist lines. A-12 stays as a historical record; no 13th edit. Also: SC-4 made exact, §2 edit count and the insert anchors stated | self-decided | The input names only the Delivery Checklist and the Conventions. History is append-only; spec D-20 of the loop-state spec covers older numbers |
| D-10 | 5 | Implementation review: `C` required the `blocked_at` check, but SKILL.md Step 1b lists the "Collaborator permission" check before the `createdAt` / `blocked_at` check, so the permission read can happen for a comment older than `blocked_at` | `C` counts comments that pass the `author_association` and first-line checks only (Glossary, E-1 and E-2 row 10 new text, applied verbatim to the loop-state spec) | self-decided | NFR-2 counts the larger reading; the narrower `C` was not a true bound |

## Appendix B. Open Questions for the Requester

1. **`pending_sync` dedupe (one queued entry per item and operation).** It would cap the retry cost and restore fixed NFR-2 bounds. Assumption adopted: out of scope; the skill stays as delivered, and NFR-2 states uncapped per-tick bounds. Impact if wrong: a follow-up item must change `skills/agentic-backlog/SKILL.md` and then tighten NFR-2 again.
2. **Map north-star edit outside a refine.** SC-2 of `odd/P150-scan/map.md` is changed on the authority of D-8, not by `agentic-odd-map`. Assumption adopted: D-8 (a maintainer decision) is sufficient authority, and the PR flags it under **Needs human attention**. Impact if wrong: the maintainer reverts the SC-2 row and D-11 and runs an `agentic-odd-map` refine instead.
