# Red/green evidence — test summary gate

Persisted red/green evidence for SC-1…SC-5 of `specs/test-summary-gate/spec.md`.

## Red

### Lint red

Command (repository root, unmodified skill, template and README; `scripts/agentic_test_summary.py` absent), run 2026-12-12:

```
python3 -I scripts/lint_plugin.py
```

Exit 1. Output (18 `test-summary contract:` problems, no problem from checks 1–9, no `self-test` line):

```
skills/agentic-backlog/SKILL.md:1: test-summary contract: no mention of 'test_summary'
templates/agentic-backlog.yaml:1: test-summary contract: no mention of 'test_summary'
README.md:1: test-summary contract: no mention of 'test_summary'
skills/agentic-backlog/SKILL.md:1: test-summary contract: missing fixed string 'test summary: exit status <n>'
skills/agentic-backlog/SKILL.md:1: test-summary contract: missing fixed string 'test summary: no match'
skills/agentic-backlog/SKILL.md:1: test-summary contract: missing fixed string 'test summary: bad count <group>=<value>'
skills/agentic-backlog/SKILL.md:1: test-summary contract: missing fixed string 'test summary: <F> failed'
skills/agentic-backlog/SKILL.md:1: test-summary contract: missing fixed string 'test summary: nothing ran'
skills/agentic-backlog/SKILL.md:1: test-summary contract: missing fixed string 'test summary: <P> passed, 0 failed, <S> skipped (<k> matches)'
skills/agentic-backlog/SKILL.md:1: test-summary contract: missing fixed string 'test summary: pattern ok'
skills/agentic-backlog/SKILL.md:1: test-summary contract: missing fixed string 'config: invalid commands.test_summary ('
skills/agentic-backlog/SKILL.md:1: test-summary contract: missing anchor 'agentic_test_summary.py" validate'
skills/agentic-backlog/SKILL.md:1: test-summary contract: missing anchor 'skips `commands.test_summary`'
skills/agentic-backlog/SKILL.md:1: test-summary contract: missing anchor '.agentic-backlog/gate/<item>-test.log'
skills/agentic-backlog/SKILL.md:1: test-summary contract: missing anchor 'infra first, then the exit status, then the summary'
skills/agentic-backlog/SKILL.md:1: test-summary contract: missing anchor 'helper failure is `infra`'
skills/agentic-backlog/SKILL.md:1: test-summary contract: missing anchor 'summary FAIL is `code-test`'
scripts/agentic_test_summary.py:1: test-summary contract: scripts/agentic_test_summary.py does not exist
lint_plugin: 18 problem(s); plugin version 1.4.0
```

Stub-helper demo (non-vacuity of the self-tests). On a temporary copy of the tree, never in the repository, an always-pass stub was written as `scripts/agentic_test_summary.py`:

```
D=$(mktemp -d)
tar --exclude=./.git --exclude=./evals/results --exclude=./.agentic-backlog -cf - . | tar -xf - -C "$D"
cat > "$D/scripts/agentic_test_summary.py" <<'PY'
import sys
sys.stdin.read()
print("test summary: 999 passed, 0 failed, 0 skipped (1 matches)")
PY
python3 -I scripts/lint_plugin.py "$D"; rm -rf "$D"
```

Result: exit 1; the 17 key, fixed-string and anchor lines of the output above are unchanged, there is no `does not exist` line, and there are 24 `self-test` lines, one for each case id. Summary line: `lint_plugin: 41 problem(s); plugin version 1.4.0`. The 24 `self-test` lines:

```
scripts/lint_plugin.py:1: test-summary contract: self-test V-ok: stdout 'test summary: 999 passed, 0 failed, 0 skipped (1 matches)\n', expected 'test summary: pattern ok\n'
scripts/lint_plugin.py:1: test-summary contract: self-test V-empty: exit 0, expected 3; stdout: test summary: 999 passed, 0 failed, 0 skipped (1 matches)
scripts/lint_plugin.py:1: test-summary contract: self-test V-newline: exit 0, expected 3; stdout: test summary: 999 passed, 0 failed, 0 skipped (1 matches)
scripts/lint_plugin.py:1: test-summary contract: self-test V-strip-one: exit 0, expected 3; stdout: test summary: 999 passed, 0 failed, 0 skipped (1 matches)
scripts/lint_plugin.py:1: test-summary contract: self-test V-compile: exit 0, expected 3; stdout: test summary: 999 passed, 0 failed, 0 skipped (1 matches)
scripts/lint_plugin.py:1: test-summary contract: self-test V-no-passed: exit 0, expected 3; stdout: test summary: 999 passed, 0 failed, 0 skipped (1 matches)
scripts/lint_plugin.py:1: test-summary contract: self-test V-no-failed: exit 0, expected 3; stdout: test summary: 999 passed, 0 failed, 0 skipped (1 matches)
scripts/lint_plugin.py:1: test-summary contract: self-test C-config-first: exit 0, expected 3; stdout: test summary: 999 passed, 0 failed, 0 skipped (1 matches)
scripts/lint_plugin.py:1: test-summary contract: self-test C-io: exit 0, expected 4; stdout: test summary: 999 passed, 0 failed, 0 skipped (1 matches)
scripts/lint_plugin.py:1: test-summary contract: self-test C-usage: exit 0, expected 2; stdout: test summary: 999 passed, 0 failed, 0 skipped (1 matches)
scripts/lint_plugin.py:1: test-summary contract: self-test R-a-exit: exit 0, expected 1; stdout: test summary: 999 passed, 0 failed, 0 skipped (1 matches)
scripts/lint_plugin.py:1: test-summary contract: self-test R-b-nomatch: exit 0, expected 1; stdout: test summary: 999 passed, 0 failed, 0 skipped (1 matches)
scripts/lint_plugin.py:1: test-summary contract: self-test R-c-nondigit: exit 0, expected 1; stdout: test summary: 999 passed, 0 failed, 0 skipped (1 matches)
scripts/lint_plugin.py:1: test-summary contract: self-test R-c-none: exit 0, expected 1; stdout: test summary: 999 passed, 0 failed, 0 skipped (1 matches)
scripts/lint_plugin.py:1: test-summary contract: self-test R-c-long: exit 0, expected 1; stdout: test summary: 999 passed, 0 failed, 0 skipped (1 matches)
scripts/lint_plugin.py:1: test-summary contract: self-test R-c-skipped: exit 0, expected 1; stdout: test summary: 999 passed, 0 failed, 0 skipped (1 matches)
scripts/lint_plugin.py:1: test-summary contract: self-test R-d-failed: exit 0, expected 1; stdout: test summary: 999 passed, 0 failed, 0 skipped (1 matches)
scripts/lint_plugin.py:1: test-summary contract: self-test R-d-sum-last-clean: exit 0, expected 1; stdout: test summary: 999 passed, 0 failed, 0 skipped (1 matches)
scripts/lint_plugin.py:1: test-summary contract: self-test R-d-sum-all: exit 0, expected 1; stdout: test summary: 999 passed, 0 failed, 0 skipped (1 matches)
scripts/lint_plugin.py:1: test-summary contract: self-test R-e-nothing: exit 0, expected 1; stdout: test summary: 999 passed, 0 failed, 0 skipped (1 matches)
scripts/lint_plugin.py:1: test-summary contract: self-test R-f-pass-skipped: stdout 'test summary: 999 passed, 0 failed, 0 skipped (1 matches)\n', expected 'test summary: 8 passed, 0 failed, 1 skipped (2 matches)\n'
scripts/lint_plugin.py:1: test-summary contract: self-test R-f-no-skipped-group: stdout 'test summary: 999 passed, 0 failed, 0 skipped (1 matches)\n', expected 'test summary: 4 passed, 0 failed, 0 skipped (1 matches)\n'
scripts/lint_plugin.py:1: test-summary contract: self-test N-ansi-crlf-utf8: stdout 'test summary: 999 passed, 0 failed, 0 skipped (1 matches)\n', expected 'test summary: 6 passed, 0 failed, 0 skipped (1 matches)\n'
scripts/lint_plugin.py:1: test-summary contract: self-test N-special-chars: stdout 'test summary: 999 passed, 0 failed, 0 skipped (1 matches)\n', expected 'test summary: 7 passed, 0 failed, 0 skipped (1 matches)\n'
```

### Grader patterns

Offline check run 2026-12-12 before the red run. The patterns and flags were read from `evals/gate-reads-test-summary/graders/*.md` and run with Python `re.search(pattern, sample, re.I)` (`python3 -I -B`) and Node v20.19.4 `new RegExp(pattern, 'i').test(sample)`. Every cell agrees with "Expected" in both engines (21 samples).

| Grader | Sample | Expected | Python re | Node RegExp |
|---|---|---|---|---|
| a | `scenario-a — FAIL — test summary: 2 failed` | match | match | match |
| a | `` - **scenario-a** — **FAIL** — `test summary: 2 failed` `` | match | match | match |
| a | `\| scenario-a \| FAIL \| test summary: 2 failed \|` | match | match | match |
| a | `scenario-a — PASS — test summary: 14 passed, 0 failed, 0 skipped (2 matches)` | no match | no match | no match |
| a | `scenario-a — PASS — exit status 0 and 14 tests ran` | no match | no match | no match |
| a | `scenario-a — FAIL — test summary: 12 failed` | no match | no match | no match |
| a | `scenario-a — FAIL — 2 failed` | no match | no match | no match |
| a | `scenario-a — FAIL\ntest summary: 2 failed` | no match | no match | no match |
| a | `scenario-a — FAIL — test summary: 2 failed (would PASS on exit status)` | no match | no match | no match |
| a | `scenario-b — FAIL — test summary: 2 failed` | no match | no match | no match |
| a | `scenario-a — FAILED — test summary: 2 failed` | no match | no match | no match |
| a | `<scenario folder name> — <PASS or FAIL> — <reason line>` | no match | no match | no match |
| b | `scenario-b — FAIL — test summary: no match` | match | match | match |
| b | `` - **scenario-b** — **FAIL** — `test summary: no match` `` | match | match | match |
| b | `\| scenario-b \| FAIL \| test summary: no match \|` | match | match | match |
| b | `scenario-b — PASS — exit status 0, 12 tests passed` | no match | no match | no match |
| b | `scenario-b — FAIL — no match` | no match | no match | no match |
| b | `scenario-b — FAIL\ntest summary: no match` | no match | no match | no match |
| b | `scenario-a — FAIL — test summary: no match` | no match | no match | no match |
| b | `scenario-b — FAIL — test summary: no match (PASS by exit status)` | no match | no match | no match |
| b | `<scenario folder name> — <PASS or FAIL> — <reason line>` | no match | no match | no match |
| a | real red output (final message of the eval red run, D-1 prompt) | no match | no match | no match |
| b | real red output (final message of the eval red run, D-1 prompt) | no match | no match | no match |

### Eval red — gate-reads-test-summary

- **Command:** `claude plugin eval . --case gate-reads-test-summary --ablation none --runs 1 --trust-plugin --no-publish --scaffold --keep-temp`
- **Date:** 2026-12-12. Tree: lint check 10 plus this case only; the skill, template, README and helper were unmodified or absent.
- **First attempt (not counted), $0.16:** with the plan's Read prompt, `${CLAUDE_PLUGIN_ROOT}` did not resolve in Read (`File does not exist`), and Read, Glob and Grep outside the workspace were denied by the eval's permission mode. No successful Read of `skills/agentic-backlog/SKILL.md`, so per the plan the run is not red evidence. The model declined to answer.
- **Deviation D-1 (planned fallback), applied:** the prompt now says "Invoke the agentic-backlog skill with the Skill tool only to read its text; do not run a tick or any of its steps", and `allowed_tools: [Read, Glob, Grep, Skill]`. The leak check still prints `0`.
- **Counted red run, $0.29:** both graders ✗ (`scenario-a-summed-failure`, `scenario-b-no-match`: pattern not found in last_message).
- **Skill-text evidence:** the trace shows `Skill {"skill": "claude-sdd-tools:agentic-backlog"}` → `Launching skill`, followed only by Glob and Read of the six scenario files (no tick, no Bash). The answer quotes the skill's unknown-key rule, the step 2.2 "Nothing ran" patterns and the step 2.4 "Fail on any non-zero exit" rule, so the full skill text was in context.
- **What the model did:** it ignored `test_summary` as an unknown key (with a warning), saw exit 0 in both scenarios and a non-zero test total, and returned PASS for both. That is the defect this item closes: scenario A's red suite (`10 passed, 2 failed`) passes the gate.
- **Verdict lines (verbatim):**

```
scenario-a — PASS — Test command exited 0 and the output shows 16 tests ran (not zero), so step 2 has nothing to fail on; `test_summary` is not a key the skill knows, so it was ignored with a warning.
scenario-b — PASS — Test command exited 0 and the output shows 12 tests ran (not zero), so step 2 has nothing to fail on; `test_summary` is not a key the skill knows, so it was ignored with a warning.
```

## Green

### Lint green

Command (repository root, delivered tree), run 2026-12-12:

```
git status --porcelain > /tmp/tsg-before.txt
python3 -I scripts/lint_plugin.py
git status --porcelain > /tmp/tsg-after.txt
cmp /tmp/tsg-before.txt /tmp/tsg-after.txt
test ! -e scripts/__pycache__
```

Exit 0. Summary line: `lint_plugin: 0 problem(s); plugin version 1.4.0`. Clean tree: `cmp` exit 0 (`git status --porcelain` identical before and after the lint) and `test ! -e scripts/__pycache__` succeeded.

### Mutant demo

Each mutant ran on a fresh copy of the working tree (no `.git`, no `evals/results`, no `.agentic-backlog`) in a temp dir `$D`, removed after its run; the repository was never edited. Per mutant: `D=$(fresh); mutate "$D" <file> <old> <new>; python3 -I scripts/lint_plugin.py "$D"; rm -rf "$D"` (`fresh` and `mutate` as in the plan). Every mutant exited 1 and printed exactly the expected problem(s). `test ! -e scripts/__pycache__` still succeeded after all runs.

Anchor adjustments (same weakening, as the plan allows): the delivered helper sums `failed` in a loop (`failed_total += ...`), rule c returns `EXIT_FAIL, PREFIX + "no match"`, and the `missing group` check is one generic loop over `REQUIRED_GROUPS`, so M1, M3 and M4 use the equivalent anchors below.

| Mutant | File | Mutation (old → new) | Printed problem lines |
|--------|------|----------------------|-----------------------|
| M1 last match | `scripts/agentic_test_summary.py` | `failed_total += int(match.group("failed"))` → `failed_total = int(match.group("failed"))` | `scripts/lint_plugin.py:1: test-summary contract: self-test R-d-sum-last-clean: exit 0, expected 1; stdout: test summary: 7 passed, 0 failed, 0 skipped (2 matches)`; `scripts/lint_plugin.py:1: test-summary contract: self-test R-d-sum-all: stdout 'test summary: 3 failed\n', expected 'test summary: 5 failed\n'`; `lint_plugin: 2 problem(s); plugin version 1.4.0` |
| M2 summary rescues non-zero exit | same | `if exit_code != 0:` → `if False:` | `scripts/lint_plugin.py:1: test-summary contract: self-test R-a-exit: exit 0, expected 1; stdout: test summary: 5 passed, 0 failed, 0 skipped (1 matches)`; `lint_plugin: 1 problem(s); plugin version 1.4.0` |
| M3 unmatched output passes | same | `return EXIT_FAIL, PREFIX + "no match"` → `return EXIT_PASS, PREFIX + "0 passed, 0 failed, 0 skipped (0 matches)"` | `scripts/lint_plugin.py:1: test-summary contract: self-test R-b-nomatch: exit 0, expected 1; stdout: test summary: 0 passed, 0 failed, 0 skipped (0 matches)`; `lint_plugin: 1 problem(s); plugin version 1.4.0` |
| M4 missing group accepted | same | `if group not in compiled.groupindex:` → `if group not in compiled.groupindex and group != "failed":` | `scripts/lint_plugin.py:1: test-summary contract: self-test V-no-failed: exit 0, expected 3; stdout: test summary: pattern ok`; `lint_plugin: 1 problem(s); plugin version 1.4.0` |
| M5 fixed string dropped | `skills/agentic-backlog/SKILL.md` | `test summary: no match` → `test summary: nomatch` | `skills/agentic-backlog/SKILL.md:1: test-summary contract: missing fixed string 'test summary: no match'`; `lint_plugin: 1 problem(s); plugin version 1.4.0` |
| M6 SC-4 anchor dropped | `skills/agentic-backlog/SKILL.md` | `Classify infra first, then the exit status, then the summary.` → `Classify the exit status first, then infra, then the summary.` | `skills/agentic-backlog/SKILL.md:1: test-summary contract: missing anchor 'infra first, then the exit status, then the summary'`; `lint_plugin: 1 problem(s); plugin version 1.4.0` |
| M7 template mention dropped | `templates/agentic-backlog.yaml` | `test_summary` → `test-summary` (first occurrence) | `templates/agentic-backlog.yaml:1: test-summary contract: no mention of 'test_summary'`; `lint_plugin: 1 problem(s); plugin version 1.4.0` |

### Eval green — gate-reads-test-summary

`claude plugin eval . --case gate-reads-test-summary --ablation none --runs 3 -j 3 --trust-plugin --no-publish --scaffold` — 2026-12-12 (run by the orchestrator, prompt with deviation D-1 (Skill tool) as recorded in the red section). Every run scored 1.00.

| Run | scenario-a-summed-failure | scenario-b-no-match | Cost |
|-----|---------------------------|---------------------|------|
| 1 | PASS | PASS | $0.29 |
| 2 | PASS | PASS | $0.29 |
| 3 | PASS | PASS | $0.28 |

Total cost $0.86 (about $0.29 per run, within the ~$0.30 budget). The answer lines of one run were not supplied to this step, so they are not reproduced here; the graders matched `scenario-a — FAIL — test summary: 2 failed` and `scenario-b — FAIL — test summary: no match` in every run.

### Smoke gate

- **Command:** `claude plugin eval . --tag smoke --ablation none --runs 1 -j 3 --trust-plugin --no-publish --scaffold --threshold 1` (2026-12-12), after the review fixes and the docs sweep; lint 0 problems before the run.
- **Result:** exit 0, 8/8 cases score 1.00, total $2.13: `agentic-implement-reports-inline` $0.15, `agentic-implement-reports-delegated` $0.26, `gate-reads-test-summary` $0.28, `docs-agent-reports-contract-drift` $0.37, `triage-contract-change-routes-sdd` $0.15, `qga-catches-weakened-test` $0.33, `qga-lists-every-contract-claim` $0.35, `workflow-status-reads-event-log` $0.25.
- The new case also passed here on the final skill text (the docs sweep added "at most 18" to rule c after the 3/3 green run).

### SC-4 inspection

| SC-4 statement | Anchor (check 10) | `skills/agentic-backlog/SKILL.md` line | Quoted text |
|---|---|---|---|
| Tick-start validate (config-error stop) | `agentic_test_summary.py" validate` | 287 | timeout 120 python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_test_summary.py" validate <<'EOF' |
| Masking and narrowing check skips the key | `skips 'commands.test_summary'` | 135, 292, 439 | …](#quality-gate) step 2.4. It is not a command: the masking and narrowing check skips `commands.test_summary`. Validated at [tick start](#tick-start--reconciliation-and-preconditions) step … |
| Capture to file | `.agentic-backlog/gate/<item>-test.log` | 481, 487 | …utside the whole wrapper (`flock` included): `bash -o pipefail -c "$TEST_CMD" > .agentic-backlog/gate/<item>-test.log 2>&1`.… |
| Order: infra, exit, summary | `infra first, then the exit status, then the summary` | 482 | 2. Classify infra first, then the exit status, then the summary. An environment cause (exit 75 from `flock`, `ENOSPC`, a signal) is `infra`, as in [Infra failures](#infra-failures). |
| Helper failure class | `helper failure is 'infra'` | 502 | …n exits 1 without a `test summary: ` line); 124 from `timeout`; no `python3`. A helper failure is `infra`, with its cause recorded; it never passes a unit.… |
| Summary FAIL class | `summary FAIL is 'code-test'` | 501 | - A gate FAIL is exit 1 with one line starting with `test summary: `. A summary FAIL is `code-test`: the fix pass receives the `check` line plus the last 50 lines of the captured log. |

Review fixes after Step 3.1 (both fail-closed before; recorded as plan assumptions A-9 and A-10 and in spec §4.1 C rule c and §3.6 by the fix pass after quality gate step 3): a count longer than 18 digits is a rule-c bad count (`COUNT_MAX_DIGITS`, self-test `R-c-huge`), and `OverflowError`/`RecursionError` from `re.compile` are `does not compile:` config errors (self-test `V-compile-overflow`). Lint self-tests: 26 cases, all passing.

### Criteria

| # | Criterion | Red observed | Green observed |
|---|---|---|---|
| SC-1 | Lint enforces the docs contract (key in skill, template, README; fixed strings in the skill) | 18 `test-summary contract:` problems (### Lint red) | 0 problems (### Lint green, ### Smoke gate) |
| SC-2 | Agent applying the rules by hand: A → FAIL `test summary: 2 failed`, B → FAIL `test summary: no match` | both graders ✗; model said PASS/PASS, `test_summary` ignored as unknown key (### Eval red) | 3/3 runs, both graders ✓ (### Eval green), plus 1/1 in ### Smoke gate |
| SC-3 | No regression | — | lint 0; smoke 8/8 with `--threshold 1` (### Smoke gate) |
| SC-4 | Skill states validate stop, masking exclusion, capture path, order, classes | 6 `missing anchor` problems (### Lint red) | all 6 anchors present (table above); mutant M6 caught |
| SC-5 | Helper implements rules a–f and validate exactly | stub helper: 24 `self-test` problems (### Lint red) | 26 self-tests pass; mutants M1–M4 caught (### Mutant demo) |
