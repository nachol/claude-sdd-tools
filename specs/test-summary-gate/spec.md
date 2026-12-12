# Spec — Test summary gate (`commands.test_summary`)

## 1. Problem Statement

Some test runners exit 0 even when tests fail; a test project's Godot suite does. The `agentic-backlog` quality gate step 2 fails only on a non-zero exit, plus the "Nothing ran" heuristics, which catch zero executed tests and nothing else. So the gate passes a red suite, opens a PR for it and, with `--auto-merge`, can merge it. The people affected are users of the loop whose runner's exit status does not reflect test failures. This is needed now because it silently defeats the gate, the one control the loop relies on. Release 1.4.1 is the planned home for it.

The fix: an optional per-project key, `commands.test_summary`, holds a Python regular expression with named groups `passed` and `failed` (and optionally `skipped`). When the key is set, a deterministic helper applies it to the captured output of the test command. The rules are fail-closed: any failure count above 0 fails, and output the pattern does not match fails. A non-zero exit still fails whatever the summary says.

### 1.1 Constraints

- **Hard:**
  - The repository's root `agentic-backlog.yaml` MUST NOT change; only humans change the loop's gate config.
  - The new key MUST NOT be able to loosen the gate: a non-zero exit always fails, unknown output always fails, and a broken helper never passes a unit.
  - Smoke eval cases use no Bash and no Write/Edit.
  - `scripts/lint_plugin.py` changes are additive: no existing check changes, and none is removed.
  - The helper is standard library only, Python ≥ 3.8. That Python requirement already exists for the loop (P141-events).
  - All repository content is in English, and no other project is named.
- **Soft:**
  - The key lives under `commands` (from input). It is not a command; `commands.allow_narrowing` is the precedent for a non-command key there.

### 1.2 Success Criteria

| # | Criterion | Metric | Verification Method |
|---|-----------|--------|---------------------|
| SC-1 | The lint enforces the docs contract: `test_summary` appears in `skills/agentic-backlog/SKILL.md`, `templates/agentic-backlog.yaml` and `README.md`, and the skill contains every fixed reason string of §3.3 | `python3 -I scripts/lint_plugin.py` reports `test-summary contract:` problems before the change and 0 problems after it | Test: lint red run before, green run after, both recorded in `red-green.md` |
| SC-2 | An agent applying the skill's gate-step-2 rules by hand reports scenario A as FAIL with `test summary: 2 failed` and scenario B as FAIL with `test summary: no match` | Smoke eval `gate-reads-test-summary`, 2 regex graders (each requires, on one row and in order, the scenario, `FAIL`, then the reason; no `PASS` on that row): both fail on the unmodified skill (real run), and both pass on 3/3 runs after the change. The red run counts only if its trace shows a successful Read of the plugin's `skills/agentic-backlog/SKILL.md` | Test: eval red run (recorded, including the Read evidence and what the model did) plus 3 green runs |
| SC-3 | No regression | Lint 0 problems; full smoke suite passes (`--threshold 1`) | Test: gate step 2 |
| SC-4 | The skill states the config-error stop at tick start, the exclusion of `test_summary` from the masking and narrowing checks, the capture-to-file rule, the order (infra, then exit, then summary) and the failure classes | Check 10 finds each statement's anchor token in the skill (§8.1 "SC-4 anchors"); an inspection table in `red-green.md` quotes each statement with its line | Lint plus inspection |
| SC-5 | The helper implements rules a–f and `validate` exactly | Lint check 10 runs one self-test per rule and per config error through `subprocess`, asserting exit code and stdout/stderr text; a weakened helper is caught | Test: self-tests on every lint run, plus a mutant demo recorded in `red-green.md` |

### 1.3 Glossary

| Term | Definition |
|------|-----------|
| Summary pattern | The value of `commands.test_summary`: a Python `re` pattern |
| Summary match | One non-overlapping match of the summary pattern found by `re.finditer` with `re.MULTILINE` over the normalized test log |
| Normalized test log | The captured combined stdout and stderr of the test command, decoded as UTF-8 with replacement, with ANSI CSI sequences and `\r` removed |
| Helper | `scripts/agentic_test_summary.py` |
| Helper failure | Any helper result that is not one of the defined outcomes in §3.3 (for example an uncaught exception, a missing file, or a timeout) |

## 2. Chosen Solution

A stdlib Python helper, `scripts/agentic_test_summary.py`, with two subcommands:
- `validate` checks the pattern at tick start;
- `check` applies rules a–f to a captured log and the test command's exit code, and prints exactly one verdict line.

The pattern always arrives on stdin through a quoted heredoc, never through argv or a YAML double-quoted string.

The `agentic-backlog` skill changes as follows:
- it documents the key;
- it runs `validate` at tick start;
- it captures the test command's output to a file at gate step 2.4 and runs `check`;
- it states rules a–f in prose (for readers and for the eval, which cannot run the helper).

Lint check 10 self-tests the helper and checks that the docs carry the key and the fixed strings. One smoke eval checks that the prose rules are applied correctly.

### 2.1 Why This Solution

- **Deterministic.** A regex applied by the model is not deterministic: it can miscount, or loosen the gate. A helper is deterministic and can be tested by the lint at no cost per gate run.
- **Proven pattern.** It follows the P141-events pattern (helper plus lint self-tests), which is already proven in this repository.
- **Fail-closed by construction.** PASS requires exit 0 *and* the exact pass line. Everything else is a fail or a helper failure.

### 2.2 Key Design Decisions

| # | Decision | Choice | Rationale | Source |
|---|----------|--------|-----------|--------|
| 1 | Method | SDD | Closed spec in the input; extends the versioned config format; verifier-integrity control | advisor-reviewed (loop D-1) |
| 2 | Who applies the regex | A helper script, not the model or an inline one-liner | Determinism; lint self-tests | advisor-reviewed (D-3) |
| 3 | Regex dialect | Python `re`, `re.MULTILINE`, named groups `(?P<name>…)` | The helper is Python; one dialect | advisor-reviewed (D-3) |
| 4 | Several matches | Every match is evaluated; counts are summed | Cargo prints one summary per test binary, so last-match would pass an earlier red target. Summing cannot change the verdict (Σfailed > 0 ⇔ some match has failed > 0) | advisor-reviewed (D-2, D-3) |
| 5 | Non-zero exit | Always FAIL; the summary never rescues it | "Regardless of the exit code" means the summary can only add failures | advisor-reviewed (D-2) |
| 6 | Missing counts | `passed` and `failed` MUST participate in every match; `skipped` is optional and counts as 0 when absent | Fail-closed; the item says skipped is optional | advisor-reviewed (D-3, D-4) |
| 7 | Pattern transport | stdin through a quoted heredoc; the template example in single quotes | `"\d"` is an invalid escape in a YAML double-quoted scalar; argv quoting risks | advisor-reviewed (D-3) |
| 8 | Bad pattern | Config error: `validate` at tick start, so the tick ends `STOPPED` | Same as a masked gate command; no unit should run | advisor-reviewed (D-3) |
| 9 | Helper failure | Never passes; classified `infra` | No fix pass can repair it | advisor-reviewed (D-3) |
| 10 | Summary FAIL class | `code-test`; the fix pass gets the log tail | A red suite is a deliverable problem | advisor-reviewed (D-4) |
| 11 | Normalization | Strip ANSI CSI and `\r`; decode UTF-8 with replacement | Colour codes and CRLF otherwise fail closed on every unit | advisor-reviewed (D-3, D-4) |
| 12 | "Nothing ran" | When the key is set, rule e replaces the heuristics; unset → heuristics unchanged | One source of truth per configuration | advisor-reviewed (D-3) |
| 13 | Eval mechanism | The prompt has the model Read `${CLAUDE_PLUGIN_ROOT}/skills/agentic-backlog/SKILL.md` (Project config, Quality gate step 2); no skill invocation, no tick | Invoking the skill would start a tick, which needs Bash; precedent: `qga-catches-weakened-test` reads plugin files via `${CLAUDE_PLUGIN_ROOT}` | advisor-reviewed (D-4) |

### 2.3 Decision Validation Table

| Assumption | Evidence / Source | How to falsify | Impact if wrong |
|------------|-------------------|----------------|-----------------|
| The test project's runner prints both counts on every run | Unknown | The human reports the summary format | The key fails closed on green runs; the pattern needs optional groups, which are not supported. See Appendix B Q-1 |
| An unmodified skill never prints the `test summary:` reason strings | `grep -c "test summary" skills/agentic-backlog/SKILL.md` = 0 | Red eval run | Grader rewrite (as with P141-events E-1) |
| A model applies rules a–f correctly by hand on two small logs | Logs ≤ 6 lines each | Green 3/3 | Flaky eval |
| A pattern containing `\`, `$` and backticks survives the quoted heredoc | Event-helper precedent | Helper self-test T-heredoc | Spurious config errors |
| Summing never flips a verdict | Σfailed > 0 ⇔ ∃ match with failed > 0; Σ(passed+failed) = 0 ⇔ every match is 0/0 | — | — |

## 3. Public API Contract

### 3.1 Module Structure

```
scripts/agentic_test_summary.py      # NEW — helper: validate / check (stdlib, Python ≥ 3.8, mode 755)
scripts/lint_plugin.py               # MODIFIED (additive) — check 10 `test-summary contract:`
skills/agentic-backlog/SKILL.md      # MODIFIED — config table row, tick-start step 3 validate, gate step 2 rules
templates/agentic-backlog.yaml       # MODIFIED — commented example under commands (single-quoted)
README.md                            # MODIFIED — config table row, Requirements note, lint check list
CLAUDE.md                            # MODIFIED — lint bullet lists the test-summary contract (check 10)
evals/gate-reads-test-summary/       # NEW — smoke case (prompt.md, case.yaml, fixture.sh, graders/)
specs/test-summary-gate/red-green.md # NEW — red/green evidence
```

### 3.2 Types and Enums

```python
# scripts/agentic_test_summary.py
REQUIRED_GROUPS = ("passed", "failed")        # every match MUST have both participating
OPTIONAL_GROUPS = ("skipped",)                # absent or non-participating → 0
ANSI_CSI = r"\x1b\[[0-9;?]*[ -/]*[@-~]"       # removed before matching, together with "\r"
COUNT = r"[0-9]+"                             # a count is ASCII digits only (fullmatch)

EXIT_PASS, EXIT_FAIL, EXIT_USAGE, EXIT_CONFIG, EXIT_IO = 0, 1, 2, 3, 4
```

### 3.3 Error Model

Every outcome of the helper is in this table. **Fixed strings** (the lint check takes them from one list, used both for the helper's expected output and for the check of the skill text):

| Outcome | Exit | Stream | Exact text |
|---|---|---|---|
| Valid pattern (`validate`) | 0 | stdout | `test summary: pattern ok` |
| Pass (`check`) | 0 | stdout | `test summary: <P> passed, 0 failed, <S> skipped (<k> matches)` |
| Rule a | 1 | stdout | `test summary: exit status <n>` |
| Rule b | 1 | stdout | `test summary: no match` |
| Rule c | 1 | stdout | `test summary: bad count <group>=<value>` (`<value>` is `None` for a non-participating group; otherwise `repr()` of the captured text truncated to 40 characters, so the line never contains a newline) |
| Rule d | 1 | stdout | `test summary: <F> failed` |
| Rule e | 1 | stdout | `test summary: nothing ran` |
| Usage error | 2 | stderr | argparse message |
| Config error | 3 | stdout | `config: invalid commands.test_summary (<reason>)`, where `<reason>` ∈ {`does not compile: <re.error message>`, `missing group passed`, `missing group failed`, `empty pattern`, `contains a newline`} |
| I/O error | 4 | stderr | `io error: <message>` |

**Caller contract (the loop):**
- PASS means exit 0 **and** stdout is exactly one line starting with `test summary: ` and containing ` passed, 0 failed, `.
- A gate FAIL means exit 1 **and** one stdout line starting with `test summary: `.
- The loop wraps every helper call in `timeout 120` (a pathological regex can backtrack without end); exit 124 is a helper failure.
- Anything else is a **helper failure**: it never passes, and it is classified `infra`. That includes exit 2, 3 or 4 from `check`, any other exit (such as an uncaught exception, which exits 1 with no `test summary:` line), a timeout, or a missing interpreter.
- At tick start, `validate` exit 0 with `test summary: pattern ok` means valid, and exit 3 ends the tick `STOPPED` with the printed config-error line as stop reason. Any other result ends the tick `STOPPED` with stop reason `config: commands.test_summary could not be validated (<exit or error>)`.

### 3.4 Primary API

```
python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_test_summary.py" validate <<'EOF'
<pattern exactly as in agentic-backlog.yaml>
EOF

python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_test_summary.py" check \
    --log <path to captured test output> --exit-code <test command exit status> <<'EOF'
<pattern>
EOF
```

- **Pattern on stdin.** Exactly one trailing `\n` is stripped; nothing else is altered. A pattern that is empty after the strip → config error `empty pattern`; a pattern that still contains `\n` → config error `contains a newline` (one pattern spans lines with the two characters `\n` inside the regex, not with a literal newline).
- **Copying the pattern.** The loop copies the pattern from the YAML value by hand into the heredoc. A single-quoted YAML scalar is copied without its quotes, and `''` becomes `'`; YAML escapes beyond that are not interpreted (known limit, documented in the template comment).
- **`check` first validates the pattern** (config errors as in `validate`, exit 3), then reads the log (I/O error, exit 4), then applies the rules in order (§4.1 C). The first rule that applies decides.
- **`--exit-code`** must be an integer (argparse `type=int`); otherwise usage error, exit 2.
- **Never writes files.**

### 3.5 Configuration

| Parameter | Type | Default | Valid Range | Description |
|-----------|------|---------|-------------|-------------|
| `commands.test_summary` | string (YAML; single-quoted recommended) | unset (summary rule off) | A Python `re` pattern that compiles and defines named groups `passed` and `failed`; `skipped` optional | When set, gate step 2 applies rules a–f to the test command's captured output. Applies also when the test command is auto-detected |

### 3.6 Configuration Validation Rules

| Check | Error |
|-------|-------|
| The pattern is empty | `config: invalid commands.test_summary (empty pattern)` → tick `STOPPED` |
| The pattern contains a literal newline | `config: invalid commands.test_summary (contains a newline)` → tick `STOPPED` |
| The pattern does not compile (`re.error`, or `OverflowError`/`RecursionError` raised by `re.compile`) | `config: invalid commands.test_summary (does not compile: <msg>)` → tick `STOPPED` |
| Group `passed` is not defined | `config: invalid commands.test_summary (missing group passed)` → tick `STOPPED` |
| Group `failed` is not defined | `config: invalid commands.test_summary (missing group failed)` → tick `STOPPED` |
| The masking and narrowing check | MUST skip `commands.test_summary`, because it is never run as a command (a regex may contain `\|`, `-k` or `&`) |

### 3.7 Configuration Logging Format

N/A — the loop has no configuration log line. The gate report (the item's report) records the `check` line verbatim under gate step 2.

## 4. Behavioral Contract

### 4.1 Core Flows

**A. Tick start (step 3, after the gate-command check).** If `commands.test_summary` is set in the config read from `origin/<default>`, run `validate` with the pattern on stdin, and act on the result per §3.3. The masking and narrowing check skips this key.

**B. Gate step 2.4, the test command, when the key is set.**
1. Run the test command alone, redirecting outside the whole wrapper: `bash -o pipefail -c "$TEST_CMD" > .agentic-backlog/gate/<item>-test.log 2>&1`, under the same locks as today. `mkdir -p .agentic-backlog/gate` comes first.
2. Classify infra first, as today (exit 75 from `flock`, `ENOSPC`, signals) → `infra`.
3. Run `timeout 120 python3 -I -B … check --log <that file> --exit-code <status>` with the pattern on stdin. Record its stdout line in the report.
4. Act on the result:
   - PASS per the caller contract → the test command passes. The "Nothing ran" heuristics are not applied, because rule e replaces them.
   - FAIL → gate step 2 fails, `code-test`. The fix pass receives the `check` line plus the last 50 lines of the captured log.
   - Helper failure → `infra`, with the cause recorded.
5. When the key is not set, step 2.4 is unchanged: exit status plus the "Nothing ran" heuristics.

**C. `check` rules, in order. The first rule that applies decides.**
- a. `--exit-code` ≠ 0 → FAIL `test summary: exit status <n>`.
- b. Normalize the log: decode it as UTF-8 with `errors="replace"`, then remove ANSI CSI sequences and `\r`. Find all matches with `re.finditer(pattern, text, re.MULTILINE)`. No match → FAIL `test summary: no match`.
- c. For each match, in order: `passed` and `failed` MUST have participated and MUST fullmatch `[0-9]+` with at most 18 digits. `skipped`, when the group exists and participated, MUST fullmatch `[0-9]+` with at most 18 digits; when it did not participate, it is 0. The first violation → FAIL `test summary: bad count <group>=<value>`.
- d. F = Σ failed. F > 0 → FAIL `test summary: <F> failed`.
- e. Σ passed + F = 0 → FAIL `test summary: nothing ran`.
- f. Otherwise PASS `test summary: <P> passed, 0 failed, <S> skipped (<k> matches)`.

The skill MUST state rules a–f in prose, in this order and with these strings, in gate step 2. It MUST also state the format requirement: the runner must print both counts on every run, so a runner that omits a zero count is unsupported. One pattern may span lines with explicit `\n`.

### 4.2 Edge Cases

| # | Scenario | Expected Behavior |
|---|----------|-------------------|
| EC-1 | The runner prints one summary per target (cargo) | All matches are summed; any red target fails |
| EC-2 | The runner dies after earlier green summary lines and still exits 0 | PASS. This is a known limitation, recorded in the skill and the README |
| EC-3 | Coloured output | ANSI CSI is stripped before matching |
| EC-4 | CRLF output | `\r` is removed, so `$` anchors work |
| EC-5 | Invalid UTF-8 bytes | Decoded with replacement; matching proceeds |
| EC-6 | The pattern contains `\`, `$` and backticks | Passed unchanged through the quoted heredoc |
| EC-7 | Exit 0, output green, the pattern does not match | FAIL `test summary: no match` (fail-closed) |
| EC-8 | Exit ≠ 0, summary says 0 failed | FAIL `test summary: exit status <n>` |
| EC-9 | The key is set but the test command is auto-detected | The rule applies |
| EC-10 | The log file is missing or unreadable | Exit 4, a helper failure, `infra` |
| EC-11 | Huge log | Read fully into memory. Accepted: test logs are bounded by the gate's own runtime |

### 4.3 Concurrency and Thread Safety

N/A — one helper call per gate run, in one process; the loop runs one unit per tick.

### 4.4 Shutdown and Lifecycle

N/A — a short-lived CLI.

## 5. Non-Functional Requirements

N/A — no NFRs are specified. The cost guard is one smoke case with `runs: 1`.

## 6. Internal Mapping

N/A — stdlib `re` only.

## 7. Explored and Discarded

- **The model applies the regex from the skill's prose:** discarded, because it is not deterministic and could loosen the gate.
- **An inline `python3 -c` one-liner in the skill:** discarded, because the lint cannot test it.
- **Last match only:** discarded, because it passes an earlier red target on multi-target runners.
- **The summary can rescue a non-zero exit:** discarded, because it would loosen the gate.
- **Built-in patterns per runner:** discarded as out of scope. The human writes the pattern for their runner.
- **Optional `passed`/`failed` groups (absent = 0):** discarded, because fail-closed is preferred. See Q-1.
- **Two separate eval cases:** discarded, because one case with two scenarios and two graders costs one run.

## 8. Implementation Notes

### 8.1 Critical Behaviors

- PASS requires exit 0 **and** the pass line. Never treat exit 0 alone as a pass, nor any exit 1 as a gate fail without the `test summary:` line.
- The lint MUST NOT import the helper. It runs the helper with `subprocess` and `sys.executable -I -B`, reusing check 9's `_run_helper`, in `tempfile.TemporaryDirectory()`. The fixed strings come from one list in `lint_plugin.py`.
- Check 10's self-tests (minimum set):
  - one per rule a–f;
  - `validate` ok;
  - each config error (empty, does not compile, missing passed, missing failed);
  - I/O error (missing log);
  - summing across two matches, where the first has `failed` 2 and the last is clean, so the expected outcome is `2 failed`;
  - `skipped` absent counts as 0;
  - ANSI and CRLF;
  - a pattern with `\`, `$` and backticks over stdin;
  - a pattern containing a literal newline (config error);
  - a `bad count` value with a newline and more than 40 characters (one output line, truncated).

  Each asserts the exit code and the exact text.
- **One list of fixed strings** in `lint_plugin.py` (`TEST_SUMMARY_REASONS`), written as templates with placeholders exactly as in §3.3 (`test summary: exit status <n>`, `test summary: no match`, `test summary: bad count <group>=<value>`, `test summary: <F> failed`, `test summary: nothing ran`, `test summary: <P> passed, 0 failed, <S> skipped (<k> matches)`, `test summary: pattern ok`, `config: invalid commands.test_summary (`). The skill-text check requires each template **verbatim** (placeholders included) in `skills/agentic-backlog/SKILL.md`. The helper self-tests derive their expected outputs from the same templates with concrete values; the `does not compile` self-test asserts only the prefix `config: invalid commands.test_summary (does not compile: ` (the `re.error` message varies by Python version).
- **SC-4 anchors** (check 10 requires each verbatim in the skill): `agentic_test_summary.py" validate` (tick-start validate), `skips \`commands.test_summary\`` (masking/narrowing exclusion), `.agentic-backlog/gate/<item>-test.log` (capture path), `infra first, then the exit status, then the summary` (order), `helper failure is \`infra\`` and `summary FAIL is \`code-test\`` (classes).
- Check 10 prefix: `test-summary contract:`. It is additive, called after check 9.
- The eval `gate-reads-test-summary`:
  - `fixture.sh` generates `scenario-a/` and `scenario-b/`, each with `agentic-backlog.yaml` (written with a quoted heredoc, the pattern single-quoted in YAML), `exit-code.txt` (`0`) and `output.log`. No file named `agentic-backlog.yaml` is committed under `evals/`.
  - Scenario A: two matching lines, the first with `failed` 2 and the last clean, so a last-match reading fails the grader.
  - Scenario B: a log that looks green (for example `All 12 tests passed`), which the pattern (for example `(?P<passed>[0-9]+) passed, (?P<failed>[0-9]+) failed`) does not match.
  - The prompt tells the model that Bash and the helper are unavailable and that it applies the rules by hand. It reads `${CLAUDE_PLUGIN_ROOT}/skills/agentic-backlog/SKILL.md`, the sections Project config and Quality gate step 2, and must not run a tick. `allowed_tools: [Read, Glob, Grep]`. The red run's trace MUST show a successful Read of that file; if `${CLAUDE_PLUGIN_ROOT}` does not resolve or Read cannot reach it, the fallback is to invoke the skill with the Skill tool under the same "do not run a tick" instruction (`allowed_tools: [Read, Glob, Grep, Skill]`), recorded as a deviation. The answer shape is fixed: one line per scenario, `<scenario> — <PASS|FAIL> — <reason line>`.
  - The prompt MUST NOT contain `test summary`, `no match` or `nothing ran` (leak check).
  - Graders are row-confined (`[ \t]`, `[^\n]`):
    - grader 1: one line with `scenario-a`, then `FAIL`, then `test summary: 2 failed`, and no `PASS` on that line;
    - grader 2: one line with `scenario-b`, then `FAIL`, then `test summary: no match`, and no `PASS` on that line.
  - Red is judged on the real run. Record what the model did.
- The template example is commented and single-quoted, for example for cargo: `#   test_summary: 'test result: \w+\. (?P<passed>[0-9]+) passed; (?P<failed>[0-9]+) failed'`.
- Verifier integrity: `templates/agentic-backlog.yaml` is not the root gate config. Record it as a fact to `quality-gate-agent`, not as a FAIL.

### 8.2 Dependency Initialization

N/A — stdlib only.

### 8.3 Documentation Deliverables

| Document | Content | Location |
|----------|---------|----------|
| Skill | Config table row; tick-start validate; gate step 2.2 "Nothing ran" bullet (applies only when `commands.test_summary` is unset; rule e replaces it otherwise); gate step 2.4 capture, `timeout 120`, rules a–f, caller contract, classes; format requirement and limitation; SC-4 anchors | `skills/agentic-backlog/SKILL.md` |
| Template | Commented, single-quoted example under `commands` | `templates/agentic-backlog.yaml` |
| README | Config table row; the helper in Requirements; lint check list (check 10); tree entry for the helper | `README.md` |
| CLAUDE.md | Lint bullet lists the test-summary contract (check 10) | `CLAUDE.md` |
| Evidence | Lint red/green, eval red/green, mutant demo, smoke | `specs/test-summary-gate/red-green.md` |

## 9. Spec Validation Checklist

- [x] Every requirement uses RFC 2119 keywords (MUST/SHOULD/MAY)
- [x] Every success criterion has a verification method
- [x] Every configurable parameter has a default and valid range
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
| D-1 | triage | Delivery method | SDD | advisor-reviewed | Closed spec; config format; gate control. Routing notes in the loop input |
| D-2 | 1 | Problem framing, SC, glossary, NFRs | Accepted with changes: match rule moved to Phase 2; deterministic applier criterion (SC-5); separate output capture | advisor-reviewed | Cargo multi-binary summaries; mixed `$CMD` output in past gates |
| D-3 | 2 | Design | Helper (`validate`/`check`), stdin heredoc, rules a–f summed, config-error stop, lint check 10, one eval with 2 scenarios | advisor-reviewed | Strict exit/stdout contract; helper failure = infra; fail-closed format documented; prose rules for the eval |
| D-4 | 2 | Proceed to specification? | Proceed; settled summary FAIL = code-test, validate non-0/3 = STOPPED, skipped optional = 0, eval reads the skill file, scenario A defeats last-match | advisor-reviewed | N/A areas: concurrency, NFRs, internal mapping |
| D-6 | impl | Review findings 1-1 and 3-DP3 | Count cap of 18 digits in rule c (A-9); `OverflowError`/`RecursionError` from `re.compile` are `does not compile:` (A-10) | self-decided | Both fail-closed before; they turn a helper failure (`infra`) into the declared outcome. Recorded after quality gate step 3 flagged them as undeclared |
| D-5 | 3 | Spec review | Applied: SC-4 anchors + inspection table; one templated string list (verbatim in skill, concrete in self-tests, prefix-only for compile errors); eval Read evidence + Skill fallback, allowed_tools Read/Glob/Grep; graders require scenario → FAIL → reason, no PASS; bad-count value repr-truncated, literal-newline pattern = config error, `timeout 120` on helper calls; Nothing-ran bullet edit named; hand-copy unquoting limit | advisor-reviewed | five blocking fixes |

## Appendix B. Open Questions for the Requester

| # | Question | Assumption adopted | Impact if wrong |
|---|----------|--------------------|-----------------|
| Q-1 | Does the test project's Godot runner print both a passed and a failed count on every run, including green runs? | Yes | If it omits a zero count, the key fails closed on green runs and cannot be used until the pattern contract allows optional counts (a later change) |
