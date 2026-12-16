#!/usr/bin/env python3
"""Mutant runner for card O-01 (P150-behind) section 5.2: the PR-servicing contract.

Each mutant is applied to a fresh copy C of the working tree and run as
`python3 -I -B C/scripts/lint_plugin.py C`; the expected substring must appear.
Rows that need the new Step 1 bullet are reported PENDING while the skill text
has no such bullet (Red stage); after Step 1 every row must be KILLED.

usage: python3 -I -B mut_pr_servicing.py <repo> <scratch dir>
"""
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

if len(sys.argv) != 3:
    sys.exit("usage: mut_pr_servicing.py <repo> <scratch-dir>")
REPO = Path(sys.argv[1]).resolve()
TMP = Path(sys.argv[2]).resolve()
TMP.mkdir(parents=True, exist_ok=True)
PY = shutil.which("python3") or sys.executable

spec = importlib.util.spec_from_file_location("lintmod", REPO / "scripts/lint_plugin.py")
lint = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lint)
PHRASES = list(lint.PS_PHRASES)
PFX, SKILL = lint.PS_PREFIX, lint.PS_SKILL
SECTION, BEFORE, BULLET, AFTER = lint.PS_SECTION, lint.PS_BEFORE, lint.PS_BULLET, lint.PS_AFTER


def build_template() -> Path:
    t = Path(tempfile.mkdtemp(prefix="mut-tpl-", dir=TMP))
    files = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=REPO,
                           capture_output=True, text=True, check=True).stdout.split("\0")
    for f in files:
        src = REPO / f
        if not f or "__pycache__" in f or not src.is_file():
            continue
        dst = t / f
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    return t


class Pending(Exception):
    """The mutation needs the new bullet, which the skill text does not have yet."""


def skill_lines(c: Path):
    return (c / SKILL).read_text(encoding="utf-8").split("\n")


def write_lines(c: Path, lines):
    (c / SKILL).write_text("\n".join(lines), encoding="utf-8")


def find(lines, prefix: str) -> int:
    return next(i for i, ln in enumerate(lines) if ln.startswith(prefix))


def bullet_index(lines) -> int:
    try:
        return find(lines, BULLET)
    except StopIteration:
        raise Pending()


def delete_file(path: str):
    return lambda c: (c / path).unlink()


def rename_section(c: Path):
    p = c / SKILL
    text = p.read_text(encoding="utf-8")
    assert SECTION in text, "section heading missing"
    p.write_text(text.replace(SECTION, "### Step 1 — Service PRs", 1), encoding="utf-8")


def rename_bullet(c: Path):
    lines = skill_lines(c)
    i = bullet_index(lines)
    lines[i] = lines[i].replace("**Conflicts with the default branch**", "**Conflicts with main**", 1)
    write_lines(c, lines)


def drop_phrase(phrase: str, move_below: bool = False):
    def f(c: Path):
        lines = skill_lines(c)
        i = bullet_index(lines)
        assert phrase in lines[i], f"phrase not on the bullet line: {phrase!r}"
        lines[i] = lines[i].replace(phrase, "")
        if move_below:
            lines.insert(i + 1, "  moved: " + phrase)
        write_lines(c, lines)
    return f


def move_bullet(after_auto_merge: bool):
    def f(c: Path):
        lines = skill_lines(c)
        i = bullet_index(lines)
        line = lines.pop(i)
        target = find(lines, AFTER) + 1 if after_auto_merge else find(lines, BEFORE)
        lines.insert(target, line)
        write_lines(c, lines)
    return f


def rename_merged(c: Path):
    lines = skill_lines(c)
    i = find(lines, BEFORE)
    lines[i] = lines[i].replace("- **Already merged**", "- **Merged already**", 1)
    write_lines(c, lines)


# rows: (name, mutate_fn, expected substring, needs the new bullet)
ROWS = []


def row(name, fn, expected, needs_bullet=True):
    ROWS.append((name, fn, expected, needs_bullet))


row("baseline (no mutation)", lambda c: None, "lint_plugin: 0 problem(s)")
row("skill missing", delete_file(SKILL), SKILL + ":1: " + PFX + "file does not exist", needs_bullet=False)
row("section renamed", rename_section, PFX + f"missing section '{SECTION}'", needs_bullet=False)
row("bullet renamed", rename_bullet, PFX + f"missing bullet '{BULLET}'")
for n, ph in enumerate(PHRASES, 1):
    row(f"phrase {n:02d}/{len(PHRASES)}", drop_phrase(ph), PFX + f"missing phrase '{ph}'")
row("phrase moved off the bullet line", drop_phrase(PHRASES[1], move_below=True),
    PFX + f"missing phrase '{PHRASES[1]}'")
row("bullet after auto-merge", move_bullet(True), PFX + "bullet out of order")
row("bullet before merged", move_bullet(False), PFX + "bullet out of order")
row("merged renamed", rename_merged, PFX + "bullet out of order")


def run_row(args):
    tpl, (name, fn, expected, needs_bullet) = args
    c = Path(tempfile.mkdtemp(prefix="mut-c-", dir=TMP))
    try:
        shutil.copytree(tpl, c, dirs_exist_ok=True)
        try:
            if needs_bullet:
                bullet_index(skill_lines(c))  # raises Pending while the base text has no bullet
            fn(c)
        except Pending:
            return name, "PENDING", "needs the new Step 1 bullet", ""
        except Exception as error:  # the mutation could not be applied
            return name, "SURVIVED", f"MUTATION FAILED: {error}", ""
        proc = subprocess.run([PY, "-I", "-B", str(c / "scripts/lint_plugin.py"), str(c)],
                              capture_output=True, text=True, timeout=300)
        out = proc.stdout
        last = out.strip().split("\n")[-1]
        ok = expected in out
        return name, ("KILLED" if ok else "SURVIVED"), ("" if ok else f"missing: {expected}"), last
    finally:
        shutil.rmtree(c, ignore_errors=True)


def main() -> int:
    tpl = build_template()
    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(run_row, [(tpl, r) for r in ROWS]))
    finally:
        shutil.rmtree(tpl, ignore_errors=True)
    bad = pending = 0
    for name, status, note, last in results:
        print(f"{status}  {name}  [{last}]" + (f"  {note}" if note else ""))
        bad += status == "SURVIVED"
        pending += status == "PENDING"
    print(f"rows: {len(results)}; ok: {len(results) - bad - pending}; failed: {bad}; pending: {pending}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
