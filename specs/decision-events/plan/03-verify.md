# Phase 3 — Verify: README, lint and mutant demo, green runs, PR #14 check (Sequential)

This phase makes the README edit of spec §8.3. It then observes every acceptance test passing against the changed tree and proves SC-6 and SC-7. Everything is recorded in `specs/decision-events/red-green.md` under `## Green`.

This phase changes no skill, reference, helper, lint or eval file unless a run fails (see the notes). A failing run is fixed in the skill text or the helper. It is never fixed by loosening a grader or a self-test.

---

## Step 3.1 — README (two edits)

**Goal:** The README states the two new event types and the workflow-status open-events lines (spec §8.3), without touching the single lines that PR #14 edits.

**File(s):** `README.md` (modify)

**Types/Signatures:**

Edits, each anchored on quoted existing text:

1. **agentic-backlog `**Event log.**` paragraph** (the line that starts `**Event log.** Every item-level change is appended`):
   - replace `and one of 12 types,` with `and one of 14 types,`;
   - insert this sentence right after the sentence that ends `` shows as `event log` in `Fallbacks used`. `` (the paragraph's last sentence):
     > `decision` events record how many decisions each stage resolved per source (`advisor-reviewed`, `self-decided`, `from-input`, `from-evidence`), and `needs-human` events record the notes a unit in review leaves for the human (open until the item leaves review); the loop appends both with `--clip`.
2. **workflow-status: new paragraph.** Insert after the `**Inconsistency checks:**` line, with one blank line before and after it. The unchanged `**Inconsistency checks:**` line and the blank line separate it from PR #14's `**Report sections:**` change:
   > **Open needs-human events:** workflow-status lists the open `needs-human` events of the items in review as `needs-human event open: <item> — <reason> — <summary> (<ts>)` under Needs human attention. An event is open until a later status-carrying event of its item leaves review (see [`references/event-log.md`](references/event-log.md)).

Defensive contract: n/a. This is documentation; it exposes no symbol.

**Implementation Notes:**
- Do NOT edit the `**Report sections:**` line, the `- **Lint:**` bullet or `CLAUDE.md` (spec §8.3, Appendix B Q-3: PR #14 edits those single lines). Their current wording stays accurate.
- The relative link `references/event-log.md` exists (check 5).
- Name no other repository.

**Done-when:**
- `python3 -I scripts/lint_plugin.py` exits 0.
- `grep -c 'one of 14 types' README.md` prints `1`, and `grep -c 'one of 12 types' README.md` prints `0`. `grep -c '^\*\*Open needs-human events:\*\*' README.md` prints `1`.
- `diff <(git show main:README.md | grep -E '^\*\*Report sections:\*\*|^- \*\*Lint:\*\*') <(grep -E '^\*\*Report sections:\*\*|^- \*\*Lint:\*\*' README.md)` prints nothing, and `git diff main -- CLAUDE.md` prints nothing.
- `git diff --numstat main -- README.md` shows exactly `1` deleted line (the `**Event log.**` line, which is replaced).

---

## Step 3.2 — Lint green, SC-6, clean tree, mutant demo on a temp copy

**Goal:** Prove SC-1 and SC-2 on the delivered tree: the check is green, and it turns red on each kind of drift. Prove SC-6: the lint change is additive. Prove that the lint leaves the tree unchanged.

**File(s):** `specs/decision-events/red-green.md` (append `## Green` → `### Lint`, `### SC-6` and `### Mutant demo`)

**Types/Signatures:**

Mutant demo procedure (bash, run from the repository root; each mutant runs on a fresh copy; the repository itself is never edited):

```bash
S=${CLAUDE_JOB_DIR:-$HOME/.cache}/tmp/decision-events
mkdir -p "$S"
fresh() {  # copy the working tree (tracked + new files, no .git, no eval results) to a new scratch dir; print its path
  local d; d=$(mktemp -d "$S/mut-XXXX")
  tar --exclude=./.git --exclude=./evals/results -cf - . | tar -xf - -C "$d"
  printf '%s\n' "$d"
}
mutate() {  # mutate <dir> <relative file> <old> <new> — one exact replacement; fails if <old> is absent
  python3 -I -B -c 'import sys,pathlib; p=pathlib.Path(sys.argv[1])/sys.argv[2]; t=p.read_text(encoding="utf-8"); assert sys.argv[3] in t, "anchor missing"; p.write_text(t.replace(sys.argv[3], sys.argv[4], 1), encoding="utf-8")' "$@"
}
mutate_section() {  # mutate_section <dir> <old> <new> — replace every <old> inside the skill's '## Event log' section only
  python3 -I -B -c 'import sys,pathlib; p=pathlib.Path(sys.argv[1])/"skills/agentic-backlog/SKILL.md"; t=p.read_text(encoding="utf-8"); a=t.index("\n## Event log\n"); b=t.index("\n## ", a+1); s=t[a:b]; assert sys.argv[2] in s, "anchor missing"; p.write_text(t[:a]+s.replace(sys.argv[2], sys.argv[3])+t[b:], encoding="utf-8")' "$@"
}
```

| Mutant | Mutation (on a fresh copy `D`) | Expected `event-log contract:` problem(s) in `python3 -I scripts/lint_plugin.py "$D"` |
|--------|--------------------------------|-------------------------------------------------------------|
| M1 source differs (SC-1, helper vs reference) | `scripts/agentic_events.py`: in the `SOURCES` tuple, `, "from-evidence")` → `)` | `'decision' to differs: helper [advisor-reviewed, from-input, self-decided], reference [advisor-reviewed, from-evidence, from-input, self-decided]` |
| M2 Reasons line missing (SC-1) | `references/event-log.md`: delete the whole line that starts ``- **Reasons:** `` (mutate the line plus its `\n` to empty) | `no '- **Reasons:**' line` (and `'needs-human' to differs`, from the same defect) |
| M3 overlap (SC-1) | `references/event-log.md`: `` `from-evidence` `` on the Sources line → `` `from-evidence`, `done` `` | `statuses overlap sources: [done]` (and `'decision' to differs`, from the same defect; no mention finding, because `` `done` `` is already named in the section by emission point 8) |
| M4 skill mention (SC-1) | `mutate_section "$D" '`known-issue`' 'known issue'` | `reason 'known-issue' not named in '## Event log'` |
| M5 marker (SC-1) | `mutate_section "$D" '`event: needs-human`' 'event needs-human'` | `type 'needs-human' has no 'event: needs-human' marker in '## Event log'` |
| M6 weakened clip (SC-2) | `scripts/agentic_events.py`: `if args.clip:` → `if False:` (the flag is still accepted but no longer clips; confirm the anchor occurs once) | `self-test H21-clip-length: …` and `self-test H22-clip-control: …` |
| M7 needs-human from (SC-2) | `scripts/agentic_events.py`: `"needs-human": ((None,), (ANY_REASON,), False)` → `"needs-human": ((ANY_STAGE, None), (ANY_REASON,), False)` | `self-test H20-needs-human-from: …` and `'needs-human' from differs` |

Defensive contract: n/a. This is a verification procedure and an evidence file; they expose no symbol.

**Implementation Notes:**
- Run the lint from the repository (`python3 -I scripts/lint_plugin.py "$D"`). The lint code is the delivered one, while every file it checks, including the helper it runs, is read from `$D`.
- If an anchor string is not found (the implementation worded something differently), pick the equivalent anchor in the delivered file. Record the actual mutation, and keep the intent (the same kind of drift).
- Each mutant MUST produce its expected problem(s). It may produce additional problems only if they follow from the same defect. Record every printed problem line per mutant.
- Remove each scratch dir after its run (`rm -rf "$D"`).
- **SC-6.** Run `git diff --numstat main -- scripts/lint_plugin.py` and paste its output: the deleted column is `0`. Also paste the hunk headers from `git diff -U0 main -- scripts/lint_plugin.py | grep '^@@'`. Every old-file start is > 30, so the module docstring is untouched.
- **Clean tree.**
  - Run `git status --porcelain > "$S/before.txt"`, then the lint, then `git status --porcelain > "$S/after.txt"`.
  - `cmp "$S/before.txt" "$S/after.txt"` exits 0, and `test ! -e scripts/__pycache__` succeeds.

**Done-when:**
- `python3 -I scripts/lint_plugin.py` exits 0 and prints `lint_plugin: 0 problem(s); plugin version 1.4.1`.
- `python3 -I -B -c "import ast; [ast.parse(open(p).read(), feature_version=(3, 8)) for p in ('scripts/lint_plugin.py', 'scripts/agentic_events.py')]"` exits 0.
- SC-6: the numstat deleted column is `0`, and no hunk starts at old line ≤ 30 (both pasted in `red-green.md`).
- The clean-tree comparison passes, and `grep -nE "import agentic_events|from agentic_events|importlib|runpy" scripts/lint_plugin.py` prints nothing.
- `red-green.md` `## Green` → `### Mutant demo` lists M1–M7, each with the mutation and the printed problem lines. Each expected problem appears.

---

## Step 3.3 — Green runs: the new case 3/3, the existing case, and the smoke gate

**Goal:** Prove SC-3, SC-4, SC-5 and NFR-1 with the runs named below, and persist the evidence.

**File(s):** `specs/decision-events/red-green.md` (append to `## Green`)

**Types/Signatures:**

Evidence layout appended to `red-green.md`:

```markdown
### workflow-status-lists-open-needs-human (SC-3, SC-4; 3 runs)
| Run | open-needs-human-listed | closed-by-block-not-listed | merged-not-listed | Cost |
|-----|-------------------------|----------------------------|-------------------|------|

### workflow-status-reads-event-log (SC-4 after; 1 run)
| Run | recent-activity-latest-event | log-state-disagreement | plugin-version | no-open-needs-human | Cost |
|-----|------------------------------|------------------------|----------------|---------------------|------|

### Smoke gate (SC-5)
<command> — <date> — <passed>/<total> cases — total cost
```

Defensive contract: n/a. This is an evidence file; it exposes no symbol.

**Implementation Notes:**
- Run these in order. The orchestrator runs the evals. Stop at the first unexpected failure and handle it as below.
  1. `claude plugin eval . --case workflow-status-lists-open-needs-human --ablation none --runs 3 --trust-plugin --no-publish --scaffold --keep-temp` → all three graders pass in 3/3.
  2. `claude plugin eval . --case workflow-status-reads-event-log --ablation none --runs 1 --trust-plugin --no-publish --scaffold` → all four graders pass.
  3. `claude plugin eval . --tag smoke --ablation none --runs 1 --trust-plugin --no-publish --scaffold --threshold 1` → every smoke case passes (the twelve existing ones plus the new one).
- **Cost check (NFR-1).** The new case's per-run cost from the report is ≤ ~$0.30. If it is above, record it. Lower `max_turns` only if the runs show wasted turns after the Result block; otherwise report it as a known issue.
- **If a green run fails:**
  - **`open-needs-human-listed` fails.** Read the transcript.
    - The skill did not run the step-6 Grep (for example it decided from the 10-line tail alone): strengthen step 6 in `skills/workflow-status/SKILL.md`, e.g. "this Grep is required even when the tail shows no needs-human line".
    - It ran the Grep but printed no line: strengthen the section-2 bullet ("print one line per open event, in exactly this form").
    - It printed the line but without the fixed phrase or in another form: strengthen the wording of the fixed form.
    
    Re-run with `--runs 3`.
  - **A negative grader fails** (a line carries `needs-human event open` with export-pdf, tag-filter, or one of the existing case's items). Read the line.
    - It is a negation or a "closed" remark ("no needs-human event open for export-pdf"): strengthen the bullet's ban on the phrase outside open-event lines.
    - The skill judged a closed event as open: strengthen step 6.3 (the last line whose `to` is a status other than `in-review`; `block` and `unblock` close).
    
    Re-run.
  - **A grader fails although the final message visibly contains the expected line.** The pattern is the defect.
    - Fix it with the same strictness.
    - Re-run the offline Python/Node checks of Step 1.2.
    - Record the old and new pattern in `red-green.md`.
    - Confirm, by reading the red transcript, that the red result still holds for the fixed pattern.
    - Re-run.
  - **An existing smoke case fails.** Re-run that case once to rule out flakiness. Record both results. If it still fails and none of its inputs changed in this item, report a persistent failure as a known issue. Do not change existing cases, other than the one grader file this item adds.
- Never edit a grader to accept output the spec does not describe, and never weaken a self-test.
- If the executing session cannot run `claude plugin eval`, record each run as `not run — <reason>`. Mark SC-3, SC-4 and SC-5 as unproven in the criteria table and report them as known issues.

**Done-when:**
- `python3 -I scripts/lint_plugin.py` exits 0.
- `red-green.md` `## Green` contains:
  - 3/3 passes for all three graders of the new case, with per-run cost;
  - the existing case with all four graders passing;
  - the smoke gate with every case passing.
  
  Or the `not run` entries described above.

---

## Step 3.4 — SC-7 (no added conflict with PR #14), the change set and the criteria table

**Goal:** Prove SC-7 against PR #14 and that only the planned files changed. Close the evidence file with the criteria table SC-1…SC-8.

**File(s):** `specs/decision-events/red-green.md` (append `## Green` → `### SC-7` and `### Criteria`)

**Types/Signatures:**

SC-7 procedure (bash, run from the repository root). It writes git objects only, never a ref, the index, the working tree or a branch:

```bash
S=${CLAUDE_JOB_DIR:-$HOME/.cache}/tmp/decision-events
mkdir -p "$S"
git fetch origin main                             # if this fails: record "SC-7 not run — fetch failed: <error>" and stop
# Is PR #14 merged? Prefer gh; a missing PR branch (deleted after merge) also means merged; the ancestor test
# is the last fallback (it misses a squash merge, so it is used only when gh is unavailable and the branch exists).
MERGED=no
if state=$(gh pr view 14 --json state -q .state 2>/dev/null); then
  [ "$state" = "MERGED" ] && MERGED=yes
  [ "$MERGED" = no ] && { git fetch origin agent/P150-state || MERGED=yes; }
elif ! git fetch origin agent/P150-state; then
  MERGED=yes
elif git merge-base --is-ancestor origin/agent/P150-state origin/main; then
  MERGED=yes
fi
echo "PR #14 merged: $MERGED"
# The delivered tree as a commit object. Use HEAD only when the unit is already committed (git status shows
# no change in the files of this item); otherwise use a dangling stash commit of the working tree.
# `git stash create` stores tracked changes only and creates no ref (refs/stash is not touched). The new,
# untracked files of this item (the eval case, the spec folder) are new paths that PR #14 does not touch,
# so they cannot conflict.
W=$(git stash create); W=${W:-HEAD}
paths() {  # paths <ours> <theirs> — print the conflicted paths that git merge-tree lists (lines after the tree id, up to the first blank line)
  git merge-tree --write-tree --name-only "$1" "$2" | awk 'NR==1{next} /^$/{exit} {print}' | sort
}
if [ "$MERGED" = yes ]; then
  # PR #14 is already merged: the delivered tree must merge cleanly with main.
  git merge-tree --write-tree origin/main "$W" > /dev/null; echo "merged-case exit=$?"   # expected 0
else
  paths origin/agent/P150-state "$W"         > "$S/sc7-head.txt"
  paths origin/agent/P150-state origin/main  > "$S/sc7-base.txt"
  grep -qx 'skills/workflow-status/SKILL.md' "$S/sc7-head.txt" && echo "SC-7a FAIL" || echo "SC-7a ok"
  comm -23 "$S/sc7-head.txt" "$S/sc7-base.txt" | grep . && echo "SC-7b FAIL" || echo "SC-7b ok"
fi
git diff main -- CLAUDE.md | grep -q . && echo "SC-7c FAIL (CLAUDE.md)" || echo "SC-7c CLAUDE.md ok"
diff <(git show main:README.md | grep -E '^\*\*Report sections:\*\*|^- \*\*Lint:\*\*') \
     <(grep -E '^\*\*Report sections:\*\*|^- \*\*Lint:\*\*' README.md) > /dev/null && echo "SC-7c README ok" || echo "SC-7c FAIL (README)"
```

Change-set check:

```bash
git status --porcelain
git diff --stat main -- CLAUDE.md .claude-plugin/plugin.json agentic-backlog.yaml agents/ templates/   # expected: empty
```

Criteria table appended to `red-green.md`:

```markdown
### Criteria
| # | Red observed | Green observed | Evidence section |
|---|--------------|----------------|------------------|
| SC-1 | L0, Le1–Le4 failed (Le5 non-vacuity shown) | lint 0; Le1–Le5 pass; mutants M1–M5 | Lint (Step 1.1), Lint trajectory, Mutant demo |
| SC-2 | H16–H23 failed | H16–H23 pass; fixture replay 28/28; M6–M7 caught | Lint (Step 1.1), Lint trajectory, Mutant demo |
| SC-3 | open-needs-human-listed failed | 3/3 | workflow-status-lists-open-needs-human |
| SC-4 | negatives passed before (guards) | negatives passed after | both eval sections |
| SC-5 | n/a | lint 0; smoke gate | Smoke gate |
| SC-6 | n/a | 0 deleted lines; no hunk ≤ line 30 | SC-6 |
| SC-7 | n/a | 7a, 7b, 7c ok (or the merged case exit 0) | SC-7 |
| SC-8 | n/a | emission points 13 and 14; walk table | SC-8 emission walk |
```

Defensive contract: n/a. This is a verification procedure and an evidence file; they expose no symbol.

**Implementation Notes:**
- **Exit status of `git merge-tree`.** Exit 1 is expected in the open-PR branch: PR #14 already conflicts with `main` in `CLAUDE.md`, `README.md`, `scripts/lint_plugin.py` and `skills/agentic-backlog/SKILL.md` (the baseline, spec §1.1). Only the path sets are compared. Do not treat exit 1 as a failure there.
- **Expected result** (open-PR branch):
  - `sc7-head.txt` lists a subset of the baseline `CLAUDE.md`, `README.md`, `scripts/lint_plugin.py`, `skills/agentic-backlog/SKILL.md`. `CLAUDE.md` is listed only because the baseline already conflicts there; this item does not touch it.
  - It does not list `skills/workflow-status/SKILL.md`, `references/event-log.md` or `scripts/agentic_events.py`.
- **If SC-7a fails** (`skills/workflow-status/SKILL.md` conflicts), check that the two insertions of Step 2.5 are separated from PR #14's hunks (step-1 bullets, the Blocked bullet, the new section 8 after section 7) by unchanged lines. Move nothing outside spec §4.1 F; report the conflict instead.
- **If SC-7b fails** (a path outside the baseline), report it with the path. Do not edit PR #14's files to "fix" it.
- **Allowed change set** (`git status --porcelain`):
  - modified: `scripts/lint_plugin.py`, `scripts/agentic_events.py`, `references/event-log.md`, `skills/agentic-backlog/SKILL.md`, `skills/workflow-status/SKILL.md`, `README.md`;
  - untracked: `evals/workflow-status-lists-open-needs-human/`, `evals/workflow-status-reads-event-log/graders/no-open-needs-human.md`, `specs/decision-events/`.
  
  Anything else (other than ignored `evals/results/` and the uncommitted `docs/`) is reverted or reported.
- Name no other repository in the evidence: refer to PR #14 by number only.

**Done-when:**
- The SC-7 procedure prints `SC-7a ok`, `SC-7b ok`, `SC-7c CLAUDE.md ok` and `SC-7c README ok` (or, if PR #14 is merged, `merged-case exit=0` and both 7c lines). Its output, the two path lists and the commit used (`HEAD` or the stash commit id) are pasted in `red-green.md` under `### SC-7`. Or `SC-7 not run — <reason>` is recorded and reported as a known issue.
- `git diff --stat main -- CLAUDE.md .claude-plugin/plugin.json agentic-backlog.yaml agents/ templates/` is empty. `git status --porcelain` shows only the allowed change set above.
- `red-green.md` ends with the filled `### Criteria` table for SC-1…SC-8.
- `python3 -I scripts/lint_plugin.py` exits 0.
