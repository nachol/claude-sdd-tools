#!/usr/bin/env python3
"""Verbatim check for card O-09 (P160-context-diet), AC-5 (a)-(e).

Compares the branch with the baseline commit (`git show e8d3a19:<path>`):
  fh-ref       FH (references/backlog-failure-handling.md) is the title, blank, bridge paragraph, blank,
               baseline 471-494, blank, `## Infra failures`, blank, baseline 498-527, blank,
               `## CI failures`, blank, baseline 531-536; link substitution J-4; one final newline
  core-diff    core = baseline with exactly three replacements: 471-494 -> Trigger FH,
               498-527 -> Trigger IF, 531-536 -> Trigger CF
  lint-diff    by ast, the lint module differs from the baseline only as card section 5.2 lists
  new-text     no trigger and not the bridge paragraph carries Anchor 5 (either form), Anchor 10,
               BA_NAME, a GO_HANDOFF_RETIRED entry or an EVENT_MARKER match
  evals-scope  `git diff --name-only e8d3a19 -- evals/` and the untracked files under evals/ are empty

usage: python3 -I -B verbatim_failure_handling.py <repo> <scratch dir>
"""
import ast
import importlib.util
import subprocess
import sys
import tempfile
from pathlib import Path

if len(sys.argv) != 3:
    sys.exit("usage: verbatim_failure_handling.py <repo> <scratch-dir>")
REPO = Path(sys.argv[1]).resolve()
TMP = Path(sys.argv[2]).resolve()
TMP.mkdir(parents=True, exist_ok=True)

BASE = "e8d3a19"
CORE = "skills/agentic-backlog/SKILL.md"
FH = "references/backlog-failure-handling.md"
LINT = "scripts/lint_plugin.py"
OLD_LINK, NEW_LINK = "](#", "](../skills/agentic-backlog/SKILL.md#"
KEEP_LINK = "](#infra-failures)"

# Sections 5.1 and 5.2 of the card: the only new text.
FH_TITLE = "# Failure handling"
FH_BRIDGE = ("This file is part of the agentic-backlog skill (`skills/agentic-backlog/SKILL.md`) and holds the bodies "
             "of its [Failure handling](../skills/agentic-backlog/SKILL.md#failure-handling) section and of its "
             "Infra failures and CI failures subsections. Step names (Step 1, Step 1b) are [Tick algorithm]"
             "(../skills/agentic-backlog/SKILL.md#tick-algorithm--one-unit-of-work-first-applicable) steps of that "
             "skill, and \"gate step\" names a step of its "
             "[Quality gate](../skills/agentic-backlog/SKILL.md#quality-gate). The loop reads this file when a "
             "trigger sentence of those sections applies.")
IF_HEADING, CF_HEADING = "## Infra failures", "## CI failures"
TRIGGER_FH = ("When a unit fails (a delivery `BLOCKED` or `PARTIAL`, a failed gate step 1\u20133, a red PR CI, or a "
              "remote operation that fails past its REST fallback), and before a `fix-pass` stage runs or is "
              "relaunched (Step 1b's `code-test` fix pass included), read "
              "`${CLAUDE_PLUGIN_ROOT}/references/backlog-failure-handling.md`, because it holds how a failure is "
              "classified, the one fix-pass retry and what each fix agent is given, the block after a second "
              "failure, and the circuit breaker.")
TRIGGER_IF = ("Before the infra cleanup (also at tick-start step 4), and before classifying a failure as `infra` or "
              "retrying or blocking a stage as `infra`, read "
              "`${CLAUDE_PLUGIN_ROOT}/references/backlog-failure-handling.md`, because it holds the environment "
              "causes that make a failure `infra`, the cleanup steps, the `infra_attempts` cap, how each stage is "
              "retried and the `infra` block.")
TRIGGER_CF = ("When a PR's CI is red, and before rerunning failed CI jobs (Step 1b's `failed_stage: ci` or a "
              "relaunched `ci` stage included), read `${CLAUDE_PLUGIN_ROOT}/references/backlog-failure-handling.md`, "
              "because it holds how failed jobs are read and classified, the rerun and its cap, the \"CI rerun not "
              "permitted\" block, and the ban on empty commits.")
WHEN_FH = ("When a unit fails (a delivery `BLOCKED` or `PARTIAL`, a failed gate step, a red PR CI, a remote "
           "operation past its REST fallback); before a `fix-pass` stage runs or is relaunched")
WHEN_IF = ("Before the infra cleanup (also at tick-start step 4); before classifying, retrying or blocking a "
           "failure as `infra`")
WHEN_CF = "When a PR's CI is red; before rerunning failed CI jobs"
ANCHOR5 = "the fix-pass handoff of [Quality gate](../skills/agentic-backlog/SKILL.md#quality-gate) step 2"
ANCHOR5_BASE = "the fix-pass handoff of [Quality gate](#quality-gate) step 2"
ANCHOR10 = "a pre-flight run that ended on an API error"
DOC_13 = ["  13. Cheap-gate contract: commands.preflight and commands.reuse_suite are documented in the skill,",
          "      the template and README; the skill's gate reference carries both check blocks verbatim, the",
          "      seven fixed report lines and the rule anchors (one anchor stays in the skill, one is in its",
          "      failure-handling reference); both blocks are executed in temporary directories (the reuse",
          "      block on temporary git repositories)."]
CHANGED_FUNCTIONS = {"check_gate_output_contract", "check_cheap_gate_contract"}
NEW_ASSIGNS = {"FH_REF", "GO_FAILURE", "GO_HANDOFF_IN_FAILURE", "CG_FAILURE", "CG_ANCHORS_IN_FAILURE"}
REMOVED_ASSIGNS = {"GO_HANDOFF_IN_CORE"}
CHANGED_ASSIGNS = {"GO_HANDOFF_ANCHORS", "CG_ANCHORS_IN_CORE", "OD_SECTIONS", "CORE_CEILING_BYTES"}
ENTRIES = (("## Failure handling", TRIGGER_FH, WHEN_FH),
           ("### Infra failures", TRIGGER_IF, WHEN_IF),
           ("### CI failures", TRIGGER_CF, WHEN_CF))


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
    """J-4: every `](#` becomes `](../skills/agentic-backlog/SKILL.md#`, except `](#infra-failures)`."""
    return line.replace(OLD_LINK, NEW_LINK).replace(NEW_LINK + "infra-failures)", KEEP_LINK)


base_core = git_show(CORE).split("\n")            # baseline line n is base_core[n - 1]
assert base_core[470].startswith("A unit fails when") and base_core[493].startswith("**Circuit breaker:**"), \
    "baseline layout changed (471-494)"
assert base_core[497].startswith("A failure is `infra` only when") and base_core[526].startswith("   - A human fixes"), \
    "baseline layout changed (498-527)"
assert base_core[530].startswith("When a PR's CI is red") and base_core[535].startswith("- **Never push an empty"), \
    "baseline layout changed (531-536)"
assert [base_core[i] for i in (469, 494, 495, 496, 527, 528, 529, 536)] == [
    "", "", "### Infra failures", "", "", "### CI failures", "", ""], \
    "baseline layout changed (blank lines and headings around the three sections)"
core_text, fh_text = read(CORE), read(FH)
core = core_text.split("\n") if core_text is not None else []


def first_difference(have, want):
    for i, (a, b) in enumerate(zip(have, want)):
        if a != b:
            return f"first difference at line {i + 1}: have {a[:70]!r}, want {b[:70]!r}"
    return f"{len(have)} lines, expected {len(want)}"


def moved(first, last):
    return [substitute(ln) for ln in base_core[first - 1:last]]


def check_fh_ref():
    if fh_text is None:
        return False, f"'{FH}' does not exist"
    want = ([FH_TITLE, "", FH_BRIDGE, ""] + moved(471, 494) + ["", IF_HEADING, ""] + moved(498, 527)
            + ["", CF_HEADING, ""] + moved(531, 536) + [""])
    have = fh_text.split("\n")
    if have == want:
        return True, f"{FH} equals the head and baseline 471-494, 498-527, 531-536 ({len(want) - 1} lines)"
    return False, first_difference(have, want)


def check_core_diff():
    if core_text is None:
        return False, f"core '{CORE}' is unreadable"
    want = (base_core[:470] + [TRIGGER_FH] + base_core[494:497] + [TRIGGER_IF] + base_core[527:530]
            + [TRIGGER_CF] + base_core[536:])
    if core == want:
        return True, f"core equals the baseline with the three replacements ({len(core)} lines)"
    return False, first_difference(core, want)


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


def is_frozenset(node, values):
    want = ast.dump(ast.parse(f"frozenset({set(values)!r})", mode="eval").body)
    return node is not None and ast.dump(node) == want


def check_docstring(old_doc, new_doc):
    lines = (old_doc or "").split("\n")
    i = next((i for i, ln in enumerate(lines) if ln.startswith("  13. ")), None)
    j = next((j for j in range(i + 1, len(lines)) if lines[j].startswith("  14. ")), None) if i is not None else None
    if i is None or j is None:
        return "baseline docstring layout changed (entries 13 and 14 not found)"
    want = "\n".join(lines[:i] + DOC_13 + lines[j:])
    return None if want == new_doc else "module docstring is not the baseline with entry 13 replaced"


def check_anchors(old_node, new_node, bad):
    if not (isinstance(old_node, ast.Tuple) and isinstance(new_node, ast.Tuple)
            and len(old_node.elts) == 6 and len(new_node.elts) == 6):
        bad.append("GO_HANDOFF_ANCHORS is not a literal tuple of 6 entries")
        return
    if [ast.dump(e) for e in new_node.elts[:5]] != [ast.dump(e) for e in old_node.elts[:5]]:
        bad.append("GO_HANDOFF_ANCHORS entries 0-4 changed")
    if literal(new_node.elts[5]) != ANCHOR5:
        bad.append("GO_HANDOFF_ANCHORS entry 5 is not Anchor 5")


def check_registry(old_od, new_od, bad):
    if old_od is None or new_od is None:
        bad.append("OD_SECTIONS missing")
        return
    if not (isinstance(old_od, (ast.Tuple, ast.List)) and isinstance(new_od, (ast.Tuple, ast.List))):
        bad.append("OD_SECTIONS is not a literal tuple")
        return
    old_e, new_e = [ast.dump(e) for e in old_od.elts], [ast.dump(e) for e in new_od.elts]
    if len(new_e) != len(old_e) + 3:
        bad.append(f"OD_SECTIONS has {len(new_e)} entries, expected {len(old_e) + 3}")
        return
    if new_e[:len(old_e)] != old_e:
        bad.append("OD_SECTIONS: the baseline entries changed or are not first")
    for k, (heading, trigger, when) in enumerate(ENTRIES):
        entry = new_od.elts[len(old_e) + k]
        kw = {x.arg: x.value for x in getattr(entry, "keywords", [])}
        if literal(kw.get("heading")) != heading:
            bad.append(f"OD_SECTIONS entry for '{heading}': wrong or missing heading")
        if not (isinstance(kw.get("reference"), ast.Name) and kw["reference"].id == "FH_REF"):
            bad.append(f"OD_SECTIONS entry for '{heading}': reference is not FH_REF")
        if literal(kw.get("trigger")) != trigger:
            bad.append(f"OD_SECTIONS entry for '{heading}': trigger is not the card text")
        if literal(kw.get("when")) != when:
            bad.append(f"OD_SECTIONS entry for '{heading}': when is not the card text")


def check_lint_diff():
    new_src = read(LINT)
    if new_src is None:
        return False, f"'{LINT}' is unreadable"
    od, odefs, oas, oth = split_module(git_show(LINT))
    nd, ndefs, nas, nth = split_module(new_src)
    bad = []
    problem = check_docstring(od, nd)
    if problem:
        bad.append(problem)
    changed = {k for k in set(odefs) | set(ndefs) if odefs.get(k) != ndefs.get(k)}
    if changed != CHANGED_FUNCTIONS:
        bad.append(f"changed top-level functions or classes are {sorted(changed)}, expected {sorted(CHANGED_FUNCTIONS)}")
    if oth != nth:
        bad.append("other top-level statements differ")
    new_names = {k for k in nas if k not in oas}
    if new_names != NEW_ASSIGNS:
        bad.append(f"new assignments are {sorted(new_names)}, expected {sorted(NEW_ASSIGNS)}")
    dropped = {k for k in oas if k not in nas}
    if dropped != REMOVED_ASSIGNS:
        bad.append(f"removed assignments are {sorted(dropped)}, expected {sorted(REMOVED_ASSIGNS)}")
    changed_as = {k for k in oas if k in nas and ast.dump(oas[k]) != ast.dump(nas[k])}
    if changed_as != CHANGED_ASSIGNS:
        bad.append(f"changed assignments are {sorted(changed_as)}, expected {sorted(CHANGED_ASSIGNS)}")
    if "FH_REF" in nas and literal(nas["FH_REF"]) != FH:
        bad.append("FH_REF is not the card value")
    for name in ("GO_FAILURE", "CG_FAILURE"):
        node = nas.get(name)
        if name in nas and not (isinstance(node, ast.Name) and node.id == "FH_REF"):
            bad.append(f"{name} is not FH_REF")
    if "GO_HANDOFF_IN_FAILURE" in nas and not is_frozenset(nas["GO_HANDOFF_IN_FAILURE"], {5}):
        bad.append("GO_HANDOFF_IN_FAILURE is not frozenset({5})")
    if "CG_ANCHORS_IN_FAILURE" in nas and not is_frozenset(nas["CG_ANCHORS_IN_FAILURE"], {10}):
        bad.append("CG_ANCHORS_IN_FAILURE is not frozenset({10})")
    if "CG_ANCHORS_IN_CORE" in nas and not is_frozenset(nas["CG_ANCHORS_IN_CORE"], {0}):
        bad.append("CG_ANCHORS_IN_CORE is not frozenset({0})")
    if "GO_HANDOFF_ANCHORS" in nas:
        check_anchors(oas.get("GO_HANDOFF_ANCHORS"), nas["GO_HANDOFF_ANCHORS"], bad)
    if "OD_SECTIONS" in nas:
        check_registry(oas.get("OD_SECTIONS"), nas["OD_SECTIONS"], bad)
    oc, nc = oas.get("CORE_CEILING_BYTES"), nas.get("CORE_CEILING_BYTES")
    if not (isinstance(oc, ast.Constant) and isinstance(nc, ast.Constant)):
        bad.append("CORE_CEILING_BYTES is not an int constant")
    elif not nc.value < oc.value:
        bad.append(f"CORE_CEILING_BYTES {nc.value} is not lower than the baseline {oc.value}")
    if "FH_REF" not in nas:
        bad.append("no FH_REF")
    return (not bad), ("; ".join(bad) or "lint module equals the baseline except the section 5.2 changes")


def branch_lint():
    with tempfile.TemporaryDirectory(prefix="verbatim-", dir=TMP) as d:
        copy = Path(d) / "lint_branch.py"
        copy.write_text(read(LINT) or "", encoding="utf-8")
        return load(copy, "lint_branch")


def check_new_text():
    lint = branch_lint()
    bad = []
    for name, text in (("Trigger FH", TRIGGER_FH), ("Trigger IF", TRIGGER_IF), ("Trigger CF", TRIGGER_CF),
                       ("FH bridge", FH_BRIDGE)):
        for needle in (ANCHOR5, ANCHOR5_BASE, ANCHOR10, lint.BA_NAME, *lint.GO_HANDOFF_RETIRED):
            if needle in text:
                bad.append(f"{name} contains {needle!r}")
        for m in lint.EVENT_MARKER.finditer(text):
            bad.append(f"{name} contains the event marker {m.group(0)!r}")
    return (not bad), ("; ".join(bad) or "no trigger or bridge text can satisfy a binding row")


def check_evals_scope():
    changed = set(git("diff", "--name-only", BASE, "--", "evals/").split("\n"))
    changed |= set(git("ls-files", "--others", "--exclude-standard", "--", "evals/").split("\n"))
    changed = sorted(f for f in changed if f and not f.startswith("evals/results/"))
    if changed:
        return False, f"changed or untracked files under evals/: {changed}"
    return True, "no file under evals/ changed or untracked"


def scrub(text: str) -> str:
    return text.replace(str(REPO), "<repo>").replace(str(TMP), "<scratch>")


def main() -> int:
    ok = True
    for name, fn in (("fh-ref", check_fh_ref), ("core-diff", check_core_diff), ("lint-diff", check_lint_diff),
                     ("new-text", check_new_text), ("evals-scope", check_evals_scope)):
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
