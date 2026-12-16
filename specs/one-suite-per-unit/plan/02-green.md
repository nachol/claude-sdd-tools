# Phase 2 — Green: skills, test-agent, gate, README, CLAUDE.md (Sequential)

This phase makes the text edits of spec §3.4.1–§3.4.4, §3.4.6 and §3.4.7. Each step edits one file and removes that file's lines from the lint output (trajectory table in `00-overview.md`). After Step 2.5 the lint exits 0.

**Precondition:** Phase 1 is complete, and its red evidence (lint and the two original eval runs) is recorded in `$JOB_TMP/red-green.md`.

Every edit is anchored on quoted existing text. The **Old** text MUST occur exactly once in the file, unless the step says otherwise. If it does not, stop and reconcile against the spec; never edit by line number. The **New** texts are copied from the spec byte for byte. All seven edits of this phase were dry-run together on a copy of the tree, and lint printed 0 problems.

---

## Step 2.1 — `agentic-implement`: Scoped verification section and its uses

**Goal:** `agentic-implement` defines the scoped verification and uses it at pre-flight, in the per-step test, at Completion, in Circular Fixes, in the Result and in the status rules (spec §3.4.1).

**File(s):** `skills/agentic-implement/SKILL.md` (modify: 8 anchored edits)

**Types/Signatures:**

Edit (a) — new section. Insert this block, followed by one blank line, immediately before the line `## Execution Model` (that is, between the `## Inline roles` section and `## Execution Model`):

```markdown
## Scoped verification

The delivery never runs the full test suite: it runs the lint plus the tests that are new or changed in the unit, and the loop's quality gate runs the only full suite.

- **Baseline.** The pre-flight check records `git rev-parse HEAD` as the baseline.
- **New or changed tests.** The test files or test cases that `git diff --name-only <baseline>` lists as added or modified, plus untracked test files this run created, excluding the pre-existing uncommitted changes noted at pre-flight. A file is a test by the project's own test layout and naming (for example `*_test.go`, `test_*.py`, `*.test.*`, `*.spec.*`, a test directory, or one case folder under `evals/`).
- **Scoped command.** The project's test command restricted to those tests. When there are none, the scoped command is `none` and its counts are `0 passed, 0 failed, 0 skipped`.
- **Lint.** The project's static-analysis or lint command, detected as `implement-agent` step 4 detects it; `none` when the project has none.
- **Plan items that ask for the full suite.** A Done-when or Delivery Checklist item that asks for the full test suite is verified with the scoped verification instead and reported as `deferred to gate`: never as passed, never as failed.
- **Every test-agent launch.** Every launch of test-agent in the delivery (per step or at Green, for review fixes, and for Agent Failure re-runs) requests Scoped verification mode with this baseline.
- **Outside the loop.** When no loop quality gate follows (a human or another agent invoked this skill directly), the invoker runs the full suite; this skill still does not.
```

Edit (b) — Startup, pre-flight (step 5). After the line
`   - Note (do not fix) any uncommitted changes that exist before you start, so they can be distinguished from your work in the final report.`
insert the line:

```markdown
   - Record the baseline of [Scoped verification](#scoped-verification): `git rev-parse HEAD`.
```

Edit (c) — Per-step cycle, `#### 3. Test — delegate to test-agent`. Replace the three bullets

```markdown
- Launch the `test-agent` agent to create and run tests for the code produced in this step. The test-agent decides what tests are needed — the plan does NOT specify tests.
- Tell it it runs unattended and must report unresolved failures instead of waiting.
- Ensure all tests pass before proceeding. If test-agent cannot get them green → go to [Agent Failure](#agent-failure).
```

with

```markdown
- Launch the `test-agent` agent in **Scoped verification mode** to create and run tests for the code produced in this step, with the baseline of [Scoped verification](#scoped-verification). The test-agent decides what tests are needed — the plan does NOT specify tests.
- Tell it it runs unattended and must report unresolved failures instead of waiting.
- Ensure the scoped tests and the lint pass before proceeding. If test-agent cannot get them green → go to [Agent Failure](#agent-failure).
```

Edit (d) — Completion. Replace the numbered list

```markdown
1. Run the **Delivery Checklist** from `00-overview.md`:
    - Verify each item and report pass/fail.
    - If an item fails, fix it and re-verify. If it cannot be fixed after one attempt, consult, apply the resolution, and record it.
2. Produce the [Result](#result) block.
3. **Do not commit.** Leave all changes uncommitted in the working tree for the invoking agent or the user.
```

with

```markdown
1. Run the [Scoped verification](#scoped-verification) once more yourself: the lint and the scoped command. The `Tests:` field of the Result reports this run.
2. Run the **Delivery Checklist** from `00-overview.md`:
    - Verify each item and report pass/fail.
    - If an item fails, fix it and re-verify. If it cannot be fixed after one attempt, consult, apply the resolution, and record it.
    - An item that asks for the full test suite is reported as deferred to gate (see [Scoped verification](#scoped-verification)).
3. Produce the [Result](#result) block.
4. **Do not commit.** Leave all changes uncommitted in the working tree for the invoking agent or the user.
```

Edit (e) — Circular Fixes item 3. Replace `revert to the last state where the tests passed` with `revert to the last state where the scoped tests and the lint passed`. The rest of the line is unchanged.

Edit (f1) — Result block. Replace the line `- **Tests:** <created/updated count>, all passing: yes | no` with:

```markdown
- **Tests:** <created/updated count>, all passing: yes | no — scoped command: `<exact command, or none>` — <passed> passed, <failed> failed, <skipped> skipped — lint: `<exact command>` — exit <n> | none
```

Edit (f2) — Result block. Replace the line `- **Delivery checklist:** <passed>/<total> passed (<failed ids>)` with:

```markdown
- **Delivery checklist:** <passed>/<total> passed (<failed ids>; deferred to gate: <ids, or none>)
```

Edit (g) — Status rules. Replace the line `` - `COMPLETE` — every step done, tests passing, checklist passed, no deviations. `` with:

```markdown
- `COMPLETE` — every step done, scoped tests and lint passing, checklist passed (deferred items allowed), no deviations.
```

Defensive contract (the `Tests:` line is a wire format parsed by gate step 1; spec §3.3):

```text
Agentic Implement Result — Tests: <count>, all passing: yes|no — scoped command: `<cmd|none>` — <p> passed, <f> failed, <s> skipped — lint: `<cmd>` — exit <n> | none
  Validates:  the skill fills it from its own Completion item-1 run: <cmd> is the exact scoped command, or `none`
              when no test is new or changed (then 0 passed, 0 failed, 0 skipped); lint is `<cmd>` — exit <n>,
              or `none` when the project has no lint command
  Fails with: a scoped test that test-agent cannot get green -> Agent Failure -> `all passing: no`, Status PARTIAL;
              lint exit ≠ 0 after fixes -> treated as a failing test (`exit <n>`, n ≠ 0)
  Invariants: the field name `Tests:` and the `all passing: yes | no` prefix are unchanged, so the gate's step-1
              parsing stays valid; the delivery never runs the full suite and never writes `full suite command`
Agentic Implement Result — Delivery checklist: <passed>/<total> passed (<failed ids>; deferred to gate: <ids|none>)
  Validates:  an item that asks for the full test suite is listed only under `deferred to gate`
  Fails with: n/a — reporting field
  Invariants: a deferred item counts neither as passed nor as failed
```

**Implementation Notes:**
- Insert (a) **in the same edit session** as (b)–(d). Edits (b), (c) and (d) add links to `#scoped-verification`. Lint check 5 reports a broken anchor if the links exist without the heading.
- Do not renumber or reword anything else. In particular, keep the `## Inline roles` section and the `Execution` line of the Result untouched (check 7 pins them).
- After this step, `full suite command` must not occur anywhere in the file (P-3). The section uses "full test suite" and "full suite", which are allowed.
- EC-1, EC-2, EC-4, EC-5, EC-7, EC-9 and EC-10 of spec §4.2 are covered by the section text itself (none / `none` values, pre-existing exclusion, deferred items, outside the loop). Inline mode needs no extra text: the role is performed per test-agent's file, and the request names the mode.

**Done-when:**
- `python3 -I scripts/lint_plugin.py` prints exactly 10 problem lines, all with the `scoped-verification contract:` prefix. None is in `skills/agentic-implement/SKILL.md`, and no `broken anchor` line is printed.
- `grep -ci 'full suite command' skills/agentic-implement/SKILL.md` prints `0`.
- `grep -c '^## Scoped verification$' skills/agentic-implement/SKILL.md` prints `1`.

---

## Step 2.2 — `agentic-odd-deliver`: Difference item 10 and its consequences

**Goal:** `agentic-odd-deliver` replaces every full-suite run of `/odd-deliver` with the acceptance tests plus the scoped verification, and reports the scoped `Tests:` line (spec §3.4.2).

**File(s):** `skills/agentic-odd-deliver/SKILL.md` (modify: 4 anchored edits)

**Types/Signatures:**

Edit (a) — append item 10 to `## Differences from /odd-deliver`. Insert this line immediately after the line of item 9 (it starts `9. **Final summary.**` and ends `The suggested commit message is still produced, inside the Result.`), before the blank line that precedes `## Inline roles`:

```markdown
10. **Scoped verification.** The delivery never runs the full test suite: it runs the lint plus the tests that are new or changed in the unit, and the loop's quality gate runs the only full suite. Wherever `/odd-deliver` runs the full test suite (Green step 2, Scoped Review step 2, Close step 1), run the acceptance tests plus the scoped verification of `${CLAUDE_PLUGIN_ROOT}/skills/agentic-implement/SKILL.md` (section "Scoped verification"), with the Startup baseline sha as its baseline. Launch test-agent at Green in **Scoped verification mode** with that baseline; it still makes the acceptance tests pass. The Delivery Record's `**Tests:**` line names the scoped command. A card Done-when that asks for the full test suite is verified with the scoped verification and reported as `deferred to gate`.
```

Edit (b) — Circular Fixes. Replace `the last state where the full suite and the acceptance tests passed` with `the last state where the scoped verification and the acceptance tests passed`.

Edit (c) — Outcome status `COMPLETE`. Replace `acceptance and full suite green` with `acceptance and scoped verification green`.

Edit (d) — Result block. Replace the line
``- **Tests:** <added> added, <updated> updated — full suite command: `<exact command>` — <passed> passed, <failed> failed, <skipped> skipped``
with:

```markdown
- **Tests:** <added> added, <updated> updated — scoped command: `<exact command, or none>` — <passed> passed, <failed> failed, <skipped> skipped — lint: `<exact command>` — exit <n> | none
```

Defensive contract (wire format parsed by gate step 1; spec §3.3):

```text
Agentic ODD Deliver Result — Tests: <a> added, <u> updated — scoped command: `<cmd|none>` — <p> passed, <f> failed, <s> skipped — lint: `<cmd>` — exit <n> | none
  Validates:  filled from the Close run: acceptance tests plus scoped verification, baseline = Startup baseline sha;
              `none` values as in agentic-implement's Scoped verification section
  Fails with: <f> > 0 or lint exit ≠ 0 -> outcome not COMPLETE (PARTIAL via Agent Failure / Circular Fixes)
  Invariants: `<failed> failed` stays parseable by gate step 1; `full suite command` never appears in the file
```

**Implementation Notes:**
- Item 10 references `${CLAUDE_PLUGIN_ROOT}/skills/agentic-implement/SKILL.md`, which exists (check 4). It names the section in prose ("section "Scoped verification""), not as a markdown link, so no cross-file anchor is involved.
- The `Acceptance green:` and `Red phase verified:` lines are unchanged. Red stays acceptance-tests-only (spec §4.1 ODD 1).
- `/odd-deliver` itself (`skills/odd-deliver/SKILL.md`) MUST NOT change. Item 10 overrides it for the agentic run only (spec §1.1).
- After this step, the file contains no `full suite command` in any letter case (P-3; spec §8.1).

**Done-when:**
- `python3 -I scripts/lint_plugin.py` prints exactly 5 problem lines, all with the `scoped-verification contract:` prefix. None is in `skills/agentic-odd-deliver/SKILL.md` or `skills/agentic-implement/SKILL.md`.
- `grep -ci 'full suite command' skills/agentic-odd-deliver/SKILL.md` prints `0`.
- `git diff --quiet -- skills/odd-deliver/SKILL.md skills/spec-implement/SKILL.md` exits 0.

---

## Step 2.3 — `test-agent`: Scoped verification mode

**Goal:** test-agent has an opt-in **Scoped verification mode** that runs only the lint and the new or changed tests. All other callers keep today's behaviour (spec §3.4.3, D-5, EC-8).

**File(s):** `agents/test-agent.md` (modify: 1 insertion)

**Types/Signatures:**

Insert this block, followed by one blank line, immediately before the line `## Implementation Standards:` (that is, after the last item of `### Acceptance-first Mode (red phase):`):

```markdown
### Scoped verification mode:

Used by the agentic delivery skills (`agentic-implement`, `agentic-odd-deliver`), whose loop runs the full suite once in its quality gate. This mode applies **only when the invoker explicitly requests "Scoped verification mode"**; otherwise the normal workflows above apply.

1. **Input**: the code to test and the baseline commit.
2. **Write and fix tests** with the normal workflows above and every Universal Quality Constraint.
3. **Run only** the project's lint (static-analysis) command and the tests that are new or changed since the baseline (`git diff --name-only <baseline>` plus untracked test files), with the test runner restricted to those files or cases. Where the Test Fixing Process says "Run test suite", run these tests.
4. Never run the full test suite in this mode.
5. **Report**: the exact scoped test command with its passed, failed and skipped counts, and the exact lint command with its exit status (`none` for a command the project does not have).
```

Defensive contract:

```text
test-agent — Scoped verification mode
  Validates:  active only when the invoker's request names "Scoped verification mode"; input = code to test + baseline commit
  Fails with: unresolved failing scoped tests or a non-zero lint -> reported as unresolved (the invoker's Agent Failure path)
  Invariants: never runs the full test suite in this mode; without the explicit request the normal workflows
              (which may run the full suite) apply unchanged
```

**Implementation Notes:**
- Do not touch the frontmatter (`tools`, `model`) or any other section. Check 3 lints the agent frontmatter.
- The heading ends with `:`, like its sibling `### Acceptance-first Mode (red phase):`. P-7 matches the stripped line `### Scoped verification mode:` exactly.

**Done-when:**
- `python3 -I scripts/lint_plugin.py` prints exactly 3 problem lines, all with the `scoped-verification contract:` prefix: the two `skills/agentic-backlog/SKILL.md` pins and the `README.md` section.
- `grep -c '^### Scoped verification mode:$' agents/test-agent.md` prints `1`.

---

## Step 2.4 — `agentic-backlog`: two local gate insertions

**Goal:** Gate step 1 also fails on a non-zero `lint:` exit, while a legacy `Tests:` without `lint:` still passes. Gate step 2 states that it is the unit's only full-suite run (spec §3.4.4, D-4, D-12).

**File(s):** `skills/agentic-backlog/SKILL.md` (modify: 2 in-line insertions; no other line changes)

**Types/Signatures:**

Edit (a) — Quality gate step 1, the bullet that starts with `   - tests are not all passing.`. It currently ends with
``…, `Acceptance green: no`, or `Red phase verified: no`;``
Insert before that final `;` a full stop (plan decision PD-1, see the overview) followed by the spec text, so that the bullet ends:

```markdown
`Acceptance green: no`, or `Red phase verified: no`. Both: the `lint:` segment of `Tests:` reports `exit <n>` with n ≠ 0 (a `Tests:` field without a `lint:` segment, as written by 1.4.x and earlier, does not fail on this);
```

The inserted text (after `` `Red phase verified: no` ``) is `.` plus the spec §3.4.4 (a) block verbatim:

```markdown
 Both: the `lint:` segment of `Tests:` reports `exit <n>` with n ≠ 0 (a `Tests:` field without a `lint:` segment, as written by 1.4.x and earlier, does not fail on this)
```

Edit (b) — Quality gate step 2, its first line (`2. **Up-to-date, fresh build + lint + full test suite.** Do not trust the delivery skill's report.`). Append at the end of that line, after `Do not trust the delivery skill's report.`:

```markdown
 This is the unit's only full-suite run: the delivery skills run the lint plus the tests that are new or changed in the unit (`scoped command:` in `Tests:`).
```

Defensive contract (gate step 1 is the parser of the `Tests:` wire format; spec §3.3, EC-6):

```text
Quality gate step 1 — Tests: parsing
  Validates:  SDD `all passing: no` -> FAIL; ODD `<failed> failed` with failed > 0 -> FAIL (unchanged);
              both: `lint:` segment `exit <n>` with n ≠ 0 -> FAIL
  Fails with: FAIL -> Failure handling, as for failing tests
  Invariants: a `Tests:` field with no `lint:` segment (1.4.x and earlier) never fails on that ground;
              `lint: none` never fails; a zero scoped count (`scoped command: none — 0 passed, …`) is a count,
              so the "no test count" evidence rule is satisfied
Quality gate step 2.4 — unchanged; it is the unit's only full-suite run
```

**Implementation Notes:**
- **Only these two lines change.** No reflow, no new line, no change to neighbouring bullets. Two unmerged branches edit this file (spec §1.1, soft). Lint checks 7, 9–12 and the others that read this file must stay at 0 problems. Check this by inspecting `git diff -- skills/agentic-backlog/SKILL.md` right after the edit: two lines changed in place. This is an implementation check, not a Done-when, because later commits by the loop would make a diff count meaningless.
- Use an exact-substring edit on each line, never a rewrite of the paragraph.
- The pins after `normalize()` are `This is the unit's only full-suite run` and `the lint: segment of Tests: reports exit <n> with n ≠ 0`. The apostrophe is ASCII `'`.

**Done-when:**
- `python3 -I scripts/lint_plugin.py` prints exactly 1 problem line: `README.md:1: scoped-verification contract: no '### Who runs what' section`.
- `grep -c "This is the unit's only full-suite run" skills/agentic-backlog/SKILL.md` prints `1`, and `grep -c 'as written by 1.4.x and earlier, does not fail on this);' skills/agentic-backlog/SKILL.md` prints `1`.

---

## Step 2.5 — README: "Who runs what" and two Result-table rows

**Goal:** The README documents who runs which tests, and the Result table names the new `Tests:` content (spec §3.4.6, SC-4, D-10).

**File(s):** `README.md` (modify: 1 insertion, 2 in-line replacements)

**Types/Signatures:**

Edit (a) — under `## Agentic Skills`, after the line that starts `` `agentic-backlog` has no interactive counterpart: `` and its following blank line, and before `### Requirements`, insert this block followed by one blank line:

```markdown
### Who runs what

Each unit the backlog loop delivers runs the full test suite only in the quality gate, once per gate run.

| Who | Runs | When |
|-----|------|------|
| `agentic-implement`, `agentic-odd-deliver` (and test-agent in its Scoped verification mode) | The lint plus the tests that are new or changed in the unit, never the full suite. `Tests:` reports `scoped command:` with its counts and `lint:` with its exit status. | After each step (SDD), at Green, after review fixes and at Close (ODD), and at Completion |
| `agentic-backlog` quality gate, step 2.4 | Build, lint and the full suite, once per gate run | Before any push or PR, and again after each fix pass |
| `quality-gate-agent` | Nothing: it reads the diff and the tests | Gate step 3 |
| `implement`, `odd-deliver` (interactive) | The full suite, as before | During delivery |
| You, when you run an agentic delivery skill outside the loop | The full suite | Before you commit |

A plan or card item that asks for the full suite is reported as `deferred to gate` by the agentic delivery skills.
```

Edit (b1) — Result-block table, `agentic-implement` row (it starts ``| `agentic-implement` | `## Agentic Implement Result` |``). Replace ``tests (`all passing`)`` with ``tests (`all passing`, `scoped command:` and `lint:` with counts)``.

Edit (b2) — Result-block table, `agentic-odd-deliver` row (it starts ``| `agentic-odd-deliver` | `## Agentic ODD Deliver Result` |``). Replace `red phase verified, tests, review findings,` with ``red phase verified, tests (`scoped command:` and `lint:` with counts), review findings,``.

Defensive contract: n/a. This is documentation and exposes no symbol.

**Implementation Notes:**
- The new `###` section sits between the Result-block table's trailing sentence and `### Requirements`. Its lint section ends at `### Requirements` (P-9 stops at level ≤ 3).
- The new table contains no `|` inside cells, so no escaping is needed.
- Do not touch any other README line. The `- **Lint:**`-style lines and the Backlog Loop sections are edited by unmerged branches. Right after the edit, inspect `git diff -- README.md`: the two table rows are replaced in place, and the new block is the only insertion. This is an implementation check, not a Done-when; docs-agent may legitimately touch the README later in the delivery.

**Done-when:**
- `python3 -I scripts/lint_plugin.py` exits 0 and prints `lint_plugin: 0 problem(s)` (with the unchanged plugin version).
- `grep -c '^### Who runs what$' README.md` prints `1`.
- `grep -c 'tests (`all passing`, `scoped command:` and `lint:` with counts)' README.md` prints `1`, and `grep -c 'red phase verified, tests (`scoped command:` and `lint:` with counts), review findings,' README.md` prints `1`.

---

## Step 2.6 — CLAUDE.md: lint bullet clause

**Goal:** The maintainer instructions name the new lint contract (spec §3.4.7).

**File(s):** `CLAUDE.md` (modify: 1 in-line insertion)

**Types/Signatures:**

In the bullet that starts `- **Lint (deterministic, free):**`, insert this text immediately before its final `. Must exit 0.`. The bullet currently ends `… and never infers done from PRs). Must exit 0.`:

```text
, and the scoped-verification contract (check 13: both agentic delivery skills carry the scoped-verification sentence, the `scoped command:` / `lint:` `Tests:` line and `deferred to gate`, and never `full suite command`; `agents/test-agent.md` has the Scoped verification mode; the gate says its run is the unit's only full-suite run and fails on a non-zero `lint:` exit; README `Who runs what`)
```

The bullet then ends: `` … and never infers done from PRs), and the scoped-verification contract (check 13: … README `Who runs what`). Must exit 0. ``

Defensive contract: n/a. This is documentation and exposes no symbol.

**Implementation Notes:**
- One line changes: the Lint bullet is a single line. No reflow. An unmerged branch also appends to this bullet. Right after the edit, inspect `git diff -- CLAUDE.md`: one line changed in place. This is an implementation check, not a Done-when.
- CLAUDE.md is not linted. Verify it by the phrase checks below.

**Done-when:**
- `grep -c 'and the scoped-verification contract (' CLAUDE.md` prints `1`.
- `grep -c "README \`Who runs what\`). Must exit 0.$" CLAUDE.md` prints `1` (the clause sits right before the bullet's final `. Must exit 0.`).
- `python3 -I scripts/lint_plugin.py` exits 0.
