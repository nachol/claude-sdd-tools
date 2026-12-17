#!/usr/bin/env python3
"""Scope script for card O-08 (P160-context-diet), AC-6: the change touches only what section 5 lists.

Checks:
  lint-diff  by `ast`, against `git show 2e85f30:scripts/lint_plugin.py`: the module docstring equals the
             baseline with entries 9 and 12 replaced by the section 5.1 text; the changed top-level
             functions are exactly _event_log_compare, _selftest_compare, check_event_log_contract,
             check_gate_output_contract and check_backlog_archive_contract (the last one only in its
             docstring); the new top-level assignments are exactly OD_SCAN_FILES and EVENT_SELFTEST_OTHER;
             BA_NAME_FILES and GO_RETIRED_FILES are `OD_SCAN_FILES` and come after OD_SECTIONS;
             EVENT_SELFTEST_MUTANTS keeps every baseline key and value and has exactly one new key,
             La3-unknown-marker-other; every other top-level node equals the baseline.
  tree-diff  every path in `git diff --name-only 2e85f30` and in the untracked files is
             scripts/lint_plugin.py or under odd/P160-context-diet/.

Prints `scope: ok` or one line per failed check. The repository is only read.

usage: python3 -I -B scope_registry_negative_pins.py <repo> <scratch dir>
"""
import ast
import re
import subprocess
import sys
from pathlib import Path

if len(sys.argv) != 3:
    sys.exit("usage: scope_registry_negative_pins.py <repo> <scratch-dir>")
REPO = Path(sys.argv[1]).resolve()
SCRATCH = Path(sys.argv[2]).resolve()
SCRATCH.mkdir(parents=True, exist_ok=True)

BASELINE = "2e85f30"
LINT = "scripts/lint_plugin.py"
ALLOWED_DIR = "odd/P160-context-diet/"

CHANGED_FUNCTIONS = {"_event_log_compare", "_selftest_compare", "check_event_log_contract",
                     "check_gate_output_contract", "check_backlog_archive_contract"}
NEW_ASSIGNMENTS = {"OD_SCAN_FILES", "EVENT_SELFTEST_OTHER"}
CHANGED_ASSIGNMENTS = {"BA_NAME_FILES", "GO_RETIRED_FILES", "EVENT_SELFTEST_MUTANTS"}
NEW_MUTANT = "La3-unknown-marker-other"

ENTRY_9 = [
    "  9. Event-log contract: the helper's schema, references/event-log.md and the",
    "     agentic-backlog skill agree; event markers (every type has one in the skill's emission",
    "     reference; every marker in the skill and every reference of its on-demand registry,",
    "     OD_SCAN_FILES, names a known type); helper self-tests.",
]
ENTRY_12 = [
    '  12. Backlog-archive contract: the agentic-backlog skill keeps both "never writes the',
    '      backlog file" pins; neither it nor any reference of its on-demand registry',
    "      (OD_SCAN_FILES) names backlog-archive; skills/backlog-archive/SKILL.md",
    "      exists and carries its five rule phrases.",
]


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True, check=True).stdout


def scrub(text: str) -> str:
    return text.replace(str(REPO), "<repo>").replace(str(SCRATCH), "<scratch>")


def replace_entry(lines, number, new_lines):
    """Replace the docstring entry `number` (its first line and the lines indented 5+ spaces below it)."""
    start = next((i for i, ln in enumerate(lines) if re.match(rf"^  {number}\. ", ln)), None)
    if start is None:
        raise ValueError(f"baseline docstring has no entry {number}")
    end = start + 1
    while end < len(lines) and lines[end].startswith("     "):
        end += 1
    return lines[:start] + new_lines + lines[end:]


def top_level(tree):
    """(functions, assignments, others): name -> dump, name -> (dump, line, node), list of dumps."""
    funcs, assigns, others = {}, {}, []
    for index, node in enumerate(tree.body):
        if index == 0 and isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) \
                and isinstance(node.value.value, str):
            continue  # the module docstring
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            funcs[node.name] = node
        elif isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            assigns[node.targets[0].id] = node
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            assigns[node.target.id] = node
        else:
            others.append(ast.dump(node))
    return funcs, assigns, others


def strip_docstring(node):
    node = ast.parse(ast.unparse(node)).body[0]
    if node.body and isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Constant) \
            and isinstance(node.body[0].value.value, str):
        node.body = node.body[1:] or [ast.Pass()]
    return ast.dump(node)


def mutant_pairs(node):
    value = node.value
    if not isinstance(value, ast.Dict):
        return None
    return {ast.dump(k): ast.dump(v) for k, v in zip(value.keys, value.values)}, \
        {ast.literal_eval(k) for k in value.keys}


def check_lint_diff():
    problems = []
    base_src = git("show", f"{BASELINE}:{LINT}")
    new_src = (REPO / LINT).read_text(encoding="utf-8")
    base, new = ast.parse(base_src), ast.parse(new_src)

    # the module docstring
    expected = "\n".join(replace_entry(replace_entry(ast.get_docstring(base, clean=False).split("\n"), 9, ENTRY_9),
                                       12, ENTRY_12))
    if ast.get_docstring(new, clean=False) != expected:
        problems.append("module docstring is not the baseline with entries 9 and 12 replaced by the section 5.1 text")

    bf, ba, bo = top_level(base)
    nf, na, no = top_level(new)

    # functions and classes
    if set(bf) != set(nf):
        problems.append(f"top-level functions/classes added {sorted(set(nf) - set(bf))} "
                        f"or removed {sorted(set(bf) - set(nf))}")
    changed = {n for n in bf if n in nf and ast.dump(bf[n]) != ast.dump(nf[n])}
    if changed != CHANGED_FUNCTIONS:
        problems.append(f"changed functions {sorted(changed)}; expected {sorted(CHANGED_FUNCTIONS)}")
    if "check_backlog_archive_contract" in bf and "check_backlog_archive_contract" in nf \
            and strip_docstring(bf["check_backlog_archive_contract"]) != strip_docstring(nf["check_backlog_archive_contract"]):
        problems.append("check_backlog_archive_contract differs from the baseline beyond its docstring")

    # assignments
    added = set(na) - set(ba)
    if added != NEW_ASSIGNMENTS:
        problems.append(f"new top-level assignments {sorted(added)}; expected {sorted(NEW_ASSIGNMENTS)}")
    if set(ba) - set(na):
        problems.append(f"removed top-level assignments {sorted(set(ba) - set(na))}")
    changed_assign = {n for n in ba if n in na and ast.dump(ba[n]) != ast.dump(na[n])}
    if changed_assign != CHANGED_ASSIGNMENTS:
        problems.append(f"changed assignments {sorted(changed_assign)}; expected {sorted(CHANGED_ASSIGNMENTS)}")
    if no != bo:
        problems.append("other top-level statements (imports, main guard, ...) differ from the baseline")

    # derived file list order and values
    registry = na.get("OD_SECTIONS")
    for name in ("BA_NAME_FILES", "GO_RETIRED_FILES"):
        node = na.get(name)
        if node is None:
            problems.append(f"{name} is missing")
            continue
        if not (isinstance(node.value, ast.Name) and node.value.id == "OD_SCAN_FILES"):
            problems.append(f"{name} is not the Name OD_SCAN_FILES")
        if registry is not None and node.lineno <= registry.end_lineno:
            problems.append(f"{name} does not come after the OD_SECTIONS assignment")

    # the self-test mutants
    if "EVENT_SELFTEST_MUTANTS" in ba and "EVENT_SELFTEST_MUTANTS" in na:
        old, new_m = mutant_pairs(ba["EVENT_SELFTEST_MUTANTS"]), mutant_pairs(na["EVENT_SELFTEST_MUTANTS"])
        if old is None or new_m is None:
            problems.append("EVENT_SELFTEST_MUTANTS is not a dict literal")
        else:
            lost = [k for k, v in old[0].items() if new_m[0].get(k) != v]
            if lost:
                problems.append("EVENT_SELFTEST_MUTANTS lost or changed a baseline entry")
            if new_m[1] - old[1] != {NEW_MUTANT}:
                problems.append(f"EVENT_SELFTEST_MUTANTS new keys {sorted(new_m[1] - old[1])}; expected [{NEW_MUTANT!r}]")
    return problems


def check_tree_diff():
    paths = set(git("diff", "--name-only", BASELINE).split("\n"))
    paths |= set(git("ls-files", "--others", "--exclude-standard").split("\n"))
    paths.discard("")
    bad = sorted(p for p in paths if p != LINT and not p.startswith(ALLOWED_DIR))
    return [f"paths outside {LINT} and {ALLOWED_DIR}: {', '.join(bad)}"] if bad else []


def main() -> int:
    failed = []
    for name, check in (("lint-diff", check_lint_diff), ("tree-diff", check_tree_diff)):
        try:
            problems = check()
        except Exception as error:  # a check that cannot run is a failed check
            problems = [f"check could not run: {type(error).__name__}: {error}"]
        failed += [f"{name}: {p}" for p in problems]
    if failed:
        for line in failed:
            print(scrub(line))
        return 1
    print("scope: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
