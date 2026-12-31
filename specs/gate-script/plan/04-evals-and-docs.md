# Phase 4 — Eval Cases and Documents (Sequential)

No eval is run in this phase.

---

## Step 4.1 — Eval cases

**Goal:** Replace the three hand-application cases with one that maps each recorded result to the action of spec 4.2.

**File(s):** `evals/gate-script-verdicts/{prompt.md,case.yaml,fixture.sh,covers.txt,graders/*.md}` (new); `evals/gate-fix-pass-handoff/fixture.sh`, `evals/backlog-merge-queue/fixture.sh`; `evals/gate-cheaper-regates/`, `evals/gate-reads-test-summary/`, `evals/gate-affected-cases/` (deleted)

**Types/Signatures:**

```text
prompt.md frontmatter   tags: [smoke, gate]; runs: 1; allowed_tools: [Read, Glob, Grep, Skill]
answer                  one line per row: <row> | <action> | <recorded cause, or none>
<action>                one of: run step 3 | fix pass | conflict fix pass | apply on_update, always commit |
                        apply on_update, commit if files changed | infra | stop the tick | second failure
  Validates:  each regex grader checks one row, whole line
  Fails with: a wrong action fails that row's grader
  Invariants: no grader accepts `run step 3` for a row that is not a trusted pass
```

**Implementation Notes:**
- Successors of the deleted cases: `00-overview.md`, Ported Cases, one for each scenario. Remove the three names from `scripts/`, `README.md` and `CLAUDE.md` if a search finds them. Old specs, plans and maps keep them.
- The new fixture gives each row the exit status, `git rev-parse HEAD` and the verdict file or its absence. The prompt does not name the rule that decides a row.
- Rows: each verdict of spec 3.3 with its own exit status, both `on_update` kinds; exit 3 with its line; exit 4; a timeout; the four rows that spec 8.1 names; and the two loop failure rules of spec 4.2 (a repeated `on_update`, a `merge_conflict` with `attempts` 1).
- `covers.txt` has the three files of spec 8.1 and every other plugin file the case names.
- The kept cases of spec 8.1 keep their graders. Two of them start from facts that now come from a verdict, so their fixtures gain the recorded exit status and verdict file: `gate-fix-pass-handoff` (`code_failure`) and ticks T3 and T9 of `backlog-merge-queue` (`on_update`, kind `merge`; T3 then a `pass`).
- The other three need no edit if the texts they read still give what their graders ask. `backlog-services-conflicted-pr` needs the catch-up merge command to stay readable in the PR-servicing reference.

**Done-when:** The lint exits 0, which includes check 19 on `covers.txt`; the three folders are gone; the two edited fixture scripts run without error in an empty folder; each row of the new case has one grader that matches the right line and no other row's line.

---

## Step 4.2 — README and CLAUDE.md

**Goal:** Describe the script, the config subset and the new check (spec 8.1).

**File(s):** `README.md`, `CLAUDE.md`, `scripts/lint_plugin.py` (module docstring)

**Types/Signatures:** none — prose only.

**Implementation Notes:**
- Edit the entries in place; the pinned README rows and sentences stay as they are.

**Text rules:**
- README, quality gate: step 2 is run by the script; what each verdict leads to; `python3` 3.8 or later is required for the loop. The rule descriptions already there stay.
- README, project config: the accepted YAML subset; other syntax stops the loop at tick start.
- README, file tree: the script.
- README Testing section and CLAUDE.md lint list: the gate-script contract, and the entries of the gate-output contract and checks 10, 13 and 19 as they are after Phase 2.

**Pinned by:** checks 10, 13, 14, 16 and 19 (their README key mentions, rows and sentences).

**Done-when:** The lint exits 0; `scripts/agentic_gate.py` is named in both files; neither says that the reference carries the capture line, the reuse or pre-flight block, or the helpers' fixed lines.
