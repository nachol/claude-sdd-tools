#!/usr/bin/env python3
"""Mutant runner for card O-01 (P150-archive) section 5.3: the backlog-archive contract.

Each row is applied to a fresh copy of the repository (without .git and
evals/results) under a scratch parent directory, then
`python3 -I -B <copy>/scripts/lint_plugin.py <copy>` runs and its exit status
and printed problem lines are checked. One `PASS|FAIL|SKIP <row>` line per row
goes to stdout; real temporary paths are written as `<scratch>`.

usage: python3 -I -B mut_backlog_archive.py <scratch parent dir>
       (fallback: the TMPDIR environment variable; with neither, exit 2)
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
LOOP = "skills/agentic-backlog/SKILL.md"
SKILL = "skills/backlog-archive/SKILL.md"
PFX = "backlog-archive contract: "


class Missing(Exception):
    """The mutation target (file or text) is missing in the copy."""


def read(c: Path, rel: str) -> str:
    try:
        return (c / rel).read_text(encoding="utf-8")
    except FileNotFoundError:
        raise Missing(f"{rel} does not exist")


def replace_text(rel: str, old: str, new: str):
    def f(c: Path):
        text = read(c, rel)
        if old not in text:
            raise Missing(f"text not found in {rel}: {old!r}")
        (c / rel).write_text(text.replace(old, new), encoding="utf-8")
    return f


def append_line(rel: str, line: str):
    def f(c: Path):
        text = read(c, rel)
        if text and not text.endswith("\n"):
            text += "\n"
        (c / rel).write_text(text + line + "\n", encoding="utf-8")
    return f


def delete_file(rel: str):
    def f(c: Path):
        # deleting a missing file is a no-op, not a missing target
        if (c / rel).exists():
            (c / rel).unlink()
    return f


def last_line(c: Path, rel: str) -> int:
    return len(read(c, rel).splitlines())


# rows: (name, mutate(copy), expected line(copy) or None for "exit 0 and 0 problem(s)")
ROWS = [
    ("baseline", lambda c: None, None),
    ("M1", replace_text(LOOP, "The loop never writes this file", "The loop does not write this file"),
     lambda c: f"{LOOP}:1: {PFX}missing pinned text 'The loop never writes this file'"),
    ("M2", replace_text(LOOP, "Never write the human-authored backlog file", "Do not write the human-authored backlog file"),
     lambda c: f"{LOOP}:1: {PFX}missing pinned text 'Never write the human-authored backlog file'"),
    ("M3", append_line(LOOP, "- See backlog-archive."),
     lambda c: f"{LOOP}:{last_line(c, LOOP)}: {PFX}names 'backlog-archive' (the loop never runs the archive skill)"),
    ("M4", delete_file(SKILL), lambda c: f"{SKILL}:1: {PFX}file does not exist"),
    ("M5", replace_text(SKILL, "Human-run only", "Run by humans"),
     lambda c: f"{SKILL}:1: {PFX}skill missing 'Human-run only'"),
]


def _ignore(directory, names):
    """Skip .git, __pycache__ and the evals/results directory."""
    skipped = {n for n in names if n in (".git", "__pycache__")}
    if Path(directory).resolve() == REPO / "evals" and "results" in names:
        skipped.add("results")
    return skipped


def main() -> int:
    parent = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("TMPDIR", "")
    if not parent:
        print("usage: mut_backlog_archive.py <scratch parent dir> (or set TMPDIR)", file=sys.stderr)
        return 2
    parent_dir = Path(parent).resolve()
    if not parent_dir.is_dir():
        print("scratch parent is not a directory", file=sys.stderr)
        return 2
    failed = 0
    with tempfile.TemporaryDirectory(dir=parent_dir) as scratch:
        scratch_path = Path(scratch)

        def redact(text: str) -> str:
            return text.replace(str(scratch_path), "<scratch>").replace(str(parent_dir), "<scratch>")

        for index, (name, mutate, expected) in enumerate(ROWS):
            copy = scratch_path / f"copy-{index}"
            shutil.copytree(REPO, copy, ignore=_ignore)
            try:
                mutate(copy)
            except Missing as error:
                print(redact(f"SKIP {name} target missing ({error})"))
                continue
            except Exception as error:  # the mutation could not be applied for another reason
                print(redact(f"FAIL {name} mutation error ({type(error).__name__}: {error})"))
                failed += 1
                continue
            proc = subprocess.run([sys.executable, "-I", "-B", str(copy / "scripts/lint_plugin.py"), str(copy)],
                                  capture_output=True, text=True, timeout=300)
            out = proc.stdout
            if expected is None:
                ok = proc.returncode == 0 and "lint_plugin: 0 problem(s)" in out
                want = "exit 0 and '0 problem(s)'"
            else:
                line = expected(copy)
                ok = proc.returncode == 1 and line in out.splitlines()
                want = f"exit 1 and line '{line}'"
            summary = out.strip().splitlines()[-1] if out.strip() else "no output"
            if ok:
                print(redact(f"PASS {name} exit={proc.returncode} [{summary}]"))
            else:
                print(redact(f"FAIL {name} exit={proc.returncode} expected {want} [{summary}]"))
                failed += 1
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
