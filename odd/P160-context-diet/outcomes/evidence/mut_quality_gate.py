#!/usr/bin/env python3
"""Mutant runner for card O-02 (P160-context-diet): quality gate on demand.

Each row applies one mutation to a fresh copy C of the working tree and runs
`python3 -I -B C/scripts/lint_plugin.py C`; the lint must exit 1 and print a line
that starts with the row's file (`<file>:`; for a [Ref] row the reference file, for
a [core] row the core skill) and contains the row's expected message. Row B0
expects a clean lint (exit 0, `0 problem(s)`); B1 and B2 compare
CORE_CEILING_BYTES with the byte size of the core and with the O-01 ceiling.

Pin constants (GO_*, TEST_SUMMARY_REASONS, TS_ANCHORS, CG_*, SV_BACKLOG_PINS,
OD_SECTIONS, CORE_CEILING_BYTES, ...) are read from the branch's lint module at
run time. A row whose prerequisite does not exist yet (the reference file, the
registry entry, the lowered ceiling) is reported PENDING and counts as failed:
that is the expected red state before the implementation. Rows N-* appear only
when a pin count differs from the card's numbers.

usage: python3 -I -B mut_quality_gate.py <repo> <scratch dir>
"""
import importlib.util
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

if len(sys.argv) != 3:
    sys.exit("usage: mut_quality_gate.py <repo> <scratch-dir>")
REPO = Path(sys.argv[1]).resolve()
TMP = Path(sys.argv[2]).resolve()
TMP.mkdir(parents=True, exist_ok=True)
PY = shutil.which("python3") or sys.executable

spec = importlib.util.spec_from_file_location("lintmod", REPO / "scripts/lint_plugin.py")
lint = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lint)

CORE = "skills/agentic-backlog/SKILL.md"
README = "README.md"
O01_CEILING = 117821
REF = getattr(lint, "QG_REF", "references/backlog-quality-gate.md")
QG_HEADING = "## Quality gate"
OD_PREFIX = getattr(lint, "OD_PREFIX", "on-demand contract: ")
CC_PREFIX = getattr(lint, "CC_PREFIX", "core-ceiling contract: ")
GO_PREFIX = lint.GO_PREFIX
TS_PREFIX = lint.TS_PREFIX
CG_PREFIX = lint.CG_PREFIX
SV_PREFIX = lint.SV_PREFIX
INLINE_PREFIX = lint.INLINE_PREFIX
AN_PREFIX = lint.AN_PREFIX
BA_PREFIX = lint.BA_PREFIX
CEILING = getattr(lint, "CORE_CEILING_BYTES", None)
OD_SECTIONS = getattr(lint, "OD_SECTIONS", None) or ()
EXPECTED_COUNTS = {"GO_SENTENCES": 15, "GO_HANDOFF_ANCHORS": 6, "GO_HANDOFF_RETIRED": 3,
                   "TEST_SUMMARY_REASONS": 8, "TS_ANCHORS": 6, "CG_LINES": 7, "CG_ANCHORS": 11,
                   "SV_BACKLOG_PINS": 2}
GO_SENTENCES = list(lint.GO_SENTENCES)
GO_HANDOFF_ANCHORS = list(lint.GO_HANDOFF_ANCHORS)
GO_HANDOFF_RETIRED = list(lint.GO_HANDOFF_RETIRED)
TS_REASONS = list(lint.TEST_SUMMARY_REASONS)
TS_ANCHORS = list(lint.TS_ANCHORS)
CG_LINES = list(lint.CG_LINES)
CG_ANCHORS = list(lint.CG_ANCHORS)
SV_PINS = list(lint.SV_BACKLOG_PINS)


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


def need_ref(c: Path):
    if not (c / REF).is_file():
        raise Pending(f"reference file '{REF}' does not exist")


def need_registry():
    for sec in OD_SECTIONS:
        if sec.heading == QG_HEADING:
            return sec
    raise Pending(f"registry OD_SECTIONS has no entry '{QG_HEADING}'")


def with_newline(text: str) -> str:
    return text if text.endswith("\n") else text + "\n"


def append_lines(c: Path, rel: str, new_lines):
    write(c, rel, with_newline(read(c, rel)) + "".join(ln + "\n" for ln in new_lines))


def delete_all(c: Path, rel: str, needle: str):
    """Delete every occurrence of `needle` from the file; the needle must be there."""
    text = read(c, rel)
    assert needle in text, f"text not found in {rel}: {needle!r}"
    write(c, rel, text.replace(needle, ""))


def ref_lines(c: Path):
    return read(c, REF).split("\n")


def lines_matching(lines, pred, what: str):
    hit = [i for i, ln in enumerate(lines) if pred(ln)]
    assert hit, f"no Ref line for {what}"
    return hit


def block_start(lines, block, name: str) -> int:
    start, offset = lint._cg_block_at(lines, block)
    assert start is not None and offset is None, f"the {name} block is not in Ref, in order"
    return start - 1


# ---- mutations -------------------------------------------------------------

def mut_ref_deleted(c: Path):
    need_registry()
    need_ref(c)
    (c / REF).unlink()


def mut_missing_ref(c: Path):
    """The T4 mutation for rows M1-M7 (no registry needed: the file just goes away)."""
    need_ref(c)
    (c / REF).unlink()


def mut_trigger_removed(c: Path):
    sec = need_registry()
    need_ref(c)
    text = read(c, CORE)
    if sec.trigger not in text:
        raise Pending("trigger sentence is not in the core")
    write(c, CORE, text.replace(sec.trigger, "", 1))


def mut_trigger_below(c: Path):
    sec = need_registry()
    need_ref(c)
    text = read(c, CORE)
    if sec.trigger not in text:
        raise Pending("trigger sentence is not in the core")
    lines = text.replace(sec.trigger, "", 1).split("\n")
    i = next(i for i, ln in enumerate(lines) if ln.strip() == "## Commit message")
    lines[i + 1:i + 1] = ["", sec.trigger]
    write(c, CORE, "\n".join(lines))


def mut_stub_renamed(c: Path):
    sec = need_registry()
    need_ref(c)
    lines = read(c, CORE).split("\n")
    i = next(i for i, ln in enumerate(lines) if ln.strip() == sec.heading)
    lines[i] = "## Quality gates"
    write(c, CORE, "\n".join(lines))


def mut_readme_row_deleted(c: Path):
    need_registry()
    need_ref(c)
    lines = read(c, README).split("\n")
    h = next((i for i, ln in enumerate(lines) if ln.strip() == "### Loop skill layout"), None)
    if h is None:
        raise Pending("README has no '### Loop skill layout' table")
    i = next((i for i in range(h, len(lines)) if lines[i].startswith("| Quality gate |")), None)
    if i is None:
        raise Pending("README layout table has no '| Quality gate |' row")
    del lines[i]
    write(c, README, "\n".join(lines))


def mut_core_plus_one(c: Path):
    if CEILING is None:
        raise Pending("CORE_CEILING_BYTES does not exist in the lint module")
    p = c / CORE
    p.write_bytes(p.read_bytes() + b"x")


def mut_ref_delete_text(needle: str):
    def fn(c: Path):
        need_ref(c)
        delete_all(c, REF, needle)
    return fn


def mut_core_delete_text(needle: str):
    return lambda c: delete_all(c, CORE, needle)


def mut_ref_delete_text_to_core(needle: str):
    def fn(c: Path):
        need_ref(c)
        delete_all(c, REF, needle)
        append_lines(c, CORE, [needle])
    return fn


def mut_ref_append_line(line: str):
    def fn(c: Path):
        need_ref(c)
        append_lines(c, REF, [line])
    return fn


def mut_ref_delete_line_strip_equal(target: str, to_core: bool):
    def fn(c: Path):
        need_ref(c)
        lines = ref_lines(c)
        hit = set(lines_matching(lines, lambda ln: ln.strip() == target, "the capture line"))
        write(c, REF, "\n".join(ln for i, ln in enumerate(lines) if i not in hit))
        if to_core:
            append_lines(c, CORE, [target])
    return fn


def mut_ref_delete_line_with(pred, what: str, to_core: bool):
    def fn(c: Path):
        need_ref(c)
        lines = ref_lines(c)
        hit = set(lines_matching(lines, pred, what))
        moved = [lines[i] for i in sorted(hit)]
        write(c, REF, "\n".join(ln for i, ln in enumerate(lines) if i not in hit))
        if to_core:
            append_lines(c, CORE, moved)
    return fn


def mut_block_first_line_deleted(block, name: str):
    def fn(c: Path):
        need_ref(c)
        lines = ref_lines(c)
        del lines[block_start(lines, block, name)]
        write(c, REF, "\n".join(lines))
    return fn


def mut_reuse_else(c: Path):
    need_ref(c)
    lines = ref_lines(c)
    start = block_start(lines, lint.CG_REUSE_BLOCK, "reuse")
    k = next(k for k, ln in enumerate(lint.CG_REUSE_BLOCK) if ln.strip() == "else")
    old = lines[start + k]
    lines[start + k] = old[:len(old) - len(old.lstrip())] + "else :"
    write(c, REF, "\n".join(lines))


def mut_preflight_to_core(c: Path):
    need_ref(c)
    lines = ref_lines(c)
    start = block_start(lines, lint.CG_PREFLIGHT_BLOCK, "preflight")
    n = len(lint.CG_PREFLIGHT_BLOCK)
    moved = lines[start:start + n]
    del lines[start:start + n]
    write(c, REF, "\n".join(lines))
    append_lines(c, CORE, moved)


def mut_pin_moved_after_step4(c: Path):
    need_ref(c)
    pin = lint.AN_STEP3_PIN
    lines = ref_lines(c)
    i3 = next((i for i, ln in enumerate(lines) if pin in ln), None)
    assert i3 is not None, "the step 3 pin is not in Ref"
    lines[i3] = lines[i3].replace(pin, "")
    i4 = next(i for i, ln in enumerate(lines) if ln.startswith(lint.AN_STEP4_START))
    lines.insert(i4 + 1, pin)
    write(c, REF, "\n".join(lines))


def mut_pr_pin_deleted(c: Path):
    lines = read(c, CORE).split("\n")
    i = next(i for i, ln in enumerate(lines) if lint.AN_PR_LINE in ln and lint.AN_PR_PIN in ln)
    lines[i] = lines[i].replace(lint.AN_PR_PIN, "")
    write(c, CORE, "\n".join(lines))


def mut_ref_replace_first(old: str, new: str):
    def fn(c: Path):
        need_ref(c)
        text = read(c, REF)
        assert old in text, f"text not found in Ref: {old!r}"
        write(c, REF, text.replace(old, new, 1))
    return fn


# ---- rows ------------------------------------------------------------------
# (id, label, mutate_fn or None, (file, expected substring) or None, special)
ROWS = []


def row(rid, label, fn, expected, special=None):
    ROWS.append((rid, label, fn, expected, special))


def ref_msg(msg):
    return (REF + ":", msg)


def core_msg(msg):
    return (CORE + ":", msg)


def ref_msg_line1(msg):
    return (REF + ":1: ", msg)


_sec = next((s for s in OD_SECTIONS if s.heading == QG_HEADING), None)
_h = QG_HEADING
_r = _sec.reference if _sec else REF

row("B0", "baseline", lambda c: None, ("", "lint_plugin: 0 problem(s)"), "clean")
row("B1", "ceiling equals size", None, None, "ceiling")
row("B2", "ceiling below O-01 ceiling", None, None, "ceiling-lowered")
row("T1", "trigger removed", mut_trigger_removed,
    core_msg(OD_PREFIX + f"stub '{_h}' has no trigger sentence for '{_r}'"))
row("T2", "trigger below commit message", mut_trigger_below,
    core_msg(OD_PREFIX + f"stub '{_h}' has no trigger sentence for '{_r}'"))
row("T3", "stub heading renamed", mut_stub_renamed, core_msg(OD_PREFIX + f"no stub heading '{_h}'"))
row("T4", "reference deleted", mut_ref_deleted, (_r + ":", OD_PREFIX + f"reference file '{_r}' does not exist"))
row("T5", "README row deleted", mut_readme_row_deleted,
    ("README.md:", OD_PREFIX + "README layout table missing row '| Quality gate |"))
row("C1", "core one byte above ceiling", mut_core_plus_one,
    None if CEILING is None else
    core_msg(CC_PREFIX + f"{CEILING + 1} bytes, above the ceiling CORE_CEILING_BYTES = {CEILING}"))

# gate-output
row("G1", "capture line deleted from Ref", mut_ref_delete_line_strip_equal(lint.GO_CAPTURE_LINE, False),
    ref_msg(GO_PREFIX + f"missing capture line '{lint.GO_CAPTURE_LINE}'"))
row("G2", "capture line moved to the core", mut_ref_delete_line_strip_equal(lint.GO_CAPTURE_LINE, True),
    ref_msg(GO_PREFIX + f"missing capture line '{lint.GO_CAPTURE_LINE}'"))
row("G3", "section start deleted from Ref", mut_ref_delete_text(lint.GO_SECTION),
    ref_msg(GO_PREFIX + f"missing section '{lint.GO_SECTION}'"))
row("G4", "section end deleted from Ref", mut_ref_delete_text(lint.GO_SECTION_END),
    ref_msg(GO_PREFIX + f"section not before '{lint.GO_SECTION_END}'"))
for n, s in enumerate(GO_SENTENCES, 1):
    row(f"G5-{n}", f"gate-output sentence {n}/{len(GO_SENTENCES)} deleted from Ref", mut_ref_delete_text(s),
        ref_msg(GO_PREFIX + f"missing sentence '{s}'"))
row("G6", "file anchor deleted from Ref", mut_ref_delete_text(lint.GO_FILE_ANCHORS[0]),
    ref_msg(GO_PREFIX + f"missing anchor '{lint.GO_FILE_ANCHORS[0]}'"))
for n, a in enumerate(GO_HANDOFF_ANCHORS[0:5], 1):
    row(f"G7-{n}", f"handoff anchor {n} deleted from Ref", mut_ref_delete_text(a),
        ref_msg(GO_PREFIX + f"missing handoff anchor '{a}'"))
row("G8", "handoff anchor 6 deleted from the core", mut_core_delete_text(GO_HANDOFF_ANCHORS[5]),
    core_msg(GO_PREFIX + f"missing handoff anchor '{GO_HANDOFF_ANCHORS[5]}'"))
for n, r in enumerate(GO_HANDOFF_RETIRED, 1):
    row(f"G9-{n}", f"retired handoff wording {n} appended to Ref", mut_ref_append_line(r),
        ref_msg(GO_PREFIX + f"retired handoff wording '{r}'"))

row("G9-core", "retired handoff wording 1 appended to the core",
    lambda c: append_lines(c, CORE, [GO_HANDOFF_RETIRED[0]]),
    core_msg(GO_PREFIX + f"retired handoff wording '{GO_HANDOFF_RETIRED[0]}'"))

# test-summary
for n, t in enumerate(TS_REASONS[0:6], 1):
    row(f"S1-{n}", f"test-summary fixed string {n} deleted from Ref", mut_ref_delete_text(t),
        ref_msg(TS_PREFIX + f"missing fixed string '{t}'"))
for n, a in enumerate(TS_ANCHORS[2:6], 1):
    row(f"S2-{n}", f"test-summary anchor {n + 2} deleted from Ref", mut_ref_delete_text(a),
        ref_msg(TS_PREFIX + f"missing anchor '{a}'"))
row("S3", "test-summary anchor 4 moved to the core", mut_ref_delete_text_to_core(TS_ANCHORS[3]),
    ref_msg(TS_PREFIX + f"missing anchor '{TS_ANCHORS[3]}'"))

# cheap-gate
row("K1", "reuse block first line deleted from Ref", mut_block_first_line_deleted(lint.CG_REUSE_BLOCK, "reuse"),
    ref_msg(CG_PREFIX + "missing block 'reuse'"))
row("K2", "pre-flight block first line deleted from Ref",
    mut_block_first_line_deleted(lint.CG_PREFLIGHT_BLOCK, "preflight"),
    ref_msg(CG_PREFIX + "missing block 'preflight'"))
row("K3", "reuse block else changed", mut_reuse_else, ref_msg(CG_PREFIX + "block 'reuse' differs at line"))
row("K4", "pre-flight block moved to the core", mut_preflight_to_core,
    ref_msg(CG_PREFIX + "missing block 'preflight'"))
for n, ln in enumerate(CG_LINES, 1):
    row(f"K5-{n}", f"cheap-gate fixed line {n}/{len(CG_LINES)} deleted from Ref", mut_ref_delete_text(ln),
        ref_msg(CG_PREFIX + f"missing fixed string '{ln}'"))
for n, a in enumerate(CG_ANCHORS[1:10], 1):
    row(f"K6-{n}", f"cheap-gate anchor {n + 1} deleted from Ref", mut_ref_delete_text(a),
        ref_msg(CG_PREFIX + f"missing anchor '{a}'"))

# scoped-verification
for n, p in enumerate(SV_PINS[0:2], 1):
    row(f"V{n}", f"scoped-verification pin {n} line deleted from Ref",
        mut_ref_delete_line_with(lambda ln, p=p: lint.normalize(p) in lint.normalize(ln),
                                 f"pin {p!r}", False),
        ref_msg(SV_PREFIX + f"missing pinned text '{p}'"))
row("V3", "scoped-verification pin 1 line moved to the core",
    mut_ref_delete_line_with(lambda ln: lint.normalize(SV_PINS[0]) in lint.normalize(ln),
                             f"pin {SV_PINS[0]!r}", True),
    ref_msg(SV_PREFIX + f"missing pinned text '{SV_PINS[0]}'"))

# inline-roles
_absent = lambda ln: lint.ABSENT_DEFAULT in lint.normalize(ln).lower()  # noqa: E731
_inline_msg = INLINE_PREFIX + f"missing '{lint.ABSENT_DEFAULT}' (default of the Execution field)"
row("I1", "Execution default line deleted from Ref",
    mut_ref_delete_line_with(_absent, "the Execution default", False), ref_msg(_inline_msg))
row("I2", "Execution default line moved to the core",
    mut_ref_delete_line_with(_absent, "the Execution default", True), ref_msg(_inline_msg))

# artifact-notes
_an3 = AN_PREFIX + f"agentic-backlog step 3 missing '{lint.AN_STEP3_PIN}'"
row("A1", "step 3 pin deleted from Ref", mut_ref_delete_text(lint.AN_STEP3_PIN), ref_msg(_an3))
row("A2", "step 3 pin moved after step 4", mut_pin_moved_after_step4, ref_msg(_an3))
row("A3", "step 3 pin moved to the core", mut_ref_delete_text_to_core(lint.AN_STEP3_PIN), ref_msg(_an3))
row("A4", "PR body pin deleted from the core", mut_pr_pin_deleted,
    core_msg(AN_PREFIX + f"agentic-backlog PR body missing '{lint.AN_PR_PIN}'"))

# backlog-archive
row("X1", "archive skill named in Ref", mut_ref_append_line(lint.BA_NAME),
    ref_msg(BA_PREFIX + f"names '{lint.BA_NAME}' (the loop never runs the archive skill)"))

row("X2", "archive skill named in the core",
    lambda c: append_lines(c, CORE, [lint.BA_NAME]),
    core_msg(BA_PREFIX + f"names '{lint.BA_NAME}' (the loop never runs the archive skill)"))

# links
row("L1", "Ref link into the core broken",
    mut_ref_replace_first("](../skills/agentic-backlog/SKILL.md#failure-handling)",
                          "](../skills/agentic-backlog/SKILL.md#zz-nope)"),
    ref_msg("broken anchor ../skills/agentic-backlog/SKILL.md#zz-nope"))
row("L2", "Ref self link broken", mut_ref_replace_first("](#quality-gate)", "](#zz-nope)"),
    ref_msg("broken anchor #zz-nope"))

# missing Ref: the T4 mutation, one row per check
for rid, label, msg in (
        ("M1", "inline", INLINE_PREFIX + "file does not exist"),
        ("M2", "test-summary", TS_PREFIX + "file does not exist"),
        ("M3", "gate-output", GO_PREFIX + "file does not exist"),
        ("M4", "cheap-gate", CG_PREFIX + "missing block 'reuse'"),
        ("M5", "scoped-verification", SV_PREFIX + "file does not exist"),
        ("M6", "artifact-notes", AN_PREFIX + f"cannot read {REF}"),
        ("M7", "backlog-archive", BA_PREFIX + "file does not exist")):
    row(rid, f"Ref missing, {label}", mut_missing_ref, ref_msg_line1(msg))


def lint_run(c: Path):
    proc = subprocess.run([PY, "-I", "-B", str(c / "scripts/lint_plugin.py"), str(c)],
                          capture_output=True, text=True, timeout=300)
    return proc.returncode, proc.stdout + proc.stderr


def run_row(args):
    tpl, (rid, label, fn, expected, special) = args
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
            if CEILING >= O01_CEILING:
                return rid, label, "PENDING", \
                    f"CORE_CEILING_BYTES={CEILING} is not below the O-01 ceiling {O01_CEILING}"
            return rid, label, "ok", f"CORE_CEILING_BYTES={CEILING} < {O01_CEILING}"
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
        found = any(ln.startswith(where) and msg in ln for ln in out.split("\n"))
        good = code == 1 and found
        if good:
            detail = f"exit {code}; found expected message at {where.rstrip(': ')}"
        else:
            tail = "; traceback in output" if "Traceback" in out else ""
            detail = (f"exit {code}; missing: {where}{'' if where.endswith(': ') else ' '}{msg}"
                      f"; last: {last}{tail}")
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
    for name, have in (("GO_SENTENCES", len(GO_SENTENCES)), ("GO_HANDOFF_ANCHORS", len(GO_HANDOFF_ANCHORS)),
                       ("GO_HANDOFF_RETIRED", len(GO_HANDOFF_RETIRED)), ("TEST_SUMMARY_REASONS", len(TS_REASONS)),
                       ("TS_ANCHORS", len(TS_ANCHORS)), ("CG_LINES", len(CG_LINES)),
                       ("CG_ANCHORS", len(CG_ANCHORS)), ("SV_BACKLOG_PINS", len(SV_PINS))):
        if have != EXPECTED_COUNTS[name]:
            results.append(("N-" + name, "entry count", "FAILED",
                            f"{name} has {have} entries, the card says {EXPECTED_COUNTS[name]}"))
    for rid, label, status, detail in results:
        print(scrub(f"{rid} {label}: {status} \u2014 {detail}"))
    failed = sum(1 for r in results if r[2] != "ok")
    print(f"rows: {len(results)}; ok: {len(results) - failed}; failed: {failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
