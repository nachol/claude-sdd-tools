# Spec — Decision and human-needed events in the event log

## 1. Problem Statement

The backlog loop's event log (`.agentic-backlog/events.jsonl`, introduced in 1.4.1 by `specs/structured-event-log/spec.md`) records status transitions, stages, gates and PRs. It does not record:

1. the **decisions** the workflows made and how each was resolved (`advisor-reviewed`, `self-decided`, `from-input`, `from-evidence`), and
2. the **items that wait on the human** after a unit reached review: the entries the loop writes under **Needs human attention** in a PR body (assumptions, deviations, self-decided escalations, known issues, the inline-roles line, manual steps).

An owner's dashboard that reads the log therefore cannot show "decisions pending on your side", and `workflow-status` cannot list them from the log. Blocked and needs-input items are already visible (status-carrying `block` / `transition` events and `state.json`); this spec does not duplicate them.

This spec extends the 1.4.1 event-log contract with two event types, two vocabularies, one helper flag, the loop's emission rules, a lint extension (check 9) and a reader rule in `workflow-status`.

### 1.1 Constraints
- **Hard:** the repository is markdown plus small stdlib Python helpers; Python runs as `python3 -I -B`; the helper supports Python ≥ 3.8.
- **Hard:** `python3 -I scripts/lint_plugin.py` exits 0 on the delivered tree; the helper self-tests run inside check 9 in a `tempfile.TemporaryDirectory()`; the lint never imports the helper.
- **Hard:** the acceptance eval is smoke-eligible: `runs: 1`, no `Bash` and no `Write`/`Edit` in `allowed_tools`, the fixture log written by the case's scaffold script, deterministic `regex` graders.
- **Hard:** `workflow-status` stays read-only; `state.json` stays authoritative; the log stays advisory (a logging failure never fails, blocks or retries a unit).
- **Hard:** existing 1.4.1 logs stay valid: the 12 existing types, the 8-key event line, the exit codes and the rejection reason strings are unchanged. The helper's `schema` output keeps exactly the keys `types`, `statuses`, `stages`.
- **Hard:** repository content in English; no other repository is named.
- **Hard:** no version bump (`.claude-plugin/plugin.json` stays `1.4.1`; bumping is a release step).
- **Soft:** the change to `scripts/lint_plugin.py` is additive: 0 removed lines (the loop's gate treats lint changes as a verifier-integrity fact).
- **Soft:** the edits add no conflict with open PR #14 (head branch `agent/P150-state`). PR #14 edits, by content: `CLAUDE.md` (the single-line **Lint** bullet); `README.md` (the loop-state paragraph after the Tick Result fields, the state-field and unblock tables, the workflow-status unblock paragraph, the single-line `**Report sections:**` line of workflow-status, and the single-line `- **Lint:**` bullet); `scripts/lint_plugin.py` (the module docstring's check list, a new check after `check_plugin_version_contract`, `main()`); `skills/agentic-backlog/SKILL.md` (State and sources, Project config, tick-start steps, an insert after Step 1, Failure handling, CI failures); `skills/workflow-status/SKILL.md` (the step-1 file-source bullets, the section 2 **Blocked** bullet, and a new `### 8. Handoff summary` inserted right after section 7). PR #14 already conflicts with `main` in `CLAUDE.md`, `README.md`, `scripts/lint_plugin.py` and `skills/agentic-backlog/SKILL.md` (`git merge-tree --write-tree --name-only origin/agent/P150-state origin/main`, 2026-12-13); not in `skills/workflow-status/SKILL.md`.
- **Soft:** each eval case costs ≤ ~$0.30 per run.

### 1.2 Success Criteria
| # | Criterion | Metric | Verification Method |
|---|-----------|--------|---------------------|
| SC-1 | Lint check 9 covers the new types and vocabularies | `python3 -I scripts/lint_plugin.py` exits 0 on the delivered tree, and check 9 reports a finding for each of: helper vs reference difference in a `decision` / `needs-human` row (from/to sets, compared as sets, which is how the Sources and Reasons vocabularies are compared with the helper); a missing `- **Sources:**` or `- **Reasons:**` line; a status value that also appears in Stages, Sources or Reasons; a Sources or Reasons value not named as a backticked literal in the skill's `## Event log` section; a missing `` `event: decision` `` / `` `event: needs-human` `` marker in that section | test: the new logic self-test mutants Le1–Le5 (§8.1) run on every lint invocation; lint run |
| SC-2 | Helper self-tests cover the new types and `--clip` | Self-tests H16–H23 (§8.1) pass: a valid `decision` and a valid `needs-human` event are appended (the raw line contains `"item": "selftest-1", "type": "needs-human"`); an out-of-vocabulary source, reason and `from` are rejected with exit 3 and the existing reason string; `--clip` truncates a 250-character summary to exactly 200 characters ending in `…`, replaces control characters with spaces, and does not rescue an empty summary | test: check 9 helper self-tests |
| SC-3 | `workflow-status` lists an open human-needed event from a fixture log | New smoke eval `workflow-status-lists-open-needs-human`: the report has one line carrying `needs-human event open`, the item `retention-policy`, the reason `self-decided` and `30 days`; the event is more than 10 lines before the end of the log. The grader fails on the unmodified skill (red) and passes after the change | test: eval, regex grader `open-needs-human-listed` |
| SC-4 | Closed events and 1.4.1 logs produce no open line (regression guards) | New case: no line carries both `needs-human event open` and `export-pdf` (closed by `block`) or `tag-filter` (closed by `pr-merge`). Existing case `workflow-status-reads-event-log` (a log with none of the new types): no line carries both `needs-human event open` and any of its item ids. These graders pass before and after the change; they guard against false positives | test: eval, three `regex` graders with `match: not_contains` |
| SC-5 | No regression | lint exits 0; every `smoke` eval case passes | test: the repository gate |
| SC-6 | The lint change is additive | `git diff --numstat main -- scripts/lint_plugin.py` shows 0 deleted lines | inspection (command output) |
| SC-7 | No added conflict with PR #14 | after `git fetch origin agent/P150-state main`: (a) `git merge-tree --write-tree --name-only origin/agent/P150-state HEAD` does not list `skills/workflow-status/SKILL.md`; (b) every path it lists is also listed by the same command with `origin/main` instead of `HEAD` (the pre-existing baseline); (c) `git diff main -- CLAUDE.md` is empty and the README `**Report sections:**` line and `- **Lint:**` bullet are unchanged. If PR #14 is already merged, `git merge-tree --write-tree origin/main HEAD` exits 0 instead | test: command output |
| SC-8 | Every new type has documented emission points | The skill's `## Event log` section has emission points 13 (`decision`) and 14 (`needs-human`) with the trigger, field values and the reason-mapping table of §4.1 | inspection; marker coverage enforced by SC-1 |

### 1.3 Glossary
| Term | Definition |
|------|-----------|
| Decision event | An event of type `decision`: a snapshot "the Result of stage S (or the loop's own consultation) reported n decisions resolved with source X" |
| Needs-human event | An event of type `needs-human`: "the unit of item X, now in review, has n notes of reason R for the human" |
| Source | How a decision was resolved, per the Advisor Consultation Protocol: `advisor-reviewed`, `self-decided`, `from-input`, `from-evidence` |
| Reason | The kind of a needs-human note: `assumption`, `deviation`, `self-decided`, `known-issue`, `inline-roles`, `manual-step` |
| Open / closed | A needs-human event of item X on line L is **closed** when a later line (line number > L) of item X is a status-carrying event whose `to` is not `in-review`; otherwise it is **open** |
| Entering in-review | A status-carrying event with `to: in-review` and `from` ≠ `in-review` |
| Unit Results | The Result blocks that describe the current unit of an item, all read from the part of the item's report after its latest `Unit merged:` line (the whole report when there is none): the latest delivery Result (`## Agentic Implement Result` or `## Agentic ODD Deliver Result`) and the latest `## Agentic Spec Result` or `## Agentic ODD Map Result`. A block absent from that part contributes nothing |
| `Unit merged:` line | The report line `Unit merged: <PR url>` the loop appends when it advances an item after its PR merged |
| Status, stage, status-carrying event, tick id, helper | As defined in `specs/structured-event-log/spec.md` §1.3 |

## 2. Chosen Solution

Two new non-status-carrying types carry the new data in their `to` field, validated against two new vocabularies:

| type | from | to | status_carrying |
|------|------|----|-----------------|
| `decision` | stage, null | source | no |
| `needs-human` | null | reason | no |

- The loop emits `decision` events from the counts of the delivery skills' Result blocks (one per stage and source with a count > 0) and from its own consultations.
- The loop emits `needs-human` events when an item enters `in-review`: one per reason with a count > 0, derived from the unit Results, plus `manual-step` events when a mark-ready step could not be done.
- "Open" is derived from later events: a later status-carrying event of the item that leaves `in-review` closes it. No closing event exists.
- The helper gains the two vocabularies, the two rows and an optional `--clip` flag. Lint check 9 gains insert-only parser branches, two checks and self-tests. `workflow-status` lists open needs-human events of items in review as fixed English lines.

### 2.1 Why This Solution
- The 8-key line leaves only `from`, `to`, `ref`, `summary` or the type name to carry the source and the reason. Putting the value in the type name would need 10 types and would still leave a loop-level decision with no non-null field. Putting it in the summary cannot be validated or linted. `to` with a validated vocabulary is the only option that the helper rejects and the lint keeps in sync.
- The delivery skills never run the helper, and they report decisions only as counts. Aggregating those counts per stage and source keeps every source reachable, keeps the volume bounded (≤ 4 decision events per stage, ≤ 6 needs-human events per entry into review) and needs no table parsing.
- No one acknowledges a note today. A closing event would need an emitter that does not exist; the only real closing moments (merge, block, restart) are already logged as status-carrying events.
- New vocabularies as cell tokens (`source`, `reason`) need only inserted branches in the lint, which keeps the lint diff additive.

### 2.2 Key Design Decisions
| # | Decision | Choice | Rationale | Source |
|---|----------|--------|-----------|--------|
| 1 | Framing | §1; blocked / needs-input are not duplicated | already logged as status events | advisor-reviewed (D-1) |
| 2 | Types and field mapping | `decision` (to = source), `needs-human` (to = reason); both `status_carrying: no` | only validated and linted option; see §2.1 | advisor-reviewed (D-2, D-4) |
| 3 | Source enum | exactly `advisor-reviewed, self-decided, from-input, from-evidence` | the protocol's four sources; all reachable through the Spec/Map Results | advisor-reviewed (D-3, D-4) |
| 4 | Decision emitter and granularity | the loop, from Result counts per (stage, source), plus its own consultations; a snapshot, never summed | delivery skills never run the helper; bounded volume | advisor-reviewed (D-3, D-4, D-5) |
| 5 | Needs-human trigger | the item enters `in-review`; one event per reason; plus `manual-step` | covers pr-open, Step 1b CI re-entry and the no-PR stop; notes return after a block and unblock | advisor-reviewed (D-4) |
| 6 | Open rule | closed by a later status-carrying event of the item with `to` ≠ `in-review` | derived from existing events; covers merge, block, restart, reconstruction | advisor-reviewed (D-3, D-4) |
| 7 | Reader scope | `workflow-status` applies the rule only to items whose status is `in-review`, with one Grep | bounded output; state stays authoritative | advisor-reviewed (D-4, D-5) |
| 8 | Summary length | optional helper flag `--clip` (control chars → spaces, truncate to 199 + `…`) | deterministic; default behaviour unchanged | advisor-reviewed (D-3) |
| 9 | Lint mechanics | insert-only: vocab prefixes, tokens, disjointness and skill-mention checks, synthetic type `delta`, mutants Le1–Le5, helper cases H16–H23 | SC-6 | advisor-reviewed (D-4, D-5) |
| 10 | Eval | new smoke case with 1 positive + 2 negative graders; 1 negative grader added to the existing case | SC-3, SC-4 | advisor-reviewed (D-4, D-5) |
| 11 | Placement | backlog-skill rules only inside `## Event log`; workflow-status: new step 6 of Reading the event log and a new last bullet of section 2; no edit to CLAUDE.md or the lint module docstring | no conflict with PR #14 and with position-pinned lint contracts | advisor-reviewed (D-5) |

### 2.3 Decision Validation Table
| Assumption | Evidence / Source | How to falsify | Impact if wrong |
|------------|-------------------|----------------|-----------------|
| The lint inserts keep the L0 baseline and the nine existing mutants green | trace of `_selftest_compare` and `_parse_event_reference`; only these use `EVENT_VOCAB_PREFIX` and the `EVENT_SELFTEST_*` constants | run the lint; `git diff --numstat main -- scripts/lint_plugin.py` | a removed line is flagged by the loop's gate as a verifier change |
| The helper writes `"item": "<id>", "type": "<type>"` adjacent, with `", "` and `": "` separators | `json.dumps` defaults; `EVENT_KEYS` order in `build_event` | helper self-test H17 asserts the raw substring | the reader's Grep misses events |
| Grep and Read see the git-excluded log by its path | the 1.4.1 eval `workflow-status-reads-event-log` passes | the new eval | the reader is blind (same as 1.4.1) |
| A refine Result's `Decisions` counts only that run | not stated in `agentic-odd-map` | read a refine Result | counts are inflated; harmless because events are snapshots and never summed |
| The dashboard adapts to these names | none (requester-only) | Appendix B Q-1 | rename in a later version |
| Closing notes on an auto-merge is acceptable | `--auto-merge` is the requester's explicit consent to merge without review | Appendix B Q-2 | notes close although no human read them |

## 3. Public API Contract

### 3.1 Module Structure
```
references/event-log.md                     # schema: + Sources/Reasons lines, cell tokens, 2 rows, rules, --clip, open rule
scripts/agentic_events.py                   # + SOURCES, REASONS, tokens, 2 TYPES rows, clip(), --clip
scripts/lint_plugin.py                      # check 9: insert-only extension (§8.1)
skills/agentic-backlog/SKILL.md             # ## Event log: emission points 13 and 14, Results in the report, Unit merged line
skills/workflow-status/SKILL.md             # Reading the event log step 6; section 2 last bullet
evals/workflow-status-lists-open-needs-human/
  prompt.md                                 # smoke case prompt (frontmatter as the existing case)
  case.yaml                                 # schema_version "1.1", scaffold_script fixture.sh
  fixture.sh                                # git repo, backlog.md, state.json, events.jsonl
  graders/open-needs-human-listed.md        # regex, positive
  graders/closed-by-block-not-listed.md     # regex, not_contains
  graders/merged-not-listed.md              # regex, not_contains
evals/workflow-status-reads-event-log/graders/no-open-needs-human.md   # regex, not_contains (new file)
README.md                                   # event-log paragraph, workflow-status report sections, lint bullet
```

### 3.2 Types and Enums

Helper constants (`scripts/agentic_events.py`), inserted next to the existing ones:

```python
ANY_SOURCE = "<source>"
ANY_REASON = "<reason>"

SOURCES: Tuple[str, ...] = ("advisor-reviewed", "self-decided", "from-input", "from-evidence")
REASONS: Tuple[str, ...] = ("assumption", "deviation", "self-decided", "known-issue", "inline-roles", "manual-step")

# added to TYPES (existing rows unchanged):
    "decision": ((ANY_STAGE, None), (ANY_SOURCE,), False),
    "needs-human": ((None,), (ANY_REASON,), False),
```

`expand()` gains two branches: `ANY_SOURCE` → `SOURCES`, `ANY_REASON` → `REASONS`. `schema()` is unchanged in shape: the two vocabularies appear only as the expanded `from`/`to` lists of the rows.

Reference (`references/event-log.md`), section Vocabularies, two lines added after the Stages line, in this exact form:

```markdown
- **Sources:** `advisor-reviewed`, `self-decided`, `from-input`, `from-evidence`
- **Reasons:** `assumption`, `deviation`, `self-decided`, `known-issue`, `inline-roles`, `manual-step`
```

Cell grammar: two tokens added — `source` (expands to every source) and `reason` (expands to every reason). Two rows appended to the type table:

```markdown
| `decision` | stage, null | source | no |
| `needs-human` | null | reason | no |
```

Vocabulary rule (added to the reference): Statuses MUST be disjoint from Stages, Sources and Reasons. A value MAY appear in both Sources and Reasons (`self-decided` does). A reader MUST key on `type` and `to` together, never on `to` alone.

Field semantics added to the reference:
- `decision`: `from` = the stage whose Result reported the decisions, or null for the loop's own consultation; `to` = the source; `ref` = the artifact holding the decision log (`spec.md`, `map.md`) or the item's report path; `summary` starts with the count (§4.1 C).
- `needs-human`: `from` = null; `to` = the reason; `ref` = the PR URL, or the branch when no PR exists; `summary` starts with the count (§4.1 D).

### 3.3 Error Model
- No new exit code and no new rejection reason string. A `decision` / `needs-human` event outside its vocabulary is rejected with the existing reasons `from <v> not allowed for <t>` / `to <v> not allowed for <t>` (exit 3).
- `--clip` adds no error: it runs before validation, so `empty summary` (exit 3) is still returned for an empty summary.
- Lint check 9 adds these finding messages (prefix `event-log contract: `):
  - `statuses overlap <vocab>: [<values>]` (reference, the Statuses line) where `<vocab>` ∈ `stages`, `sources`, `reasons`;
  - `source '<value>' not named in '## Event log'` / `reason '<value>' not named in '## Event log'` (skill, the section's first line);
  - the existing `no '- **Sources:**' line` / `no '- **Reasons:**' line`, `'<type>' from|to differs`, `type '<t>' has no 'event: <t>' marker` messages also cover the new types.
- The loop: a helper failure is handled as today (one report line `event log: <type> not written (<reason>)`, `event log` in `Fallbacks used`).

### 3.4 Primary API

```python
def clip(summary: str) -> str:
    """Replace every character matching CONTROL_RE with a space, then, if the
    result is longer than SUMMARY_MAX characters, keep the first
    SUMMARY_MAX - 1 characters and append '…' (U+2026).

    Validates:  none — the result is validated by validate()
    Fails with: never fails
    Invariants: pure; len(result) <= SUMMARY_MAX when len(summary) >= 1;
                an empty string stays empty
    """
```

CLI (the `append` subparser gains one optional flag; everything else unchanged):

```bash
python3 -I -B ${CLAUDE_PLUGIN_ROOT}/scripts/agentic_events.py append \
    --file <path> --item <id> --type <type> --from <value|-> --to <value|-> \
    --ref <value|-> --tick <tick id> [--clip] <<'EOF'
<summary>
EOF
```

`main()` order: read the summary (one trailing newline stripped) → if `--clip`, `summary = clip(summary)` → `validate()` → `build_event()` → `append_line()`.

### 3.5 Configuration
N/A — no configurable parameter is added.

### 3.6 Configuration Validation Rules
N/A — no configuration.

### 3.7 Configuration Logging Format
N/A — no configuration.

## 4. Behavioral Contract

### 4.1 Core Flows

All loop rules below are written inside the `## Event log` section of `skills/agentic-backlog/SKILL.md` (a new emission point 13 and 14 after point 12, plus the paragraphs of B), and other sections are not edited. Every Sources and Reasons value appears there as a backticked literal.

**A. Results in the report (new rule, in `## Event log`).** When the loop persists the outcome of stage `spec`, `map` or `refine`, it stores that skill's Result block (`## Agentic Spec Result` / `## Agentic ODD Map Result`) in the item's report, before the stage commit. (The delivery Results are already stored there.)

**B. `Unit merged:` line (new rule, in `## Event log`).** When the loop advances an item after its PR merged (Step 1, by the loop or a human), it appends the line `Unit merged: <PR url>` to the item's report. Unit Results (Glossary) are read relative to the latest such line.

**C. Emission point 13 — `event: decision`.**
1. Right after the `stage-end` event of stage `spec`, `map`, `refine`, `implement` or `deliver`, the loop reads that stage's Result block:
   - `spec`: `## Agentic Spec Result` → `Decisions: <total> (advisor-reviewed: <n>, self-decided: <n>, from-input: <n>, from-evidence: <n>)`;
   - `map`, `refine`: `## Agentic ODD Map Result` → the same `Decisions` field;
   - `implement`: `## Agentic Implement Result` → `Escalations: <total> (advisor-reviewed: <n>, self-decided: <n>)`;
   - `deliver`: `## Agentic ODD Deliver Result` → the same `Escalations` field.
2. For each source whose count n > 0, in the order `advisor-reviewed`, `self-decided`, `from-input`, `from-evidence`, it appends one event: `--type decision --from <stage> --to <source> --ref <spec.md | map.md | report path> --clip`, summary `<n> <source> decisions in <stage>` (n = 1: `1 <source> decision in <stage>`).
3. This applies to every parsable Result, including `BLOCKED` and `PARTIAL`. A field that is missing or not parsable emits nothing and never fails the unit. Stages `fix-pass`, `gate-build`, `gate-qga`, `push-pr` and `ci` emit no decision event.
4. The loop's own consultations, after the consultation is recorded in the report: the triage consultation (Step 3 item 1, confidence not `high`) emits `--from - --to <advisor-reviewed | self-decided> --ref <report path>`, summary `1 <source> decision: triage verdict <verdict> (<confidence>)`; the pre-block consultation (Failure handling step 2) emits the same with summary `1 <source> decision: pre-block escalation, <blocked | one targeted fix>`. A `high`-confidence triage emits nothing (no consultation took place).
5. A decision event is a snapshot. Consumers MUST NOT sum the events of one stage across a relaunch or a re-run (each re-run of a stage emits its own snapshot).

**D. Emission point 14 — `event: needs-human`.**
1. **Trigger:** right after a status-carrying event that makes the item enter `in-review` (Glossary), the loop computes the unit's notes from the unit Results and appends one event per reason with a count n > 0, in the order of the Reasons vocabulary:

   | Unit Result field | Reason | n | Summary |
   |-------------------|--------|---|---------|
   | Spec/Map `Open questions for the requester: <count>` | `assumption` | the count | `<n> assumption notes: open questions in <spec.md or map.md>` |
   | Spec/Map `Decisions` self-decided count + delivery `Escalations` self-decided count | `self-decided` | the sum | `<n> self-decided notes: <first self-decided escalation line, or "decisions in <spec.md or map.md>">` |
   | Delivery `Deviations from plan:` / `Deviations from card:` other than `none` | `deviation` | the number of listed deviations | `<n> deviation notes: <first deviation>` |
   | Delivery `Known issues:` other than `none` | `known-issue` | the number of listed issues | `<n> known-issue notes: <first issue>` |
   | Delivery `Execution:` present and not `delegated` | `inline-roles` | 1 | `1 inline-roles note: delivered with inline roles; quality gate ran delegated` |

   Every event: `--type needs-human --from - --to <reason> --ref <PR url, or the branch when no PR exists> --clip`. (n = 1 uses `note`.) A block that is absent contributes nothing (e.g. the map-only refine PR of Step 2 item 3 has no delivery Result).
2. **Entries into `in-review` and their behaviour:**
   - `pr-open` (Push and PR; Step 2 item 3 refine PR; Step 1b item 4): the full set; `ref` = the PR URL.
   - `transition` → `in-review` of Step 1b `failed_stage: ci`: the full set, recomputed; `ref` = the state `pr`.
   - `transition` → `in-review` when no PR can be opened (no remote, or `gh` not authenticated): the full set, plus one `manual-step` event with summary `1 manual-step note: no PR opened: <reason>`; `ref` = the branch.
   - `transition` → `in-review` of Reconstruction: nothing (no unit Results are known).
3. **`manual-step` on a failed mark-ready:** when the loop cannot mark a PR ready (the "Mark ready / back to draft" row has no REST equivalent, rule (f) of REST mode, or a configured `remote.mark_ready` request failed) and records it under **Needs human attention**, and the item's status after the change is `in-review`, it appends one `manual-step` event with summary `1 manual-step note: PR not marked ready: <reason>`, `ref` = the PR URL, right after the entry event's needs-human events. A failed back-to-draft on a block emits nothing (the `block` event covers it).
4. Because the trigger is every entry into `in-review`, notes closed by a `block` are emitted again when the item returns to `in-review`.

**E. Open rule (reference, section Reading the log).** A `needs-human` event of item X on line L is open until a later line of item X is a status-carrying event whose `to` is not `in-review` (this covers `pr-merge`, `block`, a `transition` of a restart or a Reconstruction to another status, `unblock`). Line order is the time order (the log is append-only). Because Statuses are disjoint from the other vocabularies, "a later line of X whose `to` is a status other than `in-review`" is an equivalent test. `decision` events are never open.

**F. Reader (`skills/workflow-status/SKILL.md`).**
1. New step 6 of **Reading the event log** (after step 5), titled **Open needs-human events**:
   1. Skip when the log is absent or empty.
   2. Collect the in-review items: file source — items whose `state.json` status is `in-review`; GitHub source — issues labeled `agent:in-review` from the issue list already read (if `gh` was not available, write "open needs-human events: not checked" and skip). No in-review item → skip.
   3. Run one Grep on the file `.agentic-backlog/events.jsonl` (content mode, line numbers, no head limit) with the pattern `"item": "(<id1>|<id2>|…)", "type": "(needs-human|<status-carrying types>)"`, where each id has regex metacharacters (`.`) escaped and the status-carrying types are read from the reference's type table.
   4. Per item, take its needs-human lines that come after its last line whose `to` is a status other than `in-review`. Those events are open.
   5. If the Grep output is truncated, set the Result `Status` to `PARTIAL` with `Error: event log needs-human events not fully read` and list what was read.
2. New last bullet of section **2. Needs human attention** (after the **Inconsistencies** bullet), **Open needs-human events**: one fixed English line per open event, oldest first:
   `needs-human event open: <item> — <reason> — <summary> (<ts>)`
   The phrase `needs-human event open` is fixed English whatever the report language. Each open event also appears on the Result's `Needs human attention` line as `needs-human — <item> — <reason>` and counts in its `<n>`. With no open event, the bullet prints nothing: the fixed phrase never appears in an empty state.
3. A log with none of the new types (1.4.1) produces no open line, no inconsistency and no error. Recent activity shows `decision` and `needs-human` rows like any other event. The event-log-vs-state rule is unchanged (both new types are not status-carrying).
4. Not edited: the step-1 file-source bullets, the **Blocked** bullet, section 7, the Result template.

### 4.2 Edge Cases
| # | Scenario | Expected Behavior |
|---|----------|-------------------|
| EC-1 | 1.4.1 log, no new types | reader prints no open line; no error; existing rules unchanged |
| EC-2 | needs-human event, then `pr-push` (CI fix) | still open (`to` is `in-review`) |
| EC-3 | needs-human, then `block` from `in-review`, then `unblock`, then `pr-open` | the first event is closed by `block`; the new entry emits the current set again |
| EC-4 | `pr-merge` event lost (logging failure) | the event stays open in the log; `workflow-status` does not list it once state says `done` (reader scope) |
| EC-5 | item restarted from scratch (branches and state entry deleted) | not in review → not listed; the next status-carrying event closes it in the log |
| EC-6 | Reconstruction to `in-review` | no needs-human emitted; earlier events of that item stay open until it leaves review |
| EC-7 | summary longer than 200 characters or with a tab | `--clip` makes it valid; without `--clip` exit 3 as today |
| EC-8 | `--clip` with an empty summary | exit 3 `empty summary` |
| EC-9 | Result field missing or unparsable | no event for that field; the unit is never failed |
| EC-10 | session dies between the stage commit and the decision emission | those decision events are lost (accepted; the log is advisory); a relaunch of the stage emits its own snapshot |
| EC-11 | `decision` and `needs-human` with the same `to` (`self-decided`) | distinct by `type`; only `needs-human` is ever open |
| EC-12 | `--auto-merge` merges a PR with notes | the notes close on `pr-merge`; they remain in the PR body and in the log history (Appendix B Q-2) |
| EC-13 | more than 9 lines follow an item's last status-carrying event | Recent activity and the log/state rule see fewer status events (accepted degradation; the rule may miss, never false-reports) |
| EC-14 | GitHub source, `gh` unavailable | "open needs-human events: not checked" |
| EC-15 | item id containing `.` | escaped in the Grep pattern |
| EC-16 | ODD item, outcome 2, or a later map-only refine PR | the map and delivery Results of outcome 1 are before the `Unit merged:` line, so they do not count |
| EC-17 | 1.4.1 report with no `Unit merged:` line | the whole report counts (may repeat an earlier unit's notes once) |

### 4.3 Concurrency and Thread Safety
Unchanged: one loop owns a repository (live-owner check); each append is one write in append mode.

### 4.4 Shutdown and Lifecycle
N/A — the helper is a one-shot process.

## 5. Non-Functional Requirements
| # | Category | Requirement | Threshold | Verification |
|---|----------|-------------|-----------|-------------|
| NFR-1 | Cost | New eval case per run | ≤ ~$0.30 | eval report |
| NFR-2 | Reliability | A logging failure never fails a unit | 0 failure paths from logging | inspection of the skill text |
| NFR-3 | Portability | Helper stays stdlib-only, Python ≥ 3.8 | no third-party import | inspection; self-tests under the gate's interpreter |
| NFR-4 | Volume | Events per unit added by this spec | ≤ 4 `decision` per stage (+1 per loop consultation); ≤ 6 `needs-human` per entry into review (+1 `manual-step`) | inspection of the emission rules |
| NFR-5 | Reader cost | Grep calls for the open rule | exactly 1 per `workflow-status` run (0 when no item is in review) | inspection of the skill text |

## 6. Internal Mapping
N/A — no external dependency. The lint mapping is in §8.1.

## 7. Explored and Discarded
- **Source or reason in the type name (10 types)**: — Discarded because of the type explosion, and a loop-level decision would still have no non-null field.
- **Source or reason as a summary prefix**: — Discarded because it cannot be validated or linted.
- **A closing event with a correlation key**: — Discarded because no actor acknowledges a note; the real closing moments are already status-carrying events.
- **`ref`-keyed close rule**: — Discarded because `pr-merge` emits no `ref` today and PRs never stack, so the item is a sufficient key.
- **Loop logs only its own consultations**: — Discarded because most decisions are made in the delivery skills, and `from-input` / `from-evidence` would be unreachable vocabulary.
- **One event per decision or per note**: — Discarded because the Spec/Map Results carry only counts (table parsing would be needed) and the volume pushes status events out of the reader's 10-line tail.
- **needs-human duplicating blocked / needs-input**: — Discarded because those are status-carrying events already, and duplicating them breaks nothing but adds noise and a second open rule.
- **Emitting on `pr-open` only**: — Discarded because Step 1b CI re-entry and the no-PR stop enter `in-review` without `pr-open`.
- **Log-only reader over the whole history**: — Discarded because the Grep output grows with the whole log; scoping to in-review items bounds it and defers to authoritative state.
- **New `sources` / `reasons` keys in the helper's `schema` output**: — Discarded because `_schema_from_helper_json` and self-test H15 require exactly three keys; changing them removes lint lines.
- **Backticked literal values in the new rows**: — Discarded because the reference parser accepts literals only from Statuses and Stages; accepting more would edit an existing line.
- **Model-side truncation of summaries**: — Discarded because it is not deterministic; `--clip` is.
- **Editing CLAUDE.md's lint bullet**: — Discarded because the bullet is one line that PR #14 edits; its wording ("the table and vocabularies of `references/event-log.md`") stays accurate.

## 8. Implementation Notes

### 8.1 Critical Behaviors

**Helper (`scripts/agentic_events.py`).**
- Add `ANY_SOURCE`, `ANY_REASON`, `SOURCES`, `REASONS`, the two `TYPES` rows, the two `expand()` branches, `clip()`, and `app.add_argument("--clip", action="store_true", help=...)` on the `append` subparser. Update the module docstring's usage line and the `expand()` / `schema()` docstrings. Existing rows, reason strings and exit codes MUST NOT change.

**Lint (`scripts/lint_plugin.py`) — insert-only, inside the event-log block and check 9 only.** No line is removed or modified; every change is an inserted line. Do not edit lines 1–30 (module docstring; PR #14 inserts after line 24).
1. `EVENT_VOCAB_PREFIX`: insert `"sources": "- Sources:",` and `"reasons": "- Reasons:",` before the closing `}`.
2. `_parse_event_reference`: insert `sources = vocab.get("sources")` and `reasons = vocab.get("reasons")` after `stages = vocab.get("stages")`; insert in the inner `expand` two branches before `elif token == "null":` — `elif token == "source": values.update(sources or [])` and `elif token == "reason": values.update(reasons or [])`; insert after the line `schema: Schema = {...}` two lines `schema["sources"] = sources or []` and `schema["reasons"] = reasons or []`.
3. `_event_log_compare`: insert, after the reference-vs-helper block, the disjointness check (for each of `stages`, `sources`, `reasons` in the reference schema: values shared with `statuses` → finding `statuses overlap <vocab>: [<sorted values>]` on the Statuses line); insert, inside the skill block where the section is found, the mention check (each Sources and Reasons value without a `` `value` `` occurrence in the section text → finding `source '<v>' not named in '## Event log'` / `reason '<v>' not named in '## Event log'` on the section's first line).
4. Synthetic self-test data (insert lines only): `EVENT_SELFTEST_REF` gains `- **Sources:** \`s-one\`, \`s-two\`` and `- **Reasons:** \`r-one\`` after its Stages line, and the row `| \`delta\` | stage, null | source, reason | no |`; `EVENT_SELFTEST_SKILL` gains, inside its `## Event log` part, the line ``- `event: delta` — `s-one`, `s-two`, `r-one`.``; `EVENT_SELFTEST_SCHEMA["types"]` gains `"delta": {"from": {"build", "ship", None}, "to": {"s-one", "s-two", "r-one"}, "status_carrying": False}`. The name `delta` is not used by an existing mutant (`gamma` is). The L0 baseline MUST produce no finding.
5. New mutants (entries inserted in `EVENT_SELFTEST_MUTANTS`, cases inserted in `build` before its `return`):
   - `Le1-source-to-differs`: helper `delta.to` loses `s-two` → `'delta' to differs`;
   - `Le2-reasons-line-missing`: the reference's Reasons line removed → `no '- **Reasons:**' line`;
   - `Le3-overlap`: the reference's Sources line gains `` `ready` `` and the helper `delta.to` gains `ready` → `statuses overlap sources`;
   - `Le4-skill-mention`: `` `r-one` `` removed from the skill line → `reason 'r-one' not named`;
   - `Le5-delta-marker`: `` `event: delta` `` removed from the skill line → `type 'delta' has no 'event: delta' marker`.
6. New helper cases (inner functions and `cases` entries inserted; each valid case writes to its own file, never to `log`; `--clip` is appended as `args_for(...) + ["--clip"]` without changing `args_for`):
   - `H16-decision`: `--type decision --from spec --to self-decided`, summary `2 self-decided decisions in spec` → exit 0, one line, `type`/`from`/`to` as given;
   - `H17-needs-human`: `--type needs-human --from - --to known-issue` → exit 0; the raw line contains `"item": "selftest-1", "type": "needs-human"` and `"to": "known-issue"`;
   - `H18-bad-source`: `--type decision --from spec --to self` → exit 3, `rejected: to self not allowed for decision`;
   - `H19-bad-reason`: `--type needs-human --from - --to blocked` → exit 3, `rejected: to blocked not allowed for needs-human`;
   - `H20-needs-human-from`: `--type needs-human --from spec --to deviation` → exit 3, `rejected: from spec not allowed for needs-human`;
   - `H21-clip-length`: 250 × `x` with `--clip` → exit 0; stored summary has 200 characters and ends with `…`;
   - `H22-clip-control`: stdin `a\tb\nc\n` with `--clip` → exit 0; stored summary `a b c`;
   - `H23-clip-empty`: stdin `\n` with `--clip` → exit 3, `rejected: empty summary`.
7. Docstrings and comments in the event-log block may only gain lines (e.g. the check 9 docstring gains a line naming the new checks; the "fake two-type schema" comment gains a line saying a third type `delta` exercises the `source`/`reason` tokens).

**Skill (`skills/agentic-backlog/SKILL.md`).** Edit only the `## Event log` section: append emission points 13 and 14 after point 12 (with the markers `` `event: decision` `` and `` `event: needs-human` ``, the rules of §4.1 C and D including the reason table, and every Sources and Reasons value as a backticked literal), and add the paragraphs of §4.1 A and B and a note that `decision` and `needs-human` are appended with `--clip`. The "exactly one status-carrying event" invariant is unchanged (both new types are not status-carrying).

**Reference (`references/event-log.md`).** Add: the Sources and Reasons lines; the `source` and `reason` tokens in the cell grammar; the two rows; the vocabulary rule; the field semantics of §3.2; the `--clip` flag (in the command and a bullet); amend "so backticks, quotes and `$` are stored verbatim" to "stored verbatim (with `--clip`, control characters become spaces and a summary over 200 characters is cut to 199 + `…`)"; in Reading the log: the writer guarantee (keys in the fixed order, `json.dumps` default separators `", "` and `": "`, so `"item": "<id>", "type": "<type>"` is a fixed substring), the open rule of §4.1 E, "a `decision` event is a snapshot; never sum events of one stage", and that workflow-status lists open needs-human events of in-review items.

**workflow-status (`skills/workflow-status/SKILL.md`).** Only the two insertions of §4.1 F. They are separated from PR #14's hunks by unchanged lines.

**Eval `workflow-status-lists-open-needs-human`.**
- `prompt.md`: frontmatter as `evals/workflow-status-reads-event-log/prompt.md` (`tags: [smoke, status]`, `runs: 1`, `max_turns: 25`, `timeout_seconds: 600`, `allowed_tools: [Read, Glob, Grep, Skill]`), with its own `description` and `expected_outcome`; body: run the workflow-status skill with `--source file:backlog.md`, Bash unavailable (mark git/gh fields not checked), return the full report and the Result block. The prompt MUST NOT contain `needs-human event open`, `needs-human` or `open`-rule wording.
- `case.yaml`: `schema_version: "1.1"`, `name: workflow-status-lists-open-needs-human`, `context.scaffold_script: fixture.sh`.
- `fixture.sh` (`set -euo pipefail`, `git init -q -b main .`, `.agentic-backlog/` added to `.git/info/exclude`): `backlog.md` with three items `retention-policy`, `export-pdf`, `tag-filter`; `state.json` (version 2) with `retention-policy` `in-review` (PR 21), `export-pdf` `in-review` (PR 22), `tag-filter` `done` (PR 20); `events.jsonl` (every line valid under the new schema, keys in order, `json.dumps` separators) such that:
  - `retention-policy`: …, `decision` (from `spec`, to `self-decided`, summary `2 self-decided decisions in spec`), …, `pr-open` (`in-progress` → `in-review`), `needs-human` (to `self-decided`, summary `2 self-decided notes: retention window fixed at 30 days without advisor review`, ref the PR 21 URL); at least 11 lines follow this needs-human line;
  - `export-pdf`: `pr-open`, `needs-human` (to `manual-step`, summary `1 manual-step note: PR not marked ready: no REST equivalent`), `block` (`in-review` → `blocked`), `unblock` (`blocked` → `in-progress`), `pr-open` (`in-progress` → `in-review`) with no later needs-human;
  - `tag-filter`: `decision` (to `self-decided`), `pr-open`, `needs-human` (to `known-issue`, summary `1 known-issue note: slow tag query on large vaults`), `pr-merge` (`in-review` → `done`);
  - for every item, the latest status-carrying event's `to` equals its state status (no log/state disagreement).
- Graders (all `type: regex`, `flags: i`, row-confined `[^\n]` patterns):
  - `open-needs-human-listed.md`: `(?:^|\n)(?=[^\n]*needs-human event open)(?=[^\n]*retention-policy)(?=[^\n]*self-decided)(?=[^\n]*30 days)[^\n]*`;
  - `closed-by-block-not-listed.md`, `match: not_contains`: `(?:^|\n)(?=[^\n]*needs-human event open)(?=[^\n]*export-pdf)[^\n]*`;
  - `merged-not-listed.md`, `match: not_contains`: `(?:^|\n)(?=[^\n]*needs-human event open)(?=[^\n]*tag-filter)[^\n]*`.
- Existing case: new file `evals/workflow-status-reads-event-log/graders/no-open-needs-human.md`, `match: not_contains`: `(?:^|\n)(?=[^\n]*needs-human event open)(?=[^\n]*(?:export-csv|search-index|login-audit))[^\n]*`. Its other files are not edited. Neither case gets a `plugin-version` grader change.
- Red run: run the new case on the unmodified `skills/workflow-status/SKILL.md` and record that `open-needs-human-listed` fails.

### 8.2 Dependency Initialization
N/A — stdlib only.

### 8.3 Documentation Deliverables
| Document | Content | Location |
|----------|---------|----------|
| Schema reference | Sources/Reasons lines, tokens, 2 rows, vocabulary rule, field semantics, `--clip`, verbatim amendment, writer guarantee, open rule, snapshot rule | `references/event-log.md` |
| Skill | emission points 13–14, Results in the report, `Unit merged:` line | `skills/agentic-backlog/SKILL.md` (`## Event log` only) |
| Reader | step 6 and the section 2 bullet | `skills/workflow-status/SKILL.md` |
| README | (1) the agentic-backlog `**Event log.**` paragraph: "one of 12 types" → "one of 14 types", plus one sentence: `decision` events record how many decisions each stage resolved per source, and `needs-human` events record the notes a unit in review leaves for the human (open until the item leaves review); the loop appends both with `--clip`. (2) a new paragraph inserted after the workflow-status `**Inconsistency checks:**` line (so the unchanged blank line and that line separate it from PR #14's `**Report sections:**` change): `**Open needs-human events:**` workflow-status lists the open `needs-human` events of items in review as `needs-human event open: <item> — <reason> — <summary> (<ts>)` under Needs human attention. The `**Report sections:**` line and the `- **Lint:**` bullet are NOT edited (PR #14 edits both single lines; Appendix B Q-3) | `README.md` |
| CLAUDE.md | not edited (Appendix B Q-3) | — |

## 9. Spec Validation Checklist
- [x] Every requirement uses RFC 2119 keywords (MUST/SHOULD/MAY)
- [x] Every success criterion has a verification method
- [x] Every configurable parameter has a default and valid range (none added)
- [x] Every error type specifies when it is returned
- [x] Every public function specifies its error conditions
- [x] No vague qualifiers remain
- [x] No undefined terms — all domain terms are in the Glossary
- [x] No TBDs or [NEEDS CLARIFICATION] markers remain
- [x] No contradictions between sections
- [x] The spec is self-contained
- [x] All edge cases are explicitly addressed
- [x] All explored alternatives are documented with rejection reasons

## Appendix A. Decision Log
| ID | Phase | Question | Decision | Source | Rationale / advisor notes |
|----|-------|----------|----------|--------|---------------------------|
| D-1 | 1 | Problem framing, assumptions, criteria, glossary, NFRs | §1; solution choices moved to Phase 2; negative graders keyed on token + item id; trial-merge criterion against PR #14; SC-4 labelled a regression guard | advisor-reviewed | read PR #14's real diff (it adds "Pending human decisions"), so the fixed phrase is distinct |
| D-2 | 2 | Types and field mapping | value in `to`, vocabularies as tokens; superseded in detail by D-4 | advisor-reviewed | advisor: emission points not backed by skill text; OQ4 depends on OQ3; state the relation of the two types |
| D-3 | 2 | Emitter, granularity, enum, close rule | loop + Result-count aggregates; four sources; per-reason needs-human; superseded in detail by D-4 | advisor-reviewed | advisor: key emission on entering in-review; reason table; disjointness wording; bound the Greps |
| D-4 | 2 | Revised contract, lint/helper mechanics, reader, eval | §4.1, §8.1; Spec/Map Results stored in the report; `Unit merged:` line; reader scoped to in-review items | advisor-reviewed | advisor: Results must be readable in a later tick; per-reason summary templates; escape ids; raw-line self-test |
| D-5 | 2 | Proceed to specification? | yes, with documentation deliverables, explicit error model, consolidated edge cases, all backlog rules inside `## Event log`, snapshot semantics, single alternation Grep, no CLAUDE.md edit | advisor-reviewed | advisor: PR #14 touches five shared files; lint docstrings insert-only |
| D-6 | 3 | Spec review | applied: SC-7 restated against the pre-existing PR #14/main conflict baseline; §1.1 uses content anchors; README Report-sections line and Lint bullet not edited (new paragraph after Inconsistency checks instead); Unit Results scope the delivery Result to the latest `Unit merged:` line too; Reconstruction bracket fixed | advisor-reviewed | advisor verified PR #14's base already conflicts with main |
| D-7 | 1 | Constraints from the input (Python invocation, smoke eval, self-tests in lint, additive lint, PR #14, no other repo names) | adopted as stated | from-input | — |
| D-8 | 2 | Reference parser accepts literals only from statuses/stages; `schema` keys fixed | use cell tokens; keep `schema` keys | from-evidence | `scripts/lint_plugin.py` `_parse_event_reference`, `_schema_from_helper_json`, H15 |

## Appendix B. Open Questions for the Requester
| # | Question | Assumption adopted | Impact if wrong |
|---|----------|--------------------|-----------------|
| Q-1 | Which type names and summary formats does the owner's dashboard expect? | `decision` / `needs-human`, counts at the start of the summary | rename in a later version |
| Q-2 | Should notes of a PR merged with `--auto-merge` stay "pending" after the merge? | No: `pr-merge` closes them; they remain in the PR body and the log history | a dashboard misses notes no human read; a later version could add an acknowledgement event |
| Q-3 | CLAUDE.md's lint bullet and README's `- **Lint:**` bullet and `**Report sections:**` line do not mention the new vocabularies or the open-events bullet | left unchanged to avoid a conflict with PR #14 (which edits those single lines); their wording stays accurate | update them after PR #14 merges |
