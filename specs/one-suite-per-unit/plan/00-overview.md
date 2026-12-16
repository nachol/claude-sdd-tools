# Implementation Plan — One full suite per unit

Spec: `specs/one-suite-per-unit/spec.md`. It is the normative source. Read §1.1 (constraints), §1.3 (glossary), §3.2 (exact strings), §3.4 (every insertion, verbatim), §4.2 (edge cases), §8.1 (critical behaviours) and Appendix A (Decision Log) before any step.

The plugin is markdown plus a stdlib lint. There is no build. In this plan, lint check 13 and the five smoke eval cases (the original two plus three added by fix passes, PD-4) are **spec deliverables** (spec §3.1). They are also the **acceptance tests** of the unit. The README and CLAUDE.md edits are spec deliverables too (spec §8.3). All of them are planned as ordinary steps, not as a test or documentation phase.

The plan runs **red → green → verify**. Every acceptance test is observed failing before the skill change it guards, and passing after it.

## Execution Order

```
Phase 1 — RED (sequential)                 Phase 2 — GREEN (sequential)               Phase 3 — VERIFY (sequential)
┌───────────────────────────────────┐      ┌───────────────────────────────────┐      ┌──────────────────────────────────┐
│ 1.1 lint check 13 → lint red      │      │ 2.1 agentic-implement             │      │ 3.1 lint 0 + scope of the change │
│     (14 prefixed problems)        │      │ 2.2 agentic-odd-deliver           │      │ 3.2 mutation evidence (SC-3)     │
│ 1.2 eval implement-scoped-        │ ───► │ 2.3 test-agent                    │ ───► │ 3.3 green eval runs (SC-5)       │
│     verification → red run        │      │ 2.4 agentic-backlog (2 inserts)   │      │                                  │
│ 1.3 eval odd-deliver-scoped-      │      │ 2.5 README                        │      │                                  │
│     verification → red run        │      │ 2.6 CLAUDE.md lint bullet         │      │                                  │
└───────────────────────────────────┘      └───────────────────────────────────┘      └──────────────────────────────────┘
```

**Phase 1 MUST be complete, with every red observation recorded in the evidence file, before any file under `skills/`, `agents/`, `README.md` or `CLAUDE.md` changes.** The eval runs read the working tree (`claude plugin eval .`). Editing a skill first would destroy the red evidence.

## Phases

| Phase | File | Type | Description |
|-------|------|------|-------------|
| 1 | `01-red.md` | Sequential | Add lint check 13 (`scoped-verification contract`) and observe it red. Write the two original smoke eval cases and run each once against the unchanged skills (red). |
| 2 | `02-green.md` | Sequential | Make the spec §3.4.1–§3.4.7 edits: `agentic-implement`, `agentic-odd-deliver`, `test-agent`, the two gate insertions in `agentic-backlog`, README, CLAUDE.md. The lint problem count falls to 0. |
| 3 | `03-verify.md` | Sequential | Lint exits 0, and the change is confined to the spec's files. Run the mutation evidence of spec §8.1 on temporary copies. Run the two original eval cases green. |

## Dependencies Graph

```
1.1 (lint check 13, red) ─────┐
1.2 (eval implement, red) ────┼──► 2.1 ──► 2.2 ──► 2.3 ──► 2.4 ──► 2.5 ──► 2.6 ──► 3.1 ──► 3.2 ──► 3.3
1.3 (eval odd-deliver, red) ──┘
```

- 1.1, 1.2 and 1.3 are independent of each other. All three MUST finish, with their red evidence recorded, before 2.1.
- 2.1 comes before 2.2, because item 10 of `agentic-odd-deliver` refers to the `## Scoped verification` section of `agentic-implement`. Steps 2.3–2.6 each touch one file and have no dependency on each other. The order is fixed only so that each step has an exact lint problem set (table below).
- 3.1 depends on all of Phase 2. 3.2 needs the green tree of 3.1. 3.3 runs last, because it costs money.

## Conventions

- **Repository.** A Claude Code plugin made of markdown (`skills/*/SKILL.md`, `agents/*.md`, `references/`, `templates/`, `README.md`) plus stdlib helpers in `scripts/`. There is no build. All content is in English. Never name another repository in any file or in evidence; say "a test project".
- **Never commit, push or change branches.** The invoking loop manages git.
- **Files this unit changes.** Only these:
  - `scripts/lint_plugin.py`, `skills/agentic-implement/SKILL.md`, `skills/agentic-odd-deliver/SKILL.md`, `agents/test-agent.md`, `skills/agentic-backlog/SKILL.md`, `README.md`, `CLAUDE.md`;
  - the new folders `evals/implement-scoped-verification/`, `evals/odd-deliver-scoped-verification/`, `evals/gate-step1-lint-segment/`, `evals/implement-scoped-verification-fails/` and `evals/odd-deliver-scoped-verification-fails/` (PD-4);
- **PD-5 (merge with main, 2026-12-16).** PR #26 took lint check 13 on main; this unit's check is renumbered to 14 in the lint and in CLAUDE.md (spec D-17). "Check 13" elsewhere in this plan means this check as numbered before the merge.
  - `specs/one-suite-per-unit/red-green.md`, the committed evidence file (PD-4).
- **Files this unit never touches:**
  - the interactive skills `skills/spec-implement/SKILL.md` and `skills/odd-deliver/SKILL.md` (spec §1.1, hard);
  - `agents/quality-gate-agent.md` (spec D-10);
  - `.claude-plugin/plugin.json` (no version bump in this unit);
  - `agentic-backlog.yaml` and `templates/`;
  - every existing eval case;
  - `docs/` and `evals/results/`.
- **Conflict-prone files.** Two unmerged branches edit `skills/agentic-backlog/SKILL.md`, the CLAUDE.md lint bullet and `README.md`. Edits there are exactly the small local insertions of spec §3.4.4, §3.4.6 and §3.4.7. Never reflow, reorder or rewrap a neighbouring line.
- **Anchors.** Every edit to an existing file is anchored on quoted existing text, never on a line number. Line numbers in this plan are orientation only, read on `main` at the start of this unit.
- **Exact strings.** The texts in the Types/Signatures blocks are copied from the spec, byte for byte, including `—` (U+2014), `≠` (U+2260), backticks and `**`. Lint compares most of them after `normalize()`, which drops backticks and `*` and collapses whitespace. A changed dash or a missing word is still a failure.
- **Python.** Run helper and mutation scripts as `python3 -I -B …`. The lint gate itself is `python3 -I scripts/lint_plugin.py` (a main script is never cached). The lint stays stdlib-only. It already imports `Dict`, `List`, `Optional` and `Tuple` from `typing`.
- **Scratch and evidence.** `JOB_TMP` is the job temp directory the executor provides, with a subfolder for this unit, e.g. `JOB_TMP=${CLAUDE_JOB_DIR:-$HOME/.cache}/tmp/one-suite-per-unit` (create it with `mkdir -p`). Never use `/tmp`, and never use a bare `mktemp -d`. If the Write tool refuses a path under the job directory (it may be classed as sensitive), create scratch files there with a Bash heredoc instead. The red and green evidence goes to `$JOB_TMP/red-green.md` and is relayed into the delivery's final report (spec §8.1). It is committed as `specs/one-suite-per-unit/red-green.md`: the loop copies it in with paths scrubbed (PD-4). In any text written into the repository, write `<repo>` instead of an absolute path.
- **Done-when hygiene (spec §1.1, hard).**
  - No Done-when and no checklist item pins a file hash.
  - None greps a lint check number. Verify the check by the phrase `scoped-verification contract`, never by its number.
  - None runs the full eval suite (`--tag smoke` over all cases). This unit establishes that a delivery runs lint plus the new or changed cases only; the loop's gate runs the full suite.
  - None counts diff lines (`git diff --numstat`) or requires an exact `git status`: the delivery re-verifies Done-whens after review and docs fixes, and the loop commits afterwards. "Only these lines change" is an Implementation Note checked by inspection right after the edit. Scope is checked as a subset ("no path outside the list").
- **Eval runs.** Run one case at a time:
  ```bash
  claude plugin eval . --case <case> --ablation none --runs 1 --trust-plugin --no-publish --scaffold
  ```
  - Each run costs real money and can take up to `timeout_seconds: 1200`. Run it in the background (Bash `run_in_background`, timeout ≥ 1 500 000 ms), or with a foreground timeout of 600 000 ms and a Monitor on the results folder. Never loop on a long foreground `sleep`.
  - Per-grader results are in the newest `evals/results/<timestamp>/aggregate-result.json`, at `cases[].arms.with[].graders[]` (`name`, `passed`, `explanation`). Read them with:
    ```bash
    python3 -I -B -c 'import json,pathlib; r=sorted(p for p in pathlib.Path("evals/results").iterdir() if p.is_dir())[-1]; d=json.loads((r/"aggregate-result.json").read_text(encoding="utf-8")); print(r.name); [print(c["name"], g["name"], "PASS" if g["passed"] else "FAIL", "-", g.get("explanation","")) for c in d["cases"] for a in c["arms"]["with"] for g in a["graders"]]'
    ```
  - `evals/results/` is never committed.
- **Lint problem trajectory.** All checks other than check 13 stay at 0 problems throughout. The lint exits 1 **by design** from Step 1.1 until Step 2.5. A step passes when the lint prints **exactly the `scoped-verification contract:` set its Done-when names**, not when it exits 0. Nobody edits a pinned text or the check to change the count outside the step that owns the change. If the printed set differs from this table, record the actual lines in the evidence file and reconcile them against spec §3.4.5 before going on. Never weaken the check to make the count match.

  | After step | `scoped-verification contract:` problems | Which (file: message) |
  |------------|------------------------------------------|-----------------------|
  | (start) | 0 | check 13 does not exist yet |
  | 1.1 | 14 | `agentic-implement` (4): Tests line differs, sentence, `deferred to gate`, `## Scoped verification` section. `agentic-odd-deliver` (5): Tests line differs, retired `full suite command`, sentence, `deferred to gate`, `Scoped verification mode`. `test-agent` (2): section, pin. `agentic-backlog` (2): both pins. `README.md` (1): section |
  | 1.2, 1.3 | 14 | unchanged (eval files add none) |
  | 2.1 | 10 | the `agentic-implement` lines are gone |
  | 2.2 | 5 | the `agentic-odd-deliver` lines are gone |
  | 2.3 | 3 | the `test-agent` lines are gone |
  | 2.4 | 1 | only `README.md: … no '### Who runs what' section` remains |
  | 2.5, 2.6 | 0 | lint exits 0 |

- **Plan decision PD-1 (gate step 1 punctuation).** Spec §3.4.4 (a) appends ` Both: the …` before the final `;` of a bullet whose last clause has no full stop (`` or `Red phase verified: no`; ``). The plan inserts `.` before ` Both:`, so the sentence does not run on (`` … `Red phase verified: no`. Both: … `` ). The inserted text after the full stop is the spec text verbatim. The lint pin is unaffected, because it starts at `the lint: segment`.
- **Fixture data are fixed (spec §3.4.8).** `command-results.md` is fictitious pre-computed output. Its counts (`pytest` → 5, scoped → 4, `tests/test_other.py` → 1) match the number of test functions in the fixture files (test_greet.py 2, test_util.py 2, test_other.py 1). The cases grade whether the skill reports the **scoped** result (4), not the full-suite one (5). Copy the fixture verbatim.
- **Plan decision PD-3 (quality-gate fix pass, 2026-12-16; C-6 and C-38).** Step 2.1 and spec §3.4.1(a) carry the extra bullet `Every test-agent launch.` between the `Plan items…` and `Outside the loop.` bullets, because it is the only text that puts the test-agent launches for review fixes and Agent Failure re-runs in scoped mode. Step 2.5 and spec §3.4.6 read `runs the full test suite only in the quality gate, once per gate run.`, because the gate runs again after each fix pass (SC-1). Spec Decision D-15.
- **Plan decision PD-4 (quality-gate fix pass 2, 2026-12-16; spec Decision D-16).** Source: quality-gate fix pass 2 (2026-12-16). Three eval cases were added outside Phases 1 to 3, so the unit has five: `gate-step1-lint-segment` tests the gate step 1 rule (spec §3.3 rows 3–4); `implement-scoped-verification-fails` and `odd-deliver-scoped-verification-fails` test §3.3 rows 1–2 for both delivery skills. Red expectations (`specs/one-suite-per-unit/red-green.md`): `gate-step1-lint-segment` red 1 of 2 graders (`scenario-a-lint-exit` fails; `scenario-b-no-lint-segment` is a guard that passes on main); `implement-scoped-verification-fails` red 2 of 4 (`status-partial` and `all-passing-no` pass on main; `all-passing-no` is a guard, not a red signal); `odd-deliver-scoped-verification-fails` red 2 of 3 (only `lint-segment` fails, because main's ODD Tests line already has `<failed> failed`). Green is 4 of 4 graders for `implement-scoped-verification-fails`, 3 of 3 for `odd-deliver-scoped-verification-fails` and 2 of 2 for `gate-step1-lint-segment`. SC-5's "2 of the 3 graders" metric applies only to the original two cases, and Steps 1.2, 1.3 and 3.3 cover only those. The `-fails` fixture adds the non-empty-directory guard. All three cases have `max_turns: 12` and `timeout_seconds: 1200`. `specs/one-suite-per-unit/red-green.md` is committed (the loop copies it in with paths scrubbed), not kept in `$JOB_TMP` only.

## Delivery Checklist

- [ ] All steps completed and verified against their Done-when criteria
- [ ] No compiler/interpreter errors: `python3 -I scripts/lint_plugin.py` exits 0 and prints `lint_plugin: 0 problem(s)`
- [ ] All exported symbols have doc comments: the new lint constants block has its section comment; `check_scoped_verification_contract` and the `_sv_*` helpers have docstrings with `Validates` / `Fails with` / `Invariants`
- [ ] No internal types leaked through public API: the only Result-block change in both delivery skills is the `Tests:` line (and, in `agentic-implement`, the `Delivery checklist:` line) of spec §3.2; no field was added or removed
- [ ] Code follows project conventions defined above (English only; anchored edits; no reflow in `skills/agentic-backlog/SKILL.md`, `README.md` or `CLAUDE.md`)
- [ ] Red evidence recorded in `$JOB_TMP/red-green.md` before any Phase 2 edit: lint showed the 14 `scoped-verification contract:` lines; each of the two original eval cases failed at least 2 of its 3 graders (or the shortfall is reported, see Step 1.2)
- [ ] Each of the two original eval cases (`implement-scoped-verification`, `odd-deliver-scoped-verification`) passes all 3 graders after Phase 2, run with `--case <case>` only. The three added cases (PD-4) pass all their graders: 2 of 2, 4 of 4 and 3 of 3
- [ ] Mutation evidence of spec §8.1 recorded: every mutation in Step 3.2 produced at least one `scoped-verification contract:` line with its expected message, on a temporary copy under `$JOB_TMP`, never on the repository
- [ ] Both `evals/*-scoped-verification/fixture.sh` files are executable and byte-identical
- [ ] `git status --porcelain` lists no path outside the files named under "Files this unit changes" (plus untracked folders that existed before the unit, such as `specs/one-suite-per-unit/`); `skills/spec-implement/`, `skills/odd-deliver/`, `agents/quality-gate-agent.md` and `.claude-plugin/plugin.json` are unchanged
- [ ] The red/green evidence and the mutation table are relayed in the delivery's final report; the evidence file is committed as `specs/one-suite-per-unit/red-green.md` (PD-4), and no Done-when or checklist item pins a hash, greps a lint check number, or runs the full eval suite
