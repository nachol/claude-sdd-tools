#!/usr/bin/env python3
"""Mutant runner for card O-08 (P160-context-diet): registry-derived negative pins and marker scan.

Each row applies one mutation to a fresh copy C of the working tree and runs
`python3 -I -B C/scripts/lint_plugin.py C`; the lint must exit 1 and print a line that
starts with the row's file followed by `:` and contains the row's expected message. A row
marked (once) also requires that exactly one such line exists. Row B0 expects a clean
lint (exit 0, `0 problem(s)`); K1 expects exit 0 and `0 problem(s)`; B1 compares
CORE_CEILING_BYTES with the byte size of the core and with 83952.

Constants are read from the branch's lint module by `ast` (the module is never imported,
so no bytecode is written): OD_SECTIONS, RM_REF, QG_REF, IR_REF, GH_REF, EE_REF, BA_NAME,
GO_HANDOFF_RETIRED, CORE_CEILING_BYTES and the message prefixes. A row that uses a reference
constant which is not the `reference` of some OD_SECTIONS entry is reported PENDING and
counts as failed. Row K2 is a binding row: the pr-push marker line moves from EE to RF,
and check 9 (b) must still fail at EE.

usage: python3 -I -B mut_registry_negative_pins.py <repo> <scratch dir>
"""
import ast
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

if len(sys.argv) != 3:
    sys.exit("usage: mut_registry_negative_pins.py <repo> <scratch-dir>")
REPO = Path(sys.argv[1]).resolve()
TMP = Path(sys.argv[2]).resolve()
TMP.mkdir(parents=True, exist_ok=True)
PY = shutil.which("python3") or sys.executable

CORE = "skills/agentic-backlog/SKILL.md"
LINT = "scripts/lint_plugin.py"
BASE_CEILING = 83952
PROBE = "references/backlog-zz-probe.md"


# ---- constants of the lint module, by ast ---------------------------------------

class _Unknown(Exception):
    pass


def _eval(node, env):
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        if node.id in env:
            return env[node.id]
        raise _Unknown(node.id)
    if isinstance(node, (ast.Tuple, ast.List)):
        return tuple(_eval(e, env) for e in node.elts)
    if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "OnDemandSection":
        return {kw.arg: _eval(kw.value, env) for kw in node.keywords}
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return _eval(node.left, env) + _eval(node.right, env)
    raise _Unknown(type(node).__name__)


def load_constants(lint_path: Path):
    tree = ast.parse(lint_path.read_text(encoding="utf-8"))
    env = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name, value = node.targets[0].id, node.value
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value is not None:
            name, value = node.target.id, node.value
        else:
            continue
        try:
            env[name] = _eval(value, env)
        except _Unknown:
            pass
    return env


K = load_constants(REPO / LINT)
SECTIONS = K.get("OD_SECTIONS") or ()
REGISTERED = {s.get("reference") for s in SECTIONS if isinstance(s, dict)}
RF = K.get("RM_REF")
QG = K.get("QG_REF")
IR = K.get("IR_REF")
GS = K.get("GH_REF")
EE = K.get("EE_REF")
BA_NAME = K.get("BA_NAME")
GO_RETIRED = K.get("GO_HANDOFF_RETIRED") or ()
CEILING = K.get("CORE_CEILING_BYTES")
BA_PREFIX = K.get("BA_PREFIX", "backlog-archive contract: ")
GO_PREFIX = K.get("GO_PREFIX", "gate-output contract: ")
EVENT_PREFIX = K.get("EVENT_PREFIX", "event-log contract: ")


class Pending(Exception):
    """The row's prerequisite does not exist yet."""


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


def need_ref(rel):
    """`rel` must be the reference of some OD_SECTIONS entry (else the row is PENDING)."""
    if rel is None:
        raise Pending("reference constant is missing from the lint module")
    if rel not in REGISTERED:
        raise Pending(f"'{rel}' is not a reference of any OD_SECTIONS entry")
    return rel


# ---- mutations --------------------------------------------------------------------

def mut_append(rel, line):
    def fn(c: Path):
        r = need_ref(rel)
        text = read(c, r)
        write(c, r, text + ("" if text.endswith("\n") else "\n") + line + "\n")
    return fn


def mut_append_retired(rel, index):
    def fn(c: Path):
        if len(GO_RETIRED) <= index:
            raise Pending(f"GO_HANDOFF_RETIRED has no entry [{index}]")
        mut_append(rel, GO_RETIRED[index])(c)
    return fn


def mut_append_name(rel):
    def fn(c: Path):
        if not BA_NAME:
            raise Pending("BA_NAME is missing from the lint module")
        mut_append(rel, BA_NAME)(c)
    return fn


def mut_delete(rel):
    def fn(c: Path):
        r = need_ref(rel)
        (c / r).unlink()
    return fn


def mut_move_marker_to_rf(c: Path):
    """K2: the EE line that holds `event: pr-push` moves to RF."""
    need_ref(EE)
    need_ref(RF)
    lines = read(c, EE).split("\n")
    i = next((i for i, ln in enumerate(lines) if "`event: pr-push`" in ln), None)
    if i is None:
        raise Pending(f"no line with `event: pr-push` in {EE}")
    moved = lines.pop(i)
    write(c, EE, "\n".join(lines))
    text = read(c, RF)
    write(c, RF, text + ("" if text.endswith("\n") else "\n") + moved + "\n")


def mut_probe(line):
    """D rows: register one more entry (last element of OD_SECTIONS) and create the probe reference."""
    def fn(c: Path):
        src = read(c, LINT)
        tree = ast.parse(src)
        node = next((n for n in tree.body
                     if isinstance(n, (ast.Assign, ast.AnnAssign))
                     and getattr(n, "target", None) is not None
                     and getattr(n.target, "id", None) == "OD_SECTIONS"
                     or isinstance(n, ast.Assign) and any(getattr(t, "id", None) == "OD_SECTIONS"
                                                          for t in n.targets)), None)
        if node is None:
            raise Pending("lint module has no OD_SECTIONS assignment")
        lines = src.split("\n")
        close = node.end_lineno - 1          # the line of the closing ')' of the tuple
        if lines[close].strip() != ")":
            raise Pending("OD_SECTIONS does not end with a closing ')' line")
        lines.insert(close, '    OnDemandSection(heading="### Zz probe", reference="' + PROBE
                     + '", trigger="x", when="x"),')
        write(c, LINT, "\n".join(lines))
        probe_lines = [BA_NAME or "backlog-archive",
                       GO_RETIRED[1] if len(GO_RETIRED) > 1 else "keep the failing output (trimmed)",
                       "See `event: bogus-type`."]
        write(c, PROBE, "\n".join(probe_lines) + "\n")
    return fn


# ---- rows -------------------------------------------------------------------------
# (id, label, mutate_fn or None, (file or None, expected substring) or callable, once, special)
ROWS = []


def row(rid, label, fn, expected, once=False, special=None):
    ROWS.append((rid, label, fn, expected, once, special))


def ba():
    return BA_PREFIX + f"names '{BA_NAME}' (the loop never runs the archive skill)"


def go(index):
    return GO_PREFIX + f"retired handoff wording '{GO_RETIRED[index]}'" if len(GO_RETIRED) > index else None


def mk(t):
    return EVENT_PREFIX + f"marker 'event: {t}' names an unknown type"


def at(rel, msg):
    """Expected (file prefix, message); None parts mean the prerequisite constant is missing."""
    if rel is None or msg is None or (BA_NAME is None and msg.startswith(BA_PREFIX)):
        return None
    return (rel + ":", msg)


MARK = "See `event: pr-pushed`."
row("B0", "baseline", lambda c: None, ("", "lint_plugin: 0 problem(s)"), special="clean")
row("B1", "ceiling unchanged and equals core size", None, None, special="ceiling")
for rid, rel, once in (("N1", RF, False), ("N2", IR, True), ("N3", GS, False), ("N4", EE, False)):
    row(rid, f"backlog-archive appended to {rel}", mut_append_name(rel), at(rel, ba() if BA_NAME else None), once)
for rid, rel, idx, once in (("R1", RF, 0, False), ("R2", RF, 1, False), ("R3", RF, 2, False),
                            ("R4", IR, 0, True), ("R5", GS, 0, False), ("R6", EE, 0, False)):
    row(rid, f"GO_HANDOFF_RETIRED[{idx}] appended to {rel}", mut_append_retired(rel, idx), at(rel, go(idx)), once)
for rid, rel, once in (("E1", RF, False), ("E2", QG, False), ("E3", IR, True), ("E4", GS, False)):
    row(rid, f"event: pr-pushed marker appended to {rel}", mut_append(rel, MARK), at(rel, mk("pr-pushed")), once)
row("K1", "known marker event: pr-push appended to RF (no false positive)",
    mut_append(RF, "See `event: pr-push`."), ("", "0 problem(s)"), special="clean")
row("K2", "pr-push marker line moved from EE to RF (binding)", mut_move_marker_to_rf,
    at(EE, EVENT_PREFIX + "type 'pr-push' has no 'event: pr-push' marker in '## Emission points'"))
row("D1", "probe reference names backlog-archive", mut_probe(None),
    at(PROBE, ba() if BA_NAME else None))
row("D2", "probe reference holds GO_HANDOFF_RETIRED[1]", mut_probe(None), at(PROBE, go(1)))
row("D3", "probe reference holds event: bogus-type", mut_probe(None), at(PROBE, mk("bogus-type")))
row("M1", "RF deleted (backlog-archive)", mut_delete(RF), at(RF, BA_PREFIX + "file does not exist"))
row("M2", "RF deleted (gate-output)", mut_delete(RF), at(RF, GO_PREFIX + "file does not exist"))
row("M3", "RF deleted (event-log)", mut_delete(RF), at(RF, EVENT_PREFIX + f"{RF} does not exist"))


def lint_run(c: Path):
    proc = subprocess.run([PY, "-I", "-B", str(c / LINT), str(c)], capture_output=True, text=True, timeout=300)
    return proc.returncode, proc.stdout + proc.stderr


def run_row(args):
    tpl, (rid, label, fn, expected, once, special) = args
    c = Path(tempfile.mkdtemp(prefix="mut-c-", dir=TMP))
    try:
        shutil.copytree(tpl, c, dirs_exist_ok=True)
        if special == "ceiling":
            if CEILING is None:
                return rid, label, "PENDING", "CORE_CEILING_BYTES does not exist in the lint module"
            size = len((c / CORE).read_bytes())
            ok = CEILING == size == BASE_CEILING
            return rid, label, ("ok" if ok else "FAILED"), \
                f"CORE_CEILING_BYTES={CEILING}, core={size} bytes, expected {BASE_CEILING}"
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
        hits = [ln for ln in out.split("\n") if ln.startswith(where) and msg in ln]
        good = code == 1 and len(hits) >= 1 and (not once or len(hits) == 1)
        if good:
            detail = f"exit {code}; found expected message at {where.rstrip(':')}" + ("; reported once" if once else "")
        else:
            tail = "; traceback in output" if "Traceback" in out else ""
            detail = (f"exit {code}; {len(hits)} matching line(s); missing: {where} {msg}"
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
    for rid, label, status, detail in results:
        print(scrub(f"{rid} {label}: {status} \u2014 {detail}"))
    failed = sum(1 for r in results if r[2] != "ok")
    print(f"rows: {len(results)}; ok: {len(results) - failed}; failed: {failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
