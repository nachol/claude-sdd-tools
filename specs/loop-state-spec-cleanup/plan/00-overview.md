# Implementation Plan — Loop-state spec cleanup (P150-state-spec)

Governing spec: `specs/loop-state-spec-cleanup/spec.md` (read §1.1, §1.2, §3.4, §4 and Appendix A D-9 before starting).

This is a **simple plan**: one sequential phase of three steps, one per target file, then a verification pass in the Delivery Checklist. It is a text-only change. The spec lists edits E-1 to E-12 (E-8 is a no-op), which are 15 exact-string operations:

| File | Operations |
|------|------------|
| `specs/loop-state-in-pr/spec.md` | E-1, E-2 (five rows), E-3, E-4, E-5, E-6 (insert), E-7 (insert) = 11 |
| `specs/loop-state-in-pr/plan/00-overview.md` | E-9, E-10 = 2 |
| `odd/P150-scan/map.md` | E-11, E-12 (insert) = 2 |

## Execution Order

```
Step 1.1 (loop-state spec.md) ──► Step 1.2 (loop-state plan 00-overview.md) ──► Step 1.3 (P150-scan map.md) ──► Delivery Checklist (lint + SC-1..SC-6)
```

The three steps touch disjoint files and could technically run in any order. They are kept sequential because D-25 (inserted by E-6 in Step 1.1) explains the E-9/E-10 renumbering of Step 1.2, and D-27 (also E-6) explains the map edit of Step 1.3. A reader of the intermediate tree then always finds the Decision Log row before the edit it justifies.

## Phases

| Phase | File | Type | Description |
|-------|------|------|-------------|
| 1 | `00-overview.md` (this file) | Sequential | Apply E-1..E-12 to the three artifacts, then verify |

## Dependencies Graph

```
spec §3.4 E-1..E-7 ──► Step 1.1 ──┐
spec §3.4 E-9, E-10 ─► Step 1.2 ──┼──► Delivery Checklist (lint, SC-1..SC-6, protected-dir diff)
spec §3.4 E-11, E-12 ► Step 1.3 ──┘
```

## Conventions

- **Exact-string replacement only.** Apply each operation with the Edit tool (or an equivalent exact-string replace). Copy `old_string` and `new_string` byte for byte from the fenced blocks in spec §3.4. Never retype text from memory, never paraphrase, and never rewrite a whole table or paragraph around an edit.
- **Uniqueness guard (spec EC-1).** Each `old` text and each insert anchor MUST match exactly once. The Edit tool refuses non-unique or missing matches. That refusal, or a `grep -cF` count other than `1`, means: **stop, do not apply a partial edit, report the edit ID** (for example `E-2 row 4`). Never guess an alternative match.
- **Inserts are anchor replacements.** E-6, E-7 and E-12 are applied as `old = <anchor line>` → `new = <anchor line> + "\n" + <inserted block>`. The anchors are full existing lines:
  - E-6: the line starting `| D-22 | quality-gate fix pass (2026-12-16) | NFR-2 rewritten from the delivered skill |` in `specs/loop-state-in-pr/spec.md` (Appendix A, last row, followed by a blank line and `## Appendix B`).
  - E-7: the line starting `3. **Loop login in cloud environments.**` in `specs/loop-state-in-pr/spec.md` (Appendix B, last line of the file).
  - E-12: the line starting `| D-10 | deliver/O-01 | Gate 2: backlog changes after O-01 |` in `odd/P150-scan/map.md` (§6 Decision Log, last row).
  Copy the whole anchor line from the file itself (Read tool), not from this plan. The anchor line stays byte-identical in `new`.
- **E-1 is not self-guarding.** Its `old` text is a prefix of its `new` text, so it still matches after it is applied. Before applying E-1, run `grep -cF 'The bounds use three per-item counts' specs/loop-state-in-pr/spec.md`: `0` → apply; `1` → E-1 is already applied, skip it; anything else → stop and report `E-1`.
- **Append-only history.** Decision Log rows are only added: D-23..D-27 after D-22 in the loop-state spec, D-11 after D-10 in the map. No existing Decision Log, Learnings Log or Appendix row is edited or renumbered.
- **Files that may change:** `specs/loop-state-in-pr/spec.md`, `specs/loop-state-in-pr/plan/00-overview.md`, `odd/P150-scan/map.md`, and `specs/loop-state-spec-cleanup/`. Nothing else.
- **Files that MUST NOT change:** `skills/`, `agents/`, `scripts/`, `references/`, `templates/`, `evals/`, `specs/loop-state-in-pr/red-green.md`, the A-12 line of the loop-state plan's "Assumptions this plan fixes" (`  - the lint module docstring item \`12.\` (Step 1.1);`, kept as history per spec D-9), and the map's `Last refined` header, Learnings rows, D-8 and D-10.
- **E-8 is a no-op.** The §2.2 row 6 sentence of the loop-state spec stays unchanged.
- **Commands.** Run them from the repository root (`<repo>`). Run Python only as `python3 -I -B`, except for the lint gate `python3 -I scripts/lint_plugin.py`. No eval run (spec D-7).
- **No absolute machine paths** in any file; write `<repo>` when a root is needed. All content is in English. Never commit, push or change branches.
- **Defensive contract for text artifacts.** These Markdown files have no code symbols. Their exposed "format" is the Markdown tables that the quality gate and lint read. Each step declares the contract of the file it edits: what is checked before editing, what makes the step stop, and what stays invariant.

---

## Step 1.1 — Apply E-1..E-7 to the loop-state spec

**Goal:** Make NFR-1, NFR-2, §3.3 runtime rows 3–4, Appendix A and Appendix B of the loop-state spec true for `main`, using the 11 exact-string operations of spec §3.4 E-1..E-7.

**File(s):** `specs/loop-state-in-pr/spec.md`

**Types/Signatures:**

```text
Operations (apply in this order; source = spec §3.4 fenced blocks):
  E-1        §5 NFR-2 intro paragraph          replace (idempotence check first, see Conventions)
  E-2 row 1  NFR-2 table "| PR body |"           replace
  E-2 row 2  NFR-2 table "| Edit PR body |"      replace
  E-2 row 3  NFR-2 table "| Create label |"      replace
  E-2 row 4  NFR-2 table "| Labels on a PR |"    replace
  E-2 row 10 NFR-2 table "| Collaborator permission |"  replace
  E-3        §5 NFR table "| NFR-1 |" row        replace
  E-4        §3.3 runtime row "| A block read finds an invalid block |"  replace
  E-5        §3.3 runtime row "| `gh api user` fails |"                 replace
  E-6        Appendix A: insert D-23..D-27      anchor = D-22 row
  E-7        Appendix B: append question 4       anchor = question 3 line
```

```text
specs/loop-state-in-pr/spec.md (persisted Markdown, read by the quality gate)
  Validates:  each old text / anchor → grep -cF count == 1 before its operation
              (E-1: 'The bounds use three per-item counts' count == 0 before applying)
  Fails with: count != 1 → stop, apply nothing further, report the edit ID (spec EC-1)
  Invariants: every byte outside the 11 operation spans is unchanged; D-1..D-22 and
              Appendix B questions 1–3 byte-identical; E-8 sentence unchanged;
              NFR-2 table rows have 3 cells, NFR table rows 5, §3.3 runtime rows 2,
              Decision Log rows 6 (spec EC-5)
```

**Implementation Notes:**
- E-2 replaces exactly five rows. The other NFR-2 table rows stay unchanged. Each E-2 `old` row is a whole table line. Match the whole line, not only the first cell: `| PR body |` alone would be ambiguous with other text in the file.
- The new rows contain backticks, `×` (U+00D7) and `$`. Copy them, do not retype them. A retyped `x` instead of `×` makes SC-1 inspection fail.
- E-6 inserts five lines (D-23..D-27) between the D-22 row and the existing blank line before `## Appendix B`. The blank line must stay. Check with the Read tool that `## Appendix B. Open Questions for the Requester` still follows one blank line after D-27.
- E-7: question 3 is the last line of the file. The new question 4 becomes the new last line. Keep the file's final newline state as it was (the anchor replacement does not touch what follows the anchor).
- E-3, E-4 and E-5 `old` texts are not prefixes of their `new` texts, so the Edit tool's uniqueness check guards against a double application. Only E-1 needs the explicit check.
- D-23 and D-27 contain `**Needs human attention**`. This is part of the verbatim text, not a heading.

**Done-when:** run from `<repo>`. Each command prints the value shown.
- `grep -cF 'The bounds use three per-item counts' specs/loop-state-in-pr/spec.md` → `1`
- `grep -cF '| PR body | Block write: read the body before the edit. In the tick-start retry' specs/loop-state-in-pr/spec.md` → `1`
- `grep -cF '| Edit PR body | Block write: write the body back. Same triggers as "PR body" | `Q_b` + 1 |' specs/loop-state-in-pr/spec.md` → `1`
- `grep -cF '2 × (`Q_b` + 1) (one list and one create per block write) |' specs/loop-state-in-pr/spec.md` → `1`
- `grep -cF 'once at End of tick when the item became `blocked` | `Q_l` + 2 |' specs/loop-state-in-pr/spec.md` → `1`
- `grep -cF '| `C` (one per such comment) |' specs/loop-state-in-pr/spec.md` → `1`
- `grep -cF '1 per such author' specs/loop-state-in-pr/spec.md` → `0`
- `grep -cF 'Measured $0.31–$0.38 per run; the overrun is accepted (D-24)' specs/loop-state-in-pr/spec.md` → `1`
- `grep -cF '| A block read finds an invalid block | It counts as no block, the reason goes into the report, and the branch step runs. Verification: review only (D-16). |' specs/loop-state-in-pr/spec.md` → `1`
- `grep -cF '| `gh api user` fails | No PR is a loop PR this tick. Reconstruction reads no block and its branch step uses "PR for a branch" unfiltered (the pre-change rule). The pre-step reads nothing. The failure is recorded as a fallback. Verification: review only (D-16). |' specs/loop-state-in-pr/spec.md` → `1`
- `grep -cE '^\| D-2[3-7] \| spec cleanup P150-state-spec \(2026-12-17\) \|' specs/loop-state-in-pr/spec.md` → `5`
- `grep -cF '| D-24 |' specs/loop-state-in-pr/spec.md` → `1`
- `grep -nE '^\| D-2[2-7] \||^## Appendix B' specs/loop-state-in-pr/spec.md` lists D-22, D-23, D-24, D-25, D-26, D-27, then `## Appendix B`, in that order on consecutive line numbers except for the one blank line before `## Appendix B`.
- `grep -cF '4. **One queued `pending_sync` entry per item and operation.**' specs/loop-state-in-pr/spec.md` → `1`, and `tail -n 1 specs/loop-state-in-pr/spec.md` starts with `4. **One queued`.
- `git diff --numstat main -- specs/loop-state-in-pr/spec.md` prints `15	9	specs/loop-state-in-pr/spec.md`. The 9 removed lines are E-1, the five E-2 rows, E-3, E-4 and E-5. The 15 added lines are those 9 replacements, the 5 rows D-23..D-27 and question 4. The insert anchors produce no `-` line because each anchor line is unchanged.

---

## Step 1.2 — Apply E-9 and E-10 to the loop-state plan overview

**Goal:** Make the Conventions and Delivery Checklist of the loop-state plan name lint docstring item `15.`, the loop-state contract on `main`.

**File(s):** `specs/loop-state-in-pr/plan/00-overview.md`

**Types/Signatures:**

```text
Operations (source = spec §3.4 fenced blocks):
  E-9   Conventions line "    - docstring item `12.` goes right after item 11;"  replace (4 leading spaces kept)
  E-10  Delivery Checklist fragment "the module docstring lists item `12.`"     replace (substring inside the checklist line)
```

```text
specs/loop-state-in-pr/plan/00-overview.md (persisted Markdown, read by the quality gate)
  Validates:  each old text → grep -cF count == 1 before its operation
  Fails with: count != 1 → stop, report E-9 or E-10 (spec EC-1)
  Invariants: the A-12 line "  - the lint module docstring item `12.` (Step 1.1);" (line 182 on the
              current tree) is byte-identical (spec D-9); every other byte is unchanged
```

**Implementation Notes:**
- E-9's `old` starts with four spaces, because it is a nested list item. The `new` text keeps the same four spaces. Copy both from the spec fenced block exactly.
- E-10's `old` is a fragment of the longer Delivery Checklist line that starts with `- [ ] All exported symbols have doc comments:`. Replace only the fragment. The rest of that line stays unchanged.
- Do not touch the A-12 line. It also contains `docstring item \`12.\``, which is why SC-3 greps the full Conventions phrase and not the bare fragment (spec D-9).

**Done-when:** run from `<repo>`:
- `grep -cF 'docstring item `12.` goes right after item 11' specs/loop-state-in-pr/plan/00-overview.md` → `0`
- `grep -cF 'docstring item `15.` goes right after item 14' specs/loop-state-in-pr/plan/00-overview.md` → `1`
- `grep -cF 'lists item `15.`' specs/loop-state-in-pr/plan/00-overview.md` → `1`
- `grep -cF '  - the lint module docstring item `12.` (Step 1.1);' specs/loop-state-in-pr/plan/00-overview.md` → `1` (A-12 kept)
- `git diff --numstat main -- specs/loop-state-in-pr/plan/00-overview.md` prints `2	2	specs/loop-state-in-pr/plan/00-overview.md`

---

## Step 1.3 — Apply E-11 and E-12 to the P150-scan map

**Goal:** Restate north-star SC-2 of the P150-scan map as review-only and non-gating, citing D-8, and record this in an appended D-11 row.

**File(s):** `odd/P150-scan/map.md`

**Types/Signatures:**

```text
Operations (source = spec §3.4 fenced blocks):
  E-11  §1.2 north-star row "| SC-2 | On a long backlog fixture …" (line 16)  replace
  E-12  §6 Decision Log: insert D-11                                         anchor = D-10 row
```

```text
odd/P150-scan/map.md (persisted Markdown, read by agentic-odd-map / odd-deliver and the gate)
  Validates:  E-11 old row and the D-10 anchor line → grep -cF count == 1 before each operation
  Fails with: count != 1 → stop, report E-11 or E-12 (spec EC-1)
  Invariants: only the SC-2 line changes and one line (D-11) is added; the header line with
              "Last refined: 2026-12-12", Learnings rows, D-1..D-10 and §4 trace rows
              (e.g. "| D-2 / SC-2 | Smoke eval with a long fixture | O-01 |") are byte-identical;
              SC-2 row has 4 cells, D-11 row has 6 cells (spec EC-5)
```

**Implementation Notes:**
- E-11's `old` contains a literal backslash: `/cwd/backlog\.md`. Match it literally. Do not escape it again and do not drop it. The `new` row contains the same literal backslash.
- The §4 trace row `| D-2 / SC-2 | Smoke eval with a long fixture | O-01 |` also mentions SC-2. It is out of scope (spec §1.1 map scope) and stays unchanged.
- E-12 inserts D-11 directly after the D-10 row. Whatever follows D-10 (the blank line and `## 7. Open Questions for the Requester`) stays in place.

**Done-when:** run from `<repo>`:
- `grep -cF '(best-effort, D-8) | Review-only, non-gating (D-8):' odd/P150-scan/map.md` → `1`
- `grep -cF 'red 3/3 on main, green 3/3 on the branch' odd/P150-scan/map.md` → `0`
- `grep -cF '| D-11 | backlog item P150-state-spec (2026-12-17) |' odd/P150-scan/map.md` → `1`
- `grep -nE '^\| D-1[01] \||^## 7\.' odd/P150-scan/map.md` lists D-10, D-11 on consecutive lines, then `## 7.` after one blank line.
- `git diff --numstat main -- odd/P150-scan/map.md` prints `2	1	odd/P150-scan/map.md` (SC-5: one changed line shows as one `-` and one `+`, plus one added `+` line for D-11).

---

## Handoff note (for the invoking loop, not an implementation step)

The PR is opened later by the invoking loop, not by this plan. Its body MUST list the `odd/P150-scan/map.md` north-star SC-2 edit (E-11, recorded as map D-11 and spec D-27) under **Needs human attention**. The edit changes a north-star criterion outside an `agentic-odd-map` refine, on the authority of map D-8 (spec §1.1 "Map authority", §4.1 step 4, Appendix B question 2). The implementer reports this note in its final result so that the loop carries it into the PR body.

## Delivery Checklist

- [ ] All steps completed and verified against their Done-when criteria
- [ ] No compiler/interpreter errors: `python3 -I scripts/lint_plugin.py` exits 0 (SC-6). If it fails, find the edit that broke it (for example a link or anchor) and fix that edit's text. Never edit `scripts/` (spec EC-2)
- [ ] All exported symbols have doc comments: N/A, no code symbols. Every new Decision Log row carries its Phase, Question, Decision, Source and Rationale cells (6 cells)
- [ ] No internal types leaked through public API: N/A, no code. No absolute machine path in any changed file: `git diff main -- specs/loop-state-in-pr odd/P150-scan | grep -cE '^\+.*/(home|Users)/[A-Za-z0-9_]'` → `0`, and `grep -rlE '/(home|Users)/[A-Za-z0-9_]' specs/loop-state-spec-cleanup` prints nothing (that folder may be untracked, so it is grepped directly)
- [ ] Code follows project conventions defined above. In particular:
  - [ ] Protected directories unchanged (SC-6, EC-3): `git diff --stat main -- skills agents scripts references templates evals` prints nothing, and `git status --porcelain -- skills agents scripts references templates evals` prints nothing
  - [ ] Evidence file unchanged: `git diff --stat main -- specs/loop-state-in-pr/red-green.md` prints nothing
  - [ ] Only allowed files changed: `git status --porcelain` lists only `specs/loop-state-in-pr/spec.md`, `specs/loop-state-in-pr/plan/00-overview.md`, `odd/P150-scan/map.md` and paths under `specs/loop-state-spec-cleanup/`
  - [ ] SC-1: inspection. The NFR-2 paragraph and the five rows equal spec §3.4 E-1/E-2 (Step 1.1 Done-when greps), and they agree with `skills/agentic-backlog/SKILL.md` File source **Writing**, Remote operations **Unsynced GitHub writes**, the tick-start `pending_sync` retry and Step 1b **Unblock from the PR**
  - [ ] SC-2: `grep -cF '| D-24 |' specs/loop-state-in-pr/spec.md` → `1`, and `grep -F '| D-24 |' specs/loop-state-in-pr/spec.md | grep -cF '$0.31'` → `1` and `... | grep -cF '$0.38'` → `1`
  - [ ] SC-3: the three greps of Step 1.2 Done-when (`0`, `1`, `1`)
  - [ ] SC-4: the two complete-row greps of E-4 and E-5 in Step 1.1 Done-when each print `1`
  - [ ] SC-5: `git diff --numstat main -- odd/P150-scan/map.md` → `2	1	odd/P150-scan/map.md`, and `git diff main -- odd/P150-scan/map.md` shows only the SC-2 line and the added D-11 line (EC-4)
  - [ ] EC-5: every new or changed row has the cell count of its table header, checked by inspection (NFR-2 table 3, NFR table 5, §3.3 runtime table 2, Decision Logs 6, map north-star table 4)
- [ ] Handoff note reported: the map SC-2 edit goes under **Needs human attention** in the PR body
- [ ] Nothing committed, pushed, or branch-switched
