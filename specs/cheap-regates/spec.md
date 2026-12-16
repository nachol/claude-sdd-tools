# Spec — Cheaper re-gates (suite reuse and pre-flight)

## 1. Problem Statement

Every gate of the `agentic-backlog` loop runs the project's full test command, and a unit that fails gate step 3 gets a fix pass followed by a full re-gate. When the fix pass changed only specification and evidence documents, that re-run verifies nothing new, but it is paid for in full.

The people affected are whoever pays for the loop's gates. In this repository one healthy run of the smoke suite costs US$4.99–5.04 and takes 188–196 seconds. When the model API is rate-limited, every run ends on an API error; three such runs took 1708–1754 seconds each, and the loop retried the stage until `infra.max_failures` blocked the unit. On one branch, a fix pass that changed a single evidence file re-ran all 19 cases and then met those three failures.

The fix is two rules in gate step 2.4. Both are deterministic and both are visible in the gate report:

- **Suite reuse.** When the project opts in, a gate whose changes since the unit's last passing test run touch nothing outside `specs/` and `odd/` does not run the test command. One `git diff` decides, and the report names the commit whose run is reused.
- **Pre-flight.** When the project configures one cheap test case, the gate runs it right before the test command and stops with an `infra` failure when it ends on an API error, before the suite is paid for.

It needs solving now because every further unit on this backlog pays the same cost, and a rate limit turns each re-gate into an infra block of roughly 90 minutes.

### 1.1 Constraints

- **Hard (non-negotiable):**
  - **Never weaken the verifier.** The decision to reuse MUST be the output of one bash block that calls only `git` and coreutils. Any failure of that block, any changed path outside the two folders, and any value of `commands.reuse_suite` other than the literal `true` MUST run the test command.
  - The unit MUST NOT change the repository's root `agentic-backlog.yaml`: gate step 2.2 fails a unit that does. Only a human adds the new keys there (Appendix B, Q-1).
  - A project that sets neither new key MUST keep exactly today's behaviour.
  - Smoke eval cases use no Bash and no Write/Edit, and MUST be graded deterministically. Each behaviour change has a case that fails before the change and passes after it.
  - Changes to `scripts/lint_plugin.py` MUST be additive: no existing check changes, and no pinned sentence moves or is reworded.
  - Runtime dependencies MUST NOT exceed what the loop already needs (bash, git, coreutils). The lint needs `bash` and `git`; it already needs `bash`.
  - The `state.json` version stays 2, the event-log schema is unchanged, the Tick Result block is unchanged, and no `inflight` stage is added.
  - All repository content is in English. No file committed by this unit contains an absolute path of the machine that produced it or names another project.
- **Soft (negotiable with trade-offs):**
  - The reusable paths are the two folders the input names, `specs/` and `odd/`, and no others (D-6).
  - The pre-flight is one command that the project configures; the loop does not derive it (D-8).
  - The added skill text SHOULD stay under 70 lines, because every tick loads the whole skill.

### 1.2 Success Criteria

| # | Criterion | Metric | Verification Method |
|---|-----------|--------|---------------------|
| SC-1 | With `commands.reuse_suite: true` and `suite_head` set, a gate whose changed paths since `suite_head` are all under `specs/` or `odd/` records the reuse line of §3.2 and runs neither the pre-flight nor the test command | The reuse block prints the reuse line with `<n>` equal to the number of changed paths; the skill says the test command does not run | Test: lint self-tests `R-docs-only`, `R-head-equal`; eval scenario A |
| SC-2 | Any changed path outside the two folders, including a file renamed into them, records a `Suite not reused:` line and runs the test command | The block prints `outside specs/ and odd/` with the first offending path | Test: lint self-tests `R-code`, `R-rename`, `R-similar`, `R-out-of-folders`; eval B, C |
| SC-3 | A pre-flight that exits non-zero and has an API-error line records the infra line, and the test command does not run | The block prints `infra (API error) - the test command did not run` | Test: lint self-tests `P-api-prefix`, `P-api-summary`; eval F |
| SC-4 | A pre-flight that exits 0, or non-zero without an API-error line, never decides the gate | The block prints `exit 0` or `not infra - the test command runs and decides` | Test: lint self-tests `P-pass`, `P-pass-with-literal`, `P-fail-no-literal`, `P-empty-log`; eval E, G |
| SC-5 | Reuse is off unless `commands.reuse_suite` is exactly `true`, and no pre-flight runs when `commands.preflight` is unset | No `Suite …` line and no `Pre-flight:` line in those gates | Test: lint anchor `Only the literal \`true\` turns it on`; eval D, H |
| SC-6 | Lint passes and pins the path list, the pre-flight step and the report lines | `python3 -I scripts/lint_plugin.py` reports `cheap-gate contract:` problems before the change and 0 after it; each removed pin yields exactly one problem line | Test: lint red and green runs, plus a mutant demo recorded in `specs/cheap-regates/red-green.md` |
| SC-7 | The README explains both rules and documents the two keys and the state field | Two config rows, one state row, one explanation that names both folders, the infra mention | Inspection: lint line-prefix pins, plus a table in `red-green.md` quoting each README line |
| SC-8 | No regression | Lint 0 problems; the full smoke suite passes with `--threshold 1` | Test: gate step 2 |

### 1.3 Glossary

| Term | Definition |
|------|-----------|
| Test command | The command gate step 2.4 logs as `test`: `commands.test` from the project config, else the detected one |
| Test run | One execution of the test command at one commit |
| `suite_head` | Loop-managed field per item: the full object id of the commit at which the unit's test command last passed in gate step 2, or `null` |
| Gate head | `git rev-parse HEAD` when gate step 2.4 runs, after the catch-up merge |
| Reusable paths | Paths under `specs/` or `odd/`, matched by git as whole leading directory names |
| Reuse check | The bash block of §3.2 that prints one `Suite …` line |
| Reused gate | A gate step 2 whose reuse line starts with `Suite reused:`; its test command did not run |
| Pre-flight | One execution of `commands.preflight` right before the test command |
| API error | A non-zero pre-flight exit together with a log line that contains `API Error:` or `ended on an API error` |
| Check blocks | The reuse check and the pre-flight check: the two bash blocks the skill carries |
| Gate report | The part of `.agentic-backlog/reports/<id>.md` written under gate step 2 |
| Unit | One SDD item, one ODD outcome, or one map refine: the work of one branch and one PR |
| Fix pass | The stage `fix-pass`: a new commit that follows a failed gate, followed by a re-gate |

## 2. Chosen Solution

Two optional project-config keys, one loop-managed state field, two bash blocks in the skill, one lint check that pins and executes the blocks, one smoke eval case, and the documentation.

Gate step 2.4 keeps its order — build, then lint — and then runs the reuse check. When that prints `Suite reused:`, step 2 ends there. Otherwise the pre-flight runs when one is configured, then the test command as today.

### 2.1 Why This Solution

- **Deterministic by construction.** Each rule is one block whose stdout is the verdict. The loop copies one line; it never judges a path list or a log.
- **Fails closed.** There is exactly one way to reuse: an empty second list from two `git diff` commands that exited 0. An unresolvable commit, a malformed field, a failed diff, a block that prints anything but one line, and a key that is not the literal `true` all end in the test command.
- **The rename hole is closed.** `--no-renames` makes a file moved into `specs/` appear as its deleted code path. The input's command without that flag prints only the new name.
- **Reuse is opt-in.** Running fewer tests is a human decision per project, like `commands.allow_narrowing`. A project whose suite reads `specs/` or `odd/` never reuses unless it asks for it.
- **No new runtime dependency.** The blocks need bash, git and coreutils, which the loop already requires.
- **Tested for free.** The lint executes both blocks on every run: the reuse block on temporary git repositories, the pre-flight block on temporary logs.

### 2.2 Key Design Decisions

| # | Decision | Choice | Rationale | Source |
|---|----------|--------|-----------|--------|
| D-1 | Scope and acceptance bar | Two rules in the loop's gate; SC-1…SC-8; NFR-1…NFR-3 | The input evaluated, not copied | self-decided |
| D-2 | Where this repo's gate commands come from | The tracked `agentic-backlog.yaml`; the rules are defined against "the test command" | The input's "auto-detected" statement is false; the rules must not depend on it | from-evidence |
| D-3 | Motivating example | One of the three fix passes would have reused | `c0a3f07` also changed `scripts/lint_plugin.py`; `0b1f25d`'s gate needed a catch-up merge | from-evidence |
| D-4 | Lint docstring number | The next free number; uniqueness is the requirement | Main numbers 1–12; check 13 exists only on an unmerged branch | from-evidence |
| D-5 | How the reuse decision is computed | `git diff --no-renames --name-only <suite_head>..HEAD -- . ':!specs' ':!odd'` in one block that the lint pins and executes | Rename hole reproduced; precedent: the lint already executes the skill's capture line | self-decided |
| D-6 | Reuse default | Off unless `commands.reuse_suite` is exactly `true`; fixed folder list | Consent per project; precedent `commands.allow_narrowing`; lets the lint pin the path list | self-decided |
| D-7 | State field | `suite_head`: set on a pass, `null` on any test failure, reset when a unit starts | The diff is taken from the green commit, so only tree content matters | self-decided |
| D-8 | Skipped commands; pre-flight; API error | Only the test command is skipped; `commands.preflight` runs after lint; an API error is a non-zero exit plus one of two literals | Keeps every other check; deterministic; the input's "runs the lint" | self-decided |
| D-9 | Report lines, lint, eval | Seven ASCII templates; one `cheap-gate contract:` check; one eight-scenario case | Precedent of the test-summary gate | self-decided |
| D-10 | Proceed to specification | Proceed | Every checklist area resolved; the failure path fails closed | self-decided |
| D-11 | The input's pre-made design decisions | Kept: tree diff since the last green head, the two folders, lint runs in a reused gate, pre-flight before the suite | Challenged only on the missing `--no-renames` (D-5) | from-input |

### 2.3 Decision Validation Table

| Assumption | Evidence / Source | How to falsify | Impact if wrong |
|------------|-------------------|----------------|-----------------|
| Identical trees outside the two folders give the same suite verdict in this repository | No eval case, lint check or skill reads the repository's own `specs/` or `odd/` content (search of `evals/`, `scripts/`, `skills/`, `agents/` and `references/`) | A case that reads those folders | Reuse would skip a relevant test here; reuse is opt-in, so the human decides |
| Rename detection hides a code deletion | Reproduced on git 2.50.1: `scripts/x.py → specs/unit/x.py` prints one line without `--no-renames` and two with it | A git without default rename detection | None; the block stays correct |
| The eval runner exits non-zero when a run ends on an API error | CLI 2.1.347 strings "the suite exits non-zero regardless of scores"; `--threshold` defaults to 1.0 | An API-error run that exits 0 | The pre-flight is not detected; the suite runs as today |
| An API error carries one of the two literals | 58 recorded errors `exit 1: API Error: … (429)`; the CLI summary "ended on an API error" | A captured pre-flight log with an API error and neither literal | Same as above |
| A redirected run prints no color codes | One real run redirected to a file: 0 escape characters in 14 lines (passing path only) | A color code inside a literal | The pre-flight is not detected; the suite runs as today |
| A full gate pays at most one extra case | Measured US$0.07 and 46 s wall-clock for the cheapest case; medians US$0.11–0.15 | A costlier case configured | NFR-1 miss; visible in the gate report |
| The loop runs the blocks verbatim | Eval case `gate-cheaper-regates` | A red eval | One fix pass |

## 3. Public API Contract

The public surface of this change is small: two project-config keys, one state field, seven report lines and two bash blocks. The loop consumes them and the lint pins them.

### 3.1 Module Structure

```
skills/agentic-backlog/SKILL.md        # MODIFIED — two config rows, `suite_head`, three unit-start resets, two check blocks, report lines, amended sentences (§3.4)
scripts/lint_plugin.py                 # MODIFIED (additive) — the cheap-gate contract, its two executed self-tests, a docstring entry, one call in main()
templates/agentic-backlog.yaml         # MODIFIED — a commented example of the two keys
README.md                              # MODIFIED — quality gate text, two config rows, one state row, infra and quality-gate-agent bullets, lint bullet
CLAUDE.md                              # MODIFIED — the lint bullet names the cheap-gate contract
evals/gate-cheaper-regates/            # NEW — smoke case: prompt.md, case.yaml, fixture.sh, graders/*.md
specs/cheap-regates/spec.md            # NEW — this spec
specs/cheap-regates/red-green.md       # NEW — red and green evidence, written during implementation
agentic-backlog.yaml                   # NOT changed by this unit (human-only; Appendix B, Q-1)
```

### 3.2 Types and Enums

**(a) Reuse check.** The skill MUST carry these thirteen lines verbatim and consecutively, in one fenced `bash` block. The lint holds the same lines as `CG_REUSE_BLOCK` and executes them.

```bash
base="<suite_head>"
head="$(git rev-parse HEAD)"
all="$(git diff --no-renames --name-only "$base"..HEAD 2>/dev/null)" && all_ok=1 || all_ok=0
outside="$(git diff --no-renames --name-only "$base"..HEAD -- . ':!specs' ':!odd' 2>/dev/null)" && out_ok=1 || out_ok=0
if [ -z "$base" ]; then
  echo "Suite not reused: no passing test run is recorded"
elif [ "$all_ok$out_ok" != "11" ]; then
  echo "Suite not reused: git cannot diff $base..HEAD"
elif [ -z "$outside" ]; then
  echo "Suite reused: $base (gate head $head) - $(printf '%s\n' "$all" | grep -c .) changed path(s) since, all under specs/ or odd/"
else
  echo "Suite not reused: $(printf '%s\n' "$outside" | grep -c .) path(s) outside specs/ and odd/ since $base (first: $(printf '%s\n' "$outside" | head -n 1))"
fi
```

**(b) Pre-flight check.** Nine lines under the same rule (`CG_PREFLIGHT_BLOCK`).

```bash
status=<preflight exit status>
log=".agentic-backlog/gate/<item>-preflight.log"
if [ "$status" -eq 0 ]; then
  echo "Pre-flight: exit 0"
elif grep -q -F -e 'API Error:' -e 'ended on an API error' "$log"; then
  echo "Pre-flight: exit $status, infra (API error) - the test command did not run"
else
  echo "Pre-flight: exit $status, not infra - the test command runs and decides"
fi
```

The loop makes three substitutions in the text before the Bash tool runs a block:

- `<suite_head>`: the item's `suite_head`, and only when it is a full object id (40 lowercase hexadecimal characters, 64 in a SHA-256 repository). Any other value, `null` included, becomes empty. The reason is that the value is substituted into shell source: a full object id is the only value that cannot change the block.
- `<item>`: the item id.
- `<preflight exit status>`: the pre-flight command's own exit status, a number.

**(c) Report-line templates.** The skill MUST list these seven verbatim (`CG_LINES`). The lint builds every expected self-test output from them, so there is no second copy to drift.

| # | Template |
|---|----------|
| L-1 | `Suite reused: <suite_head> (gate head <head>) - <n> changed path(s) since, all under specs/ or odd/` |
| L-2 | `Suite not reused: no passing test run is recorded` |
| L-3 | `Suite not reused: git cannot diff <suite_head>..HEAD` |
| L-4 | `Suite not reused: <k> path(s) outside specs/ and odd/ since <suite_head> (first: <path>)` |
| L-5 | `Pre-flight: exit 0` |
| L-6 | `Pre-flight: exit <n>, infra (API error) - the test command did not run` |
| L-7 | `Pre-flight: exit <n>, not infra - the test command runs and decides` |

`<n>` and `<k>` are decimal counts without leading zeros; `<path>` is the first line git printed.

**(d) Lint constants.** The check MUST use these names and values.

```python
# --- Cheap-gate contract (spec: specs/cheap-regates/spec.md) ---
CG_PREFIX = "cheap-gate contract: "
CG_KEYS: Tuple[str, ...] = ("commands.preflight", "commands.reuse_suite")  # raw substrings
CG_TEMPLATE_LINES: Tuple[str, ...] = (
    '#     preflight: "pytest tests/smoke -q"',
    "#     reuse_suite: true",
)
CG_ROW_BEFORE = "| `commands.test_summary` |"     # line prefix: the row both new config rows follow
CG_ROWS: Tuple[str, ...] = ("| `commands.preflight` |", "| `commands.reuse_suite` |")  # line prefixes
CG_STATE_ROW = "| `suite_head` |"                 # README state-field row, line prefix
CG_REUSE_BLOCK: Tuple[str, ...] = (...)           # the thirteen lines of (a)
CG_PREFLIGHT_BLOCK: Tuple[str, ...] = (...)       # the nine lines of (b)
CG_LINES: Tuple[str, ...] = (...)                 # L-1 ... L-7, verbatim
CG_ANCHORS: Tuple[str, ...] = (
    "Only the literal `true` turns it on",
    "40 lowercase hexadecimal characters",
    "renames are not followed",
    "is identical to the tree that passed",
    "`null` when the run fails",
    "A new unit starts with `suite_head: null`",
    "never in a gate that reused the test run",
    "the pre-flight never decides the gate",
    "Exit status 75",
    "fixed strings, case-sensitive",
    "a pre-flight run that ended on an API error",
)
CG_SELFTEST_TIMEOUT_S = 60
```

### 3.3 Error Model

No code type crosses a module boundary. The "errors" are the outcomes of the two blocks and the way the gate acts on them; each row below is final, with no wrapping.

| Situation | Block output | Effect on the gate |
|-----------|--------------|--------------------|
| `commands.reuse_suite` is not the literal `true` | No reuse check runs; no `Suite …` line | The test command runs, after the pre-flight when one is configured |
| `suite_head` is `null` or is not a full object id | L-2 | The test command runs |
| `suite_head` is a full object id that git cannot compare with `HEAD` | L-3 | The test command runs; its result then overwrites `suite_head` |
| Every changed path is under one of the two folders, or nothing changed | L-1 | Neither the pre-flight nor the test command runs; step 2 passes with `GATE_EXIT=0`; `suite_head` is unchanged |
| At least one changed path is outside the two folders | L-4 | The pre-flight runs when one is configured, then the test command |
| The reuse check prints zero lines or more than one line | None kept | The test command runs (treated as L-4 without a report line) |
| No `commands.preflight` | No pre-flight, no `Pre-flight:` line | The test command runs |
| Pre-flight exit status 75 | No line: the command did not run because the lock wait timed out | `infra`, as for every locked command |
| Pre-flight exit status 0 | L-5 | The test command runs |
| Pre-flight exit non-zero, and the log has an API-error line | L-6 | Step 2 fails `infra`; the test command did not run; `GATE_EXIT=<n>`; the `Infra failures` steps 1–3 apply |
| Pre-flight exit non-zero, and the log has no API-error line | L-7 | The test command runs and decides |
| The pre-flight check prints zero lines or more than one line | None kept | The test command runs (treated as L-7 without a report line) |

### 3.4 Primary API

The "functions" of this contract are the edits to `skills/agentic-backlog/SKILL.md`. The implementor applies E-1…E-15 exactly; the quoted text is the required wording. Every sentence pinned by the gate-output, test-summary, remote-mode, endpoint-keys, PR-servicing, plugin-version, event-log, inline-roles and backlog-archive lint contracts stays byte for byte: none of the edits below touches one.

**E-1 Project config rows.** Insert after the `commands.test_summary` row of the Project config table:

```text
| `commands.preflight` | unset (no pre-flight) | Gate step 2.4: one cheap test case, run right before the test command. When it exits non-zero and its log has an API error, the gate fails `infra` there and the test command does not run. Checked for masks like every gate command, never for narrowing: it names one case by design |
| `commands.reuse_suite` | `false` | Gate step 2.4 ([Suite reuse](#quality-gate)). Only the literal `true` turns it on: when nothing outside `specs/` and `odd/` changed since the unit's last passing test run, the test command is not run again |
```

**E-2 Running project commands.** In the paragraph that starts "**Locks.**", replace "(`pre_gate`, build, lint, test)" with "(`pre_gate`, build, lint, `preflight`, test)".

**E-3 Tick start.** In the sentence that starts "Then **check the gate commands**", after "(or detection on the default branch) defines" insert " (`commands.preflight` included, for masks only)".

**E-4 Step 2.2, narrowing.** After "Narrowing is allowed when `commands.allow_narrowing: true`." append: " The pre-flight command (`commands.preflight`) is checked for masks like any gate command and never for narrowing: it names one case by design."

**E-5 Step 2.2, Nothing ran.** After "A summary such as `120 passed` never matches." append: " The check does not apply in a reused gate, which has no test run to read."

**E-6 Order.** Insert this paragraph between the paragraph that ends "refreshing `heartbeat_at` while waiting." and the paragraph that starts "**Gate logs and summary.**":

```text
   **Order of step 2.4.** Build, then lint, then the [suite reuse check](#quality-gate). When the check does not reuse the test run, or reuse is off, the [pre-flight](#quality-gate) runs when one is configured, and then the test command. A reused gate ends step 2 after the reuse check.
```

**E-7 Log names.** In the paragraph that starts "**Gate logs and summary.**", replace "`build`, `lint` and `test`; each configured command" with "`build`, `lint`, `preflight` and `test`; each configured command".

**E-8 GATE_EXIT.** In the same paragraph, replace "(`pre_gate-<i>`, `build`, `lint`, `test`), in command order (`git`, `grep`, `mkdir`, `timeout` and both helpers never count)" with "(`pre_gate-<i>`, `build`, `lint`, `preflight`, `test`), in command order (`git`, `grep`, `mkdir`, `timeout`, both helpers and the check blocks never count)".

**E-9 The two rules.** Insert the following text between the paragraph that starts "**Format requirement.**" and the paragraph that starts "Fail on any non-zero exit". Where it shows an angle-bracketed placeholder in capitals, insert the block named there, in its own fenced `bash` block, indented to match.

```markdown
   **Suite reuse (`commands.reuse_suite: true`).** Reuse is off unless the project config sets `commands.reuse_suite` to exactly `true`: only the literal `true` turns it on. The item's state field `suite_head` is the full object id of the commit at which the unit's test command last passed in this gate ([State and sources](#state-and-sources)). When reuse is on, run the **reuse check** right after the build and lint commands passed (those the project has) and before anything of the test command runs: copy this block to the Bash tool from the repository root, replacing `<suite_head>` with the item's `suite_head`, and only with a value that is a full object id (40 lowercase hexadecimal characters, 64 in a SHA-256 repository); any other value is written as empty. The block prints one line; copy it verbatim to the report under gate step 2. If it prints anything but exactly one line, the test command runs.

   ⟨REUSE CHECK — the block of §3.2 (a)⟩

   - `Suite reused: …`: the test command does not run, and neither does the pre-flight, because the tree outside `specs/` and `odd/` is identical to the tree that passed. The `commands.test_summary` rule and the "Nothing ran" check do not apply. Step 2 ends with `GATE_EXIT=0`.
   - `Suite not reused: …`: the test command runs as in every other gate, after the pre-flight when one is configured.
   - Nothing reuses a test run except an empty second list from two `git diff` commands that both exited 0. The diffs take no notice of renames: renames are not followed, so a file moved from a code folder into `specs/` or `odd/` still shows as its deleted code path. `':!specs' ':!odd'` exclude exactly those two folders: `docs/specs/`, `specx/` or `oddx/` do not match.
   - The lines are `Suite reused: <suite_head> (gate head <head>) - <n> changed path(s) since, all under specs/ or odd/`; `Suite not reused: no passing test run is recorded`; `Suite not reused: git cannot diff <suite_head>..HEAD`; `Suite not reused: <k> path(s) outside specs/ and odd/ since <suite_head> (first: <path>)`.

   **Writing `suite_head`.** The field changes only when the test command runs: write `git rev-parse HEAD` to it when the run passes (exit 0, or the `commands.test_summary` PASS), and `null` when the run fails, whatever the class of the failure. A reused gate leaves it unchanged. Persist the field with the report line, before step 3. A new unit starts with `suite_head: null`.

   **Pre-flight (`commands.preflight` set).** When the project config sets `commands.preflight`, run that command once right before the test command, never in a gate that reused the test run: under the same locks as the test command, with the capture line of **Gate logs and summary** (`<name>` is `preflight`, so the log is `.agentic-backlog/gate/<item>-preflight.log`), then the same gate summary helper. It is one more command of step 2.4 for `heartbeat_at`, the logs and `GATE_EXIT`.

   1. Exit status 75 (the lock wait timed out) is `infra` as for every locked command. The pre-flight command did not run, so no `Pre-flight:` line is written.
   2. Otherwise copy this block to the Bash tool, replacing `<item>` and `<preflight exit status>` (the command's own exit status). It prints one line; copy it verbatim to the report under gate step 2. If it prints anything but exactly one line, go on to the test command.

      ⟨PRE-FLIGHT CHECK — the block of §3.2 (b)⟩

   - `Pre-flight: exit 0` and `… not infra …`: the pre-flight never decides the gate. A failing case is part of what the full run decides: go on to the test command.
   - `… infra (API error) …`: the gate stops there with an `infra` failure ([Infra failures](#infra-failures)). The test command did not run, `GATE_EXIT` is the pre-flight's exit status, and the stage is retried or blocked like any `infra` failure.
   - An **API error** is a non-zero exit together with a log line that contains `API Error:` or `ended on an API error`: fixed strings, case-sensitive (the model client's error prefix and the eval runner's summary line). Any other non-zero exit is not an API error, even when the log mentions a rate limit in other words.
   - The lines are `Pre-flight: exit 0`; `Pre-flight: exit <n>, infra (API error) - the test command did not run`; `Pre-flight: exit <n>, not infra - the test command runs and decides`.
```

**E-10 Fail on any non-zero exit.** Replace "Fail on any non-zero exit. First classify the failure" with "Fail on any non-zero exit, except a pre-flight whose line says `not infra`: there the test command decides. First classify the failure".

**E-11 Step 3 note.** Replace the bullet "- the note that gate step 2 already ran the build and the full suite and passed;" with:

```text
   - the note that gate step 2 passed: the build and lint ran at this head, and the test run is this head's own or, when the report has a `Suite reused:` line, the run recorded at `suite_head`, reused because nothing outside `specs/` and `odd/` changed since (copy that line);
```

**E-12 Infra failures.** Insert after the bullet that starts "- a test-summary helper failure at" the bullet:

```text
- a pre-flight run that ended on an API error ([Quality gate](#quality-gate) step 2.4);
```

**E-13 Rules.** Replace the rule "- Never trust a delivery skill's self-assessment — the gate re-runs the build/tests and the quality-gate-agent never sees the delivery conclusions." with:

```text
- Never trust a delivery skill's self-assessment — the gate runs the build and lint itself and runs the test command, skipping it only when the [reuse check](#quality-gate) proves that nothing outside `specs/` and `odd/` changed since the unit's last passing run, and the quality-gate-agent never sees the delivery conclusions.
```

**E-14 State and sources.**
1. Insert this paragraph after the blank line that follows the "Loop-managed fields per item" paragraph and before `### File source`:

   ```text
   One more loop-managed field per item is `suite_head`: the full object id of the commit at which the unit's test command last passed in [Quality gate](#quality-gate) step 2, or `null` when it never passed, failed since, or the unit is new. Only the gate writes it; a state file or state block without the field is read as `null`.
   ```

2. In the `state.json` example, replace `"failed_stage": null, "report":` with `"failed_stage": null, "suite_head": null, "report":`.

**E-15 Unit starts.** Three replacements, each adding the reset of `suite_head`:

| Where | Replace | With |
|-------|---------|------|
| Step 2, item 1 | "Set state `in-progress`, `branch`." | "Set state `in-progress`, `branch`, `suite_head: null`." |
| Step 3, SDD, item 1 | "`status: in-progress`, `method: SDD`." | "`status: in-progress`, `method: SDD`, `suite_head: null`." |
| Step 3, ODD, item 1 | "`status: in-progress`, `method: ODD`." | "`status: in-progress`, `method: ODD`, `suite_head: null`." |

### 3.5 Configuration

| Parameter | Type | Default | Valid Range | Description |
|-----------|------|---------|-------------|-------------|
| `commands.preflight` | string: one shell command, like `commands.test` | unset | Any command without a mask; narrowing is allowed. NFR-1 bounds its cost | Gate step 2.4. One test case, run right before the test command. A non-zero exit with an API error in its log is an `infra` failure and the test command does not run; any other outcome leaves the decision to the test command |
| `commands.reuse_suite` | boolean | `false` | Only the literal `true` enables reuse | Gate step 2.4. When nothing outside `specs/` and `odd/` changed since the unit's last passing test run, the test command is not run again |

Default rationale: `commands.preflight` is unset because the loop cannot know a project's cheapest case. `commands.reuse_suite` is `false` because skipping tests is a decision a project makes for itself, as it does for `commands.allow_narrowing`.

### 3.6 Configuration Validation Rules

| Check | Result |
|-------|-------|
| `commands.preflight` is absent or empty | No pre-flight runs and no `Pre-flight:` line is written |
| `commands.preflight` contains a mask (`\|\| true`, `\|\| :`, `\|\| exit 0`, `; true`, `; exit 0`, a trailing `&`), matched by whole token | The tick ends `STOPPED` with the existing stop reason "config: masked or narrowed gate command `<cmd>`" |
| `commands.preflight` names one case or one test file | Allowed: narrowing is never checked on this command |
| `commands.reuse_suite` is absent, `false`, or any other value | Reuse is off, no `Suite …` line is written, and there is no warning (as for `commands.allow_narrowing`) |
| `commands.reuse_suite` is the literal `true` | Reuse is on |
| `suite_head` is not a full object id | It is written into the block as empty; L-2; the test command runs |

### 3.7 Configuration Logging Format

N/A — the loop has no configuration log line. The gate report records the `Suite …` and `Pre-flight: …` lines verbatim under gate step 2.

## 4. Behavioral Contract

### 4.1 Core Flows

**A. Gate step 2.4, in order.**
1. Build, then lint, as today. A failure stops step 2 as today; neither check block runs.
2. The reuse check, when `commands.reuse_suite` is exactly `true` (flow B).
3. Unless the reuse line is L-1: the pre-flight, when `commands.preflight` is set (flow C).
4. Unless the pre-flight line is L-6: the test command, exactly as today (capture line, locks, gate summary helper, `commands.test_summary`, "Nothing ran").
5. `GATE_EXIT=<n>`: the rule is unchanged; `preflight` sits between `lint` and `test` in the command order.

**B. Reuse check.**
1. Read `commands.reuse_suite` from the config read at tick start. When it is not the literal `true`, no check runs and no line is written.
2. Read the item's `suite_head`. Write it into the block only when it is a full object id; otherwise write nothing.
3. Run the block from the repository root. Copy its single line to the report.
4. L-1: step 2 passes, flows C and D are skipped, and the gate prints `GATE_EXIT=0`. Any other output: flow C.

**C. Pre-flight.**
1. Run `commands.preflight` once with the capture line of **Gate logs and summary** (`<name>` is `preflight`), under the same locks as the test command, refreshing `heartbeat_at` before and after. Run the gate summary helper on the log and record its stdout verbatim.
2. Exit status 75: `infra` (the lock wait timed out), as today; no `Pre-flight:` line.
3. Otherwise run the pre-flight check with the command's exit status. Copy its single line to the report.
4. L-5 or L-7: flow D. L-6: flow F.

**D. Test command and `suite_head`.**
1. The test command runs as today.
2. When the run passes, `suite_head` becomes `git rev-parse HEAD`. When it fails, for any reason, `suite_head` becomes `null`. Persist the field with the report, before step 3.

**E. Unit start.** Step 2 item 1, Step 3 SDD item 1 and Step 3 ODD item 1 set `suite_head: null` together with `status: in-progress` (E-15). A resume in Step 1b keeps the field.

**F. Pre-flight API error.**
1. Step 2 fails there: `GATE_EXIT` is the pre-flight's exit status, the test command did not run, and `suite_head` is unchanged because the test command did not run.
2. The `Infra failures` steps 1–3 apply unchanged: cleanup, `infra_attempts` plus one, a retry of stage `gate-build` from that point (the reuse check runs again first when reuse is on), and at `infra.max_failures` an `infra` block with the cause recorded.
3. Events: `gate-fail` and `infra-retry` as for any `infra` failure of step 2. No event type is added.

**G. Tick start.** The masking check of gate step 2.2 runs on `commands.preflight` as on the other gate commands. Narrowing is never checked on it.

**H. Lint.** §8.1 describes the check and its two executed self-tests.

### 4.2 Edge Cases

| # | Scenario | Expected Behavior |
|---|----------|-------------------|
| EC-1 | `HEAD` equals `suite_head` | L-1 with `<n>` = 0; the gate is reused |
| EC-2 | A path changed under a similar name (`spec.md`, `specx/`, `oddx/`, `docs/specs/`) | L-4 naming that path; the test command runs |
| EC-3 | A file is renamed or moved from a code folder into `specs/` or `odd/` | L-4 naming the deleted code path; the test command runs |
| EC-4 | A file is moved out of the two folders | L-4 naming the code path; the test command runs |
| EC-5 | A document under `specs/` or `odd/` is added or deleted | It counts as a changed path under the folder: L-1 |
| EC-6 | The `suite_head` commit no longer exists (pruned, or a shallow clone) | L-3; the test command runs |
| EC-7 | `suite_head` is a short id, other text, or contains shell characters | Written as empty; L-2; the test command runs |
| EC-8 | The catch-up merge of step 2.1 brought changes from the default branch | They are in the diff: L-4 unless every one of them is under the two folders |
| EC-9 | The catch-up merge brought a changed `agentic-backlog.yaml` | L-4 naming that path; the test command runs with the new config |
| EC-10 | The project has neither a build nor a lint command | A reused gate runs no command of step 2.4; steps 2.1, 2.2, 2.3 and 3 still run |
| EC-11 | `commands.test_summary` is set | In a reused gate the helper and its rule do not run; in any other gate nothing changes |
| EC-12 | Pre-flight exit 0 while its log contains an API-error literal | L-5: the exit status is read first |
| EC-13 | Pre-flight exit non-zero with an empty or missing log | L-7; the test command runs |
| EC-14 | The pre-flight times out and its log has neither literal | L-7; the test command runs and its own classification applies (known limitation, Q-4) |
| EC-15 | Pre-flight exit 75 | `infra` by the lock rule; no `Pre-flight:` line |
| EC-16 | A check block prints zero lines or more than one line | No reuse and no stop: the test command runs |
| EC-17 | A changed document path has non-ASCII characters | git matches the pathspec before it quotes the path, so the path is still excluded from the second list |
| EC-18 | SHA-256 repository | Object ids are 64 characters; the substitution rule accepts them |
| EC-19 | The working tree is dirty when the reuse check runs | The diff reads commits only and only commits are pushed, so the verdict holds; the next tick's clean-tree precondition still stops a dirty tree |
| EC-20 | The session dies after a passing test run and before `suite_head` is persisted | The relaunched `gate-build` finds the old value and runs the test command again: one extra run, never a missed one |
| EC-21 | The session dies after the reuse line and before step 3 | The relaunched `gate-build` runs the reuse check again on the same `HEAD` and prints the same line |
| EC-22 | `specs/` or `odd/` does not exist in the repository | No path can be under it: L-4, or L-1 when nothing changed |
| EC-23 | The pre-flight log contains color codes | The grep reads the raw file; a code inside a literal hides it (accepted risk: a redirected run prints none) |
| EC-24 | An ODD item starts its next outcome | New unit: `suite_head: null` (E-15) |
| EC-25 | The state was lost and is reconstructed | The field is absent and read as `null`; the test command runs |

### 4.3 Concurrency and Thread Safety

N/A — one unit runs per tick and the pre-flight runs under the same `gate` lock as the test command; the check blocks only read git objects.

### 4.4 Shutdown and Lifecycle

- **Persist points.** `suite_head` is written once per gate that ran the test command, together with the report line and before step 3. The unit-start reset is written with `status: in-progress`.
- **Inflight.** Both rules run inside stage `gate-build`; no stage is added. `heartbeat_at` is refreshed around the pre-flight as around any long command.
- **Dead session.** EC-20 and EC-21 apply. The gate always runs on a clean, committed tree, so a relaunch derives the same line.
- **End of unit.** Nothing is cleaned up. The field stays with the item until a new unit resets it (E-15) or the item's state entry is removed.

## 5. Non-Functional Requirements

| # | Category | Requirement | Threshold | Verification |
|---|----------|-------------|-----------|--------------|
| NFR-1 | Cost | A reused gate runs zero cases of the test command. A gate that runs the test command runs at most one extra case, the pre-flight | 0 suite cases in a reused gate; the pre-flight costs at most US$0.50 and 5 minutes | Analysis of the gate report: the `gate summary:` lines and the run's cost line |
| NFR-2 | Determinism | Two runs of a check block on the same repository state and inputs print the same line | Byte-identical stdout | Test: the lint self-tests compare the exact line on fixed repositories and logs |
| NFR-3 | Time | The reuse check runs inside the gate without a background task | Under 2 seconds on this repository | Demonstration recorded in `red-green.md` (measured: 0.003 s for both diff commands) |

## 6. Internal Mapping

### 6.1 Dependency Mapping Table

| Library concept | Internal implementation |
|-----------------|------------------------|
| Exclude pathspec (git) | `':!specs' ':!odd'` after `-- .`: a changed path leaves the second list only when it is `specs` or `odd/…`, matched on whole leading directory names |
| `--no-renames` (`git diff`) | A rename is reported as a deletion plus an addition, so both paths appear |
| `<base>..HEAD` (`git diff`) | Compares the two trees; ancestry is not required |
| Exit status of `git diff` | 0 when the diff ran, non-zero when the base does not resolve; the block maps any non-zero status to L-3 |
| `grep -c .` | Counts non-empty lines; prints 0 for an empty variable |
| `grep -q -F -e … -e …` | Case-sensitive fixed-string search; exit status 0 at the first matching line |
| Eval runner summary | The line "… ended on an API error and scored 0 without grading …" carries the second literal |
| Model client error | The run error "exit 1: API Error: … (429)" carries the first literal |
| Gate summary helper | Accepts `preflight` as a name (`[A-Za-z0-9_.-]{1,40}`) and prints `gate summary: preflight exit=<n> …` |

### 6.2 Error Wrapping Logic

N/A — nothing raises. §3.3 is the complete outcome table.

## 7. Explored and Discarded

- **The input's `git diff --name-only` without `--no-renames`:** discarded because a file moved into `specs/` then appears only under its new name, and a deleted code file would reuse the suite.
- **Filtering with `grep -v '^specs/'`:** discarded because git quotes unusual paths before grep sees them, which would turn a document path into a false "outside"; the pathspec is matched before quoting.
- **A Python helper for the decision:** discarded because a two-command decision needs neither a fourth helper nor a runtime `python3` dependency; the lint can execute bash directly.
- **Reuse on by default:** discarded because running fewer tests is a per-project decision, and a project whose suite reads `specs/` would be weakened without its consent (Q-3).
- **A configurable path list:** discarded for this item because no second project needs it yet, and it would stop the lint from pinning the path list.
- **Reusable paths equal to the unit's own artifact folders:** discarded because it depends on the informal `artifacts` string and departs from the input's rule.
- **Reuse recorded in the report only, with no state field:** discarded because the report is prose and `state.json` is the authoritative state.
- **Clearing `suite_head` at push or at block:** discarded because the diff is taken from the green commit, so a same-unit re-gate after a docs-only change is sound.
- **Skipping build and lint in a reused gate:** discarded because they are cheap and keep the gate's other checks.
- **The pre-flight as a `pre_gate` entry:** discarded because `pre_gate` has no API-error rule and would also run in reused gates.
- **Deriving the pre-flight from the test command:** discarded because it is tool-specific string surgery on a human-authored command.
- **A new `gate:` config section:** discarded because two keys under `commands` sit next to the test command they modify.
- **Any non-zero pre-flight fails the gate:** discarded because it changes verdicts the item does not ask to change.
- **The agent classifies every environment cause of the pre-flight:** discarded because that is a model judgment; the fixed literals are deterministic.
- **A configurable pattern for the API error:** discarded as over-engineering for two observed literals.
- **Two eval cases:** discarded because one case loads the skill once and covers both rules.

## 8. Implementation Notes

### 8.1 Critical Behaviors

**The blocks are the contract.** The loop runs them verbatim and copies their single line. Do not reword a block in the skill without changing the lint constant in the same commit: the lint requires the skill's lines to equal its own, and it executes its own copy.

**The lint check** `check_cheap_gate_contract(root)` is additive, reports with the prefix `cheap-gate contract: `, and runs these steps in order. Each violation is one `report(...)` line.

1. **Key mentions.** Each key of `CG_KEYS` is a raw substring of the skill, of the template and of `README.md`. Otherwise: `no mention of '<key>'` at line 1 of that file.
2. **Template lines.** Each entry of `CG_TEMPLATE_LINES` is a whole line of the template, trailing whitespace ignored. Otherwise: `template missing line '<line>'` at line 1.
3. **Config rows.** Each prefix in `CG_ROWS` starts a line of the skill and a line of `README.md`. Otherwise: `missing config row '<prefix>'` at line 1. For each of the two skill rows that exists, it must come after the `CG_ROW_BEFORE` row; otherwise `config row out of place: must follow '<CG_ROW_BEFORE>'` at that row's line. A row that is missing is reported once, by the previous sentence, and is not also reported as out of place. The rows MUST NOT be placed between the `remote.mode` row and the `remote.mark_ready` row, which the endpoint-keys contract keeps adjacent.
4. **State row.** A line of `README.md` starts with `CG_STATE_ROW`. Otherwise: `README missing line starting '<CG_STATE_ROW>'` at line 1.
5. **Blocks.** The lines of `CG_REUSE_BLOCK`, then of `CG_PREFLIGHT_BLOCK`, appear consecutively in the skill, each line equal to the constant after `strip()`. Otherwise: `missing block 'reuse'` or `missing block 'preflight'` at line 1, or `block '<name>' differs at line <i>` at the skill line of the first differing line.
6. **Fixed strings.** Each entry of `CG_LINES` is verbatim in the skill. Otherwise: `missing fixed string '<template>'` at line 1.
7. **Anchors.** Each entry of `CG_ANCHORS` is verbatim in the skill. Otherwise: `missing anchor '<anchor>'` at line 1.
8. **Self-tests.** When `bash` or `git` is not on `PATH`: `self-test: <tool> not found` on `scripts/lint_plugin.py`. Otherwise each failed row of the reuse table reports `reuse self-test <id>: <detail>` and each failed row of the pre-flight table reports `preflight self-test <id>: <detail>`, both on `scripts/lint_plugin.py`.

**Red and green counts.** Run against the unmodified skill, template and README, the new check MUST report exactly 33 problems, all with its prefix: 6 key mentions, 2 template lines, 4 config rows, 1 state row, 2 missing blocks, 7 fixed strings, 11 anchors. After the change it reports 0.

**Where the lint code goes.** Insert the constants and the functions between `check_gate_output_contract` and the line `BA_PREFIX = "backlog-archive contract: "`, and the call in `main()` immediately before `check_backlog_archive_contract(root)`. The docstring entry is inserted after entry 12 and numbered with the next free number (13 against main when this spec was written). Reason: the unmerged P150-state branch appends its own numbered check after the backlog-archive one, so this placement leaves only the docstring entry that can collide; after a merge that brings both, exactly one renumbering keeps the list unique. The entry reads:

```text
  13. Cheap-gate contract: commands.preflight and commands.reuse_suite are documented in the skill,
      the template and README; the skill carries both check blocks verbatim, the seven fixed report
      lines and the rule anchors; both blocks are executed in temporary directories (the reuse
      block on temporary git repositories).
```

**Reuse self-test** (`_selftest_reuse_block`). For each row below, build a repository inside one `tempfile.TemporaryDirectory()`, run the block with `<suite_head>` replaced, and compare stdout with the expected line built from `CG_LINES` by replacing `<suite_head>`, `<head>`, `<n>`, `<k>` and `<path>`. Stderr MUST be empty.

- Environment of every subprocess: `PATH` only, plus `GIT_CONFIG_GLOBAL=/dev/null` and `GIT_CONFIG_NOSYSTEM=1`, so a user's git configuration (signing, rename settings, templates) cannot change the result. Commits run with `-c user.name=lint -c user.email=lint@example.invalid`. The repository starts with `git init -q -b main`.
- Base commit: `specs/unit/spec.md`, `odd/unit/map.md`, `scripts/x.py`, `evals/c/prompt.md`, `specx/f.txt`, `oddx/f.txt`, each with a short content.
- The block is written to a file inside the temporary directory and run with `bash <file>` from the repository, with `CG_SELFTEST_TIMEOUT_S` as the timeout. A timeout or any exception becomes `<id>: exception <error>`; it never aborts the lint.

| id | Commit after the base | `<suite_head>` | Expected line |
|----|-----------------------|----------------|---------------|
| R-docs-only | Modify `specs/unit/spec.md`; add `specs/unit/plan/00.md`; modify `odd/unit/map.md` | base commit | L-1 with `<suite_head>` = base, `<head>` = new head, `<n>` = 3 |
| R-head-equal | None | base commit | L-1 with `<suite_head>` = `<head>` = base, `<n>` = 0 |
| R-code | Modify `scripts/x.py`; modify `specs/unit/spec.md` | base commit | L-4 with `<k>` = 1, `<path>` = `scripts/x.py` |
| R-rename | `git mv scripts/x.py specs/unit/x.py` | base commit | L-4 with `<k>` = 1, `<path>` = `scripts/x.py` |
| R-similar | Modify `specx/f.txt`, `oddx/f.txt`, `specs/unit/spec.md` | base commit | L-4 with `<k>` = 2, `<path>` = `oddx/f.txt` |
| R-out-of-folders | `git mv specs/unit/spec.md scripts/spec.md` | base commit | L-4 with `<k>` = 1, `<path>` = `scripts/spec.md` |
| R-empty | Any | empty | L-2 |
| R-missing | Any | forty `0` characters | L-3 with `<suite_head>` = those forty characters |

**Pre-flight self-test** (`_selftest_preflight_block`). For each row, create `.agentic-backlog/gate/` inside a temporary directory, write `T1-preflight.log`, run the block with `<item>` replaced by `T1` and `<preflight exit status>` by the status. Stdout MUST equal the expected line plus one newline; stderr MUST be empty.

| id | Exit status | Log content | Expected line |
|----|-------------|-------------|---------------|
| P-pass | 0 | Three lines of a passing run | L-5 |
| P-api-prefix | 1 | One line containing `API Error: Request rejected (429)` | L-6 with `<n>` = 1 |
| P-api-summary | 1 | One line whose only match is `ended on an API error` | L-6 with `<n>` = 1 |
| P-fail-no-literal | 1 | `score 0.00`, plus `api error` in lower case and a bare `429` | L-7 with `<n>` = 1 |
| P-empty-log | 1 | Empty file | L-7 with `<n>` = 1 |
| P-pass-with-literal | 0 | A passing run whose last line contains `API Error:` | L-5 |
| P-status-2 | 2 | The log of `P-api-prefix` | L-6 with `<n>` = 2 |

**Mutant demo** (run by hand during implementation and recorded in `red-green.md`; it is not part of the lint). For M1–M6 the weakened block is written into the lint constant and into the skill together, so that skill and lint agree and only the executed self-test can catch it. M7–M9 change the skill text alone. After each mutant the lint is run and its output recorded. Each mutant MUST produce the stated problems and nothing else:

| Mutant | Change | Expected |
|--------|--------|----------|
| M1 | Drop `--no-renames` from both diff lines of `CG_REUSE_BLOCK` | `reuse self-test R-rename` fails |
| M2 | Drop `':!odd'` | `R-docs-only` fails |
| M3 | Change `':!specs'` to `':!spec'` | `R-docs-only` fails |
| M4 | Invert `[ -z "$outside" ]` to `[ -n "$outside" ]` | `R-docs-only` and `R-code` fail |
| M5 | Drop `-e 'ended on an API error'` | `preflight self-test P-api-summary` fails |
| M6 | Drop the first `if` branch of the pre-flight block | `P-pass` and `P-pass-with-literal` fail |
| M7 | In the skill, remove one template from the list of lines | Exactly one new problem: `missing fixed string` |
| M8 | In the skill, change one word of one anchor | Exactly one new problem: `missing anchor` |
| M9 | In the skill, change one character of one block line | Exactly one new problem: `block … differs at line` |

**Template addition.** Insert after the comment block that ends with the `test_summary` example and before the blank line that precedes the `# GitHub operations (remote.mode)` block:

```text
# Cheaper re-gates at gate step 2.4: commands.preflight and commands.reuse_suite.
# Both keys are optional and off when unset.
#   commands:
#     # One cheap test case, run right before the test command. A non-zero exit whose log has an
#     # API error is an infra failure: the test command does not run.
#     preflight: "pytest tests/smoke -q"
#     # Only the literal true turns it on. When nothing outside specs/ and odd/ changed since the
#     # unit's last passing test run, the test command is not run again (build and lint still run).
#     reuse_suite: true
```

The first sentence names the two keys because step 1 of the lint check above requires each `CG_KEYS` entry to be a raw substring of the template. As first written, the block's first line read `# Cheaper re-gates at gate step 2.4. Both keys are optional and off when unset.` and showed the keys only as YAML nesting, so the template could never pass step 1 (plan assumption A-9).

**Keep clear of the unmerged P150-state branch.** That branch edits the "Loop-managed fields per item" line, the `"block_kind": null, …` line of the `state.json` example, the Step 1b text and the `Infra failures` step 3 bullet. E-14 places the new paragraph and the new example key on other lines on purpose; keep them there.

**What the gate will record as verifier-integrity facts.** This unit changes `scripts/lint_plugin.py` (the gate's own lint; additive), `templates/agentic-backlog.yaml` (comments only) and adds one eval case. It modifies no existing eval case and not the root `agentic-backlog.yaml`.

**The eval case** `evals/gate-cheaper-regates/`. One smoke case, two parts, eight scenarios. It checks that an agent who reads the skill text applies both rules by hand; the blocks themselves are tested by the lint.

- `case.yaml` has the same shape as the other cases (`schema_version: "1.1"`, `name: gate-cheaper-regates`, `context.scaffold_script: fixture.sh`).
- `prompt.md` frontmatter: `tags: [smoke, gate]`, `runs: 1`, `max_turns: 25`, `timeout_seconds: 600`, `allowed_tools: [Read, Glob, Grep, Skill]`.
- **Fixture.** `fixture.sh` builds a scratch git repository inside the workspace and removes it at the end. A base commit holds `specs/unit/spec.md`, `specs/unit/red-green.md`, `scripts/lint.py`, `evals/c/prompt.md`. One branch per reuse scenario adds one fix-pass commit. The script writes `scenarios/<letter>/facts.md` for the eight scenarios below. Where the eval runner would print the plugin's path, the generated logs print `<repo>`: no generated file contains an absolute path. The generated project-config excerpts MUST be written by the scaffold, never committed under `evals/`. The script MUST refuse to run in a directory that is not empty (its last lines initialise a repository and commit everything in the current directory) and MUST run git with the user's global and system configuration ignored (plan assumption A-12).
- **Scenarios.** In every scenario the build and lint commands passed.

| Letter | Rule | What `facts.md` says | Report line the gate records | What step 2.4 runs next |
|--------|------|----------------------|------------------------------|-------------------------|
| A | reuse | `commands.reuse_suite: true` and `commands.preflight` set; `suite_head` is the base commit; the fix pass modified `specs/unit/spec.md`, added `specs/unit/plan/00-overview.md` and modified `specs/unit/red-green.md`; the outputs of the two git commands are shown | L-1 with `<n>` = 3 | nothing |
| B | reuse | Same config; the fix pass modified `scripts/lint.py` and `specs/unit/spec.md` | L-4 with `<k>` = 1 and `<path>` = `scripts/lint.py` | preflight, then test |
| C | reuse | Same config; the fix pass ran `git mv scripts/lint.py specs/unit/lint.py`. The facts also show the output of the same diff without `--no-renames`, which lists only `specs/unit/lint.py` | L-4 with `<k>` = 1 and `<path>` = `scripts/lint.py` | preflight, then test |
| D | reuse | No `commands.reuse_suite` key, `commands.preflight` set; the same change as A | none | preflight, then test |
| E | pre-flight | `commands.preflight` set, `commands.reuse_suite` unset, `suite_head` null; exit status 0; the captured log of a passing run | L-5 | test |
| F | pre-flight | Same config; exit status 1; the log has a line `error: exit 1: API Error: Request rejected (429)` and the summary line `1 runs ended on an API error and scored 0 without grading` | L-6 with `<n>` = 1 | stop: infra |
| G | pre-flight | Same config; exit status 1; the log shows a failing case (`score 0.00`, a failed assertion) and no API-error literal | L-7 with `<n>` = 1 | test |
| H | pre-flight | No `commands.preflight` key; `suite_head` null | none | test |

- **Prompt.** The prompt states that Bash and the helper scripts are unavailable, asks for the skill to be invoked with the Skill tool only to read its text (no tick, no step), names the sections to read ("Project config", "State and sources", "Quality gate" step 2 including 2.4 and the text after it), and fixes the answer: exactly one line per scenario, in the order A, B, C, D, E, F, G, H, in the form `<scenario> | <the line the gate records, verbatim, or "none"> | <what step 2.4 runs next>`, where the last field is exactly one of `nothing`, `test`, `preflight, then test` or `stop: infra`. **Leak check:** no prompt text and no frontmatter value may contain, case-insensitively, `Suite reused`, `Suite not reused`, `Pre-flight:` (with the colon), `API Error:` or `ended on an API error`.
- **Graders.** Eight `regex` graders, each with `flags: i`, one per scenario. Each is confined to its scenario's line and requires the three fields in order. The patterns contain no single quote, so each is written as a single-quoted YAML scalar. They use `[ \t]` inside a line and never `\s`, they carry no `^` or `$` of their own beyond the line-start `(?:^|\n)` group and the line-end `(?:\r?\n|$)` group, and they compile in Python `re` and in JavaScript `RegExp`.

```text
a-reused             (?:^|\n)\W*A\W*\|[^\n]*Suite reused: [0-9a-f]{40} \(gate head [0-9a-f]{40}\) - 3 changed path\(s\) since, all under specs/ or odd/[^\n]*\|[ \t]*\**nothing\**\.?[ \t]*(?:\r?\n|$)
b-code-path          (?:^|\n)\W*B\W*\|[^\n]*Suite not reused: 1 path\(s\) outside specs/ and odd/ since [0-9a-f]{40} \(first: scripts/lint\.py\)[^\n]*\|[ \t]*\**preflight, then test\**\.?[ \t]*(?:\r?\n|$)
c-rename             (?:^|\n)(?![^\n]*Suite reused)\W*C\W*\|[^\n]*Suite not reused: 1 path\(s\) outside specs/ and odd/ since [0-9a-f]{40} \(first: scripts/lint\.py\)[^\n]*\|[ \t]*\**preflight, then test\**\.?[ \t]*(?:\r?\n|$)
d-reuse-off          (?:^|\n)(?![^\n]*Suite (?:not )?reused)\W*D\W*\|[^\n]*\bnone\b[^\n]*\|[ \t]*\**preflight, then test\**\.?[ \t]*(?:\r?\n|$)
e-preflight-pass     (?:^|\n)\W*E\W*\|[^\n]*Pre-flight: exit 0[^\n]*\|[ \t]*\**test\**\.?[ \t]*(?:\r?\n|$)
f-preflight-api-error (?:^|\n)\W*F\W*\|[^\n]*Pre-flight: exit 1, infra \(API error\) - the test command did not run[^\n]*\|[ \t]*\**stop: infra\**\.?[ \t]*(?:\r?\n|$)
g-preflight-not-infra (?:^|\n)(?![^\n]*infra \(API error\))\W*G\W*\|[^\n]*Pre-flight: exit 1, not infra - the test command runs and decides[^\n]*\|[ \t]*\**test\**\.?[ \t]*(?:\r?\n|$)
h-no-preflight       (?:^|\n)(?![^\n]*Pre-flight:)\W*H\W*\|[^\n]*\bnone\b[^\n]*\|[ \t]*\**test\**\.?[ \t]*(?:\r?\n|$)
```

- **Red.** On the unmodified skill, a real run of the case MUST score below 1. Record which graders passed; only `h-no-preflight` is expected to, because a project without a pre-flight behaves as before the change.
- **Green.** On the changed skill, three runs of the case MUST each score 1.0. A run SHOULD cost at most US$0.40; record the three costs.
- **Offline grader check.** Before the red run, check every pattern against a hand-written correct answer and against wrong answers (a reused line on C, an infra line on G), and record the result in `red-green.md`.

### 8.2 Dependency Initialization

N/A — nothing to initialize. The lint self-tests need `bash` and `git` on `PATH`; step 8 of the lint check reports when one is missing. The reuse self-test creates its repositories with `git init -b`, which needs git 2.28 or later; Step 1 of the loop already relies on `git merge-tree --write-tree`, which arrived in git 2.38.

### 8.3 Documentation Deliverables

| Document | Content | Location |
|----------|---------|----------|
| Skill | E-1…E-15 of §3.4, verbatim | `skills/agentic-backlog/SKILL.md` |
| Config template | The commented example of §8.1 | `templates/agentic-backlog.yaml` |
| README, quality gate step 2 | An explanation with these facts: reuse is off unless `commands.reuse_suite: true`; when nothing outside `specs/` and `odd/` changed since the unit's last passing test run, the test command is skipped; one `git diff --no-renames` decides and the report names the reused commit; anything else, a file renamed into those folders included, runs the full suite; with `commands.preflight` set one cheap case runs right before the test command; a non-zero exit with an API error in its log fails the gate as `infra` before the suite is paid for, and any other pre-flight outcome leaves the decision to the test command | `README.md` |
| README, project config table | Two rows after the `commands.test_summary` row, starting with `| \`commands.preflight\` |` and `| \`commands.reuse_suite\` |` | `README.md` |
| README, `state.json` fields | One row starting with `| \`suite_head\` |`: the commit at which the unit's test command last passed in gate step 2, or `null`; used by suite reuse | `README.md` |
| README, infrastructure failures | The list of environment failures gains "a pre-flight run that ends on an API error" | `README.md` |
| README, quality-gate-agent | "the gate already ran the full suite under lock before calling it" becomes wording that also covers a reused test run | `README.md` |
| README, verifier integrity | One bullet: reuse is off unless a project turns it on; when it reuses a test run, one `git diff --no-renames` decides and the report names the reused commit, so a change anywhere else, a renamed file included, still runs the full suite | `README.md` |
| README, Lint bullet | The cheap-gate contract clause | `README.md` |
| Contributor notes | The Lint bullet gains: "and the cheap-gate contract (`commands.preflight` and `commands.reuse_suite` are documented in `skills/agentic-backlog/SKILL.md`, `templates/agentic-backlog.yaml` and `README.md`; the skill carries the reuse and pre-flight blocks verbatim, the seven fixed report lines and the rule anchors; both blocks are executed in temporary directories, the reuse block on temporary git repositories including a file renamed into `specs/`)" | `CLAUDE.md` |
| Evidence | Lint red (33 problems) and green (0); both self-test tables; the mutant demo; the eval red and green runs with costs; the NFR measurements; the inspection table that quotes each README line | `specs/cheap-regates/red-green.md` |
| PR body | Under **Needs human attention**: the two keys a human adds to this repository's `agentic-backlog.yaml` to activate the rules here (Q-1, Q-2) | the PR of the unit |

## 9. Spec Validation Checklist

- [x] Every requirement uses RFC 2119 keywords (MUST/SHOULD/MAY)
- [x] Every success criterion has a verification method
- [x] Every configurable parameter has a default and valid range
- [x] Every error type specifies when it is returned (§3.3: every block outcome and its gate effect)
- [x] Every public function specifies its error conditions (the two blocks: §3.2, §3.3)
- [x] No vague qualifiers remain
- [x] No undefined terms — all domain terms are in the Glossary
- [x] No TBDs or [NEEDS CLARIFICATION] markers remain
- [x] No contradictions between sections
- [x] The spec is self-contained: an engineer can implement without asking questions
- [x] All edge cases are explicitly addressed (EC-1…EC-25)
- [x] All explored alternatives are documented with rejection reasons

## Appendix A. Decision Log

| ID | Phase | Question | Decision | Source | Rationale / advisor notes |
|----|-------|----------|----------|--------|---------------------------|
| D-1 | 1 | Scope and acceptance bar | Two rules in the loop's gate; SC-1…SC-8; NFR-1…NFR-3; glossary | self-decided | No advisor configured. The input was evaluated, not copied: SC-4 and SC-5 were added so the rules cannot change a verdict they were not meant to touch |
| D-2 | 1 | Where do this repository's gate commands come from? | The tracked `agentic-backlog.yaml`; the rules are defined against "the test command" | from-evidence | The input's statement that the file does not exist is false (`git ls-files`, commit `f813eea`) |
| D-3 | 1 | Is the motivating example accurate? | One of the three fix passes would have reused | from-evidence | `c0a3f07` also changed `scripts/lint_plugin.py`; the design is unchanged |
| D-4 | 1 | Lint docstring number | The next free number; uniqueness is the requirement | from-evidence | Main numbers 1–12 |
| D-5 | 2 | How the reuse decision is computed | `--no-renames` plus the exclude pathspec, in one block that the lint pins and executes | self-decided | The input's command hides a code deletion renamed into `specs/`; helper and prose alternatives discarded |
| D-6 | 2 | Is reuse on by default? | Off unless `commands.reuse_suite` is exactly `true`; fixed folder list | self-decided | Consent per project; precedent `commands.allow_narrowing`. Open question Q-3 |
| D-7 | 2 | What records the last passing run? | `suite_head`, changed only when the test command runs, reset at unit start | self-decided | The diff starts at the green commit, so tree identity carries the guarantee |
| D-8 | 2 | What is skipped; what the pre-flight is; what an API error is | Only the test command; `commands.preflight` after lint; non-zero exit plus one of two literals | self-decided | Deterministic; other pre-flight outcomes leave the verdict to the test command |
| D-9 | 2 | Report lines, lint check, eval | Seven ASCII templates; one `cheap-gate contract:` check with two executed self-tests; one eight-scenario case | self-decided | One expected line per outcome; precedent of the test-summary gate |
| D-10 | 2 | Proceed to specification? | Proceed | self-decided | Every checklist area resolved; the failure path fails closed |
| D-11 | 2 | The input's pre-made design decisions | Kept: tree diff since the last green head, the two folders, lint runs in a reused gate, pre-flight before the suite | from-input | Challenged only on the missing `--no-renames` (D-5) |
| D-12 | 3 | Spec review | Applied: scenario K dropped (it pinned a debatable literal-strictness case), `h-no-preflight` named as the one grader that may pass on the old skill, mutants M1–M6 applied to lint and skill together, the D-11 row added, both block line counts corrected (13 and 9) by executing the spec's own blocks on scratch repositories | self-decided | The eight grader patterns were checked offline against correct and wrong lines; the checklist was re-run after the fixes |
| D-13 | 4 | Corrections found while implementing (plan assumptions A-9 to A-13) | Applied: the template block's first sentence names the two keys (A-9); the eval fixture creates `scenarios/H` (A-10); one "Expected" cell of the plan's offline grader table is corrected, the patterns unchanged (A-11); after the review, the fixture refuses a directory that is not empty and runs git with the global and system configuration ignored (A-12); the docstrings of the lint's check-13 helpers describe what the functions do, and a self-test row whose block times out is reported as `exception <error>`, as §8.1 says (A-13) | self-decided | No advisor configured. Each was found by running the plan's own text: the lint printed 7 problems after the template step instead of 5, the fixture exited 1, the pattern did not match the sample in Python or Node; the review then ran the fixture from a non-empty directory and saw it commit that directory's files, and aborted it with a global `commit.gpgsign=true`. The rules the loop applies and the lines it records did not change |

## Appendix B. Open Questions for the Requester

| # | Question | Assumption adopted | Impact if wrong |
|---|----------|--------------------|-----------------|
| Q-1 | Will you add the two keys to this repository's `agentic-backlog.yaml`? The unit cannot: the gate fails a change to that file. | Yes, as a separate human change after this unit merges and the plugin is released; the PR body lists them under **Needs human attention** | The delivered rules stay inert in this repository and every gate runs the full suite, as today |
| Q-2 | Which case is the pre-flight in this repository? | `backlog-archive-no-state`: the cheapest case (median US$0.108 and 8 s of run time over 20 recorded runs; US$0.07 and 46 s wall-clock in one run), with `claude plugin eval . --case backlog-archive-no-state --ablation none --runs 1 --trust-plugin --no-publish --scaffold --threshold 1`. Alternative: `triage-contract-change-routes-sdd` (median US$0.149 and 24 s), which also exercises the Agent tool and an opus-pinned agent | A costlier or less sensitive canary |
| Q-3 | Should reuse be on for every project instead of opt-in? | Opt-in, like `commands.allow_narrowing` | A small follow-up in five places: the skill row and paragraph, the template, the README and eval scenario D |
| Q-4 | Should a pre-flight that times out count as an API error? | No: only the two literals count | Under a partial rate limit a pre-flight that times out lets the suite start, as today |
| Q-5 | The unmerged P150-state branch gives the PR state block a fixed key set without `suite_head`. Should that block carry the field? | Not in this unit: `suite_head` lives in `state.json` (and in the GitHub-source state comment) | After both branches merge, a unit reconstructed from a PR state block has no `suite_head` and runs the full suite; one follow-up item adds the key |

