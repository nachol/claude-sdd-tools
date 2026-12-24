#!/usr/bin/env python3
"""Wired-invocation runner for the O-02 home-path rule (D-6 / J-2).

CLI:
  wired_hook_homepath.py <repo> <scratch>

Resolves the guard path FROM hooks/hooks.json (${CLAUDE_PLUGIN_ROOT}/ -> <repo>/; a
bare absolute command path is accepted only under <repo>), requires it to resolve to
<repo>/scripts/loop_guard.py, then drives the REAL guard (via subprocess, never
imported) with realistic PreToolUse payloads against throwaway temp git repos under
<scratch>. Three scenarios: `argv` — a commit payload whose argv carries
'/home/alice/…' must block (exit 2, stderr 'loop_guard: blocked: home-path', no
stdout); `diff` — a commit payload over a staged evidence file whose content carries
'/home/alice/…' must block the same way (SC-3); `clean` — a commit payload with clean
staged content must allow (exit 0, no stdout) and pass the latency rule (NFR-1) that
scripts/loop_guard_selftest.py states (check_latency, loaded from that file). Runs
only the guard, never the guarded command. <repo> is read-only and is
used only to resolve the guard path; each scenario's payload 'cwd' points at that
scenario's throwaway repo under <scratch> (D-7), never at <repo>.

Contract (card section 5.4):
  wired_hook_homepath.py.main(repo, scratch)
    Validates:  repo -> an existing directory; scratch -> an existing/writable
                directory; hooks/hooks.json parses and its PreToolUse groups cover
                Bash; exactly one handler command resolves to <repo>/scripts/loop_guard.py
    Fails with: no single resolvable guard -> 'resolution: FAILED <detail>' and exit 1;
                a scenario whose guard exit code/stderr/stdout does not match its
                expectation -> '<scenario>: FAILED <detail>' (for `clean` also a wrong exit or
                stdout on any latency sample); no sample under the harness's limit ->
                'clean-latency: FAILED <detail>'; harness file missing or not loadable ->
                'latency-rule: FAILED <detail>'; exit 1 unless every scenario holds
    Invariants: read-only over <repo> (its HEAD and index are never touched); each
                scenario creates its own throwaway git repo under <scratch> (git init;
                local user.name/email; every git call carries timeout=, DP5); the guard
                is driven with subprocess cwd and a realistic PreToolUse payload whose
                tool_name, tool_input, cwd and hook_event_name='PreToolUse' all point at
                that throwaway repo (extra real-session fields such as session_id /
                transcript_path are ignored by the guard); stdout is machine-independent
                (scenario names only, no absolute paths)
"""
from __future__ import annotations

import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from types import ModuleType
from typing import Callable, Dict, List, Optional, Tuple

sys.dont_write_bytecode = True                   # loading the harness leaves no __pycache__

GUARD_REL = Path("scripts") / "loop_guard.py"
HOOKS_REL = Path("hooks") / "hooks.json"
MATCHER_EVENT = "PreToolUse"
REQUIRED_TOOLS = ("Bash", "Write", "Edit")      # the wired matcher surface (J-1)
GIT_TIMEOUT_S = 5                                # DP5: bounded git read / drive
BLOCK_ON_STDERR = "loop_guard: blocked: home-path"
SCENARIOS = ("argv", "diff", "clean")

# Machine-independent placeholder session fields (the guard ignores them).
PAYLOAD_EXTRA = {
    "session_id": "00000000-0000-0000-0000-000000000000",
    "transcript_path": "tmp/sessions/loop-guard/transcript",
}


def _load_latency_rule(path: Path) -> ModuleType:
    """Load the harness at `path`, which states the latency rule; its main() is not run.

    Validates:  path -> the harness file, derived from this file's own location
    Fails with: a missing or unloadable file -> the loader's exception (OSError, SyntaxError,
                ImportError, ...), turned into a non-zero exit by main()
    Invariants: read-only; writes no bytecode
    """
    spec = importlib.util.spec_from_file_location("loop_guard_selftest", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _covers(matcher: str, *tools: str) -> bool:
    """True iff `matcher` is an exact-name alternation covering every `tools` name
    (same rule as check 18's _hook_matches)."""
    tokens = [t for t in re.split(r"[|,\s]+", matcher) if t]
    if not tokens or any(re.search(r"[^A-Za-z0-9]", t) for t in tokens):
        return False
    return set(tools).issubset(set(tokens))


def resolve_guard(repo: Path) -> Tuple[Optional[Path], Optional[str]]:
    """Resolve the single PreToolUse handler command wired to scripts/loop_guard.py.

    Validates:  repo -> an existing directory (guaranteed by main())
    Fails with: never raises; returns (None, <machine-independent detail>) when
                hooks.json is unreadable/malformed, PreToolUse groups do not cover
                Bash, or not exactly one handler resolves to the guard
    Invariants: read-only over <repo>; detail strings never embed repo/scratch paths
    """
    hooks_path = repo / HOOKS_REL
    try:
        data = json.loads(hooks_path.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeError) as error:
        return None, f"hooks/hooks.json {type(error).__name__}"
    if not isinstance(data, dict):
        return None, "hooks.json is not an object"
    hook_map = data.get("hooks") if isinstance(data, dict) else None
    groups = hook_map.get(MATCHER_EVENT) if isinstance(hook_map, dict) else None
    if not isinstance(groups, list):
        return None, f"{MATCHER_EVENT} groups missing or not a list"

    bash_covered = False
    guard_matches: List[Path] = []
    for group in groups:
        if not isinstance(group, dict):
            continue
        matcher = group.get("matcher")
        if isinstance(matcher, str) and matcher and _covers(matcher, "Bash"):
            bash_covered = True
        entries = group.get("hooks")
        if not isinstance(entries, list):
            continue
        for entry in entries:
            if not isinstance(entry, dict) or entry.get("type") != "command":
                continue
            command = entry.get("command")
            if not isinstance(command, str) or not command:
                continue
            if command.startswith("${CLAUDE_PLUGIN_ROOT}/"):
                rel = command[len("${CLAUDE_PLUGIN_ROOT}/"):]
                candidate = repo / rel
            else:
                candidate = Path(command)
                if not candidate.is_absolute():
                    candidate = repo / candidate
            resolved = (candidate.resolve().is_relative_to(repo.resolve())
                        and candidate.is_file())
            if (resolved
                    and candidate.resolve() == (repo / GUARD_REL).resolve()
                    and entry.get("args") == []):
                guard_matches.append(candidate.resolve())
    if not bash_covered:
        return None, f"{MATCHER_EVENT} matchers do not cover Bash"
    if len(guard_matches) != 1:
        return None, (f"expected exactly one handler to scripts/loop_guard.py, "
                      f"found {len(guard_matches)}")
    return guard_matches[0], None


def _build_sandbox(scratch: Path, name: str,
                   staged: Optional[Dict[str, str]]) -> Optional[Path]:
    """Throwaway git repo under <scratch> with `staged` staged (SC-3/J-5).

    Validates:  scratch -> an existing/writable directory; staged -> None or a dict of
                repo-relative path -> content
    Fails with: never raises; git init / config / add failure, git unavailable or
                timeout -> None
    Invariants: writes only under a temp dir it deletes on failure; every git call
                bounded by timeout=GIT_TIMEOUT_S (DP5)
    """
    sandbox: Optional[Path] = None
    try:
        sandbox = Path(tempfile.mkdtemp(prefix=f"wired-{name}-", dir=str(scratch)))
    except OSError:
        return None
    failed = False
    try:
        for args in (("init", "-q"),
                     ("config", "user.name", "wired hook homepath"),
                     ("config", "user.email", "wired@example.invalid")):
            done = subprocess.run(["git", "-C", str(sandbox), *args],
                                  capture_output=True, timeout=GIT_TIMEOUT_S)
            if done.returncode != 0:
                failed = True
                break
        if not failed and staged:
            for rel, content in staged.items():
                target = (sandbox / rel).resolve()
                if not target.is_relative_to(sandbox.resolve()):
                    failed = True
                    break
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding="utf-8")
        if not failed and staged:
            done = subprocess.run(["git", "-C", str(sandbox), "add", "-A"],
                                  capture_output=True, timeout=GIT_TIMEOUT_S)
            if done.returncode != 0:
                failed = True
    except (OSError, subprocess.TimeoutExpired, UnicodeError):
        failed = True
    if failed:
        shutil.rmtree(sandbox, ignore_errors=True)
        return None
    return sandbox


def _run_guard(guard: Path, payload: str, cwd: Path) -> Tuple[int, str, str]:
    """Drive the WIRED guard via subprocess; return (exit, stdout, stderr).

    Validates:  guard -> an existing file; payload -> a JSON string; cwd -> a directory
    Fails with: never raises; OSError/timeout -> (-1, '', <type name>)
    Invariants: never imports the guard; never runs the guarded command; subprocess
                only; writes nothing to disk
    """
    try:
        done = subprocess.run(
            [sys.executable, "-I", "-B", str(guard)],
            input=payload.encode("utf-8"), capture_output=True,
            cwd=str(cwd), timeout=GIT_TIMEOUT_S,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        return -1, "", type(error).__name__
    return (done.returncode,
            done.stdout.decode("utf-8", errors="replace"),
            done.stderr.decode("utf-8", errors="replace"))


def _payload(cwd: str, command: str) -> str:
    """A realistic PreToolUse payload pointing every field at the throwaway repo."""
    return json.dumps({
        **PAYLOAD_EXTRA,
        "hook_event_name": MATCHER_EVENT,
        "tool_name": "Bash",
        "tool_input": {"command": command},
        "cwd": cwd,
    }, sort_keys=True)


def _run_scenario(name: str, guard: Path, scratch: Path,
                  check_latency: Callable) -> Tuple[bool, str, Optional[tuple]]:
    """Run one scenario and return (ok, '<scenario>: ok|FAILED <detail>', latency), where
    latency is the harness's LatencyResult of a measured `clean`, else None.

    Validates:  name -> one of SCENARIOS; guard -> existing file; scratch -> directory;
                check_latency -> the harness's function
    Fails with: never raises
    Invariants: builds and deletes its own throwaway repo; never runs the guarded
                command; machine-independent detail strings
    """
    if name == "argv":
        staged, command, expect_exit = (
            {"deliver.txt": "clean\n"}, "git commit -m 'add /home/alice/secret.md'", 2)
    elif name == "diff":
        staged, command, expect_exit = (
            {"odd/evidence/gen-home.txt": "/home/alice/secret\n"},
            "git commit -m 'deliver O-02'", 2)
    else:  # clean
        staged, command, expect_exit = (
            {"deliver.txt": "clean\n"}, "git commit -m 'deliver O-02'", 0)

    sandbox = _build_sandbox(scratch, name, staged)
    if sandbox is None:
        return False, f"{name}: FAILED sandbox git init/add failed", None
    try:
        payload = _payload(str(sandbox), command)
        if name != "clean":
            code, out, err = _run_guard(guard, payload, sandbox)
            if code != expect_exit:
                return False, f"{name}: FAILED guard exit {code} (expected {expect_exit})", None
            if out.strip():
                return False, f"{name}: FAILED guard printed stdout", None
            if "loop_guard: blocked: home-path" not in err:
                return False, (f"{name}: FAILED stderr does not contain "
                               f"'{BLOCK_ON_STDERR}'"), None
            return True, f"{name}: ok", None

        def run() -> Optional[str]:
            code, out, _ = _run_guard(guard, payload, sandbox)
            if code != 0:
                return f"guard exit {code} (expected 0)"
            if out:
                return "guard printed stdout"
            return None

        latency = check_latency(run)
        if latency.fastest_ms is None:
            return False, f"clean: FAILED {latency.detail}", None
        return True, "clean: ok", latency
    finally:
        shutil.rmtree(sandbox, ignore_errors=True)


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: wired_hook_homepath.py <repo> <scratch>", file=sys.stderr)
        return 2
    repo = Path(sys.argv[1]).resolve()
    scratch = Path(sys.argv[2]).resolve()
    if not repo.is_dir():
        print("resolution: FAILED repo is not a directory", file=sys.stderr)
        return 1
    if not scratch.is_dir():
        try:
            scratch.mkdir(parents=True)
        except OSError:
            print("resolution: FAILED scratch not writable", file=sys.stderr)
            return 1

    harness = Path(__file__).resolve().parents[4] / "scripts" / "loop_guard_selftest.py"
    try:
        check_latency = _load_latency_rule(harness).check_latency
    except Exception as error:  # fail closed, with no absolute path in the output
        print(f"latency-rule: FAILED {type(error).__name__}", file=sys.stderr)
        return 1

    guard, detail = resolve_guard(repo)
    if guard is None:
        print(f"resolution: FAILED {detail}", file=sys.stderr)
        return 1

    failing: List[str] = []
    for name in SCENARIOS:
        ok, line, latency = _run_scenario(name, guard, scratch, check_latency)
        print(line)
        if not ok:
            failing.append(line)
        if latency is None:
            continue
        if latency.ok:
            print(f"clean-latency: {latency.fastest_ms:.0f} ms")
        else:
            failing.append(f"clean-latency: FAILED {latency.detail}")
            print(failing[-1])

    if failing:
        print(f"wired: FAILED {failing[0]}", file=sys.stderr)
        return 1
    if not SCENARIOS:
        print(f"wired: FAILED no scenarios ran", file=sys.stderr)
        return 1
    print("wired: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
