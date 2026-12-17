#!/usr/bin/env python3
"""Verbatim check for card O-01 (P160-context-diet), AC-5 (a)-(d).

Compares the branch with the baseline commit (`git show 826f388:<path>`):
  ref-paragraphs  Ref lines equal baseline lines 177, 179, 181 (link substitution J-4)
  table-rows      per operation: core Primary cell + Ref REST cell = baseline row 193-212
  core-diff       core = baseline with only the allowed changes
  pins-kept       lint pin constants equal the baseline constants (link substitution)

usage: python3 -I -B verbatim_rest_fallbacks.py <repo> <scratch dir>
"""
import importlib.util
import re
import subprocess
import sys
import tempfile
from pathlib import Path

if len(sys.argv) != 3:
    sys.exit("usage: verbatim_rest_fallbacks.py <repo> <scratch-dir>")
REPO = Path(sys.argv[1]).resolve()
TMP = Path(sys.argv[2]).resolve()
TMP.mkdir(parents=True, exist_ok=True)

BASE = "826f388"
CORE = "skills/agentic-backlog/SKILL.md"
REF = "references/backlog-rest-fallbacks.md"
LINT = "scripts/lint_plugin.py"
OLD_LINK, NEW_LINK = "](#", "](../skills/agentic-backlog/SKILL.md#"
CELL_SPLIT = re.compile(r"(?<!\\)\|")

# Section 5.1 of the card: the only new lines of the core.
STUB = ("Every git-remote and GitHub operation runs the Primary command of its row in the table below, "
        "unless the file named in the next paragraph says otherwise.")
TRIGGER = ("Before the tick's first GitHub call (when [Reconstruction](#file-source) needs one, run "
           "`git fetch` and read the [project config](#project-config) first), read "
           "`${CLAUDE_PLUGIN_ROOT}/references/backlog-rest-fallbacks.md` if the project config sets "
           "`remote.mode` to any value other than `auto` or sets `remote.mark_ready` or "
           "`remote.mark_draft` (valid or not), and read it before retrying, classifying or reporting "
           "any failed Primary command of the table below, because it holds the retry and error rules, "
           "the REST-mode rule, the ready/draft endpoint paragraph and the REST fallback of every operation.")
CORE_HEADER = "| Operation | Primary |"
CORE_SEP = "|-----------|---------|"
REF_HEADER = "| Operation | REST fallback |"
REF_SEP = "|-----------|---------------|"


def git_show(path: str) -> str:
    return subprocess.run(["git", "show", f"{BASE}:{path}"], cwd=REPO, capture_output=True, text=True,
                          check=True, encoding="utf-8").stdout


def read(rel: str):
    try:
        return (REPO / rel).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def table_rows(lines, header: str):
    """The `|` lines after `header` and its separator line (None when the header is missing)."""
    try:
        h = lines.index(header)
    except ValueError:
        return None
    rows = []
    for ln in lines[h + 2:]:
        if not ln.startswith("|"):
            break
        rows.append(ln)
    return rows


def cells(line: str):
    return CELL_SPLIT.split(line)


base_core = git_show(CORE).split("\n")
BASE_PARAS = [base_core[176], base_core[178], base_core[180]]       # baseline lines 177, 179, 181
BASE_ROWS = base_core[192:212]                                       # baseline lines 193-212
assert BASE_ROWS[0].startswith("| PR state |") and BASE_ROWS[-1].startswith("| Push |"), "baseline layout changed"
assert base_core[190] == "| Operation | Primary | REST fallback |"
core_text, ref_text = read(CORE), read(REF)
core = core_text.split("\n") if core_text is not None else []
ref = ref_text.split("\n") if ref_text is not None else None


def check_ref_paragraphs():
    if ref is None:
        return False, f"Ref '{REF}' does not exist"
    bad = []
    for n, line in zip((177, 179, 181), BASE_PARAS):
        want = line.replace(OLD_LINK, NEW_LINK)
        hits = ref.count(want)
        if hits != 1:
            bad.append(f"baseline line {n} found {hits} times in Ref")
    return (not bad), ("; ".join(bad) or "baseline lines 177, 179, 181 are in Ref byte for byte")


def check_table_rows():
    if ref is None:
        return False, f"Ref '{REF}' does not exist"
    core_rows = table_rows(core, CORE_HEADER)
    ref_rows = table_rows(ref, REF_HEADER)
    if core_rows is None:
        return False, f"core has no table header '{CORE_HEADER}'"
    if ref_rows is None:
        return False, f"Ref has no table header '{REF_HEADER}'"
    if len(core_rows) != 20 or len(ref_rows) != 20:
        return False, f"core has {len(core_rows)} rows, Ref has {len(ref_rows)} rows, expected 20 each"
    for n, (base, crow, rrow) in enumerate(zip(BASE_ROWS, core_rows, ref_rows), 1):
        b, c, r = cells(base), cells(crow), cells(rrow)
        if len(b) != 5 or len(c) != 4 or len(r) != 4:
            return False, f"row {n}: unexpected cell count (baseline {len(b)}, core {len(c)}, Ref {len(r)})"
        if c[1] != r[1] or c[1] != b[1]:
            return False, f"row {n}: Operation cell differs (baseline {b[1]!r}, core {c[1]!r}, Ref {r[1]!r})"
        joined = "|".join(["", c[1], c[2], r[2], ""])
        if joined != base:
            return False, f"row {n} ({b[1].strip()}): core Primary + Ref REST cells differ from the baseline row"
    return True, "20 rows: core Primary + Ref REST cells equal the baseline rows in order"


def check_core_diff():
    if core_text is None:
        return False, f"core '{CORE}' is unreadable"
    new_rows = []
    for base in BASE_ROWS:
        p = cells(base)
        new_rows.append("|".join(["", p[1], p[2], ""]))
    expected = (base_core[:176] + [STUB, "", TRIGGER, ""] + base_core[182:190]
                + [CORE_HEADER, CORE_SEP] + new_rows + base_core[212:])
    if core == expected:
        return True, f"core equals the baseline with only the allowed changes ({len(core)} lines)"
    for i, (a, b) in enumerate(zip(core, expected)):
        if a != b:
            return False, f"first difference at core line {i + 1}: have {a[:80]!r}, want {b[:80]!r}"
    return False, f"core has {len(core)} lines, expected {len(expected)}"


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def check_pins_kept():
    with tempfile.TemporaryDirectory(prefix="verbatim-", dir=TMP) as d:
        old_path = Path(d) / "lint_baseline.py"
        old_path.write_text(git_show(LINT), encoding="utf-8")
        old = load(old_path, "lint_baseline")
        new = load(REPO / LINT, "lint_branch")
    bad = []
    for name in ("RM_PHRASES", "EK_PHRASES", "RM_ROW_PHRASES", "EK_ROW_PHRASES", "LS_REMOTE_ROWS"):
        want = [e.replace(OLD_LINK, NEW_LINK) for e in getattr(old, name)]
        have = list(getattr(new, name, None) or [])
        if len(have) != len(want):
            bad.append(f"{name}: {len(have)} entries, baseline has {len(want)}")
            continue
        diff = [i + 1 for i, (a, b) in enumerate(zip(have, want)) if a != b]
        if diff:
            bad.append(f"{name}: entries {diff} differ from the baseline after the link substitution")
    return (not bad), ("; ".join(bad) or "5 constants equal the baseline entry for entry (after link substitution)")


def main() -> int:
    ok = True
    for name, fn in (("ref-paragraphs", check_ref_paragraphs), ("table-rows", check_table_rows),
                     ("core-diff", check_core_diff), ("pins-kept", check_pins_kept)):
        try:
            good, detail = fn()
        except Exception as error:
            good, detail = False, f"{type(error).__name__}: {error}"
        ok = ok and good
        print(f"{name}: {'ok' if good else 'FAILED'} \u2014 {detail}")
    print("verbatim: ok" if ok else "verbatim: FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
