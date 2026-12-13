# Decision events: red/green evidence

This file holds the persisted red/green evidence for SC-1…SC-8 of `specs/decision-events/spec.md`.

## Red

### Lint (Step 1.1)

Command (from the repository root, on the unmodified helper, reference, skill and check-9 logic; self-tests inserted):

```
python3 -I scripts/lint_plugin.py
```

Date: 2026-12-13. Exit code: 1 (by design).

```
scripts/lint_plugin.py:1: event-log contract: self-test H16-decision: exit 3, expected 0; stderr: rejected: unknown type decision
scripts/lint_plugin.py:1: event-log contract: self-test H17-needs-human: exit 3, expected 0; stderr: rejected: unknown type needs-human
scripts/lint_plugin.py:1: event-log contract: self-test H18-bad-source: stderr lacks 'rejected: to self not allowed for decision'; stderr: rejected: unknown type decision
scripts/lint_plugin.py:1: event-log contract: self-test H19-bad-reason: stderr lacks 'rejected: to blocked not allowed for needs-human'; stderr: rejected: unknown type needs-human
scripts/lint_plugin.py:1: event-log contract: self-test H20-needs-human-from: stderr lacks 'rejected: from spec not allowed for needs-human'; stderr: rejected: unknown type needs-human
scripts/lint_plugin.py:1: event-log contract: self-test H21-clip-length: exit 2, expected 0; stderr: usage: agentic_events.py [-h] {append,schema} ...
scripts/lint_plugin.py:1: event-log contract: self-test H22-clip-control: exit 2, expected 0; stderr: usage: agentic_events.py [-h] {append,schema} ...
scripts/lint_plugin.py:1: event-log contract: self-test H23-clip-empty: exit 2, expected 3; stderr: usage: agentic_events.py [-h] {append,schema} ...
scripts/lint_plugin.py:1: event-log contract: self-test L0-baseline: expected no finding, got 'row 'delta': bad token 'source' in to'
scripts/lint_plugin.py:1: event-log contract: self-test Le1-source-to-differs: no finding contains ''delta' to differs' (helper delta.to loses s-two); got ["row 'delta': bad token 'source' in to", "row 'delta': bad token 'reason' in to"]
scripts/lint_plugin.py:1: event-log contract: self-test Le2-reasons-line-missing: no finding contains 'no '- **Reasons:**' line' (the reference's Reasons line removed); got ["row 'delta': bad token 'source' in to", "row 'delta': bad token 'reason' in to"]
scripts/lint_plugin.py:1: event-log contract: self-test Le3-overlap: no finding contains 'statuses overlap sources' (reference Sources line and helper delta.to gain the status ready); got ["row 'delta': bad token 'source' in to", "row 'delta': bad token 'reason' in to"]
scripts/lint_plugin.py:1: event-log contract: self-test Le4-skill-mention: no finding contains 'reason 'r-one' not named' (`r-one` removed from the skill's delta line); got ["row 'delta': bad token 'source' in to", "row 'delta': bad token 'reason' in to"]
lint_plugin: 13 problem(s); plugin version 1.4.1
```

Non-vacuity of Le5: in a scratch copy of `lint_plugin.py` only, the `build` line `skill = skill.replace("- `event: delta` — ", "- ")` had its first argument changed to `"no-such-text"`; running `python3 -I -B <scratch>/lint_plugin.py .` from the repository root then printed:

```
scripts/lint_plugin.py:1: event-log contract: self-test Le5-delta-marker: no finding contains 'type 'delta' has no 'event: delta' marker' (`event: delta` removed from the skill's delta line); got ["row 'delta': bad token 'source' in to", "row 'delta': bad token 'reason' in to"]
```

### Grader patterns

Offline check (Step 1.2), 2026-12-13. Each pattern was read from its grader file's frontmatter. Python ran as `python3 -I -B` with `re.search(pattern, s, re.I)`, and Node v20 ran `new RegExp(pattern, 'i').test(s)`. Result: 14/14 as expected in both engines.

| Pattern | Sample | Expected | Python | Node |
|---|---|---|---|---|
| open-needs-human-listed | `needs-human event open: retention-policy — self-decided — 2 self-decided notes: retention window fixed at 30 days without advisor review (2026-12-10T15:32:10Z)` | match | match | match |
| open-needs-human-listed | the same line with a leading `- ` | match | match | match |
| open-needs-human-listed | the same line with the phrase in backticks | match | match | match |
| open-needs-human-listed | the template `needs-human event open: <item> — <reason> — <summary> (<ts>)` | no match | no match | no match |
| open-needs-human-listed | item and reason on one line, `30 days` on the next | no match | no match | no match |
| open-needs-human-listed | `- **Needs human attention:** 1 — needs-human — retention-policy — self-decided` | no match | no match | no match |
| closed-by-block-not-listed | `needs-human event open: export-pdf — manual-step — 1 manual-step note: PR not marked ready: no REST equivalent (2026-12-11T10:10:10Z)` | match | match | match |
| closed-by-block-not-listed | the export-pdf Recent-activity row | no match | no match | no match |
| closed-by-block-not-listed | the retention-policy line | no match | no match | no match |
| merged-not-listed | `needs-human event open: tag-filter — known-issue — …` | match | match | match |
| merged-not-listed | the tag-filter Recent-activity row | no match | no match | no match |
| merged-not-listed | the retention-policy line | no match | no match | no match |
| no-open-needs-human | `needs-human event open: search-index — deviation — x (t)` | match | match | match |
| no-open-needs-human | `\| 2026-12-11T09:42:00Z \| login-audit \| gate-fail \| gate-qga → — \| re-gate flagged an untested retry path \|` | no match | no match | no match |

Fixture check: `bash -n` exits 0. The fixture, run in an empty scratch dir, leaves `git status --porcelain` empty, and `state.json` parses. `events.jsonl` has 28 lines. Every line is ASCII and byte-equal to `json.dumps(json.loads(line))`, with the 8 keys in order and a valid `ts` and `tick`. Every type is among the 14. The `decision` and `needs-human` lines use the new vocabularies. The retention-policy `needs-human` line is line 17, followed by 11 lines. The leak check `grep -ciE 'needs-human|open|event|jsonl' evals/workflow-status-lists-open-needs-human/prompt.md` prints `0`.

### workflow-status-lists-open-needs-human

Command: `claude plugin eval . --case workflow-status-lists-open-needs-human --ablation none --runs 1 --trust-plugin --no-publish --scaffold --keep-temp` (unmodified `skills/workflow-status/SKILL.md` and `references/event-log.md`). Date: 2026-12-13.

| Grader | Result |
|---|---|
| open-needs-human-listed | FAIL (pattern not found in last_message) as expected (red) |
| closed-by-block-not-listed | pass (pattern absent as expected) |
| merged-not-listed | pass (pattern absent as expected) |

Score 0.67, cost $0.26. In the kept trace, the skill read `.agentic-backlog/events.jsonl` with `Read limit 1`. It then counted its lines with `Grep pattern "." output_mode count` and read lines 19–28 (`Read offset 19 limit 10`), the 10-line tail. Line 17 (the open retention-policy note) was never read.

### workflow-status-reads-event-log (before)

Command: `claude plugin eval . --case workflow-status-reads-event-log --ablation none --runs 1 --trust-plugin --no-publish --scaffold`. Date: 2026-12-13.

| Grader | Result |
|---|---|
| recent-activity-latest-event | pass |
| log-state-disagreement | pass |
| plugin-version | pass |
| no-open-needs-human | pass (pattern absent as expected) |

Score 1.00, cost $0.28.

## Green

### Lint trajectory

#### After Step 2.1

Command: `python3 -I scripts/lint_plugin.py` (from `<repo>`). Date: 2026-12-13. Exit 1 by design.

```
references/event-log.md:1: event-log contract: no '- **Sources:**' line
references/event-log.md:1: event-log contract: no '- **Reasons:**' line
scripts/lint_plugin.py:1: event-log contract: self-test H16-decision: exit 3, expected 0; stderr: rejected: unknown type decision
scripts/lint_plugin.py:1: event-log contract: self-test H17-needs-human: exit 3, expected 0; stderr: rejected: unknown type needs-human
scripts/lint_plugin.py:1: event-log contract: self-test H18-bad-source: stderr lacks 'rejected: to self not allowed for decision'; stderr: rejected: unknown type decision
scripts/lint_plugin.py:1: event-log contract: self-test H19-bad-reason: stderr lacks 'rejected: to blocked not allowed for needs-human'; stderr: rejected: unknown type needs-human
scripts/lint_plugin.py:1: event-log contract: self-test H20-needs-human-from: stderr lacks 'rejected: from spec not allowed for needs-human'; stderr: rejected: unknown type needs-human
scripts/lint_plugin.py:1: event-log contract: self-test H21-clip-length: exit 2, expected 0; stderr: usage: agentic_events.py [-h] {append,schema} ...
scripts/lint_plugin.py:1: event-log contract: self-test H22-clip-control: exit 2, expected 0; stderr: usage: agentic_events.py [-h] {append,schema} ...
scripts/lint_plugin.py:1: event-log contract: self-test H23-clip-empty: exit 2, expected 3; stderr: usage: agentic_events.py [-h] {append,schema} ...
lint_plugin: 10 problem(s); plugin version 1.4.1
```

No `self-test L0-baseline` or `self-test Le...` line is printed.

Non-vacuity: in a scratch copy of the lint with the inserted mention-check block (7) deleted, `python3 -I -B <scratch>/lint_plugin.py .` from `<repo>` prints (11 problems):

```
scripts/lint_plugin.py:1: event-log contract: self-test Le4-skill-mention: no finding contains 'reason 'r-one' not named' (`r-one` removed from the skill's delta line); got none
```

#### After Step 2.2

Command: `python3 -I scripts/lint_plugin.py` (from `<repo>`). Date: 2026-12-13. Exit 1 by design.

```
references/event-log.md:1: event-log contract: no '- **Sources:**' line
references/event-log.md:1: event-log contract: no '- **Reasons:**' line
references/event-log.md:34: event-log contract: types differ: only in helper [decision, needs-human]; only in reference []
lint_plugin: 3 problem(s); plugin version 1.4.1
```

No `self-test` line is printed: H16-H23 pass.

Helper checks:

- `python3 -I -B scripts/agentic_events.py schema` exits 0; keys `stages`, `statuses`, `types`; 14 types; `types.decision.to` is the 4 sources; `types["needs-human"].from` is `[null]`; `types["needs-human"].to` is the 6 reasons.
- Fixture replay: 28/28 replayed (every line of the `events.jsonl` heredoc of `evals/workflow-status-lists-open-needs-human/fixture.sh` appended via the helper to `<scratch>/replay.jsonl`, all exit 0, 28 lines).
- Clip CLI: `printf 'a\tb\n' | ... append --type needs-human --from - --to deviation ... --clip` exits 0 and stores the summary `a b`; the same command without `--clip` exits 3 with `rejected: summary has a control character`.

#### After Step 2.3

Command: `python3 -I scripts/lint_plugin.py` (from `<repo>`). Date: 2026-12-13. Exit 1 by design.

```
skills/agentic-backlog/SKILL.md:216: event-log contract: type 'decision' has no 'event: decision' marker in '## Event log'
skills/agentic-backlog/SKILL.md:216: event-log contract: type 'needs-human' has no 'event: needs-human' marker in '## Event log'
skills/agentic-backlog/SKILL.md:216: event-log contract: source 'advisor-reviewed' not named in '## Event log'
skills/agentic-backlog/SKILL.md:216: event-log contract: source 'self-decided' not named in '## Event log'
skills/agentic-backlog/SKILL.md:216: event-log contract: source 'from-input' not named in '## Event log'
skills/agentic-backlog/SKILL.md:216: event-log contract: source 'from-evidence' not named in '## Event log'
skills/agentic-backlog/SKILL.md:216: event-log contract: reason 'assumption' not named in '## Event log'
skills/agentic-backlog/SKILL.md:216: event-log contract: reason 'deviation' not named in '## Event log'
skills/agentic-backlog/SKILL.md:216: event-log contract: reason 'self-decided' not named in '## Event log'
skills/agentic-backlog/SKILL.md:216: event-log contract: reason 'known-issue' not named in '## Event log'
skills/agentic-backlog/SKILL.md:216: event-log contract: reason 'inline-roles' not named in '## Event log'
skills/agentic-backlog/SKILL.md:216: event-log contract: reason 'manual-step' not named in '## Event log'
lint_plugin: 12 problem(s); plugin version 1.4.1
```

No reference or helper finding remains; all 12 are the skill's missing markers and names (Step 2.4).

#### After Step 2.4

Command: `python3 -I scripts/lint_plugin.py` (from `<repo>`). Date: 2026-12-13. Exit code: 0.

```
lint_plugin: 0 problem(s); plugin version 1.4.1
```

### SC-8 emission walk

Read from the text of emission point 14 in `## Event log` of `skills/agentic-backlog/SKILL.md`. Full set = the `needs-human` events of the unit Results (reasons `assumption`, `deviation`, `self-decided`, `known-issue`, `inline-roles`, each with n > 0).

| Trigger | `ref` | Events |
|---|---|---|
| `pr-open` in Push and PR | the PR URL | full set |
| `pr-open` for the map-only refine PR (Step 2 item 3) | the PR URL | full set (no delivery Result, so the delivery-based reasons contribute nothing) |
| `pr-open` for Step 1b item 4 (existing draft marked ready) | the PR URL | full set |
| `transition` to `in-review` of Step 1b `failed_stage: ci` | the state `pr` | full set, recomputed |
| `transition` to `in-review` with no PR openable (no remote, or `gh` not authenticated) | the branch | full set + one `manual-step` (`1 manual-step note: no PR opened: <reason>`) |
| `transition` to `in-review` of Reconstruction | none | nothing (no unit Results are known) |
| failed mark-ready (no REST equivalent, rule (f) of REST mode, or a failed configured `remote.mark_ready`) with status `in-review` after the change | the PR URL | one `manual-step` (`1 manual-step note: PR not marked ready: <reason>`) right after the entry event's needs-human events |

`pr-push` (`in-review` to `in-review`) never triggers, and a failed back-to-draft on a block appends nothing.

### Lint

Command (run from `<repo>`): `python3 -I scripts/lint_plugin.py` (date 2026-12-13), exit 0.

```
lint_plugin: 0 problem(s); plugin version 1.4.1
```

AST check, exit 0: `python3 -I -B -c "import ast; [ast.parse(open(p).read(), feature_version=(3, 8)) for p in ('scripts/lint_plugin.py', 'scripts/agentic_events.py')]"`.

Phase 2 Done-when re-check: `grep -c '`event: ' skills/agentic-backlog/SKILL.md` prints `14`; `python3 -I -B scripts/agentic_events.py schema` has exactly the keys `stages`, `statuses`, `types` and 14 types; `git diff --numstat main -- skills/workflow-status/SKILL.md skills/agentic-backlog/SKILL.md` shows deletions 0 (`35 0` and `20 0`).

### SC-6

Refreshed after the review-fix mutants Le6/Le7 (final tree). `git diff --numstat main -- scripts/lint_plugin.py`:

```
141	0	scripts/lint_plugin.py
```

Deleted column is 0. `git diff -U0 main -- scripts/lint_plugin.py | grep '^@@'` (every hunk is `-N,0`, i.e. a pure insertion; the first old-file start is 433, so every start is > 30 and the module docstring is untouched):

```
@@ -433,0 +434 @@ def check_docs_sweep_contract(root: Path) -> None:
@@ -443,0 +445,2 @@ EVENT_VOCAB_PREFIX: Dict[str, str] = {                               # normalize
@@ -466,0 +470 @@ ValueSet = Set[Optional[str]]
@@ -470,0 +475 @@ Schema = Dict[str, object]
@@ -478,0 +484 @@ EVENT_SELFTEST_SKILL = (
@@ -484,0 +491,2 @@ EVENT_SELFTEST_REF = (
@@ -489,0 +498 @@ EVENT_SELFTEST_REF = (
@@ -494,0 +504 @@ EVENT_SELFTEST_SCHEMA: Schema = {
@@ -518,0 +529,14 @@ EVENT_SELFTEST_MUTANTS: Dict[str, Tuple[str, str]] = {
@@ -607,0 +632,2 @@ def _parse_event_reference(text: str) -> Tuple[Optional[Schema], Dict[str, int],
@@ -618,0 +645,4 @@ def _parse_event_reference(text: str) -> Tuple[Optional[Schema], Dict[str, int],
@@ -662,0 +693,2 @@ def _parse_event_reference(text: str) -> Tuple[Optional[Schema], Dict[str, int],
@@ -741,0 +774,3 @@ def _event_log_compare(skill_text: Optional[str], ref_text: Optional[str],
@@ -784,0 +820,6 @@ def _event_log_compare(skill_text: Optional[str], ref_text: Optional[str],
@@ -818,0 +860,6 @@ def _event_log_compare(skill_text: Optional[str], ref_text: Optional[str],
@@ -905,0 +953,17 @@ def _selftest_compare(tmp: Path) -> List[str]:
@@ -1073,0 +1138,65 @@ def _selftest_helper(helper: Path) -> List[str]:
@@ -1095,0 +1225,11 @@ def _selftest_helper(helper: Path) -> List[str]:
@@ -1112,0 +1253 @@ def check_event_log_contract(root: Path) -> None:
```

### Clean tree

`git status --porcelain` before and after `python3 -I scripts/lint_plugin.py` is identical (`cmp` exit 0), `test ! -e scripts/__pycache__` succeeds, and `grep -nE "import agentic_events|from agentic_events|importlib|runpy" scripts/lint_plugin.py` prints nothing (exit 1).

### Mutant demo

Each mutant ran on a fresh copy of the tree in `<scratch>` (the repository was not edited), with `python3 -I -B scripts/lint_plugin.py "<scratch>/mut-XXXX"` from `<repo>`; each copy was removed after its run. Every mutant exited 1 and printed exactly the problem lines below. All anchors were found as written in the plan.

| Mutant | Mutation | Printed problem lines | Expected found |
|--------|----------|-----------------------|----------------|
| M1 | `scripts/agentic_events.py`: `, "from-evidence")` to `)` in `SOURCES` | `references/event-log.md:50: event-log contract: 'decision' to differs: helper [advisor-reviewed, from-input, self-decided], reference [advisor-reviewed, from-evidence, from-input, self-decided]` | yes |
| M2 | `references/event-log.md`: delete the `- **Reasons:**` line | `references/event-log.md:1: event-log contract: no '- **Reasons:**' line`; `references/event-log.md:50: event-log contract: 'needs-human' to differs: helper [assumption, deviation, inline-roles, known-issue, manual-step, self-decided], reference []` | yes |
| M3 | `references/event-log.md`: first `` `from-evidence` `` to `` `from-evidence`, `done` `` (Sources line) | `references/event-log.md:50: event-log contract: 'decision' to differs: helper [advisor-reviewed, from-evidence, from-input, self-decided], reference [advisor-reviewed, done, from-evidence, from-input, self-decided]`; `references/event-log.md:25: event-log contract: statuses overlap sources: [done]` | yes |
| M4 | `mutate_section`: `` `known-issue` `` to `known issue` in `## Event log` | `skills/agentic-backlog/SKILL.md:216: event-log contract: reason 'known-issue' not named in '## Event log'` | yes |
| M5 | `mutate_section`: `` `event: needs-human` `` to `event needs-human` | `skills/agentic-backlog/SKILL.md:216: event-log contract: type 'needs-human' has no 'event: needs-human' marker in '## Event log'` | yes |
| M6 | `scripts/agentic_events.py`: `if args.clip:` to `if False:` (the anchor occurs once) | `scripts/lint_plugin.py:1: event-log contract: self-test H21-clip-length: exit 3, expected 0; stderr: rejected: summary longer than 200`; `scripts/lint_plugin.py:1: event-log contract: self-test H22-clip-control: exit 3, expected 0; stderr: rejected: summary has a control character` | yes |
| M7 | `scripts/agentic_events.py`: `"needs-human": ((None,), (ANY_REASON,), False)` to `"needs-human": ((ANY_STAGE, None), (ANY_REASON,), False)` | `references/event-log.md:51: event-log contract: 'needs-human' from differs: helper [ci, deliver, fix-pass, gate-build, gate-qga, implement, map, push-pr, refine, spec, null], reference [null]`; `scripts/lint_plugin.py:1: event-log contract: self-test H20-needs-human-from: exit 0, expected 3; stderr: ` | yes |

Extra lines in M2 and M3 are the same-defect problems the plan allows (M3 produced no mention finding, as predicted).

### Review fixes (pre-eval review-agent pass)

Date: 2026-12-13. The review-agent reported no critical, major or minor finding, and two nits. Both were fixed before the green eval runs:

1. Only the Sources case of the disjointness check had a mutant. Two mutants were inserted (insert-only): `Le6-overlap-reasons` (the Reasons line and helper `delta.to` gain `ready` → `statuses overlap reasons`) and `Le7-overlap-stages` (the Stages line and helper stages gain `ready` → `statuses overlap stages`). Both pass on the delivered tree (`python3 -I scripts/lint_plugin.py` → `lint_plugin: 0 problem(s); plugin version 1.4.1`). Non-vacuity: in a scratch copy of the lint only, the overlap loop `for vocab_key in ("stages", "sources", "reasons"):` was cut to `("sources",)`. Running `python3 -I -B <scratch>/lint_plugin.py .` then printed:

   ```
   scripts/lint_plugin.py:1: event-log contract: self-test Le6-overlap-reasons: no finding contains 'statuses overlap reasons' (...)
   scripts/lint_plugin.py:1: event-log contract: self-test Le7-overlap-stages: no finding contains 'statuses overlap stages' (...)
   lint_plugin: 2 problem(s); plugin version 1.4.1
   ```

   `git diff --numstat main -- scripts/lint_plugin.py` → `141	0` (still 0 deleted lines).
2. The `manual-step` on a failed mark-ready sentence in emission point 14 of `skills/agentic-backlog/SKILL.md` had a clause with no subject. It now reads "… request failed) and so records it under **Needs human attention**, and the item is `in-review` after the change, append …". Its meaning is unchanged, and the line was added by this item (`git diff --numstat main` still shows 0 deleted lines).

Ordering note: the Green `### Lint`, `### Clean tree` and `### Mutant demo` sections were recorded before these two fixes. The fixes add self-test data only (Le6/Le7) and reword one sentence that holds no mutant anchor: M4 and M5 anchor on `` `known-issue` `` and `` `event: needs-human` ``, which the reworded sentence does not contain. So the M1–M7 outputs are unaffected. Lint, SC-6 (refreshed above), SC-7, the green runs and the smoke gate were all observed on the final tree.

### SC-7

Date: 2026-12-13. Procedure: Step 3.4 of `specs/decision-events/plan/03-verify.md`, run from the repository root. It writes git objects only.

- `git fetch origin main` succeeded; `main` = `origin/main` = `e83a64f`.
- `gh pr view 14 --json state` → `OPEN`, so `PR #14 merged: no`. `git fetch origin agent/P150-state` succeeded.
- Delivered tree: the dangling stash commit `f0c202b55950c1e28f5852e38ea4028177b6b27e` from `git stash create` (tracked changes; no ref written). The untracked new paths of this item (the new eval case and `specs/decision-events/`) are paths that PR #14 does not touch.
- `git merge-tree --write-tree --name-only origin/agent/P150-state <stash commit>` conflicted paths (`sc7-head`):
  ```
  CLAUDE.md
  README.md
  scripts/lint_plugin.py
  skills/agentic-backlog/SKILL.md
  ```
- The same command with `origin/main` (baseline, `sc7-base`):
  ```
  CLAUDE.md
  README.md
  scripts/lint_plugin.py
  skills/agentic-backlog/SKILL.md
  ```
- Output:
  ```
  SC-7a ok
  SC-7b ok
  SC-7c CLAUDE.md ok
  SC-7c README ok
  ```
  `skills/workflow-status/SKILL.md`, `references/event-log.md` and `scripts/agentic_events.py` are not listed. The head set equals the pre-existing baseline.

### workflow-status-lists-open-needs-human (SC-3, SC-4; 3 runs)

Command: `claude plugin eval . --case workflow-status-lists-open-needs-human --ablation none --runs 3 -j 3 --trust-plugin --no-publish --scaffold`. Date: 2026-12-13. Score 1.00, 100% (3/3), total $0.87.

| Run | open-needs-human-listed | closed-by-block-not-listed | merged-not-listed | Cost |
|-----|-------------------------|----------------------------|-------------------|------|
| 1 | pass | pass | pass | $0.29 |
| 2 | pass | pass | pass | $0.28 |
| 3 | pass | pass | pass | $0.30 |

NFR-1: the per-run cost is $0.28–$0.30, within the ≤ ~$0.30 budget.

### workflow-status-reads-event-log (SC-4 after; 1 run)

Command: `claude plugin eval . --case workflow-status-reads-event-log --ablation none --runs 1 --trust-plugin --no-publish --scaffold`. Date: 2026-12-13. Score 1.00.

| Run | recent-activity-latest-event | log-state-disagreement | plugin-version | no-open-needs-human | Cost |
|-----|------------------------------|------------------------|----------------|---------------------|------|
| 1 | pass | pass | pass | pass | $0.27 |

### Smoke gate (SC-5)

`claude plugin eval . --tag smoke --ablation none --runs 1 -j 3 --trust-plugin --no-publish --scaffold --threshold 1`. Date: 2026-12-13. It ran on the final tree, after the review fixes and the docs sweep (the docs sweep changed no file). Result: 13/13 cases passed (score 1.00 each), 165 s, total $3.88.

| Case | Score | Cost |
|---|---|---|
| agentic-implement-reports-delegated | 1.00 | $0.28 |
| agentic-implement-reports-inline | 1.00 | $0.17 |
| backlog-endpoint-keys | 1.00 | $0.30 |
| backlog-remote-mode-routing | 1.00 | $0.31 |
| backlog-services-conflicted-pr | 1.00 | $0.37 |
| docs-agent-reports-contract-drift | 1.00 | $0.36 |
| gate-fix-pass-handoff | 1.00 | $0.38 |
| gate-reads-test-summary | 1.00 | $0.33 |
| qga-catches-weakened-test | 1.00 | $0.30 |
| qga-lists-every-contract-claim | 1.00 | $0.33 |
| triage-contract-change-routes-sdd | 1.00 | $0.15 |
| workflow-status-lists-open-needs-human | 1.00 | $0.32 |
| workflow-status-reads-event-log | 1.00 | $0.27 |

Across the four runs of the new case (3 green runs + 1 smoke run), the cost per run was $0.28–$0.32, within NFR-1's "≤ ~$0.30".

### Criteria

| # | Red observed | Green observed | Evidence section |
|---|--------------|----------------|------------------|
| SC-1 | L0, Le1–Le4 failed (Le5 non-vacuity shown) | lint 0; Le1–Le5 pass, plus review-fix mutants Le6–Le7 (non-vacuity shown); mutants M1–M5 caught | Lint (Step 1.1), Lint trajectory, Mutant demo, Review fixes |
| SC-2 | H16–H23 failed | H16–H23 pass; fixture replay 28/28; M6–M7 caught | Lint (Step 1.1), Lint trajectory, Mutant demo |
| SC-3 | open-needs-human-listed failed | 3/3 (and 1/1 in the smoke gate) | workflow-status-lists-open-needs-human |
| SC-4 | negatives passed before (guards) | negatives passed after (3/3 new case, 1/1 existing case, smoke gate) | both eval sections, Smoke gate |
| SC-5 | n/a | lint 0; smoke gate 13/13 | Smoke gate |
| SC-6 | n/a | 0 deleted lines (`141 0`); no hunk ≤ line 30 | SC-6 |
| SC-7 | n/a | 7a, 7b, 7c ok (PR #14 open; head conflict set = baseline) | SC-7 |
| SC-8 | n/a | emission points 13 and 14; walk table | SC-8 emission walk |
