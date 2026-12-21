#!/usr/bin/env python3
"""Scope-Runner for the O-01 hook contract (AC-7).

CLI:
  python3 -I -B scope_hook_contract.py <repo>

Holds three checks, printing 'scope: ok' on success or 'scope: FAIL <check>: <detail>'
per failing check, and exiting 0 iff all hold:
  (a) hook-check  — check 18 (check_hook_contract, with its _hook_matches helper) is the
                    ONLY new top-level lint function: every pre-existing lint function and
                    the _run_helper helper are byte-identical to the pre-O-01 baseline
                    (git 7b264ae:scripts/lint_plugin.py), and main() runs the same checks as
                    the baseline plus exactly one new registration of check_hook_contract.
  (b) ceiling      — skills/agentic-backlog/SKILL.md is at most CORE_CEILING_BYTES (83952),
                    so the net-neutral skill scaffold does not break check 17.
  (c) tree-diff    — every changed/untracked path is under hooks/, is scripts/lint_plugin.py,
                    scripts/loop_guard*.py, README.md, CLAUDE.md, skills/agentic-backlog/SKILL.md,
                    or odd/P160-hooks/, AND the hooked deliverables (hooks.json, the guard, the
                    harness, the four allow fixtures) are present in the tree.

Contract (card section 5.3):
  scope_hook_contract.py.main(repo)
    Validates:  repo -> an existing git directory whose baseline commit 7b264ae holds the
                pre-O-01 scripts/lint_plugin.py
    Fails with: a failing check -> one 'scope: FAIL <check>: <detail>' line; the baseline
                commit or git unavailability -> a hook-check failure with the reason
    Invariants: read-only over <repo> and git; never imports the guard, harness or the lint
                script; stdout is machine-independent (repo-relative paths only)
"""
from __future__ import annotations

import ast
import os
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

BASELINE_COMMIT = "7b264ae"                          # the pre-O-01 tree (card baseline)
CORE_CEILING_BYTES = 83952                           # map NFR / check 17 (card AC-7)
LINT_REL = "scripts/lint_plugin.py"
SKILL_REL = "skills/agentic-backlog/SKILL.md"
NEW_FUNCS = {"check_hook_contract", "_hook_matches"}  # the only new top-level lint functions
REQUIRED_ARTIFACTS = (
    "hooks/hooks.json",
    "scripts/loop_guard.py",
    "scripts/loop_guard_selftest.py",
)
ALLOW_FIXTURES = (
    "hooks/fixtures/cases/A-bash-branch.json",
    "hooks/fixtures/cases/A-bash-lint.json",
    "hooks/fixtures/cases/A-commit-py.json",
    "hooks/fixtures/cases/A-write-report.json",
)
# A changed path is in scope if it equals one of these exact paths or starts with
# one of these directory prefixes.
EXACT_ALLOWED = {
    "scripts/lint_plugin.py", "README.md", SKILL_REL, "CLAUDE.md",
    "scripts/loop_guard.py", "scripts/loop_guard_selftest.py",
}
DIR_ALLOWED = ("hooks/", "odd/P160-hooks/")
LOOP_GUARD_PREFIX = "scripts/loop_guard"


def _git(repo: Path, *args: str) -> Tuple[int, str]:
    """Run `git -C <repo> <args>`; return (exit, stdout)."""
    try:
        done = subprocess.run(
            ["git", "-C", str(repo), *args],
            capture_output=True, timeout=60,
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        return -1, str(e)
    return done.returncode, done.stdout.decode("utf-8", errors="replace")


def _baseline_lint(repo: Path) -> Optional[str]:
    """Fetch the pre-O-01 lint_plugin.py from git; None when unavailable."""
    code, out = _git(repo, "show", f"{BASELINE_COMMIT}:{LINT_REL}")
    return out if code == 0 else None


def _top_funcs(source: str) -> Dict[str, ast.FunctionDef]:
    """Map top-level function name -> node, from parsed `source`."""
    tree = ast.parse(source)
    return {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}


def _main_checks(source: str, known: Set[str]) -> List[str]:
    """Ordered list of check-function calls made by main() (func name only),
    restricted to `known` names (the baseline check functions plus check_hook_contract).
    """
    tree = ast.parse(source)
    out: List[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.FunctionDef) or node.name != "main":
            continue
        for n in ast.walk(node):
            if (isinstance(n, ast.Call)
                    and isinstance(n.func, ast.Name)
                    and n.func.id in known):
                out.append(n.func.id)
    return out


def check_hook_check(repo: Path) -> List[str]:
    """(a) — check 18 is the only new top-level lint function; everything else unchanged."""
    problems: List[str] = []
    lint = repo / LINT_REL
    if not lint.is_file():
        return ["hook contract: scripts/lint_plugin.py missing"]
    baseline = _baseline_lint(repo)
    if baseline is None:
        return [f"hook contract: baseline commit {BASELINE_COMMIT} not available via git"]
    current = lint.read_text(encoding="utf-8")

    base_top = _top_funcs(baseline)
    cur_top = _top_funcs(current)
    new_fns = set(cur_top) - set(base_top)
    if "check_hook_contract" not in cur_top:
        problems.append("hook contract: check 18 (check_hook_contract) is not present")
    if not NEW_FUNCS.issuperset(new_fns):
        problems.append(
            "hook contract: unexpected new top-level lint functions: "
            + ", ".join(sorted(new_fns - NEW_FUNCS))
            + " (only check_hook_contract / _hook_matches may be new)")

    # `main` is exempt from the byte-identical set: check 18 must register
    # check_hook_contract(root) there, so its single, verified change is the
    # added registration (asserted below by the main-call-sequence check).
    for name, base_node in base_top.items():
        if name not in cur_top:
            problems.append(f"hook contract: lint function '{name}' removed")
            continue
        if name == "main":
            continue
        seg_now = ast.get_source_segment(current, cur_top[name])
        seg_base = ast.get_source_segment(baseline, base_node)
        if seg_now is None or seg_base is None or seg_now != seg_base:
            problems.append(f"hook contract: existing lint function '{name}' changed (only check_hook_contract may be new)")

    base_main = _main_checks(baseline, set(base_top))
    cur_main = _main_checks(current, set(base_top) | {"check_hook_contract"})
    stripped = [c for c in cur_main if c != "check_hook_contract"]
    if cur_main.count("check_hook_contract") != 1 or stripped != base_main:
        problems.append(
            "hook contract: main() check call sequence changed; add exactly check_hook_contract(root)")
    return problems


def check_ceiling(repo: Path) -> List[str]:
    """(b) — skills/agentic-backlog/SKILL.md at most CORE_CEILING_BYTES."""
    skill = repo / SKILL_REL
    if not skill.is_file():
        return ["ceiling: skills/agentic-backlog/SKILL.md missing"]
    size = os.stat(skill).st_size
    if size > CORE_CEILING_BYTES:
        return [f"ceiling: {size} bytes, above CORE_CEILING_BYTES = {CORE_CEILING_BYTES}"]
    return []


def _in_scope(path: str) -> bool:
    if path in EXACT_ALLOWED:
        return True
    if any(path.startswith(p) for p in DIR_ALLOWED):
        return True
    if path.startswith(LOOP_GUARD_PREFIX) and path.endswith(".py"):
        return True
    return False


def check_tree_diff(repo: Path) -> List[str]:
    """(c) — every changed/untracked path is in scope and the hooked deliverables exist."""
    problems: List[str] = []
    _code, tracked = _git(repo, "diff", "--name-only", "--relative", "--no-renames", BASELINE_COMMIT, "--")
    _code2, untracked = _git(repo, "ls-files", "--others", "--exclude-standard")
    changed = [p for p in (tracked + "\n" + untracked).splitlines() if p.strip()]
    for p in changed:
        if not _in_scope(p):
            problems.append(f"tree-diff: '{p}' is outside the O-01 scope")
    for rel in REQUIRED_ARTIFACTS + ALLOW_FIXTURES:
        if not (repo / rel).is_file():
            problems.append(f"tree-diff: O-01 deliverable '{rel}' missing")
    return problems


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: scope_hook_contract.py <repo>", file=sys.stderr)
        return 2
    repo = Path(sys.argv[1]).resolve()
    if not repo.is_dir():
        print(f"scope: FAIL hook-check: repo is not a directory", file=sys.stderr)
        return 1

    failures = {
        "hook-check": check_hook_check(repo),
        "ceiling": check_ceiling(repo),
        "tree-diff": check_tree_diff(repo),
    }
    failing = [name for name, probs in failures.items() if probs]
    if failing:
        for name in sorted(failures):
            for problem in failures[name]:
                print(f"scope: FAIL {name}: {problem}")
        return 1
    print("scope: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())