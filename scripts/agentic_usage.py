#!/usr/bin/env python3
"""agentic_usage.py — the only writer of the agentic-backlog usage log.

Usage:
  python3 -I -B agentic_usage.py sync --root <repo root> [--close-tick <tick>] \
      [--transcripts <dir>] <<'EOF'
  <usage.command_cost pattern, or empty>
  EOF
  python3 -I -B agentic_usage.py summary --usage <usage.jsonl>
  python3 -I -B agentic_usage.py classify --root <repo root> --item <id> --reason <reason> \
      [--cases-dir <dir>] [--case <name>]... <<'EOF'
  <for reason qga: the FAIL rows of the Quality Gate Result, otherwise empty>
  EOF
  python3 -I -B agentic_usage.py self-test

`sync` derives the lines of `.agentic-backlog/usage.jsonl` from files that machines wrote: the
event log (which stage runs exist, their times and tick), the Claude Code transcripts (tokens,
agents and commands), the stage commits of a unit branch, the gate logs (command cost) and the
command record of agentic_gate.py (gate commands that no `Bash` call ran). It
appends the lines that are not yet in the file, rewrites `.agentic-backlog/usage-summary.md` and
prints `usage: <n> lines added`. `--close-tick` also writes the coordinator line of that tick.
It also appends to `.agentic-backlog/gate-causes.jsonl` a `flaky` record for each failed gate
pre-flight or test run that later passed without a change that could explain it.
`summary` prints that summary for a usage file and writes nothing. When a causes file is beside the
usage file, the summary also shows first-pass yield, fix passes and causes of the gate, from that
file and the event log beside it.
`classify` appends one record with the cause class of a `gate-fail` event of the item to
`.agentic-backlog/gate-causes.jsonl` and prints `gate cause: <class> (attempt <n>)`, or
`gate cause: infra`. A second call for the same event and reason writes nothing.

Exit codes: 0 done, also with degraded lines; 1 a failed self-test case; 2 usage error
(argparse); 3 an existing event, usage or summary file is not a regular file, or, for
`classify`, the event log or causes file is not one, or there is no event log or no unrecorded
`gate-fail` event of the item for the reason (`sync` and `summary` go on without a causes file);
4 I/O error. 3 and 4 print `usage: error <reason>`.
Standard library only; Python >= 3.8. Format: references/usage-log.md.
Spec: specs/usage-log/spec.md, specs/gate-causes/spec.md.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import math
import os
import re
import stat
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from decimal import Decimal
from typing import (Callable, Dict, Iterator, List, NamedTuple, Optional, Sequence, Set, Tuple)

EXIT_OK, EXIT_USAGE, EXIT_REJECTED, EXIT_IO = 0, 2, 3, 4

# The next ten are literal tuples: lint reads them with ast.literal_eval.
LINE_KEYS: Tuple[str, ...] = (
    "v", "kind", "session", "item", "stage", "method", "tick", "attempt", "name", "start", "end",
    "duration_s", "runs", "exit", "agents", "models", "cost_usd", "cost_source", "reused_sha",
    "reasons",
)
KINDS = ("stage", "coordinator", "worker", "command")
STAGES: Tuple[str, ...] = (  # equal to agentic_events.py
    "spec", "map", "refine", "deliver", "implement", "fix-pass", "gate-build", "gate-qga",
    "push-pr", "ci",
)
COMMAND_NAMES = ("preflight", "build", "lint", "test", "scoped", "scoped-lint")
COST_SOURCES = ("command-log", "reused")
REASONS: Tuple[str, ...] = (
    "not reported per message", "not reported by the command", "no transcript",
    "unknown transcript format", "earlier run in another session", "no end time",
    "log overwritten", "invalid cost pattern", "stage not finished", "command not found",
    "stage not split",
)
CAUSE_KEYS: Tuple[str, ...] = (
    "v", "kind", "ts", "item", "event_ts", "reason", "check", "class", "sha", "cases_dir",
    "cases", "passed_sha",
)
CAUSE_KINDS = ("start", "failure", "flaky")
CAUSE_CLASSES: Tuple[str, ...] = (
    "build", "lint", "test-failed", "untested-criterion", "untested-failure-mode",
    "contract-mismatch", "artifact-out-of-date", "scope", "verifier-integrity", "defensive",
    "review-open", "ci", "flaky", "unclassified",
)
CAUSE_REASONS: Tuple[str, ...] = (
    "s1-status", "s1-tests", "s1-lint", "s1-review-open", "s1-evidence", "conflict", "verifier",
    "pre-gate", "build", "lint", "preflight", "test", "nothing-ran", "qga", "ci", "infra",
)

STATE_DIR = ".agentic-backlog"
EVENTS_FILE, USAGE_FILE, SUMMARY_FILE = "events.jsonl", "usage.jsonl", "usage-summary.md"
STATE_FILE = "state.json"
MAX_PATTERN_CHARS = 10_000           # of sync's stdin

EVENT_KEYS = frozenset(("ts", "item", "type", "from", "to", "ref", "summary", "tick"))
_STAGE_OPENERS = ("stage-start", "relaunch", "infra-retry")
_STAGE_CLOSERS = ("stage-end", "gate-pass", "gate-fail")
_STATUS_CARRYING = ("transition", "pr-open", "pr-push", "pr-merge", "block", "unblock")
_DROPPING_STATUSES = ("done", "split", "needs-input")

ITEM_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")              # fullmatch
TICK_RE = re.compile(r"\d{8}T\d{6}Z-\d+", re.ASCII)                    # fullmatch
EVENT_TS_RE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", re.ASCII)
SESSION_RE = re.compile(r"[A-Za-z0-9-]+")                              # fullmatch
MODEL_RE = re.compile(r"[A-Za-z0-9._:@\[\]-]{1,100}")                  # fullmatch
LOOP_RE = re.compile(
    r"(?<![A-Za-z0-9_./}-])/(claude-sdd-tools:)?agentic-backlog(?![A-Za-z0-9_/-])")
LOOP_SKILLS = ("agentic-backlog", "claude-sdd-tools:agentic-backlog")
_FALLBACK_AFTER_S = 600              # session fallback: after the last event of a tick
_USAGE_FIELDS = ("input_tokens", "output_tokens", "cache_read_input_tokens",
                 "cache_creation_input_tokens")
_TOKEN_KEYS = ("input", "output", "cache_read", "cache_write")
_CALL_TEXT = {"Bash": "command", "Agent": "prompt", "Skill": "skill"}

GIT_TIMEOUT_S = 30
MAX_COST_CHARS = 18
MAX_TOKENS = 10 ** 12                  # per message and kind
_WORKER_STAGES = ("spec", "map", "refine", "deliver", "implement")
_DELIVERY_STAGES = ("implement", "deliver", "fix-pass")
_GATE_COMMANDS = ("preflight", "build", "lint", "test")
_GATE_STAGES = ("gate-build", "gate-qga")
_GATE_PATH = r">[ \t]*[\"']?(?:[^\s\"'<>|;&()]*/)?" + re.escape(STATE_DIR + "/gate/")
_GATE_PATH_END = r"(?![^\s\"';&|()<>])"
_ANY_GATE_LOG_RE = re.compile(_GATE_PATH + r"([^\s\"'<>|;&()/]+\.log)" + _GATE_PATH_END)
_ENDS_COMMAND = r"[\"']?(?:[ \t]+2>&1)?\s*\Z"    # nothing but this after a gate-log path
_HANDOFF_RE = re.compile(r"\.agentic-backlog/workers/[A-Za-z0-9._-]+\.md")
_DOCS_STAGES = {"spec and plan": "spec", "outcome map": "map", "refine outcome map": "refine"}
ANSI_CSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")       # as agentic_test_summary.py
COST_RE = re.compile(r"[0-9]+(\.[0-9]+)?")                              # fullmatch
SHA_RE = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")                       # fullmatch
_SUITE_RE = re.compile(r"^[ \t]*(?:[-*][ \t]+)?`?Suite (reused|not reused):[ \t]*([^\s`]*)", re.M)
_RESULT_RE = re.compile(r"^## Agentic (Implement|ODD Deliver) Result[ \t]*$", re.M)
_RESULT_STAGES = {"Implement": "implement", "ODD Deliver": "deliver"}
_DELIVERY_VALUES = (("scoped", "scoped command:"), ("scoped-lint", "lint:"))

CAUSES_FILE = "gate-causes.jsonl"
FLAKY_BUDGET_S = 20                  # of one sync's flaky step; the loop kills sync at 110 s
_FLAKY_REASONS = ("preflight", "test", "nothing-ran")   # the gate's own test runs
# BUILTIN_FULL_PATHS, CASE_FILES and LINK_MODES of agentic_affected_cases.py
_FULL_RUN_PATHS = ("agentic-backlog.yaml", ".claude-plugin/plugin.json")
_CASE_FILES = ("prompt.md", "case.yaml")
_LINK_MODES = ("120000", "160000")
_ARTIFACT_PREFIXES = ("specs/", "odd/")
MAX_ROWS_CHARS = 200_000             # of classify's stdin
_BUILD_GATE = ("gate-build",)
# reason -> (class, allowed `from` of the event). qga: the class comes from the rows.
# infra: no class, and any `from` that a gate-fail event can have.
_REASON_RULES: Dict[str, Tuple[Optional[str], Tuple[str, ...]]] = {
    "s1-status": ("unclassified", _DELIVERY_STAGES),
    "s1-tests": ("test-failed", _DELIVERY_STAGES),
    "s1-lint": ("lint", _DELIVERY_STAGES),
    "s1-review-open": ("review-open", _DELIVERY_STAGES),
    "s1-evidence": ("unclassified", _DELIVERY_STAGES),
    "conflict": ("unclassified", _BUILD_GATE),
    "verifier": ("verifier-integrity", _BUILD_GATE),
    "pre-gate": ("build", _BUILD_GATE),
    "build": ("build", _BUILD_GATE),
    "lint": ("lint", _BUILD_GATE),
    "preflight": ("test-failed", _BUILD_GATE),
    "test": ("test-failed", _BUILD_GATE),
    "nothing-ran": ("test-failed", _BUILD_GATE),
    "qga": (None, ("gate-qga",)),
    "ci": ("ci", ("ci",)),
    "infra": (None, _DELIVERY_STAGES + _GATE_STAGES + ("ci",)),
}
# check -> (allowed tags, class without a valid tag)
_CHECK_TAGS: Dict[int, Tuple[Tuple[str, ...], str]] = {
    1: (("untested-criterion", "scope"), "unclassified"),
    2: (("untested-failure-mode", "untested-criterion", "verifier-integrity"), "unclassified"),
    3: (("defensive",), "defensive"),
    4: (("contract-mismatch", "scope", "artifact-out-of-date"), "contract-mismatch"),
}
_CELL_SPLIT_RE = re.compile(r"(?<!\\)\|")
_TAG_RE = re.compile(r"[*`]*\[([a-z-]+)\][*`]* ")                          # match


class Rejected(Exception):
    """What a command refuses in the existing files (exit 3); str(exc) is the reason, without a
    path."""


class Run(NamedTuple):
    """One stage run. `end` is None while the run is open (`closed_by` is "") and when the item
    was blocked (`closed_by` is "block"). `gate` is the `from` of the gate event that ended a run
    of another stage, else empty."""
    item: str
    stage: str
    tick: str
    attempt: int
    start: float
    end: Optional[float]
    closed_by: str
    gate: str = ""


class Failure(NamedTuple):
    """What `classify` was told about one gate failure."""
    item: str
    reason: str
    cases_dir: Optional[str]
    cases: List[str]


class GateUnit(NamedTuple):
    """The figures of one counted unit. `causes` holds one class per failure that is neither
    `infra` nor flaky."""
    item: str
    first_pass: bool
    fix_passes: int
    causes: List[str]
    flaky: int


class Call(NamedTuple):
    """One tool_use, joined with its result. `text` is the command, prompt or skill; it is never
    written out."""
    id: str
    name: str
    at: float
    text: str
    end: Optional[float]
    ok: bool
    background: Optional[str]


class Usage(NamedTuple):
    """The token usage of one message, at its earliest time."""
    id: str
    at: float
    model: str
    tokens: Tuple[int, int, int, int]


class Turn(NamedTuple):
    """One turn of a thread. `invoked`: the turn itself calls the loop skill; `loop` is also True
    for a task notification that follows a loop turn. `rows` holds the times of its rows."""
    at: float
    loop: bool
    invoked: bool
    rows: List[float]


class Thread(NamedTuple):
    """One transcript: main (`agent` None) or a subagent."""
    agent: Optional[str]
    usage: List[Usage]
    calls: List[Call]
    turns: List[Turn]


class Meta(NamedTuple):
    """The keys of a subagent's meta file that are used."""
    tool_use_id: Optional[str]
    parent: Optional[str]
    finished: bool


class Session(NamedTuple):
    """One Claude Code session. `readable`: at least one usage row could be read."""
    id: str
    main: Thread
    agents: Dict[str, Thread]
    metas: Dict[str, Meta]
    readable: bool


# ---------------------------------------------------------------- values


def _tick_time(tick: str) -> Optional[float]:
    """The time a tick id carries, or None when `tick` is not a tick id with a real date.

    Validates:  none — any text
    Fails with: never fails
    Invariants: pure
    """
    if not TICK_RE.fullmatch(tick):
        return None
    try:
        parsed = datetime.strptime(tick.split("-")[0], "%Y%m%dT%H%M%SZ")
    except ValueError:
        return None
    return parsed.replace(tzinfo=timezone.utc).timestamp()


def _time(value: object) -> Optional[float]:
    """The epoch seconds of an ISO 8601 text with a zone, or None for anything else.

    Validates:  none — any value
    Fails with: never fails
    Invariants: pure; a result is in the years 1970..9998, so it can be formatted again
    """
    if not isinstance(value, str):
        return None
    if value.endswith("Z"):  # Python 3.8 does not read "Z"
        value = value[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    if parsed.tzinfo is None or not 1970 <= parsed.year <= 9998:
        return None
    return parsed.timestamp()


def _stamp(at: float) -> str:
    """The persisted form of a time, cut to the second.

    Validates:  none — internal, `at` comes from _time or _tick_time
    Fails with: never fails
    Invariants: pure; UTC
    """
    return datetime.fromtimestamp(math.floor(at), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _text(value: object) -> Optional[str]:
    """`value` when it is a string, else None.

    Validates:  none — any value
    Fails with: never fails
    Invariants: pure
    """
    return value if isinstance(value, str) else None


def _dict(value: object) -> Dict[str, object]:
    """`value` when it is an object, else an empty one.

    Validates:  none — any value
    Fails with: never fails
    Invariants: pure
    """
    return value if isinstance(value, dict) else {}


def _json_object(line: str) -> Optional[Dict[str, object]]:
    """The object of a JSON line, or None when the line is not one.

    Validates:  none — any text
    Fails with: never fails
    Invariants: pure
    """
    try:
        value = json.loads(line)
    except (ValueError, RecursionError):
        return None
    return value if isinstance(value, dict) else None


def _lines(path: str) -> Iterator[str]:
    """The lines of a text file, read one at a time. A missing file has none.

    Validates:  path -> a regular file or nothing; anything else has no lines
    Fails with: OSError
    Invariants: read-only; an undecodable byte becomes U+FFFD
    """
    if not os.path.isfile(path):
        return
    with open(path, encoding="utf-8", errors="replace") as handle:
        yield from handle


def _rows(path: str) -> Iterator[Dict[str, object]]:
    """The objects of a transcript file. A file that cannot be read ends the sequence, because
    a transcript only degrades a line.

    Validates:  none — any path
    Fails with: never fails
    Invariants: read-only
    """
    try:
        for line in _lines(path):
            row = _json_object(line)
            if row is not None:
                yield row
    except OSError:  # unreadable transcript: the caller reports missing data with a reason
        return


def _names(folder: str) -> List[str]:
    """The sorted entries of a folder; none when it cannot be listed.

    Validates:  none — any path
    Fails with: never fails
    Invariants: read-only
    """
    try:
        return sorted(os.listdir(folder))
    except OSError:  # a missing transcript folder means "no transcript", never an error
        return []


# ---------------------------------------------------------------- events


def read_events(path: str) -> List[Dict[str, object]]:
    """The well-formed events of the log, sorted by `ts` (stable).

    Validates:  a line -> an object with exactly the 8 event keys; ts -> a UTC time; item ->
                ITEM_RE; type -> a string; from, to -> a string or null; tick -> a tick id;
                any other line is skipped
    Fails with: OSError
    Invariants: read-only; a missing file is an empty list
    """
    events: List[Dict[str, object]] = []
    for line in _lines(path):
        event = _json_object(line)
        if event is None or set(event) != EVENT_KEYS:
            continue
        ts, item, tick = _text(event["ts"]), _text(event["item"]), _text(event["tick"])
        if (ts is None or not EVENT_TS_RE.fullmatch(ts) or _time(ts) is None
                or item is None or not ITEM_RE.fullmatch(item)
                or tick is None or _tick_time(tick) is None
                or not isinstance(event["type"], str)
                or not all(event[key] is None or isinstance(event[key], str)
                           for key in ("from", "to"))):
            continue
        events.append(event)
    events.sort(key=lambda event: str(event["ts"]))
    return events


def _ordered_runs(events: List[Dict[str, object]]) -> List[Run]:
    """All stage runs that are not dropped, in the order in which their opening events appear.

    Validates:  none — internal, `events` come from read_events
    Fails with: never fails
    Invariants: pure; at most one open run per item
    """
    runs: List[Optional[Run]] = []
    opened: Dict[str, int] = {}          # item -> position of its open run
    fix_passes: Dict[str, int] = {}      # item -> fix-pass runs since its last pr-merge

    def close(item: str, end: Optional[float], closed_by: str,
              source: Optional[str] = None) -> None:
        """End the open run of an item, if it has one.

        Validates:  none — internal
        Fails with: never fails
        Invariants: changes only `runs` and `opened`
        """
        position = opened.pop(item, None)
        if position is not None:
            run = runs[position]
            assert run is not None  # an open run is never a dropped one
            runs[position] = run._replace(
                end=end, closed_by=closed_by,
                gate=source if source and source != run.stage else "")

    for event in events:
        item, kind, to = str(event["item"]), str(event["type"]), _text(event["to"])
        at = _time(event["ts"])
        assert at is not None  # guaranteed by read_events
        if kind in _STAGE_OPENERS and to in STAGES:
            close(item, at, kind)
            opened[item] = len(runs)
            runs.append(Run(item, to, str(event["tick"]), 1 + fix_passes.get(item, 0), at,
                            None, ""))
            if to == "fix-pass":
                fix_passes[item] = fix_passes.get(item, 0) + 1
        elif kind in _STAGE_CLOSERS:
            # a gate event names the stage it judged; a missing name matches the open stage
            close(item, at, kind, None if kind == "stage-end" else _text(event["from"]))
        elif kind == "pr-merge" or (kind in _STATUS_CARRYING and to in _DROPPING_STATUSES):
            position = opened.pop(item, None)
            if position is not None:
                runs[position] = None
            if kind == "pr-merge":
                fix_passes.pop(item, None)
        elif kind == "block":
            close(item, None, kind)
    return [run for run in runs if run is not None]


def stage_runs(events: List[Dict[str, object]]) -> Tuple[List[Run], List[Run]]:
    """The finished and the still open stage runs. A run of a blocked item is finished, without
    an end.

    Validates:  none — internal, `events` come from read_events
    Fails with: never fails
    Invariants: pure; each list is in the order of the opening events
    """
    runs = _ordered_runs(events)
    return ([run for run in runs if run.closed_by], [run for run in runs if not run.closed_by])


def _contains(run: Run, at: float) -> bool:
    """Whether the window of a run holds a time. An open run has no upper bound; a blocked run
    has no reliable end, so it holds nothing.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure; the window is half-open
    """
    if run.end is None:
        return not run.closed_by and at >= run.start
    return run.start <= at < run.end


def _owned(session: Session, runs: List[Run], index: int) -> Session:
    """The session with only the main-thread rows and calls that belong to `runs[index]`: of the
    windows that hold a time, the one with the latest start, on a tie the later run.

    Validates:  none — internal, `runs` are in log order
    Fails with: never fails
    Invariants: pure; subagent threads are unchanged, a tree follows its Agent call
    """
    run = runs[index]
    later = [other for i, other in enumerate(runs)
             if (other.start, i) > (run.start, index)
             and (run.end is None or other.start < run.end)]

    def mine(at: float) -> bool:
        """Whether `runs[index]` owns this time.

        Validates:  none — internal
        Fails with: never fails
        Invariants: pure
        """
        return _contains(run, at) and not any(_contains(other, at) for other in later)

    main = session.main
    return session._replace(main=main._replace(
        usage=[row for row in main.usage if mine(row.at)],
        calls=[call for call in main.calls if mine(call.at)]))


# ---------------------------------------------------------------- transcripts


def _usage_tokens(value: object) -> Optional[Tuple[int, int, int, int]]:
    """The four token counts of a `usage` object, or None when one is not a non-negative int
    below MAX_TOKENS (the summary reader refuses a larger sum, which would hide the line).

    Validates:  none — any value
    Fails with: never fails
    Invariants: pure
    """
    usage = _dict(value)
    tokens = [usage.get(field) for field in _USAGE_FIELDS]
    if not all(type(count) is int and 0 <= count < MAX_TOKENS for count in tokens):
        return None
    return (tokens[0], tokens[1], tokens[2], tokens[3])


def _model_name(model: str) -> str:
    """`model`, or "other" when it could carry something that is not a model name.

    Validates:  none — any text
    Fails with: never fails
    Invariants: pure; the result matches MODEL_RE
    """
    return model if MODEL_RE.fullmatch(model) else "other"


def _opener(row: Dict[str, object]) -> Optional[str]:
    """What opens a turn with this user row: "human" (a typed prompt or slash command),
    "notification", "scheduled" (a wakeup), or None for a row that opens none.

    Validates:  none — any row
    Fails with: never fails
    Invariants: pure
    """
    if row.get("isMeta") or row.get("isCompactSummary"):
        return None
    origin = _dict(row.get("origin")).get("kind")
    if origin == "human":
        return "human"
    if origin == "task-notification":
        return "notification"
    turn_origin = row.get("turnOrigin")
    if isinstance(turn_origin, dict):
        turn_origin = turn_origin.get("kind")
    return "scheduled" if turn_origin == "scheduled" else None


def _read_thread(path: str, agent: Optional[str]) -> Thread:
    """One transcript file. A message written as several rows counts its usage once, at its
    earliest time, and gives the tool calls of every row. A row without the used keys is skipped.
    Only an opener (see _opener) opens a turn and classifies it, except that a `Skill` call for
    the loop skill marks its turn as a loop turn; a turn holds the times of its opener, its
    assistant rows and its tool results. A background call ends at the task notification that
    names its task id, else its end is None.

    Validates:  none — any file content
    Fails with: never fails
    Invariants: read-only; no message text is kept
    """
    usage: Dict[str, Usage] = {}
    calls: Dict[str, Call] = {}
    turns: List[Turn] = []
    spoke: List[bool] = []   # per turn: it has an assistant row
    for row in _rows(path):
        at = _time(row.get("timestamp"))
        kind = row.get("type")
        if at is None or kind not in ("assistant", "user"):
            continue
        message = _dict(row.get("message"))
        content = message.get("content")
        blocks = [_dict(block) for block in content] if isinstance(content, list) else []
        if kind == "assistant":
            identity, model = _text(message.get("id")), _text(message.get("model"))
            tokens = _usage_tokens(message.get("usage"))
            if identity is None or model is None or tokens is None:
                continue
            if model != "<synthetic>" and (identity not in usage or at < usage[identity].at):
                usage[identity] = Usage(identity, at, _model_name(model), tokens)
            if turns:
                spoke[-1] = True
                turns[-1].rows.append(at)
            for block in blocks:
                call_id, name = _text(block.get("id")), _text(block.get("name"))
                if block.get("type") != "tool_use" or call_id is None or name is None:
                    continue
                key = _CALL_TEXT.get(name)
                text = _text(_dict(block.get("input")).get(key)) if key else None
                calls.setdefault(call_id, Call(call_id, name, at, text or "", None, False, None))
                if name == "Skill" and text in LOOP_SKILLS and turns:
                    turns[-1] = turns[-1]._replace(loop=True, invoked=True)
            continue
        results = [block for block in blocks if block.get("type") == "tool_result"]
        if results:
            background = _text(_dict(row.get("toolUseResult")).get("backgroundTaskId"))
            for block in results:
                call_id = _text(block.get("tool_use_id"))
                if call_id in calls:
                    calls[call_id] = calls[call_id]._replace(
                        end=None if background else at, ok=not block.get("is_error"),
                        background=background)
        opener = None if results else _opener(row)
        if opener == "notification":
            _end_background(calls, content, at)
        if opener is None:
            if results and turns:
                turns[-1].rows.append(at)
            continue
        if opener == "notification":
            previous = next((turn for turn, said in zip(reversed(turns), reversed(spoke)) if said),
                            None)
            loop, invoked = previous is not None and previous.loop, False
        else:
            texts = [content] if isinstance(content, str) else [
                block.get("text") for block in blocks if block.get("type") == "text"]
            invoked = any(LOOP_RE.search(text) for text in texts if isinstance(text, str))
            loop = invoked
        turns.append(Turn(at, loop, invoked, [at]))
        spoke.append(False)
    return Thread(agent, list(usage.values()), list(calls.values()), turns)


def _end_background(calls: Dict[str, Call], content: object, at: float) -> None:
    """End the background calls whose task id a task notification names.

    Validates:  none — any content
    Fails with: never fails
    Invariants: changes only the `end` of background calls that have none
    """
    blocks = content if isinstance(content, list) else []
    texts = [content] if isinstance(content, str) else [_dict(block).get("text")
                                                        for block in blocks]
    for text in (text for text in texts if isinstance(text, str)):
        for identity, call in list(calls.items()):
            if call.background is not None and call.end is None and re.search(
                    r"(?<![A-Za-z0-9_-])" + re.escape(call.background) + r"(?![A-Za-z0-9_-])",
                    text):
                calls[identity] = call._replace(end=at)


def _compactions(path: str) -> List[Tuple[Optional[str], str, float, Tuple[int, int, int, int]]]:
    """The compaction calls of a session as (agent id, request id, time, tokens), one per
    request id.

    Validates:  none — any file content
    Fails with: never fails
    Invariants: read-only
    """
    found: Dict[str, Tuple[Optional[str], str, float, Tuple[int, int, int, int]]] = {}
    for row in _rows(path):
        attachment = _dict(row.get("attachment"))
        if attachment.get("type") != "model_call" or attachment.get("source") != "compact":
            continue
        came = _dict(attachment.get("came"))
        request, at = _text(came.get("requestId")), _time(row.get("timestamp"))
        tokens = _usage_tokens(came.get("usage"))
        if request is not None and at is not None and tokens is not None:
            found.setdefault(request, (_text(row.get("agentId")), request, at, tokens))
    return list(found.values())


def _nearest_model(rows: List[Usage], at: float) -> Optional[str]:
    """The model of the nearest earlier row, else of the nearest later one, else None.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    earlier = [row for row in rows if row.at <= at]
    if earlier:
        return max(earlier, key=lambda row: row.at).model
    return min(rows, key=lambda row: row.at).model if rows else None


def _read_meta(path: str) -> Meta:
    """The meta file of a subagent; an unreadable one links to nothing.

    Validates:  none — any file content
    Fails with: never fails
    Invariants: read-only
    """
    try:
        meta = _json_object("".join(_lines(path))) or {}
    except OSError:  # an unlinked agent is left out of every tree
        meta = {}
    return Meta(_text(meta.get("toolUseId")), _text(meta.get("parentAgentId")),
                meta.get("finished") is True)


def load_session(folder: str, session: str) -> Optional[Session]:
    """The main thread, subagents and compaction calls of a session, or None when it has no
    main transcript. A message found in two files counts once.

    Validates:  session -> SESSION_RE, anything else gives None
    Fails with: never fails
    Invariants: read-only
    """
    main_path = os.path.join(folder, session + ".jsonl")
    if not SESSION_RE.fullmatch(session) or not os.path.isfile(main_path):
        return None
    threads: Dict[Optional[str], Thread] = {None: _read_thread(main_path, None)}
    metas: Dict[str, Meta] = {}
    subagents = os.path.join(folder, session, "subagents")
    for name in _names(subagents):
        if not name.startswith("agent-"):
            continue
        if name.endswith(".meta.json"):
            metas[name[len("agent-"):-len(".meta.json")]] = _read_meta(
                os.path.join(subagents, name))
        elif name.endswith(".jsonl"):
            agent = name[len("agent-"):-len(".jsonl")]
            threads[agent] = _read_thread(os.path.join(subagents, name), agent)

    counted = {agent: list(thread.usage) for agent, thread in threads.items()}
    record = os.path.join(subagents, "model-calls", "calls.jsonl.record")
    for agent_id, request, at, tokens in _compactions(record):
        owner = agent_id if agent_id in threads else None
        model = _nearest_model(counted[owner], at)
        if model is not None:
            threads[owner].usage.append(Usage("compact:" + request, at, model, tokens))

    first: Dict[str, Tuple[float, Optional[str]]] = {}
    for agent, thread in threads.items():
        for row in thread.usage:
            if row.id not in first or row.at < first[row.id][0]:
                first[row.id] = (row.at, agent)
    threads = {agent: thread._replace(usage=[row for row in thread.usage
                                             if first[row.id][1] == agent])
               for agent, thread in threads.items()}
    main = threads.pop(None)
    agents = {agent: thread for agent, thread in threads.items() if agent is not None}
    return Session(session, main, agents, metas, bool(first))


def find_sessions(folder: str, last: Dict[str, float]) -> Dict[str, str]:
    """The session of each tick of `last` (tick -> time of its last event) that one has, from one
    pass over the transcripts: the session with the earliest `Bash` call that ran the event
    helper with the tick id; without one, the session with the earliest `Bash` call that names
    the tick id between the id's time and 10 minutes after the last event.

    Validates:  a key -> a tick id, any other key is not found
    Fails with: never fails
    Invariants: read-only; reads only <folder>/*.jsonl files not older than the oldest tick
    """
    since = {tick: at for tick, at in ((tick, _tick_time(tick)) for tick in last)
             if at is not None}
    helper: Dict[str, Tuple[float, str]] = {}
    named: Dict[str, Tuple[float, str]] = {}
    if not since:
        return {}
    for name in _names(folder):
        session, extension = os.path.splitext(name)
        path = os.path.join(folder, name)
        if extension != ".jsonl" or not SESSION_RE.fullmatch(session):
            continue
        try:
            changed = os.path.getmtime(path)
            if changed < min(since.values()):
                continue
            for line in _lines(path):
                # literal tests first: most lines are not parsed at all
                if ("Z-" not in line or "Bash" not in line
                        or since.keys().isdisjoint(TICK_RE.findall(line))):
                    continue
                for at, command in _bash_commands(line):
                    for tick in since.keys() & set(TICK_RE.findall(command)):
                        if changed < since[tick]:
                            continue
                        if "agentic_events.py" in command:
                            found = helper
                        elif since[tick] <= at <= last[tick] + _FALLBACK_AFTER_S:
                            found = named
                        else:
                            continue
                        if tick not in found or at < found[tick][0]:
                            found[tick] = (at, session)
        except OSError:  # an unreadable transcript cannot name its session
            continue
    return {tick: session for tick, (_, session) in {**named, **helper}.items()}


def _bash_commands(line: str) -> List[Tuple[float, str]]:
    """The (time, command) of every `Bash` call of a transcript row.

    Validates:  none — any text
    Fails with: never fails
    Invariants: pure
    """
    row = _json_object(line) or {}
    content = _dict(row.get("message")).get("content")
    at = _time(row.get("timestamp"))
    if row.get("type") != "assistant" or not isinstance(content, list) or at is None:
        return []
    commands = ((_dict(block), _text(_dict(_dict(block).get("input")).get("command")))
                for block in content)
    return [(at, command) for block, command in commands
            if block.get("type") == "tool_use" and block.get("name") == "Bash" and command]


# ---------------------------------------------------------------- lines


def _line(**values: object) -> Dict[str, object]:
    """One usage line: every key of LINE_KEYS in order, null unless given, reasons in the order
    of REASONS.

    Validates:  none — internal, keys and values are built by the callers
    Fails with: never fails
    Invariants: exactly the 20 keys
    """
    line: Dict[str, object] = dict.fromkeys(LINE_KEYS)
    line.update(values)
    line["v"] = 1
    reasons = values.get("reasons")
    assert isinstance(reasons, (list, set))
    line["reasons"] = [reason for reason in REASONS if reason in reasons]
    return line


def _models(rows: List[Usage]) -> Dict[str, Dict[str, int]]:
    """The token sums per model.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    models: Dict[str, Dict[str, int]] = {}
    for row in rows:
        total = models.setdefault(row.model, dict.fromkeys(_TOKEN_KEYS, 0))
        for key, count in zip(_TOKEN_KEYS, row.tokens):
            total[key] += count
    return models


def _tree(session: Session, call_ids: Set[str]) -> List[str]:
    """The subagents started by these `Agent` calls and all their descendants.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure; each agent once, also with a cycle in the parent links
    """
    pending = [agent for agent, meta in session.metas.items() if meta.tool_use_id in call_ids]
    seen: Set[str] = set()
    while pending:
        agent = pending.pop()
        if agent not in seen:
            seen.add(agent)
            pending.extend(child for child, meta in session.metas.items() if meta.parent == agent)
    return sorted(seen)


def _agent_calls(run: Run, session: Session) -> Set[str]:
    """The ids of the main-thread `Agent` calls in the window that start no worker tree.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    return {call.id for call in session.main.calls
            if call.name == "Agent" and _contains(run, call.at)
            and not _HANDOFF_RE.search(call.text)}


def stage_line(run: Run, session: Optional[Session], method: Optional[str]) -> Dict[str, object]:
    """The `stage` line of a finished run: the main-thread rows in its window and the whole tree
    of every `Agent` call in it, worker trees (calls that name a hand-off file) excepted.

    Validates:  none — internal; the caller narrows `session` to the rows that belong to `run`
    Fails with: never fails; missing data is null with a reason
    Invariants: pure; a run without an end has null end, duration_s, agents and models
    """
    reasons = {"not reported per message"}
    if run.gate:
        reasons.add("stage not split")
    if session is None:
        reasons.add("no transcript")
    elif not session.readable:
        reasons.add("unknown transcript format")
    models = agents = None
    if run.end is None:
        reasons.add("stage not finished")
    elif session is not None and session.readable:
        rows = [row for row in session.main.usage if _contains(run, row.at)]
        tree = _tree(session, _agent_calls(run, session))
        for agent in tree:
            if agent in session.agents:
                rows.extend(session.agents[agent].usage)
        models, agents = _models(rows), len(tree)
    return _line(
        kind="stage", session=None if session is None else session.id, item=run.item,
        stage=run.stage, method=method, tick=run.tick, attempt=run.attempt,
        start=_stamp(run.start), end=None if run.end is None else _stamp(run.end),
        duration_s=None if run.end is None else int(run.end - run.start),
        agents=agents, models=models, reasons=reasons)


def _coordinator_start(session: Session, since: float,
                       previous_end: Optional[float]) -> Optional[float]:
    """Where a coordinator line starts: `previous_end`, else the latest loop invocation before the
    tick's time `since`; None when there is neither.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    if previous_end is not None:
        return previous_end
    return max((turn.at for turn in session.main.turns if turn.invoked and turn.at < since + 1),
               default=None)


def coordinator_line(session: Optional[Session], tick: str, held: List[Run],
                     previous_end: Optional[float]) -> Optional[Dict[str, object]]:
    """The `coordinator` line of a closed tick: the main-thread rows of loop turns that no window
    of `held` holds, from `previous_end`, else from the latest loop invocation before the tick.
    None when there is no such row.

    Validates:  tick -> a tick id with a real date (checked by main)
    Fails with: never fails; without a session the line has null data and `no transcript`
    Invariants: pure
    """
    since = _tick_time(tick)
    assert since is not None  # guaranteed by main
    reasons = {"not reported per message"}
    if session is None:
        reasons.add("no transcript")
        return _line(kind="coordinator", tick=tick, start=_stamp(since), reasons=reasons)
    start = _coordinator_start(session, since, previous_end)
    if start is None:
        return None

    def outside(at: float) -> bool:
        """Whether no held window has this time.

        Validates:  none — internal
        Fails with: never fails
        Invariants: pure
        """
        return not any(_contains(run, at) for run in held)

    duration, found, spans = 0.0, False, []  # spans: (turn start, next turn start)
    turns = session.main.turns
    for position, turn in enumerate(turns):
        if not turn.loop:
            continue
        spans.append((turn.at, turns[position + 1].at if position + 1 < len(turns) else math.inf))
        last: Optional[float] = None     # of the unbroken stretch; a stretch ends with its turn
        for at in turn.rows:
            if at < start or not outside(at):
                last = None
                continue
            found = True
            if last is not None:
                duration += at - last
            last = at
    if not found:
        return None
    models = agents = None
    if session.readable:
        models, agents = _models([
            row for row in session.main.usage
            if row.at >= start and outside(row.at)
            and any(begin <= row.at < end for begin, end in spans)]), 0
    else:
        reasons.add("unknown transcript format")
    newest = max(at for turn in turns for at in turn.rows)
    return _line(
        kind="coordinator", session=session.id, tick=tick, start=_stamp(start),
        end=_stamp(math.floor(newest) + 1), duration_s=int(round(duration)), agents=agents,
        models=models, reasons=reasons)


# ---------------------------------------------------------------- workers


class _Segment(NamedTuple):
    """The part of a worker tree that one stage commit closes. `stage` is None for a tree that
    is not split. The window [lower, upper) selects its rows and calls."""
    stage: Optional[str]
    start: float
    end: float
    lower: float
    upper: float
    rows: List[Usage]
    agents: int
    calls: List[Call]


def worker_calls(run: Run, session: Session) -> List[Call]:
    """The main-thread `Agent` calls in the window of a delivery run whose prompt names the
    item's hand-off file, oldest first. A call that failed and started no agent is left out.
    `session` is the whole session: two workers launched together share their windows.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure; empty for a stage that no worker delivers and for a blocked run
    """
    if run.stage not in _WORKER_STAGES:
        return []
    name = f"{STATE_DIR}/workers/{run.item}.md"
    started = {meta.tool_use_id for meta in session.metas.values()}
    found = [call for call in session.main.calls
             if call.name == "Agent" and _contains(run, call.at) and name in call.text
             and (call.ok or call.end is None or call.id in started)]  # end and not ok: failed
    return sorted(found, key=lambda call: call.at)


def _git(root: str, *args: str, deadline: Optional[float] = None,
         data: Optional[bytes] = None) -> Optional[bytes]:
    """The stdout of one git command in `root`, or None when it did not succeed. `deadline` is
    a time in epoch seconds that shortens the timeout; `data` is the standard input.

    Validates:  none — internal, arguments built by the callers
    Fails with: never fails; a non-zero exit, a timeout (GIT_TIMEOUT_S or the deadline), a
                passed deadline or git missing -> None
    Invariants: read-only, stdin closed or `data`, no shell
    """
    limit = float(GIT_TIMEOUT_S)
    if deadline is not None:
        limit = min(limit, deadline - datetime.now(timezone.utc).timestamp())
        if limit <= 0:
            return None
    try:
        done = subprocess.run(["git", "-C", root, *args], input=data,
                              stdin=subprocess.DEVNULL if data is None else None,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              timeout=limit, check=False)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    return done.stdout if done.returncode == 0 else None


def stage_commits(root: str, branch: str, item: str,
                  method: Optional[str]) -> List[Tuple[float, str]]:
    """The stage commits of an item on its unit branch as (committer time, stage), oldest first.
    The subjects are those of the loop's Stage commits table.

    Validates:  branch -> not empty and not starting with "-"; item -> ITEM_RE (checked by
                read_events)
    Fails with: never fails; a refused branch, a git failure or a timeout gives []
    Invariants: read-only; one `git log` of at most 200 commits, GIT_TIMEOUT_S seconds
    """
    if not branch or branch.startswith("-"):
        return []
    log = _git(root, "log", "--max-count=200", "--format=%ct%x09%s", branch, "--")
    if log is None:  # the caller: `stage not split`
        return []
    subject_re = re.compile(r"([A-Za-z]+)\(" + re.escape(item) + r"\)!?: (.*)")
    commits: List[Tuple[float, str]] = []
    for line in log.decode("utf-8", errors="replace").split("\n"):
        stamp, _, subject = line.partition("\t")
        found = subject_re.fullmatch(subject)
        if not stamp.isdigit() or found is None:
            continue
        stage = _DOCS_STAGES.get(found.group(2)) if found.group(1) == "docs" else None
        if stage is None:
            stage = "deliver" if method == "ODD" else "implement"
        commits.append((float(stamp), stage))
    commits.reverse()
    return commits


def _segments(run: Run, started: List[Call], session: Session,
              commits: List[Tuple[float, str]]) -> List[_Segment]:
    """The trees of a run's worker calls as one, split at the stage commits made between the
    first call and the end of the run. Adjacent commits of one stage make one segment. Without a
    commit: one segment without a stage.

    Validates:  none — internal, `run` is finished with an end; `started` are its worker calls,
                not empty, oldest first
    Fails with: never fails
    Invariants: pure; each row in one segment; each agent counted once, at its first row
    """
    assert run.end is not None  # a worker call needs a window
    call = started[0]
    tree = _tree(session, {each.id for each in started})
    threads = [session.agents[agent] for agent in tree if agent in session.agents]
    rows = [row for thread in threads for row in thread.usage]
    calls = [each for thread in threads for each in thread.calls]
    firsts = [min((row.at for row in session.agents[agent].usage), default=call.at)
              if agent in session.agents else call.at for agent in tree]
    marks: List[Tuple[float, str]] = []
    for at, stage in sorted(commits):
        if not math.floor(call.at) <= at <= run.end:
            continue
        if marks and marks[-1][1] == stage:
            marks[-1] = (at, stage)
        else:
            marks.append((at, stage))
    newest = max((row.at for row in rows), default=call.at)
    if not marks:
        return [_Segment(None, call.at, newest, -math.inf, math.inf, rows, len(tree), calls)]
    segments: List[_Segment] = []
    start, lower = call.at, -math.inf
    for position, (at, stage) in enumerate(marks):
        final = position == len(marks) - 1
        upper = math.inf if final else at
        segments.append(_Segment(
            stage, start, max(at, newest) if final else at, lower, upper,
            [row for row in rows if lower <= row.at < upper],
            sum(1 for first in firsts if lower <= first < upper),
            [each for each in calls if lower <= each.at < upper]))
        start, lower = at, at
    return segments


def tree_finished(session: Session, call: Call) -> bool:
    """Whether the root of the tree of an `Agent` call has `finished: true`.

    Validates:  none — internal
    Fails with: never fails; a call without a meta is not finished
    Invariants: pure
    """
    roots = [meta for meta in session.metas.values() if meta.tool_use_id == call.id]
    return bool(roots) and all(meta.finished for meta in roots)


def worker_lines(run: Run, calls: List[Call], session: Session,
                 commits: List[Tuple[float, str]], method: Optional[str],
                 superseded: bool = False) -> List[Dict[str, object]]:
    """The lines of the worker trees of a run: one `stage` line per stage commit segment, else
    one `worker` line with `stage not split`. None until the root of the latest call's tree has
    `finished: true` or `superseded` (a later run of the item has a finished tree); an earlier
    tree that never finished counts then too.

    Validates:  none — internal; `calls` are worker_calls(run, session), not empty
    Fails with: never fails
    Invariants: pure
    """
    if not superseded and not tree_finished(session, calls[-1]):
        return []
    lines: List[Dict[str, object]] = []
    for segment in _segments(run, calls, session, commits):
        reasons = {"not reported per message"}
        if segment.stage is None:
            reasons.add("stage not split")
        lines.append(_line(
            kind="worker" if segment.stage is None else "stage", session=session.id,
            item=run.item, stage=segment.stage, method=method, tick=run.tick,
            attempt=run.attempt, start=_stamp(segment.start), end=_stamp(segment.end),
            duration_s=max(0, math.floor(segment.end) - math.floor(segment.start)),
            agents=segment.agents, models=_models(segment.rows), reasons=reasons))
    return lines


# ---------------------------------------------------------------- commands


def compile_cost(raw: str) -> Tuple[Optional["re.Pattern[str]"], Optional[str]]:
    """The compiled `usage.command_cost` and why it is invalid, if it is. Empty: unset.

    Validates:  raw -> empty, or one line that compiles with re.MULTILINE and has the group
                `cost`
    Fails with: never fails; an invalid pattern is (None, reason), without the pattern in it
    Invariants: pure
    """
    if not raw:
        return None, None
    if "\n" in raw:
        return None, "contains a newline"
    try:
        pattern = re.compile(raw, re.MULTILINE)
    except (re.error, ValueError, OverflowError, RecursionError):
        return None, "does not compile"
    if "cost" not in pattern.groupindex:
        return None, "no group cost"
    return pattern, None


def log_cost(pattern: "re.Pattern[str]", data: bytes) -> Tuple[Optional[float], Optional[str]]:
    """The sum of every matched cost of a log, or the reason why there is none. ANSI sequences
    and `\\r` are removed first.

    Validates:  every matched cost -> COST_RE, at most MAX_COST_CHARS characters
    Fails with: never fails; (None, a reason of REASONS)
    Invariants: pure; summed as Decimal
    """
    text = ANSI_CSI.sub("", data.decode("utf-8", errors="replace")).replace("\r", "")
    total, matched = Decimal(0), False
    for found in pattern.finditer(text):
        value = found.group("cost")
        if value is None or len(value) > MAX_COST_CHARS or not COST_RE.fullmatch(value):
            return None, "invalid cost pattern"
        total, matched = total + Decimal(value), True
    if not matched:
        return None, "not reported by the command"
    return float(total), None


def _gate_cost(path: str, calls: List[Call], later: bool, window_end: float,
               pattern: Optional["re.Pattern[str]"],
               invalid: bool) -> Tuple[Optional[float], Optional[str]]:
    """The cost of a gate command from its log, when the log is this run's.

    Validates:  none — internal; `calls` are the command's runs in the window, not empty
    Fails with: never fails; an unreadable log is `not reported by the command`
    Invariants: read-only
    """
    if invalid:
        return None, "invalid cost pattern"
    if pattern is None:
        return None, "not reported by the command"
    try:
        status = os.stat(path)
        if not stat.S_ISREG(status.st_mode):
            return None, "not reported by the command"
        if (len(calls) != 1 or later
                or not calls[0].at - 1 <= status.st_mtime <= window_end + 1):
            return None, "log overwritten"
        with open(path, "rb") as handle:
            data = handle.read()
    except OSError:  # a missing or unreadable log reports no cost
        return None, "not reported by the command"
    return log_cost(pattern, data)


def _command_line(run: Run, session: Session, name: str, calls: List[Call],
                  ends: List[Optional[float]], cost: Optional[float],
                  reasons: Set[str], ends_command: bool = True) -> Dict[str, object]:
    """One `command` line from the runs of a command and the end of each.

    Validates:  none — internal; `ends` has one entry per call; `ends_command` False: the last
                call's status is not this command's
    Fails with: never fails
    Invariants: pure; one unknown end makes end and duration_s null, with `no end time`
    """
    end: Optional[str] = None
    duration: Optional[int] = None
    known = [value for value in ends if value is not None]
    if calls and len(known) == len(ends):
        end = _stamp(max(known))
        duration = int(round(sum(max(0.0, stop - call.at)
                                 for call, stop in zip(calls, known))))
    elif calls:
        reasons.add("no end time")
    exit_code = (0 if calls and ends_command and calls[-1].ok and calls[-1].background is None
                 else None)
    return _line(
        kind="command", session=session.id, item=run.item, stage=run.stage, tick=run.tick,
        attempt=run.attempt, name=name, start=_stamp(calls[0].at if calls else run.start),
        end=end, duration_s=duration, runs=len(calls), exit=exit_code, cost_usd=cost,
        cost_source=None if cost is None else "command-log", reasons=reasons)


def _recorded_calls(root: str, item: str, name: str) -> List[Call]:
    """The runs of one gate command in the command record that agentic_gate.py writes
    (.agentic-backlog/gate/<item>-commands.jsonl). A call has no text.

    Validates:  each line of the record -> the keys, types and time format of Gate.record; `end`
                not before `start`
    Fails with: never fails; a damaged line is skipped, an absent, unreadable or non-regular file
                gives []
    Invariants: read-only; sorted by start
    """
    path = os.path.join(root, STATE_DIR, "gate", f"{item}-commands.jsonl")
    calls: List[Call] = []
    try:
        if not stat.S_ISREG(os.stat(path).st_mode):
            return []
        for number, text in enumerate(_lines(path)):
            row = _json_object(text) or {}
            if set(row) != {"name", "start", "end", "exit"} or row["name"] != name:
                continue
            if not (_is_stamp(row["start"]) and _is_stamp(row["end"]) and type(row["exit"]) is int
                    and 0 <= row["exit"] <= 255):
                continue
            start, end = _time(row["start"]), _time(row["end"])
            if start is None or end is None or end < start:
                continue
            calls.append(Call(f"record-{number}", "Bash", start, "", end, row["exit"] == 0, None))
    except OSError:  # no record: the name has no run from this source
        return []
    return sorted(calls, key=lambda call: call.at)


def _gate_lines(run: Run, session: Session, root: str, report: str,
                pattern: Optional["re.Pattern[str]"], invalid: bool) -> List[Dict[str, object]]:
    """The gate command lines of a run: the `Bash` calls of any thread that redirect to
    the item's gate logs, else the runs of the command record, and a `test` line for a reused
    suite. A call that writes several gate logs has no end of its own.

    Validates:  none — internal; run.end is not None
    Fails with: never fails; an unreadable session has no line
    Invariants: read-only
    """
    assert run.end is not None
    if not session.readable:
        return []
    threads = [session.main] + [session.agents[agent] for agent in sorted(session.agents)]
    shell = [call for thread in threads for call in thread.calls if call.name == "Bash"]
    lines: List[Dict[str, object]] = []
    for name in _GATE_COMMANDS:
        log = f"{STATE_DIR}/gate/{run.item}-{name}.log"
        path_re = _GATE_PATH + re.escape(f"{run.item}-{name}.log") + _GATE_PATH_END
        redirect = re.compile(path_re)
        writers = sorted((call for call in shell if redirect.search(call.text)),
                         key=lambda call: call.at)
        calls = [call for call in writers if _contains(run, call.at)]
        path = os.path.join(root, *log.split("/"))
        recorded = [] if calls else _recorded_calls(root, run.item, name)
        window = [call for call in recorded if _contains(run, call.at)]
        if window:
            later = any(call.at > window[-1].at for call in (*recorded, *writers))
            cost, reason = _gate_cost(path, window, later, run.end, pattern, invalid)
            lines.append(_command_line(
                run, session, name, window, [call.end for call in window], cost,
                set() if reason is None else {reason}))
            continue
        if not calls:
            found = _SUITE_RE.findall(report) if name == "test" else []
            if (run.stage == "gate-build" and run.closed_by == "gate-pass"
                    and found and found[-1][0] == "reused"
                    and SHA_RE.fullmatch(found[-1][1])):
                lines.append(_line(
                    kind="command", session=session.id, item=run.item, stage=run.stage,
                    tick=run.tick, attempt=run.attempt, name=name, start=_stamp(run.start),
                    runs=0, cost_usd=0, cost_source="reused", reused_sha=found[-1][1],
                    reasons=set()))
            continue
        ends: List[Optional[float]] = []
        for call in calls:
            shared = len(set(_ANY_GATE_LOG_RE.findall(call.text))) > 1
            end = None if shared else call.end
            if not shared and end is None and call.background is not None and writers[-1] is call:
                with contextlib.suppress(OSError):  # no log: the end stays unknown
                    changed = os.stat(path).st_mtime
                    if call.at - 1 <= changed <= run.end + 1:  # later: another run's
                        end = changed
            ends.append(end)
        cost, reason = _gate_cost(path, calls, writers[-1].at > calls[-1].at, run.end,
                                  pattern, invalid)
        lines.append(_command_line(
            run, session, name, calls, ends, cost, set() if reason is None else {reason},
            re.search(path_re + _ENDS_COMMAND, calls[-1].text) is not None))
    return lines


def _delivery_lines(run: Run, session: Session, report: str) -> List[Dict[str, object]]:
    """The `scoped` and `scoped-lint` lines of a delivery run: the commands of the latest
    delivery Result block, matched in the `Bash` calls of the run and of its trees. The caller
    asks only for a run that the latest block can belong to.

    Validates:  none — internal; `session` holds only the run's main-thread calls
    Fails with: never fails; without a Result block of the run's stage, or with `none` or
                `none (...)`, there is no line
    Invariants: pure; the command strings are not persisted
    """
    heads = list(_RESULT_RE.finditer(report))
    if not heads or _RESULT_STAGES[heads[-1].group(1)] != run.stage:
        return []
    block = re.split(r"^## ", report[heads[-1].end():], maxsplit=1, flags=re.M)[0]
    threads = [session.agents[agent] for agent in _tree(session, _agent_calls(run, session))
               if agent in session.agents]
    shell = [call for call in session.main.calls if _contains(run, call.at)]
    shell.extend(call for thread in threads for call in thread.calls)
    lines: List[Dict[str, object]] = []
    for name, label in _DELIVERY_VALUES:
        value = re.search(re.escape(label) + r"[ \t]*`([^`\n]+)`", block)
        said = "" if value is None else value.group(1).strip()
        if said in ("", "none") or said.startswith("none ("):
            continue
        calls = sorted((call for call in shell
                        if call.name == "Bash" and value.group(1) in call.text),
                       key=lambda call: call.at)
        reasons = {"not reported by the command" if calls else "command not found"}
        lines.append(_command_line(run, session, name, calls, [call.end for call in calls],
                                   None, reasons))
    return lines


def command_lines(run: Run, session: Session, root: str, report: str,
                  pattern: Optional["re.Pattern[str]"], invalid: bool,
                  tied: bool) -> List[Dict[str, object]]:
    """The `command` lines of a run. `report` is the text of the item's report. `session` is the
    whole session for gate commands and holds only the run's main-thread calls for delivery
    commands. `tied`: the latest delivery Result block of the report can be this run's. The gate
    lines of a run of another stage that a gate event ended are added by the caller.

    Validates:  none — internal
    Fails with: never fails; a run without an end or an unreadable session has no line
    Invariants: read-only
    """
    if run.end is None or not session.readable:
        return []
    if run.stage == "gate-build":
        return _gate_lines(run, session, root, report, pattern, invalid)
    if tied and run.stage in ("implement", "deliver"):
        return _delivery_lines(run, session, report)
    return []


# ---------------------------------------------------------------- summary


def _count(value: object) -> bool:
    """Whether a value is a non-negative integer of a sane size.

    Validates:  none — any value
    Fails with: never fails
    Invariants: pure
    """
    return type(value) is int and 0 <= value < 10 ** 18


def _number(value: object) -> bool:
    """Whether a value is a non-negative finite number of a sane size.

    Validates:  none — any value
    Fails with: never fails
    Invariants: pure
    """
    return _count(value) or (type(value) is float and 0 <= value < 1e18)


def _is_stamp(value: object) -> bool:
    """Whether a value is a time in the persisted form.

    Validates:  none — any value
    Fails with: never fails
    Invariants: pure
    """
    return (isinstance(value, str) and bool(EVENT_TS_RE.fullmatch(value))
            and _time(value) is not None)


def _is_models(value: object) -> bool:
    """Whether a value is a `models` object of a line.

    Validates:  none — any value
    Fails with: never fails
    Invariants: pure
    """
    return isinstance(value, dict) and all(
        MODEL_RE.fullmatch(model) and isinstance(tokens, dict) and set(tokens) == set(_TOKEN_KEYS)
        and all(_count(count) for count in tokens.values()) for model, tokens in value.items())


def _valid(line: Dict[str, object]) -> bool:
    """Whether every value of a 20-key line is within its rule.

    Validates:  line -> an object with exactly LINE_KEYS (checked by _existing_lines)
    Fails with: never fails
    Invariants: pure
    """
    kind, item = line["kind"], line["item"]
    if not (type(line["v"]) is int and line["v"] == 1 and kind in KINDS):
        return False
    reasons = line["reasons"]
    optional: Tuple[Tuple[str, Callable[[object], bool]], ...] = (
        ("session", lambda value: isinstance(value, str)),
        ("attempt", _count), ("end", _is_stamp), ("duration_s", _number), ("runs", _count),
        ("exit", lambda value: type(value) is int), ("agents", _count), ("models", _is_models),
        ("cost_usd", _number), ("cost_source", lambda value: value in COST_SOURCES),
        ("reused_sha", lambda value: isinstance(value, str) and bool(SHA_RE.fullmatch(value))),
    )
    return (
        (item is None if kind == "coordinator"
         else isinstance(item, str) and bool(ITEM_RE.fullmatch(item)))
        and (line["stage"] in STAGES if kind in ("stage", "command") else line["stage"] is None)
        and (line["name"] in COMMAND_NAMES if kind == "command" else line["name"] is None)
        and line["method"] in (None, "SDD", "ODD")
        and isinstance(line["tick"], str) and _is_stamp(line["start"])
        and all(line[key] is None or rule(line[key]) for key, rule in optional)
        and isinstance(reasons, list) and all(reason in REASONS for reason in reasons))


def _cell(values: Sequence[object], form: Callable[[Decimal], str]) -> str:
    """A summary cell: the sum of the values; `n/a` when all are null, and the number of nulls
    when some are.

    Validates:  none — internal, values are numbers or None
    Fails with: never fails
    Invariants: pure
    """
    known = [Decimal(str(value)) for value in values if value is not None]
    if not known:
        return "n/a"
    missing = len(values) - len(known)
    return form(sum(known, Decimal(0))) + (f" (+{missing} n/a)" if missing else "")


def _plain(total: Decimal) -> str:
    """A count cell.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    return str(int(total))


def _seconds(total: Decimal) -> str:
    """A duration cell, rounded to whole seconds.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    return f"{int(total.to_integral_value())} s"


def _dollars(total: Decimal) -> str:
    """A cost cell.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    return f"${total:.4f}"


def _token_cells(lines: List[Dict[str, object]]) -> List[str]:
    """The four token cells of a row: every model of every line.

    Validates:  none — internal, valid lines
    Fails with: never fails
    Invariants: pure
    """
    cells = []
    for key in _TOKEN_KEYS:
        values = []
        for line in lines:
            models = line["models"]
            values.append(None if not isinstance(models, dict)
                          else sum(tokens[key] for tokens in models.values()))
        cells.append(_cell(values, _plain))
    return cells


def _command_cost(lines: List[Dict[str, object]]) -> str:
    """The command cost of a set of lines; `-` without a command line.

    Validates:  none — internal, valid lines
    Fails with: never fails
    Invariants: pure
    """
    costs = [line["cost_usd"] for line in lines if line["kind"] == "command"]
    return _cell(costs, _dollars) if costs else "-"


def _table(header: Sequence[str], rows: List[List[str]]) -> List[str]:
    """The lines of a markdown table.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    out = ["| " + " | ".join(header) + " |",
           "|" + "|".join("-" * (len(name) + 2) for name in header) + "|"]
    out.extend("| " + " | ".join(row) + " |" for row in rows)
    return out


def _ordered_causes(units: List[GateUnit]) -> List[Tuple[str, int]]:
    """The causes of the units with their counts, by count descending, then name.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    counts: Dict[str, int] = {}
    for unit in units:
        for cause in unit.causes:
            counts[cause] = counts.get(cause, 0) + 1
    return sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))


def _gate_line(units: List[GateUnit]) -> str:
    """The `Gate:` line of one item's units.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    causes = ", ".join(f"{cause} {count}" for cause, count in _ordered_causes(units))
    return (f"Gate: units {len(units)}, first pass {sum(unit.first_pass for unit in units)}, "
            f"fix passes {sum(unit.fix_passes for unit in units)}. Causes: {causes or 'none'}; "
            f"flaky {sum(unit.flaky for unit in units)}.")


def _gate_section(units: List[GateUnit]) -> List[str]:
    """The `## Gate causes` section over all counted units.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    out = ["## Gate causes", ""]
    if not units:
        return out + ["No gated units yet."]
    mean = sum(unit.fix_passes for unit in units) / len(units)
    out += [f"First-pass yield: {sum(unit.first_pass for unit in units)}/{len(units)} units. "
            f"Fix passes per unit: {mean:.2f}.", ""]
    out += _table(("Class", "Failures"),
                  [[cause, str(count)] for cause, count in _ordered_causes(units)])
    return out + ["", f"Flaky: {sum(unit.flaky for unit in units)}"]


def render_summary(lines: List[Dict[str, object]],
                   units: Optional[List[GateUnit]] = None) -> str:
    """The text of usage-summary.md, a pure function of the lines and the gate units. A line with
    a value outside its rule is left out. Layout: references/usage-log.md.

    Validates:  lines -> objects with exactly LINE_KEYS; values are checked here; units -> None
                (no causes file) or the result of gate_units
    Fails with: never fails
    Invariants: pure; holds only items, stage names, cause classes and numbers; with units None
                there is no gate figure
    """
    valid = [line for line in lines if _valid(line)]
    items: Dict[str, List[Dict[str, object]]] = {}
    for line in valid:
        if line["kind"] != "coordinator":
            items.setdefault(str(line["item"]), []).append(line)
    out = ["# Usage summary", "", "Written by the usage-log helper. Do not edit."]
    for item, own in items.items():
        rows = []
        for stage in STAGES + (None,):
            group = [line for line in own if line["stage"] == stage]
            if not group:
                continue
            timed = [line for line in group if line["kind"] != "command"]
            rows.append([stage or "worker (not split)",
                         _cell([line["agents"] for line in timed], _plain),
                         *_token_cells(timed),
                         _cell([line["duration_s"] for line in timed], _seconds),
                         _command_cost(group)])
        out += ["", f"## {item}", ""]
        out += _table(("Stage", "Agents", "Input", "Output", "Cache read", "Cache write",
                       "Duration", "Command cost"), rows)
        out += ["", "Model cost: n/a (not reported per message). Command cost: "
                    f"{_command_cost(own)}."]
        if units is not None:
            out += ["", _gate_line([unit for unit in units if unit.item == item])]
    if units is not None:
        for item in dict.fromkeys(unit.item for unit in units):
            if item not in items:
                out += ["", f"## {item}", "",
                        _gate_line([unit for unit in units if unit.item == item])]
    ticks = [line for line in valid if line["kind"] == "coordinator"]
    out += ["", "## Coordinator", ""]
    if ticks:
        out += _table(("Ticks", "Input", "Output", "Cache read", "Cache write", "Duration"), [[
            str(len({line["tick"] for line in ticks})), *_token_cells(ticks),
            _cell([line["duration_s"] for line in ticks], _seconds)]])
    else:
        out.append("No coordinator data.")
    missing = sum(1 for line in valid if line["kind"] == "stage" and line["models"] is None)
    out += ["", f"Stages without data: {missing}"]
    if units is not None:
        out += ["", *_gate_section(units)]
    return "\n".join(out) + "\n"


def _write_summary(path: str, text: str, changed: bool) -> None:
    """Replace the summary file atomically, when lines were added or its content differs.

    Validates:  path -> absent or a regular file (checked by sync)
    Fails with: OSError
    Invariants: a reader sees the old or the new text; no temporary file stays
    """
    if not changed and os.path.isfile(path):
        with open(path, "rb") as handle:
            if handle.read() == text.encode("utf-8"):
                return
    descriptor, temporary = tempfile.mkstemp(prefix=".usage-summary.", dir=os.path.dirname(path))
    try:
        with os.fdopen(descriptor, "wb") as handle:
            os.fchmod(handle.fileno(), 0o644)
            handle.write(text.encode("utf-8"))
        os.replace(temporary, path)
    finally:
        with contextlib.suppress(FileNotFoundError):  # gone after a successful replace
            os.remove(temporary)


# ---------------------------------------------------------------- files


def _existing_lines(path: str) -> List[Dict[str, object]]:
    """The lines of the usage log that have exactly the 20 keys.

    Validates:  a line -> an object with exactly LINE_KEYS; any other line is skipped
    Fails with: OSError
    Invariants: read-only
    """
    lines = (_json_object(line) for line in _lines(path))
    return [line for line in lines if line is not None and set(line) == set(LINE_KEYS)]


def _key(line: Dict[str, object]) -> str:
    """The identity of a line: (kind, item, stage, start, name).

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure; a text, so that a corrupt value is comparable too
    """
    return json.dumps([line[key] for key in ("kind", "item", "stage", "start", "name")])


def _settled(run: Run, lines: List[Dict[str, object]], runs: List[Run]) -> bool:
    """Whether the log already has a stage or worker line of this item that starts in the run's
    window, or at its start. A line at its start does not count when its stage is that of another
    run of the item with the same start (a zero-length run before this one).

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    others = [other.stage for other in runs
              if (other.item, other.start) == (run.item, run.start) and other.stage != run.stage]
    for line in lines:
        if line["kind"] not in ("stage", "worker") or line["item"] != run.item:
            continue
        start = _time(line["start"])
        if start is None or (start == run.start and line["stage"] in others):
            continue
        if start == run.start or (run.end is not None and run.start <= start < run.end):
            return True
    return False


def append_lines(path: str, lines: List[Dict[str, object]]) -> None:
    """Append the lines with ONE write() on a descriptor opened for appending. If the file does
    not end with a newline, the written data starts with one. No lines: nothing is touched.

    Validates:  path -> not a symlink (O_NOFOLLOW); the folder exists
    Fails with: OSError, also for a short write
    Invariants: a written line is never changed
    """
    if not lines:
        return
    data = "".join(json.dumps(line) + "\n" for line in lines).encode("utf-8")
    descriptor = os.open(path, os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW, 0o644)
    try:
        size = os.fstat(descriptor).st_size
        if size:
            os.lseek(descriptor, size - 1, os.SEEK_SET)
            if os.read(descriptor, 1) != b"\n":
                data = b"\n" + data
        if os.write(descriptor, data) != len(data):
            raise OSError("short write")
    finally:
        os.close(descriptor)


def _require_regular(path: str) -> None:
    """Refuse an existing entry that is not a regular file.

    Validates:  path -> absent, or a regular file (lstat)
    Fails with: Rejected; OSError when it cannot be examined
    Invariants: read-only
    """
    try:
        mode = os.lstat(path).st_mode
    except FileNotFoundError:
        return
    if not stat.S_ISREG(mode):
        raise Rejected(f"{os.path.basename(path)} is not a regular file")


def _state_items(path: str) -> Dict[str, Dict[str, object]]:
    """The items of state.json; none when the file cannot be read.

    Validates:  none — any file content; an entry that is not an object is empty
    Fails with: never fails
    Invariants: read-only
    """
    try:
        state = _json_object("".join(_lines(path))) or {}
    except OSError:  # the state is advisory: method, branch and report fall back
        return {}
    return {item: _dict(entry) for item, entry in _dict(state.get("items")).items()}


def _running_tick(path: str) -> Optional[str]:
    """The `tick` of state.json: the tick that is running; None when there is none.

    Validates:  the value -> a tick id
    Fails with: never fails
    Invariants: read-only
    """
    try:
        value = (_json_object("".join(_lines(path))) or {}).get("tick")
    except OSError:
        return None
    return value if isinstance(value, str) and _tick_time(value) is not None else None


def _report(root: str, item: str, entry: Dict[str, object]) -> str:
    """The text of the item's report, empty when it cannot be read.

    Validates:  none — internal, item -> ITEM_RE
    Fails with: never fails
    Invariants: read-only; the text is never persisted
    """
    name = _text(entry.get("report")) or f"{STATE_DIR}/reports/{item}.md"
    try:
        return "".join(_lines(os.path.join(root, name)))
    except (OSError, ValueError):  # no report: no delivery or reuse line
        return ""


def _event_ref(events: List[Dict[str, object]], run: Run) -> str:
    """The `ref` of the event that opened a run, empty without one.

    Validates:  none — internal, `events` come from read_events
    Fails with: never fails
    Invariants: pure
    """
    for event in events:
        if (event["item"] == run.item and event["type"] in _STAGE_OPENERS
                and event["to"] == run.stage and _time(event["ts"]) == run.start):
            return _text(event["ref"]) or ""
    return ""


def _transcript_folder(root: str) -> str:
    """The folder where Claude Code keeps the transcripts of sessions started in `root`.

    Validates:  none — internal, inputs validated by main
    Fails with: never fails
    Invariants: pure apart from reading CLAUDE_CONFIG_DIR and HOME
    """
    config = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
    slug = re.sub(r"[^A-Za-z0-9]", "-", os.path.abspath(root))
    return os.path.join(config, "projects", slug)


# ---------------------------------------------------------------- sync


def _overlaps(other: Run, run: Run) -> bool:
    """Whether the window of `other` can take rows of the finished `run`.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    return (run.end is not None and other.start < run.end
            and (other.end is None or other.end > run.start))


def _windowless(run: Run) -> bool:
    """Whether a run was blocked: its window holds nothing, so no session is looked up for it.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    return run.end is None and bool(run.closed_by)


def _new_lines(root: str, events: List[Dict[str, object]], existing: List[Dict[str, object]],
               folder: str, close_tick: Optional[str], pattern: Optional["re.Pattern[str]"],
               invalid: bool) -> List[Dict[str, object]]:
    """The lines that the log does not have yet: for each unsettled finished run its stage line
    and command lines, or the lines of its worker tree, and the coordinator line of
    `close_tick`. Opens no transcript when there is neither. The sessions of all ticks in use
    are found in one pass.

    Validates:  none — internal, inputs validated by sync and main
    Fails with: never fails
    Invariants: read-only; at most one coordinator line per session and tick
    """
    runs = _ordered_runs(events)
    items = _state_items(os.path.join(root, STATE_DIR, STATE_FILE))
    ids: Dict[str, Optional[str]] = {}
    sessions: Dict[str, Optional[Session]] = {}
    workers: Dict[int, List[Call]] = {}
    last: Dict[str, float] = {}          # tick -> time of its last event
    for event in events:                 # sorted by time
        last[str(event["tick"])] = _time(event["ts"]) or 0.0

    def resolve(ticks: Set[str]) -> None:
        """Find the sessions of these ticks that are not known yet, in one pass.

        Validates:  none — internal
        Fails with: never fails
        Invariants: read-only apart from `ids`
        """
        missing = {tick: last.get(tick, _tick_time(tick) or 0.0)
                   for tick in ticks if tick not in ids}
        if missing:
            found = find_sessions(folder, missing)
            ids.update((tick, found.get(tick)) for tick in missing)

    def session_of(tick: str) -> Optional[Session]:
        """The session of a tick, loaded once; None when none is found.

        Validates:  none — internal
        Fails with: never fails
        Invariants: read-only apart from the two caches
        """
        resolve({tick})
        identity = ids[tick]
        if identity is None:
            return None
        if identity not in sessions:
            sessions[identity] = load_session(folder, identity)
        return sessions[identity]

    def worker_of(index: int) -> List[Call]:
        """The worker calls of a run, looked up once.

        Validates:  none — internal
        Fails with: never fails
        Invariants: read-only apart from the caches
        """
        if index not in workers:
            run = runs[index]
            # no session lookup for a run that no worker can deliver: a blocked run has no window
            session = (None if run.stage not in _WORKER_STAGES or _windowless(run)
                       else session_of(run.tick))
            workers[index] = [] if session is None else worker_calls(run, session)
        return workers[index]

    def tied(index: int, worker: bool) -> bool:
        """Whether the latest delivery Result block of the item's report can be this run's: the
        run was not replaced, and no later delivery stage of the item could have written it. A
        worker's own stages may have later events of the coordinator, so only a fix pass counts.

        Validates:  none — internal
        Fails with: never fails
        Invariants: pure
        """
        stages = ("fix-pass",) if worker else _DELIVERY_STAGES
        return (runs[index].closed_by not in ("relaunch", "infra-retry")
                and not any(other.item == runs[index].item and other.stage in stages
                            for other in runs[index + 1:]))

    def owned(session: Session, index: int) -> Session:
        """The session narrowed to the run, with runs that a worker delivers left out.

        Validates:  none — internal
        Fails with: never fails
        Invariants: read-only apart from the caches
        """
        kept = [i for i, other in enumerate(runs)
                if i == index or not (_overlaps(other, runs[index]) and worker_of(i))]
        return _owned(session, [runs[i] for i in kept], kept.index(index))

    def superseded(index: int) -> bool:
        """Whether a later run of the item has a finished worker tree, so that an unfinished tree
        of this run is dead.

        Validates:  none — internal
        Fails with: never fails
        Invariants: read-only apart from the caches
        """
        for later in range(index + 1, len(runs)):
            if runs[later].item != runs[index].item or not worker_of(later):
                continue
            session = session_of(runs[later].tick)
            assert session is not None  # it has worker calls
            if tree_finished(session, worker_of(later)[-1]):
                return True
        return False

    def of_worker(index: int, session: Session, calls: List[Call]) -> List[Dict[str, object]]:
        """The stage lines of a run's worker trees, the command lines of their delivery segments
        and the gate command lines of a run that a gate event ended.

        Validates:  none — internal
        Fails with: never fails
        Invariants: read-only
        """
        run = runs[index]
        entry = items.get(run.item, {})
        method = _method(entry)
        branch = _text(entry.get("branch")) or _event_ref(events, run)
        commits = stage_commits(root, branch, run.item, method)
        found = worker_lines(run, calls, session, commits, method, superseded(index))
        if not found:
            return []
        report = _report(root, run.item, entry)
        for segment in _segments(run, calls, session, commits):
            if segment.stage not in ("implement", "deliver") or not tied(index, True):
                continue
            # the segment's calls are already chosen: a window without an end takes them all
            part = run._replace(stage=segment.stage, start=segment.start, end=math.inf)
            narrowed = session._replace(main=Thread(None, [], segment.calls, []), agents={},
                                        metas={})
            for line in _delivery_lines(part, narrowed, report):
                line["method"] = method
                found.append(line)
        if run.gate in _GATE_STAGES and run.end is not None:
            for line in _gate_lines(run, session, root, report, pattern, invalid):
                line["method"] = method
                found.append(line)
        return found

    def _mark_earlier(index: int, session: Session, marked: List[Dict[str, object]]) -> None:
        """Add `earlier run in another session` to `marked`, the lines of run `index`, when the
        run of the same stage that replaced it belongs to another session."""
        run = runs[index]
        if run.closed_by not in ("relaunch", "infra-retry"):
            return
        successor = next((other for other in runs[index + 1:]
                          if other.item == run.item and other.start == run.end), None)
        if successor is None or successor.stage != run.stage:
            return
        later = session_of(successor.tick)
        if later is None or later.id == session.id:
            return
        for line in marked:
            reasons = line["reasons"]
            assert isinstance(reasons, list)
            line["reasons"] = [reason for reason in REASONS
                               if reason in reasons or reason == "earlier run in another session"]

    # The running tick belongs to this session, however its commands wrote the tick id.
    current = _running_tick(os.path.join(root, STATE_DIR, STATE_FILE))
    running = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    if current is not None and SESSION_RE.fullmatch(running):
        ids[current] = running

    pending = [index for index, run in enumerate(runs)
               if run.closed_by and not _settled(run, existing, runs)]
    coordinated: Set[int] = set()        # the runs whose window can hold coordinator rows
    wanted: Set[str] = set()
    identity: Optional[str] = None       # of the closing session
    previous_end: Optional[float] = None
    since = start = None
    if close_tick is not None:
        since = _tick_time(close_tick)
        assert since is not None  # guaranteed by main
        own = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
        if SESSION_RE.fullmatch(own):
            ids[close_tick] = own
        else:
            resolve({close_tick} | {run.tick for run in runs if not _windowless(run)})
        closing = session_of(close_tick)
        identity = None if closing is None else closing.id
        mine = [line for line in existing if line["kind"] == "coordinator"]
        ends = [_time(line["end"]) for line in mine if line["session"] == identity]
        previous_end = max((end for end in ends if end is not None), default=None)
        if closing is not None:
            start = _coordinator_start(closing, since, previous_end)
        if start is not None:
            coordinated = {index for index, run in enumerate(runs)
                           if not _windowless(run) and (run.end is None or run.end > start)}
    for index in pending:
        wanted.add(runs[index].tick)
        run = runs[index]
        wanted.update(other.tick for other in runs if not _windowless(other) and (
            (other.stage in _WORKER_STAGES and _overlaps(other, run))  # for worker_of
            or (other.item == run.item and run.end is not None and other.start >= run.end
                and (other.start == run.end or other.stage in _WORKER_STAGES))))
    resolve(wanted | {runs[index].tick for index in coordinated})

    lines: List[Dict[str, object]] = []
    for index in pending:
        run = runs[index]
        session = session_of(run.tick)
        calls = worker_of(index)
        if session is not None and calls:
            found = of_worker(index, session, calls)
            _mark_earlier(index, session, [line for line in found
                                           if line["kind"] in ("stage", "worker")])
            lines.extend(found)
            continue
        entry = items.get(run.item, {})
        narrowed = None if session is None else owned(session, index)
        line = stage_line(run, narrowed, _method(entry))
        if session is not None:
            _mark_earlier(index, session, [line])
        lines.append(line)
        if session is not None and narrowed is not None:
            whole = run.stage == "gate-build"
            report = _report(root, run.item, entry)
            own_lines = command_lines(run, session if whole else narrowed, root, report,
                                      pattern, invalid, tied(index, False))
            if not whole and run.gate in _GATE_STAGES and run.end is not None:
                own_lines += _gate_lines(run, session, root, report, pattern, invalid)
            for found in own_lines:
                found["method"] = _method(entry)
                lines.append(found)

    if close_tick is not None:
        session = session_of(close_tick)
        if not any(line["kind"] == "coordinator" and line["session"] == identity
                   and line["tick"] == close_tick for line in existing):
            held = []
            for index in sorted(coordinated):
                other = session_of(runs[index].tick)
                if other is not None and other.id == identity and not worker_of(index):
                    held.append(runs[index])
            coordinator = coordinator_line(session, close_tick, held, previous_end)
            if coordinator is not None:
                lines.append(coordinator)

    known = {_key(line) for line in existing}
    added: List[Dict[str, object]] = []
    for line in lines:
        if _key(line) not in known:
            known.add(_key(line))
            added.append(line)
    return added


def _method(entry: Dict[str, object]) -> Optional[str]:
    """The method of a state entry: "SDD", "ODD" or None.

    Validates:  none — any entry
    Fails with: never fails
    Invariants: pure
    """
    method = entry.get("method")
    return str(method) if method in ("SDD", "ODD") else None


def sync(root: str, close_tick: Optional[str], transcripts: Optional[str], pattern: str) -> int:
    """Append the missing usage lines and `flaky` records, rewrite the summary and print
    `usage: <n> lines added`. `pattern` is the command cost pattern; an invalid one prints a
    `config:` line on stderr.

    Validates:  events.jsonl, usage.jsonl and usage-summary.md, when they exist -> regular files;
                root and close_tick are validated by main; pattern by compile_cost
    Fails with: Rejected (a file is not regular) | OSError (event log, usage or summary file)
    Invariants: at most one append write per log; writes only usage.jsonl, usage-summary.md and
                gate-causes.jsonl; the causes file never changes the exit status or stdout; no
                event log -> 0 lines, nothing written
    """
    folder = os.path.join(root, STATE_DIR)
    events_path, usage_path = os.path.join(folder, EVENTS_FILE), os.path.join(folder, USAGE_FILE)
    summary_path = os.path.join(folder, SUMMARY_FILE)
    for path in (events_path, usage_path, summary_path):
        _require_regular(path)
    cost, why = compile_cost(pattern)
    if why is not None:
        print(f"config: invalid usage.command_cost ({why})", file=sys.stderr)
    added: List[Dict[str, object]] = []
    if os.path.exists(events_path):
        existing = _existing_lines(usage_path)
        events = read_events(events_path)
        added = _new_lines(root, events, existing, transcripts or _transcript_folder(root),
                           close_tick, cost, why is not None)
        append_lines(usage_path, added)
        record_flaky(root, os.path.join(folder, CAUSES_FILE), events)
        units = _read_gate_units(folder)
        if existing or added or units:
            _write_summary(summary_path, render_summary(existing + added, units), bool(added))
    print(f"usage: {len(added)} lines added")
    return EXIT_OK


def summary(usage: str) -> int:
    """Print the summary of a usage file, with the gate figures of the causes file and the event
    log in its folder.

    Validates:  usage -> a regular file (lstat)
    Fails with: Rejected (not regular) | OSError (missing or unreadable); a causes file that
                cannot be read counts as absent
    Invariants: stdout is exactly render_summary(); writes no file
    """
    if not stat.S_ISREG(os.lstat(usage).st_mode):
        raise Rejected(f"{os.path.basename(usage)} is not a regular file")
    sys.stdout.write(render_summary(_existing_lines(usage),
                                    _read_gate_units(os.path.dirname(usage))))
    return EXIT_OK


# ---------------------------------------------------------------- gate causes


def _valid_entry(entry: str) -> bool:
    """Whether a text is a relative path: not empty, no backslash, and no empty, "." or ".."
    segment, one trailing "/" allowed. As valid_entry of agentic_affected_cases.py.

    Validates:  none — internal, any text
    Fails with: never fails
    Invariants: pure
    """
    if not entry or "\\" in entry:
        return False
    segments = (entry[:-1] if entry.endswith("/") else entry).split("/")
    return all(segment not in ("", ".", "..") for segment in segments)


def _units(events: List[Dict[str, object]]) -> Dict[str, List[List[Dict[str, object]]]]:
    """The units of each item: its events up to and including a `pr-merge`; the next event
    starts the next unit.

    Validates:  none — internal, `events` come from read_events
    Fails with: never fails
    Invariants: pure; no unit is empty
    """
    units: Dict[str, List[List[Dict[str, object]]]] = {}
    for event in events:
        own = units.setdefault(str(event["item"]), [])
        if not own or own[-1][-1]["type"] == "pr-merge":
            own.append([])
        own[-1].append(event)
    return units


def _record(**values: object) -> Dict[str, object]:
    """One record: every key of CAUSE_KEYS in order, null unless given, `cases` empty.

    Validates:  none — internal, keys and values are built by the callers
    Fails with: never fails
    Invariants: exactly the keys of CAUSE_KEYS
    """
    record: Dict[str, object] = dict.fromkeys(CAUSE_KEYS)
    record["cases"] = []
    record.update(values)
    record["v"] = 1
    return record


def _valid_record(record: Dict[str, object]) -> bool:
    """Whether every value of a record with the keys of CAUSE_KEYS is within its rule.

    Validates:  none — internal, the keys are checked by read_records; any values
    Fails with: never fails
    Invariants: pure; types are tested before any set or dict lookup
    """
    kind, cases = record["kind"], record["cases"]
    if not (type(record["v"]) is int and record["v"] == 1 and isinstance(kind, str)
            and kind in CAUSE_KINDS and _is_stamp(record["ts"]) and isinstance(cases, list)
            and all(isinstance(case, str) and ITEM_RE.fullmatch(case) for case in cases)):
        return False
    if kind == "start":
        return not cases and all(record[key] is None for key in CAUSE_KEYS
                                 if key not in ("v", "kind", "ts", "cases"))

    def commit(value: object) -> bool:
        """Whether a value is a full commit id.

        Validates:  none — any value
        Fails with: never fails
        Invariants: pure
        """
        return isinstance(value, str) and bool(SHA_RE.fullmatch(value))

    item, reason, check = record["item"], record["reason"], record["check"]
    cause, sha, folder = record["class"], record["sha"], record["cases_dir"]
    if not (isinstance(item, str) and ITEM_RE.fullmatch(item) and _is_stamp(record["event_ts"])
            and isinstance(reason, str) and reason in CAUSE_REASONS
            and (sha is None or commit(sha))
            and (folder is None or (isinstance(folder, str) and not folder.endswith("/")
                                    and _valid_entry(folder)))
            and (not cases or folder is not None)):
        return False
    if kind == "flaky":
        return (reason in _FLAKY_REASONS and check is None and cause == "flaky"
                and commit(sha) and commit(record["passed_sha"]))
    if record["passed_sha"] is not None:
        return False
    if reason == "qga":
        if check is None:
            return cause == "unclassified"
        if type(check) is not int or check not in _CHECK_TAGS:
            return False
        tags, default = _CHECK_TAGS[check]
        return isinstance(cause, str) and (cause in tags or cause == default)
    return check is None and cause == _REASON_RULES[reason][0]


def read_records(path: str) -> List[Dict[str, object]]:
    """The valid records of the causes file, in file order.

    Validates:  a line -> an object with exactly CAUSE_KEYS and every value within its rule; any
                other line is skipped
    Fails with: OSError
    Invariants: read-only; a missing file is an empty list
    """
    records = (_json_object(line) for line in _lines(path))
    return [record for record in records
            if record is not None and set(record) == set(CAUSE_KEYS) and _valid_record(record)]


def _qga_cause(rows: str) -> Tuple[Optional[int], str]:
    """The check number and class of the first FAIL row of the lowest check number;
    (None, "unclassified") without a FAIL row. A row is a line that starts with "|", split at
    each "|" without a backslash before it, with at least 4 cells: check, name, result, evidence.
    The class is the `[<class>]` tag at the start of the evidence, when the check allows it.

    Validates:  none — internal, any text
    Fails with: never fails
    Invariants: pure; keeps no text of `rows`
    """
    best: Optional[Tuple[int, str]] = None
    for line in rows.split("\n"):
        line = line.rstrip()
        if not line.startswith("|"):
            continue
        cells = _CELL_SPLIT_RE.split(line)[1:]
        if cells and not cells[-1]:  # the closing "|"
            cells.pop()
        if len(cells) < 4:
            continue
        number, result = cells[0].strip(" \t*`"), cells[2].strip(" \t*`")
        if number not in ("1", "2", "3", "4") or result != "FAIL":
            continue
        check = int(number)
        if best is None or check < best[0]:
            tags, default = _CHECK_TAGS[check]
            tag = _TAG_RE.match(cells[3].lstrip())
            best = check, tag.group(1) if tag and tag.group(1) in tags else default
    return (None, "unclassified") if best is None else best


def _branch_commit(root: str, item: str, deadline: Optional[float] = None) -> Optional[str]:
    """The commit of the item's branch of state.json, or None without a branch or a commit.
    Never the commit of HEAD.

    Validates:  none — internal, item -> ITEM_RE (checked by main)
    Fails with: never fails
    Invariants: read-only
    """
    entry = _state_items(os.path.join(root, STATE_DIR, STATE_FILE)).get(item, {})
    branch = _text(entry.get("branch"))
    if not branch:
        return None
    found = _git(root, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}^{{commit}}",
                 deadline=deadline)
    sha = "" if found is None else found.decode("utf-8", errors="replace").strip()
    return sha if SHA_RE.fullmatch(sha) else None


def _attempt(unit: List[Dict[str, object]], event: Dict[str, object],
             records: List[Dict[str, object]]) -> int:
    """The position of `event` among the `gate-fail` events of its unit that are not recorded
    as `infra`.

    Validates:  none — internal, `event` is one of `unit`
    Fails with: never fails
    Invariants: pure
    """
    infra = {(record["item"], record["event_ts"]) for record in records
             if record["kind"] == "failure" and record["reason"] == "infra"}
    earlier = unit[:next(i for i, other in enumerate(unit) if other is event) + 1]
    return sum(1 for other in earlier
               if other["type"] == "gate-fail" and (other["item"], other["ts"]) not in infra)


def classify(root: str, failure: Failure, rows: str) -> int:
    """Append the record of the newest unrecorded `gate-fail` event of the item that the reason
    allows, and print `gate cause: <class> (attempt <n>)` or `gate cause: infra`. When the newest
    allowed event already has a record with this reason, print its line and write nothing. A new
    causes file without a `start` record gets one, at the time of the event.

    Validates:  event log and causes file, when they exist -> regular files; root and `failure`
                are validated by main
    Fails with: Rejected (no event log | no unrecorded gate-fail event | not a regular file) |
                OSError
    Invariants: writes only the causes file, with one append; persists no text of `rows`
    """
    folder = os.path.join(root, STATE_DIR)
    events_path, causes_path = os.path.join(folder, EVENTS_FILE), os.path.join(folder, CAUSES_FILE)
    _require_regular(events_path)
    _require_regular(causes_path)
    if not os.path.exists(events_path):
        raise Rejected("no event log")
    events, records = read_events(events_path), read_records(causes_path)
    recorded = {(record["item"], record["event_ts"]): record for record in records
                if record["kind"] == "failure"}
    allowed = _REASON_RULES[failure.reason][1]
    found = [event for event in events
             if event["item"] == failure.item and event["type"] == "gate-fail"
             and _text(event["from"]) in allowed]
    record = recorded.get((failure.item, found[-1]["ts"])) if found else None
    new: List[Dict[str, object]] = []
    if record is not None and record["reason"] == failure.reason:
        event = found[-1]
    else:
        event = next((each for each in reversed(found)
                      if (failure.item, each["ts"]) not in recorded), None)
        if event is None:
            raise Rejected("no unrecorded gate-fail event of the item for this reason")
        check, cause = ((None, _REASON_RULES[failure.reason][0]) if failure.reason != "qga"
                        else _qga_cause(rows))
        record = _record(**{
            "kind": "failure", "ts": _stamp(datetime.now(timezone.utc).timestamp()),
            "item": failure.item, "event_ts": event["ts"], "reason": failure.reason,
            "check": check, "class": cause, "sha": _branch_commit(root, failure.item),
            "cases_dir": failure.cases_dir, "cases": failure.cases})
        if not any(each["kind"] == "start" for each in records):
            new.append(_record(kind="start", ts=event["ts"]))
        new.append(record)
    unit = next(unit for unit in _units(events)[failure.item]
                if any(each is event for each in unit))
    attempt = _attempt(unit, event, records)
    append_lines(causes_path, new)
    print("gate cause: infra" if failure.reason == "infra"
          else f"gate cause: {record['class']} (attempt {attempt})")
    return EXIT_OK


def _commit_files(root: str, commit: str, deadline: float) -> Optional[Dict[str, Tuple[str, str]]]:
    """Every file of a commit with its git mode and object id, or None when git cannot list it.

    Validates:  none — internal, `commit` matches SHA_RE
    Fails with: never fails
    Invariants: read-only
    """
    out = _git(root, "ls-tree", "-r", "-z", commit, deadline=deadline)
    if out is None:
        return None
    files: Dict[str, Tuple[str, str]] = {}
    for item in out.decode("utf-8", errors="surrogateescape").split("\0"):
        info, separator, path = item.partition("\t")          # "<mode> <type> <id>\t<path>"
        fields = info.split()
        if separator and len(fields) == 3:
            files[path] = fields[0], fields[2]
    return files


def _case_folders(tree: Dict[str, Tuple[str, str]], folder: str) -> Tuple[Set[str], Set[str]]:
    """The direct child folders of the cases folder, and those among them that are a case: they
    hold a prompt.md or a case.yaml.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    folders: Set[str] = set()
    cases: Set[str] = set()
    for path, (mode, _) in tree.items():
        if not path.startswith(folder + "/"):
            continue
        parts = path[len(folder) + 1:].split("/")
        if len(parts) > 1:
            folders.add(parts[0])
        if len(parts) == 2 and parts[1] in _CASE_FILES and mode not in _LINK_MODES:
            cases.add(parts[0])
    return folders, cases


def _parse_covers(data: bytes) -> Optional[List[str]]:
    """The entries of a covers.txt, or None when it is not UTF-8, has no entry or has an invalid
    one. As parse_covers of agentic_affected_cases.py.

    Validates:  none — internal, any bytes
    Fails with: never fails
    Invariants: pure
    """
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None
    entries = [line for line in text.splitlines() if line and not line.startswith("#")]
    return entries if entries and all(_valid_entry(entry) for entry in entries) else None


def _declarations(root: str, tree: Dict[str, Tuple[str, str]], folder: str,
                  deadline: float) -> Optional[Dict[str, List[str]]]:
    """The usable covers.txt of each case of a tree, read with one git call; None when git cannot
    read them. An entry that names no file of the tree, a folder without its final "/" included,
    makes the declaration unusable. As read_covers of agentic_affected_cases.py.

    Validates:  none — internal, `tree` comes from _commit_files
    Fails with: never fails
    Invariants: read-only; a case without a usable declaration has no key
    """
    paths = {name: f"{folder}/{name}/covers.txt" for name in _case_folders(tree, folder)[1]}
    names = sorted(name for name, path in paths.items()
                   if path in tree and tree[path][0] not in _LINK_MODES)
    if not names:
        return {}
    request = "".join(f"{tree[paths[name]][1]}\n" for name in names).encode("ascii")
    out = _git(root, "cat-file", "--batch", deadline=deadline, data=request)
    if out is None:
        return None
    folders = {path[:index + 1] for path in tree for index, char in enumerate(path) if char == "/"}
    found: Dict[str, List[str]] = {}
    start = 0
    for name in names:
        end = out.find(b"\n", start)                          # "<id> blob <size>"
        header = out[start:end].split()
        if end < 0 or len(header) != 3 or not header[2].isdigit():
            return None
        start = end + 1 + int(header[2])
        entries = _parse_covers(out[end + 1:start])
        start += 1
        if entries is not None and all(entry in tree or entry in folders for entry in entries):
            found[name] = entries
    return found


def _is_flaky(root: str, record: Dict[str, object], passed: str, deadline: float) -> bool:
    """Whether nothing that changed from the failed commit to the passing one can explain the
    failure: every changed path is under specs/ or odd/, or no failed case is touched and every
    other path is declared by a case or lies in a case's own folder. The path rules are those of
    agentic_affected_cases.py, without its configured no_case_paths and full_paths.

    Validates:  none — internal, `record` is a valid failure with a sha, `passed` is that commit
                or a descendant of it
    Fails with: never fails; any git failure, passed deadline or unusable declaration -> False
    Invariants: read-only
    """
    sha, folder, cases = str(record["sha"]), record["cases_dir"], record["cases"]
    assert isinstance(cases, list)  # guaranteed by _valid_record
    diff = _git(root, "diff", "--name-only", "--no-renames", "--ignore-submodules=none", "-z",
                sha, passed, "--", deadline=deadline)
    if diff is None:  # empty output is a success
        return False
    paths = [path for path in diff.decode("utf-8", errors="surrogateescape").split("\0") if path]
    if all(path.startswith(_ARTIFACT_PREFIXES) for path in paths):
        return True
    own = tuple(f"{folder}/{case}/" for case in cases)
    if not cases or any(path in _FULL_RUN_PATHS or path.startswith(own) for path in paths):
        return False
    before, after = _commit_files(root, sha, deadline), _commit_files(root, passed, deadline)
    if before is None or after is None:
        return False
    declared = _declarations(root, after, str(folder), deadline)
    if declared is None or any(case not in declared for case in cases):
        return False
    old_folders, old_cases = _case_folders(before, str(folder))
    # A folder counts as a case only when it was one at the failed commit or is new.
    owners = {name for name in _case_folders(after, str(folder))[1]
              if name in old_cases or name not in old_folders}
    for path in paths:
        covering = {name for name, entries in declared.items() if any(
            path.startswith(entry) if entry.endswith("/") else path == entry
            for entry in entries)}
        if not covering.isdisjoint(cases):
            return False
        owner = (path[len(str(folder)) + 1:].partition("/")[0]
                 if path.startswith(f"{folder}/") else "")
        if not (covering or owner in owners or path.startswith(_ARTIFACT_PREFIXES)):
            return False
    return True


def _passed_later(units: List[List[Dict[str, object]]],
                  record: Dict[str, object]) -> Optional[str]:
    """The `ts` of the newest `gate-pass` from `gate-build` after the failure's event, when that
    event is in one of `units`; else None.

    Validates:  none — internal, `units` are units of the record's item
    Fails with: never fails
    Invariants: pure
    """
    allowed = _REASON_RULES[str(record["reason"])][1]
    for unit in units:
        for position, event in enumerate(unit):
            if (event["type"] == "gate-fail" and event["ts"] == record["event_ts"]
                    and _text(event["from"]) in allowed):
                passes = [str(later["ts"]) for later in unit[position + 1:]
                          if later["type"] == "gate-pass" and later["from"] == "gate-build"]
                return passes[-1] if passes else None
    return None


def _descends(root: str, sha: str, commit: str, deadline: float) -> bool:
    """Whether `commit` is `sha` or a descendant of it.

    Validates:  none — internal, both match SHA_RE
    Fails with: never fails; a git failure -> False
    Invariants: read-only
    """
    return commit == sha or _git(root, "merge-base", "--is-ancestor", sha, commit,
                                 deadline=deadline) is not None


def _passing_commit(root: str, record: Dict[str, object], suite_head: Optional[str],
                    passed_at: str, deadline: float) -> Optional[str]:
    """The commit that the later build-gate pass stands for, the failed one or a descendant:
    `suite_head` when it is one, else the head of the item's branch, when it was committed
    strictly before that pass (without `since_last_pass`, `suite_head` records full runs only).
    None when neither is.

    Validates:  none — internal, `record` is a valid failure with a sha, `passed_at` is the `ts`
                of a `gate-pass` event
    Fails with: never fails; a git failure -> None
    Invariants: read-only
    """
    sha = str(record["sha"])
    if (suite_head is not None and SHA_RE.fullmatch(suite_head)
            and _descends(root, sha, suite_head, deadline)):
        return suite_head
    head = _branch_commit(root, str(record["item"]), deadline)
    if head is None or not _descends(root, sha, head, deadline):
        return None
    out = _git(root, "log", "-1", "--format=%ct", head, "--", deadline=deadline)
    committed = (out or b"").strip()
    passed = _time(passed_at)
    return head if committed.isdigit() and passed is not None and int(committed) < passed else None


def _flaky_records(root: str, events: List[Dict[str, object]],
                   records: List[Dict[str, object]]) -> List[Dict[str, object]]:
    """The `flaky` records that are due: one for each `test-failed` failure of the gate's test
    run with a sha and none yet, whose unit is the item's latest one and later passed the build
    gate, and that the passing commit shows as flaky. state.json holds the `suite_head` of the
    current unit only. A failure that is not judged within FLAKY_BUDGET_S stays `test-failed`.

    Validates:  none — internal, `events` come from read_events, `records` from read_records
    Fails with: never fails
    Invariants: read-only
    """
    deadline = datetime.now(timezone.utc).timestamp() + FLAKY_BUDGET_S
    items = _state_items(os.path.join(root, STATE_DIR, STATE_FILE))
    units = _units(events)
    judged = {(record["item"], record["event_ts"]) for record in records
              if record["kind"] == "flaky"}
    found: List[Dict[str, object]] = []
    for record in records:
        key = (record["item"], record["event_ts"])
        if (record["kind"] != "failure" or record["reason"] not in _FLAKY_REASONS
                or record["sha"] is None or key in judged):
            continue
        item = str(record["item"])
        passed_at = _passed_later(units.get(item, [])[-1:], record)
        if passed_at is None:
            continue
        suite_head = _text(items.get(item, {}).get("suite_head"))
        passed = _passing_commit(root, record, suite_head, passed_at, deadline)
        if passed is None or not _is_flaky(root, record, passed, deadline):
            continue
        judged.add(key)
        found.append(_record(**{
            "kind": "flaky", "ts": _stamp(datetime.now(timezone.utc).timestamp()), "item": item,
            "event_ts": record["event_ts"], "reason": record["reason"], "class": "flaky",
            "sha": record["sha"], "cases_dir": record["cases_dir"], "cases": record["cases"],
            "passed_sha": passed}))
    return found


def record_flaky(root: str, path: str, events: List[Dict[str, object]]) -> None:
    """Append the due `flaky` records to the causes file. A file without a `start` record,
    an absent one included, gets one of the current time.

    Validates:  path -> absent or a regular file; anything else ends the call
    Fails with: never fails; Rejected and OSError are swallowed, git failures leave the record as
                it is
    Invariants: only appends to the causes file, with one write; prints nothing
    """
    try:
        _require_regular(path)
        records = read_records(path)
        new: List[Dict[str, object]] = []
        if not any(record["kind"] == "start" for record in records):
            new.append(_record(kind="start",
                               ts=_stamp(datetime.now(timezone.utc).timestamp())))
        new += _flaky_records(root, events, records)
        append_lines(path, new)
    except (Rejected, OSError):  # the causes log is advisory: sync goes on without it
        return


def gate_units(events: List[Dict[str, object]],
               records: List[Dict[str, object]]) -> List[GateUnit]:
    """The counted units: those whose first `gate-pass` or `gate-fail` is not older than the first
    `start` record and that have a `gate-pass` from `gate-qga` or a `gate-fail` that is not
    recorded as `infra`. In the order of each item's first event.

    Validates:  none — internal, `events` come from read_events, `records` from read_records
    Fails with: never fails
    Invariants: pure; without a `start` record there is no unit
    """
    start = next((str(record["ts"]) for record in records if record["kind"] == "start"), None)
    if start is None:
        return []
    failures = {(record["item"], record["event_ts"]): record for record in records
                if record["kind"] == "failure"}
    flaky = {(record["item"], record["event_ts"]) for record in records
             if record["kind"] == "flaky"}
    found: List[GateUnit] = []
    for item, units in _units(events).items():
        for unit in units:
            gates = [event for event in unit if event["type"] in ("gate-pass", "gate-fail")]
            if not gates or str(gates[0]["ts"]) < start:  # stamps of one form sort as times
                continue
            failed, flaked, causes = 0, 0, []
            for event in gates:
                key = (item, event["ts"])
                record = failures.get(key)
                if event["type"] != "gate-fail" or (record and record["reason"] == "infra"):
                    continue
                failed += 1
                if key in flaky:
                    flaked += 1
                else:
                    causes.append(str(record["class"]) if record else "unclassified")
            if not failed and not any(event["type"] == "gate-pass" and event["from"] == "gate-qga"
                                      for event in gates):
                continue
            fix_passes = sum(1 for event in unit
                             if event["type"] == "stage-start" and event["to"] == "fix-pass")
            found.append(GateUnit(item, not failed and not fix_passes, fix_passes, causes,
                                  flaked))
    return found


def _read_gate_units(folder: str) -> Optional[List[GateUnit]]:
    """The counted units of the causes file and event log of a folder; None when the causes file
    is absent, not a regular file or unreadable. An event log like that has no units.

    Validates:  none — internal, any folder
    Fails with: never fails
    Invariants: read-only; follows no link
    """
    causes_path = os.path.join(folder, CAUSES_FILE)
    events_path = os.path.join(folder, EVENTS_FILE)
    try:
        _require_regular(causes_path)
        if not os.path.exists(causes_path):
            return None
        records = read_records(causes_path)
    except (Rejected, OSError):  # the summary is then that of the usage lines alone
        return None
    try:
        _require_regular(events_path)
        events = read_events(events_path)
    except (Rejected, OSError):  # no event log to count from: no units
        events = []
    return gate_units(events, records)


# ---------------------------------------------------------------- self-test

_ITEM = "demo-item"
_TICK = "20260101T000000Z-1"
_TICK_2 = "20260101T010000Z-2"
_BASE = 1_767_225_600          # 2026-01-01T00:00:00Z, the time of _TICK
_MARKER = "/marker/secret-path"


def _expect(got: object, expected: object) -> None:
    """Fail the running case when the values differ.

    Validates:  none — internal
    Fails with: AssertionError("expected <expected> / got <got>"), raised explicitly so that
                -O does not remove it
    Invariants: pure
    """
    if got != expected:
        raise AssertionError(f"expected {expected!r} / got {got!r}")


def _invoke(argv: List[str], stdin: str = "") -> Tuple[int, str, str]:
    """main() with its input given and its output captured; a usage error of argparse gives its
    exit status. Returns (exit, stdout, stderr).

    Validates:  none — internal
    Fails with: whatever main() raises, SystemExit excepted
    Invariants: restores stdin, stdout and stderr
    """
    out, err, real = io.StringIO(), io.StringIO(), sys.stdin
    sys.stdin = io.StringIO(stdin)
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = main(argv)
            except SystemExit as error:
                code = error.code if isinstance(error.code, int) else 1
    finally:
        sys.stdin = real
    return code, out.getvalue(), err.getvalue()


@contextlib.contextmanager
def _environment(**values: Optional[str]):
    """Set environment variables for a block; None removes one.

    Validates:  none — internal
    Fails with: never fails
    Invariants: restores the previous values
    """
    def apply(items: Dict[str, Optional[str]]) -> None:
        """Set or remove each variable.

        Validates:  none — internal
        Fails with: never fails
        Invariants: changes only os.environ
        """
        for name, value in items.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value

    before = {name: os.environ.get(name) for name in values}
    apply(values)
    try:
        yield
    finally:
        apply(before)


def _put(path: str, content: str, mtime: Optional[float] = None) -> None:
    """Write a fixture file with its parent folders; `mtime` is in seconds after _BASE.

    Validates:  none — internal
    Fails with: OSError
    Invariants: writes only the named file
    """
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as stream:
        stream.write(content)
    if mtime is not None:
        os.utime(path, (_BASE + mtime, _BASE + mtime))


def _at(seconds: float) -> str:
    """The time `seconds` after _BASE.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    return _stamp(_BASE + seconds)


def _use(name: str, call: str, text: str) -> Dict[str, object]:
    """A tool_use block.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    return {"type": "tool_use", "id": call, "name": name, "input": {_CALL_TEXT[name]: text}}


def _said(at: float, message: str, *blocks: Dict[str, object],
          tokens: Tuple[int, int, int, int] = (10, 2, 30, 4),
          model: str = "model-a") -> Dict[str, object]:
    """An assistant row.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    return {"type": "assistant", "timestamp": _at(at), "message": {
        "id": message, "model": model, "usage": dict(zip(_USAGE_FIELDS, tokens)),
        "content": list(blocks)}}


def _result(at: float, call: str, error: bool = False,
            background: Optional[str] = None) -> Dict[str, object]:
    """A tool result row.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    row: Dict[str, object] = {"type": "user", "timestamp": _at(at), "message": {"content": [
        {"type": "tool_result", "tool_use_id": call, "is_error": error}]}}
    if background is not None:
        row["toolUseResult"] = {"backgroundTaskId": background}
    return row


def _prompt(at: float, text: str, notification: bool = False) -> Dict[str, object]:
    """A text user row that opens a turn: a typed prompt, else a task notification.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    row: Dict[str, object] = {"type": "user", "timestamp": _at(at),
                              "message": {"content": text}}
    row["origin"] = {"kind": "task-notification" if notification else "human"}
    return row


def _typed(at: float, command: str = "claude-sdd-tools:agentic-backlog") -> Dict[str, object]:
    """A typed slash command.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    return _prompt(at, f"<command-message>{command}</command-message>\n"
                       f"<command-name>/{command}</command-name>")


def _unmarked(at: float, text: str, **marks: object) -> Dict[str, object]:
    """A text user row without an origin: a skill body, a local command, a compaction summary
    or a scheduled wakeup, as `marks` say.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    return {"type": "user", "timestamp": _at(at), "message": {"content": text}, **marks}


def _anchor(tick: str = _TICK, at: float = 1) -> Dict[str, object]:
    """The call of the event helper that makes a transcript the session of a tick.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    return _said(at, "anchor-" + tick,
                 _use("Bash", "anchor", f"python3 agentic_events.py append --tick {tick}"))


class _Fixture:
    """A repository root with its event log and a transcript folder, in a new folder of `tmp`.

    Validates:  none — internal
    Fails with: OSError
    Invariants: writes only inside its own folder
    """

    def __init__(self, tmp: str, transcripts: Optional[str] = None) -> None:
        self.root = os.path.realpath(tempfile.mkdtemp(dir=tmp))
        self.state = os.path.join(self.root, STATE_DIR)
        self.transcripts = transcripts or os.path.join(self.root, "transcripts")
        self.events: List[str] = []
        os.makedirs(self.state)
        os.makedirs(self.transcripts, exist_ok=True)

    def event(self, at: float, kind: str, to: Optional[str] = None, item: str = _ITEM,
              tick: str = _TICK, source: Optional[str] = None) -> None:
        """Append one event.

        Validates:  none — internal
        Fails with: OSError
        Invariants: rewrites the event log
        """
        self.events.append(json.dumps({
            "ts": _at(at), "item": item, "type": kind, "from": source, "to": to, "ref": None,
            "summary": "s", "tick": tick}))
        _put(os.path.join(self.state, EVENTS_FILE), "\n".join(self.events) + "\n")

    def run(self, stage: str, start: float, end: float, item: str = _ITEM,
            tick: str = _TICK, closer: str = "stage-end") -> None:
        """A finished stage run.

        Validates:  none — internal
        Fails with: OSError
        Invariants: rewrites the event log
        """
        self.event(start, "stage-start", stage, item, tick)
        self.event(end, closer, None, item, tick, stage)

    def thread(self, rows: List[Dict[str, object]], session: str = "session-a",
               agent: Optional[str] = None) -> None:
        """Write one transcript.

        Validates:  none — internal
        Fails with: OSError
        Invariants: replaces that file
        """
        name = (session + ".jsonl" if agent is None
                else os.path.join(session, "subagents", f"agent-{agent}.jsonl"))
        _put(os.path.join(self.transcripts, name),
             "".join(json.dumps(row) + "\n" for row in rows))

    def agent(self, agent: str, call: str, rows: List[Dict[str, object]],
              parent: Optional[str] = None, finished: bool = True) -> None:
        """Write one subagent transcript and its meta file.

        Validates:  none — internal
        Fails with: OSError
        Invariants: replaces those files
        """
        self.thread(rows, agent=agent)
        _put(os.path.join(self.transcripts, "session-a", "subagents", f"agent-{agent}.meta.json"),
             json.dumps({"toolUseId": call, "parentAgentId": parent, "finished": finished}))

    def sync(self, close: Optional[str] = None, pattern: str = "") -> Tuple[int, str, str]:
        """Run `sync`.

        Validates:  none — internal
        Fails with: as _invoke
        Invariants: passes --transcripts
        """
        argv = ["sync", "--root", self.root, "--transcripts", self.transcripts]
        return _invoke(argv + (["--close-tick", close] if close else []), pattern)

    def lines(self) -> List[Dict[str, object]]:
        """The lines of the usage log.

        Validates:  none — internal
        Fails with: OSError
        Invariants: read-only
        """
        return _existing_lines(os.path.join(self.state, USAGE_FILE))

    def synced(self, close: Optional[str] = None,
               pattern: str = "") -> List[Dict[str, object]]:
        """Run `sync`, require success and return the lines.

        Validates:  none — internal
        Fails with: AssertionError, OSError
        Invariants: as sync
        """
        code, out, _ = self.sync(close, pattern)
        _expect((code, out.endswith("lines added\n")), (EXIT_OK, True))
        lines = self.lines()
        for line in lines:  # spec 3.2: the keys in this order, every value within its rule
            _expect((list(line), _valid(line)), (list(LINE_KEYS), True))
        return lines


def _of(lines: List[Dict[str, object]], kind: str) -> List[Dict[str, object]]:
    """The lines of one kind.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    return [line for line in lines if line["kind"] == kind]


def _input(line: Dict[str, object]) -> Optional[int]:
    """The input tokens of a line, over all models.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    models = line["models"]
    return None if not isinstance(models, dict) else sum(t["input"] for t in models.values())


def _one(number: int) -> Tuple[int, int, int, int]:
    """Tokens that make a row visible in a sum of inputs.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    return (number, 0, 0, 0)


def _case_totals_once_per_message(tmp: str) -> None:
    """A message written as two rows counts once; synthetic rows count nothing.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    box.run("implement", 10, 100)
    box.thread([_anchor(), _said(20, "m1"), _said(21, "m1", _use("Bash", "c1", "true")),
                _said(30, "m2", tokens=(1, 1, 1, 1)), _said(31, "m3", model="<synthetic>"),
                _said(200, "m4")])
    line, = box.synced()
    _expect(line["models"], {"model-a": {"input": 11, "output": 3, "cache_read": 31,
                                         "cache_write": 5}})
    _expect((line["agents"], line["duration_s"], line["attempt"], line["reasons"]),
            (0, 90, 1, ["not reported per message"]))


def _case_totals_depth_3(tmp: str) -> None:
    """Sub-agents to depth 3 count in the run of their Agent call.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    box.run("implement", 10, 100)
    box.thread([_anchor(), _said(20, "m1", _use("Agent", "t1", "work"), tokens=_one(1))])
    box.agent("a1", "t1", [_said(21, "s1", _use("Agent", "t2", "deeper"), tokens=_one(10))])
    box.agent("a2", "t2", [_said(22, "s2", tokens=_one(100))], parent="a1")
    box.agent("a3", "t3", [_said(150, "s3", tokens=_one(1000))], parent="a2")
    box.agent("zz", "other", [_said(23, "s4", tokens=_one(10000))])
    line, = box.synced()
    _expect((_input(line), line["agents"]), (1111, 3))


def _case_totals_compaction(tmp: str) -> None:
    """A compaction call counts once per request, with the model of its thread.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    box.run("implement", 10, 100)
    box.thread([_anchor(), _said(20, "m1", tokens=_one(1))])
    row = {"timestamp": _at(30), "agentId": None, "attachment": {
        "type": "model_call", "source": "compact",
        "came": {"requestId": "r1", "usage": dict(zip(_USAGE_FIELDS, _one(500)))}}}
    _put(os.path.join(box.transcripts, "session-a", "subagents", "model-calls",
                      "calls.jsonl.record"), (json.dumps(row) + "\n") * 2)
    line, = box.synced()
    _expect((_input(line), sorted(line["models"])), (501, ["model-a"]))


def _case_compaction_by_agent(tmp: str) -> None:
    """A compaction row that names a subagent goes to that subagent's run, not by its time.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    box.run("implement", 10, 100)
    box.thread([_anchor(), _said(20, "m1", _use("Agent", "t1", {"prompt": "do it"}), tokens=_one(1))])
    box.agent("a1", "t1", [_said(30, "s1", tokens=_one(2))])
    row = {"timestamp": _at(5000), "agentId": "a1", "attachment": {
        "type": "model_call", "source": "compact",
        "came": {"requestId": "r1", "usage": dict(zip(_USAGE_FIELDS, _one(500)))}}}
    _put(os.path.join(box.transcripts, "session-a", "subagents", "model-calls",
                      "calls.jsonl.record"), json.dumps(row) + "\n")
    line, = box.synced()
    _expect(_input(line), 503)


def _case_session_earliest_wins(tmp: str) -> None:
    """When two sessions ran the event helper for one tick, the earliest call names it.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    for first, second in (("session-a", "session-b"), ("session-b", "session-a")):
        box = _Fixture(tmp)
        box.thread([_anchor(at=1)], session=first)
        box.thread([_anchor(at=50)], session=second)
        _expect(find_sessions(box.transcripts, {_TICK: _BASE + 100}), {_TICK: first})


def _delivery_worker(tmp: str, event: str, fix_pass: bool) -> List[Tuple[object, ...]]:
    """(stage, name, runs, reasons) of the command lines of a worker's tree, split at the stage
    commits, with a delivery Result block in the item's report.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`; one git repository
    """
    box = _Fixture(tmp)
    done = subprocess.run(["git", "-C", box.root, "init", "-q"], stdin=subprocess.DEVNULL,
                          capture_output=True, timeout=GIT_TIMEOUT_S, check=False)
    _expect(done.returncode, 0)
    _commit(box.root, "agent/demo", 40, f"docs({_ITEM}): spec and plan")
    _commit(box.root, "agent/demo", 80, f"feat({_ITEM}): title")
    _put(os.path.join(box.state, STATE_FILE), json.dumps({"items": {
        _ITEM: {"method": "SDD", "branch": "agent/demo"}}}))
    _put(os.path.join(box.state, "reports", _ITEM + ".md"),
         "## Agentic Implement Result\n- **Tests:** 1 created, all passing: yes — scoped "
         "command: `pytest demo` — 1 passed, 0 failed — lint: `ruff check` — exit 0\n")
    box.event(10, "stage-start", "spec")
    box.event(100, event, "implement" if event == "relaunch" else None,
              source=None if event == "relaunch" else "spec")
    if fix_pass:
        box.run("fix-pass", 200, 300)
    box.thread([_anchor(), _said(12, "m1", _use("Agent", "t1", _handoff(box, _ITEM)))])
    box.agent("a1", "t1", [_said(20, "s1"), _said(60, "s2", _use("Bash", "c1", "pytest demo"),
                                                  _use("Bash", "c2", "ruff check")),
                           _result(65, "c1"), _result(70, "c2")])
    return [(line["stage"], line["name"], line["runs"]) for line in _of(box.synced(), "command")]


def _case_worker_delivery_lines(tmp: str) -> None:
    """A worker's `implement` segment has the delivery command lines, unless a later fix pass or
    a relaunch took the Result block from it.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    _expect(_delivery_worker(tmp, "stage-end", False),
            [("implement", "scoped", 1), ("implement", "scoped-lint", 1)])
    _expect(_delivery_worker(tmp, "stage-end", True), [])
    _expect(_delivery_worker(tmp, "relaunch", False), [])


def _case_infra_retry(tmp: str) -> None:
    """An `infra-retry` ends the open run and opens the next one.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    box.event(10, "stage-start", "implement")
    box.event(100, "infra-retry", "implement")
    box.event(200, "stage-end", source="implement")
    box.thread([_anchor(), _said(20, "m1", tokens=_one(1)), _said(150, "m2", tokens=_one(2))])
    _expect([(line["start"], line["end"], _input(line)) for line in box.synced()],
            [(_at(10), _at(100), 1), (_at(100), _at(200), 2)])


def _case_open_run_dropped(tmp: str) -> None:
    """A merge, or a status that ends the item, drops the open run: it gives no line.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    for kind, status in (("pr-merge", "done"), ("transition", "done"), ("transition", "split"),
                         ("transition", "needs-input"), ("pr-merge", "triaged")):
        box = _Fixture(tmp)
        box.event(10, "stage-start", "implement")
        box.event(20, kind, status)
        box.run("spec", 30, 40)
        box.thread([_anchor(), _said(15, "m1"), _said(35, "m2")])
        _expect([line["stage"] for line in box.synced()], ["spec"])


def _case_input_handling(tmp: str) -> None:
    """A branch that starts with `-` is not read, the event's `ref` names a missing branch, a
    malformed session id is ignored, and an unterminated log keeps both lines.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`; one git repository
    """
    box = _Fixture(tmp)
    done = subprocess.run(["git", "-C", box.root, "init", "-q"], stdin=subprocess.DEVNULL,
                          capture_output=True, timeout=GIT_TIMEOUT_S, check=False)
    _expect(done.returncode, 0)
    _commit(box.root, "agent/demo", 40, f"docs({_ITEM}): spec and plan")
    _expect(stage_commits(box.root, "--all", _ITEM, "SDD"), [])
    _put(os.path.join(box.state, STATE_FILE), json.dumps({"tick": _TICK, "items": {}}))
    box.event(10, "stage-start", "spec")
    box.event(100, "stage-end", source="spec")
    event = json.loads(box.events[0])
    event["ref"] = "agent/demo"
    box.events[0] = json.dumps(event)
    _put(os.path.join(box.state, EVENTS_FILE), "\n".join(box.events) + "\n")
    box.thread([_anchor(), _said(12, "m1", _use("Agent", "t1", _handoff(box, _ITEM)))])
    box.agent("a1", "t1", [_said(20, "s1")])
    with _environment(CLAUDE_CODE_SESSION_ID="not/a session"):
        first = box.synced()
    _expect([(line["kind"], line["stage"], line["session"]) for line in first],
            [("stage", "spec", "session-a")])
    usage = os.path.join(box.state, USAGE_FILE)
    with open(usage, "rb") as handle:
        kept = handle.read().rstrip(b"\n")
    with open(usage, "wb") as handle:
        handle.write(kept)
    box.run("implement", 200, 300)
    _expect([line["stage"] for line in box.synced()], ["spec", "implement"])


def _commit(repo: str, branch: str, at: float, subject: str) -> None:
    """An empty commit on a branch with a fixed committer date.

    Validates:  none — internal
    Fails with: AssertionError (git failed), OSError
    Invariants: writes only inside `repo`; reads no user or system git config
    """
    who = {"GIT_AUTHOR_NAME": "Self Test", "GIT_AUTHOR_EMAIL": "self-test@example.invalid",
           "GIT_COMMITTER_NAME": "Self Test",
           "GIT_COMMITTER_EMAIL": "self-test@example.invalid",
           "GIT_AUTHOR_DATE": f"@{int(_BASE + at)} +0000",
           "GIT_COMMITTER_DATE": f"@{int(_BASE + at)} +0000"}
    with _environment(**who):
        for command in (["checkout", "-q", "-B", branch],
                        ["-c", "commit.gpgsign=false", "commit", "-q", "--allow-empty",
                         "-m", subject]):
            done = subprocess.run(["git", "-C", repo, *command], stdin=subprocess.DEVNULL,
                                  capture_output=True, timeout=GIT_TIMEOUT_S, check=False)
            _expect((command[0], done.returncode), (command[0], 0))


def _handoff(box: _Fixture, item: str) -> str:
    """The prompt of a worker.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    return f"Deliver it. Hand-off: {box.state}/workers/{item}.md"


def _case_workers_kept_apart(tmp: str) -> None:
    """Two workers launched in one message give separate lines, split at the stage commits.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`; one git repository
    """
    box = _Fixture(tmp)
    done = subprocess.run(["git", "-C", box.root, "init", "-q"], stdin=subprocess.DEVNULL,
                          capture_output=True, timeout=GIT_TIMEOUT_S, check=False)
    _expect(done.returncode, 0)
    _commit(box.root, "agent/demo-a", 40, "docs(demo-a): spec and plan")
    _commit(box.root, "agent/demo-a", 80, "feat(demo-a): title")
    _commit(box.root, "agent/demo-b", 50, "docs(demo-b): outcome map")
    _commit(box.root, "agent/demo-b", 90, "wip(demo-b): title")
    _put(os.path.join(box.state, STATE_FILE), json.dumps({"items": {
        "demo-a": {"method": "SDD", "branch": "agent/demo-a"},
        "demo-b": {"method": "ODD", "branch": "agent/demo-b"}}}))
    box.event(10, "stage-start", "spec", "demo-a")
    box.event(11, "stage-start", "map", "demo-b")
    for item, stages in (("demo-a", ("spec", "implement")), ("demo-b", ("map", "deliver"))):
        for _ in stages:
            box.event(100, "stage-end", None, item)
    box.thread([_anchor(), _said(12, "m1", _use("Agent", "ta", _handoff(box, "demo-a")),
                                 _use("Agent", "tb", _handoff(box, "demo-b")))])
    box.agent("a1", "ta", [_said(20, "a-1", tokens=_one(1)), _said(60, "a-2", tokens=_one(2))])
    box.agent("a2", "tc", [_said(70, "a-3", tokens=_one(4))], parent="a1")
    box.agent("b1", "tb", [_said(30, "b-1", tokens=_one(100)),
                           _said(95, "b-2", tokens=_one(200))])
    got = [(line["item"], line["stage"], _input(line), line["agents"], line["start"],
            line["end"], line["method"]) for line in box.synced()]
    _expect(got, [
        ("demo-a", "spec", 1, 1, _at(12), _at(40), "SDD"),
        ("demo-a", "implement", 6, 1, _at(40), _at(80), "SDD"),
        ("demo-b", "map", 100, 1, _at(12), _at(50), "ODD"),
        ("demo-b", "deliver", 200, 0, _at(50), _at(95), "ODD")])
    _expect(box.sync()[1], "usage: 0 lines added\n")


def _case_worker_not_split(tmp: str) -> None:
    """Without a readable stage commit a worker tree is one `worker` line.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    box.run("implement", 10, 100)
    box.thread([_anchor(), _said(12, "m1", _use("Agent", "t1", _handoff(box, _ITEM)))])
    box.agent("a1", "t1", [_said(20, "s1", tokens=_one(7)), _said(50, "s2", tokens=_one(1))])
    line, = box.synced()
    _expect((line["kind"], line["stage"], _input(line), line["agents"], line["duration_s"],
             line["reasons"]),
            ("worker", None, 8, 1, 38, ["not reported per message", "stage not split"]))


def _case_worker_unfinished(tmp: str) -> None:
    """A tree whose root has not finished gives no line until it has.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    box.run("implement", 10, 100)
    box.thread([_anchor(), _said(12, "m1", _use("Agent", "t1", _handoff(box, _ITEM)))])
    box.agent("a1", "t1", [_said(20, "s1")], finished=False)
    _expect(box.synced(), [])
    box.agent("a1", "t1", [_said(20, "s1")])
    _expect([line["kind"] for line in box.synced()], ["worker"])


def _case_fix_pass_attempt(tmp: str) -> None:
    """`attempt` counts the earlier fix passes since the last merge.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    for position, stage in enumerate(("implement", "fix-pass", "gate-build", "fix-pass",
                                      "gate-build")):
        box.run(stage, 10 + 10 * position, 15 + 10 * position)
    box.event(70, "pr-merge", "done")
    box.run("implement", 80, 90)
    box.thread([_anchor()])
    _expect([(line["stage"], line["attempt"]) for line in box.synced()], [
        ("implement", 1), ("fix-pass", 1), ("gate-build", 2), ("fix-pass", 2),
        ("gate-build", 3), ("implement", 1)])


def _case_overlapping_windows(tmp: str) -> None:
    """A row in two windows belongs to the run that started last; an open run takes its rows.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    box.event(10, "stage-start", "implement", "demo-a")
    box.event(20, "stage-start", "gate-build", "demo-b")
    box.event(40, "stage-end", None, "demo-b")
    box.event(45, "stage-start", "ci", "demo-c")
    box.event(60, "stage-end", None, "demo-a")
    box.thread([_anchor(), _said(15, "m1", tokens=_one(1)), _said(30, "m2", tokens=_one(10)),
                _said(40, "m3", tokens=_one(100)), _said(50, "m4", tokens=_one(1000))])
    _expect([(line["item"], _input(line)) for line in box.synced()],
            [("demo-a", 101), ("demo-b", 10)])


def _loop_rows(at: float, message: str, tokens: int = 1) -> List[Dict[str, object]]:
    """A loop invocation at `at` and one assistant row 4 seconds later.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    return [_prompt(at, "/claude-sdd-tools:agentic-backlog"),
            _said(at + 4, message, tokens=_one(tokens))]


def _coordinator(box: _Fixture, close: str = _TICK) -> Dict[str, object]:
    """The last coordinator line after a `sync` that closes a tick.

    Validates:  none — internal
    Fails with: AssertionError, OSError, ValueError (no line)
    Invariants: as sync
    """
    with _environment(CLAUDE_CODE_SESSION_ID="session-a"):
        return _of(box.synced(close), "coordinator")[-1]


def _case_coordinator_loop_turns(tmp: str) -> None:
    """Loop turns count outside the stage windows; a notification after one is a loop turn.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    box.run("implement", 10, 20)
    box.thread([_prompt(-5, "/agentic-backlog"), _said(1, "m1", tokens=_one(1)),
                _said(12, "m2", tokens=_one(10)), _said(30, "m3", tokens=_one(100)),
                _prompt(40, "done", notification=True), _said(45, "m4", tokens=_one(1000)),
                _prompt(50, "go on"), _said(55, "m5", _use("Skill", "k1", "agentic-backlog"),
                                            tokens=_one(10000))])
    line = _coordinator(box)
    _expect((_input(line), line["start"], line["end"], line["agents"]),
            (11101, _at(-5), _at(56), 0))
    _expect((line["duration_s"], line["session"], line["tick"]), (16, "session-a", _TICK))


def _case_coordinator_human_turn(tmp: str) -> None:
    """A turn of another prompt is not counted, also when the body of a typed slash command
    names the loop command; a typed loop command followed by its body counts.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    box.event(0, "transition", "triaged")
    box.thread([
        *_loop_rows(-5, "m1", 1),
        _prompt(10, "explain this"), _said(12, "m2", tokens=_one(10)),
        _typed(20, "claude-sdd-tools:workflow-status"),
        _unmarked(20, "Report the state of the /agentic-backlog loop.", isMeta=True),
        _said(22, "m3", tokens=_one(100)),
        _typed(30),
        _unmarked(30, "The body of the skill.", isMeta=True),
        _said(32, "m4", tokens=_one(1000))])
    _expect(_input(_coordinator(box)), 1001)


def _case_coordinator_next_tick(tmp: str) -> None:
    """The next line of a session starts where the previous one ended; a tick has one line.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    box.event(0, "transition", "triaged")
    box.thread(_loop_rows(-5, "m1", 1))
    first = _coordinator(box)
    box.thread(_loop_rows(-5, "m1", 1) + _loop_rows(3600, "m2", 10))
    second = _coordinator(box, _TICK_2)
    _expect((second["start"], _input(second)), (first["end"], 10))
    with _environment(CLAUDE_CODE_SESSION_ID="session-a"):
        _expect(box.sync(_TICK_2)[1], "usage: 0 lines added\n")


def _case_coordinator_open_stage(tmp: str) -> None:
    """Rows of an open stage are held; rows of an open worker run are the coordinator's.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    box.event(10, "stage-start", "implement", "demo-a")
    box.thread(_loop_rows(-5, "m1", 1) + [_said(20, "m2", tokens=_one(10))])
    _expect(_input(_coordinator(box)), 1)
    worker = _Fixture(tmp)
    worker.event(10, "stage-start", "implement", "demo-a")
    worker.thread(_loop_rows(-5, "m1", 1) + [
        _said(12, "m2", _use("Agent", "t1", _handoff(worker, "demo-a")), tokens=_one(10))])
    _expect(_input(_coordinator(worker)), 11)


def _case_no_event_log(tmp: str) -> None:
    """EC-1: nothing is written.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    _expect(box.sync(_TICK), (EXIT_OK, "usage: 0 lines added\n", ""))
    _expect(os.listdir(box.state), [])


def _case_stage_not_finished(tmp: str) -> None:
    """EC-2: a run of a blocked item has null data; an open run has no line.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    box.event(10, "stage-start", "implement", "demo-a")
    box.event(20, "block", "blocked", "demo-a")
    box.event(30, "stage-start", "spec", "demo-b")
    box.thread([_anchor(), _said(15, "m1")])
    line, = box.synced()
    _expect((line["item"], line["end"], line["duration_s"], line["models"], line["agents"],
             line["reasons"]), ("demo-a", None, None, None, None,
                                ["not reported per message", "stage not finished"]))


def _gate(name: str, call: str = "g1") -> Dict[str, object]:
    """The block of a gate command that redirects to its log.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    log = f"{STATE_DIR}/gate/{_ITEM}-{name}.log"
    return _use("Bash", call, f'bash -o pipefail -c "run" > {log} 2>&1')


def _log(box: _Fixture, name: str, content: str, mtime: float) -> None:
    """Write a gate log with its modification time.

    Validates:  none — internal
    Fails with: OSError
    Invariants: writes only inside the fixture
    """
    _put(os.path.join(box.state, "gate", f"{_ITEM}-{name}.log"), content, mtime)


def _gate_box(tmp: str, rows: List[Dict[str, object]], closer: str = "gate-pass") -> _Fixture:
    """A fixture with one gate-build run over seconds 10 to 100.

    Validates:  none — internal
    Fails with: OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    box.run("gate-build", 10, 100, closer=closer)
    box.thread([_anchor(), *rows])
    return box


_COST = r"· \$(?P<cost>[0-9]+\.[0-9]+)"


def _commands(box: _Fixture, pattern: str = _COST) -> List[Tuple[object, ...]]:
    """(name, cost, source, runs, duration, exit, reasons) of each command line after a sync.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: as sync
    """
    return [(line["name"], line["cost_usd"], line["cost_source"], line["runs"],
             line["duration_s"], line["exit"], line["reasons"])
            for line in _of(box.synced(pattern=pattern), "command")]


def _case_no_end_time(tmp: str) -> None:
    """EC-3: a background command without a notification whose log a later call overwrote.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    box.run("gate-build", 10, 100)
    box.thread([_anchor(), _said(20, "m1", _gate("test")), _result(21, "g1", False, "bg1"),
                _said(200, "m2", _gate("test", "g2")), _result(201, "g2")])
    _log(box, "test", "x · $1.00\n", 205)
    _expect(_commands(box), [("test", None, None, 1, None, None,
                              ["no end time", "log overwritten"])])


def _case_log_overwritten(tmp: str) -> None:
    """EC-4: a log written after the window, or twice in it, gives no cost.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _gate_box(tmp, [_said(20, "m1", _gate("test")), _result(30, "g1")])
    _log(box, "test", "x · $1.00\n", 500)
    _expect(_commands(box), [("test", None, None, 1, 10, 0, ["log overwritten"])])
    twice = _gate_box(tmp, [
        _said(20, "m1", _gate("test")), _result(30, "g1", True),
        _said(40, "m2", _gate("test", "g2")), _result(45, "g2")])
    _log(twice, "test", "x · $1.00\n", 45)
    _expect(_commands(twice), [("test", None, None, 2, 15, 0, ["log overwritten"])])


def _case_message_in_two_files(tmp: str) -> None:
    """EC-5: the same message id in the main and a subagent transcript counts once.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    box.run("implement", 10, 100)
    box.thread([_anchor(), _said(20, "m1", _use("Agent", "t1", "work"), tokens=_one(5))])
    box.agent("a1", "t1", [_said(25, "m1", tokens=_one(5)), _said(26, "s2", tokens=_one(1))])
    line, = box.synced()
    _expect(_input(line), 6)


def _case_second_sync(tmp: str) -> None:
    """EC-6: a second run adds nothing and changes no file. A zero-length run does not settle
    the next stage that starts in the same second.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    box.run("implement", 10, 100)
    box.thread([_anchor(), _said(20, "m1")])
    box.synced()
    usage, text = (os.path.join(box.state, name) for name in (USAGE_FILE, SUMMARY_FILE))
    before = [open(path, "rb").read() for path in (usage, text)]
    os.utime(text, (_BASE, _BASE))
    _expect(box.sync(), (EXIT_OK, "usage: 0 lines added\n", ""))
    _expect([open(path, "rb").read() for path in (usage, text)], before)
    _expect(os.stat(text).st_mtime, float(_BASE))
    short = _Fixture(tmp)
    short.run("push-pr", 10, 10)
    short.thread([_anchor()])
    short.synced()
    short.run("ci", 10, 50)
    _expect([line["stage"] for line in short.synced()], ["push-pr", "ci"])
    _expect(short.sync()[1], "usage: 0 lines added\n")
    # a worker's first line has the commit's stage, at the run's start: the run stays settled
    worker = _Fixture(tmp)
    done = subprocess.run(["git", "-C", worker.root, "init", "-q"], stdin=subprocess.DEVNULL,
                          capture_output=True, timeout=GIT_TIMEOUT_S, check=False)
    _expect(done.returncode, 0)
    _commit(worker.root, "agent/demo", 40, f"feat({_ITEM}): title")
    state = os.path.join(worker.state, STATE_FILE)
    _put(state, json.dumps({"items": {_ITEM: {"method": "SDD", "branch": "agent/demo"}}}))
    worker.run("spec", 10, 100)
    worker.thread([_anchor(), _said(10, "m1", _use("Agent", "t1", _handoff(worker, _ITEM)))])
    worker.agent("a1", "t1", [_said(20, "s1")])
    _expect([line["stage"] for line in worker.synced()], ["implement"])
    _put(state, "{}")  # the branch is forgotten: a recomputation would give a `worker` line
    _expect(worker.sync()[1], "usage: 0 lines added\n")


def _case_unknown_format(tmp: str) -> None:
    """EC-7: a session without a readable usage row.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    box.run("implement", 10, 100)
    anchor = _anchor()
    anchor["message"] = {"content": _anchor()["message"]["content"]}
    box.thread([anchor, {"type": "new-kind", "x": 1}, _prompt(20, "hello")])
    with _environment(CLAUDE_CODE_SESSION_ID="session-a"):
        lines = box.synced(_TICK_2)
    stage = _of(lines, "stage")[0]
    _expect((stage["models"], stage["agents"], stage["reasons"]),
            (None, None, ["not reported per message", "unknown transcript format"]))


def _case_no_transcript(tmp: str) -> None:
    """No session for the tick: null data, and a coordinator line at the tick's time.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    box.run("implement", 10, 100)
    lines = box.synced(_TICK)
    _expect([(line["kind"], line["session"], line["models"], line["reasons"])
             for line in lines],
            [(kind, None, None, ["not reported per message", "no transcript"])
             for kind in ("stage", "coordinator")])
    _expect((lines[1]["start"], lines[1]["end"]), (_at(0), None))


def _case_running_tick(tmp: str) -> None:
    """A stage of the running tick is counted when no command holds the tick id.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    _put(os.path.join(box.state, STATE_FILE), json.dumps({"tick": _TICK, "items": {}}))
    box.run("implement", 10, 100)
    box.thread([_prompt(5, "go on"), _said(20, "m1", tokens=_one(7))])
    with _environment(CLAUDE_CODE_SESSION_ID="session-a"):
        lines = box.synced()
    _expect([(line["session"], _input(line)) for line in lines], [("session-a", 7)])


def _case_earlier_session(tmp: str) -> None:
    """A stage relaunched in another session says that an earlier run was there.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    box.event(10, "stage-start", "implement")
    box.event(3700, "relaunch", "implement", tick=_TICK_2)
    box.event(3800, "stage-end", tick=_TICK_2)
    box.thread([_anchor(), _said(20, "m1", tokens=_one(1))])
    box.thread([_anchor(_TICK_2, 3650), _said(3750, "m2", tokens=_one(2))], session="session-b")
    _expect([(line["session"], _input(line), "earlier run in another session" in line["reasons"])
             for line in box.synced()],
            [("session-a", 1, True), ("session-b", 2, False)])


def _case_malformed_lines(tmp: str) -> None:
    """Broken lines of every input are skipped, without a traceback; so is a row with an absurd
    token count.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    junk = '[1]\n{"a": \nnot json\n' + "[" * 100_000 + "\n" + json.dumps({"ts": 1}) + "\n"
    box.events.append(junk.rstrip("\n"))
    box.run("implement", 10, 100)
    box.thread([_anchor(), _said(20, "m1", tokens=_one(3)),
                _said(21, "m2", tokens=(-1, 0, 0, 0)), _said(22, "m3", tokens=_one(10 ** 30)),
                {"type": "assistant", "timestamp": "x", "message": []}])
    with open(os.path.join(box.transcripts, "session-a.jsonl"), "a", encoding="utf-8") as out:
        out.write(junk)
    _put(os.path.join(box.state, STATE_FILE), "[")
    bad = _line(kind="stage", item=_ITEM, stage="ci", tick=_TICK, start=_at(500), reasons=[])
    broken = [dict(bad, models="x"), dict(bad, models={"m": {"input": "1"}}),
              dict(bad, item="x\n## y"), dict(bad, reasons=[["z"]]), dict(bad, kind=[1])]
    _put(os.path.join(box.state, USAGE_FILE),
         junk + "".join(json.dumps(line) + "\n" for line in broken))
    _expect(box.sync()[:2], (EXIT_OK, "usage: 1 lines added\n"))
    code, out, _ = _invoke(["summary", "--usage", os.path.join(box.state, USAGE_FILE)])
    _expect((code, out.count("## " + _ITEM), "| ci |" in out, "| implement | 0 | 3 |" in out),
            (EXIT_OK, 1, False, True))


def _cost_box(tmp: str, log: str) -> _Fixture:
    """A gate-build run with one test command and its log.

    Validates:  none — internal
    Fails with: OSError
    Invariants: writes only inside `tmp`
    """
    box = _gate_box(tmp, [_said(20, "m1", _gate("test")), _result(50, "g1")])
    _log(box, "test", log, 50)
    return box


def _case_cost_sum(tmp: str) -> None:
    """SC-4: every total is summed, with ANSI sequences removed and a line after the last one.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _cost_box(tmp, "case a · \x1b[1m$0.10\x1b[0m\r\ntotal · $0.20\nbye\n")
    _expect(_commands(box), [("test", 0.3, "command-log", 1, 30, 0, [])])


def _case_cost_no_match(tmp: str) -> None:
    """No match, no pattern and no log give null.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    expected = [("test", None, None, 1, 30, 0, ["not reported by the command"])]
    _expect(_commands(_cost_box(tmp, "no total\n")), expected)
    _expect(_commands(_cost_box(tmp, "x · $1.0\n"), ""), expected)
    missing = _gate_box(tmp, [_said(20, "m1", _gate("test")), _result(50, "g1")])
    _expect(_commands(missing), expected)


def _case_cost_invalid_pattern(tmp: str) -> None:
    """An invalid pattern warns on stderr without the pattern, and exits 0.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    for raw, why in (("(secret", "does not compile"), ("secret", "no group cost"),
                     ("a\nsecret", "contains a newline")):
        box = _cost_box(tmp, "x\n")
        _expect(box.sync(pattern=raw + "\n"),
                (EXIT_OK, "usage: 2 lines added\n",
                 f"config: invalid usage.command_cost ({why})\n"))
        _expect(_of(box.lines(), "command")[0]["reasons"], ["invalid cost pattern"])


def _case_cost_bad_value(tmp: str) -> None:
    """A matched cost that is not a non-negative decimal of at most 18 characters.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    for log in ("cost=-1\n", "cost=1e5\n", "cost=" + "9" * 19 + "\n", "cost=1\ncost=x\n"):
        _expect(_commands(_cost_box(tmp, log), r"^cost=(?P<cost>\S+)"),
                [("test", None, None, 1, 30, 0, ["invalid cost pattern"])])


def _reuse(tmp: str, report: str) -> List[Tuple[object, ...]]:
    """(name, cost, source, runs, sha) of the command lines of a passed gate with no test call.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _gate_box(tmp, [_said(20, "m1")])
    _put(os.path.join(box.state, "reports", _ITEM + ".md"), report)
    return [(line["name"], line["cost_usd"], line["cost_source"], line["runs"],
             line["reused_sha"]) for line in _of(box.synced(), "command")]


def _case_suite_reused(tmp: str) -> None:
    """A reused suite is a `test` line with cost 0.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    report = (f"Suite reused: {'a' * 40} (gate head x) - 1\n"
              f"- Suite reused: {'b' * 40} (gate head y) - 2\n")
    _expect(_reuse(tmp, report), [("test", 0, "reused", 0, "b" * 40)])


def _case_suite_reused_other_stage(tmp: str) -> None:
    """A run of another stage that a gate event ended has no reused `test` line.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    box.event(10, "stage-start", "implement")
    box.event(100, "gate-pass", source="gate-build")
    box.thread([_anchor(), _said(20, "m1")])
    _put(os.path.join(box.state, "reports", _ITEM + ".md"),
         "Suite reused: " + "a" * 40 + " (gate head abc) - same tree\n")
    _expect(_of(box.synced(), "command"), [])


def _case_suite_reused_stale_line(tmp: str) -> None:
    """A later `Suite not reused:` line, a bad head, or a failed gate gives no line.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    report = (f"Suite reused: {'a' * 40} (gate head x) - 1\n"
              "Suite not reused: no passing test run is recorded\n")
    _expect(_reuse(tmp, report), [])
    _expect(_reuse(tmp, "Suite reused: /marker (gate head x)\n"), [])
    failed = _gate_box(tmp, [_said(20, "m1")], closer="gate-fail")
    _put(os.path.join(failed.state, "reports", _ITEM + ".md"),
         f"Suite reused: {'a' * 40} (gate head x) - 1\n")
    _expect(_of(failed.synced(), "command"), [])


def _delivery(tmp: str, tests: str) -> _Fixture:
    """An implement run whose report ends with a Result block that has `tests`.

    Validates:  none — internal
    Fails with: OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    box.run("implement", 10, 100)
    box.thread([_anchor(), _said(20, "m1", _use("Agent", "t1", "work"),
                                 _use("Bash", "c1", "cd x && lint-it")), _result(25, "c1")])
    box.agent("a1", "t1", [_said(30, "s1", _use("Bash", "c2", "run-some")), _result(37, "c2")])
    _put(os.path.join(box.state, "reports", _ITEM + ".md"),
         "## Agentic Implement Result\n- **Tests:** scoped command: `old` — lint: `old`\n"
         f"## Agentic Implement Result\n- **Tests:** {tests}\n## Other\nlint: `later`\n")
    return box


def _case_command_not_found(tmp: str) -> None:
    """The delivery commands of the latest Result; a command in no call has runs 0.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _delivery(tmp, "scoped command: `missing` — lint: `lint-it` — exit 0")
    _expect(_commands(box), [
        ("scoped", None, None, 0, None, None, ["command not found"]),
        ("scoped-lint", None, None, 1, 5, 0, ["not reported by the command"])])
    other = _delivery(tmp, "scoped command: `run-some` — lint: none")
    _expect(_commands(other), [("scoped", None, None, 1, 7, 0,
                                ["not reported by the command"])])


def _case_gate_capture_lines(tmp: str) -> None:
    """The gate's capture line with a lock prefix or a quoted absolute path names its command;
    a failed command has a null exit.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    log = f"{STATE_DIR}/gate/{_ITEM}-"
    locked = ('flock -E 75 -w 60 /tmp/gate.lock bash -o pipefail -c "$CMD" > '
              + log + "preflight.log 2>&1")
    quoted = f'bash -o pipefail -c "$CMD" >"/abs/root/{log}lint.log" 2>&1'
    other = f'cat {log}build.log; bash -c "$CMD" > {log}build.log.bak'
    box = _gate_box(tmp, [
        _said(20, "m1", _use("Bash", "g1", locked)), _result(25, "g1", True),
        _said(30, "m2", _use("Bash", "g2", quoted)), _result(31, "g2"),
        _said(40, "m3", _use("Bash", "g3", other)), _result(41, "g3")])
    _expect([(row[0], row[3], row[4], row[5]) for row in _commands(box)],
            [("preflight", 1, 5, None), ("lint", 1, 1, 0)])


def _case_background_command(tmp: str) -> None:
    """A background command ends at its notification, else at the log's mtime, but not at the
    mtime of a log written after the window.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    start = [_said(20, "m1", _gate("test")), _result(21, "g1", False, "bg1")]
    told = _gate_box(tmp, start + [
        _prompt(80, "<task-id>bg1</task-id> completed", notification=True)])
    _log(told, "test", "x · $2.50\n", 75)
    _expect(_commands(told), [("test", 2.5, "command-log", 1, 60, None, [])])
    untold = _gate_box(tmp, start)
    _log(untold, "test", "x · $2.50\n", 75)
    _expect(_commands(untold), [("test", 2.5, "command-log", 1, 55, None, [])])
    later = _gate_box(tmp, start)
    _log(later, "test", "x · $2.50\n", 5000)
    _expect(_commands(later), [("test", None, None, 1, None, None,
                                ["no end time", "log overwritten"])])


def _local_command(at: float, name: str) -> List[Dict[str, object]]:
    """The three rows of a local command.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    return [_unmarked(at, "<local-command-caveat>Caveat</local-command-caveat>", isMeta=True),
            _unmarked(at, f"<command-name>/{name}</command-name>"),
            _unmarked(at, "<local-command-stdout>done</local-command-stdout>")]


def _case_coordinator_local_commands(tmp: str) -> None:
    """Local commands open no turn: one before a typed loop command does not hide it, one long
    after it does not stretch its duration.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    box.event(0, "transition", "triaged")
    box.thread([*_local_command(-30, "clear"), _typed(-5), _said(-1, "m1", tokens=_one(1)),
                *_local_command(5000, "model")])
    line = _coordinator(box)
    _expect((_input(line), line["duration_s"], line["end"]), (1, 4, _at(0)))


def _case_coordinator_interrupted_tool(tmp: str) -> None:
    """A typed prompt after an interrupted tool opens its own turn.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    box.event(0, "transition", "triaged")
    box.thread([
        _typed(-5), _said(2, "m1", _use("Bash", "c1", "true"), tokens=_one(1)),
        _result(3, "c1"), _prompt(10, "explain this"),
        _said(12, "m2", _use("Bash", "c2", "true"), tokens=_one(10)), _result(13, "c2"),
        _typed(20), _said(22, "m3", tokens=_one(100))])
    _expect(_input(_coordinator(box)), 101)


def _case_coordinator_compaction_summary(tmp: str) -> None:
    """A compaction summary that names the loop command changes no turn.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    box.event(0, "transition", "triaged")
    box.thread([
        _typed(-30), _said(-28, "m1", tokens=_one(1)),
        _prompt(-20, "explain this"), _said(-18, "m2", tokens=_one(10)),
        _unmarked(-15, "Summary: the user ran /claude-sdd-tools:agentic-backlog.",
                  isCompactSummary=True),
        _said(-14, "m3", tokens=_one(100))])
    _expect(_input(_coordinator(box)), 1)


def _case_coordinator_turn_markers(tmp: str) -> None:
    """A scheduled wakeup opens a turn, with `turnOrigin` as text or object; a row without a
    marker and a queued prompt open none.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    wakeup = ("<command-message>loop</command-message>\n<command-name>/loop</command-name>\n"
              "<command-args>/claude-sdd-tools:agentic-backlog</command-args>")
    box = _Fixture(tmp)
    box.event(0, "transition", "triaged")
    queued = {"type": "attachment", "timestamp": _at(15), "attachment": {
        "type": "queued_command", "prompt": "/claude-sdd-tools:agentic-backlog"}}
    box.thread([
        _typed(-5), _said(2, "m1", tokens=_one(1)),
        _prompt(10, "explain this"), _said(12, "m2", tokens=_one(10)),
        _unmarked(14, "/claude-sdd-tools:agentic-backlog"), queued,
        _said(16, "m3", tokens=_one(100)),
        _unmarked(30, wakeup, turnOrigin="scheduled"), _said(32, "m4", tokens=_one(1000)),
        _prompt(40, "explain this"), _said(42, "m5", tokens=_one(10000)),
        _unmarked(50, wakeup, turnOrigin={"kind": "scheduled"}),
        _said(52, "m6", tokens=_one(100000))])
    _expect(_input(_coordinator(box)), 101001)


def _case_coordinator_other_session(tmp: str) -> None:
    """A stage run of another session does not hold rows of the closing one.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    box.run("implement", 12, 40, tick=_TICK_2)
    box.thread([_typed(-5), _said(-1, "m1", tokens=_one(1)), _said(20, "m2", tokens=_one(10))])
    box.thread([_anchor(_TICK_2, 12), _said(30, "s1", tokens=_one(100))], session="session-b")
    _expect(_input(_coordinator(box)), 11)


def _case_session_fallback(tmp: str) -> None:
    """Without a call that names the event helper, a `Bash` call with the tick id finds the
    session, only from the tick id's time to 10 minutes after the tick's last event; a call of
    the helper wins over it.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    def through_variable(at: float, tick: str = _TICK) -> Dict[str, object]:
        """A call of the event helper written through a variable.

        Validates:  none — internal
        Fails with: never fails
        Invariants: pure
        """
        return _said(at, "v1", _use("Bash", "v1", f'python3 "$HELPER" append --tick {tick}'))

    def found(rows: List[Dict[str, object]]) -> object:
        """The session of the stage line of a run whose session has these rows.

        Validates:  none — internal
        Fails with: AssertionError, OSError
        Invariants: writes only inside `tmp`
        """
        box = _Fixture(tmp)
        box.run("implement", 10, 100)
        box.thread(rows)
        line, = box.synced()
        return line["session"]

    _expect(found([through_variable(20)]), "session-a")
    _expect(found([through_variable(700)]), "session-a")
    _expect(found([through_variable(701)]), None)
    _expect(found([through_variable(-1)]), None)
    _expect(found([through_variable(20, _TICK + "2")]), None)
    both = _Fixture(tmp)
    both.run("implement", 10, 100)
    both.thread([through_variable(5)])
    both.thread([_anchor(_TICK, 50)], session="session-b")
    _expect(both.synced()[0]["session"], "session-b")


def _case_session_lookup_once(tmp: str) -> None:
    """One sync reads each transcript once for the sessions of all its ticks.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`; restores _lines
    """
    box = _Fixture(tmp)
    box.run("implement", 10, 100)
    box.run("spec", 3700, 3800, tick=_TICK_2)
    box.thread([_anchor(), _said(20, "m1")])
    box.thread([_anchor(_TICK_2, 3650), _said(3750, "m2")], session="session-b")
    box.thread([_said(3750, "m3")], session="session-c")
    global _lines
    real, opened = _lines, []

    def counting(path: str) -> Iterator[str]:
        """_lines that records its paths.

        Validates:  none — internal
        Fails with: OSError
        Invariants: as _lines
        """
        opened.append(os.path.basename(path))
        return real(path)

    _lines = counting
    try:
        sessions = [line["session"] for line in box.synced()]
    finally:
        _lines = real
    _expect((sessions, opened.count("session-c.jsonl")), (["session-a", "session-b"], 1))


def _case_gate_without_stage_events(tmp: str) -> None:
    """A gate event whose `from` is not the open stage ends that stage's line, which is not
    split, and the gate commands of its window are still written.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    box.event(10, "stage-start", "implement")
    box.event(100, "gate-pass", source="gate-build")
    box.thread([_anchor(), _said(20, "m1", _gate("test"), tokens=_one(7)), _result(50, "g1")])
    _log(box, "test", "x · $1.00\n", 50)
    _expect(_commands(box), [("test", 1.0, "command-log", 1, 30, 0, [])])
    stage, command = box.lines()
    _expect((stage["stage"], _input(stage), stage["duration_s"], stage["reasons"],
             command["stage"]),
            ("implement", 7, 90, ["not reported per message", "stage not split"], "implement"))
    worker = _Fixture(tmp)
    worker.event(10, "stage-start", "implement")
    worker.event(100, "gate-pass", source="gate-build")
    worker.thread([_anchor(), _said(12, "m1", _use("Agent", "t1", _handoff(worker, _ITEM))),
                   _said(60, "m2", _gate("test")), _result(70, "g1")])
    worker.agent("a1", "t1", [_said(20, "s1")])
    _expect([(line["kind"], line["stage"], line["name"]) for line in worker.synced()],
            [("worker", None, None), ("command", "implement", "test")])
    second = _Fixture(tmp)
    second.event(10, "stage-start", "implement")
    second.event(100, "gate-pass", source="gate-qga")
    second.thread([_anchor(), _said(20, "m1", _gate("test")), _result(50, "g1")])
    _expect([(line["stage"], line["name"]) for line in _of(second.synced(), "command")],
            [("implement", "test")])
    unreadable = _Fixture(tmp)
    unreadable.event(10, "stage-start", "implement")
    unreadable.event(100, "gate-pass", source="gate-build")
    anchor = _anchor()
    anchor["message"] = {"content": _anchor()["message"]["content"]}
    unreadable.thread([anchor])
    _put(os.path.join(unreadable.state, "reports", _ITEM + ".md"),
         f"Suite reused: {'a' * 40} (gate head x) - 1\n")
    _expect(_of(unreadable.synced(), "command"), [])


def _case_worker_failed_launch(tmp: str) -> None:
    """A worker call that failed and started no agent is ignored; one without a result yet is
    waited for.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    box.run("implement", 10, 100)
    launch = _said(12, "m1", _use("Agent", "t1", _handoff(box, _ITEM)))
    box.thread([_anchor(), launch, _result(13, "t1", True)])
    _expect([(line["kind"], line["stage"]) for line in box.synced()], [("stage", "implement")])
    waiting = _Fixture(tmp)
    waiting.run("implement", 10, 100)
    waiting.thread([_anchor(), _said(12, "m1", _use("Agent", "t1", _handoff(waiting, _ITEM)))])
    _expect(waiting.synced(), [])


def _case_worker_retried(tmp: str) -> None:
    """Every worker call of a run counts; a dead tree does not keep the run unsettled once a
    later tree finished, and an unfinished later tree is waited for.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    for first, last, expected in ((False, True, [("worker", 3, 2, _at(12))]),
                                  (True, False, [])):
        box = _Fixture(tmp)
        box.run("implement", 10, 100)
        box.thread([_anchor(), _said(12, "m1", _use("Agent", "t1", _handoff(box, _ITEM))),
                    _said(50, "m2", _use("Agent", "t2", _handoff(box, _ITEM)))])
        box.agent("a1", "t1", [_said(20, "s1", tokens=_one(1))], finished=first)
        box.agent("a2", "t2", [_said(60, "s2", tokens=_one(2))], finished=last)
        _expect([(line["kind"], _input(line), line["agents"], line["start"])
                 for line in box.synced()], expected)


def _case_worker_relaunched_run(tmp: str) -> None:
    """A dead tree of an earlier run settles once the tree of a later run of the item finished,
    also when that run is in another session.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    for later in ("session-a", "session-b"):
        box = _Fixture(tmp)
        box.event(10, "stage-start", "implement")
        box.event(3700, "relaunch", "implement", tick=_TICK_2)
        box.event(3800, "stage-end", tick=_TICK_2, source="implement")
        dead = [_anchor(), _said(12, "m1", _use("Agent", "t1", _handoff(box, _ITEM)))]
        again = [_said(3710, "m2", _use("Agent", "t2", _handoff(box, _ITEM)))]
        if later == "session-a":
            box.thread(dead + [_anchor(_TICK_2, 3705)] + again)
        else:
            box.thread(dead)
            box.thread([_anchor(_TICK_2, 3705)] + again, session=later)
        box.agent("a1", "t1", [_said(20, "s1", tokens=_one(1))], finished=False)
        _expect(box.synced(), [])
        rows = [_said(3720, "s2", tokens=_one(2))]
        box.thread(rows, session=later, agent="a2")
        _put(os.path.join(box.transcripts, later, "subagents", "agent-a2.meta.json"),
             json.dumps({"toolUseId": "t2", "finished": True}))
        lines = box.synced()
        _expect([(line["session"], _input(line)) for line in lines],
                [("session-a", 1), (later, 2)])
        _expect(["earlier run in another session" in line["reasons"] for line in lines],
                [later != "session-a", False])


def _case_blocked_run_not_scanned(tmp: str) -> None:
    """An old blocked run does not make a later sync read the transcripts since its tick.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`; restores _lines
    """
    old_tick = "20251201T000000Z-3"
    box = _Fixture(tmp)
    box.event(-2_000_000, "stage-start", "implement", "demo-old", old_tick)
    box.event(-1_999_000, "block", "blocked", "demo-old", old_tick)
    box.synced()
    box.run("implement", 10, 100)
    box.thread([_typed(-5), _anchor(), _said(20, "m1")])
    box.thread([_said(-1000, "m0")], session="session-old")
    os.utime(os.path.join(box.transcripts, "session-old.jsonl"),
             (_BASE - 1000, _BASE - 1000))
    global _lines
    real, opened = _lines, []

    def counting(path: str) -> Iterator[str]:
        """_lines that records its paths.

        Validates:  none — internal
        Fails with: OSError
        Invariants: as _lines
        """
        opened.append(os.path.basename(path))
        return real(path)

    _lines = counting
    try:
        _coordinator(box)
    finally:
        _lines = real
    _expect(opened.count("session-old.jsonl"), 0)


def _case_delivery_fix_pass(tmp: str) -> None:
    """A fix pass has no delivery command lines.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    box.run("fix-pass", 10, 100)
    box.thread([_anchor(), _said(20, "m1", _use("Bash", "c1", "run-some")), _result(25, "c1")])
    _put(os.path.join(box.state, "reports", _ITEM + ".md"),
         "## Agentic Implement Result\n- **Tests:** scoped command: `run-some` — lint: none\n")
    _expect(_commands(box), [])


def _case_delivery_result_untied(tmp: str) -> None:
    """Delivery command lines only for the latest delivery run of the item, from a Result block
    of its stage.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    later = _delivery(tmp, "scoped command: `run-some` — lint: none")
    later.run("fix-pass", 110, 120)
    _expect(_commands(later), [])
    other = _delivery(tmp, "scoped command: `run-some` — lint: none")
    _put(os.path.join(other.state, "reports", _ITEM + ".md"),
         "## Agentic ODD Deliver Result\n- **Tests:** scoped command: `run-some`\n")
    _expect(_commands(other), [])


def _case_delivery_none_reason(tmp: str) -> None:
    """A value that starts with `none (` is `none`.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _delivery(tmp, "scoped command: `none (no scoped command)` — lint: `none (no linter)`")
    _expect(_commands(box), [])


def _case_gate_exit_unknown(tmp: str) -> None:
    """The exit is unknown when the gate-log redirect does not end the command.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    log = f"{STATE_DIR}/gate/{_ITEM}-build.log"
    box = _gate_box(tmp, [
        _said(20, "m1", _use("Bash", "g1", f"run > {log} 2>&1; echo $?")), _result(25, "g1")])
    _expect(_commands(box), [("build", None, None, 1, 5, None, ["not reported by the command"])])


def _case_gate_shared_call(tmp: str) -> None:
    """One call that writes several gate logs has no duration per command.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    log = f"{STATE_DIR}/gate/{_ITEM}-"
    both = f"one > {log}build.log 2>&1; two > {log}test.log 2>&1"
    box = _gate_box(tmp, [_said(20, "m1", _use("Bash", "g1", both)), _result(25, "g1")])
    unknown = ["not reported by the command", "no end time"]
    _expect(_commands(box), [("build", None, None, 1, None, None, unknown),
                             ("test", None, None, 1, None, 0, unknown)])


def _case_summary_text(tmp: str) -> None:
    """The exact summary layout, the same from `sync` and from `summary`.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _cost_box(tmp, "x · $0.50\n")
    box.event(200, "stage-start", "implement")
    box.event(260, "stage-end")
    box.thread([_prompt(-5, "/agentic-backlog"), _said(0, "m2", tokens=_one(1)),
                _said(20, "m1", _gate("test")), _result(50, "g1"),
                _said(210, "m3", tokens=(1, 2, 3, 4))])
    with _environment(CLAUDE_CODE_SESSION_ID="session-a"):
        box.synced(_TICK, _COST)
    path = os.path.join(box.state, USAGE_FILE)
    expected = "\n".join((
        "# Usage summary", "", "Written by the usage-log helper. Do not edit.", "",
        "## demo-item", "",
        "| Stage | Agents | Input | Output | Cache read | Cache write | Duration "
        "| Command cost |",
        "|-------|--------|-------|--------|------------|-------------|----------"
        "|--------------|",
        "| implement | 0 | 1 | 2 | 3 | 4 | 60 s | - |",
        "| gate-build | 0 | 10 | 2 | 30 | 4 | 90 s | $0.5000 |", "",
        "Model cost: n/a (not reported per message). Command cost: $0.5000.", "",
        "Gate: units 0, first pass 0, fix passes 0. Causes: none; flaky 0.", "",
        "## Coordinator", "",
        "| Ticks | Input | Output | Cache read | Cache write | Duration |",
        "|-------|-------|--------|------------|-------------|----------|",
        "| 1 | 1 | 0 | 0 | 0 | 5 s |", "",
        "Stages without data: 0", "",
        "## Gate causes", "",
        "No gated units yet.")) + "\n"
    _expect(_invoke(["summary", "--usage", path]), (EXIT_OK, expected, ""))
    with open(os.path.join(box.state, SUMMARY_FILE), encoding="utf-8") as handle:
        _expect(handle.read(), expected)


def _case_summary_partial_null(tmp: str) -> None:
    """`n/a`, `(+<k> n/a)`, the worker row, no coordinator and the stages without data.

    Validates:  none — internal
    Fails with: AssertionError
    Invariants: pure
    """
    del tmp
    common = {"item": _ITEM, "tick": _TICK, "start": _at(0), "reasons": []}
    models = {"model-a": dict.fromkeys(_TOKEN_KEYS, 2), "model-b": dict.fromkeys(_TOKEN_KEYS, 1)}
    lines = [
        _line(kind="worker", **common),
        _line(kind="stage", stage="fix-pass", agents=1, models=models, duration_s=2, **common),
        _line(kind="stage", stage="fix-pass", **common),
        _line(kind="command", stage="fix-pass", name="scoped", runs=1, **common),
        _line(kind="command", stage="fix-pass", name="test", cost_usd=0, **common)]
    text = render_summary(lines)
    for expected in (
            "| fix-pass | 1 (+1 n/a) | 3 (+1 n/a) | 3 (+1 n/a) | 3 (+1 n/a) | 3 (+1 n/a) "
            "| 2 s (+1 n/a) | $0.0000 (+1 n/a) |\n"
            "| worker (not split) | n/a | n/a | n/a | n/a | n/a | n/a | - |",
            "Command cost: $0.0000 (+1 n/a).", "No coordinator data.",
            "Stages without data: 1\n"):
        _expect((expected, expected in text), (expected, True))


def _case_privacy(tmp: str) -> None:
    """NFR-3: a path in a prompt, a message, a command, a model name or a report reaches
    neither file.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _delivery(tmp, f"scoped command: `run {_MARKER}` — lint: `lint {_MARKER}`")
    box.run("gate-build", 200, 300)
    command = f"cat {_MARKER} > {STATE_DIR}/gate/{_ITEM}-build.log"
    box.thread([
        _anchor(), _prompt(5, f"/agentic-backlog {_MARKER}"),
        _said(20, "m1", {"type": "text", "text": _MARKER},
              _use("Bash", "c1", f"run {_MARKER}"), model=_MARKER),
        _said(220, "m2", _use("Bash", "c2", command))])
    _log(box, "build", _MARKER, 230)
    with _environment(CLAUDE_CODE_SESSION_ID="session-a"):
        box.synced(_TICK, _COST)
    for name in (USAGE_FILE, SUMMARY_FILE):
        with open(os.path.join(box.state, name), encoding="utf-8") as handle:
            text = handle.read()
        _expect((name, "marker" in text, box.root in text), (name, False, False))
    _expect("other" in _of(box.lines(), "stage")[0]["models"], True)


def _case_not_regular_file(tmp: str) -> None:
    """A link or folder in place of a file is exit 3 with one line; a missing usage file 4.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    for name in (EVENTS_FILE, USAGE_FILE, SUMMARY_FILE):
        box = _Fixture(tmp)
        os.symlink(os.devnull, os.path.join(box.state, name))
        _expect(box.sync(), (EXIT_REJECTED,
                             f"usage: error {name} is not a regular file\n", ""))
    box = _Fixture(tmp)
    _expect(_invoke(["summary", "--usage", box.state])[:2],
            (EXIT_REJECTED, f"usage: error {STATE_DIR} is not a regular file\n"))
    code, out, _ = _invoke(["summary", "--usage", os.path.join(box.state, "none")])
    _expect((code, out.startswith("usage: error "), box.root in out), (EXIT_IO, True, False))


def _case_usage_errors(tmp: str) -> None:
    """Bad arguments are exit 2 and write nothing.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    for argv in ([], ["sync"], ["summary"], ["sync", "--root", os.path.join(box.root, "none")],
                 ["sync", "--root", box.root, "--close-tick", "1"],
                 ["sync", "--root", box.root, "--close-tick", "20261301T000000Z-1"]):
        code, out, err = _invoke(argv)
        _expect((argv, code, out, bool(err)), (argv, EXIT_USAGE, "", True))
    _expect(os.listdir(box.state), [])


def _case_default_transcript_folder(tmp: str) -> None:
    """Without --transcripts the folder comes from CLAUDE_CONFIG_DIR and the root's slug.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    box.transcripts = _transcript_folder(box.root)
    _expect(box.transcripts.startswith(tmp), True)
    box.run("implement", 10, 100)
    box.thread([_anchor(), _said(20, "m1")])
    _expect(_invoke(["sync", "--root", box.root])[:2], (EXIT_OK, "usage: 1 lines added\n"))
    _expect(box.lines()[0]["session"], "session-a")


def _case_self_test_failure(tmp: str) -> None:
    """A case that raises makes self_test() return 1.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: restores _CASES and stdout
    """
    del tmp

    def broken(folder: str) -> None:
        """A case that raises.

        Validates:  none — internal
        Fails with: ValueError("broken"), always
        Invariants: writes nothing
        """
        raise ValueError("broken")

    global _CASES
    cases, out = _CASES, io.StringIO()
    _CASES = (("broken", broken),)
    try:
        with contextlib.redirect_stdout(out):
            code = self_test()
    finally:
        _CASES = cases
    _expect((code, out.getvalue()), (1, "broken: FAILED broken\ncases: 1, failed: 1\n"))


_UNRECORDED = "usage: error no unrecorded gate-fail event of the item for this reason\n"


def _failed(tmp: str, source: str = "gate-build") -> _Fixture:
    """A fixture whose event log holds one `gate-fail` event, at second 10.

    Validates:  none — internal
    Fails with: OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    box.event(10, "gate-fail", source=source)
    return box


def _classify(box: _Fixture, reason: str, *extra: str, stdin: str = "") -> Tuple[int, str, str]:
    """Run `classify` for _ITEM.

    Validates:  none — internal
    Fails with: as _invoke
    Invariants: as classify
    """
    return _invoke(["classify", "--root", box.root, "--item", _ITEM, "--reason", reason, *extra],
                   stdin)


def _causes(box: _Fixture) -> List[Dict[str, object]]:
    """Every line of the causes file, each required to be a valid record; none without a file.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: read-only
    """
    records = []
    for line in _lines(os.path.join(box.state, CAUSES_FILE)):
        record = _json_object(line)
        assert record is not None, "a line is not an object"
        _expect((list(record), _valid_record(record)), (list(CAUSE_KEYS), True))
        records.append(record)
    return records


def _content(path: str) -> str:
    """The text of a file.

    Validates:  none — internal
    Fails with: OSError
    Invariants: read-only
    """
    return "".join(_lines(path))


def _row(check: object, evidence: str, result: str = "FAIL", name: str = "Check") -> str:
    """One row of the Quality Gate Result table.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    return f"| {check} | {name} | {result} | {evidence} | hint |"


def _case_classify_reasons(tmp: str) -> None:
    """Every reason gives its class with each allowed `from`, and exit 3 with another one.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    step_1, build = ("implement", "deliver", "fix-pass"), ("gate-build",)
    every = step_1 + ("gate-build", "gate-qga", "ci")
    table = (
        ("s1-status", "unclassified", step_1), ("s1-tests", "test-failed", step_1),
        ("s1-lint", "lint", step_1), ("s1-review-open", "review-open", step_1),
        ("s1-evidence", "unclassified", step_1), ("conflict", "unclassified", build),
        ("verifier", "verifier-integrity", build), ("pre-gate", "build", build),
        ("build", "build", build), ("lint", "lint", build),
        ("preflight", "test-failed", build), ("test", "test-failed", build),
        ("nothing-ran", "test-failed", build), ("qga", "unclassified", ("gate-qga",)),
        ("ci", "ci", ("ci",)), ("infra", None, every),
    )
    _expect(tuple(reason for reason, _, _ in table), CAUSE_REASONS)
    for reason, cause, allowed in table:
        for source in every:
            box = _failed(tmp, source)
            code, out, _ = _classify(box, reason)
            got = (reason, source, code, out, [record["class"] for record in _causes(box)])
            if source not in allowed:
                _expect(got, (reason, source, EXIT_REJECTED, _UNRECORDED, []))
                continue
            line = "infra" if cause is None else f"{cause} (attempt 1)"
            _expect(got, (reason, source, EXIT_OK, f"gate cause: {line}\n", [None, cause]))
            _expect(cause is None or cause in CAUSE_CLASSES, True)


def _case_classify_qga_tags(tmp: str) -> None:
    """Each allowed tag of each check gives its class, anything else the check's default; the
    lowest check wins, then the first row; a PASS row never counts; four cells are enough.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    table = (
        (1, ("untested-criterion", "scope"), "unclassified", "defensive"),
        (2, ("untested-failure-mode", "untested-criterion", "verifier-integrity"),
         "unclassified", "scope"),
        (3, ("defensive",), "defensive", "scope"),
        (4, ("contract-mismatch", "scope", "artifact-out-of-date"), "contract-mismatch",
         "untested-criterion"),
    )
    for check, tags, default, foreign in table:
        for tag in tags:
            _expect(_qga_cause(_row(check, f"[{tag}] a.py:1")), (check, tag))
        for evidence in ("a.py:1", "[no-such-class] a.py:1", f"[{foreign}] a.py:1",
                         f"a.py:1 [{tags[0]}] x", f"[{tags[0]}]a.py:1"):
            _expect((evidence, _qga_cause(_row(check, evidence))), (evidence, (check, default)))
    _expect(_qga_cause("\n".join((_row(4, "[scope] x"), _row(2, "[verifier-integrity] x"),
                                  _row(2, "[untested-criterion] x")))),
            (2, "verifier-integrity"))
    _expect(_qga_cause(_row(1, "[scope] x", name=r"a \| b")), (1, "scope"))
    _expect(_qga_cause("\n".join((_row(1, "[scope] x", "PASS"), _row(3, "x")))),
            (3, "defensive"))
    for marked in (_row("**4**", "**[scope]** x", "**FAIL**"),
                   _row("`4`", "`[scope]` x", "`FAIL`")):
        _expect((marked, _qga_cause(marked)), (marked, (4, "scope")))
    for four in ("| 1 | Name | FAIL | [scope] x |", "| 1 | Name | FAIL | [scope] x"):
        _expect((four, _qga_cause(four)), (four, (1, "scope")))
    box = _failed(tmp, "gate-qga")
    rows = "\n".join((_row(3, "[defensive] x"), _row(1, "[scope] y"))) + "\n"
    _expect(_classify(box, "qga", stdin=rows)[:2], (EXIT_OK, "gate cause: scope (attempt 1)\n"))
    record = _causes(box)[-1]
    _expect((record["check"], record["class"]), (1, "scope"))


def _case_classify_qga_unparsed(tmp: str) -> None:
    """Input without a FAIL row, or with one only past the read limit, is `unclassified`.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    row = _row(1, "[scope] x")
    for text in ("", "The gate failed: FAIL.\n", _row(1, "[scope] x", "PASS"),
                 "| # | Check | Result | Evidence |\n|---|---|---|---|\n",
                 "| 5 | Other | FAIL | x |", "| 1 | Traceability | FAIL |",
                 "x" * MAX_ROWS_CHARS + "\n" + row):
        box = _failed(tmp, "gate-qga")
        _expect(_classify(box, "qga", stdin=text)[:2],
                (EXIT_OK, "gate cause: unclassified (attempt 1)\n"))
        record = _causes(box)[-1]
        _expect((record["check"], record["class"]), (None, "unclassified"))


def _case_classify_picks_event(tmp: str) -> None:
    """The newest unrecorded event of an allowed `from` is taken, per item; the attempt skips
    `infra` events and restarts after a `pr-merge`.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _failed(tmp)
    box.event(20, "gate-fail", source="gate-build")

    def step(reason: str, line: str, at: int) -> None:
        """One call: its printed line and the event of the appended record.

        Validates:  none — internal
        Fails with: AssertionError, OSError
        Invariants: as classify
        """
        _expect(_classify(box, reason)[:2], (EXIT_OK, f"gate cause: {line}\n"))
        _expect(_causes(box)[-1]["event_ts"], _at(at))

    step("build", "build (attempt 2)", 20)
    _expect(_causes(box)[0]["ts"], _at(20))      # the start record: the classified event's time
    step("infra", "infra", 10)
    box.event(30, "pr-merge", "done")
    box.event(40, "gate-fail", source="gate-build")
    step("lint", "lint (attempt 1)", 40)
    box.event(50, "gate-fail", source="gate-build")
    step("infra", "infra", 50)
    box.event(60, "gate-fail", source="gate-build")
    box.event(70, "gate-fail", item="other-item", source="gate-build")
    step("test", "test-failed (attempt 2)", 60)

    box = _failed(tmp)                                      # a newer event of another `from`
    box.event(15, "gate-pass", source="gate-build")
    box.event(20, "gate-fail", source="gate-qga")
    step("build", "build (attempt 1)", 10)
    step("qga", "unclassified (attempt 2)", 20)
    box.event(30, "gate-fail", source="gate-build")
    before = _content(os.path.join(box.state, CAUSES_FILE))
    _expect(_classify(box, "qga")[:2], (EXIT_OK, "gate cause: unclassified (attempt 2)\n"))
    _expect(_content(os.path.join(box.state, CAUSES_FILE)), before)

    box = _failed(tmp)                                      # two items in the same second
    box.event(10, "gate-fail", item="other-item", source="gate-build")
    step("infra", "infra", 10)
    _expect(_invoke(["classify", "--root", box.root, "--item", "other-item",
                     "--reason", "infra"])[:2], (EXIT_OK, "gate cause: infra\n"))
    _expect([each["item"] for each in _causes(box)], [None, _ITEM, "other-item"])
    box = _failed(tmp)
    box.event(10, "gate-fail", item="other-item", source="gate-build")
    step("infra", "infra", 10)
    _expect(_invoke(["classify", "--root", box.root, "--item", "other-item",
                     "--reason", "build"])[:2], (EXIT_OK, "gate cause: build (attempt 1)\n"))


def _case_classify_twice(tmp: str) -> None:
    """A second call for the same event and reason prints the same line and writes nothing, also
    with other rows and a damaged line in the file.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _failed(tmp, "gate-qga")
    path = os.path.join(box.state, CAUSES_FILE)
    first = _classify(box, "qga", stdin=_row(3, "x"))
    _expect(first[:2], (EXIT_OK, "gate cause: defensive (attempt 1)\n"))
    _put(path, _content(path) + '{"v": 1, "kind": []}\nnot json\n')
    before = _content(path)
    _expect(_classify(box, "qga", stdin=_row(1, "[scope] x")), first)
    _expect((_content(path), len(read_records(path))), (before, 2))


def _case_classify_commit(tmp: str) -> None:
    """The sha is that of the item's branch, not of HEAD; no branch or a deleted one gives null.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`; one git repository
    """
    box = _failed(tmp)
    done = subprocess.run(["git", "-C", box.root, "init", "-q"], stdin=subprocess.DEVNULL,
                          capture_output=True, timeout=GIT_TIMEOUT_S, check=False)
    _expect(done.returncode, 0)
    _commit(box.root, "agent/demo", 1, "feat(demo-item): title")
    _commit(box.root, "trunk", 2, "chore: other")
    _put(os.path.join(box.state, STATE_FILE),
         json.dumps({"items": {_ITEM: {"branch": "agent/demo"}}}))
    branch, head = ((_git(box.root, "rev-parse", name) or b"").decode().strip()
                    for name in ("agent/demo", "HEAD"))
    _expect((bool(SHA_RE.fullmatch(branch)), branch != head), (True, True))
    _expect(_classify(box, "test")[0], EXIT_OK)
    _expect(_causes(box)[-1]["sha"], branch)
    at = 11
    for content in ({"items": {}}, {"items": {_ITEM: {}}}, None):   # HEAD resolves, no branch
        if content is None:
            os.remove(os.path.join(box.state, STATE_FILE))
        else:
            _put(os.path.join(box.state, STATE_FILE), json.dumps(content))
        box.event(at, "gate-fail", source="gate-build")
        _expect(_classify(box, "test")[0], EXIT_OK)
        _expect((content, _causes(box)[-1]["sha"]), (content, None))
        at += 1
    _put(os.path.join(box.state, STATE_FILE),
         json.dumps({"items": {_ITEM: {"branch": "agent/demo"}}}))
    done = subprocess.run(["git", "-C", box.root, "branch", "-q", "-D", "agent/demo"],
                          stdin=subprocess.DEVNULL, capture_output=True, timeout=GIT_TIMEOUT_S,
                          check=False)
    _expect(done.returncode, 0)
    done = subprocess.run(["git", "-C", box.root, "tag", "agent/demo", "HEAD"],  # not a branch
                          stdin=subprocess.DEVNULL, capture_output=True, timeout=GIT_TIMEOUT_S,
                          check=False)
    _expect(done.returncode, 0)
    box.event(20, "gate-fail", source="gate-build")
    _expect(_classify(box, "test")[0], EXIT_OK)
    _expect(_causes(box)[-1]["sha"], None)


def _case_classify_start_record(tmp: str) -> None:
    """The first call writes `start` with the event's time, the second none; the failure record
    holds the 12 keys, a repeated `--case` once and `cases_dir` without its trailing "/".

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _failed(tmp)
    earliest = _stamp(datetime.now(timezone.utc).timestamp())
    _expect(_classify(box, "test", "--cases-dir", "evals/", "--case", "b", "--case", "a",
                      "--case", "b")[0], EXIT_OK)
    latest = _stamp(datetime.now(timezone.utc).timestamp())
    start, record = _causes(box)
    _expect(start, {
        "v": 1, "kind": "start", "ts": _at(10), "item": None, "event_ts": None, "reason": None,
        "check": None, "class": None, "sha": None, "cases_dir": None, "cases": [],
        "passed_sha": None})
    written = str(record["ts"])                            # the time of writing, not the event's
    _expect((earliest <= written <= latest, written != _at(10)), (True, True))
    _expect(record, {
        "v": 1, "kind": "failure", "ts": written, "item": _ITEM, "event_ts": _at(10),
        "reason": "test", "check": None, "class": "test-failed", "sha": None,
        "cases_dir": "evals", "cases": ["b", "a"], "passed_sha": None})
    box.event(20, "gate-fail", source="gate-build")
    _expect(_classify(box, "build")[0], EXIT_OK)
    _expect([each["kind"] for each in _causes(box)], ["start", "failure", "failure"])

    path = os.path.join(box.state, CAUSES_FILE)          # a file without a `start` record
    _put(path, "".join(json.dumps(each) + "\n" for each in _causes(box)[1:2]))
    _expect(_classify(box, "build")[0], EXIT_OK)
    _expect([(each["kind"], each["ts"] == _at(20)) for each in _causes(box)][1], ("start", True))


def _case_classify_rejected(tmp: str) -> None:
    """Each refusal is exit 3 with its reason; a failed append is exit 4.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`; restores append_lines
    """
    _expect(_classify(_Fixture(tmp), "test")[:2],
            (EXIT_REJECTED, "usage: error no event log\n"))
    box = _Fixture(tmp)
    box.event(10, "gate-fail", item="other-item", source="gate-build")
    _expect(_classify(box, "test")[:2], (EXIT_REJECTED, _UNRECORDED))
    box = _failed(tmp)
    _expect(_classify(box, "test")[0], EXIT_OK)
    _expect(_classify(box, "build")[:2], (EXIT_REJECTED, _UNRECORDED))
    for name in (EVENTS_FILE, CAUSES_FILE):
        box = _Fixture(tmp)
        os.symlink(os.devnull, os.path.join(box.state, name))
        _expect(_classify(box, "test")[:2],
                (EXIT_REJECTED, f"usage: error {name} is not a regular file\n"))

    def refuse(path: str, lines: List[Dict[str, object]]) -> None:
        """An append that fails.

        Validates:  none — internal
        Fails with: OSError, always
        Invariants: writes nothing
        """
        raise OSError("short write")

    global append_lines
    real, box = append_lines, _failed(tmp)
    append_lines = refuse
    try:
        got = _classify(box, "test")[:2]
    finally:
        append_lines = real
    _expect(got, (EXIT_IO, "usage: error i/o failure\n"))


def _case_classify_usage_errors(tmp: str) -> None:
    """Each bad argument is exit 2 and writes nothing; the longest case name is accepted.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _failed(tmp)
    base = ["classify", "--root", box.root, "--item", _ITEM, "--reason", "test"]
    bad = [["classify"], base[:5], base[:3] + base[5:], ["classify"] + base[3:],
           base + ["--root", os.path.join(box.root, "none")], base + ["--item", "a/b"],
           base + ["--item", ""], base + ["--reason", "flaky"], base + ["--case", "a"],
           base + ["--cases-dir", "evals", "--case", "a b"]]
    bad += [base + ["--cases-dir", "evals", "--case", value]
            for value in ("", ".a", "_a", "a/b", "a" * 65)]
    bad += [base + ["--cases-dir", "evals", "--case=-a"]]   # one element: reaches the type
    bad += [base + ["--item", value] for value in (".a", "a" * 65)]
    bad += [base + ["--cases-dir", value]
            for value in ("", "/abs", "..", "a/../b", "./a", "a//", "a//b", "a\\b")]
    for argv in bad:
        code, out, err = _invoke(argv)
        _expect((argv, code, out, bool(err)), (argv, EXIT_USAGE, "", True))
    _expect(os.listdir(box.state), [EVENTS_FILE])
    longest = "0._-" + "a" * 60
    _expect(_classify(box, "test", "--cases-dir", "evals", "--case", longest)[0], EXIT_OK)
    _expect(_causes(box)[-1]["cases"], [longest])


def _case_classify_privacy(tmp: str) -> None:
    """No text of stdin reaches a file or the output.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    rows = _row(4, f"[scope] {_MARKER}", name=_MARKER) + f"\n{_MARKER}\n"
    for reason, source in (("qga", "gate-qga"), ("test", "gate-build")):
        box = _failed(tmp, source)
        code, out, err = _classify(box, reason, stdin=rows)
        _expect((code, _MARKER in out + err), (EXIT_OK, False))
        written = [_content(os.path.join(folder, name))
                   for folder, _, names in os.walk(box.root) for name in names]
        _expect((len(written), any(_MARKER in text for text in written)), (2, False))


_COVERED = {
    "evals/a/prompt.md": "a\n", "evals/b/case.yaml": "b\n", "evals/c/prompt.md": "c\n",
    "evals/a/covers.txt": "\ufeff# comment\n\nsrc/covered.py\nlib/\n",
    "evals/b/covers.txt": "other/b.py\n",
    "evals/c/covers.txt":
        "src/free.py\nsrc/covered.py.bak\nagentic-backlog.yaml\n.claude-plugin/plugin.json\n",
    "evals/shared/data.txt": "1\n",
    "src/covered.py": "1\n", "src/free.py": "1\n", "lib/x.py": "1\n", "other/b.py": "1\n",
    "src/covered.py.bak": "1\n",
    "agentic-backlog.yaml": "1\n", ".claude-plugin/plugin.json": "1\n",
}
_PASSED = (("gate-pass", "gate-build"),)


def _repo_git(box: _Fixture, *args: str) -> str:
    """The stripped stdout of one git command in the fixture, required to succeed.

    Validates:  none — internal
    Fails with: AssertionError (git failed), OSError
    Invariants: writes only inside the fixture; reads no user or system git config
    """
    done = subprocess.run(
        ["git", "-C", box.root, "-c", "user.name=Self Test",
         "-c", "user.email=self-test@example.invalid", "-c", "commit.gpgsign=false", *args],
        stdin=subprocess.DEVNULL, capture_output=True, timeout=GIT_TIMEOUT_S, check=False)
    _expect((args, done.returncode), (args, 0))
    return done.stdout.decode("utf-8").strip()


def _snapshot(box: _Fixture, files: Dict[str, Optional[str]], at: float = 0) -> str:
    """Write (None: remove) files of the fixture, commit them at `_at(at)` and return the commit
    id.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside the fixture
    """
    for name, content in files.items():
        if content is None:
            os.remove(os.path.join(box.root, name))
        else:
            _put(os.path.join(box.root, name), content)
    if files:
        _repo_git(box, "add", "-A", "--", *files)
    with _environment(GIT_COMMITTER_DATE=_at(at)):
        _repo_git(box, "commit", "-q", "--allow-empty", "-m", "snapshot")
    return _repo_git(box, "rev-parse", "HEAD")


def _set_state(box: _Fixture, suite_head: Optional[str]) -> None:
    """Write state.json with the item's branch `unit` and this `suite_head`.

    Validates:  none — internal
    Fails with: OSError
    Invariants: replaces that file
    """
    _put(os.path.join(box.state, STATE_FILE),
         json.dumps({"items": {_ITEM: {"branch": "unit", "suite_head": suite_head}}}))


def _unit(tmp: str, change: Optional[Dict[str, Optional[str]]], cases: Sequence[str] = (),
          base: Optional[Dict[str, str]] = None, later: Sequence[Tuple[str, str]] = _PASSED,
          branch: bool = True, reason: str = "test") -> Tuple[_Fixture, str, str]:
    """A repository with a classified `reason` failure at the commit of `base`, then the events of
    `later` and a commit with `change` (None: no further commit). Returns (fixture, failed
    commit, passing commit). Without `branch` the failure has no commit.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`; does not run `sync`
    """
    box = _Fixture(tmp)
    _repo_git(box, "init", "-q")
    sha = _snapshot(box, dict(_COVERED if base is None else base))
    if branch:
        _repo_git(box, "branch", "unit", sha)
    _set_state(box, None)
    box.event(10, "gate-fail", source="gate-build")
    extra = ["--cases-dir", "evals"] if cases else []
    for case in cases:
        extra += ["--case", case]
    _expect(_classify(box, reason, *extra)[0], EXIT_OK)
    passed = sha if change is None else _snapshot(box, change)
    for position, (kind, source) in enumerate(later):
        box.event(20 + position, kind, "done" if kind == "pr-merge" else None, source=source)
    return box, sha, passed


def _judged(box: _Fixture, suite_head: Optional[str]) -> bool:
    """Set `suite_head`, run `sync` and tell whether the causes file has a `flaky` record.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: as sync
    """
    _set_state(box, suite_head)
    _expect(box.sync(), (EXIT_OK, "usage: 0 lines added\n", ""))
    return any(record["kind"] == "flaky" for record in _causes(box))


def _flaky_after(tmp: str, change: Optional[Dict[str, Optional[str]]],
                 cases: Sequence[str] = (), base: Optional[Dict[str, str]] = None) -> bool:
    """Whether the failure of _unit is judged flaky when `change` passes.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box, _, passed = _unit(tmp, change, cases, base)
    return _judged(box, passed)


def _case_flaky_same_commit(tmp: str) -> None:
    """A pass at the failed commit appends one `flaky` record with both commits; `sync` creates
    the causes file with a `start` record of the current time. The summary of the same `sync`
    shows the record. A `preflight` and a `nothing-ran` failure get one with their own reason.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box, sha, _ = _unit(tmp, None)
    path = os.path.join(box.state, CAUSES_FILE)
    before = _content(path)
    _expect(_judged(box, sha), True)
    after = _content(path)
    _expect(after.startswith(before), True)
    _expect("Flaky: 1" in _content(os.path.join(box.state, SUMMARY_FILE)), True)
    record = _causes(box)[-1]
    _expect(record, {
        "v": 1, "kind": "flaky", "ts": record["ts"], "item": _ITEM, "event_ts": _at(10),
        "reason": "test", "check": None, "class": "flaky", "sha": sha, "cases_dir": None,
        "cases": [], "passed_sha": sha})
    _expect(len(_causes(box)), 3)
    _expect(_judged(box, sha), True)
    _expect(_content(path), after)

    for reason in ("preflight", "nothing-ran"):
        box, sha, _ = _unit(tmp, None, reason=reason)
        _expect((reason, _judged(box, sha)), (reason, True))
        record = _causes(box)[-1]
        _expect((record["kind"], record["reason"], record["sha"], record["passed_sha"]),
                ("flaky", reason, sha, sha))

    box = _failed(tmp)
    earliest = _stamp(datetime.now(timezone.utc).timestamp())
    _expect(box.sync()[0], EXIT_OK)
    latest = _stamp(datetime.now(timezone.utc).timestamp())
    records = _causes(box)
    _expect([each["kind"] for each in records], ["start"])
    _expect(earliest <= str(records[0]["ts"]) <= latest, True)

    box, sha, _ = _unit(tmp, None)                      # a file that lost its `start` record
    path = os.path.join(box.state, CAUSES_FILE)
    _put(path, json.dumps(_causes(box)[-1]) + "\n")
    _expect(_judged(box, sha), True)
    _expect([each["kind"] for each in _causes(box)], ["failure", "start", "flaky"])


def _case_flaky_artifact_changes(tmp: str) -> None:
    """Changes only under specs/ and odd/ give `flaky`; a file moved from the code into specs/
    does not.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    _expect(_flaky_after(tmp, {"specs/x/spec.md": "a\n", "odd/map.md": "b\n"}), True)
    _expect(_flaky_after(tmp, {"src/free.py": None, "specs/free.py": "1\n"}), False)
    _expect(_flaky_after(tmp, {"specs/x.md": "a\n", "src/free.py": "2\n"}), False)


def _case_flaky_covered_case(tmp: str) -> None:
    """A declared change that no failed case covers gives `flaky`, as does one in another case's
    own folder; an exact entry, a folder entry or a file of the case's own folder does not, nor
    does one touched case of two, an undeclared path, a path that forces a full run or a helper
    folder of the cases folder.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    table = (
        ("src/free.py", ("a",), True), ("src/covered.py.bak", ("a",), True),
        ("src/covered.py", ("a",), False), ("lib/x.py", ("a",), False),
        ("evals/a/prompt.md", ("a",), False), ("other/b.py", ("a", "b"), False),
        ("src/free.py", ("a", "b"), True), ("evals/c/notes.md", ("a",), True),
        ("src/new.py", ("a",), False), ("evals/shared/data.txt", ("a",), False),
        ("agentic-backlog.yaml", ("a",), False), (".claude-plugin/plugin.json", ("a",), False),
    )
    for path, cases, expected in table:
        got = _flaky_after(tmp, {path: "2\n"}, cases)
        _expect((path, cases, got), (path, cases, expected))
    # A helper folder that becomes a case in the passing commit does not own its changes.
    promoted: Dict[str, Optional[str]] = {"evals/shared/data.txt": "2\n",
                                          "evals/shared/prompt.md": "s\n"}
    _expect(_flaky_after(tmp, promoted, ("a",)), False)


def _case_flaky_no_covers(tmp: str) -> None:
    """A case without a usable covers.txt at the passing commit stays `test-failed`; an entry
    that names nothing there makes it unusable.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    change: Dict[str, Optional[str]] = {"src/free.py": "2\n"}
    table = (
        ("src/covered.py\n", True), ("src/\n", False), ("lib/\nsrc/covered.py\n", False),
        ("src/covered.py\nsrc/gone.py\n", False), ("src/covered.py\nsrc\n", False),
        (None, False), ("", False), ("# only a comment\n", False),
        ("src/covered.py\n../x\n", False), ("/abs\n", False),
    )
    for content, expected in table:
        base = {"src/free.py": "1\n", "src/covered.py": "1\n", "evals/a/prompt.md": "a\n",
                "evals/c/prompt.md": "c\n", "evals/c/covers.txt": "src/free.py\n"}
        if content is not None:
            base["evals/a/covers.txt"] = content
        _expect((content, _flaky_after(tmp, change, ("a",), base)), (content, expected))
    _expect(_flaky_after(tmp, change, ("a", "no-such-case")), False)
    _expect(_flaky_after(tmp, change), False)          # no case name at all
    _expect(_flaky_after(tmp, {"evals/a/covers.txt": None, "src/free.py": "2\n"}, ("a",)), False)


def _case_flaky_not_judged(tmp: str) -> None:
    """No `flaky` record without a passing commit, a failed commit and a later build gate pass
    in the same unit, nor for a failure of a unit before the item's latest one or of a reason
    other than the gate's test run. Without a descendant `suite_head` the branch head passes, when
    it was committed before the newest build gate pass.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box, sha, _ = _unit(tmp, None)
    unrelated = _repo_git(box, "commit-tree", "-m", "other", sha + "^{tree}")  # same files
    late = _snapshot(box, {}, at=20)                      # at the time of the pass
    _repo_git(box, "branch", "-f", "unit", late)
    for head in (unrelated, None, "HEAD", "0" * 40):
        _expect((head, _judged(box, head)), (head, False))
    _expect(_judged(box, sha), True)                      # the control of this fixture

    for head in (None, "0" * 40):                         # a subset pass at the same commit
        box, sha, _ = _unit(tmp, None)
        _expect((head, _judged(box, head)), (head, True))
    box, sha, passed = _unit(tmp, {"specs/a.md": "a\n"})  # a subset pass after a specs commit
    _repo_git(box, "branch", "-f", "unit", passed)
    _expect(_judged(box, None), True)
    _expect(_causes(box)[-1]["passed_sha"], passed)
    box, sha, _ = _unit(tmp, None, later=_PASSED * 2)     # the newest pass, at 21, counts
    _repo_git(box, "branch", "-f", "unit", _snapshot(box, {}, at=20))
    _expect(_judged(box, None), True)

    box, _, passed = _unit(tmp, {"specs/a.md": "a\n"}, branch=False)
    _expect((_causes(box)[-1]["sha"], _judged(box, passed)), (None, False))
    merged = (("gate-pass", "gate-build"), ("pr-merge", "push-pr"))
    for later in ((), (("gate-pass", "gate-qga"),), (("gate-fail", "gate-build"),),
                  (("pr-merge", "push-pr"), ("gate-pass", "gate-build")),
                  merged + (("gate-pass", "gate-build"),)):     # suite_head is the next unit's
        box, sha, _ = _unit(tmp, None, later=later)
        _expect((later, _judged(box, sha)), (later, False))
    box, sha, _ = _unit(tmp, None, later=merged)          # no next unit yet: still the latest
    _expect(_judged(box, sha), True)
    box, sha, _ = _unit(tmp, None, later=())               # another `from` and reason
    box.event(11, "gate-fail", source="implement")
    _expect(_classify(box, "s1-tests")[0], EXIT_OK)
    box.event(20, "gate-pass", source="gate-build")
    _expect(_judged(box, sha), True)
    _expect([record["reason"] for record in _causes(box) if record["kind"] == "flaky"], ["test"])
    box, sha, _ = _unit(tmp, None, later=())               # a `build` failure is never judged
    box.event(11, "gate-fail", source="gate-build")
    _expect(_classify(box, "build")[0], EXIT_OK)
    box.event(20, "gate-pass", source="gate-build")
    _expect(_judged(box, sha), True)                       # the `test` one of the same unit
    _expect([record["reason"] for record in _causes(box) if record["kind"] == "flaky"], ["test"])


def _case_flaky_never_breaks_sync(tmp: str) -> None:
    """A causes file that is a link, or whose append fails, leaves the exit status and output of
    `sync` as they are without it.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`; restores append_lines
    """
    def box_with_run() -> Tuple[_Fixture, str]:
        """A judgeable failure and one finished stage run.

        Validates:  none — internal
        Fails with: AssertionError, OSError
        Invariants: writes only inside `tmp`
        """
        box, sha, _ = _unit(tmp, None)
        box.run("implement", 30, 100)
        _set_state(box, sha)
        return box, os.path.join(box.state, CAUSES_FILE)

    expected = (EXIT_OK, "usage: 1 lines added\n", "")
    twin, path = box_with_run()
    _expect((twin.sync(), len(_causes(twin))), (expected, 3))

    global FLAKY_BUDGET_S
    budget, FLAKY_BUDGET_S = FLAKY_BUDGET_S, 0              # no time left: not judged
    try:
        late, path = box_with_run()
        _expect((late.sync(), len(_causes(late))), (expected, 2))
    finally:
        FLAKY_BUDGET_S = budget

    box, path = box_with_run()
    target = os.path.join(box.root, "elsewhere")
    os.replace(path, target)
    os.symlink(target, path)
    before = _content(target)
    _expect(box.sync(), expected)
    _expect((os.path.islink(path), _content(target)), (True, before))
    _expect("Gate" in _content(os.path.join(box.state, SUMMARY_FILE)), False)

    global append_lines
    real = append_lines

    def refuse(target: str, lines: List[Dict[str, object]]) -> None:
        """An append that fails for the causes file only.

        Validates:  none — internal
        Fails with: OSError for the causes file
        Invariants: as append_lines otherwise
        """
        if os.path.basename(target) == CAUSES_FILE:
            raise OSError("short write")
        real(target, lines)

    box, path = box_with_run()
    before = _content(path)
    append_lines = refuse
    try:
        got = box.sync()
    finally:
        append_lines = real
    _expect((got, _content(path)), (expected, before))


def _recorded(at: float, reason: str, cause: Optional[str],
              item: str = _ITEM, check: Optional[int] = None) -> Dict[str, object]:
    """A failure record of the event at `at`.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    return _record(**{"kind": "failure", "ts": _at(at), "item": item, "event_ts": _at(at),
                      "reason": reason, "check": check, "class": cause})


def _flaked(at: float, item: str = _ITEM) -> Dict[str, object]:
    """A flaky record of the `test` failure at `at`.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    return _record(**{"kind": "flaky", "ts": _at(at), "item": item, "event_ts": _at(at),
                      "reason": "test", "class": "flaky", "sha": "a" * 40,
                      "passed_sha": "b" * 40})


def _gate_events(box: _Fixture, item: str, *events: Tuple[float, str, str]) -> None:
    """Gate events as (time, type, from).

    Validates:  none — internal
    Fails with: OSError
    Invariants: rewrites the event log
    """
    for at, kind, source in events:
        box.event(at, kind, item=item, source=source)


def _case_gate_summary(tmp: str) -> None:
    """The exact figures of two items, one without usage lines, the same from `sync` and
    `summary`; counted units without failures give a table without rows.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    _gate_events(box, _ITEM, (10, "gate-pass", "gate-build"), (20, "gate-fail", "gate-qga"))
    box.event(30, "stage-start", "fix-pass")
    _gate_events(box, _ITEM, (40, "gate-fail", "gate-build"), (50, "gate-fail", "gate-build"),
                 (60, "gate-fail", "gate-build"), (70, "gate-pass", "gate-build"),
                 (80, "gate-pass", "gate-qga"))
    box.event(90, "pr-merge", "done")
    _gate_events(box, _ITEM, (100, "gate-pass", "gate-build"), (110, "gate-pass", "gate-qga"))
    _gate_events(box, "other-item", (15, "gate-fail", "gate-build"),
                 (25, "gate-fail", "gate-build"), (35, "gate-fail", "gate-build"))
    records = [
        _record(kind="start", ts=_at(0)),
        _recorded(20, "qga", "contract-mismatch", check=4),     # 40: unrecorded
        _recorded(50, "test", "test-failed"), _flaked(50),
        _recorded(60, "infra", None),
        _recorded(15, "lint", "lint", "other-item"),
        _recorded(25, "build", "build", "other-item"),
        _recorded(35, "build", "build", "other-item")]
    append_lines(os.path.join(box.state, CAUSES_FILE), records)
    usage = os.path.join(box.state, USAGE_FILE)
    append_lines(usage, [_line(kind="stage", item=_ITEM, stage="fix-pass", tick=_TICK,
                               start=_at(30), duration_s=10, reasons=[])])
    expected = "\n".join((
        "# Usage summary", "", "Written by the usage-log helper. Do not edit.", "",
        "## demo-item", "",
        "| Stage | Agents | Input | Output | Cache read | Cache write | Duration "
        "| Command cost |",
        "|-------|--------|-------|--------|------------|-------------|----------"
        "|--------------|",
        "| fix-pass | n/a | n/a | n/a | n/a | n/a | 10 s | - |", "",
        "Model cost: n/a (not reported per message). Command cost: -.", "",
        "Gate: units 2, first pass 1, fix passes 1. Causes: contract-mismatch 1, "
        "unclassified 1; flaky 1.", "",
        "## other-item", "",
        "Gate: units 1, first pass 0, fix passes 0. Causes: build 2, lint 1; flaky 0.", "",
        "## Coordinator", "", "No coordinator data.", "",
        "Stages without data: 1", "",
        "## Gate causes", "",
        "First-pass yield: 1/3 units. Fix passes per unit: 0.33.", "",
        "| Class | Failures |",
        "|-------|----------|",
        "| build | 2 |",
        "| contract-mismatch | 1 |",
        "| lint | 1 |",
        "| unclassified | 1 |", "",
        "Flaky: 1")) + "\n"
    _expect(_invoke(["summary", "--usage", usage]), (EXIT_OK, expected, ""))
    _expect(box.sync(), (EXIT_OK, "usage: 0 lines added\n", ""))
    _expect(_content(os.path.join(box.state, SUMMARY_FILE)), expected)
    clean = render_summary([], [GateUnit(_ITEM, True, 0, [], 0)])
    _expect(clean.endswith(
        "First-pass yield: 1/1 units. Fix passes per unit: 0.00.\n\n"
        "| Class | Failures |\n|-------|----------|\n\nFlaky: 0\n"), True)


def _case_gate_summary_not_counted(tmp: str) -> None:
    """A unit that began before `start`, one with only `infra` failures and one that did not
    reach the verifier are not counted; without `start` nothing is. A fix pass alone is not a
    first pass; an `infra` failure alone is.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    _gate_events(box, "old-item", (10, "gate-pass", "gate-build"), (60, "gate-fail", "gate-qga"))
    _gate_events(box, "infra-item", (60, "gate-fail", "gate-build"))
    _gate_events(box, "open-item", (60, "gate-pass", "gate-build"))
    _gate_events(box, "new-item", (50, "gate-pass", "gate-qga"))    # at the time of `start`
    records = [_record(kind="start", ts=_at(50)), _record(kind="start", ts=_at(0)),
               _recorded(60, "infra", None, "infra-item")]
    events = read_events(os.path.join(box.state, EVENTS_FILE))
    _expect(gate_units(events, records), [GateUnit("new-item", True, 0, [], 0)])
    _expect(gate_units(events, records[2:]), [])

    box = _Fixture(tmp)                     # a fix pass alone, and an `infra` failure alone
    _gate_events(box, "fixed-item", (60, "gate-pass", "gate-qga"))
    box.event(61, "stage-start", "fix-pass", item="fixed-item")
    _gate_events(box, "retried-item", (60, "gate-fail", "gate-build"),
                 (70, "gate-pass", "gate-qga"))
    events = read_events(os.path.join(box.state, EVENTS_FILE))
    records = [_record(kind="start", ts=_at(0)), _recorded(60, "infra", None, "retried-item")]
    _expect(sorted(gate_units(events, records)),
            [GateUnit("fixed-item", False, 1, [], 0), GateUnit("retried-item", True, 0, [], 0)])


def _case_gate_summary_absent(tmp: str) -> None:
    """Without a causes file, or with a link or folder in its place, `summary` prints the text of
    the usage lines alone; a causes file without an event log has no units.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _Fixture(tmp)
    usage, path = (os.path.join(box.state, name) for name in (USAGE_FILE, CAUSES_FILE))
    append_lines(usage, [_line(kind="stage", item=_ITEM, stage="ci", tick=_TICK, start=_at(0),
                               reasons=[])])
    head = ["# Usage summary", "", "Written by the usage-log helper. Do not edit.", "",
            "## demo-item", "",
            "| Stage | Agents | Input | Output | Cache read | Cache write | Duration "
            "| Command cost |",
            "|-------|--------|-------|--------|------------|-------------|----------"
            "|--------------|",
            "| ci | n/a | n/a | n/a | n/a | n/a | n/a | - |", "",
            "Model cost: n/a (not reported per message). Command cost: -."]
    tail = ["", "## Coordinator", "", "No coordinator data.", "", "Stages without data: 1"]
    today = (EXIT_OK, "\n".join(head + tail) + "\n", "")
    argv = ["summary", "--usage", usage]
    box.event(10, "gate-fail", source="gate-build")
    _expect(_invoke(argv), today)
    target = os.path.join(box.root, "elsewhere")
    append_lines(target, [_record(kind="start", ts=_at(0))])
    os.symlink(target, path)
    _expect(_invoke(argv), today)
    os.remove(path)
    os.mkdir(path)
    _expect(_invoke(argv), today)
    os.rmdir(path)
    os.replace(target, path)
    os.remove(os.path.join(box.state, EVENTS_FILE))
    none = "\n".join(head + ["", "Gate: units 0, first pass 0, fix passes 0. Causes: none; "
                             "flaky 0."] + tail + ["", "## Gate causes", "",
                                                   "No gated units yet."]) + "\n"
    _expect(_invoke(argv), (EXIT_OK, none, ""))


def _case_gate_damaged_lines(tmp: str) -> None:
    """Broken JSON, wrong keys, values outside their rule and unhashable values are skipped by
    `summary`, `sync` and `classify`.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _failed(tmp)
    path = os.path.join(box.state, CAUSES_FILE)
    start = _record(kind="start", ts=_at(0))
    good, flaky = _recorded(10, "test", "test-failed"), _flaked(10)
    _expect((_valid_record(good), _valid_record(flaky)), (True, True))
    changed = [
        (good, key, value) for key, value in (
            ("v", 2), ("v", True), ("kind", "x"), ("kind", []), ("ts", "x"), ("item", "a/b"),
            ("item", {}), ("event_ts", None), ("reason", "zzz"), ("reason", {}), ("class", []),
            ("class", "lint"), ("check", 1), ("sha", "HEAD"), ("cases_dir", "../x"),
            ("cases_dir", "evals/"), ("cases", "a"), ("cases", [[]]), ("cases", ["a"]),
            ("passed_sha", "b" * 40))]
    changed += [(_recorded(10, "qga", "scope", check=1), key, value)
                for key, value in (("check", "1"), ("check", 5), ("check", []), ("class", {}))]
    changed += [(flaky, key, value) for key, value in (
        ("check", 1), ("reason", "build"), ("reason", "s1-tests"), ("sha", None),
        ("sha", "a" * 39),
        ("passed_sha", None), ("passed_sha", []), ("class", "test-failed"))]
    changed += [(start, key, value) for key, value in (("item", _ITEM), ("cases", ["a"]))]
    bad = [json.dumps({**record, key: value}) for record, key, value in changed]
    bad += ["not json", "{", "[]", "{}", "[" * 100_000, json.dumps({**good, "extra": 1}),
            json.dumps({key: value for key, value in good.items() if key != "cases"})]
    _put(path, "\n".join([json.dumps(start), *bad]) + "\n")
    _expect(read_records(path), [start])

    usage = os.path.join(box.state, USAGE_FILE)
    _put(usage, "")
    code, out, err = _invoke(["summary", "--usage", usage])
    _expect((code, err), (EXIT_OK, ""))
    _expect("Causes: unclassified 1; flaky 0." in out, True)
    before = _content(path)
    _expect(box.sync(), (EXIT_OK, "usage: 0 lines added\n", ""))
    _expect((_content(path), _content(os.path.join(box.state, SUMMARY_FILE))), (before, out))
    _expect(_classify(box, "build")[:2], (EXIT_OK, "gate cause: build (attempt 1)\n"))
    _expect([record["reason"] for record in read_records(path)], [None, "build"])


def _records(box: _Fixture, *runs: Tuple[str, int, int, int]) -> None:
    """Write the command record: (name, start, end, exit), times in seconds after _BASE.

    Validates:  none — internal
    Fails with: OSError
    Invariants: writes only inside the fixture
    """
    _put(os.path.join(box.state, "gate", f"{_ITEM}-commands.jsonl"), "".join(
        json.dumps({"name": name, "start": _stamp(_BASE + start), "end": _stamp(_BASE + end),
                    "exit": status}) + "\n" for name, start, end, status in runs))


def _case_record_one_run(tmp: str) -> None:
    """A recorded command has its name, cost, duration, runs and exit.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _gate_box(tmp, [_said(20, "m1")])
    _records(box, ("test", 20, 30, 0))
    _log(box, "test", "x · $1.50\n", 30)
    _expect(_commands(box), [("test", 1.5, "command-log", 1, 10, 0, [])])


def _case_record_two_runs(tmp: str) -> None:
    """Two recorded runs in one window: durations summed, log overwritten.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _gate_box(tmp, [_said(20, "m1")])
    _records(box, ("test", 20, 30, 0), ("test", 40, 45, 1))
    _log(box, "test", "x · $1.00\n", 45)
    _expect(_commands(box), [("test", None, None, 2, 15, None, ["log overwritten"])])


def _case_record_other_window(tmp: str) -> None:
    """A recorded run outside the window is not counted.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _gate_box(tmp, [_said(20, "m1")])
    _records(box, ("test", 200, 210, 0))
    _expect(_commands(box), [])


def _case_record_bash_first(tmp: str) -> None:
    """A `Bash` call and a record for one name: only the call counts.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _gate_box(tmp, [_said(20, "m1", _gate("test")), _result(30, "g1")])
    _records(box, ("test", 50, 70, 1))
    _log(box, "test", "x · $1.00\n", 30)
    _expect(_commands(box), [("test", 1.0, "command-log", 1, 10, 0, [])])


def _case_record_damaged(tmp: str) -> None:
    """Damaged lines, no file, an unreadable one and a folder in its place give no line.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    good = {"name": "test", "start": _stamp(_BASE + 20), "end": _stamp(_BASE + 30), "exit": 0}
    damaged = ["junk", "[1]", json.dumps({**good, "more": 1}), json.dumps({**good, "exit": True}),
               json.dumps({**good, "exit": "0"}), json.dumps({**good, "start": "yesterday"}),
               json.dumps({**good, "end": _stamp(_BASE + 10)}),
               json.dumps({key: value for key, value in good.items() if key != "end"}),
               json.dumps({**good, "end": "later"}), json.dumps({**good, "exit": -1}),
               json.dumps({**good, "exit": 256}),
               *(json.dumps({**good, key: str(good[key]).replace("Z", "+00:00")})   # ISO, not the
                 for key in ("start", "end"))]                                  # persisted form
    box = _gate_box(tmp, [_said(20, "m1")])
    _put(os.path.join(box.state, "gate", f"{_ITEM}-commands.jsonl"), "\n".join(damaged) + "\n")
    _expect(_commands(box), [])
    _expect(_commands(_gate_box(tmp, [_said(20, "m1")])), [])
    folder = _gate_box(tmp, [_said(20, "m1")])
    os.makedirs(os.path.join(folder.state, "gate", f"{_ITEM}-commands.jsonl"))
    _expect(_commands(folder), [])
    locked = _gate_box(tmp, [_said(20, "m1")])
    _records(locked, ("test", 20, 30, 0))

    def refuse(path: str) -> Iterator[str]:
        """_lines that cannot open the command record.

        Validates:  none — internal
        Fails with: PermissionError for the record
        Invariants: read-only
        """
        if path.endswith("-commands.jsonl"):
            raise PermissionError("denied")
        return real(path)

    global _lines
    real, _lines = _lines, refuse
    try:
        _expect(_commands(locked), [])
    finally:
        _lines = real


def _case_record_order(tmp: str) -> None:
    """The recorded runs of one name are sorted by their start, whatever the file order.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _gate_box(tmp, [_said(20, "m1")])
    _records(box, ("test", 40, 45, 0), ("test", 20, 30, 0))
    root = os.path.dirname(box.state)
    _expect([call.at - _BASE for call in _recorded_calls(root, _ITEM, "test")], [20, 40])


def _case_record_reused(tmp: str) -> None:
    """A reused suite with recorded build and lint runs; a recorded test run wins over it.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    box = _gate_box(tmp, [_said(20, "m1")])
    _records(box, ("build", 20, 25, 0), ("lint", 26, 29, 0))
    _put(os.path.join(box.state, "reports", _ITEM + ".md"),
         f"Suite reused: {'a' * 40} (gate head x) - 1\n")
    _expect([row[:4] for row in _commands(box)],
            [("build", None, None, 1), ("lint", None, None, 1), ("test", 0, "reused", 0)])
    ran = _gate_box(tmp, [_said(20, "m1")])
    _records(ran, ("test", 20, 25, 0))
    _put(os.path.join(ran.state, "reports", _ITEM + ".md"),
         f"Suite reused: {'a' * 40} (gate head x) - 1\n")
    _expect([(row[0], row[2], row[3]) for row in _commands(ran)], [("test", None, 1)])


_CASES: Tuple[Tuple[str, Callable[[str], None]], ...] = (
    ("totals-once-per-message", _case_totals_once_per_message),
    ("totals-depth-3", _case_totals_depth_3),
    ("totals-compaction", _case_totals_compaction),
    ("workers-kept-apart", _case_workers_kept_apart),
    ("worker-not-split", _case_worker_not_split),
    ("worker-unfinished", _case_worker_unfinished),
    ("fix-pass-attempt", _case_fix_pass_attempt),
    ("overlapping-windows", _case_overlapping_windows),
    ("coordinator-loop-turns", _case_coordinator_loop_turns),
    ("coordinator-human-turn", _case_coordinator_human_turn),
    ("coordinator-next-tick", _case_coordinator_next_tick),
    ("coordinator-open-stage", _case_coordinator_open_stage),
    ("no-event-log", _case_no_event_log),
    ("stage-not-finished", _case_stage_not_finished),
    ("no-end-time", _case_no_end_time),
    ("log-overwritten", _case_log_overwritten),
    ("record-one-run", _case_record_one_run),
    ("record-two-runs", _case_record_two_runs),
    ("record-other-window", _case_record_other_window),
    ("record-bash-first", _case_record_bash_first),
    ("record-damaged", _case_record_damaged),
    ("record-order", _case_record_order),
    ("record-reused", _case_record_reused),
    ("message-in-two-files", _case_message_in_two_files),
    ("second-sync", _case_second_sync),
    ("unknown-format", _case_unknown_format),
    ("no-transcript", _case_no_transcript),
    ("running-tick-session", _case_running_tick),
    ("earlier-session", _case_earlier_session),
    ("malformed-lines", _case_malformed_lines),
    ("cost-sum", _case_cost_sum),
    ("cost-no-match", _case_cost_no_match),
    ("cost-invalid-pattern", _case_cost_invalid_pattern),
    ("cost-bad-value", _case_cost_bad_value),
    ("suite-reused", _case_suite_reused),
    ("worker-delivery-lines", _case_worker_delivery_lines),
    ("infra-retry", _case_infra_retry),
    ("open-run-dropped", _case_open_run_dropped),
    ("input-handling", _case_input_handling),
    ("compaction-by-agent", _case_compaction_by_agent),
    ("session-earliest-wins", _case_session_earliest_wins),
    ("suite-reused-other-stage", _case_suite_reused_other_stage),
    ("suite-reused-stale-line", _case_suite_reused_stale_line),
    ("command-not-found", _case_command_not_found),
    ("background-command", _case_background_command),
    ("gate-capture-lines", _case_gate_capture_lines),
    ("coordinator-local-commands", _case_coordinator_local_commands),
    ("coordinator-interrupted-tool", _case_coordinator_interrupted_tool),
    ("coordinator-compaction-summary", _case_coordinator_compaction_summary),
    ("coordinator-turn-markers", _case_coordinator_turn_markers),
    ("coordinator-other-session", _case_coordinator_other_session),
    ("session-fallback", _case_session_fallback),
    ("session-lookup-once", _case_session_lookup_once),
    ("gate-without-stage-events", _case_gate_without_stage_events),
    ("worker-failed-launch", _case_worker_failed_launch),
    ("worker-retried", _case_worker_retried),
    ("worker-relaunched-run", _case_worker_relaunched_run),
    ("blocked-run-not-scanned", _case_blocked_run_not_scanned),
    ("delivery-fix-pass", _case_delivery_fix_pass),
    ("delivery-result-untied", _case_delivery_result_untied),
    ("delivery-none-reason", _case_delivery_none_reason),
    ("gate-exit-unknown", _case_gate_exit_unknown),
    ("gate-shared-call", _case_gate_shared_call),
    ("summary-text", _case_summary_text),
    ("summary-partial-null", _case_summary_partial_null),
    ("privacy", _case_privacy),
    ("not-regular-file", _case_not_regular_file),
    ("usage-errors", _case_usage_errors),
    ("default-transcript-folder", _case_default_transcript_folder),
    ("self-test-failure", _case_self_test_failure),
    ("classify-reasons", _case_classify_reasons),
    ("classify-qga-tags", _case_classify_qga_tags),
    ("classify-qga-unparsed", _case_classify_qga_unparsed),
    ("classify-picks-event", _case_classify_picks_event),
    ("classify-twice", _case_classify_twice),
    ("classify-commit", _case_classify_commit),
    ("classify-start-record", _case_classify_start_record),
    ("classify-rejected", _case_classify_rejected),
    ("classify-usage-errors", _case_classify_usage_errors),
    ("classify-privacy", _case_classify_privacy),
    ("flaky-same-commit", _case_flaky_same_commit),
    ("flaky-artifact-changes", _case_flaky_artifact_changes),
    ("flaky-covered-case", _case_flaky_covered_case),
    ("flaky-no-covers", _case_flaky_no_covers),
    ("flaky-not-judged", _case_flaky_not_judged),
    ("flaky-never-breaks-sync", _case_flaky_never_breaks_sync),
    ("gate-summary", _case_gate_summary),
    ("gate-summary-not-counted", _case_gate_summary_not_counted),
    ("gate-summary-absent", _case_gate_summary_absent),
    ("gate-damaged-lines", _case_gate_damaged_lines),
)


def self_test() -> int:
    """Run every case in a temporary directory, without the user's transcripts, session id or
    git config.

    Validates:  none
    Fails with: never raises; an exception in a case is a failed case, exit 1
    Invariants: writes only inside a TemporaryDirectory; restores the environment
    """
    failed = 0
    with tempfile.TemporaryDirectory() as folder:
        tmp = os.path.realpath(folder)
        with _environment(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", HOME=tmp,
                          XDG_CONFIG_HOME=tmp, CLAUDE_CONFIG_DIR=os.path.join(tmp, "config"),
                          CLAUDE_CODE_SESSION_ID=None, GIT_DIR=None, GIT_WORK_TREE=None,
                          GIT_INDEX_FILE=None):
            for case_id, case in _CASES:
                try:
                    case(tmp)
                except Exception as error:  # a broken case must not stop the others
                    failed += 1
                    print(f"{case_id}: FAILED {' '.join(str(error).split())[:600]}")
                else:
                    print(f"{case_id}: ok")
    print(f"cases: {len(_CASES)}, failed: {failed}")
    return 1 if failed else 0


# ---------------------------------------------------------------- command line


def _directory(value: str) -> str:
    """argparse type of --root.

    Validates:  value -> an existing directory
    Fails with: argparse.ArgumentTypeError (exit 2)
    Invariants: pure apart from the file system check
    """
    if not os.path.isdir(value):
        raise argparse.ArgumentTypeError("not an existing directory")
    return value


def _tick(value: str) -> str:
    """argparse type of --close-tick.

    Validates:  value -> \\d{8}T\\d{6}Z-\\d+ in ASCII, with a real date
    Fails with: argparse.ArgumentTypeError (exit 2)
    Invariants: pure
    """
    if _tick_time(value) is None:
        raise argparse.ArgumentTypeError("not a tick id")
    return value


def _name(value: str) -> str:
    """argparse type of --item and --case.

    Validates:  value -> ITEM_RE (fullmatch)
    Fails with: argparse.ArgumentTypeError (exit 2)
    Invariants: pure
    """
    if not ITEM_RE.fullmatch(value):
        raise argparse.ArgumentTypeError("not an item or case name")
    return value


def _cases_dir(value: str) -> str:
    """argparse type of --cases-dir; the result has no trailing "/".

    Validates:  value -> _valid_entry() after one trailing "/" is removed, and no second one
    Fails with: argparse.ArgumentTypeError (exit 2)
    Invariants: pure
    """
    folder = value[:-1] if value.endswith("/") else value
    if folder.endswith("/") or not _valid_entry(folder):
        raise argparse.ArgumentTypeError("not a relative folder")
    return folder


def _read_stdin(limit: int) -> str:
    """At most `limit` of stdin as text.

    Validates:  none — any content; an undecodable byte becomes U+FFFD
    Fails with: OSError
    Invariants: reads at most `limit` bytes; a closed stdin is empty
    """
    stream = getattr(sys.stdin, "buffer", None)
    if stream is not None:
        data = stream.read(limit)
    else:  # a closed stdin, or the text stream of the self-test
        data = b"" if sys.stdin is None else sys.stdin.read(limit).encode("utf-8")
    return data.decode("utf-8", errors="replace")


def main(argv: Optional[List[str]] = None) -> int:
    """Entry point. Subcommands `sync` (cost pattern on stdin), `summary`, `classify` (FAIL rows
    on stdin) and `self-test`.

    Validates:  argv -> argparse, --root a directory, --close-tick a tick id, --item and --case
                ITEM_RE, --reason one of CAUSE_REASONS, --cases-dir a relative folder, --case
                only with --cases-dir; stdin (sync) -> at most MAX_PATTERN_CHARS are read, one
                trailing newline is stripped; stdin (classify, reason qga only) -> at most
                MAX_ROWS_CHARS are read
    Fails with: 1 failed self-test | 2 usage (SystemExit) | 3 Rejected | 4 OSError; 3 and 4
                print `usage: error <reason>` without a path
    Invariants: no traceback for any input data
    """
    parser = argparse.ArgumentParser(prog="agentic_usage.py",
                                     description="Writer of the agentic-backlog usage log.")
    commands = parser.add_subparsers(dest="cmd", required=True)
    command = commands.add_parser("sync", help="append the missing lines (cost pattern on stdin)")
    command.add_argument("--root", required=True, type=_directory)
    command.add_argument("--close-tick", type=_tick)
    command.add_argument("--transcripts")
    command = commands.add_parser("summary", help="print the summary of a usage file")
    command.add_argument("--usage", required=True)
    command = commands.add_parser("classify",
                                  help="record the cause of a gate failure (FAIL rows on stdin)")
    command.add_argument("--root", required=True, type=_directory)
    command.add_argument("--item", required=True, type=_name)
    command.add_argument("--reason", required=True, choices=CAUSE_REASONS)
    command.add_argument("--cases-dir", type=_cases_dir)
    command.add_argument("--case", action="append", default=[], type=_name, dest="cases")
    commands.add_parser("self-test", help="run the built-in cases")
    args = parser.parse_args(argv)
    if args.cmd == "self-test":
        return self_test()
    if args.cmd == "classify" and args.cases and args.cases_dir is None:
        parser.error("--case needs --cases-dir")
    try:
        if args.cmd == "summary":
            return summary(args.usage)
        if args.cmd == "classify":
            failure = Failure(args.item, args.reason, args.cases_dir,
                              list(dict.fromkeys(args.cases)))
            rows = _read_stdin(MAX_ROWS_CHARS) if args.reason == "qga" else ""
            return classify(args.root, failure, rows)
        pattern = _read_stdin(MAX_PATTERN_CHARS)
        if pattern.endswith("\n"):
            pattern = pattern[:-1]
        return sync(args.root, args.close_tick, args.transcripts, pattern)
    except Rejected as error:
        print(f"usage: error {error}")
        return EXIT_REJECTED
    except OSError as error:
        print(f"usage: error {error.strerror or 'i/o failure'}")
        return EXIT_IO


if __name__ == "__main__":
    sys.exit(main())
