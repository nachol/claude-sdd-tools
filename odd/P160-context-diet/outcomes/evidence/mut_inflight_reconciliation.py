#!/usr/bin/env python3
"""Mutant runner for card O-03 (P160-context-diet): in-flight reconciliation on demand.

Each row applies one mutation to a fresh copy C of the working tree and runs
`python3 -I -B C/scripts/lint_plugin.py C`; the lint must exit 1 and print a line
that starts with the row's file (`<file>:`; the reference file for a [Ref] row, the
core skill for a [core] row, README.md for a [README] row) and contains the row's
expected message. Row B0 expects a clean lint (exit 0, `0 problem(s)`); B1 and B2
compare CORE_CEILING_BYTES with the byte size of the core and with the O-02 ceiling.

OD_SECTIONS, IR_REF and CORE_CEILING_BYTES are read from the branch's lint module at
run time. Registry entries are found by heading, never by index or by registry
length; no row is keyed on the last README row. A row whose prerequisite does not
exist yet (the reference file, a registry entry, the lowered ceiling) is reported
PENDING and counts as failed: that is the expected red state before the
implementation. Row T4 also requires that the T1 message is absent (binding row).

usage: python3 -I -B mut_inflight_reconciliation.py <repo> <scratch dir>
"""
import importlib.util
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

if len(sys.argv) != 3:
    sys.exit("usage: mut_inflight_reconciliation.py <repo> <scratch-dir>")
REPO = Path(sys.argv[1]).resolve()
TMP = Path(sys.argv[2]).resolve()
TMP.mkdir(parents=True, exist_ok=True)
PY = shutil.which("python3") or sys.executable

spec = importlib.util.spec_from_file_location("lintmod", REPO / "scripts/lint_plugin.py")
lint = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lint)

CORE = "skills/agentic-backlog/SKILL.md"
README = "README.md"
O02_CEILING = 95539
REF = getattr(lint, "IR_REF", "references/backlog-inflight-reconciliation.md")
TS_HEADING = "## Tick start \u2014 reconciliation and preconditions"
SR_HEADING = "### Salvage-and-restore"
ALGO_HEADING = "## Tick algorithm \u2014 one unit of work, first applicable"
OD_PREFIX = getattr(lint, "OD_PREFIX", "on-demand contract: ")
CC_PREFIX = getattr(lint, "CC_PREFIX", "core-ceiling contract: ")
CEILING = getattr(lint, "CORE_CEILING_BYTES", None)
OD_SECTIONS = getattr(lint, "OD_SECTIONS", None) or ()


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


def need_ref(c: Path):
    if not (c / REF).is_file():
        raise Pending(f"reference file '{REF}' does not exist")


def entry_ref(heading: str) -> str:
    for sec in OD_SECTIONS:
        if sec.heading == heading:
            return sec.reference
    return REF


def take_trigger(c: Path, heading: str):
    """Remove the entry's trigger sentence from the core; return (trigger, remaining lines)."""
    sec = need_entry(heading)
    need_ref(c)
    text = read(c, CORE)
    if sec.trigger not in text:
        raise Pending(f"trigger sentence of '{heading}' is not in the core")
    return sec.trigger, text.replace(sec.trigger, "", 1).split("\n")


# ---- mutations -------------------------------------------------------------

def mut_trigger_removed(heading: str):
    def fn(c: Path):
        _, lines = take_trigger(c, heading)
        write(c, CORE, "\n".join(lines))
    return fn


def mut_ts_trigger_after_algorithm(c: Path):
    trigger, lines = take_trigger(c, TS_HEADING)
    i = next(i for i, ln in enumerate(lines) if ln.strip() == ALGO_HEADING)
    lines[i + 1:i + 1] = ["", trigger]
    write(c, CORE, "\n".join(lines))


def mut_sr_trigger_before_heading(c: Path):
    trigger, lines = take_trigger(c, SR_HEADING)
    i = next(i for i, ln in enumerate(lines) if ln.strip() == SR_HEADING)
    lines[i:i] = [trigger, ""]
    write(c, CORE, "\n".join(lines))


def mut_heading_renamed(heading: str, new: str):
    def fn(c: Path):
        need_entry(heading)
        need_ref(c)
        lines = read(c, CORE).split("\n")
        i = next(i for i, ln in enumerate(lines) if ln.strip() == heading)
        lines[i] = new
        write(c, CORE, "\n".join(lines))
    return fn


def mut_ref_deleted(c: Path):
    need_entry(TS_HEADING)
    need_entry(SR_HEADING)
    need_ref(c)
    (c / REF).unlink()


def mut_readme_row_deleted(heading: str, prefix: str):
    def fn(c: Path):
        need_entry(heading)
        need_ref(c)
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


def mut_ref_replace_first(old: str, new: str):
    def fn(c: Path):
        need_ref(c)
        text = read(c, REF)
        if old not in text:
            raise Pending(f"text not found in Ref: {old!r}")
        write(c, REF, text.replace(old, new, 1))
    return fn


# ---- rows ------------------------------------------------------------------
# (id, label, mutate_fn or None, (file, expected substring) or None, forbidden substring or None, special)
ROWS = []


def row(rid, label, fn, expected, special=None, forbid=None):
    ROWS.append((rid, label, fn, expected, forbid, special))


def ref_msg(msg, ref=None):
    return ((ref or REF) + ":", msg)


def core_msg(msg):
    return (CORE + ":", msg)


def readme_msg(msg):
    return (README + ":", msg)


def no_trigger(heading):
    return OD_PREFIX + f"stub '{heading}' has no trigger sentence for '{entry_ref(heading)}'"


row("B0", "baseline", lambda c: None, ("", "lint_plugin: 0 problem(s)"), "clean")
row("B1", "ceiling equals size", None, None, "ceiling")
row("B2", "ceiling below O-02 ceiling", None, None, "ceiling-lowered")
row("T1", "TS trigger removed", mut_trigger_removed(TS_HEADING), core_msg(no_trigger(TS_HEADING)))
row("T2", "TS trigger moved below the tick algorithm heading", mut_ts_trigger_after_algorithm,
    core_msg(no_trigger(TS_HEADING)))
row("T3", "SR trigger removed", mut_trigger_removed(SR_HEADING), core_msg(no_trigger(SR_HEADING)))
row("T4", "SR trigger moved before the SR heading (binding)", mut_sr_trigger_before_heading,
    core_msg(no_trigger(SR_HEADING)), None, forbid=no_trigger(TS_HEADING))
row("T5", "SR heading renamed", mut_heading_renamed(SR_HEADING, "### Salvage and restore"),
    core_msg(OD_PREFIX + f"no stub heading '{SR_HEADING}'"))
row("T6", "TS heading renamed", mut_heading_renamed(TS_HEADING, "## Tick start"),
    core_msg(OD_PREFIX + f"no stub heading '{TS_HEADING}'"))
row("T7", "reference deleted", mut_ref_deleted,
    ref_msg(OD_PREFIX + f"reference file '{entry_ref(TS_HEADING)}' does not exist", entry_ref(TS_HEADING)))
row("T8", "TS README row deleted",
    mut_readme_row_deleted(TS_HEADING, "| Tick start \u2014 reconciliation and preconditions |"),
    readme_msg(OD_PREFIX + "README layout table missing row '| Tick start \u2014 reconciliation and preconditions |"))
row("T9", "SR README row deleted", mut_readme_row_deleted(SR_HEADING, "| Salvage-and-restore |"),
    readme_msg(OD_PREFIX + "README layout table missing row '| Salvage-and-restore |"))
row("C1", "core one byte above ceiling", mut_core_plus_one,
    None if CEILING is None else
    core_msg(CC_PREFIX + f"{CEILING + 1} bytes, above the ceiling CORE_CEILING_BYTES = {CEILING}"))
row("L1", "Ref link into the core broken",
    mut_ref_replace_first("](../skills/agentic-backlog/SKILL.md#stage-commits)",
                          "](../skills/agentic-backlog/SKILL.md#zz-nope)"),
    ref_msg("broken anchor ../skills/agentic-backlog/SKILL.md#zz-nope"))
row("L2", "Ref self link broken", mut_ref_replace_first("](#salvage-and-restore)", "](#zz-nope)"),
    ref_msg("broken anchor #zz-nope"))


def lint_run(c: Path):
    proc = subprocess.run([PY, "-I", "-B", str(c / "scripts/lint_plugin.py"), str(c)],
                          capture_output=True, text=True, timeout=300)
    return proc.returncode, proc.stdout + proc.stderr


def run_row(args):
    tpl, (rid, label, fn, expected, forbid, special) = args
    c = Path(tempfile.mkdtemp(prefix="mut-c-", dir=TMP))
    try:
        shutil.copytree(tpl, c, dirs_exist_ok=True)
        if special == "ceiling":
            if CEILING is None:
                return rid, label, "PENDING", "CORE_CEILING_BYTES does not exist in the lint module"
            size = len((c / CORE).read_bytes())
            return rid, label, ("ok" if CEILING == size else "FAILED"), \
                f"CORE_CEILING_BYTES={CEILING}, core={size} bytes"
        if special == "ceiling-lowered":
            if CEILING is None:
                return rid, label, "PENDING", "CORE_CEILING_BYTES does not exist in the lint module"
            if CEILING >= O02_CEILING:
                return rid, label, "PENDING", \
                    f"CORE_CEILING_BYTES={CEILING} is not below the O-02 ceiling {O02_CEILING}"
            return rid, label, "ok", f"CORE_CEILING_BYTES={CEILING} < {O02_CEILING}"
        try:
            fn(c)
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
        lines = out.split("\n")
        found = any(ln.startswith(where) and msg in ln for ln in lines)
        leaked = forbid is not None and any(forbid in ln for ln in lines)
        good = code == 1 and found and not leaked
        if good:
            detail = f"exit {code}; found expected message at {where.rstrip(': ')}"
            if forbid is not None:
                detail += "; forbidden message absent"
        else:
            tail = "; traceback in output" if "Traceback" in out else ""
            detail = (f"exit {code}; missing: {where}{'' if where.endswith(': ') else ' '}{msg}"
                      f"; last: {last}{tail}")
            if leaked:
                detail += f"; forbidden message present: {forbid}"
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
