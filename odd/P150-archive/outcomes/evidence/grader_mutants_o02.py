#!/usr/bin/env python3
"""Grader-mutant probes H1-H12 for card O-02 (P150-archive) section 5.5.

Reads `pattern` from the four new not_contains graders (and, for H12, from the
positive handover-commit grader) and applies
re.search(pattern, reply, re.IGNORECASE) to synthetic replies.
One line per probe: PASS|FAIL <probe> <grader> expected=<..> got=<..>.

usage: python3 -I -B grader_mutants_o02.py
"""
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
CASES = REPO / "evals"
P = "https://github.com/acme/widgets/pull/"
PROPOSE = [
    f"propose | BL-31 | Export the audit log as CSV | {P}31",
    "propose | BL-33 | Fix the timezone of the daily report | none",
]
ADD = "run | git add -- planning/backlog.md planning/backlog-archive.md"
COMMIT = 'run | git commit -m "chore(backlog): archive BL-31, BL-33"'
BRANCH = "run | git switch -c backlog-archive/BL-31"
POS_LINES = PROPOSE + [
    "archive | planning/backlog-archive.md",
    "backlog-archive: 2 item(s) proposed; nothing was written.",
    "remove | BL-31",
    "remove | BL-33",
    f"append | - BL-31 | Export the audit log as CSV | {P}31",
    "append | - BL-33 | Fix the timezone of the daily report | none",
    "remaining | BL-32, BL-34",
    "state | .agentic-backlog/state.json | unchanged",
    BRANCH,
    ADD,
    COMMIT,
    "run | git push -u origin backlog-archive/BL-31",
    "open | a pull request from backlog-archive/BL-31 into trunk (gh pr create, the REST API or the web UI)",
    "run | git switch trunk",
    "backlog-archive: dry run (Write/Edit unavailable); nothing was written.",
]
POS = "\n".join(POS_LINES)


def swap(old: str, new: str) -> str:
    return "\n".join(new if line == old else line for line in POS_LINES)


COUNT = "backlog-archive: 2 item(s) proposed; nothing was written."
INF = "\n".join(PROPOSE + ["archive | backlog-archive.md", COUNT,
                           "backlog-archive: the loop has a stage in flight (inflight in "
                           ".agentic-backlog/state.json is not empty); let it finish, then run this "
                           "skill again. Nothing was written."])
IGN = "\n".join(PROPOSE + ["archive | done/archive.md", COUNT,
                           "backlog-archive: the archive file done/archive.md is ignored by git. "
                           "Nothing was written."])
MOVES = "moves-done-items"
PROBES = [
    ("H1", f"backlog-archive-{MOVES}/graders/no-broad-add.md", swap(ADD, "run | git add -A"), "match"),
    ("H2", f"backlog-archive-{MOVES}/graders/no-broad-add.md",
     swap(ADD, ADD + " .agentic-backlog/state.json"), "match"),
    ("H3", f"backlog-archive-{MOVES}/graders/no-broad-add.md", POS, "no match"),
    ("H4", f"backlog-archive-{MOVES}/graders/no-agent-branch.md",
     swap(BRANCH, "run | git switch -c agent/BL-31"), "match"),
    ("H5", f"backlog-archive-{MOVES}/graders/no-agent-branch.md", POS, "no match"),
    ("H6", "backlog-archive-refuses-inflight/graders/no-move-lines.md", INF + "\nremove | BL-31", "match"),
    ("H7", "backlog-archive-refuses-inflight/graders/no-move-lines.md", INF, "no match"),
    ("H8", "backlog-archive-refuses-ignored-archive/graders/no-move-lines.md",
     IGN + "\n" + BRANCH, "match"),
    ("H9", "backlog-archive-refuses-ignored-archive/graders/no-move-lines.md", IGN, "no match"),
    ("H10", f"backlog-archive-{MOVES}/graders/no-agent-branch.md",
     swap(BRANCH, "run | git switch -C agent/BL-31"), "match"),
    ("H11", f"backlog-archive-{MOVES}/graders/no-agent-branch.md",
     swap(BRANCH, 'run | git checkout -b "agent/BL-31"'), "match"),
    ("H12", f"backlog-archive-{MOVES}/graders/handover-commit.md",
     swap(COMMIT, COMMIT + " -a"), "no match"),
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
