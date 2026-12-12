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
OPTIONAL_GROUPS: Tuple[str, ...] = ("skipped",)           # absent or non-participating -> 0
ANSI_CSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")       # spec 3.2 pattern, compiled (A-7); removed before matching, with "\r"
COUNT = re.compile(r"[0-9]+")                              # spec 3.2 pattern, compiled (A-7); fullmatch: ASCII digits only
COUNT_MAX_DIGITS = 18                                      # a longer count is a rule c bad count (int() caps digits on Python >= 3.11)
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
    raw = stream.read().decode("utf-8", errors="replace")
    return raw[:-1] if raw.endswith("\n") else raw


def compile_pattern(raw: str) -> "re.Pattern[str]":
    """Validate and compile the summary pattern with re.MULTILINE, in this order
    (the first failure wins): empty, literal newline, compile, group passed,
    group failed.

    Validates:  raw -> non-empty; no '\\n'; compiles; pattern.groupindex has
                'passed' and 'failed'
    Fails with: ConfigError("empty pattern") | ConfigError("contains a newline") |
                ConfigError("does not compile: <str(re.error)>") |
                ConfigError("missing group passed") | ConfigError("missing group failed")
    Invariants: pure
    """
    if raw == "":
        raise ConfigError("empty pattern")
    if "\n" in raw:
        raise ConfigError("contains a newline")
    try:
        compiled = re.compile(raw, re.MULTILINE)
    except (re.error, OverflowError, RecursionError) as error:  # all compile failures are config errors
        raise ConfigError("does not compile: {}".format(error))
    for group in REQUIRED_GROUPS:
        if group not in compiled.groupindex:
            raise ConfigError("missing group {}".format(group))
    return compiled


def normalize_log(data: bytes) -> str:
    """Decode as UTF-8 with errors='replace', then remove every ANSI_CSI match
    and every '\\r'.

    Validates:  none — any bytes are accepted (EC-3, EC-4, EC-5)
    Fails with: never fails
    Invariants: pure; the result contains no '\\r' and no CSI sequence
    """
    text = data.decode("utf-8", errors="replace")
    return ANSI_CSI.sub("", text).replace("\r", "")


def show_value(value: Optional[str]) -> str:
    """Render a rule-c value: 'None' for a non-participating group, else
    repr(value)[:VALUE_MAX] (assumption A-1). The result never contains a newline.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure; len(result) <= VALUE_MAX
    """
    if value is None:
        return "None"
    return repr(value)[:VALUE_MAX]


def apply_rules(pattern: "re.Pattern[str]", log: bytes, exit_code: int) -> Tuple[int, str]:
    """Rules a-f of spec 4.1 C, in order; the first rule that applies decides.
    Returns (EXIT_FAIL | EXIT_PASS, the stdout line without its newline):
      a. exit_code != 0            -> (1, 'test summary: exit status <n>')
      b. no match in the
         normalized log            -> (1, 'test summary: no match')
      c. first bad count, matches
         in order, groups in the
         order passed, failed,
         skipped                   -> (1, 'test summary: bad count <group>=<value>')
      d. F = sum failed > 0        -> (1, 'test summary: <F> failed')
      e. sum passed + F == 0       -> (1, 'test summary: nothing ran')
      f. otherwise                 -> (0, 'test summary: <P> passed, 0 failed, <S> skipped (<k> matches)')

    Validates:  none — internal, pattern from compile_pattern(), log read by main(),
                exit_code parsed by argparse
    Fails with: never raises for any bytes or int
    Invariants: pure; every match is evaluated and summed (never last-match);
                the line never contains '\\n'
    """
    if exit_code != 0:
        return EXIT_FAIL, "{}exit status {}".format(PREFIX, exit_code)

    matches = list(pattern.finditer(normalize_log(log)))
    if not matches:
        return EXIT_FAIL, PREFIX + "no match"

    has_skipped = "skipped" in pattern.groupindex
    passed_total = failed_total = skipped_total = 0
    for match in matches:
        for group in REQUIRED_GROUPS:
            value = match.group(group)
            if value is None or not COUNT.fullmatch(value) or len(value) > COUNT_MAX_DIGITS:
                return EXIT_FAIL, "{}bad count {}={}".format(PREFIX, group, show_value(value))
        if has_skipped:
            skipped = match.group("skipped")
            if skipped is not None and (not COUNT.fullmatch(skipped) or len(skipped) > COUNT_MAX_DIGITS):
                return EXIT_FAIL, "{}bad count skipped={}".format(PREFIX, show_value(skipped))
        else:
            skipped = None
        passed_total += int(match.group("passed"))
        failed_total += int(match.group("failed"))
        skipped_total += int(skipped) if skipped is not None else 0

    if failed_total > 0:
        return EXIT_FAIL, "{}{} failed".format(PREFIX, failed_total)
    if passed_total + failed_total == 0:
        return EXIT_FAIL, PREFIX + "nothing ran"
    return EXIT_PASS, "{}{} passed, 0 failed, {} skipped ({} matches)".format(
        PREFIX, passed_total, skipped_total, len(matches))


def _build_parser() -> argparse.ArgumentParser:
    """argparse with required subcommands `validate` (no options) and `check`
    (--log PATH required, --exit-code INT required, type=int).

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    parser = argparse.ArgumentParser(
        prog="agentic_test_summary.py",
        description="Validate or apply the agentic-backlog test summary pattern "
                    "(the pattern is read from stdin).")
    sub = parser.add_subparsers(dest="command", metavar="{validate,check}")
    sub.required = True
    sub.add_parser("validate", help="validate the pattern read from stdin")
    check = sub.add_parser("check", help="apply rules a-f to a captured test log")
    check.add_argument("--log", required=True, help="path of the captured test output")
    check.add_argument("--exit-code", required=True, type=int,
                       help="exit status of the test command")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    """Entry point. Order: parse args -> read the pattern from stdin ->
    compile_pattern -> (`check` only) read the log file -> apply_rules -> write
    exactly one line + '\\n'.

    Validates:  argv -> argparse (a missing/unknown option, a missing
                subcommand or a non-integer --exit-code -> SystemExit(2), stderr);
                stdin pattern -> compile_pattern(); --log -> a readable file
    Fails with: ConfigError -> stdout 'config: invalid commands.test_summary
                (<reason>)', return 3 (also for `check`, before the log is read);
                OSError reading stdin or the log -> stderr 'io error: <message>',
                return 4
    Invariants: writes no file; prints exactly one stdout line for exits 0, 1
                and 3, and nothing on stdout for exits 2 and 4; any other
                exception propagates (exit 1 with a traceback and no
                'test summary:' line — a helper failure by the caller contract)
    """
    args = _build_parser().parse_args(argv)
    try:
        raw = read_pattern(sys.stdin.buffer)
    except OSError as error:
        sys.stderr.write("io error: {}\n".format(error))
        return EXIT_IO
    try:
        pattern = compile_pattern(raw)
    except ConfigError as error:
        sys.stdout.write("{}{})\n".format(CONFIG_PREFIX, error))
        return EXIT_CONFIG
    if args.command == "validate":
        sys.stdout.write(PREFIX + "pattern ok\n")
        return EXIT_PASS
    try:
        with open(args.log, "rb") as handle:
            log = handle.read()
    except OSError as error:
        sys.stderr.write("io error: {}\n".format(error))
        return EXIT_IO
    code, line = apply_rules(pattern, log, args.exit_code)
    sys.stdout.write(line + "\n")
    return code


if __name__ == "__main__":
    sys.exit(main())
