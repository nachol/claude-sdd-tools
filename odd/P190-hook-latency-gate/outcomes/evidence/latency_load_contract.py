#!/usr/bin/env python3
"""Acceptance Runner for O-01 of P190: a load-tolerant hook latency check.

CLI:
  python3 -I -B latency_load_contract.py <repo> <scratch> [<row> ...]

Rows (default: all), one per acceptance criterion of
odd/P190-hook-latency-gate/outcomes/O-01-load-tolerant-latency.md:
  saturated-pass      AC-1  both checks and the lint have no latency finding under load
  slow-fails          AC-2  a hook delayed 100 ms fails both checks and the lint
  unmeasurable-fails  AC-3  a row that cannot be measured fails
  one-rule            AC-4  the harness is the only place that states the rule
  rule-bounds         AC-5  check_latency stops at a pass, at the cap and at an error
  busy-cleanup        AC-6  no busy process survives a signal or a raising row

"Both checks" are the self-test harness and the wired-invocation runner. Every check runs
from a temporary copy of <repo> (working tree, uncommitted files included) under <scratch>,
with that copy's own files; an unmodified copy must first pass both checks (control).

Contract (card section 5):
  latency_load_contract.py.main(repo, scratch, rows)
    Validates:  repo -> a directory with both checks; scratch -> an existing directory
                outside repo; row -> one of the six names
    Fails with: bad arguments -> usage on stderr, exit 2; a failed row ->
                '<row>: FAILED <detail>', exit 1
    Invariants: repo is read-only; every guard call and check has a timeout; busy processes
                are killed and reaped in `finally`, SIGTERM and SIGINT included, and each one
                also ends by itself when its parent is gone or after a fixed deadline; output
                has no absolute path, host name or CPU count; prints 'latency-load: ok' only
                if every requested row passed

The environment variable LATENCY_LOAD_PROBE (hold|raise) is used by the busy-cleanup row
only: it replaces the requested row with one that loads the CPUs and then waits or raises.
A probe run never exits 0.
"""
from __future__ import annotations

import ast
import contextlib
import importlib.util
import io
import json
import os
import re
import select
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Callable, Dict, Iterator, List, Optional, Tuple

sys.dont_write_bytecode = True

HARNESS_REL = Path("scripts") / "loop_guard_selftest.py"
WIRED_REL = Path("odd") / "P160-hooks" / "outcomes" / "evidence" / "wired_hook_homepath.py"
GUARD_REL = Path("scripts") / "loop_guard.py"
LINT_REL = Path("scripts") / "lint_plugin.py"
FIXTURES_REL = Path("hooks") / "fixtures" / "cases"

CHECK_TIMEOUT_S = 30                 # the timeout the lint gives each check
LINT_TIMEOUT_S = 1200
BUSY_DEADLINE_S = 2400               # longer than the longest saturated section
SATURATED_RUNS = 5
LIMIT_MS = 110.0
MAX_SAMPLES = 60
HOOK_DELAY_S = 0.1
CLEANUP_WAIT_S = 5.0
PROBE_ENV = "LATENCY_LOAD_PROBE"

LIMIT_TEXT_RE = re.compile(r"fastest of 60 samples \d+(?:\.\d+)? ms >= 110 ms")
LINT_DONE_RE = re.compile(r"(?m)^lint_plugin: \d+ problem\(s\)")
# The guard edits go in front of this line, which must occur exactly once.
GUARD_ANCHOR = "\nimport calendar\n"

BUSY_CODE = """# latency-load-busy
import os, sys, time
parent, end = int(sys.argv[1]), time.monotonic() + float(sys.argv[2])
while os.getppid() == parent and time.monotonic() < end:
    for _ in range(200000):
        pass
"""


class Interrupted(BaseException):
    """Raised by the SIGTERM/SIGINT handler so that every `finally` runs."""


def _on_signal(signum: int, frame: object) -> None:
    raise Interrupted(signum)


# --- processes ---------------------------------------------------------------

@contextlib.contextmanager
def _busy() -> Iterator[List[subprocess.Popen]]:
    """Run `2 * CPU count + 1` busy processes; kill and reap them on the way out."""
    pool: List[subprocess.Popen] = []
    try:
        for _ in range(2 * (os.cpu_count() or 1) + 1):
            pool.append(subprocess.Popen(
                [sys.executable, "-I", "-B", "-c", BUSY_CODE,
                 str(os.getpid()), str(BUSY_DEADLINE_S)],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL))
        time.sleep(1.0)
        yield pool
    finally:
        # Blocked, not ignored: a signal that arrives now is delivered after the reap.
        mask = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGTERM, signal.SIGINT})
        try:
            for process in pool:
                process.kill()
            for process in pool:
                process.wait()
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, mask)


def _lost_load(pool: List[subprocess.Popen]) -> List[str]:
    if any(process.poll() is not None for process in pool):
        return ["a busy process ended early, so the load was not held"]
    return []


def _bounded(args: List[str], cwd: Path, tmp: Path,
             timeout: float) -> Tuple[Optional[int], str]:
    """Run `python -I -B args`; (exit, combined output), exit None on timeout. The whole
    process group is killed on timeout or interruption."""
    received: List[int] = []

    def record(signum: int, frame: object) -> None:
        received.append(signum)

    # A signal during the spawn is only recorded, so the child cannot be orphaned.
    process: Optional[subprocess.Popen] = None
    previous = {s: signal.signal(s, record) for s in (signal.SIGTERM, signal.SIGINT)}
    try:
        try:
            process = subprocess.Popen(
                [sys.executable, "-I", "-B", *args], cwd=str(cwd),
                env={**os.environ, "TMPDIR": str(tmp)}, stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
        finally:
            for s, handler in previous.items():
                signal.signal(s, handler)
            if received:
                raise Interrupted(received[0])
        out, _ = process.communicate(timeout=timeout)
        return process.returncode, out.decode("utf-8", errors="replace")
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        out, _ = process.communicate()
        return None, out.decode("utf-8", errors="replace")
    finally:
        if process is not None and process.poll() is None:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGKILL)
            process.wait()


# --- copies and checks -------------------------------------------------------

class Env:
    def __init__(self, repo: Path, work: Path) -> None:
        self.repo, self.work = repo, work
        self.tmp = work / "tmp"
        self.tmp.mkdir()

    def copy(self, name: str) -> Path:
        target = self.work / name
        shutil.copytree(self.repo, target, symlinks=True, ignore=shutil.ignore_patterns(
            ".git", "__pycache__", "results"))
        return target

    def harness(self, copy: Path) -> Tuple[Optional[int], str]:
        return _bounded([str(copy / HARNESS_REL), str(copy)], self.work, self.tmp,
                        CHECK_TIMEOUT_S)

    def wired(self, copy: Path) -> Tuple[Optional[int], str]:
        scratch = tempfile.mkdtemp(prefix="wired-", dir=str(self.tmp))
        return _bounded([str(copy / WIRED_REL), str(copy), scratch], self.work, self.tmp,
                        CHECK_TIMEOUT_S)

    def lint(self, copy: Path) -> Tuple[Optional[int], str]:
        return _bounded([str(copy / LINT_REL), str(copy)], self.work, self.tmp,
                        LINT_TIMEOUT_S)


def _describe(result: Tuple[Optional[int], str]) -> str:
    """'exit <n> [<first FAILED line, else last line>]' for one check run."""
    code, out = result
    lines = [line.strip() for line in out.splitlines() if line.strip()]
    failed = [line for line in lines if "FAILED" in line]
    shown = failed[0] if failed else (lines[-1] if lines else "no output")
    head = "timed out" if code is None else f"exit {code}"
    return f"{head} [{shown[:200]}]"


def _control(env: Env) -> List[str]:
    copy = env.copy("control")
    failures = []
    for name, result in (("harness", env.harness(copy)), ("wired", env.wired(copy))):
        if result[0] != 0:
            failures.append(f"control: unmodified copy fails the {name}: {_describe(result)}")
    return failures


def _edit_guard(copy: Path, inserted: str) -> List[str]:
    path = copy / GUARD_REL
    text = path.read_text(encoding="utf-8")
    count = text.count(GUARD_ANCHOR)
    if count != 1:
        return [f"hook edit anchor found {count} times, expected once"]
    path.write_text(text.replace(GUARD_ANCHOR, "\n" + inserted + GUARD_ANCHOR),
                    encoding="utf-8")
    return []


def _has_limit_line(out: str) -> bool:
    return any("FAILED" in line and LIMIT_TEXT_RE.search(line) for line in out.splitlines())


# --- rows --------------------------------------------------------------------

def _allow_ids(copy: Path) -> List[str]:
    return [p.stem for p in sorted((copy / FIXTURES_REL).glob("*.json"))
            if json.loads(p.read_text(encoding="utf-8")).get("expected") == "allow"]


def row_saturated_pass(env: Env) -> List[str]:
    failures = _control(env)
    if failures:
        return failures
    copy = env.copy("saturated")
    bad: Dict[str, List[str]] = {"harness": [], "wired": []}
    with _busy() as pool:
        for _ in range(SATURATED_RUNS):
            for name, check in (("harness", env.harness), ("wired", env.wired)):
                result = check(copy)
                if result[0] != 0:
                    bad[name].append(_describe(result))
        lint = env.lint(copy)
        failures += _lost_load(pool)
    for name, runs in bad.items():
        if runs:
            failures.append(f"saturated {name}: {len(runs)} of {SATURATED_RUNS} runs not "
                            f"exit 0, first: {runs[0]}")
    if lint[0] is None or not LINT_DONE_RE.search(lint[1]):
        failures.append(f"saturated lint did not finish: {_describe(lint)}")
    for gate in ("self-test gate:", "wired gate:"):
        found = [line for line in lint[1].splitlines() if gate in line]
        if found:
            failures.append(f"saturated lint finding: {found[0][:250]}")
    return failures


def row_slow_fails(env: Env) -> List[str]:
    failures = _control(env)
    if failures:
        return failures
    copy = env.copy("slowed")
    edit = _edit_guard(copy, f"import time as _slow\n_slow.sleep({HOOK_DELAY_S})")
    if edit:
        return edit
    checks = (("harness", env.harness), ("wired", env.wired))
    for name, check in checks:
        result = check(copy)
        if result[0] != 1 or not _has_limit_line(result[1]):
            failures.append(f"quiet {name}: no exit 1 with the 110 ms text: {_describe(result)}")
    lint = env.lint(copy)
    if lint[0] is None or lint[0] == 0 or not LINT_DONE_RE.search(lint[1]):
        failures.append(f"quiet lint did not finish non-zero: {_describe(lint)}")
    for gate in ("self-test gate:", "wired gate:"):
        found = [line for line in lint[1].splitlines() if gate in line]
        if not found:
            failures.append(f"quiet lint has no '{gate}' finding")
        elif not LIMIT_TEXT_RE.search(found[0]):
            failures.append(f"quiet lint '{gate}' finding lacks the 110 ms text: {found[0][:250]}")
    with _busy() as pool:
        for name, check in checks:
            result = check(copy)
            if result[0] is not None and (result[0] != 1 or not _has_limit_line(result[1])):
                failures.append(f"saturated {name}: neither the 110 ms text nor a timeout: "
                                f"{_describe(result)}")
        failures += _lost_load(pool)
    return failures


def row_unmeasurable_fails(env: Env) -> List[str]:
    failures = _control(env)
    if failures:
        return failures

    # Harness: exit 0 on the first call for a payload, 3 on every later one.
    once = env.copy("once")
    state = env.work / "seen"
    state.mkdir()
    edit = _edit_guard(once, "\n".join((
        "import hashlib as _hl, io as _io, os as _os, sys as _sys",
        "if len(_sys.argv) == 1:",
        "    _data = _sys.stdin.buffer.read()",
        "    try:",
        f"        _os.close(_os.open(_os.path.join({str(state)!r}, "
        "_hl.sha256(_data).hexdigest()), _os.O_CREAT | _os.O_EXCL))",
        "    except FileExistsError:",
        "        raise SystemExit(3)",
        "    _sys.stdin = _io.TextIOWrapper(_io.BytesIO(_data), encoding='utf-8')")))
    if edit:
        return edit
    allow = _allow_ids(once)
    if not allow:
        return ["no allow fixture found"]
    code, out = env.harness(once)
    printed_ok = [fid for fid in allow if f"{fid}: ok" in out.splitlines()]
    if code != 1:
        failures.append(f"harness: expected exit 1: {_describe((code, out))}")
    if printed_ok:
        failures.append(f"harness: {len(printed_ok)} of {len(allow)} allow cases print ok "
                        f"although unmeasurable, first: {printed_ok[0]}")

    # Wired runner: the hook always exits 3.
    always = env.copy("always")
    edit = _edit_guard(always, "raise SystemExit(3)")
    if edit:
        return failures + edit
    code, out = env.wired(always)
    if code != 1 or not any(l.startswith("clean: FAILED") for l in out.splitlines()):
        failures.append(f"wired: expected exit 1 and 'clean: FAILED': {_describe((code, out))}")

    # Wired runner: the hook exits as before but writes to stdout.
    chatty = env.copy("chatty")
    edit = _edit_guard(chatty, "print('noise', flush=True)")
    if edit:
        return failures + edit
    code, out = env.wired(chatty)
    if code != 1 or not any(l.startswith("clean: FAILED") for l in out.splitlines()):
        failures.append("wired, hook prints to stdout: expected exit 1 and 'clean: FAILED': "
                        f"{_describe((code, out))}")
    return failures


def _assignments(path: Path, names: Tuple[str, ...]) -> Dict[str, int]:
    counts = {name: 0 for name in names}
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store) and node.id in counts:
            counts[node.id] += 1
    return counts


def _after_cap(allow: List[str], out: str, limit_text: "re.Pattern[str]") -> List[str]:
    """Once one allow case used every sample, each other one says it was not measured."""
    lines = out.splitlines()
    skipped = "FAILED latency not measured (an earlier case exceeded the limit)"
    capped = [fid for fid in allow
              if any(l.startswith(f"{fid}: FAILED latency ") and limit_text.search(l)
                     for l in lines)]
    unmeasured = [fid for fid in allow if f"{fid}: {skipped}" in lines]
    if (len(allow) < 2 or len(capped) != 1 or len(unmeasured) != len(allow) - 1
            or any(f"{fid}: ok" in lines for fid in allow)):
        return [f"after the cap: of {len(allow)} allow cases {len(capped)} used every sample "
                f"and {len(unmeasured)} say not measured, expected 1 and {len(allow) - 1}"]
    return []


def row_one_rule(env: Env) -> List[str]:
    failures = _control(env)
    if failures:
        return failures

    lowered = env.copy("lowered")
    path = lowered / HARNESS_REL
    text, count = re.subn(r"(?m)^LATENCY_LIMIT_MS[ \t]*(?::[^=\n]+)?=[ \t]*[0-9.]+",
                          "LATENCY_LIMIT_MS = 1.0", path.read_text(encoding="utf-8"))
    if count != 1:
        failures.append(f"limit edit: the harness assigns LATENCY_LIMIT_MS {count} times "
                        "(name missing or repeated), expected once")
    else:
        path.write_text(text, encoding="utf-8")
        expected = re.compile(r"fastest of 60 samples \S+ ms >= 1 ms")
        for name, check in (("harness", env.harness), ("wired", env.wired)):
            code, out = check(lowered)
            if code != 1 or not any("FAILED" in l and expected.search(l)
                                    for l in out.splitlines()):
                failures.append(f"limit 1.0: {name} does not fail on latency: "
                                f"{_describe((code, out))}")
            if name == "harness":
                failures += _after_cap(_allow_ids(lowered), out, expected)

    orphan = env.copy("no-harness")
    (orphan / HARNESS_REL).unlink()
    code, out = env.wired(orphan)
    if code is None or code == 0 or "wired: ok" in out:
        failures.append(f"no harness file: wired runner still passes: {_describe((code, out))}")

    names = ("LATENCY_LIMIT_MS", "LATENCY_MAX_SAMPLES")
    for name, number in _assignments(env.repo / HARNESS_REL, names).items():
        if number != 1:
            failures.append(f"harness assigns {name} {number} times, expected once")
    # LATENCY_MAX_MS is the old name of the wired runner's own limit.
    for name, number in _assignments(env.repo / WIRED_REL, names + ("LATENCY_MAX_MS",)).items():
        if number != 0:
            failures.append(f"wired runner assigns its own {name}")
    return failures


def row_rule_bounds(env: Env) -> List[str]:
    spec = importlib.util.spec_from_file_location("latency_rule_under_test",
                                                  env.repo / HARNESS_REL)
    module = importlib.util.module_from_spec(spec)
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(printed):
        spec.loader.exec_module(module)
    failures = []
    if printed.getvalue():
        failures.append("importing the harness printed output")
    missing = [n for n in ("LATENCY_LIMIT_MS", "LATENCY_MAX_SAMPLES", "check_latency")
               if not hasattr(module, n)]
    if missing:
        return failures + [f"harness has no {', '.join(missing)}"]
    if module.LATENCY_LIMIT_MS != LIMIT_MS or module.LATENCY_MAX_SAMPLES != MAX_SAMPLES:
        failures.append(f"constants are {module.LATENCY_LIMIT_MS} and "
                        f"{module.LATENCY_MAX_SAMPLES}, expected {LIMIT_MS} and {MAX_SAMPLES}")

    class PastCap(Exception):
        """Stops an uncapped implementation; check_latency lets it propagate."""

    def drive(slow: int, reason: Optional[str]) -> Tuple[object, int]:
        calls = 0

        def run() -> Optional[str]:
            nonlocal calls
            calls += 1
            if calls > MAX_SAMPLES:
                raise PastCap
            if calls <= slow:
                time.sleep(0.12)
                return None
            return reason

        return module.check_latency(run), calls

    class Boom(Exception):
        """What a raising `run` throws; it has to reach the caller."""

    attempts: List[int] = []

    def raising() -> Optional[str]:
        attempts.append(1)
        raise Boom

    try:
        swallowed = module.check_latency(raising)
    except Boom:
        if len(attempts) != 1:
            failures.append(f"raising run: called {len(attempts)} times, expected once")
    else:
        failures.append(f"raising run: the exception did not propagate: {tuple(swallowed)}")
    result, calls = drive(2, None)
    if not (result.ok and result.samples == 3 and calls == 3
            and result.fastest_ms is not None and result.fastest_ms < LIMIT_MS
            and re.fullmatch(r"\d+\.\d ms", result.detail)):
        failures.append(f"two slow then fast: {tuple(result)} after {calls} runs")
    try:
        result, calls = drive(10 ** 6, None)
    except PastCap:
        return failures + [f"always slow: sampled past the cap of {MAX_SAMPLES}"]
    if not (not result.ok and result.samples == MAX_SAMPLES and calls == MAX_SAMPLES
            and result.fastest_ms is not None and result.fastest_ms >= LIMIT_MS
            and LIMIT_TEXT_RE.fullmatch(result.detail)):
        failures.append(f"always slow: {tuple(result)} after {calls} runs")
    result, calls = drive(1, "boom")
    if not (not result.ok and result.samples == 2 and calls == 2
            and result.fastest_ms is None and result.detail == "not measured: boom"):
        failures.append(f"error on the second run: {tuple(result)} after {calls} runs")
    return failures


def _alive(pid: int) -> bool:
    """True unless the process is gone or a zombie."""
    try:
        stat = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    return stat.rpartition(")")[2].split()[0] not in ("Z", "X")


def row_busy_cleanup(env: Env) -> List[str]:
    failures = []
    cases = (("SIGTERM", "hold", signal.SIGTERM), ("SIGINT", "hold", signal.SIGINT),
             ("SIGKILL", "hold", signal.SIGKILL), ("raising row", "raise", None))
    for label, mode, signum in cases:
        scratch = tempfile.mkdtemp(prefix="probe-", dir=str(env.tmp))
        child = subprocess.Popen(
            [sys.executable, "-I", "-B", str(Path(__file__).resolve()), str(env.repo),
             scratch, "saturated-pass"],
            env={**os.environ, PROBE_ENV: mode}, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        pids: List[int] = []
        try:
            ready, _, _ = select.select([child.stdout], [], [], 60)
            line = child.stdout.readline().decode() if ready else ""
            if line.startswith("busy "):
                pids = [int(p) for p in line.split()[1:]]
            if not pids or not all(_alive(p) for p in pids):
                failures.append(f"{label}: busy processes were not running")
                continue
            if signum is not None:
                child.send_signal(signum)
            try:
                child.communicate(timeout=60)
            except subprocess.TimeoutExpired:
                failures.append(f"{label}: the Runner did not exit")
                continue
            if child.returncode == 0:
                failures.append(f"{label}: the Runner exited 0")
            time.sleep(CLEANUP_WAIT_S)
            if any(_alive(p) for p in pids):
                failures.append(f"{label}: a busy process is still alive")
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()
            child.stdout.close()
            for pid in pids:
                if _alive(pid):
                    with contextlib.suppress(ProcessLookupError):
                        os.kill(pid, signal.SIGKILL)
    return failures


def _probe(mode: str) -> Callable[[Env], List[str]]:
    def row(env: Env) -> List[str]:
        with _busy() as pool:
            print("busy " + " ".join(str(p.pid) for p in pool), flush=True)
            if mode == "raise":
                time.sleep(2)
                raise RuntimeError("probe")
            time.sleep(60)
        return ["probe was not interrupted"]

    return row


ROWS: Dict[str, Callable[[Env], List[str]]] = {
    "saturated-pass": row_saturated_pass,
    "slow-fails": row_slow_fails,
    "unmeasurable-fails": row_unmeasurable_fails,
    "one-rule": row_one_rule,
    "rule-bounds": row_rule_bounds,
    "busy-cleanup": row_busy_cleanup,
}


def _scrub(text: str, known: Dict[str, str]) -> str:
    """`text` without absolute paths or the host name."""
    for value, placeholder in sorted(known.items(), key=lambda kv: -len(kv[0])):
        if value:
            text = text.replace(value, placeholder)
    return re.sub(r"(?<![\w.<>-])(?:/[\w.+~-]+){2,}", "<path>", text)


def main(argv: List[str]) -> int:
    usage = ("usage: latency_load_contract.py <repo> <scratch> [<row> ...]; rows: "
             + ", ".join(ROWS))
    if len(argv) < 2:
        print(usage, file=sys.stderr)
        return 2
    repo, scratch = Path(argv[0]).resolve(), Path(argv[1]).resolve()
    names = argv[2:] or list(ROWS)
    if (not (repo / HARNESS_REL).is_file() or not (repo / WIRED_REL).is_file()
            or not scratch.is_dir() or scratch.is_relative_to(repo)
            or any(name not in ROWS for name in names)):
        print(usage, file=sys.stderr)
        return 2
    signal.signal(signal.SIGTERM, _on_signal)
    signal.signal(signal.SIGINT, _on_signal)
    probe = os.environ.get(PROBE_ENV)
    failed = 0
    try:
        for name in names:
            row = _probe(probe) if probe else ROWS[name]
            failures: List[str] = []
            known: Dict[str, str] = {}
            try:
                with tempfile.TemporaryDirectory(prefix="latency-load-",
                                                 dir=str(scratch)) as work:
                    known = {work: "<work>", str(scratch): "<scratch>", str(repo): "<repo>",
                             str(Path.home()): "<home>", socket.gethostname(): "<host>"}
                    try:
                        failures = row(Env(repo, Path(work)))
                    except Exception as error:  # a row never leaks a traceback
                        failures = [f"raised {type(error).__name__}"]
            except OSError as error:  # the work directory cannot be made or removed
                failures.append(f"scratch not usable ({type(error).__name__})")
            if failures:
                failed += 1
                print(f"{name}: FAILED {_scrub('; '.join(failures), known)}", flush=True)
            else:
                print(f"{name}: ok", flush=True)
    except Interrupted:
        print("latency-load: FAILED interrupted", flush=True)
        return 1
    if failed or probe:
        return 1
    print("latency-load: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
