#!/usr/bin/env python3
"""Mutation Runner for the O-01 hook contract (SC-3 / SC-5 negations).

CLI:
  python3 -I -B mut_hook_contract.py <repo> <scratch>

For each row (B0, S1, S2, T1, T2, T3) it copies <repo> to a fresh <scratch>/<row>,
applies one mutation, runs `python3 -I -B C/scripts/lint_plugin.py C`, and requires
check 18 (`hook contract: `) to fire exactly as the row specifies. Prints one
'<row>: ok|FAILED <detail>' line per row and a final 'rows: <n>; ok: <n>; failed: <n>'.
Exit 0 iff every row passes.

Rows (card AC-1 / AC-6 / AC-5):
  B0  baseline  — no mutation; on the finished tree lint exits 0 and the hooked
                  artifacts (hooks.json, guard, harness, the 4 allow fixtures) exist.
  S1  — one allow fixture's `expected` flipped to `block`, so the harness's allow
        assertion fails -> lint exits 1 with a 'hook contract: self-test gate:' line.
  S2  — the guard edited to exit 2 on a valid payload, so an allow case fails ->
        lint exits 1 with a 'hook contract: self-test gate:' line.
  T1  — `Write` dropped from the matcher -> lint exits 1, matcher does not cover 'Write'.
  T2  — `loop_guard` dropped from the skill's Forbidden section -> lint exits 1,
        'loop skill does not name the hook'.
  T3  — the README `### Hook` section (disable path) removed -> lint exits 1,
        'README hook section missing / disable path missing'.

Contract (card section 5.3):
  mut_hook_contract.py.main(repo, scratch)
    Validates:  repo -> an existing directory; scratch -> an existing directory
    Fails with: rows whose lint outcome does not match the declared defect -> '<row>: FAILED'
    Invariants: reads repo, writes only under scratch; never imports the guard or the lint
                script; stdout is machine-independent (repo-relative paths only)
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Tuple

GUARD_REL = "scripts/loop_guard.py"
HARNESS_REL = "scripts/loop_guard_selftest.py"
HOOKS_REL = "hooks/hooks.json"
SKILL_REL = "skills/agentic-backlog/SKILL.md"
README_REL = "README.md"
FIXTURE_REL = "hooks/fixtures/cases/A-bash-branch.json"
FIXTURES_REL = "hooks/fixtures/cases"
ALLOW_FIXTURES = (
    "A-bash-branch.json", "A-bash-lint.json", "A-commit-py.json", "A-write-report.json",
)
HOOK_PREFIX = "hook contract: "

IGNORED = shutil.ignore_patterns(".git", "__pycache__", "*.pyc")


def _run_lint(lint: Path, root: Path, cwd: Path) -> Tuple[int, str]:
    """Run check 18-bearing lint on `root`; return (exit code, combined output).

    Validates:  root -> an existing directory (guaranteed by the caller)
    Fails with: never raises (OSError/timeout -> (-1, '<error>'))
    Invariants: subprocess only; never imports the lint script; cwd is the scratch root
    """
    try:
        done = subprocess.run(
            [sys.executable, "-I", "-B", str(lint), str(root)],
            capture_output=True, cwd=str(cwd), timeout=300,
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        return -1, str(e)
    return done.returncode, done.stdout.decode("utf-8", errors="replace") + done.stderr.decode("utf-8", errors="replace")


def _first_hook_line(out: str) -> str:
    """First output line carrying 'hook contract: ' (repo-relative), or ''."""
    for line in out.splitlines():
        if HOOK_PREFIX in line:
            return line.split("hook contract: ", 1)[1].strip()
    return ""


def mutate(repo: Path, copy: Path, row: str) -> None:
    """Apply the row's single mutation to the fresh copy (no-op when the target
    file is absent, which the baseline tree lacks; the lint assertion then fails
    for the right reason: check 18 does not exist yet).

    Validates:  row -> one of the ROWS keys
    Fails with: never raises; a mutation whose target is absent is a silent no-op
    Invariants: only ever removes/weakens a contract element; writes under `copy`
    """
    if row == "S1":
        p = copy / FIXTURE_REL
        if p.is_file():
            data = json.loads(p.read_text(encoding="utf-8"))
            data["expected"] = "block"
            p.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    elif row == "S2":
        (copy / GUARD_REL).write_text(
            "#!/usr/bin/env python3\nimport sys\n"
            "sys.stderr.write('loop_guard: malformed input: S2 mutation\\n')\n"
            "sys.exit(2)\n",
            encoding="utf-8",
        )
    elif row == "T1":
        p = copy / HOOKS_REL
        if p.is_file():
            data = json.loads(p.read_text(encoding="utf-8"))
            for group in data.get("hooks", {}).get("PreToolUse", []):
                matcher = group.get("matcher", "")
                group["matcher"] = "|".join(
                    t for t in re.split(r"[|,]", matcher) if t.strip() and t.strip() != "Write")
            p.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    elif row == "T2":
        p = copy / SKILL_REL
        if p.is_file():
            p.write_text(p.read_text(encoding="utf-8").replace("loop_guard", "loopguard"),
                         encoding="utf-8")
    elif row == "T3":
        p = copy / README_REL
        if p.is_file():
            text = p.read_text(encoding="utf-8")
            body = text.split("\n")
            out_lines: List[str] = []
            drop_depth = -1
            for line in body:
                if drop_depth >= 0:
                    if line.startswith("#"):
                        drop_depth = -2
                        out_lines.append(line)
                    continue
                bound = line.startswith("### Hook")
                if bound:
                    drop_depth = 1
                    continue
                out_lines.append(line)
            p.write_text("\n".join(out_lines), encoding="utf-8")


ROWS: Dict[str, Tuple[str, List[str]]] = {}
ROWS["B0"] = ("baseline", [])
ROWS["S1"] = ("fixture expected flipped to block", ["self-test gate"])
ROWS["S2"] = ("guard exits 2 on a valid payload", ["self-test gate"])
ROWS["T1"] = ("Write dropped from the matcher", ["does not cover 'Write'"])
ROWS["T2"] = ("loop_guard dropped from the skill Forbidden section",
              ["loop skill does not name the hook"])
ROWS["T3"] = ("README hook section (disable path) removed",
              ["README hook section missing", "disable path missing"])

ROW_ORDER = ("B0", "S1", "S2", "T1", "T2", "T3")


def check(trial: Path) -> Tuple[int, str]:
    """Run lint on the mutated copy; return (lint exit, first hook-contract line)."""
    code, out = _run_lint(trial / "scripts" / "lint_plugin.py", trial, trial.parent)
    return code, _first_hook_line(out)


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: mut_hook_contract.py <repo> <scratch>", file=sys.stderr)
        return 2
    repo = Path(sys.argv[1]).resolve()
    scratch = Path(sys.argv[2]).resolve()
    if not repo.is_dir():
        print("FAILED repo <repo> is not a directory", file=sys.stderr)
        return 1
    if not scratch.is_dir():
        try:
            scratch.mkdir(parents=True)
        except OSError as e:
            print(f"FAILED scratch not writable: {type(e).__name__}", file=sys.stderr)
            return 1

    ok, failed = 0, 0
    for row in ROW_ORDER:
        trial = scratch / row
        if trial.exists():
            shutil.rmtree(trial)
        shutil.copytree(repo, trial, ignore=IGNORED)
        mutate(repo, trial, row)
        code, hook = check(trial)

        if row == "B0":
            artifacts = ((trial / HOOKS_REL).is_file()
                         and (trial / GUARD_REL).is_file()
                         and (trial / HARNESS_REL).is_file()
                         and all((trial / FIXTURES_REL / n).is_file() for n in ALLOW_FIXTURES))
            if code == 0 and artifacts:
                ok += 1
                print("B0: ok")
                continue
            detail = (f"baseline copy must be green and seed the artifacts: "
                      f"lint exit {code}, artifact(s) missing")
            failed += 1
            print(f"B0: FAILED {detail}")
            continue

        _, expects = ROWS[row]
        got = check_message(hook, expects)
        if code == 1 and got:
            ok += 1
            print(f"{row}: ok")
        else:
            failed += 1
            print(f"{row}: FAILED (lint exit {code}; expected exit 1 with a "
                  f"'hook contract: ' line naming {expects}); got: {hook or '(none)'}")

    print(f"rows: {len(ROW_ORDER)}; ok: {ok}; failed: {failed}")
    return 0 if failed == 0 else 1


def check_message(hook: str, expects: List[str]) -> bool:
    """True when `hook` (the first 'hook contract: ' message) names a defect in
    `expects`. An empty message (check 18 silent) is always False.

    Validates:  hook -> '' or a message substring; expects -> list of tokens
    Fails with: never fails
    Invariants: pure
    """
    if not hook:
        return False
    return any(e in hook for e in expects)


if __name__ == "__main__":
    sys.exit(main())