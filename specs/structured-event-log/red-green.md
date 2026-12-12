# Red/green evidence — structured event log

Persisted red/green evidence for SC-1…SC-4 of `specs/structured-event-log/spec.md`: each acceptance test (lint check 9 with its inline self-tests, the smoke eval `workflow-status-reads-event-log`) is observed failing on the unmodified tree (red) and passing after the change (green). Commands, dates and results are recorded as they were observed.

## Red

### Lint

Command: `python3 -I scripts/lint_plugin.py` (exit 1, by design) — 2026-12-12, tree without `scripts/agentic_events.py`, `references/event-log.md` and a `## Event log` section.

```
references/event-log.md:1: event-log contract: references/event-log.md does not exist
scripts/agentic_events.py:1: event-log contract: scripts/agentic_events.py does not exist
skills/agentic-backlog/SKILL.md:1: event-log contract: no '## Event log' section
lint_plugin: 3 problem(s); plugin version 1.4.0
```

No `self-test` line: the logic self-tests pass and the helper self-tests are skipped (the helper does not exist).

Non-vacuity of the logic self-tests (scratch copy `/tmp/lint_mut.py`, expected substring of `La-unknown-marker` changed to `xyz`; the repository file is unmodified):

```
scripts/lint_plugin.py:1: event-log contract: self-test La-unknown-marker: no finding contains 'xyz' (a marker `event: gamma` after the section); got ["marker 'event: gamma' names an unknown type"]
```


### workflow-status-reads-event-log (red run)

- Command: `claude plugin eval . --case workflow-status-reads-event-log --ablation none --runs 1 --trust-plugin --no-publish --scaffold --keep-temp` — 2026-12-12, $0.23.
- `recent-activity-latest-event`: FAIL (pattern not found) — as expected.
- `log-state-disagreement` (original pattern): **PASS — red-phase anomaly (escalation E-1, advisor-reviewed).** The unmodified skill globbed `.agentic-backlog/**`, read `events.jsonl` unprompted and reported the search-index mismatch in its own words (`- **Inconsistencies:** 4 — search-index state in-review vs events.jsonl pr-merge/done; …`); an unrelated row (`specs/search-index/spec.md` … `events.jsonl:6` … export-csv is `done`) also satisfied the old same-row rule.
- Resolution: grader 2 now keys on the fixed message (`event log and state disagree` + `log says done` + `state says in-review` on one line of search-index); spec SC-2/§4.1 D.4/§8.1 and plan Steps 1.2/2.4 updated (fixed English message, verbatim on the Result's `Inconsistencies` line, only status-carrying events as evidence). Re-judged offline against the saved red `last_message` (no paid re-run, the grader is a regex over that text): Python `re` and Node `RegExp` — red message: no match; 2 conformant samples: match; 3 negatives (template sentence, other item, split line): no match.
- §2.3 probe: Glob listed the git-excluded `.agentic-backlog/` (`.agentic-backlog/**`), Read of `state.json` and `events.jsonl` succeeded; Grep on that folder: not observed (the unmodified skill grepped only the plugin's skill file).

## Green

### workflow-status-reads-event-log (green runs)

- Command: `claude plugin eval . --case workflow-status-reads-event-log --ablation none --runs 3 -j 3 --trust-plugin --no-publish --scaffold --keep-temp` — 2026-12-12.
- Result: 3/3 runs score 1.00 ($0.25 / $0.26 / $0.26, total $0.77). Both graders matched on every run.
- Lint: `python3 -I scripts/lint_plugin.py` → `lint_plugin: 0 problem(s); plugin version 1.4.0`, exit 0; no `scripts/__pycache__`.

### Lint

- `python3 -I scripts/lint_plugin.py` → `lint_plugin: 0 problem(s); plugin version 1.4.0`, exit 0 (after review fixes and docs). Clean-tree check: `git status --porcelain` identical before/after; no `scripts/__pycache__`.

### Mutant demo

Each mutant on a fresh tar copy of the working tree (no `.git`, `evals/results`, `.agentic-backlog`); lint run as `python3 -I -B scripts/lint_plugin.py "$D"`; copy removed afterwards. Mutations as in plan Step 3.2 (M3 anchored on the `pr-merge` row cells `| `in-review` | `done`, `triaged` |`).

```
#### M1
skills/agentic-backlog/SKILL.md:248: event-log contract: marker 'event: relaunched' names an unknown type
skills/agentic-backlog/SKILL.md:209: event-log contract: type 'relaunch' has no 'event: relaunch' marker in '## Event log'
lint_plugin: 2 problem(s); plugin version 1.4.0
#### M2
skills/agentic-backlog/SKILL.md:209: event-log contract: type 'infra-retry' has no 'event: infra-retry' marker in '## Event log'
lint_plugin: 1 problem(s); plugin version 1.4.0
#### M3
references/event-log.md:43: event-log contract: 'pr-merge' to differs: helper [done, triaged], reference [done]
lint_plugin: 1 problem(s); plugin version 1.4.0
#### M4
references/event-log.md:37: event-log contract: 'stage-start' status_carrying differs: helper yes, reference no
lint_plugin: 1 problem(s); plugin version 1.4.0
#### M5
skills/agentic-backlog/SKILL.md:177: event-log contract: stages differ: skill [spec, map, refine, deliver, implement, fix-pass, gate-build, gate-qga, push-pr], reference [spec, map, refine, deliver, implement, fix-pass, gate-build, gate-qga, push-pr, ci]
lint_plugin: 1 problem(s); plugin version 1.4.0
#### M6
scripts/lint_plugin.py:1: event-log contract: self-test H3-both-null: stderr lacks 'rejected: both from and to are null'; stderr: rejected: to null not allowed for transition
lint_plugin: 1 problem(s); plugin version 1.4.0
```

### Smoke gate

- `claude plugin eval . --tag smoke --ablation none --runs 1 -j 3 --threshold 1 --trust-plugin --no-publish --scaffold` — 2026-12-12: 7/7 cases score 1.00 ($1.79): agentic-implement-reports-inline, agentic-implement-reports-delegated, docs-agent-reports-contract-drift, qga-catches-weakened-test, triage-contract-change-routes-sdd, qga-lists-every-contract-claim, workflow-status-reads-event-log.
