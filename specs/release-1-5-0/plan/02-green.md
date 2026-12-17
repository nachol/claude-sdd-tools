# Phase 2 — Green: move every pin, then the README edits (Sequential)

This phase moves every remaining version pin to `1.5.0` (Steps 2.1–2.2), confirms no pin was missed and records the green lint run (Step 2.3), then makes the two README edits (Steps 2.4–2.5). Depends on Phase 1: the red run MUST already be recorded in `specs/release-1-5-0/red-green.md`.

---

## Step 2.1 — Move both Result-block `Plugin version` lines to 1.5.0

**Goal:** The tick Result and the Workflow Status Result templates both end with `- **Plugin version:** 1.5.0`.

**File(s):** `skills/agentic-backlog/SKILL.md` (modify), `skills/workflow-status/SKILL.md` (modify)

**Types/Signatures:**

In each file, the last field of the Result template (`## Agentic Backlog Tick Result` and `## Workflow Status Result` respectively):

```markdown
- **Plugin version:** 1.5.0
```

```text
Result field "Plugin version"  (machine-parseable Result block field; read by agents and by lint check 11)
  Validates:  value equals plugin.json "version" (lint check 11)
  Fails with: mismatch → "<file>:<line>: plugin-version contract: Plugin version '<v>' does not match plugin.json '<v>'"; lint exit 1
  Invariants: stays the last field of its Result block; field name stays English and unchanged; no other line of the template changes
```

**Implementation Notes:**
- Anchor on the quoted line `- **Plugin version:** 1.4.1` in each file and replace `1.4.1` with `1.5.0`. Change nothing else.
- Do NOT edit the explanatory sentence after each template (`` `Plugin version` is copied verbatim from this template ... ``) or the workflow-status Plugin version pin rule and mismatch bullet. They name the field, not the version.
- If a file has the line more than once, stop: check 11 reads the Result-block line; reconcile against spec §4.1 A.3 before editing.

**Done-when:**
- `grep -n '^- \*\*Plugin version:\*\* ' skills/agentic-backlog/SKILL.md skills/workflow-status/SKILL.md` prints only lines ending in `1.5.0`.
- `git diff HEAD -- skills/` changes only `- **Plugin version:**` lines.

---

## Step 2.2 — Move every `plugin-version*.md` eval grader to 1.5.0

**Goal:** Every `evals/*/graders/plugin-version*.md` grader encodes `1.5.0` in its pattern and its description (SC-2, EC-1).

**File(s):** every file matching `evals/*/graders/plugin-version*.md` (modify). At spec time this is `evals/workflow-status-reads-event-log/graders/plugin-version.md`.

**Types/Signatures:**

Target content of `evals/workflow-status-reads-event-log/graders/plugin-version.md`:

```markdown
---
type: regex
pattern: '(?:^|\n)[^\n]*Plugin version[:*` \t]*1\.5\.0(?![0-9]|\.[0-9])'
flags: i
---
The Workflow Status Result carries the running plugin version: one line with `Plugin version` whose value is exactly 1.5.0.
```

```text
grader pattern  (persisted eval grader; lint check 11 requires it to contain the regex-escaped plugin.json version)
  Validates:  matches within one line only; value 1.5.0 not followed by a digit or ".<digit>"
  Fails with: pattern lacks "1\.5\.0" → "<file>:1: plugin-version contract: grader does not encode plugin version '1.5.0'"; lint exit 1
  Invariants: frontmatter keys (type, pattern, flags) and any match mode unchanged; YAML single-quoted string; only the version digits change
```

**Implementation Notes:**
- List the matches first: `ls evals/*/graders/plugin-version*.md`. Update each match (EC-1), not just the known file.
- In the pattern, replace only `1\.4\.1` with `1\.5\.0`. Keep `(?:^|\n)`, `[^\n]*`, the character class with the backtick, and the negative lookahead `(?![0-9]|\.[0-9])` byte-for-byte (spec §8.1).
- In the description body, replace only the version `1.4.1` with `1.5.0`.
- Do NOT edit `no-open-needs-human.md` in the same folder: its "A 1.4.1 log" is historical (D-6).
- Optional offline check of the new pattern: `python3 -I -B -c "import re; p=r'(?:^|\n)[^\n]*Plugin version[:*\` \t]*1\.5\.0(?![0-9]|\.[0-9])'; assert re.search(p,'- **Plugin version:** 1.5.0',re.I); assert not re.search(p,'- **Plugin version:** 1.5.01',re.I); assert not re.search(p,'- **Plugin version:** 1.4.1',re.I)"` exits 0.

**Done-when:**
- `grep -L '1\\\.5\\\.0' evals/*/graders/plugin-version*.md` prints nothing (every grader pattern encodes `1\.5\.0`).
- `grep -l '1\.4\.1' evals/*/graders/plugin-version*.md` prints nothing.
- `git diff HEAD -- 'evals/*/graders/plugin-version*.md'` changes only the `pattern:` line and the description line of each file.

---

## Step 2.3 — Sweep residual `1.4.1` hits and record the green lint run

**Goal:** No version pin still reads `1.4.1`, and the green lint run (exit 0, `0 problem(s)`, `plugin version 1.5.0`) is recorded (SC-3, SC-7 green).

**File(s):** `specs/release-1-5-0/red-green.md` (modify: append the `## Green` section); any missed pin found by the sweep, wherever it lives (modify)

**Types/Signatures:**

Section appended to `specs/release-1-5-0/red-green.md`:

````markdown
## Residual `1.4.1` sweep (Step 2.3)

- Command: `cd <repo> && grep -rn '1\.4\.1' .claude-plugin skills agents references templates scripts evals --exclude-dir=results`
- Hits and classification:

  | Hit (`<file>:<line>`) | Class |
  |-----------------------|-------|
  | <file>:<line> | fixture data / historical mention |

## Green — after every pin moves (Step 2.3)

- Date (UTC): <YYYY-MM-DD>
- Command: `cd <repo> && python3 -I -B scripts/lint_plugin.py`
- Exit status: 0
- Output:

  ```text
  lint_plugin: 0 problem(s); plugin version 1.5.0
  ```
````

```text
Residual sweep  (verification procedure, spec §4.1 A.5)
  Validates:  each remaining hit is fixture data (eval scaffold text imitating tool output) or a historical mention (D-6)
  Fails with: any other hit → it is a missed pin; update it to 1.5.0 in this step and re-run the lint
  Invariants: fixture and historical hits are left unchanged
```

**Implementation Notes:**
- Run the sweep command above. Classify each hit by category, not against a closed list. At spec time the expected categories are the `(1.4.1)` fixture strings of `evals/gate-cheaper-regates/fixture.sh` and the "A 1.4.1 log" description of `no-open-needs-human.md`. Neither changes.
- A hit that is neither fixture data nor a historical mention is a missed pin (EC-4): update it, and record it in the evidence file.
- Then run `python3 -I -B scripts/lint_plugin.py` and record the run.
- The README is outside this sweep scope on purpose. Its `(1.4.0)` note is historical and stays (D-6).

**Done-when:**
- Every sweep hit is classified in `red-green.md` as fixture data or a historical mention.
- `python3 -I -B scripts/lint_plugin.py` exits 0 and prints `lint_plugin: 0 problem(s); plugin version 1.5.0`.
- `red-green.md` contains the `## Green` section with that command, exit status `0` and output.

---

## Step 2.4 — Insert the README `## What's new in 1.5.0` section

**Goal:** The README tells readers what 1.5.0 adds, with one linked bullet per merged 1.5 feature (SC-4).

**File(s):** `README.md` (modify)

**Types/Signatures:**

Insert this block immediately before the quoted line `## Installation`, with one blank line before and after it:

```markdown
## What's new in 1.5.0

These are the changes since 1.4.1. The release is tagged `v1.5.0` on `main`.

- **Compact gate output with a fix-pass handoff.** Gate step 2 saves each command's full log and keeps only a bounded summary; a fix pass gets the summary lines of what failed and the log path, never the log body. See [agentic-backlog](#agentic-backlog).
- **Servicing PRs that are behind or in conflict.** Each tick runs a local trial merge of every open PR with the default branch; a PR in conflict is merged up, re-gated and pushed, with or without `--auto-merge`. See [agentic-backlog](#agentic-backlog).
- **REST-only GitHub environments.** `remote.mode: rest` makes the loop use `gh api` for every GitHub operation, and `remote.mark_ready` / `remote.mark_draft` set the ready/draft endpoints. See [Cloud sessions](#cloud-sessions) and [agentic-backlog](#agentic-backlog).
- **Decision and needs-human events.** The event log records `decision` and `needs-human` events, and workflow-status lists the open needs-human events. See [workflow-status](#workflow-status-1).
- **backlog-archive skill.** An optional, human-run skill moves the `done` items of a file backlog to an archive file; the loop never runs it. See [backlog-archive](#backlog-archive).
- **Cheaper re-gates.** Opt-in `commands.reuse_suite` reuses the last passing suite when a fix pass changed nothing outside `specs/` and `odd/`; opt-in `commands.preflight` stops the gate early on an API error. See [agentic-backlog](#agentic-backlog).
- **One full suite per unit.** The delivery skills run the lint plus the new and changed tests (scoped verification); the quality gate keeps the unit's only full-suite run. See [Who runs what](#who-runs-what).
- **Artifact notes.** The quality gate reports bookkeeping mismatches inside a unit's own spec or plan as notes under *Needs human attention*, not as failures. See [quality-gate-agent](#quality-gate-agent).
- **Loop state in the PR.** The loop keeps item state in a state block in the PR body, so ephemeral sessions resume from it; a trusted `/unblock <guidance>` PR comment unblocks an item. See [Unblocking and resuming items](#unblocking-and-resuming-items).
- **Backlog header scan.** To select work, a tick reads only the item headers of the backlog file (best-effort). See [Backlog sources and state](#backlog-sources-and-state).
```

```text
README section "What's new in 1.5.0"  (public documentation; anchor slug whats-new-in-150)
  Validates:  one bullet per feature of spec §4.1 B; every #anchor resolves to a README heading (lint check_refs_and_links)
  Fails with: unresolved anchor → lint "broken anchor #<slug>" problem; lint exit 1
  Invariants: sits between "## Overview" and "## Installation"; no counts of cases/files/graders, no hashes, no numeric
              performance claims; no mention of P160-context-diet, P160-hooks, P150-state-spec or a gate-step-2 text profile
```

**Implementation Notes:**
- The bullet wording above is checked against the README sections it links (the gate summary and fix-agent handoff, the trial merge in Step 1 of the tick, REST mode and the ready/draft endpoint, the open needs-human events line, the Artifact notes paragraph, the Who runs what table, the header scan in the File source paragraph, the `/unblock` row). If a linked section has changed since, adjust the wording so it stays consistent with that section; do not add new claims.
- The REST bullet links `#cloud-sessions` (spec §4.1 B) and also `#agentic-backlog`, because `remote.mark_ready` / `remote.mark_draft` are documented under agentic-backlog (Ready/draft endpoint), not under Cloud sessions.
- `#workflow-status-1` is the `### workflow-status` heading; `#workflow-status` would be the `## Workflow Status` heading (lint slug rule with duplicate suffixes, spec §8.1).
- If an anchor does not resolve (EC-3), link the nearest heading that documents the feature and confirm with the lint.
- Feature identifiers such as `P150-…` backlog ids are not needed in the bullets; keep them out of the README.
- Nothing needs to link to the new heading.

**Done-when:**
- `grep -n "^## What's new in 1.5.0$" README.md` prints one line, and the next `## ` heading after it is `## Installation`, and the previous one is `## Overview`.
- The section has one bullet per row of spec §4.1 B, in that order, each containing a `](#` link.
- `python3 -I -B scripts/lint_plugin.py` exits 0 and prints `lint_plugin: 0 problem(s); plugin version 1.5.0` (no `broken anchor` line).
- `awk "/^## What's new in 1.5.0/,/^## Installation/" README.md | grep -niE 'P160|context-diet|state-spec|text profile|[0-9]+ (cases|files|graders)'` prints nothing.

---

## Step 2.5 — Add the scoped-verification contract to the README `**Lint:**` bullet

**Goal:** The README `**Lint:**` bullet names the scoped-verification contract (lint check 14), the one contract it left out (SC-5).

**File(s):** `README.md` (modify)

**Types/Signatures:**

In the `- **Lint:**` bullet, insert this clause immediately after the quoted text ``handle `code-side` rows)`` and before the following `, and the event-log contract`:

```markdown
, and the scoped-verification contract (both agentic delivery skills carry the scoped-verification sentence, the `scoped command:` / `lint:` `Tests:` line and `deferred to gate`, and never `full suite command`; test-agent has the Scoped verification mode; the gate says its run is the unit's only full-suite run and fails on a non-zero `lint:` exit; this README has the Who runs what section)
```

```text
README "**Lint:**" bullet  (public documentation of the lint's contracts)
  Validates:  contract clauses follow the call order of main() in scripts/lint_plugin.py
              (docs contract-sweep → scoped-verification → event-log ...)
  Fails with: none at lint time — reviewed by inspection (spec §4.1 D.4)
  Invariants: stays a single bullet line; every existing clause is unchanged; same ", and the … contract (…)" style
```

**Implementation Notes:**
- Anchor the edit on the quoted text ``handle `code-side` rows), and the event-log contract``. The result reads ``... handle `code-side` rows), and the scoped-verification contract (...), and the event-log contract (...``.
- The bullet is one long line. Keep it on one line; do not reflow it.
- Do not edit the bullet's other clauses, and do not edit `CLAUDE.md` (its contract list is out of scope).

**Done-when:**
- `grep -n '^- \*\*Lint:\*\*' README.md | grep -c 'scoped-verification contract'` prints `1`.
- In that line, `scoped-verification contract` appears after `docs contract-sweep contract` and before `event-log contract`.
- `git diff HEAD -- README.md` shows the Lint bullet as one removed and one added line whose only difference is the inserted clause.
- `python3 -I -B scripts/lint_plugin.py` exits 0 and prints `lint_plugin: 0 problem(s); plugin version 1.5.0`.
