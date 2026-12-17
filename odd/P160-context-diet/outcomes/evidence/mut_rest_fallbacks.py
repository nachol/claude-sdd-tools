#!/usr/bin/env python3
"""Mutant runner for card O-01 (P160-context-diet): REST fallbacks on demand.

Each row applies one mutation to a fresh copy C of the working tree and runs
`python3 -I -B C/scripts/lint_plugin.py C`; the lint must exit 1 and print the
row's expected substring. Row B0 expects a clean lint (exit 0, `0 problem(s)`),
row B1 compares CORE_CEILING_BYTES with the byte size of the core skill.

Pin constants (RM_PHRASES, EK_PHRASES, LS_REMOTE_ROWS, OD_SECTIONS,
CORE_CEILING_BYTES, ...) are read from the branch's lint module at run time.
A row whose prerequisite does not exist yet (reference file, registry, ceiling
constant, trigger sentence) is reported PENDING and counts as failed: that is
the expected red state before the implementation.

usage: python3 -I -B mut_rest_fallbacks.py <repo> <scratch dir>
"""
import importlib.util
import shutil
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

if len(sys.argv) != 3:
    sys.exit("usage: mut_rest_fallbacks.py <repo> <scratch-dir>")
REPO = Path(sys.argv[1]).resolve()
TMP = Path(sys.argv[2]).resolve()
TMP.mkdir(parents=True, exist_ok=True)
PY = shutil.which("python3") or sys.executable

spec = importlib.util.spec_from_file_location("lintmod", REPO / "scripts/lint_plugin.py")
lint = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lint)

CORE = "skills/agentic-backlog/SKILL.md"
README = "README.md"
BASELINE_BYTES = 126717
REF = getattr(lint, "RM_REF", "references/backlog-rest-fallbacks.md")
RM_PREFIX = lint.RM_PREFIX
EK_PREFIX = lint.EK_PREFIX
LS_PREFIX = lint.LS_PREFIX
OD_PREFIX = getattr(lint, "OD_PREFIX", "on-demand contract: ")
CC_PREFIX = getattr(lint, "CC_PREFIX", "core-ceiling contract: ")
RM_PHRASES = list(lint.RM_PHRASES)
EK_PHRASES = list(lint.EK_PHRASES)
LS_ROWS = list(lint.LS_REMOTE_ROWS)
LS_REST = lint.LS_REST
OD_SECTIONS = getattr(lint, "OD_SECTIONS", None)
CEILING = getattr(lint, "CORE_CEILING_BYTES", None)
EXPECTED_COUNTS = {"RM_PHRASES": 44, "EK_PHRASES": 26, "LS_REMOTE_ROWS": 5}


class Pending(Exception):
    """The row's prerequisite does not exist yet (red state)."""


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
    if not OD_SECTIONS:
        raise Pending("registry OD_SECTIONS does not exist in the lint module")
    return OD_SECTIONS[0]


def line_index(lines, prefix: str, what: str) -> int:
    for i, ln in enumerate(lines):
        if ln.startswith(prefix):
            return i
    raise AssertionError(f"no line starting with {what}: {prefix!r}")


# ---- mutations -------------------------------------------------------------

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
    text = text.replace(sec.trigger, "", 1)
    lines = text.split("\n")
    i = next(i for i, ln in enumerate(lines) if ln.strip() == "## Inflight registry")
    lines[i + 1:i + 1] = ["", sec.trigger]
    write(c, CORE, "\n".join(lines))


def mut_stub_renamed(c: Path):
    sec = need_registry()
    need_ref(c)
    lines = read(c, CORE).split("\n")
    i = next(i for i, ln in enumerate(lines) if ln.strip() == sec.heading)
    lines[i] = "## Remote ops"
    write(c, CORE, "\n".join(lines))


def mut_ref_deleted(c: Path):
    need_registry()
    need_ref(c)
    (c / REF).unlink()


def readme_row_index(lines, sec) -> int:
    h = next((i for i, ln in enumerate(lines) if ln.strip() == "### Loop skill layout"), None)
    if h is None:
        raise Pending("README has no '### Loop skill layout' table")
    prefix = "| " + sec.heading.lstrip("#").strip() + " | `" + sec.reference + "`"
    for i in range(h, len(lines)):
        if lines[i].startswith(prefix):
            return i
    raise Pending("README layout table has no row of the registry entry")


def mut_readme_row_deleted(c: Path):
    sec = need_registry()
    need_ref(c)
    lines = read(c, README).split("\n")
    del lines[readme_row_index(lines, sec)]
    write(c, README, "\n".join(lines))


def mut_readme_row_extra(c: Path):
    sec = need_registry()
    need_ref(c)
    lines = read(c, README).split("\n")
    i = readme_row_index(lines, sec)
    lines.insert(i + 1, "| X | `references/backlog-x.md` | never |")
    write(c, README, "\n".join(lines))


def mut_core_plus_one(c: Path):
    if CEILING is None:
        raise Pending("CORE_CEILING_BYTES does not exist in the lint module")
    p = c / CORE
    p.write_bytes(p.read_bytes() + b"x")


def ref_lines(c: Path):
    return read(c, REF).split("\n")


def ref_edit(c: Path, fn):
    need_ref(c)
    lines = ref_lines(c)
    fn(lines)
    write(c, REF, "\n".join(lines))


def mut_rule_not_next(c: Path):
    def fn(lines):
        i = line_index(lines, lint.RM_INTRO, "the intro")
        lines[i + 1:i + 1] = ["", "X"]
    ref_edit(c, fn)


def mut_endpoint_not_next(c: Path):
    def fn(lines):
        i = line_index(lines, lint.RM_RULE, "the REST-mode rule")
        lines[i + 1:i + 1] = ["", "X"]
    ref_edit(c, fn)


def mut_drop_phrase(prefix_const: str, phrase: str):
    def fn(lines):
        i = line_index(lines, prefix_const, "the paragraph")
        assert phrase in lines[i], f"phrase not on the Ref line: {phrase!r}"
        lines[i] = lines[i].replace(phrase, "")
    return lambda c: ref_edit(c, fn)


def mut_rest_row(row: str):
    def fn(lines):
        hit = [i for i, ln in enumerate(lines) if ln.startswith(row) and LS_REST in ln]
        assert hit, f"no Ref row starting {row!r} with {LS_REST!r}"
        for i in hit:
            lines[i] = lines[i].replace(LS_REST, "gh xpi")
    return lambda c: ref_edit(c, fn)


def mut_mode_row_removed(c: Path):
    lines = read(c, CORE).split("\n")
    del lines[line_index(lines, lint.RM_ROW, "the remote.mode row")]
    write(c, CORE, "\n".join(lines))


def mut_endpoint_row_moved(c: Path):
    lines = read(c, CORE).split("\n")
    i = line_index(lines, lint.RM_ROW, "the remote.mode row")
    lines.insert(i + 1, "")
    write(c, CORE, "\n".join(lines))


def mut_core_row_removed(c: Path):
    lines = read(c, CORE).split("\n")
    del lines[line_index(lines, "| Loop PRs |", "the core Loop PRs row")]
    write(c, CORE, "\n".join(lines))


def mut_ref_anchor_broken(c: Path):
    need_ref(c)
    old = "](../skills/agentic-backlog/SKILL.md#ci-failures)"
    text = read(c, REF)
    assert old in text, f"link not found in the reference: {old!r}"
    write(c, REF, text.replace(old, "](../skills/agentic-backlog/SKILL.md#zz-nope)"))


def mut_dir_for(rel: str):
    def fn(c: Path):
        (c / rel).unlink()
        (c / rel).mkdir()
    return fn


# ---- rows ------------------------------------------------------------------
# (id, label, mutate_fn or None, expected substring or None, special)
ROWS = []


def row(rid, label, fn, expected, special=None):
    ROWS.append((rid, label, fn, expected, special))


def od(msg: str) -> str:
    return OD_PREFIX + msg


_h = OD_SECTIONS[0].heading if OD_SECTIONS else "## Remote operations"
_r = OD_SECTIONS[0].reference if OD_SECTIONS else REF
row("B0", "baseline", lambda c: None, "lint_plugin: 0 problem(s)", "clean")
row("B1", "ceiling equals size", None, None, "ceiling")
row("T1", "trigger removed", mut_trigger_removed, od(f"stub '{_h}' has no trigger sentence for '{_r}'"))
row("T2", "trigger below inflight registry", mut_trigger_below, od(f"stub '{_h}' has no trigger sentence for '{_r}'"))
row("T3", "stub heading renamed", mut_stub_renamed, od(f"no stub heading '{_h}'"))
row("T4", "reference deleted", mut_ref_deleted, od(f"reference file '{_r}' does not exist"))
row("T5", "README row deleted", mut_readme_row_deleted, od("README layout table missing row '"))
row("T6", "README extra row", mut_readme_row_extra, od("README layout table has unexpected row '"))
row("C1", "core one byte above ceiling", mut_core_plus_one,
    None if CEILING is None else CC_PREFIX + f"{CEILING + 1} bytes, above the ceiling CORE_CEILING_BYTES = {CEILING}")
row("P1", "rule not next after intro", mut_rule_not_next,
    RM_PREFIX + f"rule out of place: must be the next paragraph after '{lint.RM_INTRO}'")
row("P2", "endpoint not next after rule", mut_endpoint_not_next, EK_PREFIX + "paragraph out of place")
for n, ph in enumerate(RM_PHRASES, 1):
    row(f"P3-{n}", f"rule phrase {n}/{len(RM_PHRASES)} deleted", mut_drop_phrase(lint.RM_RULE, ph),
        RM_PREFIX + f"rule missing phrase '{ph}'")
for n, ph in enumerate(EK_PHRASES, 1):
    row(f"P4-{n}", f"endpoint phrase {n}/{len(EK_PHRASES)} deleted", mut_drop_phrase(lint.EK_PARA, ph),
        EK_PREFIX + f"paragraph missing phrase '{ph}'")
for n, rw in enumerate(LS_ROWS, 1):
    row(f"P5-{n}", f"REST row {rw.strip('| ')} without gh api", mut_rest_row(rw),
        LS_PREFIX + f"Remote operations has no '{rw}' row with a REST fallback ('{LS_REST}')")
row("P6", "mode row removed", mut_mode_row_removed, RM_PREFIX + "missing config row")
row("P7", "endpoint row moved", mut_endpoint_row_moved, EK_PREFIX + "config row out of place")
row("P8", "core Loop PRs row removed", mut_core_row_removed,
    CORE + ":1: " + LS_PREFIX + "Remote operations has no '| Loop PRs |' row")
row("L1", "reference anchor broken", mut_ref_anchor_broken,
    "broken anchor ../skills/agentic-backlog/SKILL.md#zz-nope")
# U rows call the check function in-process (a directory in place of a file makes other checks
# crash before check 16/17 could print, so the subprocess route cannot see the "cannot read" line).
row("U1", "README unreadable", mut_dir_for(README), od("cannot read file (IsADirectoryError)"), "inproc16")
row("U2", "core unreadable (check 16)", mut_dir_for(CORE), od("cannot read file (IsADirectoryError)"), "inproc16")
row("U3", "core unreadable (check 17)", mut_dir_for(CORE), CC_PREFIX + "cannot read file", "inproc17")
LINT_LOCK = threading.Lock()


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
            good = CEILING == size and size < BASELINE_BYTES
            return rid, label, ("ok" if good else "FAILED"), \
                f"CORE_CEILING_BYTES={CEILING}, core={size} bytes, baseline={BASELINE_BYTES}"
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
        if special in ("inproc16", "inproc17"):
            check = lint.check_on_demand_contract if special == "inproc16" else lint.check_core_ceiling_contract
            with LINT_LOCK:
                saved = list(lint.problems)
                lint.problems.clear()
                try:
                    check(c)
                    out = "\n".join(lint.problems)
                finally:
                    lint.problems[:] = saved
            good = expected in out
            return rid, label, ("ok" if good else "FAILED"), \
                "found expected message" if good else f"missing: {expected}; got: {out[:200]}"
        if special == "clean":
            good = code == 0 and expected in out
            return rid, label, ("ok" if good else "FAILED"), f"exit {code}; {last}"
        good = code == 1 and expected in out
        return rid, label, ("ok" if good else "FAILED"), \
            f"exit {code}; " + ("found expected message" if expected in out else f"missing: {expected}") + \
            ("" if good else f"; last: {last}")
    finally:
        shutil.rmtree(c, ignore_errors=True)


def main() -> int:
    tpl = build_template()
    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(run_row, [(tpl, r) for r in ROWS]))
    finally:
        shutil.rmtree(tpl, ignore_errors=True)
    for name, have in (("RM_PHRASES", len(RM_PHRASES)), ("EK_PHRASES", len(EK_PHRASES)),
                       ("LS_REMOTE_ROWS", len(LS_ROWS))):
        if have != EXPECTED_COUNTS[name]:
            results.append(("N-" + name, "entry count", "FAILED", f"{name} has {have} entries, the card says "
                            f"{EXPECTED_COUNTS[name]}"))
    for rid, label, status, detail in results:
        print(f"{rid} {label}: {status} \u2014 {detail}")
    failed = sum(1 for r in results if r[2] != "ok")
    pending = sum(1 for r in results if r[2] == "PENDING")
    print(f"rows: {len(results)}; ok: {len(results) - failed}; failed: {failed}; pending: {pending}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
