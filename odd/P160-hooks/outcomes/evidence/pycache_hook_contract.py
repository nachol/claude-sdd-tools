#!/usr/bin/env python3
"""Edge-runner for the O-03 pycache rule (index-state / boundary / read-safety rows).

CLI:
  python3 -I -B pycache_hook_contract.py <repo> <scratch> <--core|--full>

Drives the REAL guard (scripts/loop_guard.py, subprocess-only, never imported) with
realistic PreToolUse payloads against throwaway git repos built under <scratch>. It
covers the AC-named edge rows of odd/P160-hooks/outcomes/O-03-pycache-rule.md:

  --core (fast, deterministic, lint-gated by check 18):
    nested-cwd       a commit whose payload cwd is a sibling dir of root scripts/ (not
                     under it) still blocks a staged cache (root-anchored listing)
    home-precedence  both staged rule violations -> the home-path reason wins and the
                     cache read never runs
    no-scan          git status / git add -A / Write and Edit payloads / commit with absent,
                     empty or non-string cwd -> no staged read at all, rule 3 allows
    read-independence  a FAILED home-path read does not suppress the cache read: a
                     staged cache still blocks (pycache)
    read-failures    a failing cache read (fast nonzero exit with partial stdout; a
                     missing git executable) on a clean commit -> no match, no raw
                     dependency stderr (--full also adds a simulated 5s timeout)
    textconv-inert   a textconv-configured repo with a staged home path still blocks
                     home-path and the configured converter program is never spawned
  --full additionally runs the slow simulated-5s-timeout row and the remaining
    index-state rows:
    nested-cache     a deeper descendant of scripts/__pycache__/ staged -> blocks
    tracked-cache    an unchanged cache entry tracked in HEAD + an unrelated staged
                     clean change -> blocks
    untracked-cache  a cache file present only in the worktree -> allows
    deleted-cache    a tracked cache entry removed from the index (staged deletion,
                     file stays on disk) -> allows
    content-only     staged text that merely mentions the forbidden path -> allows
    commit-flags     `git -c key=value commit` and `git -C . commit` -> block
    cwd-boundary     a command-level -C to another dir or a different process launch
                     dir never replaces the payload-cwd index -> block
    read-commands    only the two declared read commands ever run, exactly once each,
                     with the fixed argv (no retries)
    nonexistent-cwd  a payload cwd naming a NONEXISTENT directory allows and runs no
                     staged read (`_read_staged`'s isdir short-circuit -> no match)
    non-repo-cwd     a payload cwd in an existing directory outside any repository: both
                     reads run once, git fails, and the commit is allowed
    exact-cache-path an index entry exactly `scripts/__pycache__` blocks via the
                     exact-path branch of the pycache match
    invalid-utf8     staged bytes that are not valid UTF-8 exercise the home-path
                     read's replacement decode (guard allows, never crashes)

Private PATH proxies observe the guard's git argv and delegate normal reads to a
pre-resolved real git; they can simulate a missing executable, a nonzero exit with
partial stdout, or a five-second timeout. Fixture-setup git calls are separate
(real git, bounded at 30s) and excluded from guard-read observations. Every guard
call is a bounded subprocess that must leave every file under the private scratch
unchanged, and every observed row pins the exact number of git reads; stdout is machine-independent (row names only).

Contract (card section 5):
  pycache_hook_contract.py.main(repo, scratch, mode)
    Validates:  repo -> existing directory with scripts/loop_guard.py; scratch ->
                writable directory outside the source repo; mode -> exactly
                '--core' or '--full'
    Fails with: wrong CLI arity or unknown mode -> exit 2; invalid paths/setup/
                dependency failure or assertion mismatch -> named 'FAILED' and exit 1
                ('pycache-core: FAILED ...' in --core, 'pycache: FAILED ...' in
                --full); never a false ok
    Invariants: --core runs only the declared fast subset (no simulated 5s timeout);
                --full runs the complete set incl. the slow timeout row; never imports
                the guard or runs the guarded command; all writes stay under private
                scratch copies/sandboxes with guaranteed cleanup; bounded subprocesses;
                machine-independent output; the source repo HEAD/index/tree are untouched
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

GUARD_REL = Path("scripts") / "loop_guard.py"
GIT_TIMEOUT_SETUP_S = 30                       # fixture-setup git calls (DP5)
OUTER_TIMEOUT_S = 15                           # generous bound for the slow timeout row
TIMEOUT_SLEEP_S = 5.2                          # > GIT_TIMEOUT_S so the guard times out
CORE_ROWS = ("nested-cwd", "home-precedence", "no-scan", "read-independence",
             "read-failures", "textconv-inert")
FULL_ROWS = CORE_ROWS + ("nested-cache", "tracked-cache", "untracked-cache",
                         "deleted-cache", "content-only", "commit-flags",
                         "cwd-boundary", "read-commands",
                         "nonexistent-cwd", "non-repo-cwd", "exact-cache-path",
                         "invalid-utf8")
# Partial stdout of a failed read. Each one would match its rule if the guard used it,
# so a guard that keeps partial output fails the row (AC-4).
PARTIAL_INDEX = "scripts/__pycache__/partial.pyc\0"
PARTIAL_DIFF = "+/home/" + "alice" + "/partial\n"
# Files the runner's own proxy and converter write during a guard call.
OWN_WRITES = ("observe-", "textconv-marker")
# ROW_FUNCS is defined after the row functions below; `main()` resolves it then.

# The private PATH proxy for Git: observes argv, can simulate a missing executable
# (non-executable/no git on PATH is handled separately), a nonzero exit with partial
# stdout, or a >5s timeout, and otherwise delegates to a pre-resolved real git.
PROXY_SRC = r'''#!/usr/bin/env python3
import json, os, sys
cfg_path = os.environ.get("LG_PROXY_CFG", "")
try:
    with open(cfg_path, encoding="utf-8") as f:
        cfg = json.load(f)
except Exception:
    cfg = {}
observe = cfg.get("observe", "")
if observe:
    try:
        with open(observe, "a", encoding="utf-8") as f:
            f.write(json.dumps(sys.argv[1:]) + "\n")
    except Exception:
        pass
argv = sys.argv[1:]
is_ls = ("ls-files" in argv) and ("--cached" in argv) and ("--full-name" in argv)
is_diff = ("diff" in argv) and ("--cached" in argv) and ("--no-textconv" in argv)
mode = None
if is_ls:
    mode = cfg.get("fail_ls", "delegate")
elif is_diff:
    mode = cfg.get("fail_diff", "delegate")
if mode == "nonzero":
    sys.stdout.write(cfg.get("partial", ""))
    sys.exit(7)
if mode == "timeout":
    import time
    sys.stdout.write(cfg.get("partial", ""))
    sys.stdout.flush()
    time.sleep(cfg.get("sleep", 5.2))
    sys.exit(0)
real_git = cfg.get("real_git", "")
if real_git:
    os.execv(real_git, [real_git] + argv)
sys.exit(127)
'''

TEXTCONV_CONVERTER = '''#!/usr/bin/env python3
import sys
with open({marker!r}, "w", encoding="utf-8") as f:
    f.write("spawned\\n")
sys.stdout.write(sys.stdin.read())
'''

REAL_GIT: Optional[str] = None                 # pre-resolved real git (set in main)
WORK: Optional[Path] = None                    # private scratch directory (set in main)


class GuardWrote(Exception):
    """The guard changed a file under the private scratch directory."""


def _git(sandbox: Path, *args: str) -> int:
    """Run real git in `sandbox` (fixture setup); return exit code (bounded)."""
    try:
        done = subprocess.run([REAL_GIT, "-C", str(sandbox), *args],
                              capture_output=True, timeout=GIT_TIMEOUT_SETUP_S)
    except (OSError, subprocess.TimeoutExpired):
        return -1
    return done.returncode


def _build_sandbox(scratch: Path, name: str, staged: Optional[Dict[str, str]] = None,
                   commit: bool = False, post_write: Optional[Dict[str, str]] = None,
                   rm_cached: Optional[List[str]] = None) -> Optional[Path]:
    """Throwaway git repo under <scratch> with the requested index/worktree state.

    Order matters: `staged` files are written and `git add`ed first (they end up in
    the index, `-f` so a global gitignore cannot skip them); `post_write` files are written AFTER the add, so they are genuinely
    present in the worktree but NOT in the index (untracked on disk). A `commit` then
    records only the staged files to HEAD, leaving `post_write` files untracked.

    Validates:  staged/post_write rels are contained under the sandbox (no '..', no
                leading '/')
    Fails with: never raises; git init/config/add/commit/rm failure, git unavailable
                or timeout -> None (caller reports a sandbox-prep FAILED)
    Invariants: writes only under the temp sandbox it deletes on failure; every git
                call is a bounded real-git subprocess (excluded from guard-read
                observations); never touches the working tree
    """
    sandbox: Optional[Path] = None
    try:
        sandbox = Path(tempfile.mkdtemp(prefix=f"{name}-", dir=str(scratch)))
    except OSError:
        return None
    try:
        for args in (("init", "-q"),
                     ("config", "user.name", "pycache edge"),
                     ("config", "user.email", "edge@example.invalid")):
            if _git(sandbox, *args) != 0:
                shutil.rmtree(sandbox, ignore_errors=True)
                return None
        for rel, content in (staged or {}).items():
            target = (sandbox / rel).resolve()
            if not target.is_relative_to(sandbox.resolve()):
                shutil.rmtree(sandbox, ignore_errors=True)
                return None
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        if staged and _git(sandbox, "add", "-A", "-f") != 0:
            shutil.rmtree(sandbox, ignore_errors=True)
            return None
        for rel, content in (post_write or {}).items():
            target = (sandbox / rel).resolve()
            if not target.is_relative_to(sandbox.resolve()):
                shutil.rmtree(sandbox, ignore_errors=True)
                return None
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        if commit and _git(sandbox, "commit", "-q", "-m", "initial") != 0:
            shutil.rmtree(sandbox, ignore_errors=True)
            return None
        if rm_cached:
            for rel in rm_cached:
                if _git(sandbox, "rm", "--cached", "-q", "--", rel) != 0:
                    shutil.rmtree(sandbox, ignore_errors=True)
                    return None
        return sandbox
    except (OSError, subprocess.TimeoutExpired, UnicodeError):
        shutil.rmtree(sandbox, ignore_errors=True)
        return None


def _setup_proxy(scratch: Path) -> Path:
    """Write the private git proxy into <scratch>/proxy-bin; return the dir."""
    pdir = scratch / "proxy-bin"
    pdir.mkdir(parents=True, exist_ok=True)
    proxy = pdir / "git"
    proxy.write_text(PROXY_SRC, encoding="utf-8")
    os.chmod(proxy, 0o755)
    return pdir


def _cfg(scratch: Path, name: str, fail_ls: str = "delegate",
         fail_diff: str = "delegate", partial: str = "") -> Tuple[Path, Path]:
    """Write one proxy config; return (config path, observation path).

    The observation path is truncated so each row starts from an empty log."""
    cfg_path = scratch / f"cfg-{name}.json"
    observe_path = scratch / f"observe-{name}.json"
    if observe_path.exists():
        observe_path.unlink()
    cfg_path.write_text(json.dumps({
        "real_git": REAL_GIT, "observe": str(observe_path),
        "fail_ls": fail_ls, "fail_diff": fail_diff,
        "partial": partial, "sleep": TIMEOUT_SLEEP_S,
    }), encoding="utf-8")
    return cfg_path, observe_path


def _payload(cwd: object = None, command: Optional[str] = None, tool: str = "Bash",
             file_path: Optional[str] = None, include_cwd: bool = True,
             extra: Optional[Dict[str, str]] = None) -> str:
    """A realistic PreToolUse payload. `cwd` may be a str, '' or a non-string
    (e.g. 42) to exercise the absent/empty/non-string cwd gates. `extra` adds the
    content fields of a Write or Edit call."""
    ti: Dict[str, object] = dict(extra or {})
    if command is not None:
        ti["command"] = command
    if file_path is not None:
        ti["file_path"] = file_path
    data: Dict[str, object] = {"tool_name": tool, "tool_input": ti}
    if include_cwd:
        data["cwd"] = cwd
    return json.dumps(data, sort_keys=True)


def _snapshot() -> Dict[str, str]:
    """Path -> type, mode and content hash of everything under WORK (each sandbox, its
    index and .git included), except the files the proxy and the converter write."""
    state: Dict[str, str] = {}
    for base, dirs, files in os.walk(str(WORK)):
        for name in dirs + files:
            if name.startswith(OWN_WRITES):
                continue
            path = os.path.join(base, name)
            info = os.lstat(path)
            digest = ""
            if name in files and not os.path.islink(path):
                with open(path, "rb") as f:
                    digest = hashlib.sha256(f.read()).hexdigest()
            state[path] = f"{info.st_mode:o} {digest}"
    return state


def _run_guard(guard: Path, payload: str, cwd: Path,
               proxy_dir: Optional[Path] = None, cfg_path: Optional[Path] = None,
               timeout: int = OUTER_TIMEOUT_S) -> Tuple[int, str, str]:
    """Drive the guard via subprocess; return (exit, stdout, stderr).

    With `proxy_dir`/`cfg_path`, PATH points at the private git proxy so guard reads
    are observed / simulated. Never imports the guard; never runs the guarded command.
    Raises GuardWrote when the call changes anything under the private scratch."""
    env = None
    if proxy_dir is not None:
        env = dict(os.environ)
        env["PATH"] = str(proxy_dir) + os.pathsep + env.get("PATH", "")
        if cfg_path is not None:
            env["LG_PROXY_CFG"] = str(cfg_path)
    before = _snapshot()
    try:
        done = subprocess.run(
            [sys.executable, "-I", "-B", str(guard)],
            input=payload.encode("utf-8"), capture_output=True,
            cwd=str(cwd), timeout=timeout, env=env,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        return -1, "", type(error).__name__
    if _snapshot() != before:
        raise GuardWrote
    return (done.returncode,
            done.stdout.decode("utf-8", errors="replace"),
            done.stderr.decode("utf-8", errors="replace"))


def _run_guard_no_git(guard: Path, payload: str, cwd: Path, no_git_dir: Path) -> Tuple[int, str, str]:
    """Drive the guard with a PATH that cannot find git (simulated missing executable)."""
    env = dict(os.environ)
    env["PATH"] = str(no_git_dir)
    try:
        done = subprocess.run(
            [sys.executable, "-I", "-B", str(guard)],
            input=payload.encode("utf-8"), capture_output=True,
            cwd=str(cwd), timeout=OUTER_TIMEOUT_S, env=env,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        return -1, "", type(error).__name__
    return (done.returncode,
            done.stdout.decode("utf-8", errors="replace"),
            done.stderr.decode("utf-8", errors="replace"))


def _is_diff(argv: List[str]) -> bool:
    return ("diff" in argv) and ("--cached" in argv) and ("--no-textconv" in argv)


def _is_ls(argv: List[str]) -> bool:
    return ("ls-files" in argv) and ("--cached" in argv) and ("--full-name" in argv)


def _read_obs(observe_path: Path) -> List[List[str]]:
    if not observe_path.exists():
        return []
    out: List[List[str]] = []
    for line in observe_path.read_text(encoding="utf-8").splitlines():
        try:
            parsed = json.loads(line)
        except ValueError:
            continue
        if isinstance(parsed, list):
            out.append([str(x) for x in parsed])
    return out


def _assert_reads(observe_path: Path, *kinds: str) -> str:
    """The guard ran exactly these git reads ('diff', 'ls-files'), in this order: a retry,
    a missing read or any other git call fails."""
    seen = ["diff" if _is_diff(a) else "ls-files" if _is_ls(a) else "other"
            for a in _read_obs(observe_path)]
    if seen != list(kinds):
        return f"FAILED git reads {seen} (expected {list(kinds)})"
    return "ok"


def _assert_block(code: int, out: str, err: str, reason: str) -> str:
    """exit 2 + empty stdout + exact stderr 'loop_guard: blocked: <reason>\\n'."""
    if code != 2:
        return f"FAILED guard exit {code} (expected 2)"
    if out:
        return "FAILED guard printed stdout"
    if err != f"loop_guard: blocked: {reason}\n":
        return f"FAILED stderr is not exactly 'loop_guard: blocked: {reason}'"
    return "ok"


def _assert_allow(code: int, out: str, err: str) -> str:
    """exit 0 + empty stdout/stderr."""
    if code != 0:
        return f"FAILED guard exit {code} (expected 0)"
    if out or err:
        return "FAILED guard printed output"
    return "ok"


# --- Row implementations (all rows take (guard, scratch, proxy_dir, mode)) ---

def row_nested_cwd(guard: Path, scratch: Path, proxy_dir: Path, mode: str) -> str:
    """A payload cwd nested inside the repo in a sibling dir of root scripts/ still
    blocks the staged cache (root-relative index listing)."""
    sandbox = _build_sandbox(scratch, "nested-cwd",
                             staged={"scripts/__pycache__/guard.pyc": "x\n"})
    if sandbox is None:
        return "FAILED sandbox git init/add failed"
    try:
        nested = sandbox / "odd"
        nested.mkdir(exist_ok=True)
        payload = _payload(str(nested), command="git commit -m 'deliver O-03'")
        code, out, err = _run_guard(guard, payload, nested)
        return _assert_block(code, out, err, "pycache")
    finally:
        shutil.rmtree(sandbox, ignore_errors=True)


def row_home_precedence(guard: Path, scratch: Path, proxy_dir: Path, mode: str) -> str:
    """Both staged rule violations: the home-path reason wins and the cache read never
    runs (the proxy observes the one home-path read and nothing else)."""
    sandbox = _build_sandbox(scratch, "home-precedence", staged={
        "odd/evidence/gen-home.txt": ("/home/" + "alice" + "/secret\n"),
        "scripts/__pycache__/guard.pyc": "x\n",
    })
    if sandbox is None:
        return "FAILED sandbox git init/add failed"
    try:
        cfg, obs = _cfg(scratch, "home-precedence")
        payload = _payload(str(sandbox), command="git commit -m 'deliver O-03'")
        code, out, err = _run_guard(guard, payload, sandbox, proxy_dir, cfg)
        res = _assert_block(code, out, err, "home-path")
        if res != "ok":
            return res
        return _assert_reads(obs, "diff")
    finally:
        shutil.rmtree(sandbox, ignore_errors=True)


def row_no_scan(guard: Path, scratch: Path, proxy_dir: Path, mode: str) -> str:
    """git status / git add -A / Write and Edit payloads / commit with absent, empty or
    non-string cwd: no staged read occurs at all and rule 3 allows."""
    sandbox = _build_sandbox(scratch, "no-scan",
                             staged={"scripts/__pycache__/guard.pyc": "x\n"})
    if sandbox is None:
        return "FAILED sandbox git init/add failed"
    try:
        cfg, obs = _cfg(scratch, "no-scan")
        sub_cases = [
            ("status", dict(command="git status", include_cwd=True, cwd=str(sandbox))),
            ("add", dict(command="git add -A", include_cwd=True, cwd=str(sandbox))),
            ("write", dict(tool="Write", file_path="reports/O-03.md",
                           include_cwd=True, cwd=str(sandbox),
                           extra={"content": "clean\n"})),
            ("edit", dict(tool="Edit", file_path="reports/O-03.md",
                          include_cwd=True, cwd=str(sandbox),
                          extra={"old_string": "clean", "new_string": "cleaner"})),
            ("no-cwd", dict(command="git commit -m 'x'", include_cwd=False)),
            ("empty-cwd", dict(command="git commit -m 'x'", include_cwd=True, cwd="")),
            ("nonstr-cwd", dict(command="git commit -m 'x'", include_cwd=True, cwd=42)),
        ]
        for label, kw in sub_cases:
            payload = _payload(**kw)
            code, out, err = _run_guard(guard, payload, sandbox, proxy_dir, cfg)
            if code != 0:
                return f"FAILED {label}: guard exit {code} (expected 0)"
            if out or err:
                return f"FAILED {label}: guard printed output"
        if _read_obs(obs):
            return "FAILED a staged read ran for a non-scan payload"
        return "ok"
    finally:
        shutil.rmtree(sandbox, ignore_errors=True)


def row_read_independence(guard: Path, scratch: Path, proxy_dir: Path, mode: str) -> str:
    """A failed home-path read never suppresses the cache read, and its partial stdout
    (a home path) is discarded: a staged cache still blocks with the pycache reason, and
    each read ran exactly once."""
    sandbox = _build_sandbox(scratch, "read-independence",
                             staged={"scripts/__pycache__/guard.pyc": "x\n"})
    if sandbox is None:
        return "FAILED sandbox git init/add failed"
    try:
        cfg, obs = _cfg(scratch, "read-independence", fail_diff="nonzero",
                        partial=PARTIAL_DIFF)
        payload = _payload(str(sandbox), command="git commit -m 'deliver O-03'")
        code, out, err = _run_guard(guard, payload, sandbox, proxy_dir, cfg)
        res = _assert_block(code, out, err, "pycache")
        if res != "ok":
            return res
        return _assert_reads(obs, "diff", "ls-files")
    finally:
        shutil.rmtree(sandbox, ignore_errors=True)


def row_read_failures(guard: Path, scratch: Path, proxy_dir: Path, mode: str) -> str:
    """A failing cache read (nonzero with partial stdout; missing git executable; in
    --full also a simulated 5s timeout of each read) on a clean commit supplies no match
    and no raw dependency stderr is shown, and no read is retried. The partial stdout
    matches the rule of the failed read, so using it would block."""
    sandbox = _build_sandbox(scratch, "read-failures",
                             staged={"odd/evidence/clean.txt": "clean\n"})
    if sandbox is None:
        return "FAILED sandbox git init/add failed"
    try:
        # (a) nonzero exit with partial stdout on the cache read (fast, both modes)
        cfg, obs = _cfg(scratch, "read-failures", fail_ls="nonzero",
                         partial=PARTIAL_INDEX)
        payload = _payload(str(sandbox), command="git commit -m 'deliver O-03'")
        code, out, err = _run_guard(guard, payload, sandbox, proxy_dir, cfg)
        if code != 0:
            return f"FAILED nonzero-read: guard exit {code} (expected 0)"
        if out or err:
            return "FAILED nonzero-read: guard printed raw dependency output"
        res = _assert_reads(obs, "diff", "ls-files")
        if res != "ok":
            return f"FAILED nonzero-read: {res.removeprefix('FAILED ')}"
        # (b) missing git executable (PATH without git)
        no_git = scratch / "no-git-bin"
        no_git.mkdir(exist_ok=True)
        code2, out2, err2 = _run_guard_no_git(guard, payload, sandbox, no_git)
        if code2 != 0:
            return f"FAILED missing-git: guard exit {code2} (expected 0)"
        if out2 or err2:
            return "FAILED missing-git: guard printed raw dependency output"
        if mode != "--full":
            return "ok"
        # (c) simulated 5s timeout of each read in turn (slow, --full only). The proxy
        # writes partial stdout that would match before it sleeps, so the guard must
        # discard it, must not retry, and must still allow.
        for label, fail, partial in (("cache", {"fail_ls": "timeout"}, PARTIAL_INDEX),
                                     ("home-path", {"fail_diff": "timeout"}, PARTIAL_DIFF)):
            cfg_t, obs_t = _cfg(scratch, f"read-failures-timeout-{label}",
                                partial=partial, **fail)
            start = time.perf_counter()
            code3, out3, err3 = _run_guard(guard, payload, sandbox, proxy_dir, cfg_t)
            elapsed = time.perf_counter() - start
            if code3 != 0:
                return f"FAILED {label} timeout-read: guard exit {code3} (expected 0)"
            if out3 or err3:
                return f"FAILED {label} timeout-read: guard printed raw dependency output"
            res = _assert_reads(obs_t, "diff", "ls-files")
            if res != "ok":
                return f"FAILED {label} timeout-read: {res.removeprefix('FAILED ')}"
            if elapsed < 3.0:
                return f"FAILED {label} timeout-read: the timeout was not exercised"
        return "ok"
    finally:
        shutil.rmtree(sandbox, ignore_errors=True)


def row_textconv_inert(guard: Path, scratch: Path, proxy_dir: Path, mode: str) -> str:
    """A textconv-configured repo with a staged home path still blocks home-path and the
    configured converter program is never spawned (marker file absent after the read)."""
    marker = scratch / "textconv-marker.txt"
    if marker.exists():
        marker.unlink()
    converter = scratch / "textconv-converter.py"
    converter.write_text(TEXTCONV_CONVERTER.format(marker=str(marker)), encoding="utf-8")
    os.chmod(converter, 0o755)
    sandbox = _build_sandbox(scratch, "textconv-inert", staged={
        ".gitattributes": "secret.md diff=marker\n",
        "odd/evidence/secret.md": ("/home/" + "alice" + "/secret\n"),
    })
    if sandbox is None:
        return "FAILED sandbox git init/add failed"
    try:
        if _git(sandbox, "config", "diff.marker.textconv", str(converter)) != 0:
            return "FAILED git config textconv failed"
        payload = _payload(str(sandbox), command="git commit -m 'deliver O-03'")
        code, out, err = _run_guard(guard, payload, sandbox)
        res = _assert_block(code, out, err, "home-path")
        if res != "ok":
            return res
        if marker.exists():
            return "FAILED textconv converter was spawned (marker file present)"
        return "ok"
    finally:
        shutil.rmtree(sandbox, ignore_errors=True)


def row_nested_cache(guard: Path, scratch: Path, proxy_dir: Path, mode: str) -> str:
    """A deeper descendant of scripts/__pycache__/ staged blocks (AC-1)."""
    sandbox = _build_sandbox(scratch, "nested-cache",
                             staged={"scripts/__pycache__/sub/dir/guard.pyc": "x\n"})
    if sandbox is None:
        return "FAILED sandbox git init/add failed"
    try:
        payload = _payload(str(sandbox), command="git commit -m 'deliver O-03'")
        code, out, err = _run_guard(guard, payload, sandbox)
        return _assert_block(code, out, err, "pycache")
    finally:
        shutil.rmtree(sandbox, ignore_errors=True)


def row_tracked_cache(guard: Path, scratch: Path, proxy_dir: Path, mode: str) -> str:
    """An unchanged cache entry already tracked in HEAD, plus an unrelated clean staged
    change, still blocks (AC-1)."""
    sandbox = _build_sandbox(scratch, "tracked-cache",
                             staged={"scripts/__pycache__/guard.pyc": "x\n"},
                             commit=True,
                             post_write={"odd/evidence/deliver.txt": "clean\n"})
    if sandbox is None:
        return "FAILED sandbox git init/add failed"
    try:
        if _git(sandbox, "add", "-A", "-f") != 0:
            return "FAILED git add failed"
        payload = _payload(str(sandbox), command="git commit -m 'deliver O-03'")
        code, out, err = _run_guard(guard, payload, sandbox)
        return _assert_block(code, out, err, "pycache")
    finally:
        shutil.rmtree(sandbox, ignore_errors=True)


def row_untracked_cache(guard: Path, scratch: Path, proxy_dir: Path, mode: str) -> str:
    """A cache file present only in the worktree (not staged) allows (AC-2)."""
    sandbox = _build_sandbox(scratch, "untracked-cache",
                             staged={"odd/evidence/deliver.txt": "clean\n"},
                             post_write={"scripts/__pycache__/guard.pyc": "x\n"})
    if sandbox is None:
        return "FAILED sandbox git init/add failed"
    try:
        payload = _payload(str(sandbox), command="git commit -m 'deliver O-03'")
        code, out, err = _run_guard(guard, payload, sandbox)
        return _assert_allow(code, out, err)
    finally:
        shutil.rmtree(sandbox, ignore_errors=True)


def row_deleted_cache(guard: Path, scratch: Path, proxy_dir: Path, mode: str) -> str:
    """A tracked cache entry removed from the index while the file stays on disk (staged
    deletion) allows (AC-2)."""
    sandbox = _build_sandbox(scratch, "deleted-cache",
                             staged={"scripts/__pycache__/guard.pyc": "x\n"}, commit=True)
    if sandbox is None:
        return "FAILED sandbox git init/add failed"
    try:
        if _git(sandbox, "rm", "--cached", "-q", "--", "scripts/__pycache__/guard.pyc") != 0:
            return "FAILED git rm --cached failed"
        payload = _payload(str(sandbox), command="git commit -m 'deliver O-03'")
        code, out, err = _run_guard(guard, payload, sandbox)
        return _assert_allow(code, out, err)
    finally:
        shutil.rmtree(sandbox, ignore_errors=True)


def row_content_only(guard: Path, scratch: Path, proxy_dir: Path, mode: str) -> str:
    """Staged clean text that merely mentions the forbidden path allows (AC-2)."""
    sandbox = _build_sandbox(scratch, "content-only", staged={
        "odd/evidence/notes.txt": "remember scripts/__pycache__/guard.pyc\n",
    })
    if sandbox is None:
        return "FAILED sandbox git init/add failed"
    try:
        payload = _payload(str(sandbox), command="git commit -m 'deliver O-03'")
        code, out, err = _run_guard(guard, payload, sandbox)
        return _assert_allow(code, out, err)
    finally:
        shutil.rmtree(sandbox, ignore_errors=True)


def row_commit_flags(guard: Path, scratch: Path, proxy_dir: Path, mode: str) -> str:
    """Recognized `git -c key=value commit` and `git -C . commit` both block a staged
    cache (AC-3)."""
    sandbox = _build_sandbox(scratch, "commit-flags",
                             staged={"scripts/__pycache__/guard.pyc": "x\n"})
    if sandbox is None:
        return "FAILED sandbox git init/add failed"
    try:
        commands = ("git -c user.name=loop commit -m 'deliver O-03'",
                    "git -C . commit -m 'deliver O-03'")
        for i, command in enumerate(commands, start=1):
            payload = _payload(str(sandbox), command=command)
            code, out, err = _run_guard(guard, payload, sandbox)
            res = _assert_block(code, out, err, "pycache")
            if res != "ok":
                return f"FAILED sub-case {i}: {res.removeprefix('FAILED ')}"
        return "ok"
    finally:
        shutil.rmtree(sandbox, ignore_errors=True)


def row_cwd_boundary(guard: Path, scratch: Path, proxy_dir: Path, mode: str) -> str:
    """A command-level `-C` to another dir, or a different process launch dir, never
    replaces the payload-cwd index (AC-3)."""
    sandbox = _build_sandbox(scratch, "cwd-boundary",
                             staged={"scripts/__pycache__/guard.pyc": "x\n"})
    if sandbox is None:
        return "FAILED sandbox git init/add failed"
    try:
        payload_a = _payload(str(sandbox), command="git -C some/other/repo commit -m 'deliver O-03'")
        code, out, err = _run_guard(guard, payload_a, sandbox)
        res = _assert_block(code, out, err, "pycache")
        if res != "ok":
            return f"FAILED -C-target sub-case: {res.removeprefix('FAILED ')}"
        launch = scratch / "launch-dir"
        launch.mkdir(exist_ok=True)
        payload_b = _payload(str(sandbox), command="git commit -m 'deliver O-03'")
        code2, out2, err2 = _run_guard(guard, payload_b, launch)
        res = _assert_block(code2, out2, err2, "pycache")
        if res != "ok":
            return f"FAILED launch-dir sub-case: {res.removeprefix('FAILED ')}"
        return "ok"
    finally:
        shutil.rmtree(sandbox, ignore_errors=True)


def row_read_commands(guard: Path, scratch: Path, proxy_dir: Path, mode: str) -> str:
    """Only the two declared read commands ever run, exactly once each, with the fixed
    argv, in the declared order (home-path/diff first, then pycache/ls-files), with no
    retries and no other git calls."""
    sandbox = _build_sandbox(scratch, "read-commands",
                             staged={"scripts/__pycache__/guard.pyc": "x\n"})
    if sandbox is None:
        return "FAILED sandbox git init/add failed"
    try:
        cfg, obs = _cfg(scratch, "read-commands")
        payload = _payload(str(sandbox), command="git commit -m 'deliver O-03'")
        code, out, err = _run_guard(guard, payload, sandbox, proxy_dir, cfg)
        res = _assert_block(code, out, err, "pycache")
        if res != "ok":
            return res
        res = _assert_reads(obs, "diff", "ls-files")
        if res != "ok":
            return res
        diffs, lss = ([a] for a in _read_obs(obs))
        for a in diffs:
            if a[0] != "-C" or a[2:] != ["diff", "--cached", "--no-color",
                                         "--no-ext-diff", "--no-textconv"]:
                return "FAILED home-path read argv differs from the declared fixed argv"
        for a in lss:
            if a[0] != "-C" or a[2:] != ["ls-files", "--cached", "--full-name", "-z",
                                         "--", ":(top,literal)scripts/__pycache__"]:
                return "FAILED cache read argv differs from the declared fixed argv"
        return "ok"
    finally:
        shutil.rmtree(sandbox, ignore_errors=True)


def row_nonexistent_cwd(guard: Path, scratch: Path, proxy_dir: Path, mode: str) -> str:
    """A commit whose payload cwd is a non-empty string naming a NONEXISTENT directory
    allows: `_read_staged`'s directory-existence check returns None before any git call,
    so rule 3 supplies no match and no staged read is observed (best-effort no-match)."""
    missing = scratch / "does-not-exist-dir"
    shutil.rmtree(missing, ignore_errors=True)
    try:
        cfg, obs = _cfg(scratch, "nonexistent-cwd")
        payload = _payload(str(missing), command="git commit -m 'deliver O-03'")
        code, out, err = _run_guard(guard, payload, scratch, proxy_dir, cfg)
        res = _assert_allow(code, out, err)
        if res != "ok":
            return res
        if _read_obs(obs):
            return "FAILED a staged read ran for a nonexistent payload cwd"
        return "ok"
    finally:
        shutil.rmtree(missing, ignore_errors=True)


def row_non_repo_cwd(guard: Path, scratch: Path, proxy_dir: Path, mode: str) -> str:
    """A commit whose payload cwd is an EXISTING directory outside any git repository
    allows silently: both reads run, git fails, and neither supplies a match (AC-4)."""
    try:
        plain = Path(tempfile.mkdtemp(prefix="non-repo-cwd-", dir=str(scratch)))
    except OSError:
        return "FAILED plain directory setup failed"
    try:
        if _git(plain, "rev-parse", "--git-dir") == 0:
            return "FAILED scratch is inside a git repository"
        cfg, obs = _cfg(scratch, "non-repo-cwd")
        payload = _payload(str(plain), command="git commit -m 'deliver O-03'")
        code, out, err = _run_guard(guard, payload, plain, proxy_dir, cfg)
        res = _assert_allow(code, out, err)
        if res != "ok":
            return res
        return _assert_reads(obs, "diff", "ls-files")
    finally:
        shutil.rmtree(plain, ignore_errors=True)


def row_exact_cache_path(guard: Path, scratch: Path, proxy_dir: Path, mode: str) -> str:
    """An index entry exactly equal to b'scripts/__pycache__' (a file with that literal
    name) blocks through the exact-path branch of `_staged_has_pycache` (J-1)."""
    sandbox = _build_sandbox(scratch, "exact-cache-path",
                             staged={"scripts/__pycache__": "x\n"})
    if sandbox is None:
        return "FAILED sandbox git init/add failed"
    try:
        payload = _payload(str(sandbox), command="git commit -m 'deliver O-03'")
        code, out, err = _run_guard(guard, payload, sandbox)
        return _assert_block(code, out, err, "pycache")
    finally:
        shutil.rmtree(sandbox, ignore_errors=True)


def row_invalid_utf8(guard: Path, scratch: Path, proxy_dir: Path, mode: str) -> str:
    """Staged content whose bytes are not valid UTF-8 exercises the replacement decode
    of `_staged_has_home_path`: the cached-diff read runs, the guard does not crash on
    the raw bytes and allows (no home path)."""
    sandbox = _build_sandbox(scratch, "invalid-utf8")
    if sandbox is None:
        return "FAILED sandbox git init/add failed"
    try:
        target = sandbox / "odd" / "evidence" / "bytes.txt"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"line with \xff\xfe byte\n")
        if _git(sandbox, "add", "-A", "-f") != 0:
            return "FAILED git add failed"
        cfg, obs = _cfg(scratch, "invalid-utf8")
        payload = _payload(str(sandbox), command="git commit -m 'deliver O-03'")
        code, out, err = _run_guard(guard, payload, sandbox, proxy_dir, cfg)
        res = _assert_allow(code, out, err)
        if res != "ok":
            return res
        return _assert_reads(obs, "diff", "ls-files")
    finally:
        shutil.rmtree(sandbox, ignore_errors=True)


ROW_FUNCS = {
    "nested-cwd": row_nested_cwd,
    "home-precedence": row_home_precedence,
    "no-scan": row_no_scan,
    "read-independence": row_read_independence,
    "read-failures": row_read_failures,
    "textconv-inert": row_textconv_inert,
    "nested-cache": row_nested_cache,
    "tracked-cache": row_tracked_cache,
    "untracked-cache": row_untracked_cache,
    "deleted-cache": row_deleted_cache,
    "content-only": row_content_only,
    "commit-flags": row_commit_flags,
    "cwd-boundary": row_cwd_boundary,
    "read-commands": row_read_commands,
    "nonexistent-cwd": row_nonexistent_cwd,
    "non-repo-cwd": row_non_repo_cwd,
    "exact-cache-path": row_exact_cache_path,
    "invalid-utf8": row_invalid_utf8,
}


def main() -> int:
    if len(sys.argv) != 4:
        print("usage: pycache_hook_contract.py <repo> <scratch> <--core|--full>",
              file=sys.stderr)
        return 2
    mode = sys.argv[3]
    if mode not in ("--core", "--full"):
        print("usage: pycache_hook_contract.py <repo> <scratch> <--core|--full>",
              file=sys.stderr)
        return 2
    final = "pycache-core" if mode == "--core" else "pycache"

    def fail(detail: str) -> int:
        print(f"{final}: FAILED {detail}", file=sys.stderr)
        return 1

    repo = Path(sys.argv[1]).resolve()
    scratch = Path(sys.argv[2]).resolve()
    if not repo.is_dir():
        return fail("repo is not a directory")
    if scratch.is_relative_to(repo):
        return fail("scratch must be outside the repo")
    guard = repo / GUARD_REL
    if not guard.is_file():
        return fail("scripts/loop_guard.py missing")
    global REAL_GIT, WORK
    REAL_GIT = shutil.which("git")
    if not REAL_GIT:
        return fail("git executable not found")

    failing: List[str] = []
    try:
        scratch.mkdir(parents=True, exist_ok=True)
        # Everything is written under one private directory, removed on every exit path.
        with tempfile.TemporaryDirectory(prefix="pycache-edge-", dir=str(scratch)) as tmp:
            work = WORK = Path(tmp)
            proxy_dir = _setup_proxy(work)
            for name in (FULL_ROWS if mode == "--full" else CORE_ROWS):
                try:
                    detail = ROW_FUNCS[name](guard, work, proxy_dir, mode)
                except GuardWrote:
                    detail = "FAILED guard changed files under the private scratch"
                except OSError as error:
                    detail = f"FAILED row setup ({type(error).__name__})"
                print(f"{name}: {detail}")
                if detail != "ok":
                    failing.append(f"{name}: {detail}")
    except OSError as error:
        return fail(f"scratch setup or cleanup ({type(error).__name__})")

    if failing:
        return fail(failing[0])
    print(f"{final}: ok")
    return 0

if __name__ == "__main__":
    sys.exit(main())
