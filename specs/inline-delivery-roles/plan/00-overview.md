# Implementation Plan — Inline delivery roles

Spec: `specs/inline-delivery-roles/spec.md`. Backlog item: `P141-inline`.

The plugin is markdown. Its "code" is the text contract of skills, references and Result blocks; its tests are the deterministic lint (`scripts/lint_plugin.py`) and the eval cases in `evals/`. In this plan the lint check and the eval cases are **spec deliverables** (spec §3.1). They are planned as ordinary steps and must be **observed failing before** the skills change (red), then passing after (green).

## Execution Order

```
Phase 1 — RED (sequential)                 Phase 2 — GREEN (sequential)           Phase 3 — VERIFY
┌──────────────────────────────┐           ┌──────────────────────────────┐       ┌───────────────────────┐
│ 1.1 lint check → lint FAILS  │           │ 2.1 references/inline-roles  │       │ 3.1 lint exit 0,      │
│ 1.2 smoke eval: inline → RED │  ──────►  │ 2.2 agentic-implement        │ ────► │     evals 3/3 green,  │
│ 1.3 smoke eval: delegated →  │           │ 2.3 agentic-odd-deliver      │       │     needs-write after │
│     RED                      │           │ 2.4 agentic-backlog          │       │     run, smoke gate   │
│ 1.4 needs-write eval → RED   │           │ 2.5 README                   │       └───────────────────────┘
└──────────────────────────────┘           └──────────────────────────────┘
```

Phase 1 MUST be complete (every red observation recorded) before any file under `skills/` or `references/` is changed. The evals run against the working tree (`claude plugin eval .`), so changing a skill first would destroy the red evidence.

## Phases

| Phase | File | Type | Description |
|-------|------|------|-------------|
| 1 | `01-red.md` | Sequential | Add the lint check and the three eval cases; observe each failing on the unmodified skills; record the evidence |
| 2 | `02-green.md` | Sequential | Write the shared reference, change both delivery skills and the backlog loop, update the README |
| 3 | `03-verify.md` | Sequential | Lint exits 0; both smoke cases pass 3/3; the needs-write case passes in one manual run; the smoke gate passes |

## Dependencies Graph

```
1.1 (lint check) ─┐
1.2 (eval inline) ├──► 2.1 (reference) ──► 2.2 (agentic-implement) ──► 2.3 (agentic-odd-deliver) ──► 2.4 (agentic-backlog) ──► 2.5 (README) ──► 3.1 (verify)
1.3 (eval deleg.) │         ▲
1.4 (needs-write) ┘         └── 2.2 and 2.3 point to the reference; the existing ${CLAUDE_PLUGIN_ROOT} lint check fails on a dangling pointer, so 2.1 goes first
```

- 1.2, 1.3 and 1.4 are independent of each other and of 1.1. They are listed in order to keep runs sequential and the cost visible.
- 2.2 and 2.3 are independent of each other but both depend on 2.1.
- 2.4 depends only on Phase 1. It comes after 2.3 so the lint goes to exit 0 at the end of 2.4 and stays there.
- 2.5 links `references/inline-roles.md` (needs 2.1) and describes the contract written in 2.2–2.4.
- 3.1 depends on everything.

## Conventions

- **Repository.** A Claude Code plugin made of markdown: `skills/*/SKILL.md`, `agents/*.md`, `references/`, `templates/`, `README.md`. No application code, no build. All content in English. Never name another project in repository content; say "a test project".
- **Do not touch:** `agentic-backlog.yaml` (gate config is human-only), `.claude-plugin/plugin.json` (the version bump belongs to backlog item `P141-version`), the interactive skills (`skills/odd-deliver/SKILL.md`, `skills/spec-implement/SKILL.md`), the agent files, and `evals/results/`.
- **Never commit, push or change branches.** The invoking loop commits.
- **Lint pattern.** `scripts/lint_plugin.py` uses the standard library only; every check is one function that calls `report(path, line, msg, root)` and is called from `main()`. The new check is **additive**: no existing check, constant or message is removed or relaxed.
- **Normalization (lint).** Every contract string is matched after: removing backticks and `*`, replacing `\|` with `|`, collapsing all whitespace runs (including newlines) to one space, stripping the ends. Never match on the bare word "Execution" (`## Execution Model` already exists).
- **Anchors.** Edits to existing files are anchored on quoted text, not on line numbers. Do not renumber existing numbered lists in `skills/agentic-backlog/SKILL.md`: other sentences refer to "tick-start steps 6–8", "step 5.2", "step 2.2".
- **Exact strings.** These strings MUST appear verbatim (after normalization) wherever a step says so:
  - Result line: `- **Execution:** delegated | inline`
  - Canonical not-a-deviation sentence: `Inline execution alone is not a deviation: it never by itself produces COMPLETE_WITH_DEVIATIONS, an escalation, or a deviation entry.`
  - Loop stop reason: `agent tool unavailable — the loop cannot launch quality-gate-agent` (the dash is U+2014 EM DASH)
  - Loop default: `absent means delegated` (written in the skill as ``absent means `delegated` ``)
  - Role switch line: `Inline role: <role> — following agents/<agent>.md`
- **Eval case format.** `evals/<case>/prompt.md` (frontmatter `description`, `expected_outcome`, `tags`, `runs`, `max_turns`, `timeout_seconds`, `allowed_tools`, `disallowed_tools`; body = the prompt), `evals/<case>/graders/*.md` (frontmatter `type: regex` with `pattern`/`flags`, or `type: tool_used` with `tool`/`input_match`/`min`/`max`; body = one-line description), `evals/<case>/case.yaml` (`schema_version: "1.1"`, `name`, `context.scaffold_script: fixture.sh`), `evals/<case>/fixture.sh` (executable, `set -euo pipefail`, builds a git repo in the empty workspace). Use `evals/qga-catches-weakened-test/` as the format reference. Do not use the regex grader's `target` key (no case on this branch uses it).
- **Eval rules.** Smoke cases: Bash-free, no Write/Edit in `allowed_tools`, `runs: 1`, ≤ ~$0.30 per run, deterministic graders only. No prompt text and no frontmatter `description`/`expected_outcome` may contain the words `Execution`, `inline` or `role`. No grader pattern keys on a bare digit: a digit is only matched right after its field label. The needs-write case is tagged `needs-write`, never `smoke`.
- **Grader patterns** follow the existing style (`Overall:\**\s*FAIL\b`): field label, optional `*`, whitespace, value, word boundary. A grader that fails because the skill's output is wrong is never loosened; the skill text is strengthened instead. Exception: when the final message visibly contains the expected line and the grader still fails (engine rejects a construct, quoting such as `"none"`), the pattern is the defect — fix it, keep it equally strict, and record the fix in the evidence file.
- `max_turns` / `timeout_seconds` in the new cases are estimates (no probe settings were persisted). If a run ends on the turn or time limit before the Result block, raise the limit, record it, and re-run; that is not a grader change.
- **The lint is red by design from Step 1.1 to Step 2.3.** It reports 10 → 9 (after 2.1) → 6 (after 2.2) → 3 (after 2.3) → 0 (after 2.4) `inline contract:` problems. A step passes when the lint prints **exactly the problem set its Done-when names** — not when it exits 0. Nobody (implementer, test pass, review fixes) edits `skills/`, `references/` or the lint check to change that count outside the step that owns the change; doing so destroys the red-before-green evidence.
- **Verification is the lint plus the eval runs named in a step's Done-when — nothing else.** No test files are created for this change. The per-step test pass (test-agent or its inline equivalent) runs only `python3 -I scripts/lint_plugin.py`; it MUST NOT run evals (they cost money) unless the step's Done-when names the run.
- **Eval commands.**
  - One case: `claude plugin eval . --case <name> --ablation none --runs 1 --trust-plugin --no-publish --scaffold` (append `--keep-temp` to keep the trace; `--runs 3` for stability).
  - Needs-write case: append `--allow-tools Write Edit`.
  - Smoke gate: `claude plugin eval . --tag smoke --ablation none --runs 1 --trust-plugin --no-publish --scaffold --threshold 1`.
  - Read pass/fail per grader from the eval report. If the executing session has no Bash or no `claude` CLI, the eval runs cannot be made: record each one as "not run — <reason>" in the evidence file and report it as a known issue. Never record a run that did not happen.
- **Evidence file.** Every red and green observation is appended to `specs/inline-delivery-roles/red-green.md` (created in Step 1.1): command, date, result per grader (or lint problem lines), cost when the report shows it. This file is the persisted proof for SC-1…SC-6 and goes into the PR with the spec and plan.
- **Expected eval spend:** red runs ≈ $0.55, green runs ≈ $1.30 (3×$0.12 + 3×$0.24 + $0.19), smoke gate ≈ $0.80. The `~$0.45` cost comment in `agentic-backlog.yaml` becomes stale; it cannot be edited here (gate config is human-only) — mention it in the PR.

## Delivery Checklist

- [ ] All steps completed and verified against their Done-when criteria
- [ ] No compiler/interpreter errors (`python3 -I -B -c "import ast; ast.parse(open('scripts/lint_plugin.py').read())"` exits 0; `-B`/`ast` so no `__pycache__/` is written)
- [ ] All exported symbols have doc comments (every new function and constant group in `scripts/lint_plugin.py` has a docstring or comment; the module docstring lists check 7)
- [ ] No internal types leaked through public API (the Result blocks gain exactly one line each; no other Result field added, renamed or reordered)
- [ ] Code follows project conventions defined above
- [ ] `python3 -I scripts/lint_plugin.py` exits 0 and prints `0 problem(s)`
- [ ] `specs/inline-delivery-roles/red-green.md` records: lint red (10 `inline contract:` problems) and green; `agentic-implement-reports-inline` red and 3/3 green; `agentic-implement-reports-delegated` red (with `implement-agent` launched) and 3/3 green; `agentic-implement-inline-status` one red run and one green run; smoke gate pass
- [ ] `grep -ci "inline" evals/agentic-implement-reports-inline/prompt.md evals/agentic-implement-reports-delegated/prompt.md evals/agentic-implement-inline-status/prompt.md` prints a count of `0` for every file, and the same for `execution` and `role`
- [ ] `grep -n "needs-write" evals/agentic-implement-inline-status/prompt.md` matches and `grep -n "smoke" evals/agentic-implement-inline-status/prompt.md` does not
- [ ] `git diff --stat -- agentic-backlog.yaml .claude-plugin/plugin.json agents/ skills/odd-deliver skills/spec-implement` is empty
- [ ] `git diff --numstat -- scripts/lint_plugin.py` shows `0` in the deleted column (only added lines: new constants, new functions, one docstring list item, one call in `main()`)
- [ ] README: `grep -n "inline-roles.md" README.md` matches the structure tree and the agentic-skills table; `grep -n "agent tool unavailable — the loop cannot launch quality-gate-agent" README.md` matches; the Result-block table rows of `agentic-implement` and `agentic-odd-deliver` mention `Execution`
- [ ] No other project is named in any changed or new file
