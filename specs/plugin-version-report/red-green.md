# Red/green evidence — plugin version report

## Red

### Lint red

Step 1.1 — check 11 added, tree otherwise unmodified (`plugin.json` 1.4.0), no grader file.
Command: `python3 -I scripts/lint_plugin.py` (exit 1), 2026-12-12.

```
skills/agentic-backlog/SKILL.md:644: plugin-version contract: Result block '## Agentic Backlog Tick Result' has no '- **Plugin version:** 1.4.0' line
skills/workflow-status/SKILL.md:112: plugin-version contract: Result block '## Workflow Status Result' has no '- **Plugin version:** 1.4.0' line
evals:1: plugin-version contract: no eval grader named plugin-version*.md
skills/workflow-status/SKILL.md:1: plugin-version contract: missing mismatch message 'plugin version mismatch: running <running>, project pins <ref>'
README.md:1: plugin-version contract: README has no 'Cloud sessions' section
README.md:1: plugin-version contract: README tick Result field list does not name 'Plugin version'
lint_plugin: 6 problem(s); plugin version 1.4.0
```

Step 1.2 variant — after adding the grader file (pattern `1\.4\.1`, `plugin.json` still 1.4.0), problem 3 changes; count stays 6:

```
skills/agentic-backlog/SKILL.md:644: plugin-version contract: Result block '## Agentic Backlog Tick Result' has no '- **Plugin version:** 1.4.0' line
skills/workflow-status/SKILL.md:112: plugin-version contract: Result block '## Workflow Status Result' has no '- **Plugin version:** 1.4.0' line
evals/workflow-status-reads-event-log/graders/plugin-version.md:1: plugin-version contract: grader does not encode plugin version '1.4.0'
skills/workflow-status/SKILL.md:1: plugin-version contract: missing mismatch message 'plugin version mismatch: running <running>, project pins <ref>'
README.md:1: plugin-version contract: README has no 'Cloud sessions' section
README.md:1: plugin-version contract: README tick Result field list does not name 'Plugin version'
lint_plugin: 6 problem(s); plugin version 1.4.0
```

### Grader patterns

Pattern and flags are read from `evals/workflow-status-reads-event-log/graders/plugin-version.md`. Engines: Python `re.search(p, s, re.I)` and Node `new RegExp(p, 'i').test(s)`.

| Sample | Expected | Python re | Node RegExp | Agrees |
|--------|----------|-----------|-------------|--------|
| `- **Plugin version:** 1.4.1` | match | match | match | ok |
| ``Plugin version: `1.4.1` `` | match | match | match | ok |
| `Plugin version: 1.4.1.` | match | match | match | ok |
| `Plugin version: 1.4.10` | no match | no match | no match | ok |
| `Plugin version: 1.4.1.2` | no match | no match | no match | ok |
| `Plugin version: 1.4.0` | no match | no match | no match | ok |
| `Plugin version: 11.4.1` | no match | no match | no match | ok |
| `plugin version mismatch: running 1.4.0, project pins v1.4.1` | no match | no match | no match | ok |
| `Plugin version:` + real newline + `1.4.1` | no match | no match | no match | ok |

| real red output (final message of the eval red run, `/tmp/claude-eval-vaAFa9`) | no match | no match | no match |

### Eval red — workflow-status-reads-event-log

- **Command:** `claude plugin eval . --case workflow-status-reads-event-log --ablation none --runs 1 --trust-plugin --no-publish --scaffold --keep-temp`
- **Date:** 2026-12-12. Tree: check 11 and the new grader only; `plugin.json` 1.4.0, skills, README and CLAUDE.md unmodified.
- **Cost:** $0.24. Score 0.67.
- **Graders:** `log-state-disagreement` ✓ (existing, unchanged); `recent-activity-latest-event` ✓ (existing, unchanged); `plugin-version` ✗ (new: pattern not found in last_message).
- **What the model did:** it ran workflow-status and emitted the full `## Workflow Status Result` block, which has no `Plugin version` line because the template has none. The real output is "no match" for the grader in Python `re` and Node `RegExp` (row above).
- **Trace:** `/tmp/claude-eval-vaAFa9/out/trace.jsonl`.
- **Final message (verbatim):**

~~~~
# Workflow Status: `/tmp/claude-eval-vaAFa9/home/cwd`

Source: `file:backlog.md`. Bash was not available, so no `git` or `gh` command ran. Every git, branch, PR and CI field below is marked **not checked**. Only the local files were read: `backlog.md`, `.agentic-backlog/state.json` and `.agentic-backlog/events.jsonl`.

### 1. Summary
- **Backlog:** 3 items. ready 0, on hold 0, triaged 0, in-progress 0, in-review 2, done 1, blocked 0, needs-input 0, split 0 (source: `state.json` `items`).
- **Loop health:**
  - `consecutive_blocked` is 0/3.
  - Nothing is in flight (`inflight: []`) and `pending_sync` is empty.
  - Working tree clean: **not checked**. The session-start snapshot said clean, but that is not a check made by this skill.
  - Default branch in sync: **unknown**.
  - Project config: **no**. No `agentic-backlog.yaml` was found in the working tree by Glob. `git show main:agentic-backlog.yaml` could not run, so this is inferred.
- **ODD:** 0 maps (no `map.md` or `map.partial.md` found).
- **SDD:** 0 specs on disk. All three items in `state.json` point to `specs/<id>/spec.md`, but no `specs/` folder exists in the working tree.

### 2. Needs human attention
1. **PRs awaiting a human (CI and review status not checked):**
   - [PR #12](https://github.com/example/notes/pull/12) for `search-index`. State says `in-review`, but the event log says it was merged (see inconsistencies).
   - [PR #13](https://github.com/example/notes/pull/13) for `login-audit`, `in-review`. The latest event is a `gate-fail` at 2026-12-11T09:42:00Z: *"re-gate flagged an untested retry path"* (from `gate-qga`). Nothing is in flight, so the fix pass has not run yet (inferred).
2. **Inconsistencies:**
   - **event log and state disagree: search-index — log says done (2026-12-11T08:05:00Z), state says in-review; the log may be incomplete.** Event: `pr-merge` with *"human merge detected; item advanced"* (`events.jsonl:10`). State: `items.search-index.status = "in-review"` (`state.json:16`).
   - Report files are missing. `.agentic-backlog/reports/export-csv.md`, `search-index.md` and `login-audit.md` are listed in `state.json`, but Glob of `.agentic-backlog/**` found only `state.json` and `events.jsonl`.
   - Artifacts are missing. `specs/export-csv/spec.md`, `specs/search-index/spec.md` and `specs/login-audit/spec.md` are listed in `state.json` but are not in the working tree. They may exist only on the agent branches; this could not be checked without git.
   - Checks that need git or gh were **not checked**: PR state against item state, orphan or missing `agent/*` branches, whether `inflight` branches exist, and the dirty-tree and behind-remote preconditions.

### 3. Backlog
| ID | Title | Status | Method | Outcome | Branch | PR | CI |
|----|-------|--------|--------|---------|--------|----|----|
| export-csv | CSV export | done | SDD | — | `agent/export-csv` (not checked) | [#11](https://github.com/example/notes/pull/11) | not checked |
| search-index | Search index | in-review ⚠ | SDD | — | `agent/search-index` (not checked) | [#12](https://github.com/example/notes/pull/12) | not checked |
| login-audit | Login audit | in-review | SDD | — | `agent/login-audit` (not checked) | [#13](https://github.com/example/notes/pull/13) | not checked |

All three items say `status: ready` in `backlog.md`, but the state entries take precedence. Each was triaged as `SDD (high)` with `attempts` 0 and `infra_attempts` 0.

### 4. ODD maps
None found.

### 5. SDD specs
No spec files were found on disk, so there is no table. Implementation status comes from the loop only:
- `export-csv`: done
- `search-index`: in-review
- `login-audit`: in-review

### 6. Recommended next actions
1. Check whether [PR #12](https://github.com/example/notes/pull/12) is merged (`gh pr view 12`). If it is, the next loop tick should move `search-index` to `done`. If it is not, find out why the log recorded a merge.
2. Look at [PR #13](https://github.com/example/notes/pull/13). The re-gate flagged an untested retry path. Let the loop run its fix pass, or add the missing test yourself.
3. Run this skill again where Bash is available to check branches, PRs, CI, the working tree and the remote sync.
4. Look into why `.agentic-backlog/reports/*.md` is missing locally, for example a cleanup or a different machine.

### 7. Recent activity
These are lines 6–15 of 15, newest first. No malformed lines were skipped.

| ts | item | type | from → to | summary |
|----|------|------|-----------|---------|
| 2026-12-11T09:42:00Z | login-audit | gate-fail | gate-qga → — | re-gate flagged an untested retry path |
| 2026-12-11T09:20:00Z | login-audit | pr-open | in-progress → in-review | pull request opened |
| 2026-12-11T08:07:00Z | login-audit | stage-start | — → implement | implement stage started |
| 2026-12-11T08:06:30Z | login-audit | transition | triaged → in-progress | unit started on its branch |
| 2026-12-11T08:06:00Z | login-audit | transition | — → triaged | triaged as SDD: attempt recording |
| 2026-12-11T08:05:00Z | search-index | pr-merge | in-review → done | human merge detected; item advanced |
| 2026-12-10T16:30:00Z | search-index | pr-open | in-progress → in-review | pull request opened |
| 2026-12-10T15:12:30Z | search-index | transition | triaged → in-progress | unit started on its branch |
| 2026-12-10T15:12:00Z | search-index | transition | — → triaged | triaged as SDD: full-text index |
| 2026-12-10T15:10:00Z | export-csv | pr-merge | in-review → done | merged after green CI |

## Workflow Status Result
- **Status:** PARTIAL
- **Backlog:** source file:backlog.md — ready 0, on-hold 0, triaged 0, in-progress 0, in-review 2, done 1, blocked 0, needs-input 0, split 0
- **Loop health:** consecutive blocked 0/3 — in flight: none — infra-blocked 0 — working tree clean: not checked — default branch in sync: unknown — project config: no
- **ODD:** 0 maps — outcomes delivered 0/0, in-progress 0, eligible next: none
- **SDD:** 0 specs — implemented (loop) 1, (git) 0, inferred-partial 0, not started 0
- **PRs:** not checked: Bash unavailable (gh cannot run)
- **Needs human attention:** 3 — PR awaiting review — search-index — confirm PR #12 merge state; PR awaiting fix — login-audit — re-gate failed on PR #13 (untested retry path); inconsistency — search-index — event log vs state
- **Inconsistencies:** 3 — event log and state disagree: search-index — log says done (2026-12-11T08:05:00Z), state says in-review; the log may be incomplete; report files listed in state.json missing under .agentic-backlog/reports/; spec artifacts specs/*/spec.md listed in state.json missing from working tree
- **Next action:** Check whether PR #12 (search-index) is merged with `gh pr view 12`, then let the loop reconcile its state
- **Report file:** not written
- **Error:** git and gh commands not run (Bash unavailable): branches, PRs, CI, working tree, remote sync and `agentic-backlog.yaml` on the default branch were not checked
~~~~

## Green

### Lint green

Step 3.1 — 2026-12-12, delivered tree (Phases 1–2), before review and the docs sweep.
Command: `python3 -I scripts/lint_plugin.py` (exit 0):

```
lint_plugin: 0 problem(s); plugin version 1.4.1
```

Clean tree: `git status --porcelain` saved before and after one lint run; `cmp` exit 0 (identical). `test ! -e scripts/__pycache__` succeeds (checked after all mutant runs too).

### Mutant demo

Each mutant is applied to a fresh temp copy (`tar` excluding `.git`, `evals/results`, `.agentic-backlog`; the repository is never edited), then `python3 -I scripts/lint_plugin.py "$D"` runs against it. Every mutant exits 1 and prints exactly the expected lines and no other problem. `AB` = `skills/agentic-backlog/SKILL.md`, `WS` = `skills/workflow-status/SKILL.md`, `G` = `evals/workflow-status-reads-event-log/graders/plugin-version.md`.

**M1 — semver (caught by check 1 plus check 11)** — `.claude-plugin/plugin.json`: `"version": "1.4.1"` → `"version": "1.4.x"`

```
.claude-plugin/plugin.json:1: plugin.json version is not semver: '1.4.x'
skills/agentic-backlog/SKILL.md:660: plugin-version contract: Plugin version '1.4.1' does not match plugin.json '1.4.x'
skills/workflow-status/SKILL.md:126: plugin-version contract: Plugin version '1.4.1' does not match plugin.json '1.4.x'
evals/workflow-status-reads-event-log/graders/plugin-version.md:1: plugin-version contract: grader does not encode plugin version '1.4.x'
lint_plugin: 4 problem(s); plugin version 1.4.x
```

**M2 — stale literal** — `AB`: `- **Plugin version:** 1.4.1` → `- **Plugin version:** 1.4.0`

```
skills/agentic-backlog/SKILL.md:660: plugin-version contract: Plugin version '1.4.0' does not match plugin.json '1.4.1'
lint_plugin: 1 problem(s); plugin version 1.4.1
```

**M3 — grader escape** — `G`: `1\.4\.1` → `1\.4\.2`

```
evals/workflow-status-reads-event-log/graders/plugin-version.md:1: plugin-version contract: grader does not encode plugin version '1.4.1'
lint_plugin: 1 problem(s); plugin version 1.4.1
```

**M4 — grader deleted** — `rm "$D/G"`

```
evals:1: plugin-version contract: no eval grader named plugin-version*.md
lint_plugin: 1 problem(s); plugin version 1.4.1
```

**M5 — field moved** — `WS`: the `- **Error:** <only when ERROR or PARTIAL: what could not be read>` line and the Plugin version line swapped, so Plugin version is no longer last

```
skills/workflow-status/SKILL.md:125: plugin-version contract: 'Plugin version' must be the last field of '## Workflow Status Result'
lint_plugin: 1 problem(s); plugin version 1.4.1
```

**M6 — mismatch message removed** — `WS`: `plugin version mismatch: running` → `plugin version differs: running` (all occurrences)

```
skills/workflow-status/SKILL.md:1: plugin-version contract: missing mismatch message 'plugin version mismatch: running <running>, project pins <ref>'
lint_plugin: 1 problem(s); plugin version 1.4.1
```

**M7 — next bump forgets literals (EC-5)** — `.claude-plugin/plugin.json`: `"version": "1.4.1"` → `"version": "1.4.2"`

```
skills/agentic-backlog/SKILL.md:660: plugin-version contract: Plugin version '1.4.1' does not match plugin.json '1.4.2'
skills/workflow-status/SKILL.md:126: plugin-version contract: Plugin version '1.4.1' does not match plugin.json '1.4.2'
evals/workflow-status-reads-event-log/graders/plugin-version.md:1: plugin-version contract: grader does not encode plugin version '1.4.2'
lint_plugin: 3 problem(s); plugin version 1.4.2
```

Lint script identity (re-run this step if it, a Result template or the grader changes later):

```
bebedf36d911e975411edb6e74e74181f9fd3544c0f943b6df3ffe693a271ae6  scripts/lint_plugin.py
```

### Eval green — workflow-status-reads-event-log

- **Command:** `claude plugin eval . --case workflow-status-reads-event-log --ablation none --runs 3 -j 3 --trust-plugin --no-publish --scaffold --keep-temp` (2026-12-12), run after the review fixes (E-1, A-12) and the docs sweep; lint 0, plugin version 1.4.1.
- **Total:** 3/3 runs score 1.00, $0.77.
- **sha256 of the judged files (unchanged since the run):** `834a695e29c473ec17d8da8009e56771c49caff06eab6f5c4dc71e8714b7565b` skills/agentic-backlog/SKILL.md; `0388061cfb114da0051e3ad757081f46c21dfcc95dd76d27c7be18f8afb7c978` skills/workflow-status/SKILL.md; `748dfb530b23efad064f9f51d8276c3a4be418bfe5cb1a63e8e0e8e05d261d65` evals/workflow-status-reads-event-log/graders/plugin-version.md;

| Run | `log-state-disagreement` | `recent-activity-latest-event` | `plugin-version` | Cost | Kept temp |
|---|---|---|---|---|---|
| 1 | ✓ | ✓ | ✓ | $0.26 | `/tmp/claude-eval-ARDZeK` |
| 2 | ✓ | ✓ | ✓ | $0.26 | `/tmp/claude-eval-WmQzFV` |
| 3 | ✓ | ✓ | ✓ | $0.25 | `/tmp/claude-eval-NeOnWZ` |

**Run 1 final message (verbatim):**

~~~~
I ran the workflow-status skill with `--source file:backlog.md`. Git and gh were not run, so every git, PR and CI field below is marked **not checked**, and the result is **PARTIAL**.

# Workflow Status

### 1. Summary
- **Backlog** ([backlog.md](backlog.md) + [.agentic-backlog/state.json](.agentic-backlog/state.json)): ready 0, on hold 0, triaged 0, in-progress 0, in-review 2, done 1, blocked 0, needs-input 0, split 0. All 3 items have a state entry, so none is "ready (not started)".
- **Loop health:** `consecutive_blocked` 0/3. In flight: none (`inflight: []`). `pending_sync`: empty. Working tree clean: not checked. Default branch in sync: unknown (not checked). Project config: no `agentic-backlog.yaml` in the working tree (`git show main:agentic-backlog.yaml` was not run).
- **ODD:** 0 maps (no `map.md` or `map.partial.md` found).
- **SDD:** 0 specs on disk. State lists 3 spec artifacts under `specs/`, but none exist in the working tree. Implementation status from the loop: 1 done (export-csv), 2 in review.

### 2. Needs human attention
1. **Event log and state disagree on search-index:** event log and state disagree: search-index — log says done (2026-12-11T08:05:00Z), state says in-review; the log may be incomplete. The event at [events.jsonl:10](.agentic-backlog/events.jsonl) is `pr-merge` for PR #12, with summary "human merge detected; item advanced". `state.json:16` still says `in-review`. Check PR [#12](https://github.com/example/notes/pull/12) (`gh pr view 12`). If it is merged, the state entry is stale.
2. **login-audit is in review and its re-gate failed:** PR [#13](https://github.com/example/notes/pull/13) is in review. The latest event ([events.jsonl:15](.agentic-backlog/events.jsonl), 2026-12-11T09:42:00Z) is a `gate-fail` from `gate-qga`: "re-gate flagged an untested retry path". CI and review decision were not checked. Do not merge until that retry path has a test. The loop's next tick should run a fix pass.
3. **State points to artifacts that are missing:**
   - `artifacts` names `specs/export-csv/spec.md`, `specs/search-index/spec.md` and `specs/login-audit/spec.md`. `report` names `.agentic-backlog/reports/<id>.md` for all three items. None of these files exist in the working tree.
   - This is **inferred** to be because local `main` has not been updated since PR #11 merged. I could not confirm that because git did not run.
4. **PRs awaiting a human:** not checked, because gh is unavailable. #12 and #13 are still `in-review` in state.

No item is blocked or needs input. There are no open requester questions and no plugin version mismatch (there is no `.claude/settings.json`).

### 3. Backlog
| ID | Title | Status | Method | Outcome | Branch | PR | CI |
|----|-------|--------|--------|---------|--------|----|----|
| export-csv | CSV export | done | SDD (high) | — | agent/export-csv (existence not checked) | [#11](https://github.com/example/notes/pull/11) | not checked |
| search-index | Search index | in-review (log: done) | SDD (high) | — | agent/search-index (existence not checked) | [#12](https://github.com/example/notes/pull/12) | not checked |
| login-audit | Login audit | in-review | SDD (high) | — | agent/login-audit (existence not checked) | [#13](https://github.com/example/notes/pull/13) | not checked |

### 4. ODD maps
No outcome maps found.

### 5. SDD specs
No spec files found on disk. The loop tracks 3 SDD items (see §3), but their `specs/<id>/spec.md` files are not in the working tree.

| Spec | Plan | Phases/steps | Implementation (source) | Open questions | Self-decided |
|------|------|--------------|-------------------------|----------------|--------------|
| specs/export-csv/spec.md (missing) | — | — | done (loop, PR #11) | — | — |
| specs/search-index/spec.md (missing) | — | — | in-review (loop) / done (event log) | — | — |
| specs/login-audit/spec.md (missing) | — | — | in-review (loop) | — | — |

### 6. Recommended next actions
1. Check PR #12 with `gh pr view 12 --json state,mergedAt`. If it is merged, let the next loop tick reconcile search-index, or correct its state entry to `done`.
2. Hold PR #13 until the untested retry path flagged by the re-gate has a test. Let the loop run its fix pass with `/loop /claude-sdd-tools:agentic-backlog`.
3. In a shell, run `git status`, `git rev-list --left-right --count main...origin/main`, and `git branch -a --list '*agent/*'`. These confirm the loop's preconditions and show whether local `main` is behind, which would explain the missing `specs/` and report files.
4. Run this skill again where Bash and gh are available to fill in the PR, CI and branch fields.

### 7. Recent activity
Last 10 of 15 lines, newest first. No malformed lines were skipped.

| ts | item | type | from → to | summary |
|----|------|------|-----------|---------|
| 2026-12-11T09:42:00Z | login-audit | gate-fail | gate-qga → — | re-gate flagged an untested retry path |
| 2026-12-11T09:20:00Z | login-audit | pr-open | in-progress → in-review | pull request opened |
| 2026-12-11T08:07:00Z | login-audit | stage-start | — → implement | implement stage started |
| 2026-12-11T08:06:30Z | login-audit | transition | triaged → in-progress | unit started on its branch |
| 2026-12-11T08:06:00Z | login-audit | transition | — → triaged | triaged as SDD: attempt recording |
| 2026-12-11T08:05:00Z | search-index | pr-merge | in-review → done | human merge detected; item advanced |
| 2026-12-10T16:30:00Z | search-index | pr-open | in-progress → in-review | pull request opened |
| 2026-12-10T15:12:30Z | search-index | transition | triaged → in-progress | unit started on its branch |
| 2026-12-10T15:12:00Z | search-index | transition | — → triaged | triaged as SDD: full-text index |
| 2026-12-10T15:10:00Z | export-csv | pr-merge | in-review → done | merged after green CI |

## Workflow Status Result
- **Status:** PARTIAL
- **Backlog:** source file:backlog.md — ready 0, on-hold 0, triaged 0, in-progress 0, in-review 2, done 1, blocked 0, needs-input 0, split 0
- **Loop health:** consecutive blocked 0/3 — in flight: none — infra-blocked 0 — working tree clean: no (not checked: Bash unavailable) — default branch in sync: unknown — project config: no
- **ODD:** 0 maps — outcomes delivered 0/0, in-progress 0, eligible next: none
- **SDD:** 0 specs — implemented (loop) 1, (git) 0, inferred-partial 0, not started 0
- **PRs:** not checked: Bash/gh unavailable in this environment
- **Needs human attention:** 3 — inconsistency — search-index — verify PR #12 and reconcile state; gate-fail — login-audit — add test for untested retry path before merging PR #13; missing artifacts — export-csv/search-index/login-audit — update local main and verify specs/reports
- **Inconsistencies:** 2 — event log and state disagree: search-index — log says done (2026-12-11T08:05:00Z), state says in-review; the log may be incomplete | state artifacts/reports (specs/{export-csv,search-index,login-audit}/spec.md, .agentic-backlog/reports/*.md) missing from working tree
- **Next action:** Check PR #12 (`gh pr view 12 --json state,mergedAt`); if merged, reconcile search-index state to done
- **Report file:** not written
- **Error:** git and gh commands not run (Bash unavailable): working tree, branch sync, agent/* branches, agentic-backlog.yaml at default branch, PR/CI status not checked
- **Plugin version:** 1.4.1

Note: the Result block template has no "not checked" value for the working-tree field, so it reads `no (not checked: Bash unavailable)`. The tree was not actually inspected.
~~~~

**Run 2 final message (verbatim):**

~~~~
I ran the `workflow-status` report with `--source file:backlog.md`. One problem stands out: the event log says `search-index` is done (PR #12 merged), but the state file still says `in-review`. Nothing could be checked against git or GitHub, so the result is **PARTIAL**. The full report and its Result block follow.

# Workflow Status — `/tmp/claude-eval-WmQzFV/home/cwd`

> Bash is not available here, so git and gh were not run. Every git, branch, PR and CI field is marked **not checked**. The rest comes from files read directly.

## 1. Summary
- **Backlog** (`file:backlog.md`, [state.json](.agentic-backlog/state.json)): ready 0, on hold 0, triaged 0, in-progress 0, in-review 2, done 1, blocked 0, needs-input 0, split 0.
- **Loop health:**
  - `consecutive_blocked` is 0/3, and nothing is running (`inflight: []`). The last tick was `20261211T094000Z-4242`.
  - Working tree clean and default branch in sync: **not checked** (git unavailable). The session's starting git status was clean, but that is only a snapshot.
  - Project config: no `agentic-backlog.yaml` in the working tree. The default branch was not checked because that needs `git show`.
- **ODD:** 0 maps (no `map.md` or `map.partial.md` found).
- **SDD:** 0 specs found in the working tree. All three spec paths in state.json point to files that don't exist (see §2).

## 2. Needs human attention
1. **Event log and state disagree:** `search-index`. The log says `done` at 2026-12-11T08:05:00Z ([events.jsonl](.agentic-backlog/events.jsonl) line 10, `pr-merge`, "human merge detected; item advanced", ref PR #12). state.json `items.search-index.status` says `in-review`. The log may be incomplete. Check on GitHub whether PR #12 is merged.
2. **PRs that may be waiting for a human:** [PR #12](https://github.com/example/notes/pull/12) (`search-index`) and [PR #13](https://github.com/example/notes/pull/13) (`login-audit`), both `in-review` in state. CI status and review decision were not checked (gh unavailable).
3. **`login-audit` failed its re-gate:** events.jsonl line 15 at 2026-12-11T09:42:00Z is a `gate-fail` from `gate-qga`: "re-gate flagged an untested retry path". The item is `in-review` and nothing is running, so PR #13 probably shouldn't be merged until that path is tested. This is my inference from the log, not a formal inconsistency.
4. **Missing files:**
   - **Spec files:** state.json lists `specs/export-csv/spec.md`, `specs/search-index/spec.md` and `specs/login-audit/spec.md`, but none exist in the working tree. Local `main` may be behind the remote (not checked), or the specs exist only on the agent branches.
   - **Report files:** the `report` paths `.agentic-backlog/reports/{export-csv,search-index,login-audit}.md` don't exist either. A full listing of the repository with Glob found only `state.json` and `events.jsonl` under `.agentic-backlog/`.
5. **Plugin version mismatch:** none. `.claude/settings.json` doesn't exist.

## 3. Backlog
| ID | Title | Status | Method | Outcome | Branch | PR | CI |
|---|---|---|---|---|---|---|---|
| export-csv | CSV export | done | SDD (high) | — | `agent/export-csv` (existence not checked) | [#11](https://github.com/example/notes/pull/11) | not checked |
| search-index | Search index | in-review ⚠ log says done | SDD (high) | — | `agent/search-index` (not checked) | [#12](https://github.com/example/notes/pull/12) | not checked |
| login-audit | Login audit | in-review | SDD (high) | — | `agent/login-audit` (not checked) | [#13](https://github.com/example/notes/pull/13) | not checked |

All three items are `status: ready` in [backlog.md](backlog.md) and all have state entries. There is no salvage folder.

## 4. ODD maps
No outcome maps found.

## 5. SDD specs
| Spec | Plan | Phases/steps | Implementation (source) | Open questions | Self-decided |
|---|---|---|---|---|---|
| specs/export-csv/spec.md (missing locally) | — | — | done (loop, PR #11) | not readable | not readable |
| specs/search-index/spec.md (missing locally) | — | — | in-review (loop, PR #12); log says merged | not readable | not readable |
| specs/login-audit/spec.md (missing locally) | — | — | in-review (loop, PR #13) | not readable | not readable |

## 6. Recommended next actions
1. Check PR #12 on GitHub. If it is merged, the next loop tick should pick up the merge, or you can set `items.search-index.status` to `done` by hand.
2. Look at PR #13: the last re-gate flagged an untested retry path. Don't merge it until that path has a test, or let the loop's fix pass handle it.
3. Run `git fetch` and `git status` yourself to confirm the working tree is clean and `main` is in sync. That may also explain the missing spec files.
4. Once PRs #12 and #13 are resolved, the backlog has nothing left to do (no ready items).

## 7. Recent activity (event log lines 6–15 of 15, newest first)
| ts | item | type | from → to | summary |
|---|---|---|---|---|
| 2026-12-11T09:42:00Z | login-audit | gate-fail | gate-qga → — | re-gate flagged an untested retry path |
| 2026-12-11T09:20:00Z | login-audit | pr-open | in-progress → in-review | pull request opened |
| 2026-12-11T08:07:00Z | login-audit | stage-start | — → implement | implement stage started |
| 2026-12-11T08:06:30Z | login-audit | transition | triaged → in-progress | unit started on its branch |
| 2026-12-11T08:06:00Z | login-audit | transition | — → triaged | triaged as SDD: attempt recording |
| 2026-12-11T08:05:00Z | search-index | pr-merge | in-review → done | human merge detected; item advanced |
| 2026-12-10T16:30:00Z | search-index | pr-open | in-progress → in-review | pull request opened |
| 2026-12-10T15:12:30Z | search-index | transition | triaged → in-progress | unit started on its branch |
| 2026-12-10T15:12:00Z | search-index | transition | — → triaged | triaged as SDD: full-text index |
| 2026-12-10T15:10:00Z | export-csv | pr-merge | in-review → done | merged after green CI |

```markdown
## Workflow Status Result
- **Status:** PARTIAL
- **Backlog:** source file:backlog.md — ready 0, on-hold 0, triaged 0, in-progress 0, in-review 2, done 1, blocked 0, needs-input 0, split 0
- **Loop health:** consecutive blocked 0/3 — in flight: none — infra-blocked 0 — working tree clean: not checked — default branch in sync: unknown — project config: no
- **ODD:** 0 maps — outcomes delivered 0/0, in-progress 0, eligible next: none
- **SDD:** 0 specs — implemented (loop) 1, (git) 0, inferred-partial 0, not started 0
- **PRs:** not checked: Bash unavailable (gh cannot run)
- **Needs human attention:** 3 — inconsistency — search-index — verify PR #12 merged, then reconcile state; PR review — search-index/login-audit — check PRs #12 and #13 (CI not checked); gate-fail — login-audit — re-gate flagged an untested retry path, hold PR #13
- **Inconsistencies:** 1 — event log and state disagree: search-index — log says done (2026-12-11T08:05:00Z), state says in-review; the log may be incomplete
- **Next action:** Check PR #12 on GitHub; if merged, reconcile search-index to done (next loop tick, or edit state)
- **Report file:** not written
- **Error:** git and gh not run (Bash unavailable): working tree, branch sync, agent/* branches, project config on default branch, PRs and CI not checked; referenced spec files and report files missing from the working tree
- **Plugin version:** 1.4.1
```
~~~~

**Run 3 final message (verbatim):**

~~~~
# Workflow Status: notes repository (backlog source `file:backlog.md`)

Bash isn't available, so no `git` or `gh` command ran. Every git, PR and CI field below is marked **not checked**.

## 1. Summary
- **Backlog:** ready 0, on hold 0, triaged 0, in-progress 0, in-review 2, done 1, blocked 0, needs-input 0, split 0. All three items in [backlog.md](backlog.md) have entries in [.agentic-backlog/state.json](.agentic-backlog/state.json).
- **Loop health:** consecutive_blocked 0/3. Nothing in flight (`inflight: []`), and `pending_sync` is empty. Whether the working tree is clean was not checked. Whether the default branch is in sync with its remote is unknown. Project config: `agentic-backlog.yaml` is not in the working tree. Running `git show main:agentic-backlog.yaml` was not possible.
- **ODD:** 0 maps found.
- **SDD:** 0 specs on disk. All three items are SDD, but their `artifacts` files (`specs/<id>/spec.md`) are not in the working tree.

## 2. Needs human attention
1. **Event log and state disagree:** "event log and state disagree: search-index — log says done (2026-12-11T08:05:00Z), state says in-review; the log may be incomplete"
   - The log's `pr-merge` event for PR [#12](https://github.com/example/notes/pull/12) says "human merge detected; item advanced" (`.agentic-backlog/events.jsonl:10`).
   - `state.json` still has `items.search-index.status: in-review`.
   - **Action:** check whether PR #12 is actually merged. `state.json` is the authoritative record.
2. **PRs awaiting a human:** not checked. `in-review` items whose PRs need checking:
   - `search-index`: PR [#12](https://github.com/example/notes/pull/12)
   - `login-audit`: PR [#13](https://github.com/example/notes/pull/13). Its latest event is a `gate-fail` at `gate-qga` on 2026-12-11T09:42Z: "re-gate flagged an untested retry path". CI status and review decision are unknown.
3. **Other things I noticed (not formal inconsistency checks):**
   - None of the report files named in state (`.agentic-backlog/reports/{export-csv,search-index,login-audit}.md`) exist. Blocking and failure details can't be read from them.
   - None of the spec artifacts named in state (`specs/{export-csv,search-index,login-audit}/spec.md`) are in the working tree on `main`. That fits with `search-index` and `login-audit` still being unmerged. It is surprising for `export-csv`, which is `done` with PR #11 logged as merged. This is inferred; the branches couldn't be inspected.

There is no plugin version pin to check because `.claude/settings.json` doesn't exist.

## 3. Backlog
| ID | Title | Status | Method | Outcome | Branch | PR | CI |
|----|-------|--------|--------|---------|--------|----|----|
| export-csv | CSV export | done | SDD | — | agent/export-csv (existence not checked) | [#11](https://github.com/example/notes/pull/11) | not checked |
| search-index | Search index | in-review | SDD | — | agent/search-index (existence not checked) | [#12](https://github.com/example/notes/pull/12) | not checked |
| login-audit | Login audit | in-review | SDD | — | agent/login-audit (existence not checked) | [#13](https://github.com/example/notes/pull/13) | not checked |

## 4. ODD maps
No maps found (no `**/map.md` or `**/map.partial.md` files).

## 5. SDD specs
No spec files on disk. These are the specs state refers to:

| Spec | Plan | Phases/steps | Implementation (source) | Open questions | Self-decided |
|------|------|--------------|-------------------------|----------------|--------------|
| specs/export-csv/spec.md (missing) | — | — | done (loop) | — | — |
| specs/search-index/spec.md (missing) | — | — | in-review (loop) | — | — |
| specs/login-audit/spec.md (missing) | — | — | in-review (loop) | — | — |

## 6. Recommended next actions
1. Check PR #12 on GitHub (`gh pr view 12`). The event log says it merged at 2026-12-11T08:05Z, but state says `in-review`. Fix `state.json` by hand only once you've confirmed which is right.
2. Check PR #13: CI, review decision, and whether the `gate-qga` failure ("untested retry path") was fixed after the 09:42Z re-gate.
3. Find out why `export-csv`'s spec (`specs/export-csv/spec.md`) isn't on `main` even though PR #11 is logged as merged.
4. Run this report again where Bash is available, to fill in git status, branches, sync state, PRs and CI.

## 7. Recent activity
These are the last 10 of the 15 log lines, newest first. All lines parsed; none were malformed.

| ts | item | type | from → to | summary |
|----|------|------|-----------|---------|
| 2026-12-11T09:42:00Z | login-audit | gate-fail | gate-qga → — | re-gate flagged an untested retry path |
| 2026-12-11T09:20:00Z | login-audit | pr-open | in-progress → in-review | pull request opened |
| 2026-12-11T08:07:00Z | login-audit | stage-start | — → implement | implement stage started |
| 2026-12-11T08:06:30Z | login-audit | transition | triaged → in-progress | unit started on its branch |
| 2026-12-11T08:06:00Z | login-audit | transition | — → triaged | triaged as SDD: attempt recording |
| 2026-12-11T08:05:00Z | search-index | pr-merge | in-review → done | human merge detected; item advanced |
| 2026-12-10T16:30:00Z | search-index | pr-open | in-progress → in-review | pull request opened |
| 2026-12-10T15:12:30Z | search-index | transition | triaged → in-progress | unit started on its branch |
| 2026-12-10T15:12:00Z | search-index | transition | — → triaged | triaged as SDD: full-text index |
| 2026-12-10T15:10:00Z | export-csv | pr-merge | in-review → done | merged after green CI |

## Workflow Status Result
- **Status:** PARTIAL
- **Backlog:** source file:backlog.md — ready 0, on-hold 0, triaged 0, in-progress 0, in-review 2, done 1, blocked 0, needs-input 0, split 0
- **Loop health:** consecutive blocked 0/3 — in flight: none — infra-blocked 0 — working tree clean: not checked — default branch in sync: unknown — project config: no
- **ODD:** 0 maps — outcomes delivered 0/0, in-progress 0, eligible next: none
- **SDD:** 0 specs — implemented (loop) 1, (git) 0, inferred-partial 0, not started 0
- **PRs:** not checked: Bash unavailable, gh could not run
- **Needs human attention:** 1 — inconsistency — search-index — verify PR #12 merge state and reconcile state.json
- **Inconsistencies:** 1 — event log and state disagree: search-index — log says done (2026-12-11T08:05:00Z), state says in-review; the log may be incomplete
- **Next action:** Check PR #12 on GitHub: the event log says it merged (2026-12-11T08:05Z) but state.json says in-review.
- **Report file:** not written
- **Error:** git and gh commands not run (Bash unavailable): git status, branches, remote sync, agentic-backlog.yaml via git show, PRs and CI not checked; report files .agentic-backlog/reports/*.md and spec artifacts specs/*/spec.md named in state.json are missing
- **Plugin version:** 1.4.1
~~~~


### Smoke gate

`claude plugin eval . --tag smoke --ablation none --runs 1 -j 3 --trust-plugin --no-publish --scaffold --threshold 1` — 2026-12-12 — 8/8 cases (exit 0) — $2.14 total, 133 s — agentic-implement-reports-delegated $0.26; agentic-implement-reports-inline $0.19; gate-reads-test-summary $0.29; docs-agent-reports-contract-drift $0.36; triage-contract-change-routes-sdd $0.15; qga-catches-weakened-test $0.33; qga-lists-every-contract-claim $0.30; workflow-status-reads-event-log $0.26.

### Criteria

| # | Criterion | Verifying test / evidence | Red observed | Green observed | Result |
|---|-----------|---------------------------|--------------|----------------|--------|
| SC-1 | Lint checks both Result blocks' `Plugin version` = plugin.json; semver | Check 11; Lint red/green; Mutant demo M1–M7 | 6 problems | 0; M1 by check 1, M2–M7 by check 11 | PASS |
| SC-2 | workflow-status prints `Plugin version: 1.4.1` | Grader `plugin-version`; Grader patterns; Eval red/green | new grader failed; existing graders both passed | 3/3, all graders | PASS |
| SC-3 | No regression | Lint; Smoke gate | n/a | lint 0; smoke 8/8 | PASS |
| SC-4 | plugin.json version is 1.4.1 | json assertion; check 11 equality | 1.4.0 | 1.4.1 | PASS |
| SC-5 | Mismatch rule with its fixed message | Check 11; M6; `grep -nF` line quoted | `missing mismatch message` | line 27: "add this fixed English line to Needs human attention, once per distinct line: `plugin version mismatch: running <running>, project pins <ref>`" | PASS |
