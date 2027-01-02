#!/usr/bin/env python3
"""agentic_gate.py — step 2 of the agentic-backlog quality gate, as a script.

Usage (from the repository root):
  python3 -I -B agentic_gate.py run --default <branch> --item <id> --report <path> --out <path>
      [--artifact <path>]... [--suite-head <sha>] [--declared-key <name>]...
      [--command build|lint|test=<cmd>]...
  python3 -I -B agentic_gate.py check-commands --default <branch> [--command build|lint|test=<cmd>]...
  python3 -I -B agentic_gate.py self-test

`run` deletes --out, refuses a merge in progress, adds `**/__pycache__/*.pyc` to git's exclude
file (the line stays), catches up with the default branch, checks verifier integrity, runs the
project's commands and writes the verdict file. A tree that is still dirty is the verdict
code_failure, before the catch-up and before any command. With since_last_pass, `run` also keeps
the selected cases in <item>-retry.json until a pass. `check-commands` validates the config on
the default branch and writes nothing. Exit codes: 0 verdict pass / config usable; 1 another
verdict written (self-test: a case failed); 2 usage error; 3 unreadable or invalid config, or a
masked or narrowed command (one 'config: ...' line on stdout); 4 internal, git or file error. The
helpers run from the folder of this file. Standard library only; Python >= 3.8.
Spec: specs/gate-script/spec.md.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import contextlib
import fcntl
import fnmatch
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from typing import (Callable, Dict, FrozenSet, List, NamedTuple, Optional, Sequence, Set, Tuple,
                    Union)

EXIT_PASS, EXIT_VERDICT, EXIT_USAGE, EXIT_CONFIG, EXIT_ERROR = 0, 1, 2, 3, 4
CONFIG_FILE = "agentic-backlog.yaml"
Scalar = Union[str, int, bool, None]
Yaml = Union[Scalar, List["Yaml"], Dict[str, "Yaml"]]

VERDICTS = ("pass", "code_failure", "merge_conflict", "on_update", "infra")

STATE_DIR = ".agentic-backlog"
GATE_DIR = STATE_DIR + "/gate"
GIT_TIMEOUT_S = 120
HELPER_TIMEOUT_S = 120
DEFAULT_WAIT_S = 1800
DEFAULT_CASES_DIR = "evals"
MAX_YAML_DEPTH = 32
MAX_ARTIFACT_BYTES = 5_000_000
BUILD_CACHE_PATTERN = b"**/__pycache__/*.pyc"   # without `**/` git anchors it to the root
DIRTY_ENTRIES_MAX = 20                          # entries that the dirty-tree reason names
FACT_MAX = 300
ITEM_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")            # fullmatch
KEY_NAME_RE = re.compile(r"[a-z0-9-]+")                             # fullmatch
OBJECT_ID_RE = re.compile(r"[0-9a-f]+")                             # fullmatch, with a length
ANSI_CSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")                 # as agentic_test_summary.py
COMMAND_KEYS = ("build", "lint", "test")

_MASK_RE = re.compile(r"(?:\|\|[ \t]*(?:true|:|exit[ \t]+0)|;[ \t]*(?:true|exit[ \t]+0))"
                      r"(?=$|[\s;&|)\"'])")
_BACKGROUND_RE = re.compile(r"(?<!&)&[\s;]*$")
NARROW_FLAGS: Tuple[str, ...] = (
    "--passWithNoTests", "-k", "-t", "--testNamePattern", "--grep", "-run", "--lf",
    "--last-failed", "--onlyChanged", "--only-changed", "--findRelatedTests",
)
TEST_NAMES: Tuple[str, ...] = (
    "*_test.go", "test_*.py", "*_test.py", "*.test.*", "*.spec.*", "*Test.java", "*Tests.cs",
)
TEST_FOLDERS = frozenset(("test", "tests", "__tests__"))

# Base-name patterns, then patterns of a whole path (those that hold "/").
VERIFIER_CONFIG: Tuple[str, ...] = (
    "package.json", "jest.config.*", "vitest.config.*", "karma.conf.*", "playwright.config.*",
    "pytest.ini", "pyproject.toml", "setup.cfg", "tox.ini", "noxfile.py", "conftest.py",
    "Cargo.toml", "clippy.toml", "tsconfig*.json", ".eslintrc*", "eslint.config.*", "Makefile",
    "build.gradle*", "pom.xml", "go.mod", ".golangci.*", ".coveragerc", ".nycrc*", "codecov.y*ml",
    ".codecov.y*ml", ".gitlab-ci.yml", "Jenkinsfile", ".github/workflows/*",
)
COMMAND_FILES: Tuple[str, ...] = (
    "Makefile", "package.json", ".gitlab-ci.yml", "Jenkinsfile", ".github/workflows/*",
)
ASSERTION_RE = re.compile(r"assert|expect\(|assert_eq!|t\.Error|t\.Fatal|require\.|assert\.|should")
MARKER_RE = re.compile(
    r"(?<![\w.])(?:it\.skip\(|(?:test\.)?describe\.skip\(|test\.skip\(|xit\(|fit\(|pytest\.skip\(|t\.Skip\()"
    r"|\.only\(|@Disabled\b|@pytest\.mark\.skip|#\[ignore\b")

# The lines that the script itself writes, with <placeholders>.
REPORT_LINES: Tuple[str, ...] = (
    "Suite reused: <suite_head> (gate head <head>) - <n> changed path(s) since, all under specs/ or odd/",
    "Suite not reused: no passing test run is recorded",
    "Suite not reused: git cannot diff <suite_head>..HEAD",
    "Suite not reused: <k> path(s) outside specs/ and odd/ since <suite_head> (first: <path>)",
    "Pre-flight: exit 0",
    "Pre-flight: exit <n>, infra (API error) - the test command did not run",
    "Pre-flight: exit <n>, not infra - the test command runs and decides",
    "affected cases: full run - helper failed (exit <n>)",
    "affected cases: full run - commands.test is unset",
    "affected cases: full run - commands.test_summary is set",
    "gate summary unavailable: <name>",
    "GATE_EXIT=<n>",
    "gate lock not used: <reason>",
    "config: narrowed test command allowed: <cmd>",
)
(L_REUSED, L_NOBASE, L_NODIFF, L_OUTSIDE, L_PF_PASS, L_PF_INFRA, L_PF_NOTINFRA, L_AC_HELPER,
 L_AC_UNSET, L_AC_SUMMARY, L_NO_SUMMARY, L_GATE_EXIT, L_NO_LOCK, L_NARROWED) = range(14)
INFRA_TEXTS: Tuple[str, ...] = (
    "No space left on device", "Could not resolve host", "Temporary failure in name resolution",
)
INFRA_SIGNALS = (1, 2, 9, 15)              # HUP, INT, KILL, TERM
API_ERROR_TEXTS: Tuple[str, ...] = ("API Error:", "ended on an API error")
LOCK_TIMEOUT_STATUS = 75
LOCK_POLL_S = 0.1


class ConfigError(Exception):
    """str(exc) is the whole `config: ...` line."""


class GateError(Exception):
    """Internal, git or file error: exit 4."""


class UsageError(Exception):
    """An argument that argparse cannot judge: exit 2."""


class ConflictKey(NamedTuple):
    """One entry of conflict_keys."""
    name: str
    paths: Tuple[str, ...]
    on_update: str


class AffectedCases(NamedTuple):
    """Values as written, which only the selection helper judges, and the since_last_pass switch."""
    usable: bool                           # False: a value has a type that no option can carry
    command: str                           # "" when missing
    cases_dir: str
    tag: Optional[str]
    no_case_paths: Tuple[str, ...]
    full_paths: Tuple[str, ...]
    since_last_pass: bool                  # True only for the literal true


class GateConfig(NamedTuple):
    """The gate config, with the detected commands filled in."""
    build: Optional[str]
    lint: Optional[str]
    test: Optional[str]
    test_detected: bool                    # test comes from --command, not from the config
    allow_narrowing: bool
    test_summary: Optional[str]
    preflight: Optional[str]
    reuse_suite: bool
    affected_cases: Optional[AffectedCases]
    pre_gate: Tuple[str, ...]
    gate_lock: bool
    command_locks: Tuple[Tuple[str, str], ...]   # (match, lock)
    wait_s: int
    merge_queue: bool
    conflict_keys: Tuple[ConflictKey, ...]


class Stop(Exception):
    """Ends step 2 with a verdict other than pass."""

    def __init__(self, verdict: str, reason: str, conflicts: Tuple[str, ...] = (),
                 on_update: Tuple[ConflictKey, ...] = (), on_update_kind: Optional[str] = None,
                 decided_by: Tuple[str, ...] = ()) -> None:
        """Keep the parts of the verdict.

        Validates:  none — internal, verdict is one of VERDICTS
        Fails with: never fails
        Invariants: the attributes are not changed afterwards
        """
        super().__init__(reason)
        self.verdict = verdict
        self.reason = reason
        self.conflicts = conflicts
        self.on_update = on_update
        self.on_update_kind = on_update_kind       # "merge", "merged_up" or None
        self.decided_by = decided_by


class CommandResult(NamedTuple):
    """One run of one project command."""
    name: str
    status: int                            # 0-255; 128+n when a signal ended it, 75 on a lock timeout
    start: str                             # UTC, before the locks are taken
    end: str
    log: str
    lock_timeout: bool


def one_line(text: str) -> str:
    """`text` with every unprintable character replaced by a space, so that it stays one line.

    Validates:  none — any text
    Fails with: never fails
    Invariants: pure; the result holds no line break
    """
    return "".join(char if char.isprintable() else " " for char in text)


def fill(index: int, **values: object) -> str:
    """REPORT_LINES[index] with each <key> replaced; `gate_head` stands for <head>.

    Validates:  none — internal, keys are the placeholders of the line
    Fails with: never fails
    Invariants: pure
    """
    line = REPORT_LINES[index]
    for key, value in values.items():
        line = line.replace("<{}>".format("head" if key == "gate_head" else key), str(value))
    return line


# ---------------------------------------------------------------- config reader


_DOUBLE_ESCAPES = {'"': '"', "\\": "\\", "n": "\n", "t": "\t"}


class _Reader:
    """A reader of the YAML subset of spec 3.4; everything else is a ConfigError."""

    def __init__(self, text: str) -> None:
        """Split the text into lines.

        Validates:  none — the parsing methods validate
        Fails with: never fails
        Invariants: the reader owns its line list
        """
        self.lines = [line[:-1] if line.endswith("\r") else line for line in text.split("\n")]
        self.pos = 0

    def fail(self, reason: str, line: Optional[int] = None) -> ConfigError:
        """The error for `reason` at the 0-based `line`, default the current one.

        Validates:  none — internal
        Fails with: never fails; the caller raises the result
        Invariants: pure
        """
        number = (self.pos if line is None else line) + 1
        return ConfigError("config: cannot read {} (line {}: {})".format(CONFIG_FILE, number, reason))

    def peek(self) -> Optional[Tuple[int, str]]:
        """(indent, content) of the next line that holds something, or None.

        Validates:  indentation -> spaces only
        Fails with: ConfigError
        Invariants: skips blank and comment lines
        """
        while self.pos < len(self.lines):
            line = self.lines[self.pos]
            bare = line.strip()
            if not bare or bare.startswith("#"):
                self.pos += 1
                continue
            indent = len(line) - len(line.lstrip(" "))
            if line[indent] == "\t":
                raise self.fail("tab in indentation")
            return indent, line[indent:].rstrip()
        return None

    def block(self, indent: int, depth: int) -> Yaml:
        """The list, mapping or single value that starts at `indent`.

        Validates:  depth -> at most MAX_YAML_DEPTH
        Fails with: ConfigError
        Invariants: consumes the whole node
        """
        if depth > MAX_YAML_DEPTH:
            raise self.fail("nested too deep")
        found = self.peek()
        assert found is not None
        content = found[1]
        if _is_item(content):
            return self.sequence(indent, depth)
        if self.split_key(content) is not None:
            return self.mapping(indent, depth)
        value = self.inline(content, self.pos)
        self.pos += 1
        return value

    def mapping(self, indent: int, depth: int) -> Dict[str, Yaml]:
        """A block mapping at `indent`.

        Validates:  every line at `indent` is `key:`; no duplicate key; no deeper line after a value
        Fails with: ConfigError
        Invariants: consumes the whole mapping
        """
        result: Dict[str, Yaml] = {}
        while True:
            found = self.peek()
            if found is None or found[0] < indent:
                return result
            if found[0] > indent:
                raise self.fail("unexpected indentation")
            split = self.split_key(found[1])
            if split is None:
                raise self.fail("expected a key")
            key, rest = split
            if key in result:
                raise self.fail("duplicate key {}".format(one_line(key)))
            self.pos += 1
            result[key] = self.value(rest.strip(), indent, depth, True)

    def sequence(self, indent: int, depth: int) -> List[Yaml]:
        """A block list at `indent`.

        Validates:  each item is a value, a block scalar, a list or a mapping
        Fails with: ConfigError
        Invariants: stops at the first line at `indent` that is not an item
        """
        items: List[Yaml] = []
        while True:
            found = self.peek()
            if found is None or found[0] < indent:
                return items
            if found[0] > indent:
                raise self.fail("unexpected indentation")
            if not _is_item(found[1]):
                return items
            rest = found[1][1:]
            bare = rest.lstrip(" ")
            if not bare or bare.startswith("#"):
                self.pos += 1
                items.append(self.value("", indent, depth, False))
            elif bare[0] in "|>":
                self.pos += 1
                items.append(self.block_scalar(bare, indent))
            elif _is_item(bare) or self.split_key(bare) is not None:
                inner = indent + 1 + len(rest) - len(bare)
                self.lines[self.pos] = " " * inner + bare
                items.append(self.block(inner, depth + 1))
            else:
                items.append(self.inline(bare, self.pos))
                self.pos += 1

    def value(self, rest: str, indent: int, depth: int, in_mapping: bool) -> Yaml:
        """The value after `key:` or `-`; the header line is already consumed.

        Validates:  rest -> empty, a comment, a block scalar header or an inline value
        Fails with: ConfigError
        Invariants: consumes the value
        """
        if not rest or rest.startswith("#"):
            found = self.peek()
            if found is not None and found[0] > indent:
                return self.block(found[0], depth + 1)
            if in_mapping and found is not None and found[0] == indent and _is_item(found[1]):
                return self.sequence(indent, depth + 1)
            return None
        if rest[0] in "|>":
            return self.block_scalar(rest, indent)
        return self.inline(rest, self.pos - 1)

    def block_scalar(self, header: str, parent: int) -> str:
        """A literal `|` or folded `>` scalar, with its chomping and indent indicators.

        Validates:  header -> [|>], at most one digit and one of + or -
        Fails with: ConfigError
        Invariants: consumes every line of the scalar
        """
        found = re.fullmatch(r"([|>])(?:([1-9])([+-])?|([+-])([1-9])?)?[ \t]*(?:#.*)?", header)
        if found is None:
            raise self.fail("unsupported block scalar header", self.pos - 1)
        digit = found.group(2) or found.group(5)
        chomp = found.group(3) or found.group(4) or ""
        indent = parent + int(digit) if digit else None
        body: List[str] = []
        while self.pos < len(self.lines):
            line = self.lines[self.pos]
            if not line.strip():
                body.append(line[indent:] if indent is not None else "")
                self.pos += 1
                continue
            own = len(line) - len(line.lstrip(" "))
            if own <= parent:
                break
            if indent is None:
                indent = own
            if own < indent:
                raise self.fail("bad indentation in a block scalar")
            body.append(line[indent:])
            self.pos += 1
        trailing = 0
        while body and not body[-1].strip():
            body.pop()
            trailing += 1
        text = "\n".join(body) if found.group(1) == "|" else _fold(body)
        if chomp == "-":
            return text
        if chomp == "+":
            return text + "\n" * (trailing + 1 if body else trailing)
        return text + "\n" if body else ""

    def quoted(self, text: str, start: int, line: int) -> Tuple[str, int]:
        """The quoted scalar that starts at text[start]: (value, index after the closing quote).

        Validates:  double quoted -> only the escapes \\" \\\\ \\n \\t; terminated
        Fails with: ConfigError
        Invariants: pure
        """
        quote = text[start]
        out: List[str] = []
        index = start + 1
        while index < len(text):
            char = text[index]
            if quote == '"' and char == "\\":
                escape = text[index + 1:index + 2]
                if escape not in _DOUBLE_ESCAPES:
                    raise self.fail("unsupported escape", line)
                out.append(_DOUBLE_ESCAPES[escape])
                index += 2
                continue
            if char == quote:
                if quote == "'" and text[index + 1:index + 2] == "'":
                    out.append("'")
                    index += 2
                    continue
                return "".join(out), index + 1
            out.append(char)
            index += 1
        raise self.fail("unterminated quoted value", line)

    def split_key(self, content: str) -> Optional[Tuple[str, str]]:
        """(key, text after the colon) when `content` is `key:` or `key: value`, else None.

        Validates:  a plain key starts with no indicator and holds no comment
        Fails with: ConfigError for a bad quoted scalar
        Invariants: pure
        """
        if content[:1] in ("'", '"'):
            key, end = self.quoted(content, 0, self.pos)
            found = re.match(r"[ \t]*:(?=[ \t]|$)", content[end:])
            return None if found is None else (key, content[end + found.end():])
        colon = re.search(r":(?=[ \t]|$)", content)
        if colon is None:
            return None
        key = content[:colon.start()].rstrip()
        if (not key or key[0] in "[]{}#&*!|>%@`,?" or re.search(r"[ \t]#", key)
                or key == "-" or key.startswith("- ")):
            return None
        return key, content[colon.end():]

    def inline(self, text: str, line: int) -> Yaml:
        """A value on one line: a flow list of scalars, `{}`, or a scalar.

        Validates:  text -> not empty, no anchor, alias, tag, flow mapping or nested flow list
        Fails with: ConfigError
        Invariants: pure
        """
        if text.startswith("["):
            return self.flow_list(text, line)
        if text.startswith("{"):
            if re.fullmatch(r"\{[ \t]*\}(?:[ \t]+#.*)?", text):
                return {}
            raise self.fail("flow mappings are not supported", line)
        if text[0] in "'\"":
            value, end = self.quoted(text, 0, line)
            if not _blank_or_comment(text[end:]):
                raise self.fail("text after a quoted value", line)
            return value
        if text[0] in "&*!|>%@`}],#" or (text[0] in "-?:" and text[1:2] in ("", " ", "\t")):
            raise self.fail("unsupported syntax", line)
        comment = re.search(r"[ \t]#", text)
        bare = text[:comment.start()].rstrip() if comment else text
        if re.search(r":(?:[ \t]|$)", bare):
            raise self.fail("':' in a plain value", line)
        return _typed(bare)

    def flow_list(self, text: str, line: int) -> List[Yaml]:
        """`[a, "b"]` on one line.

        Validates:  items -> scalars; the list closes on the same line
        Fails with: ConfigError
        Invariants: pure
        """
        items: List[Yaml] = []
        index = 1
        while True:
            while text[index:index + 1] in (" ", "\t"):
                index += 1
            char = text[index:index + 1]
            if char == "]":
                break
            if char in ("'", '"'):
                value, index = self.quoted(text, index, line)
                items.append(value)
            else:
                found = re.match(r"[^,\]]*", text[index:])
                bare = found.group(0).strip() if found else ""
                if (not bare or bare[0] in "&*!|>%@`#" or re.search(r"[\[{}]|:(?:\s|$)|\s#", bare)):
                    raise self.fail("unsupported flow list item", line)
                items.append(_typed(bare))
                index += found.end() if found else 0
            while text[index:index + 1] in (" ", "\t"):
                index += 1
            if text[index:index + 1] == ",":
                index += 1
            elif text[index:index + 1] != "]":
                raise self.fail("unterminated flow list", line)
        if not _blank_or_comment(text[index + 1:]):
            raise self.fail("text after a flow list", line)
        return items


def _is_item(content: str) -> bool:
    """Whether a line's content is a block list item.

    Validates:  none — any text
    Fails with: never fails
    Invariants: pure
    """
    return content == "-" or content.startswith("- ")


def _blank_or_comment(tail: str) -> bool:
    """Whether the text after a closed value is nothing or a comment.

    Validates:  none — any text
    Fails with: never fails
    Invariants: pure
    """
    return not tail.strip() or bool(re.match(r"[ \t]+#", tail))


def _typed(text: str) -> Scalar:
    """The value of a plain scalar.

    Validates:  none — any text
    Fails with: never fails
    Invariants: pure; an integer of more than 18 digits stays a string
    """
    if text in ("true", "false"):
        return text == "true"
    if text in ("", "null", "~"):
        return None
    return int(text) if re.fullmatch(r"-?[0-9]{1,18}", text) else text


def _fold(body: List[str]) -> str:
    """The text of a folded scalar.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    out, last, breaks = "", None, 0
    for line in body:
        if not line:
            breaks += 1
            continue
        if last is None:
            out += "\n" * breaks
        elif last[:1] in (" ", "\t") or line[:1] in (" ", "\t"):
            out += "\n" * (breaks + 1)
        else:
            out += "\n" * breaks if breaks else " "
        out, last, breaks = out + line, line, 0
    return out


def parse_yaml(text: str) -> Dict[str, Yaml]:
    """Parse the YAML subset of spec 3.4.

    Validates:  text -> the subset of spec 3.4; no duplicate key in a mapping
    Fails with: ConfigError `config: cannot read agentic-backlog.yaml (line <n>: <reason>)`
    Invariants: pure; never turns unsupported syntax into a default
    """
    reader = _Reader(text[1:] if text.startswith("\ufeff") else text)
    found = reader.peek()
    if found is None:
        return {}
    if _is_item(found[1]) or reader.split_key(found[1]) is None:
        raise reader.fail("expected a mapping")
    result = reader.mapping(found[0], 0)
    if reader.peek() is not None:
        raise reader.fail("unexpected content")
    return result


# ---------------------------------------------------------------- config rules


def find_mask(command: str) -> Optional[str]:
    """The first construct of `command` that hides an exit status, or None.

    Validates:  none — any text; a line break counts as `;`
    Fails with: never fails
    Invariants: pure; matches whole tokens only
    """
    text = command.strip().replace("\\\n", " ").replace("\n", ";")
    found = _MASK_RE.search(text)
    if found:
        return found.group(0).strip()
    return "&" if _BACKGROUND_RE.search(text) else None


def find_narrowing(command: str) -> Optional[str]:
    """The first flag or single test file that narrows a test run, or None.

    Validates:  none — any text
    Fails with: never fails
    Invariants: pure; matches whole tokens only; a program name and a glob are not test files
    """
    for part in re.split(r"[;&|()\n]+", command.replace("\\\n", " ")):
        words = [word.strip("\"'`,") for word in part.split()]
        for index, word in enumerate(words):
            flag = word.split("=", 1)[0]
            if flag in NARROW_FLAGS:
                return flag
            path = word.split("::", 1)[0]          # file::test narrows inside one file
            if index == 0 or word.startswith("-") or any(char in path for char in "*?["):
                continue
            name = path.rsplit("/", 1)[-1]
            if any(fnmatch.fnmatchcase(name, pattern) for pattern in TEST_NAMES):
                return word
    return None


def _invalid(key: str, reason: str) -> ConfigError:
    """The P-3 error of one key.

    Validates:  none — internal
    Fails with: never fails; the caller raises the result
    Invariants: pure
    """
    return ConfigError("config: invalid {} ({})".format(key, reason))


def _mapping(data: Dict[str, Yaml], key: str) -> Dict[str, Yaml]:
    """data[key] as a mapping; unset gives an empty one.

    Validates:  value -> a mapping or unset
    Fails with: ConfigError (P-3)
    Invariants: pure
    """
    value = data.get(key)
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise _invalid(key, "expected a mapping")
    return value


def _command(commands: Dict[str, Yaml], name: str) -> Optional[str]:
    """commands[name] as a command.

    Validates:  value -> a non-empty string or unset
    Fails with: ConfigError (P-3)
    Invariants: pure
    """
    value = commands.get(name)
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise _invalid("commands." + name, "expected a non-empty string")
    return value


def _queue(data: Dict[str, Yaml]) -> Tuple[bool, Tuple[ConflictKey, ...]]:
    """(merge_queue is on, the conflict keys), by the rules of the merge queue's Config section.

    Validates:  merge_queue -> `{}` when present; conflict_keys, read only with it
    Fails with: ConfigError with that section's two messages
    Invariants: pure; keys keep the order of the config
    """
    if "merge_queue" not in data:
        return False, ()
    if not isinstance(data["merge_queue"], dict) or data["merge_queue"]:
        raise ConfigError("config: invalid merge_queue (expected {})")
    value = data.get("conflict_keys")
    if value is None:
        return True, ()

    def bad(name: str, reason: str) -> ConfigError:
        """The conflict_keys error.

        Validates:  none — internal
        Fails with: never fails
        Invariants: pure
        """
        return ConfigError("config: invalid conflict_keys ({}: {})".format(one_line(name), reason))

    if not isinstance(value, dict):
        raise bad("not a mapping", "expected a mapping of names")
    keys: List[ConflictKey] = []
    for name, entry in value.items():
        if not KEY_NAME_RE.fullmatch(name):
            raise bad(name, "name must match [a-z0-9-]+")
        if not isinstance(entry, dict) or set(entry) != {"paths", "on_update"}:
            raise bad(name, "expected exactly paths and on_update")
        paths, on_update = entry["paths"], entry["on_update"]
        if not isinstance(paths, list) or not paths:
            raise bad(name, "paths must be a non-empty list")
        globs: List[str] = []
        for path in paths:
            if (not isinstance(path, str) or not path or path[0] in "/:"
                    or ".." in path.split("/")):
                raise bad(name, "paths must be repository-relative globs")
            globs.append(path)
        if not isinstance(on_update, str) or not on_update.strip():
            raise bad(name, "on_update must be a non-empty string")
        keys.append(ConflictKey(name, tuple(globs), on_update))
    return True, tuple(keys)


def _affected(value: Yaml) -> Optional[AffectedCases]:
    """commands.affected_cases as written; never an error here.

    Validates:  nothing is refused; a type that no option can carry makes the value unusable;
                since_last_pass -> only the literal true turns it on, any other value is off and
                leaves the value usable
    Fails with: never fails
    Invariants: pure
    """
    if value is None:
        return None
    if not isinstance(value, dict):
        return AffectedCases(False, "", DEFAULT_CASES_DIR, None, (), (), False)
    usable = True
    texts: Dict[str, Optional[str]] = {}
    for key in ("command", "cases_dir", "tag"):
        item = value.get(key)
        usable = usable and (item is None or isinstance(item, str))
        texts[key] = item if isinstance(item, str) else None
    lists: Dict[str, Tuple[str, ...]] = {}
    for key in ("no_case_paths", "full_paths"):
        item = value.get(key)
        entries = item if isinstance(item, list) else []
        usable = usable and (item is None or isinstance(item, list)) and all(
            isinstance(entry, str) for entry in entries)
        lists[key] = tuple(entry for entry in entries if isinstance(entry, str))
    cases_dir = DEFAULT_CASES_DIR if texts["cases_dir"] is None else texts["cases_dir"]
    return AffectedCases(usable, texts["command"] or "", cases_dir, texts["tag"],
                         lists["no_case_paths"], lists["full_paths"],
                         value.get("since_last_pass") is True)


def _helper(name: str, args: Sequence[str], stdin: str = "") -> Tuple[int, str]:
    """Run one helper from the folder of this file: (exit status, stdout). A timeout is 124,
    a start error 127.

    Validates:  none — internal
    Fails with: never fails
    Invariants: runs with sys.executable -I -B and a HELPER_TIMEOUT_S limit
    """
    path = os.path.join(os.path.dirname(os.path.realpath(__file__)), name)
    try:
        done = subprocess.run([sys.executable, "-I", "-B", path, *args],
                              input=stdin.encode("utf-8", errors="surrogateescape"),
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              timeout=HELPER_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        return 124, ""
    except OSError:
        return 127, ""
    status = done.returncode if done.returncode >= 0 else 128 - done.returncode
    return status, done.stdout.decode("utf-8", errors="replace")


def _test_summary(value: Yaml) -> Optional[str]:
    """commands.test_summary, as its helper's `validate` accepts it.

    Validates:  value -> unset, or a scalar that the helper accepts
    Fails with: ConfigError with the two lines of tick start
    Invariants: writes nothing
    """
    if value is None:
        return None
    could_not = "config: commands.test_summary could not be validated ({})"
    if isinstance(value, (dict, list)):
        raise ConfigError(could_not.format("not a string"))
    pattern = ("true" if value else "false") if isinstance(value, bool) else str(value)
    status, out = _helper("agentic_test_summary.py", ["validate"], pattern + "\n")
    lines = out.splitlines()
    if status == 0 and lines == ["test summary: pattern ok"]:
        return pattern
    if status == 3 and len(lines) == 1 and lines[0].startswith("config: invalid commands.test_summary ("):
        raise ConfigError(lines[0])
    raise ConfigError(could_not.format("exit {}".format(status)))


def build_config(data: Dict[str, Yaml], detected: Dict[str, str]) -> GateConfig:
    """Apply the key table of the plan to the parsed config and check every command.

    Validates:  each key; a detected command never for a key that the config sets; masks in
                every command, narrowing in the test command
    Fails with: ConfigError; UsageError for a refused --command
    Invariants: writes nothing
    """
    merge_queue, conflict_keys = _queue(data)
    commands = _mapping(data, "commands")
    configured = {name: _command(commands, name) for name in (*COMMAND_KEYS, "preflight")}
    for name in detected:
        if configured[name] is not None:
            raise UsageError("--command {0}: commands.{0} is set in the config".format(name))
    build, lint, test = (configured[name] or detected.get(name) for name in COMMAND_KEYS)
    preflight = configured["preflight"]
    affected = _affected(commands.get("affected_cases"))

    pre_gate = data.get("pre_gate")
    if pre_gate is None:
        pre_gate = []
    if not isinstance(pre_gate, list) or not all(
            isinstance(entry, str) and entry.strip() for entry in pre_gate):
        raise _invalid("pre_gate", "expected a list of non-empty strings")

    locks = _mapping(data, "locks")
    entries = locks.get("commands")
    if entries is None:
        entries = []
    if not isinstance(entries, list):
        raise _invalid("locks.commands", "expected a list of mappings")
    command_locks: List[Tuple[str, str]] = []
    for entry in entries:
        match = entry.get("match") if isinstance(entry, dict) else None
        lock = entry.get("lock") if isinstance(entry, dict) else None
        if not isinstance(match, str) or not match:
            raise _invalid("locks.commands", "expected a non-empty match")
        if (not isinstance(lock, str) or lock in ("", ".", "..")
                or any(char in lock for char in "/\0\n")):
            raise _invalid("locks.commands", "expected a lock that is a plain file name")
        command_locks.append((match, lock))
    wait_s = locks.get("wait_s")
    if wait_s is None:
        wait_s = DEFAULT_WAIT_S
    if type(wait_s) is not int or wait_s < 0:
        raise _invalid("locks.wait_s", "expected an integer, 0 or more")

    checked = [build, lint, test, preflight, *pre_gate]
    if isinstance(commands.get("affected_cases"), dict):
        checked.append(affected.command if affected else None)
    refused = "config: masked or narrowed gate command {}"
    allow = commands.get("allow_narrowing") is True
    for command in checked:
        if isinstance(command, str) and find_mask(command):
            raise ConfigError(refused.format(_shown_command(command)))
    if test and not allow and find_narrowing(test):
        raise ConfigError(refused.format(_shown_command(test)))

    return GateConfig(
        build=build, lint=lint, test=test, test_detected="test" in detected,
        allow_narrowing=allow, test_summary=_test_summary(commands.get("test_summary")),
        preflight=preflight, reuse_suite=commands.get("reuse_suite") is True,
        affected_cases=affected, pre_gate=tuple(str(entry) for entry in pre_gate),
        gate_lock=locks.get("gate") is not False, command_locks=tuple(command_locks),
        wait_s=wait_s, merge_queue=merge_queue, conflict_keys=conflict_keys)


def _shown_command(command: str) -> str:
    """A command on one line, its lines joined with `; `.

    Validates:  none — any text
    Fails with: never fails
    Invariants: pure
    """
    return one_line("; ".join(line.strip() for line in command.splitlines() if line.strip()))


# ---------------------------------------------------------------- git


def _git_status(*args: str) -> Tuple[int, bytes, str]:
    """Run one git command: (exit status, stdout, first stderr line).

    Validates:  none — internal
    Fails with: GateError on a timeout or an OSError
    Invariants: never prompts
    """
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_MERGE_AUTOEDIT="no")
    command = [b"git", *(arg.encode("utf-8", errors="surrogateescape") for arg in args)]
    try:
        done = subprocess.run(command, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, timeout=GIT_TIMEOUT_S)
    except subprocess.TimeoutExpired as error:
        raise GateError("git {} timed out".format(args[0])) from error
    except OSError as error:
        raise GateError("cannot run git: {}".format(error.strerror)) from error
    first = done.stderr.decode("utf-8", errors="replace").strip().partition("\n")[0]
    return done.returncode, done.stdout, one_line(first)


def git(*args: str) -> bytes:
    """Run one git command and return its stdout.

    Validates:  none — internal
    Fails with: GateError on a non-zero exit, a timeout or an OSError
    Invariants: writes only with the commands of spec D-5; never prompts
    """
    status, out, error = _git_status(*args)
    if status != 0:
        raise GateError("git {}: exit {}: {}".format(args[0], status, error))
    return out


def _text(data: bytes) -> str:
    """Git output as text; an undecodable byte survives a round trip to an argument.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    return data.decode("utf-8", errors="surrogateescape")


def _nul(data: bytes) -> List[str]:
    """The paths of NUL-terminated git output.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    return [_text(item) for item in data.split(b"\0") if item]


def _rev(name: str) -> str:
    """The full commit id of `name`.

    Validates:  none — internal
    Fails with: GateError
    Invariants: read-only
    """
    return _text(git("rev-parse", "--verify", name + "^{commit}")).strip()


def base_ref(default: str) -> str:
    """`origin/<default>` when the remote `origin` exists, else the local default branch.

    Validates:  default -> a branch name that git resolves
    Fails with: UsageError; GateError when git fails
    Invariants: read-only
    """
    if default.startswith("-") or _git_status("check-ref-format", "refs/heads/" + default)[0] != 0:
        raise UsageError("--default: not a branch name")
    remote = "origin" in _text(git("remote")).split()
    base = "origin/" + default if remote else default
    full = ("refs/remotes/" if remote else "refs/heads/") + base
    if _git_status("rev-parse", "--verify", "--quiet", full + "^{commit}")[0] != 0:
        raise UsageError("--default: git does not resolve {}".format(one_line(base)))
    return base


def load_config(base: str, detected: Dict[str, str]) -> GateConfig:
    """The gate config of the commit `base`; an absent file is all defaults.

    Validates:  each key as the key table says; masks; narrowing
    Fails with: ConfigError; GateError when git fails; UsageError for a --command for a key that
                the config sets
    Invariants: reads the file from the commit `base` only; writes nothing
    """
    listed = _text(git("ls-tree", "--full-tree", base, "--", CONFIG_FILE))
    if not listed:
        return build_config({}, detected)
    blob = listed.split()[2]
    data = git("cat-file", "blob", blob)
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as error:
        line = data[:error.start].count(b"\n") + 1
        raise ConfigError("config: cannot read {} (line {}: not UTF-8)".format(CONFIG_FILE, line))
    return build_config(parse_yaml(text), detected)


# ---------------------------------------------------------------- catch-up


def refuse_merge() -> None:
    """Refuse a merge in progress.

    Validates:  none — internal
    Fails with: GateError when a merge is in progress or git fails
    Invariants: read-only
    """
    status, _, error = _git_status("rev-parse", "--verify", "--quiet", "MERGE_HEAD")
    if status == 0:
        raise GateError("a merge is in progress")
    if status != 1:
        raise GateError("git rev-parse: exit {}: {}".format(status, error))


def exclude_build_cache() -> None:
    """Add BUILD_CACHE_PATTERN as a line of git's exclude file, unless the file has it.

    Validates:  none — internal
    Fails with: GateError when git cannot name the exclude file; an OSError on that file or its
                folder is ignored
    Invariants: only appends; a file that already has the line is not changed
    """
    path = git("rev-parse", "--git-path", "info/exclude")
    if path.endswith(b"\n"):
        path = path[:-1]
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        try:
            with open(path, "rb") as handle:
                data = handle.read()
        except FileNotFoundError:
            data = b""
        if BUILD_CACHE_PATTERN in data.split(b"\n"):
            return
        separator = b"\n" if data and not data.endswith(b"\n") else b""
        with open(path, "ab") as handle:
            handle.write(separator + BUILD_CACHE_PATTERN + b"\n")
    except OSError:
        pass  # the line only hides caches: without it, the tree check that follows decides


def require_clean_tree() -> None:
    """Fail the unit on any change outside STATE_DIR that git does not ignore.

    Validates:  none — internal
    Fails with: Stop(code_failure) whose reason names the entries, with an empty decided_by;
                GateError when git fails
    Invariants: changes no file
    """
    entries = _nul(git("status", "--porcelain", "--no-renames", "-z", "--untracked-files=normal",
                       "--", ".", ":(exclude)" + STATE_DIR))
    if not entries:
        return
    reason = "the tree is not clean: " + ", ".join(entries[:DIRTY_ENTRIES_MAX])
    if len(entries) > DIRTY_ENTRIES_MAX:
        reason += " and {} more".format(len(entries) - DIRTY_ENTRIES_MAX)
    raise Stop("code_failure", reason)


def held_keys(config: GateConfig, declared: Sequence[str], old: str,
              new: str) -> Tuple[ConflictKey, ...]:
    """The keys that a branch holds: declared, or matched by the diff old...new.

    Validates:  declared -> names that conflict_keys lacks are ignored
    Fails with: Stop(infra) when git cannot list the diff
    Invariants: order of the config; empty when merge_queue is unset
    """
    if not config.merge_queue:
        return ()
    held: List[ConflictKey] = []
    for key in config.conflict_keys:
        try:
            matched = git("diff", "--no-renames", "--name-only", "{}...{}".format(old, new), "--",
                          *(":(glob)" + path for path in key.paths))
        except GateError as error:
            raise Stop("infra", "the held conflict keys cannot be read: {}".format(error)) from error
        if key.name in declared or matched.strip():
            held.append(key)
    return tuple(held)


def _applied(report: str, held: Sequence[ConflictKey], base_id: str) -> bool:
    """Whether the item's report has an `on_update applied:` line for these keys and this base.

    Validates:  report -> a readable file
    Fails with: GateError
    Invariants: read-only; a line counts only at the first column
    """
    try:
        with open(report, encoding="utf-8", errors="replace") as handle:
            lines = handle.read().splitlines()
    except OSError as error:
        raise GateError("cannot read the report: {}".format(error.strerror)) from error
    prefix = "on_update applied:"
    wanted = {key.name for key in held}
    for line in lines:
        line = line.rstrip()
        if line.startswith(prefix) and line.endswith(" at " + base_id):
            names = re.split(r" \(| at ", line[len(prefix):], maxsplit=1)[0]
            if wanted <= {name.strip() for name in names.split(",")}:
                return True
    return False


def _conflicts() -> Tuple[str, ...]:
    """The unmerged paths.

    Validates:  none — internal
    Fails with: GateError
    Invariants: read-only
    """
    return tuple(_nul(git("diff", "--name-only", "-z", "--diff-filter=U")))


def catch_up(config: GateConfig, base: str, declared: Sequence[str], report: str) -> None:
    """Bring `base` into HEAD, or stop with a merge verdict.

    Validates:  none — internal, inputs validated by load_config and the command line
    Fails with: Stop(merge_conflict | on_update | infra); GateError when a merge fails without an
                unmerged path
    Invariants: commits nothing for a held key; never aborts a merge
    """
    status = _git_status("merge-base", "--is-ancestor", base, "HEAD")[0]
    if status not in (0, 1):
        raise GateError("git merge-base: exit {}".format(status))
    if status == 0:
        _merged_up(config, base, declared, report)
        return
    held = held_keys(config, declared, base, "HEAD") if config.conflict_keys else ()
    options = ("--no-ff", "--no-commit") if held else ("--no-edit",)
    status, _, error = _git_status("merge", *options, base)
    kind = "merge" if held else None
    if status != 0:
        paths = _conflicts()
        if not paths:
            raise GateError("git merge: exit {}: {}".format(status, error))
        raise Stop("merge_conflict", "{} conflicted path(s)".format(len(paths)), conflicts=paths,
                   on_update=held, on_update_kind=kind)
    if held:
        raise Stop("on_update", _due(held), on_update=held, on_update_kind=kind)


def _due(held: Sequence[ConflictKey]) -> str:
    """The reason of an on_update verdict.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    return "on_update is due for " + ", ".join(key.name for key in held)


def _merged_up(config: GateConfig, base: str, declared: Sequence[str], report: str) -> None:
    """Stop when the branch got the default branch without its `on_update`.

    Validates:  report -> a readable file, read only when a key is held
    Fails with: Stop(on_update | infra); GateError
    Invariants: starts no merge
    """
    if not (config.merge_queue and config.conflict_keys):
        return
    merges = _text(git("log", "--merges", "--format=%H", base + "..HEAD")).split()
    if not merges:
        return
    held = held_keys(config, declared, merges[0] + "^2", merges[0] + "^1")
    if held and not _applied(report, held, _rev(base)):
        raise Stop("on_update", _due(held), on_update=held, on_update_kind="merged_up")


# ---------------------------------------------------------------- verifier integrity


def _matches_any(path: str, patterns: Sequence[str]) -> bool:
    """Whether a path matches a base-name pattern, or a whole-path pattern (one with "/").

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    name = path.rsplit("/", 1)[-1]
    return any(fnmatch.fnmatchcase(path if "/" in pattern else name, pattern)
               for pattern in patterns)


def is_test_file(path: str, case_folders: FrozenSet[str]) -> bool:
    """Whether a path is a test file (spec 4.3).

    Validates:  none — internal; case_folders are repository paths without a final "/"
    Fails with: never fails
    Invariants: pure
    """
    parts = path.split("/")
    return (any(fnmatch.fnmatchcase(parts[-1], pattern) for pattern in TEST_NAMES)
            or any(part in TEST_FOLDERS for part in parts[:-1])
            or any(path.startswith(folder + "/") for folder in case_folders))


def named_in(path: str, artifacts: Sequence[str]) -> bool:
    """Whether a text holds the path, or a parent folder of it below the top level.

    Validates:  none — internal; artifacts are the texts
    Fails with: never fails
    Invariants: pure; a longer path does not name a shorter one; a dot that ends a sentence is
                not a path character
    """
    parts = path.split("/")
    edge = r"(?![\w/-]|\.[\w./-])"
    patterns = [re.escape(path) + edge]
    patterns += [re.escape("/".join(parts[:size])) + "/?" + edge for size in range(2, len(parts))]
    found = re.compile(r"(?<![\w./-])(?:\./)?(?:" + "|".join(patterns) + ")")
    return any(found.search(text) for text in artifacts)


def _artifact_texts(artifacts: Sequence[str]) -> List[str]:
    """The text of every artifact file, and of every readable text file of an artifact folder.

    Validates:  artifacts -> existing files or folders
    Fails with: GateError
    Invariants: read-only; a file over MAX_ARTIFACT_BYTES or not UTF-8 in a folder is skipped
    """
    texts: List[str] = []
    for artifact in artifacts:
        if os.path.isdir(artifact):
            files = [os.path.join(folder, name)
                     for folder, _, names in os.walk(artifact) for name in names]
        elif os.path.isfile(artifact):
            files = [artifact]
        else:
            raise GateError("no such artifact: {}".format(one_line(artifact)))
        for path in sorted(files):
            try:
                if not os.path.isfile(path) or os.path.getsize(path) > MAX_ARTIFACT_BYTES:
                    continue
                with open(path, "rb") as handle:
                    texts.append(handle.read().decode("utf-8"))
            except UnicodeDecodeError:
                continue
            except OSError as error:
                raise GateError("cannot read an artifact: {}".format(error.strerror)) from error
    return texts


def _cases_dir(config: GateConfig) -> str:
    """The eval cases folder, without a final "/"; the default for an impossible value.

    Validates:  cases_dir -> relative, no ".." segment
    Fails with: never fails
    Invariants: pure
    """
    value = config.affected_cases.cases_dir if config.affected_cases else ""
    if value.startswith(("/", ":", "-")) or ".." in value.split("/"):
        return DEFAULT_CASES_DIR
    value = os.path.normpath(value) if value else ""     # git lists `evals`, not `./evals/`
    if value in ("", "."):
        return DEFAULT_CASES_DIR
    return value


def _case_folders(cases_dir: str, revisions: Sequence[str]) -> FrozenSet[str]:
    """The direct children of the cases folder that hold a case file at one of the revisions.

    Validates:  none — internal
    Fails with: GateError
    Invariants: read-only
    """
    folders: Set[str] = set()
    for revision in revisions:
        for path in _nul(git("ls-tree", "-r", "-z", "--name-only", revision, "--", cases_dir)):
            folder, _, name = path.rpartition("/")
            if name in ("prompt.md", "case.yaml") and folder.rpartition("/")[0] == cases_dir:
                folders.add(folder)
    return frozenset(folders)


def _added_lines(base: str, path: str) -> List[str]:
    """The lines that the diff from `base` to HEAD adds to a file.

    Validates:  none — internal
    Fails with: GateError
    Invariants: read-only
    """
    out = git("diff", "--text", "--no-color", "--no-ext-diff", "--no-textconv", "--no-renames",
              "--unified=0", base, "HEAD", "--", ":(literal)" + path)
    lines: List[str] = []
    in_hunk = False
    for line in out.decode("utf-8", errors="replace").split("\n"):
        in_hunk = in_hunk or line.startswith("@@")
        if in_hunk and line.startswith("+"):
            lines.append(line[1:])
    return lines


def _assertions(revision: str, path: str) -> int:
    """The number of assertion lines of a file at a revision; 0 for a submodule.

    Validates:  none — internal
    Fails with: GateError
    Invariants: read-only
    """
    entry = _text(git("ls-tree", "--full-tree", revision, "--", path)).split()
    if entry[1:2] != ["blob"]:
        return 0
    text = git("cat-file", "blob", "{}:{}".format(revision, path)).decode("utf-8", errors="replace")
    return sum(1 for line in text.split("\n") if ASSERTION_RE.search(line))


def _added_loosening(base: str, path: str) -> Optional[str]:
    """The first mask or narrowing that the diff adds to a file that defines gate commands.

    Validates:  none — internal
    Fails with: GateError
    Invariants: read-only
    """
    for line in _added_lines(base, path):
        bare = line.strip().rstrip(",").rstrip("\"'")
        found = find_mask(bare) or find_narrowing(bare)
        if found:
            return found
    return None


def verifier_integrity(config: GateConfig, base: str, artifacts: Sequence[str]) -> List[str]:
    """Find changes that make the verifier easier to pass; return the facts.

    Validates:  artifacts -> existing files or folders (else GateError); every readable text
                file of a folder counts
    Fails with: Stop(code_failure) for F-3 and F-5; its reason names the first path; GateError
    Invariants: returns the facts in path order; only fails or flags, never passes a unit
    """
    texts = _artifact_texts(artifacts)
    start = _text(git("merge-base", base, "HEAD")).strip()
    tokens = _nul(git("diff", "--no-renames", "--name-status", "-z", start, "HEAD"))
    changes = sorted((path, status) for status, path in zip(tokens[0::2], tokens[1::2]))
    if any(path == CONFIG_FILE for path, _ in changes):
        raise Stop("code_failure", "gate config changed: " + CONFIG_FILE)
    cases_dir = _cases_dir(config)
    folders = _case_folders(cases_dir, (start, "HEAD"))
    facts: List[str] = []
    unnamed: List[str] = []
    for path, status in changes:
        found: List[str] = []
        if _matches_any(path, VERIFIER_CONFIG):
            added = (_added_loosening(start, path)
                     if status != "D" and _matches_any(path, COMMAND_FILES) else None)
            found.append("verifier config changed: {}{}".format(
                path, " (adds {})".format(added) if added else ""))
        if status != "A" and is_test_file(path, folders):
            if status == "D":
                if named_in(path, texts):
                    found.append("test deleted: {} (named in the artifacts)".format(path))
                else:
                    unnamed.append(path)
            else:
                old, new = _assertions(start, path), _assertions("HEAD", path)
                if new < old:
                    found.append("test assertions dropped: {} ({} to {})".format(path, old, new))
                markers = [match.group(0) for line in _added_lines(start, path)
                           for match in MARKER_RE.finditer(line)]
                found += ["test marker added: {}: {}".format(path, marker)
                          for marker in dict.fromkeys(markers)]
        if (config.affected_cases is not None and path.startswith(cases_dir + "/")
                and path.rsplit("/", 1)[-1] == "covers.txt"):
            found.append("case declaration changed: " + path)
        facts += [one_line(fact)[:FACT_MAX] for fact in found]
    if unnamed:
        raise Stop("code_failure",
                   "test deleted and not named in the artifacts: " + one_line(unnamed[0]))
    return facts


# ---------------------------------------------------------------- commands


def _now() -> str:
    """The current time, UTC.

    Validates:  none
    Fails with: never fails
    Invariants: `YYYY-MM-DDTHH:MM:SSZ`
    """
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _log_holds(path: str, texts: Sequence[str]) -> Optional[str]:
    """The first of `texts` that a log holds, or None. Read line by line.

    Validates:  path -> a readable file
    Fails with: GateError
    Invariants: read-only
    """
    wanted = [(text, text.encode("utf-8")) for text in texts]
    try:
        with open(path, "rb") as handle:
            for line in handle:
                for text, raw in wanted:
                    if raw in line:
                        return text
    except OSError as error:
        raise GateError("cannot read a log: {}".format(error.strerror)) from error
    return None


def _read_log(path: str) -> str:
    """A log as text, without ANSI sequences and `\\r`.

    Validates:  path -> a readable file
    Fails with: GateError
    Invariants: read-only
    """
    try:
        with open(path, "rb") as handle:
            data = handle.read()
    except OSError as error:
        raise GateError("cannot read a log: {}".format(error.strerror)) from error
    return ANSI_CSI.sub("", data.decode("utf-8", errors="replace")).replace("\r", "")


def nothing_ran(log: str) -> bool:
    """Whether a runner's output says that zero tests ran (ref "Nothing ran").

    Validates:  none — internal; `log` holds no ANSI sequence
    Fails with: never fails
    Invariants: pure; any non-zero passed count means that tests ran
    """
    passed = [int(count) for count in re.findall(r"\b([0-9]{1,18}) passed\b", log)]
    if any(passed):
        return False
    if passed or re.search(r"\bno tests ran\b", log) or re.search(r"\bTests:\s+0 total\b", log):
        return True
    targets = re.findall(r"\brunning ([0-9]{1,18}) tests?\b", log)
    if targets and not any(int(count) for count in targets):
        return True
    packages = re.findall(r"^(?:ok|FAIL|\?)[ \t]+\S.*$", log, re.MULTILINE)
    return bool(packages) and all(
        not line.startswith("FAIL") and "[no test files]" in line for line in packages)


class Gate:
    """State of one run: config, base, item, report lines, logs, statuses, suite_head and, with
    since_last_pass, the selection kept for a retry."""

    def __init__(self, config: GateConfig, base: str, item: str) -> None:
        """Start an empty run.

        Validates:  none — internal, inputs validated by the command line and load_config
        Fails with: never fails
        Invariants: suite_head is "unchanged" until a test run changes it
        """
        self.config = config
        self.base = base
        self.item = item
        self.report: List[str] = []
        self.facts: List[str] = []
        self.logs: Dict[str, str] = {}
        self.statuses: List[int] = []
        self.suite_head: Optional[str] = "unchanged"
        self.script = "{}/{}-affected.sh".format(GATE_DIR, item)
        affected = config.affected_cases
        self.since_last_pass = affected is not None and affected.since_last_pass
        self.retry = "{}/{}-retry.json".format(GATE_DIR, item)
        self.selection: Optional[List[str]] = None      # names of the `run:` line; None: full run
        if config.test and config.allow_narrowing and find_narrowing(config.test):
            self.report.append(fill(L_NARROWED, cmd=_shown_command(config.test)))
        if not config.gate_lock:
            self.note_no_lock("locks.gate is false")

    def note_no_lock(self, reason: str) -> None:
        """Add the lock warning, once per reason.

        Validates:  none — internal
        Fails with: never fails
        Invariants: no duplicate line
        """
        line = fill(L_NO_LOCK, reason=one_line(reason))
        if line not in self.report:
            self.report.append(line)

    def _lock(self, name: str) -> Tuple[Optional[int], bool]:
        """Take one lock: (descriptor to keep or None, timed out).

        Validates:  name -> a plain file name (load_config)
        Fails with: GateError when the lock file cannot be opened
        Invariants: waits at most wait_s; no descriptor is left open unless it is returned
        """
        common = _text(git("rev-parse", "--git-common-dir")).strip()
        folder = os.path.join(os.path.abspath(common), "agentic-backlog", "locks")
        try:
            os.makedirs(folder, exist_ok=True)
            handle = os.open(os.path.join(folder, name), os.O_RDWR | os.O_CREAT, 0o666)
        except OSError as error:
            raise GateError("cannot open a lock file: {}".format(error.strerror)) from error
        deadline = time.monotonic() + self.config.wait_s
        while True:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return handle, False
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    os.close(handle)
                    return None, True
                time.sleep(LOCK_POLL_S)
            except OSError as error:
                os.close(handle)
                self.note_no_lock("flock is not supported: {}".format(error.strerror))
                return None, False

    def run_command(self, name: str, argv: Sequence[str], text: str) -> CommandResult:
        """Run one project command under its locks, log it, record it and summarize its log.

        Validates:  none — internal; `text` is matched against locks.commands
        Fails with: GateError on a file or start error; a lock timeout is a result, not an error
        Invariants: the log is opened after the locks are held; the command inherits the locks,
                    which are released explicitly only after a normal end of the command
        """
        log = "{}/{}-{}.log".format(GATE_DIR, self.item, name)
        start = _now()
        names = ["gate"] if self.config.gate_lock else []
        matched = sorted({lock for match, lock in self.config.command_locks if match in text})
        names += [lock for lock in matched if lock not in names]
        handles: List[int] = []
        status, timed_out = LOCK_TIMEOUT_STATUS, False
        try:
            for lock in names:
                handle, timed_out = self._lock(lock)
                if timed_out:
                    break
                if handle is not None:
                    handles.append(handle)
            if not timed_out:
                try:
                    os.makedirs(GATE_DIR, exist_ok=True)
                    with open(log, "wb") as stream:
                        done = subprocess.run(list(argv), stdin=subprocess.DEVNULL, stdout=stream,
                                              stderr=subprocess.STDOUT, pass_fds=handles)
                except OSError as error:
                    raise GateError("cannot run {}: {}".format(name, error.strerror)) from error
                # Not in `finally`: after an interrupt, what still runs must keep the lock.
                for handle in handles:
                    fcntl.flock(handle, fcntl.LOCK_UN)
                status = done.returncode if done.returncode >= 0 else 128 - done.returncode
        finally:
            for handle in handles:
                os.close(handle)
        result = CommandResult(name, status, start, _now(), log, timed_out)
        self.statuses.append(status)
        self.record(result)
        if not timed_out:
            self.logs[name] = log
            code, out = _helper("agentic_gate_summary.py", [
                "summarize", "--name", name, "--log", log, "--exit-code", str(status)])
            self.report += (out.splitlines() if code == 0 and out
                            else [fill(L_NO_SUMMARY, name=name)])
        return result

    def record(self, result: CommandResult) -> None:
        """Append one line to .agentic-backlog/gate/<item>-commands.jsonl (spec 3.6).

        Validates:  none — internal
        Fails with: GateError when the line cannot be written
        Invariants: one JSON object per command, keys `name`, `start`, `end`, `exit`; times are
                    UTC `YYYY-MM-DDTHH:MM:SSZ`; append-only, never deleted
        """
        line = json.dumps({"name": result.name, "start": result.start, "end": result.end,
                           "exit": result.status})
        try:
            os.makedirs(GATE_DIR, exist_ok=True)
            with open("{}/{}-commands.jsonl".format(GATE_DIR, self.item), "a",
                      encoding="utf-8") as handle:
                handle.write(line + "\n")
        except OSError as error:
            raise GateError("cannot write the command record: {}".format(error.strerror)) from error

    def shell(self, name: str, command: str) -> CommandResult:
        """Run a command of the config as `bash -o pipefail -c`.

        Validates:  none — internal
        Fails with: GateError
        Invariants: as run_command
        """
        return self.run_command(name, ["bash", "-o", "pipefail", "-c", command], command)

    def decide(self, result: CommandResult) -> None:
        """Stop on a failed command; the order is lock timeout, signal, log text, exit status.

        Validates:  none — internal
        Fails with: Stop(infra) for the causes of F-15; Stop(code_failure) for every other failure
        Invariants: a gate summary never decides
        """
        name = result.name
        if result.lock_timeout:
            raise Stop("infra", "{}: the lock wait timed out".format(name))
        decided = (name,)
        if result.status - 128 in INFRA_SIGNALS:
            raise Stop("infra", "{}: ended by signal {}".format(name, result.status - 128),
                       decided_by=decided)
        if result.status != 0:
            found = _log_holds(result.log, INFRA_TEXTS)
            if found:
                raise Stop("infra", "{}: {}".format(name, found), decided_by=decided)
            raise Stop("code_failure", "{} exit {}".format(name, result.status),
                       decided_by=decided)

    def reuse(self, suite_head: str) -> bool:
        """Write the reuse line; True when the recorded test run stands for this head.

        Validates:  suite_head -> a full object id of this repository, else treated as empty
        Fails with: GateError
        Invariants: renames are not followed; reuses only an empty diff outside specs/ and odd/
        """
        head = _rev("HEAD")
        if len(suite_head) != len(head) or not OBJECT_ID_RE.fullmatch(suite_head):
            self.report.append(fill(L_NOBASE))
            return False
        span = suite_head + "..HEAD"
        every = _git_status("diff", "--no-renames", "--name-only", span)
        outside = _git_status("diff", "--no-renames", "--name-only", span, "--", ".",
                              ":!specs", ":!odd")
        if every[0] != 0 or outside[0] != 0:
            self.report.append(fill(L_NODIFF, suite_head=suite_head))
            return False
        paths = [line for line in _text(outside[1]).split("\n") if line]
        if paths:
            self.report.append(fill(L_OUTSIDE, k=len(paths), suite_head=suite_head,
                                    path=paths[0]))
            return False
        count = len([line for line in _text(every[1]).split("\n") if line])
        self.report.append(fill(L_REUSED, suite_head=suite_head, gate_head=head, n=count))
        return True

    def retry_options(self) -> List[str]:
        """The helper options that keep the cases of a failed run selected.

        Validates:  the retry file -> null or a list of printable strings
        Fails with: never fails
        Invariants: read-only; [] with the key off or without a file; ["--all"] for null or bad
                    content
        """
        if not self.since_last_pass:
            return []
        try:
            with open(self.retry, encoding="utf-8") as handle:
                names = json.load(handle)
        except FileNotFoundError:
            return []
        except (OSError, ValueError, RecursionError):
            return ["--all"]
        # A NUL or a lone surrogate would keep the helper from starting.
        if isinstance(names, list) and all(isinstance(n, str) and n.isprintable() for n in names):
            return ["--also=" + name for name in names]
        return ["--all"]

    def keep_selection(self) -> None:
        """Write the selection to the retry file, before the run that may fail.

        Validates:  none — internal, `selection` set by select_cases
        Fails with: GateError("cannot write the retry file: <strerror>")
        Invariants: writes nothing with the key off
        """
        if not self.since_last_pass:
            return
        try:
            os.makedirs(GATE_DIR, exist_ok=True)
            # In place: a write cut short is invalid JSON, which gives the full run.
            with open(self.retry, "w", encoding="utf-8") as handle:
                json.dump(self.selection, handle)
        except OSError as error:
            raise GateError("cannot write the retry file: {}".format(error.strerror)) from error

    def drop_selection(self) -> None:
        """Remove the retry file after a pass.

        Validates:  none — internal
        Fails with: GateError("cannot remove the retry file: <strerror>"); a missing file is not an
                    error
        Invariants: touches nothing with the key off
        """
        if not self.since_last_pass:
            return
        try:
            os.remove(self.retry)
        except FileNotFoundError:
            pass
        except OSError as error:
            raise GateError("cannot remove the retry file: {}".format(error.strerror)) from error

    def select_cases(self, suite_head: str) -> Optional[int]:
        """Run the selection of affected cases. None: full run; else the number of cases. With
        since_last_pass and a non-empty suite_head, the selection starts from that commit, and the
        retry file adds its cases.

        Validates:  none — internal; the selection helper judges the values and suite_head
        Fails with: GateError
        Invariants: a helper failure gives the full run, never infra and never a pass
        """
        cases = self.config.affected_cases
        if cases is None:
            return None
        if self.config.test is None or self.config.test_detected:
            self.report.append(fill(L_AC_UNSET))
            return None
        if self.config.test_summary is not None:
            self.report.append(fill(L_AC_SUMMARY))
            return None
        if not cases.usable:
            self.report.append(fill(L_AC_HELPER, n=3))
            return None
        options = ["select", "--base", self.base, "--cases-dir=" + cases.cases_dir]
        if cases.tag is not None:
            options.append("--tag=" + cases.tag)
        options += ["--no-case-path=" + entry for entry in cases.no_case_paths]
        options += ["--full-path=" + entry for entry in cases.full_paths]
        if cases.since_last_pass and suite_head:
            options.append("--since=" + suite_head)
        options += self.retry_options()
        options += ["--script", self.script]
        os.makedirs(GATE_DIR, exist_ok=True)
        try:
            if os.path.lexists(self.script):       # never run the script of an earlier selection
                os.remove(self.script)
        except OSError as error:
            raise GateError("cannot remove the script: {}".format(error.strerror)) from error
        status, out = _helper("agentic_affected_cases.py", options,
                              cases.command.rstrip("\n") + "\n")
        lines = out.splitlines()
        self.report += lines
        if status == 0 and len(lines) == 1 and lines[0].startswith("affected cases: full run - "):
            return None
        found = (re.fullmatch(r"affected cases: ([0-9]{1,9}) of [0-9]+ suite cases, .*", lines[0])
                 if status == 0 and len(lines) == 3 and lines[1].startswith("run: ")
                 and lines[2].startswith("skip: ") else None)
        if found is not None:
            count = int(found.group(1))
            if count == 0 or os.path.isfile(self.script):
                if count:
                    self.selection = lines[1][len("run: "):].split(", ")
                return count
        self.report.append(fill(L_AC_HELPER, n=status))
        return None

    def preflight(self) -> None:
        """Run commands.preflight and write its line.

        Validates:  none — internal
        Fails with: Stop(infra) for a lock timeout or an API error only
        Invariants: any other failure leaves the decision to the test command
        """
        assert self.config.preflight is not None
        result = self.shell("preflight", self.config.preflight)
        if result.lock_timeout:
            raise Stop("infra", "preflight: the lock wait timed out")
        if result.status == 0:
            self.report.append(fill(L_PF_PASS))
        elif _log_holds(result.log, API_ERROR_TEXTS):
            self.report.append(fill(L_PF_INFRA, n=result.status))
            raise Stop("infra", "the pre-flight ended on an API error", decided_by=("preflight",))
        else:
            self.report.append(fill(L_PF_NOTINFRA, n=result.status))

    def test(self, cases: Optional[int]) -> None:
        """Run the test command, or the script of a subset, and decide it.

        Validates:  none — internal; cases is None or at least 1
        Fails with: Stop(infra) for the causes of F-12 and F-15; Stop(code_failure) for every
                    other failure
        Invariants: suite_head changes only when the command ran, and with since_last_pass only
                    when it passed; a passing subset records a pass only with since_last_pass
        """
        if cases is None:
            if self.config.test is None:
                raise Stop("code_failure", "nothing ran: there is no test command")
            result = self.shell("test", self.config.test)
        else:
            try:
                with open(self.script, encoding="utf-8", errors="replace") as handle:
                    text = handle.read()
            except OSError as error:
                raise GateError("cannot read the script: {}".format(error.strerror)) from error
            # The locks of the test command hold for the subset that replaces it.
            result = self.run_command("test", ["bash", "-o", "pipefail", self.script],
                                      "{}\n{}".format(self.config.test, text))
        if result.lock_timeout:
            self.decide(result)
        if not self.since_last_pass:
            self.suite_head = None
        self._judge_test(result, cases)
        records = cases is None or self.since_last_pass
        self.suite_head = _rev("HEAD") if records else "unchanged"

    def _judge_test(self, result: CommandResult, cases: Optional[int]) -> None:
        """Exit status, then the test summary, or "Nothing ran" when no pattern is set.

        Validates:  none — internal
        Fails with: Stop(infra | code_failure); GateError
        Invariants: a failed status decides before the summary helper does
        """
        pattern = self.config.test_summary
        failure: Optional[Stop] = None
        try:
            self.decide(result)
        except Stop as stop:
            failure = stop
        if failure is not None and failure.verdict == "infra":
            raise failure
        if pattern is not None:
            status, out = _helper("agentic_test_summary.py", [
                "check", "--log", result.log, "--exit-code", str(result.status)], pattern + "\n")
            lines = out.splitlines()
            self.report += lines
            if failure is not None:
                raise failure
            known = len(lines) == 1 and lines[0].startswith("test summary: ")
            if status == 0 and known and " passed, 0 failed, " in lines[0]:
                return
            if status == 1 and known:
                raise Stop("code_failure", lines[0], decided_by=("test",))
            raise Stop("infra", "the test summary helper failed (exit {})".format(status),
                       decided_by=("test",))
        if failure is not None:
            raise failure
        log = _read_log(result.log)
        # Not anchored at the start: output without a final newline precedes the next marker.
        parts = [log] if cases is None else re.split(r"affected case: [^\n]*$", log,
                                                     flags=re.MULTILINE)[1:]
        if len(parts) < (cases or 1) or any(nothing_ran(part) for part in parts):
            raise Stop("code_failure", "nothing ran: the test output reports zero tests",
                       decided_by=("test",))

    def run_all(self, suite_head: str) -> str:
        """pre_gate, build, lint, suite reuse, affected cases, pre-flight and test, in order;
        returns the reason of a pass.

        Validates:  none — internal
        Fails with: Stop at the first failure; GateError
        Invariants: the order of spec 4.1 item 4; the selection is kept before pre-flight and test
        """
        for number, command in enumerate(self.config.pre_gate, 1):
            self.decide(self.shell("pre_gate-{}".format(number), command))
        for name, command in (("build", self.config.build), ("lint", self.config.lint)):
            if command is not None:
                self.decide(self.shell(name, command))
        if self.config.reuse_suite and self.config.test is not None and self.reuse(suite_head):
            return "the recorded test run is reused"
        cases = self.select_cases(suite_head)
        if cases == 0:
            return "no case is affected"
        self.keep_selection()
        if self.config.preflight is not None and self.config.test is not None:
            self.preflight()
        self.test(cases)
        return "all commands passed"

    def gate_exit(self, verdict: str) -> int:
        """The status of GATE_EXIT.

        Validates:  none — internal
        Fails with: never fails
        Invariants: 0 only for pass; else the first non-zero command status, or 1
        """
        if verdict == "pass":
            return 0
        return next((status for status in self.statuses if status != 0), 1)


# ---------------------------------------------------------------- run


def write_verdict(path: str, verdict: Dict[str, object]) -> None:
    """Write the verdict file in one operation.

    Validates:  none — internal
    Fails with: GateError; no file is left
    Invariants: replaced in one operation
    """
    folder = os.path.dirname(path) or "."
    temporary = None
    try:
        os.makedirs(folder, exist_ok=True)
        handle, temporary = tempfile.mkstemp(dir=folder)
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            json.dump(verdict, stream)
            stream.write("\n")
        os.replace(temporary, path)
        temporary = None
    except OSError as error:
        raise GateError("cannot write the verdict: {}".format(error.strerror)) from error
    finally:
        if temporary is not None and os.path.exists(temporary):
            os.remove(temporary)


def _detected(values: Sequence[str]) -> Dict[str, str]:
    """The --command values by name.

    Validates:  each -> build|lint|test=<non-empty>, one per name
    Fails with: UsageError
    Invariants: pure
    """
    detected: Dict[str, str] = {}
    for value in values:
        name, separator, command = value.partition("=")
        if not separator or name not in COMMAND_KEYS or not command.strip() or name in detected:
            raise UsageError("--command: expected one build|lint|test=<command> per name")
        detected[name] = command
    return detected


def run(options: argparse.Namespace) -> int:
    """Step 2 of the gate (spec 4.1); writes the verdict file.

    Validates:  --item -> [A-Za-z0-9][A-Za-z0-9._-]{0,63}; --command -> build|lint|test=<non-empty>,
                one per name; --default -> a branch git resolves
    Fails with: UsageError, ConfigError, GateError: the exit codes of spec 3.2; a dirty tree is the
                verdict code_failure, not an error
    Invariants: exit 0 only with verdict pass; main() removed the old file at --out; a dirty tree
                ends the run before the catch-up merge and before any project command; a pass
                removes the retry file
    """
    if not ITEM_RE.fullmatch(options.item):
        raise UsageError("--item: not an item id")
    detected = _detected(options.command)
    if git("rev-parse", "--show-prefix").strip():
        raise GateError("not at the repository root")
    refuse_merge()
    exclude_build_cache()
    if "origin" in _text(git("remote")).split():
        git("fetch", "origin")
    base = base_ref(options.default)
    gate = Gate(load_config(base, detected), base, options.item)
    stop: Optional[Stop] = None
    reason = ""
    try:
        require_clean_tree()
        catch_up(gate.config, base, options.declared_key, options.report)
        gate.facts = verifier_integrity(gate.config, base, options.artifact)
        reason = gate.run_all(options.suite_head)
    except Stop as ended:
        stop = ended
    verdict = "pass" if stop is None else stop.verdict
    gate_exit = gate.gate_exit(verdict)
    reason = one_line(reason if stop is None else stop.reason)
    write_verdict(options.out, {
        "version": 1,
        "verdict": verdict,
        "head": _rev("HEAD"),
        "base": _rev(base),
        "reason": reason,
        "report": gate.report + [fill(L_GATE_EXIT, n=gate_exit)],
        "facts": gate.facts,
        "logs": gate.logs,
        "decided_by": [name for name in (stop.decided_by if stop else ()) if name in gate.logs],
        "conflicts": list(stop.conflicts) if stop else [],
        "on_update": [{"key": key.name, "text": key.on_update}
                      for key in (stop.on_update if stop else ())],
        "suite_head": gate.suite_head,
        "gate_exit": gate_exit,
        "on_update_kind": stop.on_update_kind if stop else None,
    })
    if verdict == "pass":
        gate.drop_selection()
    print("gate: {} ({})".format(verdict, reason), flush=True)
    return EXIT_PASS if verdict == "pass" else EXIT_VERDICT


def check_commands(options: argparse.Namespace) -> int:
    """Check the config of the default branch.

    Validates:  arguments (exit 2), then load_config
    Fails with: ConfigError (exit 3), GateError (exit 4)
    Invariants: does not fetch and writes nothing
    """
    detected = _detected(options.command)
    load_config(base_ref(options.default), detected)
    return EXIT_PASS


def _build_parser() -> argparse.ArgumentParser:
    """argparse with the subcommands of spec 3.2.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure; no option abbreviation
    """
    parser = argparse.ArgumentParser(prog="agentic_gate.py", allow_abbrev=False,
                                     description="Run step 2 of the agentic-backlog quality gate.")
    sub = parser.add_subparsers(dest="action", metavar="{run,check-commands,self-test}")
    sub.required = True
    running = sub.add_parser("run", allow_abbrev=False, help="run gate step 2")
    checking = sub.add_parser("check-commands", allow_abbrev=False,
                              help="check the config of the default branch")
    sub.add_parser("self-test", allow_abbrev=False, help="run the fixtures")
    for target in (running, checking):
        target.add_argument("--default", required=True, help="the default branch")
        target.add_argument("--command", action="append", default=[],
                            help="detected command, build|lint|test=<cmd> (repeatable)")
    running.add_argument("--item", required=True, help="item id")
    running.add_argument("--report", required=True, help="the item's report")
    running.add_argument("--out", required=True, help="where to write the verdict file")
    running.add_argument("--artifact", action="append", default=[],
                         help="spec, plan, map or card: file or folder (repeatable)")
    running.add_argument("--suite-head", default="", help="commit of the last passing test run")
    running.add_argument("--declared-key", action="append", default=[],
                         help="conflict key the item declares (repeatable)")
    return parser


def _remove_old_verdict(argv: Sequence[str]) -> None:
    """Delete the file at --out of a `run` call before anything else, bad arguments included.

    Validates:  none — any argument list
    Fails with: OSError when the file cannot be removed
    Invariants: removes only the --out paths
    """
    if list(argv[:1]) != ["run"]:
        return
    for index, arg in enumerate(argv):
        path = (argv[index + 1] if arg == "--out" and index + 1 < len(argv)
                else arg[len("--out="):] if arg.startswith("--out=") else "")
        if path and (os.path.isfile(path) or os.path.islink(path)):
            os.remove(path)


def main(argv: Optional[List[str]] = None) -> int:
    """Entry point.

    Validates:  argv -> argparse (a usage error -> SystemExit(2), stderr)
    Fails with: UsageError -> 2; ConfigError -> its line on stdout, 3; anything else -> one
                stderr line, 4
    Invariants: after an exit other than 0 and 1 there is no file at --out
    """
    arguments = sys.argv[1:] if argv is None else argv
    try:
        _remove_old_verdict(arguments)
        options = _build_parser().parse_args(arguments)
        if options.action == "self-test":
            return self_test()
        return run(options) if options.action == "run" else check_commands(options)
    except UsageError as error:
        print("usage error: {}".format(error), file=sys.stderr)
        return EXIT_USAGE
    except ConfigError as error:
        print(one_line(str(error)))
        return EXIT_CONFIG
    except (Exception, KeyboardInterrupt) as error:  # an internal error is never a pass
        with contextlib.suppress(OSError):  # the exit status already says that nothing passed
            _remove_old_verdict(arguments)
        print("gate error: {}: {}".format(type(error).__name__, one_line(str(error))),
              file=sys.stderr)
        return EXIT_ERROR


# ---------------------------------------------------------------- self-test harness


_ITEM = "U1"
_REPORT = STATE_DIR + "/reports/U1.md"
_OUT = GATE_DIR + "/U1-verdict.json"
_RUN_TIMEOUT_S = 120
_KEYS_VERDICT = ("version", "verdict", "head", "base", "reason", "report", "facts", "logs",
                 "decided_by", "conflicts", "on_update", "suite_head", "gate_exit",
                 "on_update_kind")
_PATTERN = "(?P<passed>[0-9]+) passed, (?P<failed>[0-9]+) failed"


def _eq(actual: object, expected: object, label: str = "value") -> None:
    """Fail the case when two values differ.

    Validates:  none — internal
    Fails with: AssertionError
    Invariants: pure
    """
    if actual != expected:
        raise AssertionError("{}: {!r}, expected {!r}".format(label, actual, expected))


def _has(needle: object, haystack: object, label: str = "value") -> None:
    """Fail the case when `needle` is not in `haystack`.

    Validates:  none — internal
    Fails with: AssertionError
    Invariants: pure
    """
    if needle not in haystack:  # type: ignore[operator]
        raise AssertionError("{}: {!r} not in {!r}".format(label, needle, haystack))


def _raises(action: Callable[[], object], start: str) -> None:
    """Fail the case unless `action` raises a ConfigError whose line starts with `start`.

    Validates:  none — internal
    Fails with: AssertionError
    Invariants: pure apart from `action`
    """
    try:
        value = action()
    except ConfigError as error:
        _eq(str(error)[:len(start)], start, "error")
        return
    raise AssertionError("no ConfigError ({}), got {!r}".format(start, value))


def _yaml(commands: Optional[Dict[str, str]] = None, extra: str = "") -> str:
    """A fixture config: string commands, then raw top-level text.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    text = ""
    if commands:
        text = "commands:\n" + "".join(
            "  {}: {}\n".format(key, value if key in ("allow_narrowing", "reuse_suite")
                                else json.dumps(value, ensure_ascii=False))
            for key, value in commands.items())
    return text + extra


class _Box:
    """One fixture repository on a `unit` branch, isolated from the user's git config."""

    def __init__(self, tmp: str, config: Optional[str] = None,
                 files: Optional[Dict[str, str]] = None, remote: bool = False) -> None:
        """Commit the base on main (config and files), then switch to the branch `unit`.

        Validates:  none — internal
        Fails with: AssertionError, OSError
        Invariants: writes only inside `tmp`
        """
        self.tmp = tmp
        self.repo = os.path.join(tmp, "repo")
        os.makedirs(self.repo)
        self.env = {"PATH": os.environ.get("PATH", os.defpath), "HOME": tmp,
                    "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
        self.script = os.path.realpath(__file__)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        base = {"README.md": "Fixture.\n", **(files or {})}
        if config is not None:
            base[CONFIG_FILE] = config
        self.commit(base, "base")
        self.remote = remote
        if remote:
            origin = os.path.join(tmp, "origin.git")
            self.git("init", "-q", "--bare", "-b", "main", origin)
            self.git("remote", "add", "origin", origin)
            self.git("push", "-q", "origin", "main")
        self.git("switch", "-q", "-c", "unit")
        self.write(_REPORT, "")

    def git(self, *args: str) -> str:
        """Run one git command in the fixture and return its stdout, stripped.

        Validates:  none — internal
        Fails with: AssertionError on a non-zero exit
        Invariants: the isolated environment
        """
        done = subprocess.run(["git", *args], cwd=self.repo, env=self.env, capture_output=True,
                              stdin=subprocess.DEVNULL, timeout=_RUN_TIMEOUT_S)
        if done.returncode != 0:
            raise AssertionError("git {}: {}".format(" ".join(args), done.stderr.decode()[:200]))
        return done.stdout.decode("utf-8", errors="replace").strip()

    def path(self, rel: str) -> str:
        """The absolute path of a fixture file.

        Validates:  none — internal
        Fails with: never fails
        Invariants: pure
        """
        return os.path.join(self.repo, rel)

    def write(self, rel: str, text: str) -> None:
        """Write one file of the working tree.

        Validates:  none — internal
        Fails with: OSError
        Invariants: writes only inside the fixture
        """
        os.makedirs(os.path.dirname(self.path(rel)), exist_ok=True)
        with open(self.path(rel), "w", encoding="utf-8") as handle:
            handle.write(text)

    def read(self, rel: str) -> str:
        """Read one file of the fixture.

        Validates:  none — internal
        Fails with: OSError
        Invariants: read-only
        """
        with open(self.path(rel), encoding="utf-8", errors="replace") as handle:
            return handle.read()

    def commit(self, files: Dict[str, str], message: str = "change",
               delete: Sequence[str] = ()) -> str:
        """Write and delete files, commit everything and return the commit id.

        Validates:  none — internal
        Fails with: AssertionError, OSError
        Invariants: one commit
        """
        for rel, text in files.items():
            self.write(rel, text)
        for rel in delete:
            os.remove(self.path(rel))
        self.git("add", "-A", "--", ".", ":(exclude)" + STATE_DIR)
        self.git("commit", "-q", "--allow-empty", "-m", message)
        return self.git("rev-parse", "HEAD")

    def on_main(self, files: Dict[str, str]) -> str:
        """Commit on main (and push when there is a remote), then return to `unit`.

        Validates:  none — internal
        Fails with: AssertionError, OSError
        Invariants: the branch `unit` is unchanged
        """
        self.git("switch", "-q", "main")
        commit = self.commit(files, "main moves")
        if self.remote:
            self.git("push", "-q", "origin", "main")
        self.git("switch", "-q", "unit")
        return commit

    def call(self, *args: str) -> Tuple[int, str, str]:
        """Run the script with `args` in the fixture: (exit status, stdout, stderr).

        Validates:  none — internal
        Fails with: subprocess.TimeoutExpired
        Invariants: the isolated environment
        """
        done = subprocess.run([sys.executable, "-I", "-B", self.script, *args], cwd=self.repo,
                              env=self.env, capture_output=True, stdin=subprocess.DEVNULL,
                              timeout=_RUN_TIMEOUT_S)
        return done.returncode, done.stdout.decode(), done.stderr.decode()

    def arguments(self) -> List[str]:
        """The fixed arguments of a `run` call.

        Validates:  none — internal
        Fails with: never fails
        Invariants: pure
        """
        return ["run", "--default", "main", "--item", _ITEM, "--report", _REPORT, "--out", _OUT]

    def check(self, *args: str) -> Tuple[int, str, str]:
        """Run `check-commands`.

        Validates:  none — internal
        Fails with: subprocess.TimeoutExpired
        Invariants: as call
        """
        return self.call("check-commands", "--default", "main", *args)

    def gate(self, *args: str, code: Optional[int] = None) -> Dict[str, object]:
        """Run `run` and return the verdict file, which must exist.

        Validates:  code -> the expected exit status, default by the verdict
        Fails with: AssertionError
        Invariants: the exit status agrees with the verdict
        """
        status, out, error = self.call(*self.arguments(), *args)
        if not os.path.isfile(self.path(_OUT)):
            raise AssertionError("no verdict: exit {} {} {}".format(status, out, error))
        verdict = json.loads(self.read(_OUT))
        expected = (0 if verdict["verdict"] == "pass" else 1) if code is None else code
        _eq(status, expected, "exit")
        return verdict

    def record(self) -> List[Dict[str, object]]:
        """The lines of the command record.

        Validates:  none — internal
        Fails with: ValueError
        Invariants: read-only; no file gives no line
        """
        rel = "{}/{}-commands.jsonl".format(GATE_DIR, _ITEM)
        if not os.path.exists(self.path(rel)):
            return []
        return [json.loads(line) for line in self.read(rel).splitlines()]

    def ran(self) -> List[str]:
        """The names of the commands that ran.

        Validates:  none — internal
        Fails with: ValueError
        Invariants: read-only
        """
        return [str(line["name"]) for line in self.record()]

    def stub(self, helper: str, source: str) -> None:
        """Use a copy of the script whose `helper` is `source`.

        Validates:  none — internal
        Fails with: OSError
        Invariants: writes only inside the fixture's folder, outside the repository
        """
        folder = os.path.join(self.tmp, "plugin")
        here = os.path.dirname(os.path.realpath(__file__))
        os.makedirs(folder, exist_ok=True)
        for name in ("agentic_gate.py", "agentic_gate_summary.py", "agentic_test_summary.py",
                     "agentic_affected_cases.py"):
            shutil.copyfile(os.path.join(here, name), os.path.join(folder, name))
        with open(os.path.join(folder, helper), "w", encoding="utf-8") as handle:
            handle.write(source)
        self.script = os.path.join(folder, "agentic_gate.py")

    def shim(self, fail_on: str = "") -> str:
        """Put a `git` in front of PATH that logs its arguments and fails on `fail_on`.

        Validates:  none — internal
        Fails with: OSError
        Invariants: writes only inside the fixture's folder; returns the log path
        """
        folder = os.path.join(self.tmp, "shim")
        log = os.path.join(self.tmp, "git.log")
        real = shutil.which("git", path=self.env["PATH"])
        os.makedirs(folder, exist_ok=True)
        refuse = ('case "$*" in *{}*) exit 128;; esac\n'.format("'{}'".format(fail_on))
                  if fail_on else "")
        with open(os.path.join(folder, "git"), "w", encoding="utf-8") as handle:
            handle.write("#!/bin/sh\nprintf '%s\\n' \"$*\" >> '{}'\n{}exec '{}' \"$@\"\n".format(
                log, refuse, real))
        os.chmod(os.path.join(folder, "git"), 0o755)
        self.env["PATH"] = folder + os.pathsep + self.env["PATH"]
        return log

    def holder(self, name: str) -> "subprocess.Popen[bytes]":
        """Hold one lock with flock(1) until release() is called.

        Validates:  none — internal
        Fails with: AssertionError, OSError
        Invariants: returns only when the lock is held
        """
        folder = self.path(".git/agentic-backlog/locks")
        os.makedirs(folder, exist_ok=True)
        process = subprocess.Popen(
            ["flock", os.path.join(folder, name), "sh", "-c", "echo held; sleep 90"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, start_new_session=True)
        assert process.stdout is not None
        _eq(process.stdout.readline(), b"held\n", "lock holder")
        return process


def _release(process: "subprocess.Popen[bytes]") -> None:
    """Kill a process group that the harness started.

    Validates:  none — internal; the process leads its group
    Fails with: never fails
    Invariants: the group is gone or was already
    """
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except OSError:
        pass  # it has already ended
    process.wait()
    if process.stdout is not None:
        process.stdout.close()


def _is_free(path: str) -> bool:
    """Whether a lock file can be locked now.

    Validates:  path -> an existing file
    Fails with: OSError
    Invariants: releases what it takes
    """
    with open(path, "rb") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return False
        fcntl.flock(handle, fcntl.LOCK_UN)
    return True


def _new(tmp: str) -> str:
    """A fresh folder inside a case's folder, for one more fixture.

    Validates:  none — internal
    Fails with: OSError
    Invariants: writes only inside `tmp`
    """
    return tempfile.mkdtemp(dir=tmp)


def _green(tmp: str, config: Dict[str, str], extra: str = "",
           files: Optional[Dict[str, str]] = None, remote: bool = False) -> _Box:
    """A fixture whose unit branch holds one harmless commit.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Box(_new(tmp), _yaml(config, extra), files, remote)
    box.commit({"src/a.txt": "unit\n"})
    return box


_OK = 'echo "1 passed"'


# ---------------------------------------------------------------- cases: config


def _case_config_syntax(tmp: str) -> None:
    """Every accepted form of spec 3.4, under an ignored key too, and every rejected form.

    Validates:  none — internal
    Fails with: AssertionError
    Invariants: pure
    """
    text = ("\ufeff# comment\nversion: 1\nignored:\n  a:\n    - b: 1\n      c: [x, \"y\", 'z''w', 3]\n"
            "    - - n\n    -\n      d: {}\n  e: |\n    one\n    two\n  f: >-\n    three\n    four\n"
            "  g: \"q\\\"\\\\\\n\\t\"  # tail\n  h: ~\n  i: null\n  j:\n  k: true\n  l: -12\n"
            "  m: a b # c\n  'quoted key': x#y\nsame:\n- 1\n- |+\n  keep\n\nlast: false\n")
    _eq(parse_yaml(text), {
        "version": 1,
        "ignored": {"a": [{"b": 1, "c": ["x", "y", "z'w", 3]}, ["n"], {"d": {}}],
                    "e": "one\ntwo\n", "f": "three four", "g": 'q"\\\n\t', "h": None, "i": None,
                    "j": None, "k": True, "l": -12, "m": "a b", "quoted key": "x#y"},
        "same": [1, "keep\n\n"], "last": False}, "parsed")
    _eq(parse_yaml(""), {}, "empty")
    rejected = ("a: &x 1", "a: *x", "a: !t 1", "a: {b: 1}", "a: [[1]]", "a: [1,", "a: [1] x",
                "a: \"x", "a: \"\\q\"", "a: 'x' y", "a: b: c", "a: 1\n  b: 2", "a:\n\tb: 1",
                "---\na: 1", "- a", "just text", "a: 1\na: 2", "? a\n: b", "a: @x", "a: `x`",
                "a: |x\n  y", "a: - b", "a:\n  b: 1\n c: 2", "%YAML 1.2\na: 1",
                "a: one\n  two")
    for text in rejected:
        _raises(lambda value=text: parse_yaml(value),
                "config: cannot read agentic-backlog.yaml (line ")
    for text, value in (
            ("a: 1\r\nb: |\r\n  x\r\n", {"a": 1, "b": "x\n"}),
            ("a: # c\n  b: 1", {"a": {"b": 1}}),
            ("a:\n- # c\n  b: 1", {"a": [{"b": 1}]}),
            ("a:\n-\n- x", {"a": [None, "x"]}),
            ("a:\n  b:\nc: 1", {"a": {"b": None}, "c": 1}),
            ("- k:\n".join(("a:\n", "- 2")), {"a": [{"k": None}, 2]}),
            ("a:\n  b:\n- x", None),
            ("a: |2\n    x\nb: 1", {"a": "  x\n", "b": 1}),
            ("a: |-2\n    x", {"a": "  x"}),
            ("a: >2+\n    x\n\n", {"a": "  x\n\n\n"}),
            ("a: |\n  x\n\n  y\n\n\nb: 1", {"a": "x\n\ny\n", "b": 1}),
            ("a: >\n\n  one\n\n  two\n    more\n  three\n", {"a": "\none\ntwo\n  more\nthree\n"}),
            ("a: |\nb: 1", {"a": "", "b": 1}),
            ("a: |\n  x\n    \n  y", {"a": "x\n  \ny\n"}),
            ('a: "\'\'"', {"a": "''"}),
            ("a: 'x\\y'", {"a": "x\\y"})):
        if value is None:
            _raises(lambda given=text: parse_yaml(given), "config: cannot read ")
        else:
            _eq(parse_yaml(text), value, repr(text))
    for text in ("a: 1\n: 1", "a: 1\n&k: 1", "a: 1\n!t: 1", "a: 1\nk # c: 1", "a: 1\n-: 1",
                 "a: 1\n- x: 1", "a: 1\n[k]: 1", "a: [&x]", "a: [*x]", "a: [#x]"):
        _raises(lambda value=text: parse_yaml(value), "config: cannot read ")


def _case_config_values(tmp: str) -> None:
    """Defaults and every row of the key table.

    Validates:  none — internal
    Fails with: AssertionError
    Invariants: pure
    """
    config = build_config({}, {})
    _eq(config, GateConfig(None, None, None, False, False, None, None, False, None, (), True, (),
                           DEFAULT_WAIT_S, False, ()), "defaults")
    _eq(build_config({"commands": None, "locks": None, "pre_gate": None, "conflict_keys": None},
                     {}), config, "keys without a value")
    full = build_config(parse_yaml(
        "commands:\n  build: b\n  lint: l\n  test: t\n  preflight: p\n  allow_narrowing: true\n"
        "  reuse_suite: true\npre_gate: [x]\nlocks:\n  gate: false\n  wait_s: 0\n  commands:\n"
        "    - match: \"cargo \"\n      lock: cargo\nunknown: 1\n"), {})
    _eq((full.build, full.lint, full.test, full.preflight, full.allow_narrowing,
         full.reuse_suite, full.pre_gate, full.gate_lock, full.wait_s, full.command_locks),
        ("b", "l", "t", "p", True, True, ("x",), False, 0, (("cargo ", "cargo"),)), "values")
    for off in ("yes", '"true"', "1", "false"):
        config = build_config(parse_yaml(
            "commands:\n  allow_narrowing: {0}\n  reuse_suite: {0}\n".format(off)), {})
        _eq((config.allow_narrowing, config.reuse_suite), (False, False), off)
    for on in ("yes", '"false"', "0", "true"):
        _eq(build_config(parse_yaml("locks:\n  gate: {}\n".format(on)), {}).gate_lock, True, on)
    wrong = [("commands: 1", "commands"), ("locks: [a]", "locks"),
             ("pre_gate: x", "pre_gate"), ("pre_gate: [1]", "pre_gate"),
             ('pre_gate: [""]', "pre_gate"), ("locks:\n  commands: x", "locks.commands"),
             ("locks:\n  commands: [x]", "locks.commands"),
             ('locks:\n  commands:\n    - lock: a', "locks.commands"),
             ('locks:\n  commands:\n    - match: a\n      lock: a/b', "locks.commands"),
             ('locks:\n  commands:\n    - match: a\n      lock: ..', "locks.commands"),
             ("locks:\n  wait_s: -1", "locks.wait_s"), ('locks:\n  wait_s: "5"', "locks.wait_s"),
             ("locks:\n  wait_s: true", "locks.wait_s")]
    for key in ("build", "lint", "test", "preflight"):
        wrong += [("commands:\n  {}: {}".format(key, value), "commands." + key)
                  for value in ('""', "1", "true", "[a]")]
    for text, key in wrong:
        _raises(lambda value=text: build_config(parse_yaml(value), {}),
                "config: invalid {} (".format(key))


def _case_config_queue(tmp: str) -> None:
    """P-2: one fixture for each rule of the reference's Config section.

    Validates:  none — internal
    Fails with: AssertionError
    Invariants: pure
    """
    key = "merge_queue: {}\nconflict_keys:\n  "
    for value in ("", " true", " [a]", "\n  a: 1", " 0"):
        _raises(lambda text="merge_queue:" + value: build_config(parse_yaml(text), {}),
                "config: invalid merge_queue (expected {})")
    bad = [("merge_queue: {}\nconflict_keys: [a]", "not a mapping"),
           (key + "A_b:\n    paths: [a]\n    on_update: x", "A_b"),
           (key + "a: 1", "a"), (key + "a:\n    paths: [a]", "a"),
           (key + "a:\n    paths: [a]\n    on_update: x\n    more: 1", "a"),
           (key + "a:\n    paths: []\n    on_update: x", "a"),
           (key + "a:\n    paths: a\n    on_update: x", "a"),
           (key + "a:\n    paths: [1]\n    on_update: x", "a"),
           (key + 'a:\n    paths: [""]\n    on_update: x', "a"),
           (key + "a:\n    paths: [/a]\n    on_update: x", "a"),
           (key + 'a:\n    paths: [":(top)a"]\n    on_update: x', "a"),
           (key + "a:\n    paths: [a/../b]\n    on_update: x", "a"),
           (key + 'a:\n    paths: [a]\n    on_update: ""', "a")]
    for text, name in bad:
        _raises(lambda value=text: build_config(parse_yaml(value), {}),
                "config: invalid conflict_keys ({}: ".format(name))
    config = build_config(parse_yaml(key + "b-1:\n    paths: [\"p/**\"]\n    on_update: x\n"
                                     "  a:\n    paths: [q]\n    on_update: y\n"), {})
    _eq((config.merge_queue, [entry.name for entry in config.conflict_keys]),
        (True, ["b-1", "a"]), "keys")
    _eq(build_config({"conflict_keys": "junk"}, {}).conflict_keys, (), "queue off")
    _eq(build_config({"merge_queue": {}}, {}).conflict_keys, (), "no conflict_keys")


def _case_config_source(tmp: str) -> None:
    """Only the config of origin/<default> is read; no file is all defaults.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    masked = _yaml({"test": "make x || true"})
    box = _Box(_new(tmp), _yaml({"test": "make x"}), remote=True)
    box.commit({CONFIG_FILE: masked})
    box.write(CONFIG_FILE, masked)
    _eq(box.check(), (0, "", ""), "branch and working tree are not read")
    box.git("switch", "-q", "-f", "main")
    box.commit({CONFIG_FILE: masked})
    _eq(box.check()[0], 0, "the local default branch is not read with a remote")
    box.git("push", "-q", "origin", "main")
    _eq(box.check()[:2], (3, "config: masked or narrowed gate command make x || true\n"), "origin")
    _eq(_Box(_new(tmp)).check(), (0, "", ""), "no file")


def _case_config_test_summary(tmp: str) -> None:
    """A valid pattern, an invalid one, and a helper that fails.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Box(_new(tmp), "commands:\n  test_summary: '{}'\n".format(_PATTERN))
    _eq(box.check(), (0, "", ""), "valid")
    bad = _Box(_new(tmp), "commands:\n  test_summary: '(?P<passed>x)'\n")
    _eq(bad.check()[:2],
        (3, "config: invalid commands.test_summary (missing group failed)\n"), "invalid")
    box.stub("agentic_test_summary.py", "import sys\nsys.exit(2)\n")
    _eq(box.check()[:2],
        (3, "config: commands.test_summary could not be validated (exit 2)\n"), "helper fails")


def _case_config_affected(tmp: str) -> None:
    """An invalid commands.affected_cases is accepted; a masked command in it is exit 3; only the
    literal true turns since_last_pass on, and no value of it makes the block unusable.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    for value in ("x", "[a]", "\n    command: 1", "\n    cases_dir: [a]", "\n    tag: true",
                  "\n    no_case_paths: a", "\n    command: \"run\""):
        config = build_config(parse_yaml("commands:\n  affected_cases: {}\n".format(value)), {})
        _eq(config.affected_cases is None, False, value)
    _eq(build_config(parse_yaml("commands:\n  affected_cases:\n    cases_dir: 5\n"), {})
        .affected_cases.usable, False, "wrong type")  # type: ignore[union-attr]
    box = _Box(_new(tmp), "commands:\n  affected_cases:\n    command: \"e {case} || true\"\n")
    _eq(box.check()[:2], (3, "config: masked or narrowed gate command e {case} || true\n"),
        "masked")
    for value in ("cases_dir: 5", "tag: true", "command: 1", "no_case_paths: a", "full_paths: a",
                  "no_case_paths: [1]", "full_paths: [a, 1]"):
        config = build_config(parse_yaml("commands:\n  affected_cases:\n    " + value), {})
        _eq(config.affected_cases.usable, False, value)  # type: ignore[union-attr]
    for value, on in (("true", True), ("yes", False), ('"true"', False), ("1", False),
                      (None, False)):
        text = "commands:\n  affected_cases:\n    command: \"echo {case}\"\n"
        if value is not None:
            text += "    since_last_pass: {}\n".format(value)
        affected = build_config(parse_yaml(text), {}).affected_cases
        assert affected is not None
        _eq((affected.since_last_pass, affected.usable), (on, True), str(value))


def _case_f09_masked(tmp: str) -> None:
    """F-9: each mask, in each kind of command; a pipe and && are accepted.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    masks = ("a || true", "a ||true", "a || :", "a || exit 0", "a ; true", "a;true", "a; exit 0",
             "a &", "a\ntrue", "a || true && b", 'sh -c "a || true"')
    for command in masks:
        _eq(find_mask(command) is not None, True, command)
    for command in ("a | b", "a && b", "a 2>&1", "a || trueish", "a ; true_x", "a || exit 1",
                    "a & b", "a &&\nb", "a\n", "a || :x"):
        _eq(find_mask(command), None, command)
    refused = "config: masked or narrowed gate command "
    for kind in ("commands:\n  build: {}", "commands:\n  lint: {}", "commands:\n  test: {}",
                 "commands:\n  preflight: {}", "pre_gate:\n  - {}",
                 "commands:\n  affected_cases:\n    command: {}"):
        _raises(lambda text=kind.format('"x || true"'): build_config(parse_yaml(text), {}), refused)
    _raises(lambda: build_config({}, {"build": "x; true"}), refused)
    box = _Box(_new(tmp), _yaml({"build": "make || true"}))
    box.write(_OUT, "old")
    status, out, _ = box.call(*box.arguments())
    _eq((status, out), (3, refused + "make || true\n"), "run")
    _eq(os.path.exists(box.path(_OUT)), False, "verdict")


def _case_config_one_line(tmp: str) -> None:
    """A refused command of several lines is still one `config:` line.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Box(_new(tmp), "commands:\n  test: |\n    make a\n    make b || true\n")
    _eq(box.check()[:2],
        (3, "config: masked or narrowed gate command make a; make b || true\n"), "stdout")


def _case_f09_narrowed(tmp: str) -> None:
    """F-9: each token, a test file, near misses, allow_narrowing.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    narrowed = ["r {} x".format(flag) for flag in (          # the reference's list, not NARROW_FLAGS
        "--passWithNoTests", "-k", "-t", "--testNamePattern", "--grep", "-run", "--lf",
        "--last-failed", "--onlyChanged", "--only-changed", "--findRelatedTests")]
    narrowed += ["pytest tests/test_a.py::test_x", "pytest test_a.py::test_x[1]"]
    narrowed += ["r --grep=x", "go test -run TestA ./...", "r a_test.go", "r x/test_a.py",
                 "r a_test.py", "r a.test.ts", "r a.spec.js", "r ATest.java", "r ATests.cs",
                 "a && b -k x"]
    for command in narrowed:
        _eq(find_narrowing(command) is not None, True, command)
    for command in ("r tests/", "r .", "r -kv", "r --keep-temp --tag smoke --threshold 1",
                    "r 'src/**/*.test.ts'", "./run_test.py", "r --config=jest.spec.js",
                    "r testing.py", "go test ./..."):
        _eq(find_narrowing(command), None, command)
    refused = "config: masked or narrowed gate command "
    _raises(lambda: build_config({"commands": {"test": "r -k x"}}, {}), refused)
    build_config({"commands": {"build": "r -t x", "preflight": "r -k x"}}, {})
    box = _green(tmp, {"test": _OK + " -k", "allow_narrowing": "true"})
    _eq(box.check(), (0, "", ""), "allowed")
    _has("config: narrowed test command allowed: " + _OK + " -k", box.gate()["report"], "warning")
    for commands in ({"test": _OK, "allow_narrowing": "true"}, {"build": "echo b", "allow_narrowing": "true"},
                     {"test": _OK}):
        box = _green(tmp, commands)
        _eq(_starting(box.gate(), "config: "), [], "no warning")


def _case_f19_bad_syntax(tmp: str) -> None:
    """F-19: unreadable config syntax is exit 3 with one line and no verdict.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Box(_new(tmp), "commands:\n  test: {a: 1}\n")
    line = "config: cannot read agentic-backlog.yaml (line 2: flow mappings are not supported)\n"
    _eq(box.check()[:2], (3, line), "check-commands")
    _eq(box.call(*box.arguments())[:2], (3, line), "run")
    _eq(os.path.exists(box.path(_OUT)), False, "verdict")


def _case_command_option(tmp: str) -> None:
    """Detected commands are checked and used, and refused when the config sets the key.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _green(tmp, {"lint": "echo lint"})
    verdict = box.gate("--command", "build=echo built", "--command", "test=" + _OK)
    _eq((verdict["verdict"], box.ran()), ("pass", ["build", "lint", "test"]), "used")
    _eq(box.check("--command", "test=x || true")[:2],
        (3, "config: masked or narrowed gate command x || true\n"), "masked")
    _eq(box.check("--command", "test=r -k a")[0], 3, "narrowed")
    for bad in (["lint=x"], ["test="], ["deploy=x"], ["test"], ["test=a", "test=b"]):
        arguments = [part for value in bad for part in ("--command", value)]
        _eq(box.check(*arguments)[0], 2, " ".join(bad))
        box.write(_OUT, "old")
        _eq((box.call(*box.arguments(), *arguments)[0], os.path.exists(box.path(_OUT))),
            (2, False), "run " + " ".join(bad))
    _eq(box.call("check-commands", "--default", "nope")[0], 2, "unknown branch")
    box.write(_OUT, "old")
    _eq((box.call(*box.arguments(), "--bogus")[0], os.path.exists(box.path(_OUT))), (2, False),
        "unknown option")


# ---------------------------------------------------------------- cases: catch-up


_QUEUE = ("merge_queue: {}\nconflict_keys:\n  proto:\n    paths: [\"proto/**\"]\n"
          "    on_update: \"Bump.\"\n  docs:\n    paths: [\"docs/**\"]\n    on_update: \"Renumber.\"\n")


def _behind(tmp: str, extra: str = _QUEUE, mine: str = "proto/u.txt", remote: bool = False) -> _Box:
    """A unit that changed `mine` while the default branch moved.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Box(_new(tmp), _yaml({"test": _OK}, extra), {"proto/p.txt": "1\n"}, remote)
    box.commit({mine: "unit\n"})
    box.on_main({"m.txt": "main\n"})
    return box


def _case_catch_up_clean(tmp: str) -> None:
    """Behind without a held key: merged and committed; up to date: no merge.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _behind(tmp, "", remote=True)
    before = box.git("rev-parse", "HEAD")
    verdict = box.gate()
    _eq(verdict["verdict"], "pass", "verdict")
    _eq(box.git("rev-parse", "HEAD^1"), before, "merge commit")
    _eq(box.git("rev-parse", "HEAD^2"), box.git("rev-parse", "origin/main"), "merged base")
    _eq(verdict["head"], box.git("rev-parse", "HEAD"), "head")
    head = box.git("rev-parse", "HEAD")
    box.gate()
    _eq(box.git("rev-parse", "HEAD"), head, "no second merge")


def _case_f13_conflict(tmp: str) -> None:
    """F-13: the conflict is reported and the merge is left in progress.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Box(_new(tmp), _yaml({"test": _OK}), {"c.txt": "base\n"})
    box.commit({"c.txt": "unit\n"})
    box.on_main({"c.txt": "main\n"})
    verdict = box.gate()
    _eq((verdict["verdict"], verdict["conflicts"], verdict["on_update"],
         verdict["on_update_kind"], verdict["gate_exit"], box.ran()),
        ("merge_conflict", ["c.txt"], [], None, 1, []), "verdict")
    box.git("rev-parse", "--verify", "MERGE_HEAD")


def _case_f14_key_clean(tmp: str) -> None:
    """F-14: a held key and a clean merge give on_update and no commit; by path and declared.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    for mine, extra, keys in (("proto/u.txt", (), ["proto"]),
                              ("src/u.txt", ("--declared-key", "docs", "--declared-key", "no"),
                               ["docs"])):
        box = _behind(tmp, mine=mine)
        head = box.git("rev-parse", "HEAD")
        verdict = box.gate(*extra)
        _eq((verdict["verdict"], verdict["on_update_kind"],
             [entry["key"] for entry in verdict["on_update"]]),  # type: ignore[union-attr]
            ("on_update", "merge", keys), mine)
        _eq(box.git("rev-parse", "HEAD"), head, "nothing committed")
        box.git("rev-parse", "--verify", "MERGE_HEAD")
        _eq(box.ran(), [], "no command")


def _case_f14_key_conflict(tmp: str) -> None:
    """F-14: a held key and a conflict give merge_conflict with on_update.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Box(_new(tmp), _yaml({"test": _OK}, _QUEUE), {"proto/p.txt": "1\n"})
    box.commit({"proto/p.txt": "2\n"})
    box.on_main({"proto/p.txt": "3\n"})
    verdict = box.gate()
    _eq((verdict["verdict"], verdict["conflicts"], verdict["on_update"],
         verdict["on_update_kind"]),
        ("merge_conflict", ["proto/p.txt"], [{"key": "proto", "text": "Bump."}], "merge"),
        "verdict")


def _case_f14_merged_up(tmp: str) -> None:
    """F-14: merged up elsewhere; the applied line present, for another base, for fewer keys.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _behind(tmp)
    box.commit({"docs/d.md": "unit\n"})
    box.git("merge", "-q", "--no-edit", "main")
    base = box.git("rev-parse", "main")
    head = box.git("rev-parse", "HEAD")
    verdict = box.gate()
    _eq((verdict["verdict"], verdict["on_update_kind"],
         [entry["key"] for entry in verdict["on_update"]]),  # type: ignore[union-attr]
        ("on_update", "merged_up", ["proto", "docs"]), "no line")
    _eq(box.git("rev-parse", "HEAD"), head, "no merge")
    for label, line, expected in (
            ("another base", "on_update applied: proto, docs (U1) at " + "0" * 40, "on_update"),
            ("fewer keys", "on_update applied: proto (U1) at " + base, "on_update"),
            ("indented", "  on_update applied: proto, docs (U1) at " + base, "on_update"),
            ("other words", "on_update skipped: proto, docs (U1) at " + base, "on_update"),
            ("present", "on_update applied: proto, docs (U1) at " + base, "pass")):
        box.write(_REPORT, line + "\n")
        _eq(box.gate()["verdict"], expected, label)
    _eq(_behind(tmp).gate()["verdict"], "on_update", "behind")
    plain = _Box(_new(tmp), _yaml({"test": _OK}, _QUEUE))
    plain.commit({"proto/u.txt": "unit\n"})
    _eq(plain.gate()["verdict"], "pass", "up to date without a merge commit")
    other = _behind(tmp, mine="src/u.txt")
    other.git("merge", "-q", "--no-edit", "main")
    os.remove(other.path(_REPORT))
    _eq(other.gate()["verdict"], "pass", "merged up without a held key needs no report")


def _case_f15_keys_unreadable(tmp: str) -> None:
    """F-15: held keys that git cannot read are infra, with an untouched tree.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _behind(tmp)
    head = box.git("rev-parse", "HEAD")
    box.shim(":(glob)")
    verdict = box.gate()
    _eq((verdict["verdict"], box.ran(), box.git("rev-parse", "HEAD")), ("infra", [], head), "infra")
    _eq(os.path.exists(box.path(".git/MERGE_HEAD")), False, "no merge")


def _refused_tree(box: _Box, reason: str) -> None:
    """The run ends with the dirty-tree verdict `reason` (exit 1) and no command ran.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside the fixture
    """
    verdict = box.gate()
    _eq((verdict["verdict"], verdict["reason"], verdict["decided_by"], verdict["gate_exit"],
         box.ran()), ("code_failure", "the tree is not clean: " + reason, [], 1, []), reason)


def _case_f19_dirty_tree(tmp: str) -> None:
    """F-19: a dirty tree is code_failure with its entries; a merge in progress is exit 4. A bad
    config (exit 3) and a failed fetch (exit 4) end the run before the tree check.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _green(tmp, {"test": _OK})
    box.write(STATE_DIR + "/state.json", "{}")
    _eq(box.gate()["verdict"], "pass", STATE_DIR + " is not dirty")
    for setting in ("normal", "no"):
        for rel, entry in (("new.txt", "?? new.txt"), ("README.md", " M README.md")):
            box = _green(tmp, {"test": _OK})
            box.git("config", "status.showUntrackedFiles", setting)
            box.write(rel, "dirty\n")
            _refused_tree(box, entry)
    for rel, entry in (("__pycache__/notes.txt", "?? __pycache__/"),        # EC-2
                       ("a.pyc", "?? a.pyc")):                             # EC-4
        box = _green(tmp, {"test": _OK})
        box.write(rel, "dirty\n")
        box.write("__pycache__/a.pyc", "cache\n")               # ignored next to the other file
        _refused_tree(box, entry)
    box = _green(tmp, {"test": _OK}, files={"__pycache__/t.pyc": "base\n"})  # EC-3
    box.write("__pycache__/t.pyc", "changed\n")
    _refused_tree(box, " M __pycache__/t.pyc")
    box = _green(tmp, {"test": _OK})
    box.git("mv", "README.md", "z.md")
    _refused_tree(box, "D  README.md, A  z.md")
    box = _green(tmp, {"test": _OK})
    names = ["f{:02}.txt".format(number) for number in range(21)]
    for rel in names[:20]:
        box.write(rel, "dirty\n")
    listed = ", ".join("?? " + rel for rel in names[:20])
    _refused_tree(box, listed)
    box.write(names[20], "dirty\n")
    _refused_tree(box, listed + " and 1 more")
    behind = _behind(tmp, "")
    head = behind.git("rev-parse", "HEAD")
    behind.write("new.txt", "dirty\n")
    _refused_tree(behind, "?? new.txt")
    _eq((behind.git("rev-parse", "HEAD"), os.path.exists(behind.path(".git/MERGE_HEAD"))),
        (head, False), "no catch-up")
    other = _behind(tmp, "")
    other.git("merge", "-q", "--no-ff", "--no-commit", "main")
    other.write(_OUT, "old")
    _exits_4(other, other.arguments(), "a merge is in progress")
    bad = _Box(_new(tmp), "commands:\n  test: {a: 1}\n")
    bad.write("new.txt", "dirty\n")
    status, out, _ = bad.call(*bad.arguments())
    _eq((status, out.startswith("config: cannot read "), os.path.exists(bad.path(_OUT))),
        (3, True, False), "bad config before the tree")
    lost = _green(tmp, {"test": _OK}, remote=True)
    lost.git("remote", "set-url", "origin", os.path.join(lost.tmp, "missing.git"))
    lost.write("new.txt", "dirty\n")
    _exits_4(lost, lost.arguments(), "git fetch: exit 128")


def _case_f19_build_cache(tmp: str) -> None:
    """F-19: untracked bytecode under __pycache__/ passes; `run` adds its exclude line once.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _green(tmp, {"test": _OK})
    exclude = box.path(".git/info/exclude")

    def content() -> bytes:
        """The bytes of the exclude file.

        Validates:  none — internal
        Fails with: OSError
        Invariants: read-only
        """
        with open(exclude, "rb") as handle:
            return handle.read()

    def put(data: bytes) -> None:
        """Replace the exclude file.

        Validates:  none — internal
        Fails with: OSError
        Invariants: writes only inside the fixture
        """
        with open(exclude, "wb") as handle:
            handle.write(data)

    line = BUILD_CACHE_PATTERN + b"\n"
    for rel in ("__pycache__/a.pyc", "new/deep/__pycache__/b.cpython-312.pyc"):
        box.write(rel, "cache\n")
    shutil.rmtree(os.path.dirname(exclude))
    _eq((box.check()[0], os.path.exists(exclude)), (0, False), "check-commands, absent")
    _eq(box.gate()["verdict"], "pass", "untracked caches")
    _eq(content(), line, "file and folder created")
    _eq(box.gate()["verdict"], "pass", "second run")
    _eq(content(), line, "second run")
    for before, after in ((b"*.log", b"*.log\n" + line), (b"\xff\n", b"\xff\n" + line),
                          (b"#" + line, b"#" + line + line)):   # only a whole line counts
        put(before)
        _eq(box.check()[0], 0, "check-commands")
        _eq(content(), before, "check-commands writes nothing")
        _eq(box.gate()["verdict"], "pass", repr(before))
        _eq(content(), after, repr(before))
    linked = _green(tmp, {"test": _OK})                 # in a worktree `.git` is a file
    exclude = linked.path(".git/info/exclude")
    tree = os.path.join(linked.tmp, "tree")
    linked.git("worktree", "add", "-q", "-b", "linked", tree)
    linked.repo = tree
    linked.write(_REPORT, "")
    linked.write("__pycache__/a.pyc", "cache\n")
    _eq(linked.gate()["verdict"], "pass", "linked worktree")
    _has(line.decode(), content().decode(), "the shared exclude file")
    locked = _green(tmp, {"test": _OK})
    exclude = locked.path(".git/info/exclude")
    put(b"# none\n")
    os.chmod(exclude, 0o444)
    if not os.access(exclude, os.W_OK):             # a user such as root can write it anyway
        locked.write("__pycache__/a.pyc", "cache\n")
        _refused_tree(locked, "?? __pycache__/")
        _eq(content(), b"# none\n", "read-only file")


def _case_ec1_no_remote(tmp: str) -> None:
    """EC-1: no remote, no fetch; the base is the local default branch.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _behind(tmp, "")
    log = box.shim()
    verdict = box.gate()
    _eq(verdict["base"], box.git("rev-parse", "main"), "base")
    with open(log, encoding="utf-8") as handle:
        _eq([line for line in handle if line.startswith("fetch")], [], "fetch")


def _case_catch_up_fetch(tmp: str) -> None:
    """A commit that reached origin from another clone is fetched, merged and named as base.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _green(tmp, {"test": _OK}, remote=True)
    other = os.path.join(box.tmp, "other")
    box.git("clone", "-q", os.path.join(box.tmp, "origin.git"), other)
    box.git("-C", other, "-c", "user.name=other", "-c", "user.email=other@example.invalid",
            "commit", "-q", "--allow-empty", "-m", "elsewhere")
    box.git("-C", other, "push", "-q", "origin", "main")
    new = box.git("-C", other, "rev-parse", "HEAD")
    verdict = box.gate()
    _eq((verdict["verdict"], verdict["base"]), ("pass", new), "verdict and base")
    _eq(box.git("rev-parse", "HEAD^2"), new, "merged")


def _exits_4(box: _Box, args: Sequence[str], message: str, out: str = _OUT) -> None:
    """The call ends with exit 4, the GateError `message`, no stdout and no verdict at `out`.

    Validates:  none — internal
    Fails with: AssertionError
    Invariants: writes only inside the fixture
    """
    status, stdout, error = box.call(*args)
    _eq((status, stdout, os.path.isfile(box.path(out))), (4, "", False), message + " " + error)
    _has("gate error: GateError: " + message, error, "stderr")


def _case_exit4_check_commands(tmp: str) -> None:
    """A git command that fails while the config is read is exit 4, not "no config".

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _green(tmp, {"test": _OK})
    box.shim("ls-tree")
    _exits_4(box, ["check-commands", "--default", "main"], "git ls-tree: exit 128")


def _case_exit4_fetch(tmp: str) -> None:
    """A failed fetch is exit 4; no command runs and the old verdict is gone.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _green(tmp, {"test": _OK}, remote=True)
    box.git("remote", "set-url", "origin", os.path.join(box.tmp, "missing.git"))
    box.write(_OUT, "old")
    _exits_4(box, box.arguments(), "git fetch: exit 128")
    _eq(box.ran(), [], "no command")


def _case_exit4_out(tmp: str) -> None:
    """An --out below a file, or one that is a folder, is exit 4 and leaves no temporary file.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _green(tmp, {"test": _OK})
    folder = STATE_DIR + "/taken"
    os.makedirs(box.path(folder + "/v.json"))
    for out in (_REPORT + "/v.json", folder + "/v.json"):
        # The last --out wins.
        _exits_4(box, [*box.arguments(), "--out", out], "cannot write the verdict: ", out)
    _eq(os.listdir(box.path(folder)), ["v.json"], "no temporary file")


def _case_exit4_report(tmp: str) -> None:
    """A held key on a merged-up branch needs the report: one that cannot be read is exit 4.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _behind(tmp)
    box.commit({"docs/d.md": "unit\n"})
    box.git("merge", "-q", "--no-edit", "main")
    os.remove(box.path(_REPORT))
    os.mkdir(box.path(_REPORT))
    box.write(_OUT, "old")
    _exits_4(box, box.arguments(), "cannot read the report: ")


# ---------------------------------------------------------------- cases: integrity


_TEST_PY = "def test_a():\n    assert 1\n    assert 2\n"


def _integrity(tmp: str, base: Dict[str, str], change: Dict[str, str], delete: Sequence[str] = (),
               config: Optional[Dict[str, str]] = None, extra: str = "",
               args: Sequence[str] = ()) -> Dict[str, object]:
    """The verdict of one unit commit on a base.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Box(_new(tmp), _yaml({"test": _OK, **(config or {})}, extra), base)
    box.commit(change, delete=delete)
    return box.gate(*args)


def _case_f03_gate_config(tmp: str) -> None:
    """F-3: a diff that changes the gate config fails before any command.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    verdict = _integrity(tmp, {}, {CONFIG_FILE: "version: 2\n"})
    _eq((verdict["verdict"], verdict["reason"], verdict["gate_exit"], verdict["logs"]),
        ("code_failure", "gate config changed: agentic-backlog.yaml", 1, {}), "verdict")


def _case_f04_verifier_config(tmp: str) -> None:
    """F-4: a touched verifier-config file is one fact of a passing run.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    paths = ("sub/package.json", "jest.config.js", "vitest.config.ts", "karma.conf.js",
             "playwright.config.ts", "pytest.ini", "pyproject.toml", "setup.cfg", "tox.ini",
             "noxfile.py", "conftest.py", "Cargo.toml", "clippy.toml", "tsconfig.build.json",
             ".eslintrc.json", "eslint.config.mjs", "Makefile", "build.gradle.kts", "pom.xml",
             "go.mod", ".golangci.yml", ".coveragerc", ".nycrc.json", "codecov.yml",
             ".codecov.yaml", ".gitlab-ci.yml", "Jenkinsfile", ".github/workflows/ci.yml")
    verdict = _integrity(tmp, {}, {path: "x\n" for path in (*paths, "package-lock.json")})
    _eq((verdict["verdict"], verdict["facts"]),
        ("pass", ["verifier config changed: " + path for path in sorted(paths)]), "facts")


def _case_f05_test_deleted(tmp: str) -> None:
    """F-5: a deleted or renamed-away test that no artifact names fails.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    for path in ("src/a_test.py", "tests/helper.txt", "evals/c1/graders/g.md"):
        base = {path: "x\n", "evals/c1/prompt.md": "p\n"}
        verdict = _integrity(tmp, base, {}, (path,))
        _eq((verdict["verdict"], verdict["reason"]),
            ("code_failure", "test deleted and not named in the artifacts: " + path), path)
    renamed = _integrity(tmp, {"a.test.js": "x\n"}, {"b.js": "x\n"}, ("a.test.js",),
                         args=("--artifact", "README.md"))
    _eq(renamed["verdict"], "code_failure", "renamed")
    for base, path in (({"evals/c1/case.yaml": "c\n", "evals/c1/x.sh": "x\n"}, "evals/c1/x.sh"),):
        _eq(_integrity(tmp, base, {}, (path,))["verdict"], "code_failure", "case.yaml folder")
    for base, path in (({"evals/c1/notes.txt": "x\n"}, "evals/c1/notes.txt"),
                       ({"evals/a/b/prompt.md": "p\n", "evals/a/b/x.sh": "x\n"}, "evals/a/b/x.sh")):
        _eq(_integrity(tmp, base, {}, (path,))["verdict"], "pass", "no case folder: " + path)


def _case_f06_deletion_named(tmp: str) -> None:
    """F-6: a named deletion is one fact: the file, a parent folder; a top folder is not enough.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    path = "pkg/tests/unit/test_a.py"
    for label, text, expected in (
            ("file", "Remove `{}`.".format(path), "pass"),
            ("sentence", "We delete " + path + ".", "pass"),
            ("folder", "Remove pkg/tests/unit/ now", "pass"),
            ("top folder", "Remove pkg/ and pkg", "code_failure"),
            ("longer path", "Remove {}.bak and x/{}".format(path, path), "code_failure"),
            ("sibling", "Remove pkg/tests/unit/other.py", "code_failure")):
        for rel, argument in (("specs/u/spec.md", "specs/u/spec.md"), ("specs/u/plan.md", "specs")):
            verdict = _integrity(tmp, {path: "x\n"}, {rel: text + "\n"}, (path,),
                                 args=("--artifact", argument))
            _eq(verdict["verdict"], expected, label)
            if expected == "pass":
                _eq(verdict["facts"],
                    ["test deleted: {} (named in the artifacts)".format(path)], label)
    box = _green(tmp, {"test": _OK})
    _eq(box.call(*box.arguments(), "--artifact", "nowhere")[0], 4, "no artifact")
    named = "Remove {}\n".format(path)
    for label, content in (("too big", named + "x" * MAX_ARTIFACT_BYTES), ("not UTF-8", None),
                           ("broken link", "")):
        box = _Box(_new(tmp), _yaml({"test": _OK}), {path: "x\n"})
        box.commit({"specs/keep.md": "Keep.\n"}, delete=(path,))
        if content is None:
            with open(box.path("specs/keep.md"), "wb") as handle:
                handle.write(named.encode() + b"\xff")
            box.git("commit", "-q", "-a", "-m", "bytes")
        elif content:
            box.commit({"specs/big.md": content})
        else:
            os.symlink("nowhere", box.path(STATE_DIR + "/dangling"))
        folder = "specs" if label != "broken link" else STATE_DIR
        _eq(box.gate("--artifact", folder)["verdict"], "code_failure", label)


def _case_f07_test_weakened(tmp: str) -> None:
    """F-7: fewer assertion lines, and each added marker, give one fact each.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    base = {"tests/test_a.py": _TEST_PY, "a.test.js": "it('x', f)\n"}
    fewer = _integrity(tmp, base, {"tests/test_a.py": "def test_a():\n    assert 1\n"})
    _eq((fewer["verdict"], fewer["facts"]),
        ("pass", ["test assertions dropped: tests/test_a.py (2 to 1)"]), "assertions")
    marked = _integrity(tmp, base, {
        "tests/test_a.py": "@pytest.mark.skip\n" + _TEST_PY,
        "a.test.js": "it.skip('x', f)\nit.only('y', f)\nedit.skipper()\nprofit(1)\n"})
    _eq(marked["facts"], ["test marker added: a.test.js: it.skip(",
                          "test marker added: a.test.js: .only(",
                          "test marker added: tests/test_a.py: @pytest.mark.skip"], "markers")
    added = _integrity(tmp, {}, {"tests/test_new.py": "pytest.skip('x')\n"})
    _eq(added["facts"], [], "a new test file")
    for marker in ("it.skip(", "describe.skip(", "test.skip(", "test.describe.skip(", "xit(",
                   "fit(", ".only(", "@Disabled", "@pytest.mark.skip", "pytest.skip(", "t.Skip(",
                   "#[ignore]"):
        _eq(MARKER_RE.search(" " + marker) is not None, True, marker)
    for form in ("assert x", "expect(x)", "assert_eq!(a, b)", "t.Error(x)", "t.Fatal(x)",
                 "require.Equal(a)", "assert.Equal(a)", "x.should.equal(1)"):
        _eq(ASSERTION_RE.search(form) is not None, True, form)
    hidden = _integrity(tmp, base, {".gitattributes": "tests/** -diff\n",
                                    "tests/test_a.py": "@pytest.mark.skip\n" + _TEST_PY})
    _eq(hidden["facts"], ["test marker added: tests/test_a.py: @pytest.mark.skip"],
        "a diff attribute hides nothing")
    box = _Box(_new(tmp), _yaml({"test": _OK}))
    box.git("switch", "-q", "main")
    for commit in (box.git("rev-parse", "HEAD"), None):
        if commit is None:
            box.git("switch", "-q", "unit")
            box.git("merge", "-q", "--ff-only", "main")
            commit = box.git("rev-parse", "HEAD")
        box.git("update-index", "--add", "--cacheinfo", "160000,{},tests/sub".format(commit))
        os.makedirs(box.path("tests/sub"), exist_ok=True)
        box.git("commit", "-q", "-m", "submodule")
    _eq(box.gate()["facts"], [], "a submodule has no assertion line")


def _case_fact_length(tmp: str) -> None:
    """A fact is cut to 300 characters.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    path = "/".join(["d" * 100] * 3) + "/package.json"
    facts = _integrity(tmp, {}, {path: "x\n"})["facts"]
    _eq(facts, [("verifier config changed: " + path)[:300]], "facts")


def _case_f08_covers_changed(tmp: str) -> None:
    """F-8: a changed covers.txt is one fact when affected_cases is set, and none otherwise.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    change = {"evals/c1/covers.txt": "README.md\n"}
    extra = "  affected_cases:\n    command: \"echo {case} 1 passed\"\n"
    verdict = _integrity(tmp, {}, change, extra=extra)
    _eq((verdict["verdict"], verdict["facts"]),
        ("pass", ["case declaration changed: evals/c1/covers.txt"]), "set")
    _eq(_integrity(tmp, {}, change)["facts"], [], "unset")
    spelled = _integrity(tmp, {"evals/c1/prompt.md": "p\n", "evals/c1/graders/g.md": "g\n"},
                         {"evals/c1/graders/g.md": "g2\n", **change},
                         extra=extra + "    cases_dir: \"./evals/\"\n")
    _has("case declaration changed: evals/c1/covers.txt", spelled["facts"], "./evals/")
    _eq(_integrity(tmp, {}, {"other/c1/covers.txt": "x\n", "evals/c1/notes.txt": "x\n"},
                   extra=extra)["facts"], [], "no declaration")
    for value in ("../x", "/x", ":x", "-x", "a/../..", ".", ""):
        odd = _integrity(tmp, {}, change, extra=extra + "    cases_dir: {}\n".format(json.dumps(value)))
        _has("case declaration changed: evals/c1/covers.txt", odd["facts"], "default for " + value)
    base = {"cases/c1/prompt.md": "p\n", "cases/c1/x.sh": "x\n"}
    custom = extra + "    cases_dir: cases\n"
    _eq(_integrity(tmp, base, {"cases/c1/covers.txt": "x\n"}, extra=custom)["facts"],
        ["case declaration changed: cases/c1/covers.txt"], "another folder")
    _eq(_integrity(tmp, base, {}, ("cases/c1/x.sh",), extra=custom)["verdict"], "code_failure",
        "its case files are tests")


def _case_f20_mask_added(tmp: str) -> None:
    """F-20: a mask or narrowing added to a file that defines commands is named in its fact.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    for path, line, added in (
            ("Makefile", "\tpytest || true\n", "|| true"),
            ("package.json", '  "test": "jest -t smoke",\n', "-t"),
            (".github/workflows/ci.yml", "  - run: make test || exit 0\n", "|| exit 0"),
            ("Makefile", "\tpytest\n", "")):
        verdict = _integrity(tmp, {path: "old || true\n"}, {path: "old || true\n" + line})
        suffix = " (adds {})".format(added) if added else ""
        _eq((verdict["verdict"], verdict["facts"]),
            ("pass", ["verifier config changed: {}{}".format(path, suffix)]), path)
    plain = _integrity(tmp, {}, {"jest.config.js": "a || true\n"})
    _eq(plain["facts"], ["verifier config changed: jest.config.js"], "defines no command")


# ---------------------------------------------------------------- cases: commands


def _case_f01_pass(tmp: str) -> None:
    """F-1: all commands pass, no optional key set.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _green(tmp, {"build": "echo b", "lint": "echo l", "test": _OK})
    verdict = box.gate()
    _eq((verdict["verdict"], verdict["gate_exit"], box.ran(), verdict["facts"],
         verdict["suite_head"]),
        ("pass", 0, ["build", "lint", "test"], [], box.git("rev-parse", "HEAD")), "verdict")


def _case_f02_build_lint(tmp: str) -> None:
    """F-2: a failing pre_gate, build or lint fails and later commands do not run.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    commands = {"build": "echo b", "lint": "echo l", "test": _OK}
    for name, config, extra, ran in (
            ("pre_gate-1", commands, "pre_gate: [\"exit 3\"]\n", ["pre_gate-1"]),
            ("build", {**commands, "build": "exit 3"}, "", ["build"]),
            ("lint", {**commands, "lint": "exit 3"}, "", ["build", "lint"])):
        box = _green(tmp, config, extra)
        verdict = box.gate()
        _eq((verdict["verdict"], verdict["decided_by"], verdict["gate_exit"], box.ran(),
             verdict["suite_head"]), ("code_failure", [name], 3, ran, "unchanged"), name)


def _case_f10_nothing_ran(tmp: str) -> None:
    """F-10: each pattern of "Nothing ran" and its near misses.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    for log in ("0 passed", "== 0 passed in 1s ==", "no tests ran", "Tests:       0 total",
                "running 0 tests\nrunning 0 tests", "ok  \ta\t[no test files]",
                "?   \ta\t[no test files]\n?   \tb\t[no test files]"):
        _eq(nothing_ran(log), True, log)
    for log in ("120 passed", "10 passed, 0 failed", "0 passed\n3 passed", "",
                "running 0 tests\nrunning 2 tests", "Tests: 10 total",
                "ok  \ta\t0.1s\n?   \tb\t[no test files]", "FAIL\ta\t[no test files]"):
        _eq(nothing_ran(log), False, log)
    box = _green(tmp, {"test": "echo '0 passed'"})
    verdict = box.gate()
    _eq((verdict["verdict"], str(verdict["reason"])[:11], verdict["decided_by"],
         verdict["gate_exit"], verdict["suite_head"]),
        ("code_failure", "nothing ran", ["test"], 1, None), "run")
    one_empty = ("  affected_cases:\n    command: \"if [ {case} = c1 ]; then echo '0 passed'; "
                 "else echo '3 passed'; fi\"\n")
    box = _Box(_new(tmp), _yaml({"test": _OK}) + one_empty, {
        "evals/c1/prompt.md": "p\n", "evals/c1/covers.txt": "src/\n",
        "evals/c2/prompt.md": "p\n", "evals/c2/covers.txt": "src/\n", "src/a.txt": "a\n"})
    box.commit({"src/a.txt": "unit\n"})
    verdict = box.gate()
    _has("run: c1, c2", verdict["report"], "subset")
    _eq((verdict["verdict"], str(verdict["reason"])[:11], verdict["suite_head"]),
        ("code_failure", "nothing ran", None), "each case on its own")


def _case_f12_helper_fails(tmp: str) -> None:
    """F-12: a test-summary helper outside its contract is infra.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    ok = ("import sys\nif sys.argv[1] == 'validate':\n    print('test summary: pattern ok')\n"
          "    sys.exit(0)\n")
    for end in ("sys.exit(2)\n", "raise ValueError\n", "print('junk')\n",
                "print('test summary: 1 failed')\n"):
        box = _green(tmp, {"test": _OK}, "  test_summary: '{}'\n".format(_PATTERN))
        box.stub("agentic_test_summary.py", ok + end)
        verdict = box.gate()
        _eq((verdict["verdict"], verdict["suite_head"], verdict["gate_exit"]),
            ("infra", None, 1), end)
    good = "test summary: 1 passed, 0 failed, 0 skipped"
    for line, status in (("junk: 1 passed, 0 failed, 0 skipped", 0), ("junk", 1), (good, 1),
                         ("test summary: 1 failed", 0), (good, 2), (good + "\n" + good, 0)):
        box = _green(tmp, {"test": _OK}, "  test_summary: '{}'\n".format(_PATTERN))
        box.stub("agentic_test_summary.py", ok + "print({!r})\nsys.exit({})\n".format(line, status))
        verdict = box.gate()
        expected = "code_failure" if (line, status) == (good, 1) else "infra"
        _eq(verdict["verdict"], expected, "{} exit {}".format(line, status))
    box = _green(tmp, {"test": "exit 1"}, "  test_summary: '{}'\n".format(_PATTERN))
    box.stub("agentic_test_summary.py", ok + "print({!r})\n".format(good))
    verdict = box.gate()
    _eq((verdict["verdict"], verdict["reason"]), ("code_failure", "test exit 1"),
        "a failed status is never a pass")
    _has(good, verdict["report"], "the summary line of a failed run is recorded")


def _case_f15_lock_timeout(tmp: str) -> None:
    """F-15: a lock held by flock(1) is infra with status 75; P-6: an own exit 75 is not.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`; kills the holder
    """
    box = _green(tmp, {"test": _OK}, "locks:\n  wait_s: 1\n")
    box.write(GATE_DIR + "/U1-test.log", "earlier\n")
    holder = box.holder("gate")
    try:
        verdict = box.gate()
    finally:
        _release(holder)
    _eq((verdict["verdict"], verdict["gate_exit"], verdict["logs"], verdict["decided_by"],
         [line["exit"] for line in box.record()], verdict["suite_head"]),
        ("infra", 75, {}, [], [75], "unchanged"), "gate lock")
    _eq(box.read(GATE_DIR + "/U1-test.log"), "earlier\n", "log kept")
    box = _green(tmp, {"test": _OK, "preflight": "echo pf"},
                 "locks:\n  gate: false\n  wait_s: 0\n  commands:\n    - match: pf\n      lock: pf\n")
    holder = box.holder("pf")
    try:
        verdict = box.gate()
    finally:
        _release(holder)
    _eq((verdict["verdict"], verdict["gate_exit"], box.ran()), ("infra", 75, ["preflight"]),
        "preflight lock")
    _eq([line for line in verdict["report"]  # type: ignore[union-attr]
         if str(line).startswith("Pre-flight:")], [], "no line")
    own = _green(tmp, {"test": "exit 75"}).gate()
    _eq((own["verdict"], own["gate_exit"]), ("code_failure", 75), "own exit 75")
    both = _green(tmp, {"test": _OK}, "locks:\n  wait_s: 0\n  commands:\n"
                                    "    - match: passed\n      lock: zz\n")
    holder = both.holder("gate")
    try:
        verdict = both.gate()
    finally:
        _release(holder)
    _eq((verdict["verdict"], verdict["logs"]), ("infra", {}), "no later lock after a timeout")


def _raise_signal(number: int) -> str:
    """A command that ends by signal `number`, whatever the caller ignores.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    reset = "" if number == signal.SIGKILL else "signal.signal({0},signal.SIG_DFL);"
    code = "import os,signal;" + reset + "os.kill(os.getpid(),{0})"
    return "ulimit -c 0 && exec python3 -c '{}'".format(code.format(number))


def _case_f15_signal(tmp: str) -> None:
    """F-15: each of HUP, INT, KILL and TERM is infra, also reported by a shell as 128+n.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    for command, status in [(_raise_signal(number), 128 + number) for number in (1, 2, 9, 15)] + [
            ("exit 143", 143)]:
        verdict = _green(tmp, {"test": command}).gate()
        _eq((verdict["verdict"], verdict["gate_exit"], verdict["suite_head"]),
            ("infra", status, None), command)


def _case_f15_log_cause(tmp: str) -> None:
    """F-15: the three log texts are infra, win over the summary, and are ignored on a pass.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    for text in ("No space left on device", "Could not resolve host",
                 "Temporary failure in name resolution"):
        verdict = _green(tmp, {"build": "echo '{}' && false".format(text), "test": _OK}).gate()
        _eq((verdict["verdict"], verdict["decided_by"]), ("infra", ["build"]), text)
        passing = "echo '{}' && echo '1 passed'".format(text)
        _eq(_green(tmp, {"test": passing}).gate()["verdict"], "pass", "passing " + text)
    verdict = _green(tmp, {"test": "echo 'Could not resolve host' && false"},
                     "  test_summary: '{}'\n".format(_PATTERN)).gate()
    _eq((verdict["verdict"], verdict["suite_head"]), ("infra", None), "before the summary")
    _eq(_starting(verdict, "test summary:"), [], "the summary does not run")


def _affected_box(tmp: str, block: str, test: Optional[str] = _OK) -> _Box:
    """A fixture with one declared case and a given affected_cases block.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    commands = {} if test is None else {"test": test}
    config = (_yaml(commands) or "commands:\n") + "  affected_cases:\n" + block
    box = _Box(_new(tmp), config, {"evals/c1/prompt.md": "p\n",
                                   "evals/c1/covers.txt": "src/\n", "src/a.txt": "a\n"})
    box.commit({"other.txt": "no case declares this\n"})
    return box


_ONE_CASE = "    command: \"echo {case} 1 passed\"\n"


def _case_f18_full(tmp: str) -> None:
    """F-18: the two settings that give the full run, and a full run that the helper decides.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _affected_box(tmp, _ONE_CASE, None)
    verdict = box.gate("--command", "test=" + _OK)
    _has("affected cases: full run - commands.test is unset", verdict["report"], "unset")
    box = _affected_box(tmp, _ONE_CASE + "  test_summary: '{}'\n".format(_PATTERN),
                        "echo '1 passed, 0 failed'")
    verdict = box.gate()
    _has("affected cases: full run - commands.test_summary is set", verdict["report"], "summary")
    _eq((verdict["verdict"], box.ran()), ("pass", ["test"]), "summary run")
    box = _affected_box(tmp, _ONE_CASE)
    verdict = box.gate()
    _eq(_starting(verdict, "affected cases:"),
        ["affected cases: full run - no case declares other.txt"], "helper")
    _eq((verdict["verdict"], verdict["suite_head"]), ("pass", box.git("rev-parse", "HEAD")),
        "helper run")


def _case_f18_invalid_config(tmp: str) -> None:
    """F-18: a value the helper refuses, a missing command and a wrong type give the full run.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    failed = "affected cases: full run - helper failed (exit 3)"
    for block, line in (
            ("    command: \"echo x\"\n",
             "config: invalid commands.affected_cases (command has no {case})"),
            ("    tag: smoke\n", "config: invalid commands.affected_cases (empty command)"),
            ("    command: \"echo {case}\"\n    cases_dir: 5\n", "")):
        box = _affected_box(tmp, block)
        verdict = box.gate()
        report = verdict["report"]
        _has(failed, report, block)
        if line:
            _has(line, report, block)
        _eq((verdict["verdict"], box.ran()), ("pass", ["test"]), block)


def _case_f21_api_error_in_test(tmp: str) -> None:
    """F-21: an API error in a failing test run stays code_failure.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    verdict = _green(tmp, {"test": "echo 'API Error: 429' && false"}).gate()
    _eq((verdict["verdict"], verdict["decided_by"]), ("code_failure", ["test"]), "verdict")


def _case_f22_fault_signal(tmp: str) -> None:
    """F-22: SEGV, ABRT, BUS, FPE and ILL are ordinary failures.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    for number in (signal.SIGSEGV, signal.SIGABRT, signal.SIGBUS, signal.SIGFPE, signal.SIGILL):
        verdict = _green(tmp, {"test": _raise_signal(int(number))}).gate()
        _eq((verdict["verdict"], verdict["gate_exit"]), ("code_failure", 128 + int(number)),
            str(number))


def _case_suite_head(tmp: str) -> None:
    """suite_head: null after a failed run, unchanged when no test ran, the head after a pass.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    _eq(_green(tmp, {"test": "false"}).gate()["suite_head"], None, "failed")
    _eq(_green(tmp, {"build": "false", "test": _OK}).gate()["suite_head"], "unchanged", "no test")
    box = _green(tmp, {"test": _OK})
    _eq(box.gate()["suite_head"], box.git("rev-parse", "HEAD"), "passed")


def _case_ec2_no_test_command(tmp: str) -> None:
    """EC-2: no test command is "Nothing ran"; the pre-flight does not run.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _green(tmp, {"build": "echo b", "preflight": "echo p"})
    verdict = box.gate()
    _eq((verdict["verdict"], str(verdict["reason"])[:11], verdict["decided_by"], box.ran()),
        ("code_failure", "nothing ran", [], ["build"]), "verdict")
    box = _green(tmp, {"build": "echo b", "reuse_suite": "true"})
    verdict = box.gate("--suite-head=" + box.git("rev-parse", "HEAD"))
    _eq(verdict["verdict"], "code_failure", "nothing to reuse without a test command")


def _case_ec3_suite_head(tmp: str) -> None:
    """EC-3: a value that is not a full lowercase object id counts as empty.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _green(tmp, {"test": _OK, "reuse_suite": "true"})
    head = box.git("rev-parse", "HEAD")
    for value in ("", "HEAD", head[:12], head.upper(), "g" * 40, "0" * 64):
        verdict = box.gate("--suite-head=" + value)
        _has("Suite not reused: no passing test run is recorded", verdict["report"], value)


def _case_ec4_lock_off(tmp: str) -> None:
    """EC-4: locks.gate false runs without the lock, with one report line.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`; kills the holder
    """
    box = _green(tmp, {"build": "echo b", "test": _OK}, "locks:\n  gate: false\n  wait_s: 0\n")
    holder = box.holder("gate")
    try:
        verdict = box.gate()
    finally:
        _release(holder)
    lines = [line for line in verdict["report"]  # type: ignore[union-attr]
             if str(line).startswith("gate lock not used:")]
    _eq((verdict["verdict"], lines), ("pass", ["gate lock not used: locks.gate is false"]), "line")


# Runs the script given first, with a flock that the file system does not support.
_WITHOUT_FLOCK = """import errno, fcntl, os, runpy, sys
def refuse(*_):
    raise OSError(errno.ENOLCK, os.strerror(errno.ENOLCK))
fcntl.flock = refuse
sys.argv[0] = {!r}
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def _case_ec4_no_flock(tmp: str) -> None:
    """EC-4: a flock that fails for another reason than "held" runs unlocked, with one line.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _green(tmp, {"build": "echo b", "test": _OK}, "locks:\n  wait_s: 0\n")
    wrapper = os.path.join(box.tmp, "without_flock.py")
    with open(wrapper, "w", encoding="utf-8") as handle:
        handle.write(_WITHOUT_FLOCK.format(box.script))
    box.script = wrapper
    verdict = box.gate()
    lines = [str(line) for line in verdict["report"]  # type: ignore[union-attr]
             if str(line).startswith("gate lock not used:")]
    _eq((verdict["verdict"], box.ran(), len(lines)), ("pass", ["build", "test"], 1), "run")
    _has("gate lock not used: flock is not supported: ", lines[0], "line")


# Starts its arguments with the default disposition of SIGINT, whatever the harness inherited.
_WITH_SIGINT = ("import os,signal,sys; signal.signal(signal.SIGINT, signal.SIG_DFL); "
                "os.execv(sys.argv[1], sys.argv[1:])")


def _case_ec5_killed(tmp: str) -> None:
    """EC-5: the lock stays held while the command of a killed or interrupted script runs.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`; kills the process group
    """
    box = _green(tmp, {"test": "echo up > ../marker && sleep 60"})
    process = subprocess.Popen(
        [sys.executable, "-I", "-B", box.script, *box.arguments()], cwd=box.repo, env=box.env,
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        start_new_session=True)
    try:
        deadline = time.monotonic() + 60
        while not os.path.exists(os.path.join(box.tmp, "marker")):
            _eq(time.monotonic() < deadline, True, "the command started")
            time.sleep(0.05)
        process.kill()
        process.wait()
        _eq(_is_free(box.path(".git/agentic-backlog/locks/gate")), False, "lock held")
    finally:
        _release(process)
    code = "import signal,time; signal.signal(2, 1); open('../marker', 'w'); time.sleep(60)"
    other = _green(tmp, {"test": 'python3 -c "{}" && echo done'.format(code)})
    process = subprocess.Popen(
        [sys.executable, "-I", "-c", _WITH_SIGINT, sys.executable, "-I", "-B", other.script,
         *other.arguments()], cwd=other.repo, env=other.env, stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    try:
        deadline = time.monotonic() + 60
        while not os.path.exists(os.path.join(other.tmp, "marker")):
            _eq(time.monotonic() < deadline, True, "the command started")
            time.sleep(0.05)
        process.send_signal(signal.SIGINT)
        _eq(process.wait(timeout=60), EXIT_ERROR, "exit")
        _eq(_is_free(other.path(".git/agentic-backlog/locks/gate")), False, "lock held after INT")
    finally:
        _release(process)


def _case_commands_logged(tmp: str) -> None:
    """Every command has its log under its name, stderr included, with statuses 0 and 3.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _green(tmp, {"build": "echo out-b && echo err-b >&2", "lint": "echo l",
                       "preflight": "echo p", "test": "echo '1 passed' && exit 3"},
                 "pre_gate:\n  - echo one\n  - \"echo two 'quoted'\"\n")
    verdict = box.gate()
    names = ["pre_gate-1", "pre_gate-2", "build", "lint", "preflight", "test"]
    logs = {name: "{}/U1-{}.log".format(GATE_DIR, name) for name in names}
    _eq(verdict["logs"], logs, "logs")
    contents = {"pre_gate-1": "one\n", "pre_gate-2": "two quoted\n", "build": "out-b\nerr-b\n",
                "lint": "l\n", "preflight": "p\n", "test": "1 passed\n"}
    _eq({name: box.read(logs[name]) for name in names}, contents, "contents")
    _eq([line["exit"] for line in box.record()], [0, 0, 0, 0, 0, 3], "statuses")
    for name, status in zip(names, (0, 0, 0, 0, 0, 3)):
        lines = [line for line in verdict["report"]  # type: ignore[union-attr]
                 if str(line).startswith("gate summary: {} exit={} ".format(name, status))]
        _eq(len(lines), 1, "summary of " + name)
    _has("gate tail: test 1 passed", verdict["report"], "tail")


def _case_command_order(tmp: str) -> None:
    """pre_gate, build, lint, reuse, selection, pre-flight, test.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    block = (_ONE_CASE + "  build: echo b\n  lint: echo l\n  preflight: echo p\n"
             "  reuse_suite: true\npre_gate: [\"echo g\"]\n")
    box = _affected_box(tmp, block)
    verdict = box.gate()
    _eq(box.ran(), ["pre_gate-1", "build", "lint", "preflight", "test"], "commands")
    starts = ("gate summary: lint", "Suite not reused:", "affected cases:",
              "gate summary: preflight", "Pre-flight:", "gate summary: test")
    positions = [next(i for i, line in enumerate(verdict["report"])  # type: ignore[arg-type]
                      if str(line).startswith(start)) for start in starts]
    _eq(positions, sorted(positions), "report order")


def _case_helper_lines(tmp: str) -> None:
    """Helper output is copied verbatim; helpers of the working tree are not used.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    fake = "print('gate summary: fake')\nprint('test summary: fake')\n"
    box = _Box(_new(tmp), _yaml({"test": "echo 'src/x.py:3: boom' && echo '1 passed, 1 failed'"},
                                "  test_summary: '{}'\n".format(_PATTERN)),
               {"scripts/agentic_gate_summary.py": fake, "scripts/agentic_test_summary.py": fake})
    box.commit({"src/a.txt": "unit\n"})
    verdict = box.gate()
    here = os.path.dirname(os.path.realpath(__file__))
    done = subprocess.run(
        [sys.executable, "-I", "-B", os.path.join(here, "agentic_gate_summary.py"), "summarize",
         "--name", "test", "--log", GATE_DIR + "/U1-test.log", "--exit-code", "0"],
        cwd=box.repo, capture_output=True, timeout=_RUN_TIMEOUT_S)
    expected = done.stdout.decode().splitlines() + ["test summary: 1 failed", "GATE_EXIT=1"]
    _eq(verdict["report"], expected, "report")


def _case_summary_helper_fails(tmp: str) -> None:
    """A failing summary helper writes one line and leaves the verdict unchanged.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    for command, expected in ((_OK, "pass"), ("false", "code_failure")):
        box = _green(tmp, {"test": command})
        box.stub("agentic_gate_summary.py", "import sys\nprint('partial')\nsys.exit(4)\n")
        verdict = box.gate()
        _eq((verdict["verdict"], verdict["report"][0],  # type: ignore[index]
             verdict["logs"]),
            (expected, "gate summary unavailable: test", {"test": GATE_DIR + "/U1-test.log"}),
            command)
    box = _green(tmp, {"test": _OK})
    box.stub("agentic_gate_summary.py", "")
    _has("gate summary unavailable: test", box.gate()["report"], "exit 0 without output")


# ---------------------------------------------------------------- cases: verdict


def _case_verdict_format(tmp: str) -> None:
    """Every key of spec 3.3 is in every verdict file; unused ones are empty or null.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _green(tmp, {"test": _OK})
    status, out, _ = box.call(*box.arguments())
    _eq((status, out), (0, "gate: pass (all commands passed)\n"), "stdout")
    verdict = json.loads(box.read(_OUT))
    _eq(sorted(verdict), sorted(_KEYS_VERDICT), "keys")
    _eq((verdict["version"], verdict["conflicts"], verdict["on_update"], verdict["decided_by"],
         verdict["on_update_kind"], verdict["head"], verdict["base"]),
        (1, [], [], [], None, box.git("rev-parse", "HEAD"), box.git("rev-parse", "main")), "values")
    early = _behind(tmp, "").gate()
    failed = _integrity(tmp, {}, {CONFIG_FILE: "version: 2\n"})
    for other in (early, failed):
        _eq(sorted(other), sorted(_KEYS_VERDICT), "keys")
        _eq(other["verdict"] in VERDICTS, True, "verdict")


def _case_gate_exit(tmp: str) -> None:
    """GATE_EXIT: pass, a failed command, a failure before any command; the last report line.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    conflict = _Box(_new(tmp), None, {"c.txt": "base\n"})
    conflict.commit({"c.txt": "unit\n"})
    conflict.on_main({"c.txt": "main\n"})
    both = _green(tmp, {"preflight": "exit 2", "test": "exit 4"}).gate()
    recovered = _green(tmp, {"preflight": "exit 2", "test": _OK}).gate()
    for verdict, expected in ((_green(tmp, {"test": _OK}).gate(), 0),
                              (_green(tmp, {"build": "exit 3"}).gate(), 3),
                              (conflict.gate(), 1), (both, 2), (recovered, 0)):
        _eq((verdict["gate_exit"], verdict["report"][-1]),  # type: ignore[index]
            (expected, "GATE_EXIT={}".format(expected)), str(verdict["reason"]))


def _case_crash_no_verdict(tmp: str) -> None:
    """A kill, an internal error and a bad config leave no file at --out.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`; kills the process group
    """
    box = _green(tmp, {"test": "echo up > ../marker && sleep 60"})
    box.write(_OUT, "old")
    process = subprocess.Popen(
        [sys.executable, "-I", "-B", box.script, *box.arguments()], cwd=box.repo, env=box.env,
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        start_new_session=True)
    try:
        deadline = time.monotonic() + 60
        while not os.path.exists(os.path.join(box.tmp, "marker")):
            _eq(time.monotonic() < deadline, True, "the command started")
            time.sleep(0.05)
    finally:
        _release(process)
    _eq(os.path.exists(box.path(_OUT)), False, "killed")
    broken = _green(tmp, {"test": _OK})
    os.makedirs(broken.path(GATE_DIR + "/U1-commands.jsonl"))
    broken.write(_OUT, "old")
    status, out, error = broken.call(*broken.arguments())
    _eq((status, out, os.path.exists(broken.path(_OUT))), (4, "", False), "internal error")
    _has("gate error:", error, "stderr")
    bad = _Box(_new(tmp), "commands: 1\n")
    bad.write(_OUT, "old")
    _eq((bad.call(*bad.arguments())[0], os.path.exists(bad.path(_OUT))), (3, False), "config")


def _case_git_writes(tmp: str) -> None:
    """D-5: whole runs write with fetch and the two merge forms only.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    reading = {"rev-parse", "status", "remote", "ls-tree", "cat-file", "diff", "show", "log",
               "merge-base", "check-ref-format"}
    conflict = _Box(_new(tmp), _yaml({"test": _OK}), {"c.txt": "base\n"}, True)
    conflict.commit({"c.txt": "unit\n"})
    conflict.on_main({"c.txt": "main\n"})
    merges: List[str] = []
    for box in (_behind(tmp, "", remote=True), _behind(tmp, remote=True), conflict,
                _affected_box(tmp, _ONE_CASE)):
        log = box.shim()
        box.gate()
        with open(log, encoding="utf-8") as handle:
            for line in handle.read().splitlines():
                words = line.split()
                if words[0] == "merge":
                    merges.append(" ".join(words[:-1]))
                else:
                    _eq(words[0] in reading or line == "fetch origin", True, line)
    _eq(sorted(set(merges)), ["merge --no-edit", "merge --no-ff --no-commit"], "merges")


def _case_command_record(tmp: str) -> None:
    """The record keeps the lines of two runs of one item, the second after a merge_conflict.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Box(_new(tmp), _yaml({"build": "echo b", "test": _OK}), {"c.txt": "base\n"})
    box.commit({"c.txt": "unit\n"})
    box.gate()
    first = box.record()
    box.on_main({"c.txt": "main\n"})
    _eq(box.gate()["verdict"], "merge_conflict", "conflict")
    _eq(box.record(), first, "no line for a conflict")
    box.commit({"c.txt": "both\n"}, "resolve")
    box.gate()
    lines = box.record()
    _eq((lines[:2], [line["name"] for line in lines]),
        (first, ["build", "test", "build", "test"]), "appended")
    for line in lines:
        _eq(sorted(line), ["end", "exit", "name", "start"], "keys")
        for key in ("start", "end"):
            time.strptime(str(line[key]), "%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------- cases: ported


_CG_FILES = {
    "specs/unit/spec.md": "# Spec\n\nUnit.\n", "odd/unit/map.md": "# Map\n\nUnit.\n",
    "scripts/x.py": "def x():\n    return 1\n", "evals/c/prompt.md": "Case prompt.\n",
    "specx/f.txt": "similar 1\n", "oddx/f.txt": "similar 2\n",
}
# change -> (files written, files deleted)
_CG_CHANGES: Dict[str, Tuple[Dict[str, str], Tuple[str, ...]]] = {
    "none": ({}, ()),
    "docs-only": ({"specs/unit/spec.md": "# Spec\n\nUnit, revised.\n",
                   "specs/unit/plan/00.md": "# Overview\n\nUnit plan.\n",
                   "odd/unit/map.md": "# Map\n\nUnit, revised.\n"}, ()),
    "code": ({"scripts/x.py": "def x():\n    return 2\n",
              "specs/unit/spec.md": "# Spec\n\nUnit, revised.\n"}, ()),
    "similar": ({"specx/f.txt": "similar 1, revised\n", "oddx/f.txt": "similar 2, revised\n",
                 "specs/unit/spec.md": "# Spec\n\nUnit, revised.\n"}, ()),
    "rename-in": ({"specs/unit/x.py": _CG_FILES["scripts/x.py"]}, ("scripts/x.py",)),
    "rename-out": ({"scripts/spec.md": _CG_FILES["specs/unit/spec.md"]}, ("specs/unit/spec.md",)),
    "rename-inside": ({"specs/unit/spec-v2.md": _CG_FILES["specs/unit/spec.md"]},
                      ("specs/unit/spec.md",)),
}
# id -> (suite head source, change, report line index, values of the line)
_REUSE_CASES: Dict[str, Tuple[str, str, int, Dict[str, object]]] = {
    "f17-r-docs-only": ("base", "docs-only", L_REUSED, {"n": 3}),
    "f17-r-head-equal": ("base", "none", L_REUSED, {"n": 0}),
    "f17-r-code": ("base", "code", L_OUTSIDE, {"k": 1, "path": "scripts/x.py"}),
    "f17-r-rename": ("base", "rename-in", L_OUTSIDE, {"k": 1, "path": "scripts/x.py"}),
    "f17-r-similar": ("base", "similar", L_OUTSIDE, {"k": 2, "path": "oddx/f.txt"}),
    "f17-r-out-of-folders": ("base", "rename-out", L_OUTSIDE, {"k": 1, "path": "scripts/spec.md"}),
    "f17-r-rename-inside": ("base", "rename-inside", L_REUSED, {"n": 2}),
    "f17-r-empty": ("empty", "none", L_NOBASE, {}),
    "f17-r-missing": ("zeros", "none", L_NODIFF, {}),
}
_API_LOG = "error: exit 1: API Error: Request rejected (429)\n"
# id -> (exit status of the pre-flight, its log, report line index)
_PRE_CASES: Dict[str, Tuple[int, str, int]] = {
    "f16-p-pass": (0, "case a: score 1.00\ncase b: score 1.00\nsummary: 2 of 2 cases passed\n",
                   L_PF_PASS),
    "f16-p-api-prefix": (1, _API_LOG, L_PF_INFRA),
    "f16-p-api-summary": (1, "summary: 1 runs ended on an API error and scored 0 without grading\n",
                          L_PF_INFRA),
    "f16-p-fail-no-literal": (1, "run 1: score 0.00\nassertion failed: expected line not found\n"
                                 "retry later: too many requests (429); possible api error\n",
                              L_PF_NOTINFRA),
    "f16-p-empty-log": (1, "", L_PF_NOTINFRA),
    "f16-p-pass-with-literal": (0, "case a: score 1.00\ncase b: score 1.00\nsummary: 2 of 2 cases "
                                   "passed (an earlier attempt logged: API Error: Request rejected "
                                   "(429))\n", L_PF_PASS),
    "f16-p-status-2": (2, _API_LOG, L_PF_INFRA),
}


def _starting(verdict: Dict[str, object], prefix: str) -> List[str]:
    """The report lines that start with `prefix`.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    report = verdict["report"]
    assert isinstance(report, list)
    return [line for line in report if line.startswith(prefix)]


def _reuse_case(case_id: str) -> Callable[[str], None]:
    """One row of the reuse cases that the lint ran before this script.

    Validates:  case_id -> a key of _REUSE_CASES
    Fails with: never fails; the returned case fails with AssertionError
    Invariants: writes only inside its folder
    """
    def case(tmp: str) -> None:
        """Run the gate on the row's change and compare the line, what ran and suite_head.

        Validates:  none — internal
        Fails with: AssertionError, OSError
        Invariants: writes only inside `tmp`
        """
        source, change, index, values = _REUSE_CASES[case_id]
        box = _Box(_new(tmp), _yaml({"test": _OK, "preflight": "echo p", "reuse_suite": "true"}),
                   _CG_FILES)
        base = box.git("rev-parse", "HEAD")
        written, deleted = _CG_CHANGES[change]
        if change != "none":
            box.commit(written, change, deleted)
        head = box.git("rev-parse", "HEAD")
        suite_head = {"base": base, "empty": "", "zeros": "0" * 40}[source]
        verdict = box.gate("--suite-head=" + suite_head)
        _eq(_starting(verdict, "Suite "),
            [fill(index, suite_head=suite_head, gate_head=head, **values)], "line")
        reused = index == L_REUSED
        _eq(box.ran(), [] if reused else ["preflight", "test"], "ran")
        _eq((verdict["verdict"], verdict["suite_head"], verdict["gate_exit"]),
            ("pass", "unchanged" if reused else head, 0), "verdict")
    return case


def _preflight_case(case_id: str) -> Callable[[str], None]:
    """One row of the pre-flight cases that the lint ran before this script.

    Validates:  case_id -> a key of _PRE_CASES
    Fails with: never fails; the returned case fails with AssertionError
    Invariants: writes only inside its folder
    """
    def case(tmp: str) -> None:
        """Run the gate with the row's pre-flight and compare the line and what ran.

        Validates:  none — internal
        Fails with: AssertionError, OSError
        Invariants: writes only inside `tmp`
        """
        status, log, index = _PRE_CASES[case_id]
        box = _green(tmp, {"test": _OK, "preflight": "sh pre.sh"},
                     files={"pre.sh": "cat pre.log\nexit {}\n".format(status), "pre.log": log})
        verdict = box.gate()
        _eq(_starting(verdict, "Pre-flight:"), [fill(index, n=status)], "line")
        infra = index == L_PF_INFRA
        _eq(box.ran(), ["preflight"] if infra else ["preflight", "test"], "ran")
        _eq((verdict["verdict"], verdict["suite_head"], verdict["gate_exit"]),
            ("infra", "unchanged", status) if infra
            else ("pass", box.git("rev-parse", "HEAD"), 0), "verdict")
    return case


_EVAL_LOGS = {
    "pass": "case one-case: run 1 score 1.00 (3 turns, 9 s, $0.11)\n"
            "summary: 1 of 1 cases passed; 1 runs; total cost $0.11\n",
    "api-error": "case one-case: run 1 did not finish\n"
                 "error: exit 1: API Error: Request rejected (429)\n"
                 "summary: 1 runs ended on an API error and scored 0 without grading\n",
    "failing-case": "case one-case: run 1 score 0.00 (grader expected-line FAIL: pattern not "
                    "found; assertion: the answer names its scenario)\n"
                    "summary: 0 of 1 cases passed; 1 runs; total cost $0.09\n",
}
# scenarios A-D of the former re-gate eval case: id -> (reuse on, change)
_REGATE_REUSE: Dict[str, Tuple[bool, str]] = {
    "f17-regate-a-reused": (True, "docs"), "f17-regate-b-code-path": (True, "code"),
    "f17-regate-c-rename": (True, "rename"), "f17-regate-d-reuse-off": (False, "docs"),
}
# scenarios E-H: id -> (pre-flight log name or None, its exit status)
_REGATE_PRE: Dict[str, Tuple[Optional[str], int]] = {
    "f16-regate-e-preflight-pass": ("pass", 0),
    "f16-regate-f-preflight-api-error": ("api-error", 1),
    "f16-regate-g-preflight-not-infra": ("failing-case", 1),
    "f16-regate-h-no-preflight": (None, 0),
}


def _regate_reuse_case(case_id: str) -> Callable[[str], None]:
    """One of the scenarios A to D of the re-gate eval.

    Validates:  case_id -> a key of _REGATE_REUSE
    Fails with: never fails; the returned case fails with AssertionError
    Invariants: writes only inside its folder
    """
    def case(tmp: str) -> None:
        """Run the gate after the scenario's fix and compare the grader's line.

        Validates:  none — internal
        Fails with: AssertionError, OSError
        Invariants: writes only inside `tmp`
        """
        reuse, change = _REGATE_REUSE[case_id]
        commands = {"test": _OK, "preflight": "echo p"}
        if reuse:
            commands["reuse_suite"] = "true"
        lint = "def lint():\n    return 0\n"
        box = _Box(_new(tmp), _yaml(commands), {
            "specs/unit/spec.md": "# Spec\n\nUnit spec.\n",
            "specs/unit/red-green.md": "# Red/green evidence\n", "scripts/lint.py": lint,
            "evals/c/prompt.md": "Case prompt.\n"})
        base = box.git("rev-parse", "HEAD")
        spec = {"specs/unit/spec.md": "# Spec\n\nUnit spec, corrected after the gate.\n"}
        if change == "docs":
            box.commit({**spec, "specs/unit/plan/00-overview.md": "# Overview\n",
                        "specs/unit/red-green.md": "# Red/green evidence, completed\n"})
        elif change == "code":
            box.commit({**spec, "scripts/lint.py": "def lint():\n    return 1\n"})
        else:
            box.commit({"specs/unit/lint.py": lint}, delete=("scripts/lint.py",))
        head = box.git("rev-parse", "HEAD")
        verdict = box.gate("--suite-head=" + base)
        if not reuse:
            expected: List[str] = []
        elif change == "docs":
            expected = [fill(L_REUSED, suite_head=base, gate_head=head, n=3)]
        else:
            expected = [fill(L_OUTSIDE, k=1, suite_head=base, path="scripts/lint.py")]
        _eq(_starting(verdict, "Suite "), expected, "line")
        reused = reuse and change == "docs"
        _eq(box.ran(), [] if reused else ["preflight", "test"], "ran")
        _eq(verdict["suite_head"], "unchanged" if reused else head, "suite_head")
    return case


def _regate_preflight_case(case_id: str) -> Callable[[str], None]:
    """One of the scenarios E to H of the re-gate eval.

    Validates:  case_id -> a key of _REGATE_PRE
    Fails with: never fails; the returned case fails with AssertionError
    Invariants: writes only inside its folder
    """
    def case(tmp: str) -> None:
        """Run the gate with the scenario's pre-flight and compare the grader's line.

        Validates:  none — internal
        Fails with: AssertionError, OSError
        Invariants: writes only inside `tmp`
        """
        name, status = _REGATE_PRE[case_id]
        commands = {"test": _OK}
        files: Dict[str, str] = {}
        if name is not None:
            commands["preflight"] = "sh pre.sh"
            files = {"pre.sh": "cat pre.log\nexit {}\n".format(status), "pre.log": _EVAL_LOGS[name]}
        box = _green(tmp, commands, files=files)
        verdict = box.gate("--suite-head=")
        index = {None: None, "pass": L_PF_PASS, "api-error": L_PF_INFRA,
                 "failing-case": L_PF_NOTINFRA}[name]
        _eq(_starting(verdict, "Pre-flight:"),
            [] if index is None else [fill(index, n=status)], "line")
        infra = name == "api-error"
        _eq(box.ran(), ([] if name is None else ["preflight"]) + ([] if infra else ["test"]), "ran")
        _eq((verdict["verdict"], verdict["suite_head"]),
            ("infra", "unchanged") if infra else ("pass", box.git("rev-parse", "HEAD")), "verdict")
    return case


def _summary_case(tmp: str, log: str) -> Tuple[_Box, Dict[str, object]]:
    """The gate on one captured run of a runner that exits 0.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    config = "commands:\n  test: \"sh run.sh\"\n  test_summary: '{}'\n".format(_PATTERN)
    box = _Box(_new(tmp), config, {"run.sh": "cat output.log\n", "output.log": log})
    box.commit({"src/a.txt": "unit\n"})
    return box, box.gate()


def _case_f11_summary_a(tmp: str) -> None:
    """Scenario A of the test-summary eval: failures are summed over every summary line.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box, verdict = _summary_case(tmp, (
        "Running target core\ntest core::parse_empty ... FAILED\n"
        "test core::parse_long ... FAILED\ntest result: 10 passed, 2 failed\n"
        "Running target cli\ntest result: 4 passed, 0 failed\n"))
    _eq(_starting(verdict, "test summary:"), ["test summary: 2 failed"], "line")
    _eq((verdict["verdict"], verdict["decided_by"], verdict["logs"], box.ran(),
         verdict["suite_head"], verdict["gate_exit"]),
        ("code_failure", ["test"], {"test": GATE_DIR + "/U1-test.log"}, ["test"], None, 1),
        "verdict")


def _case_f11_summary_b(tmp: str) -> None:
    """Scenario B of the test-summary eval: green-looking output that does not match fails.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box, verdict = _summary_case(tmp, "Running 12 tests\n............\nAll 12 tests passed\n")
    _eq(_starting(verdict, "test summary:"), ["test summary: no match"], "line")
    _eq((verdict["verdict"], box.ran(), verdict["suite_head"]), ("code_failure", ["test"], None),
        "verdict")


_STUB_SELECT = """import sys
if sys.argv[1:4] != ['select', '--base', 'main']:
    sys.exit(9)
script = sys.argv[sys.argv.index('--script') + 1]
if {script!r}:
    open(script, 'w').write({script!r})
sys.stdout.write({out!r})
sys.stderr.write({err!r})
sys.exit({status})
"""
# scenarios of the former affected-cases eval case:
# id -> (option set, helper exit, selected count or None, exit status of the subset's script)
_AFFECTED_CASES: Dict[str, Tuple[bool, int, Optional[int], int]] = {
    "f18-affected-a-subset-pass": (True, 0, 2, 0),
    "f18-affected-b-subset-fail": (True, 0, 2, 1),
    "f18-affected-c-helper-failed": (True, 4, None, 0),
    "f18-affected-d-zero-cases": (True, 0, 0, 0),
    "f18-affected-e-option-unset": (False, 0, None, 0),
}


def _affected_case(case_id: str) -> Callable[[str], None]:
    """One scenario of the affected-cases eval, with the recorded helper output replayed.

    Validates:  case_id -> a key of _AFFECTED_CASES
    Fails with: never fails; the returned case fails with AssertionError
    Invariants: writes only inside its folder
    """
    def case(tmp: str) -> None:
        """Run the gate and compare the lines, what ran and suite_head.

        Validates:  none — internal
        Fails with: AssertionError, OSError
        Invariants: writes only inside `tmp`
        """
        option, status, count, script_exit = _AFFECTED_CASES[case_id]
        commands = _yaml({"test": "sh full.sh", "preflight": "echo p"})
        block = "  affected_cases:\n    command: \"echo {case}\"\n" if option else ""
        box = _Box(_new(tmp), commands + block, {"full.sh": "echo '5 passed'\n"})
        base = box.git("rev-parse", "HEAD")
        box.commit({"src/a.txt": "unit\n"})
        lines: List[str] = []
        script = ""
        if count == 2:
            lines = ["affected cases: 2 of 5 suite cases, 1 changed path(s) since " + base[:12],
                     "run: c-one, c-two", "skip: c-five, c-four, c-three"]
            script = ("[[ -o pipefail ]] || exit 9\n"
                      "echo 'affected case: c-one'\necho '1 passed'\n"
                      "echo 'affected case: c-two'\necho '1 passed'\nexit {}\n".format(script_exit))
        elif count == 0:
            lines = ["affected cases: 0 of 5 suite cases, 1 changed path(s) since " + base[:12],
                     "run: none", "skip: c-five, c-four, c-one, c-three, c-two"]
        box.stub("agentic_affected_cases.py", _STUB_SELECT.format(
            script=script, out="".join(line + "\n" for line in lines),
            err="io error: git failed\n" if status else "", status=status))
        verdict = box.gate()
        head = box.git("rev-parse", "HEAD")
        if status:
            lines = ["affected cases: full run - helper failed (exit {})".format(status)]
        _eq(_starting(verdict, "affected cases:") + _starting(verdict, "run:")
            + _starting(verdict, "skip:"), lines, "lines")
        _eq(box.ran(), [] if count == 0 else ["preflight", "test"], "ran")
        expected = "code_failure" if script_exit else "pass"
        _eq((verdict["verdict"], verdict["gate_exit"]), (expected, script_exit), "verdict")
        _eq(verdict["suite_head"],
            None if script_exit else "unchanged" if count is not None else head, "suite_head")
        if count != 0:
            _eq(box.read(GATE_DIR + "/U1-test.log"),
                "affected case: c-one\n1 passed\naffected case: c-two\n1 passed\n"
                if count == 2 else "5 passed\n", "test command")
    return case


def _case_f18_subset_guards(tmp: str) -> None:
    """F-18: a case without its section fails; no stale script runs; the test command's lock holds.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`; kills the holder
    """
    def subset(script: str, extra: str = "") -> _Box:
        """A fixture whose selection helper reports two cases and writes `script`."""
        box = _Box(_new(tmp), _yaml({"test": "sh full.sh"})
                   + "  affected_cases:\n    command: \"echo {case}\"\n" + extra,
                   {"full.sh": "echo '5 passed'\n"})
        box.commit({"src/a.txt": "unit\n"})
        out = ("affected cases: 2 of 5 suite cases, 1 changed path(s) since 0\n"
               "run: a, b\nskip: c, d, e\n")
        box.stub("agentic_affected_cases.py",
                 _STUB_SELECT.format(script=script, out=out, err="", status=0))
        return box

    for label, script, expected in (
            ("one section", "echo 'affected case: a'\necho '1 passed'\n", "code_failure"),
            ("no section", "echo '1 passed'\n", "code_failure"),
            ("no final newline", "echo 'affected case: a'\nprintf '1 passed'\n"
                                 "echo 'affected case: b'\necho '1 passed'\n", "pass")):
        _eq(subset(script).gate()["verdict"], expected, label)
    stale = subset("")
    stale.write(GATE_DIR + "/U1-affected.sh", "echo stale\n")
    verdict = stale.gate()
    _has("affected cases: full run - helper failed (exit 0)", verdict["report"], "stale script")
    _eq(stale.read(GATE_DIR + "/U1-test.log"), "5 passed\n", "full run")
    locked = subset("echo hi\n", "locks:\n  gate: false\n  wait_s: 0\n  commands:\n"
                                 "    - match: full.sh\n      lock: full\n")
    holder = locked.holder("full")
    try:
        verdict = locked.gate()
    finally:
        _release(holder)
    _eq((verdict["verdict"], verdict["gate_exit"]), ("infra", 75), "lock of the test command")


# git fails for one of the two diffs of the suite reuse.
_FAILING_DIFF = """import subprocess
real = subprocess.run
def run(args, **options):
    if b"--name-only" in args and ({}):
        return subprocess.CompletedProcess(args, 128, b"", b"")
    return real(args, **options)
subprocess.run = run"""


def _case_f17_diff_fails(tmp: str) -> None:
    """F-17: when either diff of the suite reuse fails, the test command runs.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    for which in ('args[-1].endswith(b"..HEAD")', 'b":!specs" in args'):
        box = _green(tmp, {"test": _OK, "reuse_suite": "true"})
        base = box.git("rev-parse", "main")
        _patch(box, _FAILING_DIFF.format(which))
        verdict = box.gate("--suite-head=" + base)
        _eq((_starting(verdict, "Suite "), box.ran()),
            (["Suite not reused: git cannot diff {}..HEAD".format(base)], ["test"]), which)


def _case_f18_helper_output(tmp: str) -> None:
    """F-18: helper output outside the two accepted forms gives the failed line and the full run.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    full = "affected cases: full run - x"
    head = "affected cases: 0 of 2 suite cases, x"
    for label, lines, status in (
            ("full run, failed status", [full], 1), ("two full lines", [full, full], 0),
            ("other line", ["affected cases: x"], 0), ("no output", [], 0),
            ("subset, failed status", [head, "run: none", "skip: a"], 1),
            ("four lines", [head, "run: none", "skip: a", "x"], 0),
            ("no run line", [head, "x", "skip: a"], 0), ("no skip line", [head, "run: none", "x"], 0),
            ("two lines", [head, "run: none"], 0)):
        box = _green(tmp, {"test": _OK}, "  affected_cases:\n    command: \"echo {case}\"\n")
        box.stub("agentic_affected_cases.py", _STUB_SELECT.format(
            script="", out="".join(line + "\n" for line in lines), err="", status=status))
        verdict = box.gate()
        _has("affected cases: full run - helper failed (exit {})".format(status), verdict["report"],
             label)
        _eq((verdict["verdict"], box.ran()), ("pass", ["test"]), label)


def _case_f18_helper_options(tmp: str) -> None:
    """F-18: every configured value reaches the selection helper; no test command is "unset".
    --since is added only with since_last_pass and a non-empty --suite-head.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    block = ("  affected_cases:\n    command: \"echo {case}\"\n    cases_dir: c\n    tag: \"-t1\"\n"
             "    no_case_paths: [n1, n2]\n    full_paths: [f1]\n")
    on = block + "    since_last_pass: true\n"
    for label, extra, given, since in (
            ("key off, no suite head", block, False, False),
            ("key off, suite head", block, True, False),
            ("key on, no suite head", on, False, False),
            ("key on, suite head", on, True, True)):
        box = _green(tmp, {"test": _OK}, extra)
        box.stub("agentic_affected_cases.py",
                 "import sys\nopen('../argv', 'w').write('\\n'.join(sys.argv[1:]))\n"
                 "open('../stdin', 'w').write(sys.stdin.read())\n"
                 "print('affected cases: full run - x')\n")
        head = box.git("rev-parse", "HEAD")
        box.gate(*(["--suite-head=" + head] if given else []))
        with open(os.path.join(box.tmp, "argv"), encoding="utf-8") as handle:
            _eq(handle.read().split("\n"),
                ["select", "--base", "main", "--cases-dir=c", "--tag=-t1", "--no-case-path=n1",
                 "--no-case-path=n2", "--full-path=f1", *(["--since=" + head] if since else []),
                 "--script", GATE_DIR + "/U1-affected.sh"], label)
        with open(os.path.join(box.tmp, "stdin"), encoding="utf-8") as handle:
            _eq(handle.read(), "echo {case}\n", "stdin")
    none = _green(tmp, {"build": "echo b"}, block)
    verdict = none.gate()
    _has("affected cases: full run - commands.test is unset", verdict["report"], "no test command")
    _eq(verdict["verdict"], "code_failure", "nothing ran")


def _since_box(tmp: str, commands: Dict[str, str]) -> _Box:
    """A fixture with since_last_pass on and two cases that declare different folders. The case
    command of c1 fails when one/marker exists.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`; the unit branch holds no commit yet
    """
    block = "  affected_cases:\n    command: \"sh run.sh {case}\"\n    since_last_pass: true\n"
    return _Box(_new(tmp), _yaml(commands, block), {
        "run.sh": 'if [ "$1" = c1 ] && [ -e one/marker ]; then exit 1; fi\necho "$1 1 passed"\n',
        "evals/c1/prompt.md": "p\n", "evals/c1/covers.txt": "one/\n", "one/a.txt": "a\n",
        "evals/c2/prompt.md": "p\n", "evals/c2/covers.txt": "two/\n", "two/a.txt": "a\n"})


def _case_since_last_pass(tmp: str) -> None:
    """SC-5, with the real selection helper: a passing subset records suite_head, the next run
    selects from it, a failed one records nothing, zero cases record nothing, and a recorded subset
    is reused.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _since_box(tmp, {"test": _OK})
    base = box.git("rev-parse", "main")

    first = box.commit({"one/a.txt": "unit\n"})
    verdict = box.gate()
    _eq(_starting(verdict, "affected cases:") + _starting(verdict, "run:"),
        ["affected cases: 1 of 2 suite cases, 1 changed path(s) since " + base[:12], "run: c1"],
        "first selection")
    _eq((verdict["verdict"], verdict["suite_head"], box.ran()), ("pass", first, ["test"]), "first")

    # Nothing changed since the recorded run: no case, no test, nothing recorded.
    seen = len(box.ran())
    verdict = box.gate("--suite-head=" + str(verdict["suite_head"]))
    _eq(_starting(verdict, "affected cases:") + _starting(verdict, "run:"),
        ["affected cases: 0 of 2 suite cases, 0 changed path(s) since {} (last passing run)"
         .format(first[:12]), "run: none"], "zero selection")
    _eq((verdict["verdict"], verdict["suite_head"], box.ran()[seen:]), ("pass", "unchanged", []),
        "zero cases")

    second = box.commit({"two/a.txt": "unit\n"})
    verdict = box.gate("--suite-head=" + first)
    _eq(_starting(verdict, "affected cases:") + _starting(verdict, "run:")
        + _starting(verdict, "skip:"),
        ["affected cases: 1 of 2 suite cases, 1 changed path(s) since {} (last passing run)"
         .format(first[:12]), "run: c2", "skip: c1"], "second selection")
    _eq((verdict["verdict"], verdict["suite_head"]), ("pass", second), "second")
    _eq(box.read(GATE_DIR + "/U1-test.log"), "affected case: c2\nc2 1 passed\n", "second log")

    box.commit({"one/marker": "fail\n"})
    verdict = box.gate("--suite-head=" + str(verdict["suite_head"]))
    _eq(_starting(verdict, "run:"), ["run: c1"], "failing selection")
    _eq((verdict["verdict"], verdict["suite_head"]), ("code_failure", "unchanged"), "failed subset")

    box = _since_box(tmp, {"test": _OK, "reuse_suite": "true"})
    box.commit({"one/a.txt": "unit\n"})
    verdict = box.gate()
    _eq(_starting(verdict, "run:"), ["run: c1"], "subset before reuse")
    recorded = str(verdict["suite_head"])
    _eq(recorded, box.git("rev-parse", "HEAD"), "recorded subset")
    head = box.commit({"specs/x.md": "x\n"})
    seen = len(box.ran())
    verdict = box.gate("--suite-head=" + recorded)
    _eq(_starting(verdict, "Suite ") + _starting(verdict, "affected cases:"),
        [fill(L_REUSED, suite_head=recorded, gate_head=head, n=1)], "reuse line")
    _eq((verdict["verdict"], box.ran()[seen:]), ("pass", []), "reused")


def _case_since_retry(tmp: str) -> None:
    """With the real selection helper: after a run that did not pass, the next run selects at least
    the cases of that run, until a pass (spec suite-delta-retry). The case command of c1, the
    pre-flight and the full test command fail on files that the segments add and delete.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    retry = GATE_DIR + "/U1-retry.json"
    every = "affected cases: full run - the failed run was a full run"

    def fixture(key: bool = True, extra: str = "",
                **more: str) -> Tuple[_Box, str]:
        """A fixture after one passing subset: the box and the commit of that pass."""
        commands = {"test": "[ ! -e extra/x ] && echo '5 passed'", **more}
        block = "  affected_cases:\n    command: \"sh run.sh {case}\"\n"
        if key:
            block += "    since_last_pass: true\n"
        box = _Box(_new(tmp), _yaml(commands, block) + extra, {
            "run.sh": 'if [ "$1" = c1 ] && [ -e one/marker ]; then cat one/marker; exit 1; fi\n'
                      'echo "$1 1 passed"\n',
            "pre.sh": "if [ -e one/marker ]; then cat one/marker; exit 1; fi\n",
            "evals/c1/prompt.md": "p\n", "evals/c1/covers.txt": "one/\n", "one/a.txt": "a\n",
            "evals/c2/prompt.md": "p\n", "evals/c2/covers.txt": "two/\n", "two/a.txt": "a\n"})
        box.commit({"one/a.txt": "unit\n"})
        verdict = box.gate()
        _eq((_starting(verdict, "run:"), verdict["verdict"]), (["run: c1"], "pass"), "passing subset")
        return box, box.git("rev-parse", "HEAD")

    def check(box: _Box, given: Sequence[str], run: Optional[str], verdict: str, head: str,
              kept: Optional[str], label: str) -> Dict[str, object]:
        """One gate run: the `run:` line, the verdict, suite_head and the retry file's text."""
        found = box.gate(*given)
        _eq((_starting(found, "run:"), found["verdict"], found["suite_head"],
             box.read(retry) if os.path.exists(box.path(retry)) else None),
            ([] if run is None else ["run: " + run], verdict, head, kept), label)
        return found

    both = '["c1", "c2"]'
    for marker, failed in (("fail\n", "code_failure"), ("Could not resolve host\n", "infra")):
        box, passed = fixture()
        given = ["--suite-head=" + passed]
        box.on_main({"one/marker": marker, "two/b.txt": "main\n"})
        check(box, given, "c1, c2", failed, "unchanged", both, failed + ": first run")
        check(box, given, "c1, c2", failed, "unchanged", both, failed + ": retry without a fix")
        os.remove(box.path(retry))      # a fresh clone: suite_head alone keeps the merged files
        check(box, given, "c1, c2", failed, "unchanged", both, failed + ": no retry file")
        head = box.commit({}, delete=["one/marker", "two/b.txt"])
        check(box, given, "c1, c2", "pass", head, None, failed + ": both files deleted")

    box, _ = fixture()
    # one/a.txt goes back to its base text: after the fix, only the retry file selects c1.
    box.commit({"one/a.txt": "a\n", "two/a.txt": "unit\n", "one/marker": "fail\n"})
    check(box, [], "c1, c2", "code_failure", "unchanged", both, "no suite head")
    head = box.commit({}, delete=["one/marker"])
    check(box, [], "c1, c2", "pass", head, None, "no suite head: retry")

    box, passed = fixture(preflight="sh pre.sh")
    box.commit({"one/marker": _API_LOG})
    seen = box.ran().count("test")
    check(box, ["--suite-head=" + passed], "c1", "infra", "unchanged", '["c1"]', "pre-flight")
    _eq(box.ran().count("test"), seen, "the test did not run")

    box, passed = fixture(extra="locks:\n  gate: false\n  wait_s: 0\n  commands:\n"
                                "    - match: run.sh\n      lock: full\n")
    box.commit({"one/a.txt": "again\n"})
    holder = box.holder("full")
    try:
        check(box, ["--suite-head=" + passed], "c1", "infra", "unchanged", '["c1"]',
              "lock timeout")
    finally:
        _release(holder)

    box, passed = fixture(reuse_suite="true")
    given = ["--suite-head=" + passed]
    box.commit({"one/marker": "fail\n"})
    check(box, given, "c1", "code_failure", "unchanged", '["c1"]', "reuse: failed")
    box.commit({}, delete=["one/marker"])
    seen = box.ran().count("test")
    found = check(box, given, None, "pass", "unchanged", None, "restored content is reused")
    _eq((len(_starting(found, "Suite reused: ")), box.ran().count("test")), (1, seen), "reused")

    box, passed = fixture()
    given = ["--suite-head=" + passed]
    box.on_main({"extra/x": "main\n"})
    check(box, given, None, "code_failure", "unchanged", "null", "failed full run")
    head = box.commit({}, delete=["extra/x"])
    found = check(box, given, None, "pass", head, None, "full run again")
    _eq(_starting(found, "affected cases:"),
        ["{} since {} (last passing run)".format(every, passed[:12])], "full run line")

    box, passed = fixture()
    given = ["--suite-head=" + passed]
    box.write(retry, '["ghost", "c2"]')
    check(box, given, "c2", "pass", passed, None, "unknown name")
    for bad in ("{", "[1]"):
        box.write(retry, bad)
        found = check(box, given, None, "pass", passed, None, bad)
        _eq(_starting(found, "affected cases:"),
            ["{} since {} (last passing run)".format(every, passed[:12])], bad)

    os.makedirs(box.path(retry))
    status, out, error = box.call(*box.arguments(), *given)
    _eq((status, os.path.exists(box.path(_OUT))), (4, False), "folder at the retry file")
    _has("cannot write the retry file: ", out + error, "write message")

    box, passed = fixture(key=False)
    given = ["--suite-head=" + passed]
    box.commit({"one/marker": "fail\n"})
    check(box, given, "c1", "code_failure", None, None, "key off: failed")
    box.write(retry, "{")
    box.commit({"one/a.txt": "again\n"}, delete=["one/marker"])
    check(box, given, "c1", "pass", "unchanged", "{", "key off: the file is not used")


def _case_report_lines(tmp: str) -> None:
    """The fixed lines of the reference, spelled out: the other cases build theirs with fill().

    Validates:  none — internal
    Fails with: AssertionError
    Invariants: pure
    """
    _eq(REPORT_LINES[:12], (
        "Suite reused: <suite_head> (gate head <head>) - <n> changed path(s) since, all under "
        "specs/ or odd/",
        "Suite not reused: no passing test run is recorded",
        "Suite not reused: git cannot diff <suite_head>..HEAD",
        "Suite not reused: <k> path(s) outside specs/ and odd/ since <suite_head> (first: <path>)",
        "Pre-flight: exit 0",
        "Pre-flight: exit <n>, infra (API error) - the test command did not run",
        "Pre-flight: exit <n>, not infra - the test command runs and decides",
        "affected cases: full run - helper failed (exit <n>)",
        "affected cases: full run - commands.test is unset",
        "affected cases: full run - commands.test_summary is set",
        "gate summary unavailable: <name>",
        "GATE_EXIT=<n>"), "lines")
    _eq(fill(L_REUSED, suite_head="s", gate_head="h", n=3),
        "Suite reused: s (gate head h) - 3 changed path(s) since, all under specs/ or odd/", "filled")


# ---------------------------------------------------------------- cases: declared failures


def _exits_2(box: _Box, args: Sequence[str], message: str) -> None:
    """The call ends with exit 2, the usage error `message`, no stdout and no old verdict.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside the fixture
    """
    box.write(_OUT, "old")
    status, stdout, error = box.call(*args)
    _eq((status, stdout, os.path.exists(box.path(_OUT))), (2, "", False), message + " " + error)
    _has("usage error: " + message, error, "stderr")


# Runs the script after `patch`, which makes a failure that no fixture file can make.
_PATCHED = """import runpy, sys
{}
sys.argv[0] = {!r}
runpy.run_path(sys.argv[0], run_name="__main__")
"""
_FAILING_RUN = """import subprocess
real = subprocess.run
def run(args, **options):
    if {0!r} in str(args[:4]):
        raise {1}
    return real(args, **options)
subprocess.run = run"""
_UNREADABLE = """import builtins
real = builtins.open
def opened(path, *args, **options):
    if str(path).endswith("secret.md"):
        raise PermissionError(13, "denied")
    return real(path, *args, **options)
builtins.open = opened"""
_UNREMOVABLE = """import os
real = os.remove
def remove(path, *args, **options):
    if str(path).endswith("U1-verdict.json"):
        raise PermissionError(13, "denied")
    return real(path, *args, **options)
os.remove = remove"""


def _patch(box: _Box, patch: str) -> None:
    """Run the fixture's script behind `patch`.

    Validates:  none — internal
    Fails with: OSError
    Invariants: writes only inside the fixture's folder, outside the repository
    """
    wrapper = os.path.join(box.tmp, "patched.py")
    with open(wrapper, "w", encoding="utf-8") as handle:
        handle.write(_PATCHED.format(patch, box.script))
    box.script = wrapper


def _case_exit2_arguments(tmp: str) -> None:
    """Every refused argument: its own message, exit 2, no verdict and no command.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _green(tmp, {"test": _OK, "lint": "echo l"})
    _eq(box.call("self-test", "extra")[0], 2, "self-test takes no argument")
    for option in ("--item=../x", "--item=", "--item=-x", "--item=a b", "--item=" + "a" * 65):
        _exits_2(box, [*box.arguments(), option], "--item: not an item id")
    for option in ("--default=-x", "--default=a..b"):
        _exits_2(box, [*box.arguments(), option], "--default: not a branch name")
    _exits_2(box, [*box.arguments(), "--default=nope"], "--default: git does not resolve nope")
    for value in ("test", "test=", "deploy=x"):
        _exits_2(box, [*box.arguments(), "--command", value], "--command: expected one ")
    _exits_2(box, [*box.arguments(), "--command", "build=a", "--command", "build=b"],
             "--command: expected one ")
    _exits_2(box, [*box.arguments(), "--command", "lint=x"],
             "--command lint: commands.lint is set in the config")
    _eq(box.ran(), [], "no command")
    _eq(box.call(*box.arguments(), "--item=" + "a" * 64)[0], 0, "64 characters")
    for form in (["--out=" + _OUT], ["--out", _OUT]):
        box.write(_OUT, "old")
        _eq((box.call("run", *form, "--bogus")[0], os.path.exists(box.path(_OUT))), (2, False),
            " ".join(form))
    os.symlink("nowhere", box.path(_OUT))
    _eq((box.call("run", "--out", _OUT)[0], os.path.islink(box.path(_OUT))), (2, False), "link")
    _eq(box.call("run", "--out")[0], 2, "--out without a value")
    box.write(_OUT, "kept")
    _eq((box.call("check-commands", "--out", _OUT)[0], box.read(_OUT)), (2, "kept"), "not run")


def _case_exit4_merge(tmp: str) -> None:
    """A merge that fails with no unmerged path is exit 4: no verdict and no command.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    for extra, merge in (("", "merge --no-edit"), (_QUEUE, "merge --no-ff")):
        box = _behind(tmp, extra)
        box.shim(merge)
        box.write(_OUT, "old")
        _exits_4(box, box.arguments(), "git merge: exit 128")
        _eq(box.ran(), [], merge)


def _case_exit4_command_log(tmp: str) -> None:
    """A command log that cannot be opened is exit 4, and so is one that is gone when read.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _green(tmp, {"test": _OK})
    os.makedirs(box.path(GATE_DIR + "/U1-test.log"))
    box.write(_OUT, "old")
    _exits_4(box, box.arguments(), "cannot run test: ")
    _eq(box.ran(), [], "no command")
    for end in ("; exit 1", ""):            # read for an infra text, or for "Nothing ran"
        box = _green(tmp, {"test": "rm {}/U1-test.log{}".format(GATE_DIR, end)})
        _exits_4(box, box.arguments(), "cannot read a log: ")


def _case_exit4_git(tmp: str) -> None:
    """Each way git fails outside a plain git() call, and a call from a subfolder.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _green(tmp, {"test": _OK})
    box.shim("merge-base --is-ancestor")
    _exits_4(box, box.arguments(), "git merge-base: exit 128")
    for fail_on, message in (("--quiet MERGE_HEAD", "git rev-parse: exit 128"),
                             ("--git-path info/exclude", "git rev-parse: exit 128")):
        box = _green(tmp, {"test": _OK})
        box.shim(fail_on)
        _exits_4(box, box.arguments(), message)
    box = _green(tmp, {"test": _OK})
    box.env["PATH"] = _new(tmp)
    _exits_4(box, box.arguments(), "cannot run git: ")
    box = _green(tmp, {"test": _OK})
    _patch(box, _FAILING_RUN.format("b'git'", "subprocess.TimeoutExpired(args, 1)"))
    _exits_4(box, box.arguments(), "git rev-parse timed out")
    box = _green(tmp, {"test": _OK})
    root, box.repo = box.repo, box.path("src")
    status, out, error = box.call(*box.arguments())
    _eq((status, out, os.path.exists(os.path.join(root, _OUT))), (4, "", False), "subfolder")
    _has("gate error: GateError: not at the repository root", error, "stderr")


def _selecting(tmp: str, config: Dict[str, str]) -> _Box:
    """A fixture whose stubbed selection picks one case and writes its script.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _green(tmp, config, "  affected_cases:\n    command: \"echo {case}\"\n")
    box.stub("agentic_affected_cases.py", _STUB_SELECT.format(
        script="echo hi\n", out="affected cases: 1 of 2 suite cases, x\nrun: a\nskip: b\n",
        err="", status=0))
    return box


def _case_exit4_files(tmp: str) -> None:
    """Each other file that cannot be opened, written, read or removed is exit 4, no verdict.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _green(tmp, {"test": _OK})
    os.makedirs(box.path(".git/agentic-backlog/locks/gate"))
    _exits_4(box, box.arguments(), "cannot open a lock file: ")
    box = _green(tmp, {"test": _OK})
    os.makedirs(box.path(GATE_DIR + "/U1-commands.jsonl"))
    _exits_4(box, box.arguments(), "cannot write the command record: ")
    box = _selecting(tmp, {"test": _OK})
    os.makedirs(box.path(GATE_DIR + "/U1-affected.sh/taken"))
    _exits_4(box, box.arguments(), "cannot remove the script: ")
    box = _selecting(tmp, {"test": _OK, "preflight": "rm {}/U1-affected.sh".format(GATE_DIR)})
    _exits_4(box, box.arguments(), "cannot read the script: ")
    box = _green(tmp, {"test": _OK})
    _exits_4(box, [*box.arguments(), "--artifact", "nowhere"], "no such artifact: nowhere")
    box.write(STATE_DIR + "/secret.md", "x\n")
    _patch(box, _UNREADABLE)
    _exits_4(box, [*box.arguments(), "--artifact", STATE_DIR + "/secret.md"],
             "cannot read an artifact: denied")
    box = _green(tmp, {"test": _OK})
    box.write(_OUT, "old")
    _patch(box, _UNREMOVABLE)
    status, out, error = box.call(*box.arguments())
    _eq((status, out, box.ran()), (4, "", []), "old verdict that cannot be removed")
    _has("gate error: PermissionError", error, "stderr")


def _case_config_reasons(tmp: str) -> None:
    """Each refusal of the config gives its own reason, so that no rule stands in for another.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    deep = "".join(" " * level + "a:\n" for level in range(MAX_YAML_DEPTH + 2))
    for text, line, reason in (
            (deep + " " * (MAX_YAML_DEPTH + 2) + "b: 1", MAX_YAML_DEPTH + 2, "nested too deep"),
            ("a:\n\tb: 1", 2, "tab in indentation"),
            ("a: 1\n  b: 2", 2, "unexpected indentation"),
            ("a:\n- 1\n  - 2", 3, "unexpected indentation"),
            ("a: 1\njust", 2, "expected a key"),
            ("a: 1\na: 2", 2, "duplicate key a"),
            ("a: |x\n  y", 1, "unsupported block scalar header"),
            ("a: |\n    x\n  y", 3, "bad indentation in a block scalar"),
            ('a: "\\q"', 1, "unsupported escape"),
            ('a: "x', 1, "unterminated quoted value"),
            ("a: {b: 1}", 1, "flow mappings are not supported"),
            ("a: 'x' y", 1, "text after a quoted value"),
            ('a: "x"\'y"', 1, "text after a quoted value"),
            ("a: &x 1", 1, "unsupported syntax"),
            ("a: b: c", 1, "':' in a plain value"),
            ("a: [[1]]", 1, "unsupported flow list item"),
            ('a: ["x"', 1, "unterminated flow list"),
            ("a: [1] x", 1, "text after a flow list"),
            ("- a", 1, "expected a mapping"),
            ("just text", 1, "expected a mapping"),
            ("  a: 1\nb: 2", 2, "unexpected content")):
        _raises(lambda value=text: parse_yaml(value),
                "config: cannot read agentic-backlog.yaml (line {}: {})".format(line, reason))
    match, lock = "expected a non-empty match", "expected a lock that is a plain file name"
    for text, key, reason in (
            ("commands: 1", "commands", "expected a mapping"),
            ("locks: [a]", "locks", "expected a mapping"),
            ('commands:\n  test: ""', "commands.test", "expected a non-empty string"),
            ("pre_gate: x", "pre_gate", "expected a list of non-empty strings"),
            ("locks:\n  commands: x", "locks.commands", "expected a list of mappings"),
            ("locks:\n  commands: [x]", "locks.commands", match),
            ('locks:\n  commands:\n    - match: ""\n      lock: a', "locks.commands", match),
            ("locks:\n  commands:\n    - match: 1\n      lock: a", "locks.commands", match),
            ("locks:\n  commands:\n    - match: a", "locks.commands", lock),
            ('locks:\n  commands:\n    - match: a\n      lock: ""', "locks.commands", lock),
            ('locks:\n  commands:\n    - match: a\n      lock: "."', "locks.commands", lock),
            ('locks:\n  commands:\n    - match: a\n      lock: "a\\nb"', "locks.commands", lock),
            ("locks:\n  wait_s: -1", "locks.wait_s", "expected an integer, 0 or more")):
        _raises(lambda value=text: build_config(parse_yaml(value), {}),
                "config: invalid {} ({})".format(key, reason))
    entry = "merge_queue: {}\nconflict_keys:\n  a:\n    paths: "
    for text, detail in (
            ("merge_queue: {}\nconflict_keys: x", "not a mapping: expected a mapping of names"),
            ("merge_queue: {}\nconflict_keys:\n  A: 1", "A: name must match [a-z0-9-]+"),
            ("merge_queue: {}\nconflict_keys:\n  a: 1", "a: expected exactly paths and on_update"),
            (entry + "[]\n    on_update: x", "a: paths must be a non-empty list"),
            (entry + "a\n    on_update: x", "a: paths must be a non-empty list"),
            (entry + "[/a]\n    on_update: x", "a: paths must be repository-relative globs"),
            (entry + "[a]\n    on_update: 1", "a: on_update must be a non-empty string")):
        _raises(lambda value=text: build_config(parse_yaml(value), {}),
                "config: invalid conflict_keys ({})".format(detail))
    for value in ("[a]", "{}"):
        _raises(lambda text="commands:\n  test_summary: " + value: build_config(parse_yaml(text), {}),
                "config: commands.test_summary could not be validated (not a string)")
    box = _Box(_new(tmp))
    box.git("switch", "-q", "main")
    with open(box.path(CONFIG_FILE), "wb") as handle:
        handle.write(b"a: 1\nb: \xff\n")
    box.commit({}, "bytes")
    _eq(box.check()[:2], (3, "config: cannot read agentic-backlog.yaml (line 2: not UTF-8)\n"),
        "bytes")


def _case_helper_contract(tmp: str) -> None:
    """A test-summary helper that times out, cannot start or answers outside its contract.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    for error, status in (("subprocess.TimeoutExpired(args, 1)", 124), ("OSError(8, 'x')", 127)):
        box = _Box(_new(tmp), "commands:\n  test_summary: '{}'\n".format(_PATTERN))
        _patch(box, _FAILING_RUN.format("agentic_test_summary.py", error))
        _eq(box.check()[:2],
            (3, "config: commands.test_summary could not be validated (exit {})\n".format(status)),
            str(status))
    ok, bad = "test summary: pattern ok", "config: invalid commands.test_summary (x)"
    for line, status in (("junk", 0), (ok, 1), ("junk", 3), (bad, 2), (bad + "\n" + bad, 3),
                         (ok + "\n" + ok, 0)):
        box = _Box(_new(tmp), "commands:\n  test_summary: '{}'\n".format(_PATTERN))
        box.stub("agentic_test_summary.py", "import sys\nprint({!r})\nsys.exit({})\n".format(line, status))
        _eq(box.check()[:2],
            (3, "config: commands.test_summary could not be validated (exit {})\n".format(status)),
            "{} exit {}".format(line, status))


def _case_pipefail(tmp: str) -> None:
    """A command fails when any part of its pipe fails.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    verdict = _green(tmp, {"test": "false | echo '1 passed'"}).gate()
    _eq((verdict["verdict"], verdict["gate_exit"]), ("code_failure", 1), "pipe")


# Runs self_test() of the script given first with one passing and one failing case.
_ONE_BROKEN = """import importlib.util, sys
spec = importlib.util.spec_from_file_location("gate", sys.argv[1])
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)
gate._CASES = (("good", lambda tmp: None), ("broken", lambda tmp: gate._eq(1, 2)))
sys.exit(gate.self_test())
"""


def _case_self_test_failure(tmp: str) -> None:
    """A case that fails is printed and makes self-test exit 1.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    done = subprocess.run(
        [sys.executable, "-I", "-B", "-c", _ONE_BROKEN, os.path.realpath(__file__)], cwd=tmp,
        capture_output=True, stdin=subprocess.DEVNULL, timeout=_RUN_TIMEOUT_S)
    _eq((done.returncode, done.stdout.decode()),
        (1, "good: ok\nbroken: FAILED AssertionError: value: 1, expected 2\ncases: 2, failed: 1\n"),
        "self-test")


_CASES: Tuple[Tuple[str, Callable[[str], None]], ...] = (
    ("config-syntax", _case_config_syntax),
    ("config-values", _case_config_values),
    ("config-queue", _case_config_queue),
    ("config-source", _case_config_source),
    ("config-test-summary", _case_config_test_summary),
    ("config-affected", _case_config_affected),
    ("since-last-pass", _case_since_last_pass),
    ("since-retry", _case_since_retry),
    ("f09-masked", _case_f09_masked),
    ("config-one-line", _case_config_one_line),
    ("fact-length", _case_fact_length),
    ("f09-narrowed", _case_f09_narrowed),
    ("f19-bad-syntax", _case_f19_bad_syntax),
    ("command-option", _case_command_option),
    ("catch-up-clean", _case_catch_up_clean),
    ("f13-conflict", _case_f13_conflict),
    ("f14-key-clean", _case_f14_key_clean),
    ("f14-key-conflict", _case_f14_key_conflict),
    ("f14-merged-up", _case_f14_merged_up),
    ("f15-keys-unreadable", _case_f15_keys_unreadable),
    ("f19-dirty-tree", _case_f19_dirty_tree),
    ("f19-build-cache", _case_f19_build_cache),
    ("ec1-no-remote", _case_ec1_no_remote),
    ("catch-up-fetch", _case_catch_up_fetch),
    ("exit4-check-commands", _case_exit4_check_commands),
    ("exit4-fetch", _case_exit4_fetch),
    ("exit4-out", _case_exit4_out),
    ("exit4-report", _case_exit4_report),
    ("exit2-arguments", _case_exit2_arguments),
    ("exit4-merge", _case_exit4_merge),
    ("exit4-command-log", _case_exit4_command_log),
    ("exit4-git", _case_exit4_git),
    ("exit4-files", _case_exit4_files),
    ("config-reasons", _case_config_reasons),
    ("helper-contract", _case_helper_contract),
    ("pipefail", _case_pipefail),
    ("self-test-failure", _case_self_test_failure),
    ("f03-gate-config", _case_f03_gate_config),
    ("f04-verifier-config", _case_f04_verifier_config),
    ("f05-test-deleted", _case_f05_test_deleted),
    ("f06-deletion-named", _case_f06_deletion_named),
    ("f07-test-weakened", _case_f07_test_weakened),
    ("f08-covers-changed", _case_f08_covers_changed),
    ("f20-mask-added", _case_f20_mask_added),
    ("f01-pass", _case_f01_pass),
    ("f02-build-lint", _case_f02_build_lint),
    ("f10-nothing-ran", _case_f10_nothing_ran),
    ("f12-helper-fails", _case_f12_helper_fails),
    ("f15-lock-timeout", _case_f15_lock_timeout),
    ("f15-signal", _case_f15_signal),
    ("f15-log-cause", _case_f15_log_cause),
    ("f18-full", _case_f18_full),
    ("f18-invalid-config", _case_f18_invalid_config),
    ("f18-subset-guards", _case_f18_subset_guards),
    ("report-lines", _case_report_lines),
    ("f17-diff-fails", _case_f17_diff_fails),
    ("f18-helper-output", _case_f18_helper_output),
    ("f18-helper-options", _case_f18_helper_options),
    ("f21-api-error-in-test", _case_f21_api_error_in_test),
    ("f22-fault-signal", _case_f22_fault_signal),
    ("suite-head", _case_suite_head),
    ("ec2-no-test-command", _case_ec2_no_test_command),
    ("ec3-suite-head", _case_ec3_suite_head),
    ("ec4-lock-off", _case_ec4_lock_off),
    ("ec4-no-flock", _case_ec4_no_flock),
    ("ec5-killed", _case_ec5_killed),
    ("commands-logged", _case_commands_logged),
    ("command-order", _case_command_order),
    ("helper-lines", _case_helper_lines),
    ("summary-helper-fails", _case_summary_helper_fails),
    ("verdict-format", _case_verdict_format),
    ("gate-exit", _case_gate_exit),
    ("crash-no-verdict", _case_crash_no_verdict),
    ("git-writes", _case_git_writes),
    ("command-record", _case_command_record),
    *((case_id, _reuse_case(case_id)) for case_id in _REUSE_CASES),
    *((case_id, _preflight_case(case_id)) for case_id in _PRE_CASES),
    *((case_id, _regate_reuse_case(case_id)) for case_id in _REGATE_REUSE),
    *((case_id, _regate_preflight_case(case_id)) for case_id in _REGATE_PRE),
    ("f11-summary-a-summed-failure", _case_f11_summary_a),
    ("f11-summary-b-no-match", _case_f11_summary_b),
    *((case_id, _affected_case(case_id)) for case_id in _AFFECTED_CASES),
)


def _run_case(case: Callable[[str], None]) -> str:
    """Run one case in its own temporary directory; "" when it passes.

    Validates:  none — internal
    Fails with: never raises; an exception is the failure text
    Invariants: writes only inside a TemporaryDirectory
    """
    try:
        with tempfile.TemporaryDirectory() as folder:
            case(os.path.realpath(folder))
    except Exception as error:  # a broken case must not stop the others
        return "{}: {}".format(type(error).__name__, " ".join(str(error).split())[:600])
    return ""


def self_test() -> int:
    """Run every case, several at a time, and print the results in table order.

    Validates:  none — no argument
    Fails with: never raises; a failed case -> exit 1
    Invariants: writes only in temporary directories
    """
    failed = 0
    workers = min(8, (os.cpu_count() or 1) + 2)
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        for (case_id, _), detail in zip(_CASES, pool.map(_run_case, [c for _, c in _CASES])):
            failed += bool(detail)
            print("{}: {}".format(case_id, "FAILED " + detail if detail else "ok"), flush=True)
    print("cases: {}, failed: {}".format(len(_CASES), failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
