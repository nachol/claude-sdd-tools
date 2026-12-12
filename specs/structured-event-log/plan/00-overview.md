# Implementation Plan — Structured event log for the backlog loop

Spec: `specs/structured-event-log/spec.md` (read §3.2 type table, §3.3 error model, §3.4 primary API, §4.1 flows A–D and §8.1 before any step). Backlog item: `P141-events`.

The plugin is markdown plus two stdlib Python scripts. In this plan, lint check 9 (with its inline self-tests) and the eval case `workflow-status-reads-event-log` are **spec deliverables** (spec §3.1). The README and CLAUDE.md edits are too (spec §8.3). They are planned as ordinary steps, not as a test phase or a documentation phase. The acceptance tests (check 9, the eval case) must be **observed failing before** the helper, the reference and the skills exist or change (red), then passing after (green).

## Execution Order

```
Phase 1 — RED (sequential)                 Phase 2 — GREEN (sequential)               Phase 3 — VERIFY (sequential)
┌───────────────────────────────────┐      ┌───────────────────────────────────┐      ┌────────────────────────────────┐
│ 1.1 lint check 9 + self-tests     │      │ 2.1 scripts/agentic_events.py     │      │ 3.1 README + CLAUDE.md         │
│     → lint 3 problems (red)       │ ───► │ 2.2 references/event-log.md       │ ───► │ 3.2 lint 0 + mutant demo on a  │
│ 1.2 eval workflow-status-reads-   │      │ 2.3 agentic-backlog: Event log,   │      │     temp copy + clean tree     │
│     event-log → red run           │      │     tick id, Fallbacks used       │      │ 3.3 new case --runs 3, smoke   │
│                                   │      │ 2.4 workflow-status reader        │      │     gate, evidence             │
└───────────────────────────────────┘      └───────────────────────────────────┘      └────────────────────────────────┘
```

Phase 1 MUST be complete (both red observations recorded) before `scripts/agentic_events.py` or `references/event-log.md` is created and before any file under `skills/` changes. The eval runs against the working tree (`claude plugin eval .`), so changing `skills/workflow-status/SKILL.md` first would destroy the red evidence.

## Phases

| Phase | File | Type | Description |
|-------|------|------|-------------|
| 1 | `01-red.md` | Sequential | Add lint check 9 with its inline self-tests and the smoke eval case; observe both failing on the unmodified tree; record the evidence |
| 2 | `02-green.md` | Sequential | Write the helper, the schema reference, the loop's `## Event log` section (tick id, Fallbacks used), and the `workflow-status` reader |
| 3 | `03-verify.md` | Sequential | README and CLAUDE.md; lint exits 0, mutant demo on a temp copy, clean tree; the new case passes 3/3; the smoke gate passes |

## Dependencies Graph

```
1.1 (check 9) ──┐
                ├──► 2.1 (helper) ──► 2.2 (reference) ──► 2.3 (agentic-backlog) ──► 2.4 (workflow-status) ──► 3.1 (docs) ──► 3.2 (lint + mutants) ──► 3.3 (evals)
1.2 (eval)  ────┘        ▲                  ▲                    ▲                          ▲
                         │                  │                    │                          └─ points to references/event-log.md (needs 2.2)
                         │                  │                    └─ ${CLAUDE_PLUGIN_ROOT}/scripts/agentic_events.py and
                         │                  │                       references/event-log.md must exist (lint check 4), so 2.1 and 2.2 go first
                         │                  └─ the reference names ${CLAUDE_PLUGIN_ROOT}/scripts/agentic_events.py (lint check 4)
                         └─ check 9 runs the helper's `schema` and self-tests once the file exists
```

- 1.1 and 1.2 are independent of each other. 1.2 needs no lint change; it is listed second to keep eval spend visible.
- 2.1 → 2.2 → 2.3 is forced by lint check 4 (`${CLAUDE_PLUGIN_ROOT}/<path>` must exist) and by the problem count of check 9 (below).
- 2.4 depends on 2.2 (it points to the reference) and on Phase 1 (the red run of 1.2 must already be recorded).
- 3.1 describes what 2.1–2.4 delivered. 3.2 and 3.3 depend on everything.

## Conventions

- **Repository.** A Claude Code plugin made of markdown (`skills/*/SKILL.md`, `agents/*.md`, `references/`, `templates/`, `README.md`) plus `scripts/lint_plugin.py` and, new, `scripts/agentic_events.py`. No build. All content in English. Never name another project in any file; say "a test project".
- **Do not touch:** `agentic-backlog.yaml` (gate config is human-only; spec §1.1), `.claude-plugin/plugin.json` (not in spec §3.1; the lint summary keeps reading `plugin version 1.4.0`), `agents/`, `templates/`, every existing eval case, and `evals/results/`.
- **Never commit, push or change branches.** The invoking loop commits.
- **Python.** Run Python only as `python3 -I -B ...` (no `__pycache__/` is ever written), except the gate command itself, `python3 -I scripts/lint_plugin.py`, which runs a script file (a main script is never cached). The helper is stdlib-only and MUST run on Python ≥ 3.8: `from __future__ import annotations` for annotations; `typing.Optional/Dict/List/Tuple` in any runtime expression; no `match`, no `X | Y` at runtime, no `str.removesuffix`/`removeprefix`, no `dict |`, no `argparse.BooleanOptionalAction`, no `exit_on_error`. The local interpreter is 3.11, so 3.8 compatibility is verified by `ast.parse(..., feature_version=(3, 8))` plus inspection, not by running 3.8.
- **Lint pattern.** `scripts/lint_plugin.py` uses the standard library only. Every check is one function that calls `report(path, line, msg, root)` and is called from `main()`. Check 9 is **additive**: new imports (`subprocess`, `tempfile`), new constants and functions after `check_docs_sweep_contract`, one docstring list item `9.`, one call `check_event_log_contract(root)` right after `check_docs_sweep_contract(root)` in `main()`. No existing line is removed or changed (`git diff --numstat` shows 0 deleted lines). Every check-9 problem message starts with `event-log contract: `.
- **Lint isolation (spec §1.1, §8.1).** The lint MUST NOT import the helper (no `import agentic_events`, no `importlib`, no `runpy`); it runs it with `subprocess.run([sys.executable, "-I", "-B", str(helper), ...])`. Every file a self-test writes lives under a `tempfile.TemporaryDirectory()`. A lint run leaves `git status --porcelain` unchanged and never creates `scripts/__pycache__/`.
- **Lint root.** Check 9 reads every file from the `root` that `main()` resolves (the optional first CLI argument), including the helper (`root / "scripts/agentic_events.py"`). That is what makes the Phase 3 mutant demo on a temp copy possible.
- **Problem-count trajectory of check 9** (all other checks stay at 0 problems):

  | After step | `event-log contract:` problems | Which |
  |------------|-------------------------------|-------|
  | 1.1 | 3 | reference missing; helper missing; no `## Event log` section |
  | 2.1 | 2 | reference missing; no `## Event log` section |
  | 2.2 | 1 | no `## Event log` section |
  | 2.3 | 0 | — |
  | 2.4 and later | 0 | — |

  The lint exits 1 **by design** from Step 1.1 to Step 2.2. A step passes when the lint prints **exactly the problem set its Done-when names**, not when it exits 0. Nobody (implementer, test pass, review fixes) edits `skills/`, `references/`, the helper or check 9 to change that count outside the step that owns the change.
- **Anchors.** Edits to existing files are anchored on quoted text, never on line numbers. Do not renumber existing numbered lists in `skills/agentic-backlog/SKILL.md` (other sentences refer to "tick-start steps 6–8", "step 5.4", "Step 2 item 5"). Do not change any existing Result field's name, order or enum values. Do not change the `status` enumeration on the "Loop-managed fields per item:" line or the `"stage":` line of the inflight JSON block: check 9 reads both.
- **Exact strings** (verbatim wherever a step uses them):
  - Log path: `.agentic-backlog/events.jsonl`
  - Helper path in skills/references: `${CLAUDE_PLUGIN_ROOT}/scripts/agentic_events.py`
  - Reference path: `${CLAUDE_PLUGIN_ROOT}/references/event-log.md`
  - Skill section heading: `## Event log`
  - Event marker: `` `event: <type>` `` (backticks included; `<type>` is one of the 12 types)
  - Reference vocabulary lines: ``- **Statuses:** `ready`, ...`` and ``- **Stages:** `spec`, ...``
  - Reference table header: `| type | from | to | status_carrying |`
  - Logging failure report line: `event log: <type> not written (<reason>)`; the Fallbacks used entry: `event log`
  - Reader section: `### 7. Recent activity`; absent log: `no event log`; empty log: `no events yet`; malformed lines: `skipped <n> malformed lines`
  - Reader inconsistency: `event log and state disagree: <item> — log says <to> (<ts>), state says <status>; the log may be incomplete` (the dashes are U+2014 EM DASH)
- **Eval case format** (same as the existing cases): `evals/<case>/prompt.md` (frontmatter `description`, `expected_outcome`, `tags`, `runs`, `max_turns`, `timeout_seconds`, `allowed_tools`; body = the prompt), `evals/<case>/graders/*.md` (frontmatter `type: regex`, `pattern`, `flags`; body = one-line description), `evals/<case>/case.yaml` (`schema_version: "1.1"`, `name`, `context.scaffold_script: fixture.sh`), `evals/<case>/fixture.sh` (mode 755, `set -euo pipefail`, builds a git repository in the empty workspace). Format references: `evals/docs-agent-reports-contract-drift/` and `evals/qga-lists-every-contract-claim/`.
- **Eval rules.** Smoke cases: Bash-free, no Write/Edit in `allowed_tools`, `runs: 1`, ≤ ~$0.30 per run, deterministic graders only. The new case invokes a skill, so its `allowed_tools` is `[Read, Glob, Grep, Skill]` — the same set as the existing skill-invoking smoke case `evals/agentic-implement-reports-inline/` (`Skill` is required to run `workflow-status`; no Agent, Bash, Write or Edit).
- **Grader rules learned in this repository.**
  - Row-confined patterns: use `[ \t]` and `[^\n]`, never `\s`, `[\s\S]` or `.` with a dotall flag; no `^`/`$` with a multiline flag (the grader takes only `flags: i`). Use `(?:^|\n)` to start at a line start.
  - No bare-digit keys: never key on a `ts`, a count or a PR number. Key on item ids and summary words.
  - Prompt leak check: no prompt text and no frontmatter `description`/`expected_outcome` may contain `Recent activity`, `event log and state disagree`, `inconsisten`, `event` or `jsonl` (case-insensitive).
  - Red is judged on the real run. Every pattern is checked offline with Python `re` and Node `RegExp` against positive and negative samples before the red run.
  - A grader that fails because the skill's output is wrong is never loosened; the skill text is strengthened instead. The one exception: when the final message visibly contains the expected row and the grader still fails, the pattern is the defect. Fix it with equal strictness and record the old and new pattern in the evidence file.
- **Verification is the lint plus the eval runs named in a step's Done-when — nothing else.** No test files are created. The per-step test pass runs only `python3 -I scripts/lint_plugin.py` (and the `python3 -I -B` commands a Done-when names). It MUST NOT run evals (they cost money) unless the step's Done-when names the run.
- **Eval commands** (the orchestrator runs them; they cost money):
  - One case: `claude plugin eval . --case workflow-status-reads-event-log --ablation none --runs 1 --trust-plugin --no-publish --scaffold` (append `--keep-temp` to keep the trace; `--runs 3` for stability).
  - Smoke gate: `claude plugin eval . --tag smoke --ablation none --runs 1 --trust-plugin --no-publish --scaffold --threshold 1`.
  - If the executing session has no Bash or no `claude` CLI, record each run as `not run — <reason>` in the evidence file and report it as a known issue. Never record a run that did not happen.
- **Evidence file.** Every red and green observation goes into `specs/structured-event-log/red-green.md` (created in Step 1.1): command, date, result per grader (or the lint problem lines), and cost when the report shows it. It is the persisted proof for SC-1…SC-4 and goes into the PR with the spec and plan.
- **Expected eval spend:** red ≈ $0.30, green 3 runs ≈ $0.90, smoke gate (7 smoke cases) ≈ $1.50.

## Delivery Checklist

- [ ] All steps completed and verified against their Done-when criteria
- [ ] No compiler/interpreter errors: `python3 -I -B -c "import ast,sys; [ast.parse(open(p).read(), feature_version=(3, 8)) for p in ('scripts/lint_plugin.py', 'scripts/agentic_events.py')]"` exits 0
- [ ] All exported symbols have doc comments: every new function and constant group in both scripts has a docstring or comment carrying its Defensive contract; the lint module docstring lists check 9; the helper has a module docstring with usage and exit codes
- [ ] No internal types leaked through public API: the helper's only interfaces are the `append` and `schema` subcommands, exit codes 0/2/3/4 and the stderr reasons of spec §3.3; the event line has exactly the 8 keys of spec §3.2; the `## Workflow Status Result` and `## Agentic Backlog Tick Result` blocks keep every field name, order and enum value (only the `Fallbacks used` placeholder text gains `event log`)
- [ ] Code follows project conventions defined above
- [ ] `python3 -I scripts/lint_plugin.py` exits 0 and prints `lint_plugin: 0 problem(s); plugin version 1.4.0`
- [ ] A lint run leaves `git status --porcelain` unchanged and `test ! -e scripts/__pycache__` succeeds
- [ ] `grep -nE "import agentic_events|from agentic_events|importlib|runpy" scripts/lint_plugin.py` prints nothing
- [ ] `git diff --numstat -- scripts/lint_plugin.py` shows `0` in the deleted column
- [ ] `git diff --stat -- agentic-backlog.yaml .claude-plugin/plugin.json agents/ templates/` is empty, and no existing eval case changed (`git diff --stat -- evals/` is empty; the new case is untracked)
- [ ] `specs/structured-event-log/red-green.md` records: lint red (3 `event-log contract:` problems) and green (0); the mutant demo (each mutant's expected problem lines); the eval red run (both graders failing, plus the §2.3 probe: whether Glob/Grep/Read saw `.agentic-backlog/`); 3/3 green runs; the smoke gate pass
- [ ] `grep -ciE 'recent activity|event log and state disagree|inconsisten|event|jsonl' evals/workflow-status-reads-event-log/prompt.md` prints `0`
- [ ] `grep -c '`event: ' skills/agentic-backlog/SKILL.md` prints at least `12`, and every marker sits in the `## Event log` section (check 9 enforces both)
- [ ] README: `grep -n "event-log.md" README.md` matches the structure tree; `grep -n "agentic_events.py" README.md` matches the tree; `grep -n "Recent activity" README.md` matches the workflow-status section; `grep -n "3.8" README.md` matches "Requirements for the loop"; the Testing lint bullet names the event-log contract. CLAUDE.md: the lint bullet names the event-log contract
- [ ] No other project is named in any changed or new file
