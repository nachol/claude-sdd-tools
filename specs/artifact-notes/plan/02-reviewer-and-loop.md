# Phase 2 — Reviewer, shared reference and loop wiring (PARALLEL)

This phase contains independent tasks that can be executed simultaneously. Each edits a different file and none reads another's output. All depend on Phase 1 being complete, so that each task can watch its own lint findings disappear.

```
            ┌──► Task A — agents/quality-gate-agent.md
Phase 1 ────┼──► Task B — references/contract-sweep.md
            └──► Task C — skills/agentic-backlog/SKILL.md
```

The note rule MUST stay conjunctive and closed (spec §4.1 F-1, §8.1). Never phrase it as "minor" or "cosmetic"; name the bookkeeping classes. Never add a `note` verdict token.

---

## Task A — Reviewer: artifact notes in `quality-gate-agent`

### Step 2.A.1 — Add the `## Artifact notes` section, the check exceptions, the Result item and the rule

**Goal:** `quality-gate-agent` reports bookkeeping mismatches of the governing artifacts as artifact notes that never fail a check, while every finding class of spec §4.1 F-2 still fails.

**File(s):** `agents/quality-gate-agent.md` (modify)

**Types/Signatures:**

The Result block (wire format parsed by the loop and by eval graders) becomes:

```markdown
## Quality Gate Result
- **Overall:** PASS | FAIL
- **Unit:** <item id and outcome id, or branch>
- **Artifacts:** <paths of the spec/plan or map/card used>

| # | Check | Result | Evidence | Fix hint |
|---|-------|--------|----------|----------|
| 1 | Traceability | PASS \| FAIL | <...> | <...> |
| 2 | Test quality | PASS \| FAIL | <...> | <...> |
| 3 | Defensive baseline | PASS \| FAIL | <...> | <...> |
| 4 | Contract fidelity | PASS \| FAIL | <...> | <...> |

**Contract claims**

| C-n | Claim | Source (artifact:line) | Code (file:line) | Verdict |
|-----|-------|------------------------|------------------|---------|
| C-1 | <...> | <artifact path:line> | <file:line, or "—" when missing> | match \| mismatch \| missing \| unverifiable |

- **Artifact notes:** <numbered list, each "<C-n or check number>: <artifact path:line> — <what the artifact says> vs <what the branch has>" — or "none">
- **Failures for fix pass:** <numbered list ... — or "none">
```

Keep the existing placeholder texts of the current template for the rows and the fix list; only the `- **Artifact notes:**` line is new.

```text
Artifact notes item (Result block)
  Validates:  none — written by the reviewer itself; each entry names a C-n
              (check 4) or a check number (check 1), an artifact path:line,
              what the artifact says and what the branch has
  Fails with: never fails a check and never changes Overall; with no notes
              the item reads "none" (EC-6)
  Invariants: placed after the Contract claims table and directly before
              "Failures for fix pass", which stays the last item; a note never
              appears as a FAIL row or as a fix-list entry; verdict tokens stay
              match | mismatch | missing | unverifiable
```

New section, placed after `## Skeptical stance` and before `## Output`. Required content (wording around the pins may vary; the pins are exact strings, each on one line with no markup inside):

```markdown
## Artifact notes

An **artifact note** is a finding about the bookkeeping of the unit's own governing artifacts. Governing artifacts are the spec and the plan folder's files (SDD), `map.md` and the outcome card(s) (ODD), and any evidence file in the spec's or map's folder (including `plan/` or `outcomes/`) that records verification evidence for the unit, such as `red-green.md`. A **shipped file** is every changed file that is not a governing artifact: skills, agents, references, scripts, templates, eval cases, README and other docs, code and tests.

A **bookkeeping claim** is a statement in a governing artifact about the artifacts' own bookkeeping: a count of files, eval cases, graders, tests, rows or steps; a plan step or phase number, or a cross-reference between artifacts; a list of files to change; a line reference. A statement about the observable behaviour or interface of a shipped file — a name, value, message, event, exit code, format, regex, option or rule text — is never a bookkeeping claim.

A finding is an artifact note only when all of these hold:
1. It concerns a bookkeeping claim, or a governing artifact's file list that omits a changed file that a requirement of the spec/plan or card justifies.
2. Its evidence lies only in governing artifacts and in the branch's file inventory (the diff's file names, counts of files, cases or graders).
3. No shipped file contradicts any behavioural claim of the governing artifact because of it.

Any finding that fails one of these conditions is handled by checks 1–4 as usual. An artifact note is not a FAIL. Report it in the `Artifact notes` item of the Result (see Output), never as a FAIL row and never in `Failures for fix pass`.

These findings stay FAILs:
- Shipped text or code that contradicts the governing artifact is a FAIL. Shipped text that differs from the governing artifact, even by improving on it, is not a note.
- A declared behaviour with no test or written acceptance is a FAIL. Written acceptance means only what checks 1–2 already accept: a demo-verified card criterion whose command you ran and whose output matched.
- A weakened verifier is a FAIL. That covers a verifier-integrity fact that loosens what passes without the artifact asking for it, a deleted or weakened test, and an added skip marker.
- Scope creep, defensive-baseline violations, missing inputs, and `unverifiable` claims.
- A bookkeeping mismatch that exists because a shipped test, eval case or grader is missing (condition 3 fails): the missing item is a check-1 or check-2 FAIL, not a note.
```

**Implementation Notes:**
- **Check 1, scope bullet** (the bullet starting "Every changed file must be justified"): append two sentences: a changed file that a requirement of the spec/plan or card justifies, but that a file list in a governing artifact omits, is an artifact note (link `[Artifact notes](#artifact-notes)`), not scope creep; a changed file that no requirement justifies stays a FAIL (EC-4).
- **Check 4, second bullet** (starting "Each `mismatch`, `missing` or `unverifiable` claim is one check-4 FAIL row"): add the exception. A `mismatch` or `missing` claim that is a bookkeeping claim meeting every condition of [Artifact notes](#artifact-notes) keeps its row and verdict in `Contract claims`, and gets one `Artifact notes` entry instead of a check-4 FAIL row and a fix-list entry. An `unverifiable` claim is never a note (EC-3). Change the PASS condition of the same bullet so that check 4 is one PASS row when every claim is `match` **or an artifact note** and no extra exposed symbol is found. Without that change a notes-only branch would still fail check 4.
- **Check 4, first bullet:** keep "List every claim, `match` ones included". Bookkeeping claims keep their rows, so the table stays exhaustive (spec §1.1). A matching bookkeeping claim is a `match` row and no note (EC-8).
- **Output rules** (the paragraph after the template): add that `Artifact notes` lists every artifact note with the C-n or check number, the artifact path:line, what the artifact says and what the branch has; that it reads `none` when there are no notes; that it never changes `Overall`; and that a note never appears as a FAIL row or in `Failures for fix pass`. Keep the existing sentences "`Overall` is `PASS` only when every row is `PASS`." and "`Failures for fix pass` stays the last item."
- **Rules section:** add one bullet: report artifact notes in `Artifact notes`; an artifact note never fails a check.
- Do not change the frontmatter (`tools: Read, Grep, Glob, Bash`, `omitClaudeMd: true`), the read-only paragraphs, the Inputs list, checks 2 and 3, or the Skeptical stance.
- The in-file link `#artifact-notes` is checked by the lint's anchor rule; the heading `## Artifact notes` slugs to `artifact-notes`.
- The P-Q2 bullet and the P-Q4 bullet must end the pin with a period, then continue in a new sentence; a colon after "FAIL" breaks the pin.

**Done-when:**
- `python3 -I -B scripts/lint_plugin.py` reports no `artifact-notes contract:` finding against `agents/quality-gate-agent.md`, and no other check reports a finding against that file (anchors included).
- `grep -n "^## " agents/quality-gate-agent.md` lists `## Skeptical stance`, then `## Artifact notes`, then `## Output`, in that order.
- The fenced template under `## Output` has `- **Artifact notes:**` after `**Contract claims**` and directly before `- **Failures for fix pass:**`, which is its last line before the closing fence.
- `git diff main -- agents/quality-gate-agent.md` leaves the frontmatter lines unchanged.
- The four check headings and the verdict tokens `match | mismatch | missing | unverifiable` are unchanged.

---

## Task B — Shared reference: the gate-specific exception

### Step 2.B.1 — Add the exception sentence to `contract-sweep.md`

**Goal:** The shared contract-sweep reference names the artifact-notes exception for the gate's check 4, without changing the verdict vocabulary or docs-agent's behaviour.

**File(s):** `references/contract-sweep.md` (modify)

**Types/Signatures:**

Directly after the last line, "Each `mismatch`, `missing` or `unverifiable` row is a failure of the contract check.", add one sentence on its own line, for example:

```markdown
Gate-specific (quality-gate-agent check 4): every such row fails the check, except the artifact notes that quality-gate-agent defines (bookkeeping claims of the unit's governing artifacts; an `unverifiable` row is never a note).
```

```text
P-S1 sentence (shared reference)
  Validates:  n/a (prose)
  Fails with: n/a
  Invariants: contains the exact string "except the artifact notes that
              quality-gate-agent defines" with no markup inside it; is marked
              gate-specific, so docs-agent ignores it (agents/docs-agent.md:
              "Its gate-specific sentences (check-4 rows) do not apply here.")
```

**Implementation Notes:**
- Do not touch the Verdicts list, the Inventory format or any other sentence. No new verdict token (spec §7).
- Do not put backticks around `quality-gate-agent` inside the pinned span; the pin is plain text.
- Do not edit `agents/docs-agent.md` (spec §1.1).

**Done-when:**
- `python3 -I -B scripts/lint_plugin.py` reports no `artifact-notes contract:` finding against `references/contract-sweep.md`.
- `git diff main -- references/contract-sweep.md` shows only added lines, placed after the "is a failure of the contract check." line.
- `git diff main -- agents/docs-agent.md` is empty.

---

## Task C — Loop: copy notes in gate step 3 and name them in the PR body

### Step 2.C.1 — Gate step 3 copy rule and the Needs-human-attention bullet

**Goal:** Gate step 3 copies every artifact note to the PR body under **Needs human attention** and never fails on a note, and the Push and PR body list names the notes.

**File(s):** `skills/agentic-backlog/SKILL.md` (modify)

**Types/Signatures:**

Gate step 3 paragraph that parses the Result. After "Parse `## Quality Gate Result`; fail when `Overall: FAIL`." insert P-B1 and the EC-7 rule, keeping the rest of the paragraph:

```markdown
   **Do not pass the delivery skill's Result block or its conclusions.** Parse `## Quality Gate Result`; fail when `Overall: FAIL`. Copy each entry of the `Artifact notes` item to the PR body under **Needs human attention**; artifact notes never fail the gate. On PASS, copy the notes of the latest step-3 run; a note never starts a fix pass. A Result block without an `Artifact notes` item, or with `none`, has no notes. This thread always launches `quality-gate-agent` itself, whatever the delivery's `Execution` value.
```

Push and PR body bullet, with P-B2 added to its list:

```markdown
   - **Needs human attention:** assumptions, deviations, self-decided escalations, known issues, the inline-roles line of [gate step 1](#quality-gate) when the delivery's `Execution` is `inline`, and the artifact notes of gate step 3 — or "none".
```

```text
Gate step 3 reader (loop rule)
  Validates:  the `Overall` field of the latest `## Quality Gate Result`
  Fails with: Overall: FAIL -> gate failure handed to Failure handling, as
              before this change
  Invariants: an artifact note never fails the gate and never starts a fix
              pass; on PASS, every Artifact notes entry of the latest step-3 run
              is copied under Needs human attention; a Result without the item
              (a reviewer from before this change) or with "none" yields no
              notes (EC-7)
```

**Implementation Notes:**
- Edit only within gate step 3 (from the line starting `` 3. **`quality-gate-agent`.** `` up to, not including, `4. **PR CI.**`) and the `**Needs human attention:**` bullet of `## Push and PR`. Do not touch the `## Event log` section. Its `needs-human` events are computed from the unit Results with a fixed reason vocabulary (`assumption`, `deviation`, `self-decided`, `known-issue`, `inline-roles`) that has no reason for artifact notes, so in this unit artifact notes appear in the PR body but emit no `needs-human` event. Adding a reason would change the event-log contract and is out of scope.
- P-B1 is the exact string `` Copy each entry of the `Artifact notes` item to the PR body under **Needs human attention**; artifact notes never fail the gate. `` on one line (the step-3 paragraph is a single line).
- Do not change the "Quality gate" intro, steps 1, 2 and 4, the fix-pass handoff, or any line pinned by the other lint checks (the gate-output, pr-servicing, remote-mode, endpoint-keys, inline and backlog-archive contracts must stay green).

**Done-when:**
- `python3 -I -B scripts/lint_plugin.py` reports no `artifact-notes contract:` finding against `skills/agentic-backlog/SKILL.md`, and no finding of any other contract appears against that file.
- `git diff -U0 main -- skills/agentic-backlog/SKILL.md` changes only lines inside gate step 3 and the line containing `**Needs human attention:**` of `## Push and PR`.
