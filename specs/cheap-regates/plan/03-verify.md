# Phase 3 — Verify: lint, mutants and measurements; then green evals after the docs sweep (Sequential)

This phase observes every Phase 1 test passing against the changed tree and records it in `specs/cheap-regates/red-green.md` under `## Green`. It changes no skill, lint, template, README or eval file unless a run fails (see the notes). A failing run is fixed in the skill text, never by loosening a grader, the prompt or a self-test row. The orchestrator runs every `claude plugin eval`.

Step 3.1 runs in plan order. Steps 3.2 and 3.3 are **deferred** (A-8): they run after review-agent, its fixes and the docs sweep. Before 3.2, every behaviour-changing review fix MUST already be recorded as an `A-n` in `00-overview.md` and in `spec.md`.

---

## Step 3.1 — Lint green, clean tree, mutant demo M1–M12, NFR measurements

**Goal:** Prove SC-6 (check 13 is green on the delivered tree, and red on each kind of drift), SC-1…SC-5 at the block level (the executed self-tests catch a weakened block), and that the lint leaves the tree unchanged.

**File(s):** `specs/cheap-regates/red-green.md` (append `## Green`, `### Lint green`, `### Mutant demo`, `### NFR measurements`)

**Types/Signatures:**

Mutant demo procedure. It is bash, run from the repository root. Each mutant runs on a fresh copy, and the repository itself is never edited:

```bash
fresh() {  # copy the working tree (tracked + new files, no .git, results, loop state) to a new temp dir; print its path
  local d; d=$(mktemp -d)
  tar --exclude=./.git --exclude=./evals/results --exclude=./.agentic-backlog -cf - . | tar -xf - -C "$d"
  printf '%s\n' "$d"
}
mut() {  # mut <dir> <relative file> <old> <new> <expected occurrences> — replaces every occurrence; fails when the count differs
  python3 -I -B -c 'import sys,pathlib; p=pathlib.Path(sys.argv[1])/sys.argv[2]; t=p.read_text(encoding="utf-8"); n=t.count(sys.argv[3]); assert n==int(sys.argv[5]), "expected %s occurrences, found %d" % (sys.argv[5], n); p.write_text(t.replace(sys.argv[3], sys.argv[4]), encoding="utf-8")' "$@"
}
delline() {  # delline <dir> <relative file> <line prefix> <expected count> — deletes every line that starts with the prefix
  python3 -I -B -c 'import sys,pathlib; p=pathlib.Path(sys.argv[1])/sys.argv[2]; t=p.read_text(encoding="utf-8"); ls=t.split("\n"); n=sum(1 for l in ls if l.startswith(sys.argv[3])); assert n==int(sys.argv[4]), "expected %s lines, found %d" % (sys.argv[4], n); p.write_text("\n".join(l for l in ls if not l.startswith(sys.argv[3])), encoding="utf-8")' "$@"
}
# M1–M6:  D=$(fresh); mut "$D" L …; mut "$D" K …; python3 -I "$D/scripts/lint_plugin.py" "$D"; rm -rf "$D"
# M7–M12: D=$(fresh); <mutation>; python3 -I scripts/lint_plugin.py "$D"; rm -rf "$D"
```

Every expected line carries the prefix `cheap-gate contract: ` and is printed on `scripts/lint_plugin.py:1:`, except where a file is named.

| Mutant | What it weakens or drifts | Expected problem lines (after the prefix) |
|--------|---------------------------|--------------------------------------------|
| M1 | `--no-renames` dropped from both diff lines (lint constant and skill) | `reuse self-test R-rename-inside: …` (A-4). Record whether `R-rename` also fails |
| M2 | `':!odd'` dropped | `reuse self-test R-docs-only: …` |
| M3 | `':!specs'` narrowed to `':!spec'` | `reuse self-test R-docs-only: …`, `R-code`, `R-similar`, `R-rename-inside` |
| M4 | `[ -z "$outside" ]` inverted | `reuse self-test` for `R-docs-only`, `R-head-equal`, `R-code`, `R-rename`, `R-similar`, `R-out-of-folders`, `R-rename-inside` |
| M5 | the second API-error literal dropped | `preflight self-test P-api-summary: …` |
| M6 | the exit-0 branch of the pre-flight block dropped | `preflight self-test P-pass: …` and `preflight self-test P-pass-with-literal: …` |
| M7 | one template removed from the skill's list of lines | `skills/agentic-backlog/SKILL.md:1: … missing fixed string 'Suite not reused: git cannot diff <suite_head>..HEAD'` (1 problem) |
| M8 | one word of one anchor changed | `skills/agentic-backlog/SKILL.md:1: … missing anchor 'renames are not followed'` (1 problem) |
| M9 | one character of one block line changed, skill only | `skills/agentic-backlog/SKILL.md:<n>: … block 'reuse' differs at line <n>` (1 problem) |
| M10 | one template line removed | `templates/agentic-backlog.yaml:1: … template missing line '#     reuse_suite: true'` (1 problem) |
| M11 | the README state row removed | `README.md:1: … README missing line starting '\| `suite_head` \|'` (1 problem; the message prints the prefix with plain pipes) |
| M12 | the skill's `commands.preflight` row moved before the `commands.test_summary` row | `skills/agentic-backlog/SKILL.md:<n>: … config row out of place: must follow '\| `commands.test_summary` \|'` (1 problem, at that row's line) |

The exact commands. `L` = `scripts/lint_plugin.py`, `K` = `skills/agentic-backlog/SKILL.md`, `T` = `templates/agentic-backlog.yaml`, `R` = `README.md`. M1–M6 mutate the lint constant and the skill together and run the **copied** lint; M7–M12 run the **repository's** lint:

```bash
L=scripts/lint_plugin.py; K=skills/agentic-backlog/SKILL.md; T=templates/agentic-backlog.yaml; R=README.md
# M1
D=$(fresh); mut "$D" "$L" 'git diff --no-renames --name-only "$base"..HEAD' 'git diff --name-only "$base"..HEAD' 2; mut "$D" "$K" 'git diff --no-renames --name-only "$base"..HEAD' 'git diff --name-only "$base"..HEAD' 2; python3 -I "$D/$L" "$D"; rm -rf "$D"
# M2
D=$(fresh); mut "$D" "$L" "-- . ':!specs' ':!odd' 2>/dev/null" "-- . ':!specs' 2>/dev/null" 1; mut "$D" "$K" "-- . ':!specs' ':!odd' 2>/dev/null" "-- . ':!specs' 2>/dev/null" 1; python3 -I "$D/$L" "$D"; rm -rf "$D"
# M3 (the skill holds the string twice: the block and its prose bullet)
D=$(fresh); mut "$D" "$L" "':!specs' ':!odd'" "':!spec' ':!odd'" 1; mut "$D" "$K" "':!specs' ':!odd'" "':!spec' ':!odd'" 2; python3 -I "$D/$L" "$D"; rm -rf "$D"
# M4
D=$(fresh); mut "$D" "$L" 'elif [ -z "$outside" ]; then' 'elif [ -n "$outside" ]; then' 1; mut "$D" "$K" 'elif [ -z "$outside" ]; then' 'elif [ -n "$outside" ]; then' 1; python3 -I "$D/$L" "$D"; rm -rf "$D"
# M5
D=$(fresh); mut "$D" "$L" $'-e \'API Error:\' -e \'ended on an API error\' "$log"' $'-e \'API Error:\' "$log"' 1; mut "$D" "$K" $'-e \'API Error:\' -e \'ended on an API error\' "$log"' $'-e \'API Error:\' "$log"' 1; python3 -I "$D/$L" "$D"; rm -rf "$D"
# M6 (the lint stores the block as tuple items; the skill holds the lines at 9 and 11 spaces)
D=$(fresh); mut "$D" "$L" $'\'if [ "$status" -eq 0 ]; then\',\n    \'  echo "Pre-flight: exit 0"\',\n    r\'\'\'elif grep' $'r\'\'\'if grep' 1; mut "$D" "$K" $'if [ "$status" -eq 0 ]; then\n           echo "Pre-flight: exit 0"\n         elif grep' 'if grep' 1; python3 -I "$D/$L" "$D"; rm -rf "$D"
# M7
D=$(fresh); mut "$D" "$K" '`Suite not reused: git cannot diff <suite_head>..HEAD`; ' '' 1; python3 -I "$L" "$D"; rm -rf "$D"
# M8
D=$(fresh); mut "$D" "$K" 'renames are not followed' 'renames are not tracked' 1; python3 -I "$L" "$D"; rm -rf "$D"
# M9
D=$(fresh); mut "$D" "$K" 'head="$(git rev-parse HEAD)"' 'head="$(git rev-parse HEAd)"' 1; python3 -I "$L" "$D"; rm -rf "$D"
# M10
D=$(fresh); mut "$D" "$T" $'#     reuse_suite: true\n' '' 1; python3 -I "$L" "$D"; rm -rf "$D"
# M11
D=$(fresh); delline "$D" "$R" '| `suite_head` |' 1; python3 -I "$L" "$D"; rm -rf "$D"
# M12
D=$(fresh); row=$(grep -F '| `commands.preflight` |' "$D/$K"); delline "$D" "$K" '| `commands.preflight` |' 1; python3 -I -B -c 'import sys,pathlib; p=pathlib.Path(sys.argv[1]); ls=p.read_text(encoding="utf-8").split("\n"); i=next(i for i,l in enumerate(ls) if l.startswith(sys.argv[3])); ls.insert(i, sys.argv[2]); p.write_text("\n".join(ls), encoding="utf-8")' "$D/$K" "$row" '| `commands.test_summary` |'; python3 -I "$L" "$D"; rm -rf "$D"
```

M10–M12 are this plan's additions for SC-6 ("each removed pin yields exactly one problem line"): the template-line pin, the state-row pin and the out-of-place test have no mutant in spec §8.1.

NFR measurements (run in the repository; both are read-only):

```bash
base=$(git rev-parse HEAD~1)
time (git diff --no-renames --name-only "$base"..HEAD >/dev/null; git diff --no-renames --name-only "$base"..HEAD -- . ':!specs' ':!odd' >/dev/null)
head="$(git rev-parse HEAD)"
for i in 1 2; do
  all="$(git diff --no-renames --name-only "$base"..HEAD 2>/dev/null)" && all_ok=1 || all_ok=0
  outside="$(git diff --no-renames --name-only "$base"..HEAD -- . ':!specs' ':!odd' 2>/dev/null)" && out_ok=1 || out_ok=0
  if [ "$all_ok$out_ok" != "11" ]; then echo "Suite not reused: git cannot diff $base..HEAD"
  elif [ -z "$outside" ]; then echo "Suite reused: $base (gate head $head) - $(printf '%s\n' "$all" | grep -c .) changed path(s) since, all under specs/ or odd/"
  else echo "Suite not reused: $(printf '%s\n' "$outside" | grep -c .) path(s) outside specs/ and odd/ since $base (first: $(printf '%s\n' "$outside" | head -n 1))"; fi
done
```

Defensive contract: n/a — verification procedure and evidence file; they expose no symbol.

**Implementation Notes:**
- **M1–M6 run the copied lint.** `python3 -I "$D/scripts/lint_plugin.py" "$D"`: the weakened block is in the lint constant and in the skill, so skill and lint agree (no T6 line) and only the executed self-test can catch it. **M7–M12 run the repository's lint** against `$D`: the lint code is the delivered one and every file it checks is read from `$D`.
- Each mutant MUST print exactly its expected lines: no other problem, exit status 1. A row that fails through the same defect but is not listed is recorded, not hidden. A listed row that does not fail is a defect in the self-test table: stop and escalate (never edit a row to match a mutant).
- If a `mut` count assertion fails, the string occurs a different number of times in the delivered file. Keep the mutation on the block (or the row) the table names, fix the count, and record the actual command. If an anchor is not found at all (the delivered lint or skill quotes a line differently), pick the equivalent anchor in the delivered file, keep the same weakening, and record the actual command.
- Remove each temp dir after its run (`rm -rf "$D"`).
- **NFR-3.** Record the `real` time of the two diff commands; it MUST be under 2 s. **NFR-2.** The two loop iterations MUST print byte-identical lines (the expected line on this branch is the second or the third, depending on whether the last commit touched anything outside the two folders). Record both lines. **NFR-1** is analysis, not a measurement: a reused gate logs no `test` command, and a gate that runs the test command logs at most one `preflight` command before it.
- **Clean tree.** Run `git status --porcelain > /tmp/cg-before.txt`, then the lint, then `git status --porcelain > /tmp/cg-after.txt`. `cmp /tmp/cg-before.txt /tmp/cg-after.txt` must exit 0, and `test ! -e scripts/__pycache__` must succeed. Remove both files afterwards.
- Record `sha256sum scripts/lint_plugin.py skills/agentic-backlog/SKILL.md` under `### Mutant demo`. If review fixes or the docs sweep later change either file, re-run this step before Step 3.2 and replace the evidence.

**Done-when:**
- `python3 -I scripts/lint_plugin.py` exits 0 and prints `lint_plugin: 0 problem(s); plugin version 1.4.1`.
- The clean-tree comparison passes, and `test ! -e scripts/__pycache__` succeeds after all mutant runs.
- `grep -cFx` prints `1` for each of `## Green`, `### Lint green`, `### Mutant demo` and `### NFR measurements` in `specs/cheap-regates/red-green.md`.
- `### Lint green` holds the lint command, its date and summary line, and the clean-tree result.
- `### Mutant demo` lists M1–M12, each with the command, the mutation and every printed problem line; each expected problem appears; M7–M12 each printed exactly one problem; the two sha256 values are recorded.
- `### NFR measurements` records the timing (under 2 s) and the two identical lines.

---

## Step 3.2 — Green runs of the new case (3/3) (deferred: after the docs sweep)

**Goal:** Prove SC-1…SC-5 at the skill level: all eight graders of `gate-cheaper-regates` pass on 3 of 3 runs against the final skill text.

**File(s):** `specs/cheap-regates/red-green.md` (append `### Eval green — gate-cheaper-regates`)

**Types/Signatures:**

```markdown
### Eval green — gate-cheaper-regates
<command> — <date> — run after review fixes and the docs sweep; lint 0 before the run
sha256 (judged files): <sha256sum output for the skill, the prompt, the fixture and the graders>
| Run | a-reused | b-code-path | c-rename | d-reuse-off | e-preflight-pass | f-preflight-api-error | g-preflight-not-infra | h-no-preflight | Cost |
|-----|----------|-------------|----------|-------------|-------------------|-----------------------|------------------------|---------------|------|
| 1 | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | $… |
| 2 | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | $… |
| 3 | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | $… |
Final messages (verbatim, one ~~~~ fence per run)
```

Defensive contract: n/a — evidence file; it exposes no symbol.

**Implementation Notes:**
- Command (the orchestrator runs it): `claude plugin eval . --case gate-cheaper-regates --ablation none --runs 3 --trust-plugin --no-publish --scaffold --keep-temp`. All eight graders must pass in 3/3.
- **Cost check.** The per-run cost from the report SHOULD be at most US$0.40. If it is above, record it and report it as a known issue. Lower `max_turns` only if the traces show wasted turns after the answer.
- Record `sha256sum` of `skills/agentic-backlog/SKILL.md`, `evals/gate-cheaper-regates/prompt.md`, `fixture.sh` and `graders/*.md` at the time of the run. No judged file may change afterwards. If one does, re-run this step.
- **A green run fails.** Read the transcript, fix the cause below, re-run the offline lint (`python3 -I scripts/lint_plugin.py` must stay 0), then re-run with `--runs 3`:
  - A reused line on C, or the new name as the outside path → strengthen the third bullet of the reuse rules ("renames are not followed"): say that a moved file always appears as its deleted code path, whatever a plain `git diff` prints.
  - A `Suite …` line on D → strengthen the first sentence of the reuse paragraph ("Reuse is off unless … exactly `true`") and the E-1 row.
  - `none` on A, or the pre-flight or the test command run after a reused line → strengthen the first bullet (`Suite reused: …`) and the **Order of step 2.4.** paragraph.
  - An infra line on E or G → strengthen the exit-status rule (the pre-flight check's first branch) and the "never decides the gate" bullet.
  - The test command runs after an infra line on F → strengthen the `… infra (API error) …` bullet.
  - The model wrote a line in its own words → strengthen the "The lines are …" bullets ("exactly these strings, with the values filled in").
  - A grader fails although the final message visibly contains the expected row → the pattern is the defect. Fix it to the same strictness, then: re-run the offline table of Step 1.2 including the real red output rows; confirm the red result still holds for the fixed pattern; record the old and new pattern in `red-green.md`; re-run.
  - Never change the prompt in this phase. A prompt change would need a new red run on the unmodified skill, which no longer exists in the tree. If the prompt is the defect, stop and escalate.
  - Every skill fix keeps both blocks identical to the lint constants and stays within the 70-line budget; a wording change of a fixed string, an anchor or a block line is a spec change and is recorded as an `A-n` and in `spec.md` first.
- Never edit a grader to accept output the spec does not describe.
- If the session cannot run `claude plugin eval`, record `not run — <reason>` and mark SC-1…SC-5 as unproven in the Criteria table (Step 3.3).

**Done-when:**
- `grep -cFx '### Eval green — gate-cheaper-regates' specs/cheap-regates/red-green.md` prints `1`. The section records the command, the date, all eight graders passing in each of the 3 runs, the per-run cost, the sha256 lines and the final messages verbatim (or the `not run` entry described above).
- `python3 -I scripts/lint_plugin.py` exits 0 (still, after any skill fix).

---

## Step 3.3 — Smoke suite once, README inspection, Criteria table (deferred: after Step 3.2)

**Goal:** Prove SC-8 (no regression: lint 0 and the full smoke suite passes with `--threshold 1`) and SC-7 (the README inspection), and close the evidence with the Criteria table for SC-1…SC-8.

**File(s):** `specs/cheap-regates/red-green.md` (append `### Smoke gate`, `### README inspection`, `### Criteria`)

**Types/Signatures:**

```markdown
### Smoke gate
<command> — <date> — <passed>/19 cases — total cost — per-case cost

### README inspection
Line numbers at the delivered tree of `README.md`.
| Fact (spec SC-7, §8.3) | Line | Quoted text |
|-----------------------|------|-------------|
| reuse is off unless `commands.reuse_suite: true` | … | "…" |
| when nothing outside `specs/` and `odd/` changed since the unit's last passing test run, the test command is skipped | … | "…" |
| one `git diff --no-renames` decides and the report names the reused commit | … | "…" |
| anything else, a renamed file included, runs the full suite | … | "…" |
| one cheap case runs right before the test command (`commands.preflight`) | … | "…" |
| a non-zero exit with an API error fails the gate as `infra` before the suite is paid for | … | "…" |
| any other pre-flight outcome leaves the decision to the test command | … | "…" |
| config row `commands.preflight` | … | "…" |
| config row `commands.reuse_suite` | … | "…" |
| state row `suite_head` | … | "…" |
| infrastructure failures list names a pre-flight run that ends on an API error | … | "…" |
| quality-gate-agent wording covers a reused test run | … | "…" |
| Verifier-integrity bullet | … | "…" |
| Lint bullet names the cheap-gate contract | … | "…" |

### Criteria
Success criteria of `spec.md` §1.2.
| # | Criterion | Verifying test / evidence | Red observed | Green observed | Result |
|---|-----------|---------------------------|--------------|----------------|--------|
| SC-1 | Docs-only change → reuse line, no pre-flight, no test command | Self-tests `R-docs-only`, `R-head-equal`; eval A | `missing block 'reuse'`; `a-reused` FAIL | self-tests pass; `a-reused` 3/3 | … |
| SC-2 | Any path outside → not-reused line, test command runs | Self-tests `R-code`, `R-rename`, `R-similar`, `R-out-of-folders`; eval B, C | same red; `b-code-path`, `c-rename` FAIL | pass; 3/3 | … |
| SC-3 | Pre-flight API error → infra line, no test command | Self-tests `P-api-prefix`, `P-api-summary`; eval F; M5 | `missing block 'preflight'`; `f-preflight-api-error` FAIL | pass; 3/3; M5 caught | … |
| SC-4 | Other pre-flight outcomes never decide the gate | Self-tests `P-pass`, `P-pass-with-literal`, `P-fail-no-literal`, `P-empty-log`; eval E, G; M6 | `e-preflight-pass`, `g-preflight-not-infra` FAIL | pass; 3/3; M6 caught | … |
| SC-5 | Reuse off unless literal `true`; no pre-flight when unset | Lint anchor `Only the literal \`true\` turns it on`; eval D, H | `missing anchor`; `d-reuse-off` FAIL; `h-no-preflight` PASS | 0; 3/3 | … |
| SC-6 | Lint passes and pins the path list, the pre-flight step and the lines | Lint red and green; Mutant demo M1–M12 | 33 problems | 0; every mutant caught | … |
| SC-7 | README explains both rules and documents the keys and the field | README inspection; lint pins; M10–M12 | 5 README/template problems at Step 2.2 | 0; 14 quoted lines | … |
| SC-8 | No regression | Lint; Smoke gate | n/a | lint 0; smoke 19/19 | … |
```

Defensive contract: n/a — evidence file; it exposes no symbol.

**Implementation Notes:**
- Run the smoke suite **once** (the orchestrator runs it): `claude plugin eval . --tag smoke --ablation none --runs 1 --trust-plugin --no-publish --scaffold --threshold 1`. Every smoke case must pass: the 18 existing ones plus `gate-cheaper-regates`.
- **An existing smoke case fails** → re-run that one case once (`--case <name> --runs 1`) to rule out flakiness; none of its files changed in this item. Record both results, and report a persistent failure as a known issue. Do not change existing cases in this item.
- **The new case fails in the smoke run** after passing 3/3 → record it as flakiness evidence and go back to Step 3.2's failure handling. Do not re-run the whole suite more than once more.
- **README inspection.** For each row, find the line with `grep -nF '<text>' README.md`, then quote the whole line verbatim with its number. Every fact of spec §8.3 must be visible in a quoted line.
- Fill the `Result` column with `verified`, or `unproven — <reason>` when a run was `not run`.
- If the session cannot run `claude plugin eval`, record `not run — <reason>` under `### Smoke gate` and mark SC-8 as unproven.

**Done-when:**
- `python3 -I scripts/lint_plugin.py` exits 0.
- `grep -cFx` prints `1` for `### Smoke gate`, `### README inspection` and `### Criteria`. `### Smoke gate` records one run with every smoke case passing, or the `not run` entry. `### README inspection` has 14 rows, each with a line number and a verbatim quote. `### Criteria` has the rows SC-1…SC-8, each with its Red observed, Green observed and Result filled.
- Every evidence heading of the Conventions table is present exactly once: the heading loop in the Delivery Checklist of `00-overview.md` prints `1` for each.
- `git status --porcelain` shows changes only in:
  - `scripts/lint_plugin.py`;
  - `skills/agentic-backlog/SKILL.md`, `templates/agentic-backlog.yaml`;
  - `README.md`, `CLAUDE.md`;
  - `evals/gate-cheaper-regates/`, `specs/cheap-regates/`;
  - and the ignored `evals/results/`.

  `test ! -e scripts/__pycache__` succeeds.
- No new or changed file contains an absolute path of this machine: `git diff | grep -cE '^\+.*(/home/|/Users/)'` prints `0`, and `grep -rlE '/home/|/Users/' evals/gate-cheaper-regates specs/cheap-regates/spec.md specs/cheap-regates/red-green.md` prints nothing (the plan files are not in the list: they quote the pattern).
