# Spec — Dependency proposals and GitHub dependencies

## 1. Problem Statement

`specs/backlog-dependencies/spec.md` delivered `depends_on` for the file source. Two gaps remain. When a backlog uses dependencies and a person forgets to write one, the loop starts the item too early and nobody is asked. A `github:<label>` backlog cannot declare dependencies at all.

### 1.1 Constraints

- **Hard:** a backlog with no `depends_on` field and no `depends-on:` label behaves exactly as before. Two exceptions: a label that starts with `depends` is reserved for this feature, and every split creates `parent:<n>` labels.
- **Hard:** a mistake in a declaration or a missing piece of data never starts an item early and silently.
- **Hard:** the loop never writes the backlog file, and never sets a `depends-on:` label.
- **Hard:** `skills/agentic-backlog/SKILL.md` does not grow (it is at its size ceiling). Only its dependency trigger line changes: a non-empty `dep_proposals` fires it too, so that a proposal still holds when no `depends_on` line is left.
- **Hard:** the helper keeps its pinned standard-library imports and parses as Python 3.8.
- **Soft:** eval cost stays low: script behaviour is verified by self-tests, not by evals.

### 1.2 Success Criteria

| # | Criterion | Verification |
|---|-----------|--------------|
| SC-1 | `check` prints `deps: unanalyzed <id>` only for an eligible listed item with no field and no recorded proposal, and only when some item declares the key; never for a split child | self-test |
| SC-2 | A recorded proposal makes the item wait on its unfinished ids; a written field (any value, `[]` included) overrides it | self-test |
| SC-3 | A proposed edge that would close a cycle is ignored and reported; unknown and self ids in a proposal are ignored | self-test |
| SC-4 | With `--issues`, `depends-on:<n>` and `depends-on:none` labels give the same eligibility rules as the file field | self-test |
| SC-5 | A closed issue without `agent:done` keeps its dependents waiting; an `agent:split` parent with a child not done, or with no `parent:` child at all, is not finished | self-test |
| SC-6 | Label errors and a truncated list give `deps: error` and a non-zero exit | self-test |
| SC-7 | `triage-agent` adds `Missing dependency` only when it is given candidates | eval `triage-missing-dependency` |
| SC-8 | With no field and no label anywhere, the output of `check` is unchanged; on fixtures that mix declared and undeclared items the only new lines are `deps: unanalyzed` | existing self-tests |

### 1.3 Glossary

| Term | Definition |
|------|------------|
| Declared | The item has a `depends_on` key (file) or a `depends-on:` label (GitHub), whatever its value |
| Proposal | Ids that triage named for an undeclared item, waiting for a person to confirm |
| Listed item | An item of the backlog file, or an issue of the source label. A split child recorded only in `state.json` is not listed |

## 2. Chosen Solution

The helper stays the only judge of eligibility. It gains proposals (read from `state.json`), a list of items that may receive one, and a second input form for GitHub issues. The loop rules go in `references/backlog-dependencies.md`, which wins over the skill; `references/backlog-github-source.md` gets the trigger for GitHub. `triage-agent` gets one optional Result field.

### 2.1 Why This Solution

It keeps every graph decision deterministic and self-tested at no cost, and needs no change to the capped skill.

### 2.2 Key Design Decisions

| # | Decision | Choice | Source |
|---|----------|--------|--------|
| D-1 | Who decides which item may get a proposal | The helper (`deps: unanalyzed <id>`, an extra line beside `eligible`) | advisor-reviewed |
| D-2 | Where a proposal lives | Top-level `dep_proposals` in `state.json`, no item entry, for both sources | advisor-reviewed |
| D-3 | Proposal with nothing left to wait on | Record it, rerun the check, continue with the Triage Result already in hand | advisor-reviewed |
| D-4 | GitHub parentage | A `parent:<n>` label that the loop sets on each split child. Not a body line: it can be deleted by the author, and a missing line would finish the parent early. Not the native `parent` field: it needs sub-issues and a recent `gh` | advisor-reviewed |
| D-5 | Truncated issue list | 1000 entries or more is an error | advisor-reviewed |
| D-6 | Map on GitHub | No PR links | self-decided |

### 2.3 Decision Validation Table

| Assumption | Evidence | How to falsify | Impact if wrong |
|------------|----------|----------------|-----------------|
| `gh issue list --json number,state,labels,title` works | `gh issue list --json x` prints these fields | run it | GitHub dependencies error out; nothing starts early |
| Labels need triage rights | GitHub permission model | — | a third party could only add waiting |
| `backlog-github-source.md` is read every GitHub tick | its own first paragraph | — | trigger not seen |

## 3. Public API Contract

### 3.1 Module Structure

| File | Change |
|------|--------|
| `scripts/agentic_backlog_deps.py` | `Node.declared`; `State.proposals`; `parse_issues`; `--issues`; self-test cases |
| `references/backlog-dependencies.md` | proposal rules; GitHub section |
| `references/backlog-github-source.md` | dependency trigger; `parent:<n>` at SPLIT |
| `agents/triage-agent.md` | optional `Missing dependency` field |
| `scripts/lint_plugin.py` | pins and required self-test case names of check 21 |
| `README.md`, `CLAUDE.md` | `Item dependencies` section; check 21 sentence |
| `evals/triage-missing-dependency/` | new case |
| `skills/agentic-backlog/SKILL.md` | dependency trigger line |
| `evals/triage-contract-change-routes-sdd/` | `no-missing-dependency` grader |

### 3.2 State

```json
"dep_proposals": { "BL-004": ["BL-002"] }
```

Missing or `null` is empty. A value that is not an object of arrays of strings is `deps: error read state: …` (exit 4).

### 3.3 Command

```
agentic_backlog_deps.py check (--backlog <file> | --issues <json>) --state <file> [--map <file>]
```

Exactly one of `--backlog` and `--issues` (else usage, exit 2). `--map` must not be an input file.

`--issues` is a JSON array: either the output of `gh issue list --json number,state,labels,title` or of REST `repos/{o}/{r}/issues`. `number` is an integer ≥ 1; `state` is `open` or `closed` in any case; `labels` is an array of objects with a string `name`; an entry with a `pull_request` key is dropped. Anything else, or 1000 entries or more, is `deps: error read issues: …` (exit 4).

Mapping of an issue to a node:

- id = the number as text; listed; order = ascending number (the loop's oldest first).
- `depends-on:<n>` → a dependency; `depends-on:none` → declared, none. `<n>` that is not digits, or `none` together with an id, is `deps: error syntax <id> (labels)` (exit 3). Any `depends-on:` label makes the item declared.
- A mistyped dependency label (any other label that starts with `depends`) is `deps: error syntax <id> (labels)` (exit 3).
- `parent:<n>` → parent `<n>` (parent and child rules of the file source apply). A child inherits its parent's dependencies. Two `parent:` labels, a non-numeric one, a parent loop, or an open issue with no `agent:*` status whose parent is not in the list is `deps: error read issues: …`.
- Status: `agent:done` → `done`; else closed → `closed`; else the `agent:*` label without its prefix; `agent:unblocked` → `ready`; no `agent:*` label → no entry. With several, `done` wins, then any other than `split`, then `split`.
- A closed or done issue is never eligible. `hold` does not exist on GitHub.
- From `--state`, only `dep_proposals` and `inflight` are used.
- There is no archive file.

### 3.4 Output

Added lines:

| Line | When |
|------|------|
| `deps: unanalyzed <id>` | Right after that item's `deps: eligible` line, when the item is listed, undeclared, has no parent, has no `dep_proposals` entry, and at least one item declares |
| `deps: waiting <id> on <dep> (<status>, proposed)` | As the existing waiting line, `, proposed` on each proposed dependency |
| `deps: proposal ignored <id> on <dep> (cycle)` | The proposed edge closes a cycle with declared edges and earlier proposals |

- A proposal counts only while its item is undeclared and listed. A split child inherits its parent's proposal as it does declared dependencies.
- Proposals never raise an error and never change the exit status.
- Proposals are applied in item order; within one item in the recorded order.
- The status of a closed, not-done issue prints as `closed, not done`.

### 3.5 Map

As `specs/backlog-dependencies/spec.md` 3.5. Proposed edges are drawn dotted. On GitHub there are no PR links.

## 4. Behavioral Contract

### 4.1 Proposals (both sources)

1. In Step 3, when the chosen item has a `deps: unanalyzed` line, give `triage-agent` the candidates: id and title of every other listed item that is not finished or done (GitHub: open issues only), at most 50.
2. No `Missing dependency` in the result, or `n/a`: proceed as today.
3. Otherwise keep only ids that are candidates. None left: proceed as today.
4. Write `dep_proposals[<id>]`, set no status and no item entry, append the Triage Result to the report, and put in the response text: `dependency proposed: <id> on <dep>, … — confirm by writing depends_on in the item ([] rejects)`. On GitHub the sentence names the labels `depends-on:<n>` / `depends-on:none`, and the loop also posts it once as an issue comment.
5. Rerun the check. If `<id>` is still `deps: eligible`, continue Step 3 with that Triage Result; do not triage again. Otherwise take the next item as usual; each pass records one proposal, so the step ends.
6. A verdict `NEEDS_INPUT` is handled as today and records no proposal.
7. The loop never removes a `dep_proposals` entry.

### 4.2 GitHub source

- **Trigger** (in `backlog-github-source.md`): when an issue the tick listed has a label that starts with `depends` (mistyped spellings included) or with `parent:`, or `state.json` has a non-empty `dep_proposals`, read `references/backlog-dependencies.md` at once.
- **Fetch.** Before every check and map run, write `.agentic-backlog/issues.json` from `gh issue list --label <label> --state all --limit 1000 --json number,title,state,labels`; REST fallback `gh api "repos/{o}/{r}/issues?labels=<label>&state=all&per_page=100" --paginate`. A failed fetch counts as a failed check.
- **SPLIT.** Each child issue also gets the label `parent:<parent number>` (created when missing), for every split, with or without dependencies, so that a later dependency sees the children.

### 4.3 Edge Cases

| # | Case | Behavior |
|---|------|----------|
| EC-1 | Split made before this change (no `parent:` labels) | Parent never finishes; dependents wait on it (`split`). A person adds the labels |
| EC-2 | Dependency on an issue without the source label | `deps: error unknown` — no new item |
| EC-3 | Person writes the field after a proposal | Field used; item triaged again, without candidates |
| EC-4 | Proposed dependency already done | No wait; no second triage |

## 5. Non-Functional Requirements

No new time limit: the existing 120-second timeout applies. The helper never uses or prints issue body text.

## 6. Internal Mapping

N/A — covered in 3.3.

## 7. Explored and Discarded

- **State entry `needs-input` for a proposal** — Discarded: writing the field would not release it, and Step 2 and resume rules would apply.
- **`Parent: #<n>` body line** — see D-4.
- **Model judges "uses depends_on"** — Discarded: the helper decides it exactly.
- **PR links on the GitHub map** — Discarded: needs a second remote call.

## 8. Implementation Notes

### 8.1 Critical Behaviors

- `depends_on: []` must count as declared; today it is indistinguishable from an absent key in `Node`.
- The status `ready` from `agent:unblocked` and `closed` must not make an item eligible unless there is no state entry.

### 8.3 Documentation Deliverables

README `Item dependencies`: proposals, GitHub labels (including `parent:<n>`), no PR links on the GitHub map, GitHub labels only on GitHub-hosted repositories, the 1000-issue limit.

## 9. Spec Validation Checklist

Checked: criteria have verification methods; edge cases listed; no open TBD.

## Appendix A. Decision Log

D-1 to D-6 above. One consultation covered Phase 1 and 2 together.

## Appendix B. Open Questions for the Requester

None.
