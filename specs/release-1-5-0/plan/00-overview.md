# Implementation Plan — Release 1.5.0

Spec: `specs/release-1-5-0/spec.md`. Read §1.1 (constraints), §1.2 (success criteria), §3.2 (exact target strings), §4.1 A–D (flows), §4.2 (edge cases) and §8.1 (critical behaviours) before any step.

The unit is a version bump from `1.4.1` to `1.5.0` of every version pin that lint check 11 (plugin-version contract) compares, plus two README edits: a new `## What's new in 1.5.0` section and the missing scoped-verification clause in the `**Lint:**` bullet. No skill, agent, script, template or reference behaviour changes.

The acceptance test is the lint itself. It is observed **failing** after only `.claude-plugin/plugin.json` is bumped (red) and **passing** after every pin moves (green). Both runs are recorded in `specs/release-1-5-0/red-green.md` (SC-7). The README change is reviewed by inspection plus the lint anchor check. No eval run is required (spec §4.1 D.4).

## Execution Order

```
Phase 1 — RED (sequential)          Phase 2 — GREEN (sequential)               Phase 3 — VERIFY (sequential)
┌────────────────────────────┐      ┌──────────────────────────────────────┐      ┌─────────────────────────────────┐
│ 1.1 plugin.json → 1.5.0    │      │ 2.1 both Result-block version lines  │      │ 3.1 final lint, SC-6 fixture    │
│     lint red, recorded in  │ ───► │ 2.2 plugin-version*.md graders       │ ───► │     check, scope checks, green  │
│     red-green.md           │      │ 2.3 residual 1.4.1 sweep + green run │      │     record + criteria table     │
│                            │      │ 2.4 README "What's new in 1.5.0"     │      │                                 │
│                            │      │ 2.5 README Lint bullet clause        │      │                                 │
└────────────────────────────┘      └──────────────────────────────────────┘      └─────────────────────────────────┘
```

Step 1.1 MUST finish, with its red lint output recorded, before any other pin changes. Otherwise the red evidence is lost.

## Phases

| Phase | File | Type | Description |
|-------|------|------|-------------|
| 1 | `01-red.md` | Sequential | Bump only `.claude-plugin/plugin.json`. Run lint, observe the `plugin-version contract:` problems, and create `red-green.md` with the red run |
| 2 | `02-green.md` | Sequential | Move the Result-block lines and the grader(s) to `1.5.0`, sweep residual `1.4.1` hits, record the green lint run, then make the two README edits |
| 3 | `03-verify.md` | Sequential | Final lint, the SC-6 fixture check, scope checks, and the success-criteria table in `red-green.md` |

## Dependencies Graph

```
1.1 (plugin.json + red) ──► 2.1 (Result lines) ──► 2.2 (graders) ──► 2.3 (sweep + green run) ──► 2.4 (README section) ──► 2.5 (README Lint bullet) ──► 3.1 (verify)
```

- 2.1 and 2.2 touch different files and could run in either order. They are kept sequential so the green run in 2.3 sees every pin moved.
- 2.4 and 2.5 edit the same file (`README.md`), so they are sequential. They do not affect check 11, so they come after the green record. Their links are verified by the final lint in 3.1.
- 3.1 depends on everything.

## Conventions

- **Repository.** A Claude Code plugin made of markdown (`skills/*/SKILL.md`, `agents/*.md`, `references/`, `templates/`, `README.md`) plus stdlib Python helpers in `scripts/`. There is no build. All content is in English. Never name another repository in any file or evidence; say "a test project".
- **Git.** Never create commits or tags, never push, and never change branches. The maintainer tags `v1.5.0` on `main` after the merge (spec D-7).
- **Do not touch:**
  - `evals/gate-cheaper-regates/fixture.sh`: its `(1.4.1)` strings are fixture data, not pins (spec §1.1, D-6);
  - `evals/workflow-status-reads-event-log/graders/no-open-needs-human.md`: its "A 1.4.1 log" description is historical (D-6);
  - the README `(1.4.0)` note and every existing `specs/*` file (historical);
  - `CLAUDE.md`, `scripts/`, `agents/`, `references/`, `templates/`;
  - `docs/` and `evals/results/` (never committed).
- **Write scope of the implementer, by category:** version pins (every place lint check 11 compares with `plugin.json`, plus any missed pin the Step 2.3 sweep finds), `README.md`, and the new `specs/release-1-5-0/red-green.md`. Everything on the do-not-touch list above stays unchanged.
- **Python** is run only as `python3 -I -B ...`. The lint command is `python3 -I -B scripts/lint_plugin.py`, run from the repository root.
- **Edits are anchored on quoted text,** never on line numbers. Any line number in this plan is orientation only.
- **Exact strings** (verbatim; spec §3.2):
  - `.claude-plugin/plugin.json`: `  "version": "1.5.0",`
  - both Result blocks: `- **Plugin version:** 1.5.0`
  - grader pattern and description ending (the pattern contains a backtick, so it is shown in a block):

    ```text
    pattern: '(?:^|\n)[^\n]*Plugin version[:*` \t]*1\.5\.0(?![0-9]|\.[0-9])'
    ... one line with `Plugin version` whose value is exactly 1.5.0.
    ```
  - README heading: `## What's new in 1.5.0`
- **Lint outcomes.** The lint exits 1 after Step 1.1 **by design**. Step 1.1 passes when every printed problem line carries the `plugin-version contract:` prefix, not when lint exits 0. From Step 2.3 on, lint MUST exit 0 with the summary `lint_plugin: 0 problem(s); plugin version 1.5.0`. The red run's summary already ends `plugin version 1.5.0`, so "ends with `plugin version 1.5.0`" alone never proves green: always check exit 0 and `0 problem(s)` too.
- **Evidence file.** `specs/release-1-5-0/red-green.md` is created in Step 1.1. Every lint run named in a Done-when goes into it: the command, the date (UTC), the exit status and the printed lines. Absolute paths are written as `<repo>`, never as machine paths.
- **No closed counts** of files, cases, graders or problems, no "only these" lists, no pinned hashes and no numeric NFRs in any file this unit writes (spec §1.1 Soft, §4.1 B.5).
- **Held and dropped items.** P160-context-diet, P160-hooks, P150-state-spec and a text profile for gate step 2 MUST NOT be described as part of 1.5.0 anywhere (spec §1.1, §4.1 B.4).
- **Verification** is the lint plus the commands named in each Done-when. No test files and no eval cases are created. No eval is run.

## Delivery Checklist

- [ ] All steps completed and verified against their Done-when criteria
- [ ] No compiler/interpreter errors: `python3 -I -B -c "import json; assert json.load(open('.claude-plugin/plugin.json'))['version'] == '1.5.0'"` exits 0
- [ ] All exported symbols have doc comments: the grader file keeps its one-line description body, now naming `1.5.0`
- [ ] No internal types leaked through public API: the `## Agentic Backlog Tick Result` and `## Workflow Status Result` templates differ from `HEAD` only in the `- **Plugin version:**` line (`git diff HEAD -- skills/` shows only those version lines changed)
- [ ] Code follows project conventions defined above
- [ ] `python3 -I -B scripts/lint_plugin.py` exits 0 and prints `lint_plugin: 0 problem(s); plugin version 1.5.0` (SC-3)
- [ ] `git diff --quiet origin/main -- evals/gate-cheaper-regates/fixture.sh` exits 0 (SC-6)
- [ ] `git diff --stat HEAD -- CLAUDE.md scripts/ agents/ references/ templates/` prints nothing, unless a missed pin recorded in Step 2.3 lives there
- [ ] `git tag --points-at HEAD` lists no `v1.5.0` tag created by this unit, and the branch is unchanged
- [ ] `specs/release-1-5-0/red-green.md` records the red run (Step 1.1), the green run (Step 2.3), the final run (Step 3.1) and the SC-1…SC-7 table, with `<repo>` in place of absolute paths
- [ ] `awk "/^## What's new in 1.5.0/,/^## Installation/" README.md | grep -niE 'P160|context-diet|hooks|state-spec|text profile'` prints nothing
