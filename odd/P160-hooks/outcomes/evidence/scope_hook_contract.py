#!/usr/bin/env python3
"""Scope-Runner for the O-02 hook contract additions (card AC-7).

CLI:
  python3 -I -B scope_hook_contract.py <repo>

Holds three checks, printing 'scope: ok' on success or 'scope: FAIL <check>: <detail>'
per failing check, and exiting 0 iff all hold:
  (a) hook-check  — vs the O-02 baseline (git e9083a7:scripts/lint_plugin.py, the O-01
                    merge): O-02 adds NO new top-level lint function (NEW_FUNCS = {}),
                    only check_hook_contract and _hook_matches MAY differ byte-wise
                    (MODIFIED_ALLOWED), every other pre-existing lint function stays
                    byte-identical to the baseline, and main()'s check-call sequence is
                    unchanged (cur_main == base_main).
  (b) ceiling      — skills/agentic-backlog/SKILL.md is at most CORE_CEILING_BYTES (83952),
                    so the net-neutral skill change does not break check 17.
  (c) tree-diff    — every changed/untracked path is under hooks/, is scripts/lint_plugin.py,
                    scripts/loop_guard*.py, README.md, CLAUDE.md, skills/agentic-backlog/SKILL.md,
                    or odd/P160-hooks/, AND the hooked deliverables (hooks.json, the guard, the
                    harness, the wired runner, the four allow fixtures and the three rule-2
                    block fixtures) are present in the tree.

Contract (card O-02 section 5.6):
  scope_hook_contract.py.main(repo)
    Validates:  repo -> an existing git directory whose baseline commit e9083a7 holds the
                O-01 scripts/lint_plugin.py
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

BASELINE_COMMIT = "e9083a7"                          # the O-01 merge (card O-02 baseline)
CORE_CEILING_BYTES = 83952                           # map NFR / check 17 (card AC-7)
LINT_REL = "scripts/lint_plugin.py"
SKILL_REL = "skills/agentic-backlog/SKILL.md"
WIRED_RUNNER = os.path.join("odd", "P160-hooks", "outcomes", "evidence",
                            "wired_hook_homepath.py")
MODIFIED_ALLOWED = {"check_hook_contract", "_hook_matches"}  # O-02 may change these two bodies
NEW_FUNCS: Set[str] = set()                          # O-02 adds no top-level lint functions
REQUIRED_ARTIFACTS = (
    "hooks/hooks.json",
    "scripts/loop_guard.py",
    "scripts/loop_guard_selftest.py",
    WIRED_RUNNER,
)
ALLOW_FIXTURES = (
    "hooks/fixtures/cases/A-bash-branch.json",
    "hooks/fixtures/cases/A-bash-lint.json",
    "hooks/fixtures/cases/A-commit-py.json",
    "hooks/fixtures/cases/A-write-report.json",
    "hooks/fixtures/cases/B-home-path-argv.json",
    "hooks/fixtures/cases/B-home-path-diff.json",
    "hooks/fixtures/cases/B-home-path-write.json",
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
    """(a) — O-02 adds no top-level lint function; only check_hook_contract /
    _hook_matches may differ from the O-01 baseline; main() is byte-exempt but its
    check-call sequence must be unchanged (cur_main == base_main)."""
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
    if new_fns:
        problems.append(
            "hook contract: unexpected new top-level lint functions: "
            + ", ".join(sorted(new_fns))
            + " (O-02 adds no top-level lint functions)")

    # `main` and the MODIFIED_ALLOWED bodies are exempt from the byte-identical set;
    # main's call sequence is verified separately below.
    for name, base_node in base_top.items():
        if name not in cur_top:
            problems.append(f"hook contract: lint function '{name}' removed")
            continue
        if name == "main" or name in MODIFIED_ALLOWED:
            continue
        seg_now = ast.get_source_segment(current, cur_top[name])
        seg_base = ast.get_source_segment(baseline, base_node)
        if seg_now is None or seg_base is None or seg_now != seg_base:
            problems.append(
                f"hook contract: existing lint function '{name}' changed "
                f"(only check_hook_contract / _hook_matches may change)")

    base_main = _main_checks(baseline, set(base_top))
    cur_main = _main_checks(current, set(base_top))
    if cur_main != base_main:
        problems.append(
            "hook contract: main() check call sequence changed vs baseline "
            f"{BASELINE_COMMIT}")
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