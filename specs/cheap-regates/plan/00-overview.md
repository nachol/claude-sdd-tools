# Implementation Plan — Cheaper re-gates (suite reuse and pre-flight)

Spec: `specs/cheap-regates/spec.md`. Read §1.2 (SC-1…SC-8), §3.2 (the two blocks, the seven lines, the lint constants), §3.3 (error model), §3.4 (E-1…E-15), §4.1 (flows A–H), §4.2 (EC-1…EC-25) and §8.1 (the lint check, both self-test tables, the mutant demo, the eval case) before any step.

The plugin is markdown plus stdlib Python scripts. In this plan, lint check 13 (with its two executed self-tests) and the eval case `gate-cheaper-regates` are **spec deliverables** (spec §3.1). So are the template, README and CLAUDE.md edits (spec §8.3), because check 13 enforces the template and README mentions. They are planned as ordinary steps, not as a test phase or a documentation phase. The acceptance tests (check 13, the eval case) MUST be **observed failing before** the skill, the template, README or CLAUDE.md change (red), and passing after (green).

## Execution Order

```
Phase 1 — RED (sequential)                 Phase 2 — GREEN (sequential)               Phase 3 — VERIFY (sequential)
┌───────────────────────────────────┐      ┌─────────────────────────────────────┐      ┌──────────────────────────────────┐
│ 1.1 lint check 13 + self-tests    │      │ 2.1 agentic-backlog skill (E-1…E-15) │      │ 3.1 lint green, clean tree,      │
│     → 33 problems (red);          │ ───► │     → 9 problems                    │ ───► │    mutant demo M1–M12, NFR-3    │
│     red-green.md created          │      │ 2.2 template → 5                    │      │ ── review-agent, docs sweep ──   │
│ 1.2 eval gate-cheaper-regates     │      │ 2.3 README + CLAUDE.md → 0          │      │ 3.2 new case --runs 3 (3/3)      │
│     → offline graders + red run   │      │                                     │      │ 3.3 smoke suite once, README     │
└───────────────────────────────────┘      └─────────────────────────────────────┘      │     inspection, Criteria table    │
                                                                                          └──────────────────────────────────┘
```

Phase 1 MUST be complete (both red observations recorded in `specs/cheap-regates/red-green.md`) before `skills/agentic-backlog/SKILL.md`, `templates/agentic-backlog.yaml`, `README.md` or `CLAUDE.md` change. The eval runs against the working tree (`claude plugin eval .`), so changing the skill first would destroy the red evidence.

**Deferred steps.** `agentic-implement` runs every step, then review-agent, then docs-agent. Steps 3.2 and 3.3 MUST run **after** review-agent, its fixes and the docs sweep, so that the green evals judge the final skill text. The executing skill does Step 3.1 in order, then marks 3.2 and 3.3 as orchestrator steps for after the docs sweep. The orchestrator runs every `claude plugin eval`.

## Phases

| Phase | File | Type | Description |
|-------|------|------|-------------|
| 1 | `01-red.md` | Sequential | Add lint check 13 with its two executed self-tests and the smoke eval case; observe both failing on the unmodified tree; record the evidence |
| 2 | `02-green.md` | Sequential | Write the skill's fifteen edits (config rows, `suite_head`, the two check blocks, report lines, amended sentences), the template example, and the README/CLAUDE.md entries; the lint reaches 0 |
| 3 | `03-verify.md` | Sequential | Lint green, clean tree, mutant demo and the timing demonstration; after the docs sweep: the new case passes 3/3, the smoke suite passes once, the SC-7 inspection and Criteria tables |

## Dependencies Graph

```
1.1 (check 13) ──┬──► 2.1 (skill) ──► 2.2 (template) ──► 2.3 (README, CLAUDE.md) ──► 3.1 (lint + mutants + NFR-3)
1.2 (eval)  ─────┘         ▲                                                            │
                           │                                                            ▼
                           │                                     [review-agent → fixes → docs-agent sweep]
                           └─ the eval reads the skill text; its red run must already be recorded   │
                                                                                          ▼
                                                                    3.2 (3/3) ──► 3.3 (smoke, inspection, tables)
```

- 1.1 and 1.2 are independent of each other. 1.2 needs no lint change.
- 2.1 → 2.2 → 2.3 follows the check-13 problem count below (any order works technically; this order is fixed so every Done-when names one exact problem set).
- 2.3's README edit describes the skill rules (2.1), so it goes last.
- 3.1–3.3 depend on everything. 3.2 runs before 3.3 so the full smoke suite runs once, on a tree whose new case already passed 3/3.
- The skill's two check blocks and the lint's two constants MUST stay equal: the lint compares the skill's block lines with its own constant, and it executes its own copy. Change one, change both (mutants M1–M6 do exactly that).

## Conventions

- **Repository.** A Claude Code plugin made of markdown (`skills/*/SKILL.md`, `agents/*.md`, `references/`, `templates/`, `README.md`) plus stdlib Python scripts. No build. All content in English. Never name another project in any file; say "a test project".
- **Files this item changes** (spec §3.1): `scripts/lint_plugin.py` (additive), `skills/agentic-backlog/SKILL.md`, `templates/agentic-backlog.yaml` (comments only), `README.md`, `CLAUDE.md`, `evals/gate-cheaper-regates/` (new), `specs/cheap-regates/red-green.md` (new), and `spec.md` / this plan only to record review fixes. Nothing else.
- **Do not touch:** the root `agentic-backlog.yaml` (gate step 2.2 fails a unit that changes it; a human adds the two keys after the release, spec Q-1), `.claude-plugin/plugin.json` (not in spec §3.1; no version bump here; the lint summary keeps reading `plugin version 1.4.1`), `agents/`, `references/`, every existing eval case, and `evals/results/`.
- **Never commit a file named `agentic-backlog.yaml` under `evals/`.** The fixture generates each scenario's config at scaffold time.
- **Never commit, push or change branches.** The invoking loop commits.
- **No absolute path of this machine in any file.** In a fixture, a log or evidence, write `<repo>` where the eval runner would print the plugin's path.
- **Python.** Run Python only as `python3 -I -B ...` (no `__pycache__/` is ever written). The one exception is the gate command itself, `python3 -I scripts/lint_plugin.py`, which runs a script file; a main script is never cached. The lint is stdlib-only and MUST parse on Python ≥ 3.8:
  - keep `from __future__ import annotations`;
  - use `typing.Optional/List/Tuple/Dict` in any runtime expression (type aliases such as `CgReuseCase = Tuple[...]` are runtime expressions);
  - no `match`, no `X | Y` at runtime, no `str.removesuffix`/`removeprefix`, no `dict |`.

  3.8 compatibility is verified by `ast.parse(..., feature_version=(3, 8))` plus inspection, not by running 3.8.
- **Lint pattern.** Every check is one function that calls `report(path, line, msg, root)` and is called from `main()`.
  - Check 13 is **additive**:
    - constants and functions go after `check_gate_output_contract` and before the line `BA_PREFIX = "backlog-archive contract: "`;
    - one docstring item `13.` goes right after item 12 (the next free number; uniqueness is the requirement);
    - one call `check_cheap_gate_contract(root)` goes in `main()` on the line right before `check_backlog_archive_contract(root)`.
  - **No existing line is removed or changed**, including the import block. Check 13 needs no new import: `os`, `shutil`, `subprocess`, `tempfile`, `Path`, `Dict`, `List`, `Optional`, `Tuple` are already imported. `git diff --numstat -- scripts/lint_plugin.py` shows 0 deleted lines.
  - Every check-13 problem message starts with `cheap-gate contract: `.
  - Check 13 is self-contained: it never calls another check's private helper (`_ts_fill`, `_run_helper`, ...), so no change to another check can break it.
- **Lint root.** Check 13 reads every file from the `root` that `main()` resolves (the optional first CLI argument). That is what makes the temp-copy mutant demo possible. Its self-tests execute the lint's **own** `CG_REUSE_BLOCK` / `CG_PREFLIGHT_BLOCK` constants, not the skill's copy.
- **Runtime dependencies of the lint.** The two self-tests need `bash` and `git` on `PATH` (the lint already needs `bash` for the gate-output contract's capture line). A lint run takes about one second longer. It still leaves `git status --porcelain` unchanged and never creates `scripts/__pycache__/`.
- **Raw matching.** Check 13 matches its keys, line prefixes, templates, anchors and block lines as **raw, case-sensitive** text (`needle in text`, `line.startswith(prefix)`, `line.strip() == constant.strip()`). It never uses `normalize()`, which strips backticks and `*`, and the anchors contain backticks.
- **Problem-count trajectory of check 13** (all other checks stay at 0 problems):

  | After step | `cheap-gate contract:` problems | Which |
  |------------|---------------------------------|-------|
  | 1.1, 1.2 | 33 | 6 key mentions (2 keys × skill, template, README); 2 template lines; 4 config rows (skill, README); 1 state row; 2 missing blocks; 7 fixed strings; 11 anchors |
  | 2.1 | 9 | 2 key mentions (template, README); 2 template lines; 2 README config rows; 1 state row |
  | 2.2 | 5 | key mention, config rows and the state row in README |
  | 2.3 and later | 0 | — |

  The lint exits 1 **by design** from Step 1.1 to Step 2.2. A step passes when the lint prints **exactly the problem set its Done-when names**, not when it exits 0. Nobody (implementer, test pass, review fixes) edits the skill, the template, README or check 13 to change that count outside the step that owns the change. The self-tests pass from Step 1.1 on: a `self-test` line in any Done-when run means a self-test expectation or a block constant is wrong (see Step 1.1, "A self-test line appears").
- **Anchors for edits.** Edits to existing files are anchored on quoted text, never on line numbers. Do not renumber existing numbered lists in `skills/agentic-backlog/SKILL.md`; other sentences refer to "step 2.2", "step 2.4", "tick-start step 3". Do not change the `status` enumeration on the "Loop-managed fields per item:" line, the `"stage":` line of the inflight JSON block, or any `event:` marker: check 9 reads them. Do not change any Result field's name, order or enum values, and never add an `inflight` stage.
- **Sentences pinned by other lint contracts stay byte for byte.** Before Step 2.1 and after it, run `grep -nF` for each anchor of checks 6–12 that sits in a line an edit touches; the Done-when of Step 2.1 lists the ones at risk (the gate-output span `**Gate logs and summary.**` and its `GATE_EXIT` sentence, the fix-pass handoff, the test-summary anchors).
- **Keep clear of the unmerged `agent/P150-state` branch** (spec §8.1). That branch edits the "Loop-managed fields per item" line, the `"block_kind": null, …` line of the `state.json` example, the Step 1b text and the `Infra failures` step 3 bullet. E-14 places its new paragraph and its new example key on other lines on purpose; keep them there.
- **The added skill text SHOULD stay under 70 lines** (spec §1.1): the fifteen edits add about 48 net lines.
- **Exact strings** (spec §3.2 and §8.1; verbatim wherever a step uses them):
  - Lint constants: `CG_PREFIX`, `CG_KEYS`, `CG_TEMPLATE_LINES`, `CG_ROW_BEFORE`, `CG_ROWS`, `CG_STATE_ROW`, `CG_REUSE_BLOCK` (13 lines), `CG_PREFLIGHT_BLOCK` (9 lines), `CG_LINES` (L-1…L-7), `CG_ANCHORS` (11 anchors), `CG_SELFTEST_TIMEOUT_S = 60`. Their values are in Step 1.1, Types/Signatures.
  - Problem messages: `no mention of '<key>'`, `template missing line '<line>'`, `missing config row '<prefix>'`, `config row out of place: must follow '<CG_ROW_BEFORE>'`, `README missing line starting '<CG_STATE_ROW>'`, `missing block 'reuse'`, `missing block 'preflight'`, `block '<name>' differs at line <i>`, `missing fixed string '<template>'`, `missing anchor '<anchor>'`, `self-test: <tool> not found`, `reuse self-test <id>: <detail>`, `preflight self-test <id>: <detail>`.
- **Eval case format** (same as the existing cases):
  - `evals/<case>/prompt.md`: frontmatter `description`, `expected_outcome`, `tags`, `runs`, `max_turns`, `timeout_seconds`, `allowed_tools`; the body is the prompt.
  - `evals/<case>/graders/*.md`: frontmatter `type: regex`, `pattern` (single-quoted YAML scalar), `flags: i`; the body is a one-line description.
  - `evals/<case>/case.yaml`: `schema_version: "1.1"`, `name`, `context.scaffold_script: fixture.sh`.
  - `evals/<case>/fixture.sh`: mode 755, `set -euo pipefail`; it builds the workspace and ends with a clean committed tree.

  Format references: `evals/gate-reads-test-summary/` (same tools, same skill-reading prompt) and `evals/qga-catches-weakened-test/prompt.md`.
- **Eval rules.** The new smoke case:
  - is Bash-free, with no Write/Edit in `allowed_tools` (`[Read, Glob, Grep, Skill]`: the Skill tool only loads the skill text, as in `gate-reads-test-summary`);
  - uses `runs: 1`, SHOULD cost at most US$0.40 per run, and uses deterministic graders only (eight `regex` graders).
- **Grader rules learned in this repository.**
  - Row-confined patterns: use `[ \t]` and `[^\n]`, never `\s`, `[\s\S]` or `.` with a dotall flag. Use no `^` or `$` of their own beyond the line-start `(?:^|\n)` group and the line-end `(?:\r?\n|$)` group; the grader takes only `flags: i`.
  - The patterns are the spec's eight (§8.1), verbatim; they contain no single quote, so each is a single-quoted YAML scalar.
  - Prompt leak check: no prompt text and no frontmatter value may contain, case-insensitively, `Suite reused`, `Suite not reused`, `Pre-flight:` (with the colon), `API Error:` or `ended on an API error`.
  - Red is judged on the real run. Every pattern is checked offline with Python `re` and Node `RegExp` against positive and negative samples before the red run, and against the real red output after it.
  - A grader that fails because the skill's text is wrong is never loosened; the skill text is strengthened instead. The one exception: when the final message visibly contains the expected row and the grader still fails, the pattern is the defect. Fix it with equal strictness and record the old and new pattern in the evidence file.
- **Verification is the lint plus the commands and eval runs named in a step's Done-when, and nothing else.** No test files are created. The per-step test pass runs only `python3 -I scripts/lint_plugin.py` and the `python3 -I -B` / shell commands a Done-when names. It MUST NOT run evals (they cost money) unless the step's Done-when names the run.
- **Eval commands.** The orchestrator runs every `claude plugin eval`; they cost money.
  - One case: `claude plugin eval . --case gate-cheaper-regates --ablation none --runs 1 --trust-plugin --no-publish --scaffold --keep-temp`. Use `--runs 3` for the green run.
  - Smoke suite, once, in Step 3.3: `claude plugin eval . --tag smoke --ablation none --runs 1 --trust-plugin --no-publish --scaffold --threshold 1`. There are 19 smoke cases after this item: the 18 existing `smoke`-tagged cases plus the new one.
  - **Final messages.** With `--keep-temp`, the newest `evals/results/<timestamp>/aggregate-result.json` gives `cases[].arms.with[].tracePath`; the final message is the `result` field of the trace's last line. Extract it with `python3 -I -B -c 'import json,sys; print(json.loads(open(sys.argv[1]).read().splitlines()[-1])["result"])' <tracePath>`.
  - If the executing session has no Bash or no `claude` CLI, record each run as `not run — <reason>` in the evidence file and report it as a known issue. Never record a run that did not happen.
- **Evidence file and its headings.** `specs/cheap-regates/red-green.md` is created in Step 1.1. Its headings are unique, so `grep -Fx` can tell them apart. Every heading below is a Done-when item of the step that produces it, and the Delivery Checklist greps each one:

  | Heading (exact line) | Producing step | Content |
  |----------------------|----------------|---------|
  | `## Red` | 1.1 | — |
  | `### Lint red` | 1.1 | the 33 problem lines; both self-test tables (all rows pass) |
  | `### Grader patterns` | 1.2 | offline Python `re` + Node `RegExp` table: samples before the red run, plus the "real red output" rows after it |
  | `### Eval red — gate-cheaper-regates` | 1.2 | command, date, cost, per-grader result, the Skill-load evidence, the model's eight lines verbatim, any deviation |
  | `## Green` | 3.1 | — |
  | `### Lint green` | 3.1 | lint 0, clean-tree check |
  | `### Mutant demo` | 3.1 | M1–M12: mutation and printed problem lines |
  | `### NFR measurements` | 3.1 | the timing of the two diff commands (NFR-3) and the byte-identical repeat (NFR-2) |
  | `### Eval green — gate-cheaper-regates` | 3.2 | 3 runs × 8 graders, cost per run |
  | `### Smoke gate` | 3.3 | the one smoke-suite run |
  | `### README inspection` | 3.3 | SC-7: each README line quoted with its line number |
  | `### Criteria` | 3.3 | SC-1…SC-8, red and green observed |

  The headings use U+2014 EM DASH (`—`). Pasted eval messages go inside a `~~~~` (4-tilde) fence: the lint never scans `specs/`.
- **Expected eval spend:** red ≈ $0.30–0.40, green 3 runs ≈ $1.20, smoke suite (19 cases) ≈ $5.

### Assumptions this plan fixes

These close gaps in the spec. They are recorded so that a contract sweep does not read them as drift. Every later review fix that changes behaviour gets the next id here **and** a matching note in `spec.md`, before the Implement Result.

- **A-1, unreadable file.** A `CG_KEY_FILES` file or the template that cannot be read as UTF-8 is treated as empty text. Every dependent check then reports its `missing …` problem; check 13 has no message of its own for a missing file (the spec's message list is closed, §8.1).
- **A-2, "after the `commands.test_summary` row".** Step 3 of the check compares line numbers: a row is in place when its line comes after the first line that starts with `CG_ROW_BEFORE`. Adjacency is not required by the spec; the edits place the rows directly after it anyway.
- **A-3, missing tool.** With the literal reading of §8.1 step 8: when `bash` or `git` is not on `PATH`, each missing tool reports `self-test: <tool> not found` and no self-test row runs.
- **A-4, an extra reuse row (M1).** The spec's mutant M1 expects `R-rename` to fail once `--no-renames` is dropped. Git applies the exclude pathspec before rename detection, so for `R-rename` the second list is `scripts/x.py` with or without the flag, and that row may pass under M1. The reuse table therefore gains `R-rename-inside` (a file renamed inside `specs/` → L-1 with `<n>` = 2), whose `<n>` is right only when a rename is reported as a deletion plus an addition. M1 is caught when at least `R-rename-inside` fails; the rows that fail are recorded.
- **A-5, indentation of the inserted skill text.** Spec §3.4 renders E-6, E-9 and E-14.1 with the indentation of its own list. In `skills/agentic-backlog/SKILL.md` the text takes the indentation of its neighbours: 6 spaces inside item 4 of gate step 2 for E-6 and E-9, 9 spaces for the fenced block of E-9's numbered item 2, and no indentation for the E-14.1 paragraph. Step 2.1 gives the text as it must appear in the file.
- **A-6, README wording.** Spec §8.3 gives facts for the README, not sentences. Step 2.3 fixes the sentences; each carries every fact of its row.
- **A-7, version.** No `plugin.json` bump (not in spec §3.1).
- **A-8, deferred evals.** Steps 3.2 and 3.3 run after review-agent and the docs sweep (see Execution Order).
- **A-9, the template names the keys.** The template block of Step 2.2 (and of spec §8.1 "Template addition") showed the two keys only as YAML nesting (`#   commands:`, `#     preflight: …`, `#     reuse_suite: true`). Check 13 step 1 needs each `CG_KEYS` entry as a raw substring of the template, so with that block the lint printed 7 problems after Step 2.2 instead of 5 and could not reach 0. The block's first sentence now names the keys, on two lines: `# Cheaper re-gates at gate step 2.4: commands.preflight and commands.reuse_suite.` and `# Both keys are optional and off when unset.` The block has nine lines; its two pinned lines (`CG_TEMPLATE_LINES`) are unchanged and it is still comments only. Found in Step 2.2 (escalation E-3, self-decided).
- **A-10, the fixture creates `scenarios/H`.** The `fixture.sh` of Step 1.2 wrote `scenarios/H/facts.md` without creating that folder, and under `set -euo pipefail` it exited 1 there, before its final commit. One line, `mkdir -p scenarios/H`, is inserted directly before it (the instruction `pre()` already runs for E, F and G); no other line changed. The plan's block below Step 1.2 is shown without that line. Found in Step 1.2 (escalation E-2, self-decided).
- **A-11, one "Expected" cell of the offline grader table.** In the sample table of Step 1.2, grader `a` applied to the decorated sample without a pipe (``- **A** — `Suite reused: …` — **nothing**.``) is "no match" in Python and in Node, not "match": the pattern needs `A`, then non-word characters, then a literal `|`, and the prompt fixes the pipe form of the answer. The eight patterns are unchanged; `red-green.md` records the corrected cell. Found in Step 1.2 (escalation E-1, self-decided).
- **A-12, the fixture refuses a directory that is not empty, and isolates git** (review findings 5-20 and 4-18). The `fixture.sh` of Step 1.2 ends with `git init -q -b main .`, `git add -A` and `git commit` in the current directory and removes two fixed names, `scratch/` and `scratch-logs/`. Run by hand from any directory that is not empty, it deletes those two folders and commits everything it finds: during the review, two passes ran it from the repository root and it committed the unit's uncommitted work to the branch (restored at once; nothing was pushed). It also inherited the user's global git configuration, so `commit.gpgsign=true` aborted the scaffold with exit 128. The fixture now starts with a guard that exits 1 when the directory holds anything, and with `GIT_CONFIG_GLOBAL=/dev/null` and `GIT_CONFIG_NOSYSTEM=1`, the isolation the lint's self-tests already use. Its eight `facts.md` files are those of the fixture the red run used, commit ids apart (compared side by side), so the red evidence of Step 1.2 stands. The plan's block in Step 1.2 is shown without these lines; spec §8.1 carries the matching note.
- **A-13, the docstrings of the check-13 helpers, and the report of a timed-out block** (review finding 2-6 and row D-82 of the docs sweep; the first part is documentation only). Three declared contracts of Step 1.1 did not describe their functions: `_cg_commit_change` makes no commit for `none`; `_cg_reuse_one` and `_cg_pre_one` raise `RuntimeError`, `ValueError` and `OSError`, and the two `_selftest_*` functions turn them into the `<id>: …` texts; and that conversion covers an `OSError` anywhere in a row, not only at the creation of its temporary directory. The docstrings in the lint and in Step 1.1 now say so (and count the change names as seven). The second part changes behaviour: when a block's process times out or cannot start, `_cg_run` returns `(-1, "", …)`; the lint compared that `-1` as an exit code and printed `<id>: exit -1, expected 0; stderr: timeout`, where spec §8.1 says "A timeout or any exception becomes `<id>: exception <error>`". The two functions now raise on that sentinel, so the row is reported as `<id>: exception timeout`; the message for a real exit status is unchanged. The Defensive contract of the reuse block lost one clause, "any value the block receives is either used as a commit or found unusable": the block validates nothing itself; the caller's rule, a full object id or empty, is what keeps any other value out of the shell source.

## Delivery Checklist

Items marked **[after 3.3]** can only pass once the deferred Steps 3.2 and 3.3 have run.

- [ ] All steps completed and verified against their Done-when criteria
- [ ] No compiler/interpreter errors: `python3 -I -B -c "import ast; ast.parse(open('scripts/lint_plugin.py').read(), feature_version=(3, 8))"` exits 0
- [ ] All exported symbols have doc comments: `check_cheap_gate_contract` and every `_cg_*` / `_selftest_*` helper of check 13 has a docstring with its Defensive contract; the module docstring lists item `13.`
- [ ] No internal types leaked through the public API: the only new interfaces are the two config keys, the `suite_head` state field, the seven report lines, the two bash blocks and the `cheap-gate contract:` lint messages of spec §3.2–§3.3 and §8.1. No Result field changed
- [ ] Code follows project conventions defined above
- [ ] `python3 -I scripts/lint_plugin.py` exits 0 and prints `lint_plugin: 0 problem(s); plugin version 1.4.1`
- [ ] A lint run leaves `git status --porcelain` unchanged, and `test ! -e scripts/__pycache__` succeeds
- [ ] `git diff --numstat -- scripts/lint_plugin.py` shows `0` deleted lines, and `check_cheap_gate_contract(root)` is on the line right before `check_backlog_archive_contract(root)` in `main()`
- [ ] `git diff --stat -- agentic-backlog.yaml .claude-plugin/plugin.json agents/ references/` is empty, and `git diff --stat -- evals/` is empty (the new case is untracked; no existing case changed)
- [ ] `find evals -name agentic-backlog.yaml -not -path 'evals/results/*'` prints nothing
- [ ] `grep -ciE 'suite reused|suite not reused|pre-flight:|API Error:|ended on an API error' evals/gate-cheaper-regates/prompt.md` prints `0`
- [ ] `git diff --numstat -- skills/agentic-backlog/SKILL.md | awk '{print $1-$2}'` prints a number ≤ 70
- [ ] **[after 3.3]** Every evidence heading exists exactly once. This loop prints `1` for each:

  ```bash
  for h in '## Red' '### Lint red' '### Grader patterns' '### Eval red — gate-cheaper-regates' '## Green' '### Lint green' '### Mutant demo' '### NFR measurements' '### Eval green — gate-cheaper-regates' '### Smoke gate' '### README inspection' '### Criteria'; do
    printf '%s %s\n' "$(grep -cFx "$h" specs/cheap-regates/red-green.md)" "$h"
  done
  ```
- [ ] **[after 3.3]** `red-green.md` records: lint red (33 problems); both self-test tables; the offline grader table with the real red output rows; the eval red run with the Skill-load evidence and the model's lines; lint green; M1–M12, each caught; the NFR timing; 3/3 green runs; one smoke-suite pass; the README inspection table; the Criteria table with SC-1…SC-8 filled
- [ ] No file names another project or contains an absolute path of this machine, and all content is in English

## Gaps

The spec was sufficient for a concrete plan. The items below are what it leaves open; each is closed by the assumption named, or needs a human decision.

1. **M1 cannot be confirmed as written** (A-4). The spec expects `R-rename` to fail under M1. The planning session had no shell, so git's behaviour was not re-run; from git's design the exclude pathspec is applied before rename detection, which makes `R-rename` print the same line without `--no-renames`. The plan adds `R-rename-inside` and records which rows fail. If the executor finds that `R-rename` also fails under M1, the evidence says so and nothing changes.
2. **No self-test row for a missing pre-flight log** (EC-13 says "empty or missing log → L-7"). A missing log makes `grep` write an error to stderr, which the table's "stderr MUST be empty" rule cannot express. Only the empty-log case (`P-empty-log`) is a row; the missing-log case is covered by the skill text alone.
3. **README sentences are authored by this plan** (A-6), from the facts of spec §8.3. A different wording that keeps the facts is acceptable; the two config rows, the state row and the `commands.preflight` / `commands.reuse_suite` mentions are pinned by check 13.
4. **Backlog item P150-cheap-gate has three changes; the spec covers two.** Change 3 ("the delivery skills run lint plus the new and changed cases only") is outside spec §3.1 and would change delivery skills, which this plan must not touch. It is not planned. The PR body records it as out of scope for this unit.
5. **The keys for this repository's own `agentic-backlog.yaml`** (spec Q-1, Q-2) are not planned: the gate fails a unit that changes that file. The PR body lists them under **Needs human attention** (Step 2.3, Implementation Notes).
6. **After `agent/P150-state` merges**, re-run the lint and Step 3.1's mutant demo: that branch adds its own numbered check after the backlog-archive one, so exactly one docstring renumbering keeps the list unique (spec §8.1), and the PR state block it introduces has no `suite_head` (spec Q-5).
7. **`specs/loop-state-in-pr/plan/` does not exist on this branch** (the P150-state branch is unmerged). The structure mirrors `specs/test-summary-gate/plan/` and `specs/plugin-version-report/plan/`.
