#!/usr/bin/env python3
"""Verbatim check for card O-10 (P160-context-diet), AC-5.

Compares the branch with the baseline commit (`git show e7c70d2:<path>`):
  ps-ref       PS (references/backlog-pr-servicing.md) is the title, blank, bridge paragraph, blank,
               `## Step 1 \u2014 Service open PRs`, blank, baseline 355-364 (only the five link targets
               changed), one final newline
  core-diff    core = baseline with exactly one replacement: 355-364 -> the trigger line
  lint-diff    by ast, the lint module differs from the baseline only as card section 5 lists
  evals-scope  under evals/, only the five covers.txt files of J-5 differ, each by the one added line

usage: python3 -I -B verbatim_pr_servicing.py <repo> <scratch dir>
"""
import ast
import subprocess
import sys
from pathlib import Path

if len(sys.argv) != 3:
    sys.exit("usage: verbatim_pr_servicing.py <repo> <scratch-dir>")
REPO = Path(sys.argv[1]).resolve()
TMP = Path(sys.argv[2]).resolve()
TMP.mkdir(parents=True, exist_ok=True)

BASE = "e7c70d2"
CORE = "skills/agentic-backlog/SKILL.md"
PS = "references/backlog-pr-servicing.md"
LINT = "scripts/lint_plugin.py"
OLD_LINK, NEW_LINK = "](#", "](../skills/agentic-backlog/SKILL.md#"

# Section 5 of the card: the only new text.
PS_TITLE = "# PR servicing"
PS_BRIDGE = ("This file is part of the agentic-backlog skill (`skills/agentic-backlog/SKILL.md`) and holds the bullets "
             "of its [Step 1](../skills/agentic-backlog/SKILL.md#step-1--service-open-prs). Other step names are "
             "[Tick algorithm](../skills/agentic-backlog/SKILL.md#tick-algorithm--one-unit-of-work-first-applicable) "
             "steps of that skill, and \"gate step\" names a step of its "
             "[Quality gate](../skills/agentic-backlog/SKILL.md#quality-gate). The loop reads this file when the "
             "trigger sentence of Step 1 applies.")
PS_HEADING = "## Step 1 \u2014 Service open PRs"
STUB = "### Step 1 \u2014 Service open PRs"
TRIGGER = ("Before you decide anything about an `in-review` item (when a relaunched stage belongs to a re-gate of "
           "this step, also when a `/goal` turn, the merge queue or the GitLab rules apply a bullet of this step), and before [Reconstruction](#file-source) advances a merged "
           "item, read `${CLAUDE_PLUGIN_ROOT}/references/backlog-pr-servicing.md`, because it holds the bullets of "
           "this step in order (already merged, conflicts with the default branch, CI green with and without "
           "`--auto-merge`, CI red, CI pending), which of them are the tick's unit, and how an item advances after "
           "its PR merged.")
WHEN = ("Before deciding anything about an `in-review` item (a `/goal` turn included); before Reconstruction "
        "advances a merged item")
COVERS = tuple(f"evals/{case}/covers.txt" for case in (
    "backlog-services-conflicted-pr", "backlog-automerge-guard", "backlog-merge-queue",
    "backlog-merge-queue-gitlab", "backlog-dependencies"))
NEW_ASSIGNS = {"PS_REF"}
CHANGED_ASSIGNS = {"PS_SKILL", "PS_SECTION", "PS_PHRASES", "OD_SECTIONS", "CORE_CEILING_BYTES"}
CHECKER = "check_pr_servicing_contract"
# The only code added to these two checks: (function, baseline anchor line, block inserted before it).
SCANS = (
    ("check_backlog_dependencies_contract", "    for message in _selftest_dependencies():\n",
     "    for rel in OD_SCAN_FILES[1:]:\n"
     "        if DEP_PLAN_NAME in read(rel):\n"
     "            report(root / rel, 1, DEP_PREFIX + f\"names '{DEP_PLAN_NAME}': the loop never runs it\", root)\n"),
    ("check_parallel_contract", "    for message in _selftest_parallel():\n",
     "    for rel in OD_SCAN_FILES[1:]:\n"
     "        if PAR_REF in _cg_read(root, rel):\n"
     "            report(root / rel, 1, PAR_PREFIX + f\"names {PAR_REF} (only the core names it)\", root)\n"),
)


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
    """Every `](#` becomes `](../skills/agentic-backlog/SKILL.md#`."""
    return line.replace(OLD_LINK, NEW_LINK)


base_core = git_show(CORE).split("\n")            # baseline line n is base_core[n - 1]
assert base_core[350] == STUB and base_core[354].startswith("- **Already merged**") \
    and base_core[363].startswith("- **CI pending**") and base_core[364] == "" \
    and base_core[365].startswith("If this step consumed the unit"), "baseline layout changed (351-366)"
MOVED = base_core[354:364]
core_text, ps_text = read(CORE), read(PS)
core = core_text.split("\n") if core_text is not None else []


def first_difference(have, want):
    for i, (a, b) in enumerate(zip(have, want)):
        if a != b:
            return f"first difference at line {i + 1}: have {a[:70]!r}, want {b[:70]!r}"
    return f"{len(have)} lines, expected {len(want)}"


def check_ps_ref():
    if ps_text is None:
        return False, f"'{PS}' does not exist"
    links = sum(ln.count(OLD_LINK) for ln in MOVED)
    if links != 5:
        return False, f"baseline 355-364 has {links} in-file links, the card says 5"
    want = [PS_TITLE, "", PS_BRIDGE, "", PS_HEADING, ""] + [substitute(ln) for ln in MOVED] + [""]
    have = ps_text.split("\n")
    if have == want:
        return True, f"{PS} equals the head and baseline 355-364 with 5 link targets changed ({len(want) - 1} lines)"
    return False, first_difference(have, want)


def check_core_diff():
    if core_text is None:
        return False, f"core '{CORE}' is unreadable"
    want = base_core[:354] + [TRIGGER] + base_core[364:]
    if core == want:
        return True, f"core equals the baseline with 355-364 replaced by the trigger ({len(core)} lines)"
    return False, first_difference(core, want)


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


def literal(node):
    """A string/int/tuple literal of `node`, with `+` of string constants allowed; None when not a literal."""
    try:
        return ast.literal_eval(node)
    except (ValueError, SyntaxError):
        pass
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        a, b = literal(node.left), literal(node.right)
        if isinstance(a, str) and isinstance(b, str):
            return a + b
    return None


def code_dump(source: str, name: str):
    """ast dump of the function `name` without its docstring; None when absent."""
    for node in ast.parse(source).body:
        if isinstance(node, ast.FunctionDef) and node.name == name:
            if ast.get_docstring(node) is not None:
                node.body = node.body[1:]
            return ast.dump(node)
    return None


def check_phrases(old_node, new_node, bad):
    old, new = literal(old_node), literal(new_node)
    if not (isinstance(old, tuple) and isinstance(new, tuple) and len(old) == 14):
        bad.append("PS_PHRASES is not a literal tuple with a 14-entry baseline")
        return
    want = tuple(substitute(p) if "](#quality-gate)" in p else p for p in old)
    if new != want:
        bad.append("PS_PHRASES is not the baseline with only the Quality gate link target changed")


def check_registry(old_od, new_od, bad):
    if not (isinstance(old_od, (ast.Tuple, ast.List)) and isinstance(new_od, (ast.Tuple, ast.List))):
        bad.append("OD_SECTIONS is not a literal tuple")
        return
    old_e, new_e = [ast.dump(e) for e in old_od.elts], [ast.dump(e) for e in new_od.elts]
    if len(new_e) != len(old_e) + 1:
        bad.append(f"OD_SECTIONS has {len(new_e)} entries, expected {len(old_e) + 1}")
        return
    if new_e[:len(old_e)] != old_e:
        bad.append("OD_SECTIONS: the baseline entries changed or are not first")
    kw = {x.arg: x.value for x in getattr(new_od.elts[-1], "keywords", [])}
    if literal(kw.get("heading")) != STUB:
        bad.append("OD_SECTIONS new entry: wrong or missing heading")
    if not (isinstance(kw.get("reference"), ast.Name) and kw["reference"].id == "PS_REF"):
        bad.append("OD_SECTIONS new entry: reference is not PS_REF")
    if literal(kw.get("trigger")) != TRIGGER:
        bad.append("OD_SECTIONS new entry: trigger is not the card text")
    if literal(kw.get("when")) != WHEN:
        bad.append("OD_SECTIONS new entry: when is not the card text")


def check_lint_diff():
    new_src = read(LINT)
    if new_src is None:
        return False, f"'{LINT}' is unreadable"
    old_src = git_show(LINT)
    od, odefs, oas, oth = split_module(old_src)
    nd, ndefs, nas, nth = split_module(new_src)
    bad = []
    if od != nd:
        bad.append("module docstring changed (not listed in section 5)")
    changed = {k for k in set(odefs) | set(ndefs) if odefs.get(k) != ndefs.get(k)}
    allowed = {CHECKER} | {name for name, _, _ in SCANS}
    if changed - allowed:
        bad.append(f"changed top-level functions or classes: {sorted(changed - allowed)}")
    for name, anchor, block in SCANS:
        if old_src.count(anchor) != 1 or code_dump(old_src.replace(anchor, block + anchor), name) \
                != code_dump(new_src, name):
            bad.append(f"{name}: differs from the baseline by more (or less) than its registry scan")
    if code_dump(old_src, CHECKER) != code_dump(new_src, CHECKER):
        bad.append(f"{CHECKER}: logic changed (only its docstring and comments may)")
    if oth != nth:
        bad.append("other top-level statements differ")
    new_names = {k for k in nas if k not in oas}
    if new_names != NEW_ASSIGNS:
        bad.append(f"new assignments are {sorted(new_names)}, expected {sorted(NEW_ASSIGNS)}")
    dropped = sorted(k for k in oas if k not in nas)
    if dropped:
        bad.append(f"removed assignments are {dropped}, expected none")
    changed_as = {k for k in oas if k in nas and ast.dump(oas[k]) != ast.dump(nas[k])}
    if changed_as != CHANGED_ASSIGNS:
        bad.append(f"changed assignments are {sorted(changed_as)}, expected {sorted(CHANGED_ASSIGNS)}")
    if "PS_REF" in nas and literal(nas["PS_REF"]) != PS:
        bad.append("PS_REF is not the card value")
    node = nas.get("PS_SKILL")
    if not (isinstance(node, ast.Name) and node.id == "PS_REF"):
        bad.append("PS_SKILL is not PS_REF")
    if literal(nas.get("PS_SECTION")) != PS_HEADING:
        bad.append("PS_SECTION is not the card value")
    check_phrases(oas.get("PS_PHRASES"), nas.get("PS_PHRASES"), bad)
    check_registry(oas.get("OD_SECTIONS"), nas.get("OD_SECTIONS"), bad)
    oc, nc = oas.get("CORE_CEILING_BYTES"), nas.get("CORE_CEILING_BYTES")
    if not (isinstance(oc, ast.Constant) and isinstance(nc, ast.Constant)):
        bad.append("CORE_CEILING_BYTES is not an int constant")
    elif not nc.value < oc.value:
        bad.append(f"CORE_CEILING_BYTES {nc.value} is not lower than the baseline {oc.value}")
    return (not bad), ("; ".join(bad) or "lint module equals the baseline except the section 5 changes")


def check_evals_scope():
    changed = set(git("diff", "--name-only", BASE, "--", "evals/").split("\n"))
    changed |= set(git("ls-files", "--others", "--exclude-standard", "--", "evals/").split("\n"))
    changed = {f for f in changed if f and not f.startswith("evals/results/")}
    bad = []
    if changed - set(COVERS):
        bad.append(f"other files under evals/ changed or untracked: {sorted(changed - set(COVERS))}")
    for rel in COVERS:
        have = read(rel)
        if have is None or have.splitlines() != git_show(rel).splitlines() + [PS]:
            bad.append(f"{rel} is not the baseline plus the line '{PS}'")
    return (not bad), ("; ".join(bad) or "only the five covers.txt files differ, each by the one added line")


def scrub(text: str) -> str:
    return text.replace(str(REPO), "<repo>").replace(str(TMP), "<scratch>")


def main() -> int:
    ok = True
    for name, fn in (("ps-ref", check_ps_ref), ("core-diff", check_core_diff), ("lint-diff", check_lint_diff),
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
