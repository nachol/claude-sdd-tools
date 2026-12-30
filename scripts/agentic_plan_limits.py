#!/usr/bin/env python3
"""Reject a plan or outcome card that holds file text instead of rules.

Usage:
    agentic_plan_limits.py check <file>...
    agentic_plan_limits.py self-test

``check`` prints one line per fenced block or step over its limit, in file and line order.
A block's count leaves out its two fence lines; a step's count includes its heading and ends
before the next heading of the same or a higher level.

Exit codes: 0 within the limits (or every self-test case passed), 1 a self-test case failed,
2 usage error, 3 at least one finding, 4 a file cannot be read (wins over 3).
"""

from __future__ import annotations

import contextlib
import io
import os
import re
import sys
import tempfile
from typing import Callable, Dict, List, Optional, Tuple

MAX_BLOCK_LINES = 80
"""Most lines a fenced block may hold between its two fences."""

MAX_STEP_LINES = 160
"""Most lines a step may hold, heading included."""

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_USAGE = 2
EXIT_FINDINGS = 3
EXIT_IO = 4

USAGE = "usage: agentic_plan_limits.py check <file>... | self-test"

FENCE_RE = re.compile(r"[ \t]*(`{3,}|~{3,})(.*)")
# An opening fence may follow list markers; a closing fence may not.
OPENING_RE = re.compile(r"[ \t]*(?:(?:[-+*]|\d{1,9}[.)])[ \t]+)*(`{3,}|~{3,})(.*)")
HEADING_RE = re.compile(r" {0,3}(#{1,6})(?:[ \t]+(.*))?$")
STEP_RE = re.compile(r"Step[ \t]*\d")


def _findings(text: str) -> List[Tuple[int, str]]:
    """Return ``(line, message)`` for every block and step over its limit, in line order.

    Validates:  none -- internal, text decoded by _check
    Fails with: never raises
    Invariants: pure
    """
    lines = text.split("\n")
    if lines[-1] == "":
        lines.pop()

    found: List[Tuple[int, str]] = []
    fence = ""                              # opening fence of the current block, "" outside
    opened = 0                              # line of that fence
    steps: List[Tuple[int, int]] = []       # (level, heading line) of the steps still open

    def close_block(length: int) -> None:
        if length > MAX_BLOCK_LINES:
            found.append((opened, f"fenced block has {length} lines (limit {MAX_BLOCK_LINES})"))

    def close_steps(level: int, end: int) -> None:
        """Close every open step that a heading of ``level`` after line ``end`` ends."""
        while steps and steps[-1][0] >= level:
            start = steps.pop()[1]
            length = end - start + 1
            if length > MAX_STEP_LINES:
                found.append((start, f"step has {length} lines (limit {MAX_STEP_LINES})"))

    for number, line in enumerate(lines, start=1):
        if fence:
            # Only a bare fence of the same character, at least as long, closes the block.
            match = FENCE_RE.match(line)
            if match and match.group(1).startswith(fence) and not match.group(2).strip():
                close_block(number - opened - 1)
                fence = ""
            continue
        match = OPENING_RE.match(line)
        # A backtick in a backtick fence's info string makes the line inline code, not a fence.
        if match and not (match.group(1)[0] == "`" and "`" in match.group(2)):
            fence, opened = match.group(1), number
            continue
        heading = HEADING_RE.match(line)
        if heading:
            level = len(heading.group(1))
            close_steps(level, number - 1)
            if level in (2, 3) and STEP_RE.match(heading.group(2) or ""):
                steps.append((level, number))

    if fence:
        close_block(len(lines) - opened)
    close_steps(1, len(lines))
    return sorted(found)


def _check(paths: List[str]) -> int:
    """Check every file, print its findings and return the exit code.

    Validates:  paths -> non-empty (guaranteed by main); each file readable UTF-8
    Fails with: unreadable or non-UTF-8 file -> "io error" on stderr, EXIT_IO, after the
                other files are checked; a limit exceeded -> EXIT_FINDINGS
    Invariants: read-only
    """
    unreadable = False
    over = False
    for path in paths:
        try:
            with open(path, encoding="utf-8-sig") as handle:
                text = handle.read()
        except (OSError, UnicodeDecodeError, ValueError) as error:
            reason = getattr(error, "strerror", None) or str(error)
            print(f"io error: {path}: {reason}", file=sys.stderr)
            unreadable = True
            continue
        for line, message in _findings(text):
            print(f"{path}:{line}: {message}")
            over = True
    if unreadable:
        return EXIT_IO
    return EXIT_FINDINGS if over else EXIT_OK


# --- self-test ----------------------------------------------------------------------------

def _run(args: List[str]) -> Tuple[int, List[str], str]:
    """Run ``main(args)`` and return ``(exit code, stdout lines, stderr)``."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue().splitlines(), err.getvalue()


def _write(directory: str, name: str, content: bytes) -> str:
    path = os.path.join(directory, name)
    with open(path, "wb") as handle:
        handle.write(content)
    return path


def _doc(directory: str, name: str, lines: List[str]) -> str:
    return _write(directory, name, ("\n".join(lines) + "\n").encode("utf-8"))


def _block(length: int, fence: str = "```") -> List[str]:
    return [fence] + ["x"] * length + [fence]


def _step(length: int, heading: str = "## Step 1.1 -- A") -> List[str]:
    return [heading] + ["x"] * (length - 1)


def _block_finding(path: str, line: int, length: int) -> str:
    return f"{path}:{line}: fenced block has {length} lines (limit {MAX_BLOCK_LINES})"


def _step_finding(path: str, line: int, length: int) -> str:
    return f"{path}:{line}: step has {length} lines (limit {MAX_STEP_LINES})"


def _expect(args: List[str], code: int, findings: List[str]) -> str:
    """Return "" when the run gives exactly this exit code and these findings, else why not."""
    got_code, got_findings, _ = _run(args)
    if (got_code, got_findings) == (code, findings):
        return ""
    return f"expected exit {code} {findings}, got exit {got_code} {got_findings}"


def _case_signatures_accepted(directory: str) -> str:
    path = _doc(directory, "signatures.md", [
        "## Step 1.1 -- Store", "", "```text", "Reserve(id: str, qty: int) -> Reservation",
        'error: "quota exceeded"', "```", "", "Done-when: the check exits 0.",
    ])
    return _expect(["check", path], EXIT_OK, [])


def _case_block_at_limit(directory: str) -> str:
    path = _doc(directory, "block-at.md",
                _block(MAX_BLOCK_LINES) + ["  " + line for line in _block(MAX_BLOCK_LINES, "~~~")])
    return _expect(["check", path], EXIT_OK, [])


def _case_block_over_limit(directory: str) -> str:
    length = MAX_BLOCK_LINES + 1
    path = _doc(directory, "block-over.md", ["# Plan", ""] + _block(length))
    return _expect(["check", path], EXIT_FINDINGS, [_block_finding(path, 3, length)])


def _case_nested_fence_copy(directory: str) -> str:
    # Each inner block and each gap is within the limit; only the outer block is over it.
    inner = ["text"] + _block(30) + ["~~~~", "````python"]
    body = inner * 3
    path = _doc(directory, "nested.md", ["# Copy", "````markdown"] + body + ["````"])
    return _expect(["check", path], EXIT_FINDINGS, [_block_finding(path, 2, len(body))])


def _case_unclosed_fence(directory: str) -> str:
    length = MAX_BLOCK_LINES + 1
    path = _doc(directory, "unclosed.md", ["```"] + ["x"] * length)
    return _expect(["check", path], EXIT_FINDINGS, [_block_finding(path, 1, length)])


def _case_step_at_limit(directory: str) -> str:
    path = _doc(directory, "step-at.md",
                _step(MAX_STEP_LINES, "### Step 2") + _step(MAX_STEP_LINES)
                + ["## Notes"] + ["x"] * MAX_STEP_LINES)
    return _expect(["check", path], EXIT_OK, [])


def _case_step_over_limit(directory: str) -> str:
    length = MAX_STEP_LINES + 1
    # A deeper heading stays inside the step; a heading of the same level ends it.
    body = _step(length - 1, "### Step 1") + ["#### Detail"]
    path = _doc(directory, "step-over.md",
                ["## Steps"] + body + ["### Step N"] + ["x"] * 5
                + _step(length, "## Step 2.A.1"))
    return _expect(["check", path], EXIT_FINDINGS, [
        _step_finding(path, 2, length),
        _step_finding(path, 2 + length + 6, length),
    ])


def _case_heading_in_fence(directory: str) -> str:
    body = ["## Step 1.1", "```", "## Not a heading", "```"] + ["x"] * (MAX_STEP_LINES - 3)
    path = _doc(directory, "heading.md", body + ["## End"])
    return _expect(["check", path], EXIT_FINDINGS, [_step_finding(path, 1, len(body))])


def _case_list_item_fence(directory: str) -> str:
    # A marker before a fence opens a block but never closes one.
    length = MAX_BLOCK_LINES + 1
    indented = ["  x"] * length
    body = ["- ```"] + ["x"] * (length - 1)
    path = _doc(directory, "list-item.md",
                ["- ```python"] + indented + ["  ```"]
                + ["1. ```sh", "   x", "   ```"]
                + ["```"] + body + ["```"])
    return _expect(["check", path], EXIT_FINDINGS, [
        _block_finding(path, 1, length),
        _block_finding(path, length + 6, len(body)),
    ])


def _case_inline_backticks(directory: str) -> str:
    # A backtick in the info string stops a backtick fence from opening, not a tilde fence.
    length = MAX_BLOCK_LINES + 1
    prose = ["```code``` opens this line"] + ["x"] * length
    path = _doc(directory, "inline.md", prose + ["~~~ `a`"] + ["x"] * length + ["~~~"])
    return _expect(["check", path], EXIT_FINDINGS,
                   [_block_finding(path, len(prose) + 1, length)])


def _case_several_files(directory: str) -> str:
    block, step = MAX_BLOCK_LINES + 1, MAX_STEP_LINES + 1
    first = _doc(directory, "first.md", _step(step) + ["## Other"] + _block(block))
    clean = _doc(directory, "clean.md", ["# Clean"])
    last = _doc(directory, "last.md", _block(block))
    return _expect(["check", first, clean, last], EXIT_FINDINGS, [
        _step_finding(first, 1, step),
        _block_finding(first, step + 2, block),
        _block_finding(last, 1, block),
    ])


def _case_unreadable_file(directory: str) -> str:
    length = MAX_BLOCK_LINES + 1
    missing = os.path.join(directory, "missing.md")
    binary = _write(directory, "binary.md", b"\xff\xfe\x00")
    over = _doc(directory, "over.md", _block(length))
    code, findings, errors = _run(["check", missing, binary, over])
    reported = [line.rsplit(": ", 1)[0] for line in errors.splitlines()]
    if (code, findings) != (EXIT_IO, [_block_finding(over, 1, length)]):
        return f"got exit {code} {findings}"
    if not all(f"io error: {path}" in " ".join(reported) for path in (missing, binary)):
        return f"got stderr {errors!r}"
    return ""


def _case_usage_error(directory: str) -> str:
    for args in ([], ["check"], ["unknown"], ["self-test", "extra"]):
        code, findings, errors = _run(args)
        if code != EXIT_USAGE or findings or not errors:
            return f"{args} gave exit {code} {findings}"
    return ""


def _case_failed_case(directory: str) -> str:
    def _raises(_: str) -> str:
        raise ValueError("boom")

    global CASES
    saved = CASES
    CASES = {"wrong": lambda _: "detail", "raises": _raises}
    try:
        code, lines, _ = _run(["self-test"])
    finally:
        CASES = saved
    expected = ["wrong: FAILED detail", "raises: FAILED ValueError: boom", "cases: 2, failed: 2"]
    if (code, lines) != (EXIT_FAILED, expected):
        return f"got exit {code} {lines}"
    return ""


CASES: Dict[str, Callable[[str], str]] = {
    "signatures-accepted": _case_signatures_accepted,
    "block-at-limit": _case_block_at_limit,
    "block-over-limit": _case_block_over_limit,
    "nested-fence-copy": _case_nested_fence_copy,
    "unclosed-fence": _case_unclosed_fence,
    "step-at-limit": _case_step_at_limit,
    "step-over-limit": _case_step_over_limit,
    "heading-in-fence": _case_heading_in_fence,
    "list-item-fence": _case_list_item_fence,
    "inline-backticks": _case_inline_backticks,
    "several-files": _case_several_files,
    "unreadable-file": _case_unreadable_file,
    "usage-error": _case_usage_error,
    "failed-case": _case_failed_case,
}


def _self_test() -> int:
    """Run every case in a temporary directory and print one line per case and a count.

    Validates:  none -- internal, arguments validated by main
    Fails with: a failed or raising case -> EXIT_FAILED
    Invariants: writes only in its own temporary directory
    """
    failed = 0
    with tempfile.TemporaryDirectory() as directory:
        for name, case in CASES.items():
            try:
                detail = case(directory)
            except Exception as error:      # reported as the case's failure, never swallowed
                detail = f"{type(error).__name__}: {error}"
            failed += bool(detail)
            print(f"{name}: FAILED {detail}" if detail else f"{name}: ok")
    print(f"cases: {len(CASES)}, failed: {failed}")
    return EXIT_FAILED if failed else EXIT_OK


def main(argv: Optional[List[str]] = None) -> int:
    """Run the command line and return the exit code.

    Validates:  argv -> "check" with at least one file, or "self-test" alone
    Fails with: anything else -> usage on stderr, EXIT_USAGE; see _check and _self_test
    Invariants: changes no checked file
    """
    args = sys.argv[1:] if argv is None else argv
    if len(args) > 1 and args[0] == "check":
        return _check(args[1:])
    if args == ["self-test"]:
        return _self_test()
    print(USAGE, file=sys.stderr)
    return EXIT_USAGE


if __name__ == "__main__":
    sys.exit(main())
