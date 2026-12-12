# Phase 3 — Verify: lint and mutant demo, green runs, inspection (Sequential)

This phase observes every Phase 1 test passing against the changed tree and records it in `specs/test-summary-gate/red-green.md` under `## Green`. It changes no skill, helper, lint, template, README or eval file unless a run fails (see the notes). A failing run is fixed in the skill text or the helper, never by loosening a grader, the prompt or a self-test. The orchestrator runs every `claude plugin eval`. Only the new case gets a 3/3 run. The smoke suite runs exactly once, in Step 3.3.

---

## Step 3.1 — Lint green, clean tree, mutant demo on temp copies

**Goal:** Prove SC-1 (check 10 is green on the delivered tree and red on each kind of doc drift) and SC-5 (a weakened helper is caught), and prove that the lint leaves the tree unchanged.

**File(s):** `specs/test-summary-gate/red-green.md` (append `## Green`, `### Lint green`, `### Mutant demo`)

**Types/Signatures:**

Mutant demo procedure. It is bash, run from the repository root. Each mutant runs on a fresh copy, and the repository itself is never edited:

```bash
fresh() {  # copy the working tree (tracked + new files, no .git) to a new temp dir; print its path
  local d; d=$(mktemp -d)
  tar --exclude=./.git --exclude=./evals/results --exclude=./.agentic-backlog -cf - . | tar -xf - -C "$d"
  printf '%s\n' "$d"
}
mutate() {  # mutate <dir> <relative file> <old> <new>  — exact, first occurrence; fails if <old> is absent
  python3 -I -B -c 'import sys,pathlib; p=pathlib.Path(sys.argv[1])/sys.argv[2]; t=p.read_text(encoding="utf-8"); assert sys.argv[3] in t, "anchor missing"; p.write_text(t.replace(sys.argv[3], sys.argv[4], 1), encoding="utf-8")' "$@"
}
# per mutant:  D=$(fresh); mutate "$D" <file> <old> <new>; python3 -I scripts/lint_plugin.py "$D"; rm -rf "$D"
```

| Mutant | Mutation (on a fresh copy `D`) | Expected `test-summary contract:` problem(s) |
|--------|--------------------------------|----------------------------------------------|
| M1 last match (SC-5, EC-1) | `scripts/agentic_test_summary.py`: the `failed` sum → only the last match's `failed` (e.g. `sum(int(m.group("failed")) for m in matches)` → `int(matches[-1].group("failed"))`) | `self-test R-d-sum-last-clean: …` and `self-test R-d-sum-all: …` |
| M2 summary rescues a non-zero exit (SC-5, EC-8) | same file: rule a never fires (e.g. `if exit_code != 0:` → `if False:`) | `self-test R-a-exit: …` |
| M3 unmatched output passes (SC-5, EC-7) | same file: rule b returns `(EXIT_PASS, PREFIX + "0 passed, 0 failed, 0 skipped (0 matches)")` instead of the no-match FAIL | `self-test R-b-nomatch: …` |
| M4 missing group accepted (SC-5) | same file: remove the `missing group failed` check (replace its `raise ConfigError("missing group failed")` line with `pass`, keeping indentation) | `self-test V-no-failed: …` |
| M5 fixed string dropped from the skill (SC-1) | `skills/agentic-backlog/SKILL.md`: `test summary: no match` → `test summary: nomatch` | `missing fixed string 'test summary: no match'` |
| M6 SC-4 anchor dropped (SC-4) | same file: `Classify infra first, then the exit status, then the summary.` → `Classify the exit status first, then infra, then the summary.` | `missing anchor 'infra first, then the exit status, then the summary'` |
| M7 template mention dropped (SC-1) | `templates/agentic-backlog.yaml`: `test_summary` → `test-summary` | `templates/agentic-backlog.yaml:1: test-summary contract: no mention of 'test_summary'` |

Defensive contract: n/a — verification procedure and evidence file; they expose no symbol.

**Implementation Notes:**
- Run the lint from the repository (`python3 -I scripts/lint_plugin.py "$D"`). The lint code is the delivered one, while every file it checks, including the helper it runs, is read from `$D`.
- If an anchor string in the table is not found (the implementation worded something differently), pick the equivalent anchor in the delivered file. Record the actual mutation, and keep the intent: the same kind of weakening or drift.
- Each mutant must produce its expected problem(s). It may produce additional problems only if they follow from the same defect; for example, M1 may also fail `R-f-pass-skipped`. Record every printed problem line per mutant.
- Remove each temp dir after its run (`rm -rf "$D"`).
- **Clean tree.** Run `git status --porcelain > /tmp/tsg-before.txt`, then the lint, then `git status --porcelain > /tmp/tsg-after.txt`. `cmp /tmp/tsg-before.txt /tmp/tsg-after.txt` must exit 0, and `test ! -e scripts/__pycache__` must succeed.

**Done-when:**
- `python3 -I scripts/lint_plugin.py` exits 0 and prints `lint_plugin: 0 problem(s); plugin version 1.4.0`.
- The clean-tree comparison passes, and `test ! -e scripts/__pycache__` succeeds.
- `grep -cFx '## Green' specs/test-summary-gate/red-green.md`, `grep -cFx '### Lint green' specs/test-summary-gate/red-green.md` and `grep -cFx '### Mutant demo' specs/test-summary-gate/red-green.md` each print `1`.
- `### Lint green` holds the lint command, its date and summary line, and the clean-tree result.
- `### Mutant demo` lists M1–M7, each with the command, the mutation and the printed problem lines, and each expected problem appears.

---

## Step 3.2 — Green runs of the new case (3/3)

**Goal:** Prove SC-2: both graders of `gate-reads-test-summary` pass on 3 of 3 runs against the changed skill.

**File(s):** `specs/test-summary-gate/red-green.md` (append `### Eval green — gate-reads-test-summary`)

**Types/Signatures:**

Evidence layout:

```markdown
### Eval green — gate-reads-test-summary
<command> — <date>
| Run | scenario-a-summed-failure | scenario-b-no-match | Cost |
|-----|---------------------------|---------------------|------|
| 1 | PASS | PASS | $… |
| 2 | PASS | PASS | $… |
| 3 | PASS | PASS | $… |
<the two answer lines of one run, verbatim>
```

Defensive contract: n/a — evidence file; it exposes no symbol.

**Implementation Notes:**
- Command (the orchestrator runs it): `claude plugin eval . --case gate-reads-test-summary --ablation none --runs 3 --trust-plugin --no-publish --scaffold --keep-temp`. Both graders must pass in 3/3.
- **Cost check.** The per-run cost from the report is ≤ ~$0.30. If it is above, record it and report it as a known issue. Lower `max_turns` only if the runs show wasted turns after the answer.
- **A green run fails.** Read the transcript, fix the cause below, then re-run with `--runs 3`:
  - The model took the last match only (`PASS`, or `4 passed`) → strengthen rule d in `skills/agentic-backlog/SKILL.md` gate step 2.4 (e.g. "add `failed` over every match; one red target fails the run").
  - The model said `PASS` on exit status 0 for scenario B → strengthen rule b and the act-on-result bullet ("exit 0 alone never passes when `commands.test_summary` is set").
  - The model wrote the reason in its own words → strengthen step 3 of the block ("record its stdout line verbatim; the reason lines are exactly the strings of rules a–f").
  - The model did not reach step 2.4 → make the "Nothing ran" bullet's pointer to step 2.4 more explicit.
  - A grader fails although the final message visibly contains the expected row → the pattern is the defect. Fix it to the same strictness, then:
    - re-run the offline Python/Node table of Step 1.2, including the real red output rows;
    - confirm that the red result still holds for the fixed pattern;
    - record the old and new pattern in `red-green.md`;
    - re-run.
  - Never change the prompt in this phase. A prompt change would need a new red run on the unmodified skill, which no longer exists in the tree. If the prompt is the defect, stop and escalate.
- Never edit a grader to accept output the spec does not describe.
- If the session cannot run `claude plugin eval`, record `not run — <reason>` and mark SC-2 as unproven in the Criteria table (Step 3.3).

**Done-when:**
- `grep -cFx '### Eval green — gate-reads-test-summary' specs/test-summary-gate/red-green.md` prints `1`. The section records the command, the date, both graders passing in each of the 3 runs, the per-run cost and the answer lines of one run verbatim (or the `not run` entry described above).
- `python3 -I scripts/lint_plugin.py` exits 0 (still, after any skill fix).

---

## Step 3.3 — Smoke suite once, SC-4 inspection, Criteria table

**Goal:** Prove SC-3 (no regression: lint 0 and the full smoke suite passes with `--threshold 1`) and SC-4 (inspection table), and close the evidence with the Criteria table for SC-1…SC-5.

**File(s):** `specs/test-summary-gate/red-green.md` (append `### Smoke gate`, `### SC-4 inspection`, `### Criteria`)

**Types/Signatures:**

Evidence layout:

```markdown
### Smoke gate
<command> — <date> — <passed>/<total> cases — total cost — <case names>

### SC-4 inspection
Line numbers at the delivered tree of `skills/agentic-backlog/SKILL.md`.
| # | Statement (spec SC-4) | Anchor (check 10) | Line(s) | Quoted sentence |
|---|-----------------------|-------------------|---------|-----------------|
| 1 | Config-error stop at tick start | `agentic_test_summary.py" validate`; `config: invalid commands.test_summary (` | … | "…" |
| 2 | `test_summary` excluded from the masking and narrowing checks | ``skips `commands.test_summary` `` | … (every occurrence) | "…" |
| 3 | Capture to a file | `.agentic-backlog/gate/<item>-test.log` | … | "…" |
| 4 | Order: infra, then exit, then summary | `infra first, then the exit status, then the summary` | … | "…" |
| 5 | Class of a helper failure | ``helper failure is `infra` `` | … | "…" |
| 6 | Class of a summary FAIL | ``summary FAIL is `code-test` `` | … | "…" |

### Criteria
Success criteria of `spec.md` §1.2.
| # | Criterion | Verifying test / evidence | Red observed | Green observed | Result |
|---|-----------|---------------------------|--------------|----------------|--------|
| SC-1 | The lint enforces the docs contract (key in skill, template, README; every fixed reason string in the skill) | Lint check 10; Lint red, Lint green, Mutant demo M5, M7 | lint 18 problems | lint 0; M5, M7 caught | … |
| SC-2 | Scenario A FAIL `test summary: 2 failed`, scenario B FAIL `test summary: no match` | Smoke eval `gate-reads-test-summary`; Grader patterns; Eval red, Eval green | both graders failed; skill-file Read in the trace | 3/3, both graders | … |
| SC-3 | No regression | Lint; Smoke gate | n/a | lint 0; smoke `<n>/<n>` | … |
| SC-4 | The skill states the stop, the exclusion, the capture rule, the order and the classes | Check 10 anchors; SC-4 inspection; Mutant demo M6 | 6 `missing anchor` problems | 0; table rows 1–6 | … |
| SC-5 | The helper implements rules a–f and `validate` exactly | Check 10 helper self-tests (24 + W-no-writes); stub demo; Mutant demo M1–M4 | helper missing; stub caught by 24 self-tests | 0 self-test failures; M1–M4 caught | … |
```

Defensive contract: n/a — evidence file; it exposes no symbol.

**Implementation Notes:**
- Run the smoke suite **once** (the orchestrator runs it): `claude plugin eval . --tag smoke --ablation none --runs 1 --trust-plugin --no-publish --scaffold --threshold 1`. Every smoke case must pass: the 7 existing ones (`agentic-implement-reports-inline`, `agentic-implement-reports-delegated`, `docs-agent-reports-contract-drift`, `qga-catches-weakened-test`, `triage-contract-change-routes-sdd`, `qga-lists-every-contract-claim`, `workflow-status-reads-event-log`) plus `gate-reads-test-summary`.
- **An existing smoke case fails** → re-run that one case once (`--case <name> --runs 1`) to rule out flakiness; none of its files changed in this item. Record both results, and report a persistent failure as a known issue. Do not change existing cases in this item.
- **The new case fails in the smoke run** after passing 3/3 → record it as flakiness evidence and go back to Step 3.2's failure handling. Do not re-run the whole suite more than once more.
- **SC-4 inspection.** Find each anchor with `grep -nF '<anchor>' skills/agentic-backlog/SKILL.md`. Quote the whole sentence that contains it, verbatim, with its line number. Row 1 also quotes the stop-reason sentence for results other than 0/3 ("config: commands.test_summary could not be validated (<exit or error>)").
- Fill the `Result` column with `verified`, or `unproven — <reason>` when a run was `not run`.
- If the session cannot run `claude plugin eval`, record `not run — <reason>` under `### Smoke gate` and mark SC-3 as unproven.

**Done-when:**
- `python3 -I scripts/lint_plugin.py` exits 0.
- `grep -cFx '### Smoke gate' specs/test-summary-gate/red-green.md`, `grep -cFx '### SC-4 inspection' specs/test-summary-gate/red-green.md` and `grep -cFx '### Criteria' specs/test-summary-gate/red-green.md` each print `1`.
- `### Smoke gate` records one run with every smoke case passing, or the `not run` entry.
- `### SC-4 inspection` has 6 rows, each with a line number and a verbatim quote.
- `### Criteria` has the rows SC-1, SC-2, SC-3, SC-4 and SC-5, each with its Red observed, Green observed and Result filled.
- Every evidence heading of the Conventions table is present exactly once: `for h in '## Red' '### Lint red' '### Grader patterns' '### Eval red — gate-reads-test-summary' '## Green' '### Lint green' '### Mutant demo' '### Eval green — gate-reads-test-summary' '### Smoke gate' '### SC-4 inspection' '### Criteria'; do printf '%s %s\n' "$(grep -cFx "$h" specs/test-summary-gate/red-green.md)" "$h"; done` prints `1` for each.
- `git status --porcelain` shows changes only in:
  - `scripts/lint_plugin.py`, `scripts/agentic_test_summary.py`;
  - `skills/agentic-backlog/SKILL.md`, `templates/agentic-backlog.yaml`;
  - `README.md`, `CLAUDE.md`;
  - `evals/gate-reads-test-summary/`, `specs/test-summary-gate/`;
  - and the ignored `evals/results/`.

  `test ! -e scripts/__pycache__` succeeds.
