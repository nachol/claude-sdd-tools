# Phase 2 — Green: helper, skill, template, README (Sequential)

This phase writes the test-summary contract. It starts only when Phase 1 is complete and both red observations are in `specs/test-summary-gate/red-green.md` (`### Lint red`, `### Eval red — gate-reads-test-summary`). The check-10 problem count falls from 18 to 0 across Steps 2.1–2.4 (17 → 2 → 1 → 0). Until Step 2.4 the lint exits 1 **by design**, and each step passes when the lint prints exactly the problem set its Done-when names. No eval runs in this phase; Phase 3 runs them.

Edits to existing files are anchored on quoted text. Do not renumber existing numbered lists. Do not change any Result field, the "Loop-managed fields per item:" status list, the inflight `"stage":` line or any `event:` marker (check 9 reads them). The texts below are to be inserted as given. Wording around them may be tightened only if every fixed string of `TEST_SUMMARY_REASONS` and every `TS_ANCHORS` anchor stays verbatim (raw, case-sensitive) and rules a–f keep their order.

---

## Step 2.1 — The helper `scripts/agentic_test_summary.py`

**Goal:** One stdlib-only executable that validates the summary pattern and applies rules a–f to a captured test log (spec §2, §3.2–§3.4, §4.1 C; SC-5).

**File(s):** `scripts/agentic_test_summary.py` (create, mode 755)

**Types/Signatures:**

```python
#!/usr/bin/env python3
"""agentic_test_summary.py — the agentic-backlog gate's test-summary helper.

Usage (the pattern always arrives on stdin through a quoted heredoc):
  python3 -I -B agentic_test_summary.py validate <<'EOF'
  <pattern exactly as in agentic-backlog.yaml>
  EOF
  python3 -I -B agentic_test_summary.py check --log <captured test output> \
      --exit-code <test command exit status> <<'EOF'
  <pattern>
  EOF

Exactly one trailing newline is stripped from the pattern. Exit codes:
0 valid pattern ('test summary: pattern ok') / PASS; 1 gate FAIL (one stdout
line 'test summary: ...'); 2 usage error (argparse, stderr); 3 config error
(stdout 'config: invalid commands.test_summary (<reason>)'); 4 I/O error
(stderr 'io error: <message>'). Never writes files. Standard library only;
Python >= 3.8. Spec: specs/test-summary-gate/spec.md.
"""
from __future__ import annotations

import argparse
import re
import sys
from typing import BinaryIO, List, Optional, Tuple

REQUIRED_GROUPS: Tuple[str, ...] = ("passed", "failed")   # every match MUST have both participating
OPTIONAL_GROUPS: Tuple[str, ...] = ("skipped",)           # absent or non-participating → 0
ANSI_CSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")       # spec §3.2 pattern, compiled (A-7); removed before matching, with "\r"
COUNT = re.compile(r"[0-9]+")                              # spec §3.2 pattern, compiled (A-7); fullmatch: ASCII digits only
VALUE_MAX = 40                                             # rule c: repr(text)[:VALUE_MAX]
PREFIX = "test summary: "
CONFIG_PREFIX = "config: invalid commands.test_summary ("
EXIT_PASS, EXIT_FAIL, EXIT_USAGE, EXIT_CONFIG, EXIT_IO = 0, 1, 2, 3, 4


class ConfigError(Exception):
    """An invalid pattern; str(exc) is the <reason> inside
    'config: invalid commands.test_summary (<reason>)'."""


def read_pattern(stream: BinaryIO) -> str:
    """Read all stdin bytes, decode UTF-8 with errors='replace' (assumption A-2),
    strip exactly one trailing '\\n'. Nothing else is altered.

    Validates:  none — the result is validated by compile_pattern()
    Fails with: OSError on a read failure (main() maps it to exit 4)
    Invariants: never strips more than one newline; never strips spaces or '\\r'
    """


def compile_pattern(raw: str) -> "re.Pattern[str]":
    """Validate and compile the summary pattern with re.MULTILINE, in this order
    (the first failure wins): empty, literal newline, compile, group passed,
    group failed.

    Validates:  raw → non-empty; no '\\n'; compiles; pattern.groupindex has
                'passed' and 'failed'
    Fails with: ConfigError("empty pattern") | ConfigError("contains a newline") |
                ConfigError("does not compile: <str(re.error)>") |
                ConfigError("missing group passed") | ConfigError("missing group failed")
    Invariants: pure
    """


def normalize_log(data: bytes) -> str:
    """Decode as UTF-8 with errors='replace', then remove every ANSI_CSI match
    and every '\\r'.

    Validates:  none — any bytes are accepted (EC-3, EC-4, EC-5)
    Fails with: never fails
    Invariants: pure; the result contains no '\\r' and no CSI sequence
    """


def show_value(value: Optional[str]) -> str:
    """Render a rule-c value: 'None' for a non-participating group, else
    repr(value)[:VALUE_MAX] (assumption A-1). The result never contains a newline.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure; len(result) <= VALUE_MAX
    """


def apply_rules(pattern: "re.Pattern[str]", log: bytes, exit_code: int) -> Tuple[int, str]:
    """Rules a–f of spec §4.1 C, in order; the first rule that applies decides.
    Returns (EXIT_FAIL | EXIT_PASS, the stdout line without its newline):
      a. exit_code != 0            → (1, 'test summary: exit status <n>')
      b. no match in the
         normalized log            → (1, 'test summary: no match')
      c. first bad count, matches
         in order, groups in the
         order passed, failed,
         skipped                   → (1, 'test summary: bad count <group>=<value>')
      d. F = Σ failed > 0          → (1, 'test summary: <F> failed')
      e. Σ passed + F == 0         → (1, 'test summary: nothing ran')
      f. otherwise                 → (0, 'test summary: <P> passed, 0 failed, <S> skipped (<k> matches)')

    Validates:  none — internal, pattern from compile_pattern(), log read by main(),
                exit_code parsed by argparse
    Fails with: never raises for any bytes or int
    Invariants: pure; every match is evaluated and summed (never last-match);
                the line never contains '\\n'
    """


def _build_parser() -> argparse.ArgumentParser:
    """argparse with required subcommands `validate` (no options) and `check`
    (--log PATH required, --exit-code INT required, type=int).

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """


def main(argv: Optional[List[str]] = None) -> int:
    """Entry point. Order: parse args → read the pattern from stdin →
    compile_pattern → (`check` only) read the log file → apply_rules → write
    exactly one line + '\\n'.

    Validates:  argv → argparse (a missing/unknown option, a missing
                subcommand or a non-integer --exit-code → SystemExit(2), stderr);
                stdin pattern → compile_pattern(); --log → a readable file
    Fails with: ConfigError → stdout 'config: invalid commands.test_summary
                (<reason>)', return 3 (also for `check`, before the log is read);
                OSError reading stdin or the log → stderr 'io error: <message>',
                return 4
    Invariants: writes no file; prints exactly one stdout line for exits 0, 1
                and 3, and nothing on stdout for exits 2 and 4; any other
                exception propagates (exit 1 with a traceback and no
                'test summary:' line — a helper failure by the caller contract)
    """


if __name__ == "__main__":
    sys.exit(main())
```

**Implementation Notes:**
- **Pattern transport.** `read_pattern(sys.stdin.buffer)`, then `raw[:-1] if raw.endswith("\n") else raw`. Check the empty case first: an empty pattern would compile and match everywhere.
- **Compile.** `re.compile(raw, re.MULTILINE)` inside `try/except re.error as error`, giving `ConfigError(f"does not compile: {error}")`. `re.error` messages are one line. Then check the groups: `"passed" not in compiled.groupindex` → `missing group passed`, then the same for `failed`. `skipped` is optional and never checked here.
- **Log read.** `open(path, "rb").read()`. An `OSError` (missing file, a directory, permission) → `sys.stderr.write(f"io error: {error}\n")`, return 4 (EC-10). The whole file is read into memory (EC-11, accepted).
- **Rule c details.**
  - For each match `m` in `pattern.finditer(text)`, in order, check `passed` then `failed`. `m.group(name)` is `None` when the group did not participate, which gives `bad count <name>=None`. A value that is not `COUNT.fullmatch` gives `bad count <name>=<show_value(v)>`.
  - Then check `skipped`, only when `"skipped" in pattern.groupindex` and `m.group("skipped") is not None`. Never call `m.group("skipped")` when the group is not defined: it raises `IndexError`.
  - Collect the matches with `list(...)` first: rule b needs the count, and rules c–f need every match.
- **Sums.** `F = sum(int(m.group("failed")) for m in matches)`, likewise `P` and `S` (skipped counts as 0 when absent or not participating); `k = len(matches)`. Summing cannot flip a verdict (spec §2.3).
- **Output.** `sys.stdout.write(line + "\n")`. The pass line is literal, `(1 matches)` included (assumption A-3).
- **Python 3.8.** Follow the Conventions list. Annotate compiled patterns as the string `"re.Pattern[str]"` (or rely on the future import); never subscript `re.Pattern` at runtime.
- **Executable bit.** `chmod 755 scripts/agentic_test_summary.py`. The shebang is `#!/usr/bin/env python3`, but the skill always calls it as `python3 -I -B <path>`.
- **No logging, no extra output.** Exactly one stdout line for exits 0/1/3. Exits 2 and 4 write only to stderr.

**Done-when:**
- `test -x scripts/agentic_test_summary.py` succeeds, and `python3 -I -B -c "import ast; ast.parse(open('scripts/agentic_test_summary.py').read(), feature_version=(3, 8))"` exits 0.
- `printf '%s\n' '(?P<passed>[0-9]+) passed, (?P<failed>[0-9]+) failed' | python3 -I -B scripts/agentic_test_summary.py validate` prints `test summary: pattern ok` and exits 0.
- In a temp dir `T`, `printf '3 passed, 2 failed\n4 passed, 0 failed\n' > T/a.log`. Then the heredoc call below prints `test summary: 2 failed` and exits 1, and `ls T` shows only `a.log`:
  ~~~bash
  python3 -I -B scripts/agentic_test_summary.py check --log T/a.log --exit-code 0 <<'EOF'
  (?P<passed>[0-9]+) passed, (?P<failed>[0-9]+) failed
  EOF
  ~~~
- `python3 -I scripts/lint_plugin.py` exits 1 and prints exactly 17 `test-summary contract:` problems: the 3 `no mention of 'test_summary'` lines, the 8 `missing fixed string` lines and the 6 `missing anchor` lines of Step 1.1. It prints **no** `self-test` line, no `does not exist` line and no problem from checks 1–9, and the summary line reads `lint_plugin: 17 problem(s); plugin version 1.4.0`.
- `test ! -e scripts/__pycache__` succeeds, and `git status --porcelain` is unchanged by the lint run.

---

## Step 2.2 — The `agentic-backlog` skill: config row, tick-start validation, gate step 2 rules

**Goal:** The skill documents the key, validates the pattern at tick start, excludes the key from the masking and narrowing check, captures the test output to a file and states rules a–f, the caller contract, the classes, the format requirement and the limitation (spec §4.1 A–B, §8.3; SC-2, SC-4).

**File(s):** `skills/agentic-backlog/SKILL.md` (modify)

**Types/Signatures:**

Six edits, each anchored on quoted existing text. The inserted text is given in full.

**E1 — Project config table.** Insert a new row directly after the row that starts with ``| `commands.allow_narrowing` |``:

```markdown
| `commands.test_summary` | unset (summary rule off) | Gate step 2.4, for test runners whose exit status does not reflect failures. A Python `re` pattern with named groups `passed` and `failed` (`skipped` optional), single-quoted in YAML. When set, it applies to the test command's captured output, also when the test command is auto-detected; see [Quality gate](#quality-gate) step 2.4. It is not a command: the masking and narrowing check skips `commands.test_summary`. Validated at [tick start](#tick-start--reconciliation-and-preconditions) step 3 |
```

**E2 — Tick start step 3.** Directly after the paragraph that ends with "means it never interrupts a unit midway." (the "check the gate commands" paragraph of step 3), insert, indented by 3 spaces so it stays inside list item 3:

~~~markdown
   Then **validate the test summary pattern**. If the config on `origin/<default>` sets `commands.test_summary`, copy the pattern by hand from the YAML value into a quoted heredoc: a single-quoted scalar is copied without its quotes and `''` becomes `'`; no other YAML escape is interpreted. Run:

   ```bash
   timeout 120 python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_test_summary.py" validate <<'EOF'
   <pattern exactly as in agentic-backlog.yaml>
   EOF
   ```

   Exit 0 with the line `test summary: pattern ok` means the pattern is valid. Exit 3 prints one line `config: invalid commands.test_summary (<reason>)`: end the tick `STOPPED` with that line as the stop reason. Any other result (another exit status, 124 from `timeout`, no `python3`) ends the tick `STOPPED` with stop reason "config: commands.test_summary could not be validated (<exit or error>)". Like a masked gate command, this is a project problem: no unit runs until a human fixes the config. The masking and narrowing check skips `commands.test_summary`, because it is never run as a command.
~~~

**E3 — Gate step 2.2, masking and narrowing bullet.** In the bullet that starts with "**Gate commands must not be masked or narrowed.**", after its sentence that ends with "never a substring.", append:

```markdown
 The check skips `commands.test_summary`: it is a regex that is never run as a command, and it may contain `|`, `-k` or `&`.
```

**E4 — Gate step 2.2, "Nothing ran" bullet.** Replace the text `**Nothing ran.** After step 2.4, FAIL when` with:

```markdown
**Nothing ran.** Applies only when `commands.test_summary` is unset; when it is set, rule e of step 2.4 replaces this check. After step 2.4, FAIL when
```

**E5 — Gate step 2.4.** Directly after the paragraph of item 4 that ends with "refreshing `heartbeat_at` while waiting.", and before the step-2-level paragraph "Fail on any non-zero exit, …", insert (indented by 6 spaces, inside item 4):

~~~markdown
      **Test summary (`commands.test_summary` set).** Some runners exit 0 even when tests fail. When the key is set, the test command (configured or auto-detected; an auto-detected `build && lint && test` chain is split, and only its test part runs here) runs alone and the helper judges its output:
      1. Run `mkdir -p .agentic-backlog/gate`, then run the test command under the same locks as above, with the redirection outside the whole wrapper (`flock` included): `bash -o pipefail -c "$TEST_CMD" > .agentic-backlog/gate/<item>-test.log 2>&1`.
      2. Classify infra first, then the exit status, then the summary. An environment cause (exit 75 from `flock`, `ENOSPC`, a signal) is `infra`, as in [Infra failures](#infra-failures).
      3. Run the helper with the pattern on stdin, and record its stdout line verbatim in the report under gate step 2:

         ```bash
         timeout 120 python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_test_summary.py" check \
             --log .agentic-backlog/gate/<item>-test.log --exit-code <test command exit status> <<'EOF'
         <pattern exactly as in agentic-backlog.yaml>
         EOF
         ```

      4. The helper applies these rules in order; the first rule that applies decides:
         - a. The exit status is not 0 → FAIL `test summary: exit status <n>`. The summary can only add failures; it never rescues a non-zero exit.
         - b. The log is normalized: it is decoded as UTF-8 with replacement, and ANSI CSI sequences and `\r` are removed. Then every match of the pattern is found (`re.finditer` with `re.MULTILINE`). No match → FAIL `test summary: no match`.
         - c. In every match, in order, `passed` and `failed` must have participated and be ASCII digits. `skipped`, when it participated, must be ASCII digits; when it did not, it counts as 0. The first violation → FAIL `test summary: bad count <group>=<value>`. `<value>` is `None` for a group that did not participate; otherwise it is the `repr()` of the captured text, cut to 40 characters.
         - d. F is the sum of `failed` over **every** match, not only the last one: a runner such as cargo prints one summary per target. F > 0 → FAIL `test summary: <F> failed`.
         - e. The sum of `passed` plus F is 0 → FAIL `test summary: nothing ran`.
         - f. Otherwise PASS `test summary: <P> passed, 0 failed, <S> skipped (<k> matches)`.
      5. Act on the result:
         - The test command passes only when the helper exits 0 **and** prints exactly one line that starts with `test summary: ` and contains ` passed, 0 failed, `. The "Nothing ran" heuristics are then not applied.
         - A gate FAIL is exit 1 with one line starting with `test summary: `. A summary FAIL is `code-test`: the fix pass receives the `check` line plus the last 50 lines of the captured log.
         - Anything else is a helper failure: exit 2, 3 or 4; any other exit (an uncaught exception exits 1 without a `test summary: ` line); 124 from `timeout`; no `python3`. A helper failure is `infra`, with its cause recorded; it never passes a unit.

      **Format requirement.** The runner must print both counts on every run, green runs included; a runner that omits a zero count is not supported. One pattern may span lines with the two characters `\n` inside the regex, never with a literal newline. **Known limitation:** a runner that dies after printing earlier green summary lines and still exits 0 passes. When `commands.test_summary` is unset, this step is unchanged: exit status plus the "Nothing ran" heuristics.
~~~

**E6 — Infra failures list** (assumption A-5). In `### Infra failures`, directly after the bullet `- a \`flock\` wait timeout;`, insert:

```markdown
- a test-summary helper failure at [Quality gate](#quality-gate) step 2.4 (the helper exited outside its contract, timed out, or `python3` is missing);
```

Defensive contract: n/a — skill prose; the contract it documents is the helper's (Step 2.1) and the caller contract of spec §3.3.

**Implementation Notes:**
- **Where the fixed strings land.**
  - `test summary: pattern ok` and `config: invalid commands.test_summary (` are in E2.
  - The six rule strings a–f are in E5, in order.
  - Anchor 1 (`agentic_test_summary.py" validate`) and anchor 2 (``skips `commands.test_summary` ``) are in E2; anchor 2 is also in E1 and E3.
  - Anchors 3–6 are in E5. Anchor 4 is the sentence "Classify infra first, then the exit status, then the summary." Its anchor text is lower-case "infra first, …".
  - Anchor 5 is in "A helper failure is `infra`": its anchor text starts with lower-case "helper failure". Anchor 6 is in "A summary FAIL is `code-test`".
- **Lint check 4.** E2 and E5 name `${CLAUDE_PLUGIN_ROOT}/scripts/agentic_test_summary.py` (the `"` ends the path for the check's regex); it exists since Step 2.1.
- **Lint check 5.** The links `#quality-gate`, `#tick-start--reconciliation-and-preconditions` and `#infra-failures` already resolve in this file.
- **Fences inside list items.** The `FENCE` regex accepts indented fences, so `_section` and the heading scan stay correct. Keep each fence's indentation equal to its list item's text.
- **Check 9 stays green.** None of the edits touches the status list, the `"stage":` line or the `## Event log` section.
- **The eval depends on this text.** The model applies rules b and d by hand. Keep "every match", "not only the last one" and the literal reason strings as written.

**Done-when:**
- `python3 -I scripts/lint_plugin.py` exits 1 and prints exactly 2 problems: `templates/agentic-backlog.yaml:1: test-summary contract: no mention of 'test_summary'` and `README.md:1: test-summary contract: no mention of 'test_summary'`. The summary line reads `lint_plugin: 2 problem(s); plugin version 1.4.0`, with no problem from checks 1–9 and no `self-test` line.
- Rule order holds. This command prints `True`:
  ~~~bash
  python3 -I -B -c "t=open('skills/agentic-backlog/SKILL.md').read(); r=['test summary: exit status <n>','test summary: no match','test summary: bad count <group>=<value>','test summary: <F> failed','test summary: nothing ran','test summary: <P> passed, 0 failed, <S> skipped (<k> matches)']; i=[t.find(s) for s in r]; print(min(i) >= 0 and i == sorted(i))"
  ~~~
- `grep -n "Nothing ran" skills/agentic-backlog/SKILL.md` shows the bullet with "Applies only when `commands.test_summary` is unset".
- `grep -c "agentic_test_summary.py" skills/agentic-backlog/SKILL.md` prints `2`.
- `grep -n "test-summary helper failure" skills/agentic-backlog/SKILL.md` matches one line inside `### Infra failures`.

---

## Step 2.3 — The config template

**Goal:** The template shows a commented, single-quoted example of the key and states the format requirement and the hand-copy limit (spec §3.4, §8.1, §8.3).

**File(s):** `templates/agentic-backlog.yaml` (modify)

**Types/Signatures:**

Directly after the comment block that ends with `#     allow_narrowing: true`, insert one blank line and:

```yaml
# Test runners that exit 0 even when tests fail: set a summary pattern, a Python `re` pattern
# with named groups passed and failed (skipped optional). Gate step 2 then fails on any failed
# count (summed over every summary line), on output the pattern does not match and on zero
# tests; a non-zero exit always fails. The runner must print both counts on every run.
# Keep the value single-quoted: a backslash is not an escape there, and '' is a literal '.
# The loop copies the value by hand into a quoted heredoc; other YAML escapes are not
# interpreted. An invalid pattern stops the loop at tick start. Example for cargo:
#   commands:
#     test_summary: 'test result: \w+\. (?P<passed>[0-9]+) passed; (?P<failed>[0-9]+) failed'
```

Defensive contract: n/a — a commented configuration example. It documents the config key specified in spec §3.5 and §3.6 and exposes no new symbol.

**Implementation Notes:**
- The example is commented out. The template's live `commands:` block stays unchanged, so copying the template never enables the rule by accident.
- The cargo example compiles and defines both groups. Check it with `python3 -I -B scripts/agentic_test_summary.py validate` (Done-when).
- This file is the template, not the root gate config. The root `agentic-backlog.yaml` is not touched. Spec §8.1: record this to `quality-gate-agent` as a fact, not a FAIL.

**Done-when:**
- `grep -n "^#     test_summary: '" templates/agentic-backlog.yaml` matches one line.
- The example validates. This command prints `test summary: pattern ok`:
  ~~~bash
  sed -n "s/^#     test_summary: '\(.*\)'$/\1/p" templates/agentic-backlog.yaml | python3 -I -B scripts/agentic_test_summary.py validate
  ~~~
- `python3 -I scripts/lint_plugin.py` exits 1 and prints exactly 1 problem: `README.md:1: test-summary contract: no mention of 'test_summary'`. The summary line reads `lint_plugin: 1 problem(s); plugin version 1.4.0`.
- `git diff --stat -- agentic-backlog.yaml` is empty.

---

## Step 2.4 — README and CLAUDE.md

**Goal:** The README documents the key, the helper and its Python requirement, the rule and its known limitation, and lint check 10. CLAUDE.md's lint bullet lists the test-summary contract (spec §8.3; this closes SC-1).

**File(s):** `README.md` (modify), `CLAUDE.md` (modify)

**Types/Signatures:**

Edits, each anchored on quoted existing text:

1. **README — Project config table.** Directly after the row that starts with ``| `commands.allow_narrowing` |``, insert:
   ```markdown
   | `commands.test_summary` | unset | A Python `re` pattern (named groups `passed`, `failed`, optional `skipped`) read from the test output at gate step 2, for runners that exit 0 on failures: any failed count, unmatched output or zero tests fails, and a non-zero exit always fails. Validated at tick start; an invalid pattern stops the loop |
   ```
2. **README — Verifier integrity list** (under "**Verifier integrity** guards against …"). Directly after the bullet `- a run that executed zero tests fails;`, insert:
   ```markdown
   - with `commands.test_summary` set, a deterministic helper (`scripts/agentic_test_summary.py`) reads the captured test output: any failed count (summed over every summary line), output the pattern does not match, or zero tests fails, and a non-zero exit fails whatever the summary says. Known limitation: a runner that dies after printing earlier green summary lines and still exits 0 passes;
   ```
3. **README — Requirements for the loop.** Directly after the bullet that starts with ``- Optional: `python3` ≥ 3.8``, insert:
   ```markdown
   - `python3` ≥ 3.8 is **required** when `commands.test_summary` is set: the gate's test-summary helper (`scripts/agentic_test_summary.py`) runs on it. Without it the tick stops when it validates the pattern.
   ```
4. **README — Testing the Plugin.** In the `- **Lint:**` bullet, before its final period, append:
   ```markdown
   , and the test-summary contract (`test_summary` is documented in the agentic-backlog skill, the config template and this README; the skill carries every fixed reason string of the summary helper and the statements the gate relies on; the helper's rules are self-tested on every run)
   ```
5. **README — structure tree.** Under `├── scripts/`, make the entries read:
   ```
   ├── scripts/
   │   ├── agentic_events.py      # Event-log writer and validator used by agentic-backlog
   │   ├── agentic_test_summary.py # Test-summary gate helper (validate / check) used by agentic-backlog
   │   └── lint_plugin.py         # Deterministic plugin lint
   ```
6. **CLAUDE.md — lint bullet.** In the `- **Lint (deterministic, free):**` bullet, directly before ` Must exit 0.`, the bullet's current last sentence ends with "and `code-side`)." Turn that period into the clause below, keeping the period at its end:
   ```markdown
   , and the test-summary contract (check 10: `test_summary` in `skills/agentic-backlog/SKILL.md`, `templates/agentic-backlog.yaml` and `README.md`; the skill carries every fixed reason string of `scripts/agentic_test_summary.py` and the SC-4 anchors; helper self-tests run in a temporary directory).
   ```

Defensive contract: n/a — documentation; it exposes no symbol.

**Implementation Notes:**
- README edit 1 is the `test_summary` mention that check 10 requires. Edits 2–5 are spec §8.3 deliverables (the helper in Requirements, the EC-2 limitation, the lint check list, the tree entry).
- Use no link to the `.py` file; backticks are enough. Lint check 5 only resolves markdown links, and none is added.
- Do not mention another project. Say "a test project" if an example is needed.
- Do not edit the root `agentic-backlog.yaml`, even though its comments mention the lint (gate config is human-only).
- If an anchor sentence was reworded since this plan was written, anchor on the equivalent text and keep the inserted text.

**Done-when:**
- `python3 -I scripts/lint_plugin.py` exits 0 and prints `lint_plugin: 0 problem(s); plugin version 1.4.0`.
- In README:
  - `grep -n "commands.test_summary" README.md` matches the config table, the Verifier-integrity bullet and the Requirements bullet;
  - `grep -n "agentic_test_summary.py" README.md` matches the tree, the Requirements bullet and the Verifier-integrity bullet;
  - `grep -n "Known limitation: a runner that dies" README.md` matches one line.
- `grep -c "test-summary contract" README.md CLAUDE.md` prints `1` for each file.
- `git diff --stat -- agentic-backlog.yaml .claude-plugin/plugin.json` is empty.
