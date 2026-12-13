# O-01 — Gate log capture and bounded summary

**Map:** `../map.md`   **Depends on:** none   **Risk:** medium

## 1. Outcome

During gate step 2 of `agentic-backlog`, every `pre_gate`, build, lint and test command writes its full output to `.agentic-backlog/gate/<item>-<name>.log`, and `scripts/agentic_gate_summary.py summarize` prints a fixed, bounded summary of that log (one `gate summary:` line, at most 10 `gate failure:` lines, and the last 10 log lines as `gate tail:` lines when the exit status is not 0). Pass or fail does not change.

## 2. Acceptance Criteria

In this repository the acceptance tests are the lint's self-tests (CLAUDE.md: "Lint (deterministic, free)"). The **test engineer** writes the new lint check `check_gate_output_contract(root)` in `scripts/lint_plugin.py` from section 5.2, including the case tables, and calls it last in `main()`. In the Red stage the test engineer also creates a stub `scripts/agentic_gate_summary.py` that parses nothing, prints nothing and exits 0, so each helper case fails on its own expected-output comparison, not only on the missing-file row. Step 1 replaces the stub. Implementation Steps 1–2 turn the check green. "Case X" below means one row of `_go_cases()` or `_go_capture_cases()`. Each case reports `gate-output contract: self-test <id>: <detail>` or `gate-output contract: capture self-test <id>: <detail>` when it fails. Run everything with `python3 -I -B scripts/lint_plugin.py`, which must exit 0 when the work is done.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** a log with two `file:line` lines among other lines and `--exit-code 0` **When** the helper runs `summarize` **Then** it exits 0 and prints exactly the `gate summary:` line (`lines=4 matched=2`) followed by the two `gate failure:` lines in log order, and no `gate tail:` line. **Given** the declared-noise log (J-1) **Then** only `example.com:443` and `src/app.test.js:12` match; `127.0.0.1:8080`, `10:11:12`, `File "t.py", line 3` and `t.py::test_a` do not | Test: `scripts/lint_plugin.py` › `check_gate_output_contract` cases `G-pass`, `G-noise` |
| AC-2 | **Given** logs past each bound (NFR-1) **When** the helper runs **Then** it prints at most 10 `gate failure:` lines while `matched=` counts every match (`G-bounds`: matched=12, failures f1–f10, tail lines 16–25), each `<file>` and `<text>` part is cut to 200 characters (`G-truncate` for `<text>`, `G-truncate-file` for `<file>`), the `gate summary:` line is never cut (`G-long-path`: log path longer than 200 characters printed whole), and only the first 1000 characters of a line are searched (`G-window`) | Test: `check_gate_output_contract` cases `G-bounds`, `G-truncate`, `G-truncate-file`, `G-long-path`, `G-window` |
| AC-3 | **Given** `--exit-code` ≠ 0 **When** the helper runs **Then** it prints the last ≤ 10 log lines as `gate tail:` lines even when nothing matched (`G-tail-only`, empty line printed as `gate tail: unit ` with one trailing space); **given** an empty log **Then** it prints only `gate summary: unit exit=1 lines=0 matched=0 log=<path>` (`G-empty`); in all cases the helper exits 0 whatever `--exit-code` is | Test: `check_gate_output_contract` cases `G-tail-only`, `G-empty` |
| AC-4 | **Given** a log with ANSI escapes, `\r\n`, UTF-8 non-ASCII characters, an invalid byte, a BEL and a tab **When** the helper runs **Then** ANSI and `\r` are removed before matching, each non-ASCII character and each C0/DEL control becomes one `?`, a tab becomes one space, and stdout is pure ASCII (exact expected stdout in section 5.2) | Test: `check_gate_output_contract` case `G-normalize` |
| AC-5 | **Given** a bad call (failure path) **When** the helper runs **Then** `--name` outside `[A-Za-z0-9_.-]{1,40}` (`a b`, empty, 41 characters, `é`), `--exit-code` outside `[0-9]{1,3}` with value ≤ 255 (`256`, `-1`, `x`, `+3`), a missing option or no subcommand → exit 2 (while a 40-character `--name` of every allowed character class is accepted, `G-name-max`), empty stdout, stderr starts `usage: `; a missing log file or a directory as `--log` → exit 4, empty stdout, stderr starts `io error: `; and after all cases the temporary directory holds only the files the lint wrote | Test: `check_gate_output_contract` cases `G-name-max`, `E-name-space`, `E-name-empty`, `E-name-long`, `E-name-nonascii`, `E-exit-256`, `E-exit-neg`, `E-exit-word`, `E-exit-plus`, `E-no-log`, `E-no-sub`, `E-io-missing`, `E-io-dir`, `W-no-writes`; added by E-1: `E-opt-unknown`, `E-sub-unknown`, `E-no-name`, `E-no-exit`, `E-exit-4digit`, `G-exit-255` (`--exit-code 255` accepted) |
| AC-6 | **Given** an **empty** temporary directory (no `.agentic-backlog/gate/`) **When** bash first runs the pinned `GO_MKDIR_CMD` and then the pinned capture line (with `<item>`→`T1` and `<name>`→the case name), with `$CMD` printing one stdout line and one stderr line and then exiting 0, and again exiting 3 **Then** bash's exit status is 0 and 3, bash's own stdout is empty, and each log holds exactly the stdout line then the stderr line (SC-2, R-4). The directory is created only by the pinned `mkdir` command | Test: `check_gate_output_contract` capture cases `C-exit0`, `C-exit3` |
| AC-7 | **Given** the edited `skills/agentic-backlog/SKILL.md` **When** the lint runs **Then** the section `**Gate logs and summary.**` exists inside gate step 2.4, before `**Test summary (` (a block without a later `GO_SECTION_END` line is reported as `section not before`), contains every `GO_SENTENCES` string, and has a line whose `.strip()` equals `GO_CAPTURE_LINE`; the skill contains every `GO_FILE_ANCHORS` string; the lint reports 0 problems; each row in the mutant table (section 5.2) produces its problem line when its mutant is applied to a temporary copy; the full smoke suite passes once; and `gate-reads-test-summary` passes 3/3 runs (SC-3, SC-5) | Test: `check_gate_output_contract` section and sentence rows + mutant table run as `python3 -I -B C/scripts/lint_plugin.py C` on a temporary copy C; then `claude plugin eval . --tag smoke --ablation none --runs 1 --trust-plugin --no-publish --scaffold --threshold 1`; then `claude plugin eval . --case gate-reads-test-summary --ablation none --runs 3 -j 3 --trust-plugin --no-publish --scaffold` (3/3) |

**Red evidence:** on `main` (before Steps 1–2, with the test engineer's check and the stub helper in place) the lint reports `gate-output contract: missing section '**Gate logs and summary.**'` and one `gate-output contract: self-test <id>:` line for every `G-*` case (stdout mismatch) and every `E-*` case (exit mismatch). `W-no-writes` passes on the stub. Without the stub, the lint reports `gate-output contract: scripts/agentic_gate_summary.py does not exist`. The capture cases `C-exit0`/`C-exit3` test the lint's own constant and are expected green on `main`. They are not red evidence.

**Review-only (no automated test), with residual risk:**

| # | Behavior | Why it is not tested | Residual risk |
|---|----------|----------------------|---------------|
| RO-1 | A live agent captures each command and runs the helper during a real tick | No eval in O-01 (routing note 1); a tick needs Bash, which smoke cases may not use | An agent skips the capture or the helper. The verdict still comes from exit statuses, so the gate stays correct, but the summary is missing. O-02's eval covers the handoff side |
| RO-2 | A failure of `agentic_gate_summary.py` (exit 2, exit 4, crash, 124, no `python3`) falls back to the log path only and never changes the verdict; a failure of the `commands.test_summary` helper stays governed by step 2.4.5 | The fallback is skill text; the lint pins it, but no run exercises it | An agent copies the 2.4.5 rule ("helper failure is `infra`") and marks a green unit `infra`. Mitigation: the pinned sentence says "is not `infra`" |
| RO-3 | `GATE_EXIT=<n>` is printed whenever step 2 ends (also when it fails before any command runs), with the right value: only the logged commands (`pre_gate-<i>`, `build`, `lint`, `test`) count for the first non-zero exit status | Pinned text only | A missing or wrong line. No consumer parses it in O-01 |
| RO-4 | The `flock`-wrapped capture form (`flock -E 75 -w … <lock> bash -o pipefail -c "$CMD" > … 2>&1`) keeps exit 75 and the log | `flock` may be absent on a lint machine; the redirection position is the same as in the tested line and in 2.4.1 | An agent puts the redirection inside the wrapper. The exit status is still the same, but flock's own message is not captured |
| RO-6 | The harness's own defensive paths: a per-case exception (`self-test <id>: exception <error>`, `capture self-test <id>: exception <error>` other than a timeout) and `temporary directory unavailable: <error>` | They need a broken interpreter or an unwritable temp dir; forcing them would test Python, not the contract | A harness bug that raises inside a case is reported as a case failure (lint red), never hidden; an unwritable temp dir makes the lint red, never green |
| RO-7 | Helper `OSError` from permission denied or a mid-read failure | Same `except OSError` handler as `E-io-missing` / `E-io-dir`; `chmod 000` passes under root and a mid-read failure needs fault injection | A handler that catches only `open` errors would let a mid-read error escape as an uncaught exception (exit 1), which RO-8 covers |
| RO-8 | An uncaught helper exception exits 1 with a traceback | Not a declared helper exit; no fixture triggers it | The gate's pinned fallback treats any non-zero helper exit as "log path only", so the verdict is unaffected; only the summary is lost |

RO-5 removed (J-8 resolved B).

## 3. Scope

**In:**
- New helper `scripts/agentic_gate_summary.py` (Step 1).
- `skills/agentic-backlog/SKILL.md`: one inserted line under step 2.3 and one inserted block `**Gate logs and summary.**` in step 2.4 (Step 2). These are insert-only edits; no existing line changes.
- Lint check `check_gate_output_contract(root)` in `scripts/lint_plugin.py`, called last in `main()`, prefix `gate-output contract: `. The test engineer writes it from section 5.2.
- Docs (docs-agent, not a step): the `README.md` testing **Lint** bullet and the `CLAUDE.md` lint list each gain a clause naming the "gate-output contract" by contract name, with no check number. The README `scripts/` tree gains `agentic_gate_summary.py`. README states that `python3` is optional for the gate summary (the gate falls back to the log path), next to the existing `python3` requirement line for `commands.test_summary`.

**Out:**
- The fix-pass handoff wording (`Fail on any non-zero exit, and keep the failing output (trimmed) for the fix pass.` and the 2.4.5 `last 50 lines` bullet stay unchanged; O-02, R-5).
- Any eval case (O-02).
- Any change to pass/fail rules, to 2.4.1–2.4.5, to the "Nothing ran" heuristics or to the exit-75 rule.
- Version bump (release time). The root `agentic-backlog.yaml` is not touched.

**Applies from the map:** R-1 (capture mechanism and names), R-2 (format, bounds, ASCII, `--name` charset, exits 0/2/4, never writes, never decides), R-3 (GATE_EXIT pinned; verdict inputs read the log), R-4 (lint executes the capture line). NFR-1. Glossary: *Gate summary*, *Failure line*, *GATE_EXIT*. Hard constraints: display-only summary, exit 75 and the "Nothing ran" input preserved, insert-only edits in step 2.4, every lint row has a mutant, checks named by contract, English only, no other repository named. Non-goals: one regex only, with declared noise; no runner wrapper. Conventions: module layout, `python3 -I -B`, no `scripts/__pycache__`, defensive programming baseline. D-4 (the test log path is the 2.4.1 file).

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Behavioral contract (failure regex) | `FAILURE_RE` (section 5.1) is applied with `re.search` to the first `MATCH_WINDOW = 1000` characters of each normalized line. The first match on a line wins. `<file>` = group `file`, `<line>` = group `line` (a column is dropped), `<text>` = group `text` (the rest of the line after `:<line>[:<col>]` and any run of `:`/whitespace). For `a.go:12:5: msg` the output is `a.go:12: msg`. The extension must start with a letter, so dotted-quad addresses (`127.0.0.1:8080`) and times (`10:11:12`) do not match. `host.tld:port` (`example.com:443`) **does** match: declared noise (map non-goal). Not matched (declared): `File "x.py", line 3`, `x.py::test_a`, `x.ts(12,5)` | Map deferred "the regex literal". The 1000-character window bounds the search cost **per line** (quadratic in the window at worst, e.g. on long tokens such as minified bundles), not per log: total cost still grows with the number of lines. A line whose window has no `:` is skipped without running the regex, since the pattern needs one (E-2). Behavior was checked by running the literal on every fixture | decided |
| J-2 | Behavioral contract (normalization, ASCII) | Each line is split on `b"\n"` only, decoded as UTF-8 with `errors="replace"`, and ANSI CSI (`agentic_test_summary.ANSI_CSI`, same literal) and `\r` are removed. Matching runs on that text. For output, `to_ascii` maps each code point: `\t` → one space; other C0 controls and DEL → `?`; every code point > 127 (U+FFFD included) → one `?`. This is one `?` per **character after decoding**, which is how this card reads R-2's "non-ASCII bytes" | Same normalization as `agentic_test_summary.py` (R-2). Splitting on `\n` only keeps `\x0b`/`\x0c` from creating extra lines. Mapping controls keeps stray ESC bytes out of the orchestrator's context | decided |
| J-3 | Behavioral contract (bounds) | `<file>` and `<text>` are each `to_ascii(...)[:TEXT_MAX]` with `TEXT_MAX = 200` and no ellipsis. `<line>` is 1–9 digits (regex). `--name` is already ASCII ≤ 40 characters. The `gate summary:` line is never cut, and its `log=` value is `to_ascii(--log as given)` | NFR-1 bounds each printed line. Cutting `<file>` too keeps failure lines bounded when the path is long | decided |
| J-4 | Behavioral contract (counts and tail) | `lines` = the number of `\n`-separated lines; a final line without `\n` counts, and an empty file gives 0 (a file of just `\n` gives 1). `matched` = all matching lines, not just the ones printed. Tail = the last `min(10, lines)` lines, printed only when `--exit-code` ≠ 0, as `"gate tail: " + name + " " + to_ascii(line)[:200]`. An empty line therefore ends in one space. Tail lines may repeat failure lines | R-2 (tail whenever exit ≠ 0); exact bytes for the lint | decided |
| J-5 | Configuration (CLI) | `summarize --name N --log P --exit-code C`, all required. `N` must `fullmatch` `[A-Za-z0-9_.-]{1,40}`. `C` must `fullmatch` `[0-9]{1,3}` and be ≤ 255 (so `-1`, `+3`, `256`, `x` and Unicode digits are rejected). Every violation goes through `parser.error` → exit 2, stderr starts `usage: `, nothing on stdout | R-2 charset; shell exit statuses are 0–255; `int()` alone accepts `+3`, ` 3` and non-ASCII digits | decided |
| J-6 | Error model | Helper exits: 0 = summary printed; 2 = usage (argparse); 4 = `OSError` opening or reading `--log` (missing file, directory, permission), `io error: <message>` on stderr, nothing on stdout. stdout is written only after the whole log is read. In the skill, **any** helper outcome other than exit 0 with a `gate summary:` first line falls back: record `gate summary unavailable: <name>` plus the log path. It never changes the verdict and is **not** `infra`, the opposite of the 2.4.5 rule for the test-summary helper | Hard constraint: the summary is display-only. Classifying a summary failure as `infra` would change verdicts | decided |
| J-7 | Behavioral contract (GATE_EXIT) | Resolved: option A plus one addition (advisor-reviewed). `GATE_EXIT=<n>` is printed whenever step 2 ends, also when step 2 fails before any command runs (a step 2.1 merge conflict, a step 2.2 verifier-integrity FAIL). `<n>` is 0 only when step 2 passes; otherwise the first non-zero exit status among the logged commands (`pre_gate-<i>`, `build`, `lint`, `test`), in command order (`git`, `grep`, `mkdir`, `timeout` and both helpers never count; scoped by deviation E-2); or 1 when step 2 failed with no non-zero command ("Nothing ran", the `commands.test_summary` rule, a 2.1/2.2 FAIL). The map glossary is not edited: this elaborates its "0 only when step 2 passes" | The glossary defined `<n>` only for a non-zero command and the `test_summary` rule; step 2 can also fail with no command run or every command at 0. Rejected: B (glossary literally; leaves cases undefined), C (a code per failure kind; nothing consumes them) | decided |
| J-8 | Internal mapping (names, chain) | Names: `pre_gate-<i>` (1-based, config order), `build`, `lint`, `test`; configured `commands.*` each run as one command under their own name. Resolved: option B (advisor-reviewed). This outcome names logs and never changes which commands run, their grouping or their lock. An auto-detected chain is not split: it runs as one command, as today, logged as `test`. When `commands.test_summary` is set, step 2.4 already splits an auto-detected chain (only its test part runs in 2.4.1); the remaining non-test part stays one chain and is logged as `build`. A command the project does not have gets no log. When `commands.test_summary` is set, the `test` log **is** the 2.4.1 file and the test command still runs once. Logs are overwritten (`>`) on every run, fix passes included; `.agentic-backlog/` is already git-excluded (SKILL.md line 81) | R-1. The unsplit chain had no name, and "Nothing ran" must read a defined log. Splitting by role (rejected) would change execution and grouping; B keeps today's execution, at the cost of build/lint output appearing in the `test` log | decided |
| J-9 | Behavioral contract (skill placement) | Two insertions. (a) A new continuation line under step 2.3 that only points to the block (no `mkdir` there; the unconditional `mkdir` is block item 1, so it does not depend on `pre_gate` existing). (b) The block `**Gate logs and summary.**` in step 2.4, after the paragraph ending "refreshing `heartbeat_at` while waiting." and before `**Test summary (`. Nothing is renumbered, and no existing line or `TS_ANCHORS` text changes. The block says gate summary lines are never a verdict's reason line, which protects `gate-reads-test-summary` (it asks for the "reason line") | Hard insert-only constraint. The smoke prompt cites "step 2.4" and the "rule e of step 2.4" cross-reference depends on the numbering. O-02 owns the handoff lines | decided |
| J-10 | Behavioral contract (capture line) | `GO_CAPTURE_LINE = bash -o pipefail -c "$CMD" > .agentic-backlog/gate/<item>-<name>.log 2>&1` (unquoted path, as in 2.4.1). The lint requires this exact string in the section and executes the same constant after substituting `<item>`→`T1` and `<name>`→the case name. The placeholders must be substituted because `<`/`>` are shell redirections. A locked command puts the `flock -E 75 -w <locks.wait_s> <lock file>` prefix before `bash` and keeps the redirection at the end (RO-4) | R-4; one string serves as both the pin and the executed text, so they cannot drift | decided |
| J-11 | Edge cases (resources) | The helper streams the log line by line, keeping the first 10 failures and a `deque(maxlen=10)` tail, so memory is bounded except for a single very long line (accepted, declared). The skill wraps the call in `timeout 120` | Gate logs can be large; a 120 s ceiling matches the test-summary helper | decided |
| J-12 | Behavioral contract (lint harness) | Who writes it: the test engineer (section 5.2). `bash` is located with `shutil.which("bash")`. If it is absent, the lint reports a problem (`capture self-test: bash not found`) instead of skipping, because the gate itself needs bash and a silent skip would be a hole. Mutants run only on a temporary copy, through the lint's `argv[1]` root, never on the working tree | Routing note 6 (every row has a mutant). A skip path would make SC-2 vacuous | decided |

## 5. Contract

### 5.1 Helper — `scripts/agentic_gate_summary.py`

```python
#!/usr/bin/env python3
"""agentic_gate_summary.py — the agentic-backlog gate's log-summary helper.

Usage:
  python3 -I -B agentic_gate_summary.py summarize --name <name> \
      --log <captured command output> --exit-code <command exit status>

Prints, on stdout, in this order:
  gate summary: <name> exit=<n> lines=<total> matched=<m> log=<path>   (never cut)
  gate failure: <name> <file>:<line>: <text>      (first 10 failure lines)
  gate tail: <name> <text>                         (last 10 lines, only when exit != 0)
<file> and <text> are cut to 200 characters; output is ASCII (non-ASCII
characters and control characters -> '?', tab -> space). Exit codes: 0 summary
printed (whatever --exit-code is: the helper never decides pass or fail);
2 usage error (argparse, stderr); 4 I/O error (stderr 'io error: <message>').
Never writes files. Standard library only; Python >= 3.8.
Card: odd/P150-gate-output/outcomes/O-01-gate-log-summary.md.
"""
from __future__ import annotations

import argparse
import collections
import re
import sys
from typing import BinaryIO, List, Optional

NAME_RE = re.compile(r"[A-Za-z0-9_.-]{1,40}")            # fullmatch (R-2)
EXIT_CODE_RE = re.compile(r"[0-9]{1,3}")                 # fullmatch, then <= 255 (J-5)
ANSI_CSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")      # same literal as agentic_test_summary.py
FAILURE_RE = re.compile(                                  # J-1; re.search on window = line[:MATCH_WINDOW], only if ":" in window
    r"(?P<file>[^\s:\"'()\[\]<>]*[^\s:\"'()\[\]<>.]\.[A-Za-z][A-Za-z0-9]*)"
    r":(?P<line>[0-9]{1,9})(?::[0-9]{1,9})?(?![0-9A-Za-z])[:\s]*(?P<text>.*)"
)
MAX_FAILURES = 10
TAIL_LINES = 10
TEXT_MAX = 200
MATCH_WINDOW = 1000
EXIT_OK, EXIT_USAGE, EXIT_IO = 0, 2, 4


def normalize_line(raw: bytes) -> str:
    """Strip one trailing b'\\n', decode UTF-8 with errors='replace', remove every
    ANSI_CSI match and every '\\r'."""


def to_ascii(text: str) -> str:
    """'\\t' -> ' '; other code points < 32, 127, and every code point > 127 -> '?';
    everything else unchanged. len(result) == len(text)."""


def summarize(name: str, log_path: str, exit_code: int, stream: BinaryIO) -> List[str]:
    """Read stream line by line (split on b'\\n' only) and return the output
    lines without their newlines, in output order (summary, failures, tail)."""


def main(argv: Optional[List[str]] = None) -> int:
    """Parse args -> open --log 'rb' -> summarize -> write every line + '\\n' to
    stdout in one go."""


if __name__ == "__main__":
    sys.exit(main())
```

Exact formats (`name`, `n`, `m`, `total` are rendered with `str()`):

```text
gate summary: {name} exit={exit_code} lines={total} matched={m} log={to_ascii(log_path)}
gate failure: {name} {to_ascii(file)[:200]}:{line}: {to_ascii(text)[:200]}
gate tail: {name} {to_ascii(line)[:200]}
```

### Defensive contract

```text
main(argv) -> int   (CLI entry: `summarize --name --log --exit-code`)
  Validates:  subcommand → exactly `summarize`; --name → required, fullmatch [A-Za-z0-9_.-]{1,40};
              --log → required, a path opened 'rb'; --exit-code → required, fullmatch [0-9]{1,3}, int ≤ 255
  Fails with: any argument violation (missing/unknown option, no subcommand, bad --name, bad --exit-code)
              → argparse SystemExit(2), stderr starts 'usage: ', stdout empty;
              OSError opening or reading --log (missing file, directory, permission) → stderr
              'io error: <message>', return 4, stdout empty
  Invariants: writes no file; prints stdout only after the whole log was read; returns 0 whenever a
              summary is printed, whatever --exit-code is (never decides pass or fail); any other
              exception propagates (exit 1, traceback) — a helper failure the gate treats as fallback

summarize(name, log_path, exit_code, stream) -> List[str]
  Validates:  none — internal, inputs validated by main()
  Fails with: OSError from stream.read/iteration (main() maps it to exit 4); never raises for any bytes
  Invariants: pure apart from reading stream; result = 1 summary line + ≤ MAX_FAILURES failure lines
              + (exit_code != 0 ? min(TAIL_LINES, total) : 0) tail lines; every line is ASCII with no
              '\n'; matched counts every matching line; failure and tail <file>/<text> parts ≤ TEXT_MAX;
              the summary line is never cut; memory bounded by the longest single line

normalize_line(raw) -> str / to_ascii(text) -> str
  Validates:  none — internal, any bytes / any str accepted
  Fails with: never fails
  Invariants: pure; normalize_line output has no '\r', no '\n', no CSI sequence;
              to_ascii output is printable ASCII plus ' ', same length as input

Summary output format (wire format consumed by the loop and by O-02)
  Validates:  n/a (produced, not consumed, by the helper)
  Fails with: n/a
  Invariants: first line always starts 'gate summary: ' on exit 0; failure lines start 'gate failure: ';
              tail lines start 'gate tail: '; line order summary → failures → tail
```

### 5.2 Acceptance harness — `check_gate_output_contract` in `scripts/lint_plugin.py` (written by the test engineer)

```python
# --- Gate-output contract (card: odd/P150-gate-output/outcomes/O-01-gate-log-summary.md) ---

GO_PREFIX = "gate-output contract: "
GO_HELPER = "scripts/agentic_gate_summary.py"
GO_SKILL = "skills/agentic-backlog/SKILL.md"
GO_SECTION = "**Gate logs and summary.**"                       # span start (line containing it)
GO_SECTION_END = "**Test summary (`commands.test_summary` set).**"  # span end, exclusive; absent → EOF
GO_CAPTURE_LINE = 'bash -o pipefail -c "$CMD" > .agentic-backlog/gate/<item>-<name>.log 2>&1'
GO_MKDIR_CMD = "mkdir -p .agentic-backlog/gate"
GO_MKDIR_SENTENCE = f"Before the first command of step 2.3 or 2.4, run `{GO_MKDIR_CMD}`."   # built from GO_MKDIR_CMD: cannot drift
# Required verbatim inside the span, in report order.
GO_SENTENCES: Tuple[str, ...] = (
    GO_MKDIR_SENTENCE,
    "`pre_gate-<i>`",
    "An auto-detected chain is not split: it runs as one command, as today, and is logged as `test`",
    "the remaining non-test part stays one chain and is logged as `build`",
    "with the redirection outside the whole wrapper (`flock` included)",
    "the test command still runs once",
    'agentic_gate_summary.py" summarize',
    "gate summary never decides pass or fail",
    "never the reason line of a verdict",
    "never changes the verdict and is not `infra`",
    "give the log path only",
    "When step 2 ends, print the line `GATE_EXIT=<n>`",
    "also when step 2 fails before any command runs",
    "0 only when step 2 passes",
    "or 1 when step 2 failed with no non-zero command",
)
# Required verbatim anywhere in GO_SKILL.
GO_FILE_ANCHORS: Tuple[str, ...] = (
    "as in **Gate logs and summary** in step 2.4",
)
GO_CAPTURE_TIMEOUT_S = 30

# One helper self-test case:
#   (id, helper args — "{log}" → str(<tmp>/<log_name>), "{tmp}" → str(<tmp>),
#    log_name under <tmp> (None: the default <id>.log),
#    log bytes written before the run (None: no file written; then "{log}" must not be used),
#    expected exit code,
#    expected stdout ("{log}" replaced as in args; compared exactly),
#    stderr rule: "" (must be empty) | a prefix stderr must start with)
GoCase = Tuple[str, Tuple[str, ...], Optional[str], Optional[bytes], int, str, str]
# One capture self-test case: (id, <name> substitute, $CMD, expected bash status, expected log bytes)
GoCaptureCase = Tuple[str, str, str, int, bytes]


def _go_cases() -> List[GoCase]: ...
def _go_capture_cases() -> List[GoCaptureCase]: ...
def _selftest_gate_summary(helper: Path) -> List[str]: ...
def _selftest_capture_line() -> List[str]: ...
def check_gate_output_contract(root: Path) -> None: ...
```

**Red stage stub.** With the check, the test engineer creates `scripts/agentic_gate_summary.py` as a stub that parses nothing, prints nothing and exits 0 (for example `import sys; sys.exit(0)`), so every `G-*` case fails on its stdout comparison and every `E-*` case on its exit code, each with its own `self-test <id>:` line. Step 1 replaces the stub.

**`check_gate_output_contract(root)` order and messages** (each is `report(path, line, GO_PREFIX + msg, root)`):

1. Read `GO_SKILL` (UTF-8). Unreadable → `file does not exist` at `GO_SKILL:1`. Skip steps 2–4.
2. No line contains `GO_SECTION` → `missing section '**Gate logs and summary.**'` at `GO_SKILL:1`. Skip step 3. Otherwise the span is from that line up to the first later line containing `GO_SECTION_END` (exclusive). If no later line contains `GO_SECTION_END`, report `section not before '**Test summary (`commands.test_summary` set).**'` at the section line (no silent fallback to EOF); the span then runs to EOF so the sentence checks still run.
3. For each `s` in `GO_SENTENCES` not in the span → `missing sentence '<s>'` at the section line. No span line whose `.strip()` equals `GO_CAPTURE_LINE` → `missing capture line '<GO_CAPTURE_LINE>'` at the section line (a substring check would accept `… 2>&1 || true`).
4. For each `a` in `GO_FILE_ANCHORS` not in the whole skill → `missing anchor '<a>'` at `GO_SKILL:1`.
5. `GO_HELPER` not a file → `scripts/agentic_gate_summary.py does not exist` at `GO_HELPER:1`. Skip step 6.
6. For each failure of `_selftest_gate_summary(helper)` → `self-test <failure>` at `scripts/lint_plugin.py:1`.
7. Always: if `shutil.which("bash")` is None → exactly `capture self-test: bash not found` at `scripts/lint_plugin.py:1`; otherwise, for each failure of `_selftest_capture_line()` → `capture self-test <failure>` at `scripts/lint_plugin.py:1`.

**`_selftest_gate_summary(helper)`** runs every case through the existing `_run_helper(helper, args, "", tmp)` (check 9's runner: `sys.executable -I -B`, timeout `EVENT_HELPER_TIMEOUT_S`). All cases share one `tempfile.TemporaryDirectory()`. Failure texts, first mismatch only: `<id>: exit <got>, expected <n>; stdout: <first line>` / `<id>: stdout <got!r>, expected <exp!r>` / `<id>: stderr <first line!r>, expected empty` / `<id>: stderr <first line!r>, expected prefix <p!r>` / `<id>: exception <error>`. After all cases, the set of names in the temp directory must equal the set of `log_name`s written, else `W-no-writes: unexpected files [...]`. An `OSError` creating the directory gives `temporary directory unavailable: <error>`. It never raises.

**`_go_cases()`** (name is `unit` unless stated; `S(...)` = `"gate summary: unit exit=… lines=… matched=… log={log}\n"`):

| id | args after `summarize` | log bytes | exit | expected stdout | stderr |
|----|------------------------|-----------|------|-----------------|--------|
| `G-pass` | `--name unit --log {log} --exit-code 0` | `b"ok 1\nsrc/a.py:3: E1 boom\nlib/b.go:10:5: undefined: x\ndone\n"` | 0 | `"gate summary: unit exit=0 lines=4 matched=2 log={log}\ngate failure: unit src/a.py:3: E1 boom\ngate failure: unit lib/b.go:10: undefined: x\n"` | `""` |
| `G-noise` | `… --exit-code 0` | `b"listening on 127.0.0.1:8080\nstarted 10:11:12 ok\nconnect example.com:443 refused\n  File \"t.py\", line 3, in f\ntests/t.py::test_a FAILED\nat run (src/app.test.js:12:3)\n"` | 0 | `"gate summary: unit exit=0 lines=6 matched=2 log={log}\ngate failure: unit example.com:443: refused\ngate failure: unit src/app.test.js:12: )\n"` | `""` |
| `G-bounds` | `… --exit-code 1` | `f1.py:1: err 1\n` … `f12.py:12: err 12\n` then `tail 13\n` … `tail 25\n` (25 lines) | 0 | `"gate summary: unit exit=1 lines=25 matched=12 log={log}\n"` + `"gate failure: unit f<i>.py:<i>: err <i>\n"` for i = 1..10 + `"gate tail: unit tail <i>\n"` for i = 16..25 | `""` |
| `G-truncate` | `… --exit-code 1` | `b"x.py:1: " + b"a" * 300 + b"\n"` | 0 | `"gate summary: unit exit=1 lines=1 matched=1 log={log}\n" + "gate failure: unit x.py:1: " + "a" * 200 + "\n" + "gate tail: unit x.py:1: " + "a" * 192 + "\n"` | `""` |
| `G-long-path` | `… --exit-code 0`, log_name `"G-long-path-" + "p" * 200 + ".log"` | `b"ok\n"` | 0 | `"gate summary: unit exit=0 lines=1 matched=0 log={log}\n"` (one line, longer than 200 characters, never cut) | `""` |
| `G-window` | `… --exit-code 0` | `b"y" * 1500 + b" z.py:2: late\nz.py:2: early\n"` | 0 | `"gate summary: unit exit=0 lines=2 matched=1 log={log}\ngate failure: unit z.py:2: early\n"` | `""` |
| `G-truncate-file` | `… --exit-code 0` | `b"d" * 250 + b".py:1: x\n"` | 0 | `"gate summary: unit exit=0 lines=1 matched=1 log={log}\n" + "gate failure: unit " + "d" * 200 + ":1: x\n"` (the file part `d…d.py` is cut to its first 200 characters) | `""` |
| `G-tail-only` | `… --exit-code 3` | `b"alpha\n\nomega"` (no final newline) | 0 | `"gate summary: unit exit=3 lines=3 matched=0 log={log}\ngate tail: unit alpha\ngate tail: unit \ngate tail: unit omega\n"` | `""` |
| `G-empty` | `… --exit-code 1` | `b""` | 0 | `"gate summary: unit exit=1 lines=0 matched=0 log={log}\n"` | `""` |
| `G-normalize` | `… --exit-code 1` | `b"\x1b[31msrc/\xc3\xa9.py:7: bad \xe2\x9c\x97\x1b[0m\r\n\x07bell\xff\tend\n"` | 0 | `"gate summary: unit exit=1 lines=2 matched=1 log={log}\ngate failure: unit src/?.py:7: bad ?\ngate tail: unit src/?.py:7: bad ?\ngate tail: unit ?bell? end\n"` | `""` |
| `G-name-max` | `--name N --log {log} --exit-code 0` with `N = "Ab9_.-" + "x" * 34` (40 characters) | `b""` | 0 | `"gate summary: " + N + " exit=0 lines=0 matched=0 log={log}\n"` | `""` |
| `E-name-space` | `--name "a b" --log {log} --exit-code 0` | `b""` | 2 | `""` | `"usage: "` |
| `E-name-empty` | `--name "" …` | `b""` | 2 | `""` | `"usage: "` |
| `E-name-long` | `--name` + 41 × `x` … | `b""` | 2 | `""` | `"usage: "` |
| `E-name-nonascii` | `--name é …` | `b""` | 2 | `""` | `"usage: "` |
| `E-exit-256` | `… --exit-code 256` | `b""` | 2 | `""` | `"usage: "` |
| `E-exit-neg` | `… --exit-code -1` | `b""` | 2 | `""` | `"usage: "` |
| `E-exit-word` | `… --exit-code x` | `b""` | 2 | `""` | `"usage: "` |
| `E-exit-plus` | `… --exit-code +3` | `b""` | 2 | `""` | `"usage: "` |
| `E-no-log` | `summarize --name unit --exit-code 0` | None | 2 | `""` | `"usage: "` |
| `E-no-sub` | *(no args)* | None | 2 | `""` | `"usage: "` |
| `E-io-missing` | `--name unit --log {tmp}/absent.log --exit-code 1` | None | 4 | `""` | `"io error: "` |
| `E-io-dir` | `--name unit --log {tmp} --exit-code 1` | None | 4 | `""` | `"io error: "` |
| `E-opt-unknown` | `--name unit --log {log} --exit-code 0 --bogus` | `b""` | 2 | `""` | `"usage: "` |
| `E-sub-unknown` | `report --name unit --log {log} --exit-code 0` (no `summarize`) | `b""` | 2 | `""` | `"usage: "` |
| `E-no-name` | `--log {log} --exit-code 0` | `b""` | 2 | `""` | `"usage: "` |
| `E-no-exit` | `--name unit --log {log}` | `b""` | 2 | `""` | `"usage: "` |
| `E-exit-4digit` | `--name unit --log {log} --exit-code 0001` | `b""` | 2 | `""` | `"usage: "` |
| `G-exit-255` | `--name unit --log {log} --exit-code 255` | `b"a\nb\n"` | 0 | `"gate summary: unit exit=255 lines=2 matched=0 log={log}\ngate tail: unit a\ngate tail: unit b\n"` | `""` |

All rows except `E-no-sub` and `E-sub-unknown` start with `summarize`. **GoCase rule:** the log file is written iff its bytes are not None, under `log_name` when given, else `<tmp>/<id>.log`; `E-no-log`, `E-no-sub`, `E-io-missing` and `E-io-dir` have bytes None, so no file is written for them. The last six rows (`E-opt-unknown` … `G-exit-255`) were added by deviation E-1 (section 7); the 24 rows above them are unchanged. `{log}` in the expected stdout is the same `str(path)` that was passed. The expected outputs above were produced by running the `FAILURE_RE` literal and the J-2/J-4 rules on these exact bytes. `E-io-dir` uses a directory instead of `chmod 000`, because `chmod 000` still passes under root.

**`_selftest_capture_line()`**: called only when bash is present (the bash check and its message `capture self-test: bash not found` belong to step 7 of the check, so the return value and the reported text cannot disagree). For each case, in its own fresh, **empty** `tempfile.TemporaryDirectory()` T (the lint creates nothing in it), with `env={"PATH": os.environ.get("PATH", os.defpath), "CMD": cmd}`, `cwd=T`, `capture_output=True`, `timeout=GO_CAPTURE_TIMEOUT_S`: first run `subprocess.run(["bash", "-c", GO_MKDIR_CMD], …)`; a non-zero status → `<id>: mkdir status <got>`. Then run `subprocess.run(["bash", "-c", GO_CAPTURE_LINE.replace("<item>", "T1").replace("<name>", name)], …)`. Check, first mismatch only: status → `<id>: status <got>, expected <n>`; bash stdout non-empty → `<id>: stdout <got!r>, expected empty`; `T/.agentic-backlog/gate/T1-<name>.log` missing → `<id>: log missing`; log bytes differ → `<id>: log <got!r>, expected <exp!r>`; timeout/OSError → `<id>: exception <error>`. Never raises.

| id | name | `$CMD` | status | log bytes |
|----|------|--------|--------|-----------|
| `C-exit0` | `exit0` | `printf 'out 1\n'; printf 'err 1\n' >&2; exit 0` | 0 | `b"out 1\nerr 1\n"` |
| `C-exit3` | `exit3` | `printf 'out 3\n'; printf 'err 3\n' >&2; exit 3` | 3 | `b"out 3\nerr 3\n"` |

**Every problem message the check can emit** (all prefixed `gate-output contract: `), each with its mutant row (M) or review-only entry (RO):

| Message | Covered by |
|---------|------------|
| `file does not exist` | M: skill missing |
| `missing section '**Gate logs and summary.**'` | M: section missing |
| `section not before '**Test summary (`commands.test_summary` set).**'` | M: block moved after Test summary |
| `missing sentence '<s>'` | M: each sentence; mkdir sentence |
| `missing capture line '<GO_CAPTURE_LINE>'` | M: capture line |
| `missing anchor '<a>'` | M: file anchor |
| `scripts/agentic_gate_summary.py does not exist` | M: helper missing |
| `self-test <id>: exit <got>, expected <n>; stdout: <first line>` | M: name charset, exit-code check, io error, required options, … |
| `self-test <id>: stdout <got!r>, expected <exp!r>` | M: failure bound, truncation, window, regex, normalization, … |
| `self-test <id>: stderr <first line!r>, expected empty` | M: helper stderr on success |
| `self-test <id>: stderr <first line!r>, expected prefix <p!r>` | M: io error message prefix |
| `self-test W-no-writes: unexpected files [...]` | M: never writes |
| `self-test <id>: exit -1, expected <n>; stdout: ` (helper timeout: `_run_helper` returns `(-1, "", "timeout")`) | M: helper timeout |
| `self-test <id>: exception <error>` (per-case exception) | RO-6 |
| `self-test temporary directory unavailable: <error>` | RO-6 |
| `capture self-test <id>: mkdir status <got>` | M: mkdir status |
| `capture self-test <id>: status <got>, expected <n>` | M: capture exec, status; mkdir exec |
| `capture self-test <id>: stdout <got!r>, expected empty` | M: capture stdout |
| `capture self-test <id>: log missing` | M: capture log missing |
| `capture self-test <id>: log <got!r>, expected <exp!r>` | M: capture exec, stderr |
| `capture self-test <id>: exception <error>` (capture timeout: `Command '[...]' timed out after <s> seconds`) | M: capture timeout; other exceptions RO-6 |
| `capture self-test: bash not found` | M: bash missing |

### Defensive contract

```text
check_gate_output_contract(root) -> None
  Validates:  root → an existing directory (guaranteed by main())
  Fails with: never raises; every violation becomes one report(...) line prefixed GO_PREFIX
              (messages above)
  Invariants: additive — reads files under root, writes only inside TemporaryDirectory instances,
              never imports the helper, appends to `problems` only, never alters other checks;
              called last in main()

_selftest_gate_summary(helper) -> List[str] / _selftest_capture_line() -> List[str]
  Validates:  none — internal, helper existence checked by the caller
  Fails with: never raises — per-case exceptions become '<id>: exception <error>'; temp-dir OSError →
              'temporary directory unavailable: <error>'; bash absence is handled by the caller (step 7)
  Invariants: every file written is under a TemporaryDirectory removed on return; the working tree
              is unchanged; subprocesses get a timeout
```

**Mutant table** (each mutant is applied to a temporary copy C of the repository and run with C's own lint as `python3 -I -B C/scripts/lint_plugin.py C`, so mutants of the lint itself are loaded. Expected: the listed problem line appears, i.e. the row is killable).

| Row | Mutation (in C) | Expected problem (substring) |
|-----|-----------------|------------------------------|
| helper missing | delete `scripts/agentic_gate_summary.py` | `gate-output contract: scripts/agentic_gate_summary.py does not exist` |
| skill missing | delete `skills/agentic-backlog/SKILL.md` | `skills/agentic-backlog/SKILL.md:1: gate-output contract: file does not exist` |
| section missing | delete the `**Gate logs and summary.**` marker | `gate-output contract: missing section` |
| block moved after Test summary (gate step 3 fix pass) | cut the whole `**Gate logs and summary.**` block and re-insert it before the next heading after the Test summary paragraph | `gate-output contract: section not before` |
| each sentence (15 mutants) | delete one `GO_SENTENCES` string from the span (move it outside the span for one of them, e.g. after `**Test summary (`) | `gate-output contract: missing sentence '<s>'` |
| mkdir sentence | delete `Before the first command of step 2.3 or 2.4, run `mkdir -p .agentic-backlog/gate`.` from the skill | `gate-output contract: missing sentence 'Before the first command of step 2.3 or 2.4, run `mkdir -p .agentic-backlog/gate`.'` |
| mkdir exec | in C's lint, set `GO_MKDIR_CMD = "mkdir -p .agentic-backlog"` | `capture self-test C-exit0: status 1, expected 0` (bash cannot open the log), plus the mkdir `missing sentence` row |
| capture line | remove ` 2>&1` from the line in the skill; separately, append ` || true` to it | `gate-output contract: missing capture line` (both) |
| file anchor | delete the step 2.3 pointer line | `gate-output contract: missing anchor` |
| capture exec, stderr | in C's lint, drop ` 2>&1` from `GO_CAPTURE_LINE` | `capture self-test C-exit0: log` |
| capture exec, status | in C's lint, append `; true` to `GO_CAPTURE_LINE` | `capture self-test C-exit3: status 0, expected 3` |
| bash missing | run the lint with `PATH=/nonexistent` (absolute `python3` path) | `capture self-test: bash not found` |
| failure bound | helper `MAX_FAILURES = 11` | `self-test G-bounds:` |
| tail bound / condition | helper `TAIL_LINES = 11`; separately, print the tail when exit == 0 | `self-test G-bounds:`; `self-test G-pass:` |
| tail when no match | helper prints the tail only when matched > 0 | `self-test G-tail-only:` |
| truncation | helper `TEXT_MAX = 201`; separately, cut the summary line to 200 | `self-test G-truncate:`; `self-test G-long-path:` |
| window | `window = text[:MATCH_WINDOW]` → `window = text` | `self-test G-window:` |
| file truncation (gate step 3 fix pass) | drop `[:TEXT_MAX]` on `found.group("file")` in the helper | `self-test G-truncate-file:` |

Removing the `":" in window` guard is an equivalent mutant (same output for every input, since `FAILURE_RE` cannot match without a `:`), so it has no row.
| regex | allow a digit-leading extension (`\.[A-Za-z0-9]+`) | `self-test G-noise:` |
| normalization | drop `to_ascii`; separately, drop `ANSI_CSI` removal | `self-test G-normalize:` |
| name charset | `NAME_RE` → `.{0,41}` | `self-test E-name-space:` (and the other `E-name-*`) |
| exit-code check | `--exit-code` as plain `type=int` | `self-test E-exit-256:` / `E-exit-plus:` |
| io error | catch `OSError` → print summary of empty log, exit 0 | `self-test E-io-missing:` |
| never writes | helper writes `<log>.seen` | `self-test W-no-writes:` |
| empty log | helper counts an empty file as 1 line | `self-test G-empty:` |
| name upper bound | `NAME_RE` → `{1,39}` | `self-test G-name-max:` |
| required --log | `--log` made optional (default `/dev/null`) | `self-test E-no-log:` |
| required subcommand | drop `sub.required = True` | `self-test E-no-sub:` |
| exit-code digits (E-1) | `EXIT_CODE_RE` → `[0-9]{1,4}` | `self-test E-exit-4digit:` |
| exit-code upper bound (E-1) | `> 255` → `> 254` | `self-test G-exit-255:` |
| required --name (E-1) | `--name` not required | `self-test E-no-name:` |
| required --exit-code (E-1) | `--exit-code` not required | `self-test E-no-exit:` |
| unknown option (E-1) | `parse_known_args` instead of `parse_args` | `self-test E-opt-unknown:` |
| helper stderr on success | helper writes `note\n` to stderr after a summary | `self-test G-pass: stderr 'note', expected empty` |
| io error message prefix | helper writes `IO error: …` instead of `io error: …` | `self-test E-io-missing: stderr` … `expected prefix 'io error: '` |
| helper timeout | in C's lint, `EVENT_HELPER_TIMEOUT_S = 1e-06` (check 9 rows also fire) | `self-test G-pass: exit -1, expected 0` |
| mkdir status | in C's lint, `GO_MKDIR_CMD = "mkdir -p /proc/x/y"` (fails) | `capture self-test C-exit0: mkdir status 1` |
| capture stdout | in C's lint, prefix `GO_CAPTURE_LINE` with `echo x; ` | `capture self-test C-exit0: stdout b'x\n', expected empty` |
| capture log missing | in C's lint, change the log path read by `_go_capture_one` to `T1-<name>.txt` | `capture self-test C-exit0: log missing` |
| capture timeout | in C's lint, `GO_CAPTURE_TIMEOUT_S = 1e-06` | `capture self-test C-exit0: exception Command` … `timed out after 1e-06 seconds` |

`E-sub-unknown` has no natural mutant (the subcommand choice is argparse's own); its red evidence on the stub (exit 0 instead of 2) is its proof of being killable.

## 6. Steps

### Step 1 — Gate summary helper

**Goal:** Ship `scripts/agentic_gate_summary.py`, which prints the R-2 summary of one captured gate log and passes every `_go_cases()` case.

**File(s):** `scripts/agentic_gate_summary.py` (replaces the Red-stage stub; executable bit like `agentic_test_summary.py`)

**Types/Signatures:**

```python
NAME_RE = re.compile(r"[A-Za-z0-9_.-]{1,40}")
EXIT_CODE_RE = re.compile(r"[0-9]{1,3}")
ANSI_CSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")
FAILURE_RE = re.compile(
    r"(?P<file>[^\s:\"'()\[\]<>]*[^\s:\"'()\[\]<>.]\.[A-Za-z][A-Za-z0-9]*)"
    r":(?P<line>[0-9]{1,9})(?::[0-9]{1,9})?(?![0-9A-Za-z])[:\s]*(?P<text>.*)"
)
MAX_FAILURES, TAIL_LINES, TEXT_MAX, MATCH_WINDOW = 10, 10, 200, 1000
EXIT_OK, EXIT_USAGE, EXIT_IO = 0, 2, 4

def normalize_line(raw: bytes) -> str: ...
def to_ascii(text: str) -> str: ...
def summarize(name: str, log_path: str, exit_code: int, stream: BinaryIO) -> List[str]: ...
def _build_parser() -> argparse.ArgumentParser: ...
def main(argv: Optional[List[str]] = None) -> int: ...
```

**Implementation Notes:**
- Use the module docstring of section 5.1 and docstrings with `Validates / Fails with / Invariants`, in the style of `agentic_test_summary.py`. Use `from __future__ import annotations`, standard library only, and nothing newer than Python 3.8 (no `match`, no `str.removesuffix`).
- `_build_parser`: prog `agentic_gate_summary.py`; required subparser `summarize` (`sub.required = True`); options `--name`, `--log`, `--exit-code`, all `required=True` and plain strings. In `main`, after `parse_args`, validate `NAME_RE.fullmatch(name)` and `EXIT_CODE_RE.fullmatch(code) and int(code) <= 255`, and call `parser.error("argument --name: must match [A-Za-z0-9_.-]{1,40}")` / `parser.error("argument --exit-code: must be an integer 0-255")` on failure (exit 2, stderr starts `usage: `). `-1` reaches the value check because argparse accepts negative-number-looking values when no option looks like a number.
- `main`: `open(args.log, "rb")` and `summarize(...)` inside one `try/except OSError` → `sys.stderr.write("io error: {}\n".format(error))`, return 4. On success, `sys.stdout.write("".join(line + "\n" for line in lines))` and return 0, whatever `--exit-code` is.
- `summarize`: iterate `for raw in stream`. For each line: `total += 1`; `text = normalize_line(raw)`; `window = text[:MATCH_WINDOW]`; `m = FAILURE_RE.search(window) if ":" in window else None` (the pattern needs a `:`); if `m`: `matched += 1`, and while fewer than `MAX_FAILURES` are kept, append `"gate failure: {} {}:{}: {}".format(name, to_ascii(m.group("file"))[:TEXT_MAX], m.group("line"), to_ascii(m.group("text"))[:TEXT_MAX])`. Append `text` to `collections.deque(maxlen=TAIL_LINES)`. Build the summary line first in the result (J-3 format), then the failures, then, only if `exit_code != 0`, `"gate tail: {} {}".format(name, to_ascii(t)[:TEXT_MAX])` for each kept tail line.
- `normalize_line`: strip one trailing `b"\n"`, then `decode("utf-8", errors="replace")`, `ANSI_CSI.sub("", …)`, `.replace("\r", "")`.
- `to_ascii`: per character: `"\t"` → `" "`; `ord < 32` or `== 127` or `> 127` → `"?"`; else unchanged.
- The helper never opens a file for writing and never creates `__pycache__` (it is run with `-B`).
- It implements the Defensive contract blocks `main`, `summarize`, `normalize_line / to_ascii` of section 5.1.

**Done-when:** `python3 -I -B scripts/agentic_gate_summary.py summarize --name unit --log <file> --exit-code 1` reproduces the `G-bounds` and `G-normalize` expected stdout byte for byte. `python3 -I scripts/lint_plugin.py` reports no `gate-output contract: self-test` line. `scripts/__pycache__` does not exist.

### Step 2 — Gate step 2 wiring text

**Goal:** Wire the capture, the helper and `GATE_EXIT` into gate step 2 of `skills/agentic-backlog/SKILL.md` with insert-only edits, so that every `GO_SENTENCES`, `GO_CAPTURE_LINE` and `GO_FILE_ANCHORS` string is present.

**File(s):** `skills/agentic-backlog/SKILL.md`

**Types/Signatures:** (inserted text, verbatim)

(a) A new line directly after `   3. **`pre_gate`.** Run each `pre_gate` command from the [project config](#project-config).`:

```markdown
      Capture and summarize each `pre_gate` command as in **Gate logs and summary** in step 2.4.
```

(b) A new block after the 2.4 paragraph ending `refreshing `heartbeat_at` while waiting.` and before `      **Test summary (`commands.test_summary` set).**`, with a blank line on each side:

````markdown
      **Gate logs and summary.** Every command of steps 2.3 and 2.4 writes its full output to a log file, and a helper prints a bounded summary of that log. The names are `pre_gate-<i>` (the i-th `pre_gate` command, counting from 1), `build`, `lint` and `test`; each configured command runs as one command under its own name. Naming never changes which commands run, their grouping or their lock. An auto-detected chain is not split: it runs as one command, as today, and is logged as `test`. When `commands.test_summary` is set, step 2.4 already splits an auto-detected chain and only its test part runs in step 2.4.1; the remaining non-test part stays one chain and is logged as `build`. A command the project does not have gets no log.
      1. Before the first command of step 2.3 or 2.4, run `mkdir -p .agentic-backlog/gate`. Then run each command under its locks with the redirection outside the whole wrapper (`flock` included), so the exit status is the command's own, exit 75 included. Replace `<item>` and `<name>` before running it:

         ```bash
         bash -o pipefail -c "$CMD" > .agentic-backlog/gate/<item>-<name>.log 2>&1
         ```

         A locked command puts the `flock -E 75 -w <locks.wait_s> <lock file>` prefix before `bash` and keeps the redirection at the end. When `commands.test_summary` is set, the test log is the file of step 2.4.1 below, and the test command still runs once.
      2. After each command, run the helper and record its stdout verbatim in the report under gate step 2:

         ```bash
         timeout 120 python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_gate_summary.py" summarize \
             --name <name> --log .agentic-backlog/gate/<item>-<name>.log --exit-code <command exit status>
         ```

         It prints one `gate summary:` line, at most 10 `gate failure:` lines (log lines that match its `file:line` pattern) and, when the exit status is not 0, the last 10 log lines as `gate tail:` lines.
      3. The gate summary never decides pass or fail. Each command's exit status, the `commands.test_summary` rule, the "Nothing ran" check and the infra classification decide as before, and they read the log file, never the summary. Gate summary lines are display only: they are never the reason line of a verdict. A failure of `agentic_gate_summary.py` (exit 2, exit 4 when it cannot read the log, any other non-zero exit, 124 from `timeout`, no `python3`) never changes the verdict and is not `infra`: record `gate summary unavailable: <name>` and give the log path only. A failure of the `commands.test_summary` helper stays governed by step 2.4.5.
      4. When step 2 ends, print the line `GATE_EXIT=<n>` and record it in the report under gate step 2, also when step 2 fails before any command runs (for example a step 2.1 merge conflict or a step 2.2 verifier-integrity FAIL). `<n>` is 0 only when step 2 passes; otherwise it is the first non-zero exit status among the logged commands (`pre_gate-<i>`, `build`, `lint`, `test`), in command order (`git`, `grep`, `mkdir`, `timeout` and both helpers never count), or 1 when step 2 failed with no non-zero command (for example the `commands.test_summary` rule or the "Nothing ran" check).
````

**Implementation Notes:**
- Insert only. Do not edit, move or renumber any existing line. In particular leave untouched: 2.4.1–2.4.5, the `**Format requirement.**` paragraph, `Fail on any non-zero exit, and keep the failing output (trimmed) for the fix pass.` (O-02), the "Nothing ran" bullet in 2.2, and every `TS_ANCHORS` / `TEST_SUMMARY_REASONS` string.
- Indentation: (a) and the block's first paragraph use 6 spaces, like the sibling `**Test summary**` paragraph. Numbered items use 6 spaces plus `N. `; fenced code inside items uses 9 spaces, as in 2.4.3.
- Keep `GO_CAPTURE_LINE` and `GO_MKDIR_SENTENCE` byte-identical to section 5.2 (unquoted path, `"$CMD"`, single spaces).
- Implements J-6 (fallback, not `infra`), J-7 (`GATE_EXIT` whenever step 2 ends), J-8 (names; chain not split; single test run), J-9 (placement, reason-line sentence), J-10 (capture line form).

**Done-when:** `python3 -I scripts/lint_plugin.py` exits 0 with 0 problems. `git diff -U0 skills/agentic-backlog/SKILL.md` shows only `+` lines (no `-` lines). `check_test_summary_contract` still reports nothing. `claude plugin eval . --tag smoke --ablation none --runs 1 --trust-plugin --no-publish --scaffold --threshold 1` passes once, and `claude plugin eval . --case gate-reads-test-summary --ablation none --runs 3 -j 3 --trust-plugin --no-publish --scaffold` passes 3/3.

## 7. Delivery Record

**Delivered:** 2026-12-13   **Baseline:** `fff1ef6`

| Criterion | Test (path › name) | Red evidence | Green evidence |
|-----------|--------------------|--------------|----------------|
| AC-1 | `scripts/lint_plugin.py` › `check_gate_output_contract` G-pass, G-noise | failed on the stub: stdout '' vs expected | passed |
| AC-2 | › G-bounds, G-truncate, G-truncate-file, G-long-path, G-window | failed on the stub: stdout | passed |
| AC-3 | › G-tail-only, G-empty, G-exit-255 | failed on the stub: stdout | passed |
| AC-4 | › G-normalize | failed on the stub: stdout | passed |
| AC-5 (failure path) | › G-name-max, E-* (17 cases), W-no-writes | E-*: exit 0 vs 2/4; G-name-max: stdout; W-no-writes passed on the stub (it writes nothing), killed by the "writes" mutant | passed |
| AC-6 | › C-exit0, C-exit3 | passed on the stub (shell-only, independent of the helper); killed by the mkdir/capture mutants | passed |
| AC-7 | section/sentence/anchor rows + placement check (`section not before`) + mutant table; smoke suite; `gate-reads-test-summary` ×3 | missing section + missing anchor on the unedited SKILL.md | lint 0 problems; 56 mutants + baseline, all killed at Green; new totals after the gate step 3 fix pass: see `evidence/mut_gate_output.txt`; smoke 8/8; `gate-reads-test-summary` 3/3 after Step 2 and 3/3 on the final text |

**Files changed:** `scripts/agentic_gate_summary.py` — new gate-log summary helper; `scripts/lint_plugin.py` — `check_gate_output_contract` (+316); `skills/agentic-backlog/SKILL.md` — insert-only gate step 2.3/2.4 wiring (+20/−0); `README.md`, `CLAUDE.md` — docs; `odd/P150-gate-output/map.md` — status, decisions, learnings; this card; `outcomes/O-01-evidence.md` and `outcomes/evidence/` (`mut_gate_output.py` mutant runner, `mut_gate_output.txt` its output, `e1-harness.diff`, `go-red-e1.txt`) — delivery evidence.
**Tests:** 31 helper/capture self-test cases (30 at Green + `G-truncate-file`) and the placement check; mutants: 56 mutants + baseline at Green, new totals in `evidence/mut_gate_output.txt` — command: `python3 -I scripts/lint_plugin.py` — result: 0 problems; `python3 -I -B outcomes/evidence/mut_gate_output.py <repo> <scratch>` — all killed.
**Gate step 3 fix pass (2026-12-13):** G-truncate-file and the placement check added; evidence files restored (a loop scrub bug had committed them empty).
**Review findings:** 3 found, 3 fixed, 0 open (5-1 GATE_EXIT scope, 2-1 helper naming, 3-DP5 regex guard).
**Docs updated:** README.md, CLAUDE.md.
**Deviations from card:** E-1, E-2 (below).
**Learnings:** (1) A mutant run against declared failure modes finds untested paths that a case table written from the happy path misses; budget for it before red. (2) Review wording fixes must be checked against pinned lint fragments before applying. (3) The map glossary GATE_EXIT row and R-2's "non-ASCII bytes" wording are narrower than the card; refine recommended.

**Deviations recorded during delivery:**
- **E-1 (Green stage, advisor-reviewed):** the acceptance harness was reopened once after Red, additively. The Green mutant run found the card self-contradictory on the bash-missing message and five declared failure modes without a case. The 24 original helper cases and 2 capture cases stay byte-identical. Added: `E-opt-unknown`, `E-sub-unknown`, `E-no-name`, `E-no-exit`, `E-exit-4digit`, `G-exit-255`, each with red evidence on the stub plus a mutant row (`E-sub-unknown`: stub red evidence only). The bash check moved to step 7 of the check so that it reports exactly `capture self-test: bash not found`. The GoCase file-writing rule was clarified, a problem-message inventory was added, and RO-6 to RO-8 were added.
- **E-2 (Scoped Review, advisor-reviewed):** three review fixes, card text only; the lint harness `scripts/lint_plugin.py` is unchanged and every `GO_SENTENCES` fragment stays verbatim. (5-1) Block item 4 counts only the logged commands (`pre_gate-<i>`, `build`, `lint`, `test`) for the first non-zero exit status; J-7 and RO-3 updated. (2-1) Block item 3 names `agentic_gate_summary.py` as the helper whose failure falls back, and leaves `commands.test_summary` helper failures to step 2.4.5; RO-2 updated. (3-DP5) The helper skips the regex when the 1000-character window has no `:`; J-1's cost claim now says per line, not per log; the window mutant is restated and the guard removal is declared an equivalent mutant.
