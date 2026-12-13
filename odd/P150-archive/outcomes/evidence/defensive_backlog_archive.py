#!/usr/bin/env python3
"""Defensive-contract cases for card O-01 (P150-archive), check_backlog_archive_contract.

Covers the declared failure modes that mut_backlog_archive.py does not:
  - each of the four other BA_SKILL_PHRASES removed (through main() on a repo copy)
  - the loop skill file missing (through main() on a repo copy)
  - an unreadable file: the path is a directory, or the bytes are invalid UTF-8
    (calls check_backlog_archive_contract directly, because check_frontmatter
    reads the same files unguarded and raises first in main(); the
    main() probe cases below pin that reachability fact)

usage: python3 -I -B defensive_backlog_archive.py <scratch parent dir>
       (fallback: the TMPDIR environment variable; with neither, exit 2)
Output: one `PASS|FAIL <case> ...` line per case; temp paths shown as <scratch>.
Exit 0 only when every case passes.
"""
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
LINT = REPO / "scripts" / "lint_plugin.py"
LOOP = "skills/agentic-backlog/SKILL.md"
SKILL = "skills/backlog-archive/SKILL.md"
PFX = "backlog-archive contract: "
PHRASES = [
    "The loop never runs this skill",
    "Read-only on `.agentic-backlog/state.json`",
    "File source only",
    "Never infer done from PRs",
]


def load_lint():
    spec = importlib.util.spec_from_file_location("lint_plugin_under_test", LINT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def ignore(directory, names):
    skipped = {n for n in names if n in (".git", "__pycache__")}
    if Path(directory).resolve() == REPO / "evals" and "results" in names:
        skipped.add("results")
    return skipped


def run_direct(lint, root: Path):
    """Call the check on `root`; return (problems, exception or None)."""
    lint.problems.clear()
    try:
        lint.check_backlog_archive_contract(root)
    except Exception:  # a raise is a contract violation, reported with traceback
        return list(lint.problems), traceback.format_exc()
    return list(lint.problems), None


def run_main(copy: Path):
    proc = subprocess.run([sys.executable, "-I", "-B", str(copy / "scripts/lint_plugin.py"), str(copy)],
                          capture_output=True, text=True, timeout=300)
    return proc


def main() -> int:
    parent = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("TMPDIR", "")
    if not parent:
        print("usage: defensive_backlog_archive.py <scratch parent dir> (or set TMPDIR)", file=sys.stderr)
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

        def emit(ok: bool, case: str, detail: str) -> None:
            nonlocal failed
            if not ok:
                failed += 1
            print(redact(f"{'PASS' if ok else 'FAIL'} {case} {detail}"))

        lint = load_lint()
        loop_text = (REPO / LOOP).read_text(encoding="utf-8")
        skill_text = (REPO / SKILL).read_text(encoding="utf-8")

        # --- through main() on a repo copy -------------------------------------
        copy = scratch_path / "repo"
        shutil.copytree(REPO, copy, ignore=ignore)
        for index, phrase in enumerate(PHRASES, start=1):
            case = f"phrase-removed-{index}"
            if phrase not in skill_text:
                emit(False, case, f"target phrase absent from the skill: {phrase!r}")
                continue
            (copy / SKILL).write_text(skill_text.replace(phrase, "REDACTED"), encoding="utf-8")
            proc = run_main(copy)
            want = f"{SKILL}:1: {PFX}skill missing '{phrase}'"
            lines = proc.stdout.splitlines()
            ok = proc.returncode == 1 and want in lines and not any(
                l.startswith(f"{SKILL}:1: {PFX}skill missing") and l != want for l in lines)
            emit(ok, case, f"main exit={proc.returncode} line {'found' if want in lines else 'MISSING'}: {want}")
        (copy / SKILL).write_text(skill_text, encoding="utf-8")

        (copy / LOOP).unlink()
        proc = run_main(copy)
        want = f"{LOOP}:1: {PFX}file does not exist"
        lines = proc.stdout.splitlines()
        ok = proc.returncode == 1 and want in lines and not any(
            "backlog-archive contract: missing pinned text" in l for l in lines)
        emit(ok, "loop-file-missing", f"main exit={proc.returncode} line {'found' if want in lines else 'MISSING'}: {want}")
        (copy / LOOP).write_text(loop_text, encoding="utf-8")

        # --- reachability probes: main() raises before the check on unreadable skill files
        for case, rel, make in (
            ("main-probe-skill-is-directory", SKILL, lambda p: (p.unlink(), p.mkdir())),
            ("main-probe-skill-invalid-utf8", SKILL, lambda p: p.write_bytes(b"\xff\xfe\x80")),
        ):
            path = copy / rel
            make(path)
            proc = run_main(copy)
            if path.is_dir():
                path.rmdir()
            path.write_text(skill_text, encoding="utf-8")
            raised = "Traceback" in proc.stderr and ("IsADirectoryError" in proc.stderr or "UnicodeDecodeError" in proc.stderr)
            emit(raised, case,
                 f"main exit={proc.returncode}; check_frontmatter raises before the check (unreachable via main)"
                 if raised else f"main exit={proc.returncode}; expected an earlier traceback, none seen")

        # --- direct calls on a minimal scratch root ----------------------------
        def fresh_root(name: str) -> Path:
            root = scratch_path / name
            (root / "skills/agentic-backlog").mkdir(parents=True)
            (root / "skills/backlog-archive").mkdir(parents=True)
            (root / LOOP).write_text(loop_text, encoding="utf-8")
            (root / SKILL).write_text(skill_text, encoding="utf-8")
            return root

        def direct(case, name, break_it, want_lines, forbid_substrings=()):
            root = fresh_root(name)
            break_it(root)
            got, exc = run_direct(lint, root)
            if exc is not None:
                emit(False, case, "RAISED instead of reporting:\n" + redact(exc))
                return
            ok = got == want_lines
            emit(ok, case, f"problems={got!r}" if not ok else f"problems={got}")

        def to_dir(rel):
            def f(root):
                p = root / rel
                p.unlink()
                p.mkdir()
            return f

        def to_bytes(rel):
            def f(root):
                (root / rel).write_bytes(b"\xff\xfe\x80 not utf-8")
            return f

        direct("direct-baseline", "d0", lambda r: None, [])
        direct("direct-skill-is-directory", "d1", to_dir(SKILL),
               [f"{SKILL}:1: {PFX}cannot read file (IsADirectoryError)"])
        direct("direct-skill-invalid-utf8", "d2", to_bytes(SKILL),
               [f"{SKILL}:1: {PFX}cannot read file (UnicodeDecodeError)"])
        direct("direct-loop-is-directory", "d3", to_dir(LOOP),
               [f"{LOOP}:1: {PFX}cannot read file (IsADirectoryError)"])
        direct("direct-loop-invalid-utf8", "d4", to_bytes(LOOP),
               [f"{LOOP}:1: {PFX}cannot read file (UnicodeDecodeError)"])
        direct("direct-loop-missing", "d5", lambda r: (r / LOOP).unlink(),
               [f"{LOOP}:1: {PFX}file does not exist"])
        direct("direct-both-unreadable", "d6", lambda r: (to_dir(LOOP)(r), to_bytes(SKILL)(r)),
               [f"{LOOP}:1: {PFX}cannot read file (IsADirectoryError)",
                f"{SKILL}:1: {PFX}cannot read file (UnicodeDecodeError)"])
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
