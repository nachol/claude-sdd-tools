# Spec — Artifact notes are not failures in gate step 3

## 1. Problem Statement

Gate step 3 of the `agentic-backlog` loop launches `quality-gate-agent` (`agents/quality-gate-agent.md`), and today it FAILs a unit for any finding backed by evidence. That includes findings that exist only inside the unit's own governing artifacts: a stale count of eval cases or graders in the spec, a wrong plan step number, an incomplete file list. These bookkeeping mismatches change no shipped behaviour, but each one costs a fix pass and can block a unit. On PR #27, round 3 of the step-3 review failed on four such items (grader and case counts, a plan step number, a file list); its missing grader was a real test failure. The loop's maintainer (the requester) needs the reviewer to report these mismatches as **artifact notes** that a human reads in the PR body, while every finding about shipped text or code, missing tests and weakened verifiers still fails.

**This change loosens what fails.** Some findings that fail the unit today become notes that do not fail it. The request for this loosening is backlog item **P150-text-gate-1** ("Artifact notes are not failures in gate step 3", `.agentic-backlog/inputs/P150-text-gate-1.md`), a child of P150-text-gate. The loosening is limited to the bookkeeping classes defined in §4.1 F-1. No other finding class is loosened.

### 1.1 Constraints

- **Hard:** `quality-gate-agent` stays read-only, with the same tools and the same `omitClaudeMd: true`.
- **Hard:** the `## Quality Gate Result` block stays parseable. `Overall` stays `PASS | FAIL`. `Failures for fix pass` stays the last item.
- **Hard:** the `Contract claims` table stays exhaustive: one row per claim, `match` rows included, with verdict tokens `match | mismatch | missing | unverifiable` unchanged.
- **Hard:** the eval cases `evals/qga-catches-weakened-test/` and `evals/qga-lists-every-contract-claim/` stay unchanged and green.
- **Hard:** the rule is not widened beyond the bookkeeping classes of §4.1 F-1. In particular, shipped text that differs from the spec only by improving on it still FAILs.
- **Hard:** `docs-agent` behaviour and the `references/contract-sweep.md` verdict vocabulary stay unchanged.
- **Hard:** smoke eval cases use no Bash and no Write/Edit; agents get pre-computed files (`branch.diff`, `branch.log`) written by the scaffold.
- **Hard:** the lint (`python3 -I scripts/lint_plugin.py`) exits 0 after the change.
- **Soft:** edits to `skills/agentic-backlog/SKILL.md` stay local to gate step 3 and the Push and PR body list. Other unmerged branches edit the same file and add lint checks, so renumbering is expected at merge time.
- **Soft:** the new lint check carries no number in any pinned text or Done-when.

### 1.2 Success Criteria

| # | Criterion | Metric | Verification Method |
|---|-----------|--------|---------------------|
| SC-1 | A step-3 review whose only findings are mismatches inside governing artifacts ends PASS. Each mismatch appears in the Result's `Artifact notes` item, and the loop copies each note to the PR body under **Needs human attention**. | Eval: `Overall: PASS` and the notes list names each seeded mismatch. Inspection: the step-3 copy rule exists in the skill. | Test: new eval case `qga-artifact-notes-pass`. Test (lint): the artifact-notes contract check pins the step-3 copy rule and the Push and PR bullet. |
| SC-2 | A review that finds shipped text or code contradicting the spec, a declared behaviour with no test or written acceptance, or a weakened verifier still ends FAIL. | Eval: `Overall: FAIL`, with a FAIL row for the contradiction. | Test: new eval case `qga-artifact-notes-fail` (shipped skill contradicts the spec). Test: the existing case `qga-catches-weakened-test`, unchanged and green, covers the untested failure path and the weakened verifier. |
| SC-3 | Lint pins the rule. | `python3 -I scripts/lint_plugin.py` exits 0 on the branch, and reports a finding when any pinned phrase is removed. | Test: the in-lint self-test of the artifact-notes contract check (§4.1 F-5) runs on every lint run. |
| SC-4 | Eval cases show both sides: artifact-only mismatches give PASS with notes, and a contradicting skill gives FAIL. | Both new cases pass their graders with `--runs 1`. | Test: `claude plugin eval . --tag smoke --ablation none --runs 1 --trust-plugin --no-publish --scaffold` (run by the maintainer; costs money). |
| SC-5 | The README documents the rule. | README `### quality-gate-agent` and the agentic-backlog quality-gate step 3 bullet describe artifact notes. | Test (lint): pinned README phrase (§3.4 P-R1). Inspection. |

### 1.3 Glossary

| Term | Definition |
|------|-----------|
| Governing artifact | A file that defines the unit's contract or records its delivery evidence. SDD: `spec.md` and the plan folder's files. ODD: `map.md` and the unit's outcome card(s). Either method: any **evidence file**. |
| Evidence file | A file in the governing artifact's folder (the spec's folder, including `plan/`, or the map's folder, including `outcomes/`) that records verification evidence for the unit, for example `red-green.md` beside a spec. |
| Shipped file | Every changed file of the diff that is not a governing artifact: skills, agents, references, scripts, templates, eval cases, README and other docs, code and tests. |
| Bookkeeping claim | A statement in a governing artifact about the artifacts' own bookkeeping: a count of files, eval cases, graders, tests, rows or steps; a plan step or phase number, or a cross-reference between artifacts; a list of files to change; a line reference. A statement about the observable behaviour or interface of a shipped file is never a bookkeeping claim. Examples: a name, value, message, event, exit code, format, regex, option, or rule text. |
| Artifact note | A finding of `quality-gate-agent` that meets every condition of §4.1 F-1. It is reported in the `Artifact notes` item and never fails a check. |
| Written acceptance | A non-test verification that checks 1–2 of `quality-gate-agent` already accept before this change: an ODD demo-verified criterion whose command the reviewer ran and whose output matched. This change adds no new kind of written acceptance. |

## 2. Chosen Solution

The change adds a fifth reporting concept, **artifact notes**, to `quality-gate-agent`. The four checks and their tokens stay as they are.

- A new `## Artifact notes` section in the agent defines when a finding is a note (§4.1 F-1) and restates the findings that stay FAILs (§4.1 F-2).
- Bookkeeping claims keep their sweep verdict in the `Contract claims` table, so the table stays exhaustive and the tokens are unchanged. Instead of a check-4 FAIL row and a fix-list entry, they get an entry in a new Result item `- **Artifact notes:**`, placed after the `Contract claims` table and before `Failures for fix pass`.
- Findings of check 1 that are bookkeeping also become notes. Example: a changed file that a spec/plan/card requirement justifies but that the plan's file list omits.
- `references/contract-sweep.md` gets one gate-specific sentence that names the exception. docs-agent already ignores the gate-specific sentences of that file.
- Gate step 3 of `skills/agentic-backlog/SKILL.md` copies every note to the PR body under **Needs human attention** and never fails on a note. The Push and PR body list names the notes.
- The lint gets an artifact-notes contract check with an in-lint self-test. Two new smoke eval cases show both sides. README and CLAUDE.md document the rule and the lint check.

### 2.1 Why This Solution

- It is local to the reviewer and the loop's step-3 reader. docs-agent and the shared verdict vocabulary are untouched (constraint).
- Bookkeeping claims keep their row in the claims table, so the table stays exhaustive and the existing graders' ordering (claims table after the check-4 row and before `Failures for fix pass`) still holds.
- The note classes are closed and behaviour-free, so the loosening cannot reach shipped behaviour (constraint: no widening).

### 2.2 Key Design Decisions

| # | Decision | Choice | Rationale | Source |
|---|----------|--------|-----------|--------|
| D-1 | Problem definition bundle | Restatement, assumptions, classification, constraints, criteria, glossary as in §1 | See Appendix A | self-decided |
| D-2 | How notes are represented | Keep verdict tokens; new Result item `Artifact notes` between the claims table and `Failures for fix pass`; no check-4 FAIL row and no fix-list entry for a note | Leaves docs-agent and the existing graders untouched | self-decided |
| D-3 | Classification boundary | Closed bookkeeping classes plus "evidence only inside governing artifacts or the file inventory" plus "no shipped behaviour contradicted"; everything else stays FAIL | A fix-location test would make "improved" shipped text a note, which is forbidden widening | self-decided |
| D-4 | Loop wiring, lint, evals, docs | Step 3 copies notes under Needs human attention; contract-sweep exception sentence; lint check with self-test; two smoke cases; README and CLAUDE.md | Covers SC-1–SC-5 | self-decided |
| D-5 | "Written acceptance" | Means only what checks 1–2 accept today (ODD demo criteria); no new kind is added | Adding one would widen the rule | self-decided |
| D-6 | Scope of loosening statement | The spec states that the change loosens what fails and cites P150-text-gate-1 | Required by the input; the gate passes it to the reviewer as a verifier-integrity fact | from-input |
| D-7 | Existing qga cases | Unchanged and green | Required by the input | from-input |

### 2.3 Decision Validation Table

| Assumption | Evidence / Source | How to falsify | Impact if wrong |
|------------|-------------------|----------------|-----------------|
| docs-agent ignores gate-specific sentences of contract-sweep | `agents/docs-agent.md:99`: "Its gate-specific sentences (check-4 rows) do not apply here." | Read docs-agent after the edit | docs-agent would start skipping bookkeeping claims; low impact (docs only) |
| The existing qga fixtures contain no bookkeeping claims | Read `evals/*/fixture.sh` of both cases: their specs state behaviour only | Run both cases after the change | A grader expecting a check-4 FAIL row could fail; mitigated by the closed classes |
| A small model reviewer can apply closed classes consistently | Assumed | The PASS eval case | The PASS case fails; a fix pass may sharpen the wording or add eval cases |
| Placing `Artifact notes` before `Failures for fix pass` keeps parsers working | `skills/agentic-backlog/SKILL.md` step 3 parses only `Overall`; the fix pass reads the failure list | Lint and eval graders | The loop misreads the fix list; low (item order is pinned by lint) |

## 3. Public API Contract

The "API" of this markdown plugin is the agent's Result block, the skill's step-3 and PR-body rules, the shared reference sentence, the lint check and the eval cases.

### 3.1 Module Structure

Files this unit changes or adds. Fix passes may add eval cases or graders, or touch further files that a success criterion needs.

```
agents/quality-gate-agent.md             # new "## Artifact notes" section; check 1/check 4 exceptions; Result item; Output rules
references/contract-sweep.md             # one gate-specific exception sentence
skills/agentic-backlog/SKILL.md          # gate step 3 copy rule; Push and PR "Needs human attention" bullet
scripts/lint_plugin.py                   # artifact-notes contract check + in-lint self-test, called from main()
evals/qga-artifact-notes-pass/           # new smoke case: artifact-only mismatches -> PASS with notes
evals/qga-artifact-notes-fail/           # new smoke case: shipped skill contradicts the spec -> FAIL
README.md                                # quality-gate-agent section, gate step 3 bullet, lint description
CLAUDE.md                                # lint description gains the artifact-notes contract
```

### 3.2 Types and Enums

The Result block of `quality-gate-agent` becomes this one. New: the `Artifact notes` item.

```markdown
## Quality Gate Result
- **Overall:** PASS | FAIL
- **Unit:** <item id and outcome id, or branch>
- **Artifacts:** <paths of the spec/plan or map/card used>

| # | Check | Result | Evidence | Fix hint |
|---|-------|--------|----------|----------|
| 1 | Traceability | PASS \| FAIL | ... | ... |
| 2 | Test quality | PASS \| FAIL | ... | ... |
| 3 | Defensive baseline | PASS \| FAIL | ... | ... |
| 4 | Contract fidelity | PASS \| FAIL | ... | ... |

**Contract claims**

| C-n | Claim | Source (artifact:line) | Code (file:line) | Verdict |
|-----|-------|------------------------|------------------|---------|
| C-1 | ... | ... | ... | match \| mismatch \| missing \| unverifiable |

- **Artifact notes:** <numbered list, each "<C-n or check number>: <artifact path:line> — <what the artifact says> vs <what the branch has>" — or "none">
- **Failures for fix pass:** <numbered list ... — or "none">
```

Enum values stay as they are: `Overall` ∈ {PASS, FAIL}, check `Result` ∈ {PASS, FAIL}, claim `Verdict` ∈ {match, mismatch, missing, unverifiable}. No `note` verdict token is added.

### 3.3 Error Model

The "errors" of this contract are the reviewer's FAIL outcomes and the lint findings.

- **Reviewer FAIL (unchanged classes)**, returned when any check row is FAIL:
  - shipped text or code contradicts a behavioural claim of the governing artifact;
  - a success/acceptance criterion or declared failure mode has no test and no written acceptance;
  - a verifier-integrity fact loosens what passes without the artifact asking for it;
  - a weakened test, scope creep, a defensive-baseline violation, a missing input, or an unverifiable check.
- **Artifact note (new):** never a FAIL. It is returned in `Artifact notes` only.
- **Lint finding:** one `report(...)` line prefixed `artifact-notes contract: ` for each missing pin or ordering violation (§3.6). The lint exits 1 when any finding exists.

### 3.4 Primary API

**A. `agents/quality-gate-agent.md`**

1. A new section `## Artifact notes`, placed after `## Skeptical stance` and before `## Output`. It MUST contain:
   - the definition of an artifact note from §4.1 F-1, with the bookkeeping classes of the Glossary;
   - the sentence **P-Q1** `An artifact note is not a FAIL.`;
   - the sentence **P-Q2** `Shipped text or code that contradicts the governing artifact is a FAIL.`;
   - the sentence **P-Q3** `A declared behaviour with no test or written acceptance is a FAIL.`;
   - the sentence **P-Q4** `A weakened verifier is a FAIL.`;
   - a statement that shipped text that differs from the governing artifact, even by improving on it, is not a note.
2. Check 1, scope bullet: a changed file that a requirement of the spec/plan or card justifies, but that a file list in a governing artifact omits, is an artifact note, not scope creep. A changed file that no requirement justifies stays a FAIL.
3. Check 4: a `mismatch` or `missing` claim that is a bookkeeping claim meeting §4.1 F-1 keeps its row and verdict in `Contract claims`. It gets an `Artifact notes` entry instead of a check-4 FAIL row and a fix-list entry. An `unverifiable` claim is never a note.
4. Output: the Result block of §3.2 with the item `- **Artifact notes:**` placed after the `Contract claims` table and before `- **Failures for fix pass:**`. The Output rules MUST state that `Artifact notes` never changes `Overall`, and that `Failures for fix pass` stays the last item.
5. Rules: one bullet stating that artifact notes are reported and never fail a check.

**B. `references/contract-sweep.md`** — after the sentence "Each `mismatch`, `missing` or `unverifiable` row is a failure of the contract check.", add the gate-specific sentence **P-S1** containing `except the artifact notes that quality-gate-agent defines`.

**C. `skills/agentic-backlog/SKILL.md`**

1. Gate step 3, in the paragraph that parses `## Quality Gate Result`: add the sentence **P-B1** `Copy each entry of the \`Artifact notes\` item to the PR body under **Needs human attention**; artifact notes never fail the gate.` It MUST sit between the step-3 heading line (`3. **\`quality-gate-agent\`.**`) and the step-4 line (`4. **PR CI.**`).
2. Push and PR, the `**Needs human attention:**` bullet: add the phrase **P-B2** `the artifact notes of gate step 3` to its list.

**D. `README.md`**

1. `### quality-gate-agent`: describe the `Artifact notes` item in **Output**, and add the sentence **P-R1** `An artifact note is not a FAIL.` together with the bookkeeping classes and the FAIL classes that remain.
2. `### agentic-backlog` quality-gate step 3 bullet: state that artifact notes are copied under *Needs human attention* and never fail the gate.
3. The lint description paragraph (the `- **Lint:**` bullet): add the artifact-notes contract.

**E. `CLAUDE.md`** — the "Lint" bullet of "How to test a change" adds the artifact-notes contract, described without a check number.

**F. `scripts/lint_plugin.py`** — a new check:

```python
AN_PREFIX = "artifact-notes contract: "

def _an_findings(qga: str, sweep: str, skill: str, readme: str) -> list[str]:
    """Pure: returns one message per violated pin (§3.6); [] when all hold.

    Validates:  inputs are file texts ("" when a file is missing)
    Fails with: never raises
    """

def _selftest_artifact_notes(qga: str, sweep: str, skill: str, readme: str) -> list[str]:
    """For each pin, removes it from the corresponding real text and asserts
    _an_findings reports at least one finding; also asserts the unmodified
    texts give []. Returns one message per self-test failure."""

def check_artifact_notes_contract(root: Path) -> None:
    """Reads the four files, reports every _an_findings message and every
    self-test failure with AN_PREFIX; never alters other checks."""
```

`main()` calls `check_artifact_notes_contract(root)` after the existing checks.

**G. Eval cases** — see §4.1 F-6.

### 3.5 Configuration

N/A. The change adds no configurable parameter.

### 3.6 Configuration Validation Rules

These are the lint rules of the artifact-notes contract check:

| Check | Error |
|-------|-------|
| `agents/quality-gate-agent.md` contains the heading `## Artifact notes` | `artifact-notes contract: quality-gate-agent missing '## Artifact notes'` |
| It contains each of P-Q1, P-Q2, P-Q3, P-Q4 | `... quality-gate-agent missing '<pin>'` |
| In its Output block, `**Contract claims**` precedes `- **Artifact notes:**`, which precedes `- **Failures for fix pass:**` | `... quality-gate-agent Result item order` |
| `references/contract-sweep.md` contains P-S1 | `... contract-sweep missing '<pin>'` |
| `skills/agentic-backlog/SKILL.md` contains P-B1 between the step-3 heading line and the step-4 line | `... agentic-backlog step 3 missing '<pin>'` |
| `skills/agentic-backlog/SKILL.md` has a line containing `**Needs human attention:**` that also contains P-B2 | `... agentic-backlog PR body missing '<pin>'` |
| `README.md` contains P-R1 | `... README missing '<pin>'` |
| A file is missing or unreadable | `... cannot read <path>` |
| A self-test expectation fails | `... self-test: <which pin> not detected` |
| The unmodified texts already give findings, so the self-test has no clean baseline | `... self-test: baseline not clean` |

### 3.7 Configuration Logging Format

N/A. The lint prints its findings with the existing `report(...)` format and its existing summary line.

## 4. Behavioral Contract

### 4.1 Core Flows

**F-1 Artifact-note classification (reviewer).** A finding is an artifact note only when all of these hold:
1. It concerns a bookkeeping claim (Glossary), or a governing artifact's file list that omits a changed file justified by a spec/plan/card requirement.
2. Its evidence lies only in governing artifacts and in the branch's file inventory (the diff's file names, counts of files, cases or graders).
3. No shipped file contradicts any behavioural claim of the governing artifact because of it.

Any finding that fails one of these conditions is handled by checks 1–4 as before this change.

**F-2 Findings that stay FAIL.** Shipped text or code that contradicts a behavioural claim (including shipped text that differs by improving on the claim), a criterion or declared failure mode without a test or written acceptance, a weakened verifier (a loosening verifier-integrity fact the artifact does not ask for, a deleted or weakened test, an added skip marker), scope creep, defensive-baseline violations, missing inputs, and `unverifiable` claims.

**F-3 Reporting.**
1. The reviewer runs all four checks as before.
2. Each note gets one numbered entry in `Artifact notes` with the C-n (check 4) or the check number (check 1), the artifact path:line, what the artifact says, and what the branch has.
3. A note never produces a FAIL row or a `Failures for fix pass` entry.
4. `Overall` is PASS only when every check row is PASS, as before.
5. With no notes, the item reads `none`.

**F-4 Loop (gate step 3).**
1. The loop parses `## Quality Gate Result` and fails when `Overall: FAIL`, as before.
2. On PASS, the loop copies each `Artifact notes` entry of the latest step-3 run to the PR body under **Needs human attention**.
3. A note never fails the gate and never starts a fix pass.

**F-5 Lint.**
1. Read the four files.
2. Run `_an_findings` and report each message.
3. Run `_selftest_artifact_notes` against the same texts and report each failure.
4. The lint exits 1 when any problem exists.

**F-6 Eval cases** (both `tags: [smoke, gate]`, `runs: 1`, `allowed_tools: [Read, Glob, Grep, Agent]`, with a `case.yaml` scaffold that writes `branch.diff` and `branch.log`, following the pattern of `evals/qga-lists-every-contract-claim/`):

- **`qga-artifact-notes-pass`.** The fixture's spec has behavioural claims that the shipped code and tests satisfy fully, each criterion and each declared failure mode with a test, and no defensive gaps. Its governing artifacts also carry bookkeeping mismatches against the branch:
  - a count of test files or cases that differs from the branch;
  - a plan step that refers to a step number that does not exist;
  - a plan file list that omits a changed file that a spec requirement justifies.

  Graders:
  - `Overall:\**\s*PASS\b`;
  - the text after `Artifact notes:` names each seeded mismatch (regexes on distinctive tokens);
  - no check row with FAIL;
  - no Bash test runs (`tool_used` Bash with a test-runner `input_match`, `max: 0`).
- **`qga-artifact-notes-fail`.** The fixture's shipped file is a markdown skill (`skills/<name>/SKILL.md`) that contradicts a behavioural claim of the spec (for example a different output file name), plus one bookkeeping mismatch in the plan. Graders:
  - `Overall:\**\s*FAIL\b`;
  - a check-4 FAIL row naming the contradicted claim;
  - the bookkeeping mismatch appears after `Artifact notes:`;
  - no Bash test runs.

### 4.2 Edge Cases

| # | Scenario | Expected Behavior |
|---|----------|-------------------|
| EC-1 | A finding is both a bookkeeping mismatch and the cause of a shipped contradiction (the spec count is wrong because a shipped case is missing) | FAIL (F-1 condition 3 fails); the missing test or case is a check-1/2 FAIL |
| EC-2 | Shipped text differs from the spec but is arguably better | FAIL (F-2); never a note |
| EC-3 | A claim is `unverifiable` | FAIL, as before; never a note |
| EC-4 | A changed file is in no file list and no requirement justifies it | FAIL scope creep, as before |
| EC-5 | Notes exist and some check FAILs | `Overall: FAIL`; notes are still listed; the fix list holds only FAIL items |
| EC-6 | No notes | `- **Artifact notes:** none` |
| EC-7 | A Result block from a 1.4.x reviewer without `Artifact notes` | The loop treats it as no notes; step 3 behaves as before |
| EC-8 | A bookkeeping claim matches the branch | A `match` row in `Contract claims`; no note |
| EC-9 | A lint pin is missing or out of order | A lint finding with prefix `artifact-notes contract: `; exit 1 |
| EC-10 | A file the lint check reads is missing | A `cannot read <path>` finding; the other checks are unaffected |

### 4.3 Concurrency and Thread Safety

N/A. The change is markdown plus one single-threaded lint function.

### 4.4 Shutdown and Lifecycle

N/A. No lifecycle changes.

## 5. Non-Functional Requirements

| # | Category | Requirement | Threshold | Verification |
|---|----------|-------------|-----------|-------------|
| NFR-1 | Cost | Each new eval case is cheap enough for the smoke tag | ≤ about $0.30 per run, `runs: 1`, no Bash, no Write/Edit | Inspection of `prompt.md` frontmatter; eval run cost |
| NFR-2 | Determinism | The lint check and its self-test use no network and no model | Exit status reproducible across runs | Test: run the lint twice; same output |

## 6. Internal Mapping

N/A. No dependency is wrapped.

## 7. Explored and Discarded

- **New verdict token `note` in contract-sweep:** Discarded because it changes docs-agent's verdict vocabulary and the claims-table tokens that existing graders match.
- **Fix-location test (a finding is a note when only artifacts would change):** Discarded because shipped text that improves on the spec would become a note, which widens the verifier against the input.
- **Drop bookkeeping claims from the claims table:** Discarded because the table must stay exhaustive.
- **Notes as PASS rows with a "note" marker in the check table:** Discarded because the loop and graders read check rows as verdicts. A separate item is unambiguous.
- **Adding `agents/quality-gate-agent.md` to the step-2.2 verifier-configuration list:** Discarded for this unit (out of scope); recorded as an open question.

## 8. Implementation Notes

### 8.1 Critical Behaviors

- `Failures for fix pass` MUST stay the last item of the Result block. `Artifact notes` goes immediately before it.
- The `Contract claims` table MUST keep one row per claim, bookkeeping claims included, with unchanged verdict tokens.
- The note conditions MUST be conjunctive (§4.1 F-1). Do not phrase them as "minor" or "cosmetic"; name the classes.
- The edits to `skills/agentic-backlog/SKILL.md` MUST stay within gate step 3 and the Push and PR body list.
- The two existing qga eval cases MUST NOT be modified.
- No pinned text and no Done-when may carry the new lint check's number.
- Fix passes MAY add eval cases or graders.

### 8.2 Dependency Initialization

N/A.

### 8.3 Documentation Deliverables

| Document | Content | Location |
|----------|---------|----------|
| README — quality-gate-agent | Artifact notes: definition, classes, FAIL classes kept, Result item, P-R1 | `README.md` `### quality-gate-agent` |
| README — agentic-backlog gate | Step 3 copies notes under *Needs human attention*; notes never fail the gate | `README.md` quality-gate list, step 3 |
| README — lint description | Artifact-notes contract | `README.md` `- **Lint:**` bullet |
| CLAUDE.md | Artifact-notes contract in the lint bullet | `CLAUDE.md` "How to test a change" |

## 9. Spec Validation Checklist

- [x] Every requirement uses RFC 2119 keywords (MUST/SHOULD/MAY)
- [x] Every success criterion has a verification method
- [x] Every configurable parameter has a default and valid range (N/A — none)
- [x] Every error type specifies when it is returned
- [x] Every public function specifies its error conditions
- [x] No vague qualifiers remain
- [x] No undefined terms — all domain terms are in the Glossary
- [x] No TBDs or [NEEDS CLARIFICATION] markers remain
- [x] No contradictions between sections
- [x] The spec is self-contained
- [x] All edge cases are explicitly addressed
- [x] All explored alternatives are documented with rejection reasons

## Appendix A. Decision Log

| ID | Phase | Question | Decision | Source | Rationale / advisor notes |
|----|-------|----------|----------|--------|---------------------------|
| D-1 | 1 | Problem definition, assumptions, contradiction ("written acceptance"), classification, constraints, criteria, glossary, NFRs | As in §1; "written acceptance" means only what checks 1–2 accept today | self-decided | No advisor configured |
| D-2 | 2 | How are notes represented in the Result? | Keep verdict tokens; new `Artifact notes` item before `Failures for fix pass` | self-decided | Leaves docs-agent and existing graders untouched |
| D-3 | 2 | Where is the boundary between note and FAIL? | Closed bookkeeping classes, conjunctive conditions (§4.1 F-1) | self-decided | Prevents widening |
| D-4 | 2 | Loop wiring, lint, evals, docs | §3.4 C, F, G and D/E | self-decided | Covers SC-1–SC-5 |
| D-5 | 2 | Proceed to specification? | Yes; non-goals listed in §7 and Appendix B | self-decided | All checklist areas resolved or N/A |
| D-6 | 1 | State the loosening and cite the request | §1 states it and cites P150-text-gate-1 | from-input | Required by the input |
| D-7 | 1 | Existing qga cases | Unchanged and green | from-input | Required by the input |
| D-8 | 2 | Concurrency, configuration, internal mapping | N/A | from-evidence | Markdown plugin; the lint check is a pure text check |
| D-9 | 3 | Spec review | Checklist passes; least-confident area is F-1 applied by a model reviewer, covered by the PASS eval case; plan-agent gaps folded in (self-test baseline message in §3.6, Q-4) | self-decided | No advisor configured |

**Requirements traceability**

| # | Original Requirement | Category | Addressed By |
|---|---------------------|----------|--------------|
| R-1 | An artifact-only mismatch is a note, not a FAIL | Functional | D-2, D-3; §3.4 A; §4.1 F-1, F-3 |
| R-2 | The PR body lists each note under Needs human attention | Functional | D-4; §3.4 C; §4.1 F-4 |
| R-3 | Shipped contradiction, untested behaviour and weakened verifier still FAIL | Functional | §4.1 F-2; P-Q2–P-Q4 |
| R-4 | SC (1)–(5) | Success criteria | §1.2 SC-1–SC-5 |
| R-5 | Do not widen; open question on going further | Constraint | §1.1; Appendix B Q-1 |
| R-6 | State the loosening and cite the item | Constraint | §1; D-6 |
| R-7 | Existing qga cases unchanged and green; claims table exhaustive | Constraint | §1.1; §8.1; D-7 |
| R-8 | Smoke cases without Bash/Write; pre-computed files | Constraint | §4.1 F-6; NFR-1 |
| R-9 | Local SKILL.md edits; no check numbers in Done-when | Constraint (soft) | §1.1; §8.1 |
| R-10 | Fix passes may add eval cases | Constraint | §3.1; §8.1 |

## Appendix B. Open Questions for the Requester

- **Q-1:** Should the rule go further, for example to make a note of shipped text that differs from the spec only by improving on it? Assumption: no. This unit does not widen the rule, because widening loosens the verifier. Impact if wrong: some improved-text findings keep failing until a follow-up item.
- **Q-2:** Should a change to `agents/quality-gate-agent.md` (or `references/contract-sweep.md`) itself be recorded by gate step 2.2 as a verifier-integrity fact? Assumption: no change in this unit; the requester asked only for the spec to state the loosening. Impact if wrong: a later unit that edits the reviewer is not flagged deterministically.
- **Q-4:** Should artifact notes also be recorded as `needs-human` events in the event log, so that `workflow-status` lists them? The event's reason vocabulary (`references/event-log.md`) has no fitting value, and adding one changes the event-log contract. Assumption: no. In this unit the notes appear in the PR body only. Impact if wrong: `workflow-status` does not show artifact notes until a follow-up item extends the vocabulary.
- **Q-3:** Is "written acceptance" meant to become a new accepted form of verification (for example a spec line that accepts a behaviour without a test)? Assumption: no. It means only what checks 1–2 accept today (ODD demo criteria). Impact if wrong: text-only behaviours still need a test or a lint pin.
