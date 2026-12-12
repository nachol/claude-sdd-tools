# Implementation Plan — Test summary gate (`commands.test_summary`)

Spec: `specs/test-summary-gate/spec.md`. Read §1.2 (SC-1…SC-5), §3.3 (error model and caller contract), §3.4 (primary API), §4.1 (flows A–C), §4.2 (edge cases) and §8.1 (critical behaviours, check 10, the eval) before any step.

The plugin is markdown plus stdlib Python scripts. In this plan, lint check 10 (with its helper self-tests) and the eval case `gate-reads-test-summary` are **spec deliverables** (spec §3.1). So are the template, README and CLAUDE.md edits (spec §8.3), because check 10 enforces the template and README mentions. They are planned as ordinary steps, not as a test phase or a documentation phase. The acceptance tests (check 10, the eval case) must be **observed failing before** the helper exists and the skill changes (red), then passing after (green).

## Execution Order

```
Phase 1 — RED (sequential)                 Phase 2 — GREEN (sequential)                Phase 3 — VERIFY (sequential)
┌───────────────────────────────────┐      ┌────────────────────────────────────┐      ┌─────────────────────────────────┐
│ 1.1 lint check 10 + self-tests    │      │ 2.1 scripts/agentic_test_summary.py│      │ 3.1 lint green, clean tree,     │
│     → 18 problems (red); stub     │ ───► │     → 17 problems                  │ ───► │     mutant demo M1–M7           │
│     helper demo on a temp copy    │      │ 2.2 agentic-backlog skill → 2      │      │ 3.2 new case --runs 3 (3/3)     │
│ 1.2 eval gate-reads-test-summary  │      │ 2.3 template → 1                   │      │ 3.3 smoke suite once, SC-4      │
│     → offline graders + red run   │      │ 2.4 README + CLAUDE.md → 0         │      │     inspection, Criteria table  │
└───────────────────────────────────┘      └────────────────────────────────────┘      └─────────────────────────────────┘
```

Phase 1 MUST be complete (both red observations recorded in `specs/test-summary-gate/red-green.md`) before `scripts/agentic_test_summary.py` is created and before `skills/agentic-backlog/SKILL.md` changes. The eval runs against the working tree (`claude plugin eval .`), so changing the skill first would destroy the red evidence.

## Phases

| Phase | File | Type | Description |
|-------|------|------|-------------|
| 1 | `01-red.md` | Sequential | Add lint check 10 with its helper self-tests and the smoke eval case; observe both failing on the unmodified tree; record the evidence |
| 2 | `02-green.md` | Sequential | Write the helper, the skill's config row, tick-start validation and gate-step-2 rules, the template example, and the README/CLAUDE.md entries; the lint reaches 0 |
| 3 | `03-verify.md` | Sequential | Lint green, clean tree and mutant demo; the new case passes 3/3; the smoke suite passes once; the SC-4 inspection and Criteria tables |

## Dependencies Graph

```
1.1 (check 10) ──┐
                 ├──► 2.1 (helper) ──► 2.2 (skill) ──► 2.3 (template) ──► 2.4 (README, CLAUDE.md) ──► 3.1 (lint + mutants) ──► 3.2 (3/3) ──► 3.3 (smoke, tables)
1.2 (eval)  ─────┘        ▲                 ▲
                          │                 └─ the skill names ${CLAUDE_PLUGIN_ROOT}/scripts/agentic_test_summary.py
                          │                    (lint check 4: the path must exist), so 2.1 goes first; the red
                          │                    run of 1.2 must already be recorded (the eval reads the skill)
                          └─ check 10 runs its helper self-tests once the file exists
```

- 1.1 and 1.2 are independent of each other. 1.2 needs no lint change.
- 2.1 → 2.2 is forced by lint check 4. 2.2 → 2.3 → 2.4 follows the check-10 problem count below (any order of 2.3/2.4 works technically; this order is fixed so every Done-when names one exact problem set).
- 2.4's README edit describes the helper (2.1) and the skill rules (2.2).
- 3.1–3.3 depend on everything. 3.2 runs before 3.3 so the full smoke suite runs once, on a tree whose new case already passed 3/3.

## Conventions

- **Repository.** A Claude Code plugin made of markdown (`skills/*/SKILL.md`, `agents/*.md`, `references/`, `templates/`, `README.md`) plus `scripts/lint_plugin.py`, `scripts/agentic_events.py` and, new, `scripts/agentic_test_summary.py`. No build. All content in English. Never name another project in any file; say "a test project".
- **Files this item changes** (spec §3.1): `scripts/agentic_test_summary.py` (new, mode 755), `scripts/lint_plugin.py` (additive), `skills/agentic-backlog/SKILL.md`, `templates/agentic-backlog.yaml`, `README.md`, `CLAUDE.md`, `evals/gate-reads-test-summary/` (new), `specs/test-summary-gate/red-green.md` (new). Nothing else.
- **Do not touch:** the root `agentic-backlog.yaml` (gate config is human-only; spec §1.1), `.claude-plugin/plugin.json` (not in spec §3.1, so no version bump here; the lint summary keeps reading `plugin version 1.4.0`; the release bump to 1.4.1 is a separate release action), `agents/`, `references/`, every existing eval case, and `evals/results/`.
- **Never commit a file named `agentic-backlog.yaml` under `evals/`.** The eval fixture generates each scenario's config at scaffold time with a quoted heredoc (`<<'YAML'`).
- **Never commit, push or change branches.** The invoking loop commits.
- **Python.** Run Python only as `python3 -I -B ...` (no `__pycache__/` is ever written). The one exception is the gate command itself, `python3 -I scripts/lint_plugin.py`, which runs a script file; a main script is never cached. The helper is stdlib-only and MUST run on Python ≥ 3.8:
  - use `from __future__ import annotations`;
  - use `typing.Optional/List/Tuple` in any runtime expression;
  - annotate regex objects as `re.Pattern` / `re.Match` only inside annotations (never evaluated under the future import). Never import `Pattern`/`Match` from `typing`;
  - no `match`, no `X | Y` at runtime, no `str.removesuffix`/`removeprefix`, no `dict |`, no `argparse.BooleanOptionalAction`, no `exit_on_error`.

  3.8 compatibility is verified by `ast.parse(..., feature_version=(3, 8))` plus inspection, not by running 3.8.
- **Lint pattern.** `scripts/lint_plugin.py` uses the standard library only. Every check is one function that calls `report(path, line, msg, root)` and is called from `main()`.
  - Check 10 is **additive**:
    - new constants and functions go after `check_event_log_contract` and before `main()`;
    - one docstring list item `10.` goes after item 9;
    - one call `check_test_summary_contract(root)` goes on the line right after `check_event_log_contract(root)` in `main()`.
  - **No existing line is removed or changed**, including the import block. Check 10 needs no new import: `subprocess`, `tempfile`, `Path`, `Dict`, `List`, `Optional` and `Tuple` are already imported. `git diff --numstat -- scripts/lint_plugin.py` shows 0 deleted lines.
  - Every check-10 problem message starts with `test-summary contract: `.
- **Lint isolation (spec §8.1).** The lint MUST NOT import the helper (no `import agentic_test_summary`, no `importlib`, no `runpy`). It runs the helper through check 9's existing `_run_helper(helper, args, stdin, cwd)`, **reused unchanged** (`sys.executable -I -B`, timeout `EVENT_HELPER_TIMEOUT_S` = 30 s). Every file a self-test writes lives under one `tempfile.TemporaryDirectory()`. A lint run leaves `git status --porcelain` unchanged and never creates `scripts/__pycache__/`.
- **Lint root.** Check 10 reads every file from the `root` that `main()` resolves (the optional first CLI argument), including the helper (`root / "scripts/agentic_test_summary.py"`). That is what makes the temp-copy demos (Step 1.1 stub, Step 3.1 mutants) possible.
- **Raw matching.** Check 10 matches its fixed strings, anchors and the key `test_summary` as **raw, case-sensitive substrings** of the file text (`needle in text`). It never uses `normalize()`, which strips backticks and `*`, and the anchors contain backticks, `"` and `<…>`.
- **Problem-count trajectory of check 10** (all other checks stay at 0 problems):

  | After step | `test-summary contract:` problems | Which |
  |------------|-----------------------------------|-------|
  | 1.1, 1.2 | 18 | 3 key mentions (skill, template, README); 8 fixed strings; 6 anchors; helper missing |
  | 2.1 | 17 | 3 key mentions; 8 fixed strings; 6 anchors (every helper self-test passes, so no `self-test` line) |
  | 2.2 | 2 | key mention missing in the template and in README |
  | 2.3 | 1 | key mention missing in README |
  | 2.4 and later | 0 | — |

  The lint exits 1 **by design** from Step 1.1 to Step 2.3. A step passes when the lint prints **exactly the problem set its Done-when names**, not when it exits 0. Nobody (implementer, test pass, review fixes) edits the skill, the template, README, the helper or check 10 to change that count outside the step that owns the change.
- **Anchors for edits.** Edits to existing files are anchored on quoted text, never on line numbers. Do not renumber existing numbered lists in `skills/agentic-backlog/SKILL.md`; other sentences refer to "tick-start steps 6–8", "step 2.2", "step 2.4". Do not change the `status` enumeration on the "Loop-managed fields per item:" line, the `"stage":` line of the inflight JSON block, or any `event:` marker: check 9 reads them. Do not change any Result field's name, order or enum values.
- **Exact strings** (spec §3.3 and §8.1; verbatim wherever a step uses them):
  - Helper path in the skill: `${CLAUDE_PLUGIN_ROOT}/scripts/agentic_test_summary.py`
  - `TEST_SUMMARY_REASONS`, in this order (templates with placeholders, verbatim in the skill):
    1. `test summary: exit status <n>`
    2. `test summary: no match`
    3. `test summary: bad count <group>=<value>`
    4. `test summary: <F> failed`
    5. `test summary: nothing ran`
    6. `test summary: <P> passed, 0 failed, <S> skipped (<k> matches)`
    7. `test summary: pattern ok`
    8. `config: invalid commands.test_summary (`
  - Config-error reasons (after `config: invalid commands.test_summary (`, followed by `)`): `does not compile: <re.error message>`, `missing group passed`, `missing group failed`, `empty pattern`, `contains a newline`
  - I/O error (stderr): `io error: <message>`
  - Validation stop reason for any result other than 0/3: `config: commands.test_summary could not be validated (<exit or error>)`
  - SC-4 anchors (`TS_ANCHORS`, verbatim in the skill), in this order:
    1. `agentic_test_summary.py" validate`
    2. ``skips `commands.test_summary` ``
    3. `.agentic-backlog/gate/<item>-test.log`
    4. `infra first, then the exit status, then the summary`
    5. ``helper failure is `infra` ``
    6. ``summary FAIL is `code-test` ``
  - Exit codes: `EXIT_PASS, EXIT_FAIL, EXIT_USAGE, EXIT_CONFIG, EXIT_IO = 0, 1, 2, 3, 4`
  - Every helper call in the skill is wrapped in `timeout 120`; exit 124 is a helper failure.
- **Assumptions this plan fixes** (gaps in the spec, decided here and recorded so a contract sweep does not read them as drift):
  - **A-1, rule c value.** "`repr()` of the captured text truncated to 40 characters" is implemented as `repr(text)[:40]`: the repr is cut, not the text. The cut may drop the closing quote, and the line never contains a newline, because `repr` escapes it.
  - **A-2, pattern bytes.** The pattern on stdin is decoded as UTF-8 with `errors="replace"`. An invalid byte becomes U+FFFD and is compiled as a literal character. This keeps every outcome inside spec §3.3's closed set. The config file is UTF-8, so this does not happen in practice.
  - **A-3, `(<k> matches)`.** The pass line is printed literally per §3.3, also for k = 1 (`(1 matches)`). There is no pluralization.
  - **A-4, heredoc self-test.** The lint passes the pattern containing `\`, `$` and backticks on the helper's stdin through `subprocess`, not through a shell heredoc. The lint is stdlib-only and must not need `bash`. The shell side is the quoted heredoc `<<'EOF'`, which performs no expansion by definition.
  - **A-5, infra list.** The skill's `### Infra failures` list gains one bullet for a test-summary helper failure, so the classification in gate step 2.4 does not contradict the list that defines `infra`.
  - **A-6, version.** No `plugin.json` bump (not in spec §3.1).
  - **A-7, compiled constants.** Spec §3.2 gives `ANSI_CSI` and `COUNT` as raw pattern strings. The helper keeps those exact pattern texts but stores them compiled (`re.compile(r"...")`). The regex is the same; only the Python type differs.
  - **A-9, count cap (review fix 1-1).** Rule c also requires each count to have at most 18 digits (`COUNT_MAX_DIGITS`). A longer count is `test summary: bad count <group>=<value>` (exit 1, `code-test`). Without it, `int()` raises `ValueError` for more than 4300 digits on Python ≥ 3.11 (`-I` ignores `PYTHONINTMAXSTRDIGITS`), and a deliverable's own output would turn a code failure into a helper failure (`infra`). Self-test `R-c-huge`.
  - **A-10, compile exceptions (review fix 3-DP3).** `OverflowError` and `RecursionError` raised by `re.compile` (e.g. `a{4294967296}`, very deep nesting) are reported as `does not compile: <message>` (exit 3), like `re.error`, instead of a traceback. Self-test `V-compile-overflow`.
  - **A-8, auto-detected chains.** "Run the test command alone" (spec §4.1 B.1) is undefined when detection yields one `build && lint && test` chain. Detection then splits the chain: build and lint run first as today, and only the test part (e.g. `go test ./...`) is captured to the log and judged by the helper. A configured `commands.test` is used as written.
- **Eval case format** (same as the existing cases):
  - `evals/<case>/prompt.md`: frontmatter `description`, `expected_outcome`, `tags`, `runs`, `max_turns`, `timeout_seconds`, `allowed_tools`; the body is the prompt.
  - `evals/<case>/graders/*.md`: frontmatter `type: regex`, `pattern`, `flags: i`; the body is a one-line description.
  - `evals/<case>/case.yaml`: `schema_version: "1.1"`, `name`, `context.scaffold_script: fixture.sh`.
  - `evals/<case>/fixture.sh`: mode 755, `set -euo pipefail`; it builds the workspace.

  Format references: `evals/workflow-status-reads-event-log/` and `evals/qga-catches-weakened-test/prompt.md`, which reads plugin files via `${CLAUDE_PLUGIN_ROOT}`.
- **Eval rules.** The new smoke case:
  - is Bash-free, with no Write/Edit in `allowed_tools`;
  - uses `runs: 1`, costs ≤ ~$0.30 per run, and uses deterministic graders only;
  - uses `allowed_tools: [Read, Glob, Grep]`. Only the documented fallback (Step 1.2) adds `Skill`.
- **Grader rules learned in this repository.**
  - Row-confined patterns: use `[ \t]` and `[^\n]`, never `\s`, `[\s\S]` or `.` with a dotall flag. Use no `^`/`$` with a multiline flag; the grader takes only `flags: i`. Use `(?:^|\n)` to start at a line start.
  - Under `flags: i`, a bare `PASS` would also hit "passed" and a bare `FAIL` would hit "failed". Always write `\bPASS\b` and `\bFAIL\b`.
  - No bare-digit keys. The only number a grader keys on is the one inside the fixed reason `test summary: 2 failed`, prefixed by `test summary: `, so `12 failed` or `2 failed` in a log line cannot match.
  - Prompt leak check: no prompt text and no frontmatter value may contain `test summary`, `no match` or `nothing ran` (case-insensitive).
  - Red is judged on the real run. Every pattern is checked offline with Python `re` and Node `RegExp` against positive and negative samples before the red run, and against the real red output after it.
  - A grader that fails because the skill's output is wrong is never loosened; the skill text is strengthened instead. The one exception: when the final message visibly contains the expected row and the grader still fails, the pattern is the defect. Fix it with equal strictness and record the old and new pattern in the evidence file.
- **Verification is the lint plus the commands and eval runs named in a step's Done-when, and nothing else.** No test files are created. The per-step test pass runs only `python3 -I scripts/lint_plugin.py` and the `python3 -I -B` / shell commands a Done-when names. It MUST NOT run evals (they cost money) unless the step's Done-when names the run.
- **Eval commands.** The orchestrator runs every `claude plugin eval`; they cost money.
  - One case: `claude plugin eval . --case gate-reads-test-summary --ablation none --runs 1 --trust-plugin --no-publish --scaffold --keep-temp`. Use `--runs 3` for the green run; a 3/3 run is planned for this case only.
  - Smoke suite, once, in Step 3.3: `claude plugin eval . --tag smoke --ablation none --runs 1 --trust-plugin --no-publish --scaffold --threshold 1`.
  - If the executing session has no Bash or no `claude` CLI, record each run as `not run — <reason>` in the evidence file and report it as a known issue. Never record a run that did not happen.
- **Evidence file and its headings.** `specs/test-summary-gate/red-green.md` is created in Step 1.1. Its headings are unique, so `grep -Fx` can tell them apart. Every heading below is a Done-when item of the step that produces it, and the Delivery Checklist greps each one:

  | Heading (exact line) | Producing step | Content |
  |----------------------|----------------|---------|
  | `## Red` | 1.1 | — |
  | `### Lint red` | 1.1 | the 18 problem lines; the stub-helper demo (one `self-test` line per case) |
  | `### Grader patterns` | 1.2 | offline Python `re` + Node `RegExp` table: samples before the red run, plus the "real red output" row after it |
  | `### Eval red — gate-reads-test-summary` | 1.2 | command, date, cost, per-grader result, Read-trace evidence of the skill file, the model's verdict lines verbatim, any deviation |
  | `## Green` | 3.1 | — |
  | `### Lint green` | 3.1 | lint 0, clean-tree check |
  | `### Mutant demo` | 3.1 | M1–M7: mutation and printed problem lines |
  | `### Eval green — gate-reads-test-summary` | 3.2 | 3 runs × 2 graders, cost per run |
  | `### Smoke gate` | 3.3 | the one smoke-suite run |
  | `### SC-4 inspection` | 3.3 | each SC-4 statement quoted with its line number |
  | `### Criteria` | 3.3 | SC-1…SC-5, red and green observed |

  The headings use U+2014 EM DASH (`—`).
- **Expected eval spend:** red ≈ $0.25–0.30 (the skill file is ~78 KB, so the model may read it in chunks), green 3 runs ≈ $0.85, smoke suite (8 smoke cases: the 7 existing ones plus the new one) ≈ $2.

## Delivery Checklist

- [ ] All steps completed and verified against their Done-when criteria
- [ ] No compiler/interpreter errors: `python3 -I -B -c "import ast; [ast.parse(open(p).read(), feature_version=(3, 8)) for p in ('scripts/lint_plugin.py', 'scripts/agentic_test_summary.py')]"` exits 0
- [ ] All exported symbols have doc comments:
  - every new function and constant group in both scripts has a docstring or comment that carries its Defensive contract;
  - the lint module docstring lists check 10;
  - the helper has a module docstring with usage and exit codes.
- [ ] No internal types leaked through public API:
  - the helper's only interfaces are the `validate` and `check` subcommands, exit codes 0/1/2/3/4, and the exact stdout/stderr texts of spec §3.3;
  - it writes no file;
  - no Result field of any skill changed.
- [ ] Code follows project conventions defined above
- [ ] `python3 -I scripts/lint_plugin.py` exits 0 and prints `lint_plugin: 0 problem(s); plugin version 1.4.0`
- [ ] A lint run leaves `git status --porcelain` unchanged, and `test ! -e scripts/__pycache__` succeeds
- [ ] `grep -nE "import agentic_test_summary|from agentic_test_summary|importlib|runpy" scripts/lint_plugin.py` prints nothing
- [ ] `git diff --numstat -- scripts/lint_plugin.py` shows `0` in the deleted column, and `grep -n "check_test_summary_contract(root)" scripts/lint_plugin.py` shows the call on the line right after `check_event_log_contract(root)` in `main()`
- [ ] `test -x scripts/agentic_test_summary.py` succeeds
- [ ] `git diff --stat -- agentic-backlog.yaml .claude-plugin/plugin.json agents/ references/` is empty, and `git diff --stat -- evals/` is empty (the new case is untracked; no existing case changed)
- [ ] `find evals -name agentic-backlog.yaml -not -path 'evals/results/*'` prints nothing
- [ ] `grep -ciE 'test summary|no match|nothing ran' evals/gate-reads-test-summary/prompt.md` prints `0`
- [ ] Every evidence heading exists exactly once: for each of `## Red`, `### Lint red`, `### Grader patterns`, `### Eval red — gate-reads-test-summary`, `## Green`, `### Lint green`, `### Mutant demo`, `### Eval green — gate-reads-test-summary`, `### Smoke gate`, `### SC-4 inspection` and `### Criteria`, `grep -cFx '<heading>' specs/test-summary-gate/red-green.md` prints `1`
- [ ] `red-green.md` records:
  - lint red (18 `test-summary contract:` problems) and the stub demo;
  - the offline grader table, including the real red output row;
  - the eval red run with the Read evidence and the model's verdict lines;
  - lint green (0);
  - mutants M1–M7, each caught;
  - 3/3 green runs;
  - one smoke-suite pass;
  - the SC-4 inspection table (6 anchors, each with a line number);
  - the Criteria table with SC-1…SC-5 all filled.
- [ ] Each of the 8 `TEST_SUMMARY_REASONS` and the 6 `TS_ANCHORS` is found by `grep -cF` in `skills/agentic-backlog/SKILL.md` (check 10 enforces it)
- [ ] `grep -c "test_summary" skills/agentic-backlog/SKILL.md templates/agentic-backlog.yaml README.md CLAUDE.md` prints a non-zero count for each file
- [ ] README: `grep -n "agentic_test_summary.py" README.md` matches the structure tree and the Requirements bullet; `grep -n "test-summary contract" README.md CLAUDE.md` matches once in each file
- [ ] No other project is named in any changed or new file
