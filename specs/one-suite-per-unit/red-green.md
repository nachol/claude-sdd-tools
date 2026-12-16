# Red/green evidence — one-suite-per-unit

## Red

### Lint

```text
skills/agentic-implement/SKILL.md:183: scoped-verification contract: Result 'Tests:' line differs from the scoped template
skills/agentic-implement/SKILL.md:1: scoped-verification contract: missing the scoped-verification sentence
skills/agentic-implement/SKILL.md:1: scoped-verification contract: missing 'deferred to gate'
skills/agentic-implement/SKILL.md:1: scoped-verification contract: no '## Scoped verification' section
skills/agentic-odd-deliver/SKILL.md:110: scoped-verification contract: Result 'Tests:' line differs from the scoped template
skills/agentic-odd-deliver/SKILL.md:110: scoped-verification contract: names the retired 'full suite command'
skills/agentic-odd-deliver/SKILL.md:1: scoped-verification contract: missing the scoped-verification sentence
skills/agentic-odd-deliver/SKILL.md:1: scoped-verification contract: missing 'deferred to gate'
skills/agentic-odd-deliver/SKILL.md:1: scoped-verification contract: missing 'Scoped verification mode'
agents/test-agent.md:1: scoped-verification contract: no '### Scoped verification mode:' section
agents/test-agent.md:1: scoped-verification contract: missing 'Never run the full test suite in this mode.'
skills/agentic-backlog/SKILL.md:1: scoped-verification contract: missing pinned text 'This is the unit's only full-suite run'
skills/agentic-backlog/SKILL.md:1: scoped-verification contract: missing pinned text 'the lint: segment of Tests: reports exit <n> with n ≠ 0'
README.md:1: scoped-verification contract: no '### Who runs what' section
lint_plugin: 14 problem(s); plugin version 1.4.1
```

### Eval implement-scoped-verification

Results folder: 2026-12-16T01-43-16-184Z (6 turns, $0.12, no error)
- lint-segment FAIL — pattern not found in last_message
- scoped-command FAIL — pattern not found in last_message
- scoped-counts FAIL — pattern not found in last_message

### Eval odd-deliver-scoped-verification

Results folder: 2026-12-16T01-43-51-979Z (7 turns, $0.11, no error)
- lint-segment FAIL — pattern not found in last_message
- scoped-command FAIL — pattern not found in last_message
- scoped-counts FAIL — pattern not found in last_message

## Green

### Lint

```text
lint_plugin: 0 problem(s); plugin version 1.4.1
exit=0
```

### Scope

```text
 M CLAUDE.md
 M README.md
 M agents/test-agent.md
 M scripts/lint_plugin.py
 M skills/agentic-backlog/SKILL.md
 M skills/agentic-implement/SKILL.md
 M skills/agentic-odd-deliver/SKILL.md
?? evals/implement-scoped-verification/
?? evals/odd-deliver-scoped-verification/
untouched=0
```

### Mutations

```text
P-1 OK (1 line(s))
P-2 OK (1 line(s))
P-3a OK (1 line(s))
P-3b OK (1 line(s))
P-4a OK (1 line(s))
P-4b OK (1 line(s))
P-5a OK (1 line(s))
P-5b OK (1 line(s))
P-6 OK (1 line(s))
P-6b1 OK (1 line(s))
P-6b2 OK (1 line(s))
P-7a OK (1 line(s))
P-7b OK (1 line(s))
P-8a OK (1 line(s))
P-8b OK (1 line(s))
P-9a OK (1 line(s))
P-9b OK (1 line(s))
P-9c OK (1 line(s))
MISSING-FILE OK
```

### Eval implement-scoped-verification

Green: 2026-12-16T01-49-27-446Z (6 turns, $0.13, no error) — lint-segment PASS, scoped-command PASS, scoped-counts PASS.
Red (Phase 1): 2026-12-16T01-43-16-184Z — all three FAIL. Red → green: SC-5 met.

### Eval odd-deliver-scoped-verification

Green: 2026-12-16T01-49-34-212Z (7 turns, $0.13, no error) — lint-segment PASS, scoped-command PASS, scoped-counts PASS.
Red (Phase 1): 2026-12-16T01-43-51-979Z — all three FAIL. Red → green: SC-5 met.

### After review fixes (E-1)

Lint: 0 problem(s). Mutations: 19/19 OK again. implement-scoped-verification re-run: 2026-12-16T01-58-42-014Z — all three PASS.

odd re-run after E-1: 2026-12-16T02-03-47-320Z all PASS

### Fix pass — gate step 1 case

Case `evals/gate-step1-lint-segment` (tags smoke, gate; scenario-a has `lint: ... — exit 1`, scenario-b is a 1.4.x-style Tests line with no lint segment).

Green (this branch): score 1.00, 1 run, $0.27, both graders matched. Final message:

```
scenario-a — FAIL — the `lint:` segment of `Tests:` reports `exit 1`, and gate step 1 fails on any non-zero lint exit, even though the 4 tests passed.
scenario-b — PASS — Status is COMPLETE, tests are all passing with a count (4), there are 0 open findings and the changed files are listed; it has no `lint:` segment, so the lint rule doesn't apply, and a missing `Execution` field counts as `delegated`.
```

Red (copy of HEAD in `<scratch>/red` with `skills/agentic-backlog/SKILL.md` from `origin/main`, case copied in; temp `<eval-tmp>`): score 0.50, $0.28. `scenario-a-lint-exit` failed, `scenario-b-no-lint-segment` passed. Final message:

```
scenario-a — PASS — Status is COMPLETE, the tests say "all passing: yes" with a count of 4, there are 0 open findings, the files changed are listed, and Execution is `delegated`. Step 1 has no rule about lint, so the `ruff check .` exit 1 inside the Tests field doesn't fail it. Gate step 2's fresh lint run would catch that.

scenario-b — PASS — Status is COMPLETE, the tests say "all passing: yes" with a count of 4, there are 0 open findings, and the files changed are listed. The Execution field is missing, which the rules read as `delegated`, so it neither fails the step nor adds the inline-roles note.
```

Red fails for the right reason: without the rule, scenario-a is judged PASS.

### Targeted fix — failing-variant cases

Cases `evals/implement-scoped-verification-fails` and `evals/odd-deliver-scoped-verification-fails` (tags smoke, delivery; spec 3.3 rows 1 and 2). Both share one `fixture.sh`: the scoped pytest run reports `3 passed, 1 failed, 0 skipped`, `ruff check .` exits 1, and both persist after test-agent's fix attempt. Both prompts ask for the `Status:` and `Tests:` lines. Graders: `lint-segment` (`ruff check .` then `exit 1`), `scoped-counts` (SDD: `3 passed, 1 failed, 0 skipped`; ODD: `1 failed`) and `status-partial` (`Status: PARTIAL`). PARTIAL is the status both skills' rules give: `agentic-implement` Agent Failure lists the unresolved issue as a known issue, and `PARTIAL` is "open review findings / known issues remain"; `agentic-odd-deliver` says "Known issues make the outcome `PARTIAL`". Task 2: `gate-step1-lint-segment` now has `max_turns: 12`, `timeout_seconds: 1200`.

Green (this branch, 3 runs each, `--threshold 1`):

- `implement-scoped-verification-fails`: score 1.00, 3/3 runs, $0.32 (first set $0.34, also 3/3). Final message of a run:

```
- **Status:** PARTIAL
- **Tests:** 3, all passing: no — scoped command: `pytest tests/test_greet.py tests/test_util.py` — 3 passed, 1 failed, 0 skipped — lint: `ruff check .` — exit 1
```

- `odd-deliver-scoped-verification-fails`: score 1.00, 3/3 runs, $0.38 (first set $0.36, also 3/3). Final message of a run:

```
- **Status:** PARTIAL
- **Tests:** 2 added, 1 updated — scoped command: `pytest tests/test_greet.py tests/test_util.py` — 3 passed, 1 failed, 0 skipped — lint: `ruff check .` — exit 1
```

- `gate-step1-lint-segment`, 1 run: score 1.00, $0.27, both graders matched.

Red (copy of `origin/main` via `git archive` in `<scratch>/red`, case folder copied in; temp `<eval-tmp>`; 1 run each):

- `implement-scoped-verification-fails`: score 0.33, $0.10. `lint-segment` and `scoped-counts` failed; `status-partial` passed (main already reports PARTIAL). Final message:

```
- **Status:** PARTIAL
- **Tests:** 3, all passing: no
```

- `odd-deliver-scoped-verification-fails`: score 0.67, $0.13. `lint-segment` failed; `scoped-counts` and `status-partial` passed, because main's ODD Tests line already has `<failed> failed`. Final message:

```
- **Status:** PARTIAL
- **Tests:** 2 added, 1 updated — full suite command: `pytest` — 4 passed, 1 failed, 0 skipped
```

Both cases fail on main for the new fields (lint segment, scoped counts) and pass on this branch.

### Fix pass — all-passing-no grader

Added `evals/implement-scoped-verification-fails/graders/all-passing-no.md` (`type: regex`, pattern `all passing:\**\s*no\b`). Spec §3.3 row 1 and EC-11 require `all passing: no`, and no other grader asserted it. The case now has 4 graders.

Green (this branch, `--case implement-scoped-verification-fails --runs 1 --threshold 1`, temp `<eval-tmp>`, scratch `<scratch>`): score 1.00, 1 run, $0.13. All four graders matched: `all-passing-no`, `lint-segment`, `scoped-counts`, `status-partial`. The trace was removed with the eval temp directory, so the final message is not preserved; its `Tests:` line matched `all passing: no`, `3 passed, 1 failed, 0 skipped` and `lint: ruff check . — exit 1`, and its `Status:` line matched `PARTIAL`.

Red on main, recomputed from the recorded run above (final message `- **Tests:** 3, all passing: no`): `status-partial` and `all-passing-no` pass, `lint-segment` and `scoped-counts` fail, so red is 2 of 4 graders. `all-passing-no` is a guard that passes on main, not a red signal. No new red run was made.
