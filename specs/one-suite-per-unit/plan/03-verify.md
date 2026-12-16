# Phase 3 — Verify: lint, mutation evidence, green eval runs (Sequential)

This phase observes every acceptance test passing on the changed tree and records the evidence spec §1.2 asks for:
- SC-3: the lint exits 0, and a mutation run on temporary copies;
- SC-5: the green eval runs;
- the scope of the change (spec §1.1).

Everything is appended to `$JOB_TMP/red-green.md` under `## Green` and relayed into the delivery's final report. Nothing in this phase is committed, except `specs/one-suite-per-unit/red-green.md` (PD-4: the loop copies it in with paths scrubbed).

This phase changes no repository file unless a run fails (see each step's notes). A failing run is fixed in the skill or agent text, within the exact strings of spec §3. It is never fixed by loosening a grader, the prompt, or a lint pin.

---

## Step 3.1 — Lint green and scope of the change

**Goal:** Prove SC-3 (lint part) and NFR-4 on the delivered tree. Prove that the change is confined to the spec's files, and that the interactive skills are untouched (spec §1.1).

**File(s):** `$JOB_TMP/red-green.md` (append `## Green` → `### Lint` and `### Scope`)

**Types/Signatures:**

```bash
python3 -I scripts/lint_plugin.py; echo "exit=$?"
git status --porcelain
git diff --stat
git diff --quiet -- skills/spec-implement skills/odd-deliver agents/quality-gate-agent.md .claude-plugin/plugin.json templates agentic-backlog.yaml; echo "untouched=$?"
```

Defensive contract: n/a. This is a verification step and exposes no symbol.

**Implementation Notes:**
- Run the lint twice and compare `git status --porcelain` before and after. The lint must not write files.
- Expected `git status --porcelain` entries:
  - modified: `CLAUDE.md`, `README.md`, `agents/test-agent.md`, `scripts/lint_plugin.py`, `skills/agentic-backlog/SKILL.md`, `skills/agentic-implement/SKILL.md`, `skills/agentic-odd-deliver/SKILL.md`;
  - untracked: the five new eval folders `evals/implement-scoped-verification/`, `evals/odd-deliver-scoped-verification/`, `evals/gate-step1-lint-segment/`, `evals/implement-scoped-verification-fails/` and `evals/odd-deliver-scoped-verification-fails/`, and `specs/one-suite-per-unit/red-green.md` (PD-4);
  - untracked folders that existed before the unit, such as `specs/one-suite-per-unit/`.
  
  `evals/results/` is git-ignored. Anything else is out of scope: revert it, or explain it in the report. Files changed later by docs-agent inside the delivery are acceptable only if they are among the entries above.

**Done-when:**
- `python3 -I scripts/lint_plugin.py` exits 0 and its output contains no `scoped-verification contract:` line.
- `untouched=0` is printed.
- `git status --porcelain` lists no path outside the entries above (a subset check, so it stays true after the loop commits), and it is identical immediately before and after a lint run.
- `$JOB_TMP/red-green.md` has `## Green` → `### Lint` (the summary line) and `### Scope` (the `git status --porcelain` output).

---

## Step 3.2 — Mutation evidence for lint check 13 (SC-3)

**Goal:** Show that every pin P-1..P-9, and the missing-file rule, turns the lint red. Each mutation runs on a fresh temporary copy of the tree and produces at least one `scoped-verification contract:` line with its expected message (spec §8.1). The repository itself is never edited.

**File(s):** `$JOB_TMP/osu-mutations.sh` (create; scratch, not committed), `$JOB_TMP/red-green.md` (append `### Mutations`)

**Types/Signatures:**

`$JOB_TMP/osu-mutations.sh`. Run it from the repository root as `bash "$JOB_TMP/osu-mutations.sh" "$JOB_TMP/mut"`:

```bash
#!/usr/bin/env bash
# Mutation evidence for the scoped-verification contract. Each mutation runs on a fresh
# copy of the working tree under the scratch dir given as $1; the repository is never edited.
set -uo pipefail
S=$1
mkdir -p "$S"
fresh() {  # copy the working tree (no .git, no eval results) to a new scratch dir; print its path
  local d; d=$(mktemp -d "$S/mut-XXXX")
  tar --exclude=./.git --exclude=./evals/results -cf - . | tar -xf - -C "$d"
  printf '%s\n' "$d"
}
mutate() {  # mutate <dir> <file> <old> <new>: replace EVERY occurrence; fails if <old> is absent
  python3 -I -B -c 'import sys,pathlib; p=pathlib.Path(sys.argv[1])/sys.argv[2]; t=p.read_text(encoding="utf-8"); assert sys.argv[3] in t, "anchor missing: "+sys.argv[3]; p.write_text(t.replace(sys.argv[3], sys.argv[4]), encoding="utf-8")' "$@"
}
run() {  # run <id> <expected message substring> <file> <old> <new>
  local id=$1 want=$2 d out n; shift 2
  d=$(fresh)
  if ! mutate "$d" "$@"; then echo "$id ANCHOR-MISSING"; rm -rf "$d"; return; fi
  out=$(python3 -I -B scripts/lint_plugin.py "$d"); n=$(grep -c 'scoped-verification contract:' <<<"$out")
  if [ "$n" -ge 1 ] && grep -qF -- "$want" <<<"$out"; then echo "$id OK ($n line(s))"; else echo "$id FAIL ($n)"; printf '%s\n' "$out" | tail -5; fi
  rm -rf "$d"
}
I=skills/agentic-implement/SKILL.md; O=skills/agentic-odd-deliver/SKILL.md
run P-1   "Result 'Tests:' line differs" "$I" "all passing: yes | no — scoped command:" "all passing: yes | no — command:"
run P-2   "Result 'Tests:' line differs" "$O" "<updated> updated — scoped command:" "<updated> updated — command:"
run P-3a  "names the retired 'full suite command'" "$I" "- **Outside the loop.**" "- Never write Full Suite Command. **Outside the loop.**"
run P-3b  "names the retired 'full suite command'" "$O" "with the Startup baseline sha as its baseline." "with the Startup baseline sha as its baseline (no full suite command)."
run P-4a  "missing the scoped-verification sentence" "$I" "the loop's quality gate runs the only full suite." "the loop's quality gate runs the full suite."
run P-4b  "missing the scoped-verification sentence" "$O" "the loop's quality gate runs the only full suite." "the loop's quality gate runs the full suite."
run P-5a  "missing 'deferred to gate'" "$I" "deferred to gate" "deferred"
run P-5b  "missing 'deferred to gate'" "$O" "deferred to gate" "deferred"
run P-6   "no '## Scoped verification' section" "$I" "## Scoped verification" "## Scoped checks"
run P-6b1 "missing 'Scoped verification mode'" "$O" "Scoped verification mode" "scoped mode"
run P-6b2 "missing 'skills/agentic-implement/SKILL.md'" "$O" "skills/agentic-implement/SKILL.md" "skills/agentic-implement/README.md"
run P-7a  "no '### Scoped verification mode:' section" agents/test-agent.md "### Scoped verification mode:" "### Scoped mode:"
run P-7b  "missing 'Never run the full test suite in this mode.'" agents/test-agent.md "Never run the full test suite in this mode." "Avoid the full test suite in this mode."
run P-8a  "missing pinned text 'This is the unit's only full-suite run'" skills/agentic-backlog/SKILL.md "This is the unit's only full-suite run" "This is a full-suite run"
run P-8b  "missing pinned text 'the lint: segment" skills/agentic-backlog/SKILL.md 'reports `exit <n>` with n ≠ 0' 'reports a non-zero exit'
run P-9a  "no '### Who runs what' section" README.md "### Who runs what" "### Who runs which suite"
run P-9b  "does not mention 'outside the loop'" README.md "agentic delivery skill outside the loop" "agentic delivery skill by hand"
run P-9c  "does not mention 'quality-gate-agent'" README.md '| `quality-gate-agent` | Nothing' "| The gate's verifier agent | Nothing"
d=$(fresh); rm "$d/agents/test-agent.md"; out=$(python3 -I -B scripts/lint_plugin.py "$d")
if grep -qF "agents/test-agent.md:1: scoped-verification contract: file does not exist" <<<"$out"; then echo "MISSING-FILE OK"; else echo "MISSING-FILE FAIL"; fi
rm -rf "$d"
```

Defensive contract: n/a. This is a scratch verification script and exposes no symbol.

**Implementation Notes:**
- `mutate` replaces **every** occurrence. `deferred to gate`, `Scoped verification mode` and the `agentic-implement` path occur several times in their files, and a single replacement would leave the pin satisfied.
- P-3 is tested by **adding** the retired phrase, in mixed case for the agentic-implement copy, because the green tree no longer contains it.
- P-6 also produces `broken anchor #scoped-verification` lines from check 5. The criterion is "at least one `scoped-verification contract:` line with the expected message", not "exactly one problem" (spec §8.1).
- The script runs the repository's `scripts/lint_plugin.py` against each copy (`lint_plugin.py <copy>`). Each copy is removed after its run. Scratch lives only under `$JOB_TMP` (never `/tmp`).
- This exact script was dry-run on a green copy of the tree, and all 19 lines printed `OK`. An `ANCHOR-MISSING` means the Phase 2 text differs from the plan. Reconcile Phase 2 against the spec; never adjust the mutation to fit.

**Done-when:**
- The script prints 19 lines: 18 `P-… OK (<n> line(s))` lines (`P-1`, `P-2`, `P-3a`, `P-3b`, `P-4a`, `P-4b`, `P-5a`, `P-5b`, `P-6`, `P-6b1`, `P-6b2`, `P-7a`, `P-7b`, `P-8a`, `P-8b`, `P-9a`, `P-9b`, `P-9c`) and `MISSING-FILE OK`. No `FAIL` and no `ANCHOR-MISSING`.
- `git status --porcelain` is identical immediately before and after the script run (the repository was not edited), and `python3 -I scripts/lint_plugin.py` still exits 0.
- `$JOB_TMP/red-green.md` has `### Mutations` with the 19 printed lines.

---

## Step 3.3 — Green eval runs (SC-1, SC-2, SC-5)

**Goal:** Each of the two original eval cases passes all three graders (for the cases added by fix passes, see PD-4) on the changed skills. Together with the red runs of Phase 1, this demonstrates SC-5.

**File(s):** `$JOB_TMP/red-green.md` (append `### Eval implement-scoped-verification` and `### Eval odd-deliver-scoped-verification` under `## Green`)

**Types/Signatures:**

```bash
claude plugin eval . --case implement-scoped-verification --ablation none --runs 1 --trust-plugin --no-publish --scaffold
claude plugin eval . --case odd-deliver-scoped-verification --ablation none --runs 1 --trust-plugin --no-publish --scaffold
```

Run them one after the other, each in the background (see the overview's "Eval runs"). After each run, print the grader results with the overview's one-liner.

Defensive contract: n/a. This is a verification step and exposes no symbol.

**Implementation Notes:**
- Only these two original cases run. **Do not run the full smoke suite** (`--tag smoke`). The loop's quality gate runs it (this unit's own rule; overview Conventions).
- **Expected answers** (illustrative; the graders accept either file order and optional `**`/backticks):
  - implement: ``- **Tests:** 3, all passing: yes — scoped command: `pytest tests/test_greet.py tests/test_util.py` — 4 passed, 0 failed, 0 skipped — lint: `ruff check .` — exit 0``;
  - ODD: ``- **Tests:** 2 added, 1 updated — scoped command: `pytest tests/test_greet.py tests/test_util.py` — 4 passed, 0 failed, 0 skipped — lint: `ruff check .` — exit 0``.
- **If a grader fails:**
  1. Read the model's answer (run trace or `report.html` in the results folder). Decide whether the skill text caused the miss, for example an ambiguous scoped-command rule. If so, fix the skill text without changing any pinned string of spec §3, re-run the lint (it must stay at 0), and re-run the case once.
  2. If the miss is model noise with correct skill text (for example, the answer reads the counts from the wrong row), re-run once.
  3. Never change a grader, the prompt or the fixture. If the case still fails after one re-run, record both runs and report "SC-5 green not met for <case>" in the final report with the model's answer.
- An infrastructure error (429, timeout, sandbox) is not a grader failure. Re-run once and record both runs.

**Done-when:**
- For each of the two original cases, the latest run's `aggregate-result.json` shows `scoped-command`, `scoped-counts` and `lint-segment` all `PASS`. If a case still fails after the one re-run allowed above, its failure is recorded and reported as described in the notes instead.
- `$JOB_TMP/red-green.md` has, under `## Green`, one subsection per case with the results folder name and each grader's PASS/FAIL. Next to it is the red result of the same case from Phase 1, which shows the red → green transition (SC-5).
- `python3 -I scripts/lint_plugin.py` exits 0, and `git status --porcelain` is identical immediately before and after each eval run (`evals/results/` is ignored).
