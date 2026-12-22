#!/usr/bin/env python3
"""Read-only PreToolUse guard: rules 2/3 (home-path, pycache) live; rules 1/4 pending (O-04..O-05).

CLI:
  loop_guard.py --status              print the active banner, exit 0
  loop_guard.py                       read one PreToolUse JSON payload on stdin:
                                        no rule match   -> exit 0, no stdout (allow)
                                        rule 2 match    -> exit 2, stderr 'loop_guard: blocked: home-path'
                                        rule 3 match    -> exit 2, stderr 'loop_guard: blocked: pycache'
                                        malformed input -> exit 2, stderr 'loop_guard: malformed input: <reason>'
Rules 2/3 (J-1/J-2): rule 2 blocks a home-directory absolute path or $HOME-prefixed token in the
command/argv text or in a Write/Edit path/content, plus the staged content (git diff --cached) of a
git `commit` command whose payload carries a `cwd`; rule 3 blocks a git `commit` whose payload cwd's
index occupies the root scripts/__pycache__ path or a slash-delimited descendant (git ls-files
--cached --full-name -z -- ':(top,literal)scripts/__pycache__'). Never writes state; the only external
reads are the two bounded read-only git subprocesses (GIT_TIMEOUT_S each). Best-effort:
relative/symlink indirection is out of scope (Q-3); an uninspectable repo never false-blocks.
"""
import json
import os
import re
import subprocess
import sys
from typing import Optional, Tuple

GUARD_NAME = "loop_guard"
REQUIRED_TOOLS = ("Bash", "Write", "Edit")          # the wired matcher surface (J-1)

RULES = ("home-path", "pycache")                     # rules 2/3; O-04/O-05 append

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
GIT_INDEX_ARGS = ("ls-files", "--cached", "--full-name", "-z", "--",
                  ":(top,literal)scripts/__pycache__")
PYCACHE_PATH = b"scripts/__pycache__"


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


def _read_staged(cwd: str, args: Tuple[str, ...]) -> Optional[bytes]:
    """Run one fixed read-only Git argv at the payload `cwd`; return the raw stdout bytes,
    or None when the repo is uninspectable (missing cwd, git unavailable/error, timeout).
    A successful empty read is b""; a nonzero exit or timeout discards any partial stdout
    (no match). Shared by the home-path cached-diff read and the pycache index read (O-03
    J-1/J-2); internal, `args` is one of the two declared tuples.

    Validates:  none - internal, cwd type/non-emptiness validated by _blocking_rule;
                args are the two internal fixed tuples (GIT_DIFF_ARGS/GIT_INDEX_ARGS);
                directory existence checked before Git
    Fails with: nonexistent cwd, OSError, subprocess.TimeoutExpired or nonzero Git exit ->
                None (delivered best-effort no-match policy, partial stdout discarded);
                success -> raw stdout bytes
    Invariants: at most one read-only Git subprocess per call, timeout GIT_TIMEOUT_S,
                no retries/shell; never forwards dependency output; cached diff disables
                both external diff and textconv; never substitutes the process cwd
    """
    if not os.path.isdir(cwd):
        return None
    if args not in (GIT_DIFF_ARGS, GIT_INDEX_ARGS):
        return None                                  # internal: only the two fixed tuples
    try:
        done = subprocess.run(
            ["git", "-C", cwd, *args],
            capture_output=True, timeout=GIT_TIMEOUT_S,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if done.returncode != 0:
        return None
    return done.stdout


def _staged_has_home_path(cwd: str) -> bool:
    """True iff the repo at `cwd` has staged content whose cached-diff text carries a home
    path. Not a git repo / git unavailable / git error / timeout -> False (best-effort,
    never false-blocks on an uninspectable repo, map §2.4; J-3). Keeps the O-02 cached-diff
    detection (UTF-8 replacement decoding + HOME_PATH_RE) through the shared bounded read;
    GIT_DIFF_ARGS retains --no-textconv (D-8).

    Validates:  none - internal, inputs validated by _blocking_rule
    Fails with: unavailable read -> False; successful read -> declared boolean match
    Invariants: uses shared _read_staged only; O-02 home-path semantics unchanged
    """
    out = _read_staged(cwd, GIT_DIFF_ARGS)
    if out is None:
        return False
    return _home_path_in(out.decode("utf-8", errors="replace"))


def _staged_has_pycache(cwd: str) -> bool:
    """True iff the index at `cwd` occupies the root scripts/__pycache__ path or a
    slash-delimited descendant (rule 3, J-1): an index path name exactly equal to
    b'scripts/__pycache__' or starting with b'scripts/__pycache__/' blocks; near-matches
    (scripts/__pycache__.py, scripts/__pycache__suffix/, other/scripts/__pycache__/, a
    staged deletion absent from the index) do not. Never consults the worktree filesystem
    as a substitute for index presence; a failed read -> False (best-effort, map §2.4).

    Validates:  none - internal, inputs validated by _blocking_rule
    Fails with: unavailable read -> False; successful read -> declared boolean match
    Invariants: uses shared _read_staged only; root-relative NUL-separated index paths and
                exact slash boundary; no git quote decoding; independent of the home-path read
    """
    out = _read_staged(cwd, GIT_INDEX_ARGS)
    if out is None:
        return False
    for name in out.split(b"\x00"):
        if name == PYCACHE_PATH or name.startswith(PYCACHE_PATH + b"/"):
            return True
    return False


def _blocking_rule(payload: dict) -> Optional[str]:
    """Return the rule name to block this payload for, else None (allow). Order matters:
    on any argv/content hit the guard blocks without touching git; the staged scans run
    only for a commit-causing Bash command whose payload carries a non-empty `cwd` (J-5),
    home-path first and then pycache. The two staged reads are independent (O-03 J-2): a
    home-path match wins and the pycache read is skipped; a home-path read failure (no
    match) never suppresses the pycache read.

    Validates:  none - internal, envelope validated by main; optional command/cwd fields
                inspected with delivered type guards before use
    Fails with: rule match -> home-path or pycache; otherwise None
    Invariants: unchanged O-02 trigger/argv/Write/Edit behavior; at most two staged reads
                per recognized commit, ordered home-path first and skipped after a
                home-path hit; no reads on other calls; no command-parser expansion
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
                and isinstance(cwd, str) and cwd):
            if _staged_has_home_path(cwd):
                return "home-path"
            if _staged_has_pycache(cwd):
                return "pycache"
        return None
    if tool in ("Write", "Edit"):
        fields = (ti.get("file_path"), ti.get("content"),
                  ti.get("old_string"), ti.get("new_string"))
        if any(isinstance(v, str) and _home_path_in(v) for v in fields):
            return "home-path"
    return None


def main() -> int:
    """Keep the hook/CLI boundary; report home-path or pycache, never offending data.

    Validates:  stdin -> delivered JSON-object/tool_name/tool_input rules; command -> str
                before matching; cwd -> non-empty str before staged reads; --status -> sole
                recognized argument; other tool fields retain O-02 validation/ignore behavior
    Fails with: malformed envelope -> exit 2 and delivered malformed-input reason; invalid
                argv -> exit 2 usage; rule hit -> exit 2 and exactly one home-path/pycache
                reason line; no hit -> exit 0 with empty stdout/stderr
    Invariants: no mutation of payload/index/tree; no guarded command execution; home-path
                precedence; status prints the exact declared banner; no sensitive path output
    """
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
