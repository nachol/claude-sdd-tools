# Phase 3 — Verify: lint and mutants, then green evals after the docs sweep (Sequential)

This phase observes every Phase 1 test passing and records it under `## Green` in `specs/plugin-version-report/red-green.md`. It changes no deliverable unless a run fails, and then only per the notes below.

Step 3.1 runs in plan order. Steps 3.2 and 3.3 are **deferred** (A-10): they run after review-agent, its fixes and the docs sweep, and the orchestrator runs the evals. Before 3.2, every behaviour-changing review fix MUST already be recorded as an `A-n` in `00-overview.md` and in `spec.md`.

---

## Step 3.1 — Lint green, clean tree, mutant demo M1–M7

**Goal:** Prove SC-1 and SC-4/SC-5 statically. Check 11 is green on the delivered tree and red on each kind of drift, and check 1 catches a non-semver version.

**File(s):** `specs/plugin-version-report/red-green.md` (append `## Green`, `### Lint green`, `### Mutant demo`)

**Types/Signatures:**

```bash
fresh() {  # copy the working tree (no .git, results, loop state) to a new temp dir; print its path
  local d; d=$(mktemp -d)
  tar --exclude=./.git --exclude=./evals/results --exclude=./.agentic-backlog -cf - . | tar -xf - -C "$d"
  printf '%s\n' "$d"
}
mutate() {  # mutate <dir> <relative file> <old> <new> — replaces every occurrence; fails if <old> is absent
  python3 -I -B -c 'import sys,pathlib; p=pathlib.Path(sys.argv[1])/sys.argv[2]; t=p.read_text(encoding="utf-8"); assert sys.argv[3] in t, "anchor missing"; p.write_text(t.replace(sys.argv[3], sys.argv[4]), encoding="utf-8")' "$@"
}
# per mutant:  D=$(fresh); <mutation>; python3 -I scripts/lint_plugin.py "$D"; rm -rf "$D"
```

`AB` = `skills/agentic-backlog/SKILL.md`, `WS` = `skills/workflow-status/SKILL.md`, `G` = `evals/workflow-status-reads-event-log/graders/plugin-version.md`, `F` = `- **Plugin version:** 1.4.1`.

| Mutant | Mutation on `$D` | Expected problem lines (`<n>` = the line number printed) |
|--------|------------------|-----------------------------------------------------------|
| M1 semver (check 1) | `.claude-plugin/plugin.json`: `"version": "1.4.1"` → `"version": "1.4.x"` | `.claude-plugin/plugin.json:1: plugin.json version is not semver: '1.4.x'`; `AB:<n>: plugin-version contract: Plugin version '1.4.1' does not match plugin.json '1.4.x'`; the same for `WS:<n>`; `G:1: plugin-version contract: grader does not encode plugin version '1.4.x'`; summary `4 problem(s); plugin version 1.4.x` (A-3) |
| M2 stale literal | `AB`: `F` → `- **Plugin version:** 1.4.0` | `AB:<n>: … Plugin version '1.4.0' does not match plugin.json '1.4.1'`; 1 problem |
| M3 grader escape | `G`: `1\.4\.1` → `1\.4\.2` | `G:1: … grader does not encode plugin version '1.4.1'`; 1 problem |
| M4 grader deleted | `rm "$D/G"` | `evals:1: … no eval grader named plugin-version*.md`; 1 problem |
| M5 field moved | `WS`: `"- **Error:** <only when ERROR or PARTIAL: what could not be read>\n" + F` → `F + "\n- **Error:** <only when ERROR or PARTIAL: what could not be read>"` | `WS:<n>: … 'Plugin version' must be the last field of '## Workflow Status Result'`; 1 problem |
| M6 mismatch message removed | `WS`: `plugin version mismatch: running` → `plugin version differs: running` (all occurrences) | `WS:1: … missing mismatch message 'plugin version mismatch: running <running>, project pins <ref>'`; 1 problem |
| M7 next bump forgets literals (EC-5) | `.claude-plugin/plugin.json`: `"version": "1.4.1"` → `"version": "1.4.2"` | two `Plugin version '1.4.1' does not match plugin.json '1.4.2'` (AB, WS) and `G:1: … grader does not encode plugin version '1.4.2'`; summary `3 problem(s); plugin version 1.4.2` |

Defensive contract: n/a. This is a verification procedure and an evidence file; it exposes no symbol.

**Implementation Notes:**
- Run the delivered lint against `$D`. Never edit the repository.
- For M5, pass the two-line strings with `$'…\n…'`.
- Each mutant must print exactly its expected lines: no other problem, and an exit status of 1. Record the command, the mutation and every printed line.
- **Clean tree:** save `git status --porcelain` before and after one lint run, `cmp` the two files, then run `test ! -e scripts/__pycache__`.
- Record `sha256sum scripts/lint_plugin.py` under `### Mutant demo`. If review fixes or the docs sweep later change `scripts/lint_plugin.py`, a Result template or the grader, re-run this step before Step 3.2 and replace the evidence.

**Done-when:**
- `python3 -I scripts/lint_plugin.py` exits 0 and prints `lint_plugin: 0 problem(s); plugin version 1.4.1`.
- The clean-tree `cmp` exits 0, and `test ! -e scripts/__pycache__` succeeds after all mutant runs.
- `grep -cFx` prints `1` for each of `## Green`, `### Lint green` and `### Mutant demo` in `red-green.md`.
- `### Mutant demo` lists M1–M7, each caught with its expected lines. M1 shows the check-1 semver line. The section records the sha256 of `scripts/lint_plugin.py`.

---

## Step 3.2 — Eval green 3/3 (deferred: after the docs sweep)

**Goal:** Prove SC-2. All three graders of `workflow-status-reads-event-log` pass on 3 of 3 runs against the final skill text.

**File(s):** `specs/plugin-version-report/red-green.md` (append `### Eval green — workflow-status-reads-event-log`)

**Types/Signatures:**

```markdown
### Eval green — workflow-status-reads-event-log
<command> — <date> — run after review fixes and the docs sweep; lint 0 before the run
sha256 (judged files): <sha256sum output for AB, WS, G>
| Run | log-state-disagreement | recent-activity-latest-event | plugin-version | Cost |
|-----|------------------------|------------------------------|----------------|------|
| 1 | PASS | PASS | PASS | $… |
| 2 | PASS | PASS | PASS | $… |
| 3 | PASS | PASS | PASS | $… |
Final messages (verbatim, one fenced block per run)
```

Defensive contract: n/a. This is an evidence file.

**Implementation Notes:**
- The orchestrator runs the case command with `--runs 3 --keep-temp`. Save each run's final message verbatim, extracted from its `tracePath` as described under Eval commands in `00-overview.md`, inside a `~~~~` fence.
- Record `sha256sum` of `AB`, `WS` and `G` at the time of the run. No judged file may change afterwards. If one does, re-run this step.
- **If a run fails:**
  - The `Plugin version` line is missing, or its value differs: strengthen the A-11 sentence or the template. Never loosen the grader.
  - The line is visibly present but the grader misses it: this is the one pattern-defect exception (see Conventions). Re-run the offline table, including the red row, and confirm the red result still holds.
  - Never change the prompt.

  Then re-run `--runs 3`.
- If the run cannot happen, record `not run — <reason>` and mark SC-2 unproven.

**Done-when:**
- `grep -cFx '### Eval green — workflow-status-reads-event-log' specs/plugin-version-report/red-green.md` prints `1`.
- The section records 3/3 runs with all three graders PASS, the per-run costs, the sha256 lines and the three final messages verbatim.
- `python3 -I scripts/lint_plugin.py` exits 0.

---

## Step 3.3 — Smoke suite once and the Criteria table (deferred: after Step 3.2)

**Goal:** Prove SC-3 (no regression) and close the evidence with SC-1…SC-5.

**File(s):** `specs/plugin-version-report/red-green.md` (append `### Smoke gate`, `### Criteria`)

**Types/Signatures:**

```markdown
### Smoke gate
<command> — <date> — <passed>/8 cases — total cost — per-case cost

### Criteria
| # | Criterion | Verifying test / evidence | Red observed | Green observed | Result |
|---|-----------|---------------------------|--------------|----------------|--------|
| SC-1 | Lint checks both Result blocks' `Plugin version` = plugin.json; semver | Check 11; Lint red/green; Mutant demo M1–M7 | 6 problems | 0; M1 by check 1, M2–M7 by check 11 | … |
| SC-2 | workflow-status prints `Plugin version: 1.4.1` | Grader `plugin-version`; Grader patterns; Eval red/green | new grader failed; existing graders <results> | 3/3, all graders | … |
| SC-3 | No regression | Lint; Smoke gate | n/a | lint 0; smoke 8/8 | … |
| SC-4 | plugin.json version is 1.4.1 | json assertion; check 11 equality | 1.4.0 | 1.4.1 | … |
| SC-5 | Mismatch rule with its fixed message | Check 11; M6; `grep -nF` line quoted | `missing mismatch message` | line <n> quoted verbatim | … |
```

Defensive contract: n/a. This is an evidence file.

**Implementation Notes:**
- The orchestrator runs the smoke command once, with `--threshold 1`. If an existing case fails, re-run that case once (`--case <name> --runs 1`) to rule out flakiness. Record both results, and report a persistent failure as a known issue. Do not edit existing cases.
- `Result` is `verified`, or `unproven — <reason>` for any run that did not happen.

**Done-when:**
- `python3 -I scripts/lint_plugin.py` exits 0.
- `grep -cFx` prints `1` for `### Smoke gate` and for `### Criteria`. The smoke run shows 8/8, or `not run — <reason>`. The Criteria rows SC-1…SC-5 are all filled.
- The evidence-heading loop in the Delivery Checklist prints `1` for every heading.
- `git status --porcelain` shows changes only in the files listed under Conventions in `00-overview.md`, plus the ignored `evals/results/`. `test ! -e scripts/__pycache__` succeeds.
