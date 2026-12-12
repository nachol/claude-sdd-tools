# Spec — Structured event log for the backlog loop

## 1. Problem Statement

The backlog loop (`agentic-backlog`) keeps only its current state (`.agentic-backlog/state.json`) and prose reports. Users who build dashboards on top of the loop need a machine-readable history of what the loop did. In a test project the orchestrating model wrote such events by hand and got the schema wrong twice (for example a transition from `null` to `null`). This spec defines an append-only event log with one fixed schema, a deterministic writer that rejects malformed events, a lint check that keeps the schema copies identical, and a reader in `workflow-status`.

### 1.1 Constraints
- **Hard:** `agentic-backlog.yaml` (the gate configuration) MUST NOT change; every new check MUST run inside the existing gate command `python3 -I scripts/lint_plugin.py`.
- **Hard:** the lint and its self-tests MUST leave the working tree unchanged: no import of the helper (no `scripts/__pycache__/`), temporary files only under a `tempfile.TemporaryDirectory()`.
- **Hard:** eval cases are Bash-free, `runs: 1`, tagged `smoke`, deterministic graders (CLAUDE.md).
- **Hard:** `workflow-status` stays read-only.
- **Hard:** repository content in English; no other project is named.
- **Hard:** `state.json` stays authoritative; the event log is advisory history.
- **Soft:** a new eval case costs ≤ ~$0.30 per run; no new grader types.
- **Implicit:** `.agentic-backlog/` is git-excluded, so the log is local to one machine (also for the GitHub source).

### 1.2 Success Criteria
| # | Criterion | Metric | Verification Method |
|---|-----------|--------|---------------------|
| SC-1 | The schema is defined once in `references/event-log.md`, and the lint enforces it | `python3 -I scripts/lint_plugin.py` reports a problem when (a) a `` `event: <type>` `` marker anywhere in `skills/agentic-backlog/SKILL.md` names a type not in the enumeration, (b) an enumeration type has no marker inside the skill's `## Event log` section, (c) the helper's `schema` output differs from the reference table, or the reference's status/stage vocabularies differ from the skill's lists; exits 0 on the delivered tree | test: lint self-tests (inline mutants) run on every lint invocation; red run before the change; mutant demo on a temp copy |
| SC-2 | `workflow-status` surfaces the latest events and the log/state disagreement | On the eval fixture (> 10 events, one item whose latest status-carrying event says `done` while its state says `in-review`), the report has a Recent-activity row with the latest event's type and summary, and a line for that item carrying the fixed message `event log and state disagree` with `log says done` and `state says in-review` | test: new smoke eval `workflow-status-reads-event-log`, 2 regex graders, red on the unmodified skill |
| SC-3 | A malformed event is never appended | The helper exits 3, writes nothing, and names the reason on stderr for: both `from` and `to` null; unknown `type`; `from`/`to` outside the type's vocabulary; empty summary or summary with a control character; malformed `item` or `tick`. A valid call exits 0 and appends exactly one line that parses as JSON with exactly the 8 keys and `ts` matching `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$` | test: lint self-tests run the helper through `subprocess` |
| SC-4 | No regression | lint exits 0; every smoke case passes | test: the repository gate |
| SC-5 | Every trigger the item lists has an emission point | The skill's `## Event log` section maps each of the 12 types to its emission point | inspection (the loop cannot run in a smoke eval); coverage enforced by SC-1(b) |

### 1.3 Glossary
| Term | Definition |
|------|-----------|
| Event | One JSON object on one line of `.agentic-backlog/events.jsonl` |
| Status | One of the item statuses of `agentic-backlog`: `ready, triaged, in-progress, in-review, done, blocked, needs-input, split` |
| Stage | One of the inflight stages of `agentic-backlog`: `spec, map, refine, deliver, implement, fix-pass, gate-build, gate-qga, push-pr, ci` |
| Status-carrying event | An event whose `to` is the item's new status (types marked `yes` in the reference's `status_carrying` column) |
| Tick id | `YYYYMMDDTHHMMSSZ-<pid>`: the tick's UTC start time and the owner pid, stored in `state.json` as `tick` |
| Helper | `scripts/agentic_events.py`, the only writer of the event log |

## 2. Chosen Solution

A stdlib-only Python helper is the single writer and holds the only executable copy of the schema. The loop calls it at defined emission points; the reference file documents the schema; lint check 9 compares the helper's `schema` output, the reference table and the skill's vocabularies, verifies the event markers in the skill, and self-tests the helper. `workflow-status` reads the log for a Recent-activity section and one inconsistency rule.

### 2.1 Why This Solution
The reported failure was a model writing the schema by hand. A prose instruction cannot satisfy SC-3; a deterministic validator can. Keeping one executable copy and comparing every other copy in the lint removes schema drift, the original bug.

### 2.2 Key Design Decisions
| # | Decision | Choice | Rationale | Source |
|---|----------|--------|-----------|--------|
| 1 | Route | SDD | persisted format consumed by a writer, a reader and a dashboard | advisor-reviewed (D-1) |
| 2 | Framing | §1; F-4 is exactly one rule; item-level events only | see Appendix A | advisor-reviewed (D-2) |
| 3 | Writer | helper script; prose and `jq` discarded | SC-3 needs a validator | advisor-reviewed (D-3) |
| 4 | Schema copies | helper constants are the only executable copy; `schema` subcommand; lint compares | prevents drift | advisor-reviewed (D-3) |
| 5 | Event per change | exactly one status-carrying event per status change, typed by cause; gate stages end with `gate-pass`/`gate-fail` | no duplicate or contradictory events | advisor-reviewed (D-3, D-4) |
| 6 | Logging failures | never fail a unit; warning in the report and in the tick Result `Fallbacks used` | logging is advisory | advisor-reviewed (D-2, D-3) |
| 7 | Reader rule | one inconsistency rule with documented exemptions | human edits write no events | advisor-reviewed (D-3, D-4) |

### 2.3 Decision Validation Table
| Assumption | Evidence / Source | How to falsify | Impact if wrong |
|------------|-------------------|----------------|-----------------|
| `scripts/` ships with the plugin | the 1.4.0 plugin cache contains `scripts/lint_plugin.py` | list the installed plugin folder | helper path breaks; every event dropped (visible as a fallback) |
| `python3` ≥ 3.8 is present where the loop runs | common on developer machines; not guaranteed | the fallback path | events lost, reported in `Fallbacks used` |
| Glob/Grep/Read see a git-excluded `.agentic-backlog/` | to be checked by the eval's red probe | red probe | `workflow-status` MUST Read the fixed path instead |
| The dashboard adapts to this enumeration | none (requester-only) | Open Question | rename types later |

## 3. Public API Contract

### 3.1 Module Structure
```
scripts/agentic_events.py          # NEW — the helper: `append` and `schema` subcommands
scripts/lint_plugin.py             # MODIFIED — additive check 9 (`event-log contract:`)
references/event-log.md            # NEW — the schema reference
skills/agentic-backlog/SKILL.md    # MODIFIED — `## Event log` section, tick id, Fallbacks used
skills/workflow-status/SKILL.md    # MODIFIED — Recent activity section, one inconsistency rule
evals/workflow-status-reads-event-log/   # NEW — smoke eval (case.yaml, fixture.sh, prompt.md, graders/)
README.md                          # MODIFIED — docs
CLAUDE.md                          # MODIFIED — lint bullet lists the event-log contract
```

### 3.2 Types and Enums

Event line (one JSON object, keys in this order, no other keys):
```json
{"ts": "2026-12-12T17:05:00Z", "item": "P141-events", "type": "stage-start",
 "from": null, "to": "spec", "ref": "agent/P141-events", "summary": "spec stage started", "tick": "20261212T170455Z-178828"}
```
- `ts`: set by the helper, UTC, `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$`.
- `item`: `^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$`.
- `type`: one of the 12 types below.
- `from`, `to`: string or `null`; never both `null`; values per the type table.
- `ref`: string or `null` (branch, PR URL, commit sha or report path).
- `summary`: 1–200 characters, no control characters (U+0000–U+001F, U+007F).
- `tick`: `^\d{8}T\d{6}Z-\d+$`.

Type table (the reference MUST contain exactly this table; the helper constants MUST equal it).

**Cell grammar** (machine-comparable): the `from` and `to` cells are a comma-separated list of tokens; each token is `status` (expands to every status), `stage` (expands to every stage), `null`, or a backticked literal value. The cell's allowed set is the union of its tokens' expansions. `status_carrying` is `yes` or `no`.

| type | from | to | status_carrying |
|------|------|----|-----------------|
| `transition` | status, null | status | yes |
| `stage-start` | stage, null | stage | no |
| `stage-end` | stage | null | no |
| `gate-pass` | `gate-build`, `gate-qga` | null | no |
| `gate-fail` | `implement`, `deliver`, `fix-pass`, `gate-build`, `gate-qga`, `ci` | null | no |
| `pr-open` | `in-progress`, `blocked` | `in-review` | yes |
| `pr-push` | `in-review` | `in-review` | yes |
| `pr-merge` | `in-review` | `done`, `triaged` | yes |
| `block` | status | `blocked` | yes |
| `unblock` | `blocked`, `needs-input` | status | yes |
| `relaunch` | stage | stage | no |
| `infra-retry` | stage | stage | no |

### 3.3 Error Model
| Exit | Meaning | Output |
|------|---------|--------|
| 0 | appended exactly one line (`append`), or printed the schema (`schema`) | stdout: nothing (`append`) / JSON (`schema`) |
| 2 | usage error (argparse) | stderr: usage |
| 3 | validation rejected; nothing written | stderr: `rejected: <reason>` where reason ∈ `both from and to are null`, `unknown type <t>`, `from <v> not allowed for <t>`, `to <v> not allowed for <t>`, `empty summary`, `summary has a control character`, `summary longer than 200`, `bad item <v>`, `bad tick <v>` |
| 4 | I/O error (cannot open or write the file) | stderr: `io error: <message>` |

The loop treats any non-zero exit, and a missing `python3`, as a logging failure (§4.1, flow C).

### 3.4 Primary API
```
python3 -I -B ${CLAUDE_PLUGIN_ROOT}/scripts/agentic_events.py append \
    --file <path> --item <id> --type <type> --from <value|-> --to <value|-> \
    --ref <value|-> --tick <tick id> <<'EOF'
<summary, one line>
EOF

python3 -I -B ${CLAUDE_PLUGIN_ROOT}/scripts/agentic_events.py schema
# prints {"types": {"<type>": {"from": [...|null...], "to": [...], "status_carrying": true|false}, ...},
#         "statuses": [...], "stages": [...]}  (sorted keys, one JSON document)
```
- The summary MUST be passed on stdin as a quoted heredoc (`<<'EOF'`), never through `echo "…"`, so backticks, quotes and `$` are not expanded. One trailing newline is stripped.
- `-` means `null`. `--from`/`--to` value sets in the `schema` output list allowed strings plus `null` where the table allows it.
- The helper MUST NOT create the parent directory; a missing directory is exit 4.
- The helper writes the line with one `write` call on a file opened in append mode (best effort: a full disk can still leave a truncated line). If the file is non-empty and does not end with a newline, the helper MUST first write a newline, so a truncated earlier line never swallows the new event.
- The helper is stdlib-only and MUST run on Python ≥ 3.8.

### 3.5 Configuration
N/A — no configurable parameter. The log path is fixed: `.agentic-backlog/events.jsonl` at the repository root.

### 3.6 Configuration Validation Rules
N/A — no configuration.

### 3.7 Configuration Logging Format
N/A — no configuration.

## 4. Behavioral Contract

### 4.1 Core Flows

**A. Tick id.** After tick-start step 3 (live-owner check) succeeds, the loop computes the tick id and writes it to `state.json` as `tick` (a new global field; version stays 2; a missing field is read as "no tick id"). Every append in the tick reads it from `state.json`.

**B. Emission (agentic-backlog `## Event log` section).** The loop appends events exactly at these points; each point carries a `` `event: <type>` `` marker in the section:
1. `event: transition` — every item status change not covered by a more specific type: triage (`from` null → `triaged`, `needs-input` or `split`), start of a unit (→ `in-progress`), Reconstruction (`from` null → the reconstructed status).
2. `event: stage-start` — when an inflight entry is written or moved to a new stage (`from` = previous stage or null).
3. `event: stage-end` — when a non-gate stage's outcome is persisted.
4. `event: gate-pass` — gate step 2 or 3 passed (`from` = `gate-build`/`gate-qga`). Step 1 passing and a green CI emit no event.
5. `event: gate-fail` — gate step 2 or 3 failed (`from` = `gate-build`/`gate-qga`); gate step 1 failed (`from` = the delivery stage `implement`/`deliver`/`fix-pass` whose Result was judged); a red PR CI (`from` = `ci`).
6. `event: pr-open` — a PR is created, or Step 1b marks an existing draft PR ready (`in-progress` → `in-review`; `ref` = PR URL). The draft PR opened on a block is part of `block`, not `pr-open`.
7. `event: pr-push` — a fix or re-gate pushed to an existing open PR (`in-review` → `in-review`).
8. `event: pr-merge` — the loop merged, or detected a human merge (`in-review` → the advanced status).
9. `event: block` — the unit becomes `blocked`, including an orphaned item marked `blocked` at tick start (`ref` = the draft PR URL when one is opened; no separate `pr-open`).
10. `event: unblock` — the loop resumes an item a human set back to `ready`. `from` follows Step 1b's own rule: an existing `branch` means the item was `blocked`; no `branch` with `method: ODD` and a map in `artifacts` means it was `needs-input`. `from` is never the `ready` the human wrote; `to` = the status the loop sets (`in-progress` or `triaged`).
11. `event: relaunch` — reconciliation relaunches a dead stage (`from` = `to` = the stage).
12. `event: infra-retry` — an infra failure is retried (`from` = `to` = the stage).

Invariant: each status change emits exactly one status-carrying event.

**C. Logging failure.** If `python3` is not found, or the helper exits non-zero, the loop appends one line `event log: <type> not written (<reason>)` to the item's report, adds `event log` to the tick Result's `Fallbacks used`, and continues. A logging failure MUST NOT fail, block or retry a unit.

**D. Reader (workflow-status).** If `.agentic-backlog/events.jsonl` exists:
1. Count its lines with Grep, passing the file `.agentic-backlog/events.jsonl` itself as Grep's path, then Read the last 10 lines with an offset. Do not depend on Glob listing a git-excluded folder.
2. Skip lines that are not valid JSON objects with the 8 keys; count them.
3. Write section `### 7. Recent activity`: table `ts | item | type | from → to | summary`, newest first; add "skipped <n> malformed lines" when n > 0. If the file is absent: "no event log".
4. Inconsistency rule (added to the Inconsistency checks list; file source only — for the GitHub source a human moves labels directly, so the rule is not applied): for each item with a state entry and at least one status-carrying event among the lines read in step 1 (the last 10 — the rule may miss an older disagreement but never reports a false one), if the latest such event's `to` differs from the state `status`, report "event log and state disagree: <item> — log says <to> (<ts>), state says <status>; the log may be incomplete". The message is fixed English whatever the report language and appears verbatim on the Result's `Inconsistencies` line; only status-carrying events are evidence for this rule. Exempt: no log file; items with no status-carrying event; items with no state entry; state `ready` when the latest status-carrying event's `to` is `blocked` or `needs-input` (the documented human unblock).
5. The Result block is unchanged; the disagreement counts in `Inconsistencies`.

### 4.2 Edge Cases
| # | Scenario | Expected Behavior |
|---|----------|-------------------|
| EC-1 | `.agentic-backlog/` missing when the helper runs | exit 4; loop records a logging failure (flow C) |
| EC-2 | summary contains backticks, quotes, `$` | passed on stdin, stored verbatim (JSON-escaped) |
| EC-3 | summary contains a newline or tab | exit 3 (control character) |
| EC-4 | two appends in quick succession | each is one `write` in append mode; lines never interleave (single loop owner) |
| EC-5 | last line truncated (crash mid-write) | reader skips it and counts it as malformed |
| EC-6 | log has fewer than 10 lines | reader shows all |
| EC-7 | log exists but is empty | "no events yet" |
| EC-8 | GitHub source | same local file; the reader's inconsistency rule is not applied |

### 4.3 Concurrency and Thread Safety
One loop owns a repository at a time (live-owner check). Appends use one `write` on a file opened in append mode.

### 4.4 Shutdown and Lifecycle
N/A — the helper is a one-shot process.

## 5. Non-Functional Requirements
| # | Category | Requirement | Threshold | Verification |
|---|----------|-------------|-----------|-------------|
| NFR-1 | Cost | New eval case per run | ≤ ~$0.30 | eval report |
| NFR-2 | Reliability | A logging failure never fails a unit | 0 failure paths from logging | inspection of the skill text |
| NFR-3 | Portability | Helper runs on Python ≥ 3.8, stdlib only | no third-party import | lint self-test runs it under the gate's interpreter; inspection of imports |

## 6. Internal Mapping
N/A — no external dependency.

## 7. Explored and Discarded
- **Prose-only instruction**: the model formats the JSON itself — Discarded because it cannot meet SC-3 and is the original failure.
- **`jq` one-liner**: — Discarded because `jq` is not guaranteed and validation would be ad hoc.
- **Helper reads the reference markdown at run time**: — Discarded because parsing markdown at run time is fragile; the lint comparison gives the same guarantee.
- **Gate result as a `pass`/`fail` value in `to`**: — Discarded because it adds a third vocabulary to `to`.
- **Tick-level events (IDLE, STOPPED, circuit breaker)**: — Discarded: not requested; non-goal.
- **Flag every log/state mismatch except an absent log**: — Discarded because documented human edits write no events.

## 8. Implementation Notes

### 8.1 Critical Behaviors
- Lint MUST run the helper with `subprocess.run([sys.executable, "-I", "-B", <helper path>, ...])` and MUST NOT import it.
- Self-test temp files MUST live in `tempfile.TemporaryDirectory()`.
- The item asks for "a lint self-test fixture". The fixture is inline: mutant skill/reference texts and helper inputs embedded in `lint_plugin.py` and materialised in the temp directory on every run. That satisfies the intent (the check is exercised against known-bad input on every gate run) and keeps the working tree clean; a committed fixture folder would be scanned by the other lint checks. This is recorded as a deviation from the item's wording.
- Self-tests assert the exit code AND the stderr reason per rejection case (exit 3 vs argparse 2).
- Check 9 problems use the prefix `event-log contract:` and the existing `report()` helper; check 9 is additive (called after check 8).
- Check 9 compares: helper `schema` ↔ reference table (types, from/to sets, status_carrying); reference status/stage lists ↔ the skill's status list (the `status` field enumeration) and stage list (the inflight `"stage":` line).
- Marker validity is file-wide; coverage is within the `## Event log` section.
- The eval fixture adds `.agentic-backlog/` to `.git/info/exclude`; > 10 events; grader 2 requires, on one line, the item id, the fixed message `event log and state disagree`, `log says done` and `state says in-review` (escalation E-1: the unmodified skill already reports the mismatch in its own words); row-confined patterns (`[ \t]`, `[^\n]`), no bare digits; prompt leak check (none of `Recent activity`, `event log and state disagree`, `inconsistency`).

### 8.2 Dependency Initialization
N/A.

### 8.3 Documentation Deliverables
| Document | Content | Location |
|----------|---------|----------|
| Schema reference | type table, field rules, vocabularies, exit codes | `references/event-log.md` |
| README | agentic-backlog event log + Python ≥ 3.8 requirement; workflow-status Recent activity; lint check list; tree | `README.md` |
| CLAUDE.md | the lint bullet lists the event-log contract (check 9) | `CLAUDE.md` |

## 9. Spec Validation Checklist
- [x] Every requirement uses RFC 2119 keywords (MUST/SHOULD/MAY)
- [x] Every success criterion has a verification method
- [x] Every configurable parameter has a default and valid range (none)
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
| D-1 | routing | SDD or ODD? | SDD | advisor-reviewed | persisted format; advisor listed 5 points to settle (writer, non-vacuous lint, self-test in gate, eval probe, tick/vocab) |
| D-2 | 1 | Framing, assumptions, criteria | §1 with SC-3 unconditional, clean-tree constraint, never-fail NFR, F-4 one rule, item-level only, A-4 → Open Questions, F-1 inspection | advisor-reviewed | four amendments adopted |
| D-3 | 2 | Writer, API, enumeration, tick, lint, self-test, reader, eval | helper + schema subcommand + three-way lint; one event per change; reader exemptions; tick in state.json; exit 3 for rejections; summary on stdin; reader tail via Grep+Read | advisor-reviewed | seven amendments adopted |
| D-5 | 3 | Spec review | applied: machine-comparable cell grammar; table narrowed to emitted events (`gate-pass`, `pr-open`, `pr-push`, `pr-merge`); unblock `from` rule from Step 1b; exit 4 best effort + leading newline repair; quoted-heredoc stdin; reader rule file-source only; Grep path is the file; EC-8 removed; CLAUDE.md named; inline self-test fixture noted as deviation | advisor-reviewed | eleven fixes |
| D-4 | 2 | Proceed to specification? | yes, with: reader flags any mismatch except documented exemptions; `unblock` from = resolved status; status_carrying column; SC-3 asserts the written format; fixture git-excludes the folder; same-row grader; stdlib + Python ≥ 3.8 | advisor-reviewed | corrections adopted |

## Appendix B. Open Questions for the Requester
| # | Question | Assumption adopted | Impact if wrong |
|---|----------|--------------------|-----------------|
| Q-1 | Which field names and type values does the test project's dashboard already expect? | The item's eight fields exactly, with this spec's 12 types; the dashboard adapts | Types or rules renamed in a later version |
