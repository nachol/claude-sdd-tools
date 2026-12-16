# Implementation Plan — Decision and human-needed events in the event log

Spec: `specs/decision-events/spec.md`. Read §1.1 (constraints), §3.2 (types, vocabularies, reference lines), §3.3 (error model), §3.4 (`clip()` and `--clip`), §4.1 A–F (loop and reader rules), §4.2 (edge cases) and §8.1 (the exact lint, helper, skill and eval mechanics) before any step. This plan extends the 1.4.1 event log of `specs/structured-event-log/spec.md`. Its plan (`specs/structured-event-log/plan/`) is the format precedent.

The plugin is markdown plus small stdlib Python helpers. In this plan, the lint check 9 extension (with its inline self-tests), the new smoke eval case and the new grader of the existing case are **spec deliverables** (spec §3.1). They are also the **acceptance tests**. The README edit is a spec deliverable too (spec §8.3). All of them are planned as ordinary steps, not as a test phase or a documentation phase. Every acceptance test MUST be **observed failing before** the change it guards (red) and passing after it (green). The two eval graders of SC-4 are regression guards: they are observed passing before and after.

## Execution Order

```
Phase 1 — RED (sequential)                Phase 2 — GREEN (sequential)                  Phase 3 — VERIFY (sequential)
┌──────────────────────────────────┐      ┌─────────────────────────────────────┐      ┌───────────────────────────────────┐
│ 1.1 lint: self-test inserts only │      │ 2.1 lint: logic inserts (check 9)   │      │ 3.1 README (2 edits)              │
│     (synthetic delta, Le1–Le5,   │      │ 2.2 scripts/agentic_events.py       │      │ 3.2 lint 0, SC-6, clean tree,     │
│     H16–H23) → 13 problems (red) │ ───► │ 2.3 references/event-log.md         │ ───► │     mutant demo on a temp copy    │
│ 1.2 eval case + new grader of    │      │ 2.4 agentic-backlog ## Event log    │      │ 3.3 eval green runs + smoke gate  │
│     the existing case → red runs │      │ 2.5 workflow-status (2 inserts)     │      │ 3.4 SC-7 (PR #14), change set,    │
│                                  │      │                                     │      │     criteria table                │
└──────────────────────────────────┘      └─────────────────────────────────────┘      └───────────────────────────────────┘
```

Phase 1 MUST be complete, with every red observation recorded in `specs/decision-events/red-green.md`, before any of these files changes: the logic part of check 9, `scripts/agentic_events.py`, `references/event-log.md`, and any file under `skills/`. The eval runs against the working tree (`claude plugin eval .`). The unmodified `workflow-status` also reads `references/event-log.md`. So changing either file first would destroy the red evidence.

## Phases

| Phase | File | Type | Description |
|-------|------|------|-------------|
| 1 | `01-red.md` | Sequential | Insert the test side of check 9: the synthetic `delta` type, mutants Le1–Le5 and helper cases H16–H23. Write the new smoke eval case and the new grader of the existing case. Observe and record the red results |
| 2 | `02-green.md` | Sequential | Insert the check-9 logic. Then extend the helper, the schema reference, the loop's `## Event log` section and the `workflow-status` reader, in the order the lint forces |
| 3 | `03-verify.md` | Sequential | README. Then lint 0, SC-6 additivity, the mutant demo on a temp copy, the eval green runs and the smoke gate, SC-7 against PR #14, and the final criteria table |

## Dependencies Graph

```
1.1 (lint test side) ──┐
                       ├──► 2.1 (lint logic) ──► 2.2 (helper) ──► 2.3 (reference) ──► 2.4 (agentic-backlog) ──► 2.5 (workflow-status)
1.2 (eval + red runs) ─┘                                                                                          │
                                                                                                                  ▼
                                                          3.1 (README) ──► 3.2 (lint, SC-6, mutants) ──► 3.3 (evals) ──► 3.4 (SC-7, criteria)
```

- 1.1 and 1.2 are independent of each other. Both MUST finish before 2.1.
- 2.1 → 2.2 → 2.3 → 2.4 is forced by check 9. The order also gives each step an exact problem set (table below):
  - 2.2 before 2.3: the reference rows need the helper rows to compare equal.
  - 2.3 before 2.4: an `` `event: decision` `` marker written before the reference row exists is an "unknown type" finding.
- 2.5 depends on 2.3, because step 6 reads the status-carrying types from the reference table. It also depends on Phase 1: the red run of 1.2 MUST already be recorded.
- 3.1 describes what 2.2–2.5 delivered. 3.2–3.4 depend on everything.

## Conventions

- **Repository.** A Claude Code plugin made of markdown (`skills/*/SKILL.md`, `agents/*.md`, `references/`, `templates/`, `README.md`), plus stdlib helpers in `scripts/`. There is no build. All content is in English. Never name another repository in any file, commit text or evidence; say "a test project".
- **Never commit, push or change branches.** The invoking loop commits.
- **Do not touch:**
  - `CLAUDE.md`;
  - `.claude-plugin/plugin.json` (no version bump; the lint summary keeps reading `plugin version 1.4.1`);
  - `agentic-backlog.yaml`, `agents/`, `templates/`;
  - every existing eval file except the one new grader file `evals/workflow-status-reads-event-log/graders/no-open-needs-human.md`;
  - `docs/` and `evals/results/` (never committed).
- **`scripts/lint_plugin.py` is INSERT-ONLY.**
  - No existing line is removed or modified. Every change is a whole new line inserted between existing lines. Verify with `git diff --numstat main -- scripts/lint_plugin.py`: the deleted column MUST be `0`.
  - Lines 1–30 (the module docstring, including its check list) MUST NOT be touched. PR #14 inserts after line 24.
  - Inserts go only inside the event-log block: the constants after `# --- Event-log contract`, `_parse_event_reference`, `_event_log_compare`, `_selftest_compare`, `_selftest_helper`, and the docstring of `check_event_log_contract`. `main()` and every other check are untouched.
  - An insert never turns an existing `if`/`elif` chain into a different chain. New conditions are new `if` statements, or new `elif` lines placed between two existing branches of the same chain.
- **`skills/agentic-backlog/SKILL.md`:** edit only its `## Event log` section (from the `## Event log` heading to the line before `## Tick start — reconciliation and preconditions`). Do not touch the `Loop-managed fields per item:` line or the inflight `"stage":` line (check 9 reads both). Add no `"stage":` line anywhere: check 9 takes the first one in the file.
- **`skills/workflow-status/SKILL.md`:** only the two insertions of spec §4.1 F: step 6 of `## Reading the event log`, and a new last bullet of `### 2. Needs human attention`. Do not touch the step-1 bullets of `## What you read`, the **Blocked** bullet, `### 7. Recent activity` or the `## Workflow Status Result` template.
- **`README.md`:** only the two edits of spec §8.3. Do not edit the `**Report sections:**` line or the `- **Lint:**` bullet (open PR #14 edits both single lines).
- **Python.** Run Python only as `python3 -I -B ...`. The one exception is the gate command `python3 -I scripts/lint_plugin.py`, which runs a script file (a main script is never cached). The helper stays stdlib-only and Python ≥ 3.8 compatible:
  - typing aliases from `typing`, no `X | Y` at runtime, no `match`, no `str.removeprefix`/`removesuffix`, no `argparse.BooleanOptionalAction`;
  - check with `ast.parse(..., feature_version=(3, 8))`.
- **Lint isolation.** The lint never imports a helper. It runs the helper through `_run_helper` (`subprocess`). Every file a self-test writes lives under a `tempfile.TemporaryDirectory()`. A lint run leaves `git status --porcelain` unchanged and never creates `scripts/__pycache__/`.
- **Scratch files** go under `${CLAUDE_JOB_DIR:-$HOME/.cache}/tmp/decision-events/` (the session scratch directory; never `/tmp`) (create it with `mkdir -p`). Never use `/tmp` and never use a bare `mktemp -d`. Use `mktemp -d ${CLAUDE_JOB_DIR:-$HOME/.cache}/tmp/decision-events/XXXX`.
- **Problem-count trajectory of check 9.** All other checks stay at 0 problems throughout.

  | After step | `event-log contract:` problems | Which |
  |------------|-------------------------------|-------|
  | (start) | 0 | — |
  | 1.1 | 13 | `self-test H16`…`H23` (8: the helper lacks the types and `--clip`); `self-test L0-baseline`, `Le1`, `Le2`, `Le3`, `Le4` (5: the parser lacks the `source`/`reason` tokens and the new checks). `Le5` passes (see Step 1.1) |
  | 1.2 | 13 | unchanged (eval files add none) |
  | 2.1 | 10 | `no '- **Sources:**' line`, `no '- **Reasons:**' line` (reference); `self-test H16`…`H23` (8) |
  | 2.2 | 3 | the two vocabulary lines; `types differ: only in helper [decision, needs-human]; only in reference []` |
  | 2.3 | 12 | `type 'decision' has no …` and `type 'needs-human' has no 'event: needs-human' marker in '## Event log'` (2); `source '<v>' not named in '## Event log'` × 4 and `reason '<v>' not named in '## Event log'` × 6 (10; `self-decided` is counted in both vocabularies) |
  | 2.4 and later | 0 | — |

  The lint exits 1 **by design** from Step 1.1 to Step 2.3. A step passes when the lint prints **exactly the problem set its Done-when names**, not when it exits 0. Nobody (implementer, test pass, review fixes) edits a skill, the reference, the helper or check 9 to change that count outside the step that owns the change. If the printed set differs from the table, first record the actual lines in `red-green.md`. Then reconcile the difference against spec §8.1 before you continue. Never edit a self-test to make the count match.
- **Anchors.** Edits to existing files are anchored on quoted text, never on line numbers. Line numbers in this plan are orientation only, read on `main` at `e83a64f`. Do not renumber existing numbered lists. Emission points 1–12 keep their numbers; 13 and 14 are appended. Workflow-status steps 1–5 keep theirs; 6 is appended.
- **Exact strings** (verbatim wherever a step uses them):
  - Sources: `advisor-reviewed`, `self-decided`, `from-input`, `from-evidence` (this order).
  - Reasons: `assumption`, `deviation`, `self-decided`, `known-issue`, `inline-roles`, `manual-step` (this order).
  - Reference vocabulary lines: ``- **Sources:** `advisor-reviewed`, `self-decided`, `from-input`, `from-evidence` `` and ``- **Reasons:** `assumption`, `deviation`, `self-decided`, `known-issue`, `inline-roles`, `manual-step` ``.
  - Reference rows: ``| `decision` | stage, null | source | no |`` and ``| `needs-human` | null | reason | no |``.
  - Markers: `` `event: decision` `` and `` `event: needs-human` ``.
  - Lint messages (after the prefix `event-log contract: `): `statuses overlap <vocab>: [<values>]`, `source '<v>' not named in '## Event log'`, `reason '<v>' not named in '## Event log'`.
  - Reader line: `needs-human event open: <item> — <reason> — <summary> (<ts>)`. The dashes are U+2014 EM DASH. The phrase `needs-human event open` is fixed English.
  - Reader skip line (GitHub source without `gh`): `open needs-human events: not checked`.
  - Reader PARTIAL error: `event log needs-human events not fully read`.
  - Report line written by the loop: `Unit merged: <PR url>`.
- **Eval case format** (same as `evals/workflow-status-reads-event-log/`):
  - `prompt.md`: frontmatter `description`, `expected_outcome`, `tags`, `runs`, `max_turns`, `timeout_seconds`, `allowed_tools`; the body is the prompt.
  - `graders/*.md`: frontmatter `type: regex`, `pattern`, `flags: i`, and optional `match: not_contains`; the body is a one-line description.
  - `case.yaml`: `schema_version: "1.1"`, `name`, `context.scaffold_script: fixture.sh`.
  - `fixture.sh`: mode 755, `set -euo pipefail`; it builds a git repository in the empty workspace.
- **Eval rules.**
  - Smoke cases are Bash-free and have no Write/Edit in `allowed_tools`; `runs: 1`; ≤ ~$0.30 per run; deterministic graders only.
  - The new case's `allowed_tools` is `[Read, Glob, Grep, Skill]`, the same as the existing case.
  - The new case has no `plugin-version` grader, and the existing case's `plugin-version.md` is not changed (check 11 needs at least one such grader and it exists).
- **Grader rules learned in this repository.**
  - Patterns are row-confined: use `[ \t]` and `[^\n]`, never `\s`, `[\s\S]` or `.` with dotall. No `^`/`$` with a multiline flag; the grader takes only `flags: i`. Start at a line start with `(?:^|\n)`.
  - No bare-digit keys: never key on a `ts`, a count or a PR number. `30 days` is a summary phrase, not a count, and it is unique to one fixture line.
  - Prompt leak check: no prompt text, `description` or `expected_outcome` may contain `needs-human`, `open`, `event` or `jsonl` (case-insensitive).
  - Every pattern is checked offline with Python `re` and Node `RegExp` against positive and negative samples before the red run.
  - A grader that fails because the skill's output is wrong is never loosened; the skill text is strengthened instead. The one exception: the final message visibly contains the expected row and the grader still fails. Then the pattern is the defect. Fix it with equal strictness and record the old and new pattern in the evidence file.
- **Verification is the lint plus the commands and eval runs named in a step's Done-when.** No test files are created. The per-step test pass runs only `python3 -I scripts/lint_plugin.py` and the `python3 -I -B` commands a Done-when names. It MUST NOT run evals (they cost money) unless the step's Done-when names the run.
- **Eval commands.** The orchestrator runs them; they cost money.
  - One case: `claude plugin eval . --case <case> --ablation none --runs 1 --trust-plugin --no-publish --scaffold`. Append `--keep-temp` to keep the trace, and use `--runs 3` for stability.
  - Smoke gate: `claude plugin eval . --tag smoke --ablation none --runs 1 --trust-plugin --no-publish --scaffold --threshold 1`.
  - If the executing session has no Bash or no `claude` CLI, record each run as `not run — <reason>` in the evidence file and report it as a known issue. Never record a run that did not happen.
- **Evidence file.** `specs/decision-events/red-green.md` is created in Step 1.1. Every red and green observation goes into it: the command, the date, the result per grader (or the lint problem lines), and the cost when the report shows it. It is the persisted proof for SC-1…SC-7. It goes into the PR with the spec and the plan.
- **Expected eval spend:**
  - red: new case + existing case ≈ $0.60;
  - green: new case × 3 + existing case × 1 ≈ $1.20;
  - smoke gate (13 smoke cases with the new one) ≈ $3.90.

## Delivery Checklist

- [ ] All steps completed and verified against their Done-when criteria
- [ ] No compiler/interpreter errors: `python3 -I -B -c "import ast; [ast.parse(open(p).read(), feature_version=(3, 8)) for p in ('scripts/lint_plugin.py', 'scripts/agentic_events.py')]"` exits 0
- [ ] All exported symbols have doc comments:
  - `clip()` has a docstring with its Defensive contract;
  - the helper module docstring shows `[--clip]` in the usage line;
  - the `expand()` and `schema()` docstrings mention the source and reason tokens;
  - every inserted lint function block carries an inserted docstring or comment line.
- [ ] No internal types leaked through public API:
  - the helper's interfaces are still `append` (plus the optional `--clip`) and `schema`;
  - `schema` prints exactly the keys `types`, `statuses`, `stages`;
  - exit codes 0/2/3/4 and every existing rejection reason string are unchanged;
  - the event line keeps exactly the 8 keys;
  - the `## Workflow Status Result` and `## Agentic Backlog Tick Result` templates are byte-identical to `main`.
- [ ] Code follows project conventions defined above
- [ ] `python3 -I scripts/lint_plugin.py` exits 0 and prints `lint_plugin: 0 problem(s); plugin version 1.4.1`
- [ ] A lint run leaves `git status --porcelain` unchanged, and `test ! -e scripts/__pycache__` succeeds
- [ ] `git diff --numstat main -- scripts/lint_plugin.py` shows `0` in the deleted column (SC-6), and `git diff main -- scripts/lint_plugin.py | grep -n '^@@' ` shows no hunk that starts at a line ≤ 30
- [ ] `grep -nE "import agentic_events|from agentic_events|importlib|runpy" scripts/lint_plugin.py` prints nothing
- [ ] `git diff --stat main -- CLAUDE.md .claude-plugin/plugin.json agentic-backlog.yaml agents/ templates/` is empty. Under `evals/`, the only tracked change is the new file `evals/workflow-status-reads-event-log/graders/no-open-needs-human.md`; the new case directory is untracked
- [ ] `git diff main -- skills/agentic-backlog/SKILL.md` has hunks only inside the `## Event log` section; `git diff main -- skills/workflow-status/SKILL.md` adds lines only (0 deletions) in the two places of spec §4.1 F
- [ ] `specs/decision-events/red-green.md` records:
  - lint red: 13 problems after 1.1;
  - the per-step lint sets of 2.1–2.3, and lint green;
  - SC-6 and the mutant demo;
  - the eval red runs (new case: `open-needs-human-listed` failed and both negatives passed; existing case: `no-open-needs-human` passed);
  - the green runs (new case 3/3, existing case 1/1), the smoke gate, SC-7, and the criteria table SC-1…SC-8
- [ ] `grep -ciE 'needs-human|open|event|jsonl' evals/workflow-status-lists-open-needs-human/prompt.md` prints `0`
- [ ] `grep -c '`event: ' skills/agentic-backlog/SKILL.md` prints `14`, and every marker sits in the `## Event log` section (check 9 enforces both)
- [ ] README: `grep -n 'one of 14 types' README.md` matches once, and `grep -n '^\*\*Open needs-human events:\*\*' README.md` matches once. The `**Report sections:**` line and the `- **Lint:**` bullet are byte-identical to `main`
- [ ] No other repository is named in any changed or new file
