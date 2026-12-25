#!/usr/bin/env python3
"""Mutant runner for card O-10 (P160-context-diet): PR servicing on demand.

Each row applies one mutation to a fresh copy C of the working tree and runs
`python3 -I -B C/scripts/lint_plugin.py C`; the lint must exit 1 and print a line that
starts with the row's file (`<file>:`; PS = references/backlog-pr-servicing.md, the core
skill, or README.md) and contains the row's expected message. Row B0 expects a clean lint
(exit 0, `0 problem(s)`); B1 and B2 compare CORE_CEILING_BYTES with the byte size of the
core and with the card's O-10 target (74400).

OD_SECTIONS, PS_REF, PS_BEFORE, PS_BULLET, PS_AFTER, PS_PHRASES, CORE_CEILING_BYTES and
the message prefixes are read from the branch's lint module at run time. The registry
entry is found by heading, never by index. A row whose prerequisite does not exist yet
(PS_REF, PS, the registry entry, the lowered ceiling) is reported PENDING and counts as
failed: that is the expected red state before the implementation. Row P3 is a binding row:
the conflicts bullet is placed in the core's Step 1, and the check on PS must still fail.
Rows N1 and N2 name the planning skill and the parallel reference in PS: checks 21 and 22
must report them there.
C1 pads the core to one byte above the ceiling (the baseline has slack). B0 and C1 are
regression rows (ok on the baseline); B1 is red on the baseline by its 7 bytes of slack.

usage: python3 -I -B mut_pr_servicing_ondemand.py <repo> <scratch dir>
"""
import importlib.util
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

if len(sys.argv) != 3:
    sys.exit("usage: mut_pr_servicing_ondemand.py <repo> <scratch-dir>")
REPO = Path(sys.argv[1]).resolve()
TMP = Path(sys.argv[2]).resolve()
TMP.mkdir(parents=True, exist_ok=True)
PY = shutil.which("python3") or sys.executable

spec = importlib.util.spec_from_file_location("lintmod", REPO / "scripts/lint_plugin.py")
lint = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lint)

CORE = "skills/agentic-backlog/SKILL.md"
README = "README.md"
TARGET_CEILING = 74400
PS = getattr(lint, "PS_REF", None)
PS_DEFAULT = "references/backlog-pr-servicing.md"
PS_STUB = "### Step 1 \u2014 Service open PRs"
STEP_1B = "### Step 1b \u2014 Resume unblocked items"
PS_ROW = "| Step 1 \u2014 Service open PRs |"
OD_PREFIX = getattr(lint, "OD_PREFIX", "on-demand contract: ")
CC_PREFIX = getattr(lint, "CC_PREFIX", "core-ceiling contract: ")
PS_PREFIX = getattr(lint, "PS_PREFIX", "pr-servicing contract: ")
DEP_PREFIX = getattr(lint, "DEP_PREFIX", "backlog-dependencies contract: ")
PAR_PREFIX = getattr(lint, "PAR_PREFIX", "parallel contract: ")
PLAN_NAME = getattr(lint, "DEP_PLAN_NAME", "backlog-plan")
PAR_REF = getattr(lint, "PAR_REF", "references/backlog-parallel.md")
PS_BEFORE = getattr(lint, "PS_BEFORE", "- **Already merged**")
PS_BULLET = getattr(lint, "PS_BULLET", "- **Conflicts with the default branch**")
PS_AFTER = getattr(lint, "PS_AFTER", "- **CI green + `--auto-merge`**")
PS_PHRASES = getattr(lint, "PS_PHRASES", ())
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


def need_ps(c: Path) -> str:
    """PS_REF exists in the lint module, is registered, and the file exists in the copy."""
    if PS is None:
        raise Pending("PS_REF does not exist in the lint module")
    if not any(sec.reference == PS for sec in OD_SECTIONS):
        raise Pending(f"'{PS}' is not the reference of any OD_SECTIONS entry")
    if not (c / PS).is_file():
        raise Pending(f"reference file '{PS}' does not exist")
    return PS


def heading_index(lines, heading: str) -> int:
    i = next((i for i, ln in enumerate(lines) if ln.strip() == heading), None)
    if i is None:
        raise Pending(f"core has no heading line '{heading}'")
    return i


# ---- mutations -------------------------------------------------------------

def take_trigger(c: Path, heading: str):
    sec = need_entry(heading)
    need_ps(c)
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
        need_ps(c)
        lines = read(c, CORE).split("\n")
        lines[heading_index(lines, heading)] = new
        write(c, CORE, "\n".join(lines))
    return fn


def mut_ps_deleted(heading: str):
    def fn(c: Path):
        need_entry(heading)
        (c / need_ps(c)).unlink()
    return fn


def readme_row_index(lines, prefix: str) -> int:
    h = next((i for i, ln in enumerate(lines) if ln.strip() == "### Loop skill layout"), None)
    if h is None:
        raise Pending("README has no '### Loop skill layout' table")
    i = next((i for i in range(h, len(lines)) if lines[i].startswith(prefix)), None)
    if i is None:
        raise Pending(f"README layout table has no '{prefix}' row")
    return i


def mut_readme_row_deleted(heading: str, prefix: str):
    def fn(c: Path):
        need_entry(heading)
        need_ps(c)
        lines = read(c, README).split("\n")
        del lines[readme_row_index(lines, prefix)]
        write(c, README, "\n".join(lines))
    return fn


def mut_readme_third_cell(heading: str, prefix: str):
    def fn(c: Path):
        need_entry(heading)
        need_ps(c)
        lines = read(c, README).split("\n")
        i = readme_row_index(lines, prefix)
        cells = lines[i].split("|")
        cells[3] = " Never "
        lines[i] = "|".join(cells)
        write(c, README, "\n".join(lines))
    return fn


def mut_core_plus_one(c: Path):
    """Pad the core to exactly one byte above the ceiling."""
    if CEILING is None:
        raise Pending("CORE_CEILING_BYTES does not exist in the lint module")
    p = c / CORE
    data = p.read_bytes()
    if len(data) > CEILING:
        raise Pending(f"core is already above the ceiling ({len(data)} > {CEILING})")
    p.write_bytes(data + b"x" * (CEILING + 1 - len(data)))


def bullet_index(lines, prefix: str, rel: str) -> int:
    i = next((i for i, ln in enumerate(lines) if ln.startswith(prefix)), None)
    if i is None:
        raise Pending(f"{rel} has no line starting '{prefix}'")
    return i


def take_bullet(c: Path):
    """Remove the conflicts bullet from PS; (PS path, bullet line, remaining lines)."""
    rel = need_ps(c)
    lines = read(c, rel).split("\n")
    bullet = lines.pop(bullet_index(lines, PS_BULLET, rel))
    return rel, bullet, lines


def mut_bullet_moved(anchor: str, offset: int):
    """Move the conflicts bullet after (offset 1) or before (offset 0) the `anchor` bullet."""
    def fn(c: Path):
        rel, bullet, lines = take_bullet(c)
        i = bullet_index(lines, anchor, rel) + offset
        lines[i:i] = [bullet]
        write(c, rel, "\n".join(lines))
    return fn


def mut_bullet_to_core(c: Path):
    """P3 (binding): delete the bullet from PS and add it to the core's Step 1."""
    rel, bullet, lines = take_bullet(c)
    write(c, rel, "\n".join(lines))
    core = read(c, CORE).split("\n")
    i = heading_index(core, PS_STUB)
    core[i + 1:i + 1] = ["", bullet]
    write(c, CORE, "\n".join(core))


def quality_gate_phrase() -> str:
    phrase = next((p for p in PS_PHRASES if NEW_LINK in p), None)
    if phrase is None:
        raise Pending("no PS_PHRASES entry carries the rewritten Quality gate link")
    return phrase


def mut_link_back(c: Path):
    """P4: on the conflicts bullet of PS, the pinned Quality gate link goes back to the core form."""
    rel = need_ps(c)
    phrase = quality_gate_phrase()
    lines = read(c, rel).split("\n")
    i = bullet_index(lines, PS_BULLET, rel)
    if phrase not in lines[i]:
        raise Pending(f"pinned phrase not on the conflicts bullet of {rel}")
    lines[i] = lines[i].replace(phrase, phrase.replace(NEW_LINK, OLD_LINK), 1)
    write(c, rel, "\n".join(lines))


def mut_ps_names(name: str):
    """Append a plain-text line holding `name` to PS."""
    def fn(c: Path):
        rel = need_ps(c)
        write(c, rel, read(c, rel) + f"\nSee {name}.\n")
    return fn


# ---- rows ------------------------------------------------------------------
# (id, label, mutate_fn or None, (file, expected substring) or callable or None, special)
ROWS = []


def row(rid, label, fn, expected, special=None):
    ROWS.append((rid, label, fn, expected, special))


def ps_file():
    return PS or PS_DEFAULT


def at(rel, msg):
    return (rel + ":", msg)


def at_ps(msg_fn):
    """Expected (PS:, message) built lazily, after the mutation."""
    return lambda: (ps_file() + ":", msg_fn())


def no_trigger():
    return OD_PREFIX + f"stub '{PS_STUB}' has no trigger sentence for '{ps_file()}'"


def out_of_order():
    return PS_PREFIX + f"bullet out of order: must follow '{PS_BEFORE}' and precede '{PS_AFTER}'"


row("B0", "baseline", lambda c: None, ("", "lint_plugin: 0 problem(s)"), "clean")
row("B1", "ceiling equals size", None, None, "ceiling")
row("B2", "ceiling at most 74400", None, None, "ceiling-target")
row("T1", "PS trigger removed", mut_trigger_removed(PS_STUB), at(CORE, no_trigger()))
row("T2", "PS trigger moved below the Step 1b heading", mut_trigger_after(PS_STUB, STEP_1B), at(CORE, no_trigger()))
row("T3", "PS stub heading renamed", mut_heading_renamed(PS_STUB, "### Step 1 \u2014 Service the open PRs"),
    at(CORE, OD_PREFIX + f"no stub heading '{PS_STUB}'"))
row("T4", "PS deleted", mut_ps_deleted(PS_STUB),
    at_ps(lambda: OD_PREFIX + f"reference file '{ps_file()}' does not exist"))
row("T5", "PS README row deleted", mut_readme_row_deleted(PS_STUB, PS_ROW),
    at(README, OD_PREFIX + f"README layout table missing row '{PS_ROW}"))
row("T6", "PS README row third cell changed", mut_readme_third_cell(PS_STUB, PS_ROW),
    at(README, OD_PREFIX + f"README layout table has unexpected row '{PS_ROW}"))
row("C1", "core one byte above ceiling", mut_core_plus_one,
    None if CEILING is None else
    at(CORE, CC_PREFIX + f"{CEILING + 1} bytes, above the ceiling CORE_CEILING_BYTES = {CEILING}"))
row("P1", "conflicts bullet after the auto-merge bullet", mut_bullet_moved(PS_AFTER, 1), at_ps(out_of_order))
row("P2", "conflicts bullet before the Already-merged bullet", mut_bullet_moved(PS_BEFORE, 0),
    at_ps(out_of_order))
row("P3", "conflicts bullet moved from PS to the core's Step 1 (binding)", mut_bullet_to_core,
    at_ps(lambda: PS_PREFIX + f"missing bullet '{PS_BULLET}'"))
row("P4", "pinned Quality gate link changed back", mut_link_back,
    at_ps(lambda: PS_PREFIX + f"missing phrase '{quality_gate_phrase()}'"))
row("N1", "PS names the planning skill", mut_ps_names(PLAN_NAME),
    at_ps(lambda: DEP_PREFIX + f"names '{PLAN_NAME}': the loop never runs it"))
row("N2", "PS names the parallel reference", mut_ps_names(PAR_REF),
    at_ps(lambda: PAR_PREFIX + f"names {PAR_REF} (only the core names it)"))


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
            if CEILING > TARGET_CEILING:
                return rid, label, "PENDING", \
                    f"CORE_CEILING_BYTES={CEILING} is not at most the O-10 target {TARGET_CEILING}"
            return rid, label, "ok", f"CORE_CEILING_BYTES={CEILING} is at most {TARGET_CEILING}"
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
        # B0 runs alone: the lint's own self-tests have timeouts that a loaded machine can exceed.
        results = [run_row((tpl, ROWS[0]))]
        with ThreadPoolExecutor(max_workers=6) as pool:
            results += list(pool.map(run_row, [(tpl, r) for r in ROWS[1:]]))
    finally:
        shutil.rmtree(tpl, ignore_errors=True)
    for rid, label, status, detail in results:
        print(scrub(f"{rid} {label}: {status} \u2014 {detail}"))
    failed = sum(1 for r in results if r[2] != "ok")
    print(f"rows: {len(results)}; ok: {len(results) - failed}; failed: {failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
