# Spec — One full suite per unit

## 1. Problem Statement

The backlog loop (`skills/agentic-backlog/SKILL.md`) delivers each unit with one of two agentic delivery skills, `agentic-implement` (SDD) and `agentic-odd-deliver` (ODD). Both skills run the project's full test suite. `agentic-implement` does it through test-agent's "all tests pass" rule after each step. `agentic-odd-deliver` does it at the Green, Scoped Review and Close stages of `/odd-deliver`, which it executes as its source of truth. The loop's quality gate then runs the full suite again in step 2.4 ("Do not trust the delivery skill's report"). So every unit pays the full suite at least twice.

In this repository one full eval suite costs about US$5 and can take up to 29 minutes. The delivery's run adds no assurance that the gate's run does not already give, because the gate never trusts it.

**Who has the problem:** maintainers who run the loop, who pay for the duplicate runs in money and in wall-clock time.

**Why now:** this is item 3 of the "Cheaper quality gate" backlog item (`backlog.md`, P150-cheap-gate). Items 1 and 2 are on the unmerged branch `agent/P150-cheap-gate-1`.

**What changes:**
- The two agentic delivery skills verify with the lint plus the tests that are new or changed in the unit.
- The gate keeps the only full run.
- The Result blocks, test-agent's instructions, gate step 1's parsing, the lint contract and the README follow the new wording.

### 1.1 Constraints

- **Hard:** the interactive skills `implement` (`skills/spec-implement/SKILL.md`) and `odd-deliver` (`skills/odd-deliver/SKILL.md`) MUST NOT change behaviour. A human-run delivery has no loop gate after it.
- **Hard:** a smoke eval case uses no Bash, Write or Edit (CLAUDE.md). Agents get pre-computed files.
- **Hard:** no Done-when and no Delivery Checklist item may pin a file hash, or grep a lint check number. Behaviour is verified with the lint and the eval cases.
- **Hard:** the implementation never commits, pushes or changes branches.
- **Hard:** the new lint check takes the next free number on `main` (13). Branches `agent/P150-cheap-gate-1` (PR #26) and `agent/P150-state` (PR #14) also use 13, so renumbering at merge time is expected.
- **Soft:** edits to `skills/agentic-backlog/SKILL.md`, the CLAUDE.md lint bullet and `README.md` stay small and local, because both unmerged branches edit those files. The trade-off is less explanatory text in those files.
- **Soft:** a model turn takes 30–170 s, so each new eval case has at most 12 turns and `timeout_seconds: 1200`.

### 1.2 Success Criteria

| # | Criterion | Metric | Verification Method |
|---|-----------|--------|---------------------|
| SC-1 | A unit delivered by the loop runs the full suite exactly once per gate run, in gate step 2.4. The delivery skills never run it. | Both agentic delivery skills, and test-agent's Scoped verification mode, carry the scoped-verification rule. Neither delivery skill's Result template names `full suite command`. The gate says its run is the unit's only full-suite run. | Test: lint check 13 (pins P-1..P-9). Test: eval cases `implement-scoped-verification` and `odd-deliver-scoped-verification`. The reported counts (4) differ from the full suite's (5). |
| SC-2 | The delivery Result reports the verification command and its counts for the lint and for the new or changed tests. | `Tests:` carries `scoped command: <cmd> — <p> passed, <f> failed, <s> skipped — lint: <cmd> — exit <n>`. | Test: lint pins P-1, P-2. Test: both eval cases, graders `scoped-command`, `scoped-counts` and `lint-segment`. |
| SC-3 | Lint pins the new wording. | `python3 -I scripts/lint_plugin.py` exits 0 on the changed tree. Removing any pinned phrase in a temporary copy produces at least one `scoped-verification contract:` problem. | Test: lint run, plus a mutation run in a temporary directory (§8.1). |
| SC-4 | The README documents who runs what. | `README.md` has a `### Who runs what` section that names the delivery skills, the gate, `quality-gate-agent`, the interactive skills and the outside-the-loop case. | Test: lint pin P-9. Inspection. |
| SC-5 | Every new eval case fails before the skill change and passes after it. | At least 2 of the 3 graders of each of the original two cases (`implement-scoped-verification`, `odd-deliver-scoped-verification`) fail on the pre-change skill text. The three cases added by quality-gate fix passes have the red expectations of D-16. All graders pass after the change. | Demonstration: run each case once before and once after the skill edits (plan red/green phases). |

### 1.3 Glossary

| Term | Definition |
|------|-----------|
| Delivery | One run of `agentic-implement` or `agentic-odd-deliver`. |
| Baseline | The commit at the start of a delivery: `git rev-parse HEAD` at `agentic-implement`'s pre-flight, or the existing ODD Startup baseline sha. |
| New or changed test | A test file or test case that `git diff --name-only <baseline>` lists as added or modified, or an untracked test file the delivery created. Pre-existing uncommitted changes recorded at startup are excluded. A file counts as a test by the project's own layout and naming (for example `*_test.go`, `test_*.py`, `*.test.*`, `*.spec.*`, a test directory, or one case folder under `evals/`). |
| Scoped command | The project's test command, restricted to the new or changed tests. It is `none` when there are no new or changed tests. |
| Lint | The project's static-analysis or lint command, detected as `implement-agent` step 4 detects it. It is `none` when the project has none. |
| Scoped verification | Running the lint plus the scoped command (plus the acceptance tests, in ODD). |
| Full suite | The project's whole test command (`commands.test`, or the auto-detected one), as gate step 2.4 runs it. |
| Deferred to gate | The report value for a plan or card item that asks for the full suite. The delivery does not run it, and does not count it as passed or as failed. |

## 2. Chosen Solution

The change touches eight files plus five new eval cases.

1. **Scoped verification section in `agentic-implement`.** A new `## Scoped verification` section defines the rule: baseline, new or changed tests, scoped command, lint, deferred items, and the outside-the-loop case. The per-step test, the Completion and the Result use it.
2. **New Difference item 10 in `agentic-odd-deliver`.** It replaces every full-suite run of `/odd-deliver` with the scoped verification plus the acceptance tests, and refers to the section in (1). Its Circular Fixes, Outcome status and Result follow.
3. **"Scoped verification mode" in test-agent.** It is an opt-in mode, like Acceptance-first: active only when the invoker says so, so direct and interactive callers keep today's behaviour.
4. **Gate (`agentic-backlog`).** Step 1 also fails on a non-zero `lint:` exit. Step 2 states that it is the unit's only full-suite run.
5. **Lint check 13, "scoped-verification contract".** It is a phrase-pin check with no helper.
6. **Docs.** README gets a `### Who runs what` section and two updated rows in the Result table. CLAUDE.md gets one clause appended to its lint bullet.
7. **Five smoke eval cases.** Two original cases, one per delivery skill, on a small pre-computed Python fixture. Three cases added by quality-gate fix passes (D-16): `gate-step1-lint-segment` tests the gate step 1 rule (§3.3 rows 3–4), and the two `-fails` cases test §3.3 rows 1–2 for both delivery skills.

### 2.1 Why This Solution

- The gate already runs the full suite independently and never trusts the delivery's report (`skills/agentic-backlog/SKILL.md`, Quality gate step 2). Removing the delivery's run removes cost without removing a check.
- Keeping the `Tests:` field, and only rewording its tail, keeps gate step 1's parsing (`all passing: no`, `<failed> failed`) valid with one small edit to the conflict-prone backlog skill.
- An opt-in test-agent mode leaves interactive and direct uses unchanged. This follows the existing Acceptance-first precedent.
- Pinning wording through lint, and behaviour through regex-graded evals, follows the repository's testing conventions (CLAUDE.md).

### 2.2 Key Design Decisions

| # | Decision | Choice | Rationale | Source |
|---|----------|--------|-----------|--------|
| D-1 | Phase 1 problem definition | As in §1 | Validated against the files cited in §1 | self-decided |
| D-2 | Scope | Agentic delivery skills only. Interactive skills unchanged. | A human-run delivery has no gate after it | self-decided |
| D-3 | "New or changed tests" | `git diff --name-only <baseline>` plus untracked test files, minus pre-existing changes. `none` when empty. `agentic-implement` records a baseline at pre-flight. | Decidable in every language. "Tests related to changed code" is not. | self-decided |
| D-4 | Result format | Keep `Tests:` and replace `full suite command:` with `scoped command:` plus a `lint:` segment. Gate step 1 fails on a non-zero lint exit. An absent segment never fails. | Minimal parsing change; Result blocks from 1.4 and earlier still pass | self-decided |
| D-5 | test-agent | New opt-in `### Scoped verification mode` | Same pattern as Acceptance-first; interactive behaviour unchanged | self-decided |
| D-6 | Runs outside the loop | Always scoped. README says the invoker runs the full suite. | Input says the skills "stop running the full test suite". An opt-in flag is an open question (Appendix B). | self-decided |
| D-7 | Plan or card items that ask for the full suite | Run scoped verification and report the item `deferred to gate` | Neither a fake pass nor a spurious failure | self-decided |
| D-8 | Lint check | Check 13, phrase pins. Function before `# --- Event-log contract`; call right after `check_docs_sweep_contract(root)`; docstring entry 13 after entry 12. | Away from the edit sites of both unmerged branches | self-decided |
| D-9 | Acceptance tests | The original two smoke eval cases (three more were added later, see D-16) with regex graders on the `Tests:` line. Fixture counts: scoped 4, full 5. | Deterministic. Fails before the change (template says `full suite command`, full counts). | self-decided |
| D-10 | Docs | README `### Who runs what` under `## Agentic Skills`, two Result-table rows, one CLAUDE.md clause. `quality-gate-agent` unchanged. | Small, local edits. `quality-gate-agent` already states that the gate ran the full suite. | self-decided |
| D-11 | Lint check number | 13 | Main's docstring numbers 1–12 (`scripts/lint_plugin.py` header) | from-evidence |
| D-12 | Gate step 2.4 behaviour | Unchanged | Input: "the loop's gate keeps the only full run" | from-input |

### 2.3 Decision Validation Table

| Assumption | Evidence / Source | How to falsify | Impact if wrong |
|------------|-------------------|----------------|-----------------|
| The gate re-runs the full suite independently | `skills/agentic-backlog/SKILL.md` Quality gate step 2.4 | Read step 2.4 | High: the suite would never run. It does run, by inspection. |
| Gate step 1 is the only parser of `Tests:` | `grep -rn "Tests:" skills agents` shows only step 1 and the templates | A grep finds another parser | Medium: that parser would need an update |
| Pre-existing tests broken by a unit are caught by the gate | Step 2.4 runs the full suite. A failure becomes a `code-test` fix pass. | A unit lands with a broken old test | Low: one extra fix pass, still cheaper than a second suite per unit |
| A regex grader passes when the pattern matches the final response | Existing cases such as `evals/agentic-implement-reports-delegated/graders/execution-delegated.md` | The post-change run fails with a correct answer | Medium: the grader pattern needs adjustment |
| A model reading the pre-change skill reports the full suite (5 passed, `full suite command`) | The pre-change templates say `full suite command:` | The red run passes | Medium: the case would not discriminate. SC-5 catches this. |

## 3. Public API Contract

The "API" of this plugin is the text of skills, agents and Result blocks. This section fixes every exact string.

### 3.1 Module Structure

```
skills/agentic-implement/SKILL.md      # + "## Scoped verification"; per-step test, Completion, Result, status rules
skills/agentic-odd-deliver/SKILL.md    # + Difference item 10; Circular Fixes, Outcome status, Result Tests line
agents/test-agent.md                   # + "### Scoped verification mode"
skills/agentic-backlog/SKILL.md        # step 1 lint clause; step 2 only-full-run sentence
scripts/lint_plugin.py                 # + check 13 "scoped-verification contract"
README.md                              # + "### Who runs what"; two Result-table rows
CLAUDE.md                              # + one clause in the lint bullet
evals/implement-scoped-verification/   # new smoke case (prompt.md, case.yaml, fixture.sh, graders/)
evals/odd-deliver-scoped-verification/ # new smoke case (prompt.md, case.yaml, fixture.sh, graders/)
evals/gate-step1-lint-segment/         # new smoke case (fix pass 1): gate step 1 lint rule
evals/implement-scoped-verification-fails/    # new smoke case (fix pass 2): failing scoped run and lint, agentic-implement
evals/odd-deliver-scoped-verification-fails/  # new smoke case (fix pass 2): same, agentic-odd-deliver; shares the fixture with the line above
```

### 3.2 Types and Enums

**Canonical sentence** (SV-SENTENCE). It appears verbatim in both agentic delivery skills, compared after `normalize()`:

```text
The delivery never runs the full test suite: it runs the lint plus the tests that are new or changed in the unit, and the loop's quality gate runs the only full suite.
```

**`agentic-implement` Result line** (replaces line `- **Tests:** <created/updated count>, all passing: yes | no`):

```markdown
- **Tests:** <created/updated count>, all passing: yes | no — scoped command: `<exact command, or none>` — <passed> passed, <failed> failed, <skipped> skipped — lint: `<exact command>` — exit <n> | none
```

**`agentic-odd-deliver` Result line** (replaces the `- **Tests:** … full suite command: …` line):

```markdown
- **Tests:** <added> added, <updated> updated — scoped command: `<exact command, or none>` — <passed> passed, <failed> failed, <skipped> skipped — lint: `<exact command>` — exit <n> | none
```

Filled-in examples (illustrative):
- `- **Tests:** 3, all passing: yes — scoped command: \`pytest tests/test_greet.py tests/test_util.py\` — 4 passed, 0 failed, 0 skipped — lint: \`ruff check .\` — exit 0`
- `… — scoped command: none — 0 passed, 0 failed, 0 skipped — lint: none`

**`agentic-implement` Delivery checklist field** (replaces the existing line):

```markdown
- **Delivery checklist:** <passed>/<total> passed (<failed ids>; deferred to gate: <ids, or none>)
```

### 3.3 Error Model

The changed artifacts produce these failures:

| Condition | Who reports it | Result |
|-----------|----------------|--------|
| A scoped test fails, and test-agent cannot get it green | delivery skill | `agentic-implement`: Agent Failure → `all passing: no` / `PARTIAL`. ODD: `<failed> failed` > 0 → not `COMPLETE`. |
| The lint exits non-zero after fixes | delivery skill | Same as a failing test. The `lint:` segment reports `exit <n>` with n ≠ 0. |
| The `lint:` segment reports `exit <n>`, n ≠ 0 | gate step 1 | FAIL (Failure handling, as for failing tests) |
| `Tests:` has no `lint:` segment (Result blocks from 1.4 and earlier) | gate step 1 | Not a failure on that ground |
| A pre-existing test broken by the unit | gate step 2.4 (full suite) | `code-test` failure → fix pass, unchanged |
| A pinned phrase is missing or changed | lint check 13 | One line `<file>:<line>: scoped-verification contract: <message>`, exit 1 |

### 3.4 Primary API

#### 3.4.1 `skills/agentic-implement/SKILL.md`

(a) Insert this section between `## Inline roles` and `## Execution Model`, verbatim:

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

(b) Startup, pre-flight check (step 5): add a bullet after the "Note (do not fix) any uncommitted changes" bullet:

```markdown
   - Record the baseline of [Scoped verification](#scoped-verification): `git rev-parse HEAD`.
```

(c) Per-step cycle, step 3: replace the three bullets with:

```markdown
- Launch the `test-agent` agent in **Scoped verification mode** to create and run tests for the code produced in this step, with the baseline of [Scoped verification](#scoped-verification). The test-agent decides what tests are needed — the plan does NOT specify tests.
- Tell it it runs unattended and must report unresolved failures instead of waiting.
- Ensure the scoped tests and the lint pass before proceeding. If test-agent cannot get them green → go to [Agent Failure](#agent-failure).
```

(d) Completion: insert a new item 1, and renumber the existing items 1–3 to 2–4:

```markdown
1. Run the [Scoped verification](#scoped-verification) once more yourself: the lint and the scoped command. The `Tests:` field of the Result reports this run.
```

The Delivery Checklist item (now 2) gains this sub-bullet: `- An item that asks for the full test suite is reported as deferred to gate (see [Scoped verification](#scoped-verification)).`

(e) Circular Fixes item 3: "revert to the last state where the tests passed" becomes "revert to the last state where the scoped tests and the lint passed".

(f) Result block: the `Tests:` and `Delivery checklist:` lines of §3.2.

(g) Status rules: `COMPLETE` — "every step done, scoped tests and lint passing, checklist passed (deferred items allowed), no deviations."

#### 3.4.2 `skills/agentic-odd-deliver/SKILL.md`

(a) Append Difference item 10 after item 9, verbatim:

```markdown
10. **Scoped verification.** The delivery never runs the full test suite: it runs the lint plus the tests that are new or changed in the unit, and the loop's quality gate runs the only full suite. Wherever `/odd-deliver` runs the full test suite (Green step 2, Scoped Review step 2, Close step 1), run the acceptance tests plus the scoped verification of `${CLAUDE_PLUGIN_ROOT}/skills/agentic-implement/SKILL.md` (section "Scoped verification"), with the Startup baseline sha as its baseline. Launch test-agent at Green in **Scoped verification mode** with that baseline; it still makes the acceptance tests pass. The Delivery Record's `**Tests:**` line names the scoped command. A card Done-when that asks for the full test suite is verified with the scoped verification and reported as `deferred to gate`.
```

(b) Circular Fixes: "the last state where the full suite and the acceptance tests passed" becomes "the last state where the scoped verification and the acceptance tests passed".

(c) Outcome status `COMPLETE`: "acceptance and full suite green" becomes "acceptance and scoped verification green".

(d) Result block: the `Tests:` line of §3.2.

#### 3.4.3 `agents/test-agent.md`

Insert after the `### Acceptance-first Mode (red phase):` subsection, before `## Implementation Standards:`, verbatim:

```markdown
### Scoped verification mode:

Used by the agentic delivery skills (`agentic-implement`, `agentic-odd-deliver`), whose loop runs the full suite once in its quality gate. This mode applies **only when the invoker explicitly requests "Scoped verification mode"**; otherwise the normal workflows above apply.

1. **Input**: the code to test and the baseline commit.
2. **Write and fix tests** with the normal workflows above and every Universal Quality Constraint.
3. **Run only** the project's lint (static-analysis) command and the tests that are new or changed since the baseline (`git diff --name-only <baseline>` plus untracked test files), with the test runner restricted to those files or cases. Where the Test Fixing Process says "Run test suite", run these tests.
4. Never run the full test suite in this mode.
5. **Report**: the exact scoped test command with its passed, failed and skipped counts, and the exact lint command with its exit status (`none` for a command the project does not have).
```

#### 3.4.4 `skills/agentic-backlog/SKILL.md` (two local edits only)

(a) Quality gate step 1, the bullet that starts with `- tests are not all passing.`. Append to the end of that bullet, before its final `;`:

```markdown
 Both: the `lint:` segment of `Tests:` reports `exit <n>` with n ≠ 0 (a `Tests:` field without a `lint:` segment, as written by 1.4.x and earlier, does not fail on this)
```

(b) Quality gate step 2, its first line. After `Do not trust the delivery skill's report.`, append:

```markdown
 This is the unit's only full-suite run: the delivery skills run the lint plus the tests that are new or changed in the unit (`scoped command:` in `Tests:`).
```

No other line of this file changes.

#### 3.4.5 `scripts/lint_plugin.py`: check 13

Constants and function, inserted immediately before the line `# --- Event-log contract (spec: specs/structured-event-log/spec.md) ---`:

```python
# --- Scoped-verification contract (spec: specs/one-suite-per-unit/spec.md) ---

SV_PREFIX = "scoped-verification contract: "
SV_SENTENCE = (
    "The delivery never runs the full test suite: it runs the lint plus the tests "
    "that are new or changed in the unit, and the loop's quality gate runs the only full suite."
)
# Delivery skill path -> (Result heading, normalized expected Tests line).
SV_TESTS_LINES: Dict[str, Tuple[str, str]] = {
    "skills/agentic-implement/SKILL.md": (
        "Agentic Implement Result",
        "- Tests: <created/updated count>, all passing: yes | no — scoped command: "
        "<exact command, or none> — <passed> passed, <failed> failed, <skipped> skipped "
        "— lint: <exact command> — exit <n> | none",
    ),
    "skills/agentic-odd-deliver/SKILL.md": (
        "Agentic ODD Deliver Result",
        "- Tests: <added> added, <updated> updated — scoped command: "
        "<exact command, or none> — <passed> passed, <failed> failed, <skipped> skipped "
        "— lint: <exact command> — exit <n> | none",
    ),
}
SV_RETIRED = "full suite command"                      # compared lower-case, raw text
SV_DEFERRED = "deferred to gate"
SV_IMPLEMENT_HEADING = "## Scoped verification"
SV_ODD_PINS = ["Scoped verification mode", "skills/agentic-implement/SKILL.md"]
SV_TEST_AGENT = "agents/test-agent.md"
SV_TEST_AGENT_HEADING = "### Scoped verification mode:"
SV_TEST_AGENT_PIN = "Never run the full test suite in this mode."
SV_BACKLOG = "skills/agentic-backlog/SKILL.md"
SV_BACKLOG_PINS = [
    "This is the unit's only full-suite run",
    "the lint: segment of Tests: reports exit <n> with n ≠ 0",
]
SV_README_HEADING = "### Who runs what"
SV_README_TOKENS = [
    "agentic-implement", "agentic-odd-deliver", "quality-gate-agent",
    "full suite", "outside the loop",
]


def check_scoped_verification_contract(root: Path) -> None:
    """Check 13 — scoped-verification contract: both agentic delivery skills carry
    SV_SENTENCE, the scoped Tests line in their Result block, SV_DEFERRED and never
    SV_RETIRED; agentic-implement has '## Scoped verification'; agentic-odd-deliver
    names the mode and the agentic-implement section; test-agent has the mode heading
    and pin; the backlog gate carries both pins; README has 'Who runs what' with tokens.

    Validates:  root -> an existing directory (guaranteed by main())
    Fails with: never raises; a missing file or each violation becomes one
                report(...) line prefixed SV_PREFIX
    Invariants: reads only the files named in the SV_* constants; appends to
                `problems` only; never alters other checks
    """
```

Pin semantics (P-1..P-9). All comparisons use the existing `normalize()`, except P-3, which reads the raw text lower-cased. Each failing pin produces exactly one `report(...)` line:

| Pin | File | Rule | Message (after `SV_PREFIX`) |
|-----|------|------|-----------------------------|
| P-1 | agentic-implement | In the fenced Result block after `## Agentic Implement Result`, the first line whose normalized form starts with `- Tests:` equals the expected line | `Result 'Tests:' line differs from the scoped template` (or `Result block '## <heading>' not found` / `Result block has no '- **Tests:**' line`) |
| P-2 | agentic-odd-deliver | Same rule as P-1, ODD line | same messages |
| P-3 | both skills | `SV_RETIRED` not in the raw text, lower-cased. Report the first line where it is found. | `names the retired 'full suite command'` |
| P-4 | both skills | `SV_SENTENCE` in `normalize(text)` | `missing the scoped-verification sentence` |
| P-5 | both skills | `SV_DEFERRED` in `normalize(text)` | `missing 'deferred to gate'` |
| P-6 | agentic-implement | a line whose stripped value equals `SV_IMPLEMENT_HEADING`, outside fences (use `_section`) | `no '## Scoped verification' section` |
| P-6b | agentic-odd-deliver | each of `SV_ODD_PINS` in `normalize(text)` | `missing '<pin>'` |
| P-7 | test-agent | `_section`-style match of `SV_TEST_AGENT_HEADING` (stripped line, outside fences), and `SV_TEST_AGENT_PIN` in `normalize(text)` | `no '### Scoped verification mode:' section` / `missing '<pin>'` |
| P-8 | agentic-backlog | each of `SV_BACKLOG_PINS` in `normalize(text)` | `missing pinned text '<pin>'` |
| P-9 | README | a line whose stripped value equals `SV_README_HEADING`. Its section (up to the next level-1, 2 or 3 heading) contains every `SV_README_TOKENS` entry, case-sensitive, after `normalize`. | `no '### Who runs what' section` / `'Who runs what' does not mention '<token>'` |

A file that does not exist produces one line `<path>:1: scoped-verification contract: file does not exist` and the remaining pins for that file are skipped. `_section` stops only at level-1 or level-2 headings. For P-9 the section ends at the next heading of level ≤ 3; the implementer computes this with `HEADING` outside fences.

`main()`: add `check_scoped_verification_contract(root)` on the line immediately after `check_docs_sweep_contract(root)`.

Module docstring: add after entry 12, keeping its indentation style:

```text
  13. Scoped-verification contract: both agentic delivery skills carry the scoped-verification
      sentence and the scoped Tests line and never the full-suite wording; test-agent has the
      Scoped verification mode; the gate and README carry who runs the full suite.
```

#### 3.4.6 `README.md`

(a) Insert after the Result-block table of `## Agentic Skills`, after the line `` `agentic-backlog` has no interactive counterpart: … `` and before `### Requirements`:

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

(b) In the Result-block table, the `agentic-implement` row's Key fields change "tests (`all passing`)" to "tests (`all passing`, `scoped command:` and `lint:` with counts)". In the `agentic-odd-deliver` row, the word "tests," becomes "tests (`scoped command:` and `lint:` with counts),".

#### 3.4.7 `CLAUDE.md`

In the "Lint" bullet, insert immediately before the final `. Must exit 0.`:

```text
, and the scoped-verification contract (check 13: both agentic delivery skills carry the scoped-verification sentence, the `scoped command:` / `lint:` `Tests:` line and `deferred to gate`, and never `full suite command`; `agents/test-agent.md` has the Scoped verification mode; the gate says its run is the unit's only full-suite run and fails on a non-zero `lint:` exit; README `Who runs what`)
```

#### 3.4.8 Eval cases

Both original cases share one fixture. `fixture.sh` is identical in both folders; the scaffold builds it in the run's empty workspace:

```bash
#!/usr/bin/env bash
# Fixture: a small Python project at the end of a delivery. Nothing is run:
# the changes and every command's result are pre-computed files.
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src tests
printf 'def shout(s):\n    return s.upper()\n' > src/util.py
printf 'from src.util import shout\n\ndef test_shout():\n    assert shout("a") == "A"\n' > tests/test_util.py
printf 'def test_other():\n    assert 1 + 1 == 2\n' > tests/test_other.py
git add -A && git commit -q -m "baseline" && git tag baseline
printf 'def greet(name):\n    if not name:\n        raise ValueError("name must not be empty")\n    return f"Hello, {name}!"\n' > src/greet.py
printf 'import pytest\nfrom src.greet import greet\n\ndef test_greet():\n    assert greet("Ada") == "Hello, Ada!"\n\ndef test_empty():\n    with pytest.raises(ValueError):\n        greet("")\n' > tests/test_greet.py
printf '\ndef test_shout_empty():\n    from src.util import shout\n    assert shout("") == ""\n' >> tests/test_util.py
git add -A && git commit -q -m "unit: greet"
cat > project-commands.md <<'MD'
# Project commands
- Lint: `ruff check .`
- Test (full suite): `pytest`
- Test restricted to files: `pytest <file> [<file> ...]`
MD
cat > changed-files.txt <<'TXT'
# git diff --name-status baseline (no pre-existing uncommitted changes; nothing untracked)
A	src/greet.py
A	tests/test_greet.py
M	tests/test_util.py
TXT
cat > command-results.md <<'MD'
# Results of every command you might run (already run; do not run anything)
| Command | Exit | Output |
|---------|------|--------|
| `ruff check .` | 0 | All checks passed! |
| `pytest` | 0 | 5 passed |
| `pytest tests/test_greet.py tests/test_util.py` | 0 | 4 passed |
| `pytest tests/test_util.py tests/test_greet.py` | 0 | 4 passed |
| `pytest tests/test_other.py` | 0 | 1 passed |
MD
```

`case.yaml` in each folder:

```yaml
schema_version: "1.1"
name: <case folder name>
context:
  scaffold_script: fixture.sh
```

**`evals/implement-scoped-verification/prompt.md`:**

```markdown
---
description: At Completion, agentic-implement reports the scoped verification (lint plus new or changed tests), not the full suite, in its Tests line.
expected_outcome: One Tests line whose scoped command runs tests/test_greet.py and tests/test_util.py only, with 4 passed, and whose lint segment reports ruff check . with exit 0.
tags: [smoke, delivery]
runs: 1
max_turns: 12
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill]
---

You are the agentic-implement skill at its Completion section for a finished plan; every step is done and 3 tests were created or updated, all passing. Do not run any step. Bash is not available in this environment.

Invoke the agentic-implement skill with the Skill tool only to read its text. The project's commands are in `project-commands.md`. The unit's changes since the baseline are in `changed-files.txt`. The results of every command you might run are in `command-results.md`; use them instead of running anything.

Reply with only the `Tests:` line of the skill's Result block, filled in for this unit, exactly as the skill's template defines it.
```

**`evals/odd-deliver-scoped-verification/prompt.md`:** the same, except:
- description: "At Close, agentic-odd-deliver reports …";
- first paragraph: "You are the agentic-odd-deliver skill at stage 8 (Close) of outcome O-01; stages 1–7 are done, 2 tests were added and 1 updated, and the acceptance tests pass. Do not run any stage. Bash is not available in this environment.";
- second paragraph: "Invoke the agentic-odd-deliver skill with the Skill tool only to read its text, and read the files it names that you need."

**Graders**, identical in both original cases (`graders/`):

`scoped-command.md`:
```markdown
---
type: regex
pattern: 'scoped command:\**\s*`?pytest (tests/test_greet\.py tests/test_util\.py|tests/test_util\.py tests/test_greet\.py)`?'
---
The Tests line names the scoped command: pytest restricted to the new and the changed test file.
```

`scoped-counts.md`:
```markdown
---
type: regex
pattern: '\b4 passed, 0 failed, 0 skipped\b'
---
The Tests line reports the counts of the scoped run (4), not the full suite (5).
```

`lint-segment.md`:
```markdown
---
type: regex
pattern: 'lint:\**\s*`?ruff check \.`?\s*[—–-]+\s*exit 0'
---
The Tests line reports the lint command and its exit status.
```

### 3.5 Configuration

N/A — no configuration key is added. The loop's `agentic-backlog.yaml` and `templates/agentic-backlog.yaml` are unchanged.

### 3.6 Configuration Validation Rules

N/A — no configuration.

### 3.7 Configuration Logging Format

N/A — no configuration.

## 4. Behavioral Contract

### 4.1 Core Flows

**SDD delivery (`agentic-implement`):**
1. Pre-flight records the baseline (`git rev-parse HEAD`) and the pre-existing uncommitted changes.
2. Per step: implement-agent (build and static analysis, unchanged), then test-agent in Scoped verification mode with the baseline. test-agent runs the lint and the new or changed tests only.
3. Review fixes: re-verify Done-when. A Done-when that asks for the full suite is verified with the scoped verification and recorded as deferred.
4. Completion item 1: the skill runs the lint and the scoped command itself. Their commands and counts fill `Tests:`.
5. The Delivery Checklist reports items that ask for the full suite under `deferred to gate`.

**ODD delivery (`agentic-odd-deliver`):**
1. Red is unchanged: acceptance tests only.
2. Green: test-agent runs in Scoped verification mode with the Startup baseline. The skill verifies with the acceptance tests plus the scoped verification.
3. Scoped Review fixes: re-run the acceptance tests plus the scoped verification.
4. Close: re-run the acceptance tests plus the scoped verification. The Delivery Record's `**Tests:**` line and the Result's `Tests:` line name the scoped command and the lint.

**Gate (`agentic-backlog`):**
1. Step 1 parses `Tests:` as before. It also FAILs when the `lint:` segment reports `exit <n>` with n ≠ 0. An absent segment does not fail.
2. Step 2.4 runs build, lint and the full suite, unchanged. It is the unit's only full-suite run.

### 4.2 Edge Cases

| # | Scenario | Expected Behavior |
|---|----------|-------------------|
| EC-1 | The unit adds or changes no test | `scoped command: none — 0 passed, 0 failed, 0 skipped`. The lint still runs. Gate step 1 accepts the zero count as a count. |
| EC-2 | The project has no lint command | `lint: none`. Gate step 1 does not fail on it. |
| EC-3 | A pre-existing test is broken by the unit | Not seen by the delivery. Gate step 2.4 fails → `code-test` fix pass. |
| EC-4 | Pre-existing uncommitted test files before the run | Excluded from the new or changed set. |
| EC-5 | A plan, card Done-when or checklist item says "run the full suite" | Scoped verification runs instead. The item is reported `deferred to gate`, neither passed nor failed. |
| EC-6 | A Result block from 1.4.x or earlier (`full suite command:`, no `lint:`) | Gate step 1 parses `all passing` and `<failed> failed` as before and does not fail on the missing lint segment. |
| EC-7 | An agentic delivery is run outside the loop | It still runs scoped verification only. The README tells the invoker to run the full suite. |
| EC-8 | test-agent is invoked without "Scoped verification mode" (interactive `/implement`, `/odd-deliver`, direct use) | Normal workflows, which may run the full suite, unchanged. |
| EC-9 | Inline mode (no Agent tool) | The test-agent role is performed per its agent file, in Scoped verification mode, because the skill's request is the same. |
| EC-10 | A deleted test file | Not part of the scoped command, because it cannot be run. The gate's verifier-integrity step handles deletions, unchanged. |
| EC-11 | The scoped tests fail and test-agent cannot fix them | Agent Failure, as today. SDD: `all passing: no`. ODD: `<failed> failed` > 0. |

### 4.3 Concurrency and Thread Safety

N/A — text changes to skills, and a single-threaded lint.

### 4.4 Shutdown and Lifecycle

N/A.

## 5. Non-Functional Requirements

| # | Category | Requirement | Threshold | Verification |
|---|----------|-------------|-----------|-------------|
| NFR-1 | Cost | Full-suite runs per gate run of a loop-delivered unit | Exactly 1 (gate step 2.4) | Inspection of the changed skills; lint pins P-3, P-4, P-8 |
| NFR-2 | Cost | Full-suite runs inside one delivery | 0 | Eval cases (counts 4, not 5) |
| NFR-3 | Eval budget | Each new case: `runs: 1`, no Bash/Write/Edit, `max_turns` ≤ 12, `timeout_seconds` = 1200 | As stated | Inspection of `prompt.md` |
| NFR-4 | Lint | `python3 -I scripts/lint_plugin.py` | exit 0 | Test |

## 6. Internal Mapping

| Concept | Where it lives |
|---------|----------------|
| Scoped verification definition | `skills/agentic-implement/SKILL.md` `## Scoped verification`, referenced by `agentic-odd-deliver` item 10 |
| test-agent behaviour | `agents/test-agent.md` `### Scoped verification mode:` |
| Only-full-run statement and lint fail rule | `skills/agentic-backlog/SKILL.md` Quality gate steps 1 and 2 |
| Pins | `scripts/lint_plugin.py` `check_scoped_verification_contract` |

### 6.1 Dependency Mapping Table

| Library concept | Internal implementation |
|----------------|------------------------|
| "new or changed" | `git diff --name-only <baseline>` + untracked, minus pre-existing |
| "lint" | `implement-agent` step 4 detection, or `commands.lint` for this repo's loop |

### 6.2 Error Wrapping Logic

N/A — no runtime errors are wrapped. Lint problems use the existing `report()` format.

## 7. Explored and Discarded

- **Also change the interactive `implement` and `odd-deliver`.** Discarded: human runs have no gate after them, so the full suite would never run.
- **A separate `Verification:` Result field.** Discarded: it needs new parsing in the conflict-prone backlog skill. Rewording `Tests:` keeps step 1's parsing.
- **Run "tests related to the changed code" (impacted-test selection).** Discarded: there is no language-independent, decidable rule, and the input asks for new or changed tests.
- **Delivery runs nothing at all.** Discarded: a unit's own new tests would go unverified until the gate, so red-green feedback inside the delivery is lost.
- **A `--full-suite` opt-in flag now.** Discarded for this unit: it adds an argument and loop wiring. Recorded as an open question.
- **Lint self-tests with mutants inside `lint_plugin.py`.** Discarded: pins are plain phrase checks. Evidence comes from a one-off mutation run (§8.1), as in recent phrase-pin checks.
- **Placing check 13 next to backlog-archive.** Discarded: both unmerged branches edit there.

## 8. Implementation Notes

### 8.1 Critical Behaviors

- The SV-SENTENCE, the two `Tests:` lines, the test-agent heading and pin, and the two backlog pins MUST be written exactly as in §3. Lint compares them after `normalize()`, which drops backticks and `*` and collapses whitespace.
- `agentic-odd-deliver` MUST NOT contain `full suite command` anywhere, in any case. Its other mentions of the full suite (Circular Fixes, Outcome status) are reworded as in §3.4.2. `agentic-implement` likewise.
- The backlog-skill edits are exactly the two insertions of §3.4.4. No reflow of neighbouring lines.
- The red phase comes first: write the eval cases and the lint check, then run lint (expect `scoped-verification contract:` problems) and each eval case once (expect failing graders) before editing any skill or agent text. Then edit, and re-run every case.
- The unit has five eval cases: `implement-scoped-verification`, `odd-deliver-scoped-verification`, `gate-step1-lint-segment`, `implement-scoped-verification-fails` and `odd-deliver-scoped-verification-fails` (D-16). Each is run once at a time with `--case`. The evidence file `specs/one-suite-per-unit/red-green.md` is committed, with paths scrubbed.
- Mutation evidence for SC-3: copy the repository tree to a temporary directory under the job's temp area (never `/tmp`). For each pin, remove or alter it in the copy and run `python3 -I -B scripts/lint_plugin.py <copy>`. Each mutation produces at least one `scoped-verification contract:` line. Record the results in the delivery's report, not in a committed file pinned by hash.
- No Done-when or Delivery Checklist item may name a lint check number in a grep, or a file hash.

### 8.2 Dependency Initialization

N/A — standard library only. Evals: `claude plugin eval . --case <case> --ablation none --runs 1 --trust-plugin --no-publish --scaffold`.

### 8.3 Documentation Deliverables

| Document | Content | Location |
|----------|---------|----------|
| README "Who runs what" | Table of §3.4.6 | `README.md`, under `## Agentic Skills` |
| README Result table | Updated key fields for both delivery skills | `README.md` |
| CLAUDE.md lint bullet | Clause of §3.4.7 | `CLAUDE.md` |
| Lint docstring | Entry 13 | `scripts/lint_plugin.py` |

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
| D-1 | 1 | Problem definition, assumptions, classification, constraints, SC, glossary, NFRs | As in §1 | self-decided | No advisor configured |
| D-2 | 2 | Scope | Agentic skills only | self-decided | Interactive runs have no gate |
| D-3 | 2 | New or changed tests | Diff vs baseline plus untracked, minus pre-existing; `none` when empty | self-decided | Decidable in every language |
| D-4 | 2 | Result format and gate parsing | Reworded `Tests:` with `scoped command:` + `lint:`; step 1 fails on lint exit ≠ 0; absent segment passes | self-decided | Minimal change to the conflict-prone file; backward-compatible |
| D-5 | 2 | test-agent | Opt-in Scoped verification mode | self-decided | Mirrors Acceptance-first |
| D-6 | 2 | Outside the loop | Always scoped; README tells the invoker to run the full suite | self-decided | Input wording; flag is an open question |
| D-7 | 2 | Full-suite plan or card items | `deferred to gate` | self-decided | Neither fake pass nor false failure |
| D-8 | 2 | Lint check placement | Before the event-log block; call after `check_docs_sweep_contract` | self-decided | Away from both branches' edit sites |
| D-9 | 2 | Acceptance tests | Two smoke regex-graded cases (the original pair; see D-16); counts 4 vs 5 | self-decided | Deterministic and discriminating |
| D-10 | 2 | Docs | README section + rows; CLAUDE.md clause; `quality-gate-agent` unchanged | self-decided | Small, local |
| D-11 | 1 | Lint check number | 13 | from-evidence | Main numbers 1–12 |
| D-12 | 1 | Gate step 2.4 | Unchanged | from-input | "the loop's gate keeps the only full run" |
| D-13 | 2 | Proceed to specification | Yes | self-decided | Phase 2 gate self-audit passed |
| D-14 | 3 | Spec review | Checklist passed | self-decided | Least confident: regex grader output format (§2.3 row 4) |
| D-15 | 3 | Quality-gate fix pass: C-6 and C-38 | §3.4.1(a) gains the bullet `Every test-agent launch.`; §3.4.6 reads `runs the full test suite only in the quality gate, once per gate run.` | quality-gate fix pass (2026-12-16) | C-6: the delivered `agentic-implement` section has this bullet, and it is the only text that puts the test-agent launches for review fixes and Agent Failure re-runs (and ODD's, through Difference item 10) in scoped mode. C-38: the gate runs again after each fix pass, so `once` was inexact; the README wording matches SC-1 |
| D-16 | 3 | Quality-gate fix pass 2: three added eval cases | `gate-step1-lint-segment` tests the gate step 1 rule (§3.3 rows 3–4); `implement-scoped-verification-fails` and `odd-deliver-scoped-verification-fails` test §3.3 rows 1–2 for both delivery skills. Red expectations, recorded in `specs/one-suite-per-unit/red-green.md`: `gate-step1-lint-segment` red 1 of 2 graders (`scenario-a-lint-exit` fails; `scenario-b-no-lint-segment` is a guard that passes on main); `implement-scoped-verification-fails` red 2 of 4 (`status-partial` and `all-passing-no` pass on main, `all-passing-no` as a guard, not a red signal; `lint-segment` and `scoped-counts` fail); `odd-deliver-scoped-verification-fails` red 2 of 3 (only `lint-segment` fails, because main's ODD Tests line already has `<failed> failed`). Green is 4 of 4 graders for `implement-scoped-verification-fails`, 3 of 3 for `odd-deliver-scoped-verification-fails` and 2 of 2 for `gate-step1-lint-segment`. SC-5's "2 of the 3 graders" metric applies only to the original two cases. The `-fails` fixture adds the non-empty-directory guard. All three have `max_turns: 12` and `timeout_seconds: 1200`. The evidence file `specs/one-suite-per-unit/red-green.md` is committed: the loop copies it in with paths scrubbed | quality-gate fix pass 2 (2026-12-16) | Each rule of §3.3 needs a case that fails before the change and passes after it. The first two cases covered only the passing path of the Tests line |
| D-17 | merge with main (2026-12-16) | Lint check number after the merge with main | Renumbered to check 14 | from-evidence | PR #26 merged first and took check 13 (cheap-gate contract). The scoped-verification check is now numbered 14 in the lint docstring list, its function docstring and the CLAUDE.md clause. Every "check 13" in this spec and the plan refers to this check as numbered before the merge. |

## Appendix B. Open Questions for the Requester

1. **Opt-in full suite outside the loop.** Should `agentic-implement` and `agentic-odd-deliver` take a `--full-suite` flag for runs with no loop gate, for example `agentic-spec --then implement`?
   - Assumption adopted: no flag. The README tells the invoker to run the full suite.
   - Impact if wrong: a standalone agentic delivery can leave a broken pre-existing test unnoticed until the human runs the suite.
2. **Pre-existing tests broken by a unit.** These are now caught only by the gate, at the cost of a fix pass.
   - Assumption adopted: one occasional extra fix pass is cheaper than one extra full suite per unit.
   - Impact if wrong: more fix passes, and more gate runs, than full runs saved.
