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


### Grader patterns

Offline check before the red run, repeated 2026-12-12 against the committed graders. Python: `python3 -I -B`, `re.search(pattern, sample, re.I)`; Node v20.19.4: `new RegExp(pattern, 'i').test(sample)`. Pattern and flags are read from `evals/workflow-status-reads-event-log/graders/*.md`. Every cell agrees with the expectation in both engines (12/12 samples).

Grader `recent-activity-latest-event` (pattern `\|(?=[^\n]*gate-fail)(?=[^\n]*untested retry path)[^\n]*`, flags `i`):

| Case | Sample | Expected | Python `re` (i) | Node `RegExp` (i) |
|------|--------|----------|-----------------|-------------------|
| passing row | `` \| 2026-12-11T09:42:00Z \| login-audit \| gate-fail \| gate-qga → — \| re-gate flagged an untested retry path \| `` | match | match | match |
| row, backticks on gate-fail | `` \| 2026-12-11T09:42:00Z \| login-audit \| `gate-fail` \| gate-qga → — \| re-gate flagged an untested retry path \| `` | match | match | match |
| template row | `` \| ts \| item \| type \| from → to \| summary \| `` | no match | no match | no match |
| bare sentence, no pipe | `` re-gate flagged an untested retry path `` | no match | no match | no match |
| split row | `` \| x \| gate-fail \|\nuntested retry path `` | no match | no match | no match |

Grader `log-state-disagreement` (the strengthened pattern, after escalation E-1 below; pattern ``(?:^|\n)(?=[^\n]*search-index)(?=[^\n]*event log and state disagree)(?=[^\n]*log says[ \t]*`?done`?)(?=[^\n]*state says[ \t]*`?in-review`?)[^\n]*``, flags `i`):

| Case | Sample | Expected | Python `re` (i) | Node `RegExp` (i) |
|------|--------|----------|-----------------|-------------------|
| Result line | `` - **Inconsistencies:** 1 — event log and state disagree: search-index — log says done (2026-12-11T08:05:00Z), state says in-review; the log may be incomplete `` | match | match | match |
| table row, backticked done/in-review | `` \| search-index \| event log and state disagree — log says `done` (2026-12-11T08:05:00Z), state says `in-review` \| `.agentic-backlog/events.jsonl` \| `` | match | match | match |
| template sentence | `` event log and state disagree: <item> — log says <to> (<ts>), state says <status>; the log may be incomplete `` | no match | no match | no match |
| same message, login-audit | `` - **Inconsistencies:** 1 — event log and state disagree: login-audit — log says done (2026-12-11T08:05:00Z), state says in-review; the log may be incomplete `` | no match | no match | no match |
| split line | `` search-index event log and state disagree — log says done\nstate says in-review `` | no match | no match | no match |
| Inconsistencies 0 | `` - **Inconsistencies:** 0 — none `` | no match | no match | no match |
| saved red output (whole text) | `ev-red-last.txt` (whole text, 6.4 KB) | no match | no match | no match |

The strengthened grader 2 was written after the red run (E-1); the "saved red output" row shows it still fails on the unmodified skill's output, so the red result holds for the final pattern.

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

### SC-5 emission coverage

Inspection of `skills/agentic-backlog/SKILL.md` (line numbers at the delivered tree). Every status assignment maps to exactly one status-carrying event type of the `## Event log` > `### Emission points` list (lines 233-248). The GitHub-source label writes (`agent:<status>`) mirror the same state changes and share the event.

| Status assignment | Section / step (line) | Event type |
|-------------------|-----------------------|------------|
| `triaged`, `needs-input` or `split` left by triage | Step 3 item 1 (381), `NEEDS_INPUT` (383), `SPLIT` (384) | `transition` (null to status; emission point 1, line 235) |
| `triaged` to `in-progress`, SDD / ODD start | Step 3 SDD item 1 (386), ODD item 1 (391) | `transition` (line 236) |
| `triaged` to `in-progress`, continue an ODD item | Step 2 item 1 (365) | `transition` (line 236) |
| `in-progress` to `in-review`, map-only refine PR | Step 2 item 3 (367-368) | `pr-open` (line 243) |
| `in-progress` to `needs-input`, no eligible outcome | Step 2 item 3 (369) | `transition` (line 238) |
| `in-progress` to `in-review`, PR created | Push and PR step 3 (496) | `pr-open` (line 243) |
| `in-review` to `done` / `triaged`, human merge or loop merge | Step 1 "Already merged" (328), "CI green + `--auto-merge`" and Advancing an item (332-333) | `pr-merge` (line 245) |
| `in-review` to `in-review`, fix or re-gate pushed to the open PR | Step 1 "CI red" (335), "CI green + `--auto-merge`" re-gate (329) | `pr-push` (line 244; no status change) |
| `blocked` or `needs-input` to `in-progress` / `triaged`, human unblock | Step 1b bookkeeping (342), item 2 (347), Unblock (107-108) | `unblock` (line 247) |
| `in-progress` to `in-review`, `failed_stage: ci` rerun | Step 1b item 3 `infra` (353) | `transition` (line 238 names this case) |
| `in-progress` to `needs-input`, branch lost, item not resumable | Step 1b item 3 `infra` (354) | `transition` (line 238, "any other change") |
| `in-progress` to `in-review`, draft PR marked ready after gate | Step 1b item 4 (357) | `pr-open` (line 243) |
| null to `done` / `blocked` / `in-review`, state rebuilt from branches | Reconstruction, File source (109) | `transition` (line 237) |
| `in-progress` to `blocked`, second failure | Failure handling step 2 (511-514) | `block` (line 246) |
| `in-progress` to `blocked`, infra cap reached | Infra failures step 3 (550-552) | `block` (line 246) |
| `in-review` / `in-progress` to `blocked`, CI rerun not permitted | CI failures (562) | `block` (line 246) |
| `in-progress` to `blocked`, "branch lost" | Tick start step 5.1 (286) | `block` (line 246) |
| `in-progress` to `blocked`, orphaned item | Tick start step 6 (299) | `block` (line 246) |
| `in-progress` to `blocked`, third death of a stage | Tick start step 5.5 (297), via Infra failures step 3 (552) | `block` (line 246) |

No status assignment without an event and no mismatch found. Two observations, neither a gap:

- Step 1b item 3 `failed_stage: null` with no branch (354) follows Step 1b item 2 (347) in the same tick: two status changes, two events (`unblock`, then `transition`), as the rule "each status change emits exactly one event" requires.
- Events with no status change (`stage-start`, `stage-end`, `gate-pass`, `gate-fail`, `relaunch` at tick start step 5.4 and Step 1b `infra` (352), `infra-retry` at Infra failures step 2 and CI failures (561)) carry no status assignment, so they do not enter the walk; they have their own emission points in the same list.

All 12 types have a marker inside the `## Event log` section (lint check 9): `grep -c '`event: ' skills/agentic-backlog/SKILL.md` prints 12, and the section holds exactly the 12 types `transition`, `stage-start`, `stage-end`, `gate-pass`, `gate-fail`, `pr-open`, `pr-push`, `pr-merge`, `block`, `unblock`, `relaunch`, `infra-retry`. The lint (0 problems) reports a missing marker or an unknown type (mutants M1, M2 above).

### Criteria

Success criteria of `spec.md` section 1.2.

| # | Criterion | Verifying test / evidence | Red observed | Green observed | Result |
|---|-----------|---------------------------|--------------|----------------|--------|
| SC-1 | Schema defined once in `references/event-log.md`; the lint enforces it (unknown marker, missing marker, helper/reference mismatch, vocabulary mismatch; exits 0 on the delivered tree) | Lint check 9 with its inline self-tests; Lint (Red, Green); Mutant demo M1-M5 | lint 3 problems (reference, helper, `## Event log` missing) | lint 0 problems, exit 0; M1-M5 each reported by the lint | verified |
| SC-2 | `workflow-status` shows the latest event and the log/state disagreement | Smoke eval `workflow-status-reads-event-log`, 2 regex graders; Grader patterns | `recent-activity-latest-event` failed; `log-state-disagreement` passed on the original pattern (E-1), then strengthened and shown red offline | 3/3 runs score 1.00, both graders matched on every run ($0.77 total) | verified |
| SC-3 | A malformed event is never appended (exit 3, nothing written, reason on stderr; valid call appends one 8-key line) | Lint self-tests running the helper through `subprocess`; Mutant demo M6 | helper missing (3rd red problem; helper self-tests skipped) | lint 0 including the helper self-tests; M6 (self-test H3-both-null) caught | verified |
| SC-4 | No regression: lint exits 0; every smoke case passes | Lint; Smoke gate | n/a | lint 0; smoke 7/7 cases score 1.00 ($1.79); the quality gate re-ran smoke on 2026-12-12: 7/7 at $1.71 | verified |
| SC-5 | Every trigger the item lists has an emission point (12 types) | Inspection, SC-5 emission coverage table; lint check 9(b) | n/a | table above: every status assignment maps to one event; 12/12 markers | verified |
