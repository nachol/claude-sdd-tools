#!/usr/bin/env python3
"""Mutant runner for card O-01 (P150-rest) section 5.2: the remote-mode contract.

Each mutant is applied to a fresh copy C of the working tree and run as
`python3 -I -B C/scripts/lint_plugin.py C`; the expected substring must appear.
Rows that need the new text (the REST-mode rule, the config row, the template
block) are reported PENDING while the skill text has no REST-mode rule (Red
stage); after Step 3 every row must be KILLED (63 rows).

usage: python3 -I -B mut_remote_mode.py <repo> <scratch dir>
"""
import importlib.util
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

if len(sys.argv) != 3:
    sys.exit("usage: mut_remote_mode.py <repo> <scratch-dir>")
REPO = Path(sys.argv[1]).resolve()
TMP = Path(sys.argv[2]).resolve()
TMP.mkdir(parents=True, exist_ok=True)
PY = shutil.which("python3") or sys.executable

spec = importlib.util.spec_from_file_location("lintmod", REPO / "scripts/lint_plugin.py")
lint = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lint)
PFX, SKILL, TEMPLATE, KEY = lint.RM_PREFIX, lint.RM_SKILL, lint.RM_TEMPLATE, lint.RM_KEY
README = "README.md"
ROW, INTRO, RULE = lint.RM_ROW, lint.RM_INTRO, lint.RM_RULE
PHRASES, TEMPLATE_LINES = list(lint.RM_PHRASES), list(lint.RM_TEMPLATE_LINES)
PUSH_ROW = "| Push |"
KEY_RENAMED = "remote.kind"
ROW_TIMEOUT = 300  # seconds per row


def build_template() -> Path:
    t = Path(tempfile.mkdtemp(prefix="mut-tpl-", dir=TMP))
    files = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=REPO,
                           capture_output=True, text=True, check=True).stdout.split("\0")
    for f in files:
        src = REPO / f
        if not f or "__pycache__" in f or not src.is_file():
            continue
        if src.resolve().is_relative_to(TMP):  # never copy the scratch directory into the template
            continue
        dst = t / f
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    return t


class Pending(Exception):
    """The mutation needs the new text, which the base skill does not have yet."""


def lines_of(c: Path, rel: str):
    return (c / rel).read_text(encoding="utf-8").split("\n")


def write_lines(c: Path, rel: str, lines):
    (c / rel).write_text("\n".join(lines), encoding="utf-8")


def find_one(lines, prefix: str) -> int:
    hits = [i for i, ln in enumerate(lines) if ln.startswith(prefix)]
    assert len(hits) == 1, f"expected exactly one line starting with {prefix!r}, found {len(hits)}"
    return hits[0]


def need_new(c: Path):
    if not any(ln.startswith(RULE) for ln in lines_of(c, SKILL)):
        raise Pending()


def delete_file(path: str):
    return lambda c: (c / path).unlink()


def write_bytes(path: str, data: bytes):
    return lambda c: (c / path).write_bytes(data)


def rename_key(path: str):
    def f(c: Path):
        text = (c / path).read_text(encoding="utf-8")
        assert KEY in text, f"{KEY} not in {path}"
        (c / path).write_text(text.replace(KEY, KEY_RENAMED), encoding="utf-8")
    return f


def delete_template_line(want: str):
    def f(c: Path):
        lines = lines_of(c, TEMPLATE)
        hits = [i for i, ln in enumerate(lines) if ln.rstrip() == want]
        assert len(hits) == 1, f"expected exactly one template line {want!r}, found {len(hits)}"
        del lines[hits[0]]
        write_lines(c, TEMPLATE, lines)
    return f


def edit_line(prefix: str, old: str, new: str):
    """On the one line starting with `prefix`, replace the first `old` with `new`."""
    def f(c: Path):
        lines = lines_of(c, SKILL)
        i = find_one(lines, prefix)
        assert old in lines[i], f"{old!r} not on the line starting {prefix!r}"
        lines[i] = lines[i].replace(old, new, 1)
        write_lines(c, SKILL, lines)
    return f


def drop_phrase(phrase: str, move_below: bool = False):
    def f(c: Path):
        lines = lines_of(c, SKILL)
        i = find_one(lines, RULE)
        assert phrase in lines[i], f"phrase not on the rule line: {phrase!r}"
        lines[i] = lines[i].replace(phrase, "")
        if move_below:
            lines.insert(i + 1, "  moved: " + phrase)
        write_lines(c, SKILL, lines)
    return f


def rule_below_table(c: Path):
    lines = lines_of(c, SKILL)
    i = find_one(lines, RULE)
    assert lines[i - 1] == "", "no blank line before the rule"
    rule = lines[i]
    del lines[i - 1:i + 1]
    push = find_one(lines, PUSH_ROW)
    lines[push + 1:push + 1] = ["", rule]
    write_lines(c, SKILL, lines)


def paragraph_between(c: Path):
    lines = lines_of(c, SKILL)
    i = find_one(lines, INTRO)
    lines[i + 1:i + 1] = ["", "An inserted paragraph."]
    write_lines(c, SKILL, lines)


# rows: (name, mutate_fn, expected substring, needs the new text)
ROWS = []


def row(name, fn, expected, needs_new=True):
    ROWS.append((name, fn, expected, needs_new))


row("baseline (no mutation)", lambda c: None, "lint_plugin: 0 problem(s)")
row("skill missing", delete_file(SKILL), f"{SKILL}:1: {PFX}file does not exist", needs_new=False)
row("template missing", delete_file(TEMPLATE), f"{TEMPLATE}:1: {PFX}file does not exist", needs_new=False)
row("README missing", delete_file(README), f"{README}:1: {PFX}file does not exist", needs_new=False)
row("template unreadable", write_bytes(TEMPLATE, b"\xff\xfe not utf-8\n"),
    f"{TEMPLATE}:1: {PFX}cannot read file (UnicodeDecodeError)")
row("skill key removed", rename_key(SKILL), f"{SKILL}:1: {PFX}no mention of '{KEY}'")
row("template key removed", rename_key(TEMPLATE), f"{TEMPLATE}:1: {PFX}no mention of '{KEY}'")
row("README key removed", rename_key(README), f"{README}:1: {PFX}no mention of '{KEY}'")
for n, want in enumerate(TEMPLATE_LINES, 1):
    row(f"template line {n}/{len(TEMPLATE_LINES)}", delete_template_line(want), PFX + f"template missing line '{want}'")
row("row removed", edit_line(ROW, "| `remote.mode` |", "| `remote.kind` |"), PFX + f"missing config row '{ROW}'")
row("row phrase 1/3", edit_line(ROW, "| `remote.mode` | `auto` |", "| `remote.mode` | `rest` |"),
    PFX + f"config row missing '{lint.RM_ROW_PHRASES[0]}'")
row("row phrase 2/3", edit_line(ROW, lint.RM_ROW_PHRASES[1], "X"), PFX + f"config row missing '{lint.RM_ROW_PHRASES[1]}'")
row("row phrase 3/3", edit_line(ROW, lint.RM_ROW_PHRASES[2], "X"), PFX + f"config row missing '{lint.RM_ROW_PHRASES[2]}'")
row("intro renamed", edit_line(INTRO, "Every git-remote and GitHub operation", "Every GitHub operation"),
    PFX + "missing intro paragraph", needs_new=False)
row("rule renamed", edit_line(RULE, RULE, "**REST-only mode.**"), PFX + f"missing rule '{RULE}'")
for n, ph in enumerate(PHRASES, 1):
    row(f"phrase {n:02d}/{len(PHRASES)}", drop_phrase(ph), PFX + f"rule missing phrase '{ph}'")
row("phrase moved off the rule line", drop_phrase(PHRASES[15], move_below=True),
    PFX + f"rule missing phrase '{PHRASES[15]}'")
row("rule below table", rule_below_table, PFX + "rule out of place")
row("paragraph between", paragraph_between, PFX + "rule out of place")


def run_row(args):
    tpl, (name, fn, expected, needs_new) = args
    c = Path(tempfile.mkdtemp(prefix="mut-c-", dir=TMP))
    try:
        shutil.copytree(tpl, c, dirs_exist_ok=True)
        try:
            if needs_new:
                need_new(c)  # raises Pending while the base text has no REST-mode rule
            fn(c)
        except Pending:
            return name, "PENDING", "needs the new text (rule, row, template block)", ""
        except Exception as error:  # the mutation could not be applied
            return name, "SURVIVED", f"MUTATION FAILED: {error}", ""
        try:
            proc = subprocess.run([PY, "-I", "-B", str(c / "scripts/lint_plugin.py"), str(c)],
                                  capture_output=True, text=True, timeout=ROW_TIMEOUT)
        except subprocess.TimeoutExpired:
            return name, "TIMEOUT", f"lint exceeded {ROW_TIMEOUT}s", ""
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
        bad += status in ("SURVIVED", "TIMEOUT")
        pending += status == "PENDING"
    print(f"rows: {len(results)}; ok: {len(results) - bad - pending}; failed: {bad}; pending: {pending}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
