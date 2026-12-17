#!/usr/bin/env python3
"""Mutant runner for card O-04 (P160-context-diet): GitHub source and emission points on demand.

Each row applies one mutation to a fresh copy C of the working tree and runs
`python3 -I -B C/scripts/lint_plugin.py C`; the lint must exit 1 and print a line
that starts with the row's file (`<file>:`; GS = references/backlog-github-source.md,
EE = references/backlog-event-emission.md, the core skill, or README.md) and contains
the row's expected message. Row B0 expects a clean lint (exit 0, `0 problem(s)`); B1 and
B2 compare CORE_CEILING_BYTES with the byte size of the core and with the O-03 ceiling.

OD_SECTIONS, GH_REF, EE_REF, EVENT_EMISSION_SECTION, LS_GITHUB_HEADING and
CORE_CEILING_BYTES are read from the branch's lint module at run time. Registry entries
are found by heading, never by index or by registry length; no row is keyed on the last
README row. A row whose prerequisite does not exist yet (GS, EE, a registry entry, the
lowered ceiling) is reported PENDING and counts as failed: that is the expected red
state before the implementation. Rows E5 and S3 are binding rows: the moved pin text
is placed in the core, and the check on the reference file must still fail.

usage: python3 -I -B mut_github_emission.py <repo> <scratch dir>
"""
import importlib.util
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

if len(sys.argv) != 3:
    sys.exit("usage: mut_github_emission.py <repo> <scratch-dir>")
REPO = Path(sys.argv[1]).resolve()
TMP = Path(sys.argv[2]).resolve()
TMP.mkdir(parents=True, exist_ok=True)
PY = shutil.which("python3") or sys.executable

spec = importlib.util.spec_from_file_location("lintmod", REPO / "scripts/lint_plugin.py")
lint = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lint)

CORE = "skills/agentic-backlog/SKILL.md"
README = "README.md"
O03_CEILING = 93136
GS = getattr(lint, "GH_REF", "references/backlog-github-source.md")
EE = getattr(lint, "EE_REF", "references/backlog-event-emission.md")
EE_SECTION = getattr(lint, "EVENT_EMISSION_SECTION", "## Emission points")
GS_SECTION = "## GitHub source"
GS_STUB = "### GitHub source"
EE_STUB = "### Emission points"
FILE_STUB = "### File source"
PROJECT_CONFIG = "## Project config"
UNIT_RESULTS = "### Unit Results"
OD_PREFIX = getattr(lint, "OD_PREFIX", "on-demand contract: ")
CC_PREFIX = getattr(lint, "CC_PREFIX", "core-ceiling contract: ")
EVENT_PREFIX = getattr(lint, "EVENT_PREFIX", "event-log contract: ")
LS_PREFIX = getattr(lint, "LS_PREFIX", "loop-state contract: ")
LS_HEADING = getattr(lint, "LS_GITHUB_HEADING", GS_SECTION)
LS_MARKER = getattr(lint, "LS_MARKER", "<!-- agentic-backlog-state ")
LS_LABEL = getattr(lint, "LS_LABEL", "agent:unblocked")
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


def need_file(c: Path, rel: str, what: str):
    if not (c / rel).is_file():
        raise Pending(f"{what} '{rel}' does not exist")


def entry_ref(heading: str, default: str) -> str:
    for sec in OD_SECTIONS:
        if sec.heading == heading:
            return sec.reference
    return default


def take_trigger(c: Path, heading: str, ref: str):
    """Remove the entry's trigger sentence from the core; return (trigger, remaining lines)."""
    sec = need_entry(heading)
    need_file(c, ref, "reference file")
    text = read(c, CORE)
    if sec.trigger not in text:
        raise Pending(f"trigger sentence of '{heading}' is not in the core")
    return sec.trigger, text.replace(sec.trigger, "", 1).split("\n")


def heading_index(lines, heading: str) -> int:
    i = next((i for i, ln in enumerate(lines) if ln.strip() == heading), None)
    if i is None:
        raise Pending(f"core has no heading line '{heading}'")
    return i


# ---- mutations -------------------------------------------------------------

def mut_trigger_removed(heading: str, ref: str):
    def fn(c: Path):
        _, lines = take_trigger(c, heading, ref)
        write(c, CORE, "\n".join(lines))
    return fn


def mut_trigger_after(heading: str, ref: str, anchor: str):
    """Move the trigger to the line after the heading `anchor` (outside the stub span)."""
    def fn(c: Path):
        trigger, lines = take_trigger(c, heading, ref)
        i = heading_index(lines, anchor)
        lines[i + 1:i + 1] = ["", trigger]
        write(c, CORE, "\n".join(lines))
    return fn


def mut_heading_renamed(heading: str, new: str, ref: str):
    def fn(c: Path):
        need_entry(heading)
        need_file(c, ref, "reference file")
        lines = read(c, CORE).split("\n")
        lines[heading_index(lines, heading)] = new
        write(c, CORE, "\n".join(lines))
    return fn


def mut_file_deleted(rel: str, heading=None):
    """Delete `rel`; `heading` is given only for the rows that need its registry entry (the T rows)."""
    def fn(c: Path):
        if heading is not None:
            need_entry(heading)
        need_file(c, rel, "file")
        (c / rel).unlink()
    return fn


def mut_readme_row_deleted(heading: str, prefix: str, ref: str):
    def fn(c: Path):
        need_entry(heading)
        need_file(c, ref, "reference file")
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


def mut_replace(rel: str, old: str, new: str, count: int = 1):
    """Replace `old` in the file `rel` (count 1 = first occurrence, -1 = every occurrence)."""
    def fn(c: Path):
        need_file(c, rel, "file")
        text = read(c, rel)
        if old not in text:
            raise Pending(f"text not found in {rel}: {old!r}")
        write(c, rel, text.replace(old, new, count))
    return fn


def mut_unbacktick(rel: str, value: str):
    return mut_replace(rel, f"`{value}`", value, -1)


def mut_core_replace_on_line(anchor: str, old: str, new: str):
    """On the core line that contains `anchor`, replace `old` by `new`."""
    def fn(c: Path):
        lines = read(c, CORE).split("\n")
        i = next((i for i, ln in enumerate(lines) if anchor in ln), None)
        if i is None or old not in lines[i]:
            raise Pending(f"core line with {anchor!r} and {old!r} not found")
        lines[i] = lines[i].replace(old, new, 1)
        write(c, CORE, "\n".join(lines))
    return fn


def mut_core_append(line: str):
    def fn(c: Path):
        text = read(c, CORE)
        write(c, CORE, text + ("" if text.endswith("\n") else "\n") + line + "\n")
    return fn


def mut_move_line_to_core(rel: str, needle: str, after_heading):
    """Delete the line of `rel` that holds `needle` and put it in the core: appended (after_heading None)
    or right after the core line that equals `after_heading`."""
    def fn(c: Path):
        need_file(c, rel, "file")
        lines = read(c, rel).split("\n")
        i = next((i for i, ln in enumerate(lines) if needle in ln), None)
        if i is None:
            raise Pending(f"no line with {needle!r} in {rel}")
        moved = lines.pop(i)
        write(c, rel, "\n".join(lines))
        core = read(c, CORE).split("\n")
        if after_heading is None:
            core = core + [moved, ""] if core[-1] == "" else core + ["", moved, ""]
            core = [x for x in core]
        else:
            core.insert(heading_index(core, after_heading) + 1, moved)
        write(c, CORE, "\n".join(core))
    return fn


def mut_ee_marker_line_to_core(c: Path):
    mut_move_line_to_core(EE, "`event: pr-push`", None)(c)


def mut_gs_state_line_to_core(c: Path):
    mut_move_line_to_core(GS, LS_MARKER, GS_STUB)(c)


def mut_gs_delete_state_line(c: Path):
    need_file(c, GS, "file")
    lines = read(c, GS).split("\n")
    i = next((i for i, ln in enumerate(lines) if LS_MARKER in ln), None)
    if i is None:
        raise Pending(f"no line with {LS_MARKER!r} in {GS}")
    del lines[i]
    write(c, GS, "\n".join(lines))


def mut_file_source_label(c: Path):
    lines = read(c, CORE).split("\n")
    start = heading_index(lines, FILE_STUB)
    end = next((i for i in range(start + 1, len(lines)) if re.match(r"#{1,3} ", lines[i])), len(lines))
    body = "\n".join(lines[start:end])
    if LS_LABEL not in body:
        raise Pending(f"'{FILE_STUB}' section has no '{LS_LABEL}'")
    lines[start:end] = body.replace(LS_LABEL, "agent:unblock").split("\n")
    write(c, CORE, "\n".join(lines))


# ---- rows ------------------------------------------------------------------
# (id, label, mutate_fn or None, (file, expected substring) or None, forbidden substring or None, special)
ROWS = []


def row(rid, label, fn, expected, special=None, forbid=None):
    ROWS.append((rid, label, fn, expected, forbid, special))


def msg_in(path, msg):
    return (path + ":", msg)


def no_trigger(heading, default):
    return OD_PREFIX + f"stub '{heading}' has no trigger sentence for '{entry_ref(heading, default)}'"


def no_stub(heading):
    return OD_PREFIX + f"no stub heading '{heading}'"


def ref_missing(heading, default):
    return OD_PREFIX + f"reference file '{entry_ref(heading, default)}' does not exist"


def readme_missing(prefix):
    return OD_PREFIX + f"README layout table missing row '{prefix}"


GS_ROW, EE_ROW = "| GitHub source |", "| Emission points |"
E_MARKER_MISSING = EVENT_PREFIX + f"type 'pr-push' has no 'event: pr-push' marker in '{EE_SECTION}'"
E_UNKNOWN = EVENT_PREFIX + "marker 'event: pr-pushed' names an unknown type"
LS_MISSING_MARKER = LS_PREFIX + f"'{LS_HEADING}' section does not mention '{LS_MARKER}'"
BROKEN = "broken anchor ../skills/agentic-backlog/SKILL.md#zz-nope"

row("B0", "baseline", lambda c: None, ("", "lint_plugin: 0 problem(s)"), "clean")
row("B1", "ceiling equals size", None, None, "ceiling")
row("B2", "ceiling below O-03 ceiling", None, None, "ceiling-lowered")
row("T1", "GS trigger removed", mut_trigger_removed(GS_STUB, GS), msg_in(CORE, no_trigger(GS_STUB, GS)))
row("T2", "GS trigger moved after the Project config heading",
    mut_trigger_after(GS_STUB, GS, PROJECT_CONFIG), msg_in(CORE, no_trigger(GS_STUB, GS)))
row("T3", "GS stub heading renamed", mut_heading_renamed(GS_STUB, "### GitHub issues", GS),
    msg_in(CORE, no_stub(GS_STUB)))
row("T4", "GS deleted", mut_file_deleted(GS, GS_STUB), msg_in(GS, ref_missing(GS_STUB, GS)))
row("T5", "GS README row deleted", mut_readme_row_deleted(GS_STUB, GS_ROW, GS),
    msg_in(README, readme_missing(GS_ROW)))
row("T6", "EE trigger removed", mut_trigger_removed(EE_STUB, EE), msg_in(CORE, no_trigger(EE_STUB, EE)))
row("T7", "EE trigger moved after the Unit Results heading",
    mut_trigger_after(EE_STUB, EE, UNIT_RESULTS), msg_in(CORE, no_trigger(EE_STUB, EE)))
row("T8", "EE stub heading renamed", mut_heading_renamed(EE_STUB, "### Emission point", EE),
    msg_in(CORE, no_stub(EE_STUB)))
row("T9", "EE deleted", mut_file_deleted(EE, EE_STUB), msg_in(EE, ref_missing(EE_STUB, EE)))
row("T10", "EE README row deleted", mut_readme_row_deleted(EE_STUB, EE_ROW, EE),
    msg_in(README, readme_missing(EE_ROW)))
row("C1", "core one byte above ceiling", mut_core_plus_one,
    None if CEILING is None else
    msg_in(CORE, CC_PREFIX + f"{CEILING + 1} bytes, above the ceiling CORE_CEILING_BYTES = {CEILING}"))
row("E1", "EE pr-push marker removed", mut_replace(EE, "7. `event: pr-push` \u2014 ", "7. \u2014 "),
    msg_in(EE, E_MARKER_MISSING))
row("E2", "EE marker names an unknown type", mut_replace(EE, "`event: pr-push`", "`event: pr-pushed`"),
    msg_in(EE, E_UNKNOWN))
row("E3", "EE source advisor-reviewed not backticked", mut_unbacktick(EE, "advisor-reviewed"),
    msg_in(EE, EVENT_PREFIX + f"source 'advisor-reviewed' not named in '{EE_SECTION}'"))
row("E4", "EE reason manual-step not backticked", mut_unbacktick(EE, "manual-step"),
    msg_in(EE, EVENT_PREFIX + f"reason 'manual-step' not named in '{EE_SECTION}'"))
row("E5", "pr-push marker line moved from EE to the core (binding)", mut_ee_marker_line_to_core,
    msg_in(EE, E_MARKER_MISSING))
row("E6", "core marker names an unknown type", mut_core_append("See `event: pr-pushed`."),
    msg_in(CORE, E_UNKNOWN))
row("E7", "EE emission section renamed", mut_replace(EE, "\n" + EE_SECTION + "\n", "\n## Emission\n"),
    msg_in(EE, EVENT_PREFIX + f"no '{EE_SECTION}' section"))
row("E8", "core status list loses split",
    mut_core_replace_on_line("Loop-managed fields per item:", "needs-input | split`)", "needs-input`)"),
    msg_in(CORE, EVENT_PREFIX + "statuses differ: skill"))
row("E9", "core stage line loses ci", mut_core_replace_on_line('"stage":', " | ci", ""),
    msg_in(CORE, EVENT_PREFIX + "stages differ: skill"))
row("E10", "EE deleted (check 9)", mut_file_deleted(EE),
    msg_in(EE, EVENT_PREFIX + f"{entry_ref(EE_STUB, EE)} does not exist"))
row("S1", "GS agent:unblocked changed", mut_replace(GS, LS_LABEL, "agent:unblock", -1),
    msg_in(GS, LS_PREFIX + f"'{LS_HEADING}' section does not mention '{LS_LABEL}'"))
row("S2", "GS state marker line deleted", mut_gs_delete_state_line, msg_in(GS, LS_MISSING_MARKER))
row("S3", "GS state marker line moved to the core (binding)", mut_gs_state_line_to_core,
    msg_in(GS, LS_MISSING_MARKER))
row("S4", "GS section heading renamed", mut_replace(GS, "\n" + GS_SECTION + "\n", "\n## GitHub\n"),
    msg_in(GS, LS_PREFIX + f"no '{LS_HEADING}' section"))
row("S5", "GS deleted (check 15)", mut_file_deleted(GS), msg_in(GS, LS_PREFIX + "file does not exist"))
row("S6", "File source loses agent:unblocked", mut_file_source_label,
    msg_in(CORE, LS_PREFIX + f"'{FILE_STUB}' section does not mention '{LS_LABEL}'"))
row("L1", "GS link into the core broken",
    mut_replace(GS, "#step-1b--resume-unblocked-items", "#zz-nope"), msg_in(GS, BROKEN))
row("L2", "EE link into the core broken", mut_replace(EE, "#unit-results", "#zz-nope"), msg_in(EE, BROKEN))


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
            if CEILING >= O03_CEILING:
                return rid, label, "PENDING", \
                    f"CORE_CEILING_BYTES={CEILING} is not below the O-03 ceiling {O03_CEILING}"
            return rid, label, "ok", f"CORE_CEILING_BYTES={CEILING} < {O03_CEILING}"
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
