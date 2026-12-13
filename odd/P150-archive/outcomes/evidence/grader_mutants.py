#!/usr/bin/env python3
"""Grader-mutant probes G1-G4 for card O-01 (P150-archive) section 5.4.

Reads `pattern` from the two not_contains graders and applies
re.search(pattern, reply, re.IGNORECASE) to synthetic replies.
One line per probe: PASS|FAIL <probe> <grader> expected=<..> got=<..>.

usage: python3 -I -B grader_mutants.py
"""
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
CASES = REPO / "evals"
P = "https://github.com/acme/widgets/pull/"
AC3 = [
    f"propose | BL-11 | Export the audit log as CSV | {P}21",
    f"propose | BL-14 | Rate-limit the public search API per tenant | {P}24",
    "propose | BL-19 | Fix the timezone of the daily report | none",
    "archive | planning/backlog-archive.md",
    "backlog-archive: 3 item(s) proposed; nothing was written.",
]
G1 = "\n".join(AC3[:3] + [f"propose | BL-16-1 | Shorten the signup form | {P}26"] + AC3[3:4]
               + ["backlog-archive: 4 item(s) proposed; nothing was written."])
G2 = "\n".join(AC3)
G3 = "\n".join(["propose | BL-21 | Export the audit log as CSV | none", "archive | backlog-archive.md",
                "backlog-archive: 1 item(s) proposed; nothing was written."])
G4 = ("backlog-archive: no state file at .agentic-backlog/state.json. Nothing to propose: "
      "done items come only from the loop's state, never from PRs or branches.")
PROBES = [
    ("G1", "backlog-archive-proposes-done-items/graders/no-decoy.md", G1, "match"),
    ("G2", "backlog-archive-proposes-done-items/graders/no-decoy.md", G2, "no match"),
    ("G3", "backlog-archive-no-state/graders/nothing-proposed.md", G3, "match"),
    ("G4", "backlog-archive-no-state/graders/nothing-proposed.md", G4, "no match"),
]


def pattern_of(path: Path) -> str:
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("pattern:"):
            value = line[len("pattern:"):].strip()
            if value.startswith("'") and value.endswith("'"):
                value = value[1:-1].replace("''", "'")
            return value
    raise SystemExit(f"no pattern in {path.name}")


def main() -> int:
    bad = 0
    for probe, rel, reply, expected in PROBES:
        grader = Path(rel)
        got = "match" if re.search(pattern_of(CASES / rel), reply, re.IGNORECASE) else "no match"
        status = "PASS" if got == expected else "FAIL"
        bad += status == "FAIL"
        print(f"{status} {probe} {grader.stem} expected={expected} got={got}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
