#!/usr/bin/env python3
"""Mutation Runner for the O-01/O-02/O-03 hook contract (SC-3 / SC-5 negations).

CLI:
  python3 -I -B mut_hook_contract.py <repo> <scratch>

For each row (B0, S1, S2, T1..T4, H1..H3, P1..P3, T5, T6) it copies <repo> to a fresh
<scratch>/<row>, applies one mutation, runs `python3 -I -B C/scripts/lint_plugin.py C`,
and requires check 18 (`hook contract: `) to fire exactly as the row specifies. Prints
one '<row>: ok|FAILED <detail>' line per row and a final
'rows: <n>; ok: <n>; failed: <n>'. Exit 0 iff every row passes.

Rows (cards O-01 AC-1/AC-6/AC-5, O-02 AC-1/AC-6/AC-7 and O-03 AC-6):
  B0  baseline  — no mutation; on the finished tree lint exits 0 and the hooked
                  artifacts (hooks.json, guard, harness, the wired runner, the edge
                  runner and all ten fixtures) exist.
  S1  — one allow fixture's `expected` flipped to `block`, so the harness's allow
        assertion fails -> lint exits 1 with a 'hook contract: self-test gate:' line.
  S2  — the guard edited to exit 2 on a valid payload, so an allow case fails ->
        lint exits 1 with a 'hook contract: self-test gate:' line.
  T1  — `Write` dropped from the matcher -> lint exits 1, matcher does not cover 'Write'.
  T2  — `loop_guard` dropped from the skill's Forbidden section -> lint exits 1,
        'loop skill does not name the hook'.
  T3  — the README `### Hook` section (disable path) removed -> lint exits 1,
        'README hook section missing / disable path missing'.
  T4  — `home-directory` dropped from the skill's Forbidden section -> lint exits 1,
        'loop skill does not name the home-path rule' (O-02 check-18 addition).
  H1  — `B-home-path-argv`'s `expected` flipped to `allow`, so the rule-2 block case
        fails the harness gate -> lint exits 1 with a 'hook contract: self-test gate:' line.
  H2  — the wired runner deleted -> lint exits 1, 'missing .../wired_hook_homepath.py'.
  H3  — the guard replaced with the O-01 allow-by-default guard (rule 2 cannot fire)
        -> lint exits 1 with a 'hook contract: self-test gate:' line.
  P1  — `B-pycache-staged.json` deleted -> lint exits 1, 'self-test gate'.
  P2  — `B-pycache-staged`'s `expected` flipped to `allow` -> lint exits 1,
        'self-test gate'.
  P3  — the guard's `_staged_has_pycache` disabled (always False, home-path stays
        functional) -> lint exits 1, 'self-test gate' (rule-2 blocks do not mask
        an absent rule 3).
  T5  — `scripts/__pycache__` removed from the enforced-hook skill line (its only
        mention in the skill) -> lint exits 1, 'loop skill does not name the pycache rule'.
  T6  — `scripts/loop_guard.py` reduced to a bare `loop_guard` on that line -> lint
        exits 1, 'loop skill does not name the pycache rule'.

Contract (cards O-01 section 5.3 / O-02 section 5.6 / O-03 section 5.6):
  mut_hook_contract.py.main(repo, scratch)
    Validates:  repo -> an existing directory; scratch -> a writable directory outside repo
    Fails with: rows whose lint outcome does not match the declared defect -> '<row>: FAILED'
    Invariants: reads repo, writes only under scratch; never imports the guard or the lint
                script; stdout is machine-independent (repo-relative paths only)
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Tuple

GUARD_REL = "scripts/loop_guard.py"
HARNESS_REL = "scripts/loop_guard_selftest.py"
HOOKS_REL = "hooks/hooks.json"
SKILL_REL = "skills/agentic-backlog/SKILL.md"
README_REL = "README.md"
FIXTURE_REL = "hooks/fixtures/cases/A-bash-branch.json"
FIXTURES_REL = "hooks/fixtures/cases"
WIRED_RUNNER = os.path.join("odd", "P160-hooks", "outcomes", "evidence",
                            "wired_hook_homepath.py")
PYCACHE_RUNNER = os.path.join("odd", "P160-hooks", "outcomes", "evidence",
                              "pycache_hook_contract.py")
B_HOME_ARGV = "B-home-path-argv.json"
B_PYCACHE = "B-pycache-staged.json"
ALLOW_FIXTURES = (
    "A-bash-branch.json", "A-bash-lint.json", "A-commit-py.json", "A-write-report.json",
    "B-home-path-argv.json", "B-home-path-diff.json", "A-home-path-write.json",
    "B-pycache-staged.json", "A-pycache-clean.json", "A-pycache-near.json",
)
HOOK_PREFIX = "hook contract: "

IGNORED = shutil.ignore_patterns(".git", "__pycache__", "*.pyc")

# The O-01 allow-by-default guard as delivered at the O-01 merge (e9083a7): valid
# payloads are allowed (exit 0), malformed input is denied, and NO rule ever fires.
# Rows H3 replace scripts/loop_guard.py with this source so check 18's semantic gate
# has rule-2 block fixtures it cannot satisfy (non-vacuous proof).
O_01_ALLOW_GUARD_SRC = '''#!/usr/bin/env python3
"""Allow-by-default read-only PreToolUse guard (O-01 walking skeleton).

CLI:
  loop_guard.py --status              print the active banner, exit 0
  loop_guard.py                       read one PreToolUse JSON payload on stdin:
                                        valid   -> exit 0, no stdout (allow)
                                        malformed -> exit 2, stderr 'loop_guard: malformed input: <reason>'
No rule blocks yet (O-02..O-05 add them). Never writes state; read-only over the payload.
"""
import json
import sys
from typing import Dict, Optional

GUARD_NAME = "loop_guard"
REQUIRED_TOOLS = ("Bash", "Write", "Edit")          # the wired matcher surface (J-1)

def main() -> int:
    if len(sys.argv) == 2 and sys.argv[1] == "--status":
        print(f"{GUARD_NAME} active; allow-by-default; rules: none")
        return 0
    if len(sys.argv) != 1:
        print(f"{GUARD_NAME}: usage: loop_guard.py [--status]", file=sys.stderr)
        return 2
    payload = sys.stdin.read()
    if not _is_valid_payload(payload):
        print(f"{GUARD_NAME}: malformed input: not a valid PreToolUse JSON object", file=sys.stderr)
        return 2                                   # deny, safe default (DP6)
    return 0                                        # allow, silent

def _is_valid_payload(raw: str) -> bool:
    """True iff raw is a JSON object with a non-empty str 'tool_name' and a dict 'tool_input'."""
    try:
        obj = json.loads(raw)
    except (ValueError, RecursionError):
        return False
    return (isinstance(obj, dict)
            and isinstance(obj.get("tool_name"), str) and len(obj["tool_name"]) > 0
            and isinstance(obj.get("tool_input"), dict))

if __name__ == "__main__":
    sys.exit(main())
'''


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


def _disable_pycache(guard_src: str) -> str:
    """Return `guard_src` with `_staged_has_pycache` reduced to `return False`
    (rule 3 disabled; home-path stays functional). When the function is absent
    (a guard without rule 3) the source is returned unchanged.

    Validates:  guard_src -> the text of scripts/loop_guard.py
    Fails with: never raises
    Invariants: pure; only replaces the `_staged_has_pycache` function body
    """
    lines = guard_src.split("\n")
    out: List[str] = []
    i = 0
    replaced = False
    while i < len(lines):
        if not replaced and lines[i].startswith("def _staged_has_pycache("):
            j = i + 1
            while j < len(lines) and not lines[j].startswith("def "):
                j += 1
            out.append("def _staged_has_pycache(cwd: str) -> bool:")
            out.append("    return False")
            out.append("")
            i = j
            replaced = True
            continue
        out.append(lines[i])
        i += 1
    return "\n".join(out)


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
    elif row == "T4":
        p = copy / SKILL_REL
        if p.is_file():
            p.write_text(p.read_text(encoding="utf-8").replace("home-directory", "homedirectory"),
                         encoding="utf-8")
    elif row == "H1":
        p = copy / FIXTURES_REL / B_HOME_ARGV
        if p.is_file():
            data = json.loads(p.read_text(encoding="utf-8"))
            data["expected"] = "allow"
            p.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    elif row == "H2":
        p = copy / WIRED_RUNNER
        if p.is_file():
            p.unlink()
    elif row == "H3":
        (copy / GUARD_REL).write_text(O_01_ALLOW_GUARD_SRC, encoding="utf-8")
    elif row == "P1":
        p = copy / FIXTURES_REL / B_PYCACHE
        if p.is_file():
            p.unlink()
    elif row == "P2":
        p = copy / FIXTURES_REL / B_PYCACHE
        if p.is_file():
            data = json.loads(p.read_text(encoding="utf-8"))
            data["expected"] = "allow"
            p.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    elif row == "P3":
        p = copy / GUARD_REL
        if p.is_file():
            p.write_text(_disable_pycache(p.read_text(encoding="utf-8")), encoding="utf-8")
    elif row == "T5":
        p = copy / SKILL_REL
        if p.is_file():
            lines = p.read_text(encoding="utf-8").split("\n")
            for idx, line in enumerate(lines):
                if "scripts/loop_guard.py" in line and "scripts/__pycache__" in line:
                    lines[idx] = re.sub(r"scripts/__pycache__(?![A-Za-z0-9_/])",
                                        "scripts/__pycache_-off", line, count=1)
                    break
            p.write_text("\n".join(lines), encoding="utf-8")
    elif row == "T6":
        p = copy / SKILL_REL
        if p.is_file():
            lines = p.read_text(encoding="utf-8").split("\n")
            for idx, line in enumerate(lines):
                if "scripts/loop_guard.py" in line and "scripts/__pycache__" in line:
                    lines[idx] = line.replace("scripts/loop_guard.py", "loop_guard")
                    break
            p.write_text("\n".join(lines), encoding="utf-8")


ROWS: Dict[str, Tuple[str, List[str]]] = {}
ROWS["B0"] = ("baseline", [])
ROWS["S1"] = ("fixture expected flipped to block", ["self-test gate"])
ROWS["S2"] = ("guard exits 2 on a valid payload", ["self-test gate"])
ROWS["T1"] = ("Write dropped from the matcher", ["does not cover 'Write'"])
ROWS["T2"] = ("loop_guard dropped from the skill Forbidden section",
              ["loop skill does not name the hook"])
ROWS["T3"] = ("README hook section (disable path) removed",
              ["README hook section missing", "disable path missing"])
ROWS["T4"] = ("home-directory dropped from the skill Forbidden section",
              ["loop skill does not name the home-path rule"])
ROWS["H1"] = ("B-home-path-argv expected flipped to allow", ["self-test gate"])
ROWS["H2"] = ("wired runner deleted", ["wired_hook_homepath"])
ROWS["H3"] = ("guard replaced with the O-01 allow-by-default guard", ["self-test gate"])
ROWS["P1"] = ("B-pycache-staged fixture deleted", ["self-test gate"])
ROWS["P2"] = ("B-pycache-staged expected flipped to allow", ["self-test gate"])
ROWS["P3"] = ("guard _staged_has_pycache disabled (home-path functional)", ["self-test gate"])
ROWS["T5"] = ("scripts/__pycache__ removed from the enforced-hook skill line",
              ["loop skill does not name the pycache rule"])
ROWS["T6"] = ("scripts/loop_guard.py reduced to loop_guard on the enforced-hook line",
              ["loop skill does not name the pycache rule"])

ROW_ORDER = ("B0", "S1", "S2", "T1", "T2", "T3", "T4", "H1", "H2", "H3",
             "P1", "P2", "P3", "T5", "T6")


def check(trial: Path) -> Tuple[int, str]:
    """Run lint on the mutated copy; return (lint exit, first hook-contract line)."""
    code, out = _run_lint(trial / "scripts" / "lint_plugin.py", trial, trial.parent)
    return code, _first_hook_line(out)


def run_row(repo: Path, trial: Path, row: str) -> str:
    """Copy `repo` to `trial`, apply `row`, lint the copy; return 'ok' or 'FAILED <detail>'.

    Validates:  row -> a ROW_ORDER id; trial -> a path under the private scratch
    Fails with: copy or mutation OSError / shutil.Error -> 'FAILED setup (<type>)'
    Invariants: the copy is removed on every exit path; never writes to repo
    """
    try:
        shutil.copytree(repo, trial, ignore=IGNORED)
        mutate(repo, trial, row)
        code, hook = check(trial)
        if row == "B0":
            artifacts = ((trial / HOOKS_REL).is_file()
                         and (trial / GUARD_REL).is_file()
                         and (trial / HARNESS_REL).is_file()
                         and (trial / WIRED_RUNNER).is_file()
                         and (trial / PYCACHE_RUNNER).is_file()
                         and all((trial / FIXTURES_REL / n).is_file() for n in ALLOW_FIXTURES))
            if code == 0 and artifacts:
                return "ok"
            return (f"FAILED baseline copy must be green and seed the artifacts: lint exit "
                    f"{code}, artifacts present: {artifacts}; got: {hook or '(none)'}")
        _, expects = ROWS[row]
        if code == 1 and check_message(hook, expects):
            return "ok"
        return (f"FAILED (lint exit {code}; expected exit 1 with a 'hook contract: ' line "
                f"naming {expects}); got: {hook or '(none)'}")
    except OSError as error:
        return f"FAILED setup ({type(error).__name__})"
    finally:
        shutil.rmtree(trial, ignore_errors=True)


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: mut_hook_contract.py <repo> <scratch>", file=sys.stderr)
        return 2
    repo = Path(sys.argv[1]).resolve()
    scratch = Path(sys.argv[2]).resolve()
    if not repo.is_dir():
        print("FAILED repo <repo> is not a directory", file=sys.stderr)
        return 1
    if scratch.is_relative_to(repo):
        print("FAILED scratch must be outside the repo", file=sys.stderr)
        return 1

    ok, failed = 0, 0
    try:
        scratch.mkdir(parents=True, exist_ok=True)
        # One private directory for every trial copy, removed on every exit path.
        with tempfile.TemporaryDirectory(prefix="hook-mut-", dir=str(scratch)) as tmp:
            for row in ROW_ORDER:
                detail = run_row(repo, Path(tmp) / row, row)
                if detail == "ok":
                    ok += 1
                else:
                    failed += 1
                print(f"{row}: {detail}")
    except OSError as error:
        print(f"FAILED scratch setup or cleanup: {type(error).__name__}", file=sys.stderr)
        return 1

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