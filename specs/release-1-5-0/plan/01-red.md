# Phase 1 — Red: bump plugin.json and observe the lint failing (Sequential)

This phase changes only `.claude-plugin/plugin.json` and observes lint check 11 (plugin-version contract) reporting every pin that still reads `1.4.1`. This is the red half of SC-7. The lint exits 1 at the end of this phase **by design**. Do not "fix" it in this phase: the pins move in Phase 2.

---

## Step 1.1 — Bump `plugin.json` to 1.5.0 and record the red lint run

**Goal:** `.claude-plugin/plugin.json` declares `1.5.0`, and the red lint run (check 11 problems only) is recorded in a new `specs/release-1-5-0/red-green.md`.

**File(s):** `.claude-plugin/plugin.json` (modify), `specs/release-1-5-0/red-green.md` (create)

**Types/Signatures:**

`.claude-plugin/plugin.json`, the one changed line (spec §3.2, §4.1 A.1):

```json
  "version": "1.5.0",
```

```text
plugin.json "version"  (persisted manifest field; the source of truth for lint check 11)
  Validates:  semver string MAJOR.MINOR.PATCH; value is exactly "1.5.0"
  Fails with: any version pin that differs → lint line "<file>:<line>: plugin-version contract: ..." and lint exit 1
  Invariants: no other key or line of plugin.json changes; the file stays valid JSON
```

`specs/release-1-5-0/red-green.md`, initial content:

````markdown
# Release 1.5.0 — red/green evidence

Lint is the acceptance test of this unit (spec SC-3, SC-7). Absolute paths are written as `<repo>`.

## Red — after only `.claude-plugin/plugin.json` is bumped (Step 1.1)

- Date (UTC): <YYYY-MM-DD>
- Command: `cd <repo> && python3 -I -B scripts/lint_plugin.py`
- Exit status: <n>
- Output:

  ```text
  <every printed line, verbatim, with absolute paths replaced by <repo>>
  ```

- Reading: every problem line carries `plugin-version contract:`; no other check reports a problem.
````

**Implementation Notes:**
- Change only the `"version"` value. Keep the indentation, key order and trailing comma of the existing line. Edit by anchoring on the quoted line `"version": "1.4.1",`.
- Before editing, run `python3 -I -B scripts/lint_plugin.py` once to confirm the baseline is `lint_plugin: 0 problem(s); plugin version 1.4.1`. If the baseline is not clean, stop and report: the red evidence would be ambiguous.
- Do NOT touch any `Plugin version` line, any grader, or the README in this step. Doing so destroys the red evidence.
- Expected red output: one `plugin-version contract:` problem line for each pin still at `1.4.1` (the Result-block lines of `skills/agentic-backlog/SKILL.md` and `skills/workflow-status/SKILL.md`, and every `evals/*/graders/plugin-version*.md` grader that does not encode `1.5.0`). The summary line reads `lint_plugin: <n> problem(s); plugin version 1.5.0`. Record the printed lines as they are; do not write an expected count into the evidence.
- If a problem line without the `plugin-version contract:` prefix appears, record it verbatim, then stop and reconcile it against spec §1.1 before continuing. Never change a lint check.
- Replace any absolute path in the recorded output with `<repo>`.

**Done-when:**
- `python3 -I -B -c "import json; print(json.load(open('.claude-plugin/plugin.json'))['version'])"` prints `1.5.0`.
- `git diff HEAD -- .claude-plugin/plugin.json` shows exactly the `"version"` line changed (one line removed, one added).
- `python3 -I -B scripts/lint_plugin.py` exits non-zero, every problem line it prints contains `plugin-version contract:`, and its summary ends `plugin version 1.5.0`.
- `specs/release-1-5-0/red-green.md` exists and contains the `## Red` section with that command, exit status and output, and no absolute machine path (`grep -n '/home/\|/Users/' specs/release-1-5-0/red-green.md` prints nothing).
