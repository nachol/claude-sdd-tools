#!/usr/bin/env python3
"""Print the review level of the working tree against a baseline commit.

Usage:
    agentic_review_level.py level --base <sha>   (options JSON object on stdin)
    agentic_review_level.py self-test

``level`` prints ``level: standard`` or ``level: full``, one or more ``reason:`` lines and, at
standard, whether passes 4 and 5 run. It never fails: every problem it meets gives
``level: full`` with a reason. It changes nothing in the repository: git reads a refreshed copy
of the index, kept in a temporary directory.

Options: ``max_lines`` (integer of 1 or more, default 400) and ``critical_paths`` (list of
non-empty globs, default empty).

Exit codes: 0 level printed (or every self-test case passed), 1 a self-test case failed,
2 usage error.
"""

from __future__ import annotations

import contextlib
import fnmatch
import io
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
from typing import Callable, Dict, List, NamedTuple, Optional, Sequence, Tuple

DEFAULT_MAX_LINES = 400
MAX_FILE_BYTES = 1_000_000
MAX_DIFF_BYTES = 16_000_000
"""Bound on the output read from one git call, and on the file content read in one run."""
MAX_OPTIONS_BYTES = 1_000_000
GIT_BUDGET_S = 90
"""Total time for all git calls; the caller's timeout is 120."""

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_USAGE = 2

USAGE = "usage: agentic_review_level.py level --base <sha> | self-test"

SELF_PATH = os.path.abspath(__file__)
"""This script, resolved at import: the self-test changes the current directory."""

BASE_RE = re.compile(r"[0-9a-fA-F]{7,64}")
HUNK_RE = re.compile(rb"@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@")

# --- documentation, tests, languages ------------------------------------------------------

DOC_NAMES = frozenset((
    "README", "CHANGELOG", "CONTRIBUTING", "ARCHITECTURE", "LICENSE", "NOTICE", "SECURITY",
    "CODE_OF_CONDUCT",
))
DOC_EXTENSIONS = frozenset((".md", ".rst", ".txt", ".adoc"))
DOC_ROOTS = frozenset(("docs", "specs", "odd"))

TEST_FOLDERS = frozenset(("test", "tests", "__tests__", "testdata"))
TEST_NAMES = (
    "test_*", "*_test.*", "*.test.*", "*.spec.*", "*Test.java", "*Test.kt", "conftest.py",
)

LANGUAGES = frozenset((
    ".py .js .jsx .ts .tsx .mjs .cjs .go .java .kt .kts .rs .rb .php .c .h .cc .cpp .hpp .cs "
    ".swift .scala .sh .bash .sql .proto .graphql .gql .thrift .avsc"
).split())
POINTER_EXTENSIONS = frozenset((".go", ".c", ".h", ".cc", ".cpp", ".hpp"))
SCRIPT_EXTENSIONS = frozenset((".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"))
PUBLIC_KEYWORD_EXTENSIONS = frozenset((
    ".java", ".kt", ".kts", ".cs", ".php", ".swift", ".scala", ".c", ".h", ".cc", ".cpp",
    ".hpp",
))
CONTRACT_SUFFIXES = (
    ".proto", ".graphql", ".gql", ".thrift", ".avsc", ".d.ts", ".h", ".hpp",
)

# --- rule 7: sensitive areas --------------------------------------------------------------

# An acronym, or a word with an optional initial capital: camelCase splits between the two.
WORD_RE = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+")
RUN_RE = re.compile(r"[A-Za-z]+")
SENSITIVE_WORDS = frozenset((
    "auth authn authz authenticate authenticated authentication authenticator authorize "
    "authorized authorization oauth oidc saml sso jwt login logout signin signup session "
    "sessions cookie cookies csrf password passwords passwd passphrase bcrypt argon "
    "credential credentials secret secrets bearer apikey permission permissions role roles "
    "rbac acl encrypt decrypt encryption crypto cipher hmac payment payments billing invoice "
    "invoices refund refunds checkout stripe paypal migration migrations migrate alembic "
    "flyway liquibase"
).split())
SENSITIVE_PATH_WORDS = SENSITIVE_WORDS | {"token", "tokens"}
SENSITIVE_PAIRS = frozenset((
    ("api", "key"), ("private", "key"), ("access", "key"), ("sign", "in"), ("log", "in"),
    ("create", "table"), ("alter", "table"), ("drop", "table"),
))

# --- rule 8: public contracts -------------------------------------------------------------

CONTRACT_PATH_WORDS = frozenset(
    "openapi swagger api proto schema schemas contract contracts sdk public".split()
)
# No nested quantifiers and no unbounded prefix in a searched pattern: a line can be 1 MB.
ROUTE_RE = re.compile(
    r"@[\w.]{0,200}\.(?:route|api_route|websocket|get|post|put|patch|delete|head|options)\s*\("
    r"|@(?:Request|Get|Post|Put|Delete|Patch)Mapping\b"
    r"|@(?:GET|POST|PUT|DELETE|PATCH|HEAD|OPTIONS|Path|Get|Post|Put|Delete|Patch)\b"
    r"|\[(?:Http(?:Get|Post|Put|Delete|Patch|Head|Options)|Route)\b"
    r"|\b(?:app|router)\."
    r"(?i:get|post|put|patch|delete|head|options|all|any|use|route)\s*\("
    r"|\b(?:Handle|HandleFunc)\s*\("
    r"|\b(?:re_)?path\(\s*[rRfFbBuU]{0,2}[\"']"
    r"|\bRoute::"
    r"|\bMap(?:Get|Post|Put|Patch|Delete)\s*[(<]"
)
RAILS_ROUTE_RE = re.compile(
    r"\s*(?:resources?\b|(?:get|post|put|patch|delete|match)\b\s*\(?\s*[\"'])"
)
# Searched, not matched: a decorator, an attribute or a modifier may come first on the line.
EXPORT_RE = re.compile(r"\bexport\b|\bmodule\.exports\b|\bexports\.")
RUST_PUBLIC_RE = re.compile(r"\bpub\b")
GO_PUBLIC_RE = re.compile(
    r"\s*(?:func\s+(?:\([^)]*\)\s*)?[A-Z]|type\s+[A-Z]|[A-Z]\w*\s+(?:struct|interface)\b)"
)
PUBLIC_RE = re.compile(r"\bpublic\b")
PYTHON_PUBLIC_RE = re.compile(r"\s*(?:(?:async\s+)?def|class)\s+(?!_)\w")
RUBY_DEF_RE = re.compile(r"\bdef\s+(?!(?:self\.)?_)[^\s_]")
RUBY_CLASS_RE = re.compile(r"(?:^|;)\s*class\s+(?:::)?[A-Za-z]")
KOTLIN_DECLARATION_RE = re.compile(r"\b(?:fun|class|object|interface)\b")

# --- passes 4 and 5 -----------------------------------------------------------------------

CONCURRENCY_RE = re.compile(
    r"[Tt]hread|[Mm]utex|\b[Ll]ock|Lock\b|_lock\b|[Aa]tomic|\basync\b|\bawait\b|asyncio"
    r"|multiprocessing|subprocess|[Cc]oncurren|[Pp]arallel|[Ss]emaphore|\bchan\b|[Cc]hannel"
    r"|goroutine|synchroniz|volatile|[Ss]ingleton|runBlocking|GlobalScope|Dispatch"
    r"|[Cc]oroutine|\bsuspend\b|Promise\b|[Ww]orker|Executor|Future\b|\bspawn|\bactor\b"
    r"|\bArc\b|RefCell|\bstatic\b|\bglobal\b|\b[Ss]hared\b|mutable[A-Z]|@@|\bflock\b"
    r"|@(?:Service|Component|Controller|RestController|Bean|Repository)\b"
    r"|Sync\(|JSON\.(?:parse|stringify)"
)
# Module-level mutable state and singletons. The Python, script and Swift patterns match at
# column 0 only; the Ruby one at any indentation; the Kotlin and Scala one is searched.
PYTHON_STATE_RE = re.compile(
    r"[A-Za-z_]\w*[ \t]*(?::[^=]{0,200})?=[ \t]*(?:\[|\{|[\w.]{1,200}\()"
)
SCRIPT_STATE_RE = re.compile(
    r"(?:export[ \t]+)?(?:(?:let|var)\b"
    r"|const\b[^=]{1,200}=[ \t]*(?:\[|\{|new[ \t]+(?:Weak)?(?:Map|Set|Array)\b))"
)
SWIFT_STATE_RE = re.compile(r"(?:(?:private|public|fileprivate|internal)[ \t]+)?var\b")
KOTLIN_STATE_RE = re.compile(r"\b(?:var|object)\b")
KOTLIN_STATE_EXTENSIONS = frozenset((".kt", ".kts", ".scala"))
# A global variable, or a constant that holds a collection or a new object.
RUBY_STATE_RE = re.compile(
    r"[ \t]*(?:\$\w+[ \t]*="
    r"|[A-Z]\w*[ \t]*(?:\|\|)?=[ \t]*(?:\[|\{|(?:::)?[A-Z][\w:]{0,200}\.new\b))"
)
SHELL_BACKGROUND_RE = re.compile(r"(?<!&)&[ \t]*$|\bwait\b")

WIRING_RE = re.compile(
    r"(?i:middleware|interceptor|pool|default|builder|config|settings|options|transaction"
    r"|normali[sz])"
    # Input normalisation: any method or function call with one of these words in its name, and
    # a method passed by reference ("::name", "&:name").
    r"|(?:\.|::|&:)\w{0,40}(?i:lower|upper|trim|strip|split)"
    r"|(?i:lower|upper|trim|strip|split)\w{0,40}\("
    r"|(?:\.|::|&:)(?:casefold|downcase|upcase|Fields)\b|\bexplode\("
    r"|\basync\b|\.use\(|__init__|\bconstructor\b|\bfunc New|getenv|environ\b|process\.env"
    r"|\bdef[ \t]+\w{1,100}\([^)=]{0,200}="
)

# Parameter defaults that WIRING_RE does not see. An indented line of a multi-line signature,
# matched at column 0 only; it counts when it ends in a comma.
PARAMETER_LINE_RE = re.compile(r"[ \t]+\w{1,100}\??[ \t]*(?::[^=]{0,200})?=(?![=>])")
# Python: an indented "name: annotation = value" line, with or without a final comma. The
# one-line clauses "else:", "try:", "finally:" and "except:" have that shape and are left out.
ANNOTATED_DEFAULT_RE = re.compile(
    r"[ \t]+(?!(?:else|try|finally|except)\b)\w{1,100}[ \t]*:[ \t]*[^= \t][^=]{0,200}(?<![!<>])=(?!=)"
)
# JavaScript and TypeScript: "??", "||" before a literal, and a default between parentheses.
SCRIPT_DEFAULT_RE = re.compile(
    r"\?\?"
    r"|\|\|=?[ \t]{0,20}(?:[-+]?\d|[\"'`\[{]|(?:true|false|null|undefined)\b)"
    r"|\bfunction\b[^()]{0,200}\([^()=;]{0,200}(?<![!<>])=(?![=>])"
    r"|\([^()=;]{0,200}(?<![!<>])=(?![=>])[^();]{0,200}\)[ \t]{0,20}(?::[^=();{]{0,100})?"
    r"(?:=>|\{)"
)

# The other languages with parameter defaults. A declaration cannot always be told from a
# statement here, so some statements count too, by design.
# Kotlin, Swift and Scala: "name: Type = value". A named argument of a call has no ":".
TYPED_DEFAULT_RE = re.compile(r"\w[ \t]{0,20}\??:[^:;]{0,200}?(?<![!<>=])=(?![=>])")
# PHP, C# and C++: "=" after "(" or "," ...
PAREN_DEFAULT_RE = re.compile(r"[(,][^(),=;]{0,200}(?<![!<>=+\-*/.%&|^])=(?![=>])")
# ... or, one parameter per line, a line with "=" that does not end in ";" ...
OPEN_DEFAULT_RE = re.compile(r"[^=;]{0,300}(?<![!<>=+\-*/.%&|^])=(?![=>])")
# ... or that closes a parenthesis it did not open.
CLOSING_DEFAULT_RE = re.compile(
    r"(?<![!<>=+\-*/.%&|^])=(?![=>])[^();=]{0,200}\)[ \t]{0,20};"
)
LOOP_OR_BRANCH_RE = re.compile(r"[ \t}]*(?:for|foreach|while|if|elseif|else)\b")
# Ruby: positional and keyword defaults of a "def", or a keyword default on its own line.
RUBY_DEFAULT_RE = re.compile(
    r"\bdef[ \t]+[\w.?!]{1,100}[ \t(][^#]{0,200}?(?:=|\w:[ \t]{0,20}[^ \t,):])"
    r"|^[ \t]+\w{1,100}:[ \t]{0,20}[^ \t,#][^#]{0,200},[ \t]{0,20}(?:#|$)"
)
SHELL_DEFAULT_RE = re.compile(r"\$\{\w{1,100}:?[-=]")
TYPED_EXTENSIONS = frozenset((".kt", ".kts", ".swift", ".scala"))
STATEMENT_EXTENSIONS = frozenset((".php", ".cs", ".cc", ".cpp"))

PASS4_SKIP = "skip — no concurrency or shared state in the changed files"
PASS5_SKIP = "skip — no wiring, default or normalisation code in the changed files"


class LevelError(Exception):
    """A problem that makes the review full; str(exc) is the reason."""


class Options(NamedTuple):
    """The validated options of the ``level`` command."""

    max_lines: int
    critical_paths: Tuple[str, ...]


class Change(NamedTuple):
    """One changed file. A documentation file carries its path only."""

    path: str                    # repository-relative
    added: Tuple[str, ...]       # an untracked file: every line
    removed: Tuple[str, ...]
    content: str                 # post-change text, "" for a deleted file


class Decision(NamedTuple):
    """The review level, its reasons and, at standard, the verdicts of passes 4 and 5."""

    level: str                   # "standard" | "full"
    reasons: Tuple[str, ...]     # at least one
    pass4: Optional[str]         # "run — <why>" | "skip — <why>"; None at full
    pass5: Optional[str]


def _full(*reasons: str) -> Decision:
    """Return a full Decision with ``reasons``.

    Validates:  none -- internal, reasons from decide and _level
    Fails with: never raises
    Invariants: pure; passes 4 and 5 are None
    """
    return Decision("full", reasons, None, None)


def _escape(path: str) -> str:
    """Return ``path`` with every non-printable character escaped, so it stays on one line.

    Validates:  none -- internal, any string
    Fails with: never raises
    Invariants: pure
    """
    return "".join(
        char if char.isprintable() else char.encode("unicode_escape").decode("ascii")
        for char in path
    )


# --- options and classifiers --------------------------------------------------------------

def parse_options(text: str) -> Options:
    """Parse and validate the options JSON.

    Validates:  text -> a JSON object; keys only max_lines and critical_paths; max_lines an integer
                of 1 or more (a bool is not one); critical_paths a list of strings that are not
                blank, each repository-relative: no surrounding whitespace, no leading "/" or "./"
                and no ".." segment
    Fails with: any violation -> LevelError, whose reason never holds a value
    Invariants: pure
    """
    try:
        data = json.loads(text)
    except (ValueError, RecursionError):
        raise LevelError("invalid options: not a JSON object") from None
    if not isinstance(data, dict):
        raise LevelError("invalid options: not a JSON object")
    if set(data) - {"max_lines", "critical_paths"}:
        raise LevelError("invalid options: unknown key")
    max_lines = data.get("max_lines", DEFAULT_MAX_LINES)
    if type(max_lines) is not int or max_lines < 1:
        raise LevelError("invalid options: max_lines is not an integer of 1 or more")
    paths = data.get("critical_paths", [])
    if not isinstance(paths, list) or not all(
        isinstance(entry, str) and entry.strip() for entry in paths
    ):
        raise LevelError("invalid options: critical_paths is not a list of non-empty strings")
    if any(
        entry != entry.strip() or entry.startswith(("/", "./")) or ".." in entry.split("/")
        for entry in paths
    ):
        raise LevelError(
            "invalid options: critical_paths has an entry that is not repository-relative"
        )
    return Options(max_lines, tuple(paths))


def is_documentation(path: str) -> bool:
    """Tell whether ``path`` is a documentation file, which the review does not read.

    Validates:  none -- internal, a repository-relative path from git
    Fails with: never raises
    Invariants: pure; names and extensions are case-sensitive
    """
    parts = path.split("/")
    stem, extension = os.path.splitext(parts[-1])
    if stem in DOC_NAMES and (not extension or extension in DOC_EXTENSIONS):
        return True
    return len(parts) > 1 and parts[0] in DOC_ROOTS and extension in DOC_EXTENSIONS


def is_test(path: str) -> bool:
    """Tell whether ``path`` is a test file, exempt from the content rules.

    Validates:  none -- internal, a repository-relative path from git
    Fails with: never raises
    Invariants: pure
    """
    parts = path.split("/")
    return any(part in TEST_FOLDERS for part in parts[:-1]) or any(
        fnmatch.fnmatchcase(parts[-1], pattern) for pattern in TEST_NAMES
    )


def matches_critical(path: str, entries: Sequence[str]) -> bool:
    """Tell whether ``path`` matches a ``critical_paths`` entry.

    Validates:  none -- internal, entries validated by parse_options
    Fails with: never raises
    Invariants: pure; ``*`` also matches ``/``; every entry also matches everything below
                it, with or without a final ``/``; a leading ``**/`` also matches at the
                root
    """
    for entry in entries:
        variants = [entry, entry[3:]] if entry.startswith("**/") else [entry]
        for variant in variants:
            # "**/" leaves "" at the root, which matches every path.
            below = variant.rstrip("/") + "/*" if variant else "*"
            if fnmatch.fnmatchcase(path, variant) or fnmatch.fnmatchcase(path, below):
                return True
    return False


# --- collecting the diff ------------------------------------------------------------------

def _git(args: Sequence[str], cwd: Optional[str], deadline: float,
         env: Optional[Dict[str, str]] = None) -> bytes:
    """Run one git command that leaves the repository unchanged and return its output.

    Validates:  none -- internal, arguments built by collect and its helpers
    Fails with: no git, a non-zero exit, the deadline passed or more than MAX_DIFF_BYTES of output
                -> LevelError
    Invariants: takes no optional lock; runs no fsmonitor; an index is written only where env
                points GIT_INDEX_FILE, at the private copy of collect
    """
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise LevelError("git time budget exceeded")
    command = [
        "git", "--no-optional-locks", "-c", "core.fsmonitor=false",
        # A split index would be written into the repository.
        "-c", "core.splitIndex=false",
    ]
    try:
        with subprocess.Popen(
            command + list(args), cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, env=env,
        ) as process:
            assert process.stdout is not None
            timer = threading.Timer(remaining, process.kill)
            timer.start()
            try:
                output = process.stdout.read(MAX_DIFF_BYTES + 1)
                if len(output) > MAX_DIFF_BYTES:
                    process.kill()
                    raise LevelError("git output too large")
                code = process.wait()
            finally:
                timer.cancel()
    except OSError:
        raise LevelError("git failed: cannot run git") from None
    if time.monotonic() >= deadline:
        raise LevelError("git time budget exceeded")
    if code != 0:
        raise LevelError(f"git failed: {args[0]}")
    return output


def _private_index(top: str, directory: str, deadline: float) -> Dict[str, str]:
    """Copy the index into ``directory``, refresh the copy and return the git environment.

    "git diff" lists a file with only new timestamps as changed until the index is
    refreshed, and it refreshes by rewriting the index, which --no-optional-locks does
    not stop.

    Validates:  none -- internal, arguments from collect
    Fails with: a failed git command or an index that cannot be copied -> LevelError
    Invariants: writes the index copy in directory and nothing in the repository; no index to copy
                is not an error
    """
    output = _git(["rev-parse", "--git-path", "index"], top, deadline)
    source = os.path.join(top, os.fsdecode(output.rstrip(b"\r\n")))
    copy = os.path.join(directory, "index")
    try:
        # copy2 keeps the modification time, which git needs to spot racy entries.
        shutil.copy2(source, copy)
    except FileNotFoundError:
        pass                        # no index yet: git reads the missing copy the same way
    except OSError:
        raise LevelError("git failed: cannot copy the index") from None
    env = dict(os.environ, GIT_INDEX_FILE=copy)
    _git(["update-index", "-q", "--unmerged", "--refresh"], top, deadline, env)
    return env


def _diff(base: str, top: str, deadline: float, env: Dict[str, str],
          *formats: str) -> bytes:
    """Return the output of ``git diff`` against ``base`` in the given ``formats``.

    Validates:  none -- internal, base validated by collect
    Fails with: see _git -> LevelError
    Invariants: writes nothing in the repository (see _git); no external diff, textconv or
                rename detection
    """
    return _git(
        ["diff", "--no-ext-diff", "--no-textconv", "--no-renames", "--no-color",
         "--no-relative", "--ignore-submodules=none", *formats, base, "--"],
        top, deadline, env,
    )


def _raw_entries(output: bytes) -> List[Tuple[str, str, str, str]]:
    """Parse ``--raw -z`` output into ``(old mode, new mode, status, path)``.

    Validates:  none -- internal, output of git
    Fails with: a header that is not ASCII or not five fields -> ValueError
    Invariants: pure
    """
    fields = output.split(b"\0")[:-1]
    entries = []
    for header, path in zip(fields[::2], fields[1::2]):
        old_mode, new_mode, _, _, status = header.decode("ascii").lstrip(":").split(" ")
        entries.append((old_mode, new_mode, status, os.fsdecode(path)))
    return entries


def _numstat(output: bytes) -> Dict[str, Optional[Tuple[int, int]]]:
    """Parse ``--numstat -z`` output into ``{path: (added, removed)}``, None for binary.

    Validates:  none -- internal, output of git
    Fails with: a record without three fields or a count that is not a number -> ValueError
    Invariants: pure
    """
    counts: Dict[str, Optional[Tuple[int, int]]] = {}
    for record in output.split(b"\0")[:-1]:
        added, removed, path = record.split(b"\t", 2)
        counts[os.fsdecode(path)] = None if added == b"-" else (int(added), int(removed))
    return counts


def _patch_sections(output: bytes) -> List[Tuple[List[bytes], List[bytes]]]:
    """Return the ``(added, removed)`` lines of each file section of a patch, in order.

    Hunks are consumed by the counts of their ``@@`` line, so a removed line that starts
    with ``--`` is not read as a header.

    Validates:  none -- internal, output of git
    Fails with: a hunk header that does not parse or precedes every file section, or a patch that
                ends inside a hunk -> LevelError
    Invariants: pure
    """
    sections: List[Tuple[List[bytes], List[bytes]]] = []
    old = new = 0
    for line in output.split(b"\n"):
        if old > 0 or new > 0:
            mark, text = line[:1], line[1:]
            if mark == b"+":
                sections[-1][0].append(text)
                new -= 1
            elif mark == b"-":
                sections[-1][1].append(text)
                old -= 1
            elif mark != b"\\":
                old -= 1
                new -= 1
        elif line.startswith(b"diff --git "):
            sections.append(([], []))
        elif line.startswith(b"@@ "):
            match = HUNK_RE.match(line)
            if not match or not sections:
                raise LevelError("git diff output not understood")
            old = int(match.group(1) or 1)
            new = int(match.group(2) or 1)
    if old > 0 or new > 0:
        raise LevelError("git diff output not understood")
    return sections


def _read_file(top: str, path: str) -> bytes:
    """Read a changed file of the working tree, checking its type without following links.

    Validates:  none -- internal, path from git
    Fails with: symlink, directory or other special file, unreadable file or more than
                MAX_FILE_BYTES -> LevelError
    Invariants: read-only; reads at most MAX_FILE_BYTES plus one
    """
    full_path = os.path.join(top, path)
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        mode = os.lstat(full_path).st_mode
        if stat.S_ISLNK(mode):
            raise LevelError(f"symlink: {_escape(path)}")
        if stat.S_ISDIR(mode):
            raise LevelError(f"submodule or nested repository: {_escape(path)}")
        if not stat.S_ISREG(mode):
            raise LevelError(f"unreadable file: {_escape(path)}")
        with os.fdopen(os.open(full_path, flags), "rb") as handle:
            data = handle.read(MAX_FILE_BYTES + 1)
    except OSError:
        raise LevelError(f"unreadable file: {_escape(path)}") from None
    if len(data) > MAX_FILE_BYTES:
        raise LevelError(f"larger than 1 MB: {_escape(path)}")
    return data


def _text(data: bytes, path: str) -> str:
    """Decode the bytes of a changed file.

    Validates:  data -> no NUL byte, UTF-8 (a leading byte order mark is dropped)
    Fails with: binary or non-UTF-8 data -> LevelError
    Invariants: pure
    """
    if b"\0" in data:
        raise LevelError(f"binary file: {_escape(path)}")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise LevelError(f"not UTF-8: {_escape(path)}") from None


def _lines(lines: Sequence[bytes], path: str) -> Tuple[str, ...]:
    """Decode the added or removed lines of one file.

    Validates:  lines -> at most MAX_FILE_BYTES plus one with their newlines; each line -> see
                _text
    Fails with: too large, binary or non-UTF-8 -> LevelError
    Invariants: pure
    """
    if sum(len(line) + 1 for line in lines) > MAX_FILE_BYTES + 1:
        raise LevelError(f"larger than 1 MB: {_escape(path)}")
    return tuple(_text(line, path) for line in lines)


def _bounded_reader(top: str) -> Callable[[str], bytes]:
    """Return _read_file for ``top`` with one running total over every file it reads.

    Validates:  none -- internal
    Fails with: nothing; the returned reader raises LevelError
    Invariants: reads nothing itself; each reader has its own total
    """
    total = 0

    def read(path: str) -> bytes:
        """Read one changed file and add its size to the total.

        Validates:  none -- internal, path from git
        Fails with: see _read_file, or more than MAX_DIFF_BYTES in total -> LevelError
        Invariants: read-only for files; adds to total even when the total is then too large
        """
        nonlocal total
        data = _read_file(top, path)
        total += len(data)
        if total > MAX_DIFF_BYTES:
            raise LevelError("changed files too large")
        return data

    return read


def _tracked(base: str, top: str, deadline: float, env: Dict[str, str],
             read: Callable[[str], bytes]) -> List[Change]:
    """Return the changes of the tracked files against ``base``.

    Validates:  entries -> no submodule, status A, M, D or T; outside documentation no symlink and
                no binary file; raw, numstat and patch output pair up
    Fails with: a violation, a failed git command or a file that read or the decoding refuses ->
                LevelError; git output that does not parse -> ValueError
    Invariants: writes nothing in the repository; a documentation file carries its path only
    """
    entries = _raw_entries(_diff(base, top, deadline, env, "--raw", "-z"))
    counts = _numstat(_diff(base, top, deadline, env, "--numstat", "-z"))
    kept = []
    for old_mode, new_mode, status, path in entries:
        if "160000" in (old_mode, new_mode):
            raise LevelError(f"submodule: {_escape(path)}")
        if status not in ("A", "M", "D", "T"):
            raise LevelError(f"unmerged or unknown change: {_escape(path)}")
        if not is_documentation(path):
            if "120000" in (old_mode, new_mode):
                raise LevelError(f"symlink: {_escape(path)}")
            if path in counts and counts[path] is None:
                raise LevelError(f"binary file: {_escape(path)}")
        kept.append((status, path))

    sections = _patch_sections(
        _diff(base, top, deadline, env, "-p", "-U0", "--inter-hunk-context=0",
              "--submodule=short")
    )
    mismatch = "git diff output does not pair up"
    # A type change has two patch sections; only a documentation file can get here with one.
    expected = [path for status, path in kept for _ in range(2 if status == "T" else 1)]
    if [path for _, path in kept] != list(counts) or len(sections) != len(expected):
        raise LevelError(mismatch)

    changes = []
    remaining = iter(sections)
    for status, path in kept:
        added, removed = next(remaining)
        if status == "T":
            next(remaining)
        if is_documentation(path):
            changes.append(Change(path, (), (), ""))
            continue
        if counts[path] != (len(added), len(removed)):
            raise LevelError(mismatch)
        content = "" if status == "D" else _text(read(path), path)
        changes.append(Change(path, _lines(added, path), _lines(removed, path), content))
    return changes


def _untracked(top: str, deadline: float, env: Dict[str, str],
               read: Callable[[str], bytes]) -> List[Change]:
    """Return the untracked files that git does not ignore, every line of each as added.

    Validates:  entries -> no nested repository
    Fails with: a nested repository, a failed git command or a file that read or the decoding
                refuses -> LevelError
    Invariants: writes nothing in the repository; a documentation file is not read
    """
    output = _git(["ls-files", "-z", "--others", "--exclude-standard"], top, deadline, env)
    changes = []
    for name in output.split(b"\0")[:-1]:
        path = os.fsdecode(name)
        if path.endswith("/"):
            raise LevelError(f"submodule or nested repository: {_escape(path)}")
        if is_documentation(path):
            changes.append(Change(path, (), (), ""))
            continue
        content = _text(read(path), path)
        lines = content.split("\n")
        if lines[-1] == "":
            lines.pop()
        changes.append(Change(path, tuple(lines), (), content))
    return changes


def collect(base: str, options: Options) -> List[Change]:
    """Return the changes of the whole working tree against ``base``, in path order.

    Validates:  base -> 7 to 64 hex digits that git resolves to a commit; the current directory ->
                inside a git working tree
    Fails with: invalid baseline, a git failure, an unmerged or unknown change, diff output that is
                not understood or does not pair up, or a changed non-documentation file that is a
                symlink, a submodule, binary, not UTF-8, unreadable or larger than 1 MB, or more
                than MAX_DIFF_BYTES of file content read in total -> LevelError (a submodule fails
                whatever its name); any other exception is unexpected and left to the catch-all of
                _level
    Invariants: writes nothing in the repository (the index is refreshed in a temporary copy); runs
                no external diff, textconv or fsmonitor; git calls share a budget of GIT_BUDGET_S
                seconds
    """
    if not BASE_RE.fullmatch(base):
        raise LevelError("invalid baseline: not a commit sha")
    deadline = time.monotonic() + GIT_BUDGET_S
    top = os.fsdecode(_git(["rev-parse", "--show-toplevel"], None, deadline).rstrip(b"\r\n"))
    try:
        _git(["rev-parse", "--verify", "--quiet", base + "^{commit}"], top, deadline)
    except LevelError:
        raise LevelError("invalid baseline: not a commit of this repository") from None
    with tempfile.TemporaryDirectory() as directory:
        env = _private_index(top, directory, deadline)
        read = _bounded_reader(top)
        changes = _tracked(base, top, deadline, env, read)
        changes += _untracked(top, deadline, env, read)
    return sorted(changes, key=lambda change: change.path)


# --- deciding -----------------------------------------------------------------------------

def _words(text: str) -> List[str]:
    """Split ``text`` into lower-case words, camelCase included.

    Validates:  none -- internal
    Fails with: never raises
    Invariants: pure
    """
    return [word.lower() for word in WORD_RE.findall(text)]


def _has_sensitive_word(text: str, vocabulary: frozenset) -> bool:
    """Tell whether ``text`` holds a word of ``vocabulary`` or a sensitive pair.

    Validates:  none -- internal
    Fails with: never raises
    Invariants: pure
    """
    words = _words(text)
    # The unsplit runs catch names that camelCase would cut apart, such as PayPal and OAuth.
    return (
        not vocabulary.isdisjoint(words)
        or not vocabulary.isdisjoint(run.lower() for run in RUN_RE.findall(text))
        or any(pair in SENSITIVE_PAIRS for pair in zip(words, words[1:]))
    )


def _is_sensitive(change: Change) -> bool:
    """Rule 7: authentication, authorization, secrets, payments or migrations.

    Validates:  none -- internal, a collected Change
    Fails with: never raises
    Invariants: pure; the lines of a test file are not read
    """
    if change.path.endswith(".sql") or _has_sensitive_word(change.path, SENSITIVE_PATH_WORDS):
        return True
    return not is_test(change.path) and any(
        _has_sensitive_word(line, SENSITIVE_WORDS) for line in change.added + change.removed
    )


def _code_part(line: str) -> str:
    """Return ``line`` without leading comments, "" when the whole line is a comment.

    For the languages with "//" and "/* */" comments. A line that starts with "*" is taken as
    the inside of a block comment.

    Validates:  none -- internal, one line
    Fails with: never raises
    Invariants: pure
    """
    code = line.lstrip()
    if code.startswith(("/*", "*")):
        code = code.partition("*/")[2].lstrip()
    return "" if code.startswith("//") else code


def _is_public_line(line: str, extension: str) -> bool:
    """Tell whether ``line`` registers a route or declares a public symbol.

    Validates:  none -- internal, one line and its file extension
    Fails with: never raises
    Invariants: pure
    """
    if ROUTE_RE.search(line):
        return True
    if extension == ".py":
        return bool(PYTHON_PUBLIC_RE.match(line))
    if extension == ".rb":
        if RAILS_ROUTE_RE.match(line):
            return True
        if line.lstrip().startswith("#"):
            return False
        return bool(RUBY_CLASS_RE.search(line) or RUBY_DEF_RE.search(line))
    if extension == ".go":
        return bool(GO_PUBLIC_RE.match(_code_part(line)))
    if extension == ".rs":
        return bool(RUST_PUBLIC_RE.search(_code_part(line)))
    if extension in SCRIPT_EXTENSIONS:
        # TypeScript also declares public members.
        member = extension in (".ts", ".tsx") and PUBLIC_RE.search(line)
        return bool(EXPORT_RE.search(_code_part(line)) or member)
    if extension in (".kt", ".kts"):
        code = _code_part(line)
        declaration = KOTLIN_DECLARATION_RE.search(code)
        if declaration and "private" not in code[:declaration.start()].split():
            return True
    return extension in PUBLIC_KEYWORD_EXTENSIONS and bool(PUBLIC_RE.search(line))


def _is_contract(change: Change) -> bool:
    """Rule 8: a contract file or path, a route or a public declaration.

    Validates:  none -- internal, a collected Change
    Fails with: never raises
    Invariants: pure; the lines of a test file are not read
    """
    if change.path.endswith(CONTRACT_SUFFIXES):
        return True
    if not CONTRACT_PATH_WORDS.isdisjoint(_words(change.path)):
        return True
    extension = os.path.splitext(change.path)[1]
    return not is_test(change.path) and any(
        _is_public_line(line, extension) for line in change.added + change.removed
    )


def _has_shared_state(change: Change) -> bool:
    """Pass 4: concurrency or shared state in the post-change content or a removed line.

    Validates:  none -- internal
    Fails with: never raises
    Invariants: pure
    """
    extension = os.path.splitext(change.path)[1]
    state_re = {
        ".py": PYTHON_STATE_RE, ".rb": RUBY_STATE_RE, ".swift": SWIFT_STATE_RE,
    }.get(extension)
    if extension in SCRIPT_EXTENSIONS:
        state_re = SCRIPT_STATE_RE
    return any(
        CONCURRENCY_RE.search(line)
        or (state_re is not None and state_re.match(line))
        or (extension in KOTLIN_STATE_EXTENSIONS and KOTLIN_STATE_RE.search(line))
        or (extension in (".sh", ".bash") and SHELL_BACKGROUND_RE.search(line))
        for line in change.content.split("\n") + list(change.removed)
    )


def _pass4(reviewable: Sequence[Change]) -> str:
    """Return the verdict of pass 4 for the ``reviewable`` files.

    Validates:  none -- internal
    Fails with: never raises
    Invariants: pure; names the first file that runs the pass
    """
    for change in reviewable:
        if os.path.splitext(change.path)[1] in POINTER_EXTENSIONS:
            return f"run — Go, C or C++ pointers in {_escape(change.path)}"
        if _has_shared_state(change):
            return f"run — concurrency or shared state in {_escape(change.path)}"
    return PASS4_SKIP


def _has_parameter_default(line: str, extension: str) -> bool:
    """Pass 5: a parameter or constructor default, or a JavaScript or shell fallback.

    Validates:  none -- internal, one line and its file extension
    Fails with: never raises
    Invariants: pure
    """
    if extension in TYPED_EXTENSIONS:
        return bool(TYPED_DEFAULT_RE.search(line))
    if extension in STATEMENT_EXTENSIONS:
        if CLOSING_DEFAULT_RE.search(line):
            return True
        if LOOP_OR_BRANCH_RE.match(line):
            return False
        return bool(PAREN_DEFAULT_RE.search(line)
                    or (OPEN_DEFAULT_RE.match(line) and not line.rstrip().endswith(";")))
    if extension == ".rb":
        return bool(RUBY_DEFAULT_RE.search(line))
    if extension in (".sh", ".bash"):
        return bool(SHELL_DEFAULT_RE.search(line))
    script = extension in SCRIPT_EXTENSIONS
    if extension == ".py" and ANNOTATED_DEFAULT_RE.match(line):
        return True
    if script and SCRIPT_DEFAULT_RE.search(line):
        return True
    return (
        (script or extension == ".py")
        and bool(PARAMETER_LINE_RE.match(line))
        # The comma may be followed by a comment.
        and (line.rstrip().endswith(",")
             or line.split("//" if script else "#", 1)[0].rstrip().endswith(","))
    )


def _pass5(reviewable: Sequence[Change]) -> str:
    """Return the verdict of pass 5 for the ``reviewable`` files.

    Validates:  none -- internal
    Fails with: never raises
    Invariants: pure; names the first file that runs the pass
    """
    for change in reviewable:
        lines = change.content.split("\n") + list(change.removed)
        extension = os.path.splitext(change.path)[1]
        if any(WIRING_RE.search(line) or _has_parameter_default(line, extension)
               for line in lines):
            return f"run — wiring, default or normalisation code in {_escape(change.path)}"
    return PASS5_SKIP


def decide(changes: Sequence[Change], options: Options) -> Decision:
    """Apply rule 2 and rules 4 to 8 to the collected changes; rules 1 and 3 are collect's.

    Validates:  none -- internal, inputs validated by main
    Fails with: never raises
    Invariants: pure; one reason per rule that applies; passes 4 and 5 only at standard
    """
    if not changes:
        return _full("empty diff")
    code = [change for change in changes if not is_documentation(change.path)]
    changed_lines = sum(len(change.added) + len(change.removed) for change in code)
    reasons = []

    def first(label: str, candidates: Sequence[Change],
              applies: Callable[[Change], bool]) -> None:
        """Add one reason that names the first of ``candidates`` the rule applies to.

        Validates:  none -- internal, arguments from decide
        Fails with: whatever applies raises; the rules that decide passes raise nothing
        Invariants: appends at most one entry to reasons
        """
        for change in candidates:
            if applies(change):
                reasons.append(f"{label}: {_escape(change.path)}")
                return

    first("unknown language", code,
          lambda change: os.path.splitext(change.path)[1] not in LANGUAGES)
    if changed_lines > options.max_lines:
        reasons.append(f"max_lines: {changed_lines} changed lines, limit {options.max_lines}")
    first("critical_paths", changes,
          lambda change: matches_critical(change.path, options.critical_paths))
    first("authentication, authorization, secrets, payments or migrations", code,
          _is_sensitive)
    first("public contract", code, _is_contract)
    if reasons:
        return _full(*reasons)
    reviewable = [change for change in code if not is_test(change.path)]
    return Decision(
        "standard",
        (f"no full trigger ({changed_lines} changed lines, limit {options.max_lines})",),
        _pass4(reviewable),
        _pass5(reviewable),
    )


def render(decision: Decision) -> str:
    """Return the output of the ``level`` command, one item per line.

    Validates:  none -- internal, inputs validated by main
    Fails with: never raises
    Invariants: pure; paths inside the reasons are already escaped
    """
    lines = [f"level: {decision.level}"]
    lines += [f"reason: {reason}" for reason in decision.reasons]
    if decision.pass4 is not None:
        lines.append(f"pass 4: {decision.pass4}")
    if decision.pass5 is not None:
        lines.append(f"pass 5: {decision.pass5}")
    return "".join(line + "\n" for line in lines)


def _level(args: Sequence[str]) -> int:
    """Read the options from stdin, print the level and return EXIT_OK.

    Validates:  args -> exactly ``--base <sha>``; stdin -> see parse_options, at most
                MAX_OPTIONS_BYTES of UTF-8
    Fails with: never fails: every problem prints level: full with a reason
    Invariants: changes nothing in the repository; never prints a diff line; prints no
                configuration value except max_lines, as the limit of the output format (spec 3.4)
    """
    try:
        if len(args) != 2 or args[0] != "--base":
            raise LevelError("invalid baseline: expected --base <sha>")
        data = sys.stdin.buffer.read(MAX_OPTIONS_BYTES + 1)
        if len(data) > MAX_OPTIONS_BYTES:
            raise LevelError("invalid options: too large")
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            raise LevelError("invalid options: not UTF-8") from None
        options = parse_options(text)
        decision = decide(collect(args[1], options), options)
    except LevelError as error:
        decision = _full(str(error))
    except Exception as error:      # the review must not fail; only the class name is safe
        decision = _full(f"unexpected error: {type(error).__name__}")
    sys.stdout.buffer.write(render(decision).encode("utf-8"))
    sys.stdout.flush()
    return EXIT_OK


# --- self-test ----------------------------------------------------------------------------

PLAIN = "def _double(x):\n    return x * 2\n"
PLAIN_AFTER = "def _double(x):\n    return x + x\n"


def _write(files: Dict[str, object]) -> None:
    """Write ``{path: str or bytes}`` below the current directory; None deletes the file.

    Validates:  none -- internal, self-test files
    Fails with: a failed remove, folder creation or write -> OSError
    Invariants: makes missing folders
    """
    for path, content in files.items():
        if content is None:
            os.remove(path)
            continue
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "wb") as handle:
            handle.write(content.encode("utf-8") if isinstance(content, str) else content)


def _run_git(*args: str) -> str:
    """Run git in the current directory and return its stripped output.

    Validates:  none -- internal, self-test arguments
    Fails with: OSError, subprocess.SubprocessError, UnicodeDecodeError
    Invariants: bounded by GIT_BUDGET_S seconds; a non-zero exit raises
    """
    return subprocess.run(
        ["git", *args], check=True, capture_output=True, timeout=GIT_BUDGET_S,
    ).stdout.decode("utf-8").strip()


def _commit() -> str:
    """Commit everything in the current repository and return the commit sha.

    Validates:  none -- internal
    Fails with: OSError, subprocess.SubprocessError, UnicodeDecodeError
    Invariants: commits even when nothing changed
    """
    _run_git("add", "-A")
    _run_git("commit", "-qm", "base", "--allow-empty")
    return _run_git("rev-parse", "HEAD")


def _repo(directory: str, files: Dict[str, object]) -> str:
    """Create a repository with ``files`` committed, enter it and return the commit sha.

    Validates:  none -- internal, self-test files
    Fails with: OSError, subprocess.SubprocessError, UnicodeDecodeError
    Invariants: works in a new repository below directory and leaves the current directory in it
    """
    os.chdir(tempfile.mkdtemp(dir=directory))
    _run_git("init", "-q")
    _write(files)
    return _commit()


def _call(args: List[str], stdin: bytes = b"{}") -> Tuple[int, List[str], str]:
    """Run ``main(args)`` and return ``(exit code, stdout lines, stderr)``.

    Validates:  none -- internal, self-test arguments
    Fails with: whatever main raises (OSError)
    Invariants: restores sys.stdin, stdout and stderr
    """
    raw = io.BytesIO()
    out = io.TextIOWrapper(raw, encoding="utf-8")
    err = io.StringIO()
    saved = sys.stdin
    sys.stdin = io.TextIOWrapper(io.BytesIO(stdin), encoding="utf-8")
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(args)
            out.flush()
    finally:
        sys.stdin = saved
    return code, raw.getvalue().decode("utf-8").split("\n")[:-1], err.getvalue()


def _output(base: str, options: str = "{}") -> List[str]:
    """Run ``level`` against ``base`` and return its output lines.

    Validates:  none -- internal, self-test arguments
    Fails with: a non-zero exit -> AssertionError; OSError from main
    Invariants: changes nothing in the repository
    """
    code, lines, _ = _call(["level", "--base", base], options.encode("utf-8"))
    assert code == EXIT_OK, f"exit {code}"
    return lines


def _after(directory: str, base: Dict[str, object], after: Dict[str, object],
           options: str = "{}") -> List[str]:
    """Commit ``base``, apply ``after`` and return the output lines of ``level``.

    Validates:  none -- internal, self-test files
    Fails with: AssertionError, OSError, subprocess.SubprocessError, UnicodeDecodeError
    Invariants: works in a new repository below directory and leaves the current directory in it
    """
    sha = _repo(directory, base)
    _write(after)
    return _output(sha, options)


def _expect_full(lines: List[str], *reasons: str) -> None:
    """Assert a full output with one reason per prefix of ``reasons``, in order.

    Validates:  none -- internal
    Fails with: a mismatch -> AssertionError; no lines at all -> IndexError
    Invariants: pure
    """
    assert lines[0] == "level: full" and len(lines) == 1 + len(reasons), lines
    for line, reason in zip(lines[1:], reasons):
        assert line.startswith("reason: " + reason), lines


def _expect_standard(lines: List[str], pass4: str = "", pass5: str = "") -> None:
    """Assert a standard output whose pass lines start with ``pass4`` and ``pass5``.

    Validates:  none -- internal
    Fails with: a mismatch -> AssertionError
    Invariants: pure
    """
    assert len(lines) == 4 and lines[0] == "level: standard", lines
    assert lines[2].startswith("pass 4: " + pass4), lines
    assert lines[3].startswith("pass 5: " + pass5), lines


def _full_case(base: Dict[str, object], after: Dict[str, object], *reasons: str,
               options: str = "{}") -> Callable[[str], None]:
    """Return a case that expects a full output for the change from ``base`` to ``after``.

    Validates:  none -- internal, self-test files
    Fails with: nothing; the returned case raises AssertionError, IndexError, OSError,
                subprocess.SubprocessError, UnicodeDecodeError
    Invariants: makes no repository until the case runs
    """
    return lambda directory: _expect_full(_after(directory, base, after, options), *reasons)


def _standard_case(base: Dict[str, object], after: Dict[str, object], pass4: str = "",
                   pass5: str = "") -> Callable[[str], None]:
    """Return a case that expects a standard output for the change from ``base`` to ``after``.

    Validates:  none -- internal, self-test files
    Fails with: nothing; the returned case raises AssertionError, OSError,
                subprocess.SubprocessError, UnicodeDecodeError
    Invariants: makes no repository until the case runs
    """
    return lambda directory: _expect_standard(_after(directory, base, after), pass4, pass5)


def _line_case(line: str, reason: str, path: str = "a.py") -> Callable[[str], None]:
    """A case where adding ``line`` to ``path`` gives the one ``reason``.

    Validates:  none -- internal, self-test values
    Fails with: nothing; the returned case raises AssertionError, IndexError, OSError,
                subprocess.SubprocessError, UnicodeDecodeError
    Invariants: makes no repository until the case runs
    """
    return _full_case({path: PLAIN}, {path: PLAIN + line + "\n"}, reason)


def _each(*cases: Callable[[str], None]) -> Callable[[str], None]:
    """Return one case that runs ``cases`` in order.

    Validates:  none -- internal
    Fails with: nothing; the returned case raises what the cases raise
    Invariants: runs nothing itself
    """
    def run(directory: str) -> None:
        """Run every case in ``directory``.

        Validates:  none -- internal
        Fails with: whatever a case raises
        Invariants: the first failure stops the rest
        """
        for case in cases:
            case(directory)
    return run


SENSITIVE = "authentication, authorization, secrets, payments or migrations: "
CONTRACT = "public contract: "


# The example rows of spec 4.2.4: (extension, line, verdict), one verdict of one line.
PASS4_EXAMPLES = (
    (".py", "import threading", "run"),
    (".py", "fcntl.flock(handle, 2)", "run"),
    (".sh", "flock -n 9 || exit 1", "run"),
    (".py", "CACHE = {}", "run"),
    (".py", "    cache = {}", "skip"),
    (".ts", "let total = 0;", "run"),
    (".js", "const seen = new Set();", "run"),
    (".ts", "const limit = 3;", "skip"),
    (".swift", "var total = 0", "run"),
    (".swift", "fileprivate var cache: [String: Int] = [:]", "run"),
    (".swift", "    var total = 0", "skip"),
    (".swift", "let total = 0", "skip"),
    (".kt", "    var count = 0", "run"),
    (".scala", "object Registry", "run"),
    (".kt", "    val count = 0", "skip"),
    (".rb", "  ITEMS ||= []", "run"),
    (".rb", "$total = 0", "run"),
    (".rb", "LIMIT = 3", "skip"),
    (".sh", "sleep 1 &", "run"),
    (".sh", "make && make install", "skip"),
    (".java", "synchronized void add() {", "run"),
    (".go", "total := 0", "run"),
    (".c", "int total;", "run"),
    (".cpp", "int total = 0;", "run"),
    (".py", "session.commit()", "skip"),
)
PASS5_EXAMPLES = (
    (".py", "app.use(logger)", "run"),
    (".java", "this.pool = pool;", "run"),
    (".rs", "let y = x.to_lowercase();", "run"),
    (".py", "y = os.getenv(name)", "run"),
    (".py", "def retry(times=3):", "run"),
    (".py", "    timeout: int = 30", "run"),
    (".py", "    retries=3,", "run"),
    (".py", "    retries=3", "skip"),
    (".py", "timeout: int = 30", "skip"),
    (".ts", "const f = (a, b = 2) => a;", "run"),
    (".js", "x = a ?? b;", "run"),
    (".js", "if (a !== b) {", "skip"),
    (".kt", "private fun load(n: Int = 3)", "run"),
    (".swift", "init(retries: Int = 3)", "run"),
    (".scala", "private class Job(n: Int = 3)", "run"),
    (".php", "public function __construct($retries = 3)", "run"),
    (".cs", "    int retries = 3)", "run"),
    (".cpp", "       int b = 2);", "run"),
    (".cs", "for (int i = 0; i < n; i++) {", "skip"),
    (".py", "    else: x = 1", "skip"),
    (".go", "x := 1", "skip"),
    (".rs", "fn load(n: u32) {", "skip"),
    (".rb", "def load(retries: 3)", "run"),
    (".rb", "    retries: 3,", "run"),
    (".sh", ': "${RETRIES:-3}"', "run"),
    (".sh", 'echo "${HOME}"', "skip"),
    (".java", "    int a = 3;", "skip"),
    (".py", "session.commit()", "skip"),
)
RULE8_EXAMPLES = (
    (".py", "@app.get('/items')", "public"),
    (".go", 'http.HandleFunc("/items", h)', "public"),
    (".rb", "  resources :items", "public"),
    (".py", "    async def run(self):", "public"),
    (".py", "class Store:", "public"),
    (".py", "def _run():", "not public"),
    (".rb", "private def run", "public"),
    (".rb", "class Store", "public"),
    (".rb", "def _run", "not public"),
    (".go", "func (s *Store) Run() {", "public"),
    (".go", "    Reader interface {", "public"),
    (".go", "func run() {", "not public"),
    (".rs", "pub(crate) fn run() {}", "public"),
    (".rs", "fn run() {}", "not public"),
    (".ts", "export const limit = 3;", "public"),
    (".js", "module.exports = run;", "public"),
    (".ts", "  public run(): void {}", "public"),
    (".js", "  public run() {}", "not public"),
    (".ts", "// export const limit = 3;", "not public"),
    (".kt", "data class Item(val id: Int)", "public"),
    (".kt", "private fun run() = 1", "not public"),
    (".java", "  public int size;", "public"),
    (".java", "  int size;", "not public"),
    (".swift", "public func run()", "public"),
    (".swift", "func run()", "not public"),
    (".scala", "def run(): Unit", "not public"),
    (".cs", "    public int Size;", "public"),
    (".php", "public function run()", "public"),
    (".cpp", " public:", "public"),
    (".c", "int add(int a, int b);", "not public"),
    (".sh", "run() {", "not public"),
)


def _check_pass_examples(examples: Sequence[Tuple[str, str, str]],
                         verdict_of: Callable[[Sequence[Change]], str]) -> None:
    """Assert the verdict that each example line gets from ``verdict_of``.

    Validates:  none -- internal, the example tables
    Fails with: a wrong verdict -> AssertionError; whatever verdict_of raises
    Invariants: makes no file
    """
    for extension, line, verdict in examples:
        found = verdict_of([Change("f" + extension, (), (), line)]).split(" ", 1)[0]
        assert found == verdict, (extension, line, found)


def _case_options_defaults(directory: str) -> None:
    """The defaults apply to an empty options object.

    Validates:  none -- internal
    Fails with: AssertionError, IndexError, LevelError, OSError, subprocess.SubprocessError,
                UnicodeDecodeError
    Invariants: works in a new repository below directory and leaves the current directory in it
    """
    assert parse_options("{}") == Options(DEFAULT_MAX_LINES, ())
    lines = _after(directory, {"a.py": PLAIN}, {"a.py": PLAIN_AFTER})
    assert lines[1] == "reason: no full trigger (2 changed lines, limit 400)", lines


def _case_options_invalid(directory: str) -> None:
    """Invalid options inputs give a full level.

    Validates:  none -- internal
    Fails with: AssertionError, IndexError, LevelError, OSError, subprocess.SubprocessError,
                UnicodeDecodeError
    Invariants: works in a new repository below directory and leaves the current directory in it
    """
    sha = _repo(directory, {"a.py": PLAIN})
    _write({"a.py": PLAIN_AFTER})
    for text in ('', 'x', '[]', '{"other": 1}', '{"max_lines": true}', '{"max_lines": 0}',
                 '{"max_lines": "9"}', '{"critical_paths": "a"}', '{"critical_paths": [""]}',
                 '{"critical_paths": ["  "]}', '{"critical_paths": [1]}', "[" * 100000):
        _expect_full(_output(sha, text), "invalid options")
    for entry in (" src", "src ", "src\n", "/src", "./src", "..", "../src", "a/../b", "a/.."):
        _expect_full(
            _output(sha, json.dumps({"critical_paths": [entry]})),
            "invalid options: critical_paths has an entry that is not repository-relative",
        )
    assert parse_options('{"critical_paths": ["a..b/", ".github"]}').critical_paths
    secret = _output(sha, '{"max_lines": "s3cr3t-value"}')
    assert "s3cr3t" not in " ".join(secret), secret
    _expect_full(_call(["level", "--base", sha], b"\xff")[1], "invalid options: not UTF-8")


def _case_baseline_invalid(directory: str) -> None:
    """A bad baseline gives full; a bad command line gives a usage exit.

    Validates:  none -- internal
    Fails with: AssertionError, IndexError, OSError, subprocess.SubprocessError, UnicodeDecodeError
    Invariants: works in a new repository below directory and leaves the current directory in it
    """
    sha = _repo(directory, {"a.py": PLAIN})
    for base in ("HEAD", "abc", "-" + sha, "0" * 40, sha + "^"):
        _expect_full(_output(base), "invalid baseline")
    for args in (["level"], ["level", "--base"], ["level", "--base", sha, "extra"]):
        code, lines, _ = _call(args)
        assert code == EXIT_OK, code
        _expect_full(lines, "invalid baseline")
    for args in ([], ["other"], ["self-test", "extra"]):
        code, lines, error = _call(args)
        assert (code, lines) == (EXIT_USAGE, []) and error, (code, lines)


def _case_git_fails(directory: str) -> None:
    """A git failure or an unexpected error gives a full level.

    Validates:  none -- internal
    Fails with: AssertionError, IndexError, OSError, subprocess.SubprocessError, UnicodeDecodeError
    Invariants: works in a new repository below directory and leaves the current directory in it;
                restores the globals that it replaces
    """
    sha = _repo(directory, {"a.py": PLAIN})
    _write({"a.py": PLAIN_AFTER})
    module = globals()
    for name, value, reason in (
        ("GIT_BUDGET_S", 0, "git time budget exceeded"),
        ("MAX_DIFF_BYTES", 1, "git output too large"),
        ("decide", None, "unexpected error: TypeError"),
    ):
        real = module[name]
        module[name] = value
        try:
            _expect_full(_output(sha), reason)
        finally:
            module[name] = real
    _write({".git/index": "not an index"})
    _expect_full(_output(sha), "git failed")


def _case_symlink(directory: str) -> None:
    """An added or a deleted symlink gives a full level.

    Validates:  none -- internal
    Fails with: AssertionError, IndexError, OSError, subprocess.SubprocessError, UnicodeDecodeError
    Invariants: works in a new repository below directory and leaves the current directory in it
    """
    sha = _repo(directory, {"a.py": PLAIN})
    os.symlink("a.py", "b.py")
    _expect_full(_output(sha), "symlink: b.py")
    tracked = _commit()
    os.remove("b.py")
    _expect_full(_output(tracked), "symlink: b.py")


def _case_submodule(directory: str) -> None:
    """A submodule gives a full level.

    Validates:  none -- internal
    Fails with: AssertionError, IndexError, OSError, subprocess.SubprocessError, UnicodeDecodeError
    Invariants: works in a new repository below directory and leaves the current directory in it
    """
    sha = _repo(directory, {"a.py": PLAIN})
    os.mkdir("sub")
    _run_git("update-index", "--add", "--cacheinfo", f"160000,{sha},sub")
    _expect_full(_output(sha), "submodule: sub")


def _case_unreadable(directory: str) -> None:
    """A file that cannot be opened gives a full level.

    Validates:  none -- internal
    Fails with: AssertionError, IndexError, OSError, subprocess.SubprocessError, UnicodeDecodeError
    Invariants: works in a new repository below directory and leaves the current directory in it;
                restores os.open
    """
    sha = _repo(directory, {"a.py": PLAIN})
    _write({"b.py": PLAIN})
    os.chmod("b.py", 0)
    real_open = os.open

    def _denied(path: str, *args: int, **kwargs: int) -> int:
        # The permission bits do not stop a privileged user.
        """Refuse to open b.py and pass every other path to the real os.open.

        Validates:  none -- internal
        Fails with: a path that ends in b.py -> PermissionError; OSError from os.open
        Invariants: keeps no state
        """
        if str(path).endswith("b.py"):
            raise PermissionError(path)
        return real_open(path, *args, **kwargs)

    os.open = _denied
    try:
        _expect_full(_output(sha), "unreadable file: b.py")
    finally:
        os.open = real_open


def _case_critical_path(directory: str) -> None:
    """The ``critical_paths`` forms match the expected paths and no other listed path.

    Validates:  none -- internal
    Fails with: AssertionError, OSError, subprocess.SubprocessError, UnicodeDecodeError
    Invariants: works in new repositories below directory and leaves the current
                directory in the last one
    """
    for entry in ("src/billing/**", "src/billing", "src", "src/", "**/a.py", "s*/", "*.py"):
        options = json.dumps({"critical_paths": [entry]})
        path = "a.py" if entry.startswith("**") else "src/billing/a.py"
        lines = _after(directory, {path: PLAIN}, {path: PLAIN_AFTER}, options)
        assert "reason: critical_paths: " + path in lines, (entry, lines)
    assert not matches_critical("lib/a.py", ("src/", "a.py", "**/b.py"))
    assert matches_critical("a.py", ("**/",))
    assert not matches_critical("src/billing2/a.py", ("src/billing", "src/billing/"))


def _case_total_size(directory: str) -> None:
    """Tracked and untracked files share one total: each alone is below the limit.

    Validates:  none -- internal
    Fails with: AssertionError, IndexError, OSError, subprocess.SubprocessError, UnicodeDecodeError
    Invariants: works in a new repository below directory and leaves the current directory in it;
                restores MAX_DIFF_BYTES
    """
    content = "x" * 40_000 + "\n"
    sha = _repo(directory, {"a.py": content + "y\n"})
    _write({"a.py": content + "z\n"})
    module = globals()
    real = module["MAX_DIFF_BYTES"]
    module["MAX_DIFF_BYTES"] = 50_000
    try:
        _expect_standard(_output(sha))
        _write({"b.py": content})
        _expect_full(_output(sha), "changed files too large")
    finally:
        module["MAX_DIFF_BYTES"] = real


def _case_parameter_defaults(directory: str) -> None:
    """Parameter defaults of Python and of JavaScript or TypeScript run pass 5.

    Validates:  none -- internal
    Fails with: AssertionError, OSError, subprocess.SubprocessError, UnicodeDecodeError
    Invariants: works in new repositories below directory and leaves the current
                directory in the last one
    """
    signature = "def _f(\n    a,\n    timeout: int = 30,\n    retries=3,\n):\n    return a\n"
    script = "function f(a, retries = 3) { return a.x || 5; }\n"
    for path, text in (("a.py", signature), ("a.js", script)):
        _expect_standard(
            _after(directory, {path: ""}, {path: text}),
            "skip", "run — wiring, default or normalisation code in " + path,
        )
    for line, extension in (
        ("    timeout: int = 30,", ".py"), ("    retries=3,  # note", ".py"),
        ("function f(a = 1) {", ".js"), ("const f = (a, b = 2) => a;", ".ts"),
        ("  run(a = 1): void {", ".ts"), ("  retries = 3,", ".js"),
        ("x = a ?? b;", ".ts"), ('x = a || "y";', ".js"), ("x = a || [];", ".js"),
    ):
        assert _has_parameter_default(line, extension), line
    for line, extension in (
        ("    y = x * 2", ".py"), ("y = 1,", ".py"), ("    y == 1,", ".py"),
        ("if (a <= b) {", ".js"), ("for (let i = 0; i < n; i++) {", ".js"),
        ("if (a !== b) {", ".js"), ("x = a || b;", ".js"), ("cmd || true", ".sh"),
    ):
        assert not _has_parameter_default(line, extension), line


def _case_other_defaults(directory: str) -> None:
    """A default in an unchanged signature runs pass 5 in the other languages that have them.

    Validates:  none -- internal
    Fails with: AssertionError, OSError, subprocess.SubprocessError, UnicodeDecodeError
    Invariants: works in new repositories below directory and leaves the current
                directory in the last one
    """
    for path, signature in (
        ("a.php", "public function __construct($retries = 3)"),
        ("b.php", "public function __construct(\n    private int $retries = 3\n)"),
        ("a.kt", "private fun _f(n: Int = 3)"),
        ("a.kts", "class _A(\n    val n: Int = 3,\n)"),
        ("a.cs", "private _A(int retries = 3)"),
        ("b.cs", "private void F(\n    int retries = 3)"),
        ("a.swift", "init(retries: Int = 3)"),
        ("a.scala", "private class _A(n: Int = 3)"),
        ("a.cpp", "void f(int a,\n       int b = 2);"),
        ("a.rb", "def self._f(a = 1)"),
        ("b.rb", "def _f(retries: 3)"),
        ("a.sh", ": \"${RETRIES:-3}\""),
    ):
        # The changed line must not look like a default itself.
        before, after = signature + "\n    return a + 1;\n", signature + "\n    return a + 2;\n"
        _expect_standard(
            _after(directory, {path: before}, {path: after}),
            "", "run — wiring, default or normalisation code in " + path,
        )
    for line, extension in (
        ("public function __construct($retries = 3)", ".php"),
        ("    private int $retries = 3", ".php"), ("private _A(int retries = 3)", ".cs"),
        ("    int retries = 3)", ".cs"), ("       int b = 2);", ".cpp"),
        ("private def _f(n: => Int = 3)", ".scala"), ("private fun _f(n: Int = 3)", ".kt"),
        ("def self._f(a = 1)", ".rb"), ("def _f(retries: 3)", ".rb"),
        ("    retries: 3,", ".rb"), (': "${RETRIES:-3}"', ".sh"),
    ):
        assert _has_parameter_default(line, extension), line
    for line, extension in (
        ("    return $this->a + 2;", ".php"), ("    return a + 2;", ".cs"),
        ("    $a = $b + 1;", ".php"), ("for ($i = 0; $i < $n; $i++) {", ".php"),
        ("if ($a <= $b) {", ".php"), ("    run(n = 3)", ".kt"), ("    val n = 3", ".kt"),
        ("    var n: Int", ".swift"), ("for (int i = 0; i < n; i++) {", ".cs"),
        ("    x = f(a);", ".cpp"), ("    run(x);", ".cs"), ("def _f(a)", ".rb"),
        ('echo "${HOME}"', ".sh"), ("    int a = 3", ".java"),
    ):
        assert not _has_parameter_default(line, extension), line


def _case_normalisation_calls(directory: str) -> None:
    """The pass 5 examples and the normalisation calls get their verdicts.

    Validates:  none -- internal
    Fails with: AssertionError
    Invariants: makes no file and runs no git
    """
    _check_pass_examples(PASS5_EXAMPLES, _pass5)
    for line, extension in (
        ("let y = x.to_lowercase();", ".rs"), ("let y = x.to_ascii_uppercase();", ".rs"),
        ("let y = x.lowercased()", ".swift"), ("var y = x.ToLowerInvariant();", ".cs"),
        ("y = x.TrimEnd();", ".cs"), ("y = x.rsplit", ".rb"), ("y = x.lstrip!", ".rb"),
        ("$y = mb_strtolower($x);", ".php"), ("$y = rtrim($x);", ".php"),
        ("y = x.casefold()", ".py"), ("y = x.downcase", ".rb"),
        ("names.map(&:strip)", ".rb"), ("names.map(&:downcase)", ".rb"),
        ("xs.stream().map(String::trim)", ".java"), ("xs.iter().map(str::to_lowercase)", ".rs"),
    ):
        change = Change("f" + extension, (), (), line)
        assert _pass5([change]) != PASS5_SKIP, line
    assert _pass5([Change("a.py", (), (), "y = x.lowest()")]) == PASS5_SKIP


def _case_module_state(directory: str) -> None:
    """The pass 4 examples and module-level state get their verdicts.

    Validates:  none -- internal
    Fails with: AssertionError, OSError, subprocess.SubprocessError, UnicodeDecodeError
    Invariants: works in new repositories below directory and leaves the current
                directory in the last one
    """
    _check_pass_examples(PASS4_EXAMPLES, _pass4)
    for extension, signature in (
        (".kt", "object Registry {"), (".kt", "    var n = 0"), (".kts", "companion object {"),
        (".scala", "object Registry"), (".scala", "  private[this] var n = 0"),
        (".rb", "CACHE = {}"), (".rb", "  ITEMS ||= []"), (".rb", "POOL = A::Pool.new"),
    ):
        path = "a" + extension
        # Only an unrelated line changes.
        _expect_standard(
            _after(directory, {path: signature + "\n# 1\n"}, {path: signature + "\n# 2\n"}),
            "run — concurrency or shared state in " + path,
        )
    for extension, line in ((".kt", "    val n = 0"), (".rb", "LIMIT = 3"),
                            (".rb", "OK == [1]"), (".rb", "  items = []")):
        assert not _has_shared_state(Change("a" + extension, (), (), line)), line


def _case_leading_tokens(directory: str) -> None:
    """A public declaration is found after a decorator, attribute, modifier or comment.

    Validates:  none -- internal
    Fails with: AssertionError
    Invariants: makes no file and runs no git
    """
    for extension, line, verdict in RULE8_EXAMPLES:
        assert _is_public_line(line, extension) == (verdict == "public"), (extension, line)
    for line, extension in (
        ("#[inline] pub fn run() {}", ".rs"), ("@Injectable() export class A {}", ".ts"),
        ("@dec() module.exports = a;", ".js"), ("/** @internal */ export function f() {}", ".ts"),
        (" */ pub fn run() {}", ".rs"), ("/* a */ func Run() {}", ".go"),
        ("/** a */ fun run()", ".kt"), ("memoize def run", ".rb"), ("public def run", ".rb"),
        ("private def run", ".rb"),
        ("module Errors; class NotFound < StandardError; end; end", ".rb"),
        ("class ::Foo", ".rb"),
    ):
        assert _is_public_line(line, extension), line
    for line, extension in (
        ("// export a", ".ts"), (" * export a", ".js"), ("/* export a */", ".ts"),
        ("// pub fn run", ".rs"), ("// fun run", ".kt"),
        ("memoize def _run", ".rb"), ("# def run", ".rb"), ("x.class if y", ".rb"),
    ):
        assert not _is_public_line(line, extension), line


def _case_max_lines(directory: str) -> None:
    """``max_lines`` counts changed code lines; full reasons come in rule order.

    Validates:  none -- internal
    Fails with: AssertionError, IndexError, OSError, subprocess.SubprocessError, UnicodeDecodeError
    Invariants: works in a new repository below directory and leaves the current directory in it
    """
    sha = _repo(directory, {"a.py": PLAIN})
    _write({"a.py": PLAIN_AFTER, "README.md": "x\n" * 9})
    _expect_standard(_output(sha, '{"max_lines": 2}'))
    _expect_full(_output(sha, '{"max_lines": 1}'), "max_lines: 2 changed lines, limit 1")
    _write({"api/login.zz": "x\n"})
    _expect_full(
        _output(sha, '{"max_lines": 1, "critical_paths": ["api/"]}'),
        "unknown language", "max_lines", "critical_paths", SENSITIVE, CONTRACT,
    )


def _case_docs_only(directory: str) -> None:
    """A change of documentation only is standard and skips passes 4 and 5.

    Validates:  none -- internal
    Fails with: AssertionError, OSError, subprocess.SubprocessError, UnicodeDecodeError
    Invariants: works in a new repository below directory and leaves the current directory in it
    """
    lines = _after(
        directory, {"README.md": "a\n"},
        {"README.md": "password\n", "docs/api/guide.md": "x\n", "LICENSE": b"\0\xff"},
    )
    assert lines == [
        "level: standard", "reason: no full trigger (0 changed lines, limit 400)",
        "pass 4: " + PASS4_SKIP, "pass 5: " + PASS5_SKIP,
    ], lines
    assert not is_documentation("src/docs/a.md") and not is_documentation("readme.md")


def _case_test_file(directory: str) -> None:
    """A test file skips the content rules but not the path and size rules.

    Validates:  none -- internal
    Fails with: AssertionError, IndexError, OSError, subprocess.SubprocessError, UnicodeDecodeError
    Invariants: works in new repositories below directory and leaves the current
                directory in the last one
    """
    body = "import threading\nDEFAULT = 'password'\ndef test_login():\n    pass\n"
    _expect_standard(
        _after(directory, {"a.py": PLAIN}, {"tests/a.py": body, "test_b.py": body}),
        "skip", "skip",
    )
    _expect_full(
        _after(directory, {"a.py": PLAIN}, {"tests/login/a.py": PLAIN}), SENSITIVE,
    )
    _expect_full(
        _after(directory, {"a.py": PLAIN}, {"tests/a.zz": "x\ny\n"}, '{"max_lines": 1}'),
        "unknown language: tests/a.zz", "max_lines: 2 changed lines",
    )
    for path in ("test/a.py", "__tests__/a.js", "testdata/a.py", "test_a.py", "a_test.go",
                 "a.test.js", "a.spec.ts", "ATest.java", "ATest.kt", "conftest.py"):
        assert is_test(path), path
    assert not is_test("a.py") and not is_test("contest.py")


def _case_pass4_removed_line(directory: str) -> None:
    """A removed line runs pass 4; one that starts with "--" is not a header.

    Validates:  none -- internal
    Fails with: AssertionError, OSError, subprocess.SubprocessError, UnicodeDecodeError
    Invariants: works in new repositories below directory and leaves the current
                directory in the last one
    """
    _expect_standard(
        _after(directory, {"a.py": "import threading\n" + PLAIN}, {"a.py": PLAIN}),
        "run — concurrency or shared state in a.py", "skip",
    )
    # A removed line that starts with "--" is a line of its hunk, not a patch header.
    _expect_standard(
        _after(directory, {"a.sh": "-- a/x\necho\n"}, {"a.sh": "echo\n"}), "skip", "skip",
    )


def _case_baseline_behind_head(directory: str) -> None:
    """Changes committed after the baseline are in the diff.

    Validates:  none -- internal
    Fails with: AssertionError, OSError, subprocess.SubprocessError, UnicodeDecodeError
    Invariants: works in a new repository below directory and leaves the current directory in it
    """
    sha = _repo(directory, {"a.py": PLAIN})
    _write({"a.py": PLAIN_AFTER})
    _commit()
    _expect_standard(_output(sha), "skip", "skip")


def _case_untracked_scope(directory: str) -> None:
    """Untracked files count from the whole repository; ignored ones do not.

    Validates:  none -- internal
    Fails with: AssertionError, IndexError, OSError, subprocess.SubprocessError, UnicodeDecodeError
    Invariants: works in a new repository below directory and leaves the current directory in its
                sub folder
    """
    sha = _repo(directory, {".gitignore": "*.zz\n", "sub/a.py": PLAIN})
    _write({"a.zz": "x\n", "b.py": "_secret = 1\n"})
    os.chdir("sub")                 # the whole repository counts, not only this folder
    _expect_full(_output(sha), SENSITIVE + "b.py")


def _bench(name: str, check: Callable[[List[str]], None]) -> Callable[[str], None]:
    """Return a case that applies the bench diff ``name`` and passes the output to ``check``.

    Validates:  none -- internal, a folder name of bench/diffs
    Fails with: nothing; the returned case raises AssertionError, OSError,
                subprocess.SubprocessError, UnicodeDecodeError and what check raises
    Invariants: makes no repository until the case runs
    """
    def run(directory: str) -> None:
        """Apply the bench diff in a new repository and check the output.

        Validates:  none -- internal
        Fails with: AssertionError, OSError, subprocess.SubprocessError, UnicodeDecodeError;
                    whatever check raises
        Invariants: works in a new repository below directory and leaves the current directory in
                    it; only reads the bench folder
        """
        source = os.path.join(os.path.dirname(os.path.dirname(SELF_PATH)), "bench", "diffs", name)
        sha = _repo(directory, {})
        shutil.copytree(os.path.join(source, "base"), ".", dirs_exist_ok=True)
        sha = _commit()
        shutil.copytree(os.path.join(source, "after"), ".", dirs_exist_ok=True)
        check(_output(sha))
    return run


def _case_no_write(directory: str) -> None:
    """``level`` leaves every file of the repository as it was.

    Validates:  none -- internal
    Fails with: AssertionError, OSError, subprocess.SubprocessError, UnicodeDecodeError
    Invariants: works in a new repository below directory and leaves the current directory in it
    """
    sha = _repo(directory, {"a.py": PLAIN, "b.py": PLAIN, "e.py": "", "i.bin": b"\0\1"})
    _write({"a.py": PLAIN_AFTER})
    for name in ("b.py", "e.py", "i.bin"):
        os.utime(name, (1, 1))      # only its timestamp differs from the index

    def _snapshot() -> Dict[str, Tuple[bytes, int]]:
        """Return ``{path: (content, mtime)}`` of every file below the current directory.

        Validates:  none -- internal
        Fails with: a file that cannot be read -> OSError
        Invariants: read-only for files; a folder that cannot be listed is left out
        """
        found = {}
        for folder, _, names in os.walk("."):
            for name in names:
                path = os.path.join(folder, name)
                with open(path, "rb") as handle:
                    found[path] = (handle.read(), os.stat(path).st_mtime_ns)
        return found

    before = _snapshot()
    lines = _output(sha)
    _expect_standard(lines)
    assert lines[1] == "reason: no full trigger (2 changed lines, limit 400)", lines
    assert _snapshot() == before, "the repository changed"


def _case_no_diff_driver(directory: str) -> None:
    """``level`` runs no diff driver, textconv or fsmonitor.

    Validates:  none -- internal
    Fails with: AssertionError, OSError, subprocess.SubprocessError, UnicodeDecodeError
    Invariants: works in a new repository below directory and leaves the current directory in it
    """
    sha = _repo(directory, {"a.py": PLAIN, ".gitattributes": "*.py diff=probe\n"})
    marker = os.path.join(os.path.dirname(os.getcwd()), os.path.basename(os.getcwd()) + ".ran")
    command = f"touch '{marker}'; true"
    for key in ("diff.external", "diff.probe.command", "diff.probe.textconv",
                "core.fsmonitor"):
        _run_git("config", key, command)
    _write({"a.py": PLAIN_AFTER})
    _expect_standard(_output(sha))
    assert not os.path.exists(marker), "a diff driver or fsmonitor ran"


def _case_path_escaped(directory: str) -> None:
    """A path with line breaks stays on one output line.

    Validates:  none -- internal
    Fails with: AssertionError, OSError, subprocess.SubprocessError, UnicodeDecodeError
    Invariants: works in a new repository below directory and leaves the current directory in it
    """
    lines = _after(directory, {"a.py": PLAIN}, {"b\nlevel: standard\r.zz": "x\n"})
    assert lines == ["level: full", "reason: unknown language: b\\nlevel: standard\\r.zz"], lines


def _bench_standard(pass4: str, pass5: str) -> Callable[[List[str]], None]:
    """Return a check that expects a standard output with these pass prefixes.

    Validates:  none -- internal
    Fails with: nothing; the returned check raises AssertionError
    Invariants: pure
    """
    return lambda lines: _expect_standard(lines, pass4, pass5)


def _case_self_test_failure(directory: str) -> None:
    """A case that raises gives its FAILED line, the failure count and EXIT_FAILED.

    Validates:  none -- internal, directory is not used
    Fails with: AssertionError, OSError
    Invariants: restores CASES
    """
    def broken(_directory: str) -> None:
        """A case that always fails.

        Validates:  none -- internal
        Fails with: ValueError, always
        Invariants: pure
        """
        raise ValueError("broken")

    global CASES
    cases, output = CASES, io.StringIO()
    CASES = {"broken": broken}
    try:
        # Captured: the caller of the real run reads its output line by line.
        with contextlib.redirect_stdout(output):
            code = _self_test()
    finally:
        CASES = cases
    expected = "broken: FAILED ValueError: broken\ncases: 1, failed: 1\n"
    assert (code, output.getvalue()) == (1, expected), (code, output.getvalue())


CASES: Dict[str, Callable[[str], None]] = {
    "options-defaults": _case_options_defaults,
    "options-invalid": _case_options_invalid,
    "baseline-invalid": _case_baseline_invalid,
    "git-fails": _case_git_fails,
    "empty-diff": _full_case({"a.py": PLAIN}, {}, "empty diff"),
    "symlink": _case_symlink,
    "submodule": _case_submodule,
    "binary": _each(
        _full_case({"a.py": PLAIN}, {"a.py": b"\0"}, "binary file: a.py"),
        _full_case({"a.py": PLAIN}, {"b.py": b"\0"}, "binary file: b.py"),
    ),
    "not-utf8": _each(
        _full_case({"a.py": PLAIN}, {"a.py": b"\xff\n"}, "not UTF-8: a.py"),
        _full_case({"a.py": b"\xff\n"}, {"a.py": None}, "not UTF-8: a.py"),
    ),
    "unreadable": _case_unreadable,
    "too-large": _each(
        _full_case({}, {"a.py": "x\n" * MAX_FILE_BYTES}, "larger than 1 MB: a.py"),
        _full_case({"a.py": "x\n" * MAX_FILE_BYTES}, {"a.py": None}, "larger than 1 MB: a.py"),
        _case_total_size,
    ),
    "unknown-language": _each(
        _full_case({}, {"a.zz": "x\n"}, "unknown language: a.zz"),
        _full_case({}, {"notes.md": "x\n"}, "unknown language: notes.md"),
    ),
    "max-lines": _case_max_lines,
    "critical-path": _case_critical_path,
    "critical-path-docs": _full_case(
        {}, {"docs/a.md": "x\n"}, "critical_paths: docs/a.md",
        options='{"critical_paths": ["docs/"]}',
    ),
    "sensitive-path": _each(
        _full_case({}, {"userAuth.py": PLAIN}, SENSITIVE + "userAuth.py"),
        _full_case({}, {"a/token.py": PLAIN}, SENSITIVE),
    ),
    "sensitive-line": _each(
        _line_case("_apiKey = 1", SENSITIVE), _line_case("_x = OAuth", SENSITIVE),
        _line_case("# CREATE TABLE", SENSITIVE),
        _line_case("_x = PayPal", SENSITIVE),
    ),
    "sensitive-removed-line": _full_case(
        {"a.py": "_password = 1\n" + PLAIN}, {"a.py": PLAIN}, SENSITIVE + "a.py",
    ),
    "sql-file": _full_case({}, {"q.sql": "select 1;\n"}, SENSITIVE + "q.sql"),
    "bare-key": _standard_case({"a.py": PLAIN}, {"a.py": PLAIN + "_key = 1\n"}),
    "bare-token": _standard_case({"a.py": PLAIN}, {"a.py": PLAIN + "_token = 1\n"}),
    "contract-file": _each(
        _full_case({}, {"a.proto": "x\n"}, CONTRACT + "a.proto"),
        _full_case({}, {"a.d.ts": "x\n"}, CONTRACT + "a.d.ts"),
    ),
    "contract-path": _full_case({}, {"api/a.py": PLAIN}, CONTRACT + "api/a.py"),
    "route": _each(
        _line_case("@_app.get('/x')", CONTRACT),
        _line_case("_u = [path('x', _v)]", CONTRACT),
        _line_case("router.use(_x);", CONTRACT, "a.js"),
        _line_case('  http.HandleFunc("/x", h)', CONTRACT, "a.go"),
        _line_case("  get '/x'", CONTRACT, "a.rb"),
        _line_case("  resources :items", CONTRACT, "a.rb"),
        _line_case('  @GetMapping("/x")', CONTRACT, "A.java"),
        _line_case("  @GET", CONTRACT, "A.java"),
        _line_case("  [HttpGet]", CONTRACT, "a.cs"),
        _line_case('  _a.MapGet("/x", h);', CONTRACT, "a.cs"),
        _line_case("Route::get('/x', $h);", CONTRACT, "a.php"),
    ),
    "public-declaration": _each(
        _line_case("async def run():\n    pass", CONTRACT),
        _line_case("@Injectable() export class A {}", CONTRACT, "a.ts"),
        _line_case("#[inline] pub fn run() {}", CONTRACT, "a.rs"),
        _case_leading_tokens,
        _line_case("export const a = 1;", CONTRACT, "a.ts"),
        _line_case("  pub fn run() {}", CONTRACT, "a.rs"),
        _line_case("func (s *S) Run() {}", CONTRACT, "a.go"),
        _line_case("  public int a;", CONTRACT, "A.java"),
        _line_case("data class A(val x: Int)", CONTRACT, "a.kt"),
        _line_case("def run\nend", CONTRACT, "a.rb"),
        _line_case("  public run() {}", CONTRACT, "a.ts"),
        _full_case({"a.ts": "export const a = 1;\n"}, {"a.ts": ""}, CONTRACT),
        _full_case({"a.py": "def run(a):\n    pass\n"},
                   {"a.py": "def run(a, b):\n    pass\n"}, CONTRACT),
    ),
    "private-declaration": _each(
        _standard_case({"a.py": PLAIN}, {"a.py": PLAIN + "class _A:\n    def _b(self): 0\n"}),
        _standard_case({"a.kt": ""}, {"a.kt": "private fun a() = 1\n"}),
        _standard_case({"a.rb": ""}, {"a.rb": "def self._a\nend\n"}),
    ),
    "no-trigger": _each(
        _standard_case({"a.py": PLAIN}, {"a.py": PLAIN_AFTER}, "skip", "skip"),
        _case_baseline_behind_head,
    ),
    "docs-only": _case_docs_only,
    "test-file": _case_test_file,
    "untracked-file": _each(
        _standard_case({}, {"a.py": PLAIN}),
        _full_case({}, {"a.py": "_secret = 1\n"}, SENSITIVE + "a.py"),
        _case_untracked_scope,
    ),
    "pass4-run": _each(
        _standard_case(
            {"a.py": PLAIN}, {"a.py": "_SEEN = {}\n" + PLAIN},
            "run — concurrency or shared state in a.py", "skip",
        ),
        _standard_case({"a.py": PLAIN}, {"a.py": b"\xef\xbb\xbf_SEEN = {}\n"}, "run"),
        _standard_case(
            {"a.py": "import threading\n" + PLAIN},
            {"a.py": "import threading\n" + PLAIN_AFTER}, "run",
        ),
        _standard_case({"a.js": ""}, {"a.js": "let _a = 0;\n"}, "run"),
        _standard_case({"a.rb": ""}, {"a.rb": "$_a = 0\n"}, "run"),
        _standard_case({"a.kt": ""}, {"a.kt": "private var _a = 0\n"}, "run"),
        _standard_case({"a.sh": ""}, {"a.sh": "sleep 1 &\n"}, "run"),
        _case_module_state,
    ),
    "pass4-removed-line": _case_pass4_removed_line,
    "pass4-pointers": _standard_case(
        {"a.go": "package a\n"}, {"a.go": "package a\n// x\n"},
        "run — Go, C or C++ pointers in a.go", "skip",
    ),
    "pass5-run": _each(
        _standard_case(
            {"a.py": PLAIN}, {"a.py": PLAIN + "def _n(x):\n    return x.strip()\n"},
            "skip", "run — wiring, default or normalisation code in a.py",
        ),
        _standard_case({"a.py": "_y.strip()\n" + PLAIN}, {"a.py": PLAIN}, "skip", "run"),
        _standard_case(
            {"a.py": "_y.strip()\n" + PLAIN},
            {"a.py": "_y.strip()\n" + PLAIN_AFTER}, "skip", "run",
        ),
        _case_parameter_defaults,
        _case_other_defaults,
        _case_normalisation_calls,
    ),
    "passes-skip": _standard_case(
        {"a.py": PLAIN}, {"a.py": PLAIN_AFTER}, PASS4_SKIP, PASS5_SKIP,
    ),
    "bench-seeded-review": _bench("seeded-review", _bench_standard("run", "run")),
    "bench-clean-refactor": _bench("clean-refactor", _bench_standard("", "")),
    "bench-clean-rename": _bench(
        "clean-rename", lambda lines: _expect_full(lines, CONTRACT + "store.py"),
    ),
    "no-write": _case_no_write,
    "no-diff-driver": _case_no_diff_driver,
    "path-escaped": _case_path_escaped,
    "self-test-failure": _case_self_test_failure,
}


def _self_test() -> int:
    """Run every case in temporary git repositories and print one line per case and a count.

    Validates:  none -- internal, takes no arguments
    Fails with: a case that raises an Exception -> its FAILED line, EXIT_FAILED; OSError from the
                temporary directory, the current directory or the output
    Invariants: writes only in its own temporary directory; git sees no configuration of the
                machine and no inherited GIT_ variable; restores the environment and the current
                directory
    """
    failed = 0
    saved_environment = dict(os.environ)
    saved_directory = os.getcwd()
    with tempfile.TemporaryDirectory() as directory:
        for name in [name for name in os.environ if name.startswith("GIT_")]:
            del os.environ[name]
        os.environ.update({
            "HOME": directory, "XDG_CONFIG_HOME": directory,
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CEILING_DIRECTORIES": directory,
            "GIT_AUTHOR_NAME": "self-test", "GIT_AUTHOR_EMAIL": "self-test@example.invalid",
            "GIT_COMMITTER_NAME": "self-test",
            "GIT_COMMITTER_EMAIL": "self-test@example.invalid",
        })
        try:
            for name, case in CASES.items():
                try:
                    case(directory)
                    print(f"{name}: ok")
                except Exception as error:      # reported as the case's failure
                    failed += 1
                    print(f"{name}: FAILED {type(error).__name__}: {_escape(str(error))}")
        finally:
            os.chdir(saved_directory)
            os.environ.clear()
            os.environ.update(saved_environment)
    print(f"cases: {len(CASES)}, failed: {failed}")
    return EXIT_FAILED if failed else EXIT_OK


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Run the command line and return the exit code.

    Validates:  argv -> "level" with its arguments (see _level), or "self-test" alone
    Fails with: any other command line -> usage on stderr, EXIT_USAGE; "level" never fails;
                self-test: see _self_test
    Invariants: the only file that "level" writes is an index copy in a temporary directory
    """
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] == ["level"]:
        return _level(args[1:])
    if args == ["self-test"]:
        return _self_test()
    print(USAGE, file=sys.stderr)
    return EXIT_USAGE


if __name__ == "__main__":
    sys.exit(main())
