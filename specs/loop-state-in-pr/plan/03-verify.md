# Phase 3 — Verify: lint and mutants, then green evals after the docs sweep (Sequential)

This phase observes every Phase 1 test passing and records it under `## Green` in `specs/loop-state-in-pr/red-green.md`. It changes no deliverable unless a run fails, and then only per the notes below and A-9.

Step 3.1 runs in plan order. Steps 3.2 and 3.3 are **deferred** (A-8): they run after review-agent, its fixes and the docs sweep, and the orchestrator runs every eval. Before 3.2, every behaviour-changing review fix MUST already be recorded as an `A-n` in `00-overview.md` and in `spec.md`.

---

## Step 3.1 — Lint green, clean tree, mutant demo M1–M8

**Goal:** Prove SC-1 and SC-3 statically. Check 12 is green on the delivered tree and reports exactly one problem for each of the spec's 8 mutants.

**File(s):** `specs/loop-state-in-pr/red-green.md` (append `## Green`, `### Lint green`, `### Mutant demo`)

**Types/Signatures:**

```bash
fresh() {  # copy the working tree (no .git, results, loop state) to a new temp dir; print its path
  local d; d=$(mktemp -d)
  tar --exclude=./.git --exclude=./evals/results --exclude=./.agentic-backlog -cf - . | tar -xf - -C "$d"
  printf '%s\n' "$d"
}
mutate() {  # mutate <dir> <relative file> <old> <new> — replaces EVERY occurrence; fails if <old> is absent
  python3 -I -B -c 'import sys,pathlib; p=pathlib.Path(sys.argv[1])/sys.argv[2]; t=p.read_text(encoding="utf-8"); assert sys.argv[3] in t, "anchor missing"; p.write_text(t.replace(sys.argv[3], sys.argv[4]), encoding="utf-8")' "$@"
}
mutate_section() {  # mutate_section <dir> <file> <old> <new> <from heading> <to heading> — replaces only between the two heading lines
  python3 -I -B -c 'import sys,pathlib; p=pathlib.Path(sys.argv[1])/sys.argv[2]; t=p.read_text(encoding="utf-8"); a=t.index("\n"+sys.argv[5]+"\n"); b=t.index("\n"+sys.argv[6]+"\n", a); s=t[a:b]; assert sys.argv[3] in s, "anchor missing in section"; p.write_text(t[:a]+s.replace(sys.argv[3], sys.argv[4])+t[b:], encoding="utf-8")' "$@"
}
# per mutant:  D=$(fresh); <mutation>; python3 -I scripts/lint_plugin.py "$D"; rm -rf "$D"
```

`AB` = `skills/agentic-backlog/SKILL.md`, `WS` = `skills/workflow-status/SKILL.md`, `P` = `loop-state contract: ` in the expected lines. Line numbers are those of the as-specified tree (File source heading 78, example line 112); a recorded review fix may shift them, which is fine as long as each mutant prints exactly one check-12 line at the example line or heading line.

The exact mutation commands (run from the repository root; each in its own `D=$(fresh)` … `rm -rf "$D"`):

```bash
AB=skills/agentic-backlog/SKILL.md; WS=skills/workflow-status/SKILL.md
# M1 key dropped
mutate "$D" "$AB" '"blocked_at":"2026-12-11T09:40:00Z",' ''
# M2 broken JSON
mutate "$D" "$AB" '"failed_stage":null} -->' '"failed_stage":null -->'
# M3 row renamed
mutate "$D" "$AB" '| Edit PR body |' '| Update PR body |'
# M4 trust triple narrowed (every occurrence: Unblock bullet and Step 1b pre-step)
mutate "$D" "$AB" '`OWNER`, `MEMBER` or `COLLABORATOR`' '`OWNER` or `MEMBER`'
# M5 goal changed
mutate "$D" "$WS" 'or stop after 30 turns' 'or stop after 20 turns'
# M6 heading renamed
mutate "$D" "$WS" '### 8. Handoff summary' '### 8. Handoff'
# M7 README marker dropped
mutate "$D" README.md '<!-- agentic-backlog-state ' '<!-- state '
# M8 marker gone from the File source section only
mutate_section "$D" "$AB" '<!-- agentic-backlog-state ' '<!-- loop-state ' '### File source' '### GitHub source'
```

| Mutant | Expected output (exactly one problem, then `lint_plugin: 1 problem(s); plugin version 1.4.1`, exit 1) |
|--------|-----------------------------------------------------------------------------------------------------|
| M1 | `AB:112: P state block example keys (version, item, status, method, artifacts, outcome, branch, pr, attempts, block_kind, guidance, refine_pending, failed_stage) do not equal (version, item, status, method, artifacts, outcome, branch, pr, attempts, block_kind, blocked_at, guidance, refine_pending, failed_stage)` |
| M2 | `AB:112: P state block example is not a JSON object` |
| M3 | `AB:1: P Remote operations has no '\| Edit PR body \|' row with a REST fallback ('gh api')` |
| M4 | ``AB:1: P missing fixed string '`OWNER`, `MEMBER` or `COLLABORATOR`'`` |
| M5 | `WS:1: P missing fixed string '/goal Run /agentic-backlog once per turn until a tick reports Status IDLE, STOPPED or ERROR, or stop after 30 turns'` |
| M6 | `WS:1: P no '### 8. Handoff summary' heading` |
| M7 | `README.md:1: P README does not mention '<!-- agentic-backlog-state '` |
| M8 | `AB:78: P '### File source' section does not mention '<!-- agentic-backlog-state '` (rows 4–6 are skipped) |

(`\|` in the M3 cell is a literal `|`.) All 8 mutants were reproduced with exactly these single lines while planning, on a temp copy with the prototype check 12 and the applied §3.4 diff.

Defensive contract: n/a. This is a verification procedure and an evidence file; it exposes no symbol.

**Implementation Notes:**
- Run the delivered lint against `$D`. Never edit the repository; delete each `$D` after its run.
- Each mutant must print exactly its line and the summary `lint_plugin: 1 problem(s); plugin version 1.4.1`, and exit 1: no other problem from any check. Record the command, the mutation and every printed line.
- **Lint green:** `python3 -I scripts/lint_plugin.py` prints `lint_plugin: 0 problem(s); plugin version 1.4.1`. Also record, for each of the three files, that `git apply --check -R --include='<file>' "$SPEC_DIFF"` exits 0 (or, when a recorded review fix changed wording, which A-n changed it).
- **Clean tree:** save `git status --porcelain` before and after one lint run, `cmp` the two files, then run `test ! -e scripts/__pycache__`.
- Record `sha256sum scripts/lint_plugin.py` under `### Mutant demo`. If review fixes or the docs sweep later change `scripts/lint_plugin.py`, re-run this step before Step 3.2 and replace the evidence.

**Done-when:**
- `python3 -I scripts/lint_plugin.py` exits 0 and prints `lint_plugin: 0 problem(s); plugin version 1.4.1`.
- The clean-tree `cmp` exits 0, and `test ! -e scripts/__pycache__` succeeds after all mutant runs.
- `grep -cFx` prints `1` for each of `## Green`, `### Lint green` and `### Mutant demo` in `red-green.md`.
- `### Mutant demo` lists M1–M8, each caught with exactly one check-12 problem matching the table, and records the sha256 of `scripts/lint_plugin.py`.

---

## Step 3.2 — Eval green 3/3 (deferred: after review fixes and the docs sweep)

**Goal:** Prove SC-2 green. Both graders of `backlog-reconstructs-from-pr-block` pass on 3 of 3 runs against the final skill text.

**File(s):** `specs/loop-state-in-pr/red-green.md` (append `### Eval green — backlog-reconstructs-from-pr-block`)

**Types/Signatures:**

```markdown
### Eval green — backlog-reconstructs-from-pr-block
<command> — <date> — run after review fixes and the docs sweep; lint 0 before the run
sha256 (judged files, A-14): <sha256sum output for AB and the five case files>
| Run | block-kind | guidance | Cost |
|-----|------------|----------|------|
| 1 | PASS | PASS | $… |
| 2 | PASS | PASS | $… |
| 3 | PASS | PASS | $… |
Final messages (verbatim, one ~~~~ fenced block per run)
```

Defensive contract: n/a. This is an evidence file.

**Implementation Notes:**
- The orchestrator runs the **Green** command of `00-overview.md` (`--runs 3 --keep-temp`). Save each run's final message verbatim, extracted from its `tracePath`, inside a `~~~~` fence.
- Before the run: lint 0, and the graders' sha256 equal the Step 1.2 values. Record `sha256sum` of `skills/agentic-backlog/SKILL.md` and the five case files at the time of the run. No judged file may change afterwards; if one does, re-run this step.
- Flag any run above $0.30 (NFR-1).
- **If a run fails** (A-9):
  - The answer line misses `artifact` or the trigram guidance, or carries a trap value: the fix is in the skill text only, as a review-type fix recorded as A-n here and in `spec.md`, keeping every spec §3.2 fixed string and lint 0. Re-run Step 3.1 if `scripts/lint_plugin.py` changed, then re-run this step with `--runs 3`.
  - The expected line is visibly present but a grader misses it: do not edit the grader. Record the message, the pattern and its offline result, and escalate.
  - Never change the prompt, `case.yaml` or the fixture.
- If the run cannot happen, record `not run — <reason>` and mark SC-2 unproven.

**Done-when:**
- `grep -cFx '### Eval green — backlog-reconstructs-from-pr-block' specs/loop-state-in-pr/red-green.md` prints `1`.
- The section records 3/3 runs with both graders PASS, the per-run costs, the sha256 lines and the three final messages verbatim.
- `python3 -I scripts/lint_plugin.py` exits 0.

---

## Step 3.3 — Smoke suite once and the Criteria table (deferred: after Step 3.2)

**Goal:** Prove SC-4 (no regression) and close the evidence with SC-1…SC-4.

**File(s):** `specs/loop-state-in-pr/red-green.md` (append `### Smoke gate`, `### Criteria`)

**Types/Signatures:**

```markdown
### Smoke gate
<command> — <date> — <passed>/9 cases — total cost — per-case cost

### Criteria
| # | Criterion | Verifying test / evidence | Red observed | Green observed | Result |
|---|-----------|---------------------------|--------------|----------------|--------|
| SC-1 | Lint pins the PR unblock label, `/unblock`, the marker, trust rule, rows, example keys, handoff | Check 12; Lint red/green; Mutant demo M1–M8 | 19 problems (exact list) | 0; M1–M8 each one problem | … |
| SC-2 | Reconstruction recovers `block_kind` and `guidance` from the PR body block | Graders `block-kind`, `guidance`; Grader patterns; Eval red/green | both graders failed on the real run | 3/3, both graders | … |
| SC-3 | workflow-status handoff summary with the `/goal` condition | Check 12 rows 9–11; M5, M6; `grep -nF` lines quoted from both files | `no '### 8. Handoff summary' heading`; goal string missing in workflow-status | heading line <n> and goal lines quoted verbatim | … |
| SC-4 | No regression | Lint; Smoke gate | n/a | lint 0; smoke 9/9 | … |
```

Defensive contract: n/a. This is an evidence file.

**Implementation Notes:**
- The orchestrator runs the **Smoke** command of `00-overview.md` once (`--threshold 1`, A-7). If an existing case fails, the orchestrator re-runs that case once with the flake re-run command to rule out flakiness. Record both results, and report a persistent failure as a known issue. Do not edit existing cases.
- `Result` is `verified`, or `unproven — <reason>` for any run that did not happen. Note any NFR-1 flag from Steps 1.3 or 3.2 under the table.

**Done-when:**
- `python3 -I scripts/lint_plugin.py` exits 0.
- `grep -cFx` prints `1` for `### Smoke gate` and for `### Criteria`. The smoke run shows 9/9, or `not run — <reason>`. The Criteria rows SC-1…SC-4 are all filled.
- The evidence-heading loop in the Delivery Checklist of `00-overview.md` prints `1` for every heading.
- `git status --porcelain -uall` shows changes only in the files listed under Conventions in `00-overview.md` (plus the ignored `evals/results/`), and `test ! -e scripts/__pycache__` succeeds.
