# Phase 3 — Verify: docs, lint and mutant demo, green runs (Sequential)

This phase updates the two documentation deliverables of spec §8.3 (README, CLAUDE.md). It then observes every Phase 1 test passing against the changed tree and records it in `specs/structured-event-log/red-green.md` under `## Green`. It changes no skill, reference, helper, lint or eval file unless a run fails (see the notes). A failing run is fixed in the skill text or the helper, never by loosening a grader or a self-test.

---

## Step 3.1 — README and CLAUDE.md

**Goal:** The documentation states the event log, the helper and its Python requirement, the workflow-status Recent-activity section and inconsistency rule, and lint check 9 (spec §8.3).

**File(s):** `README.md` (modify), `CLAUDE.md` (modify)

**Types/Signatures:**

Edits, each anchored on quoted existing text:

1. **README — agentic-backlog section** (`### agentic-backlog`). After the bullet list that describes the tick Result fields (the bullet ``- `Gate result`, `Unit outcome`, `Failure class`, `Fallbacks used`, `PR` ``), add a paragraph **Event log**. It says:
   - every item-level change is appended to `.agentic-backlog/events.jsonl` (one JSON object per line: `ts, item, type, from, to, ref, summary, tick`; 12 types), so dashboards can read the loop's history;
   - `state.json` stays authoritative;
   - the only writer is `scripts/agentic_events.py`, which rejects malformed events;
   - the schema is in [`references/event-log.md`](references/event-log.md);
   - each tick has an id (`tick` in `state.json`);
   - a logging failure never fails a unit and shows as `event log` in `Fallbacks used`.

   In the field bullet itself, change nothing.
2. **README — Requirements for the loop.** Add a bullet after the `flock` bullet:
   `- Optional: \`python3\` ≥ 3.8 (standard library only) for the [event log](references/event-log.md). Without it no event is written, and each tick reports \`event log\` under \`Fallbacks used\`.`
3. **README — workflow-status section** (`### workflow-status`). In `**Report sections:**`, append ` · Recent activity (the last 10 events of the loop's event log)` after `Recommended next actions`. In `**Inconsistency checks:**`, append `, and an item whose latest status-carrying event in the event log disagrees with its state (file source)` before the final period.
4. **README — Testing the Plugin.** In the `- **Lint:**` bullet, append before the final period: `, and the event-log contract (the helper's \`schema\`, \`references/event-log.md\` and the agentic-backlog skill's status and stage lists agree; every \`event:\` marker names a known type and every type has one in the skill's \`## Event log\` section; the helper's validation is self-tested on every run)`.
5. **README — structure tree.** Under `├── references/`, add `│   ├── event-log.md           # Event-log schema (agentic-backlog writes, workflow-status reads)` keeping the `├──`/`└──` branch characters consistent (the last entry keeps `└──`). Under `├── scripts/`, change the single entry so the tree reads:
   ```
   ├── scripts/
   │   ├── agentic_events.py      # Event-log writer and validator used by agentic-backlog
   │   └── lint_plugin.py         # Deterministic plugin lint
   ```
6. **CLAUDE.md — lint bullet.** In the `- **Lint (deterministic, free):**` bullet, before `Must exit 0.`, extend the list with `, and the event-log contract (check 9: \`scripts/agentic_events.py schema\` = the table and vocabularies of \`references/event-log.md\` = the status and stage lists of \`skills/agentic-backlog/SKILL.md\`; \`event:\` markers; helper self-tests run in a temporary directory)`.

Defensive contract: n/a — documentation; it exposes no symbol.

**Implementation Notes:**
- Relative links in README must resolve (check 5): `references/event-log.md` exists since Step 2.2.
- Do not mention another project; say "a test project" if an example is needed.
- Do not edit `agentic-backlog.yaml`, even if its comments mention the lint (gate config is human-only).

**Done-when:**
- `python3 -I scripts/lint_plugin.py` exits 0.
- `grep -n "event-log.md" README.md` matches the tree and the agentic-backlog paragraph; `grep -n "agentic_events.py" README.md` matches the tree; `grep -n "Recent activity" README.md` matches the workflow-status section; `grep -n "3.8" README.md` matches the Requirements bullet; `grep -n "event-log contract" README.md CLAUDE.md` matches once in each file.

---

## Step 3.2 — Lint green, mutant demo on a temp copy, clean tree

**Goal:** Prove SC-1 (the check is green on the delivered tree and red on each kind of drift) and SC-3 (a weakened helper is caught), and prove that the lint leaves the tree unchanged.

**File(s):** `specs/structured-event-log/red-green.md` (append `## Green` → `### Lint` and `### Mutant demo`)

**Types/Signatures:**

Mutant demo procedure (bash, run from the repository root; each mutant on a fresh copy; the repository itself is never edited):

```bash
fresh() {  # copy the working tree (tracked + new files, no .git) to a new temp dir; print its path
  local d; d=$(mktemp -d)
  tar --exclude=./.git --exclude=./evals/results -cf - . | tar -xf - -C "$d"
  printf '%s\n' "$d"
}
mutate() {  # mutate <dir> <relative file> <old> <new>  — exact, single replacement; fails if <old> is absent
  python3 -I -B -c 'import sys,pathlib; p=pathlib.Path(sys.argv[1])/sys.argv[2]; t=p.read_text(encoding="utf-8"); assert t.count(sys.argv[3])>=1, "anchor missing"; p.write_text(t.replace(sys.argv[3], sys.argv[4], 1), encoding="utf-8")' "$@"
}
```

| Mutant | Mutation (on a fresh copy `D`) | Expected `event-log contract:` problem(s) in `python3 -I scripts/lint_plugin.py "$D"` |
|--------|--------------------------------|-------------------------------------------------------------|
| M1 unknown marker (SC-1a) | `skills/agentic-backlog/SKILL.md`: `` `event: relaunch` `` → `` `event: relaunched` `` | `marker 'event: relaunched' names an unknown type` and `type 'relaunch' has no 'event: relaunch' marker in '## Event log'` |
| M2 missing marker (SC-1b) | same file: `` `event: infra-retry` — `` → `infra retry — ` | `type 'infra-retry' has no 'event: infra-retry' marker in '## Event log'` |
| M3 reference cell (SC-1c) | `references/event-log.md`: the `pr-merge` row's to cell `` `done`, `triaged` `` → `` `done` `` | `'pr-merge' to differs: helper [done, triaged], reference [done]` |
| M4 helper constant (SC-1c) | `scripts/agentic_events.py`: `"stage-start": ((ANY_STAGE, None), (ANY_STAGE,), False)` → `... True)` | `'stage-start' status_carrying differs: helper yes, reference no` |
| M5 skill vocabulary (SC-1c) | `skills/agentic-backlog/SKILL.md`: `push-pr \| ci",` → `push-pr",` (the inflight `"stage":` line) | `stages differ: skill [...], reference [...]` |
| M6 weakened helper (SC-3) | `scripts/agentic_events.py`: remove the both-null check (replace its `raise Rejected("both from and to are null")` line with `pass`, keeping indentation) | `self-test H3-both-null: ...` |

Defensive contract: n/a — verification procedure and evidence file; they expose no symbol.

**Implementation Notes:**
- Run the lint from the repository (`python3 -I scripts/lint_plugin.py "$D"`): the lint code is the delivered one, while every file it checks, including the helper it runs, is read from `$D`.
- If an anchor string in the table is not found (the implementation worded something differently), pick the equivalent anchor in the delivered file. Record the actual mutation, and keep the intent (same kind of drift).
- Each mutant must produce its expected problem(s). It may produce additional problems only if they follow from the same defect (for example M6 may also fail another rejection self-test). Record every printed problem line per mutant.
- Remove each temp dir after its run (`rm -rf "$D"`).
- **Clean tree.** Run `git status --porcelain > /tmp/before.txt`, then the lint, then `git status --porcelain > /tmp/after.txt`; `cmp /tmp/before.txt /tmp/after.txt` exits 0 and `test ! -e scripts/__pycache__` succeeds.

**Done-when:**
- `python3 -I scripts/lint_plugin.py` exits 0 and prints `lint_plugin: 0 problem(s); plugin version 1.4.0`.
- The clean-tree comparison passes.
- `red-green.md` `## Green` → `### Mutant demo` lists M1–M6 with the command, the mutation and the printed problem lines, and each expected problem appears.

---

## Step 3.3 — Green runs: the new case 3/3 and the smoke gate

**Goal:** Prove SC-2, SC-4 and NFR-1 with the runs named below, and persist the evidence.

**File(s):** `specs/structured-event-log/red-green.md` (append the rest of `## Green`)

**Types/Signatures:**

Evidence layout appended to `red-green.md`:

```markdown
### workflow-status-reads-event-log (SC-2, 3 runs)
| Run | recent-activity-latest-event | log-state-disagreement | Cost |
|-----|------------------------------|------------------------|------|

### Smoke gate (SC-4)
<command> — <date> — <passed>/<total> cases — total cost

### Criteria
| # | Red observed | Green observed | Evidence section |
|---|--------------|----------------|------------------|
| SC-1 | lint 3 problems | lint 0 + mutants M1–M5 | Lint, Mutant demo |
| SC-2 | both graders failed | 3/3 | workflow-status-reads-event-log |
| SC-3 | helper missing (E6) | 17 helper self-tests pass; M6 caught | Lint, Mutant demo |
| SC-4 | n/a | lint 0; smoke gate | Smoke gate |
| SC-5 | n/a | emission coverage table | SC-5 emission coverage |
```

Defensive contract: n/a — evidence file; it exposes no symbol.

**Implementation Notes:**
- Run, in this order (the orchestrator runs the evals; stop at the first unexpected failure and handle it as below):
  1. `claude plugin eval . --case workflow-status-reads-event-log --ablation none --runs 3 --trust-plugin --no-publish --scaffold --keep-temp` → both graders pass in 3/3.
  2. `claude plugin eval . --tag smoke --ablation none --runs 1 --trust-plugin --no-publish --scaffold --threshold 1` → every smoke case passes (the six existing ones plus the new one).
- **Cost check (NFR-1).** The new case's per-run cost from the report is ≤ ~$0.30. If it is above, record it. Lower `max_turns` only if the runs show wasted turns after the Result block; otherwise report it as a known issue.
- **A green run fails:**
  - `recent-activity-latest-event` fails → read the transcript. If the skill did not read the log (for example it tried Glob on the excluded folder and concluded the file is absent), strengthen the wording of `## Reading the event log` in `skills/workflow-status/SKILL.md`, e.g. "Run this Grep even when Glob shows no `.agentic-backlog/` folder". If it read the log but omitted the section, strengthen the `### 7. Recent activity` wording. Re-run with `--runs 3`.
  - The report says "no event log" although the fixture has one → the existence test failed in the eval environment. Check in the trace whether the Read of `.agentic-backlog/events.jsonl` failed, or whether the skill skipped it and trusted Glob or Grep. If the Read was skipped, strengthen point 1 of `## Reading the event log` ("always Read the fixed path; never conclude absence from Glob or Grep"). If the Read itself failed on the git-excluded path, stop and report: the reader design (spec §2.3 assumption 3) does not hold. Re-run with `--runs 3`.
  - `log-state-disagreement` fails → check whether the skill skipped the rule (strengthen the Inconsistency-checks bullet) or did not know `pr-merge` is status-carrying (strengthen point 4: read the reference's table). Re-run with `--runs 3`.
  - A grader fails although the final message visibly contains the expected row → the pattern is the defect: fix it to the same strictness, re-run the offline Python/Node checks of Step 1.2, record the old and new pattern in `red-green.md`, confirm by reading the red transcript that the red result still holds for the fixed pattern, and re-run.
  - An existing smoke case fails → re-run that case once to rule out flakiness (none of its files changed in this item). Record both results and report a persistent failure as a known issue. Do not change existing cases in this item.
- Never edit a grader to accept output the spec does not describe, and never weaken a self-test.
- If the executing session cannot run `claude plugin eval`, record each run as `not run — <reason>`, mark SC-2 and SC-4 as unproven in the Criteria table, and report them as known issues.

**Done-when:**
- `python3 -I scripts/lint_plugin.py` exits 0.
- `red-green.md` `## Green` contains: 3/3 passes for both graders of `workflow-status-reads-event-log` with per-run cost; the smoke gate with every case passing; the Criteria table filled for SC-1…SC-5 (or the `not run` entries described above).
- `git status --porcelain` shows changes only in: `scripts/lint_plugin.py`, `scripts/agentic_events.py`, `references/event-log.md`, `skills/agentic-backlog/SKILL.md`, `skills/workflow-status/SKILL.md`, `README.md`, `CLAUDE.md`, `evals/workflow-status-reads-event-log/`, `specs/structured-event-log/` (and the ignored `evals/results/`).
