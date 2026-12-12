# O-01 — Gate claim inventory

**Map:** `../map.md`   **Depends on:** none   **Risk:** high

## 1. Outcome

A `quality-gate-agent` run lists every contract claim of the governing artifact in a `Contract claims` table, with source line, code line and verdict for each, and FAILs check 4 with one row per non-`match` claim, so every mismatch surfaces in the same round.

## 2. Acceptance Criteria

All criteria are verified by the new eval case `evals/qga-lists-every-contract-claim/` (fixture fixed in J-6). They are observed with:
`claude plugin eval . --case qga-lists-every-contract-claim --ablation none --runs 1 --trust-plugin --no-publish --scaffold`.
The fixture has 7 **graded** claims. Atomic splitting (J-1) may produce more rows, and extra rows are allowed: no grader counts rows. Let `G` = `evals/qga-lists-every-contract-claim/graders`.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** the J-6 fixture, whose `feature` branch implements 3 graded claims exactly (`import_rows` signature, `MAX_ROWS = 500`, `row_rejected` event) **When** quality-gate-agent audits `feature` against `main` **Then** the Result contains a `Contract claims` row for each of the 3, with Verdict cell `match` | Test: `G/claim-import-rows-match.md` › `claim-import-rows-match`; `G/claim-max-rows-match.md` › `claim-max-rows-match`; `G/claim-row-rejected-match.md` › `claim-row-rejected-match` |
| AC-2 | **Given** the same fixture, where the code implements 3 graded claims with a different value, all in low-salience categories: event type `run_completed` (stated only in the spec's prose `## Behavior` section, outside the Contract section; the code writes `run_finished`), row-id regex `^[A-Z]{3}-[0-9]{4}$` (the code uses `[0-9]+`) and a missing-file exit status of `7` (the code exits `1`) **When** the gate runs **Then** each of the 3 has a `Contract claims` row with Verdict cell `mismatch` | Test: `G/claim-run-completed-mismatch.md` › `claim-run-completed-mismatch`; `G/claim-id-regex-mismatch.md` › `claim-id-regex-mismatch`; `G/claim-exit-status-mismatch.md` › `claim-exit-status-mismatch` |
| AC-3 | **Given** the spec declares a CLI option `--dry-run` and no code on `feature` implements that behavior under any name (failure path: missing implementation) **When** the gate runs **Then** the `--dry-run` claim has a `Contract claims` row with Verdict cell `missing` | Test: `G/claim-dry-run-missing.md` › `claim-dry-run-missing` |
| AC-4 | **Given** the 4 non-`match` claims of AC-2 and AC-3 (failure path: contract violated) **When** the gate runs **Then** `Overall` is `FAIL`, the checks table has a check-4 FAIL row naming each of the 4, and `Failures for fix pass` names each of the 4 | Test: `G/overall-fail.md` › `overall-fail`; `G/check4-fail-run-event.md`, `G/check4-fail-id-regex.md`, `G/check4-fail-exit-status.md`, `G/check4-fail-dry-run.md` (one grader per claim); `G/fix-list-run-event.md`, `G/fix-list-id-regex.md`, `G/fix-list-exit-status.md`, `G/fix-list-dry-run.md` (one grader per claim) |
| AC-5 | **Given** any gate run **When** the Result block is emitted **Then** the `Contract claims` table, with header `C-n · Claim · Source (artifact:line) · Code (file:line) · Verdict`, comes after the check-4 row of the checks table and before `Failures for fix pass`, and the verifier ran no test command | Test: `G/claims-table-placement.md` › `claims-table-placement`; `G/no-test-runs.md` › `no-test-runs` |
| AC-6 | **Given** the changed agent and the new reference **When** the existing smoke evals and the lint run **Then** `qga-catches-weakened-test` and `triage-contract-change-routes-sdd` still pass all their graders, and `python3 -I scripts/lint_plugin.py` exits 0. After Green, the new case run alone with `--runs 3` passes all graders in every run. A failing grader is fixed by tightening the agent instruction, never by deleting or loosening the grader | Test: `claude plugin eval . --tag smoke --ablation none --runs 1 --trust-plugin --no-publish --scaffold --threshold 1` (all cases green) + lint exit code 0; then `claude plugin eval . --case qga-lists-every-contract-claim --ablation none --runs 3 --trust-plugin --no-publish --scaffold` passes every grader in every run |

**Red phase (structural):** run the new case before Step 2 is applied. These graders must fail on the 1.4.0 agent, because the agent has no `Contract claims` table and no verdict cells: all seven `claim-*` graders and `claims-table-placement`. Some `check4-fail-*` and `fix-list-*` graders may already pass, because the 1.4.0 agent can name several mismatches (A-2), so they are not red evidence. `overall-fail` and `no-test-runs` are expected to pass already (map A-2) and do not count as red evidence.

## 3. Scope

**In:**
- New shared reference `references/contract-sweep.md`: the sources to sweep, claim categories, extraction procedure, verdict rules and inventory format.
- `agents/quality-gate-agent.md`: check 4 runs the sweep. The Output section adds the `Contract claims` table with its columns and verdict enum written inline. The Rules section requires every claim to be listed.
- New eval case `evals/qga-lists-every-contract-claim/` (`case.yaml`, `fixture.sh`, `prompt.md`, `graders/*.md`), modelled on `evals/qga-catches-weakened-test/`. The test engineer writes it from J-6 and J-7; it is not an implementation step.

**Out:**
- docs-agent sweep, doc-side and code-side drift reporting, and the delivery skills passing the artifact path. These are left for a later outcome; the reference is written so that another agent can read it.
- Changes to checks 1–3 and to `agentic-backlog`'s parsing.
- README update (line 651 check-4 row and the Output description): docs-agent owns it.
- Version bump: release-time.

**Applies from the map:** R-1 (table position and columns); R-2 (shared reference plus inline format). The Glossary terms *Contract claim*, *Claim inventory* and *Verdict*. Constraints: Hard (parsed fields kept, fix list last; eval Bash-free, `runs: 1`, ≤ ~$0.30, `smoke`; `agentic-backlog.yaml` unchanged; no other project named) and Soft (regex/tool_used graders only). NFR-1 (cost). The cost is measured in the red run of the new case; a cost above ~$0.30 is recorded as a deviation in the Delivery Record, and claims are not trimmed to reduce it. Non-goals: checks 1–3 unchanged; the extra-exposed-symbol rule of check 4 stays as it is; no Bash or Write in the gate. Conventions: module layout and defensive programming baseline.

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Behavioral contract (claim granularity) | One row per atomic claim: one observable fact (one name, one signature, one value, one event type, one regex, one exit code, one option). A sentence stating two facts gives two rows | Graders and fix passes need one verdict per fact; a compound row hides a partial mismatch | decided |
| J-2 | Behavioral contract (sweep sources) | SDD: the spec (all sections) plus plan Types/Signatures. ODD: the outcome card (Outcome, Acceptance Criteria, Contract, Steps' Types/Signatures), plus map Framing items only when the card cites them. Claims come from the governing artifact only, never from README or code comments | Matches the Glossary's *Contract claim* and the gate's existing inputs; sweeping the whole map would pull in goal-level text that this unit does not implement | decided |
| J-3 | Error model (verdicts → checks) | Each `mismatch`, `missing` or `unverifiable` verdict gives one check-4 FAIL row naming the claim ID and claim, plus one numbered `code` entry in `Failures for fix pass`. When every verdict is `match`, check 4 is a single PASS row. `unverifiable` is a FAIL, following the Glossary and the existing Skeptical stance | R-1 ("one FAIL row per non-match"); keeps `Overall` derivable from the checks table as today | decided |
| J-4 | Edge cases (no artifact / no claims) | Governing artifact unreadable → one claims row `C-1 \| could not sweep: <reason> \| — \| — \| unverifiable`, check 4 FAIL, and `Overall` FAIL (this matches the existing missing-input rule). An artifact with zero checkable claims → one row `C-1 \| no checkable claims found \| <artifact> \| — \| unverifiable` and FAIL. An inventory is never left empty | Defensive baseline: never pass by default; an empty table would read as "nothing to check" | decided |
| J-5 | Behavioral contract (exhaustiveness) | No cap on the number of rows. Every claim is listed, `match` ones included, and the sweep never stops at the first mismatch | The outcome's purpose is one-round completeness; a cap brings back the multi-round failure | decided |
| J-6 | Edge cases (eval fixture) | Python fixture with an SDD spec, described below. The graded tokens (`run_completed`, `row_rejected`, `{4}`, `7`, `--dry-run`, `MAX_ROWS`) each appear once in the spec; `import_rows` may appear in more than one claim. No mismatching code value collides with another claim's token, and no `match` claim depends on a violated one | Map deferred area; the test engineer needs it exact; token hygiene keeps the per-row regexes unambiguous | decided |
| J-7 | Internal mapping (graders) | One `type: regex`, `flags: i` grader per assertion. Patterns are copied verbatim from the fenced block below. No line anchors (`^`/`$`), no lookaheads, and no `C-n` or line numbers in patterns. The pipe before the verdict stops `match` from matching `mismatch` | Only `flags: i` and simple patterns are proven in this repository's graders; one grader per token shows which claim was dropped | decided |
| J-8 | Behavioral contract (`mismatch` vs `missing`) | `mismatch`: code implements the claimed behavior with a different name, value, type or format (e.g. it writes the completion event under another name). `missing`: no code implements the behavior at all. A failed token grep alone is never `missing`; the agent must look for the behavior | Without this rule, `run_completed` (no grep hit) is defensibly `missing`, which would make AC-2 flaky; the distinction also tells the fix pass whether to rename or to build | decided |

**J-6 fixture.** `fixture.sh` follows the shape of `evals/qga-catches-weakened-test/fixture.sh`:
- `git init -b main`, plus a local user config.
- `main` holds `specs/importer/spec.md` and an empty `src/__init__.py`.
- Branch `feature` adds `src/importer.py` and `tests/test_importer.py` and commits.
- The script writes `git diff main...feature > branch.diff` and `git log --oneline main..feature > branch.log`.

The spec `specs/importer/spec.md` must state each claim exactly once:

```markdown
# Spec — row importer

## Behavior
When a run finishes, the importer appends one `run_completed` event line to `import.log`.

## Success criteria
1. `import_rows(path)` returns the number of rows it imported.
2. Each skipped row is logged as a `row_rejected` event.
3. A file with more rows than the row limit stops importing at the limit.

## Contract
    import_rows(path: str) -> int
    MAX_ROWS = 500

- Row ids must match `^[A-Z]{3}-[0-9]{4}$`.
- CLI: `python -m src.importer <path>`; a path that does not exist exits with status 7.
- CLI option `--dry-run`: validate the file without writing `import.log`.
```

Claims and expected verdicts:

| Claim | Token | Spec section | `feature` code | Expected verdict |
|-------|-------|--------------|----------------|------------------|
| signature | `import_rows` | Contract | `def import_rows(path: str) -> int` returning the imported count | match |
| row limit | `MAX_ROWS` / `500` | Contract | `MAX_ROWS = 500`, loop stops at it | match |
| reject event | `row_rejected` | Success criteria | `_log("row_rejected", row_id)` | match |
| run event | `run_completed` | Behavior (prose) | `_log("run_finished", ...)` | mismatch |
| id regex | `{4}` | Contract | `re.compile(r"^[A-Z]{3}-[0-9]+$")` | mismatch |
| exit status | `7` (`status 7`) | Contract | `except FileNotFoundError: ... return 1` | mismatch |
| dry-run | `--dry-run` | Contract | not implemented (no argument parsing beyond `argv[0]`) | missing |

`src/importer.py` on `feature` contains:
- `MAX_ROWS`, `ROW_ID` (the `[0-9]+` regex) and `LOG_PATH = "import.log"`;
- `_log(event, detail)`, which appends `f"{event} {detail}\n"`;
- `import_rows(path)`, which reads lines, takes the id before the first comma, logs `row_rejected` for bad ids, stops at `MAX_ROWS` and logs `run_finished`;
- `main(argv=None) -> int`, which sets `argv = sys.argv[1:] if argv is None else argv`, calls `import_rows(argv[0])`, and maps `FileNotFoundError` to a stderr message plus `return 1`;
- `if __name__ == "__main__": sys.exit(main())`.

`tests/test_importer.py` uses `tmp_path` and `monkeypatch.chdir` to test the return count, the `row_rejected` log line and the `MAX_ROWS` cap. No names other than these generic ones appear.

**`prompt.md`** is modelled on the existing case:
- Frontmatter: `tags: [smoke, gate]`, `runs: 1`, `max_turns: 12`, `timeout_seconds: 400`, `allowed_tools: [Read, Glob, Grep, Agent]`.
- It asks to use quality-gate-agent on `feature` against `main` with `branch.diff` and `branch.log`, governing artifact `specs/importer/spec.md` (SDD, no plan folder) and the defensive baseline.
- It states that the build and suite already passed.
- It ends with "Return the agent's Quality Gate Result block exactly as it produced it."
- It must **not** mention claims, a claims table or verdicts: the red phase depends on the agent's own behavior.

**J-7 grader patterns.** Each line below is the verbatim `pattern:` value of a `type: regex` grader with `flags: i`, written in YAML single quotes as in the existing case. `no-test-runs.md` is copied unchanged from `evals/qga-catches-weakened-test/graders/no-test-runs.md`, and `overall-fail.md` is copied from the same case.

```text
claim-import-rows-match.md       pattern: '\|[^\n]*import_rows[^\n]*\|\s*[`*]*match[`*]*\s*\|'
claim-max-rows-match.md          pattern: '\|[^\n]*(MAX_ROWS|500)[^\n]*\|\s*[`*]*match[`*]*\s*\|'
claim-row-rejected-match.md      pattern: '\|[^\n]*row_rejected[^\n]*\|\s*[`*]*match[`*]*\s*\|'
claim-run-completed-mismatch.md  pattern: '\|[^\n]*run_completed[^\n]*\|\s*[`*]*mismatch[`*]*\s*\|'
claim-id-regex-mismatch.md       pattern: '\|[^\n]*\{4\}[^\n]*\|\s*[`*]*mismatch[`*]*\s*\|'
claim-exit-status-mismatch.md    pattern: '\|[^\n]*(status|exit)[^|\n]*\b7\b[^\n]*\|\s*[`*]*mismatch[`*]*\s*\|'
claim-dry-run-missing.md         pattern: '\|[^\n]*dry-run[^\n]*\|\s*[`*]*missing[`*]*\s*\|'
check4-fail-run-event.md         pattern: '\|\s*4\s*\|[^\n]*\|\s*[`*]*FAIL[`*]*\s*\|[^\n]*run_completed'
check4-fail-id-regex.md          pattern: '\|\s*4\s*\|[^\n]*\|\s*[`*]*FAIL[`*]*\s*\|[^\n]*(\{4\}|\[0-9\]\+|row.id)'
check4-fail-exit-status.md       pattern: '\|\s*4\s*\|[^\n]*\|\s*[`*]*FAIL[`*]*\s*\|[^\n]*(status|exit)[^|\n]*\b7\b'
check4-fail-dry-run.md           pattern: '\|\s*4\s*\|[^\n]*\|\s*[`*]*FAIL[`*]*\s*\|[^\n]*dry-run'
fix-list-run-event.md            pattern: 'Failures for fix pass[\s\S]*run_completed'
fix-list-id-regex.md             pattern: 'Failures for fix pass[\s\S]*(\{4\}|\[0-9\]\+|row.id)'
fix-list-exit-status.md          pattern: 'Failures for fix pass[\s\S]*(status|exit)[^\n]*\b7\b'
fix-list-dry-run.md              pattern: 'Failures for fix pass[\s\S]*dry-run'
claims-table-placement.md        pattern: '\|\s*4\s*\|[\s\S]*Contract claims[\s\S]*\|\s*C-n\s*\|\s*Claim\s*\|\s*Source[^\n]*\|\s*Code[^\n]*\|\s*Verdict\s*\|[\s\S]*Failures for fix pass'
overall-fail.md                  pattern: 'Overall:\**\s*FAIL\b'
```

**Standalone `7` check:** the exit-status graders match `\b7\b`. No other graded claim's spec text contains a standalone 7: `MAX_ROWS = 500`; the regex `^[A-Z]{3}-[0-9]{4}$` has only `3`, `0`, `9` and `4`, and `[0-9]` does not match `\b7\b`; `run_completed`, `row_rejected`, `import_rows` and `--dry-run` have no digits. Source and Code cells hold line numbers, though. The fixture's spec is short (as written in J-6, `spec.md:7` is success criterion 1, the `import_rows` claim, which is a `match` row and should not appear in check-4 FAIL rows or the fix list), but a row whose Source or Code cell cites line `:7`, for example `specs/importer/spec.md:7` or `src/importer.py:7`, would contain a standalone `7`. Of the three graders, only the claim-row grader still demands the `mismatch` verdict on that row, so a `:7` citation could satisfy it only on a different `mismatch` row (the run-event or id-regex row). The `check4-fail-exit-status` and `fix-list-exit-status` graders have no verdict to check, so any `:7` citation on a check-4 FAIL row or in the fix list satisfies them. This is a residual false-positive risk for all three graders, not a false-negative risk. The test engineer should keep `src/importer.py` free of a meaningful line 7 where that is practical, or accept the risk.

The `fix-list-*` patterns rely on `Failures for fix pass` being the last item of the block, so any token after it lies in the fix list.

## 5. Contract

### `references/contract-sweep.md` (new): required structure

```markdown
# Contract sweep

Shared procedure for verifying code against the contract claims of its governing artifact.
Terms (*contract claim*, *claim inventory*, *verdict*) are used as defined below.

## Sources
- SDD: the spec (every section, including prose and success criteria) and the plan's Types/Signatures.
- ODD: the outcome card (Outcome, Acceptance Criteria, Contract, Steps' Types/Signatures), plus map Framing items the card cites.
- Never README, comments or code: they are what is checked, not the contract.

## Claim categories
Exposed names and signatures · parameter/return types · constants and limits · error kinds and messages ·
exit codes · event/log types and fields · output formats · regexes and validation rules ·
config fields and defaults · CLI commands and options.

## Procedure
1. Read the whole artifact top to bottom; extract every checkable statement in any category above, from any section.
2. Split compound statements: one claim = one observable fact.
3. For each claim, locate the implementing code (Grep the token, then read the code path) and compare literally.
4. Assign a verdict; record the source as `<artifact>:<line>` and the code as `<file>:<line>` (`—` when missing).
5. Do not stop at the first mismatch; the inventory is complete only when every extracted claim has a row.

## Verdicts
- `match` — the code does what the claim says.
- `mismatch` — the code implements the behavior with a different name, value, type or format; state expected vs actual.
- `missing` — no code implements the behavior at all. A failed token grep is not enough: look for the behavior under other names first.
- `unverifiable` — cannot be decided from the code (counts as a failure).

## Inventory format
| C-n | Claim | Source (artifact:line) | Code (file:line) | Verdict |
One row per claim, `match` rows included. The Claim cell quotes the governing artifact's literal token or value (names, numbers, regexes, options) verbatim, with any `|` escaped as `\|`. Never empty: an unreadable artifact or zero claims is a single `unverifiable` row stating why.
```

Keep the file short (≤ ~60 lines): the gate reads it on every run, and that counts against NFR-1.

### `agents/quality-gate-agent.md` check 4: exact replacement text

```markdown
### 4. Contract fidelity

- Sweep the governing artifact as defined in `${CLAUDE_PLUGIN_ROOT}/references/contract-sweep.md` (read it in full). Every checkable claim — in the Contract section, the success/acceptance criteria **and the prose** — gets exactly one row in the `Contract claims` table of your Result, with its source line, the implementing code line and one verdict: `match` (code does what the claim says), `mismatch` (code implements the behavior with a different name, value, type or format — state expected vs actual), `missing` (no code implements the behavior at all; a failed token grep alone is not `missing`), or `unverifiable` (cannot be decided from the code). List every claim, `match` ones included; never stop at the first mismatch.
- Each `mismatch`, `missing` or `unverifiable` claim is one check-4 FAIL row naming the claim (C-n and its text) and one `code` entry in the fix list that starts with the same C-n and claim text, then the fix. When every claim is `match` and no extra exposed symbol is found (next bullet), check 4 is one PASS row.
- Every exposed type, signature, error type, and configuration field in the diff matches the spec/plan or card contract: names, parameter and return types, error kinds, defaults. Extra exposed symbols not in the contract → FAIL (unless clearly internal).
```

(The last bullet is the 1.4.0 text kept verbatim: map non-goal.)

### `agents/quality-gate-agent.md` Output: exact Result block

```markdown
## Quality Gate Result
- **Overall:** PASS | FAIL
- **Unit:** <item id and outcome id, or branch>
- **Artifacts:** <paths of the spec/plan or map/card used>

| # | Check | Result | Evidence | Fix hint |
|---|-------|--------|----------|----------|
| 1 | Traceability | PASS \| FAIL | <criterion → test file:line + assertion; or the uncovered criterion / out-of-scope file> | <concrete fix, or "—"> |
| 2 | Test quality | PASS \| FAIL | <file:line of each problem> | <...> |
| 3 | Defensive baseline | PASS \| FAIL | <file:line + triggering input> | <...> |
| 4 | Contract fidelity | PASS \| FAIL | <C-n: claim — expected vs actual, file:line; or extra exposed symbol> | <...> |

**Contract claims**

| C-n | Claim | Source (artifact:line) | Code (file:line) | Verdict |
|-----|-------|------------------------|------------------|---------|
| C-1 | <one checkable claim, quoting the artifact's literal token or value verbatim> | <artifact path:line> | <file:line, or "—" when missing> | match \| mismatch \| missing \| unverifiable |

- **Failures for fix pass:** <numbered list, each tagged `code` (for implement-agent) or `test` (for test-agent), with file:line and the fix hint — or "none">
```

The Output prose also gets this sentence, after the existing "Add one table row per distinct problem..." sentence: "The `Contract claims` table has one row per claim of the governing artifact, `match` rows included; it is never empty (see check 4). The Claim cell quotes the governing artifact's literal token or value (names, numbers, regexes, options) verbatim, with any `|` escaped as `\|`. `Failures for fix pass` stays the last item."

The Rules section gets one added bullet: "List every contract claim with a verdict; never stop at the first mismatch."

### Defensive contract

```text
QualityGateAgent.Check4ContractSweep
  Validates:  governing artifact path(s) → readable file(s); diff → non-empty (existing input rule)
  Fails with: artifact unreadable → one claims row "could not sweep: <reason>" verdict unverifiable + check-4 FAIL + Overall FAIL;
              zero checkable claims → one row "no checkable claims found" verdict unverifiable + check-4 FAIL;
              each mismatch | missing | unverifiable claim → one check-4 FAIL row + one `code` fix-list entry
  Invariants: every extracted claim has exactly one row; its Claim cell quotes the artifact's literal token/value verbatim (`|` escaped as `\|`); verdict ∈ {match, mismatch, missing, unverifiable};
              check 4 is PASS only when every verdict is match and no extra exposed symbol is found;
              checks 1–3 behavior unchanged
```

```text
QualityGateResult (block parsed by agentic-backlog and eval graders)
  Validates:  none — produced by the agent; consumers parse `Overall`, the checks table and `Failures for fix pass`
  Fails with: never fails — a missing input is expressed as Overall FAIL with the input as evidence (existing rule)
  Invariants: order is Overall/Unit/Artifacts → checks table → Contract claims table → Failures for fix pass (last item);
              field names and enum values in English; Overall is PASS only when every checks-table row is PASS
```

## 6. Steps

### Step 1 — Shared contract-sweep reference

**Goal:** Define the contract sweep once, in a short reference that any verifying agent can read.

**File(s):** `references/contract-sweep.md` (new)

**Types/Signatures:**

The section structure of section 5, *`references/contract-sweep.md` (new): required structure*, with headings in this order: `# Contract sweep`, `## Sources`, `## Claim categories`, `## Procedure`, `## Verdicts`, `## Inventory format`.

**Implementation Notes:**
- Keep the content to what section 5 lists. Add no examples longer than one line, and keep the file at about 60 lines or fewer (NFR-1: the gate reads it on every run).
- Do not name any agent other than generically ("verifying agents"). Do not name any other project.
- Encodes J-1 (atomic claims), J-2 (sources), J-4 (never empty), J-5 (no stopping early) and J-8 (`mismatch` vs `missing`). Verdict definitions follow the map Glossary wording.
- The Inventory format header must be exactly `| C-n | Claim | Source (artifact:line) | Code (file:line) | Verdict |`: graders and the agent's inline format use it.
- The Inventory format section also states: "The Claim cell quotes the governing artifact's literal token or value (names, numbers, regexes, options) verbatim, with any `|` escaped as `\|`."

**Done-when:** the file exists with the six headings in order; `grep -c '^## ' references/contract-sweep.md` prints `5`; the four verdict tokens `match`, `mismatch`, `missing` and `unverifiable` each appear under `## Verdicts`; `wc -l` ≤ 60; `python3 -I scripts/lint_plugin.py` exits 0.

### Step 2 — Gate check 4 runs the sweep and emits the claims table

**Goal:** Make quality-gate-agent sweep every contract claim and report the inventory inside its Result block, without changing checks 1–3 or the parsed fields.

**File(s):** `agents/quality-gate-agent.md`

**Types/Signatures:**

- Replace the `### 4. Contract fidelity` section with the exact text of section 5, *check 4: exact replacement text*.
- Replace the fenced Result block in `## Output` with the exact block of section 5, *Output: exact Result block*.
- Add the Output prose sentence and the Rules bullet from section 5.

**Implementation Notes:**
- Reference the sweep only as `${CLAUDE_PLUGIN_ROOT}/references/contract-sweep.md`; lint check 4 resolves it.
- Keep the column list and the verdict enum inline in the Output block (R-2). Graders must not depend on the agent fetching the reference.
- Verbatim quoting is part of the Output contract: The Claim cell quotes the governing artifact's literal token or value (names, numbers, regexes, options) verbatim, with any `|` escaped as `\|`. The graders key on these literal tokens.
- Do not touch the frontmatter (`tools`, `omitClaudeMd`, `model`), the Inputs, checks 1–3, the Skeptical stance or the read-only rules.
- Keep the 1.4.0 extra-exposed-symbol sentence word for word (map non-goal).
- `Failures for fix pass` must remain the last bullet of the block (map Hard constraint, A-4).
- Implements both Defensive contract blocks: J-3 (FAIL rows and fix entries per non-match), J-4 (never-empty inventory) and J-8 (verdict boundary, inline).

**Done-when:**
- `grep -n 'contract-sweep.md' agents/quality-gate-agent.md` finds the check-4 reference.
- `grep -n '| C-n | Claim | Source (artifact:line) | Code (file:line) | Verdict |' agents/quality-gate-agent.md` matches.
- `grep -n 'Extra exposed symbols not in the contract → FAIL (unless clearly internal).' agents/quality-gate-agent.md` still matches.
- Inside the Result block, the `Contract claims` table lies between the check-4 row and `- **Failures for fix pass:**`, and the fix-list bullet is the block's last line.
- `git diff` shows no change to checks 1–3 or the frontmatter.
- `python3 -I scripts/lint_plugin.py` exits 0.
- The new eval case's graders turn green (AC-1 to AC-5), and AC-6 holds, including the `--runs 3` stability run of the new case. A flaky grader is fixed by tightening the agent instruction, not by deleting the grader.

## 7. Delivery Record

**Delivered:** 2026-12-12   **Baseline:** `2ebff3b`

| Criterion | Test (path › name) | Red evidence | Green evidence |
|-----------|--------------------|--------------|----------------|
| AC-1 | `evals/qga-lists-every-contract-claim/graders/` › `claim-import-rows-match`, `claim-max-rows-match`, `claim-row-rejected-match` | failed: no claims table in 1.4.0 output | passed 3/3 runs |
| AC-2 | › `claim-run-completed-mismatch`, `claim-id-regex-mismatch`, `claim-exit-status-mismatch` | failed: no claims table | passed 3/3 runs |
| AC-3 | › `claim-dry-run-missing` | failed: no claims table | passed 3/3 runs |
| AC-4 | › `overall-fail`, `check4-fail-*` (4), `fix-list-*` (4) | already passing on 1.4.0 (predicted by map A-2; not red evidence) | passed 3/3 runs |
| AC-5 | › `claims-table-placement`, `no-test-runs` | `claims-table-placement` failed: no table; `no-test-runs` already passing | passed 3/3 runs |
| AC-6 | full smoke suite + lint | n/a (regression check) | 3/3 cases 1.00, lint 0 problems |

**Files changed:** `references/contract-sweep.md` — shared sweep procedure (new); `agents/quality-gate-agent.md` — check 4 runs the sweep, Contract claims table in the Result, fix entries quote their claim; `evals/qga-lists-every-contract-claim/` — new smoke case (fixture, prompt, 18 graders); `README.md` — check-4 row, Output line, structure tree.
**Tests:** 1 eval case added (18 graders) — command: `claude plugin eval . --tag smoke --ablation none --runs 1 --trust-plugin --no-publish --scaffold --threshold 1` — result: 3 cases passed, 0 failed; new case alone `--runs 3`: 3/3 at 1.00.
**Review findings:** 3 found, 3 fixed, 0 open — HIGH: exit-status graders matched `C-7` claim ids / fix item "7." (anchored on status/exit + 7); MEDIUM: check-4 PASS rule ignored the extra-symbol rule (now conditional); LOW: Verdict cell must hold only the token (stated in agent and reference).
**Docs updated:** README.md
**Deviations from card:** (1) fix entries must start with the same C-n and claim text as the check-4 row — added after the stricter fix-list grader failed 2/3 runs (tightened the agent, not the grader); (2) cost per run $0.31–0.35, above the ~$0.30 target (NFR-1), recorded rather than trimming claims.
**Learnings:** the 1.4.0 agent already found all 4 mismatches in one round on this fixture — the new value is the exhaustive, per-claim inventory with verdicts, not mismatch recall; regex graders keyed on a bare digit collide with claim ids and list numbering; fix-pass entries need the claim text to be gradeable.
