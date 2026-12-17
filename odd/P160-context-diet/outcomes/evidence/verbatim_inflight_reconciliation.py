#!/usr/bin/env python3
"""Verbatim check for card O-03 (P160-context-diet), AC-5 (a)-(f).

Compares the branch with the baseline commit (`git show 84a044e:<path>`):
  ref-body     Ref lines from `## Tick-start step 3 \u2014 Live owner?` to the end are that heading,
               blank, baseline 341-343, blank, the step-5 heading, blank, baseline 370-384, blank,
               `## Salvage-and-restore`, blank, baseline 398-404 (link substitution J-4); Ref
               ends with one newline after baseline 404
  ref-head     Ref lines before that are the title, blank, bridge paragraph and blank
  core-diff    core = baseline with exactly three replacements: 341-343 -> blank + Trigger TS,
               370-384 -> Pointer, 398-404 -> Trigger SR
  lint-diff    by ast: same module docstring, same top-level functions and classes and other
               statements; top-level assignments equal except IR_REF (new), OD_SECTIONS (first
               two entries equal, exactly two more) and CORE_CEILING_BYTES (lower)
  negatives    Ref has neither BA_NAME nor any GO_HANDOFF_RETIRED entry (read from the branch lint)
  evals-scope  `git diff --name-only 84a044e -- evals/` (plus untracked files) lists only files
               under evals/backlog-tick-start-inflight/

usage: python3 -I -B verbatim_inflight_reconciliation.py <repo> <scratch dir>
"""
import ast
import importlib.util
import subprocess
import sys
import tempfile
from pathlib import Path

if len(sys.argv) != 3:
    sys.exit("usage: verbatim_inflight_reconciliation.py <repo> <scratch-dir>")
REPO = Path(sys.argv[1]).resolve()
TMP = Path(sys.argv[2]).resolve()
TMP.mkdir(parents=True, exist_ok=True)

BASE = "84a044e"
CORE = "skills/agentic-backlog/SKILL.md"
REF = "references/backlog-inflight-reconciliation.md"
LINT = "scripts/lint_plugin.py"
CASE_DIR = "evals/backlog-tick-start-inflight/"
OLD_LINK, NEW_LINK = "](#", "](../skills/agentic-backlog/SKILL.md#"
SELF_LINK = "](#salvage-and-restore)"
IR_REF_VALUE = "references/backlog-inflight-reconciliation.md"

# Section 5.1 of the card: the only new text.
TITLE = "# Tick start \u2014 in-flight reconciliation"
BRIDGE = ("This file is part of the agentic-backlog skill (`skills/agentic-backlog/SKILL.md`) and holds the "
          "in-flight parts of its [Tick start \u2014 reconciliation and preconditions]"
          "(../skills/agentic-backlog/SKILL.md#tick-start--reconciliation-and-preconditions) section: the "
          "live-owner rules of tick-start step 3, the sub-steps of tick-start step 5 (item n of that list is "
          "step 5.n), and [Salvage-and-restore](#salvage-and-restore). As in that section, \"step\" means a "
          "tick-start step, and \"Step 1b\" or \"Step 2\" means a [Tick algorithm]"
          "(../skills/agentic-backlog/SKILL.md#tick-algorithm--one-unit-of-work-first-applicable) step. The "
          "stop when the owner is alive, and everything else of tick start, stays in that section. The loop "
          "reads this file when a trigger sentence of that section applies.")
H3 = "## Tick-start step 3 \u2014 Live owner?"
H5 = "## Tick-start step 5 \u2014 Reconcile a dead `inflight` entry"
HSR = "## Salvage-and-restore"
TRIGGER_TS = ("   When `state.json` has an `inflight` entry, read "
              "`${CLAUDE_PLUGIN_ROOT}/references/backlog-inflight-reconciliation.md` before deciding, and read "
              "it also before [Step 1b](#step-1b--resume-unblocked-items) relaunches a `failed_stage` and "
              "before an `infra` retry of a `push-pr` or `ci` stage under [Infra failures](#infra-failures), "
              "because it holds the three live-owner rules of this step (this session, same host, different "
              "host), the sub-steps 5.1\u20135.6 of step 5 (branch, dirty tree, already complete, relaunch with "
              "the idempotency checks of `push-pr` and `ci`, third death, this is the tick's unit) and the "
              "steps of [Salvage-and-restore](#salvage-and-restore).")
POINTER = ("   Its sub-steps 5.1\u20135.6 are in "
           "`${CLAUDE_PLUGIN_ROOT}/references/backlog-inflight-reconciliation.md`: read it now if this tick "
           "has not read it yet, then follow them in order.")
TRIGGER_SR = ("Before running salvage-and-restore (for the dead stage of tick-start step 5.2, or before an "
              "`infra` retry or block of a stage that writes files under [Infra failures](#infra-failures)), "
              "read `${CLAUDE_PLUGIN_ROOT}/references/backlog-inflight-reconciliation.md`, because it holds "
              "where salvage applies (only the unit's own branch, with an `inflight` entry naming it) and its "
              "five steps: clear a stale `.git/index.lock`, create `.agentic-backlog/salvage`, save the patch, "
              "restore the branch only when the patch is complete (otherwise stop and touch nothing), and "
              "record the patch path in the report.")


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True, check=True,
                          encoding="utf-8").stdout


def git_show(path: str) -> str:
    return git("show", f"{BASE}:{path}")


def read(rel: str):
    try:
        return (REPO / rel).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def substitute(line: str) -> str:
    """J-4: every `](#` becomes `](../skills/agentic-backlog/SKILL.md#`, except the in-file salvage link."""
    return line.replace(OLD_LINK, NEW_LINK).replace(NEW_LINK + "salvage-and-restore)", SELF_LINK)


base_core = git_show(CORE).split("\n")            # baseline line n is base_core[n - 1]
assert base_core[340].startswith("   - **This session:**") and base_core[342].startswith("   - **Different host:**"), \
    "baseline layout changed (341-343)"
assert base_core[369].startswith("   1. **Branch.**") and base_core[383].startswith("   6. **This is the tick's unit.**"), \
    "baseline layout changed (370-384)"
assert base_core[397].startswith("Used for the dead stage in step 5.2") and base_core[403].startswith("5. Record the patch path"), \
    "baseline layout changed (398-404)"
core_text, ref_text = read(CORE), read(REF)
core = core_text.split("\n") if core_text is not None else []
ref = ref_text.split("\n") if ref_text is not None else None


def first_difference(have, want):
    for i, (a, b) in enumerate(zip(have, want)):
        if a != b:
            return f"first difference at line {i + 1}: have {a[:70]!r}, want {b[:70]!r}"
    return f"{len(have)} lines, expected {len(want)}"


def ref_start():
    return next((i for i, ln in enumerate(ref) if ln == H3), None)


def check_ref_body():
    if ref is None:
        return False, f"Ref '{REF}' does not exist"
    start = ref_start()
    if start is None:
        return False, f"Ref has no line '{H3}'"
    sub = lambda a, b: [substitute(ln) for ln in base_core[a - 1:b]]  # noqa: E731
    want = ([H3, ""] + sub(341, 343) + ["", H5, ""] + sub(370, 384) + ["", HSR, ""] + sub(398, 404) + [""])
    have = ref[start:]
    if have == want:
        return True, f"Ref body equals baseline 341-343, 370-384 and 398-404 ({len(want) - 1} lines)"
    return False, first_difference(have, want)


def check_ref_head():
    if ref is None:
        return False, f"Ref '{REF}' does not exist"
    start = ref_start()
    if start is None:
        return False, f"Ref has no line '{H3}'"
    want = [TITLE, "", BRIDGE, ""]
    if ref[:start] == want:
        return True, "Ref head is the title, the bridge paragraph and their blank lines"
    return False, first_difference(ref[:start], want)


def check_core_diff():
    if core_text is None:
        return False, f"core '{CORE}' is unreadable"
    expected = (base_core[:340] + ["", TRIGGER_TS] + base_core[343:369] + [POINTER]
                + base_core[384:397] + [TRIGGER_SR] + base_core[404:])
    if core == expected:
        return True, f"core equals the baseline with the three replacements ({len(core)} lines)"
    return False, first_difference(core, expected)


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def split_module(source: str):
    """(docstring, {name: dump} of defs/classes, {name: node} of assignments, [dump] of other statements)."""
    tree = ast.parse(source)
    doc = ast.get_docstring(tree, clean=False)
    defs, assigns, others = {}, {}, []
    body = list(tree.body)
    if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant) \
            and isinstance(body[0].value.value, str):
        body = body[1:]
    for node in body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            defs[node.name] = ast.dump(node)
        elif isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            assigns[node.targets[0].id] = node.value
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value is not None:
            assigns[node.target.id] = node.value
        else:
            others.append(ast.dump(node))
    return doc, defs, assigns, others


def check_lint_diff():
    new_src = read(LINT)
    if new_src is None:
        return False, f"'{LINT}' is unreadable"
    od, odefs, oas, oth = split_module(git_show(LINT))
    nd, ndefs, nas, nth = split_module(new_src)
    bad = []
    if od != nd:
        bad.append("module docstring differs")
    if odefs != ndefs:
        names = sorted(set(odefs) ^ set(ndefs)) or sorted(k for k in odefs if odefs[k] != ndefs.get(k))
        bad.append(f"top-level functions or classes differ: {names}")
    if oth != nth:
        bad.append("other top-level statements differ")
    special = {"IR_REF", "OD_SECTIONS", "CORE_CEILING_BYTES"}
    for name in sorted(set(oas) | set(nas)):
        if name in special:
            continue
        if name not in nas:
            bad.append(f"assignment {name} dropped")
        elif name not in oas:
            bad.append(f"assignment {name} is new")
        elif ast.dump(oas[name]) != ast.dump(nas[name]):
            bad.append(f"assignment {name} changed")
    ir = nas.get("IR_REF")
    if "IR_REF" in oas:
        bad.append("IR_REF existed at the baseline")
    if ir is None:
        bad.append("no IR_REF")
    elif not (isinstance(ir, ast.Constant) and ir.value == IR_REF_VALUE):
        bad.append(f"IR_REF is not the string {IR_REF_VALUE!r}")
    old_od, new_od = oas.get("OD_SECTIONS"), nas.get("OD_SECTIONS")
    if old_od is None or new_od is None:
        bad.append("OD_SECTIONS missing")
    elif not (isinstance(old_od, (ast.Tuple, ast.List)) and isinstance(new_od, (ast.Tuple, ast.List))):
        bad.append("OD_SECTIONS is not a literal tuple")
    else:
        old_e, new_e = [ast.dump(e) for e in old_od.elts], [ast.dump(e) for e in new_od.elts]
        if len(new_e) != len(old_e) + 2:
            bad.append(f"OD_SECTIONS has {len(new_e)} entries, expected {len(old_e) + 2}")
        elif new_e[:2] != old_e[:2] or new_e[:len(old_e)] != old_e:
            bad.append("OD_SECTIONS: the baseline entries changed")
    oc, nc = oas.get("CORE_CEILING_BYTES"), nas.get("CORE_CEILING_BYTES")
    if not (isinstance(oc, ast.Constant) and isinstance(nc, ast.Constant)):
        bad.append("CORE_CEILING_BYTES is not an int constant")
    elif not nc.value < oc.value:
        bad.append(f"CORE_CEILING_BYTES {nc.value} is not lower than the baseline {oc.value}")
    return (not bad), ("; ".join(bad) or "lint module equals the baseline except IR_REF, two OD_SECTIONS "
                                          "entries and a lower CORE_CEILING_BYTES")


def check_negatives():
    if ref_text is None:
        return False, f"Ref '{REF}' does not exist"
    with tempfile.TemporaryDirectory(prefix="verbatim-", dir=TMP) as d:
        copy = Path(d) / "lint_branch.py"
        copy.write_text(read(LINT) or "", encoding="utf-8")
        lint = load(copy, "lint_branch")
    bad = [f"Ref contains BA_NAME {lint.BA_NAME!r}"] if lint.BA_NAME in ref_text else []
    bad += [f"Ref contains retired handoff wording {r!r}" for r in lint.GO_HANDOFF_RETIRED if r in ref_text]
    return (not bad), ("; ".join(bad) or "Ref has no BA_NAME and no GO_HANDOFF_RETIRED entry")


def check_evals_scope():
    changed = set(git("diff", "--name-only", BASE, "--", "evals/").split("\n"))
    changed |= set(git("ls-files", "--others", "--exclude-standard", "--", "evals/").split("\n"))
    changed = {f for f in changed if f and not f.startswith("evals/results/")}
    outside = sorted(f for f in changed if not f.startswith(CASE_DIR))
    if outside:
        return False, f"files outside {CASE_DIR}: {outside}"
    return True, f"{len(changed)} changed file(s), all under {CASE_DIR}"


def scrub(text: str) -> str:
    return text.replace(str(REPO), "<repo>").replace(str(TMP), "<scratch>")


def main() -> int:
    ok = True
    for name, fn in (("ref-body", check_ref_body), ("ref-head", check_ref_head), ("core-diff", check_core_diff),
                     ("lint-diff", check_lint_diff), ("negatives", check_negatives),
                     ("evals-scope", check_evals_scope)):
        try:
            good, detail = fn()
        except Exception as error:
            good, detail = False, f"{type(error).__name__}: {error}"
        ok = ok and good
        print(scrub(f"{name}: {'ok' if good else 'FAILED'} \u2014 {detail}"))
    print("verbatim: ok" if ok else "verbatim: FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
