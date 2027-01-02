# Spec — Gate failure causes

## 1. Problem Statement

The backlog loop records that a quality gate failed, not why. The maintainer cannot tell which causes are common, how many units pass the gate on the first attempt, or how many fix passes a unit costs. Other efficiency work has no baseline without these numbers.

This feature only records. It MUST NOT change any gate verdict, retry, block or tick status.

### Input statements

| Statement | Category |
|-----------|----------|
| One cause class per gate failure, by a fixed table from the gate step and the Quality Gate Result rows | Functional |
| `flaky` is set only afterwards, by the helper; the record keeps both classes and both commits | Functional |
| The class reaches the item report and the usage log with the attempt number | Functional |
| `workflow-status` reports first-pass yield, fix passes per unit and causes by count, `flaky` apart | Functional |
| It only records and changes no verdict | Constraint (hard) |
| No bytes added to `skills/agentic-backlog/SKILL.md` | Constraint (hard: lint ratchet) |
| No new file under `scripts/` | Constraint (soft: a new script forces a full eval run) |
| A written usage-log line is never changed | Constraint (hard: persisted contract) |

The last statement and the `flaky` requirement conflict only if `flaky` rewrites a record. Resolution: `flaky` is a new appended record.

### Assumptions

| Assumption | Status |
|------------|--------|
| The event log has a `gate-fail` event for each gate failure, with `item`, `ts` and `from` | validated: `references/backlog-event-emission.md`, emission point 5 |
| Events carry no commit id | validated: `references/event-log.md` and the existing events |
| The Quality Gate Result is not reliably stored in the report | validated: most reports of failed units hold none |
| The coordinator is the only process that runs the gate, also in parallel delivery | validated: `references/backlog-parallel.md` |
| The coordinator may skip a step it is told to run | accepted risk: an unrecorded failure counts as `unclassified` |

### 1.1 Constraints

See the table above. Also: the helper keeps its standard-library imports and parses as Python 3.8 (hard).

### 1.2 Success Criteria

| # | Criterion | Metric | Verification Method |
|---|-----------|--------|---------------------|
| SC-1 | Each row of the class table (3.2) and each tag rule of the helper yields its class; an input that fits no rule yields `unclassified` | all self-test cases pass | `agentic_usage.py self-test`, run by lint |
| SC-2 | `flaky`: same commit, only-`specs/`/`odd/` changes and declared changes that no failed case covers give `flaky`, also after a passing affected subset (no usable `suite_head`); a changed covered file, an undeclared path, a full-run path, a case without a usable `covers.txt`, a head committed at or after the pass and a reason other than `preflight`, `test` or `nothing-ran` stay `test-failed` | all self-test cases pass | self-test |
| SC-3 | The summary shows first-pass yield, fix passes per unit and the cause table, and `workflow-status` copies them | eval case `workflow-status-shows-usage` passes with graders for the three | eval + lint fixture check |
| SC-4 | `quality-gate-agent` starts the Evidence cell of each FAIL row with a class tag | new regex graders in `qga-lists-every-contract-claim` and `qga-catches-weakened-test` fail before and pass after | eval |
| SC-5 | Without `gate-causes.jsonl` the summary is byte-identical to the current one | self-test case | self-test |
| SC-6 | No text read from stdin is persisted | self-test case | self-test |

### 1.3 Glossary

| Term | Definition |
|------|-----------|
| Unit | The events of one item up to and including a `pr-merge`; the next event starts the next unit |
| Counted unit | A unit whose first `gate-pass` or `gate-fail` event is not older than the `start` record, and that has a `gate-pass` from `gate-qga` or a `gate-fail` not recorded as `infra` |
| First pass | A counted unit with no `gate-fail` other than `infra` ones and no `stage-start` of `fix-pass` |

## 2. Chosen Solution

A new `classify` command of `scripts/agentic_usage.py` appends one record per gate failure to `.agentic-backlog/gate-causes.jsonl`. The existing `sync` call adds `flaky` records. The existing summary gains the figures. `quality-gate-agent` tags its FAIL rows.

### 2.1 Why This Solution

The only moment the failing step, the case names and the verifier rows exist is the moment of the failure, so capture happens there. A sibling file leaves the 20-key contract of `usage.jsonl` unchanged. `workflow-status` already copies the summary verbatim, so its skill needs no change.

### 2.2 Key Design Decisions

| # | Decision | Choice | Rationale | Source |
|---|----------|--------|-----------|--------|
| D-1 | Capture | `classify`, called by the coordinator after the `gate-fail` event | logs are overwritten and the verifier block is not stored | advisor-reviewed |
| D-2 | Fine classes | tag at the start of the Evidence cell, no new column | four checks cannot yield the classes without reading free text | advisor-reviewed |
| D-3 | Storage | appended records in a sibling file | keeps the usage-line contract | advisor-reviewed |
| D-4 | `flaky` | decided in `sync` from `suite_head`, or the branch head (D-7) | no new loop call | advisor-reviewed |
| D-5 | Commit | the item's branch in `state.json`, not `HEAD` | `HEAD` can be the default branch | advisor-reviewed |
| D-6 | Summary inputs | `usage.jsonl`, plus `gate-causes.jsonl` and `events.jsonl` in the same folder | yield needs the events | advisor-reviewed |
| D-7 | Passing commit | `suite_head` when it is the failed commit or a descendant; else the branch head, when committed strictly before the newest later build-gate pass | `suite_head` records full runs only, so with affected cases `flaky` would never be set | advisor-reviewed |

### 2.3 Decision Validation Table

| Assumption | Evidence / Source | How to falsify | Impact if wrong |
|------------|-------------------|----------------|-----------------|
| A small verifier model copies the tag when the rule names the check bullet | existing qga graders already depend on its table format | run the two qga cases | causes fall back to `unclassified` or the check default |
| `suite_head` is set when a full test run passes; a passing affected subset leaves it unchanged and a failing run clears it only with `commands.affected_cases.since_last_pass` off | `references/backlog-quality-gate.md`, "Writing `suite_head`" and "Affected cases" | read the field after a real gate | the branch head decides (D-7) |

## 3. Public API Contract

### 3.1 Module Structure

- `scripts/agentic_usage.py` — new command, record reader and writer, summary section, self-test cases.
- `references/usage-log.md` — the command, the file, the vocabularies, the summary layout.
- `references/backlog-failure-handling.md` — the trigger.
- `agents/quality-gate-agent.md` — the tag rule.
- `scripts/lint_plugin.py` — check 23 pins the new vocabularies and self-test cases.
- `README.md`, `CLAUDE.md` (the check 23 text), eval fixtures and graders.

### 3.2 Types and Enums

Classes: `build`, `lint`, `test-failed`, `untested-criterion`, `untested-failure-mode`, `contract-mismatch`, `artifact-out-of-date`, `scope`, `verifier-integrity`, `defensive`, `review-open`, `ci`, `flaky`, `unclassified`.

Reasons of `classify`, with the class and the allowed `from` of the event:

| Reason | Gate path | Class | Event `from` |
|--------|-----------|-------|--------------|
| `s1-status` | step 1, `Status` is `BLOCKED` or `PARTIAL` | `unclassified` | `implement`, `deliver`, `fix-pass` |
| `s1-tests` | step 1, tests not passing, acceptance or red phase not met | `test-failed` | same |
| `s1-lint` | step 1, lint exit not 0 | `lint` | same |
| `s1-review-open` | step 1, open review findings | `review-open` | same |
| `s1-evidence` | step 1, missing evidence | `unclassified` | same |
| `conflict` | step 2.1 merge conflict | `unclassified` | `gate-build` |
| `verifier` | step 2.2 verifier integrity FAIL | `verifier-integrity` | `gate-build` |
| `pre-gate` | a `pre_gate` command | `build` | `gate-build` |
| `build` | build command | `build` | `gate-build` |
| `lint` | lint command | `lint` | `gate-build` |
| `preflight` | pre-flight, not an API error | `test-failed` | `gate-build` |
| `test` | test command or test summary rule | `test-failed` | `gate-build` |
| `nothing-ran` | the "Nothing ran" check | `test-failed` | `gate-build` |
| `qga` | step 3 | from the rows | `gate-qga` |
| `ci` | red PR CI | `ci` | `ci` |
| `infra` | any failure classified `infra` | none (`null`) | any |

Tags per check, and the class without a valid tag:

| Check | Allowed tags | Without a valid tag |
|-------|--------------|---------------------|
| 1 | `untested-criterion`, `scope` | `unclassified` |
| 2 | `untested-failure-mode`, `untested-criterion`, `verifier-integrity` | `unclassified` |
| 3 | `defensive` | `defensive` |
| 4 | `contract-mismatch`, `scope`, `artifact-out-of-date` | `contract-mismatch` |

With several FAIL rows, the record takes the first row of the lowest check number.

The agent's tag rule MUST bind each tag to a bullet of its check:

- Check 1: a criterion without a real test or demo → `untested-criterion`; a changed file outside the scope → `scope`.
- Check 2: the failure-paths bullet → `untested-failure-mode`; the verifier-integrity and skipped-test bullets → `verifier-integrity`; every other bullet → `untested-criterion`.
- Check 3: `defensive`.
- Check 4: an exposed symbol outside the contract → `scope`; the wrong side is a documentation file or a governing artifact while the code is right → `artifact-out-of-date`; every other case → `contract-mismatch`.

The tag is written as `[<class>]` followed by a space, at the start of the Evidence cell. PASS rows carry none.

### Record (persisted format)

One JSON object per line in `.agentic-backlog/gate-causes.jsonl`, with exactly these keys:

| Key | Value |
|-----|-------|
| `v` | `1` |
| `kind` | `start`, `failure`, `flaky` |
| `ts` | time of writing, UTC `YYYY-MM-DDTHH:MM:SSZ` |
| `item` | item id; `null` for `start` |
| `event_ts` | `ts` of the classified `gate-fail` event; `null` for `start` |
| `reason` | a reason of 3.2; `null` for `start` |
| `check` | `1`–`4` for `qga` with a FAIL row, else `null` |
| `class` | a class, or `null` for `infra` and `start` |
| `sha` | commit of the failure, or `null` |
| `cases_dir` | relative path, or `null` |
| `cases` | array of case names |
| `passed_sha` | commit of the later pass, `flaky` records only, else `null` |

Invariants: append-only; a reader skips a line that breaks the table; no path other than `cases_dir`, no message text and no command string.

A `flaky` record repeats `item`, `event_ts`, `reason`, `sha`, `cases_dir` and `cases` of its failure, with `class` `flaky`. The failure record keeps `class` `test-failed`, so both classes and both commits are on file.

### 3.3 Error Model

`classify` uses the exit codes of the helper: `0` done; `2` usage error (unknown reason, invalid item or case name, absolute or `..` `cases_dir`); `3` `usage: error <reason>` (no event log, no unrecorded `gate-fail` of the item, `reason` not allowed for its `from`, a file that is not regular); `4` I/O error.

### 3.4 Primary API

```bash
python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_usage.py" classify --root <repo root> \
  --item <id> --reason <reason> [--cases-dir <dir>] [--case <name>]... <<'EOF'
<for qga: the FAIL rows of the Quality Gate Result, verbatim; otherwise empty>
EOF
```

stdout on exit 0 is one line: `gate cause: <class> (attempt <n>)`, or `gate cause: infra` for reason `infra`. `<n>` is the position of that event among the non-`infra` `gate-fail` events of its unit.

`--case` values match `[A-Za-z0-9][A-Za-z0-9._-]{0,63}`. `--case` without `--cases-dir` is a usage error.

### 3.5 Configuration

N/A — no new configuration key. `--cases-dir` is copied from `commands.affected_cases.cases_dir` when that is set.

### 3.6 Configuration Validation Rules

N/A — no configuration.

### 3.7 Configuration Logging Format

N/A — no configuration.

## 4. Behavioral Contract

### 4.1 Core Flows

**classify**
1. Read the event log and the existing records.
2. Take the newest `gate-fail` event of the item whose `from` the reason allows and that has no record with its `event_ts`. When the newest allowed event already has a record with the same reason, print the same line and write nothing.
3. Read the item's `branch` from `state.json` and resolve `refs/heads/<branch>`; `sha` is `null` when either fails.
4. Derive the class (3.2), append the record, preceded by a `start` record when the file holds none, print the line.

The `start` record's `ts` is the `event_ts` of the classified event when `classify` writes it, and the current time when `sync` writes it.

**sync (addition, after its current work)**
1. Add a `start` record when the file holds none, an absent file included.
2. For each `failure` record of the item's latest unit (`suite_head` belongs to that unit) with class `test-failed`, reason `preflight`, `test` or `nothing-ran`, a non-null `sha` and no `flaky` record for the same item and `event_ts`: look for a later `gate-pass` from `gate-build` of the same item in the same unit. The passing commit is the item's `suite_head` when it is `sha` or a descendant; else the head of the item's branch (`refs/heads/<branch>`), when it is `sha` or a descendant and its committer time is strictly earlier than the `ts` of the newest of those passes. Without a passing commit the failure is not judged.
3. List `git diff --name-only --no-renames <sha> <passing commit>`. The failure is `flaky` when every changed path is under `specs/` or `odd/` (an empty list qualifies), or when all of these hold, the path rules of `agentic_affected_cases.py`:
   - `cases` is not empty, and every failed case is a folder of `cases_dir` with a `prompt.md` or `case.yaml` and a usable `covers.txt` at the passing commit;
   - no changed path is `agentic-backlog.yaml` or `.claude-plugin/plugin.json`, lies under `<cases_dir>/<case>/` of a failed case or matches an entry of its `covers.txt`;
   - every changed path outside `specs/` and `odd/` matches an entry of some case's usable `covers.txt`, or lies in the own folder of a case (a folder that existed at `sha` without being a case does not count).

   A `covers.txt` with an entry that names no file of the passing commit (a folder ends in `/`) is not usable. An entry ending in `/` matches by prefix, another entry matches exactly. The covers files are read only when the other rules do not decide. The whole step has a budget of 20 s per `sync`; a failure not judged within it stays `test-failed`.
4. Append the `flaky` record.

`sync` gets no project config: the configured `no_case_paths`, `full_paths` and `tag` are not read, so a change of an undeclared `no_case_paths` file stays `test-failed`. A passing affected subset counts as the pass of the unit.

A failure of this addition MUST NOT change the exit status or the output of `sync`.

**Trigger** (`references/backlog-failure-handling.md`): after the `gate-fail` event of any gate step or red CI, `infra` failures included, the coordinator runs `classify` and appends its stdout line to the item's report. With affected cases or a runner that names cases, it passes one `--case` per failed case; if any failed case name does not match `[A-Za-z0-9][A-Za-z0-9._-]{0,63}` or is not a folder of the cases folder, it passes neither `--case` nor `--cases-dir`. A non-zero exit adds `usage log` to `Fallbacks used` and one report line, and nothing else.

**Summary.** When `gate-causes.jsonl` exists beside the usage file, `render_summary` adds:

- in each item section, after the cost line: `Gate: units <n>, first pass <n>, fix passes <n>. Causes: <class> <n>, …; flaky <n>.` (`Causes: none` when empty). An item with counted units and no usage lines gets a section with this line only.
- at the end of the file:

```text
## Gate causes

First-pass yield: <k>/<n> units. Fix passes per unit: <x.xx>.

| Class | Failures |
|-------|----------|
| <class> | <n> |

Flaky: <n>
```

With no counted unit the section holds `No gated units yet.` Rows are ordered by count descending, then class name. A `flaky` failure leaves the class table and counts only as flaky. A non-`infra` `gate-fail` event of a counted unit without a record counts as `unclassified`.

### 4.2 Edge Cases

| # | Scenario | Expected Behavior |
|---|----------|-------------------|
| EC-1 | `classify` called twice for one event | second call writes nothing |
| EC-2 | branch deleted | `sha` null; never `flaky` |
| EC-3 | gate passed with a passing or empty test selection and `suite_head` null | judged from the branch head (D-7); a head committed at or after the pass is not judged |
| EC-4 | a damaged line in the file | skipped by readers |
| EC-5 | qga stdin holds no parseable FAIL row | `check` null, class `unclassified` |
| EC-6 | the file is absent | summary unchanged |

### 4.3 Concurrency and Thread Safety

Only the coordinator writes the file. Appends use the same function as the usage lines.

## 5. Non-Functional Requirements

| # | Category | Requirement | Threshold | Verification |
|---|----------|-------------|-----------|--------------|
| NFR-1 | Privacy | no stdin text in any written file | 0 occurrences of a marker | self-test |
| NFR-2 | Cost | no change to `skills/agentic-backlog/SKILL.md` or `references/backlog-event-emission.md` | 0 bytes | diff |

## 6. Internal Mapping

N/A — no external dependency beyond git.

## 7. Explored and Discarded

- **New `usage.jsonl` kind** — Discarded because: needs new keys or overloads existing ones, and old readers skip the line.
- **Derive everything in `sync` from reports and logs** — Discarded because: logs are overwritten and verifier blocks are mostly not stored.
- **Classes from the check number only** — Discarded because: it cannot produce half of the required classes.
- **Rewrite the record as `flaky`** — Discarded because: the log is append-only.

Non-goals: `flaky` for CI and step 1 failures; per-test identity outside case names; back-filling history; any effect on retries, blocks or verdicts.

## 8. Implementation Notes

### 8.1 Critical Behaviors

`flaky` is conservative: any doubt keeps `test-failed`. The `sync` addition never breaks `sync`.

### 8.2 Dependency Initialization

N/A — git through the existing subprocess helper and `GIT_TIMEOUT_S`; the `flaky` step also has a total budget of 20 s per `sync`.

### 8.3 Documentation Deliverables

| Document | Content | Location |
|----------|---------|----------|
| Usage log reference | command, file, vocabularies, summary section, limits | `references/usage-log.md` |
| README | what is recorded and its limits | `README.md` |

## 9. Spec Validation Checklist

- [x] Every success criterion has a verification method
- [x] Every error specifies when it is returned
- [x] No TBDs
- [x] Edge cases addressed
- [x] Alternatives documented

## Appendix A. Decision Log

D-1 to D-7 are in 2.2. D-1 to D-6 were reviewed by the advisor in one consultation per gate (problem and design together), D-7 after the code review. The advisor corrected four points: the yield inputs, the failure commit, the `cases_dir` source and the join key between record and event.

## Appendix B. Open Questions for the Requester

| # | Question | Assumption adopted | Impact if wrong |
|---|----------|--------------------|-----------------|
| Q-1 | Should older gate failures count? | No: figures start with the first record | the first weeks have small numbers |
