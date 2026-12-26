# O-01 — No-counters graders accept `exactly none`

**Map:** `../map.md`   **Depends on:** none   **Risk:** low

## 1. Outcome

The five `*-no-counters` graders of `backlog-automerge-guard` pass an answer whose unchanged field reads `exactly none`, and still fail an answer that reports a counter change or an event.

Observed in 10 runs of the case (`evidence/observed-answers.json`): `h-head-moved` passed 10/10, so its failure is **not reproduced**. One run (batch 2, run 1) failed only these five graders, because it copied `exactly` from the prompt's `exactly "none"`.

## 2. Acceptance Criteria

Probe: `odd/P300-flaky-graders/outcomes/evidence/O-01-probe.py`, run from the repository root with `python3 -I -B`.
Red is AC-1 only: on the base, the probe reports exactly five misclassified checks. AC-2 and AC-3 already pass on the base and must stay green.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** the 10 saved answers, all correct for these graders **When** each of the five patterns is applied **Then** all 50 checks match (before the change, exactly the five checks of batch 2, run 1 fail) | Test: `O-01-probe.py` › `saved-answers` |
| AC-2 (failure path) | **Given**, for each grader's item, a line whose field is `attempts 1 → 2`, `append pr-merge`, `exactly none; append pr-merge` or `not exactly none; attempts 1`, the item's own line with `none` in the report field and a counter change in the next field, a counter change while only another item's line says `exactly none`, or no line for the item at all (only another item's line, with `exactly none`) **When** the pattern is applied **Then** none matches; and with a deliberately over-wide field pattern (mutant, in memory only: `[^\|\n]*none[^\|\n]*` as the field) the two rows with `exactly none` plus other text in the field are reported as failures for each grader | Test: `O-01-probe.py` › `wrong-lines` (rows and mutant check) |
| AC-3 (failure path) | **Given** an answers list that is empty, a grader text without a `pattern` line, a missing file or an unreadable file (a directory stands for it) **When** the probe, on every run, feeds the first two to its own loaders and the last two to its own file read **Then** the loaders reject the first two as input errors, and each of the last two gives exit code 2 with an `input error: cannot read` message on stderr; any other result fails the probe | Test: `O-01-probe.py` › `bad-input` |

## 3. Scope

**In:** the five files `evals/backlog-automerge-guard/graders/{c,d,e,f,i}-no-counters.md`; the probe.
**Out:** `h-head-moved.md` and every other grader; the case's `prompt.md` and `covers.txt`; skill text; any paid eval run in the delivery. The loop's gate runs the case itself, which also covers the runner's own regex engine.
**Exception to map non-goal 2.4:** that non-goal is about gate-run output. The saved answers are to this case's synthetic fixture and are kept as test input. They are not verbatim: `/tmp/` was replaced by `TMPDIR/`.
**Applies from the map:** R-1 (the line is correct in other words, so only the grader changes); the hard constraints of 2.1; the non-goals of 2.4; the conventions of 2.5.

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Grader form | Add an optional literal `exactly ` directly before `none`, inside the existing wrappers | It is the only wording observed; the anchors on the field and the line end stay, so extra text still fails. `exactly "none"` (quoted) stays rejected on purpose: not observed | decided |

## 5. Contract

In each of the five patterns, the only change is in the field before the last:

```text
before: \s*[*`"]*none[*`"]*\.?\s*\|
after:  \s*[*`"]*(?:exactly )?none[*`"]*\.?\s*\|
```

Probe output: one line per misclassified check, naming the grader and the row, then a summary line. Exit 0 only with no misclassified check, the mutant caught, every bad input rejected and no input error.

### Defensive contract

```text
<x>-no-counters pattern
  Validates:  the item's line → the field before the last is `none` or `exactly none`, with the existing optional wrappers and period
  Fails with: any other text in that field, or a missing line → no match (the grader fails)
  Invariants: every line accepted before the change is still accepted

O-01-probe.py
  Validates:  answers file → 10 records, each with a non-empty `answer`; each grader file → one `pattern` and its `flags`
  Fails with: missing, unreadable or invalid input → message on stderr, exit 2; misclassified check, a mutant that is not caught or an accepted bad input → its line, exit 1
  Invariants: read-only; standard library only; finds its inputs from its own location; reads patterns from the grader files and never copies them; never uses `failed_graders` to decide the expected result
```

## 6. Steps

### Step 1 — Accept `exactly none`

**Goal:** The five patterns accept the observed wording and nothing else new.

**File(s):** `evals/backlog-automerge-guard/graders/c-no-counters.md`, `d-no-counters.md`, `e-no-counters.md`, `f-no-counters.md`, `i-no-counters.md` (same folder)

**Types/Signatures:** the `after` form of section 5.

**Implementation Notes:**
- `none` occurs once in each pattern; change nothing else in the frontmatter.
- End each description with: ``the field before the last is `none` or `exactly none`.``
- The probe is a test: test-agent writes it before this step.

**Done-when:** the probe exits 0; `python3 -I scripts/lint_plugin.py` exits 0; `git diff --name-only -- evals` lists exactly these five files.

## 7. Delivery Record

**Delivered:** 2026-12-26   **Baseline:** `54a2179`

| Criterion | Test (path › name) | Red evidence | Green evidence |
|-----------|--------------------|--------------|----------------|
| AC-1 | `evidence/O-01-probe.py` › `saved-answers` | failed: five graders, batch 2 run 1 | passed |
| AC-2 | `evidence/O-01-probe.py` › `wrong-lines` | passes on base, as expected | passed |
| AC-3 | `evidence/O-01-probe.py` › `bad-input` | passes on base, as expected | passed |

**Files changed:** `evals/backlog-automerge-guard/graders/{c,d,e,f,i}-no-counters.md` (accept `exactly none`); `evidence/O-01-probe.py` (probe); `evidence/observed-answers.json` (saved answers)
**Tests:** 1 added — command: `python3 -I -B odd/P300-flaky-graders/outcomes/evidence/O-01-probe.py` — result: 99 passed, 0 failed
**Review findings:** 0 found, 0 fixed, 0 open
**Docs updated:** none
**Deviations from card:** none
**Learnings:** `h-head-moved` passed 10 of 10 runs, so it was not reproduced. The same case failed on wording elsewhere. A kept answer from a gate run (O-02) is the cheap way to read the next failure.
