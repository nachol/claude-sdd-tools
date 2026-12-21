#!/usr/bin/env python3
"""Read-only PreToolUse guard: rule 2 (home-path) live; rules 1/3/4 pending (O-03..O-05).

CLI:
  loop_guard.py --status              print the active banner, exit 0
  loop_guard.py                       read one PreToolUse JSON payload on stdin:
                                        no rule match   -> exit 0, no stdout (allow)
                                        rule 2 match    -> exit 2, stderr 'loop_guard: blocked: home-path'
                                        malformed input -> exit 2, stderr 'loop_guard: malformed input: <reason>'
Rule 2 (home-path, J-1/J-3/J-4): a home-directory absolute path or $HOME-prefixed token in the
command/argv text or in a Write/Edit path/content blocks; for a git `commit` command whose payload
carries a `cwd`, the staged content (git diff --cached) is scanned too. Never writes state; the only
external read is one read-only `git diff --cached` subprocess (bounded, GIT_TIMEOUT_S). Best-effort:
relative/symlink indirection is out of scope (Q-3); an uninspectable repo never false-blocks.
"""
import json
import os
import re
import subprocess
import sys
from typing import Dict, Optional

GUARD_NAME = "loop_guard"
REQUIRED_TOOLS = ("Bash", "Write", "Edit")          # the wired matcher surface (J-1)

RULES = ("home-path",)                               # rule 2; O-03/O-04/O-05 append

# Q-3: absolute home paths (/home/<user>, /root) and exact $HOME-prefixed tokens; a leading
# path-element char (letter/digit/._/) makes the position relative -> not flagged; the +/-
# diff-line prefixes and whitespace / quote / '=' boundaries are allowed so a cached-diff
# line carrying a home path is caught (J-1).
HOME_PATH_RE = re.compile(
    r"(?<![A-Za-z0-9._/])"
    r"(?:\$HOME(?:/|$)|/(?:home/[A-Za-z0-9._~+-]+|root(?:/|$)))"
)

# Commit-causing Bash command: `git … commit` with an optional flag run, each flag possibly
# taking a value (`git -q commit`, `git -C <path> commit`, `git -c <k=v> commit`) (J-4, review
# fix). Triggers the staged-content scan only when the payload carries a cwd (J-5).
GIT_COMMIT_RE = re.compile(
    r"(?:^|[\s;&|])(?:git|git\.exe)(?:\s+-[^\s]+(?:\s+[^\s]+)?)*\s+commit(?:\s|$)", re.IGNORECASE
)

GIT_TIMEOUT_S = 5                                       # DP5: bounded git read
GIT_DIFF_ARGS = ("diff", "--cached", "--no-color", "--no-ext-diff", "--no-textconv")


def _parse_payload(raw: str) -> Optional[dict]:
    """Return the validated PreToolUse payload dict, or None if malformed (O-01 J-3)."""
    try:
        obj = json.loads(raw)
    except (ValueError, RecursionError):
        return None
    if not (isinstance(obj, dict)
            and isinstance(obj.get("tool_name"), str) and len(obj["tool_name"]) > 0
            and isinstance(obj.get("tool_input"), dict)):
        return None
    return obj


def _is_valid_payload(raw: str) -> bool:
    """Kept for O-01 compatibility; True iff `_parse_payload(raw)` is not None."""
    return _parse_payload(raw) is not None


def _home_path_in(text: str) -> bool:
    """True iff `text` carries a home-directory absolute path token (argv/content scan)."""
    return HOME_PATH_RE.search(text) is not None


def _staged_has_home_path(cwd: str) -> bool:
    """True iff the repo at `cwd` has staged content whose cached-diff text carries a home
    path. Not a git repo / git unavailable / git error / timeout -> False (best-effort,
    never false-blocks on an uninspectable repo, map §2.4; J-3).
    """
    if not os.path.isdir(cwd):
        return False
    try:
        done = subprocess.run(
            ["git", "-C", cwd, *GIT_DIFF_ARGS],
            capture_output=True, timeout=GIT_TIMEOUT_S,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    if done.returncode != 0:
        return False
    out = done.stdout.decode("utf-8", errors="replace")
    return _home_path_in(out)


def _blocking_rule(payload: dict) -> Optional[str]:
    """Return the rule name to block this payload for, else None (allow). Order matters:
    on any argv/content hit the guard blocks without touching git; the staged scan runs
    only for a commit-causing Bash command whose payload carries a non-empty `cwd` (J-5).
    """
    tool = payload.get("tool_name")
    ti = payload.get("tool_input")
    if not isinstance(ti, dict):
        return None                                     # unreachable (validated)
    if tool == "Bash":
        command = ti.get("command")
        if isinstance(command, str) and _home_path_in(command):
            return "home-path"
        cwd = payload.get("cwd")
        if (isinstance(command, str) and GIT_COMMIT_RE.search(command)
                and isinstance(cwd, str) and cwd
                and _staged_has_home_path(cwd)):
            return "home-path"
        return None
    if tool in ("Write", "Edit"):
        fields = (ti.get("file_path"), ti.get("content"),
                  ti.get("old_string"), ti.get("new_string"))
        if any(isinstance(v, str) and _home_path_in(v) for v in fields):
            return "home-path"
    return None


def main() -> int:
    if len(sys.argv) == 2 and sys.argv[1] == "--status":
        print(f"{GUARD_NAME} active; allow-by-default; rules: {', '.join(RULES)}")
        return 0
    if len(sys.argv) != 1:
        print(f"{GUARD_NAME}: usage: loop_guard.py [--status]", file=sys.stderr)
        return 2
    payload = sys.stdin.read()
    obj = _parse_payload(payload)
    if obj is None:
        print(f"{GUARD_NAME}: malformed input: not a valid PreToolUse JSON object", file=sys.stderr)
        return 2                                        # deny on malformed, safe default (DP6)
    rule = _blocking_rule(obj)
    if rule:
        print(f"{GUARD_NAME}: blocked: {rule}", file=sys.stderr)
        return 2
    return 0                                             # allow, silent


if __name__ == "__main__":
    sys.exit(main())
