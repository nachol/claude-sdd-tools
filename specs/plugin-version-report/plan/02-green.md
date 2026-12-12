# Phase 2 — Green: bump, mismatch rule, README (Sequential)

This phase makes check 11 green through three steps, and its problem count goes 6 → 3 → 2 → 0. It MUST start only after Phase 1's red evidence is recorded. Check 11, the grader and the eval case are not edited here. Conventions, the exact strings and the assumptions (A-n) are in `00-overview.md`.

---

## Step 2.1 — Version bump: `plugin.json`, both Result literals, grader escape (one step)

**Goal:** All version sites agree on `1.4.1` in one step (spec decision 8, SC-4).

**File(s):**
- `.claude-plugin/plugin.json`
- `skills/agentic-backlog/SKILL.md`
- `skills/workflow-status/SKILL.md`
- `evals/workflow-status-reads-event-log/graders/plugin-version.md` (assert only, A-8)

**Types/Signatures:**

```text
.claude-plugin/plugin.json:   "version": "1.4.0"  →  "version": "1.4.1"   (no other key changes)

skills/agentic-backlog/SKILL.md, inside ```markdown … ``` of "## Agentic Backlog Tick Result":
  after the line  - **Stop reason:** <only when STOPPED or ERROR: … | gh unavailable | ...>
  append          - **Plugin version:** 1.4.1
  (the closing fence follows it directly)

skills/workflow-status/SKILL.md, inside the block of "## Workflow Status Result":
  after the line  - **Error:** <only when ERROR or PARTIAL: what could not be read>
  append          - **Plugin version:** 1.4.1

Both skills, right after the block's closing fence (A-11), one new paragraph:
  `Plugin version` is copied verbatim from this template: it is the version of the skill text
  that ran. Never read it from a file.
```

Defensive contract for the field (a parsed wire format):

```text
- **Plugin version:** <semver>
  Validates:  value == plugin.json version (lint check 11); the line is the block's last field
  Fails with: drift or a missing line → a check-11 lint problem (spec §3.3)
  Invariants: appended only; no existing field renamed, reordered or removed
```

**Implementation Notes:**
- Anchor each insertion on the quoted previous field line. Each anchor occurs exactly once in its file.
- The grader already holds `1\.4\.1` from Step 1.2. Verify `grep -cF '1\.4\.1' evals/workflow-status-reads-event-log/graders/plugin-version.md` prints `1`, and do not edit the file.
- In agentic-backlog, the A-11 paragraph goes before `Status rules:`. In workflow-status, it goes before `Status rules: \`OK\` …`. Neither status list is touched.

**Done-when:**
- `python3 -I -B -c "import json; assert json.load(open('.claude-plugin/plugin.json'))['version'] == '1.4.1'"` exits 0. `git diff -- .claude-plugin/plugin.json` changes exactly one line.
- In each skill, the line right before the Result block's closing fence is `- **Plugin version:** 1.4.1`. `git diff -U0 -- skills/` shows no removed line inside either block.
- `python3 -I scripts/lint_plugin.py` exits 1 and prints exactly these lines, with no problem from checks 1–10:

  ```
  skills/workflow-status/SKILL.md:1: plugin-version contract: missing mismatch message 'plugin version mismatch: running <running>, project pins <ref>'
  README.md:1: plugin-version contract: README has no 'Cloud sessions' section
  README.md:1: plugin-version contract: README tick Result field list does not name 'Plugin version'
  lint_plugin: 3 problem(s); plugin version 1.4.1
  ```
- The grader assertion above prints `1`, and `git diff --stat -- evals/` is empty.

---

## Step 2.2 — `workflow-status` mismatch warning

**Goal:** `workflow-status` states the narrow mismatch rule with its fixed message (spec §3.4, decision 7, EC-2…EC-4, SC-5).

**File(s):** `skills/workflow-status/SKILL.md`

**Types/Signatures:**

```text
"What you read" item 1 — new sub-bullet right after the "Project config:" sub-bullet (A-5, A-6):
  - Plugin version pin: Read `.claude/settings.json` at the repository root with the Read tool
    (not `git show`). If the file is missing or not JSON, add nothing. For each key of
    `enabledPlugins` that starts with `claude-sdd-tools@` and is `true`, take `<marketplace>` (the
    part after `@`) and look at `extraKnownMarketplaces.<marketplace>.source`. Only if it has
    `source: "github"` and a `repo` whose part after `/` is `claude-sdd-tools`, read its `ref`.
    If `ref` is tag-form (`^v?[0-9]+\.[0-9]+\.[0-9]+$`) and, without a leading `v`, differs from
    the running version (the `Plugin version` value of this skill's Result template), add this
    fixed English line to Needs human attention, once per distinct line:
    `plugin version mismatch: running <running>, project pins <ref>`
    Add nothing for branch or sha refs, `directory` or `url` sources, other repositories, or no
    matching key. A pin inside a marketplace's own manifest is never read.

Report §2 "Needs human attention" — new bullet:
  - **Plugin version mismatch**: the line from the Plugin version pin rule, verbatim; it also
    appears on the Result's `Needs human attention` line and counts in its `<n>`.
```

Defensive contract for the rule (it reads an untrusted project file):

```text
Plugin version pin rule
  Validates:  settings file → exists and parses as a JSON object; enabledPlugins value === true;
              source.source == "github"; repo name part == "claude-sdd-tools"; ref is a string matching
              the tag-form regex
  Fails with: never errors — any failed validation → no line (fail-quiet, EC-2/EC-4)
  Invariants: read-only; the `Plugin version` field is always printed regardless of the rule
```

**Implementation Notes:**
- `PV_MISMATCH` must appear verbatim (raw substring). Check 11 reads it.
- `<ref>` is printed as written (A-7). EC-3 holds: `v1.4.1` against `1.4.1` adds nothing.
- Do not touch the "Event log vs state" rule or any existing bullet.
- The eval fixture has no `.claude/settings.json`, so the rule stays silent in the eval.

**Done-when:**
- `grep -cF 'plugin version mismatch: running <running>, project pins <ref>' skills/workflow-status/SKILL.md` prints ≥ 1. `grep -cF '.claude/settings.json' skills/workflow-status/SKILL.md` prints ≥ 1.
- `python3 -I scripts/lint_plugin.py` exits 1 and prints exactly these lines, with no problem from checks 1–10:

  ```
  README.md:1: plugin-version contract: README has no 'Cloud sessions' section
  README.md:1: plugin-version contract: README tick Result field list does not name 'Plugin version'
  lint_plugin: 2 problem(s); plugin version 1.4.1
  ```

---

## Step 2.3 — README (install by tag, Cloud sessions, field list, lint list) and CLAUDE.md

**Goal:** The docs carry the install guidance and the field, and list check 11 (spec §8.3). The lint reaches 0.

**File(s):** `README.md`, `CLAUDE.md`

**Types/Signatures:**

```text
README "## Installation" — after the marketplace code block, add:
  - Recommend pinning a release tag `vX.Y.Z` (placeholder, no concrete tag), never a branch;
    releases are tagged on `main`. Show the settings form only (A-9):
      "extraKnownMarketplaces": { "<marketplace>": { "source": {
        "source": "github", "repo": "<owner>/claude-sdd-tools", "ref": "vX.Y.Z" } } }
  - A new heading `### Cloud sessions`:
      declaring the plugin in `.claude/settings.json` is not enough in a fresh cloud container
      ("Unknown skill"); the environment's setup script must run
      `claude plugin marketplace add "$PWD" && claude plugin install claude-sdd-tools@<marketplace>`;
      a stale plugin cache can load an older version, which shows in the `Plugin version` field
      of the tick and workflow-status Results.

README tick Result field list:
  - `Consecutive blocked`, `Next wakeup`, `Stop reason`
  →
  - `Consecutive blocked`, `Next wakeup`, `Stop reason`, `Plugin version`

README "**Lint:**" bullet — append before its final period:
  , and the plugin-version contract (both Result blocks end with a `Plugin version` line equal to
  `plugin.json`; a `plugin-version*.md` eval grader encodes it; the mismatch message is in
  workflow-status; this README has the Cloud sessions section and the field)

CLAUDE.md lint bullet — append before " Must exit 0.":
  , and the plugin-version contract (check 11: `- **Plugin version:** <version>` is the last field
  of the tick and workflow-status Result blocks and equals `.claude-plugin/plugin.json`; every
  `evals/*/graders/plugin-version*.md` contains the regex-escaped version, and at least one exists;
  the workflow-status mismatch message; README `Cloud sessions` heading and field list)
```

Defensive contract: n/a. These are documentation edits that check 11 enforces, and they expose no symbol.

**Implementation Notes:**
- The README "Key fields" table of Result blocks is **not** changed (spec §8.3). The historical `1.4.0` bullet stays.
- Name no concrete tag and no other project. `<owner>` and `<marketplace>` are placeholders.
- Any new in-file link must resolve (check 5).

**Done-when:**
- `python3 -I scripts/lint_plugin.py` exits 0 and prints `lint_plugin: 0 problem(s); plugin version 1.4.1`.
- `grep -nE '^#+ .*Cloud sessions' README.md` prints one line, and `grep -n 'Next wakeup' README.md | grep -F '`Plugin version`'` prints one line.
- `grep -cF 'vX.Y.Z' README.md` prints ≥ 1. `grep -cF 'check 11' CLAUDE.md` prints `1`.
- `git diff --stat -- agentic-backlog.yaml agents/ references/ templates/ evals/` is empty.
