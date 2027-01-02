#!/usr/bin/env python3
"""Check a plan or outcome card: rules instead of file text, and a well-formed Test Map.

Usage:
    agentic_plan_limits.py check <file>...
    agentic_plan_limits.py tests <overview>
    agentic_plan_limits.py self-test

``check`` prints one line per fenced block or step over its limit, and one per malformed part
of a ``## Test Map`` section, in file and line order. A block's count leaves out its two fence
lines; a step's count includes its heading and ends before the next heading of the same or a
higher level.

``tests``, run from the repository root, prints the format findings of the overview's Test Map
and one line per named test that does not exist; it prints ``no test map`` without the section.
A test exists when its path is a regular file inside the working directory that holds its name
with no word character directly before or after it.

Exit codes: 0 no finding (or every self-test case passed), 1 a self-test case failed,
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

USAGE = "usage: agentic_plan_limits.py check <file>... | tests <overview> | self-test"

FENCE_RE = re.compile(r"[ \t]*(`{3,}|~{3,})(.*)")
# An opening fence may follow list markers; a closing fence may not.
OPENING_RE = re.compile(r"[ \t]*(?:(?:[-+*]|\d{1,9}[.)])[ \t]+)*(`{3,}|~{3,})(.*)")
HEADING_RE = re.compile(r" {0,3}(#{1,6})(?:[ \t]+(.*))?$")
STEP_RE = re.compile(r"Step[ \t]*\d")
CELL_SPLIT_RE = re.compile(r"(?<!\\)\|")
DELIMITER_RE = re.compile(r":?-+:?")
NAMED_TEST_RE = re.compile(r"`([^`]+)`\s*›\s*`([^`]+)`")

MAP_TITLE = "Test Map"
MAP_EVIDENCE = ("Not evidence: these are intended tests; "
                "verify each claim from the tests themselves.")
MAP_HEADER = ["Claim", "Kind", "Step", "Method", "Test"]


def _scan(text: str) -> Tuple[List[Tuple[int, str]], List[Tuple[int, str]]]:
    """Return the limit findings as ``(line, message)`` in line order, and the lines outside
    fences as ``(number, line)``.

    Validates:  none -- internal, text decoded by the caller
    Fails with: never raises
    Invariants: pure
    """
    lines = text.split("\n")
    if lines[-1] == "":
        lines.pop()

    found: List[Tuple[int, str]] = []
    prose: List[Tuple[int, str]] = []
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
        prose.append((number, line))
        heading = HEADING_RE.match(line)
        if heading:
            level = len(heading.group(1))
            close_steps(level, number - 1)
            if level in (2, 3) and STEP_RE.match(heading.group(2) or ""):
                steps.append((level, number))

    if fence:
        close_block(len(lines) - opened)
    close_steps(1, len(lines))
    return sorted(found), prose


def _cells(line: str) -> List[str]:
    """Split a table line at each unescaped ``|``; ``\\|`` in a cell is a literal ``|``."""
    cells = CELL_SPLIT_RE.split(line.strip())
    if cells and not cells[0]:
        del cells[0]
    if cells and not cells[-1]:
        del cells[-1]
    return [cell.strip().replace("\\|", "|") for cell in cells]


def _needs_test(kind: str, method: str) -> bool:
    words = set(re.findall(r"\w+", method.lower()))
    return (kind == "failure" or bool(words & {"test", "tests"})
            or not words & {"inspection", "analysis", "demonstration"})


def _map_scan(prose: List[Tuple[int, str]]
              ) -> Tuple[bool, List[Tuple[int, str]], List[Tuple[int, str, str]]]:
    """Return (a Test Map section is present, format findings, named tests of the rows that
    need one as ``(line, path, name)``).

    Validates:  none -- internal, lines come from _scan
    Fails with: never raises
    Invariants: pure
    """
    sections: List[Tuple[int, List[Tuple[int, str]]]] = []      # (heading line, body)
    inside = False
    for number, line in prose:
        heading = HEADING_RE.match(line)
        if heading and len(heading.group(1)) <= 2:
            inside = len(heading.group(1)) == 2 and (heading.group(2) or "").strip() == MAP_TITLE
            if inside:
                sections.append((number, []))
        elif inside:
            sections[-1][1].append((number, line.strip()))

    found: List[Tuple[int, str]] = []
    named: List[Tuple[int, str, str]] = []
    for start, body in sections:
        if all(line != MAP_EVIDENCE for _, line in body):
            found.append((start, 'Test Map has no "Not evidence" line'))
        table = [(number, _cells(line)) for number, line in body if line.startswith("|")]
        header = next((i for i, (_, cells) in enumerate(table) if cells == MAP_HEADER), None)
        if header is None:
            found.append((start, "Test Map has no header line"))
            continue
        rows = table[header + 1:]
        if rows and all(DELIMITER_RE.fullmatch(cell) for cell in rows[0][1]):
            del rows[0]
        if not rows:
            found.append((table[header][0], "Test Map has no rows"))
        for number, cells in rows:
            if len(cells) != len(MAP_HEADER):
                found.append((number, f"Test Map row has {len(cells)} cells (expected 5)"))
                continue
            _, kind, _, method, cell = cells
            if kind not in ("criterion", "failure"):
                found.append((number, f'Test Map row has unknown kind "{kind}"'))
            elif _needs_test(kind, method):
                tests = NAMED_TEST_RE.findall(cell)
                if not tests or NAMED_TEST_RE.sub("", cell).strip(" ,;"):
                    found.append((number, "Test Map row names no test"))
                else:
                    named.extend((number, path, name) for path, name in tests)
    return bool(sections), found, named


def _read(path: str) -> Optional[str]:
    """Return the file's text, or None after an "io error" line on stderr."""
    try:
        with open(path, encoding="utf-8-sig") as handle:
            return handle.read()
    except (OSError, UnicodeDecodeError, ValueError) as error:
        reason = getattr(error, "strerror", None) or str(error)
        print(f"io error: {path}: {reason}", file=sys.stderr)
        return None


def _check(paths: List[str]) -> int:
    """Check every file, print its findings and return the exit code.

    Validates:  paths -> non-empty (guaranteed by main); each file readable UTF-8
    Fails with: unreadable or non-UTF-8 file -> "io error" on stderr, EXIT_IO, after the
                other files are checked; a limit exceeded or a Test Map format finding ->
                EXIT_FINDINGS
    Invariants: read-only; findings of a file stay in line order
    """
    unreadable = False
    over = False
    for path in paths:
        text = _read(path)
        if text is None:
            unreadable = True
            continue
        limits, prose = _scan(text)
        for line, message in sorted(limits + _map_scan(prose)[1]):
            print(f"{path}:{line}: {message}")
            over = True
    if unreadable:
        return EXIT_IO
    return EXIT_FINDINGS if over else EXIT_OK


def _tests(path: str) -> int:
    """Print the format findings of the overview's Test Map and every named test that does not
    exist, and return the exit code.

    Validates:  path -> readable UTF-8; each named test path -> resolves inside the working
                directory
    Fails with: finding -> EXIT_FINDINGS, a named test file that cannot be opened included
                ("test file not found"); overview that cannot be read -> "io error" on stderr,
                EXIT_IO
    Invariants: read-only; never opens a named file outside the working directory; reads no
                git state
    """
    text = _read(path)
    if text is None:
        return EXIT_IO
    present, found, named = _map_scan(_scan(text)[1])
    if not present:
        print("no test map")
        return EXIT_OK
    root = os.path.realpath(os.getcwd())
    for line, test_path, name in named:
        try:
            real = os.path.realpath(os.path.join(root, test_path))
            if os.path.commonpath([root, real]) != root:
                found.append((line, f"test path is outside the working directory: {test_path}"))
                continue
            regular = os.path.isfile(real)
        except (OSError, ValueError):
            regular = False
        if not regular:
            found.append((line, f"test file not found: {test_path}"))
            continue
        try:
            with open(real, encoding="utf-8", errors="replace") as handle:
                content = handle.read()
        except OSError:
            found.append((line, f"test file not found: {test_path}"))
            continue
        if not re.search(rf"(?<!\w){re.escape(name)}(?!\w)", content):
            found.append((line, f"test not found: {test_path} \u203a {name}"))
    for line, message in sorted(found, key=lambda finding: finding[0]):
        print(f"{path}:{line}: {message}")
    return EXIT_FINDINGS if found else EXIT_OK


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


MAP_ROW = "| SC-1 | criterion | 1.1 | Test | `tests/test_a.py` \u203a `test_a` |"


def _map(*rows: str) -> List[str]:
    """A Test Map section: heading line 1, evidence line 3, header line 5, rows from line 7."""
    return ["## Test Map", "", MAP_EVIDENCE, "",
            "| " + " | ".join(MAP_HEADER) + " |", "|-------|------|------|--------|------|", *rows]


def _expect_map(directory: str, name: str, lines: List[str],
                findings: List[Tuple[int, str]]) -> str:
    path = _doc(directory, name, lines)
    return _expect(["check", path], EXIT_FINDINGS if findings else EXIT_OK,
                   [f"{path}:{line}: {message}" for line, message in findings])


def _case_map_check_accepts(directory: str) -> str:
    # A section inside a fence and a table after the next heading do not count.
    return _expect_map(directory, "map-ok.md", [
        "```markdown", "## Test Map", "| broken |", "```",
        *_map(MAP_ROW,
              "| SC-2: a \\| b | criterion | 1.2 | Inspection | - |",
              "| SC-3 | criterion | 1.2 | analysis, Demonstration | - |",
              "| E: x | failure | 1.1 | test | `tests/a.py` \u203a `a` , `tests/b.py` \u203a `b` |"),
        "", "### Notes", "## Next", "| a | b |",
    ], [])


def _case_map_no_evidence_line(directory: str) -> str:
    lines = [line for line in _map(MAP_ROW) if line != MAP_EVIDENCE]
    return (_expect_map(directory, "map-evidence.md", lines,
                       [(1, 'Test Map has no "Not evidence" line')])
            or _expect_map(directory, "map-twice.md", _map(MAP_ROW) + ["## Test Map"],
                           [(8, 'Test Map has no "Not evidence" line'),
                            (8, "Test Map has no header line")]))


def _case_map_header(directory: str) -> str:
    lines = _map(MAP_ROW)
    lines[4] = "| Claim | Kind | Step | Method | Tests |"
    return _expect_map(directory, "map-header.md", lines, [(1, "Test Map has no header line")])


def _case_map_no_rows(directory: str) -> str:
    return _expect_map(directory, "map-rows.md", _map() + ["", "# End", MAP_ROW],
                       [(5, "Test Map has no rows")])


def _case_map_cells(directory: str) -> str:
    # A row gives one finding: the cell count comes before the kind.
    return _expect_map(directory, "map-cells.md",
                       _map("| SC-1 | bogus | 1.1 | Test |", MAP_ROW + " x |"),
                       [(7, "Test Map row has 4 cells (expected 5)"),
                        (8, "Test Map row has 6 cells (expected 5)")])


def _case_map_kind(directory: str) -> str:
    # Format findings and limit findings of one file stay in line order.
    block = MAX_BLOCK_LINES + 1
    path = _doc(directory, "map-kind.md",
                _map("| SC-1 | Criterion | 1.1 | Test | - |") + _block(block))
    return _expect(["check", path], EXIT_FINDINGS, [
        f'{path}:7: Test Map row has unknown kind "Criterion"',
        _block_finding(path, 8, block),
    ])


def _case_map_no_test(directory: str) -> str:
    return _expect_map(directory, "map-no-test.md", _map(
        "| E: x | failure | 1.1 | Inspection | - |",
        "| SC-1 | criterion | 1.1 | Review | - |",
        "| SC-2 | criterion | 1.1 | Inspection and tests | tests/a.py |",
        "| SC-3 | criterion | 1.1 | Test | `a.py` \u203a `a`, `b.py::b` |",
        "| SC-3 | criterion | 1.1 | Demonstration, TEST | - |",
    ), [(line, "Test Map row names no test") for line in (7, 8, 9, 10, 11)])


def _expect_tests(directory: str, sub: str, rows: List[str], code: int,
                  findings: List[Tuple[int, str]], output: Optional[str] = None) -> str:
    """Run ``tests`` from the fresh working directory ``<directory>/<sub>/repo``."""
    repo = os.path.join(directory, sub, "repo")
    os.makedirs(os.path.join(repo, "tests"))
    _write(repo, os.path.join("tests", "test_a.py"),
           b"def test_a(): pass\ndef test_longer(): pass\n# \xff\nit('rejects (x)')\n")
    _doc(os.path.join(directory, sub), "outside.py", ["def test_a(): pass"])
    os.symlink(os.path.join(os.pardir, "outside.py"), os.path.join(repo, "link.py"))
    over = ["## End"] + _block(MAX_BLOCK_LINES + 1)
    path = _doc(repo, "overview.md", (_map(*rows) if rows else ["# Plan"]) + over)
    saved = os.getcwd()
    try:
        os.chdir(repo)
        expected = [f"{path}:{line}: {message}" for line, message in findings]
        return _expect(["tests", path], code, [output] if output else expected)
    finally:
        os.chdir(saved)


def _test_row(test_path: str, name: str) -> str:
    return f"| SC-1 | criterion | 1.1 | Test | `{test_path}` \u203a `{name}` |"


def _case_tests_existing(directory: str) -> str:
    return _expect_tests(directory, "existing",
                         [MAP_ROW, _test_row("tests/test_a.py", "rejects (x)")], EXIT_OK, [])


def _case_tests_inspection(directory: str) -> str:
    return _expect_tests(directory, "inspection", [
        "| SC-1 | criterion | 1.1 | Inspection | `absent.py` \u203a `test_a` |",
    ], EXIT_OK, [])


def _case_tests_no_file(directory: str) -> str:
    return _expect_tests(directory, "no-file", [
        _test_row(path, "test_a") for path in ("absent.py", "tests", "a\0b")
    ], EXIT_FINDINGS, [(line, f"test file not found: {path}")
                       for line, path in ((7, "absent.py"), (8, "tests"), (9, "a\0b"))])


def _case_tests_no_name(directory: str) -> str:
    # The second cell names two tests; only the missing one is reported.
    two = _test_row("tests/test_a.py", "test_a")[:-2] + ", `tests/test_a.py` \u203a `test_long` |"
    # "longer" is in the file only with a word character before it.
    rows = [_test_row("tests/test_a.py", "test_missing"), two,
            _test_row("tests/test_a.py", "longer")]
    return _expect_tests(
        directory, "no-name", rows, EXIT_FINDINGS,
        [(line, f"test not found: tests/test_a.py \u203a {name}")
         for line, name in ((7, "test_missing"), (8, "test_long"), (9, "longer"))])


def _case_tests_outside(directory: str) -> str:
    paths = ("../outside.py", "link.py")
    return _expect_tests(directory, "outside", [_test_row(path, "test_a") for path in paths],
                         EXIT_FINDINGS,
                         [(line, f"test path is outside the working directory: {path}")
                          for line, path in zip((7, 8), paths)])


def _case_tests_format(directory: str) -> str:
    # ``tests`` reports the format findings too, in line order with its own.
    return _expect_tests(directory, "format", [
        _test_row("absent.py", "test_a"), "| SC-2 | bogus | 1.1 | Test | - |", MAP_ROW,
        _test_row("absent.py", "x")[:-2] + ", `y` |",
    ], EXIT_FINDINGS, [(7, "test file not found: absent.py"),
                       (8, 'Test Map row has unknown kind "bogus"'),
                       (10, "Test Map row names no test")])


def _case_tests_no_map(directory: str) -> str:
    code, _, errors = _run(["tests", os.path.join(directory, "absent.md")])
    if code != EXIT_IO or not errors.startswith("io error: "):
        return f"unreadable overview gave exit {code} {errors!r}"
    return _expect_tests(directory, "no-map", [], EXIT_OK, [], output="no test map")


def _case_usage_error(directory: str) -> str:
    for args in ([], ["check"], ["unknown"], ["self-test", "extra"], ["tests"],
                 ["tests", "a", "b"]):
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
    "map-check-accepts": _case_map_check_accepts,
    "map-no-evidence-line": _case_map_no_evidence_line,
    "map-header": _case_map_header,
    "map-no-rows": _case_map_no_rows,
    "map-cells": _case_map_cells,
    "map-kind": _case_map_kind,
    "map-no-test": _case_map_no_test,
    "tests-existing": _case_tests_existing,
    "tests-inspection": _case_tests_inspection,
    "tests-no-file": _case_tests_no_file,
    "tests-no-name": _case_tests_no_name,
    "tests-outside": _case_tests_outside,
    "tests-no-map": _case_tests_no_map,
    "tests-format": _case_tests_format,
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

    Validates:  argv -> "check" with at least one file, "tests" with exactly one, or
                "self-test" alone
    Fails with: anything else -> usage on stderr, EXIT_USAGE; see _check, _tests and _self_test
    Invariants: changes no checked file
    """
    args = sys.argv[1:] if argv is None else argv
    if len(args) > 1 and args[0] == "check":
        return _check(args[1:])
    if len(args) == 2 and args[0] == "tests":
        return _tests(args[1])
    if args == ["self-test"]:
        return _self_test()
    print(USAGE, file=sys.stderr)
    return EXIT_USAGE


if __name__ == "__main__":
    sys.exit(main())
