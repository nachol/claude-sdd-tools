#!/usr/bin/env python3
"""Self-test harness for the loop guard (O-01 walking skeleton, extended by O-02).

CLI:
  loop_guard_selftest.py <repo>

Runs each PreToolUse fixture under <repo>/hooks/fixtures/cases/ through the guard at
<repo>/scripts/loop_guard.py (via subprocess, never imported), an embedded N-malformed
deny assertion (the guard fed '{}' and 'not json' must exit 2 with a 'malformed input'
stderr), and a '--status' assertion (the guard invoked with '--status' must exit 0 and
print a line equal to the exact banner 'loop_guard active; allow-by-default; rules:
home-path, pycache, git-history, guarded-files'). Each allow case additionally
has to pass the latency rule (NFR-1; check_latency, LATENCY_LIMIT_MS, LATENCY_MAX_SAMPLES);
each block case requires the guard to exit 2 with a
stderr exactly equal to 'loop_guard: blocked: <fixture.rule>\\n' (the exact per-rule
reason, J-3/O-03) and no stdout. A 'cwd_repo': 'git' fixture (O-02 rule 2 staged scan
/ O-03 rule 3 staged scan, SC-3) is run inside a throwaway temp git repo whose
'staged_files' are staged with `git -C <sandbox> add -A`; in their content the tokens
@OWNER_PID@, @OWNER_START@ and @NOW@ become the harness pid, its `ps -o lstart=` output and
the current UTC time (O-05: a live stage); the guard gets subprocess
cwd = and payload 'cwd' = <sandbox>, and the sandbox is deleted afterwards. Prints one
'<id>: ok|FAILED <detail>' line per fixture, an 'N-malformed: ok|FAILED' line, a
'--status: ok|FAILED <detail>' line, an optional 'latency <id>: X ms' line per allow
case that passes (the passing sample), and a final 'cases: <n>; ok: <n>; failed: <n>'
summary where <n> is the fixture count and the embedded N-malformed and --status
assertions are reflected only in <failed>. Exit 0 iff every assertion holds.

Contract (section 5.3 of odd/P160-hooks/outcomes/O-01-hook-skeleton.md and
odd/P160-hooks/outcomes/O-02-home-path-rule.md):
  loop_guard_selftest.py.main(repo)
    Validates:  repo -> an existing directory with hooks/fixtures/cases/*.json (>=1) and
                scripts/loop_guard.py; every fixture id is unique and equal to its file
                stem; every fixture declares id, rule, tool_name, tool_input and expected
                in {"allow","block"}; optional "cwd_repo" is exactly "git" when present
                and "staged_files" is a dict of non-empty str (rel/path -> content) whose
                rel keys are repo-relative (no leading '/', no '..')
    Fails with: missing repo/fixtures/guard, a malformed fixture, or an assertion that
                fails -> it prints '<id>: FAILED <detail>' and exits 1; an allow case whose
                guard exits !=0 or prints stdout -> FAILED; a latency row that is not ok ->
                '<id>: FAILED latency <detail>', and allow cases after a row that used all its
                samples -> '<id>: FAILED latency not measured (an earlier case exceeded the
                limit)'; a block case whose guard exit != 2, or whose
                stderr is not exactly 'loop_guard: blocked: <rule>\\n' (J-3/O-03), or that
                prints stdout -> FAILED; a 'cwd_repo': 'git' case whose sandbox cannot be
                prepared (git init / git add -A failure) -> FAILED; the embedded N-malformed
                assertion (guard fed '{}' and 'not json') whose guard does not exit 2 with
                a 'malformed input' stderr -> FAILED; the --status assertion whose guard
                does not print exactly the declared banner -> FAILED
    Invariants: every allow case is measured or FAILED; importing this file runs no check
                and prints nothing; runs the guard via subprocess (never imports it); a
                'cwd_repo': 'git'
                case prepares a throwaway git repo in a temp dir, writes its staged_files,
                runs `git -C <sandbox> add -A`, then runs the guard with subprocess cwd =
                and payload 'cwd' = <sandbox>, and deletes the sandbox afterwards (J-5);
                legacy fixtures are unchanged (no payload cwd -> no staged scan); writes
                nothing to the working tree; stdout is machine-independent (repo-relative
                names only)
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Callable, Dict, List, NamedTuple, Optional, Tuple

# The latency rule of the hook checks: the only place that states it.
# Load only adds time, so the fastest sample is the closest to the hook's own cost. A row passes
# at the first sample under LATENCY_LIMIT_MS and fails after LATENCY_MAX_SAMPLES samples.
LATENCY_LIMIT_MS = 110.0
LATENCY_MAX_SAMPLES = 60
FIXTURES_REL = Path("hooks") / "fixtures" / "cases"
GUARD_REL = Path("scripts") / "loop_guard.py"
ALLOWED_EXPECTED = ("allow", "block")
# The exact --status banner (O-05). A guard that lacks a rule fails the --status assertion.
EXPECTED_STATUS_LINE = ("loop_guard active; allow-by-default; rules: "
                        "home-path, pycache, git-history, guarded-files")


def _run_guard(guard: Path, payload: str,
               cwd: Optional[Path] = None) -> Optional[Tuple[int, str, str]]:
    """Run the guard with `payload` on stdin; return (exit, stdout, stderr), or
    None when the guard is absent or fails to launch.

    Validates:  payload -> any string (caller guarantees a JSON fixture);
                cwd -> None (legacy: the guard runs with the repo root as its
                launch dir) or a Path to a prepared sandbox (a 'cwd_repo': 'git'
                case, card O-02 section 5.3)
    Fails with: never raises; a missing/unlaunchable guard -> None
    Invariants: subprocess only; never imports the guard; writes nothing to disk
    """
    if not guard.is_file():
        return None
    run_cwd = str(cwd) if cwd is not None else str(guard.parent.parent)
    try:
        done = subprocess.run(
            [sys.executable, "-I", "-B", str(guard)],
            input=payload.encode("utf-8"), capture_output=True,
            cwd=run_cwd, timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return (done.returncode,
            done.stdout.decode("utf-8", errors="replace"),
            done.stderr.decode("utf-8", errors="replace"))


class LatencyResult(NamedTuple):
    ok: bool
    detail: str                  # "<x> ms", or why the row failed
    fastest_ms: Optional[float]  # None when a run failed: nothing was measured
    samples: int                 # runs made, the last one included


def check_latency(run: Callable[[], Optional[str]]) -> LatencyResult:
    """Time `run` until one sample is under the limit. `run` makes one guard call and returns
    None when the call was correct, or a short reason when it was not.

    Validates:  none — internal, `run` is supplied by the two checks
    Fails with: a run that returns a reason -> ok=False, fastest_ms=None, at that sample,
                whatever earlier samples were; no sample under the limit -> ok=False after
                LATENCY_MAX_SAMPLES samples. Never returns ok=True without a correct run under
                the limit. An exception from `run` propagates
    Invariants: 1 <= samples <= LATENCY_MAX_SAMPLES; no sampling after a pass; writes nothing
    """
    fastest = float("inf")
    for sample in range(1, LATENCY_MAX_SAMPLES + 1):
        start = time.perf_counter()
        reason = run()
        elapsed = (time.perf_counter() - start) * 1000.0
        if reason is not None:
            return LatencyResult(False, f"not measured: {reason}", None, sample)
        if elapsed < LATENCY_LIMIT_MS:
            return LatencyResult(True, f"{elapsed:.1f} ms", elapsed, sample)
        fastest = min(fastest, elapsed)
    detail = (f"fastest of {LATENCY_MAX_SAMPLES} samples {fastest:.1f} ms"
              f" >= {LATENCY_LIMIT_MS:.0f} ms")
    return LatencyResult(False, detail, fastest, LATENCY_MAX_SAMPLES)


def _latency(guard: Path, payload: str, cwd: Optional[Path]) -> LatencyResult:
    """Apply the latency rule to guard calls with `payload`.

    Validates:  none — internal, guard known to exist by the caller
    Fails with: never raises; a missing result or a non-zero guard exit -> not ok
    Invariants: pure measurement; writes nothing
    """
    def run() -> Optional[str]:
        result = _run_guard(guard, payload, cwd=cwd)
        if result is None:
            return "guard did not run"
        if result[0] != 0:
            return f"guard exit {result[0]}"
        return None

    return check_latency(run)


def _live_values(content: str) -> str:
    """`content` with the O-05 live-stage tokens replaced by this process's identity.

    Validates:  any string; `ps` runs only when @OWNER_START@ is present
    Fails with: OSError, subprocess.TimeoutExpired or CalledProcessError from ps (the
                caller reports a sandbox-prep FAILED)
    Invariants: read-only
    """
    if "@OWNER_START@" in content:
        start = subprocess.run(["ps", "-o", "lstart=", "-p", str(os.getpid())],
                               capture_output=True, text=True, check=True, timeout=30)
        content = content.replace("@OWNER_START@", start.stdout.strip())
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    return content.replace("@OWNER_PID@", str(os.getpid())).replace("@NOW@", now)


MERGE_TREES = ("ours", "theirs", "result")   # HEAD, the merged commit and the index
MERGE_KEYS = MERGE_TREES + ("merge_head", "git_file", "config", "cwd")
MERGE_CONFIG_KEY_RE = re.compile(r"diff\.[A-Za-z]+")    # the only settings a fixture may write
MERGE_ENTRIES = ("theirs", "absent")        # one per line of MERGE_HEAD
MERGE_HOME_TOKEN = "@HOME_DIR@"             # a home folder, joined only at build time
MERGE_ROOT_TOKEN = "@ROOT_DIR@"             # the superuser's home, a bare token, joined the same way
MERGE_REAL_GIT_DIR = ".git-real"            # where "git_file" moves the repository
MERGE_MUTANT = """import os, subprocess, sys
if os.path.exists(os.path.join(".git", "MERGE_HEAD")):
    sys.exit(0)
sys.exit(subprocess.run([sys.executable, "-I", "-B", {guard!r}],
                        input=sys.stdin.buffer.read(), timeout=30).returncode)
"""


def _merge_declared(data: object) -> bool:
    """True iff `data` declares a valid merge sandbox.

    A merge fixture has "cwd_repo": "merge", no "staged_files", and a "merge" object:
      "ours", "theirs", "result" -> whole trees (HEAD, the merged commit, the index), each
                                    {relative path: non-empty text}
      "merge_head" (optional)    -> one entry per line of MERGE_HEAD, "theirs" or "absent" (a
                                    well-formed id of no object); default ["theirs"]
      "git_file" (optional)      -> bool: .git becomes a pointer file; default false
      "config" (optional)        -> {diff.<name>: non-empty text}, written to the repository's
                                    own configuration after the trees are built
      "cwd" (optional)           -> a folder of "result" that becomes the payload cwd
    In a tree, the token @HOME_DIR@ stands for a home folder and @ROOT_DIR@ for the superuser's.

    Validates:  the keys above and no others in "merge"; paths without "..", ".git" or empty
                parts
    Fails with: never fails; False, reported as a malformed fixture
    Invariants: pure
    """
    if not (isinstance(data, dict) and data.get("cwd_repo") == "merge"
            and "staged_files" not in data):
        return False
    merge = data.get("merge")
    if not (isinstance(merge, dict) and all(k in MERGE_KEYS for k in merge)):
        return False
    for name in MERGE_TREES:
        tree = merge.get(name)
        if not (isinstance(tree, dict) and tree):
            return False
        for rel, content in tree.items():
            if any(part in ("", "..", ".git") for part in rel.split("/")):
                return False
            if not (isinstance(content, str) and content):
                return False
    heads = merge.get("merge_head", ["theirs"])
    config = merge.get("config", {})
    if not (isinstance(config, dict)
            and all(MERGE_CONFIG_KEY_RE.fullmatch(k) and isinstance(v, str) and v
                    for k, v in config.items())):
        return False
    if "cwd" in merge:
        folder = merge["cwd"]
        if not (isinstance(folder, str)
                and not any(part in ("", "..", ".git") for part in folder.split("/"))
                and any(rel.startswith(folder + "/") for rel in merge["result"])):
            return False
    return (isinstance(heads, list) and len(heads) > 0
            and all(h in MERGE_ENTRIES for h in heads)
            and isinstance(merge.get("git_file", False), bool))


def _make_merge_sandbox(merge: dict) -> Optional[Path]:
    """A throwaway repository in the middle of a merge, or None when it cannot be prepared.

    The fixture format is described in _merge_declared. The parents are built with
    commit-tree and update-ref, `result` is staged with `add -A -f`, then MERGE_HEAD and
    `config` are written; `config` comes after the build, so it cannot affect it. The caller deletes the returned folder, which holds the git dir too.

    Validates:  none - internal, shape checked by _merge_declared
    Fails with: None on a git or OS failure or a timeout; the folder is deleted
    Invariants: writes only in its temporary folder; every git call has a timeout; no hook,
                signing or merge driver of the machine runs
    """
    try:
        sandbox = Path(tempfile.mkdtemp(prefix="loop-guard-merge-"))
    except OSError:
        return None
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update({"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"})
    options: List[str] = []
    for setting in (f"core.hooksPath={os.devnull}", f"core.excludesFile={os.devnull}",
                    f"core.attributesFile={os.devnull}", "core.autocrlf=false",
                    "commit.gpgsign=false", "user.name=loop guard selftest",
                    "user.email=selftest@example.invalid"):
        options += ["-c", setting]

    def git(*args: str) -> str:
        done = subprocess.run(["git", "-C", str(sandbox), *options, *args],
                              capture_output=True, timeout=30, env=env, check=True)
        return done.stdout.decode("utf-8", errors="replace").strip()

    def stage(tree: Dict[str, str]) -> None:
        for entry in sandbox.iterdir():
            if entry.name == ".git":
                continue
            if entry.is_dir():
                shutil.rmtree(entry)
            else:
                entry.unlink()
        for rel, content in tree.items():
            target = (sandbox / rel).resolve()
            if not target.is_relative_to(sandbox.resolve()):
                raise OSError("path leaves the sandbox")
            target.parent.mkdir(parents=True, exist_ok=True)
            home, root = "/" + "home", "/" + "root"
            text = content.replace(MERGE_HOME_TOKEN, home).replace(MERGE_ROOT_TOKEN, root)
            target.write_bytes(text.encode("utf-8"))
        git("add", "-A", "-f")

    try:
        git("init", "-q")
        stage(merge["ours"])
        git("update-ref", "HEAD", git("commit-tree", git("write-tree"), "-m", "ours"))
        stage(merge["theirs"])
        theirs = git("commit-tree", git("write-tree"), "-m", "theirs")
        git("update-ref", "refs/heads/theirs", theirs)
        stage(merge["result"])
        ids = {"theirs": theirs, "absent": "1" * len(theirs)}
        heads = "".join(f"{ids[h]}\n" for h in merge.get("merge_head", ["theirs"]))
        (sandbox / ".git" / "MERGE_HEAD").write_bytes(heads.encode("ascii"))
        for key, value in merge.get("config", {}).items():
            git("config", "--local", key, value)
        if merge.get("git_file", False):
            (sandbox / ".git").rename(sandbox / MERGE_REAL_GIT_DIR)
            (sandbox / ".git").write_bytes(f"gitdir: {MERGE_REAL_GIT_DIR}\n".encode("ascii"))
    except (OSError, subprocess.SubprocessError, UnicodeError):
        shutil.rmtree(sandbox, ignore_errors=True)
        return None
    return sandbox


def _fixture_cwd(fixture: dict, sandbox: Path) -> Path:
    """The payload cwd of a case: its sandbox, or the folder that "merge.cwd" names in it.

    Validates:  none - internal, shape checked by _merge_declared
    Fails with: never fails
    Invariants: pure; a fixture without "merge" gets the sandbox itself
    """
    return sandbox / fixture.get("merge", {}).get("cwd", "")


def _merge_mutant(guard: Path, fixtures: List[dict]) -> str:
    """"ok" when a guard that allows every merge allows each blocking merge fixture.

    That proves each of those fixtures fails against such a guard. The mutant is a temporary
    script that exits 0 when .git/MERGE_HEAD exists in its working directory and otherwise
    runs the real guard.

    Validates:  none - internal
    Fails with: "FAILED <detail>" when there is no blocking merge fixture, a sandbox fails,
                or the mutant does not exit 0 on one of them
    Invariants: never changes the guard; deletes its folders
    """
    blocking = [f for f in fixtures
                if f.get("cwd_repo") == "merge" and f.get("expected") == "block"]
    if not blocking:
        return "FAILED no blocking merge fixture"
    try:
        with tempfile.TemporaryDirectory(prefix="loop-guard-mutant-") as folder:
            mutant = Path(folder) / "mutant.py"
            mutant.write_text(MERGE_MUTANT.format(guard=str(guard)), encoding="utf-8")
            for fixture in blocking:
                fid = str(fixture["id"])
                sandbox = _make_merge_sandbox(fixture["merge"])
                if sandbox is None:
                    return f"FAILED {fid}: sandbox not prepared"
                try:
                    payload = json.dumps({"tool_name": fixture["tool_name"],
                                          "tool_input": fixture["tool_input"],
                                          "cwd": str(_fixture_cwd(fixture, sandbox))})
                    result = _run_guard(mutant, payload, cwd=sandbox)
                finally:
                    shutil.rmtree(sandbox, ignore_errors=True)
                if result is None or result[0] != 0:
                    code = "none" if result is None else result[0]
                    return f"FAILED {fid}: mutant exit {code}"
    except OSError as e:
        return f"FAILED {type(e).__name__}"
    return "ok"


def _make_sandbox(staged_files: Dict[str, str]) -> Optional[Path]:
    """Prepare a throwaway git repo with `staged_files` staged (card O-02 section 5.3,
    J-5). Returns the sandbox dir for the caller to delete with shutil.rmtree, or None on
    any git/OS failure (the caller reports it as a sandbox-prep FAILED).

    Validates:  staged_files -> a dict of repo-relative path -> non-empty content
                (shape-checked by main())
    Fails with: never raises; git init / config / add failure, git unavailable or
                timeout -> None; a rel escaping the sandbox -> None (containment guard)
    Invariants: writes only under a temp dir it deletes on failure; never touches the
                working tree; every git call bounded by timeout=30
    """
    sandbox: Optional[Path] = None
    try:
        sandbox = Path(tempfile.mkdtemp(prefix="loop-guard-case-"))
    except OSError:
        return None
    failed = False
    try:
        for args in (("init", "-q"),
                     ("config", "user.name", "loop guard selftest"),
                     ("config", "user.email", "selftest@example.invalid")):
            done = subprocess.run(["git", "-C", str(sandbox), *args],
                                  capture_output=True, timeout=30)
            if done.returncode != 0:
                failed = True
                break
        if not failed:
            for rel, content in staged_files.items():
                target = (sandbox / rel).resolve()
                if not target.is_relative_to(sandbox.resolve()):
                    failed = True
                    break
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(_live_values(content), encoding="utf-8")
        if not failed:
            done = subprocess.run(["git", "-C", str(sandbox), "add", "-A", "-f"],
                                  capture_output=True, timeout=30)
            if done.returncode != 0:
                failed = True
    except (OSError, subprocess.SubprocessError, UnicodeError):
        failed = True
    if failed:
        shutil.rmtree(sandbox, ignore_errors=True)
        return None
    return sandbox


def _check_fixture(guard: Path, fixture: dict,
                   capped: List[str]) -> Tuple[str, Optional[int]]:
    """Assert one fixture's declared outcome against the guard. Returns
    ('ok', None) or ('FAILED <detail>', <fixture_count_when_failed>).

    Validates:  fixture -> parsed JSON dict already shape-checked by main();
                capped -> ids of this run's rows that used all their latency samples
                (owned by main(); appended to here; non-empty stops further sampling)
    Fails with: never raises; every outcome mis-match becomes a FAILED detail
    Invariants: reads only through _run_guard; a 'cwd_repo': 'git' case runs the guard
                with subprocess cwd = and payload 'cwd' = its throwaway sandbox (J-5)
                and deletes the sandbox afterwards; machine-independent detail strings
    """
    fid = str(fixture["id"])
    expected = str(fixture["expected"])
    sandbox: Optional[Path] = None
    try:
        if fixture.get("cwd_repo") is not None:
            sandbox = (_make_merge_sandbox(fixture["merge"]) if fixture["cwd_repo"] == "merge"
                       else _make_sandbox(fixture["staged_files"]))
            if sandbox is None:
                return "FAILED sandbox git init/add failed", None
        payload = json.dumps({
            "id": fid, "rule": fixture.get("rule", ""), "expected": expected,
            "tool_name": fixture["tool_name"], "tool_input": fixture["tool_input"],
            **({"cwd": str(_fixture_cwd(fixture, sandbox))} if sandbox is not None else {}),
        })
        run_cwd = sandbox if sandbox is not None else guard.parent.parent
        result = _run_guard(guard, payload, cwd=run_cwd)
        if result is None:
            return f"FAILED {GUARD_REL} missing", None
        code, out, err = result
        if expected == "allow":
            if code is None:
                return "FAILED guard did not run", None
            if code != 0:
                return f"FAILED allow: guard exit {code}", code
            if out:
                return "FAILED allow: guard printed stdout", out
            if err:
                return "FAILED allow: guard printed stderr", 1
            if capped:
                return ("FAILED latency not measured (an earlier case exceeded the limit)",
                        1)
            latency = _latency(guard, payload, run_cwd)
            if not latency.ok:
                if latency.fastest_ms is not None:  # every sample was used
                    capped.append(fid)
                return f"FAILED latency {latency.detail}", 1
            print(f"latency {fid}: {latency.detail}")
            return "ok", None
        if code != 2:
            return f"FAILED block: guard exit {code} (expected 2)", code
        if out:
            return "FAILED block: guard printed stdout", out
        # Exact per-rule reason (J-3 / O-03): a home-path block must never satisfy a
        # pycache fixture and vice versa, so the whole stderr line is pinned.
        expected_err = f"loop_guard: blocked: {fixture['rule']}\n"
        if err != expected_err:
            return (f"FAILED block: guard stderr is not exactly "
                    f"'loop_guard: blocked: {fixture['rule']}'"), 1
        return "ok", None
    finally:
        if sandbox is not None:
            shutil.rmtree(sandbox, ignore_errors=True)


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: loop_guard_selftest.py <repo>", file=sys.stderr)
        return 2
    repo = Path(sys.argv[1]).resolve()
    fixture_dir = repo / FIXTURES_REL
    guard = repo / GUARD_REL

    if not repo.is_dir():
        print(f"FAILED repo {repo} is not a directory", file=sys.stderr)
        return 1
    if not fixture_dir.is_dir() or not list(fixture_dir.glob("*.json")):
        print(f"FAILED {FIXTURES_REL} missing or has no *.json fixtures", file=sys.stderr)
        return 1

    fixtures: List[dict] = []
    ids: List[str] = []
    malformed = 0
    for path in sorted(fixture_dir.glob("*.json")):
        fid = path.stem
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:  # ValueError: bad JSON or bad UTF-8
            malformed += 1
            print(f"{fid}: FAILED malformed fixture: {type(e).__name__}")
            continue
        sandbox_decl = data.get("cwd_repo") if isinstance(data, dict) else None
        staged_files = data.get("staged_files") if isinstance(data, dict) else None
        cwd_ok = True
        if sandbox_decl is not None or staged_files is not None:
            cwd_ok = (
                sandbox_decl == "git"
                and isinstance(staged_files, dict) and len(staged_files) > 0
                and all(
                    isinstance(k, str) and k and not k.startswith("/")
                    and ".." not in k.split("/")
                    and isinstance(v, str) and v
                    for k, v in staged_files.items())
            )
        well_formed = (
            isinstance(data, dict)
            and str(data.get("id", "")) == fid
            and isinstance(data.get("rule"), str) and len(data["rule"]) > 0
            and str(data.get("expected", "")) in ALLOWED_EXPECTED
            and isinstance(data.get("tool_name"), str) and len(data["tool_name"]) > 0
            and isinstance(data.get("tool_input"), dict)
            and ((cwd_ok and "merge" not in data) or _merge_declared(data))
        )
        if not well_formed or fid in ids:
            malformed += 1
            print(f"{fid}: FAILED malformed fixture (id/rule/tool_name/tool_input/expected)")
            ids.append(fid)
            continue
        ids.append(fid)
        fixtures.append(data)

    if not fixtures:
        print("cases: 0; ok: 0; failed: 1", file=sys.stderr)
        return 1

    ok, failed = 0, malformed
    capped: List[str] = []
    for data in fixtures:
        detail, _ = _check_fixture(guard, data, capped)
        fid = str(data["id"])
        if detail == "ok":
            ok += 1
            print(f"{fid}: ok")
        else:
            failed += 1
            print(f"{fid}: {detail}")

    # Embedded N-malformed: the guard fed '{}' and 'not json' must exit 2 with
    # a 'malformed input' stderr (deny on malformed trust-boundary input, DP6).
    malformed_ok = True
    for raw in ("{}", "not json"):
        result = _run_guard(guard, raw)
        if result is None or result[0] != 2 or "malformed input" not in result[2]:
            malformed_ok = False
            break
    if malformed_ok:
        print("N-malformed: ok")
    else:
        print("N-malformed: FAILED guard did not exit 2 with a 'malformed input' stderr")
        failed += 1

    # AC-5 (--status, O-03): the guard's self-report must exit 0 and print exactly
    # one line: the full declared banner (EXPECTED_STATUS_LINE). The report line is styled '--status: ok|FAILED <detail>'
    # (leading '-' so check 18's per-fixture ok-line regexp does not count it).
    status_ok = True
    status_detail = ""
    if guard.is_file():
        done = subprocess.run(
            [sys.executable, "-I", "-B", str(guard), "--status"],
            input=b"", capture_output=True,
            cwd=str(guard.parent.parent), timeout=30,
        )
        status_out = done.stdout.decode("utf-8", errors="replace")
        if done.returncode != 0:
            status_ok, status_detail = False, f"exit {done.returncode}"
        elif status_out.splitlines() != [EXPECTED_STATUS_LINE] or done.stderr:
            status_ok = False
            status_detail = f"expected only '{EXPECTED_STATUS_LINE}', got {status_out!r}"
        else:
            print(EXPECTED_STATUS_LINE)
    else:
        status_ok, status_detail = False, f"{GUARD_REL} missing"
    if status_ok:
        print("--status: ok")
    else:
        print(f"--status: FAILED {status_detail}")
        failed += 1

    # AC-6: the blocking merge fixtures must fail against a guard that allows every merge.
    # Styled with leading dashes, like --status, so check 18 does not count it as a fixture.
    mutant_detail = _merge_mutant(guard, fixtures)
    print(f"--merge-mutant: {mutant_detail}")
    if mutant_detail != "ok":
        failed += 1

    n = len(fixtures) + malformed
    print(f"cases: {n}; ok: {ok}; failed: {failed}")
    return 0 if (ok == n and failed == 0) else 1


if __name__ == "__main__":
    sys.exit(main())