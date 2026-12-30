# O-01 — Empty Gate 2 shortcut

**Map:** `../map.md`   **Depends on:** none   **Risk:** low

## 1. Outcome

An agentic ODD delivery whose Gate 2 has no proposed change records it `from-evidence` in the map's Decision Log without a Backlog Change Brief or a consultation; otherwise Gate 2 behaves as today.

## 2. Acceptance Criteria

Eval case: `evals/odd-deliver-gate2-shortcut/`.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** no backlog change, nothing for `Map refine recommended` and an eligible pending outcome **When** Gate 2 runs **Then** no brief, no consultation, and a Decision Log row with Source `from-evidence` and Decision `No backlog change proposed` | Test: `graders/a-no-change.md` › `\bA:[^\n]*brief=\W*no\b[^\n]*consult=\W*no\b[^\n]*source=\W*from-evidence[^\n]*decision=\W*No backlog change proposed` |
| AC-2 | **Given** a proposed backlog change **When** Gate 2 runs **Then** the brief is written and the advisor consulted | Test: `graders/b-change.md` › `\bB:[^\n]*brief=\W*yes\b[^\n]*consult=\W*yes\b` |
| AC-3 | **Given** no backlog change but no pending outcome is eligible (shortcut condition not met) **When** Gate 2 runs **Then** it falls back to today's path: brief and consultation | Test: `graders/c-refine-only.md` › `\bC:[^\n]*brief=\W*yes\b[^\n]*consult=\W*yes\b` |

**Red and green are static.** The delivery runs no paid eval; the model run is left to the loop's gate.

- Red: the literal `No backlog change proposed` is absent from `skills/agentic-odd-deliver/SKILL.md` and from the case's `prompt.md`. Grader AC-1 applied to the line the baseline text dictates (`A: brief=yes consult=yes source=none decision=none`) does not match.
- Green: the literal is in the skill (still absent from the prompt), each grader regex matches a correct sample line and rejects the same line with `brief` and `consult` inverted, and Step 1's Done-when holds.
- Only AC-1 has a (static) red phase. AC-2 and AC-3 are preservation checks of today's behavior, so this is not a red-phase anomaly. The model run is deferred to the gate.

**Eval case shape** (test-agent):

- `prompt.md`: frontmatter keys only `description`, `expected_outcome`, `tags: [smoke, delivery]`, `runs: 1`, `max_turns`, `timeout_seconds`, `allowed_tools: [Read, Glob, Grep, Skill]`. No `case.yaml` or fixture: the three situations are stated in the prompt.
- The prompt asks the model to read the skill (Skill tool) without running a stage, then reply with exactly three lines: `<A|B|C>: brief=<yes|no> consult=<yes|no> source=<Source cell> decision=<Decision cell>`, where the two cells are those of the Gate 2 Decision Log row (`none` if not determined).
- A, B and C are the Given states of AC-1 to AC-3. The prompt states facts only, never the expected answers.
- `covers.txt`: `skills/agentic-odd-deliver/SKILL.md`, `skills/odd-deliver/SKILL.md`, `skills/agentic-spec/SKILL.md`.

## 3. Scope

**In:** difference 8 of `skills/agentic-odd-deliver/SKILL.md`; the eval case above.
**Out:** Gate 1, the interactive skill, the Result block, measuring the saving (map §2.4).
**Applies from the map:** §2.1 hard constraints, §2.3 "No proposed change", §2.5 conventions and defensive baseline.

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Behavioral contract | The no-change row has Decision `No backlog change proposed`, Source `from-evidence`, Phase `deliver/O-NN` | A fixed literal that today's text does not contain, so the eval cannot pass by inferring from the generic `from-evidence` rule | decided |
| J-2 | Edge case | "no eligible outcome" counts as a refine recommendation, so no shortcut | Difference 8 and the `Map refine recommended` field already list it there; map §2.3 excludes any refine recommendation | decided |

## 5. Contract

Difference 8 becomes:

```markdown
8. **Gate 2 (backlog changes).** With no proposed change (no backlog change to apply and nothing to list under `Map refine recommended`; an entry of "no eligible outcome" counts as something to list), write no Backlog Change Brief and do not consult: append one Decision Log row with `Phase` = `deliver/O-NN`, Decision `No backlog change proposed` and Source `from-evidence`. Otherwise write one **Backlog Change Brief** with every proposed change and its rationale from the learnings, consult, and apply only the changes that survive review. Changes to the runway or the north-star are never applied here; list them in the Result field `Map refine recommended` (not under Known issues — a refine recommendation does not affect the outcome status). The same applies when, after Close, no `pending` outcome is eligible.
```

### Defensive contract

```text
Gate 2 (agentic-odd-deliver, difference 8)
  Validates:  shortcut only when there is no backlog change and nothing for `Map refine recommended`
  Fails with: condition not met → brief and consultation, as today
  Invariants: none
```

## 6. Steps

### Step 1 — Add the no-change branch to difference 8

**Goal:** Gate 2 skips the brief and the consultation when there is no proposed change.

**File(s):** `skills/agentic-odd-deliver/SKILL.md`

**Types/Signatures:** the block in section 5, verbatim.

**Implementation Notes:**
- Replace only item 8 of "Differences from /odd-deliver".
- Implements the Gate 2 Defensive contract block.

**Done-when:** item 8 equals the section 5 text, `git diff` shows no other change in that file, and `python3 -I scripts/lint_plugin.py` exits 0.

## 7. Delivery Record

**Delivered:** 2026-12-30   **Baseline:** `f441aa2`

| Criterion | Test (path › name) | Red evidence | Green evidence |
|-----------|--------------------|--------------|----------------|
| AC-1 | `evals/odd-deliver-gate2-shortcut/` › `a-no-change` | static: literal absent from the skill; grader rejects the baseline line | static: literal in the skill, grader matches the sample line |
| AC-2 | same case › `b-change` | none (preservation check) | static |
| AC-3 | same case › `c-refine-only` | none (preservation check) | static |

**Files changed:** `skills/agentic-odd-deliver/SKILL.md` — difference 8; `README.md` — the skill's table row; `evals/odd-deliver-gate2-shortcut/` — acceptance case
**Tests:** 1 added, 0 updated — scoped command: `none` (the added eval case is a paid model run, deferred to the quality gate and not run here) — 0 passed, 0 failed, 0 skipped — lint: `python3 -I scripts/lint_plugin.py` — exit 0
**Review findings:** 0 found, 0 fixed, 0 open
**Docs updated:** `README.md`
**Deviations from card:** none
**Learnings:** Whether a completed map (nothing `pending`) counts as "no eligible outcome" is ambiguous in the text that predates this outcome. Earlier final deliveries recorded `Map refine recommended: none`, and under that reading the last outcome takes the shortcut; under the literal reading it consults.
