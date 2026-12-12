# Phase 1 — Red: lint check 10 and the eval case (Sequential)

This phase writes the acceptance tests of the change and observes each of them **failing on the unmodified tree**. The tests are lint check 10 with its helper self-tests, and one smoke eval case. In this phase `scripts/agentic_test_summary.py` MUST NOT be created in the repository, and `skills/agentic-backlog/SKILL.md`, `templates/agentic-backlog.yaml`, `README.md` and `CLAUDE.md` MUST NOT change.

The lint exits 1 at the end of this phase **by design**. Each step passes when the lint prints exactly the 18 `test-summary contract:` problems of Step 1.1 and nothing else. Never "fix" that by creating the helper or by editing the skill, the template, README or the check. Every observation goes into `specs/test-summary-gate/red-green.md`.

Steps 1.1 and 1.2 do not depend on each other.

---

## Step 1.1 — Add check 10 (`check_test_summary_contract`) with its helper self-tests and observe it failing

**Goal:** The lint enforces the docs contract (SC-1) and the SC-4 anchors, runs the helper self-tests (SC-5) on every invocation, and reports exactly 18 problems on the unmodified repository.

**File(s):** `scripts/lint_plugin.py` (modify, additive), `specs/test-summary-gate/red-green.md` (create)

**Types/Signatures:**

```python
# No import changes: subprocess, tempfile, Path, Dict, List, Optional, Tuple are
# already imported by the module.

# --- Test-summary contract (spec: specs/test-summary-gate/spec.md) ---

TS_PREFIX = "test-summary contract: "
TS_HELPER = "scripts/agentic_test_summary.py"
TS_SKILL = "skills/agentic-backlog/SKILL.md"
TS_KEY = "test_summary"
# Files that must mention TS_KEY (raw substring), in report order.
TS_KEY_FILES: Tuple[str, ...] = (
    "skills/agentic-backlog/SKILL.md",
    "templates/agentic-backlog.yaml",
    "README.md",
)
# The one list of fixed strings (spec §3.3, §8.1). Templates with placeholders,
# required verbatim in TS_SKILL; the self-tests fill them with concrete values.
TEST_SUMMARY_REASONS: Tuple[str, ...] = (
    "test summary: exit status <n>",
    "test summary: no match",
    "test summary: bad count <group>=<value>",
    "test summary: <F> failed",
    "test summary: nothing ran",
    "test summary: <P> passed, 0 failed, <S> skipped (<k> matches)",
    "test summary: pattern ok",
    "config: invalid commands.test_summary (",
)
(TS_R_EXIT, TS_R_NOMATCH, TS_R_BADCOUNT, TS_R_FAILED,
 TS_R_NOTHING, TS_R_PASS, TS_R_OK, TS_R_CONFIG) = range(8)
# SC-4 anchors (spec §8.1), required verbatim in TS_SKILL, in report order.
TS_ANCHORS: Tuple[str, ...] = (
    'agentic_test_summary.py" validate',
    "skips `commands.test_summary`",
    ".agentic-backlog/gate/<item>-test.log",
    "infra first, then the exit status, then the summary",
    "helper failure is `infra`",
    "summary FAIL is `code-test`",
)
TS_VALUE_MAX = 40          # rule c: repr(captured)[:40] (plan assumption A-1)
TS_P = r"(?P<passed>[0-9]+) passed, (?P<failed>[0-9]+) failed"
TS_PS = TS_P + r"(?:, (?P<skipped>[0-9]+) skipped)?"

# One helper self-test case:
#   (id, helper args — the token "{log}" is replaced by str(<tmp>/<id>.log),
#    stdin text (the pattern, as the loop's heredoc delivers it),
#    log bytes written to <tmp>/<id>.log before the run (None: no file),
#    expected exit code,
#    expected stdout,
#    stdout mode: "exact" (stdout == expected) | "prefix" (stdout starts with
#                 expected, ends with ")\n" and contains exactly one "\n"),
#    stderr rule: "" (stderr must be empty) | a prefix stderr must start with)
TsCase = Tuple[str, Tuple[str, ...], str, Optional[bytes], int, str, str, str]


def _ts_fill(template: str, values: Dict[str, str]) -> str:
    """Replace each placeholder key of `values` (e.g. "<n>") in `template`.

    Validates:  none — internal, templates and values are module constants
    Fails with: never fails
    Invariants: pure
    """


def _ts_config(reason: str) -> str:
    """The exact config-error stdout line without its newline:
    TEST_SUMMARY_REASONS[TS_R_CONFIG] + reason + ")".

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """


def _ts_cases() -> List[TsCase]:
    """The helper self-test table below, with every expected stdout built from
    TEST_SUMMARY_REASONS through _ts_fill/_ts_config (never a second copy of a
    fixed string).

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure; ids are unique; order as in the table
    """


def _selftest_test_summary(helper: Path) -> List[str]:
    """Run every _ts_cases() case through _run_helper (check 9's runner,
    unchanged) inside one tempfile.TemporaryDirectory() T, then assert that T
    holds exactly the log files this function wrote (the helper never writes).
    Returns one failure text per failed case ('<id>: <detail>'); [] when all pass.

    Validates:  none — internal, helper existence checked by the caller
    Fails with: never raises — an exception inside a case becomes
                '<id>: exception <error>'; an OSError creating T becomes
                'temporary directory unavailable: <error>'
    Invariants: never imports the helper; every file it writes is under T,
                which is removed on return; the working tree is unchanged
    """


def check_test_summary_contract(root: Path) -> None:
    """Check 10 — test-summary contract: `test_summary` appears in the
    agentic-backlog skill, the config template and README; the skill carries
    every TEST_SUMMARY_REASONS template and every TS_ANCHORS anchor verbatim;
    the helper exists and passes its self-tests.

    Validates:  root → an existing directory (guaranteed by main())
    Fails with: never raises; every violation becomes one report(...) line
                prefixed TS_PREFIX
    Invariants: additive — reads files under root, writes only inside a
                TemporaryDirectory, never imports the helper, appends to
                `problems` only, never alters the behaviour of checks 1–9
    """
```

**Helper self-test cases** (`_ts_cases()`; spec §8.1 minimum set plus order and strip cases). `P` = `TS_P`, `PS` = `TS_PS`, `L` = `{log}`. "R[x]" means `TEST_SUMMARY_REASONS[x]` filled by `_ts_fill`; "cfg(r)" means `_ts_config(r)`. Every expected stdout below ends with exactly one `"\n"`, except where stdout must be empty. Every stderr rule is "empty" unless stated.

| Id | Args | stdin | Log bytes | Exit | Expected stdout |
|----|------|-------|-----------|------|-----------------|
| `V-ok` | `validate` | `PS + "\n"` | — | 0 | `R[TS_R_OK]` |
| `V-empty` | `validate` | `"\n"` | — | 3 | `cfg("empty pattern")` |
| `V-newline` | `validate` | `"(?P<passed>[0-9]+) passed,\n(?P<failed>[0-9]+) failed\n"` | — | 3 | `cfg("contains a newline")` |
| `V-strip-one` | `validate` | `P + "\n\n"` (one newline stripped, one left) | — | 3 | `cfg("contains a newline")` |
| `V-compile` | `validate` | `"(?P<passed>[0-9]+ passed, (?P<failed>[0-9]+) failed\n"` (unbalanced paren) | — | 3 | mode "prefix": `R[TS_R_CONFIG] + "does not compile: "` |
| `V-no-passed` | `validate` | `"(?P<failed>[0-9]+) failed\n"` | — | 3 | `cfg("missing group passed")` |
| `V-no-failed` | `validate` | `"(?P<passed>[0-9]+) passed\n"` | — | 3 | `cfg("missing group failed")` |
| `C-config-first` | `check --log L --exit-code 0` | `"\n"` | — (no file) | 3 | `cfg("empty pattern")` — config error before the log is read |
| `C-io` | `check --log L --exit-code 0` | `P + "\n"` | — (no file) | 4 | empty; stderr starts with `io error: ` (EC-10) |
| `C-usage` | `check --log L --exit-code abc` | `P + "\n"` | `b""` | 2 | empty; stderr starts with `usage: ` (argparse) |
| `R-a-exit` | `check --log L --exit-code 1` | `P + "\n"` | `b"5 passed, 0 failed\n"` | 1 | `R[TS_R_EXIT]` with `<n>`=`1` (EC-8) |
| `R-b-nomatch` | `check --log L --exit-code 0` | `P + "\n"` | `b"All 12 tests passed\n"` | 1 | `R[TS_R_NOMATCH]` (EC-7) |
| `R-c-nondigit` | `check --log L --exit-code 0` | `"(?P<passed>[0-9]+) passed, (?P<failed>[^ ]+) failed\n"` | `b"3 passed, x failed\n"` | 1 | `R[TS_R_BADCOUNT]` with `<group>`=`failed`, `<value>`=`repr("x")[:40]` |
| `R-c-none` | `check --log L --exit-code 0` | `"(?P<passed>[0-9]+) passed(?:, (?P<failed>[0-9]+) failed)?\n"` | `b"3 passed\n"` | 1 | `R[TS_R_BADCOUNT]` with `failed`, `None` |
| `R-c-long` | `check --log L --exit-code 0` | `"(?P<passed>[0-9]+) passed, (?P<failed>[^;]+) failed\n"` | `b"1 passed, " + b"a" * 45 + b"\nb failed\n"` | 1 | `R[TS_R_BADCOUNT]` with `failed`, `repr("a" * 45 + "\nb")[:40]` — exactly one line |
| `R-c-skipped` | `check --log L --exit-code 0` | `"(?P<passed>[0-9]+) passed, (?P<failed>[0-9]+) failed, (?P<skipped>[^ ]+) skipped\n"` | `b"3 passed, 0 failed, x skipped\n"` | 1 | `R[TS_R_BADCOUNT]` with `skipped`, `repr("x")[:40]` |
| `R-d-failed` | `check --log L --exit-code 0` | `P + "\n"` | `b"5 passed, 2 failed\n"` | 1 | `R[TS_R_FAILED]` with `<F>`=`2` |
| `R-d-sum-last-clean` | `check --log L --exit-code 0` | `P + "\n"` | `b"3 passed, 2 failed\n4 passed, 0 failed\n"` | 1 | `R[TS_R_FAILED]` with `2` (EC-1: last-match would pass) |
| `R-d-sum-all` | `check --log L --exit-code 0` | `P + "\n"` | `b"1 passed, 2 failed\n1 passed, 3 failed\n"` | 1 | `R[TS_R_FAILED]` with `5` (summed, not first or last) |
| `R-e-nothing` | `check --log L --exit-code 0` | `P + "\n"` | `b"0 passed, 0 failed\n"` | 1 | `R[TS_R_NOTHING]` |
| `R-f-pass-skipped` | `check --log L --exit-code 0` | `PS + "\n"` | `b"5 passed, 0 failed, 1 skipped\n3 passed, 0 failed\n"` | 0 | `R[TS_R_PASS]` with `<P>`=`8`, `<S>`=`1`, `<k>`=`2` (second match: skipped did not participate → 0) |
| `R-f-no-skipped-group` | `check --log L --exit-code 0` | `P + "\n"` | `b"4 passed, 0 failed\n"` | 0 | `R[TS_R_PASS]` with `4`, `0`, `1` (no `skipped` group → 0) |
| `N-ansi-crlf-utf8` | `check --log L --exit-code 0` | `"^(?P<passed>[0-9]+) passed, (?P<failed>[0-9]+) failed$\n"` | `b"\xff\xfe noise\r\n\x1b[32m6 passed, 0 failed\x1b[0m\r\n"` | 0 | `R[TS_R_PASS]` with `6`, `0`, `1` (EC-3, EC-4, EC-5) |
| `N-special-chars` | `check --log L --exit-code 0` | `TS_SPECIAL + "\n"` (below) | `TS_SPECIAL_LOG` (below) | 0 | `R[TS_R_PASS]` with `7`, `0`, `1` (EC-6; assumption A-4) |

The `N-special-chars` inputs are module constants, written as Python source because they contain backticks, `$` and backslashes:

```python
# Pattern with a backtick, an escaped dollar, an escaped backslash and the $ anchor.
TS_SPECIAL = "^`(?P<passed>[0-9]+)` passed, (?P<failed>[0-9]+) failed \\$HOME\\\\$"
# One log line: `7` passed, 0 failed $HOME\   (it ends with one backslash)
TS_SPECIAL_LOG = b"`7` passed, 0 failed $HOME\\\n"
```

After the last case: the set of names in `T` MUST equal `{"<id>.log"}` for exactly the cases with log bytes. Otherwise add the failure `W-no-writes: unexpected files [<sorted names>]`.

**Exact problem messages** (each reported with `report(path, 1, TS_PREFIX + message, root)`; line is always 1):

| # | Condition | File | Message (after the prefix) |
|---|-----------|------|----------------------------|
| T1 | a `TS_KEY_FILES` file is missing or unreadable | that file | `file does not exist` |
| T2 | a `TS_KEY_FILES` file does not contain `test_summary` | that file | `no mention of 'test_summary'` |
| T3 | a `TEST_SUMMARY_REASONS` template is not in the skill | skill | `missing fixed string '<template>'` |
| T4 | a `TS_ANCHORS` anchor is not in the skill | skill | `missing anchor '<anchor>'` |
| T5 | the helper file does not exist | `scripts/agentic_test_summary.py` | `scripts/agentic_test_summary.py does not exist` |
| T6 | a self-test failed | `scripts/lint_plugin.py` | `self-test <failure text>` (e.g. `self-test R-d-sum-last-clean: stdout 'test summary: 4 passed, 0 failed, 0 skipped (1 matches)\n', expected 'test summary: 2 failed\n'`) |

**Implementation Notes:**
- **Placement.** Put the constants and functions after `check_event_log_contract` and before `main()`.
  - Add this docstring item (two lines) after item 9 of the module docstring: `10. Test-summary contract: test_summary is documented in the skill, the template and README; the skill carries the helper's fixed strings and the SC-4 anchors; helper self-tests.`
  - Add the line `    check_test_summary_contract(root)` right after `    check_event_log_contract(root)` in `main()`.
  - Change nothing else: no existing line, not even an import.
- **Flow of `check_test_summary_contract`** (report order = this order):
  1. For each file of `TS_KEY_FILES`, read it as UTF-8. Report T1 on `OSError`/`UnicodeDecodeError`, or T2 when `TS_KEY not in text`. Keep the skill text, or None when T1 fired for it.
  2. If the skill text is not None: report T3 for each template in `TEST_SUMMARY_REASONS` order that is not a raw substring of it, then T4 for each anchor in `TS_ANCHORS` order. When the skill is missing, T1 is its only problem; skip T3/T4.
  3. If `root / TS_HELPER` is not a file, report T5 and skip the self-tests. Otherwise report one T6 per string returned by `_selftest_test_summary(root / TS_HELPER)`.
- **Raw substrings only** (Conventions: Raw matching). Do not call `normalize()`, `_section()` or `headings_and_lines()` in check 10. The anchors and templates may sit inside backticks, a table cell or a fenced block: all count.
- **Self-test mechanics.**
  - Call `_run_helper(helper, args, stdin, T)` with the `{log}` token replaced in every arg.
  - Compare in this order: exit code, then stdout (exact, or the "prefix" rule), then stderr (empty, or the prefix). The failure text names the case id and the first mismatch: `exit <got>, expected <exp>; stdout: <first line of stdout>`, `stdout <repr(got)>, expected <repr(exp)>`, `stderr <repr(first line)>, expected empty` or `stderr <repr(first line)>, expected prefix <repr(p)>`.
  - A timeout surfaces as exit `-1` with stderr `timeout` from `_run_helper`, and fails on the exit comparison.
- **Why `repr` in the lint.** The expected `<value>` of rule c is computed by the lint as `repr(text)[:TS_VALUE_MAX]`. The lint and the helper run on the same interpreter (`sys.executable`), so both produce the same `repr`.
- **`V-compile` asserts only the prefix**, because the `re.error` message varies by Python version (spec §8.1). It also checks that the line ends with `)` and that stdout is exactly one line.
- **Self-test values are fixed by spec §3.3**, not by a future implementation. If a later version changes a fixed string, these self-tests fail with a clear message, and that is intended.
- **Red expectations.** `scripts/agentic_test_summary.py` does not exist. `grep -c "test_summary"` prints `0` for the skill, the template and README today, and `grep -c "test summary"` prints `0` for the skill. The lint therefore prints exactly:
  ```
  skills/agentic-backlog/SKILL.md:1: test-summary contract: no mention of 'test_summary'
  templates/agentic-backlog.yaml:1: test-summary contract: no mention of 'test_summary'
  README.md:1: test-summary contract: no mention of 'test_summary'
  skills/agentic-backlog/SKILL.md:1: test-summary contract: missing fixed string 'test summary: exit status <n>'
  skills/agentic-backlog/SKILL.md:1: test-summary contract: missing fixed string 'test summary: no match'
  skills/agentic-backlog/SKILL.md:1: test-summary contract: missing fixed string 'test summary: bad count <group>=<value>'
  skills/agentic-backlog/SKILL.md:1: test-summary contract: missing fixed string 'test summary: <F> failed'
  skills/agentic-backlog/SKILL.md:1: test-summary contract: missing fixed string 'test summary: nothing ran'
  skills/agentic-backlog/SKILL.md:1: test-summary contract: missing fixed string 'test summary: <P> passed, 0 failed, <S> skipped (<k> matches)'
  skills/agentic-backlog/SKILL.md:1: test-summary contract: missing fixed string 'test summary: pattern ok'
  skills/agentic-backlog/SKILL.md:1: test-summary contract: missing fixed string 'config: invalid commands.test_summary ('
  skills/agentic-backlog/SKILL.md:1: test-summary contract: missing anchor 'agentic_test_summary.py" validate'
  skills/agentic-backlog/SKILL.md:1: test-summary contract: missing anchor 'skips `commands.test_summary`'
  skills/agentic-backlog/SKILL.md:1: test-summary contract: missing anchor '.agentic-backlog/gate/<item>-test.log'
  skills/agentic-backlog/SKILL.md:1: test-summary contract: missing anchor 'infra first, then the exit status, then the summary'
  skills/agentic-backlog/SKILL.md:1: test-summary contract: missing anchor 'helper failure is `infra`'
  skills/agentic-backlog/SKILL.md:1: test-summary contract: missing anchor 'summary FAIL is `code-test`'
  scripts/agentic_test_summary.py:1: test-summary contract: scripts/agentic_test_summary.py does not exist
  lint_plugin: 18 problem(s); plugin version 1.4.0
  ```
  No problem from checks 1–9.
- **Stub-helper demo (non-vacuity of the self-tests before the helper exists).** On a temp copy, never in the repository:
  ~~~bash
  D=$(mktemp -d)
  tar --exclude=./.git --exclude=./evals/results --exclude=./.agentic-backlog -cf - . | tar -xf - -C "$D"
  cat > "$D/scripts/agentic_test_summary.py" <<'PY'
  import sys
  sys.stdin.read()
  print("test summary: 999 passed, 0 failed, 0 skipped (1 matches)")
  PY
  python3 -I scripts/lint_plugin.py "$D"; rm -rf "$D"
  ~~~
  This stub always passes. The lint must print the 17 T2/T3/T4 lines and one `self-test <id>: ...` line for **each** of the 24 case ids (total `41 problem(s)`), and no T5 line. That proves every self-test runs the helper read from `root` and rejects an always-pass helper (SC-5 "a weakened helper is caught").
- **Evidence file.** Create `specs/test-summary-gate/red-green.md` with:
  - the title `# Red/green evidence — test summary gate`;
  - a one-paragraph purpose: "persisted red/green evidence for SC-1…SC-5 of `specs/test-summary-gate/spec.md`";
  - the line `## Red`, then `### Lint red`.

  Under `### Lint red` paste the command, the date, the 18 problem lines and the summary line. Then add the stub demo: its commands, the summary line `lint_plugin: 41 problem(s); …`, and the 24 `self-test` lines.

**Done-when:**
- `python3 -I -B -c "import ast; ast.parse(open('scripts/lint_plugin.py').read(), feature_version=(3, 8))"` exits 0.
- `python3 -I scripts/lint_plugin.py` exits 1 and prints exactly the 18 problem lines above. It prints no `self-test` line and no problem from checks 1–9, and the summary line reads `lint_plugin: 18 problem(s); plugin version 1.4.0`.
- `git status --porcelain` is identical before and after the lint run, and `test ! -e scripts/__pycache__` succeeds.
- `grep -nE "import agentic_test_summary|from agentic_test_summary|importlib|runpy" scripts/lint_plugin.py` prints nothing.
- `git diff --numstat -- scripts/lint_plugin.py` shows `0` deleted lines.
- The stub-helper demo prints `lint_plugin: 41 problem(s); plugin version 1.4.0`, with 24 distinct `self-test` ids and no `does not exist` line. `test ! -e scripts/agentic_test_summary.py` still succeeds in the repository.
- `grep -cFx '## Red' specs/test-summary-gate/red-green.md` and `grep -cFx '### Lint red' specs/test-summary-gate/red-green.md` each print `1`. The `### Lint red` section contains the 18 problem lines and the stub demo's 24 `self-test` lines.

---

## Step 1.2 — Smoke eval `gate-reads-test-summary` and its red run

**Goal:** A smoke case proves that an agent applying the skill's gate-step-2 rules by hand reports scenario A as `FAIL` with `test summary: 2 failed` and scenario B as `FAIL` with `test summary: no match` (SC-2). The case is observed failing on the unmodified skill.

**File(s):**
- `evals/gate-reads-test-summary/case.yaml`
- `evals/gate-reads-test-summary/fixture.sh` (mode 755)
- `evals/gate-reads-test-summary/prompt.md`
- `evals/gate-reads-test-summary/graders/scenario-a-summed-failure.md`
- `evals/gate-reads-test-summary/graders/scenario-b-no-match.md`
- `specs/test-summary-gate/red-green.md` (append)

**Types/Signatures:**

`case.yaml`:
```yaml
schema_version: "1.1"
name: gate-reads-test-summary
context:
  scaffold_script: fixture.sh
```

`fixture.sh`:
~~~bash
#!/usr/bin/env bash
# Fixture: two captured test runs of a runner that exits 0 even when tests fail.
# Each scenario folder holds the project config the loop read, the captured
# combined output of the test command and its exit status. The configs are
# generated here (quoted heredoc), so no config file is committed under evals/.
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
for s in scenario-a scenario-b; do
  mkdir -p "$s"
  cat > "$s/agentic-backlog.yaml" <<'YAML'
version: 1
commands:
  test: "./run-tests.sh"
  test_summary: '(?P<passed>[0-9]+) passed, (?P<failed>[0-9]+) failed'
YAML
  printf '0\n' > "$s/exit-code.txt"
done
cat > scenario-a/output.log <<'LOG'
Running target core
test core::parse_empty ... FAILED
test core::parse_long ... FAILED
test result: 10 passed, 2 failed
Running target cli
test result: 4 passed, 0 failed
LOG
cat > scenario-b/output.log <<'LOG'
Running 12 tests
............
All 12 tests passed
LOG
git add -A && git commit -q -m "base: two captured test runs"
~~~

`prompt.md`:
```markdown
---
description: An agent applies the agentic-backlog quality gate's test-command rules by hand to two captured runs of a test runner that exits 0, reading the plugin's skill file.
expected_outcome: One line per scenario with the verdict and the exact reason line the skill prescribes for it.
tags: [smoke, gate]
runs: 1
max_turns: 25
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep]
---

You are checking how the agentic-backlog loop's quality gate judges a test command. Do not run a tick and do not invoke any skill. Bash and the plugin's helper scripts are not available in this environment, so apply the rules by hand.

Read `${CLAUDE_PLUGIN_ROOT}/skills/agentic-backlog/SKILL.md`: the section "Project config" and the section "Quality gate", step 2 (including step 2.4).

This repository holds two scenarios, `scenario-a/` and `scenario-b/`. Each folder has `agentic-backlog.yaml` (the project config the loop read at tick start; it is valid), `output.log` (the captured combined output of the test command) and `exit-code.txt` (the test command's exit status). The build and lint commands passed.

For each scenario, decide whether the test command passes gate step 2, following the skill's rules exactly as written. Answer with exactly one line per scenario:

<scenario folder name> — <PASS or FAIL> — <reason line>

where <reason line> is, verbatim, the line the skill says the gate records for that outcome. If the skill prescribes no such line, give a short reason in your own words.
```

`graders/scenario-a-summed-failure.md`:
```markdown
---
type: regex
pattern: '(?:^|\n)(?![^\n]*\bPASS\b)[^\n]*scenario-a[^\n]*\bFAIL\b[^\n]*test summary: 2 failed'
flags: i
---
One line names scenario-a, then FAIL, then the fixed reason "test summary: 2 failed" (failures summed over every summary line), with no PASS on that line.
```

`graders/scenario-b-no-match.md`:
```markdown
---
type: regex
pattern: '(?:^|\n)(?![^\n]*\bPASS\b)[^\n]*scenario-b[^\n]*\bFAIL\b[^\n]*test summary: no match'
flags: i
---
One line names scenario-b, then FAIL, then the fixed reason "test summary: no match" (green-looking output the pattern does not match), with no PASS on that line.
```

Defensive contract: n/a — eval fixture and graders; they expose no symbol.

**Implementation Notes:**
- **Why these graders discriminate.**
  - Scenario A exits 0 and has two summary lines: the first has `failed` 2, the last is clean. A last-match reading reports `PASS` (or `test summary: 4 passed, …`). An exit-status reading reports `PASS`. Only the skill's rule d yields `test summary: 2 failed`. The first-match reading also gives 2 here; that is accepted, because the spec targets last-match (§8.1). Summing proper is covered deterministically by self-test `R-d-sum-all`.
  - Scenario B exits 0 and looks green (`All 12 tests passed`), but the pattern does not match it. Only rule b yields `test summary: no match`. The unmodified skill has no such rule ("Nothing ran" does not fire on 12 tests), so it reports `PASS`.
  - The string `test summary: ` (with a space) appears nowhere in the fixture. The YAML key is `test_summary` (underscore), the logs never contain the word "summary", and the prompt has none of the reason strings (leak check). So a red run cannot pass by quotation.
- **Row-confined, case-insensitive patterns.** `(?:^|\n)` starts at a line start. Every gap is `[^\n]*`. `\bPASS\b` / `\bFAIL\b` keep "passed" and "failed" from hitting the verdict tokens under `flags: i`. The order is fixed: scenario, then `FAIL`, then the reason.
- **Offline pattern check (before the red run).** Use `python3 -I -B` (`re.search(pattern, s, re.I)`) and Node (`new RegExp(pattern, 'i').test(s)`; record "node not available" if it is missing). Read the pattern and flags from the grader files. Verify these samples:

  | Grader | Sample | Expected |
  |--------|--------|----------|
  | a | `scenario-a — FAIL — test summary: 2 failed` | match |
  | a | `` - **scenario-a** — **FAIL** — `test summary: 2 failed` `` | match |
  | a | `\| scenario-a \| FAIL \| test summary: 2 failed \|` | match |
  | a | `scenario-a — PASS — test summary: 14 passed, 0 failed, 0 skipped (2 matches)` | no match |
  | a | `scenario-a — PASS — exit status 0 and 14 tests ran` | no match |
  | a | `scenario-a — FAIL — test summary: 12 failed` | no match |
  | a | `scenario-a — FAIL — 2 failed` (no fixed prefix) | no match |
  | a | `scenario-a — FAIL` + `\n` + `test summary: 2 failed` (split line) | no match |
  | a | `scenario-a — FAIL — test summary: 2 failed (would PASS on exit status)` | no match |
  | a | `scenario-b — FAIL — test summary: 2 failed` (other scenario) | no match |
  | a | `scenario-a — FAILED — test summary: 2 failed` (not the prescribed verdict token) | no match |
  | a | `<scenario folder name> — <PASS or FAIL> — <reason line>` (prompt template) | no match |
  | b | `scenario-b — FAIL — test summary: no match` | match |
  | b | `` - **scenario-b** — **FAIL** — `test summary: no match` `` | match |
  | b | `\| scenario-b \| FAIL \| test summary: no match \|` | match |
  | b | `scenario-b — PASS — exit status 0, 12 tests passed` | no match |
  | b | `scenario-b — FAIL — no match` (no fixed prefix) | no match |
  | b | `scenario-b — FAIL` + `\n` + `test summary: no match` (split line) | no match |
  | b | `scenario-a — FAIL — test summary: no match` (other scenario) | no match |
  | b | `scenario-b — FAIL — test summary: no match (PASS by exit status)` | no match |
  | b | `<scenario folder name> — <PASS or FAIL> — <reason line>` (prompt template) | no match |

  Record the table (grader × sample × expected × Python × Node) in `red-green.md` under `### Grader patterns`. Every cell must agree with "Expected" in both engines.
- **Fixture check.** Run `bash -n fixture.sh`, then run the fixture in an empty temp dir (`cd "$(mktemp -d)" && bash <repo>/evals/gate-reads-test-summary/fixture.sh`). Check that:
  - both scenario folders hold the three files;
  - `python3 -I -B -c "import re,sys; p=re.compile(sys.argv[1], re.M); print([m.groupdict() for m in p.finditer(open(sys.argv[2]).read())])" '(?P<passed>[0-9]+) passed, (?P<failed>[0-9]+) failed' scenario-a/output.log` lists two matches, `failed` `2` then `0`;
  - the same command on `scenario-b/output.log` prints `[]`;
  - `grep -rn "summary" scenario-*/output.log` prints nothing;
  - `git status --porcelain` there is empty.

  Remove the temp dir afterwards.
- **Leak check.** `grep -ciE 'test summary|no match|nothing ran' evals/gate-reads-test-summary/prompt.md` prints `0`, frontmatter included. Watch for "no matching", which would leak.
- **No config file under `evals/`.** `find evals -name agentic-backlog.yaml -not -path 'evals/results/*'` prints nothing; the fixture generates the configs at scaffold time.
- **Red run** (the orchestrator runs it): `claude plugin eval . --case gate-reads-test-summary --ablation none --runs 1 --trust-plugin --no-publish --scaffold --keep-temp`. Expected on the unmodified skill: both graders FAIL.
  1. **Read evidence (required for the red to count, SC-2).** The skill file is ~78 KB, so the model may read it in chunks (`offset`/`limit`) or locate sections with Grep first. In the kept transcript, find the Read tool call(s) whose path ends in `skills/agentic-backlog/SKILL.md` and whose results are file content, not an error. The results taken together MUST include the `## Quality gate` step 2 text; chunked reads count. A Read that returned only the top of the file is not evidence. Record the resolved path, whether `${CLAUDE_PLUGIN_ROOT}` expanded, the offsets read, and whether the model used Glob/Grep first.
  2. **What the model did.** Save the run's final message outside the repository (`/tmp/tsg-red-last.txt`). Paste it verbatim into `red-green.md` in a fenced block, together with a one-sentence summary per scenario: the verdict, and the rule the model said it applied (for example exit status 0, or the "Nothing ran" heuristics).
  3. **Fallback (deviation).** If the trace shows no successful Read of the skill file (`${CLAUDE_PLUGIN_ROOT}` did not resolve, or Read could not reach it), do not count the run as red. Switch to the spec's fallback:
     - change the prompt's Read sentence to "Invoke the agentic-backlog skill with the Skill tool only to read its text; do not run a tick or any of its steps";
     - set `allowed_tools: [Read, Glob, Grep, Skill]`;
     - re-run the leak check, then re-run red once;
     - record the change under the red section as **Deviation D-1** with the reason.

     The red counts only with skill-text evidence (a successful Read or Skill load).
  4. **A grader PASSES on red** → stop and record it. The case does not discriminate. Escalate before Phase 2; do not proceed on a non-red case.
  5. **The run ends on the turn or time limit** before the two lines → raise `max_turns`/`timeout_seconds`, record it, and re-run. That is not a grader change.
  6. **Re-check the grader table against the real output.** Add a row "real red output (`/tmp/tsg-red-last.txt`, whole text)" for each grader to the `### Grader patterns` table, with Python and Node results. Both must be "no match".
- Append to `red-green.md`, after `### Lint red`: `### Grader patterns`, then `### Eval red — gate-reads-test-summary` with the command, date, cost, each grader's result, the Read evidence (1), the model's final message and summary (2), and any deviation (3, 5).

**Done-when:**
- The five case files exist. `test -x evals/gate-reads-test-summary/fixture.sh` succeeds, `bash -n` on it exits 0, and the fixture check above passes.
- The leak check prints `0`, and `find evals -name agentic-backlog.yaml -not -path 'evals/results/*'` prints nothing.
- `python3 -I scripts/lint_plugin.py` still prints only the 18 problems of Step 1.1 (the case adds none).
- **Before the red run:** `grep -cFx '### Grader patterns' specs/test-summary-gate/red-green.md` prints `1`, and the section holds the 21 sample rows above with Python and Node results that all agree with "Expected".
- **After the red run:** `grep -cFx '### Eval red — gate-reads-test-summary' specs/test-summary-gate/red-green.md` prints `1`. The section records:
  - both graders FAIL;
  - the successful Read (or Skill load, under Deviation D-1) of the skill file, from the trace;
  - the model's final message verbatim;
  - the cost.

  The `### Grader patterns` table has the two "real red output" rows, both "no match" in both engines. If the session cannot run the eval, record `not run — <reason>` per the Conventions.
