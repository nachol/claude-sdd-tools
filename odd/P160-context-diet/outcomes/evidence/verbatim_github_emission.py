#!/usr/bin/env python3
"""Verbatim check for card O-04 (P160-context-diet), AC-5 (a)-(g).

Compares the branch with the baseline commit (`git show 54ee393:<path>`):
  gs-ref       GS (references/backlog-github-source.md) is the title, blank, bridge paragraph, blank,
               `## GitHub source`, blank, baseline 139-145 (link substitution J-4); one final newline
  ee-ref       EE (references/backlog-event-emission.md) is the title, blank, bridge paragraph, blank,
               `## Emission points`, blank, baseline 278-317 (link substitution, indentation kept)
  core-diff    core = baseline with exactly two replacements: 139-145 -> Trigger GS, 278-317 -> Trigger EE
  lint-diff    by ast, the lint module differs from the baseline only as card section 5.2 lists
  new-text     neither trigger nor either bridge carries LS_MARKER, LS_LABEL, an EVENT_MARKER match or a
               backticked Sources/Reasons value of references/event-log.md
  negatives    neither GS nor EE has BA_NAME or a GO_HANDOFF_RETIRED entry (read from the branch lint)
  evals-scope  `git diff --name-only 54ee393 -- evals/` and the untracked files under evals/ are empty

usage: python3 -I -B verbatim_github_emission.py <repo> <scratch dir>
"""
import ast
import importlib.util
import re
import subprocess
import sys
import tempfile
from pathlib import Path

if len(sys.argv) != 3:
    sys.exit("usage: verbatim_github_emission.py <repo> <scratch-dir>")
REPO = Path(sys.argv[1]).resolve()
TMP = Path(sys.argv[2]).resolve()
TMP.mkdir(parents=True, exist_ok=True)

BASE = "54ee393"
CORE = "skills/agentic-backlog/SKILL.md"
GS = "references/backlog-github-source.md"
EE = "references/backlog-event-emission.md"
LINT = "scripts/lint_plugin.py"
EVENT_LOG_REF = "references/event-log.md"
OLD_LINK, NEW_LINK = "](#", "](../skills/agentic-backlog/SKILL.md#"

# Section 5.1 and 5.2 of the card: the only new text.
GS_TITLE = "# Backlog source \u2014 GitHub issues"
GS_BRIDGE = ("This file is part of the agentic-backlog skill (`skills/agentic-backlog/SKILL.md`) and holds the body "
             "of its [GitHub source](../skills/agentic-backlog/SKILL.md#github-source) section: how the "
             "`github:<label>` source implements the "
             "[State and sources](../skills/agentic-backlog/SKILL.md#state-and-sources) contract. Step names "
             "(Step 1b, Step 2, Step 3) are [Tick algorithm]"
             "(../skills/agentic-backlog/SKILL.md#tick-algorithm--one-unit-of-work-first-applicable) steps of that "
             "skill. The loop reads this file at the start of every tick whose `--source` is `github:<label>`.")
GS_HEADING = "## GitHub source"
EE_TITLE = "# Event log \u2014 emission points"
EE_BRIDGE = ("This file is part of the agentic-backlog skill (`skills/agentic-backlog/SKILL.md`) and holds the "
             "emission points of its [Event log](../skills/agentic-backlog/SKILL.md#event-log) section. Every "
             "event is appended with the helper command and the rules of that section, and its "
             "[Unit Results](../skills/agentic-backlog/SKILL.md#unit-results) and "
             "[Logging failures](../skills/agentic-backlog/SKILL.md#logging-failures) rules stay there. Step "
             "names (Step 1, Step 1b, Step 2, Step 3) are [Tick algorithm]"
             "(../skills/agentic-backlog/SKILL.md#tick-algorithm--one-unit-of-work-first-applicable) steps, and "
             "\"tick-start step\" names a step of [Tick start \u2014 reconciliation and preconditions]"
             "(../skills/agentic-backlog/SKILL.md#tick-start--reconciliation-and-preconditions). The loop reads "
             "this file before the tick's first item-level change that the event log records.")
EE_HEADING = "## Emission points"
TRIGGER_GS = ("When `--source` is `github:<label>`, read `${CLAUDE_PLUGIN_ROOT}/references/backlog-github-source.md` "
              "at the start of every tick, before tick-start step 2 reads state, because it holds how this source "
              "implements the contract above: which open issues are items, the status kept as exactly one `agent:*` "
              "label, where the other loop-managed fields live, which items are eligible, how a human unblocks or "
              "resumes an item, how SPLIT creates child issues, which fields stay in the local `state.json`, and "
              "the `ERROR` end of the tick when `gh auth status` fails.")
TRIGGER_EE = ("Before the tick's first item-level change that this log records (the earliest is a "
              "[Reconstruction](#file-source) at tick-start step 3; the others are a status change, an `inflight` "
              "entry written or moved, a persisted stage outcome, a gate step result, a PR opened, pushed or "
              "merged, a relaunch, an infra retry and a recorded consultation), read "
              "`${CLAUDE_PLUGIN_ROOT}/references/backlog-event-emission.md`, because it holds the 14 emission "
              "points: which event type each change appends, with its `from`, `to` and `ref` values, and when and "
              "in which order the `decision` and `needs-human` events are appended.")
WHEN_GS = "At the start of every tick whose `--source` is `github:<label>`, before tick-start step 2"
WHEN_EE = ("Before the tick's first item-level change that the event log records (the earliest is a "
           "Reconstruction at tick-start step 3)")
DOC_9 = ["  9. Event-log contract: the helper's schema, references/event-log.md and the",
         "     agentic-backlog skill agree; event markers (the skill and its emission reference);",
         "     helper self-tests."]
DOC_15 = ["  15. Loop-state contract: the agentic-backlog File source section and the GitHub source",
          "      section of its reference name the PR state block marker and agent:unblocked; the skill",
          "      carries the /unblock form, the trust rule, the loop-PR filter, five Remote-operations",
          "      rows and the state block example keys; workflow-status has the handoff summary and the",
          "      /goal line, which README also carries."]
SELFTEST_SKILL = ("Loop-managed fields per item: `status` (`ready | done`), `method` (`A | B`).\n"
                  "```json\n"
                  '  "stage": "build | ship",\n'
                  "```\n"
                  "## Event log\n"
                  "Unrelated text.\n")
SELFTEST_EMISSION = ("## Emission points\n"
                     "- `event: alpha` \u2014 when an item changes status.\n"
                     "- `event: beta` \u2014 when a stage ends.\n"
                     "- `event: delta` \u2014 `s-one`, `s-two`, `r-one`.\n"
                     "## Next\n"
                     "Unrelated text.\n")
NEW_MUTANTS = {
    "La2-unknown-marker-emission": ("a marker `event: gamma` after the emission section", "names an unknown type"),
    "Lf-emission-section-missing": ("the emission heading renamed '## Emission'", "no '## Emission points' section"),
}
CHANGED_FUNCTIONS = {"_event_log_compare", "_selftest_compare", "check_event_log_contract",
                     "check_loop_state_contract"}
NEW_ASSIGNS = {"EE_REF", "EVENT_EMISSION_SECTION", "EVENT_SELFTEST_EMISSION", "GH_REF"}
CHANGED_ASSIGNS = {"EVENT_SELFTEST_SKILL", "EVENT_SELFTEST_MUTANTS", "LS_GITHUB_HEADING", "OD_SECTIONS",
                   "CORE_CEILING_BYTES"}
EXPECTED_VALUES = {"EE_REF": EE, "EVENT_EMISSION_SECTION": EE_HEADING, "GH_REF": GS,
                   "LS_GITHUB_HEADING": GS_HEADING, "EVENT_SELFTEST_SKILL": SELFTEST_SKILL,
                   "EVENT_SELFTEST_EMISSION": SELFTEST_EMISSION}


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
    """J-4: every `](#` becomes `](../skills/agentic-backlog/SKILL.md#` (no exception)."""
    return line.replace(OLD_LINK, NEW_LINK)


base_core = git_show(CORE).split("\n")            # baseline line n is base_core[n - 1]
assert base_core[138].startswith("- Items are open issues") and base_core[144].startswith("- If `gh auth status` fails"), \
    "baseline layout changed (139-145)"
assert base_core[277].startswith("1. `event: transition`") and base_core[316].startswith("    - Because every entry"), \
    "baseline layout changed (278-317)"
assert base_core[137] == "" and base_core[145] == "" and base_core[276] == "" and base_core[317] == "", \
    "baseline layout changed (blank lines 138, 146, 277, 318)"
core_text, gs_text, ee_text = read(CORE), read(GS), read(EE)
core = core_text.split("\n") if core_text is not None else []


def first_difference(have, want):
    for i, (a, b) in enumerate(zip(have, want)):
        if a != b:
            return f"first difference at line {i + 1}: have {a[:70]!r}, want {b[:70]!r}"
    return f"{len(have)} lines, expected {len(want)}"


def check_ref(text, path, title, bridge, heading, first, last):
    if text is None:
        return False, f"'{path}' does not exist"
    want = ([title, "", bridge, "", heading, ""] + [substitute(ln) for ln in base_core[first - 1:last]] + [""])
    have = text.split("\n")
    if have == want:
        return True, f"{path} equals the head and baseline {first}-{last} ({len(want) - 1} lines)"
    return False, first_difference(have, want)


def check_gs_ref():
    return check_ref(gs_text, GS, GS_TITLE, GS_BRIDGE, GS_HEADING, 139, 145)


def check_ee_ref():
    return check_ref(ee_text, EE, EE_TITLE, EE_BRIDGE, EE_HEADING, 278, 317)


def check_core_diff():
    if core_text is None:
        return False, f"core '{CORE}' is unreadable"
    expected = base_core[:138] + [TRIGGER_GS] + base_core[145:277] + [TRIGGER_EE] + base_core[317:]
    if core == expected:
        return True, f"core equals the baseline with the two replacements ({len(core)} lines)"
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


def replace_entry(lines, first_prefix, next_prefix, new_lines):
    i = next((i for i, ln in enumerate(lines) if ln.startswith(first_prefix)), None)
    j = next((j for j in range(i + 1, len(lines)) if lines[j].startswith(next_prefix)), None) if i is not None else None
    if i is None or j is None:
        return None
    return lines[:i] + new_lines + lines[j:]


def check_docstring(old_doc, new_doc):
    lines = old_doc.split("\n")
    lines = replace_entry(lines, "  9. ", "  10. ", DOC_9)
    lines = replace_entry(lines, "  15. ", "  16. ", DOC_15) if lines is not None else None
    if lines is None:
        return "baseline docstring layout changed (entries 9 and 15 not found)"
    return None if "\n".join(lines) == new_doc else "module docstring is not the baseline with entries 9 and 15 replaced"


def check_registry(old_od, new_od, bad):
    if old_od is None or new_od is None:
        bad.append("OD_SECTIONS missing")
        return
    if not (isinstance(old_od, (ast.Tuple, ast.List)) and isinstance(new_od, (ast.Tuple, ast.List))):
        bad.append("OD_SECTIONS is not a literal tuple")
        return
    old_e, new_e = [ast.dump(e) for e in old_od.elts], [ast.dump(e) for e in new_od.elts]
    if len(new_e) != len(old_e) + 2:
        bad.append(f"OD_SECTIONS has {len(new_e)} entries, expected {len(old_e) + 2}")
        return
    if new_e[:len(old_e)] != old_e:
        bad.append("OD_SECTIONS: the four baseline entries changed or are not first")
    for entry, heading, ref_name, trigger, when in (
            (new_od.elts[len(old_e)], "### GitHub source", "GH_REF", TRIGGER_GS, WHEN_GS),
            (new_od.elts[len(old_e) + 1], "### Emission points", "EE_REF", TRIGGER_EE, WHEN_EE)):
        kw = {k.arg: k.value for k in getattr(entry, "keywords", [])}
        if literal(kw.get("heading")) != heading:
            bad.append(f"OD_SECTIONS entry for '{heading}': wrong or missing heading")
        if not (isinstance(kw.get("reference"), ast.Name) and kw["reference"].id == ref_name):
            bad.append(f"OD_SECTIONS entry for '{heading}': reference is not {ref_name}")
        if literal(kw.get("trigger")) != trigger:
            bad.append(f"OD_SECTIONS entry for '{heading}': trigger is not the card text")
        if literal(kw.get("when")) != when:
            bad.append(f"OD_SECTIONS entry for '{heading}': when is not the card text")


def check_mutants(old_node, new_node, bad):
    old, new = literal(old_node), literal(new_node)
    if not isinstance(old, dict) or not isinstance(new, dict):
        bad.append("EVENT_SELFTEST_MUTANTS is not a literal dict")
        return
    if set(new) - set(old) != set(NEW_MUTANTS) or set(old) - set(new):
        bad.append(f"EVENT_SELFTEST_MUTANTS keys: new {sorted(set(new) - set(old))}, dropped {sorted(set(old) - set(new))}")
        return
    for key, (desc, expected) in old.items():
        if new[key][1] != expected:
            bad.append(f"EVENT_SELFTEST_MUTANTS[{key}]: expected substring changed")
        if key in ("Le4-skill-mention", "Le5-delta-marker"):
            if "the emission fixture's delta line" not in new[key][0]:
                bad.append(f"EVENT_SELFTEST_MUTANTS[{key}]: description does not name the emission fixture's delta line")
        elif new[key][0] != desc:
            bad.append(f"EVENT_SELFTEST_MUTANTS[{key}]: description changed")
    for key, value in NEW_MUTANTS.items():
        if tuple(new[key]) != value:
            bad.append(f"EVENT_SELFTEST_MUTANTS[{key}]: is not the card value")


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
    if dropped:
        bad.append(f"assignments dropped: {sorted(dropped)}")
    changed_as = {k for k in oas if k in nas and ast.dump(oas[k]) != ast.dump(nas[k])}
    if changed_as != CHANGED_ASSIGNS:
        bad.append(f"changed assignments are {sorted(changed_as)}, expected {sorted(CHANGED_ASSIGNS)}")
    for name, value in EXPECTED_VALUES.items():
        if name in nas and literal(nas[name]) != value:
            bad.append(f"{name} is not the card value")
    if "OD_SECTIONS" in nas:
        check_registry(oas.get("OD_SECTIONS"), nas["OD_SECTIONS"], bad)
    if "EVENT_SELFTEST_MUTANTS" in nas:
        check_mutants(oas["EVENT_SELFTEST_MUTANTS"], nas["EVENT_SELFTEST_MUTANTS"], bad)
    oc, nc = oas.get("CORE_CEILING_BYTES"), nas.get("CORE_CEILING_BYTES")
    if not (isinstance(oc, ast.Constant) and isinstance(nc, ast.Constant)):
        bad.append("CORE_CEILING_BYTES is not an int constant")
    elif not nc.value < oc.value:
        bad.append(f"CORE_CEILING_BYTES {nc.value} is not lower than the baseline {oc.value}")
    if "EE_REF" not in nas:
        bad.append("no EE_REF")
    if "GH_REF" not in nas:
        bad.append("no GH_REF")
    return (not bad), ("; ".join(bad) or "lint module equals the baseline except the section 5.2 changes")


def branch_lint():
    with tempfile.TemporaryDirectory(prefix="verbatim-", dir=TMP) as d:
        copy = Path(d) / "lint_branch.py"
        copy.write_text(read(LINT) or "", encoding="utf-8")
        return load(copy, "lint_branch")


def check_new_text():
    lint = branch_lint()
    ref = read(EVENT_LOG_REF) or ""
    values = set()
    for line in ref.split("\n"):
        if line.startswith("- **Sources:**") or line.startswith("- **Reasons:**"):
            values |= set(re.findall(r"`([^`]+)`", line))
    if not values:
        return False, f"no Sources or Reasons values found in '{EVENT_LOG_REF}'"
    bad = []
    for name, text in (("Trigger GS", TRIGGER_GS), ("Trigger EE", TRIGGER_EE), ("GS bridge", GS_BRIDGE),
                       ("EE bridge", EE_BRIDGE)):
        for needle in (lint.LS_MARKER, lint.LS_LABEL):
            if needle in text:
                bad.append(f"{name} contains {needle!r}")
        for m in lint.EVENT_MARKER.finditer(text):
            bad.append(f"{name} contains the event marker {m.group(0)!r}")
        for value in sorted(values):
            if f"`{value}`" in text:
                bad.append(f"{name} contains the backticked vocabulary value `{value}`")
    return (not bad), ("; ".join(bad) or "no trigger or bridge text can satisfy a binding row")


def check_negatives():
    if gs_text is None or ee_text is None:
        return False, f"missing: {[p for p, t in ((GS, gs_text), (EE, ee_text)) if t is None]}"
    lint = branch_lint()
    bad = []
    for path, text in ((GS, gs_text), (EE, ee_text)):
        if lint.BA_NAME in text:
            bad.append(f"{path} contains BA_NAME {lint.BA_NAME!r}")
        bad += [f"{path} contains retired handoff wording {r!r}" for r in lint.GO_HANDOFF_RETIRED if r in text]
    return (not bad), ("; ".join(bad) or "GS and EE have no BA_NAME and no GO_HANDOFF_RETIRED entry")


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
    for name, fn in (("gs-ref", check_gs_ref), ("ee-ref", check_ee_ref), ("core-diff", check_core_diff),
                     ("lint-diff", check_lint_diff), ("new-text", check_new_text), ("negatives", check_negatives),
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
