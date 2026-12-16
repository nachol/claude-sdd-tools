# Phase 3 — Verify (Sequential)

This phase runs the final checks on the finished tree and closes the evidence file with the success-criteria table. It changes no shipped file. Depends on Phases 1 and 2.

---

## Step 3.1 — Final lint, fixture check, scope checks and criteria table

**Goal:** Every success criterion SC-1…SC-7 has recorded evidence in `specs/release-1-5-0/red-green.md`, and the change set stays inside the unit's write scope.

**File(s):** `specs/release-1-5-0/red-green.md` (modify: append the `## Final verification` section)

**Types/Signatures:**

Section appended to `specs/release-1-5-0/red-green.md`:

```markdown
## Final verification (Step 3.1)

- Date (UTC): <YYYY-MM-DD>
- Lint: `cd <repo> && python3 -I -B scripts/lint_plugin.py` → exit 0, `lint_plugin: 0 problem(s); plugin version 1.5.0`
- Fixture: `cd <repo> && git diff --quiet origin/main -- evals/gate-cheaper-regates/fixture.sh` → exit 0
- Scope: `git diff --stat HEAD -- CLAUDE.md scripts/ agents/ references/ templates/` → empty, or only a missed pin recorded in Step 2.3

## Success criteria

| # | Criterion | Evidence |
|---|-----------|----------|
| SC-1 | `plugin.json` `version` is `1.5.0` | <command and output> |
| SC-2 | Both Result blocks end with `- **Plugin version:** 1.5.0`; every `plugin-version*.md` grader encodes `1.5.0` in pattern and description | <grep output; lint check 11 clean> |
| SC-3 | Lint exits 0, summary ends `plugin version 1.5.0` | <final lint run> |
| SC-4 | README `## What's new in 1.5.0` has one linked bullet per §4.1 B feature; every link resolves | <inspection note; lint has no `broken anchor` line> |
| SC-5 | `scoped-verification contract` appears in the README `**Lint:**` bullet | <grep output> |
| SC-6 | Fixture data unchanged | <`git diff --quiet` exit 0> |
| SC-7 | Red run reports `plugin-version contract:` problems; green run reports `0 problem(s)` | <links to the Red and Green sections> |
```

```text
Evidence file red-green.md  (persisted artifact shipped with the spec and plan)
  Validates:  every SC row names a command and its observed result; no row is filled without a run
  Fails with: a run that did not happen is recorded as "not run — <reason>" and reported as a known issue, never as passed
  Invariants: absolute paths written as <repo>; no machine paths, hashes or closed counts
```

**Implementation Notes:**
- Run each command fresh in this step; do not copy earlier output.
- SC-6 uses `origin/main`. If `origin/main` is not available locally, run `git fetch origin main` first (read-only for the working tree). Never change branches.
- Inspect the What's new section once more against spec §4.1 B.4 and B.5 (held or dropped items, counts, hashes, numeric claims). EC-5: a held or dropped item's text in the section is a defect; remove it.
- Scope check: every change in `git status --porcelain` belongs to one of these categories: a version pin (found by lint check 11 or by the Step 2.3 sweep), `README.md`, or the untracked `specs/release-1-5-0/` folder. A change in another category, or any change to a do-not-touch file of `00-overview.md`, is out of scope: record it and report it as a known issue rather than leaving it silently.
- Do not run evals, create commits or tags, or push (spec D-7, §4.1 D.4).
- Replace absolute paths in every recorded line with `<repo>`.

**Done-when:**
- `python3 -I -B scripts/lint_plugin.py` exits 0 and prints `lint_plugin: 0 problem(s); plugin version 1.5.0`.
- `git diff --quiet origin/main -- evals/gate-cheaper-regates/fixture.sh` exits 0.
- `git diff --stat HEAD -- CLAUDE.md scripts/ agents/ references/ templates/` prints nothing, unless a missed pin recorded in Step 2.3 lives there.
- `red-green.md` contains the `## Final verification` and `## Success criteria` sections with a filled Evidence cell for every SC row.
- `grep -nE '/home/|/Users/|[A-Z]:\\\\' specs/release-1-5-0/red-green.md` prints nothing.

---

## Delivery Checklist

- [ ] All steps completed and verified against their Done-when criteria
- [ ] No compiler/interpreter errors: `.claude-plugin/plugin.json` parses as JSON and its `version` is `1.5.0`
- [ ] All exported symbols have doc comments: each `plugin-version*.md` grader keeps its description body, now naming `1.5.0`
- [ ] No internal types leaked through public API: both Result templates differ from `HEAD` only in the `Plugin version` line
- [ ] Code follows project conventions defined in `00-overview.md`
