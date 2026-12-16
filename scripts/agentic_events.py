#!/usr/bin/env python3
"""agentic_events.py — the only writer of the agentic-backlog event log.

Usage:
  python3 -I -B agentic_events.py append --file <path> --item <id> --type <type> \
      --from <value|-> --to <value|-> --ref <value|-> --tick <tick id> [--clip] <<'EOF'
  <summary, one line>
  EOF
  python3 -I -B agentic_events.py schema

'-' means null. The summary is read from stdin; one trailing newline is stripped.
With --clip, control characters become spaces and a summary over 200 characters
is cut to 199 + '…' before validation.
Exit codes: 0 appended one line / printed the schema; 2 usage error (argparse);
3 rejected, nothing written (stderr 'rejected: <reason>'); 4 I/O error
(stderr 'io error: <message>'). Schema reference: references/event-log.md.
Standard library only; Python >= 3.8.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from typing import BinaryIO, Dict, List, Optional, Set, Tuple

# Cell-grammar tokens (spec §3.2): ANY_STATUS / ANY_STAGE / ANY_SOURCE / ANY_REASON
# expand to the whole vocabulary; None is JSON null; any other string is a literal value.
ANY_STATUS = "<status>"
ANY_STAGE = "<stage>"
ANY_SOURCE = "<source>"
ANY_REASON = "<reason>"

STATUSES: Tuple[str, ...] = (
    "ready", "triaged", "in-progress", "in-review", "done", "blocked", "needs-input", "split",
)
STAGES: Tuple[str, ...] = (
    "spec", "map", "refine", "deliver", "implement", "fix-pass", "gate-build", "gate-qga", "push-pr", "ci",
)
# Decision sources (Advisor Consultation Protocol) and needs-human reasons.
# Statuses must stay disjoint from Stages, Sources and Reasons (lint check 9).
SOURCES: Tuple[str, ...] = ("advisor-reviewed", "self-decided", "from-input", "from-evidence")
REASONS: Tuple[str, ...] = (
    "assumption", "deviation", "self-decided", "known-issue", "inline-roles", "manual-step",
)

Token = Optional[str]
# type -> (from tokens, to tokens, status_carrying). Must equal the table in
# references/event-log.md; lint check 9 compares them.
TYPES: Dict[str, Tuple[Tuple[Token, ...], Tuple[Token, ...], bool]] = {
    "transition": ((ANY_STATUS, None), (ANY_STATUS,), True),
    "stage-start": ((ANY_STAGE, None), (ANY_STAGE,), False),
    "stage-end": ((ANY_STAGE,), (None,), False),
    "gate-pass": (("gate-build", "gate-qga"), (None,), False),
    "gate-fail": (("implement", "deliver", "fix-pass", "gate-build", "gate-qga", "ci"), (None,), False),
    "pr-open": (("in-progress", "blocked"), ("in-review",), True),
    "pr-push": (("in-review",), ("in-review",), True),
    "pr-merge": (("in-review",), ("done", "triaged"), True),
    "block": ((ANY_STATUS,), ("blocked",), True),
    "unblock": (("blocked", "needs-input"), (ANY_STATUS,), True),
    "relaunch": ((ANY_STAGE,), (ANY_STAGE,), False),
    "infra-retry": ((ANY_STAGE,), (ANY_STAGE,), False),
    "decision": ((ANY_STAGE, None), (ANY_SOURCE,), False),
    "needs-human": ((None,), (ANY_REASON,), False),
}

EVENT_KEYS: Tuple[str, ...] = ("ts", "item", "type", "from", "to", "ref", "summary", "tick")
ITEM_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")      # fullmatch
TICK_RE = re.compile(r"\d{8}T\d{6}Z-\d+", re.ASCII)          # fullmatch; ASCII digits only
SUMMARY_MAX = 200
CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]")
EXIT_OK, EXIT_USAGE, EXIT_REJECTED, EXIT_IO = 0, 2, 3, 4


class Rejected(Exception):
    """A validation rejection; str(exc) is the reason after 'rejected: '."""


def expand(tokens: Tuple[Token, ...]) -> Set[Optional[str]]:
    """Expand cell-grammar tokens into the allowed value set: ANY_STATUS,
    ANY_STAGE, ANY_SOURCE and ANY_REASON expand to their vocabulary.

    Validates:  none — internal, tokens come from TYPES
    Fails with: never fails
    Invariants: pure
    """
    allowed: Set[Optional[str]] = set()
    for token in tokens:
        if token == ANY_STATUS:
            allowed.update(STATUSES)
        elif token == ANY_STAGE:
            allowed.update(STAGES)
        elif token == ANY_SOURCE:
            allowed.update(SOURCES)
        elif token == ANY_REASON:
            allowed.update(REASONS)
        else:
            allowed.add(token)
    return allowed


def _sorted_cell(tokens: Tuple[Token, ...]) -> List[Optional[str]]:
    """Allowed strings sorted ascending, then None last when allowed."""
    allowed = expand(tokens)
    cell: List[Optional[str]] = sorted(v for v in allowed if v is not None)
    if None in allowed:
        cell.append(None)
    return cell


def schema() -> Dict[str, object]:
    """The schema as printed by `schema`: {"types": {t: {"from": [...],
    "to": [...], "status_carrying": bool}}, "statuses": [...], "stages": [...]}.
    Each from/to list holds the allowed strings sorted ascending, then null
    last when the type allows it. Sources and reasons appear only as the
    expanded from/to lists of the rows that use them; the keys stay types,
    statuses, stages.

    Validates:  none — no input
    Fails with: never fails
    Invariants: pure; the same output on every call; exactly the keys types, statuses, stages
    """
    types: Dict[str, object] = {}
    for name, (from_tokens, to_tokens, status_carrying) in TYPES.items():
        types[name] = {
            "from": _sorted_cell(from_tokens),
            "to": _sorted_cell(to_tokens),
            "status_carrying": status_carrying,
        }
    return {"types": types, "statuses": list(STATUSES), "stages": list(STAGES)}


def read_summary(stream: BinaryIO) -> str:
    """Read stdin bytes, decode UTF-8 (errors='replace': an invalid byte becomes
    U+FFFD and is stored, not rejected), strip exactly one trailing '\\n'.

    Validates:  none — the result is validated by validate()
    Fails with: OSError on a read failure (main() maps it to exit 4)
    Invariants: never strips more than one newline; never strips spaces
    """
    text = stream.read().decode("utf-8", errors="replace")
    if text.endswith("\n"):
        text = text[:-1]
    return text


def clip(summary: str) -> str:
    """Replace every character matching CONTROL_RE with a space, then, if the
    result is longer than SUMMARY_MAX characters, keep the first
    SUMMARY_MAX - 1 characters and append '…' (U+2026).

    Validates:  none — the result is validated by validate()
    Fails with: never fails
    Invariants: pure; len(result) <= SUMMARY_MAX when len(summary) >= 1;
                an empty string stays empty
    """
    text = CONTROL_RE.sub(" ", summary)
    if len(text) > SUMMARY_MAX:
        text = text[:SUMMARY_MAX - 1] + "…"
    return text


def _show(value: Optional[str]) -> str:
    return "null" if value is None else value


def validate(item: str, type_name: str, from_v: Optional[str], to_v: Optional[str],
             summary: str, tick: str) -> None:
    """Validate one event, in this order (the first failure wins):
    item, tick, type, both-null, from, to, summary (empty, control char, length).

    Validates:  item → ITEM_RE fullmatch; tick → TICK_RE fullmatch;
                type_name → a key of TYPES; from_v/to_v → not both None, each in
                expand() of its cell; summary → 1..SUMMARY_MAX chars, no char in
                U+0000–U+001F or U+007F
    Fails with: Rejected("bad item <v>") | Rejected("bad tick <v>") |
                Rejected("unknown type <t>") | Rejected("both from and to are null") |
                Rejected("from <v> not allowed for <t>") | Rejected("to <v> not allowed for <t>") |
                Rejected("empty summary") | Rejected("summary has a control character") |
                Rejected("summary longer than 200")
                (<v> for a null from/to is the word 'null')
    Invariants: pure; no I/O
    """
    if not ITEM_RE.fullmatch(item):
        raise Rejected("bad item %s" % item)
    if not TICK_RE.fullmatch(tick):
        raise Rejected("bad tick %s" % tick)
    if type_name not in TYPES:
        raise Rejected("unknown type %s" % type_name)
    if from_v is None and to_v is None:
        raise Rejected("both from and to are null")
    from_tokens, to_tokens, _ = TYPES[type_name]
    if from_v not in expand(from_tokens):
        raise Rejected("from %s not allowed for %s" % (_show(from_v), type_name))
    if to_v not in expand(to_tokens):
        raise Rejected("to %s not allowed for %s" % (_show(to_v), type_name))
    if summary == "":
        raise Rejected("empty summary")
    if CONTROL_RE.search(summary):
        raise Rejected("summary has a control character")
    if len(summary) > SUMMARY_MAX:
        raise Rejected("summary longer than %d" % SUMMARY_MAX)


def build_event(item: str, type_name: str, from_v: Optional[str], to_v: Optional[str],
                ref: Optional[str], summary: str, tick: str) -> Dict[str, Optional[str]]:
    """The event dict, keys in EVENT_KEYS order, `ts` = now in UTC as
    '%Y-%m-%dT%H:%M:%SZ' (datetime.now(timezone.utc)).

    Validates:  none — internal, inputs validated by validate()
    Fails with: never fails
    Invariants: exactly the 8 keys, in order
    """
    values: Dict[str, Optional[str]] = {
        "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "item": item,
        "type": type_name,
        "from": from_v,
        "to": to_v,
        "ref": ref,
        "summary": summary,
        "tick": tick,
    }
    return {key: values[key] for key in EVENT_KEYS}


def append_line(path: str, line: str) -> None:
    """Append `line` + '\\n' with ONE write() on a file opened in append mode
    (encoding utf-8). If the file exists, is non-empty and its last byte is not
    '\\n', the written data starts with '\\n' (truncated-line repair). Never
    creates the parent directory.

    Validates:  none — internal, line built by build_event + json.dumps
    Fails with: OSError (missing directory, permission, disk full) → main() exit 4
    Invariants: at most one write() call on the log; nothing else is touched
    """
    prefix = ""
    if os.path.exists(path):
        with open(path, "rb") as probe:
            probe.seek(0, os.SEEK_END)
            if probe.tell() > 0:
                probe.seek(-1, os.SEEK_END)
                if probe.read(1) != b"\n":
                    prefix = "\n"
    with open(path, "a", encoding="utf-8", newline="\n") as fh:
        fh.write(prefix + line + "\n")


def _null(value: str) -> Optional[str]:
    """Map the command-line '-' to None."""
    return None if value == "-" else value


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agentic_events.py",
        description="Writer of the agentic-backlog event log.",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)
    app = sub.add_parser("append", help="validate and append one event (summary on stdin)")
    app.add_argument("--file", required=True)
    app.add_argument("--item", required=True)
    app.add_argument("--type", required=True, dest="type_name")
    app.add_argument("--from", required=True, dest="from_v")
    app.add_argument("--to", required=True, dest="to_v")
    app.add_argument("--ref", required=True)
    app.add_argument("--tick", required=True)
    app.add_argument("--clip", action="store_true",
                     help="replace control characters with spaces and cut the summary to 200 characters")
    sub.add_parser("schema", help="print the schema as one JSON document")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    """Entry point. Subcommands `append` and `schema` (argparse, subparsers
    required). Returns the exit code; prints 'rejected: <reason>' or
    'io error: <message>' on stderr. With --clip, the summary is clip()ped after
    it is read and before validate().

    Validates:  argv → argparse (missing/unknown option → SystemExit(2));
                append values → validate()
    Fails with: 2 usage | 3 Rejected (nothing written) | 4 OSError
    Invariants: exit 0 for `append` means exactly one line was appended and
                stdout is empty; any non-zero exit means the log is unchanged
                (exit 4: best effort — a full disk can still leave a truncated line)
    """
    args = _build_parser().parse_args(argv)
    if args.cmd == "schema":
        sys.stdout.write(json.dumps(schema(), sort_keys=True) + "\n")
        return EXIT_OK
    from_v, to_v, ref = _null(args.from_v), _null(args.to_v), _null(args.ref)
    try:
        stream = getattr(sys.stdin, "buffer", None)
        if stream is None:
            raise OSError("stdin unavailable")
        summary = read_summary(stream)
        if args.clip:
            summary = clip(summary)
        validate(args.item, args.type_name, from_v, to_v, summary, args.tick)
        event = build_event(args.item, args.type_name, from_v, to_v, ref, summary, args.tick)
        append_line(args.file, json.dumps(event))
    except Rejected as exc:
        sys.stderr.write("rejected: %s\n" % exc)
        return EXIT_REJECTED
    except OSError as exc:
        sys.stderr.write("io error: %s\n" % exc)
        return EXIT_IO
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
