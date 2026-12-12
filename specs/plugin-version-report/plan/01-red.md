# Phase 1 — Red: lint check 11 and the grader (Sequential)

This phase writes the acceptance tests and watches them fail on the unmodified tree. In this phase, `.claude-plugin/plugin.json`, `skills/*/SKILL.md`, `README.md` and `CLAUDE.md` MUST NOT change. The lint exits 1 at the end of this phase **by design**, with exactly 6 `plugin-version contract:` problems. Conventions, assumptions (A-n) and the trajectory are in `00-overview.md`.

---

## Step 1.1 — Add check 11 (`check_plugin_version_contract`) and observe the 6-problem red list

**Goal:** The lint enforces the plugin-version contract (SC-1, SC-5) and reports exactly the spec §8.1 red list on the unmodified tree.

**File(s):** `scripts/lint_plugin.py` (modify, additive), `specs/plugin-version-report/red-green.md` (create)

**Types/Signatures:**

```python
# Module docstring: append right after item 10 (two lines, same indentation style):
#   11. Plugin-version contract: both parsed Result blocks end with a Plugin version line equal
#       to plugin.json; a plugin-version*.md eval grader encodes it; mismatch message; README.

# --- Plugin-version contract (spec: specs/plugin-version-report/spec.md) ---

PV_PREFIX = "plugin-version contract: "
PV_FIELD = "- **Plugin version:** "                 # exact line prefix inside each Result block
PV_RESULT_BLOCKS: Dict[str, str] = {               # skill file -> Result heading, report order
    "skills/agentic-backlog/SKILL.md": "## Agentic Backlog Tick Result",
    "skills/workflow-status/SKILL.md": "## Workflow Status Result",
}
PV_MISMATCH = "plugin version mismatch: running <running>, project pins <ref>"
PV_MISMATCH_SKILL = "skills/workflow-status/SKILL.md"
PV_GRADER_GLOB = "evals/*/graders/plugin-version*.md"
PV_README_HEADING = "Cloud sessions"               # on a README line starting with '#'
PV_README_FIELD = "`Plugin version`"               # on the README line that contains PV_README_ANCHOR
PV_README_ANCHOR = "Next wakeup"
PV_FIELD_START = "- **"                            # a field line of a Result block (A-2)


def _pv_read(path: Path) -> Optional[str]:
    """Return the UTF-8 text of path, or None when unreadable.

    Validates:  none — internal, path built by check_plugin_version_contract
    Fails with: never raises — OSError/UnicodeDecodeError → None
    Invariants: read-only
    """


def _pv_version(root: Path) -> Optional[str]:
    """plugin.json 'version' as str, or None when the file is unreadable, not
    JSON, not an object, or the version is empty (check 1 reports those).

    Validates:  none — internal; root guaranteed by main()
    Fails with: never raises — any read/parse error → None
    Invariants: read-only; does not check semver (A-3)
    """


def _pv_check_block(root: Path, rel: str, heading: str, version: Optional[str]) -> None:
    """Check one Result block (A-2): the PV_FIELD line exists, equals version
    (skipped when version is None), and is the last field line.

    Validates:  none — internal, inputs are module constants and _pv_version()
    Fails with: never raises; each violation → one report(...) with PV_PREFIX:
                no line   → "Result block '<heading>' has no '- **Plugin version:** <version|<version>>' line"
                            at the heading line (line 1 when the heading or file is missing)
                mismatch  → "Plugin version '<value>' does not match plugin.json '<version>'" at that line
                not last  → "'Plugin version' must be the last field of '<heading>'" at that line
    Invariants: read-only; at most one 'no line' or up to (mismatch + not last) per block
    """


def check_plugin_version_contract(root: Path) -> None:
    """Check 11 — plugin-version contract (spec §3.3): both Result blocks of
    PV_RESULT_BLOCKS end with a Plugin version line equal to plugin.json; at
    least one PV_GRADER_GLOB grader exists and each contains re.escape(version);
    the workflow-status skill contains PV_MISMATCH; README has a Cloud sessions
    heading and names `Plugin version` on its `Next wakeup` line.

    Validates:  root → an existing directory (guaranteed by main())
    Fails with: never raises; every violation becomes one report(...) line
                prefixed PV_PREFIX (messages and locations: spec §3.3)
    Invariants: additive — reads files under root only, writes nothing,
                appends to `problems` only, never alters checks 1–10; when the
                version is None the equality and grader-content checks are
                skipped and the presence checks still run
    """
```

**Implementation Notes:**
- Report order, which the red list depends on:
  1. the blocks, in `PV_RESULT_BLOCKS` order;
  2. the graders;
  3. the mismatch message;
  4. the README heading;
  5. the README field.
- **Graders (A-4).** If no grader is found, report `no eval grader named plugin-version*.md` at `root / "evals"`, line 1; it prints as `evals:1:`. Otherwise, when the version is known, check every grader for `re.escape(version) in text`. Each failure is `grader does not encode plugin version '<version>'` at the grader, line 1.
- **Mismatch message.** If `PV_MISMATCH not in text` of `PV_MISMATCH_SKILL`, report `missing mismatch message '<PV_MISMATCH>'` at that skill, line 1.
- **README heading.** If no line has `line.startswith("#") and PV_README_HEADING in line`, report `README has no 'Cloud sessions' section` at `README.md`, line 1.
- **README field.** If no line contains both `PV_README_ANCHOR` and `PV_README_FIELD`, report ``README tick Result field list does not name 'Plugin version'`` at `README.md`, line 1.
- `main()` gains exactly one line, `check_plugin_version_contract(root)`, right after `check_test_summary_contract(root)`. The function reads `plugin.json` itself (`_pv_version`), so no signature in `main()` changes.
- Before writing the evidence, verify on a temp copy that appending `- **Plugin version:** 1.4.0` to both blocks clears problems 1–2 and adds no check-6, 7 or 9 problem. This is a sanity check only; do not record it as a mutant.
- Create `red-green.md` with `# Red/green evidence — plugin version report`, `## Red`, `### Lint red`. Record the command, the date and the 6 lines verbatim.

**Done-when:**
- The `ast.parse(..., feature_version=(3, 8))` check of `scripts/lint_plugin.py` exits 0.
- `python3 -I scripts/lint_plugin.py` exits 1 and prints exactly these lines, with no problem from checks 1–10:

  ```
  skills/agentic-backlog/SKILL.md:644: plugin-version contract: Result block '## Agentic Backlog Tick Result' has no '- **Plugin version:** 1.4.0' line
  skills/workflow-status/SKILL.md:112: plugin-version contract: Result block '## Workflow Status Result' has no '- **Plugin version:** 1.4.0' line
  evals:1: plugin-version contract: no eval grader named plugin-version*.md
  skills/workflow-status/SKILL.md:1: plugin-version contract: missing mismatch message 'plugin version mismatch: running <running>, project pins <ref>'
  README.md:1: plugin-version contract: README has no 'Cloud sessions' section
  README.md:1: plugin-version contract: README tick Result field list does not name 'Plugin version'
  lint_plugin: 6 problem(s); plugin version 1.4.0
  ```
- `git diff --numstat -- scripts/lint_plugin.py` shows `0` deleted lines.
- `git status --porcelain` is the same before and after the lint run, and `test ! -e scripts/__pycache__` succeeds.
- `grep -cFx '## Red'` and `grep -cFx '### Lint red'` on `specs/plugin-version-report/red-green.md` each print `1`. The section holds the 6 lines above.

---

## Step 1.2 — Add the grader only, check it offline, and run the eval red

**Goal:** A regex grader in the existing smoke case `workflow-status-reads-event-log` asserts `Plugin version: 1.4.1` (SC-2). It is checked offline and observed failing on the unmodified skill, while the case's existing graders are recorded.

**File(s):** `evals/workflow-status-reads-event-log/graders/plugin-version.md` (create), `specs/plugin-version-report/red-green.md` (append)

**Types/Signatures:**

```markdown
---
type: regex
pattern: '(?:^|\n)[^\n]*Plugin version[:*` \t]*1\.4\.1(?![0-9]|\.[0-9])'
flags: i
---
The Workflow Status Result carries the running plugin version: one line with `Plugin version` whose value is exactly 1.4.1.
```

Defensive contract for the grader file (a persisted format, consumed by `claude plugin eval` and by check 11):

```text
plugin-version.md
  Validates:  matches only within one line; the value 1.4.1 is not followed by a digit or ".<digit>"
  Fails with: no match → the grader fails the run (eval report)
  Invariants: contains re.escape(plugin.json version) (check 11); the case's prompt, fixture and
              other graders are unchanged
```

**Implementation Notes:**
- The YAML value is single-quoted, so backslashes and the backtick stay literal. The pattern contains no `'`.
- **Offline table, before the red run.** One `python3 -I -B` script reads `pattern:` and `flags:` from the grader file; do not retype the pattern. It runs Python `re.search(p, s, re.I)` and Node `new RegExp(p, 'i').test(s)` (the pattern and sample go to `node -e` through argv or env) on the 9 samples of spec §8.1:

  | Sample | Expected |
  |--------|----------|
  | `- **Plugin version:** 1.4.1` | match |
  | ``Plugin version: `1.4.1` `` | match |
  | `Plugin version: 1.4.1.` | match |
  | `Plugin version: 1.4.10` | no match |
  | `Plugin version: 1.4.1.2` | no match |
  | `Plugin version: 1.4.0` | no match |
  | `Plugin version: 11.4.1` | no match |
  | `plugin version mismatch: running 1.4.0, project pins v1.4.1` | no match |
  | `Plugin version:\n1.4.1` | no match |

  Every cell must agree with "Expected" in both engines.
- **After adding the file** (plugin.json still `1.4.0`), the lint shows 6 problems. Line 3 becomes:
  `evals/workflow-status-reads-event-log/graders/plugin-version.md:1: plugin-version contract: grader does not encode plugin version '1.4.0'`
- **Eval red.** The orchestrator runs the case command of `00-overview.md` with `--runs 1 --keep-temp`. It runs on the unmodified skills. The expected result:
  - `plugin-version` fails;
  - `log-state-disagreement` and `recent-activity-latest-event` are recorded as they come out (expected to pass).

  If an existing grader fails, record it as observed. Do not change that grader.
- Extract the red run's final message from its `tracePath` (see Eval commands in `00-overview.md`) and paste it inside a `~~~~` fence. Add the same text as a "real red output" row of the offline table. It must be "no match" in both engines.
- Record: `### Grader patterns` (the table), and `### Eval red — workflow-status-reads-event-log` (command, date, cost, all three grader results, the final message verbatim in a fenced block).

**Done-when:**
- `git diff --stat -- evals/` is empty. `git status --porcelain -- evals/` lists only the new grader as untracked.
- `python3 -I scripts/lint_plugin.py` prints the 6 problems of Step 1.1 with line 3 replaced by the grader line above, and `lint_plugin: 6 problem(s); plugin version 1.4.0`. This variant is appended under `### Lint red`.
- `grep -cFx '### Grader patterns' specs/plugin-version-report/red-green.md` prints `1`. The table has the 9 rows above plus the real red output row, and all of them agree with "Expected" in both engines.
- `grep -cFx '### Eval red — workflow-status-reads-event-log' specs/plugin-version-report/red-green.md` prints `1`. The section shows:
  - `plugin-version` failing;
  - both existing graders' results;
  - the cost;
  - the final message verbatim.

  If the run could not happen, it records `not run — <reason>` instead.
- `git diff --stat -- .claude-plugin/ skills/ README.md CLAUDE.md` is empty.
