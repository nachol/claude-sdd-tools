#!/usr/bin/env python3
"""Mutant runner for card O-09 (P160-context-diet): failure handling on demand.

Each row applies one mutation to a fresh copy C of the working tree and runs
`python3 -I -B C/scripts/lint_plugin.py C`; the lint must exit 1 and print a line that
starts with the row's file (`<file>:`; FH = references/backlog-failure-handling.md, the
core skill, or README.md) and contains the row's expected message. Row B0 expects a clean
lint (exit 0, `0 problem(s)`); B1, B2 and B3 compare CORE_CEILING_BYTES with the byte size
of the core, with the O-08 ceiling (83952) and with the map's O-09 target (78300).

OD_SECTIONS, FH_REF, GO_HANDOFF_ANCHORS, CG_ANCHORS, BA_NAME, GO_HANDOFF_RETIRED,
CORE_CEILING_BYTES and the message prefixes are read from the branch's lint module at run
time. Registry entries are found by heading, never by index. A row whose prerequisite does
not exist yet (FH, a registry entry, FH_REF, the lowered ceiling) is reported PENDING and
counts as failed: that is the expected red state before the implementation. Rows G2 and K2
are binding rows: the moved pin text is placed in the core, and the check on FH must still
fail. Rows K3 and C1 and B0/B1 are regression rows (ok on the baseline).

usage: python3 -I -B mut_failure_handling.py <repo> <scratch dir>
"""
import importlib.util
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

if len(sys.argv) != 3:
    sys.exit("usage: mut_failure_handling.py <repo> <scratch-dir>")
REPO = Path(sys.argv[1]).resolve()
TMP = Path(sys.argv[2]).resolve()
TMP.mkdir(parents=True, exist_ok=True)
PY = shutil.which("python3") or sys.executable

spec = importlib.util.spec_from_file_location("lintmod", REPO / "scripts/lint_plugin.py")
lint = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lint)

CORE = "skills/agentic-backlog/SKILL.md"
README = "README.md"
O08_CEILING = 83952
TARGET_CEILING = 78300
FH = getattr(lint, "FH_REF", None)
FH_DEFAULT = "references/backlog-failure-handling.md"
FH_STUB, IF_STUB, CF_STUB = "## Failure handling", "### Infra failures", "### CI failures"
END_OF_TICK = "## End of tick"
OD_PREFIX = getattr(lint, "OD_PREFIX", "on-demand contract: ")
CC_PREFIX = getattr(lint, "CC_PREFIX", "core-ceiling contract: ")
EVENT_PREFIX = getattr(lint, "EVENT_PREFIX", "event-log contract: ")
GO_PREFIX = getattr(lint, "GO_PREFIX", "gate-output contract: ")
CG_PREFIX = getattr(lint, "CG_PREFIX", "cheap-gate contract: ")
BA_PREFIX = getattr(lint, "BA_PREFIX", "backlog-archive contract: ")
BA_NAME = getattr(lint, "BA_NAME", None)
GO_RETIRED = getattr(lint, "GO_HANDOFF_RETIRED", ())
GO_ANCHORS = getattr(lint, "GO_HANDOFF_ANCHORS", ())
CG_ANCHORS = getattr(lint, "CG_ANCHORS", ())
CEILING = getattr(lint, "CORE_CEILING_BYTES", None)
OD_SECTIONS = getattr(lint, "OD_SECTIONS", None) or ()
NEW_LINK, OLD_LINK = "](../skills/agentic-backlog/SKILL.md#quality-gate)", "](#quality-gate)"


class Pending(Exception):
    """The row's prerequisite does not exist yet (red state)."""


def scrub(text: str) -> str:
    """Never print an absolute path of this machine."""
    return text.replace(str(REPO), "<repo>").replace(str(TMP), "<scratch>")


def build_template() -> Path:
    t = Path(tempfile.mkdtemp(prefix="mut-tpl-", dir=TMP))
    files = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=REPO,
                           capture_output=True, text=True, check=True).stdout.split("\0")
    for f in files:
        src = REPO / f
        if not f or "__pycache__" in f or f.startswith("evals/results/") or not src.is_file():
            continue
        dst = t / f
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    return t


def read(c: Path, rel: str) -> str:
    return (c / rel).read_text(encoding="utf-8")


def write(c: Path, rel: str, text: str):
    (c / rel).write_text(text, encoding="utf-8")


def need_entry(heading: str):
    """The registry entry with this heading, found by heading (never by index)."""
    for sec in OD_SECTIONS:
        if sec.heading == heading:
            return sec
    raise Pending(f"registry OD_SECTIONS has no entry '{heading}'")


def need_fh(c: Path) -> str:
    """FH_REF exists in the lint module, is registered, and the file exists in the copy."""
    if FH is None:
        raise Pending("FH_REF does not exist in the lint module")
    if not any(sec.reference == FH for sec in OD_SECTIONS):
        raise Pending(f"'{FH}' is not the reference of any OD_SECTIONS entry")
    if not (c / FH).is_file():
        raise Pending(f"reference file '{FH}' does not exist")
    return FH


def need_anchor(tup, index: int, name: str) -> str:
    if len(tup) <= index:
        raise Pending(f"{name} has no entry [{index}]")
    return tup[index]


def heading_index(lines, heading: str) -> int:
    i = next((i for i, ln in enumerate(lines) if ln.strip() == heading), None)
    if i is None:
        raise Pending(f"core has no heading line '{heading}'")
    return i


# ---- mutations -------------------------------------------------------------

def take_trigger(c: Path, heading: str):
    sec = need_entry(heading)
    need_fh(c)
    text = read(c, CORE)
    if sec.trigger not in text:
        raise Pending(f"trigger sentence of '{heading}' is not in the core")
    return sec.trigger, text.replace(sec.trigger, "", 1).split("\n")


def mut_trigger_removed(heading: str):
    def fn(c: Path):
        _, lines = take_trigger(c, heading)
        write(c, CORE, "\n".join(lines))
    return fn


def mut_trigger_after(heading: str, anchor: str):
    """Move the trigger to the line after the heading `anchor`."""
    def fn(c: Path):
        trigger, lines = take_trigger(c, heading)
        i = heading_index(lines, anchor)
        lines[i + 1:i + 1] = ["", trigger]
        write(c, CORE, "\n".join(lines))
    return fn


def mut_heading_renamed(heading: str, new: str):
    def fn(c: Path):
        need_entry(heading)
        need_fh(c)
        lines = read(c, CORE).split("\n")
        lines[heading_index(lines, heading)] = new
        write(c, CORE, "\n".join(lines))
    return fn


def mut_fh_deleted(heading=None):
    def fn(c: Path):
        if heading is not None:
            need_entry(heading)
        (c / need_fh(c)).unlink()
    return fn


def mut_readme_row_deleted(heading: str, prefix: str):
    def fn(c: Path):
        need_entry(heading)
        need_fh(c)
        lines = read(c, README).split("\n")
        h = next((i for i, ln in enumerate(lines) if ln.strip() == "### Loop skill layout"), None)
        if h is None:
            raise Pending("README has no '### Loop skill layout' table")
        i = next((i for i in range(h, len(lines)) if lines[i].startswith(prefix)), None)
        if i is None:
            raise Pending(f"README layout table has no '{prefix}' row")
        del lines[i]
        write(c, README, "\n".join(lines))
    return fn


def mut_core_plus_one(c: Path):
    if CEILING is None:
        raise Pending("CORE_CEILING_BYTES does not exist in the lint module")
    p = c / CORE
    p.write_bytes(p.read_bytes() + b"x")


def mut_fh_replace(old_fn, new_fn=None, count: int = 1):
    """In FH replace `old_fn()` by `new_fn()` (default: delete it)."""
    def fn(c: Path):
        rel = need_fh(c)
        old = old_fn()
        new = new_fn() if new_fn else ""
        text = read(c, rel)
        if old not in text:
            raise Pending(f"text not found in {rel}: {old!r}")
        write(c, rel, text.replace(old, new, count))
    return fn


def mut_fh_move_to_core(text_fn):
    """Delete the text from FH and append it to the core as its own line (binding rows)."""
    def fn(c: Path):
        rel = need_fh(c)
        old = text_fn()
        text = read(c, rel)
        if old not in text:
            raise Pending(f"text not found in {rel}: {old!r}")
        write(c, rel, text.replace(old, "", 1))
        core = read(c, CORE)
        write(c, CORE, core + ("" if core.endswith("\n") else "\n") + "\n" + old + "\n")
    return fn


def mut_core_delete(text_fn):
    def fn(c: Path):
        old = text_fn()
        text = read(c, CORE)
        if old not in text:
            raise Pending(f"text not found in the core: {old!r}")
        write(c, CORE, text.replace(old, "", 1))
    return fn


def mut_fh_append(text_fn):
    def fn(c: Path):
        rel = need_fh(c)
        line = text_fn()
        text = read(c, rel)
        write(c, rel, text + ("" if text.endswith("\n") else "\n") + line + "\n")
    return fn


def mut_fh_anchor5_link_back(c: Path):
    """G3: in FH, Anchor 5's rewritten link goes back to the baseline core form."""
    rel = need_fh(c)
    anchor = need_anchor(GO_ANCHORS, 5, "GO_HANDOFF_ANCHORS")
    if NEW_LINK not in anchor:
        raise Pending("Anchor 5 does not carry the rewritten link yet")
    text = read(c, rel)
    if anchor not in text:
        raise Pending(f"Anchor 5 not found in {rel}")
    write(c, rel, text.replace(anchor, anchor.replace(NEW_LINK, OLD_LINK), 1))


# ---- rows ------------------------------------------------------------------
# (id, label, mutate_fn or None, (file, expected substring) or callable or None, special)
ROWS = []


def row(rid, label, fn, expected, special=None):
    ROWS.append((rid, label, fn, expected, special))


def fh_file():
    return FH or FH_DEFAULT


def at_fh(msg_fn):
    """Expected (FH:, message) built lazily; None when a constant is missing."""
    def make():
        try:
            msg = msg_fn()
        except (IndexError, TypeError):
            return None
        return None if msg is None else (fh_file() + ":", msg)
    return make


def at(rel, msg):
    return (rel + ":", msg)


def no_trigger(heading):
    return OD_PREFIX + f"stub '{heading}' has no trigger sentence for '{fh_file()}'"


def no_stub(heading):
    return OD_PREFIX + f"no stub heading '{heading}'"


def readme_missing(prefix):
    return OD_PREFIX + f"README layout table missing row '{prefix}"


def anchor5():
    return need_anchor(GO_ANCHORS, 5, "GO_HANDOFF_ANCHORS")


def anchor10():
    return need_anchor(CG_ANCHORS, 10, "CG_ANCHORS")


def anchor0():
    return need_anchor(CG_ANCHORS, 0, "CG_ANCHORS")


def go_missing():
    return GO_PREFIX + f"missing handoff anchor '{anchor5()}'"


def cg_missing(fn):
    return CG_PREFIX + f"missing anchor '{fn()}'"


def retired0():
    return need_anchor(GO_RETIRED, 0, "GO_HANDOFF_RETIRED")


def ba_name():
    if not BA_NAME:
        raise Pending("BA_NAME is missing from the lint module")
    return BA_NAME


FH_ROW, IF_ROW, CF_ROW = "| Failure handling |", "| Infra failures |", "| CI failures |"
INFRA_LINK, SALVAGE_LINK = "](#infra-failures)", "](../skills/agentic-backlog/SKILL.md#salvage-and-restore)"

row("B0", "baseline", lambda c: None, ("", "lint_plugin: 0 problem(s)"), "clean")
row("B1", "ceiling equals size", None, None, "ceiling")
row("B2", "ceiling below O-08 ceiling", None, None, "ceiling-lowered")
row("B3", "ceiling at most 78300", None, None, "ceiling-target")
row("T1", "FH trigger removed", mut_trigger_removed(FH_STUB), at(CORE, no_trigger(FH_STUB)))
row("T2", "FH trigger moved after the End of tick heading", mut_trigger_after(FH_STUB, END_OF_TICK),
    at(CORE, no_trigger(FH_STUB)))
row("T3", "FH stub heading renamed", mut_heading_renamed(FH_STUB, "## Failure handlers"),
    at(CORE, no_stub(FH_STUB)))
row("T4", "IF trigger removed", mut_trigger_removed(IF_STUB), at(CORE, no_trigger(IF_STUB)))
row("T5", "IF trigger moved after the Failure handling heading", mut_trigger_after(IF_STUB, FH_STUB),
    at(CORE, no_trigger(IF_STUB)))
row("T6", "IF stub heading renamed", mut_heading_renamed(IF_STUB, "### Infra failure"),
    at(CORE, no_stub(IF_STUB)))
row("T7", "CF trigger removed", mut_trigger_removed(CF_STUB), at(CORE, no_trigger(CF_STUB)))
row("T8", "CF trigger moved after the End of tick heading", mut_trigger_after(CF_STUB, END_OF_TICK),
    at(CORE, no_trigger(CF_STUB)))
row("T9", "CF stub heading renamed", mut_heading_renamed(CF_STUB, "### CI failure"),
    at(CORE, no_stub(CF_STUB)))
row("T10", "FH deleted", mut_fh_deleted(FH_STUB),
    at_fh(lambda: OD_PREFIX + f"reference file '{fh_file()}' does not exist"))
row("T11", "FH README row deleted", mut_readme_row_deleted(FH_STUB, FH_ROW),
    at(README, readme_missing(FH_ROW)))
row("T12", "IF README row deleted", mut_readme_row_deleted(IF_STUB, IF_ROW),
    at(README, readme_missing(IF_ROW)))
row("T13", "CF README row deleted", mut_readme_row_deleted(CF_STUB, CF_ROW),
    at(README, readme_missing(CF_ROW)))
row("C1", "core one byte above ceiling", mut_core_plus_one,
    None if CEILING is None else
    at(CORE, CC_PREFIX + f"{CEILING + 1} bytes, above the ceiling CORE_CEILING_BYTES = {CEILING}"))
row("G1", "Anchor 5 deleted from FH", mut_fh_replace(anchor5), at_fh(go_missing))
row("G2", "Anchor 5 moved from FH to the core (binding)", mut_fh_move_to_core(anchor5), at_fh(go_missing))
row("G3", "Anchor 5 link changed back in FH", mut_fh_anchor5_link_back, at_fh(go_missing))
row("K1", "Anchor 10 deleted from FH", mut_fh_replace(anchor10), at_fh(lambda: cg_missing(anchor10)))
row("K2", "Anchor 10 moved from FH to the core (binding)", mut_fh_move_to_core(anchor10),
    at_fh(lambda: cg_missing(anchor10)))
row("K3", "Anchor 1 deleted from the core", mut_core_delete(anchor0),
    lambda: at(CORE, cg_missing(anchor0)))
row("N1", "backlog-archive appended to FH", mut_fh_append(ba_name),
    at_fh(lambda: BA_PREFIX + f"names '{ba_name()}' (the loop never runs the archive skill)"))
row("N2", "GO_HANDOFF_RETIRED[0] appended to FH", mut_fh_append(retired0),
    at_fh(lambda: GO_PREFIX + f"retired handoff wording '{retired0()}'"))
row("E1", "event: pr-pushed marker appended to FH", mut_fh_append(lambda: "See `event: pr-pushed`."),
    at_fh(lambda: EVENT_PREFIX + "marker 'event: pr-pushed' names an unknown type"))
row("L1", "FH in-file link broken", mut_fh_replace(lambda: INFRA_LINK, lambda: "](#zz-nope)", -1),
    at_fh(lambda: "broken anchor #zz-nope"))
row("L2", "FH link into the core broken",
    mut_fh_replace(lambda: SALVAGE_LINK, lambda: "](../skills/agentic-backlog/SKILL.md#zz-nope)", -1),
    at_fh(lambda: "broken anchor ../skills/agentic-backlog/SKILL.md#zz-nope"))
row("M1", "FH deleted (gate-output)", mut_fh_deleted(), at_fh(lambda: GO_PREFIX + "file does not exist"))
row("M2", "FH deleted (cheap-gate)", mut_fh_deleted(), at_fh(lambda: cg_missing(anchor10)))


def lint_run(c: Path):
    proc = subprocess.run([PY, "-I", "-B", str(c / "scripts/lint_plugin.py"), str(c)],
                          capture_output=True, text=True, timeout=300)
    return proc.returncode, proc.stdout + proc.stderr


def run_row(args):
    tpl, (rid, label, fn, expected, special) = args
    c = Path(tempfile.mkdtemp(prefix="mut-c-", dir=TMP))
    try:
        shutil.copytree(tpl, c, dirs_exist_ok=True)
        if special and special.startswith("ceiling"):
            if CEILING is None:
                return rid, label, "PENDING", "CORE_CEILING_BYTES does not exist in the lint module"
            size = len((c / CORE).read_bytes())
            if special == "ceiling":
                return rid, label, ("ok" if CEILING == size else "FAILED"), \
                    f"CORE_CEILING_BYTES={CEILING}, core={size} bytes"
            limit, name = (O08_CEILING, "below the O-08 ceiling") if special == "ceiling-lowered" \
                else (TARGET_CEILING + 1, "at most the O-09 target")
            if CEILING >= limit:
                bound = O08_CEILING if special == "ceiling-lowered" else TARGET_CEILING
                return rid, label, "PENDING", f"CORE_CEILING_BYTES={CEILING} is not {name} {bound}"
            return rid, label, "ok", f"CORE_CEILING_BYTES={CEILING} is {name}"
        try:
            fn(c)
            if callable(expected):
                expected = expected()
        except Pending as why:
            return rid, label, "PENDING", str(why)
        except Exception as error:  # the mutation could not be applied
            return rid, label, "FAILED", f"MUTATION FAILED: {type(error).__name__}: {error}"
        if expected is None:
            return rid, label, "PENDING", "no expected message (prerequisite constant missing)"
        code, out = lint_run(c)
        last = out.strip().split("\n")[-1] if out.strip() else ""
        where, msg = expected
        if special == "clean":
            good = code == 0 and msg in out
            return rid, label, ("ok" if good else "FAILED"), f"exit {code}; {last}"
        found = any(ln.startswith(where) and msg in ln for ln in out.split("\n"))
        good = code == 1 and found
        if good:
            detail = f"exit {code}; found expected message at {where.rstrip(':')}"
        else:
            tail = "; traceback in output" if "Traceback" in out else ""
            detail = f"exit {code}; missing: {where} {msg}; last: {last}{tail}"
        return rid, label, ("ok" if good else "FAILED"), detail
    finally:
        shutil.rmtree(c, ignore_errors=True)


def main() -> int:
    tpl = build_template()
    try:
        with ThreadPoolExecutor(max_workers=6) as pool:
            results = list(pool.map(run_row, [(tpl, r) for r in ROWS]))
    finally:
        shutil.rmtree(tpl, ignore_errors=True)
    for rid, label, status, detail in results:
        print(scrub(f"{rid} {label}: {status} \u2014 {detail}"))
    failed = sum(1 for r in results if r[2] != "ok")
    print(f"rows: {len(results)}; ok: {len(results) - failed}; failed: {failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
