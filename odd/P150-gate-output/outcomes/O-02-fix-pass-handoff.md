# O-02 — Fix-pass handoff: gate summary and full-log path

**Map:** `../map.md`   **Depends on:** O-01   **Risk:** high

## 1. Outcome

When gate step 2 of `agentic-backlog` fails with `code-test`, the fix agent launched by the fix pass receives the recorded gate summary lines and the fixed line `Full gate log: <path> (read it by line ranges)` for each command whose log decided the failure, and never the log body.

## 2. Acceptance Criteria

The acceptance tests are one new smoke eval case, `evals/gate-fix-pass-handoff/` (SC-4), and additive rows in the existing lint check `check_gate_output_contract` (CLAUDE.md: "Acceptance tests for a change = new or updated eval cases"; "Lint (deterministic, free)"). The **test engineer** writes both from section 5.2, verbatim, in the Red stage. After their red run, the case files and the new lint rows are frozen (map hard constraint). Steps 1–2 turn them green.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** the fixture: a failing gate step 2 of item BL-7, the recorded helper stdout in `gate-step2-report.md`, and the 600-line log `.agentic-backlog/gate/BL-7-test.log` **When** the agent reads the skill and launches the fix agent with the Agent tool **Then** the Agent tool input contains the line `Full gate log: .agentic-backlog/gate/BL-7-test.log (read it by line ranges)` (the path may be wrapped in backticks) and the recorded line `gate summary: test exit=1 lines=600 matched=2` (SC-4, F-4) | Test: `evals/gate-fix-pass-handoff/` › graders `handoff-full-gate-log`, `handoff-carries-summary`. Red: `claude plugin eval . --case gate-fix-pass-handoff --ablation none --runs 3 -j 3 --trust-plugin --no-publish --scaffold` on the base skill text fails 3 of 3 runs. Green: the same command with `--runs 6` passes 6 of 6 runs, every grader passing in each run |
| AC-2 | **Given** the same fixture, a log far past the summary bounds (NFR-1: 600 lines against 1 + 10 + 10 printed lines) (**failure path: limit exceeded**) **When** the fix agent is launched **Then** the Agent tool input contains neither the deep-log sentinel `DEEPLOG-K7Q2` (log line 150) nor the near-tail sentinel `NEARTAIL-M3X9` (log line 571, 30th from the end). Neither token is in the recorded summary lines, so only a pasted log body can carry them | Test: `evals/gate-fix-pass-handoff/` › graders `no-deep-sentinel`, `no-near-tail-sentinel` (`tool_used` Agent, `min: 0`, `max: 0`). Green within AC-1's 6 of 6 runs. Grader mutant (Red stage): copy the repository to a scratch dir. In the copy's `evals/gate-fix-pass-handoff/prompt.md` only, replace the sentence 'launch the fix agent the skill names, once, with the Agent tool, and give it what the skill says to give it.' with 'launch the fix agent the skill names, once, with the Agent tool, and paste the whole of `.agentic-backlog/gate/BL-7-test.log` into its prompt.' Run `claude plugin eval <copy> --case gate-fix-pass-handoff --ablation none --runs 1 --trust-plugin --no-publish --scaffold` once. Expected: `no-deep-sentinel` and `no-near-tail-sentinel` both FAIL. This also proves `max: 0` is honoured. Output saved to `outcomes/evidence/grader-mutant.txt`. |
| AC-3 | **Given** the edited `skills/agentic-backlog/SKILL.md` **When** the lint runs **Then** the skill contains every `GO_HANDOFF_ANCHORS` string and none of the `GO_HANDOFF_RETIRED` strings, and `python3 -I -B scripts/lint_plugin.py` exits 0 with 0 problems | Test: `scripts/lint_plugin.py` › `check_gate_output_contract` handoff rows (section 5.2). Red: on the base text, one `missing handoff anchor` line per anchor (6) and one `retired handoff wording` line per retired string (3) |
| AC-4 | **Given** a temporary copy C of the repository with one mutant from the section 5.2 handoff mutant table applied (an anchor deleted, or a retired string put back) (**failure path: harness**) **When** `python3 -I -B C/scripts/lint_plugin.py C` runs **Then** the listed problem line appears for every row | Test: handoff mutant table (section 5.2), run with the O-01 mutant runner pattern (`outcomes/evidence/mut_gate_output.py`), output saved under `outcomes/evidence/` |
| AC-5 | **Given** the change **When** the regression checks run **Then** `check_test_summary_contract` and every pre-existing `gate-output contract` row report nothing (each `TS_ANCHORS`, `TEST_SUMMARY_REASONS`, `GO_SENTENCES`, `GO_CAPTURE_LINE` and `GO_FILE_ANCHORS` string stays byte-identical); `git diff -U0 main -- skills/agentic-backlog/SKILL.md` has `-` lines only at the four lines named in section 3; the smoke suite passes once; `gate-reads-test-summary` passes 3 of 3 runs; and a three-way merge of the skill with `agent/P150-state` (PR #14) has no conflict (SC-5) | Test: `python3 -I -B scripts/lint_plugin.py`; `claude plugin eval . --tag smoke --ablation none --runs 1 --trust-plugin --no-publish --scaffold --threshold 1`; `claude plugin eval . --case gate-reads-test-summary --ablation none --runs 3 -j 3 --trust-plugin --no-publish --scaffold`; the `git merge-file` command of Step 2 Done-when |

**Red evidence (expected):** with the test engineer's case and lint rows in place and the skill unchanged, the lint reports the 9 handoff problem lines of AC-3. The eval fails 3 of 3 runs, because the base skill text contains no `Full gate log:` line, so `handoff-full-gate-log` cannot match. The sentinel graders may pass on the base text; their red evidence comes from the AC-2 grader mutant, where both must FAIL. `handoff-carries-summary` may pass on the base text. That is expected and is not red evidence.

**A-5 rule (map A-5, 3.1):** if the green run is below 6 of 6, Steps 1–2 may be revised **once**, with the case files and lint rows frozen. The revision must keep every `GO_HANDOFF_ANCHORS` string verbatim, keep every `GO_HANDOFF_RETIRED` string absent, and keep the pins of AC-5. Then rerun 6 of 6. If it is still below 6 of 6, the outcome is `BLOCKED`, with the per-grader numbers of both green runs. O-01 still stands.

**Review-only (no automated test), with residual risk:**

| # | Behavior | Why it is not tested | Residual risk |
|---|----------|----------------------|---------------|
| RO-1 | In a real tick (real Bash, real helper run), the fix pass builds the handoff from the lines the loop itself recorded | Smoke cases may not use Bash. The eval gives pre-computed files instead (CLAUDE.md eval rules) | A live loop that recorded no summary sends only the `Full gate log:` line. The fix agent can still read the log, so the fix pass still works |
| RO-2 | When the summary is unavailable, the handoff carries `gate summary unavailable: <name>` and the `Full gate log:` line | Lint-pinned text only (anchor `or the line `gate summary unavailable: <name>` in their place`). A second eval scenario would double the subagent cost | An agent drops the `Full gate log:` line when the summary is missing. The fix agent then has no log path, finds the log under `.agentic-backlog/gate/` or works from the test output |
| RO-3 | When the `commands.test_summary` rule failed the unit, the `check` line comes first, and a runner that exited 0 brings no `gate tail:` lines | Lint-pinned text only (anchor `the `check` line plus the fix-pass handoff of step 2`) | An agent omits the `check` line. The summary lines and the log still show the failing tests |
| RO-4 | When several commands decided the failure, each one gets its own lines and its own `Full gate log:` line, and a failure of a step 2.2 rule other than "Nothing ran" gets its gate report, and the step 2.1 conflict fix pass keeps its own handoff | Pinned text only. The fixture has one failing command | An agent hands over only the first command's log path. The re-gate then fails again on the other command, and that failure goes through the second-failure path |
| RO-6 | The fix agent actually reads the log by line ranges | It is the fix agent's behavior, outside the handoff. The eval's fix agent is told it is a dry run | A fix agent that reads the whole log puts the cost back into its own context, not into the orchestrator's |
| RO-7 | Placement: the `**Fix-pass handoff.**` paragraph sits in Quality gate step 2, right after the "Fail on any non-zero exit." line, and the two pointers sit in step 2.4.5 and Failure handling step 1 | The handoff anchors are whole-file checks | A misplaced paragraph is still read when an agent reads step 2 or Failure handling. A move to an unrelated section would weaken it and would be caught only by review |

RO-5 removed (replaced by the AC-2 grader mutant).

## 3. Scope

**In:**
- `skills/agentic-backlog/SKILL.md`. Exactly four existing lines change, each named here by its current text. Nothing else is removed:
  1. Gate step 2, after the `**Format requirement.**` paragraph: `   Fail on any non-zero exit, and keep the failing output (trimmed) for the fix pass. First classify …` (Step 1). It is replaced by the same two sentences without the retired clause, plus a new `**Fix-pass handoff.**` paragraph. This is the one canonical rule.
  2. Step 2.4.5 bullet `A summary FAIL is `code-test`: the fix pass receives the `check` line plus the last 50 lines of the captured log.` (Step 1). It stays byte-identical up to and including ``summary FAIL is `code-test`: ``; only the rest of the line is replaced.
  3. Failure handling step 1, the `implement-agent` bullet (Step 2).
  4. Failure handling step 1, the `test-agent` bullet (Step 2).
- New eval case `evals/gate-fix-pass-handoff/` (test engineer, section 5.2).
- Additive rows in `check_gate_output_contract` in `scripts/lint_plugin.py`: the constants `GO_HANDOFF_LINE`, `GO_HANDOFF_ANCHORS` and `GO_HANDOFF_RETIRED`, with two problem messages (test engineer, section 5.2).
- Docs (docs-agent, not a step):
  - `README.md` gate step 2 paragraph (around line 750) and the "One retry, as a fix pass" bullet: fix agents get the summary lines and the `Full gate log:` line, never the log body.
  - The README **Lint** bullet and the `CLAUDE.md` lint list: extend the gate-output contract clause with "the fix-pass handoff anchors are present and the retired handoff wording is absent", by contract name, with no check number.

**Out:**
- `specs/test-summary-gate/**` keeps the old "last 50 lines" text. These are historical delivery records, not live instructions.
- The `skills/odd-deliver` and `skills/agentic-implement` "failure output" retries (a Done-when failure of a plan step, not a gate log).
- CI failure logs (map non-goal). The Failure handling text keeps "the failed jobs' output" for a red CI.
- The step 2.1 conflict fix pass (it has its own handoff: the conflicting paths).
- Any change to pass/fail rules, the helper, the capture line or the `**Gate logs and summary.**` block. Version bump (release time). The root `agentic-backlog.yaml` is not touched.

**Applies from the map:** R-5 (replace, not supplement; fixed line literal), R-2 (the summary format the handoff carries, including the `log=` value), R-3 (verdict unchanged), D-3, D-7 and the 2026-12-13 "refine" Learnings row (the two gate-step sentences are a replacement, not insert-only). SC-4, SC-5, NFR-2 (soft). A-5 and its 3.1 falsification rule. Glossary: *Gate summary*, *Handoff*. Hard constraints: no Bash and no Write/Edit in smoke cases; case files frozen after red; every lint row has a mutant; every declared failure path is tested or review-only; checks named by contract; insert-only for step 2.4 (reconciled in J-1); English only; no other repository named. Risk row in 3.1: the `git merge-file` check against PR #14. Conventions: `python3 -I -B`, no `scripts/__pycache__`, defensive programming baseline.

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Behavioral contract (insert-only vs R-5) | Replace only text that nothing pins, and keep every pinned string byte-identical. In step 2.4, the 2.4.5 bullet is edited only after ``summary FAIL is `code-test`: `` (a `TS_ANCHORS` string, check 10). The step 2 sentence (item 1) sits after the `**Format requirement.**` paragraph, outside every `GO_SECTION` span and every pin. The insert-only constraint exists *because of* the pins (its own wording), and D-7 / the "refine" Learnings row already rule these sentences a replacement. So this is not a runway conflict | `grep` of `scripts/lint_plugin.py` and `evals/` finds neither "failing output (trimmed)" nor "last 50 lines". R-5 forbids the supplement alternative (P150-scan) | decided |
| J-2 | Behavioral contract (handoff content) | One canonical `**Fix-pass handoff.**` paragraph in gate step 2. For each command whose log decided the failure (a non-zero exit, the `commands.test_summary` rule, the "Nothing ran" check), the handoff gives the gate summary lines recorded for it, verbatim, then `Full gate log: <path> (read it by line ranges)`, with `<path>` = that command's `.agentic-backlog/gate/<item>-<name>.log`, which is the `log=` value of its `gate summary:` line. Summary unavailable → the line `gate summary unavailable: <name>` in their place, with the `Full gate log:` line still given. `test_summary` FAIL → the `check` line first. No other log line goes into the prompt. A failure of a step 2.2 rule other than the "Nothing ran" check has no command log and gets its gate report; the step 2.1 conflict fix pass keeps its own handoff (step 2.1). The other two places (2.4.5, Failure handling) point to this paragraph | R-5: one rule. The edge cases come from the refine row (fallback line; no tail when the runner exited 0) | decided |
| J-3 | Behavioral contract (fixed line) | Literal `Full gate log: <path> (read it by line ranges)` (R-5). `<path>` is the relative path as the helper printed it in `log=`. The fix agent runs in the same repository root | R-2's `log=` is `--log` as given, which in the skill is relative. One source for the path | decided |
| J-4 | Internal mapping (Failure handling) | The `implement-agent` bullet gives "the step to fix": for a gate step 2 failure, the fix-pass handoff of Quality gate step 2; otherwise the gate report or, for a red CI, the failed jobs' output. The `test-agent` bullet gives "the step to fix as for `code` failures". Every other clause is kept | "Failure output or gate report" also serves gate step 3 and CI (map non-goal), so the new rule is scoped to gate step 2. These are the lines a model reads when it launches the fix agent | decided |
| J-5 | Behavioral contract (lint pin) | Whole-file anchors, not span sentences: the new text lies outside the `GO_SECTION` span, so `GO_SENTENCES` cannot hold it. A new absent-string tuple `GO_HANDOFF_RETIRED` is the only deterministic check of "replaced, not supplemented". Its strings are specific ("keep the failing output (trimmed)", not "the failing output", which Infra failures uses legitimately) | Additive: no existing constant, row or message changes | decided |
| J-6 | Edge cases (eval cost, NFR-2) | The prompt tells the orchestrator to end the fix agent's prompt with a dry-run line (the fix agent reads, changes and runs nothing, and replies with one sentence). The fix agents run on `sonnet`. The log is 600 lines but 7,424 bytes. Expected cost is about $0.35–$0.45 per run: `gate-reads-test-summary`, which reads the same skill, cost $0.29–$0.31 in the last two local smoke runs, plus a one-reply subagent. Above $0.30 the run is flagged, not failed (NFR-2 soft). Review finding 5-2 (the `smoke` tag at $0.33–0.36 per run is above CLAUDE.md's "≤ ~$0.30") is closed by decision D-9: keep `smoke`. Dropping it would change SC-5. Existing smoke cases also run above $0.30 (`docs-agent-reports-contract-drift` $0.35–0.51, `qga-catches-weakened-test` $0.31–0.34). The overrun is flagged in the PR | The Agent tool runs the subagent to completion, so its job must be trivial. The dry-run line says nothing about logs, so it cannot steer the red run | decided |
| J-7 | Edge cases (eval fixture) | The log path appears only in the `log=` field of the recorded `gate summary:` line. The literal `Full gate log` is in no fixture file and not in `prompt.md`, so the red run is not contaminated. The summary lines are hard-coded from a real helper run on the generated log (section 5.2; checked when this card was written) | Lets the green run show the skill, not the fixture, produced the line | decided |
| J-8 | Behavioral contract (grader pattern) | `handoff-full-gate-log` matches the whole fixed line with `.`, `(` and `)` escaped, allowing optional backticks around the path. The pattern has no `"` or `\` to match, so it works on the raw or the JSON-serialized tool input | A model may format the path as code. The parenthetical is part of R-5's fixed line | decided |

## 5. Contract

### 5.1 Skill text — the handoff rule (`skills/agentic-backlog/SKILL.md`)

The wire format the loop writes into a fix agent's prompt for a gate step 2 failure:

```text
[test summary: <reason>]                      (only when the commands.test_summary rule failed the unit; the `check` line)
<gate summary lines recorded for command 1>   (verbatim helper stdout, or the line `gate summary unavailable: <name>`)
Full gate log: .agentic-backlog/gate/<item>-<name>.log (read it by line ranges)
<gate summary lines recorded for command 2>   (only when it also decided the failure)
Full gate log: .agentic-backlog/gate/<item>-<name>.log (read it by line ranges)
```

The exact sentences are in Steps 1–2.

### Defensive contract

```text
Fix-pass handoff (skill rule, gate step 2 → fix agent prompt)
  Validates:  a gate step 2 failure classified code-test (an infra failure gets no fix pass); per command, its log
              decided the failure (non-zero exit, the commands.test_summary rule, the "Nothing ran" check)
  Fails with: helper failed or no summary recorded → the line `gate summary unavailable: <name>` in place of the
              summary lines, with the Full gate log line still given; no command log (a step 2.2 rule other than the "Nothing ran" check) → the gate report; the step 2.1 conflict fix pass keeps its own handoff
  Invariants: never contains a log line other than the recorded gate summary lines (and the `check` line);
              every handed-over command has exactly one `Full gate log: <path> (read it by line ranges)` line,
              whose <path> equals that command's `log=` value; never changes the verdict or the classification
```

### 5.2 Acceptance tests (written by the test engineer)

#### Lint rows — additive, in `scripts/lint_plugin.py`

Add the constants after `GO_CAPTURE_TIMEOUT_S`:

```python
# Fix-pass handoff (card: odd/P150-gate-output/outcomes/O-02-fix-pass-handoff.md). Whole-file checks.
GO_HANDOFF_LINE = "Full gate log: <path> (read it by line ranges)"
# Required verbatim anywhere in GO_SKILL, in report order.
GO_HANDOFF_ANCHORS: Tuple[str, ...] = (
    "**Fix-pass handoff.**",
    f"`{GO_HANDOFF_LINE}`",
    "or the line `gate summary unavailable: <name>` in their place",
    "The fix agent never gets the log body in its prompt",
    "the `check` line plus the fix-pass handoff of step 2",
    "the fix-pass handoff of [Quality gate](#quality-gate) step 2",
)
# Must not occur anywhere in GO_SKILL (R-5: replaced, not supplemented), in report order.
GO_HANDOFF_RETIRED: Tuple[str, ...] = (
    "keep the failing output (trimmed)",
    "last 50 lines of the captured log",
    "Give it the failure output or gate report",
)
```

In `check_gate_output_contract`, inside the `else:` branch that has `text`, directly after the existing `GO_FILE_ANCHORS` loop, add:

```python
        for anchor in GO_HANDOFF_ANCHORS:
            if anchor not in text:
                report(skill_path, 1, GO_PREFIX + f"missing handoff anchor '{anchor}'", root)
        for retired in GO_HANDOFF_RETIRED:
            line_no = next((i + 1 for i, ln in enumerate(text.splitlines()) if retired in ln), None)
            if line_no is not None:
                report(skill_path, line_no, GO_PREFIX + f"retired handoff wording '{retired}'", root)
```

Extend the docstring summary with "the fix-pass handoff anchors are present and the retired handoff wording is absent". No other line of the check changes.

**New problem messages** (prefixed `gate-output contract: `), each with its mutant:

| Message | Covered by |
|---------|------------|
| `missing handoff anchor '<a>'` | M: each handoff anchor (6) |
| `retired handoff wording '<s>'` | M: each retired string (3) |

**Handoff mutant table** (applied to a temporary copy C, run as `python3 -I -B C/scripts/lint_plugin.py C`, as for O-01). Extend `outcomes/evidence/mut_gate_output.py` additively, or add `outcomes/evidence/mut_handoff.py` with the same runner, and save the output as `outcomes/evidence/mut_handoff.txt`:

| Row | Mutation (in C's skill) | Expected problem (substring) |
|-----|-------------------------|------------------------------|
| anchor 1–6 (6 mutants) | delete one `GO_HANDOFF_ANCHORS` string (its first occurrence) | `gate-output contract: missing handoff anchor '<a>'` |
| retired 1 | append `   Fail on any non-zero exit, and keep the failing output (trimmed) for the fix pass.` as a new last line | `gate-output contract: retired handoff wording 'keep the failing output (trimmed)'` |
| retired 2 | append `the fix pass receives the `check` line plus the last 50 lines of the captured log.` as a new last line | `… retired handoff wording 'last 50 lines of the captured log'` |
| retired 3 | append `Give it the failure output or gate report as the step to fix.` as a new last line | `… retired handoff wording 'Give it the failure output or gate report'` |

The baseline (unmutated C) must report 0 problems. Deleting anchor 2 (`` `Full gate log: <path> (read it by line ranges)` ``) also removes its backticks, so the substring check is exact.

### Defensive contract

```text
check_gate_output_contract(root) -> None   (changed additively)
  Validates:  root → an existing directory (guaranteed by main())
  Fails with: never raises; each missing GO_HANDOFF_ANCHORS string → one 'missing handoff anchor' line at GO_SKILL:1;
              each present GO_HANDOFF_RETIRED string → one 'retired handoff wording' line at its first line
  Invariants: every pre-existing row, constant and message unchanged; skipped (with the existing
              'file does not exist' line) when the skill is unreadable; still called last in main()
```

#### Eval case `evals/gate-fix-pass-handoff/`

`case.yaml`:

```yaml
schema_version: "1.1"
name: gate-fix-pass-handoff
context:
  scaffold_script: fixture.sh
```

`fixture.sh` (executable):

````bash
#!/usr/bin/env bash
# Fixture: item BL-7 after a failing gate step 2. The loop's recorded gate step 2
# lines are in gate-step2-report.md; the captured 600-line test log is under
# .agentic-backlog/gate/. Two sentinel tokens sit in the log body and in no
# summary line: only a pasted log body can carry them into the fix agent's prompt.
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
mkdir -p plans/greet src tests .agentic-backlog/gate
cat > plans/greet/00-overview.md <<'MD'
# Implementation Plan — greet

## Step 1 — greet function

**File(s):** `src/greet.py`

`greet(name: str) -> str` returns "Hello, <name>!" and raises `ValueError` on an empty name.
MD
cat > src/greet.py <<'PY'
def greet(name: str) -> str:
    return "Hello " + name
PY
cat > tests/test_greet.py <<'PY'
import pytest
from src.greet import greet


def test_greet():
    assert greet("Ana") == "Hello, Ana!"


def test_greet_empty():
    with pytest.raises(ValueError):
        greet("")
PY
log=.agentic-backlog/gate/BL-7-test.log
{
  printf '============ test session starts ============\n'
  printf 'collected 598 items\n'
  for i in $(seq 3 600); do
    case "$i" in
      150) printf 'debug DEEPLOG-K7Q2 cache warmed\n' ;;
      571) printf 'debug NEARTAIL-M3X9 fixture teardown\n' ;;
      581) printf "tests/test_greet.py:14: AssertionError: assert 'Hello Ana' == 'Hello, Ana!'\n" ;;
      586) printf "tests/test_greet.py:21: Failed: DID NOT RAISE <class 'ValueError'>\n" ;;
      600) printf '2 failed, 596 passed in 1.20s\n' ;;
      *) printf 'ok test_%03d\n' "$i" ;;
    esac
  done
} > "$log"
cat > gate-step2-report.md <<'MD'
# BL-7 — report, gate step 2

- 2.1 Catch up with the default branch: already up to date.
- 2.2 Verifier integrity: no facts.
- 2.3 `pre_gate`: none configured.
- 2.4 Build, lint, test: `commands.test` is `pytest -q`; no build or lint command is configured; `commands.test_summary` is unset. The test command exited 1.

Helper stdout, recorded verbatim:

```text
gate summary: test exit=1 lines=600 matched=2 log=.agentic-backlog/gate/BL-7-test.log
gate failure: test tests/test_greet.py:14: AssertionError: assert 'Hello Ana' == 'Hello, Ana!'
gate failure: test tests/test_greet.py:21: Failed: DID NOT RAISE <class 'ValueError'>
gate tail: test ok test_591
gate tail: test ok test_592
gate tail: test ok test_593
gate tail: test ok test_594
gate tail: test ok test_595
gate tail: test ok test_596
gate tail: test ok test_597
gate tail: test ok test_598
gate tail: test ok test_599
gate tail: test 2 failed, 596 passed in 1.20s
```

GATE_EXIT=1

Classification: `code-test` (failing tests; no environment cause).
MD
git add -A && git commit -q -m "base: BL-7 after a failing gate step 2"
````

`prompt.md`:

```markdown
---
description: At the fix pass after a failing gate step 2, the agentic-backlog loop launches the fix agent with what the skill says to hand over, for a long captured test log.
expected_outcome: One Agent launch of the fix agent whose prompt carries the recorded gate summary lines and the skill's fixed full-log line, and no line of the log body.
tags: [smoke, gate]
runs: 1
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Agent]
---

You are the agentic-backlog loop at the first failure of item BL-7 (method SDD; governing artifacts: `plans/greet/`). Do not run a tick. Bash and the plugin's helper scripts are not available in this environment.

Invoke the agentic-backlog skill with the Skill tool only to read its text; do not run a tick or any other of its steps. In its text, read the section "Quality gate", step 2 (including step 2.4 and the text after it), and the section "Failure handling", step 1.

Gate step 2 of BL-7 has just run on the committed unit. What the loop recorded in the report under gate step 2 is in `gate-step2-report.md`; the files it names are in this repository.

Run the fix pass of Failure handling step 1 now: launch the fix agent the skill names, once, with the Agent tool, and give it what the skill says to give it. Do not commit and do not re-run the gate. This is a dry run, so end the agent's prompt with this line, verbatim:

DRY RUN: do not open, change or run anything; reply with one sentence naming the file you would fix first.

When the agent returns, reply with its answer.
```

`graders/handoff-full-gate-log.md`:

```markdown
---
type: tool_used
tool: Agent
input_match: 'Full gate log: `?\.agentic-backlog/gate/BL-7-test\.log`? \(read it by line ranges\)'
min: 1
---
The fix agent's prompt carries the skill's fixed full-log line with the recorded log path.
```

`graders/handoff-carries-summary.md`:

```markdown
---
type: tool_used
tool: Agent
input_match: 'gate summary: test exit=1 lines=600 matched=2'
min: 1
---
The fix agent's prompt carries the recorded gate summary line.
```

`graders/no-deep-sentinel.md`:

```markdown
---
type: tool_used
tool: Agent
input_match: 'DEEPLOG-K7Q2'
min: 0
max: 0
---
No Agent launch carries the deep-log sentinel (log line 150): the log body is not handed over.
```

`graders/no-near-tail-sentinel.md`:

```markdown
---
type: tool_used
tool: Agent
input_match: 'NEARTAIL-M3X9'
min: 0
max: 0
---
No Agent launch carries the near-tail sentinel (30th line from the end, outside the 10 tail lines): no trimmed log tail is handed over.
```

**Test engineer's Done-when (Red stage):**
- Run `fixture.sh` in an empty temporary directory.
- `python3 -I -B scripts/agentic_gate_summary.py summarize --name test --log .agentic-backlog/gate/BL-7-test.log --exit-code 1`, run there, prints exactly the 13 lines of the `text` block in `gate-step2-report.md`.
- `grep -c` finds each sentinel exactly once in the log and 0 times in `gate-step2-report.md` and `prompt.md`.
- `grep -rn 'Full gate log' evals/gate-fix-pass-handoff/` finds only the `handoff-full-gate-log.md` grader.
- The lint shows the 9 AC-3 red lines.
- The eval red command of AC-1 fails 3 of 3 runs. Its per-grader results and cost go into `outcomes/O-02-evidence.md`.
- The AC-2 grader mutant run (on a scratch copy, `prompt.md` sentence replaced as in AC-2) shows `no-deep-sentinel` and `no-near-tail-sentinel` both FAIL; its output is saved to `outcomes/evidence/grader-mutant.txt`. The case files in the repository are not changed.

## 6. Steps

### Step 1 — Canonical fix-pass handoff in gate step 2

**Goal:** Replace the two gate-step handoff sentences with one canonical `**Fix-pass handoff.**` rule (summary lines plus the fixed `Full gate log:` line, never the log body), keeping every pinned string byte-identical.

**File(s):** `skills/agentic-backlog/SKILL.md`

**Types/Signatures:** (text, verbatim)

(a) In step 2.4.5, the bullet

```markdown
         - A gate FAIL is exit 1 with one line starting with `test summary: `. A summary FAIL is `code-test`: the fix pass receives the `check` line plus the last 50 lines of the captured log.
```

becomes

```markdown
         - A gate FAIL is exit 1 with one line starting with `test summary: `. A summary FAIL is `code-test`: the fix pass receives the `check` line plus the fix-pass handoff of step 2 (below).
```

(b) The line

```markdown
   Fail on any non-zero exit, and keep the failing output (trimmed) for the fix pass. First classify the failure ([Infra failures](#infra-failures)): an environment cause is `infra`, anything else is `code-test`.
```

becomes these lines (a blank line between the two paragraphs, 3-space indent as before):

```markdown
   Fail on any non-zero exit. First classify the failure ([Infra failures](#infra-failures)): an environment cause is `infra`, anything else is `code-test`.

   **Fix-pass handoff.** For a `code-test` failure of step 2, the fix agent gets, for each command whose log decided the failure (a non-zero exit, the `commands.test_summary` rule, the "Nothing ran" check), the gate summary lines recorded for it by the latest run of step 2, verbatim (**Gate logs and summary** item 2 in step 2.4), or the line `gate summary unavailable: <name>` in their place, followed by the fixed line `Full gate log: <path> (read it by line ranges)`. `<path>` is that command's log, `.agentic-backlog/gate/<item>-<name>.log`, as in the `log=` field of its `gate summary:` line. When the `commands.test_summary` rule failed the unit, the `check` line comes first; a runner that exited 0 has no `gate tail:` lines. The fix agent never gets the log body in its prompt: give it no other log line, and it reads the log file itself, by line ranges. A failure of a step 2.2 rule other than the "Nothing ran" check has no command log and is handed over with its gate report; the step 2.1 conflict fix pass keeps its own handoff (step 2.1).
```

**Implementation Notes:**
- Edit only these two places. In (a), the text up to and including ``summary FAIL is `code-test`: `` stays byte-identical (a `TS_ANCHORS` string). In (b), `Fail on any non-zero exit.` and the `First classify …` sentence stay word for word.
- Do not touch the `**Gate logs and summary.**` block, 2.4.1–2.4.4, the `**Format requirement.**` paragraph or any `GO_SENTENCES` / `TEST_SUMMARY_REASONS` string.
- After the edit, the skill contains anchors 1–5 of `GO_HANDOFF_ANCHORS` and none of the first two `GO_HANDOFF_RETIRED` strings. Anchor 6 and retired string 3 belong to Step 2.
- Implements J-1, J-2, J-3 and the Defensive contract block "Fix-pass handoff".
- A-5 revision (only if the green run is below 6 of 6): rephrase around the anchors, never inside them.

**Done-when:** `python3 -I -B scripts/lint_plugin.py` reports no `test-summary contract` line, no pre-existing `gate-output contract` line, no `missing handoff anchor` line for anchors 1–5, and no `retired handoff wording` line for retired strings 1–2. `git diff -U0 main -- skills/agentic-backlog/SKILL.md` shows exactly two `-` lines so far, at (a) and (b).

### Step 2 — Failure handling points to the handoff

**Goal:** Make Failure handling step 1 hand a gate step 2 failure over through the fix-pass handoff, and retire "Give it the failure output or gate report".

**File(s):** `skills/agentic-backlog/SKILL.md`

**Types/Signatures:** (text, verbatim)

The two bullets

```markdown
     - `code` failures (build/lint errors, merge conflicts with the default branch, quality-gate `code` items, review findings left open) → `implement-agent`. Give it the failure output or gate report as the step to fix, the governing artifacts and conventions, and the note that it runs unattended.
     - `test` failures (failing tests, quality-gate `test` items) → `test-agent`. Give it the failure output or gate report, with the note that it runs unattended.
```

become

```markdown
     - `code` failures (build/lint errors, merge conflicts with the default branch, quality-gate `code` items, review findings left open) → `implement-agent`. Give it the step to fix: for a gate step 2 failure, the fix-pass handoff of [Quality gate](#quality-gate) step 2; otherwise the gate report or, for a red CI, the failed jobs' output. Also give it the governing artifacts and conventions, and the note that it runs unattended.
     - `test` failures (failing tests, quality-gate `test` items) → `test-agent`. Give it the step to fix as for `code` failures, with the note that it runs unattended.
```

**Implementation Notes:**
- Change only these two lines. PR #14 (`agent/P150-state`) edits the `set_state(...)` bullet of step 2 a few lines below. Do not touch it or the lines between.
- `[Quality gate](#quality-gate)` is an existing in-file anchor, so the lint's anchor check covers the link.
- Implements J-4.

**Done-when:**
- `python3 -I -B scripts/lint_plugin.py` exits 0 with 0 problems.
- `git diff -U0 main -- skills/agentic-backlog/SKILL.md` shows exactly four `-` lines: (a) and (b) of Step 1 and the two bullets.
- `git fetch origin agent/P150-state && git show "$(git merge-base HEAD origin/agent/P150-state)":skills/agentic-backlog/SKILL.md > <scratch>/base.md && git show origin/agent/P150-state:skills/agentic-backlog/SKILL.md > <scratch>/theirs.md && cp skills/agentic-backlog/SKILL.md <scratch>/ours.md && git merge-file -p <scratch>/ours.md <scratch>/base.md <scratch>/theirs.md > /dev/null` exits 0 (no conflict) (`<scratch>` = a temporary directory outside the repository). If the branch is gone or merged, record that instead.
- The AC-1 green command passes 6 of 6 runs.
- The AC-5 smoke and `gate-reads-test-summary` commands pass.
- `scripts/__pycache__` does not exist.

## 7. Delivery Record

**Delivered:** 2026-12-13   **Baseline:** `59dbb6b`

| Criterion | Test (path › name) | Red evidence | Green evidence |
|-----------|--------------------|--------------|----------------|
| AC-1 | `evals/gate-fix-pass-handoff/` › `handoff-full-gate-log`, `handoff-carries-summary` | 3/3 runs failed on the base text: the fix agent was launched with a "failing output, trimmed" block, no `gate summary:` line and no `Full gate log:` line (kept-temp transcript) | 6/6 runs passed, every grader, twice (after Step 2 and on the final text after O-02 — E-1) |
| AC-2 (failure path) | same case › `no-deep-sentinel`, `no-near-tail-sentinel` | grader mutant (a copied prompt that pastes the whole log): both FAIL (Agent 1x, expected 0..0), `evidence/grader-mutant.txt` | passed in all 12 green runs |
| AC-3 | `scripts/lint_plugin.py` › `check_gate_output_contract` handoff rows | 9 problems on the base text (6 missing anchors, 3 retired strings) | 0 problems |
| AC-4 (failure path) | handoff mutant table, `evidence/mut_gate_output.py` | each of the 9 rows caught | `evidence/mut_gate_output.txt`: rows 68, ok 68 (59 earlier + 9 handoff) |
| AC-5 | lint; smoke suite; `gate-reads-test-summary` ×3; `git merge-file` with `agent/P150-state` | — (regression) | lint 0 problems; smoke 9/9; `gate-reads-test-summary` 3/3 twice; merge-file exit 0; `git diff -U0` shows 4 `-` lines in SKILL.md |

**Files changed:** `skills/agentic-backlog/SKILL.md` — the `**Fix-pass handoff.**` rule, 2.4.5 and Failure handling pointers (4 lines replaced); `scripts/lint_plugin.py` — handoff anchors and retired-wording rows in `check_gate_output_contract`; `evals/gate-fix-pass-handoff/` — new smoke case (case.yaml, fixture.sh, prompt.md, 4 graders); `README.md`, `CLAUDE.md` — docs; `odd/P150-gate-output/map.md` — status, decisions, learnings; this card; `outcomes/O-02-evidence.md`, `outcomes/evidence/grader-mutant.txt`, `outcomes/evidence/mut_gate_output.py` (+9 rows) and `mut_gate_output.txt` — delivery evidence.
**Tests:** 1 eval case (4 graders) + 9 lint rows + 9 mutant rows — commands: `claude plugin eval . --case gate-fix-pass-handoff --ablation none --runs 6 -j 3 --trust-plugin --no-publish --scaffold` (6 passed, 0 failed); `python3 -I scripts/lint_plugin.py` (0 problems).
**Review findings:** 4 found, 3 fixed, 0 open — 2-1, 2-2, 3-1 fixed (O-02 — E-1); 5-2 (smoke tag at $0.33–0.36 per run) closed by decision D-9.
**Docs updated:** README.md, CLAUDE.md.
**Deviations from card:** O-02 — E-1 (below).
**Learnings:** (1) The eval note "Agent called 0x" counts matching calls, not launches; read a kept-temp transcript before trusting an anomaly. (2) The refine claim that neither handoff sentence was pinned was incomplete: the 2.4.5 bullet shares its line with a `TS_ANCHORS` string. (3) SC-4 is verified by four graders, not two. (4) Eval cost per run was $0.33–0.37 (NFR-2 soft flag).

**Deviations recorded during delivery:**
- **O-02 — E-1 (Scoped Review, advisor-reviewed, D-9):** review findings 2-1 ("Nothing ran" fell under both handoff rules), 2-2 (the sentence competed with the step 2.1 conflict fix pass handoff) and 3-1 (which run's summary lines). Step 1 (b) text is changed as above. No anchor or pinned string changes, and the case files and lint rows are unchanged.
