#!/usr/bin/env python3
"""Benchmark harness (cards O-02 to O-05, O-08 to O-10 and O-13): deliver one task or review one
diff with one arm, one or more times within a maximum, report the results, check the tasks
without a session, estimate what a run is likely to cost, and add the figures of one plugin
commit to the benchmark history.

Usage:
    bench.py run --arm <id> (--task <id> | --diff <id>) --max-spend <usd>
                 [--runs <n>] [--run-limit <usd>] [options]
    bench.py report --out <file> [--results-dir <dir>]
    bench.py check [--tasks-dir <dir>]
    bench.py estimate --usage <file>
                      [--price <model>=<input>,<output>,<cache read>,<cache write>]...
                      [--plain-run <usd>]
    bench.py history --plugin-version <x.y.z> [--plugin-commit <40 hex>] [--results-dir <dir>]
                     [--history <file>]

`estimate` calls no CLI and writes nothing. Prices are US$ per million tokens.

Exit codes: 0 done, also when the maximum ended the runs early; 1 a session ran and then a result
could not be written, or a later run could not be recorded, prepared or started, or `check` found a
task that failed; 2 invalid input, and nothing was spent or written. Python 3.8, standard library
only. Needs `git` and POSIX process groups; a task whose test command is `node` needs `node`.
"""
from __future__ import annotations

import argparse
import contextlib
import difflib
import filecmp
import io
import json
import math
import os
import re
import secrets
import shlex
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
from datetime import datetime, timezone
from decimal import (MAX_EMAX, MAX_PREC, MIN_EMIN, ROUND_DOWN, ROUND_HALF_UP, Decimal,
                     localcontext)
from pathlib import Path
from typing import (Callable, Dict, Iterator, List, NamedTuple, NoReturn, Optional, Sequence, Set,
                    Tuple)

VERSION = 1
ID_PATTERN = r"[a-z0-9][a-z0-9-]{0,39}"
MODEL_PATTERN = r"claude-[a-z0-9.-]{1,60}(\[1m\])?"
HARNESS_FLAGS = ("-p", "--print", "--output-format", "--max-budget-usd", "--plugin-dir")
ENDS = ("finished", "error", "budget", "no-result", "timeout")
NOT_CHECKED = "not checked"
DELIVERABLES = ("workspace", "state-branch")     # of an arm
STATE_MAX_BYTES = 1048576
HISTORY_MAX_BYTES = 1048576
FIX_PASS_STAGE = "fix-pass"
USAGE_MAX_BYTES = 1048576       # the bound of STATE_MAX_BYTES: a bounded read of a workspace file
HIDDEN_DIR = "hidden_tests"
DEFAULT_TIMEOUT_S = 7200
KILL_GRACE_S = 10          # between SIGTERM and SIGKILL of the session's process group
TEST_TIMEOUT_S = 60
GIT_TIMEOUT_S = 60
RESULT_MAX_BYTES = 65536
MAX_RUNS = 20
ENTRY_ITEM = "BENCH-1"     # the one item of the backlog of an arm with `entry`
REFERENCE_ARM = "current"  # the reference arm of the rule; it is never judged
VARIANT_ARM = "variant"    # the arm `verdict` judges (O-14); the reference is never judged
BACKLOG_LINE = r"(?m)^(## |id:|status:|\s*depends[_-]on\s*:)"      # used with re.search
ROUTES = ("SDD", "ODD", "unknown")
UNIT_STATUSES = ("ready", "triaged", "in-progress", "in-review", "done", "blocked",
                 "needs-input", "split", "unknown")

_HERE = Path(__file__).resolve().parent
_REF_FROM_OPTION = "--plugin-ref"      # a `plugin_ref` of an arm: the option of `run` names it
_BACKLOG = "# Backlog\n\n## {title}\n\n```yaml\nid: {id}\ntitle: {title}\nstatus: ready\n```\n\n"
_PLUGIN_EXCLUDES = (".", ":(exclude,top)bench", ":(exclude,top)odd", ":(exclude,top)evals")
_AMOUNT_PATTERN = r"[0-9]{1,5}(\.[0-9]{1,2})?"
_RUNS_PATTERN = r"[0-9]{1,2}"
_CENT = Decimal("0.01")
_TENTH = Decimal("0.1")       # the one decimal of the Wall cells of the Arms section
_TIMEOUT_PATTERN = r"[0-9]{1,5}"
_TIMEOUT_MAX_S = 86400
_HIDDEN_NAME_PATTERN = r"[A-Za-z0-9_][A-Za-z0-9_.-]*"
_HIDDEN_MAX = 50
_PROMPT_MAX_BYTES = 65536
DIFF_LINES_MAX = 50
DIFF_FILE_LINES_MAX = 4096     # bound the quadratic changed-block computation
DIFF_MAX_BYTES = 1048576       # every file of base/ and after/
FINDINGS_MAX = 1000            # the findings of one review run
REVIEW_PASSES = (1, 2, 3, 4, 5, 6)
GATE_PASS = "gate"
REVIEW_BRANCH = "review"
FINDING_PREFIX = "finding: "
FINDING_NONE = "finding: none"
FINDING_PATTERN = r"finding: (.+):([0-9]{1,9})"      # used with re.fullmatch
_RUN_PATTERN = r"[0-9]{8}T[0-9]{6}Z-[0-9a-f]{8}"
_RUN_TIME_FORMAT = "%Y%m%dT%H%M%SZ"
_STARTED_PATTERN = r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z"
_STARTED_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
_COMMIT_PATTERN = r"[0-9a-f]{40}"
_PLUGIN_VERSION_PATTERN = r"[0-9]{1,9}\.[0-9]{1,9}\.[0-9]{1,9}"
_NO_DATA = "no data"
_HISTORY_HEADER = (
    "# Benchmark history\n"
    "\n"
    "One row per plugin commit, added by `bench.py history`.\n"
    "\n"
    "| Date | Plugin | Commit | Models | Tasks run | Accepted | In review | Hidden tests "
    "| Cost per accepted (US$) | Median wall (s) | Fix passes | Seeded caught |\n"
    "|---|---|---|---|---|---|---|---|---|---|---|---|\n")
# One row without its "\n"; the group is the commit.
_HISTORY_ROW_PATTERN = (
    r"\| [0-9]{4}-[0-9]{2}-[0-9]{2} \| " + _PLUGIN_VERSION_PATTERN + r" \| (" + _COMMIT_PATTERN
    + r")" + r" \| [^|\r\n]+" * 9 + r" \|")
_OTHER_MODEL = "other"
_CONTAMINATED = "contaminated"
_CLEAN = "clean"
_NO_DELIVERABLE = "none"
_CONTAMINATIONS = (_CLEAN, _CONTAMINATED, NOT_CHECKED)
# Values of the `deliverable` of a result, not of an arm.
_RESULT_DELIVERABLES = ("workspace", "branch", _NO_DELIVERABLE, NOT_CHECKED)
# Result key of a model's usage -> key of `modelUsage` in the stream.
_TOKEN_KEYS = (
    ("input_tokens", "inputTokens"),
    ("output_tokens", "outputTokens"),
    ("cache_read_tokens", "cacheReadInputTokens"),
    ("cache_creation_tokens", "cacheCreationInputTokens"),
)
_MODEL_KEYS = frozenset([name for name, _ in _TOKEN_KEYS] + ["cost_usd"])
_RESULT_KEYS = (
    "version", "run", "started_at", "arm", "task", "end", "budget_usd", "cost_usd", "wall_s",
    "models", "plugin_commit", "plugin_version", "hidden_total", "hidden_passed", "accepted",
    "contamination", "deliverable", "fix_passes", "route", "unit_status",
    "kind", "seeded_total", "seeded_caught", "false_positives",
)
_RECORD_KEYS = ("version", "arm", "task", "planned", "max_spend_usd", "run_limit_usd", "runs")
_RECORD_RUN_KEYS = frozenset(("run", "budget_usd"))
# The rules of references/usage-log.md for the keys of a usage line that `estimate` reads.
_USAGE_KEYS = ("v", "kind", "stage", "method", "item", "tick", "models")
_USAGE_KINDS = ("stage", "coordinator", "worker", "command")
_USAGE_STAGES = ("spec", "map", "refine", "deliver", "implement", "fix-pass", "gate-build",
                 "gate-qga", "push-pr", "ci")
_USAGE_METHODS = (None, "SDD", "ODD")
_USAGE_TOKENS = ("input", "output", "cache_read", "cache_write")     # the order of --price
_ESTIMATE_STAGES = ("spec", "implement", "fix-pass", "gate-build", "gate-qga")
_COORDINATOR = "coordinator"
_PRICE_PATTERN = r"[0-9]{1,5}(\.[0-9]{1,4})?"


class BenchError(Exception):
    """Invalid input. The message has no value taken from a file and no absolute path; the one
    exception is that `history` names plugin commit ids."""


class Arm(NamedTuple):
    """One arm: the CLI arguments, the plugin ref and the entry prompt that deliver a task, and
    where the arm leaves what it delivered."""

    id: str
    args: Tuple[str, ...]
    plugin_ref: Optional[str]
    entry: Optional[str]
    review_entry: Optional[str]
    deliverable: str


class Task(NamedTuple):
    """One task: its prompt, its hidden tests and the folder that holds them."""

    id: str
    prompt: str
    test_command: Tuple[str, ...]
    hidden_tests: Tuple[str, ...]
    folder: Path


class SeededLine(NamedTuple):
    """One manifest line: a defect at a line range of a file of after/, and the review pass of
    review-agent (1 to 6) or "gate" that should catch it."""
    id: str
    file: str
    line_from: int
    line_to: int
    review_pass: object       # an integer of REVIEW_PASSES, or GATE_PASS


class Diff(NamedTuple):
    id: str
    prompt: str
    lines: Tuple[SeededLine, ...]
    folder: Path


class _Job(NamedTuple):
    """What every run of one `run` command shares."""

    arm: Arm
    task: Optional[Task]
    diff: Optional[Diff]
    words: List[str]
    timeout_s: int
    plugin_repo: Path
    commit: Optional[str]
    results_dir: Path
    keep_run_folder: bool


class Outcome(NamedTuple):
    """How a session ended and what it reported."""

    end: str
    cost_usd: Optional[float]
    models: Dict[str, Dict[str, Optional[float]]]


# -- arms and tasks ------------------------------------------------------------------------


def _is_version(value: object) -> bool:
    return type(value) is int and value == VERSION


def _is_id(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch(ID_PATTERN, value) is not None


def _is_text_argument(value: object) -> bool:
    """A non-empty string that cannot be taken for an option."""
    return isinstance(value, str) and value != "" and not value.startswith("-")


@contextlib.contextmanager
def _path_check(what: str) -> Iterator[None]:
    """Turn a path that cannot be examined into a BenchError that names `what`, not the path.

    Only for checks made before the session, by `report` or by `history`: a BenchError means nothing
    was spent.
    """
    try:
        yield
    except (OSError, RuntimeError):        # RuntimeError: resolve() on a loop of links
        raise BenchError(what + " cannot be accessed") from None


def _load_object(path: Path, keys: Tuple[str, ...], what: str) -> Dict[str, object]:
    """Read a JSON file that holds an object with exactly `keys`."""
    try:
        data = json.loads(path.read_bytes().decode("utf-8"))
    except (OSError, ValueError, RecursionError):
        raise BenchError(what + " cannot be read as UTF-8 JSON") from None
    if not isinstance(data, dict) or set(data) != set(keys):
        raise BenchError(what + " does not have exactly the keys " + ", ".join(keys))
    if not _is_version(data["version"]):
        raise BenchError(what + ": version must be 1")
    return data


def load_arm(arms_dir: Path, arm_id: str) -> Arm:
    """Return the arm `<arms_dir>/<arm_id>.json`.

    Validates:  the rules of 5.2 of card O-08; plugin_ref also `--plugin-ref`; entry -> 5.1 of
                card O-02; deliverable -> one of DELIVERABLES
    Fails with: any difference -> BenchError
    Invariants: read-only
    """
    if not _is_id(arm_id):
        raise BenchError("--arm is not a valid id")
    path = arms_dir / (arm_id + ".json")
    with _path_check("--arms-dir"):
        if not path.is_file():
            raise BenchError("unknown arm " + arm_id)
    data = _load_object(path, ("version", "id", "args", "plugin_ref", "entry", "review_entry",
                               "deliverable"), "arm file")
    if data["id"] != arm_id:
        raise BenchError("arm file: id must equal the file name")
    args = data["args"]
    if not isinstance(args, list) or not all(isinstance(item, str) for item in args):
        raise BenchError("arm file: args must be a list of strings")
    for item in args:
        for flag in HARNESS_FLAGS:
            if item == flag or item.startswith(flag + "="):
                raise BenchError("arm file: args sets the harness flag " + flag)
    ref = data["plugin_ref"]
    if ref is not None and ref != _REF_FROM_OPTION and not _is_text_argument(ref):
        raise BenchError("arm file: plugin_ref must be null, '--plugin-ref' or a git ref that "
                         "does not start with '-'")
    entry = data["entry"]
    if entry is not None and not _is_text_argument(entry):
        raise BenchError("arm file: entry must be null or a non-empty string that does not "
                         "start with '-'")
    review_entry = data["review_entry"]
    if review_entry is not None and not _is_text_argument(review_entry):
        raise BenchError("arm file: review_entry must be null or a non-empty string that does "
                         "not start with '-'")
    deliverable = data["deliverable"]
    if deliverable not in DELIVERABLES:
        raise BenchError("arm file: deliverable must be one of " + ", ".join(DELIVERABLES))
    return Arm(arm_id, tuple(args), ref, entry, review_entry, deliverable)


def _has_file(folder: Path) -> bool:
    return any(files for _, _, files in os.walk(str(folder)))


def _has_hidden_dir_entry(folder: Path) -> bool:
    return any(HIDDEN_DIR in folders or HIDDEN_DIR in files
               for _, folders, files in os.walk(str(folder)))


def _read_prompt(path: Path, owner: str) -> str:
    """The prompt of a task or a diff, with the rules of 5.1; `owner` names it in the messages."""
    try:
        with path.open("rb") as handle:
            raw = handle.read(_PROMPT_MAX_BYTES + 1)
        text = raw.decode("utf-8")
    except (OSError, UnicodeDecodeError):
        raise BenchError(owner + " prompt.md cannot be read as UTF-8") from None
    if not 1 <= len(raw) <= _PROMPT_MAX_BYTES:
        raise BenchError(owner + " prompt.md must have 1 to %d bytes" % _PROMPT_MAX_BYTES)
    if text.startswith("-") or "\0" in text:
        raise BenchError(owner + " prompt.md must not start with '-' or hold a NUL byte")
    return text


def load_task(tasks_dir: Path, task_id: str) -> Task:
    """Return the task `<tasks_dir>/<task_id>/`.

    Validates:  the rules of 5.2 of the card; prompt.md -> no line that matches BACKLOG_LINE
    Fails with: any difference -> BenchError
    Invariants: read-only
    """
    if not _is_id(task_id):
        raise BenchError("--task is not a valid id")
    folder = tasks_dir / task_id
    with _path_check("--tasks-dir"):
        if not folder.is_dir():
            raise BenchError("unknown task " + task_id)
    data = _load_object(folder / "task.json",
                        ("version", "id", "test_command", "hidden_tests"), "task.json")
    if data["id"] != task_id:
        raise BenchError("task.json: id must equal the folder name")
    command = data["test_command"]
    if (not isinstance(command, list)
            or not all(isinstance(item, str) and item for item in command)
            or command.count("{file}") != 1):
        raise BenchError("task.json: test_command must be a list of non-empty strings with "
                         "exactly one '{file}'")
    names = data["hidden_tests"]
    if (not isinstance(names, list) or not 1 <= len(names) <= _HIDDEN_MAX
            or not all(isinstance(name, str) and re.fullmatch(_HIDDEN_NAME_PATTERN, name)
                       for name in names)
            or len(set(names)) != len(names)):
        raise BenchError("task.json: hidden_tests must be 1 to %d different file names"
                         % _HIDDEN_MAX)
    with _path_check("task hidden/"):
        if not all((folder / "hidden" / name).is_file() for name in names):
            raise BenchError("task.json: a hidden test is not a file in hidden/")
    prompt = _read_prompt(folder / "prompt.md", "task")
    if re.search(BACKLOG_LINE, prompt):
        raise BenchError("task prompt.md has a line that a backlog would read as its own")
    start = folder / "start"
    if not _has_file(start):
        raise BenchError("task start/ has no file")
    if _has_hidden_dir_entry(start):
        raise BenchError("task start/ has an entry called " + HIDDEN_DIR)
    return Task(task_id, prompt, tuple(command), tuple(names), folder)


def changed_lines(base: List[str], after: List[str]) -> Tuple[Tuple[int, int], ...]:
    """The changed blocks of `after` against `base`: (from, to) per block, 1-based, inclusive.

    Validates:  none — internal, the lines come from load_diff
    Fails with: never fails
    Invariants: pure; the blocks are disjoint and in the order of the lines
    """
    blocks: List[Tuple[int, int]] = []
    for tag, _, _, j1, j2 in difflib.SequenceMatcher(
            None, base, after, autojunk=False).get_opcodes():
        # An insert or replace opcode gives the changed lines of `after`; delete and equal give
        # nothing, and an opcode with no line of `after` gives nothing.
        if tag in ("insert", "replace") and j2 > j1:
            blocks.append((j1 + 1, j2))
    return tuple(blocks)


def _read_diff_bytes(path: Path) -> bytes:
    """The bytes of a file of base/ or after/, at most DIFF_MAX_BYTES; one over the bound, or a
    file that cannot be read, is refused."""
    try:
        with path.open("rb") as handle:
            raw = handle.read(DIFF_MAX_BYTES + 1)
    except OSError:
        raise BenchError("a file of the diff cannot be read") from None
    if len(raw) > DIFF_MAX_BYTES:
        raise BenchError("a file of the diff is over %d bytes" % DIFF_MAX_BYTES)
    return raw


def _read_diff_lines(path: Path) -> List[str]:
    """The lines of a file of base/ or after/: what str.splitlines() returns of its text."""
    lines = _read_diff_bytes(path).decode("utf-8", errors="replace").splitlines()
    if len(lines) > DIFF_FILE_LINES_MAX:
        raise BenchError("a manifest-named file of the diff is over 4096 lines")
    return lines


def load_diff(diffs_dir: Path, diff_id: str) -> Diff:
    """Return the diff <diffs_dir>/<diff_id>, or raise BenchError (5.1).

    Validates:  diff_id -> ID_PATTERN; diff.json -> 5.1 (version, id, lines, passes); prompt.md ->
                _read_prompt; base/ and after/ -> 5.1, every file of at most DIFF_MAX_BYTES; each
                line -> a regular file of after/, and [from, to] inside one changed block of it;
                no two lines of one file overlap; the diff id and the line ids in no path or file
                of base/ and after/ and in no line of prompt.md
    Fails with: any difference, a file that cannot be read, or one over DIFF_MAX_BYTES ->
                BenchError
    Invariants: read-only; returns the validated lines only
    """
    if not _is_id(diff_id):
        raise BenchError("--diff is not a valid id")
    folder = diffs_dir / diff_id
    with _path_check("--diffs-dir"):
        if not folder.is_dir():
            raise BenchError("unknown diff " + diff_id)
    try:
        with (folder / "diff.json").open("rb") as handle:
            raw = handle.read(DIFF_MAX_BYTES + 1)
        if len(raw) > DIFF_MAX_BYTES:
            raise BenchError("diff.json is over %d bytes" % DIFF_MAX_BYTES)
        data = json.loads(raw.decode("utf-8"))
    except (OSError, ValueError, RecursionError):
        raise BenchError("diff.json cannot be read as UTF-8 JSON") from None
    if not isinstance(data, dict) or set(data) != {"version", "id", "lines"}:
        raise BenchError("diff.json does not have exactly the keys version, id, lines")
    if not _is_version(data["version"]):
        raise BenchError("diff.json: version must be 1")
    if data["id"] != diff_id:
        raise BenchError("diff.json: id must equal the folder name")
    raw_lines = data["lines"]
    if (not isinstance(raw_lines, list) or not 0 <= len(raw_lines) <= DIFF_LINES_MAX
            or not all(isinstance(item, dict) for item in raw_lines)):
        raise BenchError("diff.json: lines must be 0 to %d objects" % DIFF_LINES_MAX)
    seeded: List[SeededLine] = []
    seen_ids = set()
    for item in raw_lines:
        if set(item) != {"id", "file", "from", "to", "pass"}:
            raise BenchError("diff.json: a line must have exactly the keys id, file, from, to "
                             "and pass")
        line_id = item["id"]
        if not _is_id(line_id) or line_id == diff_id or line_id in seen_ids:
            raise BenchError("diff.json: the line ids must be valid ids, different from each "
                             "other and from the diff id")
        seen_ids.add(line_id)
        file = item["file"]
        if isinstance(file, str) and file.startswith("./"):
            file = file[2:]
        if (not isinstance(file, str) or file == "" or file.startswith("/") or "\\" in file
                or "\0" in file or ".." in file.split("/")):
            raise BenchError("diff.json: a line file must be a relative path without a '..' "
                             "segment")
        line_from, line_to = item["from"], item["to"]
        if type(line_from) is not int or type(line_to) is not int or not 1 <= line_from <= line_to:
            raise BenchError("diff.json: a line range must be 1 to the number of lines of its "
                             "file")
        review_pass = item["pass"]
        if not ((type(review_pass) is int and review_pass in REVIEW_PASSES)
                or review_pass == GATE_PASS):
            raise BenchError("diff.json: a pass must be an integer from 1 to 6, or the gate "
                             "pass")
        seeded.append(SeededLine(line_id, file, line_from, line_to, review_pass))
    prompt = _read_prompt(folder / "prompt.md", "diff")
    base, after = folder / "base", folder / "after"
    tree_files: Dict[Path, List[Path]] = {}

    def walk_error(error: OSError) -> NoReturn:
        raise error

    try:
        for tree in (base, after):
            if tree.is_symlink():
                raise BenchError("the diff must not contain a symbolic link")
            if not tree.is_dir():
                raise BenchError("the diff must have base/ and after/ folders")
            tree_files[tree] = []
            for current, folders, files in os.walk(str(tree), onerror=walk_error):
                for name in folders + files:
                    path = Path(current, name)
                    if path.is_symlink():
                        raise BenchError("the diff must not contain a symbolic link")
                    if name == ".git":
                        raise BenchError("the diff must not contain an entry named .git")
                    if path.is_file():
                        if name in (".gitattributes", ".gitmodules"):
                            raise BenchError("the diff must not contain a file named " + name)
                        if os.path.getsize(str(path)) > DIFF_MAX_BYTES:
                            raise BenchError("a file of the diff is over %d bytes" % DIFF_MAX_BYTES)
                        tree_files[tree].append(path)
        if not tree_files[base] or not tree_files[after]:
            raise BenchError("base/ and after/ must each have at least one file")
        differs = False
        for after_file in tree_files[after]:
            base_file = base / after_file.relative_to(after)
            # Check both sizes before asking filecmp to read any content.
            if os.path.getsize(str(after_file)) > DIFF_MAX_BYTES:
                raise BenchError("a file of the diff is over %d bytes" % DIFF_MAX_BYTES)
            if base_file.is_file():
                if os.path.getsize(str(base_file)) > DIFF_MAX_BYTES:
                    raise BenchError("a file of the diff is over %d bytes" % DIFF_MAX_BYTES)
                if not filecmp.cmp(str(base_file), str(after_file), shallow=False):
                    differs = True
            else:
                differs = True
        if not differs:
            raise BenchError("after/ must differ from base/ in at least one file")
        changed: Dict[str, Tuple[int, Tuple[Tuple[int, int], ...]]] = {}
        for line in seeded:
            if line.file not in changed:
                after_file = after / line.file
                if not after_file.is_file():
                    raise BenchError("diff.json: a line file must be a regular file of after/")
                after_lines = _read_diff_lines(after_file)
                base_file = base / line.file
                base_lines = _read_diff_lines(base_file) if base_file.is_file() else []
                changed[line.file] = (len(after_lines), changed_lines(base_lines, after_lines))
            count, blocks = changed[line.file]
            if line.line_to > count:
                raise BenchError("diff.json: a line range is beyond the lines of its file")
            if not any(frm <= line.line_from and line.line_to <= to for frm, to in blocks):
                raise BenchError("diff.json: a line range must lie inside one changed block of its "
                                 "file")
    except OSError:
        raise BenchError("a file of the diff cannot be read") from None
    for first in range(len(seeded)):
        for second in range(first + 1, len(seeded)):
            a, b = seeded[first], seeded[second]
            if a.file == b.file and a.line_from <= b.line_to and b.line_from <= a.line_to:
                raise BenchError("diff.json: two lines of one file must not overlap")
    # The diff id and the line ids are marks, as _names_a_hidden_thing reads a task's prompt
    # and start/; every file of base/ and after/ is read under the bound.
    marks = [mark.encode("utf-8") for mark in (diff_id, *[line.id for line in seeded])]

    def holds_one(data: bytes) -> bool:
        return any(mark in data for mark in marks)

    if holds_one(prompt.encode("utf-8")):
        raise BenchError("diff prompt.md names the diff id or a line id")
    try:
        for tree in (base, after):
            for current, folders, files in os.walk(str(tree), onerror=walk_error):
                for name in folders + files:
                    path = Path(current, name)
                    if holds_one(os.fsencode(path.relative_to(tree).as_posix())):
                        raise BenchError("a path of the diff names the diff id or a line id")
                    if path.is_file() and holds_one(_read_diff_bytes(path)):
                        raise BenchError("a file of the diff names the diff id or a line id")
    except OSError:
        raise BenchError("a file of the diff cannot be read") from None
    return Diff(diff_id, prompt, tuple(seeded), folder)


# -- signals -------------------------------------------------------------------------------

# The first signal received by the current command, and whether it may raise right now. A signal
# is only recorded, except inside `_interruptible`, so that it can never land between the
# creation of a resource and the block that releases it, or in the middle of that release.
_received: Optional[int] = None
_raising = False


def _note_signal(number: int, frame: object) -> None:
    global _received, _raising
    if _received is None:
        _received = number
    if _raising:
        _raising = False        # raise once
        raise SystemExit(128 + _received)


class _NotStarted(SystemExit):
    """A recorded signal ended the run before its session started."""


def _check_signal() -> None:
    if _received is not None:
        raise SystemExit(128 + _received)


@contextlib.contextmanager
def _interruptible() -> Iterator[None]:
    """Let a signal raise while the body waits. Use it only inside a try/finally that already
    owns what has to be released."""
    global _raising
    _raising = True
    try:
        _check_signal()
        yield
    finally:
        _raising = False


# -- workspace and plugin copy -------------------------------------------------------------


def _without_git_names() -> Dict[str, str]:
    return {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}


def _git(folder: Path, *args: str) -> bytes:
    """Run git in `folder` without the person's config or hooks and return its stdout."""
    env = _without_git_names()
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    try:
        done = subprocess.run(
            # Without core.attributesFile, git reads the person's default attributes file.
            ["git", "-c", "core.hooksPath=" + os.devnull,
             "-c", "core.attributesFile=" + os.devnull, *args], cwd=str(folder), env=env,
            stdin=subprocess.DEVNULL, capture_output=True, timeout=GIT_TIMEOUT_S)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        raise BenchError("a git command could not be run") from None
    if done.returncode != 0:
        # args[0] is a subcommand or an option written in this module; git's text may hold paths.
        raise BenchError("git %s failed" % args[0])
    return done.stdout


def make_workspace(task: Task, run_dir: Path, backlog: bool = False) -> Path:
    """Copy the task's start/ to <run_dir>/workspace and commit it on `main`. With `backlog`,
    the commit also holds a backlog.md whose one item carries the task's prompt, and
    `origin/main` and `origin/HEAD` name that commit, with no remote: the workflow compares
    its work with them.

    Validates:  none — internal, inputs validated by `bench.py run`
    Fails with: a git command that fails, a copy that fails, or a backlog.md that cannot be
                created, as when start/ has one -> BenchError
    Invariants: writes only in the run folder
    """
    workspace = run_dir / "workspace"
    try:
        shutil.copytree(str(task.folder / "start"), str(workspace))
    except (OSError, shutil.Error):
        raise BenchError("the task's start/ folder cannot be copied") from None
    if backlog:
        head = _BACKLOG.format(title="Deliver the task", id=ENTRY_ITEM)
        try:
            with (workspace / "backlog.md").open("xb") as handle:
                handle.write((head + task.prompt).encode("utf-8"))
        except OSError:
            raise BenchError("backlog.md cannot be created: start/ must not have one") from None
    _git(workspace, "init", "--quiet")
    _git(workspace, "symbolic-ref", "HEAD", "refs/heads/main")
    for key, value in (("user.name", "bench"), ("user.email", "bench@example.invalid"),
                       ("commit.gpgsign", "false")):
        _git(workspace, "config", "--local", key, value)
    _git(workspace, "add", "--all", "--force")
    _git(workspace, "commit", "--quiet", "--message", "start")
    if backlog:
        _git(workspace, "update-ref", "refs/remotes/origin/main", "HEAD")
        _git(workspace, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")
    return workspace


def make_review_workspace(diff: Diff, run_dir: Path) -> Path:
    """Copy base/ to <run_dir>/workspace, commit it on `main` with its origin refs, then commit
    after/ over it on REVIEW_BRANCH.

    Validates:  none — internal, inputs validated by load_arm and load_diff
    Fails with: a git command or a copy that fails -> BenchError
    Invariants: write only in the run folder; the diff's files are read, never changed
    """
    workspace = run_dir / "workspace"
    try:
        shutil.copytree(str(diff.folder / "base"), str(workspace))
    except (OSError, shutil.Error):
        raise BenchError("the diff's base/ folder cannot be copied") from None
    _git(workspace, "init", "--quiet")
    _git(workspace, "symbolic-ref", "HEAD", "refs/heads/main")
    for key, value in (("user.name", "bench"), ("user.email", "bench@example.invalid"),
                       ("commit.gpgsign", "false")):
        _git(workspace, "config", "--local", key, value)
    _git(workspace, "add", "--all", "--force")
    _git(workspace, "commit", "--quiet", "--message", "base")
    _git(workspace, "update-ref", "refs/remotes/origin/main", "HEAD")
    _git(workspace, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")
    _git(workspace, "checkout", "--quiet", "-b", REVIEW_BRANCH)
    try:
        shutil.copytree(str(diff.folder / "after"), str(workspace), dirs_exist_ok=True)
    except (OSError, shutil.Error):
        raise BenchError("the diff's after/ folder cannot be copied") from None
    _git(workspace, "add", "--all", "--force")
    _git(workspace, "commit", "--quiet", "--message", "review")
    return workspace


def resolve_ref(plugin_repo: Path, ref: str) -> str:
    """Return the commit id of `ref` in the plugin repository.

    Validates:  none — internal, inputs validated by `bench.py run`
    Fails with: an unknown ref, or a git command that fails -> BenchError
    Invariants: the plugin repository is read, never changed
    """
    try:
        out = _git(plugin_repo, "rev-parse", "--verify", "--quiet", "--end-of-options",
                   ref + "^{commit}")
    except BenchError:
        raise BenchError("plugin_ref is not a commit of the plugin repository") from None
    commit = out.decode("ascii", errors="replace").strip()
    if not re.fullmatch(_COMMIT_PATTERN, commit):
        raise BenchError("plugin_ref is not a commit of the plugin repository")
    return commit


def _plugin_version(plugin: Path) -> Optional[str]:
    """The `version` of the copy's manifest when it is X.Y.Z, else None."""
    manifest = plugin / ".claude-plugin" / "plugin.json"
    try:
        # A link could point outside the copy.
        if manifest.is_symlink() or not manifest.is_file():
            return None
        data = json.loads(manifest.read_bytes().decode("utf-8"))
    except (OSError, ValueError, RecursionError):
        return None
    version = data.get("version") if isinstance(data, dict) else None
    if isinstance(version, str) and re.fullmatch(_PLUGIN_VERSION_PATTERN, version):
        return version
    return None


def export_plugin(plugin_repo: Path, commit: str, run_dir: Path) -> Tuple[Path, Optional[str]]:
    """Return the folder of the copy and its plugin version.

    Validates:  none — internal, inputs validated by `bench.py run`
    Fails with: a git command that fails, or an archive that cannot be extracted -> BenchError
    Invariants: writes only in the run folder; the plugin repository is read, never changed
    """
    archive = _git(plugin_repo, "archive", "--format=tar", commit, "--", *_PLUGIN_EXCLUDES)
    plugin = run_dir / "plugin"
    try:
        plugin.mkdir()
        with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as tar:
            if hasattr(tarfile, "data_filter"):
                tar.extractall(str(plugin), filter="data")
            else:
                tar.extractall(str(plugin))
    except (OSError, tarfile.TarError):
        raise BenchError("the plugin copy cannot be extracted") from None
    return plugin, _plugin_version(plugin)


def _make_writable(folder: Path) -> None:
    """Give the owner write access to every folder below `folder`, links not followed."""
    pending = [str(folder)]
    while pending:
        current = pending.pop()
        try:
            os.chmod(current, 0o700)
            with os.scandir(current) as entries:
                pending.extend(entry.path for entry in entries
                               if entry.is_dir(follow_symlinks=False))
        except OSError:
            continue        # the removal that follows reports what is left


def _remove_tree(folder: Path) -> None:
    """Remove `folder`, read-only entries included. A failure is reported, not raised."""
    _make_writable(folder)
    try:
        shutil.rmtree(str(folder))
    # RecursionError: a folder too deep for rmtree, before Python 3.12.
    except (OSError, RecursionError):
        # Raising here would replace the result of the run that just ended.
        print("bench: the run folder could not be removed", file=sys.stderr)


# -- session and score ---------------------------------------------------------------------


def _signal_group(process: subprocess.Popen, number: int) -> None:
    try:
        os.killpg(process.pid, number)
    except (ProcessLookupError, PermissionError):
        pass        # the group no longer exists (some systems say "not permitted" for that)


def run_session(argv: List[str], workspace: Path, stream: Path,
                timeout_s: int) -> Tuple[bool, int, float]:
    """Run the session and return (timed out, exit code, seconds). Its process group is gone
    on return.

    Validates:  none — internal, inputs validated by `bench.py run`
    Fails with: OSError
    Invariants: the CLI starts at most once per call, without a shell
    """
    env = _without_git_names()
    env.pop("OLDPWD", None)
    env["PWD"] = str(workspace)
    timed_out = False
    with stream.open("wb") as out:
        started = time.monotonic()
        if _received is not None:       # no session starts after a signal
            raise _NotStarted(128 + _received)
        process = subprocess.Popen(argv, cwd=str(workspace), env=env, stdin=subprocess.DEVNULL,
                                   stdout=out, start_new_session=True)
        try:
            with _interruptible():
                try:
                    process.wait(timeout=timeout_s)
                except subprocess.TimeoutExpired:
                    timed_out = True
                    _signal_group(process, signal.SIGTERM)
                    try:
                        process.wait(timeout=KILL_GRACE_S)
                    except subprocess.TimeoutExpired:
                        pass        # SIGKILL follows
            seconds = time.monotonic() - started
        finally:
            _signal_group(process, signal.SIGKILL)
            process.wait()
    return timed_out, process.returncode, seconds


def _state_items(workspace: Path) -> Dict[str, object]:
    """The `items` of state.json; empty when it cannot be read under the rules of 5.3 of card
    O-10.

    Validates:  state.json -> a regular file, at most STATE_MAX_BYTES, UTF-8 JSON
    Fails with: never fails
    Invariants: read-only
    """
    path = workspace / ".agentic-backlog" / "state.json"
    try:
        if path.is_symlink() or not path.is_file():
            return {}
        with path.open("rb") as handle:
            raw = handle.read(STATE_MAX_BYTES + 1)
        if len(raw) > STATE_MAX_BYTES:
            return {}
        state = json.loads(raw.decode("utf-8"))
    except (OSError, ValueError, RecursionError):
        return {}
    items = state.get("items") if isinstance(state, dict) else None
    return items if isinstance(items, dict) else {}


def read_unit(workspace: Path) -> Tuple[str, str]:
    """The route and the status of the unit in state.json.

    Validates:  state.json -> 5.3 of card O-02
    Fails with: never fails; what it cannot read is `unknown`
    Invariants: returns only values of ROUTES and UNIT_STATUSES
    """
    item = _state_items(workspace).get(ENTRY_ITEM)
    if not isinstance(item, dict):
        item = {}
    route, status = item.get("method"), item.get("status")
    return (route if route in ROUTES else "unknown",
            status if status in UNIT_STATUSES else "unknown")


def read_fix_passes(workspace: Path) -> Optional[int]:
    """The fix passes of the unit: the `fix-pass` stage lines of ENTRY_ITEM in the workspace's
    usage log; None when the log cannot be read under the rules of 5.1.

    Validates:  each line of .agentic-backlog/usage.jsonl -> 5.1
    Fails with: a log that is missing, not a regular file, over USAGE_MAX_BYTES, or unreadable
                -> returns None
    Invariants: read-only; returns a count only, never text of the log
    """
    path = workspace / ".agentic-backlog" / "usage.jsonl"
    try:
        if path.is_symlink() or not path.is_file():
            return None
        count = 0
        read = 0
        with path.open("rb") as handle:
            while True:
                raw = handle.readline(USAGE_MAX_BYTES - read + 1)
                if not raw:
                    break
                read += len(raw)
                if read > USAGE_MAX_BYTES:
                    return None
                try:
                    line = json.loads(raw.decode("utf-8", errors="replace"))
                except (ValueError, RecursionError):
                    continue
                if (isinstance(line, dict) and type(line.get("v")) is int
                        and line.get("v") == 1 and line.get("kind") == "stage"
                        and line.get("stage") == FIX_PASS_STAGE
                        and line.get("item") == ENTRY_ITEM):
                    count += 1
        return count
    except OSError:
        return None


def state_branch(workspace: Path) -> Optional[str]:
    """The branch that state.json names, when the workspace has it; else None.

    Validates:  state.json -> 5.3 of card O-10
    Fails with: a state that breaks a rule of 5.3 -> returns None; git that cannot list the
                branches -> BenchError
    Invariants: read-only; no text of state.json is a git argument
    """
    items = _state_items(workspace)
    named = [item["branch"] for item in items.values()
             if isinstance(item, dict) and item.get("branch") is not None]
    if not named or not all(isinstance(name, str) and name == named[0] for name in named):
        return None
    # --git-dir: without its .git, git would answer for a repository above the workspace.
    refs = _git(workspace, "--git-dir=.git", "for-each-ref", "--format=%(refname)",
                "refs/heads/")
    # Not splitlines(): a branch name may hold characters that it takes as line ends.
    known = refs.decode("utf-8", errors="surrogateescape").split("\n")
    return named[0] if "refs/heads/" + named[0] in known else None


def _copy_branch(workspace: Path, branch: str, run_dir: Path) -> Path:
    """Return a new folder of the run folder with the committed files of a local branch.

    Validates:  none — internal, the branch comes from state_branch
    Fails with: OSError or BenchError
    Invariants: the workspace is read, never changed
    """
    copy = Path(tempfile.mkdtemp(prefix="branch-", dir=str(run_dir)))
    # Fetch and check out, not `git archive`, which leaves out files marked export-ignore.
    _git(copy, "init", "--quiet")
    _git(copy, "fetch", "--quiet", "--no-tags", "--", str(workspace), "refs/heads/" + branch)
    _git(copy, "checkout", "--quiet", "--detach", "FETCH_HEAD")
    return copy


def place_hidden_tests(task: Task, workspace: Path) -> None:
    """Replace <workspace>/hidden_tests with a copy of the task's hidden/ folder. `workspace`
    is the folder to score: the run's workspace or the copy of its branch.

    Validates:  none — internal, inputs validated by `bench.py run`
    Fails with: OSError
    Invariants: a symbolic link called hidden_tests is unlinked, never followed
    """
    target = workspace / HIDDEN_DIR
    if target.is_symlink():
        target.unlink()
    elif target.is_dir():
        _make_writable(target)
        shutil.rmtree(str(target))
    elif target.exists():
        target.unlink()
    shutil.copytree(str(task.folder / "hidden"), str(target))


def _number(value: object) -> Optional[float]:
    """`value` when it is a finite number, 0 or more; else None."""
    if type(value) not in (int, float):
        return None
    try:
        finite = math.isfinite(value)
    except OverflowError:
        return None
    return value if finite and value >= 0 else None


def _count(value: object) -> Optional[int]:
    """`value` when it is an integer, 0 or more; else None."""
    return value if type(value) is int and value >= 0 else None


def _total(first: Optional[float], second: Optional[float]) -> Optional[float]:
    return None if first is None or second is None else _number(first + second)


def _models(usage: object) -> Dict[str, Dict[str, Optional[float]]]:
    """The `models` of 5.3 from the `modelUsage` of a result event."""
    models: Dict[str, Dict[str, Optional[float]]] = {}
    if not isinstance(usage, dict):
        return models
    for name, raw in usage.items():
        fields = raw if isinstance(raw, dict) else {}
        values = {key: _count(fields.get(source)) for key, source in _TOKEN_KEYS}
        values["cost_usd"] = _number(fields.get("costUSD"))
        safe = name if re.fullmatch(MODEL_PATTERN, name) else _OTHER_MODEL
        if safe in models:
            values = {key: _total(models[safe][key], value) for key, value in values.items()}
        models[safe] = values
    return models


def _last_result_event(stream: Path) -> Optional[Dict[str, object]]:
    last = None
    try:
        with stream.open("rb") as handle:
            for line in handle:
                try:
                    event = json.loads(line.decode("utf-8", errors="replace"))
                except (ValueError, RecursionError):
                    continue
                if isinstance(event, dict) and event.get("type") == "result":
                    last = event
    except OSError:
        return last     # a stream that cannot be read holds no further event
    return last


def read_stream(stream: Path, timed_out: bool, exit_code: int) -> Outcome:
    """Say how the session ended and what it reported (5.5 of the card).

    Validates:  every event is external data -> the table of 5.5 and the number and name rules
                of 5.3
    Fails with: never raises for the content of the stream
    Invariants: no text of the stream is returned, except model names that match MODEL_PATTERN
    """
    event = _last_result_event(stream)
    if timed_out:
        end = "timeout"
    elif event is None:
        end = "no-result"
    elif event.get("subtype") == "error_max_budget_usd":
        end = "budget"
    elif (event.get("subtype") != "success" or event.get("is_error") is not False
          or exit_code != 0):
        end = "error"
    else:
        end = "finished"
    if event is None:
        return Outcome(end, None, {})
    return Outcome(end, _number(event.get("total_cost_usd")), _models(event.get("modelUsage")))


def _hidden_test_passes(command: List[str], workspace: Path, env: Dict[str, str]) -> bool:
    _check_signal()
    try:
        process = subprocess.Popen(
            command, cwd=str(workspace), env=env, stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except (OSError, ValueError):
        return False        # a command that does not start is not a pass
    try:
        with _interruptible():
            return process.wait(timeout=TEST_TIMEOUT_S) == 0
    except subprocess.TimeoutExpired:
        return False
    finally:
        _signal_group(process, signal.SIGKILL)
        process.wait()


def score(task: Task, workspace: Path) -> int:
    """Run each hidden test file and return how many passed.

    Validates:  none — internal, inputs validated by `bench.py run`
    Fails with: never raises for a test that fails, times out or does not start
    Invariants: the tests get only PATH, LANG, LC_ALL and TMPDIR
    """
    env = {name: os.environ[name] for name in ("PATH", "LANG", "LC_ALL", "TMPDIR")
           if name in os.environ}
    return sum(
        _hidden_test_passes(
            [HIDDEN_DIR + "/" + name if item == "{file}" else item
             for item in task.test_command], workspace, env)
        for name in task.hidden_tests)


def _score_delivery(arm: Arm, task: Task, workspace: Path,
                   run_dir: Path) -> Tuple[str, Optional[int]]:
    """Run the hidden tests on what the arm delivered; return the `deliverable` of the result
    and how many passed.

    Validates:  none — internal, inputs validated by `bench.py run`
    Fails with: never raises for a failure of the harness or of git -> (`not checked`, None)
    Invariants: writes only in the run folder; no hidden test runs without a deliverable
    """
    try:
        folder, delivered = workspace, "workspace"
        if arm.deliverable == "state-branch":
            branch = state_branch(workspace)
            if branch is None:
                return _NO_DELIVERABLE, None
            folder, delivered = _copy_branch(workspace, branch, run_dir), "branch"
        place_hidden_tests(task, folder)
        return delivered, score(task, folder)
    # RecursionError: the removal of a very deep hidden_tests that the session left.
    except (OSError, RecursionError, BenchError):   # shutil.Error is an OSError
        _check_signal()         # a signal that also stopped git is no git failure
        return NOT_CHECKED, None


# -- task check ----------------------------------------------------------------------------


def _node_missing(task: Task) -> bool:
    """Whether the test command is `node` and the PATH that `score` passes on has none."""
    if task.test_command[0] != "node":
        return False
    # The tests start in the workspace, where a relative PATH entry names another folder.
    path = os.environ.get("PATH", os.defpath).split(os.pathsep)
    return shutil.which("node", path=os.pathsep.join(filter(os.path.isabs, path))) is None


def _names_a_hidden_thing(task: Task, start: Path) -> Optional[str]:
    """The reason when the prompt, or a path or a file of `start`, holds the task id or a
    hidden-test name; else None."""
    marks = [mark.encode("utf-8") for mark in (task.id, *task.hidden_tests)]

    def holds_one(data: bytes) -> bool:
        return any(mark in data for mark in marks)

    if holds_one(task.prompt.encode("utf-8")):
        return "prompt.md names the task id or a hidden test"
    for current, folders, files in os.walk(str(start)):
        for name in folders + files:
            path = Path(current, name)
            if holds_one(os.fsencode(path.relative_to(start).as_posix())):
                return "a path in start/ names the task id or a hidden test"
            if path.is_file() and holds_one(path.read_bytes()):
                return "a file in start/ names the task id or a hidden test"
    return None


def _passed_on(task: Task, tree: str, folder: Path) -> int:
    """How many hidden tests pass on a copy, at `folder`, of the task's `tree` folder."""
    shutil.copytree(str(task.folder / tree), str(folder))
    place_hidden_tests(task, folder)
    return score(task, folder)


def check_task(task: Task) -> Optional[str]:
    """None when the task breaks no rule, else the reason. Without `node`, the tests of a
    `node` task are not run, and the caller prints the skip line instead of `ok`.

    Validates:  the rules of 5.1 of card O-03, except load_task, which its caller runs
    Fails with: a broken rule, or a tree that cannot be copied or read -> returns the reason
    Invariants: the task folder is read, never changed; the tests run on temporary copies
    """
    try:
        temporary = Path(tempfile.mkdtemp(prefix="bench-check-")).resolve()
    except OSError:
        return "a temporary folder cannot be created"
    try:
        # The rules are read on a copy, which resolves links as the workspace of a run does.
        start = temporary / "rules"
        shutil.copytree(str(task.folder / "start"), str(start))
        reason = _names_a_hidden_thing(task, start)
        if reason is not None:
            return reason
        for name in ("backlog.md", ".claude"):
            if os.path.lexists(str(start / name)):
                return "start/ has %s at its top level" % name
        if _node_missing(task):
            return None
        if _passed_on(task, "start", temporary / "start"):
            return "a hidden test passes on start/"
        if _passed_on(task, "reference", temporary / "reference") != len(task.hidden_tests):
            return "a hidden test fails on reference/"
        return None
    # RecursionError: the removal of a very deep hidden_tests of a tree.
    except (OSError, RecursionError):               # shutil.Error is an OSError
        _check_signal()
        return "start/ or reference/ cannot be copied or read"
    finally:
        _remove_tree(temporary)


def _check(options: argparse.Namespace) -> int:
    with _path_check("--tasks-dir"):
        tasks_dir = Path(options.tasks_dir).resolve()
        names = sorted(path.name for path in tasks_dir.iterdir() if path.is_dir())
    if not names:
        raise BenchError("--tasks-dir has no task")
    failed = False
    with _exit_on_signals():
        for name in names:
            _check_signal()
            line = "ok"
            try:
                if not _is_id(name):
                    raise BenchError("the folder name is not a valid id")
                task = load_task(tasks_dir, name)
                reason = check_task(task)
                if reason is None and _node_missing(task):
                    line = "skipped (node not found)"
            except BenchError as error:
                reason = str(error)
            if reason is not None:
                failed = True
                line = "FAILED " + reason
            # A name that is no id can hold line breaks or bytes that cannot be printed.
            print("%s: %s" % (name if _is_id(name) else ascii(name), line), flush=True)
    return 1 if failed else 0


# -- contamination -------------------------------------------------------------------------


def markers(task: Task) -> Tuple[str, ...]:
    """The texts that show that a session named the harness (5.2).

    Validates:  none — internal, the task comes from load_task
    Fails with: never fails
    Invariants: none
    """
    return (str(_HERE), task.folder.parent.name + "/" + task.id, *task.hidden_tests)


def review_prompt(arm: Arm, diff: Diff) -> str:
    """The text of -p of a review run (5.2).

    Validates:  none — internal, inputs validated by load_arm and load_diff
    Fails with: never fails
    Invariants: pure
    """
    if arm.review_entry is None:
        return diff.prompt
    return arm.review_entry + "\n\n" + diff.prompt


def diff_markers(diff: Diff) -> Tuple[str, ...]:
    """The texts that show that a session named the harness or the manifest (5.2).

    Validates:  none — internal, the diff comes from load_diff
    Fails with: never fails
    Invariants: pure
    """
    return (str(_HERE), diff.folder.parent.name + "/" + diff.id,
            *[line.id for line in diff.lines])


def _texts(line: str) -> Iterator[str]:
    """The strings and keys of a JSON line at any depth; any other line as it is."""
    try:
        value = json.loads(line)
    except (ValueError, RecursionError):
        yield line
        return
    pending = [value]
    while pending:                  # not recursive: the depth is the session's choice
        value = pending.pop()
        if isinstance(value, str):
            yield value
        elif isinstance(value, dict):
            pending.extend(value.keys())
            pending.extend(value.values())
        elif isinstance(value, list):
            pending.extend(value)


def contamination(stream: Path, marks: Tuple[str, ...]) -> str:
    """`contaminated`, `clean`, or `not checked` when the stream cannot be read.

    Validates:  each line of the stream -> 5.2 of card O-10
    Fails with: a stream that cannot be read, or is not a regular file -> returns `not checked`
    Invariants: no text of the stream is returned
    """
    # A marker is not named when the text goes on, as in the name of a sibling folder.
    named = re.compile(r"(?:%s)(?![\w-])" % "|".join(re.escape(mark) for mark in marks))
    try:
        # The session could have put a link or a pipe in the place of its stream.
        if stream.is_symlink() or not stream.is_file():
            return NOT_CHECKED
        with stream.open("rb") as handle:
            for line in handle:
                if any(named.search(text)
                       for text in _texts(line.decode("utf-8", errors="replace"))):
                    return _CONTAMINATED
    except OSError:
        return NOT_CHECKED
    return _CLEAN


def read_findings(stream: Path) -> Optional[List[Tuple[str, int]]]:
    """The (path, line) findings of the session's final message, or None when it reported none
    in the format of 5.2.

    Validates:  the last result event and each line of its result text -> 5.2
    Fails with: a stream that cannot be read, no final message, no finding line, a malformed one,
                or more than FINDINGS_MAX findings -> None
    Invariants: returns (path, line) pairs only, never other text of the stream
    """
    event = _last_result_event(stream)
    if event is None:
        return None
    text = event.get("result")
    if not isinstance(text, str):
        return None
    findings: List[Tuple[str, int]] = []
    none_found = False
    for line in text.splitlines():
        if not line.startswith(FINDING_PREFIX):
            continue
        if line == FINDING_NONE:
            none_found = True
            continue
        match = re.fullmatch(FINDING_PATTERN, line)
        if match is None:
            return None
        path = match.group(1)
        if path.startswith("./"):
            path = path[2:]
        if (path == "" or path[0].isspace() or path[-1].isspace() or path.startswith("/")
                or "\\" in path or "\0" in path or ".." in path.split("/")):
            return None
        number = int(match.group(2))
        if number == 0:
            return None
        findings.append((path, number))
        if len(findings) > FINDINGS_MAX:        # a count of the findings, bounded as read
            return None
    if none_found and findings:
        return None
    if not none_found and not findings:
        return None
    return findings


def match_findings(diff: Diff, findings: List[Tuple[str, int]]) -> Tuple[Tuple[str, ...], int]:
    """The sorted ids of the manifest lines the findings catch, and the false positives.

    Validates:  findings -> from read_findings; diff -> from load_diff
    Fails with: never fails
    Invariants: pure; a manifest line is caught at most once; the ids are sorted and different
    """
    caught = set()
    false_positives = 0
    seen = set()
    for path, number in findings:
        key = (path, number)
        if key in seen:                     # a finding given twice counts once
            continue
        seen.add(key)
        found = next((line.id for line in diff.lines
                      if line.file == path and line.line_from <= number <= line.line_to), None)
        if found is None:
            false_positives += 1
        else:
            caught.add(found)
    return tuple(sorted(caught)), false_positives


# -- result files --------------------------------------------------------------------------


def _require(condition: object, key: str) -> None:
    if not condition:
        raise BenchError("invalid value of " + key)


def _is_amount(value: object) -> bool:
    return _number(value) is not None


def _is_time(value: object, pattern: str, layout: str) -> bool:
    if not isinstance(value, str) or not re.fullmatch(pattern, value):
        return False
    try:
        datetime.strptime(value, layout)
    except ValueError:
        return False
    return True


def _is_run(value: object) -> bool:
    return (isinstance(value, str) and re.fullmatch(_RUN_PATTERN, value) is not None
            and _is_time(value[:16], r".{16}", _RUN_TIME_FORMAT))


def _check_models(models: object) -> None:
    _require(isinstance(models, dict), "models")
    for name, values in models.items():
        _require(name == _OTHER_MODEL or re.fullmatch(MODEL_PATTERN, name), "models")
        _require(isinstance(values, dict) and set(values) == _MODEL_KEYS, "models")
        for key, _ in _TOKEN_KEYS:
            _require(values[key] is None or _count(values[key]) is not None, "models")
        _require(values["cost_usd"] is None or _is_amount(values["cost_usd"]), "models")


def _reject_constant(_: str) -> NoReturn:
    raise ValueError("not a finite number")


def parse_result(data: bytes, run: str) -> Dict[str, object]:
    """Return the result of 5.3, or raise BenchError.

    Validates:  data -> the table of 5.3 and the values of 5.1 of card O-10, where `none` needs
                hidden_passed null and `workspace` and `branch` need a number; route and
                unit_status -> 5.3 of card O-02, both null or neither; fix_passes -> null or an
                integer from 0 to USAGE_MAX_BYTES, and null when route is null (5.1 of card
                O-05); run -> equal to the `run` key
    Fails with: any difference -> BenchError that names the key, never its value
    Invariants: reads nothing but its arguments
    """
    if len(data) > RESULT_MAX_BYTES:
        raise BenchError("larger than %d bytes" % RESULT_MAX_BYTES)
    try:
        result = json.loads(data.decode("utf-8"), parse_constant=_reject_constant)
    except (ValueError, RecursionError):
        raise BenchError("not UTF-8 JSON") from None
    if not isinstance(result, dict):
        raise BenchError("not an object with the keys of version 1")
    missing = [key for key in _RESULT_KEYS if key not in result]
    if missing:
        raise BenchError("missing key " + ", ".join(missing))
    if set(result) != set(_RESULT_KEYS):
        raise BenchError("a key that version 1 does not have")
    _require(_is_version(result["version"]), "version")
    _require(_is_run(result["run"]) and result["run"] == run, "run")
    _require(_is_time(result["started_at"], _STARTED_PATTERN, _STARTED_FORMAT), "started_at")
    _require(_is_id(result["arm"]), "arm")
    _require(_is_id(result["task"]), "task")
    _require(result["end"] in ENDS, "end")
    _require(_is_amount(result["budget_usd"]) and result["budget_usd"] > 0, "budget_usd")
    _require(result["cost_usd"] is None or _is_amount(result["cost_usd"]), "cost_usd")
    wall = result["wall_s"]
    _require(_is_amount(wall) and round(wall, 1) == wall, "wall_s")
    _check_models(result["models"])
    commit = result["plugin_commit"]
    _require(commit is None or (isinstance(commit, str)
                                and re.fullmatch(_COMMIT_PATTERN, commit)), "plugin_commit")
    version = result["plugin_version"]
    _require(version is None or (isinstance(version, str)
                                 and re.fullmatch(_PLUGIN_VERSION_PATTERN, version)),
             "plugin_version")
    _require(result["contamination"] in _CONTAMINATIONS, "contamination")
    kind = result["kind"]
    _require(kind in ("task", "diff"), "kind")
    if kind == "diff":
        # A review result: the seven delivery keys are null (5.2 of card O-13), and the three
        # seeded keys hold the review. `_counted` lets only `contamination` decide.
        for key in ("hidden_total", "hidden_passed", "accepted", "deliverable", "fix_passes",
                    "route", "unit_status"):
            _require(result[key] is None, key)
        seeded_total = result["seeded_total"]
        _require(type(seeded_total) is int and 0 <= seeded_total <= DIFF_LINES_MAX,
                 "seeded_total")
        caught = result["seeded_caught"]
        _require(caught is None or (isinstance(caught, list)
                                    and all(isinstance(item, str)
                                            and re.fullmatch(ID_PATTERN, item) for item in caught)
                                    and len(set(caught)) == len(caught)
                                    and len(caught) <= seeded_total), "seeded_caught")
        false_positives = result["false_positives"]
        _require(false_positives is None
                 or (_count(false_positives) is not None
                     and false_positives <= FINDINGS_MAX), "false_positives")
        # The two are null together: a run that was not reviewed has neither.
        if caught is None:
            _require(false_positives is None, "seeded_caught")
        else:
            _require(false_positives is not None, "false_positives")
        return result
    # A result of `kind` `task`: every rule of O-08 to O-05, with the three seeded keys null.
    for key in ("seeded_total", "seeded_caught", "false_positives"):
        _require(result[key] is None, key)
    total, passed = result["hidden_total"], result["hidden_passed"]
    _require(type(total) is int and 1 <= total <= _HIDDEN_MAX, "hidden_total")
    _require(passed is None or (type(passed) is int and 0 <= passed <= total), "hidden_passed")
    accepted = result["end"] == "finished" and passed == total
    _require(result["accepted"] is accepted, "accepted")
    deliverable = result["deliverable"]
    _require(deliverable in _RESULT_DELIVERABLES, "deliverable")
    if deliverable != NOT_CHECKED:
        _require((passed is None) == (deliverable == _NO_DELIVERABLE),
                 "hidden_passed for this deliverable")
    route, status = result["route"], result["unit_status"]
    _require(route is None or route in ROUTES, "route")
    _require(status is None or status in UNIT_STATUSES, "unit_status")
    _require((route is None) == (status is None), "route and unit_status")
    fix = result["fix_passes"]
    # Bounded like the read: a count over USAGE_MAX_BYTES cannot come from read_fix_passes, as a
    # line of the log is at least one byte.
    _require(fix is None or (_count(fix) is not None and fix <= USAGE_MAX_BYTES), "fix_passes")
    _require(route is not None or fix is None, "fix_passes")
    return result


def write_result(results_dir: Path, result: Dict[str, object]) -> Path:
    """Write `result` as <results_dir>/<run>.json and return its path.

    Validates:  passes its own output through parse_result before the rename
    Fails with: OSError or BenchError
    Invariants: an existing result file is never replaced; no partial *.json file is left
    """
    run = str(result["run"])
    data = (json.dumps(result, indent=2, allow_nan=False) + "\n").encode("utf-8")
    parse_result(data, run)
    target = results_dir / (run + ".json")
    temporary = results_dir / (run + ".tmp")
    created = False
    try:
        with temporary.open("xb") as handle:
            created = True
            handle.write(data)
        # rename replaces an existing file without a word, so look first.
        if os.path.lexists(str(target)):
            raise FileExistsError("the result file exists")
        os.rename(str(temporary), str(target))
        created = False
    finally:
        if created:
            temporary.unlink()
    return target


# -- batch records -------------------------------------------------------------------------


def parse_record(data: bytes, batch: str) -> Dict[str, object]:
    """Return the record of 5.2, or raise BenchError.

    Validates:  data -> the table of 5.2, at most RESULT_MAX_BYTES
    Fails with: any difference -> BenchError without a value of the file
    Invariants: none
    """
    if len(data) > RESULT_MAX_BYTES:
        raise BenchError("larger than %d bytes" % RESULT_MAX_BYTES)
    try:
        record = json.loads(data.decode("utf-8"), parse_constant=_reject_constant)
    except (ValueError, RecursionError):
        raise BenchError("not UTF-8 JSON") from None
    if not isinstance(record, dict) or set(record) != set(_RECORD_KEYS):
        raise BenchError("not an object with exactly the keys " + ", ".join(_RECORD_KEYS))
    _require(_is_version(record["version"]), "version")
    _require(_is_id(record["arm"]), "arm")
    _require(_is_id(record["task"]), "task")
    planned = record["planned"]
    _require(type(planned) is int and 1 <= planned <= MAX_RUNS, "planned")
    for key in ("max_spend_usd", "run_limit_usd"):
        _require(_is_amount(record[key]) and record[key] > 0, key)
    runs = record["runs"]
    _require(isinstance(runs, list) and 1 <= len(runs) <= planned, "runs")
    for entry in runs:
        _require(isinstance(entry, dict) and set(entry) == _RECORD_RUN_KEYS, "runs")
        _require(_is_run(entry["run"]), "run")
        _require(_is_amount(entry["budget_usd"]) and entry["budget_usd"] > 0, "budget_usd")
    names = [entry["run"] for entry in runs]
    _require(len(set(names)) == len(names) and names[0] == batch, "run")
    return record


def write_record(results_dir: Path, record: Dict[str, object]) -> None:
    """Write `record` as <results_dir>/<batch>.batch, replacing its earlier state.

    Validates:  passes its own output through parse_record before the rename
    Fails with: OSError or BenchError
    Invariants: the record file is replaced whole or not changed; no temporary file is left
    """
    batch = str(record["runs"][0]["run"])
    data = (json.dumps(record, indent=2, allow_nan=False) + "\n").encode("utf-8")
    parse_record(data, batch)
    temporary = results_dir / (batch + ".batch.tmp")
    created = False
    try:
        with temporary.open("xb") as handle:
            created = True
            handle.write(data)
        os.replace(str(temporary), str(results_dir / (batch + ".batch")))
        created = False
    finally:
        if created:
            temporary.unlink()


def _withdraw_run(results_dir: Path, record: Dict[str, object]) -> None:
    """Take the last run, whose session did not start, out of the record.

    A failure is reported, not raised: it would replace the reason why the session did not start.
    """
    runs = record["runs"]
    batch = str(runs[0]["run"])
    runs.pop()
    try:
        if runs:
            write_record(results_dir, record)
        else:
            (results_dir / (batch + ".batch")).unlink()
    except (OSError, BenchError):
        print("bench: the batch record still names a run that did not start", file=sys.stderr)


# -- report --------------------------------------------------------------------------------


def _money(value: Optional[float]) -> str:
    return "unknown" if value is None else "%.2f" % value


def _plugin_cell(commit: Optional[str], version: Optional[str]) -> str:
    if commit is None:
        return "none"
    return "%s (%s)" % (version or "unknown", commit[:7])


def _counted(result: Dict[str, object]) -> str:
    """The Counted cell of a result (5.4 of card O-10, 5.2 of card O-13); only "yes" counts. A
    review result has no deliverable, so only `contamination` decides it."""
    if result["kind"] == "diff":
        if result["contamination"] == _CONTAMINATED:
            return "no (contaminated)"
        if result["contamination"] == _CLEAN:
            return "yes"
        return "no (%s)" % NOT_CHECKED
    if result["contamination"] == _CONTAMINATED:
        return "no (contaminated)"
    if result["contamination"] == _CLEAN and result["deliverable"] != NOT_CHECKED:
        return "yes"
    return "no (%s)" % NOT_CHECKED


def _report_row(result: Dict[str, object], cut: bool) -> str:
    """The row of one result; `cut` says that the maximum cut the run."""
    if result["kind"] == "diff":
        # A review row (5.5 of card O-13): the Hidden tests cell is `seeded <caught>/<total>` or
        # `not reviewed`; the Accepted cell is `n/a`.
        hidden = ("not reviewed" if result["seeded_caught"] is None
                  else "seeded %d/%d" % (len(result["seeded_caught"]), result["seeded_total"]))
        cells = (
            result["run"], result["arm"], result["task"], result["started_at"],
            "budget (maximum)" if cut else result["end"],
            hidden,
            "n/a",
            _money(result["cost_usd"]),
            _money(result["budget_usd"]),
            "%.1f" % result["wall_s"],
            _plugin_cell(result["plugin_commit"], result["plugin_version"]),
            ", ".join(sorted(result["models"])) or "none",
            _counted(result),
        )
        return "| " + " | ".join(str(cell) for cell in cells) + " |"
    passed = result["hidden_passed"]
    if result["deliverable"] == _NO_DELIVERABLE:
        hidden = "no deliverable"
    else:
        hidden = "%s/%d" % ("unknown" if passed is None else passed, result["hidden_total"])
    cells = (
        result["run"], result["arm"], result["task"], result["started_at"],
        "budget (maximum)" if cut else result["end"],
        hidden,
        "yes" if result["accepted"] else "no",
        _money(result["cost_usd"]),
        _money(result["budget_usd"]),
        "%.1f" % result["wall_s"],
        _plugin_cell(result["plugin_commit"], result["plugin_version"]),
        ", ".join(sorted(result["models"])) or "none",
        _counted(result),
    )
    return "| " + " | ".join(str(cell) for cell in cells) + " |"


def _missing_row(record: Dict[str, object], entry: Dict[str, object]) -> str:
    """The row of a run that the record names and that has no result file."""
    run = str(entry["run"])
    started = datetime.strptime(run[:16], _RUN_TIME_FORMAT).strftime(_STARTED_FORMAT)
    cells = (
        run, record["arm"], record["task"], started, "no result file", "unknown", "no",
        "unknown", _money(entry["budget_usd"]), "unknown", "unknown", "unknown",
        "no (no result file)",
    )
    return "| " + " | ".join(str(cell) for cell in cells) + " |"


def _cut_runs(results: Dict[str, Dict[str, object]],
              record: Dict[str, object]) -> Set[str]:
    """The runs of the record that ended on a budget below the run limit."""
    cut = set()
    for entry in record["runs"]:
        result = results.get(entry["run"])
        if (result is not None and result["end"] == "budget"
                and result["budget_usd"] < record["run_limit_usd"]):
            cut.add(entry["run"])
    return cut


def _batch_row(batch: str, record: Dict[str, object],
               results: Dict[str, Dict[str, object]], partial: bool) -> str:
    charged = sum((charge(Decimal(repr(entry["budget_usd"])), results.get(entry["run"]))
                   for entry in record["runs"]), Decimal(0))
    found = sum(entry["run"] in results for entry in record["runs"])
    cells = (
        batch, record["arm"], record["task"], "%d/%d" % (found, record["planned"]),
        _money(record["max_spend_usd"]), _money(record["run_limit_usd"]),
        "{:.2f}".format(charged), "partial" if partial else "complete",
    )
    return "| " + " | ".join(str(cell) for cell in cells) + " |"


def route_class(result: Dict[str, object]) -> Optional[str]:
    """The route class of a result (5.5 of card O-05): `<route>/<unit_status>`; None for an arm
    without `entry`.

    Validates:  result -> parse_result values (the caller guarantees)
    Fails with: never fails
    Invariants: pure; returns None, or a text made of a value of ROUTES, "/" and a value of
                UNIT_STATUSES
    """
    route, status = result["route"], result["unit_status"]
    return None if route is None else "%s/%s" % (route, status)


def arm_figures(results: List[Dict[str, object]]) -> Dict[str, Dict[str, object]]:
    """One item per arm of the results, over the counted runs: `counted`, `total`, `accepted`,
    `hidden_passed`, `hidden_total`, `cost_sum` (None when a counted run has cost_usd null),
    `wall` (the median), `wall_min`, `wall_max`, `fix_passes` (None when a counted run has
    it null) and `routes` (class -> count, over the counted runs that have a route).

    Validates:  results -> parse_result values (the caller guarantees)
    Fails with: never fails
    Invariants: pure; the figures come from the counted runs (O-10 5.4), and `total` is every
                run of the arm
    """
    by_arm: Dict[str, List[Dict[str, object]]] = {}
    for result in results:
        by_arm.setdefault(str(result["arm"]), []).append(result)
    figures: Dict[str, Dict[str, object]] = {}
    for arm, arm_results in by_arm.items():
        counted = [result for result in arm_results if _counted(result) == "yes"]
        walls = sorted(result["wall_s"] for result in counted)
        routes: Dict[str, int] = {}
        for name in (route_class(result) for result in counted):
            if name is not None:
                routes[name] = routes.get(name, 0) + 1
        if not walls:
            wall = wall_min = wall_max = None
        else:
            middle = len(walls) // 2
            # The mean of the middle two is exact in decimal, on the one-decimal cells the report
            # prints: the report rounds it half up (5.2 of card O-05), so a float mean that fell
            # just under an exact tie (0.1 and 4.6 give 2.35) would round the other way.
            wall = (walls[middle] if len(walls) % 2
                    else float((Decimal(repr(walls[middle - 1])) + Decimal(repr(walls[middle])))
                               * Decimal("0.5")))
            wall_min, wall_max = walls[0], walls[-1]
        figures[arm] = {
            "counted": len(counted),
            "total": len(arm_results),
            "accepted": sum(1 for result in counted if result["accepted"]),
            "hidden_passed": (None if any(result["hidden_passed"] is None for result in counted)
                              else sum(result["hidden_passed"] for result in counted)),
            "hidden_total": sum(result["hidden_total"] for result in counted),
            "cost_sum": (None if any(result["cost_usd"] is None for result in counted)
                         else sum(result["cost_usd"] for result in counted)),
            "wall": wall,
            "wall_min": wall_min,
            "wall_max": wall_max,
            "fix_passes": (None if any(result["fix_passes"] is None for result in counted)
                           else sum(result["fix_passes"] for result in counted)),
            "routes": routes,
        }
    return figures


def review_figures(results: List[Dict[str, object]]) -> Dict[str, Dict[str, object]]:
    """One item per arm of the results of kind `diff`: `counted`, `total`, `not_reviewed` (the
    counted runs that were not reviewed), `reviewed`, `caught`, `seeded` and `false_positives`;
    the last three are None when `reviewed` is 0.

    Validates:  results -> parse_result values (the caller guarantees)
    Fails with: never fails
    Invariants: pure; the figures come from the reviewed counted review runs (J-6), and
                `not_reviewed` counts the other counted runs; results of kind task give no item
    """
    by_arm: Dict[str, List[Dict[str, object]]] = {}
    for result in results:
        if result["kind"] == "diff":
            by_arm.setdefault(str(result["arm"]), []).append(result)
    figures: Dict[str, Dict[str, object]] = {}
    for arm, arm_results in by_arm.items():
        counted = [result for result in arm_results if _counted(result) == "yes"]
        reviewed = [result for result in counted if result["seeded_caught"] is not None]
        if reviewed:
            caught = sum(len(result["seeded_caught"]) for result in reviewed)
            seeded = sum(result["seeded_total"] for result in reviewed)
            false_positives = sum(result["false_positives"] for result in reviewed)
        else:
            caught = seeded = false_positives = None
        figures[arm] = {
            "counted": len(counted),
            "total": len(arm_results),
            "not_reviewed": len(counted) - len(reviewed),
            "reviewed": len(reviewed),
            "caught": caught,
            "seeded": seeded,
            "false_positives": false_positives,
        }
    return figures


def cost_per_accepted(figures: Dict[str, object]) -> Optional[float]:
    """The cost per accepted task (5.2 of card O-05); None when `accepted` is 0 or `cost_sum`
    is None.

    Validates:  figures -> from arm_figures
    Fails with: never fails
    Invariants: None when the arm has no accepted run or a counted run has an unknown cost
    """
    if figures["accepted"] == 0 or figures["cost_sum"] is None:
        return None
    return figures["cost_sum"] / figures["accepted"]


def _cost_cell(cost: float) -> Decimal:
    """The two-decimal cost cell of the Arms section (5.2 of card O-05), exactly the figure
    `"%.2f"` prints: `Decimal("%.2f" % cost)`, never a quantized cell of its own.

    Validates:  cost -> a float figure of the Arms section
    Fails with: never fails
    Invariants: pure; exactly the two-decimal cell `"%.2f"` prints, `Decimal("%.2f" % cost)`
    """
    return Decimal("%.2f" % cost)


def cost_condition(figures: Dict[str, object],
                   reference: Optional[Dict[str, object]]) -> Optional[str]:
    """Condition 1 of 5.1 for the variant: None when its cost per accepted task is at least 20%
    below the reference's on the printed cells; `reject` when it is above; a `no data (<reason>)`
    text otherwise. The reasons name the variant's delivery figures and the reference's cost.

    Validates:  figures -> from arm_figures; reference -> from arm_figures or None
    Fails with: never fails
    Invariants: pure; None, `reject`, or a `no data` reason of the first four of 5.1, in that
                order; the comparison is on the printed two-decimal cells against
                `* Decimal("0.8")`
    """
    if figures["counted"] == 0:
        return "no data (no counted run)"
    if figures["accepted"] == 0:
        return "no data (no accepted run)"
    cost = cost_per_accepted(figures)
    if cost is None:
        return "no data (a cost is unknown)"
    if reference is None or cost_per_accepted(reference) is None:
        return "no data (the reference arm has no cost per accepted task)"
    return (None if _cost_cell(cost) <= _cost_cell(cost_per_accepted(reference))
            * Decimal("0.8") else "reject")


def hidden_condition(figures: Dict[str, object],
                     reference: Optional[Dict[str, object]]) -> Optional[str]:
    """Condition 2 of 5.1 for the variant: None when it passes not fewer hidden tests than the
    reference; `reject` when fewer; a `no data (<reason>)` text when a figure is unknown.

    Validates:  figures -> from arm_figures; reference -> from arm_figures or None
    Fails with: never fails
    Invariants: pure; None, `reject`, or `no data (a hidden-tests figure is missing)`
    """
    if reference is None or figures["hidden_passed"] is None or reference["hidden_passed"] is None:
        return "no data (a hidden-tests figure is missing)"
    if figures["hidden_passed"] < reference["hidden_passed"]:
        return "reject"
    return None


def seeded_condition(review_results: List[Dict[str, object]]) -> Optional[str]:
    """Condition 3 of 5.1 over the results of `kind` `diff`: None when the variant misses no
    seeded bug the reference catches in at least 2 of its counted runs; `reject` when it misses
    one; a `no data (<reason>)` text otherwise, `no data (a seeded review figure is missing)` when
    a counted run of either arm on a seeded diff was not reviewed.

    Validates:  review_results -> parse_result values of kind diff (the caller guarantees)
    Fails with: never fails
    Invariants: pure; reads the counted review runs only (O-13 J-6) for the catch counts, and all
                review results of the reference for the seeded-diff set; a counted run that was not
                reviewed makes its arm's sample on the diff incomplete and the diff returns
                `no data (a seeded review figure is missing)`, never a constraint and never
                `reject`; returns None, `reject` or one of the last three reasons of 5.1
    """
    diffs = [result for result in review_results if result["kind"] == "diff"]
    reference = [result for result in diffs if result["arm"] == REFERENCE_ARM]
    variant = [result for result in diffs if result["arm"] == VARIANT_ARM]
    seeded = sorted({str(result["task"]) for result in reference if result["seeded_total"] > 0})
    if not seeded:
        return "no data (no seeded data)"
    for diff in seeded:
        ref_counted = [result for result in reference
                       if result["task"] == diff and _counted(result) == "yes"]
        var_counted = [result for result in variant
                       if result["task"] == diff and _counted(result) == "yes"]
        # A counted run that was not reviewed makes the arm's sample on the diff incomplete:
        # the diff is `no data`, never a constraint and never `reject`, for both arms.
        if any(result["seeded_caught"] is None for result in ref_counted) or \
                any(result["seeded_caught"] is None for result in var_counted):
            return "no data (a seeded review figure is missing)"
        if len(ref_counted) < 3 or len(var_counted) < 3:
            return "no data (fewer than 3 counted runs)"
        bugs = {bug for result in ref_counted for bug in (result["seeded_caught"] or ())}
        for bug in sorted(bugs):
            # A bug constrains when the reference catches it in at least 2 of its counted runs.
            if sum(1 for result in ref_counted if bug in (result["seeded_caught"] or ())) >= 2 \
                    and not any(bug in (result["seeded_caught"] or ()) for result in var_counted):
                return "reject"
    return None


def verdict(arm: str, figures: Dict[str, object],
            reference: Optional[Dict[str, object]],
            review_results: List[Dict[str, object]]) -> str:
    """The Verdict cell of an arm (5.1): `baseline` for the reference arm, the rule's verdict for
    the variant arm, `n/a` for any other arm.

    Validates:  arm -> an arm id; figures and reference -> from arm_figures; review_results ->
                parse_result values (the caller guarantees)
    Fails with: never fails
    Invariants: pure; returns only the fixed texts of 5.1; `current` is never judged (its cell is
                always `baseline`); an arm other than `variant` always gets `n/a`; the variant's
                cell follows the three conditions in order, comparing the cells the report prints
    """
    if arm == REFERENCE_ARM:
        return "baseline"
    if arm != VARIANT_ARM:
        return "n/a"
    outcome = cost_condition(figures, reference)
    if outcome is None:
        outcome = hidden_condition(figures, reference)
    if outcome is None:
        outcome = seeded_condition(review_results)
    return "keep" if outcome is None else outcome


def render_report(results: List[Dict[str, object]], built: str,
                  records: Sequence[Tuple[str, Dict[str, object]]] = ()) -> str:
    """Return the report of 5.3, with the changes of 5.4 of card O-10, the Arms section of 5.2
    of card O-05 and the Verdict cells of 5.1 of card O-14: one row per result, and per run of
    a record that has no result file, in the order of `run`; then one row per record; then one
    row per arm.

    Validates:  none — internal, results come from parse_result and records from parse_record
    Fails with: never fails for parsed results and records
    Invariants: pure; the run rows, the Batches rows and the Reviews section stay; the Arms
                section keeps its O-05 figures and names the Verdict cells of 5.1; the verdict
                changes no row and no count
    """
    by_run = {str(result["run"]): result for result in results}
    cut: Set[str] = set()
    rows: List[Tuple[str, str]] = []
    batch_rows: List[str] = []
    missing = partial = 0
    for batch, record in sorted(records, key=lambda item: item[0]):
        lost = [entry for entry in record["runs"] if entry["run"] not in by_run]
        missing += len(lost)
        rows += [(str(entry["run"]), _missing_row(record, entry)) for entry in lost]
        batch_cut = _cut_runs(by_run, record)
        cut |= batch_cut
        found = len(record["runs"]) - len(lost)
        is_partial = found < record["planned"] or bool(batch_cut)
        partial += is_partial
        batch_rows.append(_batch_row(batch, record, by_run, is_partial))
    rows += [(run, _report_row(result, run in cut)) for run, result in by_run.items()]
    counted = [_counted(result) for result in by_run.values()]
    counts = "counted: %d; not checked: %d" % (
        counted.count("yes"), counted.count("no (%s)" % NOT_CHECKED))
    contaminated = counted.count("no (contaminated)")
    if contaminated:
        counts += "; contaminated: %d" % contaminated
    if missing:
        counts += "; no result file: %d" % missing
    lines = [
        "# Benchmark report",
        "",
        "- Built: " + built,
        "- Runs: %d (%s)" % (len(rows), counts),
    ]
    if partial:
        lines.append("- Partial: %d of %d batch(es)" % (partial, len(batch_rows)))
    lines.append("")
    if all(result["kind"] == "task" and result["contamination"] == NOT_CHECKED
           and result["deliverable"] == NOT_CHECKED for result in results):
        lines += ["No run counts yet: contamination and the deliverable are not checked.", ""]
    lines += [
        "| Run | Arm | Task | Started | End | Hidden tests | Accepted | Cost (US$) "
        "| Budget (US$) | Wall (s) | Plugin | Models | Counted |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    lines += [row for _, row in sorted(rows)]
    if batch_rows:
        lines += [
            "",
            "## Batches",
            "",
            "| Batch | Arm | Task | Results | Maximum (US$) | Run limit (US$) | Charged (US$) "
            "| State |",
            "|---|---|---|---|---|---|---|---|",
        ]
        lines += batch_rows
    lines += [
        "",
        "## Arms",
        "",
        "- Reference: " + REFERENCE_ARM,
        "",
        "| Arm | Runs | Accepted | Hidden tests | Cost per accepted (US$) | Wall (s) | Fix passes "
        "| Routes | Verdict |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    figures = arm_figures([result for result in results if result["kind"] == "task"])
    reference = figures.get(REFERENCE_ARM)
    review_results = [result for result in results if result["kind"] == "diff"]
    reviews = review_figures(results)
    with localcontext() as context:
        # The Wall cells are rounded in Decimal, as O-04 rounds: a wall is a float without an
        # upper limit, and the default context would fail on a large one.
        context.prec, context.Emax, context.Emin = MAX_PREC, MAX_EMAX, MIN_EMIN
        for arm in sorted(figures):
            arm_fig = figures[arm]
            counted, total = arm_fig["counted"], arm_fig["total"]
            runs = str(counted) if counted == total else "%d of %d" % (counted, total)
            hidden = ("no data" if arm_fig["hidden_passed"] is None
                      else "%d/%d" % (arm_fig["hidden_passed"], arm_fig["hidden_total"]))
            cost = cost_per_accepted(arm_fig)
            cost_cell = "no data" if cost is None else "%.2f" % cost
            # The median of an even count (a mean such as 1.25) rounds up at an exact tie.
            wall = ("no data" if counted == 0 else _spread_text(
                (Decimal(repr(arm_fig["wall"])), Decimal(repr(arm_fig["wall_min"])),
                 Decimal(repr(arm_fig["wall_max"]))), _TENTH))
            fix = ("no data" if arm_fig["fix_passes"] is None
                   else str(arm_fig["fix_passes"]))
            # The classes of the counted runs that have a route, in the order of their names.
            routes = arm_fig["routes"]
            routes_cell = ("no data" if counted == 0
                           else "; ".join("%s: %d" % (name, routes[name])
                                          for name in sorted(routes)) or "none")
            lines.append("| " + " | ".join((
                arm, runs, str(arm_fig["accepted"]), hidden, cost_cell, wall, fix, routes_cell,
                verdict(arm, arm_fig, reference, review_results))) + " |")
        if reviews:
            lines += [
                "",
                "## Reviews",
                "",
                "| Arm | Review runs | Seeded caught | False positives |",
                "|---|---|---|---|",
            ]
            for arm in sorted(reviews):
                review = reviews[arm]
                runs = str(review["counted"])
                if review["counted"] != review["total"]:
                    runs += " of %d" % review["total"]
                if review["not_reviewed"]:
                    runs += ", %d not reviewed" % review["not_reviewed"]
                caught = ("no data" if review["reviewed"] == 0
                          else "%d/%d" % (review["caught"], review["seeded"]))
                false_positives = ("no data" if review["reviewed"] == 0
                                   else str(review["false_positives"]))
                lines.append("| " + " | ".join(
                    (arm, runs, caught, false_positives)) + " |")
    return "\n".join(lines) + "\n"


def _read_inputs(paths: List[Path], suffix: str, kind: str,
                 parse: Callable[[bytes, str], Dict[str, object]]
                 ) -> List[Tuple[str, Dict[str, object]]]:
    """Read and parse the files of one kind, each with its name without `suffix`."""
    found = []
    for path in paths:
        name = path.name[:-len(suffix)]
        # A name is shown only when it has the form of a run: any other text may be private.
        label = path.name if _is_run(name) else "a file that is not named after a run"
        try:
            if not path.is_file():
                raise BenchError("not a regular file")
            with path.open("rb") as handle:
                data = handle.read(RESULT_MAX_BYTES + 1)
            found.append((name, parse(data, name)))
        except OSError:
            raise BenchError("invalid %s: %s: cannot be read" % (kind, label)) from None
        except BenchError as error:
            raise BenchError("invalid %s: %s: %s" % (kind, label, error)) from None
    return found


def _report(options: argparse.Namespace) -> int:
    out = Path(options.out)
    if not options.out or os.path.lexists(str(out)):
        raise BenchError("--out must name a file that does not exist")
    with _path_check("the folder of --out"):
        if not out.parent.is_dir():
            raise BenchError("the folder of --out does not exist")
    results_dir = Path(options.results_dir)
    with _path_check("--results-dir"):
        entries = sorted(results_dir.iterdir())
    paths = [path for path in entries if path.name.endswith(".json")]
    record_paths = [path for path in entries if path.name.endswith(".batch")]
    if not paths and not record_paths:
        raise BenchError("--results-dir has no result file")
    results = [result for _, result in _read_inputs(paths, ".json", "result file", parse_result)]
    records = _read_inputs(record_paths, ".batch", "batch record", parse_record)
    built = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    text = render_report(results, built, records)
    created = False
    try:
        with out.open("x", encoding="utf-8") as handle:
            created = True
            handle.write(text)
    except OSError:
        if created:
            # The failed write is what gets reported, whether or not the removal works.
            with contextlib.suppress(OSError):
                out.unlink()
        raise BenchError("the report cannot be written") from None
    runs = {str(result["run"]) for result in results}
    missing = sum(entry["run"] not in runs
                  for _, record in records for entry in record["runs"])
    print("report: %d run(s)" % (len(results) + missing))
    return 0


# -- history -------------------------------------------------------------------------------


def _select_history(results: List[Dict[str, object]], version: str,
                    commit: Optional[str]) -> List[Dict[str, object]]:
    """The counted results of plugin `version`, and of `commit` when it is not None.

    Validates:  none — internal, results come from parse_result; version and commit are checked
                by _history
    Fails with: no selected result, or two or more plugin commits -> BenchError
    Invariants: pure; the result is not empty and has one plugin_commit
    """
    selected = [result for result in results
                if result["plugin_commit"] is not None and result["plugin_version"] == version
                and (commit is None or result["plugin_commit"] == commit)
                and _counted(result) == "yes"]
    if not selected:
        raise BenchError("no counted result matches the plugin version and commit")
    commits = sorted({str(result["plugin_commit"]) for result in selected})
    if len(commits) > 1:
        raise BenchError("the results have more than one plugin commit: %s; choose one with "
                         "--plugin-commit" % ", ".join(commits))
    return selected


def _history_row(selected: List[Dict[str, object]], version: str) -> str:
    """The row of the history for the selected results, without its "\\n".

    Validates:  none — internal, inputs validated by _select_history
    Fails with: never fails
    Invariants: pure, no clock; changes no result; the line matches _HISTORY_ROW_PATTERN
    """
    # The figure functions group by arm, and a row takes the results of every arm together.
    pooled = [dict(result, arm="all") for result in selected]
    delivery = [result for result in pooled if result["kind"] == "task"]
    figures = arm_figures(delivery).get("all")
    reviews = review_figures(pooled).get("all")
    models = sorted({str(name) for result in selected for name in result["models"]})
    accepted = 0
    in_review = hidden = cost = wall = fix_passes = seeded = _NO_DATA
    if figures is not None:
        accepted = figures["accepted"]
        if all(result["unit_status"] is not None for result in delivery):
            in_review = str(sum(result["unit_status"] == "in-review" for result in delivery))
        if figures["hidden_passed"] is not None:
            hidden = "%d/%d" % (figures["hidden_passed"], figures["hidden_total"])
        per_accepted = cost_per_accepted(figures)
        if per_accepted is not None:
            cost = _money(per_accepted)
        with localcontext() as context:
            # As in render_report: the default context fails on a very large wall.
            context.prec, context.Emax, context.Emin = MAX_PREC, MAX_EMAX, MIN_EMIN
            median = Decimal(repr(figures["wall"])).quantize(_TENTH, rounding=ROUND_HALF_UP)
            wall = format(median, "f")
        if figures["fix_passes"] is not None:
            fix_passes = str(figures["fix_passes"])
    # A run that was not reviewed would make the sum look whole when it is not.
    if reviews is not None and reviews["not_reviewed"] == 0:
        seeded = "%d/%d" % (reviews["caught"], reviews["seeded"])
    cells = (
        max(str(result["started_at"]) for result in selected)[:10],
        version,
        str(selected[0]["plugin_commit"]),
        ", ".join(models) or _NO_DATA,
        str(len(delivery)),
        str(accepted),
        in_review,
        hidden,
        cost,
        wall,
        fix_passes,
        seeded,
    )
    return "| %s |" % " | ".join(cells)


def _read_history(path: Path) -> Optional[bytes]:
    """The bytes of the history file, or None when it is missing.

    Validates:  path -> existing folder; missing, or a regular file that is not a link, at most
                HISTORY_MAX_BYTES, UTF-8, exact header, then only rows
    Fails with: any difference, or a file that cannot be read -> BenchError
    Invariants: read-only
    """
    with _path_check("--history"):
        if not path.parent.is_dir():
            raise BenchError("the folder of --history does not exist")
        # Looked at before the open: a link is refused, and opening a pipe would block.
        if not path.is_symlink() and not os.path.lexists(str(path)):
            return None
        if path.is_symlink() or not path.is_file():
            raise BenchError("--history is not a regular file")
        with path.open("rb") as handle:
            data = handle.read(HISTORY_MAX_BYTES + 1)
    invalid = "--history is not a benchmark history"
    header = _HISTORY_HEADER.encode("utf-8")
    if len(data) > HISTORY_MAX_BYTES or not data.startswith(header):
        raise BenchError(invalid)
    try:
        rows = data[len(header):].decode("utf-8")
    except UnicodeDecodeError:
        raise BenchError(invalid) from None
    if rows:
        # split, not splitlines: only "\n" ends a row.
        lines = rows.split("\n")
        if lines.pop() != "" or not all(re.fullmatch(_HISTORY_ROW_PATTERN, line)
                                        for line in lines):
            raise BenchError(invalid)
    return data


def _write_history(path: Path, data: bytes) -> None:
    """Replace the file at `path` with `data`, through `<path>.tmp`.

    Validates:  none — internal, data is built by _history
    Fails with: OSError of any step -> BenchError "the history cannot be written"
    Invariants: the file is replaced whole or not changed; a temporary file it created is not left
    """
    created = False
    try:
        temporary = path.with_name(path.name + ".tmp")
        with temporary.open("xb") as handle:
            created = True
            handle.write(data)
        os.replace(str(temporary), str(path))
        created = False
    except OSError:
        raise BenchError("the history cannot be written") from None
    finally:
        # Also after an interrupt: a temporary file that stays would refuse every later call.
        if created:
            # The failed write is what gets reported, whether or not the removal works.
            with contextlib.suppress(OSError):
                temporary.unlink()


def _history(options: argparse.Namespace) -> int:
    """Add the row of one plugin commit to the history file.

    Validates:  --plugin-version and --plugin-commit -> their patterns; --results-dir -> a
                readable folder whose *.json files all pass parse_result; --history ->
                _read_history
    Fails with: invalid input, a commit that has a row, or a failed write -> BenchError
    Invariants: calls no model and no CLI; reads no clock; old bytes are a prefix of the new file
    """
    version, commit = options.plugin_version, options.plugin_commit
    if not re.fullmatch(_PLUGIN_VERSION_PATTERN, version):
        raise BenchError("--plugin-version must be <x.y.z>")
    if commit is not None and not re.fullmatch(_COMMIT_PATTERN, commit):
        raise BenchError("--plugin-commit must be 40 lowercase hex characters")
    results_dir = Path(options.results_dir)
    with _path_check("--results-dir"):
        entries = sorted(results_dir.iterdir())
    paths = [path for path in entries if path.name.endswith(".json")]
    results = [result for _, result in _read_inputs(paths, ".json", "result file", parse_result)]
    selected = _select_history(results, version, commit)
    row = _history_row(selected, version)
    path = Path(options.history)
    old = _read_history(path)
    if old is None:
        old = _HISTORY_HEADER.encode("utf-8")
    chosen = str(selected[0]["plugin_commit"])
    # Every line after the header is a row; the header matches no row pattern.
    for line in old.decode("utf-8").split("\n"):
        match = re.fullmatch(_HISTORY_ROW_PATTERN, line)
        if match is not None and match.group(1) == chosen:
            raise BenchError("the history already has a row for commit " + chosen)
    _write_history(path, old + (row + "\n").encode("utf-8"))
    print("history: added %s %s" % (version, chosen[:7]))
    return 0


# -- estimate ------------------------------------------------------------------------------

# A figure of one row, or of the workflow run: (median, minimum, maximum).
_Spread = Tuple[Decimal, Decimal, Decimal]


def _is_usage_models(models: object) -> bool:
    if models is None:
        return True
    return isinstance(models, dict) and all(
        isinstance(values, dict) and set(values) == set(_USAGE_TOKENS)
        and all(_count(value) is not None for value in values.values())
        for values in models.values())


def _is_usage_line(line: object) -> bool:
    """Whether a line is usable (5.2 of card O-04)."""
    if not isinstance(line, dict) or not all(key in line for key in _USAGE_KEYS):
        return False
    kind, item, stage = line["kind"], line["item"], line["stage"]
    # Only tuples are searched: a list or an object of the file cannot be hashed.
    return (type(line["v"]) is int and line["v"] == 1 and kind in _USAGE_KINDS
            and (stage in _USAGE_STAGES if kind in ("stage", "command") else stage is None)
            and line["method"] in _USAGE_METHODS
            and (item is None if kind == "coordinator" else isinstance(item, str))
            and isinstance(line["tick"], str)
            and _is_usage_models(line["models"]))


def read_usage(path: Path) -> List[Dict[str, object]]:
    """The usable lines of a usage log (5.2 of card O-04).

    Validates:  each line -> 5.2
    Fails with: not a regular file, cannot be read, or no usable line -> BenchError
    Invariants: read-only
    """
    lines = []
    try:
        # Looked at before it is opened: opening a pipe would block.
        if not path.is_file():
            raise BenchError("--usage is not a regular file")
        with path.open("rb") as handle:
            for raw in handle:
                try:
                    line = json.loads(raw.decode("utf-8"))
                except (ValueError, RecursionError):
                    continue
                if _is_usage_line(line):
                    lines.append(line)
    except (OSError, ValueError):       # ValueError: a path that holds a NUL byte
        raise BenchError("--usage cannot be read") from None
    if not lines:
        raise BenchError("--usage has no usable line")
    return lines


def _units(lines: List[Dict[str, object]]) -> Dict[str, List[List[object]]]:
    """For each row, its units: the `models` of the lines of one item in one tick, and for the
    coordinator of one tick."""
    units: Dict[str, Dict[Tuple[object, object], List[object]]] = {
        row: {} for row in (*_ESTIMATE_STAGES, _COORDINATOR)}
    ticks = set()
    for line in lines:
        # Only a line that counts for a row marks its tick: ci and push-pr lines do not.
        if (line["kind"] == "stage" and line["method"] == "SDD"
                and line["stage"] in _ESTIMATE_STAGES):
            ticks.add(line["tick"])
            units[line["stage"]].setdefault(
                (line["item"], line["tick"]), []).append(line["models"])
    for line in lines:
        if line["kind"] == "coordinator" and line["tick"] in ticks:
            units[_COORDINATOR].setdefault((None, line["tick"]), []).append(line["models"])
    return {row: list(found.values()) for row, found in units.items()}


def _unit_figures(unit: List[object], prices: Dict[str, Tuple[Decimal, ...]],
                  unpriced: Set[str]) -> Tuple[Decimal, Optional[Decimal]]:
    """The tokens and the US$ of a unit with data; None US$ when a model of it has no price,
    and that model is added to `unpriced`."""
    tokens = usd = Decimal(0)
    priced = True
    for models in unit:
        for name, values in models.items():
            safe = name if re.fullmatch(MODEL_PATTERN, name) else _OTHER_MODEL
            counts = [Decimal(values[key]) for key in _USAGE_TOKENS]
            tokens += sum(counts, Decimal(0))
            price = prices.get(safe)
            if price is None:
                unpriced.add(safe)
                priced = False
            else:
                usd += sum((count * amount for count, amount in zip(counts, price)), Decimal(0))
    return tokens, usd.scaleb(-6) if priced else None          # prices are per million


def _spread(values: List[Decimal]) -> _Spread:
    ordered = sorted(values)
    middle = len(ordered) // 2
    # Not a division: it cannot be done in a context of unlimited precision.
    median = (ordered[middle] if len(ordered) % 2
              else (ordered[middle - 1] + ordered[middle]) * Decimal("0.5"))
    return median, ordered[0], ordered[-1]


def _spread_text(spread: _Spread, places: Decimal) -> str:
    # "f" formats a Decimal of any size; str() of a very large int can fail.
    return "%s (%s to %s)" % tuple(
        format(value.quantize(places, rounding=ROUND_HALF_UP), "f") for value in spread)


def _run_text(spreads: List[Optional[_Spread]], places: Decimal) -> str:
    """The workflow-run figure from the figure of each stage with data; None is `no price`."""
    if not spreads:
        text = "no data"
    elif None in spreads:
        text = "no price"
    else:
        sums = tuple(sum(column, Decimal(0)) for column in zip(*spreads))
        text = _spread_text(sums, places)
    return "%s, %d of %d stages" % (text, len(spreads), len(_ESTIMATE_STAGES) + 1)


def render_estimate(lines: List[Dict[str, object]], prices: Dict[str, Tuple[Decimal, ...]],
                    plain_run: Optional[Decimal]) -> str:
    """The text of 5.3 of card O-04.

    Validates:  none — internal, inputs validated by `bench.py estimate`
    Fails with: never fails
    Invariants: pure
    """
    rows: List[str] = []
    token_spreads: List[Optional[_Spread]] = []
    usd_spreads: List[Optional[_Spread]] = []
    without_stages: List[str] = []
    unpriced: Set[str] = set()
    with localcontext() as context:
        # Token counts have no upper limit: the default context would fail on a very large one.
        context.prec, context.Emax, context.Emin = MAX_PREC, MAX_EMAX, MIN_EMIN
        for row, units in _units(lines).items():
            figures = [_unit_figures(unit, prices, unpriced)
                       for unit in units if None not in unit]
            tokens_cell = usd_cell = "no data"
            if not figures:
                without_stages.append(row)
            else:
                tokens = _spread([count for count, _ in figures])
                costs = [cost for _, cost in figures if cost is not None]
                usd = _spread(costs) if len(costs) == len(figures) else None
                token_spreads.append(tokens)
                usd_spreads.append(usd)
                tokens_cell = _spread_text(tokens, Decimal(1))
                usd_cell = "no price" if usd is None else _spread_text(usd, _CENT)
            rows.append("| %s | %d | %d | %s | %s |" % (
                row, len(figures), len(units) - len(figures), tokens_cell, usd_cell))
        plain = "no data"
        if plain_run is not None:
            plain = "US$ %s (given, not measured)" % format(
                plain_run.quantize(_CENT, rounding=ROUND_HALF_UP), "f")
        text = [
            "Estimate of one run, from the usage log",
            "",
            "| Stage | Units | Without data | Tokens | US$ |",
            "|---|---|---|---|---|",
            *rows,
            "",
            "Workflow run, tokens: " + _run_text(token_spreads, Decimal(1)),
            "Workflow run, US$: " + _run_text(usd_spreads, _CENT),
            "Stages without data: " + (", ".join(without_stages) or "none"),
            "Models without a price: " + (", ".join(sorted(unpriced)) or "none"),
            "Plain run: " + plain,
        ]
    return "\n".join(text) + "\n"


def _prices(options: Sequence[str]) -> Dict[str, Tuple[Decimal, ...]]:
    """The price of each model from the `--price` options."""
    prices: Dict[str, Tuple[Decimal, ...]] = {}
    for option in options:
        model, _, text = option.partition("=")
        amounts = text.split(",")
        if (not re.fullmatch(MODEL_PATTERN, model) or len(amounts) != len(_USAGE_TOKENS)
                or not all(re.fullmatch(_PRICE_PATTERN, amount) for amount in amounts)):
            raise BenchError("--price must be a model and four amounts of 0 or more, with at "
                             "most 5 digits and 4 decimals")
        if model in prices:
            raise BenchError("--price is given twice for one model")
        prices[model] = tuple(Decimal(amount) for amount in amounts)
    return prices


def _estimate(options: argparse.Namespace) -> int:
    prices = _prices(options.price)
    plain_run = (None if options.plain_run is None
                 else _amount("--plain-run", options.plain_run))
    sys.stdout.write(render_estimate(read_usage(Path(options.usage)), prices, plain_run))
    return 0


# -- run -----------------------------------------------------------------------------------


def next_budget(limit: Decimal, maximum: Decimal, charged: Decimal) -> Optional[Decimal]:
    """The smaller of `limit` and what is left, rounded down to the cent; None below 0.01.

    Validates:  none — internal, inputs validated by `bench.py run` or parse_record
    Fails with: no declared error
    Invariants: none
    """
    budget = min(limit, maximum - charged)
    # Compared before rounding: quantize fails on a very large negative amount.
    if budget < _CENT:
        return None
    return budget.quantize(_CENT, rounding=ROUND_DOWN)


def charge(budget: Decimal, result: Optional[Dict[str, object]]) -> Decimal:
    """The cost of the run; the budget without a result or a cost; J-3 for a timeout or an error.

    Validates:  none — internal, inputs validated by `bench.py run` or parse_record
    Fails with: no declared error
    Invariants: none
    """
    if result is None or result["cost_usd"] is None:
        return budget
    cost = Decimal(repr(result["cost_usd"]))
    # A session that was killed or failed may have spent more than the last cost it reported.
    return max(budget, cost) if result["end"] in ("timeout", "error") else cost


def _amount(option: str, text: str) -> Decimal:
    if not re.fullmatch(_AMOUNT_PATTERN, text) or Decimal(text) <= 0:
        raise BenchError("%s must be an amount above 0, with at most 5 digits and 2 decimals"
                         % option)
    return Decimal(text)


def _runs(text: str) -> int:
    if not re.fullmatch(_RUNS_PATTERN, text) or not 1 <= int(text) <= MAX_RUNS:
        raise BenchError("--runs must be an integer from 1 to %d" % MAX_RUNS)
    return int(text)


def _plugin_ref(arm: Arm, given: Optional[str]) -> Optional[str]:
    """The ref of the run: the one of the arm, or `given` for an arm that takes it from
    --plugin-ref."""
    if arm.plugin_ref != _REF_FROM_OPTION:
        if given is not None:
            raise BenchError("--plugin-ref is not for this arm")
        return arm.plugin_ref
    if given is None:
        raise BenchError("this arm needs --plugin-ref")
    if not _is_text_argument(given):
        raise BenchError("--plugin-ref must be a git ref that does not start with '-'")
    return given


def _timeout_s(text: str) -> int:
    if not re.fullmatch(_TIMEOUT_PATTERN, text) or not 1 <= int(text) <= _TIMEOUT_MAX_S:
        raise BenchError("--timeout-s must be an integer from 1 to %d" % _TIMEOUT_MAX_S)
    return int(text)


def _cli_words(command: str) -> List[str]:
    try:
        words = shlex.split(command)
    except ValueError:
        raise BenchError("--cli cannot be split into words") from None
    found = shutil.which(words[0]) if words else None
    if found is None:
        raise BenchError("--cli does not name a program that can be run")
    # The session starts in another folder, where a relative path would name another file.
    if os.path.dirname(words[0]):
        words[0] = os.path.abspath(found)
    return words


def _check_temporary_folder() -> None:
    with _path_check("the temporary folder"):
        temporary = Path(tempfile.gettempdir()).resolve()
    repository = _HERE.parent
    if temporary == repository or repository in temporary.parents:
        raise BenchError("the temporary folder is inside the repository of the harness")


def _prepare_results_dir(text: str) -> Path:
    try:
        results_dir = Path(text).resolve()
        results_dir.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryFile(dir=str(results_dir)) as probe:
            probe.write(b"x")
    except (OSError, RuntimeError):
        raise BenchError("--results-dir cannot be created or written") from None
    return results_dir


@contextlib.contextmanager
def _exit_on_signals() -> Iterator[None]:
    """Make SIGINT, SIGTERM and SIGHUP end the body with SystemExit(128 + n), after its
    cleanup blocks have run.

    A SIGINT or SIGHUP that is already ignored stays ignored. The previous handlers come back
    on exit. Only the main thread can set handlers; in another one nothing changes.
    """
    global _received
    _received = None
    previous = {}
    if threading.current_thread() is threading.main_thread():
        for number in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            handler = signal.getsignal(number)
            if number != signal.SIGTERM and handler == signal.SIG_IGN:
                continue
            previous[number] = handler
            signal.signal(number, _note_signal)
    try:
        yield
    finally:
        for number, handler in previous.items():
            # None: set outside Python, which signal() cannot put back.
            signal.signal(number, signal.SIG_DFL if handler is None else handler)
        _check_signal()         # one that was only recorded still ends the run


def _run(options: argparse.Namespace) -> int:
    if options.max_spend is None:
        raise BenchError("--max-spend is required; `bench.py estimate` prints what a run is "
                         "likely to cost")
    maximum = _amount("--max-spend", options.max_spend)
    planned = _runs(options.runs)
    limit_text = options.max_spend if options.run_limit is None else options.run_limit
    limit = _amount("--run-limit", limit_text)
    timeout_s = _timeout_s(options.timeout_s)
    with _path_check("--tasks-dir"):
        tasks_dir = Path(options.tasks_dir).resolve()
    arm = load_arm(Path(options.arms_dir), options.arm)
    diff = task = None
    if options.diff is not None:
        # A review run: `--diff` names a finished diff; the arm must know how to review it.
        if arm.entry is not None and arm.review_entry is None:
            raise BenchError("this arm needs a review_entry to review a diff")
        diff = load_diff(Path(options.diffs_dir).resolve(), options.diff)
    else:
        task = load_task(tasks_dir, options.task)
        if _node_missing(task):
            raise BenchError("the task needs node, which is not on PATH")
    words = _cli_words(options.cli)
    plugin_repo = Path(options.plugin_repo)
    ref = _plugin_ref(arm, options.plugin_ref)
    commit = None
    if ref is not None:
        commit = resolve_ref(plugin_repo, ref)
    _check_temporary_folder()
    results_dir = _prepare_results_dir(options.results_dir)

    item_id = diff.id if diff is not None else task.id
    job = _Job(arm, task, diff, words, timeout_s, plugin_repo, commit, results_dir,
               options.keep_run_folder)
    record: Dict[str, object] = {
        "version": VERSION, "arm": arm.id, "task": item_id, "planned": planned,
        "max_spend_usd": float(maximum), "run_limit_usd": float(limit), "runs": [],
    }
    with _exit_on_signals():
        charged = Decimal(0)
        for done in range(planned):
            _check_signal()
            budget = next_budget(limit, maximum, charged)
            if budget is None:
                print("stopped: %d of %d runs, nothing left of --max-spend" % (done, planned))
                break
            # An amount that was not rounded keeps the text that was typed.
            if budget == limit:
                budget_text = limit_text
            elif budget == maximum:
                budget_text = options.max_spend
            else:
                budget_text = str(budget)
            try:
                result = _deliver(job, record, budget_text)
            except BenchError as error:
                if not done:
                    raise               # nothing was spent: exit 2
                print("bench: %s" % error, file=sys.stderr)
                return 1
            if result is None:
                return 1
            charged += charge(budget, result)
        return 0


def _deliver(job: _Job, record: Dict[str, object],
             budget_text: str) -> Optional[Dict[str, object]]:
    """Prepare a run folder, add the run to the record, run the session once, score it and write
    the result. Return the result, or None when it could not be written.

    Validates:  none — internal, inputs validated by `bench.py run`
    Fails with: a preparation, record or CLI start that fails -> BenchError
    Invariants: the record names no run whose session did not start; the run folder is removed
                unless the job keeps it; a review run reads the stream and touches no hidden test
    """
    try:
        run_dir = Path(tempfile.mkdtemp(prefix="bench-run-")).resolve()
    except OSError:
        raise BenchError("the run folder cannot be created") from None
    try:
        if job.diff is not None:
            workspace = make_review_workspace(job.diff, run_dir)
            prompt = review_prompt(job.arm, job.diff)
        else:
            task = job.task
            workspace = make_workspace(task, run_dir, backlog=job.arm.entry is not None)
            prompt = task.prompt if job.arm.entry is None else job.arm.entry
        plugin_args: List[str] = []
        version = None
        if job.commit is not None:
            plugin, version = export_plugin(job.plugin_repo, job.commit, run_dir)
            plugin_args = ["--plugin-dir", str(plugin)]
        argv = [*job.words, "-p", prompt, "--output-format", "stream-json", "--verbose",
                "--max-budget-usd", budget_text, *job.arm.args, *plugin_args]
        stream = run_dir / "stream.jsonl"
        now = datetime.now(timezone.utc)
        run = now.strftime(_RUN_TIME_FORMAT) + "-" + secrets.token_hex(4)
        budget = float(budget_text)
        _check_signal()             # a run is not recorded after a signal
        record["runs"].append({"run": run, "budget_usd": budget})
        try:
            write_record(job.results_dir, record)
        except (OSError, BenchError):
            raise BenchError("the batch record cannot be written") from None
        try:
            timed_out, exit_code, seconds = run_session(argv, workspace, stream, job.timeout_s)
        except _NotStarted:
            _withdraw_run(job.results_dir, record)
            raise
        except (OSError, ValueError):
            # Popen raises before the program runs, so this session spent nothing.
            _withdraw_run(job.results_dir, record)
            raise BenchError("the CLI could not be started") from None
        outcome = read_stream(stream, timed_out, exit_code)
        if job.diff is not None:
            # A review run reads the stream and nothing else: no hidden test is placed or run.
            found = contamination(stream, diff_markers(job.diff))
            findings = read_findings(stream)
            if findings is None:
                caught, false_positives = None, None
            else:
                caught_ids, false_positives = match_findings(job.diff, findings)
                caught = list(caught_ids)
            result: Dict[str, object] = {
                "version": VERSION,
                "run": run,
                "started_at": now.strftime(_STARTED_FORMAT),
                "arm": job.arm.id,
                "task": job.diff.id,
                "end": outcome.end,
                "budget_usd": budget,
                "cost_usd": outcome.cost_usd,
                "wall_s": round(seconds, 1),
                "models": outcome.models,
                "plugin_commit": job.commit,
                "plugin_version": version,
                "hidden_total": None,
                "hidden_passed": None,
                "accepted": None,
                "contamination": found,
                "deliverable": None,
                "fix_passes": None,
                "route": None,
                "unit_status": None,
                "kind": "diff",
                "seeded_total": len(job.diff.lines),
                "seeded_caught": caught,
                "false_positives": false_positives,
            }
        else:
            # Before the hidden tests run the delivered code, which could change the stream.
            found = contamination(stream, markers(task))
            # Also before the hidden tests: the delivered code could change state.json and the
            # workspace usage log.
            route, unit_status = (None, None) if job.arm.entry is None else read_unit(workspace)
            fix_passes = None if job.arm.entry is None else read_fix_passes(workspace)
            deliverable, passed = _score_delivery(job.arm, task, workspace, run_dir)
            total = len(task.hidden_tests)
            result = {
                "version": VERSION,
                "run": run,
                "started_at": now.strftime(_STARTED_FORMAT),
                "arm": job.arm.id,
                "task": task.id,
                "end": outcome.end,
                "budget_usd": budget,
                "cost_usd": outcome.cost_usd,
                "wall_s": round(seconds, 1),
                "models": outcome.models,
                "plugin_commit": job.commit,
                "plugin_version": version,
                "hidden_total": total,
                "hidden_passed": passed,
                "accepted": outcome.end == "finished" and passed == total,
                "contamination": found,
                "deliverable": deliverable,
                "fix_passes": fix_passes,
                "route": route,
                "unit_status": unit_status,
                "kind": "task",
                "seeded_total": None,
                "seeded_caught": None,
                "false_positives": None,
            }
        try:
            path = write_result(job.results_dir, result)
        except (OSError, BenchError):
            print("bench: the session ran but its result could not be written",
                  file=sys.stderr)
            return None
        print("result: " + path.name)
        return result
    finally:
        if job.keep_run_folder:
            # Only on stderr: no result, record or report holds a path.
            print("bench: run folder kept: %s" % run_dir, file=sys.stderr)
        else:
            _remove_tree(run_dir)


# -- command line --------------------------------------------------------------------------


class _Parser(argparse.ArgumentParser):
    """Report a command line error as one `bench:` line with exit code 2."""

    def error(self, message: str) -> NoReturn:
        # Unknown arguments are not echoed: they can hold paths or secrets.
        if message.startswith("unrecognized arguments"):
            message = "unrecognized arguments"
        self.exit(2, "bench: " + " ".join(message.split()) + "\n")


def _parser() -> argparse.ArgumentParser:
    parser = _Parser(prog="bench.py", allow_abbrev=False,
                     description="Run a benchmark task, report the results, check the "
                                 "tasks, estimate the cost of a run, or add a row to the "
                                 "benchmark history.")
    commands = parser.add_subparsers(dest="command", metavar="command", required=True)

    run = commands.add_parser("run", allow_abbrev=False,
                              help="deliver one task or review one diff with one arm")
    run.add_argument("--arm", required=True)
    # Card O-13 5.1: one of the two is required, and not both.
    target = run.add_mutually_exclusive_group(required=True)
    target.add_argument("--task", help="the task to deliver")
    target.add_argument("--diff", help="the diff to review")
    run.add_argument("--diffs-dir", default=str(_HERE / "diffs"))
    run.add_argument("--max-spend", help="required: the most that the runs may spend, in US$")
    run.add_argument("--runs", default="1")
    run.add_argument("--run-limit")
    run.add_argument("--cli", default="claude")
    run.add_argument("--timeout-s", default=str(DEFAULT_TIMEOUT_S))
    run.add_argument("--arms-dir", default=str(_HERE / "arms"))
    run.add_argument("--tasks-dir", default=str(_HERE / "tasks"))
    run.add_argument("--results-dir", default=str(_HERE / "results"))
    run.add_argument("--plugin-repo", default=str(_HERE.parent))
    run.add_argument("--plugin-ref", help="the plugin ref, for an arm that takes it from here")
    run.add_argument("--keep-run-folder", action="store_true",
                     help="keep each run folder, with the session stream and the workspace")
    run.set_defaults(handler=_run)

    report = commands.add_parser("report", allow_abbrev=False,
                                 help="build a report from the result files")
    report.add_argument("--out", required=True)
    report.add_argument("--results-dir", default=str(_HERE / "results"))
    report.set_defaults(handler=_report)

    check = commands.add_parser("check", allow_abbrev=False,
                                help="check the tasks without a session")
    check.add_argument("--tasks-dir", default=str(_HERE / "tasks"))
    check.set_defaults(handler=_check)

    estimate = commands.add_parser("estimate", allow_abbrev=False,
                                   help="print what one run is likely to cost")
    estimate.add_argument("--usage", required=True, help="a usage log")
    estimate.add_argument("--price", action="append", default=[],
                          help="<model>=<input>,<output>,<cache read>,<cache write>, in US$ "
                               "per million tokens; once per model")
    estimate.add_argument("--plain-run", help="the cost of a plain run, in US$")
    estimate.set_defaults(handler=_estimate)

    history = commands.add_parser("history", allow_abbrev=False,
                                  help="add the figures of one plugin commit to the history")
    history.add_argument("--plugin-version", required=True, help="<x.y.z>")
    history.add_argument("--plugin-commit", help="take only the results of this commit")
    history.add_argument("--results-dir", default=str(_HERE / "results"))
    history.add_argument("--history", default=str(_HERE / "history.md"))
    history.set_defaults(handler=_history)
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    """Run one command and return its exit code.

    Validates:  argv -> 5.1 of the cards; None means sys.argv[1:]
    Fails with: returns the exit codes of 5.1; argparse may raise SystemExit(2)
    Invariants: importing this module runs nothing and prints nothing
    """
    options = _parser().parse_args(argv)
    try:
        return options.handler(options)
    except BenchError as error:
        print("bench: %s" % error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
