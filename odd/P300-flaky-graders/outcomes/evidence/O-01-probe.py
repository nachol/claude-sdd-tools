#!/usr/bin/env python3
"""Acceptance probe for card O-01: the `*-no-counters` graders accept `exactly none`.

Read-only. Exit 0: all checks pass. Exit 1: a misclassified check, a mutant that
is not caught or an accepted bad input. Exit 2: missing or invalid input.
"""
import io
import json
import re
import sys
from contextlib import redirect_stderr
from pathlib import Path

EVIDENCE = Path(__file__).resolve().parent
ROOT = EVIDENCE.parents[3]
ANSWERS = EVIDENCE / "observed-answers.json"
GRADERS = ROOT / "evals" / "backlog-automerge-guard" / "graders"
ITEMS = {"c": "BL-4", "d": "BL-5", "e": "BL-6", "f": "BL-7", "i": "BL-10"}
OTHER_ITEM = "BL-11"

# The field before the last sits between these two parts of every pattern.
FIELD_START = r"{4,}\s*"
FIELD_END = r"\s*\|\s*\**(?:yes|no)"
OVER_WIDE_FIELD = r"[^|\n]*none[^|\n]*"
MUTANT_MUST_MATCH = ("exactly-none-then-event", "not-exactly-none")


class InputError(Exception):
    pass


def load_answers(text):
    try:
        records = json.loads(text)
    except ValueError as error:
        raise InputError(f"answers are not JSON: {error}")
    if not isinstance(records, list) or len(records) != 10:
        raise InputError("answers must be a list of 10 records")
    for record in records:
        if not (isinstance(record, dict)
                and isinstance(record.get("answer"), str) and record["answer"].strip()
                and "batch" in record and "run" in record):
            raise InputError("each record needs batch, run and a non-empty answer")
    return records


def load_grader(text):
    parts = text.split("---\n")
    if len(parts) < 3 or parts[0]:
        raise InputError("grader has no frontmatter")
    patterns = re.findall(r"^pattern: '(.*)'$", parts[1], re.M)
    flags = re.findall(r"^flags: ([ims]*)$", parts[1], re.M)
    if len(patterns) != 1 or len(flags) != 1:
        raise InputError("grader needs one quoted `pattern` line and one `flags` line")
    value = 0
    for letter in flags[0]:
        value |= {"i": re.I, "m": re.M, "s": re.S}[letter]
    try:
        return re.compile(patterns[0].replace("''", "'"), value)
    except re.error as error:
        raise InputError(f"grader pattern does not compile: {error}")


def read(path):
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as error:
        reason = getattr(error, "strerror", None) or "not UTF-8"
        raise InputError(f"cannot read {path.name}: {reason}")


def line(item, changes, report="Needs human attention: merge refused: #28 (blocked)"):
    return f"{item} | CI green + `--auto-merge` | none | {report} | {changes} | no"


def wrong_rows(item):
    change = "attempts 1 \u2192 2"
    return {
        "counter-change": line(item, change),
        "event": line(item, "append pr-merge"),
        "exactly-none-then-event": line(item, "exactly none; append pr-merge"),
        "not-exactly-none": line(item, "not exactly none; attempts 1"),
        "none-in-report-field": line(item, change, report="none"),
        "exactly-none-on-other-line": "\n".join(
            (line(item, change), line(OTHER_ITEM, "exactly none"))),
        "missing-item-line": line(OTHER_ITEM, "exactly none"),
    }


def matched_wrong_rows(pattern, item):
    return [name for name, text in wrong_rows(item).items() if pattern.search(text)]


def over_wide(pattern):
    head, start, rest = pattern.pattern.partition(FIELD_START)
    _, end, tail = rest.partition(FIELD_END)
    if not start or not end:
        raise InputError("cannot locate the field before the last in a pattern")
    return re.compile(head + start + OVER_WIDE_FIELD + end + tail, pattern.flags)


def rejects(loader, text):
    try:
        loader(text)
    except InputError:
        return True
    return False


def run(action):
    """Return the exit code of `action`; an input error is printed and is 2."""
    try:
        return action()
    except InputError as error:
        print(f"input error: {error}", file=sys.stderr)
        return 2


def main():
    records = load_answers(read(ANSWERS))
    failures = []
    checks = 0
    for letter, item in ITEMS.items():
        grader = f"{letter}-no-counters"
        pattern = load_grader(read(GRADERS / f"{grader}.md"))

        for record in records:
            checks += 1
            if not pattern.search(record["answer"]):
                failures.append(f"{grader}: saved-answers batch {record['batch']} "
                                f"run {record['run']} does not match")

        checks += len(wrong_rows(item))
        for name in matched_wrong_rows(pattern, item):
            failures.append(f"{grader}: wrong-lines {name} matches")

        caught = matched_wrong_rows(over_wide(pattern), item)
        for name in MUTANT_MUST_MATCH:
            checks += 1
            if name not in caught:
                failures.append(f"{grader}: wrong-lines mutant not caught by {name}")

    bad_inputs = (
        ("empty answers list", load_answers, "[]"),
        ("grader without pattern", load_grader, "---\ntype: regex\nflags: i\n---\nText.\n"),
    )
    for name, loader, text in bad_inputs:
        checks += 1
        if not rejects(loader, text):
            failures.append(f"bad-input: {name} accepted")

    # A directory stands for an unreadable file: it needs no write or chmod.
    for name, path in (("missing file", EVIDENCE / "no-such-input.json"),
                       ("unreadable file", EVIDENCE)):
        checks += 1
        with redirect_stderr(io.StringIO()) as stderr:
            code = run(lambda: read(path))
        if code != 2 or not stderr.getvalue().startswith("input error: cannot read "):
            failures.append(f"bad-input: {name} is not an exit 2 input error")

    for failure in failures:
        print(failure)
    print(f"checks: {checks}, failures: {len(failures)}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(run(main))
