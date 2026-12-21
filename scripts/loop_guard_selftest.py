#!/usr/bin/env python3
"""Self-test harness for the loop guard (O-01 walking skeleton).

CLI:
  loop_guard_selftest.py <repo>

Runs each PreToolUse allow fixture under <repo>/hooks/fixtures/cases/ through the
guard at <repo>/scripts/loop_guard.py (via subprocess, never imported), an embedded
N-malformed deny assertion (the guard fed '{}' and 'not json' must exit 2 with a
'malformed input' stderr), and a '--status' assertion (the guard invoked with
'--status' must exit 0 and print a line containing both 'loop_guard active' and
'allow-by-default'). Prints one '<id>: ok|FAILED <detail>' line per fixture, an
'N-malformed: ok|FAILED' line, a '--status: ok|FAILED <detail>' line, an optional
'latency <id>: X ms' line per allow case that passes (median of 3 runs), and a
final 'cases: <n>; ok: <n>; failed: <n>' summary where <n> is the fixture count and
the embedded N-malformed and --status assertions are reflected only in <failed>.
Exit 0 iff every assertion holds.

Contract (section 5.3 of odd/P160-hooks/outcomes/O-01-hook-skeleton.md):
  loop_guard_selftest.py.main(repo)
    Validates:  repo -> an existing directory with hooks/fixtures/cases/*.json (>=1) and
                scripts/loop_guard.py; every fixture id is unique; every fixture declares
                id, rule, tool_name, tool_input and expected in {"allow","block"}
    Fails with: missing repo/fixtures/guard, a malformed fixture, or an assertion that
                fails -> it prints '<id>: FAILED <detail>' and exits 1; an allow case whose
                guard exits !=0 or prints stdout -> FAILED; an allow case whose median
                latency >= 50 ms -> FAILED; the embedded N-malformed assertion (guard fed
                '{}' and 'not json') whose guard does not exit 2 with a 'malformed input'
                stderr -> FAILED
    Invariants: runs the guard via subprocess (never imports it); writes nothing to the
                working tree; stdout is machine-independent (repo-relative paths only)
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path
from typing import List, Optional, Tuple

LATENCY_MAX_MS = 50.0                       # NFR-1 bound (map), AC-4 failure path
FIXTURES_REL = Path("hooks") / "fixtures" / "cases"
GUARD_REL = Path("scripts") / "loop_guard.py"
ALLOWED_EXPECTED = ("allow", "block")


def _run_guard(guard: Path, payload: str) -> Optional[Tuple[int, str, str]]:
    """Run the guard with `payload` on stdin; return (exit, stdout, stderr), or
    None when the guard is absent or fails to launch.

    Validates:  payload -> any string (caller guarantees a JSON fixture)
    Fails with: never raises; a missing/unlaunchable guard -> None
    Invariants: subprocess only; never imports the guard; writes nothing to disk
    """
    if not guard.is_file():
        return None
    try:
        done = subprocess.run(
            [sys.executable, "-I", "-B", str(guard)],
            input=payload.encode("utf-8"), capture_output=True,
            cwd=str(guard.parent.parent), timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return (done.returncode,
            done.stdout.decode("utf-8", errors="replace"),
            done.stderr.decode("utf-8", errors="replace"))


def _median_ms(guard: Path, payload: str) -> Optional[float]:
    """Median wall-clock of 3 guard runs for `payload` in ms; None if the guard
    does not exit 0 on any run (e.g. a payload the guard rejects).

    Validates:  none — internal, guard known to exist by the caller
    Fails with: never raises; unschedulable guard -> None
    Invariants: pure measurement; writes nothing
    """
    samples: List[float] = []
    for _ in range(3):
        start = time.perf_counter()
        code, _, _ = _run_guard(guard, payload) or (-1, "", "")
        elapsed = (time.perf_counter() - start) * 1000.0
        if code != 0:
            return None
        samples.append(elapsed)
    samples.sort()
    return samples[len(samples) // 2]


def _check_fixture(guard: Path, fixture: dict) -> Tuple[str, Optional[int]]:
    """Assert one fixture's declared outcome against the guard. Returns
    ('ok', None) or ('FAILED <detail>', <fixture_count_when_failed>).

    Validates:  fixture -> parsed JSON dict already shape-checked by main()
    Fails with: never raises; every outcome mis-match becomes a FAILED detail
    Invariants: reads only through _run_guard; machine-independent detail strings
    """
    fid = str(fixture["id"])
    expected = str(fixture["expected"])
    payload = json.dumps({
        "id": fid, "rule": fixture.get("rule", ""), "expected": expected,
        "tool_name": fixture["tool_name"], "tool_input": fixture["tool_input"],
    })
    result = _run_guard(guard, payload)
    if result is None:
        return f"FAILED {GUARD_REL} missing", None
    code, out, err = result
    if expected == "allow":
        if code is None:
            return "FAILED guard did not run", None
        if code != 0:
            return f"FAILED allow: guard exit {code}", code
        if out.strip():
            return "FAILED allow: guard printed stdout", out
        median = _median_ms(guard, payload)
        if median is not None:
            print(f"latency {fid}: {median:.1f} ms")
            if median >= LATENCY_MAX_MS:
                return f"FAILED latency {median:.1f} ms >= {LATENCY_MAX_MS:.0f} ms", 1
        return "ok", None
    if code != 2:
        return f"FAILED block: guard exit {code} (expected 2)", code
    if not err.strip():
        return "FAILED block: guard printed no rule-naming stderr", 1
    return "ok", None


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
    for path in sorted(fixture_dir.glob("*.json")):
        fid = path.stem
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            print(f"{fid}: FAILED malformed fixture: {type(e).__name__}")
            continue
        well_formed = (
            isinstance(data, dict)
            and str(data.get("id", "")) == fid
            and isinstance(data.get("rule"), str) and len(data["rule"]) > 0
            and str(data.get("expected", "")) in ALLOWED_EXPECTED
            and isinstance(data.get("tool_name"), str) and len(data["tool_name"]) > 0
            and isinstance(data.get("tool_input"), dict)
        )
        if not well_formed or fid in ids:
            print(f"{fid}: FAILED malformed fixture (id/rule/tool_name/tool_input/expected)")
            ids.append(fid)
            continue
        ids.append(fid)
        fixtures.append(data)

    if not fixtures:
        print("cases: 0; ok: 0; failed: 1", file=sys.stderr)
        return 1

    ok, failed = 0, 0
    for data in fixtures:
        detail, _ = _check_fixture(guard, data)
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

    # AC-4 (--status): the guard's self-report must exit 0 and print a single
    # line carrying both 'loop_guard active' and 'allow-by-default'.  The report
    # line is styled '--status: ok|FAILED <detail>' (leading '-' so check 18's
    # per-fixture ok-line regexp does not count it as a fixture).
    status_ok = True
    status_detail = ""
    if guard.is_file():
        done = subprocess.run(
            [sys.executable, "-I", "-B", str(guard), "--status"],
            input=b"", capture_output=True,
            cwd=str(guard.parent.parent), timeout=30,
        )
        status_out = done.stdout.decode("utf-8", errors="replace")
        status_line = next(
            (l for l in status_out.splitlines()
             if "loop_guard active" in l and "allow-by-default" in l), "")
        if done.returncode != 0:
            status_ok, status_detail = False, f"exit {done.returncode}"
        elif not status_line:
            status_ok, status_detail = False, "no 'loop_guard active' + 'allow-by-default' line"
        else:
            print(status_line)
    else:
        status_ok, status_detail = False, f"{GUARD_REL} missing"
    if status_ok:
        print("--status: ok")
    else:
        print(f"--status: FAILED {status_detail}")
        failed += 1

    n = len(fixtures)
    print(f"cases: {n}; ok: {ok}; failed: {failed}")
    return 0 if (ok == n and failed == 0) else 1


if __name__ == "__main__":
    sys.exit(main())