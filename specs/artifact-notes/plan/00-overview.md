# Implementation Plan — Artifact notes are not failures in gate step 3

Spec: `specs/artifact-notes/spec.md`. Read it in full before any step, especially §1.1 (constraints), §3.2 (Result block), §3.4 (pins P-Q1–P-Q4, P-S1, P-B1, P-B2, P-R1), §3.6 (lint rules and messages), §4.1 F-1–F-6 and §4.2 (edge cases).

**This change loosens what fails.** Some findings that fail a unit today become artifact notes that do not fail it. The request is backlog item P150-text-gate-1 (`.agentic-backlog/inputs/P150-text-gate-1.md`). The loosening is limited to the bookkeeping classes of spec §4.1 F-1. Every step keeps it there.

The plugin is markdown plus stdlib Python. The lint check, the new eval cases, the README and the CLAUDE.md edits are **spec deliverables** (spec §3.1, §8.3). They are planned as ordinary steps, not as a test phase or a documentation phase. The lint check comes first and is red by design until the content steps land.

## Execution Order

```
Phase 1 (sequential)          Phase 2 (parallel)                      Phase 4 (sequential)
┌───────────────────────┐     ┌───────────────────────────────────┐   ┌──────────────────────────┐
│ Lint: artifact-notes  │     │ A  agents/quality-gate-agent.md   │   │ README.md                │
│ contract check +      │ ──► │ B  references/contract-sweep.md   │──►│ CLAUDE.md                │
│ in-lint self-test     │     │ C  skills/agentic-backlog/SKILL.md│   │ (lint exits 0 here)      │
│ (red by design)       │     └───────────────────────────────────┘   └──────────────────────────┘
└───────────────────────┘                                                        ▲
                              Phase 3 (parallel, independent of 1–2)             │
                              ┌───────────────────────────────────┐              │
                              │ D  evals/qga-artifact-notes-pass/ │ ─────────────┘
                              │ E  evals/qga-artifact-notes-fail/ │
                              └───────────────────────────────────┘
```

## Phases

| Phase | File | Type | Description |
|-------|------|------|-------------|
| 1 | `01-lint-check.md` | Sequential | Add the artifact-notes contract check, its pure core, its reader and its in-lint self-test to `scripts/lint_plugin.py`, called from `main()`. Red by design: it reports the pins that Phase 2 and Phase 4 add |
| 2 | `02-reviewer-and-loop.md` | Parallel | Task A: the reviewer's `## Artifact notes` section, check 1 and check 4 exceptions, Result item and rules. Task B: the contract-sweep exception sentence. Task C: the gate step 3 copy rule and the PR-body bullet |
| 3 | `03-eval-cases.md` | Parallel | Task D: smoke case `qga-artifact-notes-pass`. Task E: smoke case `qga-artifact-notes-fail`. Independent of Phases 1 and 2 |
| 4 | `04-docs-and-close.md` | Sequential | README (reviewer section, gate step 3 bullet, lint bullet) and CLAUDE.md (lint bullet). Closing Done-when: lint exits 0, existing qga cases untouched, skill edits local |

## Dependencies Graph

```
Phase 1 (lint check) ──► Task A ─┐
                     ├─► Task B ─┼──► Phase 4 (README, CLAUDE.md, close)
                     └─► Task C ─┘          ▲
Task D (pass case) ─────────────────────────┤
Task E (fail case) ─────────────────────────┘
```

- Phase 1 runs first so that the lint is observed red before the content lands (each pin missing → one finding).
- Tasks A, B and C edit different files and do not read each other's output. Each one clears the lint findings against its own file.
- Tasks D and E depend on nothing in this repository except the existing case `evals/qga-lists-every-contract-claim/` as a model (read only). They may run at any time before Phase 4.
- Phase 4 describes what Phases 1–3 delivered, and the README edit clears the last pin (P-R1). After it the lint exits 0.

## Failure-mode coverage

Every declared failure mode of the lint check has a test from the start, and every edge case has a test or is marked inspection-only below. "Written acceptance" keeps the spec's meaning (D-5: only what checks 1–2 accept today), so inspection-only rows are not called written acceptance. Fix passes MAY add eval cases or graders, sharpen grader patterns, or add self-test mutants; nothing here caps them.

| Spec item | Covered by |
|-----------|-----------|
| §3.6 heading `## Artifact notes` missing | Self-test mutant `heading` (Phase 1) |
| §3.6 P-Q1, P-Q2, P-Q3, P-Q4 missing | Self-test mutant per pin (Phase 1) |
| §3.6 Result item order | Self-test mutant `order` (notes line moved after the fix-list line) (Phase 1) |
| §3.6 P-S1 missing | Self-test mutant `P-S1` (Phase 1) |
| §3.6 P-B1 missing, or present outside gate step 3 | Self-test mutants `P-B1 removed` and `P-B1 moved` (Phase 1) |
| §3.6 P-B2 missing, or present off the `**Needs human attention:**` line | Self-test mutants `P-B2 removed` and `P-B2 moved` (Phase 1) |
| §3.6 P-R1 missing | Self-test mutant `P-R1` (Phase 1) |
| §3.6 `cannot read <path>` (EC-10) | Self-test case `read` on an absent path inside a temporary directory (Phase 1) |
| §3.6 `self-test: <which pin> not detected` | Self-test meta case: the mutant runner with a stub findings function that returns `[]` must report every mutant label (Phase 1) |
| EC-9 pin missing or out of order → exit 1 | Self-test mutants above; Phase 1 Done-when (lint red); Phase 4 mutant demo |
| SC-1 (notes listed, PASS when only notes) | Eval `qga-artifact-notes-pass` |
| SC-2, EC-2 (shipped contradiction FAILs, never a note) | Eval `qga-artifact-notes-fail` (check-4 FAIL row for the contradicted file name); existing `qga-catches-weakened-test` (untested failure path, weakened verifier), unchanged |
| EC-1 (bookkeeping mismatch caused by a missing shipped item → FAIL) | Eval `qga-artifact-notes-fail`: the missing grader FAILs and is not listed as a note |
| EC-4 (unjustified changed file → scope creep FAIL) | Eval `qga-artifact-notes-fail`: check-1 FAIL row for the unjustified file |
| EC-5 (notes and FAIL together) | Eval `qga-artifact-notes-fail`: `Overall: FAIL` and the seeded step-number note listed |
| EC-3 (`unverifiable` is never a note) | Inspection only (no test): the agent text of Task A (check 4 exception and `## Artifact notes` section) states it |
| EC-6 (no notes → `none`) | Inspection only (no test): the Result template and Output rules of Task A state it |
| EC-7 (Result without `Artifact notes` → no notes) | Inspection only (no test): the step-3 sentence of Task C states it |
| EC-8 (matching bookkeeping claim → `match` row, no note) | Inspection only (no test): Task A keeps the claims table exhaustive and defines notes only for `mismatch`/`missing`; the existing `qga-lists-every-contract-claim` match-row graders guard exhaustiveness, unchanged |
| NFR-1 (smoke cost) | Inspection of the new cases' `prompt.md` frontmatter (Tasks D, E); maintainer's eval run |
| NFR-2 (lint determinism) | Phase 4 Done-when: two lint runs give the same output |

## Conventions

- **Repository.** A Claude Code plugin made of markdown (`skills/*/SKILL.md`, `agents/*.md`, `references/`, `templates/`, `README.md`) plus stdlib helpers and the lint in `scripts/`. There is no build. All content is in English. Never name another repository in any file; say "a test project".
- **Never commit, push or change branches.** The invoking loop commits.
- **Paths.** Never write an absolute path from this machine into any file; write `<repo>` for the repository root.
- **Python.** Run Python as `python3 -I -B ...`. The lint is run as `python3 -I -B scripts/lint_plugin.py` from `<repo>`. Keep `scripts/lint_plugin.py` stdlib-only and consistent with its style (`from __future__ import annotations`; `typing` aliases `List`, `Optional`, `Tuple`, `Dict`).
- **Lint check style.** Follow `check_backlog_archive_contract`: module-level constants with a prefix (`AN_` here), a `check_<name>_contract(root)` function whose docstring has Validates / Fails with / Invariants, findings through `report(path, line, msg, root)`, the call added in `main()` after the existing checks. Pins are matched against the raw file text (substring), as `check_backlog_archive_contract` does. The new check carries **no number** in any pinned text, docstring list entry or Done-when; other unmerged branches add lint checks and renumbering is expected at merge time.
- **Pins.** The pinned strings are the spec's P-Q1–P-Q4, P-S1, P-B1, P-B2 and P-R1 (§3.4). Each is quoted once, as a Python constant, in Phase 1. In the spec, P-B1 is written inside a code span, so its backticks appear escaped there (`` \` ``); the shipped string has plain backticks around `Artifact notes`. Markdown files that carry a pin must carry the exact string: no line break, bold marker, backtick or changed punctuation inside it.
- **`skills/agentic-backlog/SKILL.md`.** Edit only gate step 3 (from the line starting `` 3. **`quality-gate-agent`.** `` up to, not including, the line starting `4. **PR CI.**`) and the `**Needs human attention:**` bullet of `## Push and PR`. Other unmerged branches edit the same file.
- **Existing eval cases.** `evals/qga-catches-weakened-test/` and `evals/qga-lists-every-contract-claim/` are read-only for this unit.
- **Eval cases.** Layout as in `evals/qga-lists-every-contract-claim/`: `prompt.md` (frontmatter `description`, `expected_outcome`, `tags: [smoke, gate]`, `runs: 1`, `max_turns`, `timeout_seconds`, `allowed_tools: [Read, Glob, Grep, Agent]`), `case.yaml` (`schema_version: "1.1"`, `name`, `context.scaffold_script: fixture.sh`), `fixture.sh` (writes `branch.diff` and `branch.log`, because Bash is not granted), `graders/*.md` (frontmatter, `---`, one-line description). Graders that read the text after `Artifact notes:` stop at `Failures for fix pass` with a tempered lookahead, `(?:(?!Failures for fix pass)[\s\S])*?`, so a fix-list entry can never satisfy them. They start at the list item, `-\s*\**Artifact notes:`, so an earlier mention of "artifact notes:" (for example in a check-row evidence cell) cannot start the scan (review fix, see `specs/artifact-notes/red-green.md`). Negative graders use `match: not_contains` (existing usage: `evals/backlog-archive-no-state/graders/nothing-proposed.md`).
- **Scratch files** go under `${CLAUDE_JOB_DIR:-$HOME/.cache}/tmp/artifact-notes/` (create it with `mkdir -p`; make sub-directories with `mktemp -d "${CLAUDE_JOB_DIR:-$HOME/.cache}/tmp/artifact-notes/XXXX"`). Never use `/tmp`.
- **Evals cost money.** Live eval runs are done by the maintainer: `claude plugin eval . --tag smoke --ablation none --runs 1 --trust-plugin --no-publish --scaffold`. Local Done-when items are file and structure checks, fixture runs in scratch, and grader regexes checked against hand-written Result samples.
- **No version bump** in `.claude-plugin/plugin.json` in this unit.
- **Never commit** `docs/` or `evals/results/`.

## Delivery Checklist

- [ ] All steps completed and verified against their Done-when criteria
- [ ] No compiler/interpreter errors (`python3 -I -B scripts/lint_plugin.py` runs and exits 0)
- [ ] All exported symbols have doc comments (every new lint function has a Validates / Fails with / Invariants docstring)
- [ ] No internal types leaked through public API (the new lint helpers are underscore-private; the Result block keeps its tokens)
- [ ] Code follows project conventions defined above
- [ ] `evals/qga-catches-weakened-test/` and `evals/qga-lists-every-contract-claim/` unchanged
- [ ] Edits to `skills/agentic-backlog/SKILL.md` lie within gate step 3 and the `**Needs human attention:**` bullet
- [ ] The maintainer has run the smoke evals (`--runs 1`) and the new cases pass their graders; fix passes may add eval cases or graders
