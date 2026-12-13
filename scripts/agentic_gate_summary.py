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
FAILURE_RE = re.compile(                                  # J-1; re.search on line[:MATCH_WINDOW]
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
    ANSI_CSI match and every '\\r'.

    Validates:  none — internal, any bytes accepted
    Fails with: never fails
    Invariants: pure; the result has no '\\r', no '\\n' (for a single-line input)
                and no CSI sequence
    """
    if raw.endswith(b"\n"):
        raw = raw[:-1]
    text = raw.decode("utf-8", errors="replace")
    return ANSI_CSI.sub("", text).replace("\r", "")


def to_ascii(text: str) -> str:
    """'\\t' -> ' '; other code points < 32, 127, and every code point > 127 -> '?';
    everything else unchanged. len(result) == len(text).

    Validates:  none — internal, any str accepted
    Fails with: never fails
    Invariants: pure; the result is printable ASCII plus ' ' and has the same
                length as the input
    """
    out = []
    for char in text:
        code = ord(char)
        if char == "\t":
            out.append(" ")
        elif code < 32 or code >= 127:
            out.append("?")
        else:
            out.append(char)
    return "".join(out)


def summarize(name: str, log_path: str, exit_code: int, stream: BinaryIO) -> List[str]:
    """Read stream line by line (split on b'\\n' only) and return the output
    lines without their newlines, in output order (summary, failures, tail).

    Validates:  none — internal, inputs validated by main()
    Fails with: OSError from stream iteration (main() maps it to exit 4); never
                raises for any bytes
    Invariants: pure apart from reading stream; result = 1 summary line +
                <= MAX_FAILURES failure lines + (exit_code != 0 ?
                min(TAIL_LINES, total) : 0) tail lines; every line is ASCII with
                no '\\n'; matched counts every matching line; failure and tail
                <file>/<text> parts are <= TEXT_MAX; the summary line is never
                cut; memory is bounded by the longest single line
    """
    total = 0
    matched = 0
    failures: List[str] = []
    tail: "collections.deque[str]" = collections.deque(maxlen=TAIL_LINES)
    for raw in stream:
        total += 1
        text = normalize_line(raw)
        window = text[:MATCH_WINDOW]
        found = FAILURE_RE.search(window) if ":" in window else None
        if found:
            matched += 1
            if len(failures) < MAX_FAILURES:
                failures.append("gate failure: {} {}:{}: {}".format(
                    name,
                    to_ascii(found.group("file"))[:TEXT_MAX],
                    found.group("line"),
                    to_ascii(found.group("text"))[:TEXT_MAX]))
        tail.append(text)
    lines = ["gate summary: {} exit={} lines={} matched={} log={}".format(
        name, exit_code, total, matched, to_ascii(log_path))]
    lines.extend(failures)
    if exit_code != 0:
        lines.extend("gate tail: {} {}".format(name, to_ascii(line)[:TEXT_MAX]) for line in tail)
    return lines


def _build_parser() -> argparse.ArgumentParser:
    """argparse with the required subcommand `summarize` (--name, --log and
    --exit-code, all required plain strings).

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    parser = argparse.ArgumentParser(
        prog="agentic_gate_summary.py",
        description="Print a bounded summary of a captured agentic-backlog gate command log.")
    sub = parser.add_subparsers(dest="command", metavar="{summarize}")
    sub.required = True
    summarize_cmd = sub.add_parser("summarize", help="summarize one captured command log")
    summarize_cmd.add_argument("--name", required=True, help="command name, [A-Za-z0-9_.-]{1,40}")
    summarize_cmd.add_argument("--log", required=True, help="path of the captured command output")
    summarize_cmd.add_argument("--exit-code", required=True, help="exit status of the command, 0-255")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    """Entry point. Order: parse and validate args -> open --log 'rb' ->
    summarize -> write every line + '\\n' to stdout in one go.

    Validates:  subcommand -> exactly `summarize`; --name -> required, fullmatch
                [A-Za-z0-9_.-]{1,40}; --log -> required, a path opened 'rb';
                --exit-code -> required, fullmatch [0-9]{1,3}, int <= 255
    Fails with: any argument violation (missing/unknown option, no subcommand,
                bad --name, bad --exit-code) -> argparse SystemExit(2), stderr
                starts 'usage: ', stdout empty; OSError opening or reading --log
                (missing file, directory, permission) -> stderr
                'io error: <message>', return 4, stdout empty
    Invariants: writes no file; prints stdout only after the whole log was read;
                returns 0 whenever a summary is printed, whatever --exit-code is
                (never decides pass or fail); any other exception propagates
                (exit 1, traceback) — a helper failure the gate treats as fallback
    """
    parser = _build_parser()
    args = parser.parse_args(argv)
    if not NAME_RE.fullmatch(args.name):
        parser.error("argument --name: must match [A-Za-z0-9_.-]{1,40}")
    if not EXIT_CODE_RE.fullmatch(args.exit_code) or int(args.exit_code) > 255:
        parser.error("argument --exit-code: must be an integer 0-255")
    exit_code = int(args.exit_code)
    try:
        with open(args.log, "rb") as handle:
            lines = summarize(args.name, args.log, exit_code, handle)
    except OSError as error:
        sys.stderr.write("io error: {}\n".format(error))
        return EXIT_IO
    sys.stdout.write("".join(line + "\n" for line in lines))
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
