#!/usr/bin/env python3
"""agentic_usage.py — the only writer of the agentic-backlog usage log.

Usage:
  python3 -I -B agentic_usage.py sync --root <repo root> [--close-tick <tick>] \
      [--transcripts <dir>] <<'EOF'
  <usage.command_cost pattern, or empty>
  EOF
  python3 -I -B agentic_usage.py summary --usage <usage.jsonl>
  python3 -I -B agentic_usage.py self-test

`sync` derives the lines of `.agentic-backlog/usage.jsonl` from files that machines wrote: the
event log (which stage runs exist, their times and tick), the Claude Code transcripts (tokens,
agents and commands), the stage commits of a unit branch and the gate logs (command cost). It
appends the lines that are not yet in the file, rewrites `.agentic-backlog/usage-summary.md` and
prints `usage: <n> lines added`. `--close-tick` also writes the coordinator line of that tick.
`summary` prints that summary for a usage file and writes nothing.

Exit codes: 0 done, also with degraded lines; 1 a failed self-test case; 2 usage error
(argparse); 3 an existing event, usage or summary file is not a regular file; 4 I/O error. 3 and
4 print `usage: error <reason>`.
Standard library only; Python >= 3.8. Format: references/usage-log.md.
Spec: specs/usage-log/spec.md.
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

# The next six are literal tuples: lint reads them with ast.literal_eval.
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


class Rejected(Exception):
    """An existing file that `sync` refuses (exit 3); str(exc) is the reason, without a path."""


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
    command = ["git", "-C", root, "log", "--max-count=200", "--format=%ct%x09%s", branch, "--"]
    try:
        done = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, timeout=GIT_TIMEOUT_S, check=False)
    except (OSError, ValueError, subprocess.SubprocessError):  # the caller: `stage not split`
        return []
    if done.returncode != 0:
        return []
    subject_re = re.compile(r"([A-Za-z]+)\(" + re.escape(item) + r"\)!?: (.*)")
    commits: List[Tuple[float, str]] = []
    for line in done.stdout.decode("utf-8", errors="replace").split("\n"):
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


def _gate_lines(run: Run, session: Session, root: str, report: str,
                pattern: Optional["re.Pattern[str]"], invalid: bool) -> List[Dict[str, object]]:
    """The gate command lines of a run: the `Bash` calls of any thread that redirect to
    the item's gate logs, and a `test` line for a reused suite. A call that writes several gate
    logs has no end of its own.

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
        path = os.path.join(root, *log.split("/"))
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


def render_summary(lines: List[Dict[str, object]]) -> str:
    """The text of usage-summary.md, a pure function of the lines. A line with a value outside its
    rule is left out. Layout: references/usage-log.md.

    Validates:  lines -> objects with exactly LINE_KEYS; values are checked here
    Fails with: never fails
    Invariants: pure; holds only items, stage names and numbers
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
    """Append the missing usage lines, rewrite the summary and print `usage: <n> lines added`.
    `pattern` is the command cost pattern; an invalid one prints a `config:` line on stderr.

    Validates:  events.jsonl, usage.jsonl and usage-summary.md, when they exist -> regular files;
                root and close_tick are validated by main; pattern by compile_cost
    Fails with: Rejected (a file is not regular) | OSError (event log, usage or summary file)
    Invariants: at most one append write; writes only usage.jsonl and usage-summary.md;
                no event log -> 0 lines, nothing written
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
        added = _new_lines(root, read_events(events_path), existing,
                           transcripts or _transcript_folder(root), close_tick, cost,
                           why is not None)
        append_lines(usage_path, added)
        if existing or added:
            _write_summary(summary_path, render_summary(existing + added), bool(added))
    print(f"usage: {len(added)} lines added")
    return EXIT_OK


def summary(usage: str) -> int:
    """Print the summary of a usage file.

    Validates:  usage -> a regular file (lstat)
    Fails with: Rejected (not regular) | OSError (missing or unreadable)
    Invariants: stdout is exactly render_summary(); writes no file
    """
    if not stat.S_ISREG(os.lstat(usage).st_mode):
        raise Rejected(f"{os.path.basename(usage)} is not a regular file")
    sys.stdout.write(render_summary(_existing_lines(usage)))
    return EXIT_OK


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
        "## Coordinator", "",
        "| Ticks | Input | Output | Cache read | Cache write | Duration |",
        "|-------|-------|--------|------------|-------------|----------|",
        "| 1 | 1 | 0 | 0 | 0 | 5 s |", "",
        "Stages without data: 0")) + "\n"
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


def main(argv: Optional[List[str]] = None) -> int:
    """Entry point. Subcommands `sync` (cost pattern on stdin), `summary` and `self-test`.

    Validates:  argv -> argparse, --root a directory, --close-tick a tick id; stdin (sync only)
                -> at most MAX_PATTERN_CHARS are read, one trailing newline is stripped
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
    commands.add_parser("self-test", help="run the built-in cases")
    args = parser.parse_args(argv)
    if args.cmd == "self-test":
        return self_test()
    try:
        if args.cmd == "summary":
            return summary(args.usage)
        stream = getattr(sys.stdin, "buffer", None)
        if stream is not None:
            data = stream.read(MAX_PATTERN_CHARS)
        else:  # a closed stdin, or the text stream of the self-test
            data = b"" if sys.stdin is None else sys.stdin.read(MAX_PATTERN_CHARS).encode("utf-8")
        pattern = data.decode("utf-8", errors="replace")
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
