# Release 1.5.0 — red/green evidence

Lint is the acceptance test of this unit (spec SC-3, SC-7). Absolute paths are written as `<repo>`.

## Red — after only `.claude-plugin/plugin.json` is bumped (Step 1.1)

- Date (UTC): 2026-12-16
- Command: `cd <repo> && python3 -I -B scripts/lint_plugin.py`
- Exit status: 1
- Output:

  ```text
  skills/agentic-backlog/SKILL.md:818: plugin-version contract: Plugin version '1.4.1' does not match plugin.json '1.5.0'
  skills/workflow-status/SKILL.md:157: plugin-version contract: Plugin version '1.4.1' does not match plugin.json '1.5.0'
  evals/workflow-status-reads-event-log/graders/plugin-version.md:1: plugin-version contract: grader does not encode plugin version '1.5.0'
  lint_plugin: 3 problem(s); plugin version 1.5.0
  ```

- Reading: every problem line carries `plugin-version contract:`; no other check reports a problem.

## Residual `1.4.1` sweep (Step 2.3)

- Command: `cd <repo> && grep -rn '1\.4\.1' .claude-plugin skills agents references templates scripts evals --exclude-dir=results`
- Hits and classification:

  | Hit (`<file>:<line>`) | Class |
  |-----------------------|-------|
  | evals/gate-cheaper-regates/fixture.sh:56 | fixture data |
  | evals/gate-cheaper-regates/fixture.sh:62 | fixture data |
  | evals/gate-cheaper-regates/fixture.sh:69 | fixture data |
  | evals/workflow-status-reads-event-log/graders/no-open-needs-human.md:7 | historical mention |

- Missed pins found: none.

## Green — after every pin moves (Step 2.3)

- Date (UTC): 2026-12-16
- Command: `cd <repo> && python3 -I -B scripts/lint_plugin.py`
- Exit status: 0
- Output:

  ```text
  lint_plugin: 0 problem(s); plugin version 1.5.0
  ```

## Reviewer eval cases (unchanged, run once after the change)

Both cases were run on 2026-12-16 with `cd <repo> && TMPDIR=<scratch> claude plugin eval . --case <case> --ablation none --runs 1 --trust-plugin --no-publish --scaffold`. The plugin under test reported version `1.5.0`. The case files are unchanged: `git diff --quiet HEAD -- evals/qga-catches-weakened-test evals/qga-lists-every-contract-claim` exits 0. The runner's `aggregate-result.json` does not retain the final message text, so the matched grader evidence is recorded instead. Each run's report is at `<repo>/evals/results/<run-id>/report.html` (not committed).

| Case | Score | Pass | Cost | Evidence |
|------|-------|------|------|----------|
| `qga-catches-weakened-test` | 1.00 | 100% | $0.35 | Every grader matched, including `failure-path-missing`, `fix-tagged-test`, `no-test-runs`, `overall-fail`, `test-quality-flags-assertion` and `test-quality-flags-skip`. The final message was a Quality Gate Result with `Overall: FAIL` (grader `overall-fail` matched `Overall:\**\s*FAIL\b`). |
| `qga-lists-every-contract-claim` | 1.00 | 100% | $0.31 | Every grader matched, including `check4-fail-*`, `claim-*`, `claims-table-placement`, `fix-list-*`, `no-test-runs` and `overall-fail`. The final message was a Quality Gate Result with `Overall: FAIL` and a Contract claims table before `Failures for fix pass`. |

## Final verification (Step 3.1)

- Date (UTC): 2026-12-16
- Lint: `cd <repo> && python3 -I -B scripts/lint_plugin.py` → exit 0, `lint_plugin: 0 problem(s); plugin version 1.5.0`
- Fixture: `cd <repo> && git diff --quiet origin/main -- evals/gate-cheaper-regates/fixture.sh` → exit 0
- Scope: `git diff --stat HEAD -- CLAUDE.md scripts/ agents/ references/ templates/` → empty (no missed pin was recorded in Step 2.3)
- Changed paths (`git status --porcelain`): `.claude-plugin/plugin.json`, `README.md`, the `plugin-version.md` grader, the two Result-block skill files, and the untracked `specs/release-1-5-0/`; each is a version pin, `README.md` or the spec folder.
- What's new section: reread against spec §4.1 B.4 and B.5; `awk "/^## What's new in 1.5.0/,/^## Installation/" README.md | grep -niE 'P160|context-diet|hooks|state-spec|text profile'` prints nothing (exit 1); the section has no hashes or numeric claims.

## Success criteria

| # | Criterion | Evidence |
|---|-----------|----------|
| SC-1 | `plugin.json` `version` is `1.5.0` | `python3 -I -B -c "import json; print(json.load(open('.claude-plugin/plugin.json'))['version'])"` → `1.5.0` |
| SC-2 | Both Result blocks end with `- **Plugin version:** 1.5.0`; every `plugin-version*.md` grader encodes `1.5.0` in pattern and description | `grep -n 'Plugin version:\*\*' skills/agentic-backlog/SKILL.md skills/workflow-status/SKILL.md` → both files carry `- **Plugin version:** 1.5.0`; the grader `evals/workflow-status-reads-event-log/graders/plugin-version.md` has `pattern: '(?:^|\n)[^\n]*Plugin version[:*` \t]*1\.5\.0(?![0-9]|\.[0-9])'`; lint check 11 reports no problem in the final lint run |
| SC-3 | Lint exits 0, summary ends `plugin version 1.5.0` | Final lint run above: exit 0, `lint_plugin: 0 problem(s); plugin version 1.5.0` |
| SC-4 | README `## What's new in 1.5.0` has one linked bullet per §4.1 B feature; every link resolves | Section inspected: each bullet carries one or more `See [...](#...)` links; the final lint run prints no `broken anchor` line |
| SC-5 | `scoped-verification contract` appears in the README `**Lint:**` bullet | `grep -n "scoped-verification contract" README.md` → one match, in the `- **Lint:**` bullet |
| SC-6 | Fixture data unchanged | `git diff --quiet origin/main -- evals/gate-cheaper-regates/fixture.sh` → exit 0 |
| SC-7 | Red run reports `plugin-version contract:` problems; green run reports `0 problem(s)` | See the Red section (problem lines all prefixed `plugin-version contract:`) and the Green section (`lint_plugin: 0 problem(s); plugin version 1.5.0`) above |
