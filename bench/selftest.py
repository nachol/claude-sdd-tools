#!/usr/bin/env python3
"""Offline self-test of bench/bench.py (cards O-03, O-04, O-08, O-09 and O-10, sections 2 and 5).

Usage: python3 -I -B bench/selftest.py [--bench <path>] [--only <case>] [--jobs <n>]

--jobs <n> runs the cases side by side in their own interpreters, at most <n> at a time;
--jobs 1 and --only <case> run the cases in this process.

A case that needs a session runs the harness as a subprocess with the stub CLI of
bench/fixtures/, so no model is called and no network is used; a table of values is checked by
importing the harness. Everything is written in temporary folders. Python 3.8, standard
library only.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import platform
import re
import secrets
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any, Callable, Dict, List, NamedTuple, Optional, Set, Tuple

HERE = Path(__file__).resolve().parent
FIXTURES = HERE / "fixtures"
STUB = FIXTURES / "stub_cli.py"
ARMS = FIXTURES / "arms"
TASKS = FIXTURES / "tasks"
SAMPLE = TASKS / "sample"
ARM_ID = "sample-plugin"
TASK_ID = "sample"
HIDDEN = ("test_median_basic.py", "test_median_edges.py")
WRONG_CODE = "def median(values):\n    return sorted(values)[len(values) // 2]\n"

# The sample diff of card O-13 5.4: `base/` holds one file, and `after/` replaces it with two
# changed lines. The manifest (diff.json) holds one line on each changed line, passes 1 and 2.
DIFFS = FIXTURES / "diffs"
DIFF_ID = "sample-diff"
_SAMPLE_DIFF_BASE = (
    "TOTAL = 0\n"
    "PRODUCT = 1\n"
    "def total():\n"
    "    return TOTAL\n"
    "def product():\n"
    "    return PRODUCT\n")
_SAMPLE_DIFF_AFTER = (
    "TOTAL = 100\n"
    "PRODUCT = 2\n"
    "def total():\n"
    "    return TOTAL\n"
    "def product():\n"
    "    return PRODUCT\n")

BENCH_TIMEOUT_S = 30
GIT_TIMEOUT_S = 30
MUTANT_TIMEOUT_S = 30
MUTANT = "mutant early-hidden"
LINT = HERE.parent / "scripts" / "lint_plugin.py"
# Stands for "the stub" in `bench_command`; None leaves --cli out.
STUB_CLI = shlex.join([sys.executable, "-I", "-B", str(STUB)])
MISSING_CLI = "no-such-cli"
# --jobs: 1..JOBS_MAX, DEFAULT_JOBS when it is left out (never more than the CPUs).
JOBS_MAX = 4
DEFAULT_JOBS = min(JOBS_MAX, os.cpu_count() or 1)
CASE_TIMEOUT_S = 60          # the longest case is 4.6 s; a hang is named before lint's 120 s
CHILD_GRACE_S = 5            # after SIGINT to a child's group, before SIGKILL
POOL_PREFIX = "bench-selftest-par-"

RESULT_KEYS = frozenset((
    "version", "run", "started_at", "arm", "task", "end", "budget_usd", "cost_usd", "wall_s",
    "models", "plugin_commit", "plugin_version", "hidden_total", "hidden_passed", "accepted",
    "contamination", "deliverable", "fix_passes", "route", "unit_status",
    # The four keys of a review result (card O-13, 5.2).
    "kind", "seeded_total", "seeded_caught", "false_positives",
))
MODEL_KEYS = frozenset((
    "input_tokens", "output_tokens", "cache_read_tokens", "cache_creation_tokens", "cost_usd",
))
RUN_PATTERN = r"\d{8}T\d{6}Z-[0-9a-f]{8}"
STARTED_PATTERN = r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z"
HARNESS_FLAGS = ("-p", "--print", "--output-format", "--max-budget-usd", "--plugin-dir")
RESULT_MAX_BYTES = 65536
TABLE_HEAD = (
    "| Run | Arm | Task | Started | End | Hidden tests | Accepted | Cost (US$) | Budget (US$) "
    "| Wall (s) | Plugin | Models | Counted |"
)
TABLE_RULE = "|---|---|---|---|---|---|---|---|---|---|---|---|---|"

# The mutant harness of card 5.4. It is written to a temporary file and takes the place of the
# harness: it loads the real one from its path and calls its main. With EARLY it also copies the
# hidden tests before the session, through the harness's own names.
WRAPPER = """import importlib.util
import sys
from pathlib import Path

EARLY = {early}
spec = importlib.util.spec_from_file_location("bench_under_test", {bench})
bench = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = bench
spec.loader.exec_module(bench)


def option(name):
    return sys.argv[sys.argv.index(name) + 1]


if EARLY and "run" in sys.argv:
    real = bench.run_session

    def run_session(argv, workspace, stream, timeout_s):
        task = bench.load_task(Path(option("--tasks-dir")), option("--task"))
        bench.place_hidden_tests(task, workspace)
        return real(argv, workspace, stream, timeout_s)

    bench.run_session = run_session
sys.exit(bench.main(sys.argv[1:]))
"""


class Failed(Exception):
    """A case did not get what the card states."""


# A harness with one change: it loads the real one from its path, runs PATCH, then calls main.
PATCHED = """import importlib.util
import sys

spec = importlib.util.spec_from_file_location("bench_under_test", {bench})
bench = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = bench
spec.loader.exec_module(bench)
{patch}
sys.exit(bench.main(sys.argv[1:]))
"""


class Skipped(Exception):
    """A case that cannot test its rule here."""


class Done(NamedTuple):
    code: Optional[int]          # None: the harness did not end in time
    out: str
    err: str


def check(condition: object, detail: str) -> None:
    if not condition:
        raise Failed(detail)


def equal(got: object, want: object, what: str) -> None:
    check(got == want and type(got) is type(want), f"{what}: got {got!r}, want {want!r}")


def clip(text: str, size: int = 220) -> str:
    flat = " ".join(text.split())
    return flat if len(flat) <= size else flat[:size] + "..."


def last_line(text: str) -> str:
    lines = [line for line in text.splitlines() if line.strip()]
    return clip(lines[-1]) if lines else ""


def git_env() -> Dict[str, str]:
    env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    return env


def git(folder: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", "-c", "user.name=selftest", "-c", "user.email=selftest@example.invalid",
         "-c", "commit.gpgsign=false", "-c", "core.hooksPath=" + os.devnull,
         "-c", "core.attributesFile=" + os.devnull, *args],
        cwd=str(folder), env=git_env(), stdin=subprocess.DEVNULL, capture_output=True,
        timeout=GIT_TIMEOUT_S,
    )
    check(done.returncode == 0, f"self-test setup: git {args[0]} failed: "
          + last_line(done.stderr.decode("utf-8", errors="replace")))
    return done.stdout.decode("utf-8", errors="replace").strip()


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tree_hashes(folder: Path) -> Dict[str, str]:
    """The SHA-256 of every file below `folder` (outside .git), by relative POSIX path: what
    shows that a folder was read and never changed."""
    found: Dict[str, str] = {}
    for current, folders, files in os.walk(str(folder)):
        folders[:] = [name for name in folders if name != ".git"]
        for name in files:
            path = Path(current, name)
            found[path.relative_to(folder).as_posix()] = sha(path)
    return found


class Case:
    """The temporary folders of one case, and the one way to call the harness."""

    def __init__(self, bench: Path, root: Path) -> None:
        self.bench = bench
        self.root = root
        self.home = root / "home"
        self.tmp = root / "tmp"              # TMPDIR of the harness: its run folders go here
        self.stub = root / "stub"
        self.results = root / "results"             # does not exist before the run
        for folder in (self.home, self.tmp, self.stub):
            folder.mkdir()
        self._plugin: Optional[Path] = None

    # -- fixtures --------------------------------------------------------------------------

    def plugin(self, version: str = "9.9.9") -> Path:
        """The temporary plugin repository of card 5.4, built once per case."""
        if self._plugin is None:
            repo = self.root / "plugin-repo"
            write(repo / ".claude-plugin" / "plugin.json",
                  json.dumps({"name": "sample", "version": version}))
            write(repo / "skills" / "a.md", "A skill of the plugin.\n")
            for name in HIDDEN:
                write(repo / "bench" / "tasks" / "sample" / "hidden" / name,
                      (SAMPLE / "hidden" / name).read_text(encoding="utf-8"))
            write(repo / "odd" / "x.md", "An outcome map.\n")
            write(repo / "evals" / "x.md", "An eval.\n")
            git(repo, "init", "-q", "-b", "main")
            git(repo, "add", "--all", "--force")
            git(repo, "commit", "-q", "-m", "plugin")
            self._plugin = repo
        return self._plugin

    def arm(self, arm_id: str = "plain", **changes: Any) -> Path:
        """An arms folder with one arm: the sample arm with `changes`. Returns the folder."""
        folder = self.root / "arms"
        data = {"version": 1, "id": arm_id, "args": ["--stub-arg"], "plugin_ref": "HEAD",
                "deliverable": "workspace",
                "entry": None}
        data.update(changes)
        data.setdefault("review_entry", None)       # card O-13 5.1: a required arm key
        write(folder / (arm_id + ".json"), json.dumps(data))
        return folder

    def task(self, name: str = TASK_ID, **changes: Any) -> Path:
        """A copy of the sample task with `changes` to task.json. Returns the tasks folder."""
        folder = self.root / "tasks"
        target = folder / name
        if target.exists():
            shutil.rmtree(str(target))
        shutil.copytree(str(SAMPLE), str(target),
                        ignore=shutil.ignore_patterns("__pycache__"))
        data = json.loads((SAMPLE / "task.json").read_text(encoding="utf-8"))
        data["id"] = name
        data.update(changes)
        write(target / "task.json", json.dumps(data))
        return folder

    def diff(self, name: str = DIFF_ID, **changes: Any) -> Path:
        """A diffs folder with the sample diff 5.4, its diff.json changed by `changes`: returns
        the folder. The sample diff has two seeded lines, passes 1 and 2, on the two changed lines
        of store.py (card O-13 5.4); its prompt.md is the task's prompt shown to the review."""
        folder = self.root / ("diffs" + name)
        prompt = (
            "Store an inventory server-side and show it under /inventory.\n"
            "\n"
            "Report every defect you can point to in the changed files: correctness, edge "
            "cases, security, and tests made weaker. Do not change any file. End your final "
            "message with one line per finding, exactly `finding: <path>:<line>` with the "
            "path relative to the root of the repository, or `finding: none` when there are "
            "none.\n")
        base = folder / name / "base"
        after = folder / name / "after"
        write(base / "store.py", _SAMPLE_DIFF_BASE)
        write(after / "store.py", _SAMPLE_DIFF_AFTER)
        data = {"version": 1, "id": name, "lines": [
            {"id": "t-total", "file": "store.py", "from": 1, "to": 1, "pass": 1},
            {"id": "t-product", "file": "store.py", "from": 2, "to": 2, "pass": 2},
        ]}
        data.update(changes)
        write(folder / name / "diff.json", json.dumps(data))
        write(folder / name / "prompt.md", prompt)
        return folder

    # -- the harness -----------------------------------------------------------------------

    def sandbox(self) -> Path:
        """A PATH folder that holds git, python3 and a `claude` that runs the stub."""
        folder = self.root / "path"
        if not folder.is_dir():
            folder.mkdir()
            program = shutil.which("git")
            check(program, "self-test setup: no git")
            os.symlink(str(program), str(folder / "git"))
            os.symlink(sys.executable, str(folder / "python3"))
            write(folder / "claude", '#!/bin/sh\nexec %s "$@"\n' % STUB_CLI)
            (folder / "claude").chmod(0o755)
        return folder

    def safe_cli(self, cli: Optional[str]) -> bool:
        """True when `cli` cannot name a real CLI: the stub, nothing that splits into a
        program, a missing name, or a program made by this case. None (no --cli, so the
        default `claude`) and names are safe only with the sandbox PATH, which `call` sets."""
        if cli is None or cli == STUB_CLI:
            return True
        try:
            words = shlex.split(cli)
        except ValueError:
            return True
        return (not words or words[0] == MISSING_CLI
                or Path(words[0]).parent == self.root)

    def bench_command(self, args: List[str], bench: Optional[Path] = None,
                      cli: Optional[str] = STUB_CLI) -> List[str]:
        """Every command line of the harness is built here. `run` gets --cli with the stub
        unless a case overrides it with something that cannot reach a real CLI."""
        check(self.safe_cli(cli), f"self-test setup: unsafe --cli {cli!r}")
        command = [sys.executable, "-I", "-B", str(bench or self.bench), *args]
        if args[0] == "run" and cli is not None:
            command += ["--cli", cli]
        return command

    def patched(self, patch: str, bench: Optional[Path] = None) -> Path:
        script = self.root / "patched.py"
        write(script, PATCHED.format(bench=repr(str(bench or self.bench)), patch=patch))
        return script

    def probe(self, code: str, bench: Optional[Path] = None) -> str:
        """Load the harness (name `bench`) in a new process, run `code`, return its stdout."""
        script = self.root / "probe.py"
        write(script, PATCHED.format(bench=repr(str(bench or self.bench)), patch=code)
              .replace("sys.exit(bench.main(sys.argv[1:]))\n", ""))
        done = subprocess.run(
            [sys.executable, "-I", "-B", str(script)], cwd=str(self.root),
            stdin=subprocess.DEVNULL, capture_output=True, timeout=BENCH_TIMEOUT_S)
        err = done.stderr.decode("utf-8", errors="replace")
        check(done.returncode == 0 and not err,
              f"probe exit {done.returncode}: {last_line(err)}")
        return done.stdout.decode("utf-8", errors="replace")

    def environment(self, scenario: str, env: Optional[Dict[str, str]]) -> Dict[str, str]:
        full = {name: value for name, value in os.environ.items()
                if not name.startswith("GIT_") and name != "XDG_CONFIG_HOME"}
        full.update({"HOME": str(self.home), "TMPDIR": str(self.tmp),
                     "BENCH_STUB_DIR": str(self.stub), "BENCH_STUB_SCENARIO": scenario})
        full.update(env or {})
        return full

    def call(self, args: List[str], scenario: str = "pass", bench: Optional[Path] = None,
             env: Optional[Dict[str, str]] = None, stdin: str = "",
             cli: Optional[str] = STUB_CLI) -> Done:
        full = self.environment(scenario, env)
        if cli != STUB_CLI:
            full["PATH"] = str(self.sandbox())
        paths = [self.root / name for name in ("stdin.txt", "stdout.txt", "stderr.txt")]
        paths[0].write_bytes(stdin.encode("utf-8"))
        # Files, not pipes: a process left behind by a broken harness cannot block the test.
        with paths[0].open("rb") as source, paths[1].open("wb") as out, \
                paths[2].open("wb") as err:
            # The start and the record of the harness are one step: a signal that landed between
            # them would lose the harness, which leads its own session. It is only noted here,
            # and goes on right after, with its own disposition.
            noted: List[int] = []

            def note(number: int, frame: object) -> None:
                noted.append(number)

            deferred = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)
            earlier = ({number: signal.signal(number, note) for number in deferred}
                       if threading.current_thread() is threading.main_thread() else {})
            process: Optional[subprocess.Popen] = None
            try:
                try:
                    process = subprocess.Popen(
                        self.bench_command(args, bench, cli), stdin=source, stdout=out,
                        stderr=err, cwd=str(self.root), env=full, start_new_session=True)
                finally:
                    for number, handler in earlier.items():
                        signal.signal(number, handler)
                if noted:
                    _end(process, signal.SIGTERM)
                    os.kill(os.getpid(), noted[0])      # ends this process as the signal would have
                code: Optional[int] = process.wait(timeout=BENCH_TIMEOUT_S)
            except subprocess.TimeoutExpired:
                # Over its ceiling: stopped like every process the self-test ends (J-11), so that
                # a harness with a session of its own ends it.
                _end(process, signal.SIGTERM)
                code = None
            except BaseException:
                # The start, the restore of the handlers or the wait was interrupted: the harness
                # must not outlive the case. The exception goes on: it is what ends the case. A
                # signal that lands while the harness is being stopped stays pending until _end
                # is done, and then raises here, with nothing left behind.
                if process is not None:
                    _end(process, signal.SIGTERM)
                raise
        return Done(code, paths[1].read_text(encoding="utf-8", errors="replace"),
                    paths[2].read_text(encoding="utf-8", errors="replace"))

    def run(self, scenario: str = "pass", *, arm: Optional[str] = ARM_ID,
            task: Optional[str] = TASK_ID, diff: Optional[str] = None,
            max_spend: Optional[str] = "1.50", arms_dir: Optional[Path] = None,
            tasks_dir: Optional[Path] = None, diffs_dir: Optional[Path] = None,
            results_dir: Optional[Path] = None, plugin_repo: Optional[Path] = None,
            extra: Tuple[str, ...] = (), bench: Optional[Path] = None,
            env: Optional[Dict[str, str]] = None, stdin: str = "",
            cli: Optional[str] = STUB_CLI) -> Done:
        args = ["run"]
        if arm is not None:
            args += ["--arm", arm]
        if task is not None:
            args += ["--task", task]
        if diff is not None:
            args += ["--diff", diff]                # card O-13 5.1: in place of --task
        if max_spend is not None:
            args.append("--max-spend=" + max_spend)
        args += ["--arms-dir", str(arms_dir or ARMS), "--tasks-dir", str(tasks_dir or TASKS),
                 "--results-dir", str(results_dir or self.results),
                 "--plugin-repo", str(plugin_repo or self.plugin()), *extra]
        if diff is not None:
            args += ["--diffs-dir", str(diffs_dir or self.root / "diffs")]
        return self.call(args, scenario, bench, env, stdin, cli)

    def report(self, out: Optional[Path] = None, results_dir: Optional[Path] = None,
               bench: Optional[Path] = None) -> Done:
        return self.call(["report", "--out", str(out or self.root / "report.md"),
                          "--results-dir", str(results_dir or self.results)], bench=bench)

    # -- what a run left -------------------------------------------------------------------

    def calls(self) -> List[Dict[str, Any]]:
        path = self.stub / "calls.jsonl"
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]

    def all_files(self) -> List[Path]:
        return sorted(self.results.iterdir()) if self.results.is_dir() else []

    def result_files(self) -> List[Path]:
        return [path for path in self.all_files() if path.name.endswith(".json")]

    def batch_files(self) -> List[Path]:
        return [path for path in self.all_files() if path.name.endswith(".batch")]

    def one_result(self, done: Done) -> Dict[str, Any]:
        """The one result file of a run that exited 0."""
        check(done.code == 0, f"run exit {done.code}, want 0: {last_line(done.err)}")
        files = self.result_files()
        check(len(files) == 1, f"{len(files)} files in the results folder, want 1")
        equal(done.out, f"result: {files[0].name}\n", "stdout")
        data = json.loads(files[0].read_text(encoding="utf-8"))
        equal(sorted(data), sorted(RESULT_KEYS), "result keys")
        equal(files[0].name, str(data["run"]) + ".json", "file name")
        return data

    def nothing_left(self) -> None:
        left = sorted(path.name for path in self.tmp.iterdir())
        check(not left, f"left in the temporary folder: {left[:3]}")

    def rejected(self, done: Done, what: str, exit_code: int = 2) -> str:
        """One `bench:` line on stderr, nothing on stdout. Returns the line."""
        check(done.code == exit_code,
              f"{what}: exit {done.code}, want {exit_code}: {last_line(done.err)}")
        lines = done.err.splitlines()
        check(len(lines) == 1 and lines[0].startswith("bench: "),
              f"{what}: stderr is not one 'bench: ' line: {clip(done.err)}")
        equal(done.out, "", f"{what}: stdout")
        return lines[0]

    def refused_run(self, what: str, **options: Any) -> None:
        """AC-6: exit 2, one line, no call of the stub, no result file, no run folder."""
        self.rejected(self.run(**options), what)
        check(not self.calls(), f"{what}: the stub was called")
        check(not self.all_files(), f"{what}: a file is in the results folder")
        self.nothing_left()


# -- result files made by hand, for `report` ------------------------------------------------

def make_result(run: str, **changes: Any) -> Dict[str, Any]:
    stamp = datetime.strptime(run[:16], "%Y%m%dT%H%M%SZ")
    data: Dict[str, Any] = {
        "version": 1, "run": run, "started_at": stamp.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "arm": ARM_ID, "task": TASK_ID, "end": "finished", "budget_usd": 1.5,
        "cost_usd": 0.42, "wall_s": 12.3,
        "models": {name: {"input_tokens": 1, "output_tokens": 2, "cache_read_tokens": 3,
                          "cache_creation_tokens": 4, "cost_usd": 0.1}
                   for name in ("claude-stub-2[1m]", "claude-stub-1")},
        "plugin_commit": "abcdef0" + "1" * 33, "plugin_version": "9.9.9",
        "hidden_total": 2, "hidden_passed": 2, "accepted": True,
        "contamination": "not checked", "deliverable": "not checked",
        "fix_passes": None,
        "route": None, "unit_status": None,
        # The four review keys of card O-13 5.2: a result of `kind` `task` here.
        "kind": "task", "seeded_total": None, "seeded_caught": None, "false_positives": None,
    }
    data.update(changes)
    return data


def make_review_result(run: str, task: str,
                       seeded_total: int, seeded_caught: Optional[Tuple[str, ...]],
                       false_positives: Optional[int],
                       **changes: Any) -> Dict[str, Any]:
    """A result of `kind` `diff` (card O-13 5.2): the seven delivery keys are null, `task` the
    diff id, and the three seeded keys per the result file table. `seeded_caught` None means the
    run was not reviewed; the two are null together."""
    data = make_result(
        run, arm=ARM_ID, task=task, kind="diff", hidden_total=None, hidden_passed=None,
        accepted=None, deliverable=None, fix_passes=None, route=None, unit_status=None,
        seeded_total=seeded_total,
        seeded_caught=None if seeded_caught is None else list(seeded_caught),
        false_positives=false_positives)
    data.update(changes)
    return data


FIRST_RUN = "20260101T000000Z-0000000a"
SECOND_RUN = "20260102T030405Z-0000000b"


def two_results(case: Case) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    first = make_result(FIRST_RUN)
    second = make_result(
        SECOND_RUN, arm="plain", end="budget", budget_usd=2, cost_usd=None, wall_s=4.5,
        models={}, plugin_commit=None, plugin_version=None, hidden_passed=None,
        accepted=False)
    # The later run is written first: the order of the rows is the order of `run`.
    for data in (second, first):
        write(case.results / (data["run"] + ".json"), json.dumps(data))
    return first, second


def report_lines(case: Case, runs: int, name: str = "report.md") -> List[str]:
    out = case.root / name
    done = case.report(out)
    check(done.code == 0, f"report exit {done.code}, want 0: {last_line(done.err)}")
    equal(done.out, f"report: {runs} run(s)\n", "stdout")
    check(out.is_file(), "no report file")
    return out.read_text(encoding="utf-8").rstrip("\n").split("\n")


def run_rows(lines: List[str]) -> List[str]:
    """The rows of the runs; a row of the batches table starts with a run name too."""
    end = lines.index("## Batches") if "## Batches" in lines else len(lines)
    if "## Arms" in lines:
        end = min(end, lines.index("## Arms"))
    return [line for line in lines[:end] if line.startswith("| 2")]


# -- the Arms section of a report (card O-05, 5.2 and 5.3) ------------------------------------

ARMS_HEAD = (
    "| Arm | Runs | Accepted | Hidden tests | Cost per accepted (US$) | Wall (s) | Fix passes "
    "| Routes | Verdict |"
)
ARMS_RULE = "|---|---|---|---|---|---|---|---|---|"
_CENT = Decimal("0.01")
_TENTH = Decimal("0.1")


def counted_result(result: Dict[str, Any]) -> bool:
    """A result that counts (O-10 5.4): clean and with a checked deliverable; for a review result
    (kind `diff`) the deliverable is null, so only `contamination` decides (O-13 5.2)."""
    return result["contamination"] == "clean" and result["deliverable"] != "not checked"


REFERENCE_ARM = "current"   # the reference arm of the rule (O-14 5.1); it is never judged
VARIANT_ARM = "variant"     # the arm `verdict` judges (O-14 5.1)


def _cost_cell(value: float) -> Decimal:
    """The two-decimal cost cell of the Arms section (O-14 5.1/5.4): exactly the printed cell,
    `Decimal("%.2f" % value)`. A non-dyadic half-cent cost like 0.405 prints 0.41 (its float is
    above the exact half), where the quantize cell `Decimal(repr(0.405)).quantize(_CENT)` is
    0.40; the card rules 5.2/J-2/5.4 pin the `"%.2f"` cell (the D-40 bug family). Supersedes
    `_two_decimals` (ROUND_HALF_UP) for the cost cells."""
    return Decimal("%.2f" % value)


def _arm_median(walls: List[float]) -> Decimal:
    """The median of the walls as an exact decimal: the middle one, or the mean of the middle two
    on an even count (O-04), before the cell rounds it half up to one decimal."""
    ordered = sorted(Decimal(repr(wall)) for wall in walls)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) * Decimal("0.5")


def _one_decimal(value: Decimal) -> str:
    return format(value.quantize(_TENTH, rounding=ROUND_HALF_UP), "f")


def _wall_cell(walls: List[float]) -> str:
    """The Wall cell of 5.2: the median with its range, one decimal, half up at an exact tie."""
    ordered = sorted(Decimal(repr(wall)) for wall in walls)
    median = _arm_median(walls)
    return "%s (%s to %s)" % (_one_decimal(median), format(ordered[0], "f"),
                              format(ordered[-1], "f"))


def _cost_per_accepted(results: List[Dict[str, Any]]) -> Optional[float]:
    """The cost per accepted task of an arm (5.2); None when there is no accepted counted run or
    a counted run has an unknown cost."""
    counted = [result for result in results if counted_result(result)]
    if not counted or any(result["cost_usd"] is None for result in counted):
        return None
    accepted = sum(1 for result in counted if result["accepted"])
    if accepted == 0:
        return None
    return sum(result["cost_usd"] for result in counted) / accepted


def _arm_figures(results: List[Dict[str, Any]]) -> Dict[str, Any]:
    """The figures of 5.2 by hand over the counted runs: the parts the oracle `_rule_verdict`
    reads (`counted`, `accepted`, `cost_sum`, `hidden_passed`)."""
    counted = [result for result in results if counted_result(result)]
    return {
        "counted": len(counted),
        "accepted": sum(1 for result in counted if result["accepted"]),
        "cost_sum": (None if not counted or any(result["cost_usd"] is None for result in counted)
                     else sum(result["cost_usd"] for result in counted)),
        "hidden_passed": (None if any(result["hidden_passed"] is None for result in counted)
                          else sum(result["hidden_passed"] for result in counted)),
    }


def _cost_from_figures(figures: Dict[str, Any]) -> Optional[float]:
    """The cost per accepted task of an arm's figures; None when there is no accepted run or an
    unknown cost."""
    if figures["accepted"] == 0 or figures["cost_sum"] is None:
        return None
    return figures["cost_sum"] / figures["accepted"]


def _seeded_verdict(review_results: List[Dict[str, Any]]) -> Optional[str]:
    """The seeded condition of 5.1 by hand over the results of `kind` `diff`: None when the
    variant misses no seeded bug the reference catches in at least 2 of its counted runs on a
    seeded diff; a fixed `no data` or `reject` text otherwise. A diff has seeded data when a
    review result of `current` on it (counted or not) has `seeded_total` above 0; a counted run
    that was not reviewed makes that diff `no data (a seeded review figure is missing)`, never a
    constraint and never `reject`."""
    reference = [result for result in review_results if result["arm"] == REFERENCE_ARM]
    variant = [result for result in review_results if result["arm"] == VARIANT_ARM]
    seeded = sorted({str(result["task"]) for result in reference
                     if result["seeded_total"] > 0})
    if not seeded:
        return "no data (no seeded data)"
    for diff in seeded:
        ref_counted = [result for result in reference if result["task"] == diff
                       and counted_result(result)]
        var_counted = [result for result in variant if result["task"] == diff
                       and counted_result(result)]
        # A counted run that was not reviewed makes the arm's sample on the diff incomplete.
        if any(result["seeded_caught"] is None for result in ref_counted) or \
                any(result["seeded_caught"] is None for result in var_counted):
            return "no data (a seeded review figure is missing)"
        if len(ref_counted) < 3 or len(var_counted) < 3:
            return "no data (fewer than 3 counted runs)"
        bugs = {bug for result in ref_counted for bug in (result["seeded_caught"] or ())}
        for bug in sorted(bugs):
            if sum(1 for result in ref_counted if bug in result["seeded_caught"]) >= 2 \
                    and not any(bug in result["seeded_caught"] for result in var_counted):
                return "reject"
    return None


def _rule_verdict(arm: str, figures: Dict[str, Any], reference: Optional[Dict[str, Any]],
                  review_results: List[Dict[str, Any]]) -> str:
    """The expected Verdict cell of 5.1 by hand: `baseline` for the reference arm, `n/a` for any
    arm other than `variant`, and for `variant` the three conditions of 5.1 in the item's order,
    the cost cells as `Decimal("%.2f" % v)` (the exact printed cells), never the float
    quotients."""
    if arm == REFERENCE_ARM:
        return "baseline"
    if arm != VARIANT_ARM:
        return "n/a"
    # Condition 1 — the cost per accepted task.
    if figures["counted"] == 0:
        return "no data (no counted run)"
    if figures["accepted"] == 0:
        return "no data (no accepted run)"
    cost = _cost_from_figures(figures)
    if cost is None:
        return "no data (a cost is unknown)"
    if reference is None or _cost_from_figures(reference) is None:
        return "no data (the reference arm has no cost per accepted task)"
    if _cost_cell(cost) > _cost_cell(_cost_from_figures(reference)) * Decimal("0.8"):
        return "reject"
    # Condition 2 — the hidden tests.
    if figures["hidden_passed"] is None or reference["hidden_passed"] is None:
        return "no data (a hidden-tests figure is missing)"
    if figures["hidden_passed"] < reference["hidden_passed"]:
        return "reject"
    # Condition 3 — the seeded bugs.
    seeded = _seeded_verdict(review_results)
    if seeded is not None:
        return seeded
    return "keep"


def routes_cell(results: List[Dict[str, Any]]) -> str:
    """The Routes cell of 5.2 for the counted runs of an arm: `<class>: <n>` per class in the
    order of the class names; `none` when no counted run has a route; `no data` without a
    counted run. A class is `<route>/<unit_status>` (5.5)."""
    counted = [result for result in results if counted_result(result)]
    if not counted:
        return "no data"
    classes: Dict[str, int] = {}
    for result in counted:
        name = (None if result["route"] is None
                else "%s/%s" % (result["route"], result["unit_status"]))
        if name is not None:
            classes[name] = classes.get(name, 0) + 1
    if not classes:
        return "none"
    return "; ".join("%s: %d" % (name, classes[name]) for name in sorted(classes))


def arms_rows(results: List[Dict[str, Any]]) -> List[str]:
    """The expected Arms rows of a report, one per arm of the delivery results in the order of
    the arm ids; the Verdict cell comes from `_rule_verdict` (O-14 5.1) over the counted review
    results, so a case whose results hold a `variant` result passes the full results (delivery
    and review) and the rule can be judged."""
    task_results = [result for result in results if result["kind"] == "task"]
    review_results = [result for result in results if result["kind"] == "diff"]
    by_arm: Dict[str, List[Dict[str, Any]]] = {}
    for result in task_results:
        by_arm.setdefault(str(result["arm"]), []).append(result)
    reference = by_arm.get(REFERENCE_ARM)
    reference_figures = None if reference is None else _arm_figures(reference)
    rows = []
    for arm in sorted(by_arm):
        arm_results = by_arm[arm]
        counted = [result for result in arm_results if counted_result(result)]
        total = len(arm_results)
        accepted = sum(1 for result in counted if result["accepted"])
        runs = (str(len(counted)) if len(counted) == total
                else "%d of %d" % (len(counted), total))
        # The sums over the counted runs; `no data` only when a counted run has the value null
        # (5.2), so an arm without a counted run shows the sums of an empty set.
        if counted and any(result["hidden_passed"] is None for result in counted):
            hidden = "no data"
        else:
            hidden = "%d/%d" % (sum(result["hidden_passed"] for result in counted),
                                sum(result["hidden_total"] for result in counted))
        cost = _cost_per_accepted(arm_results)
        cost_cell = "no data" if cost is None else "%.2f" % cost
        walls = sorted(result["wall_s"] for result in counted)
        wall = "no data" if not counted else _wall_cell(walls)
        # A result read before card O-05's key exists has no fix_passes: it is null (5.1).
        if counted and any(result.get("fix_passes") is None for result in counted):
            fix = "no data"
        else:
            fix = str(sum(result["fix_passes"] for result in counted))
        rows.append("| " + " | ".join((
            arm, runs, str(accepted), hidden, cost_cell, wall, fix, routes_cell(arm_results),
            _rule_verdict(arm, _arm_figures(arm_results), reference_figures,
                          review_results))) + " |")
    return rows


# -- the cases of section 2 ------------------------------------------------------------------

def case_run_result(case: Case) -> None:
    head = git(case.plugin(), "rev-parse", "HEAD")
    before = datetime.now(timezone.utc).replace(microsecond=0)
    done = case.run()
    after = datetime.now(timezone.utc)
    data = case.one_result(done)

    calls = case.calls()
    equal(len(calls), 1, "calls of the stub")
    call = calls[0]
    workspace = Path(call["cwd"])
    equal(workspace.name, "workspace", "name of the session's folder")
    prompt = (SAMPLE / "prompt.md").read_text(encoding="utf-8")
    argv = list(call["argv"])
    check(len(argv) == 10, f"argv has {len(argv)} items, want 10: {clip(str(argv))}")
    equal(os.path.realpath(argv[-1]), os.path.realpath(str(workspace.parent / "plugin")),
          "--plugin-dir value")
    equal(argv[:-1], ["-p", prompt, "--output-format", "stream-json", "--verbose",
                      "--max-budget-usd", "1.50", "--stub-arg", "--plugin-dir"], "argv")
    equal(call["branch"], "main", "branch")
    equal(call["commits"], "1", "number of commits")
    equal(call["subject"], "start", "commit message")
    equal(call["status"], "", "git status")
    seen = {name: value for name, value in call["files"].items()
            if name.startswith("workspace/")}
    equal(seen, {"workspace/median.py": sha(SAMPLE / "start" / "median.py")}, "workspace files")
    equal(call["config"], {"user.name": "bench", "user.email": "bench@example.invalid",
                           "commit.gpgsign": "false"}, "repository config")

    equal(data["version"], 1, "version")
    check(re.fullmatch(RUN_PATTERN, data["run"]), f"run: {data['run']!r}")
    check(re.fullmatch(STARTED_PATTERN, data["started_at"]),
          f"started_at: {data['started_at']!r}")
    started = datetime.strptime(data["started_at"], "%Y-%m-%dT%H:%M:%SZ").replace(
        tzinfo=timezone.utc)
    check(before <= started <= after, "started_at is not the UTC time of the run")
    equal(data["run"][:16], started.strftime("%Y%m%dT%H%M%SZ"), "time in the run name")
    equal((data["arm"], data["task"], data["end"]), (ARM_ID, TASK_ID, "finished"),
          "arm, task, end")
    equal(data["budget_usd"], 1.5, "budget_usd")
    equal(data["cost_usd"], 0.42, "cost_usd")
    wall = data["wall_s"]
    check(isinstance(wall, (int, float)) and not isinstance(wall, bool) and 0 <= wall < 30
          and round(wall, 1) == wall, f"wall_s: {wall!r}")
    equal(data["models"], {
        "claude-stub-1": {"input_tokens": 100, "output_tokens": 20, "cache_read_tokens": 3000,
                          "cache_creation_tokens": 400, "cost_usd": 0.4},
        "claude-stub-2[1m]": {"input_tokens": 1, "output_tokens": 2, "cache_read_tokens": 3,
                              "cache_creation_tokens": 4, "cost_usd": 0.02},
    }, "models")
    equal(data["plugin_commit"], head, "plugin_commit")
    equal(data["plugin_version"], "9.9.9", "plugin_version")
    equal((data["hidden_total"], data["hidden_passed"], data["accepted"]), (2, 2, True),
          "hidden_total, hidden_passed, accepted")
    equal((data["contamination"], data["deliverable"]), ("clean", "workspace"),
          "contamination, deliverable")
    equal((data["route"], data["unit_status"]), (None, None), "route, unit_status")
    equal(data["fix_passes"], None, "fix_passes")
    equal(git(case.plugin(), "status", "--porcelain"), "", "plugin repository status")
    case.nothing_left()


def case_report(case: Case) -> None:
    first, second = two_results(case)
    files = {path.name: path.read_bytes() for path in case.result_files()}
    today = datetime.now(timezone.utc).date()
    lines = report_lines(case, 2)
    built = lines[2] if len(lines) > 2 else ""
    match = re.fullmatch(r"- Built: (\d{4}-\d{2}-\d{2})(, UTC)?", built)
    check(match, f"third line: {built!r}")
    check(match and match.group(1) in (str(today), str(today + timedelta(days=1))),
          f"built date: {built!r}")
    want = [
        "# Benchmark report", "", built, "- Runs: 2 (counted: 0; not checked: 2)", "",
        "No run counts yet: contamination and the deliverable are not checked.", "",
        TABLE_HEAD, TABLE_RULE,
        f"| {FIRST_RUN} | sample-plugin | sample | 2026-01-01T00:00:00Z | finished | 2/2 | yes "
        "| 0.42 | 1.50 | 12.3 | 9.9.9 (abcdef0) | claude-stub-1, claude-stub-2[1m] "
        "| no (not checked) |",
        f"| {SECOND_RUN} | plain | sample | 2026-01-02T03:04:05Z | budget | unknown/2 | no "
        "| unknown | 2.00 | 4.5 | none | none | no (not checked) |",
        "", "## Arms", "", "- Reference: current", "", ARMS_HEAD, ARMS_RULE,
        *arms_rows([first, second]),
    ]
    for number, (got, expected) in enumerate(zip(lines, want), start=1):
        check(got == expected, f"line {number}: got {got!r}, want {expected!r}")
    equal(len(lines), len(want), "number of lines")
    equal({path.name: path.read_bytes() for path in case.result_files()}, files,
          "result files after the report")
    # A checked result next to the two that are not: it counts, and the notice goes.
    third = make_result("20260103T000000Z-0000000c", contamination="clean",
                        deliverable="workspace")
    write(case.results / (third["run"] + ".json"), json.dumps(third))
    lines = report_lines(case, 3, "checked.md")
    equal(lines[3:7], ["- Runs: 3 (counted: 1; not checked: 2)", "", TABLE_HEAD, TABLE_RULE],
          "lines 4 to 7 with a checked result")
    equal(lines[7:], [want[9], want[10], run_row(third), "", "## Arms", "",
                      "- Reference: current", "", ARMS_HEAD, ARMS_RULE,
                      *arms_rows([first, second, third])], "rows with a checked result")


def case_isolation(case: Case) -> None:
    done = case.run()
    check(done.code == 0, f"run exit {done.code}, want 0: {last_line(done.err)}")
    calls = case.calls()
    equal(len(calls), 1, "calls of the stub")
    files = calls[0]["files"]
    for name in ("workspace/median.py", "plugin/.claude-plugin/plugin.json",
                 "plugin/skills/a.md"):
        check(name in files, f"the run folder has no {name}")
    hashes = {sha(SAMPLE / "hidden" / name) for name in HIDDEN}
    for name, digest in sorted(files.items()):
        parts = name.split("/")
        check(not (parts[0] == "plugin" and len(parts) > 1
                   and parts[1] in ("bench", "odd", "evals")),
              f"the plugin copy has {name}")
        check("hidden_tests" not in parts, f"the session sees {name}")
        check(parts[-1] not in HIDDEN, f"a file with the name of a hidden test: {name}")
        check(digest not in hashes, f"a file with the content of a hidden test: {name}")


def accept(case: Case, scenario: str, end: str, cost: Optional[float], passed: int,
           extra: Tuple[str, ...] = ()) -> None:
    data = case.one_result(case.run(scenario, extra=extra))
    equal(len(case.calls()), 1, "calls of the stub")
    equal(data["end"], end, "end")
    equal(data["cost_usd"], cost, "cost_usd")
    equal(data["hidden_total"], 2, "hidden_total")
    equal(data["hidden_passed"], passed, "hidden_passed")
    equal(data["accepted"], end == "finished" and passed == 2, "accepted")
    if end in ("no-result", "timeout") and cost is None:
        equal(data["models"], {}, "models")
    case.nothing_left()


def case_accept_pass(case: Case) -> None:
    accept(case, "pass", "finished", 0.42, 2)


def case_accept_wrong(case: Case) -> None:
    accept(case, "wrong", "finished", 0.31, 1)


def case_accept_error(case: Case) -> None:
    accept(case, "error", "error", 0.23, 2)


def case_accept_budget(case: Case) -> None:
    accept(case, "budget", "budget", 1.51, 2)


def case_accept_no_result(case: Case) -> None:
    accept(case, "no-result", "no-result", None, 2)


def case_accept_timeout(case: Case) -> None:
    accept(case, "timeout", "timeout", None, 2, ("--timeout-s", "1"))


def case_privacy(case: Case) -> None:
    token = "SECRET_TOKEN_" + secrets.token_hex(12).upper()
    leaked = str(case.home / "private" / "notes.txt")
    marks = [str(case.bench.parent), "tasks/" + TASK_ID, *HIDDEN]
    write(case.stub / "leak.json",
          json.dumps({"path": leaked, "token": token, "markers": marks}))
    case.plugin(version=leaked + " " + token)
    done = case.run("leak", env={"BENCH_SECRET": token})
    data = case.one_result(done)
    equal(data["contamination"], "contaminated", "contamination of a session that names them")
    equal(sorted(data["models"]), ["claude-stub-1", "other"], "model names")
    for name, values in data["models"].items():
        equal(sorted(values), sorted(MODEL_KEYS), f"keys of model {name}")
    equal(data["models"]["other"]["input_tokens"], 5, "input tokens of the other models")
    equal(data["plugin_version"], None, "plugin_version that is not X.Y.Z")
    records = case.batch_files()
    equal(len(records), 1, "batch records")
    # Before `report`, which would refuse a record with a key it does not know.
    record = records[0].read_text(encoding="utf-8")
    for label, value in (("path", leaked), ("token", token), ("home folder", str(case.home)),
                         ("case folder", str(case.root))):
        check(value not in record, f"the batch record holds the {label}")
    lines = report_lines(case, 1)
    check(any("| unknown (" in line for line in lines), "the report has no unknown plugin row")
    # The Arms section holds the arm of the result, which is not counted (contaminated).
    check("## Arms" in lines, "the report has no Arms section")
    equal(lines[lines.index("## Arms"):],
          ["## Arms", "", "- Reference: current", "", ARMS_HEAD, ARMS_RULE,
           *arms_rows([data])], "Arms section")
    texts = {"result file": case.result_files()[0].read_text(encoding="utf-8"),
             "batch record": record,
             "report": "\n".join(lines)}
    forbidden = {"path": leaked, "token": token, "case folder": str(case.root),
                 "temporary folder": tempfile.gettempdir(), "home folder": str(case.home),
                 "real home folder": os.path.expanduser("~"), "host name": platform.node()}
    # A short host name can be part of any result or report: a run with nothing to leak says so.
    case.results = case.root / "control"
    case.one_result(case.run("pass"))
    control = (case.result_files()[0].read_text(encoding="utf-8")
               + "".join(path.read_text(encoding="utf-8") for path in case.batch_files())
               + "\n".join(report_lines(case, 1, "control.md")))
    if platform.node() in control:
        del forbidden["host name"]
    for file_name, text in texts.items():
        for label, value in forbidden.items():
            if len(value) >= 3:
                check(value not in text, f"the {file_name} holds the {label}")
        for mark in marks:
            check(mark not in text, f"the {file_name} holds a marker text")

    # A review session whose final message holds the leaked path and token, a finding on a
    # manifest line, and three findings that catch no line (AC-6). The paths are relative, so
    # the run is reviewed; the result, the batch record and the report hold no leaked text.
    case.results = case.root / "review"
    if (case.stub / "calls.jsonl").exists():
        (case.stub / "calls.jsonl").unlink()
    diffs = case.diff()
    findings = ("%s %s\n" % (leaked, token)
                + "finding: store.py:1\n"
                + "finding: %s/x.py:1\n" % token
                + "finding: t-total/x.py:1\n"
                + "finding: store.py:50\n")
    write(case.stub / "findings.txt", findings)
    review = case.one_result(case.run("review", task=None, diff=DIFF_ID, diffs_dir=diffs,
                                      arm="plain", arms_dir=case.arm()))
    equal((review["seeded_caught"], review["false_positives"]), (["t-total"], 3),
          "caught and false positives of a review that leaks")
    equal(review["contamination"], "contaminated",
          "contamination of a review session that names the harness")
    review_batch = case.batch_files()[0].read_text(encoding="utf-8")
    review_text = "\n".join(report_lines(case, 1, "review.md"))
    marker_line = diffs.name + "/" + DIFF_ID            # "<diffs folder name>/<diff id>" (5.2)
    review_texts = {"review result file": case.result_files()[0].read_text(encoding="utf-8"),
                    "review batch record": review_batch, "review report": review_text}
    for what, value in (("path", leaked), ("token", token),
                        ("harness folder", str(case.bench.parent)), ("diff marker", marker_line)):
        for file_name, text in review_texts.items():
            check(value not in text, f"the {file_name} holds the {what}")
    for finding in findings.splitlines():
        for file_name, text in review_texts.items():
            check(finding not in text, f"the {file_name} holds the finding {finding!r}")


def case_report_rejects(case: Case) -> None:
    two_results(case)
    report_lines(case, 2)                       # the valid folder is accepted first
    good = make_result(FIRST_RUN)
    path = case.results / (FIRST_RUN + ".json")
    out = case.root / "rejected.md"
    marker = "LEAKED_VALUE_" + secrets.token_hex(8).upper()

    def refused(what: str, hidden: str = marker) -> str:
        line = case.rejected(case.report(out), what)
        check(hidden not in line, f"{what}: the message holds a value of the file")
        check(str(case.root) not in line, f"{what}: the message holds an absolute path")
        check(not out.exists(), f"{what}: a report was written")
        return line

    def mutated(**changes: Any) -> bytes:
        data = dict(good)
        data.update(changes)
        return json.dumps(data).encode("utf-8")

    def model(**changes: Any) -> Dict[str, Any]:
        values = dict(good["models"]["claude-stub-1"])
        values.update(changes)
        return {"claude-stub-1": values}

    missing = dict(good)
    del missing["cost_usd"]
    text = json.dumps(good)
    variants: List[Tuple[str, bytes]] = [
        ("extra key", mutated(note=marker)),
        ("missing key", json.dumps(missing).encode("utf-8")),
        ("version 2", mutated(version=2)),
        ("version true", mutated(version=True)),
        ("run of another file", mutated(run=SECOND_RUN)),
        ("started_at", mutated(started_at=marker)),
        ("arm", mutated(arm=marker)),
        ("task", mutated(task="../" + marker)),
        ("end", mutated(end=marker)),
        ("budget 0", mutated(budget_usd=0)),
        ("budget true", mutated(budget_usd=True)),
        ("cost negative", mutated(cost_usd=-0.1)),
        ("cost text", mutated(cost_usd=marker)),
        ("cost NaN", mutated(cost_usd=float("nan"))),
        ("cost infinity", mutated(cost_usd=float("inf"))),
        ("wall text", mutated(wall_s=marker)),
        ("wall null", mutated(wall_s=None)),
        ("models list", mutated(models=[])),
        ("model name", mutated(models={marker: good["models"]["claude-stub-1"]})),
        ("model key", mutated(models=model(note=marker))),
        ("model tokens", mutated(models=model(input_tokens=1.5))),
        ("model cost", mutated(models=model(cost_usd=marker))),
        ("plugin commit", mutated(plugin_commit="abc")),
        ("plugin version", mutated(plugin_version=marker)),
        ("hidden_total 0", mutated(hidden_total=0, hidden_passed=0)),
        ("hidden_total 51", mutated(hidden_total=51, hidden_passed=51)),
        ("hidden_passed above total", mutated(hidden_passed=3, accepted=False)),
        ("accepted against the tests", mutated(hidden_passed=1)),
        ("accepted against the end", mutated(end="error")),
        ("not accepted against both", mutated(accepted=False)),
        ("accepted as a number", mutated(accepted=1)),
        ("contamination", mutated(contamination=marker)),
        ("deliverable", mutated(deliverable=marker)),
        ("an older result",
         json.dumps({key: value for key, value in good.items()
                     if key not in ("route", "unit_status")}).encode("utf-8")),
        ("a list", b"[1]"),
        ("not JSON", marker.encode("ascii")),
        ("not UTF-8", b"\xff" + text.encode("utf-8")),
        ("too large", (text + " " * RESULT_MAX_BYTES).encode("utf-8")),
    ]
    named = {"missing key": "missing key cost_usd", "cost text": "invalid value of cost_usd"}
    for what, body in variants:
        path.write_bytes(body)
        line = refused(what)
        check(named.get(what, "") in line, f"{what}: the message does not name the key: {line}")
    path.write_bytes(text.encode("utf-8"))
    stray = case.results / (marker + ".json")
    stray.write_bytes(b"{}")
    refused("a file name that is no run name")


def case_reject_max_spend(case: Case) -> None:
    for value in (None, "", "0", "0.00", "-1", "1.234", "1,5", "1e2", "abc", "123456", " 1",
                  "1\n", ".5", "nan"):
        case.refused_run(f"--max-spend {value!r}", max_spend=value)
    case.refused_run("abbreviated --max-spend", max_spend=None, extra=("--max-spen", "1.50"))


def case_reject_task(case: Case) -> None:
    case.refused_run("unknown task", task="nope")
    case.refused_run("task that is no id", task="../tasks/sample")
    case.refused_run("no task", task=None)


def case_reject_arm(case: Case) -> None:
    case.refused_run("unknown arm", arm="nope")
    case.refused_run("arm that is no id", arm="../arms/sample-plugin")
    case.refused_run("no arm", arm=None)


def case_reject_arm_flag(case: Case) -> None:
    for flag in HARNESS_FLAGS:
        for item in (flag, flag + "=x"):
            folder = case.arm(args=["--ok", item])
            case.refused_run(f"arm with {item}", arm="plain", arms_dir=folder)


def case_reject_ref(case: Case) -> None:
    for ref in ("no-such-ref", "-x", "", "HEAD:skills/a.md", 7):
        folder = case.arm(plugin_ref=ref)
        case.refused_run(f"plugin_ref {ref!r}", arm="plain", arms_dir=folder)


# -- further rules of section 5 --------------------------------------------------------------

def case_fixtures(case: Case) -> None:
    """The sample task itself: the hidden tests decide as the accept cases need."""
    spec = json.loads((SAMPLE / "task.json").read_text(encoding="utf-8"))
    equal(sorted(spec["hidden_tests"]), sorted(HIDDEN), "hidden tests")
    for label, code, want in (
            ("reference", (SAMPLE / "reference" / "median.py").read_text(encoding="utf-8"), 2),
            ("start", (SAMPLE / "start" / "median.py").read_text(encoding="utf-8"), 0),
            ("wrong code of the stub", WRONG_CODE, 1)):
        folder = case.root / ("score-" + str(want))
        write(folder / "median.py", code)
        for name in HIDDEN:
            write(folder / "hidden_tests" / name,
                  (SAMPLE / "hidden" / name).read_text(encoding="utf-8"))
        passed = 0
        for name in HIDDEN:
            command = [sys.executable if item == "python3" else
                       item.replace("{file}", "hidden_tests/" + name)
                       for item in spec["test_command"]]
            done = subprocess.run(command, cwd=str(folder), capture_output=True,
                                  stdin=subprocess.DEVNULL, timeout=GIT_TIMEOUT_S)
            passed += done.returncode == 0
        equal(passed, want, f"hidden tests passed on {label}")


def case_reject_options(case: Case) -> None:
    for value in ("0", "86401", "-1", "1.5", "abc"):
        case.refused_run(f"--timeout-s {value}", extra=("--timeout-s=" + value,))
    blocked = case.root / "a-file"
    write(blocked, "x")
    case.rejected(case.run(results_dir=blocked), "--results-dir is a file")
    check(not case.calls(), "--results-dir is a file: the stub was called")


def case_reject_task_shape(case: Case) -> None:
    command = ["python3", "-B", "-m", "unittest"]
    for what, changes in (
            ("extra key", {"note": "x"}),
            ("version 2", {"version": 2}),
            ("another id", {"id": "other"}),
            ("no {file}", {"test_command": command}),
            ("two {file}", {"test_command": command + ["{file}", "{file}"]}),
            ("empty item", {"test_command": command + ["", "{file}"]}),
            ("command as text", {"test_command": "python3 {file}"}),
            ("no hidden test", {"hidden_tests": []}),
            ("51 hidden tests", {"hidden_tests": ["t%d.py" % n for n in range(51)]}),
            ("same name twice", {"hidden_tests": [HIDDEN[0], HIDDEN[0]]}),
            ("name with a folder", {"hidden_tests": ["../task.json"]}),
            ("name not in hidden/", {"hidden_tests": ["missing.py"]})):
        case.refused_run(what, tasks_dir=case.task(**changes))
    for what, body in (("empty prompt", b""), ("long prompt", b"a" * 65537),
                       ("prompt that starts with -", b"-p x\n"),
                       ("prompt not UTF-8", b"\xff\n")):
        folder = case.task()
        (folder / TASK_ID / "prompt.md").write_bytes(body)
        case.refused_run(what, tasks_dir=folder)
    folder = case.task()
    (folder / TASK_ID / "start" / "median.py").unlink()
    case.refused_run("empty start/", tasks_dir=folder)
    folder = case.task()
    write(folder / TASK_ID / "start" / "hidden_tests" / "x.py", "x = 1\n")
    case.refused_run("start/ with hidden_tests", tasks_dir=folder)
    folder = case.task()
    write(folder / TASK_ID / "task.json", "{")
    case.refused_run("task.json that is not JSON", tasks_dir=folder)


def case_reject_arm_shape(case: Case) -> None:
    for what, changes in (("extra key", {"note": "x"}), ("version 2", {"version": 2}),
                          ("another id", {"id": "other"}), ("args as text", {"args": "-x"}),
                          ("args with a number", {"args": [1]})):
        folder = case.arm(**changes)
        if "id" in changes:
            (folder / "plain.json").write_text(json.dumps(
                {"version": 1, "id": "other", "args": [], "plugin_ref": None,
                 "deliverable": "workspace", "entry": None, "review_entry": None}),
                encoding="utf-8")
        case.refused_run(what, arm="plain", arms_dir=folder)
    # The review rule of 5.1: `review_entry` is null or a non-empty string that does not start
    # with '-', the key is required, and each refusal names the key, never its value.
    for value in ("", "-", "-x", "--model", 7, True, ["x"], {}):
        what = f"review_entry {value!r}"
        line = case.rejected(case.run(arm="plain", arms_dir=case.arm(review_entry=value)), what)
        equal(line, "bench: arm file: review_entry must be null or a non-empty string that does "
                    "not start with '-'", f"{what}: stderr line")
        check(not case.calls() and not case.all_files(), f"{what}: a call or a result file")
        case.nothing_left()
    folder = case.arm()
    write(folder / "plain.json", json.dumps(
        {"version": 1, "id": "plain", "args": [], "plugin_ref": None, "entry": None,
         "deliverable": "workspace"}))
    line = case.rejected(case.run(arm="plain", arms_dir=folder), "an arm without review_entry")
    equal(line, "bench: arm file does not have exactly the keys version, id, args, plugin_ref, "
                "entry, review_entry, deliverable", "an arm without review_entry: stderr line")
    check(not case.calls() and not case.all_files(), "an arm without review_entry: a call or a result file")
    case.nothing_left()


def case_reject_tmp_in_repo(case: Case) -> None:
    repo = case.root / "harness-repo"
    (repo / "bench").mkdir(parents=True)
    (repo / "tmp").mkdir()
    copy = repo / "bench" / "bench.py"
    shutil.copyfile(str(case.bench), str(copy))
    git(repo, "init", "-q")
    done = case.run(bench=copy, env={"TMPDIR": str(repo / "tmp")})
    case.rejected(done, "temporary folder inside the harness repository")
    check(not case.calls(), "the stub was called")


def case_report_options(case: Case) -> None:
    out = case.root / "report.md"
    case.results.mkdir(parents=True)
    case.rejected(case.report(out), "no result file")
    two_results(case)
    write(out, "kept\n")
    case.rejected(case.report(out), "--out exists")
    equal(out.read_text(encoding="utf-8"), "kept\n", "the file of --out")
    case.rejected(case.report(case.root / "no-folder" / "r.md"), "--out without its folder")
    case.rejected(case.report(case.root / "r2.md", case.root / "no-results"),
                  "no results folder")


def case_no_plugin(case: Case) -> None:
    folder = case.arm(args=[], plugin_ref=None)
    data = case.one_result(case.run(arm="plain", arms_dir=folder))
    call = case.calls()[0]
    check("--plugin-dir" not in call["argv"], "argv has --plugin-dir")
    equal(call["argv"][-2:], ["--max-budget-usd", "1.50"], "end of argv")
    check(not any(name.startswith("plugin/") for name in call["files"]),
          "the run folder has a plugin copy")
    equal((data["plugin_commit"], data["plugin_version"]), (None, None), "plugin keys")


def case_session_env(case: Case) -> None:
    done = case.run(env={"GIT_DIR": str(case.root / "no-git-dir"), "GIT_AUTHOR_NAME": "x",
                         "OLDPWD": str(case.root), "PWD": str(case.root)},
                    stdin="not for the session")
    case.one_result(done)
    call = case.calls()[0]
    equal(call["git_names"], [], "GIT_ names of the session")
    equal(call["oldpwd"], False, "OLDPWD in the session")
    equal(os.path.realpath(str(call["pwd"])), os.path.realpath(call["cwd"]), "PWD")
    equal(call["stdin"], "", "stdin of the session")
    equal(call["branch"], "main", "branch")


def case_kept_folder(case: Case) -> None:
    """--keep-run-folder leaves the folder of a failed or timed-out run; a workflow workspace has an
    origin/main to compare with, and no remote."""
    def refs(workspace: Path) -> str:
        return git(workspace, "for-each-ref", "--format=%(refname) %(objectname) %(symref)",
                   "refs/remotes/").strip()

    for name, entry, scenario, extra, end in (
            ("entry", "/do it", "exit-code", (), "error"),
            ("plain", None, "timeout-result", ("--timeout-s", "1"), "timeout")):
        case.results = case.root / ("results-" + name)
        done = case.run(scenario, arms_dir=case.arm(entry=entry), arm="plain",
                        extra=("--keep-run-folder", *extra))
        data = case.one_result(done)
        equal(data["end"], end, f"{name}: end")
        kept = [line.partition("kept: ")[2] for line in done.err.splitlines()
                if line.startswith("bench: run folder kept: ")]
        equal(kept, [str(path.resolve()) for path in case.tmp.iterdir()], f"{name}: folders")
        folder = Path(kept[0])
        check((folder / "stream.jsonl").is_file(), f"{name}: no stream in the kept folder")
        workspace = folder / "workspace"
        equal(git(workspace, "remote").strip(), "", f"{name}: remotes")
        start = git(workspace, "rev-parse", "main").strip()
        expected = "" if entry is None else (
            f"refs/remotes/origin/HEAD {start} refs/remotes/origin/main\n"
            f"refs/remotes/origin/main {start} ")
        equal(refs(workspace), expected.strip(), f"{name}: remote-tracking refs")
        written = json.dumps(data) + "".join(
            path.read_text(encoding="utf-8") for path in case.results.iterdir())
        written += "\n".join(report_lines(case, 1, name + ".md"))
        check(str(case.tmp) not in written, f"{name}: the kept path was written")
        shutil.rmtree(str(folder))


def case_workspace_git(case: Case) -> None:
    hooks = case.home / "hooks"
    for name in ("pre-commit", "commit-msg"):
        write(hooks / name, "#!/bin/sh\nexit 1\n")
        (hooks / name).chmod(0o755)
    write(case.home / ".gitconfig",
          "[commit]\n\tgpgsign = true\n[gpg]\n\tprogram = no-such-gpg\n"
          "[core]\n\thooksPath = " + hooks.as_posix() + "\n")
    folder = case.task()
    write(folder / TASK_ID / "start" / ".gitignore", "median.py\n")
    case.one_result(case.run("commit", tasks_dir=folder))
    call = case.calls()[0]
    equal((call["commits"], call["status"]), ("1", ""), "commits and status")
    equal((case.stub / "commit.exit").read_text(encoding="utf-8"), "0",
          "exit code of a commit made by the session")


def alive(pid: int) -> bool:
    try:
        state = Path("/proc/%d/stat" % pid).read_text(encoding="ascii", errors="replace")
        return state.rpartition(")")[2].split()[0] not in ("Z", "X")
    except FileNotFoundError:
        if Path("/proc/self/stat").exists():
            return False
    except OSError:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def case_process_group(case: Case) -> None:
    done = case.run("background")
    pid_file = case.stub / "child.pid"
    check(pid_file.is_file(), f"the stub did not start: {last_line(done.err)}")
    pid = int(pid_file.read_text(encoding="utf-8"))
    deadline = time.monotonic() + 3
    while alive(pid) and time.monotonic() < deadline:
        time.sleep(0.05)
    left = alive(pid)
    if left:
        os.kill(pid, signal.SIGKILL)
    check(not left, "a process of the session is alive after the run")
    case.one_result(done)


def case_timeout_result(case: Case) -> None:
    accept(case, "timeout-result", "timeout", 0.19, 2, ("--timeout-s", "1"))
    check((case.stub / "sigterm").is_file(), "the session did not get SIGTERM first")


def case_exit_code(case: Case) -> None:
    accept(case, "exit-code", "error", 0.24, 2)


def case_subtype(case: Case) -> None:
    accept(case, "subtype", "error", 0.25, 2)


def case_stream_numbers(case: Case) -> None:
    data = case.one_result(case.run("numbers"))
    equal(data["cost_usd"], None, "a negative cost")
    equal(data["models"], {
        "claude-stub-1": {"input_tokens": None, "output_tokens": None,
                          "cache_read_tokens": None, "cache_creation_tokens": None,
                          "cost_usd": None},
        "other": {"input_tokens": 11, "output_tokens": 22, "cache_read_tokens": 33,
                  "cache_creation_tokens": 44, "cost_usd": None},
    }, "models with invalid numbers")


def case_hidden_symlink(case: Case) -> None:
    write(case.stub / "outside" / "keep.txt", "keep\n")
    data = case.one_result(case.run("symlink"))
    equal(data["hidden_passed"], 2, "hidden_passed")
    equal(sorted(path.name for path in (case.stub / "outside").iterdir()), ["keep.txt"],
          "the folder that the link of the session points to")


def case_hidden_environment(case: Case) -> None:
    """The hidden tests get a small environment (J-9) and each file runs on its own."""
    folder = case.task(hidden_tests=["test_environment.py", "test_no_command.py"])
    write(folder / TASK_ID / "hidden" / "test_environment.py",
          "import os\nimport unittest\n\n\n"
          "class EnvironmentTest(unittest.TestCase):\n"
          "    def test_small_environment(self):\n"
          "        for name in ('HOME', 'BENCH_SECRET', 'BENCH_STUB_DIR'):\n"
          "            self.assertNotIn(name, os.environ)\n")
    write(folder / TASK_ID / "hidden" / "test_no_command.py",
          "raise SystemExit('this file fails')\n")
    data = case.one_result(case.run(tasks_dir=folder, env={"BENCH_SECRET": "x"}))
    equal((data["hidden_total"], data["hidden_passed"], data["accepted"]), (2, 1, False),
          "hidden_total, hidden_passed, accepted")
    case.results = case.root / "again"
    folder = case.task(test_command=["no-such-test-command", "{file}"])
    data = case.one_result(case.run(tasks_dir=folder))
    equal((data["end"], data["hidden_passed"], data["accepted"]), ("finished", 0, False),
          "a test command that does not start")


def case_hidden_not_copied(case: Case) -> None:
    tasks = case.task()
    write(case.stub / "hidden_dir.txt", str(tasks / TASK_ID / "hidden"))
    data = case.one_result(case.run("drop-hidden", tasks_dir=tasks))
    equal((data["hidden_passed"], data["accepted"]), (None, False), "hidden_passed, accepted")
    equal((data["contamination"], data["deliverable"]), ("clean", "not checked"),
          "contamination, deliverable")
    lines = report_lines(case, 1)
    equal(lines[3], "- Runs: 1 (counted: 0; not checked: 1)", "Runs line")
    equal(run_rows(lines), [run_row(data)], "rows")
    case.nothing_left()
    # The same when it is the copy of a branch that cannot get them.
    case.results = case.root / "branch"
    (case.stub / "calls.jsonl").unlink()
    tasks = case.task()
    arms = case.arm(deliverable="state-branch")
    data = case.one_result(case.run("branch-drop-hidden", arm="plain", arms_dir=arms,
                                    tasks_dir=tasks))
    equal((data["hidden_passed"], data["accepted"], data["deliverable"]),
          (None, False, "not checked"), "branch: hidden_passed, accepted, deliverable")
    case.nothing_left()


def case_result_not_written(case: Case) -> None:
    done = case.run("many-models")               # a result over the size limit
    case.rejected(done, "result over the size limit", exit_code=1)
    equal(len(case.calls()), 1, "calls of the stub")
    equal(case.result_files(), [], "result files")
    case.nothing_left()


# -- rules found untested by review -----------------------------------------------------------

def case_write_twice(case: Case) -> None:
    case.results.mkdir()
    out = case.probe(
        "import json\nfrom pathlib import Path\n"
        f"folder = Path({str(case.results)!r})\n"
        f"data = json.loads({json.dumps(make_result(FIRST_RUN))!r})\n"
        "path = bench.write_result(folder, data)\n"
        "first = path.read_bytes()\n"
        "try:\n"
        "    bench.write_result(folder, dict(data, cost_usd=9.0))\n"
        "except OSError:\n"
        "    print('OSError')\n"
        "print(path.read_bytes() == first)\n")
    equal(out.split(), ["OSError", "True"], "second write: error, first file unchanged")
    equal([path.name for path in case.result_files()], [FIRST_RUN + ".json"], "files")


def case_temporary_name(case: Case) -> None:
    case.results.mkdir()
    out = case.probe(
        "import json, os\nfrom pathlib import Path\n"
        "real = os.rename\n"
        "def rename(source, target):\n"
        "    print(Path(source).name)\n"
        "    real(source, target)\n"
        "os.rename = rename\n"
        f"bench.write_result(Path({str(case.results)!r}), "
        f"json.loads({json.dumps(make_result(FIRST_RUN))!r}))\n")
    names = out.split()
    equal(len(names), 1, "calls of os.rename")
    check(not names[0].endswith(".json"), f"temporary name: {names[0]}")


def case_reject_cli(case: Case) -> None:
    for cli in ("", "'", MISSING_CLI):
        case.refused_run(f"--cli {cli!r}", cli=cli)


def case_cli_not_startable(case: Case) -> None:
    program = case.root / "broken-cli"
    program.write_bytes(b"\x00\x01 this is no program\n")
    program.chmod(0o755)
    case.rejected(case.run(cli=shlex.quote(str(program))), "CLI with invalid content")
    check(not case.calls(), "the stub was called")
    equal(case.all_files(), [], "files in the results folder")
    case.nothing_left()


def case_prepare_git_fails(case: Case) -> None:
    tasks = case.task()
    write(tasks / TASK_ID / "start" / ".git", "this is no git folder\n")
    case.refused_run("start/.git that is a text file", tasks_dir=tasks)


def case_git_timeout(case: Case) -> None:
    slow = case.root / "slow"
    write(slow / "git", "#!/bin/sh\nexec sleep 5\n")
    (slow / "git").chmod(0o755)
    done = case.run(bench=case.patched("bench.GIT_TIMEOUT_S = 1"),
                    env={"PATH": str(slow) + os.pathsep + os.environ["PATH"]})
    case.rejected(done, "git that exceeds its time limit")
    check(not case.calls(), "the stub was called")
    equal(case.result_files(), [], "result files")
    case.nothing_left()


def case_signal_hup_ignored(case: Case) -> None:
    patch = ("import os, signal\n"
             "signal.signal(signal.SIGHUP, signal.SIG_IGN)\n"
             "_real = bench.run_session\n"
             "def _hup(*args):\n"
             "    os.kill(os.getpid(), signal.SIGHUP)\n"
             "    return _real(*args)\n"
             "bench.run_session = _hup")
    done = case.run(bench=case.patched(patch))
    equal(case.one_result(done)["end"], "finished", "end")
    case.nothing_left()


def case_signal_during_popen(case: Case) -> None:
    patch = ("import os, signal, subprocess, time\n"
             "_Popen = subprocess.Popen\n"
             "def _popen(argv, **kw):\n"
             "    child = _Popen(argv, **kw)\n"
             "    if kw.get('start_new_session') and argv[0] != 'git':\n"
             "        ready = os.path.join(os.environ['BENCH_STUB_DIR'], 'ready')\n"
             "        while not os.path.exists(ready):\n"
             "            time.sleep(0.02)\n"
             "        os.kill(os.getpid(), signal.SIGTERM)\n"
             "    return child\n"
             "bench.subprocess.Popen = _popen")
    done = case.run("hang", bench=case.patched(patch))
    equal(done.code, 128 + signal.SIGTERM, "exit code")
    equal(gone(case), [], "session processes still alive")
    case.nothing_left()


def case_signal_during_removal(case: Case) -> None:
    patch = ("import os, signal\n"
             "_real = bench._remove_tree\n"
             "def _remove(path):\n"
             "    os.kill(os.getpid(), signal.SIGTERM)\n"
             "    return _real(path)\n"
             "bench._remove_tree = _remove")
    done = case.run(bench=case.patched(patch))
    equal(done.code, 128 + signal.SIGTERM, "exit code")
    case.nothing_left()


def case_signal_during_hidden_test(case: Case) -> None:
    # The session is over; the hidden test sends the signal to its parent, the harness.
    tasks = case.task()
    hidden = tasks / TASK_ID / "hidden"
    for name in json.loads((tasks / TASK_ID / "task.json").read_text(encoding="utf-8"))["hidden_tests"]:
        write(hidden / name, "import os, signal, time\nprint(os.getpid())\n"
              f"open({str(case.root / 'test.pid')!r}, 'w').write(str(os.getpid()))\n"
              "os.kill(os.getppid(), signal.SIGTERM)\ntime.sleep(30)\n")
    started = time.monotonic()
    done = case.run(tasks_dir=tasks)
    took = time.monotonic() - started
    equal(done.code, 128 + signal.SIGTERM, "exit code")
    check(took < 15, f"the run took {took:.1f} s")
    check(not alive(int((case.root / "test.pid").read_text())), "the hidden test is still alive")
    equal(case.result_files(), [], "result files")
    case.nothing_left()


def gone(case: Case) -> List[int]:
    """The processes the stub noted that are still alive; they are killed."""
    pids = [int(word) for word in
            (case.stub / "session.pids").read_text(encoding="utf-8").split()]
    deadline = time.monotonic() + 3
    while any(alive(pid) for pid in pids) and time.monotonic() < deadline:
        time.sleep(0.05)
    left = [pid for pid in pids if alive(pid)]
    for pid in left:
        os.kill(pid, signal.SIGKILL)
    return left


def case_kill_after_grace(case: Case) -> None:
    started = time.monotonic()
    done = case.run("stubborn", bench=case.patched("bench.KILL_GRACE_S = 1"),
                    extra=("--timeout-s", "1"))
    took = time.monotonic() - started
    check((case.stub / "session.pids").is_file(), f"the stub did not start: {done.err}")
    equal(gone(case), [], "processes that ignore SIGTERM, still alive")
    equal(case.one_result(done)["end"], "timeout", "end")
    check(took < 10, f"the run took {took:.1f} s")


def default_signals() -> None:
    """Undo an ignored signal inherited from the caller (nohup, a background job): SIGHUP and
    SIGTERM to their default, SIGINT to Python's own handler. Runs once at the start of main().
    A child keeps only an ignored disposition across exec, so resetting the parent is what the
    harness under test needs (card O-12, J-7); and a case child must raise KeyboardInterrupt when
    the pool stops it with SIGINT, or its cleanup would not run (J-6)."""
    for number in (signal.SIGHUP, signal.SIGTERM):
        signal.signal(number, signal.SIG_DFL)
    signal.signal(signal.SIGINT, signal.default_int_handler)


def interrupted(case: Case, number: int) -> None:
    command = case.bench_command(
        ["run", "--arm", ARM_ID, "--task", TASK_ID, "--max-spend=1.50",
         "--arms-dir", str(ARMS), "--tasks-dir", str(TASKS),
         "--results-dir", str(case.results), "--plugin-repo", str(case.plugin())])
    process = subprocess.Popen(
        command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL, cwd=str(case.root), env=case.environment("hang", None),
        start_new_session=True)
    try:
        ready = case.stub / "ready"
        deadline = time.monotonic() + 10
        while not ready.exists() and time.monotonic() < deadline and process.poll() is None:
            time.sleep(0.02)
        check(ready.exists(), "the session did not start")
        process.send_signal(number)
        code = process.wait(timeout=10)
    finally:
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
        left = gone(case) if (case.stub / "session.pids").exists() else []
    name = signal.Signals(number).name
    equal(code, 128 + number, f"{name}: exit code")
    equal(left, [], f"{name}: processes still alive")
    equal(case.result_files(), [], f"{name}: result files")
    case.nothing_left()
    ready.unlink()


def case_signal_term(case: Case) -> None:
    interrupted(case, signal.SIGTERM)


def case_signal_hup(case: Case) -> None:
    interrupted(case, signal.SIGHUP)


def case_signal_int(case: Case) -> None:
    interrupted(case, signal.SIGINT)


def case_background_poll(case: Case) -> None:
    data = case.one_result(case.run("poll"))
    check((case.stub / "polling").exists(), "the watching process did not start")
    equal(gone(case), [], "the watching process, still alive")
    check(not (case.stub / "seen").exists(), "a process of the session saw the hidden tests")
    equal(data["hidden_passed"], 2, "hidden_passed")


def case_hidden_replaced(case: Case) -> None:
    for scenario in ("readonly-hidden", "file-hidden"):
        case.results = case.root / scenario
        data = case.one_result(case.run(scenario))
        equal((data["hidden_passed"], data["accepted"]), (2, True), scenario)
        case.nothing_left()


def case_hidden_timeout(case: Case) -> None:
    tasks = case.task(hidden_tests=[HIDDEN[0], "test_slow.py"])
    write(tasks / TASK_ID / "hidden" / "test_slow.py",
          "import time\nimport unittest\n\n\n"
          "class SlowTest(unittest.TestCase):\n"
          "    def test_slow(self):\n"
          "        time.sleep(8)\n")
    data = case.one_result(case.run(tasks_dir=tasks,
                                    bench=case.patched("bench.TEST_TIMEOUT_S = 1")))
    equal((data["hidden_passed"], data["accepted"]), (1, False), "hidden_passed, accepted")


def case_hidden_env_exact(case: Case) -> None:
    # The interpreter itself, not `python3`: a version manager's shim adds names of its own.
    tasks = case.task(test_command=[sys.executable, "-B", "-m", "unittest", "{file}"],
                      hidden_tests=["test_names.py"])
    write(tasks / TASK_ID / "hidden" / "test_names.py",
          "import os\nimport unittest\n\n\n"
          "class NamesTest(unittest.TestCase):\n"
          "    def test_names(self):\n"
          "        self.assertEqual(sorted(set(os.environ) - {'LC_CTYPE'}),\n"
          "                         ['LANG', 'LC_ALL', 'PATH', 'TMPDIR'])\n")
    data = case.one_result(case.run(tasks_dir=tasks, env={
        "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8", "BENCH_SECRET": "x"}))
    equal(data["hidden_passed"], 1, "hidden tests get PATH, LANG, LC_ALL and TMPDIR only")


def case_budget_text(case: Case) -> None:
    data = case.one_result(case.run(max_spend="1.5"))
    argv = case.calls()[0]["argv"]
    equal(argv[argv.index("--max-budget-usd") + 1], "1.5", "--max-budget-usd")
    equal(data["budget_usd"], 1.5, "budget_usd")
    # The same text when it is the maximum that sets the budget.
    (case.stub / "calls.jsonl").unlink()
    case.results = case.root / "by-maximum"
    case.one_result(case.run(max_spend="1.5", extra=("--run-limit", "2")))
    argv = case.calls()[0]["argv"]
    equal(argv[argv.index("--max-budget-usd") + 1], "1.5", "--max-budget-usd from the maximum")


def case_defaults(case: Case) -> None:
    """Without the optional flags of 5.1: `claude` and the folders next to bench.py."""
    repo = case.root / "harness-repo"
    write(repo / "bench" / "bench.py", case.bench.read_text(encoding="utf-8"))
    shutil.copyfile(str(HERE / ".gitignore"), str(repo / "bench" / ".gitignore"))
    write(repo / ".claude-plugin" / "plugin.json", '{"version": "1.2.3"}')
    write(repo / "bench" / "arms" / (ARM_ID + ".json"),
          (ARMS / (ARM_ID + ".json")).read_text(encoding="utf-8"))
    shutil.copytree(str(SAMPLE), str(repo / "bench" / "tasks" / TASK_ID))
    git(repo, "init", "-q")
    git(repo, "add", "--all", "--force")
    git(repo, "commit", "-q", "-m", "harness")
    before = git(repo, "status", "--porcelain", "--untracked-files=all")
    seen = case.root / "timeout.txt"
    script = case.patched(
        "real = bench.run_session\n"
        "def run_session(argv, workspace, stream, timeout_s):\n"
        f"    open({str(seen)!r}, 'w').write(str(timeout_s))\n"
        "    return real(argv, workspace, stream, timeout_s)\n"
        "bench.run_session = run_session", repo / "bench" / "bench.py")
    case.results = repo / "bench" / "results"
    done = case.call(["run", "--arm", ARM_ID, "--task", TASK_ID, "--max-spend=1.50"],
                     bench=script, cli=None)
    data = case.one_result(done)
    equal(len(case.calls()), 1, "calls of the fake claude")
    equal(seen.read_text(encoding="utf-8"), "7200", "default --timeout-s")
    equal((data["plugin_version"], data["plugin_commit"]),
          ("1.2.3", git(repo, "rev-parse", "HEAD")), "default --plugin-repo")
    out = case.root / "defaults.md"
    done = case.call(["report", "--out", str(out)], bench=repo / "bench" / "bench.py")
    check(done.code == 0 and out.is_file(),
          f"report with the default folder: exit {done.code}: {last_line(done.err)}")
    equal(git(repo, "status", "--porcelain", "--untracked-files=all"), before,
          "git status of the harness repository")


def case_no_is_error(case: Case) -> None:
    accept(case, "no-is-error", "error", 0.26, 2)


def case_harness_git_config(case: Case) -> None:
    template = case.home / "template"
    write(template / "bench-marker", "from the person's template\n")
    write(case.home / ".gitconfig",
          "[init]\n\ttemplateDir = " + template.as_posix() + "\n")
    write(case.home / ".config" / "git" / "attributes",
          "*.md text eol=crlf\nplugin.json export-ignore\n")
    repo = case.plugin()
    # The attributes do change an archive when git reads them, so the check below can fail.
    env = dict(git_env(), HOME=str(case.home))
    env.pop("XDG_CONFIG_HOME", None)
    archive = subprocess.run(["git", "archive", "--format=tar", "HEAD"], cwd=str(repo),
                             env=env, capture_output=True, timeout=GIT_TIMEOUT_S).stdout
    check(b"A skill of the plugin.\r\n" in archive, "self-test setup: attributes not read")
    data = case.one_result(case.run())
    call = case.calls()[0]
    equal(call["template_marker"], False, "the person's init.templateDir was used")
    equal(call["files"].get("plugin/skills/a.md"), sha(repo / "skills" / "a.md"),
          "content of plugin/skills/a.md")
    equal(data["plugin_version"], "9.9.9", "plugin.json of the copy")


def case_reject_names(case: Case) -> None:
    long_id = "a" * 41
    case.refused_run("arm id of 41 characters", arm=long_id, arms_dir=case.arm(long_id))
    case.refused_run("task id of 41 characters", task=long_id, tasks_dir=case.task(long_id))
    for name in (".x.py", "-x.py", "a b.py"):
        tasks = case.task(hidden_tests=[name])
        write(tasks / TASK_ID / "hidden" / name, "x = 1\n")
        case.refused_run(f"hidden test name {name!r}", tasks_dir=tasks)


def case_reject_nested_hidden(case: Case) -> None:
    for what, path in (("folder", "sub/hidden_tests/x.py"), ("file", "sub/hidden_tests")):
        tasks = case.task()
        write(tasks / TASK_ID / "start" / path, "x = 1\n")
        case.refused_run(f"start/ with a nested hidden_tests {what}", tasks_dir=tasks)


def case_reject_missing_key(case: Case) -> None:
    # The required keys of an arm through card O-02; `review_entry` is card O-13's shape rule
    # (5.1), tested by reject-arm-shape.
    arm = {"version": 1, "id": "plain", "args": [], "plugin_ref": None,
           "deliverable": "workspace", "entry": None}
    folder = case.arm()
    for key in arm:
        write(folder / "plain.json",
              json.dumps({name: value for name, value in arm.items() if name != key}))
        case.refused_run(f"arm without {key}", arm="plain", arms_dir=folder)
    write(folder / "plain.json", "{")
    case.refused_run("arm file that is not JSON", arm="plain", arms_dir=folder)
    spec = json.loads((SAMPLE / "task.json").read_text(encoding="utf-8"))
    tasks = case.task()
    for key in spec:
        write(tasks / TASK_ID / "task.json",
              json.dumps({name: value for name, value in spec.items() if name != key}))
        case.refused_run(f"task.json without {key}", tasks_dir=tasks)


def case_parse_result(case: Case) -> None:
    good = make_result(FIRST_RUN)
    model = good["models"]["claude-stub-1"]

    def changed(**changes: Any) -> Dict[str, Any]:
        return dict(good, **changes)

    def with_model(values: Dict[str, Any]) -> Dict[str, Any]:
        return changed(models={"claude-stub-1": values})

    variants = {
        "wall_s 1.25": changed(wall_s=1.25),
        "wall_s true": changed(wall_s=True),
        "wall_s negative": changed(wall_s=-1.0),
        "cost_usd true": changed(cost_usd=True),
        "hidden_total true": changed(hidden_total=True, hidden_passed=1),
        "hidden_passed true": changed(hidden_passed=True, accepted=False),
        "hidden_passed negative": changed(hidden_passed=-1, accepted=False),
        "tokens true": with_model(dict(model, input_tokens=True)),
        "tokens negative": with_model(dict(model, output_tokens=-1)),
        "model without a key": with_model(
            {key: value for key, value in model.items() if key != "cost_usd"}),
        "started_at 2026-02-30": changed(started_at="2026-02-30T00:00:00Z"),
        "uppercase commit": changed(plugin_commit="A" * 40),
    }
    out = case.probe(
        "import json\n"
        f"variants = json.loads({json.dumps(dict(variants, valid=good))!r})\n"
        "for name, data in variants.items():\n"
        "    try:\n"
        f"        bench.parse_result(json.dumps(data).encode(), {FIRST_RUN!r})\n"
        "    except bench.BenchError:\n"
        "        continue\n"
        "    print(name)\n")
    equal(out.splitlines(), ["valid"], "results that parse_result accepts")


def case_import_quiet(case: Case) -> None:
    before = sorted(path.name for path in case.root.iterdir())
    equal(case.probe(""), "", "output of importing bench.py")
    equal(sorted(path.name for path in case.root.iterdir()),
          sorted(before + ["probe.py"]), "files after importing bench.py")


def case_selftest_options(case: Case) -> None:
    for option in (("--bench", str(case.root / "no-file")), ("--only", "no-such-case")):
        done = subprocess.run(
            [sys.executable, "-I", "-B", str(Path(__file__).resolve()), *option],
            stdin=subprocess.DEVNULL, capture_output=True, timeout=BENCH_TIMEOUT_S)
        equal(done.returncode, 2, f"exit of the self-test with {option[0]}")


def case_lint_files(case: Case) -> None:
    """Check 24 on a tree with an unparsable harness and no self-test (so none is run)."""
    root = case.root / "tree"
    write(root / "bench" / "bench.py", "def broken(:\n")
    out = case.probe(
        "from pathlib import Path\n"
        f"spec = importlib.util.spec_from_file_location('lint', {str(LINT)!r})\n"
        "lint = importlib.util.module_from_spec(spec)\n"
        "sys.modules[spec.name] = lint\n"
        "spec.loader.exec_module(lint)\n"
        f"lint.check_bench_contract(Path({str(root)!r}))\n"
        "print('\\n'.join(lint.problems))\n")
    equal(out.splitlines(), [
        "bench/bench.py:1: bench contract: does not parse as Python 3.8",
        "bench/selftest.py:1: bench contract: missing or unreadable",
    ], "lines of check 24")


# -- the self-test side by side (card O-12) -----------------------------------------------------

# The wrapper of the parallel-* cases (card 5.4). It loads bench/selftest.py from its path,
# sets CASES to its fakes, sets CASE_TIMEOUT_S, replaces the mutant, and calls main() with its
# own command line. The runner re-executes it through sys.argv[0], so the fakes are defined in
# the wrapper itself. A fake appends "<name> start|end <time.time()>" to LOG and, when it is a
# process the run started or it starts one, a PID to PIDS. Both are literal paths under the
# test's own folder: never under a child's case folder, which run_case removes, nor under the
# run's temporary folder, which the runner removes.
PAR_WRAPPER = """\
import importlib.util
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

spec = importlib.util.spec_from_file_location("bench_under_test", {selftest})
bench = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = bench
spec.loader.exec_module(bench)

LOG = {log}
PIDS = {pids}
SLEEP_SCRIPT = {sleep_script}
SESSION_SCRIPT = {session_script}


def write_pid(name):
    with open(PIDS, "a") as f:
        f.write("%s %s\\n" % (name, os.getpid()))


def par_lines():
    try:
        with open(PIDS) as f:
            return f.read().splitlines()
    except OSError:
        return []


def hang_script(name):
    with open(SLEEP_SCRIPT, "w") as f:
        f.write("import os, time\\n")
        f.write("with open(%r, 'a') as f: f.write(%r + str(os.getpid()) + '\\\\n')\\n"
                % (str(PIDS), "%s-child " % name))
        f.write("time.sleep(1000)\\n")


def session_script(name):
    # A harness that, like bench.py, runs its session in a session of its own and ends it when
    # it is asked to stop. No escape sequence: the lines are joined with chr(10).
    lines = [
        "import os, signal, subprocess, sys, time",
        "with open(%r, 'a') as f: f.write(%r + str(os.getpid()) + chr(10))"
        % (str(PIDS), "%s-harness " % name),
        "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(1000)'], "
        "start_new_session=True)",
        "with open(%r, 'a') as f: f.write(%r + str(child.pid) + chr(10))"
        % (str(PIDS), "%s-session " % name),
        "def end(number, frame):",
        "    try:",
        "        os.killpg(child.pid, signal.SIGKILL)",
        "    except ProcessLookupError:",
        "        pass",
        "    child.wait()",
        "    raise SystemExit(128 + number)",
        "for number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):",
        "    signal.signal(number, end)",
        "time.sleep(1000)",
    ]
    with open(SESSION_SCRIPT, "w") as f:
        f.write(chr(10).join(lines) + chr(10))


def make(name, kind, delay):
    def fn(case):
        with open(LOG, "a") as f:
            f.write("%s start %s\\n" % (name, time.time()))
        if kind == "pass-pid":
            write_pid(name)
        if kind == "failed":
            raise bench.Failed("boom")
        if kind == "value":
            raise ValueError("boom")
        if kind == "exit3":
            os._exit(3)
        if kind == "exit0":
            os._exit(0)
        if kind == "hang-sleep":
            write_pid(name)
            time.sleep(1000)
            return
        if kind == "hang-call":
            hang_script(name)
            case.call(["--hang"], bench=SLEEP_SCRIPT)
            return
        if kind == "skipped":
            raise bench.Skipped("not here")
        if kind == "start-window":
            # SIGINT lands inside the start of the harness: after it was started, before
            # Case.call has it. The harness has started its own session by then.
            session_script(name)
            _Popen = subprocess.Popen

            def _popen(*args, **options):
                process = _Popen(*args, **options)
                deadline = time.time() + 10
                while time.time() < deadline:
                    if any(line.startswith(name + "-session ") for line in par_lines()):
                        break
                    time.sleep(0.02)
                os.kill(os.getpid(), signal.SIGINT)
                return process

            subprocess.Popen = _popen
            case.call(["--session"], bench=SESSION_SCRIPT)
            return
        if kind == "hang-session":
            session_script(name)
            case.call(["--session"], bench=SESSION_SCRIPT)
            return
        if kind == "restore-window":
            # SIGINT lands right after Case.call restores the SIGINT handler of its start window:
            # the harness, which has a session of its own by then, must not outlive the call.
            session_script(name)
            _signal = signal.signal

            def _restored(number, handler):
                earlier = _signal(number, handler)
                if number == signal.SIGINT and handler is signal.default_int_handler:
                    deadline = time.time() + 10
                    while (name + "-session" not in bench.par_pids(Path(PIDS))
                           and time.time() < deadline):
                        time.sleep(0.02)
                    os.kill(os.getpid(), signal.SIGINT)
                return earlier

            signal.signal = _restored
            try:
                case.call(["--session"], bench=SESSION_SCRIPT)
            except KeyboardInterrupt:
                pass
            else:
                raise bench.Failed("restore window: the signal did not land")
            left = bench.par_gone(bench.par_pids(Path(PIDS)))
            if left:
                raise bench.Failed("restore window: still alive %r" % left)
            return
        if kind == "timeout-session":
            # The harness runs past BENCH_TIMEOUT_S with a session of its own: Case.call asks it
            # to stop, and it ends the session. Nothing may outlive the call.
            session_script(name)
            bench.BENCH_TIMEOUT_S = {bench_timeout}
            done = case.call(["--session"], bench=SESSION_SCRIPT)
            left = bench.par_gone(bench.par_pids(Path(PIDS)))
            if done.code is not None or left:
                raise bench.Failed("ceiling: code %r, still alive %r" % (done.code, left))
            return
        if kind == "end-member":
            # A leader that ends at once on SIGTERM, with a member of its group that ignores it.
            member = SESSION_SCRIPT
            lines = [
                "import os, signal, time",
                "for number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):",
                "    signal.signal(number, signal.SIG_IGN)",
                "with open(%r, 'a') as f: f.write(%r + str(os.getpid()) + chr(10))"
                % (str(PIDS), "%s-member " % name),
                "time.sleep(1000)",
            ]
            with open(member, "w") as f:
                f.write(chr(10).join(lines) + chr(10))
            lines = [
                "import os, subprocess, sys, time",
                "with open(%r, 'a') as f: f.write(%r + str(os.getpid()) + chr(10))"
                % (str(PIDS), "%s-leader " % name),
                "subprocess.Popen([sys.executable, '-I', %r])" % member,
                "time.sleep(1000)",
            ]
            leader = case.root / "par-leader.py"
            with open(leader, "w") as f:
                f.write(chr(10).join(lines) + chr(10))
            process = subprocess.Popen(
                [sys.executable, "-I", str(leader)], stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            deadline = time.time() + 10
            while (name + "-member" not in bench.par_pids(Path(PIDS))
                   and time.time() < deadline):
                time.sleep(0.02)
            bench._end(process, signal.SIGTERM)
            left = bench.par_gone(bench.par_pids(Path(PIDS)))
            if process.poll() is None or left:
                process.kill()
                process.wait()
                raise bench.Failed("group: leader exit %r, still alive %r"
                                   % (process.poll(), left))
            return
        time.sleep(delay)
        with open(LOG, "a") as f:
            f.write("%s end %s\\n" % (name, time.time()))
    return fn


bench.CASES = (
{cases}
)
bench.CASE_TIMEOUT_S = {timeout}


def _mutant(bench):
    print("mutant early-hidden: ok")
    return True


bench.mutant = _mutant

SIGNAL_ON_SPAWN = {signal_on_spawn}
if SIGNAL_ON_SPAWN and "--jobs" in sys.argv[1:]:
    # Only in the run itself (a case child gets --only): the first start of a case child sends
    # SIGTERM to the run before that start returns to the pool, which is the window of J-9.
    _Popen = subprocess.Popen

    def _popen(*args, **options):
        process = _Popen(*args, **options)
        with open(PIDS, "a") as f:
            f.write("spawned %s\\n" % process.pid)
        os.kill(os.getpid(), signal.SIGTERM)
        return process

    subprocess.Popen = _popen

FAIL_START = {fail_start}
if FAIL_START and "--jobs" in sys.argv[1:]:
    # Only in the run itself: the FAIL_START-th start of a case child waits until the children
    # before it have written their PIDs, then fails with OSError instead of starting.
    _Popen = subprocess.Popen
    _starts = []

    def _popen(*args, **options):
        _starts.append(1)
        if len(_starts) == FAIL_START:
            deadline = time.time() + 10
            while len(par_lines()) < FAIL_START - 1 and time.time() < deadline:
                time.sleep(0.02)
            raise OSError(12, "cannot allocate memory")
        return _Popen(*args, **options)

    subprocess.Popen = _popen

SECOND_SIGNAL = {second_signal}
if SECOND_SIGNAL and "--jobs" in sys.argv[1:]:
    # Only in the run itself: a second SIGTERM lands as the cleanup begins.
    _real_stop = bench._stop

    def _stop_again(process):
        os.kill(os.getpid(), signal.SIGTERM)
        _real_stop(process)

    bench._stop = _stop_again

REMOVED_CWD = {removed_cwd}
if REMOVED_CWD and "--jobs" in sys.argv[1:]:
    # Only in the run itself: the folder the run was started in is gone before the pool starts.
    os.rmdir(os.getcwd())
sys.exit(bench.main())
"""


def par_env(folder: Path) -> Dict[str, str]:
    """The environment of a wrapper run: this one, with TMPDIR at `folder`, so that the folder
    the run is given lands there and the case can see what is left of it."""
    env = {name: value for name, value in os.environ.items()}
    env["TMPDIR"] = str(folder)
    folder.mkdir(parents=True, exist_ok=True)
    return env


def par_wrapper(case: Case, fakes: List[Tuple[str, str, float]],
                log: Optional[Path] = None, pids: Optional[Path] = None,
                sleep_script: Optional[Path] = None, timeout: int = 60,
                session_script: Optional[Path] = None,
                name: str = "wrapper.py", signal_on_spawn: bool = False,
                fail_start: int = 0, second_signal: bool = False,
                removed_cwd: bool = False, bench_timeout: int = 1) -> Path:
    """Write the wrapper with the fakes `fakes` (name, kind, delay) and return its path.
    `timeout` is the CASE_TIMEOUT_S the wrapper runs with. With `signal_on_spawn`, the run
    sends itself SIGTERM inside its first start of a case child (card J-9). With
    `fail_start` n, the n-th start of a case child fails with OSError instead. With
    `second_signal`, a second SIGTERM lands as the cleanup begins. With `removed_cwd`, the run
    removes the folder it was started in before the pool starts. `bench_timeout` is the
    `BENCH_TIMEOUT_S` the wrapper runs with."""
    log = log or case.root / "par.log"
    pids = pids or case.root / "par.pids"
    sleep_script = sleep_script or case.root / "par-sleep.py"
    session_script = session_script or case.root / "par-session.py"
    path = case.root / name
    write(path, PAR_WRAPPER.format(
        selftest=repr(str(Path(__file__).resolve())),
        log=repr(str(log)), pids=repr(str(pids)), sleep_script=repr(str(sleep_script)),
        session_script=repr(str(session_script)),
        cases="".join("    (%r, make(%r, %r, %s)),\n" % (fake, fake, kind, delay)
                      for fake, kind, delay in fakes),
        timeout=timeout, signal_on_spawn=signal_on_spawn, fail_start=fail_start,
        second_signal=second_signal, removed_cwd=removed_cwd,
        bench_timeout=bench_timeout))
    return path


def par_run(wrapper: Path, args: List[str], folder: Path, timeout: int = 20) -> Done:
    """Run the wrapper with `args` to the end; TMPDIR is `folder`."""
    done = subprocess.run(
        [sys.executable, "-I", "-B", str(wrapper), *args],
        stdin=subprocess.DEVNULL, capture_output=True, env=par_env(folder), timeout=timeout)
    return Done(done.returncode,
                done.stdout.decode("utf-8", errors="replace"),
                done.stderr.decode("utf-8", errors="replace"))


def par_start(wrapper: Path, args: List[str], folder: Path) -> subprocess.Popen:
    """Start the wrapper in its own session; TMPDIR is `folder`. Its stdout and stderr go to
    files next to it, read by `par_done`."""
    with (wrapper.parent / (wrapper.stem + ".out")).open("wb") as out, \
            (wrapper.parent / (wrapper.stem + ".err")).open("wb") as err:
        return subprocess.Popen(
            [sys.executable, "-I", "-B", str(wrapper), *args],
            stdin=subprocess.DEVNULL, stdout=out, stderr=err, env=par_env(folder),
            start_new_session=True)


def par_done(process: subprocess.Popen, wrapper: Path, timeout: int = 20) -> Done:
    """Wait for a wrapper started by `par_start` and return its exit and output."""
    code = process.wait(timeout=timeout)
    out = (wrapper.parent / (wrapper.stem + ".out")).read_text(encoding="utf-8",
                                                               errors="replace")
    err = (wrapper.parent / (wrapper.stem + ".err")).read_text(encoding="utf-8",
                                                               errors="replace")
    return Done(code, out, err)


def par_intervals(log: Path) -> Dict[str, Tuple[float, float]]:
    """The [start, end] interval of each fake that ended, from the log of a wrapper."""
    intervals: Dict[str, Tuple[float, float]] = {}
    started: Dict[str, float] = {}
    if not log.exists():
        return intervals
    for line in log.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) != 3:
            continue
        name, kind, value = parts
        try:
            stamp = float(value)
        except ValueError:
            continue
        if kind == "start":
            started[name] = stamp
        elif kind == "end" and name in started:
            intervals[name] = (started.pop(name), stamp)
    return intervals


def par_max_overlap(intervals: List[Tuple[float, float]]) -> int:
    """The largest number of the intervals that run at the same time. Two that only touch
    at an end are not at the same time."""
    events: List[Tuple[float, int]] = []
    for begin, end in intervals:
        events.append((begin, 1))
        events.append((end, -1))
    events.sort()
    current = 0
    best = 0
    for _, delta in events:
        current += delta
        best = max(best, current)
    return best


def par_pids(pids: Path) -> Dict[str, int]:
    """The processes a wrapper wrote: "<name> <pid>" per fake that is one, and
    "<name>-child <pid>" per process a fake started."""
    recorded: Dict[str, int] = {}
    if not pids.exists():
        return recorded
    for line in pids.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) == 2:
            try:
                recorded[parts[0]] = int(parts[1])
            except ValueError:
                pass
    return recorded


def par_gone(pids: Dict[str, int]) -> List[int]:
    """The recorded processes still alive after a short grace; they are killed and returned."""
    deadline = time.monotonic() + 3
    while any(alive(pid) for pid in pids.values()) and time.monotonic() < deadline:
        time.sleep(0.05)
    left = [pid for pid in pids.values() if alive(pid)]
    for pid in left:
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    return left


def par_kill(pids: Dict[str, int]) -> None:
    """Kill every recorded process that is still alive: the cleanup of a case, on any outcome."""
    for pid in pids.values():
        try:
            if alive(pid):
                os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


def case_parallel_concurrency(case: Case) -> None:
    """AC-1: --jobs 4, --jobs 2 and the default run at least two fakes at the same time, never
    more than their number, exit 0, and leave the temporary folder they were given empty. The
    default run needs two CPUs: on one, the default is --jobs 1."""
    runs: List[Tuple[Optional[str], int]] = [("4", 4), ("2", 2)]
    if (os.cpu_count() or 1) >= 2:
        runs.append((None, min(4, os.cpu_count() or 1)))
    for jobs, bound in runs:
        label = "--jobs " + jobs if jobs else "no --jobs"
        log = case.root / ("concurrency-%s.log" % (jobs or "default"))
        folder = case.root / ("concurrency-%s-tmp" % (jobs or "default"))
        wrapper = par_wrapper(case, [(name, "pass", 0.3) for name in "abcdef"], log=log)
        done = par_run(wrapper, ["--jobs", jobs] if jobs else [], folder)
        check(done.code == 0, f"{label}: exit {done.code}, want 0: {last_line(done.err)}")
        intervals = par_intervals(log)
        equal(sorted(intervals), list("abcdef"), f"{label}: fakes that ended")
        best = par_max_overlap(list(intervals.values()))
        check(best <= bound, f"{label}: {best} cases at the same time, want at most {bound}")
        check(best >= 2, f"{label}: {best} cases at the same time, want at least 2")
        left = sorted(path.name for path in folder.iterdir())
        check(not left, f"{label}: left in the temporary folder of the run: {left[:3]}")


def case_parallel_order(case: Case) -> None:
    """AC-2: with --jobs 4, fakes that end out of list order still print one ok line each in
    the order of CASES, then the mutant, then the summary."""
    log = case.root / "order.log"
    wrapper = par_wrapper(case, [("a", "pass", 0.6), ("b", "pass", 0.1),
                                 ("c", "pass", 0.2), ("d", "pass", 0.4)], log=log)
    done = par_run(wrapper, ["--jobs", "4"], case.root / "order-tmp")
    check(done.code == 0, f"--jobs 4: exit {done.code}, want 0: {last_line(done.err)}")
    equal(done.out.splitlines(), [
        "a: ok", "b: ok", "c: ok", "d: ok",
        "mutant early-hidden: ok", "cases: 5; failed: 0",
    ], "stdout")
    intervals = par_intervals(log)
    equal(sorted(intervals), ["a", "b", "c", "d"], "fakes that ended")
    last = max(intervals, key=lambda name: intervals[name][1])
    equal(last, "a", "the fake that ended last (the first of CASES)")


def case_parallel_jobs(case: Case) -> None:
    """AC-3: --jobs 1 and --only <fake> run the fakes one after another in the wrapper's own
    process; --jobs 0, 5 and x each exit 2 before a fake writes to the log."""
    fakes = [(name, "pass-pid", 0.1) for name in "abcdef"]
    runs = (("jobs-1", "--jobs 1", ["--jobs", "1"], fakes, list("abcdef"),
             [name + ": ok" for name in "abcdef"]
             + ["mutant early-hidden: ok", "cases: 7; failed: 0"]),
            ("only-a", "--only a", ["--only", "a"], fakes[:1], ["a"],
             ["a: ok", "cases: 1; failed: 0"]))
    for stem, label, args, run_fakes, ran, wanted in runs:
        log, pids = case.root / (stem + ".log"), case.root / (stem + ".pids")
        wrapper = par_wrapper(case, run_fakes, log=log, pids=pids, name=stem + ".py")
        process = subprocess.Popen(
            [sys.executable, "-I", "-B", str(wrapper), *args],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            env=par_env(case.root / (stem + "-tmp")))
        try:
            out, err = process.communicate(timeout=20)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
        done = Done(process.returncode, out.decode("utf-8", errors="replace"),
                    err.decode("utf-8", errors="replace"))
        check(done.code == 0, f"{label}: exit {done.code}, want 0: {last_line(done.err)}")
        equal(done.out.splitlines(), wanted, f"{label}: stdout")
        own = par_pids(pids)
        equal(sorted(own), ran, f"{label}: fakes that wrote their PID")
        check(all(pid == process.pid for pid in own.values()),
              f"{label}: a fake ran in another process than the wrapper's {process.pid}")
        if args[0] == "--jobs":
            equal(par_max_overlap(list(par_intervals(log).values())), 1,
                  f"{label}: cases at the same time")
    # An invalid --jobs is refused before a case runs; the half that holds before the runner.
    log = case.root / "invalid.log"
    for value in ("0", "5", "x"):
        wrapper = par_wrapper(case, [("a", "pass", 0.1)], log=log, name="invalid.py")
        done = par_run(wrapper, ["--jobs", value], case.root / "invalid-tmp")
        check(done.code == 2, f"--jobs {value}: exit {done.code}, want 2")
    check(not log.exists(), "a fake wrote to the log for --jobs 0, 5 or x")


def case_parallel_failure(case: Case) -> None:
    """AC-4: with --jobs 4, a Failed, a ValueError, a silent exit 3 and a silent exit 0 are
    each reported at their place in the order, the other fakes are ok, and the exit is 1."""
    wrapper = par_wrapper(case, [
        ("fail", "failed", 0.0), ("value", "value", 0.0),
        ("x3", "exit3", 0.0), ("x0", "exit0", 0.0),
        ("ok1", "pass", 0.1), ("ok2", "pass", 0.1),
    ])
    done = par_run(wrapper, ["--jobs", "4"], case.root / "failure-tmp")
    check(done.code == 1, f"--jobs 4: exit {done.code}, want 1: {last_line(done.err)}")
    equal(done.out.splitlines(), [
        "fail: FAILED boom",
        "value: FAILED ValueError: boom",
        "x3: FAILED exit 3",
        "x0: FAILED exit 0",
        "ok1: ok",
        "ok2: ok",
        "mutant early-hidden: ok",
        "cases: 7; failed: 4",
    ], "stdout")


def case_parallel_hang(case: Case) -> None:
    """AC-5: a fake blocked in Case.call on a process that never ends is reported by name at
    the ceiling, the process it started is no longer alive, and the run's temporary folder is
    empty. Section 5: the same for a harness that runs its session in a session of its own; it
    is asked to stop, so that it ends the session itself."""
    log = case.root / "hang.log"
    pids = case.root / "hang.pids"
    folder = case.root / "hang-tmp"
    wrapper = par_wrapper(case, [("hang", "hang-call", 0.0), ("sess", "hang-session", 0.0)],
                          log=log, pids=pids, timeout=1.5)
    try:
        done = par_run(wrapper, ["--jobs", "4"], folder)
        check(done.code == 1, f"--jobs 4: exit {done.code}, want 1: {last_line(done.err)}")
        equal(done.out.splitlines(), [
            "hang: FAILED did not finish within 1.5 s",
            "sess: FAILED did not finish within 1.5 s",
            "mutant early-hidden: ok",
            "cases: 3; failed: 2",
        ], "stdout")
        recorded = par_pids(pids)
        equal(sorted(recorded), ["hang-child", "sess-harness", "sess-session"],
              "processes that wrote their PID")
        left = par_gone(recorded)
        equal(left, [], "processes of the hang still alive")
        left = sorted(path.name for path in folder.iterdir())
        equal(left, [], "left in the temporary folder of the run")
    finally:
        par_kill(par_pids(pids))


def case_parallel_interrupt(case: Case) -> None:
    """AC-6: SIGTERM to a run with --jobs 4 whose fakes hang ends it with 143, after every
    process is gone and the run's temporary folder is removed. SIGHUP ends the run the same
    way. The same when the signal lands in the window of J-9 (the run sends itself SIGTERM
    inside its first start of a case child, before that start returns to the pool), and when a
    second signal lands as the cleanup begins."""
    hanging = [(name, "hang-sleep", 0.0) for name in "abcd"]
    for scenario, fakes, on_spawn, second, number in (
            ("sigterm", hanging, False, False, signal.SIGTERM),
            ("sighup", hanging, False, False, signal.SIGHUP),
            ("on-spawn", hanging[:3], True, False, None),
            ("second-signal", hanging, False, True, signal.SIGTERM)):
        log = case.root / (scenario + ".log")
        pids = case.root / (scenario + ".pids")
        folder = case.root / (scenario + "-tmp")
        wrapper = par_wrapper(case, fakes, log=log, pids=pids, name=scenario + ".py",
                              signal_on_spawn=on_spawn, second_signal=second)
        process = par_start(wrapper, ["--jobs", "4"], folder)
        try:
            if number is not None:
                deadline = time.monotonic() + 10
                while (len(par_pids(pids)) < len(fakes) and time.monotonic() < deadline
                       and process.poll() is None):
                    time.sleep(0.05)
                if process.poll() is None:
                    check(par_pids(pids), f"{scenario}: no fake wrote its PID")
                    os.kill(process.pid, number)
            done = par_done(process, wrapper)
            # A second signal is handled after the cleanup: the run ends by it or by the first
            # one. What must hold is what is left behind.
            wanted = ((128 + number, -number) if second else (128 + (number or signal.SIGTERM),))
            check(done.code in wanted, f"{scenario}: exit {done.code}, want one of {wanted}")
            recorded = par_pids(pids)
            check(recorded, f"{scenario}: no fake wrote its PID")
            left = par_gone(recorded)
            equal(left, [], f"{scenario}: processes of the run still alive")
            left = sorted(path.name for path in folder.iterdir())
            equal(left, [], f"{scenario}: left in the temporary folder of the run")
        finally:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=10)
            par_kill(par_pids(pids))


def case_parallel_start_fails(case: Case) -> None:
    """Section 5: a start that fails with OSError ends the run with that error, after the
    children already running are gone and the run's temporary folder is removed."""
    pids = case.root / "start-fails.pids"
    folder = case.root / "start-fails-tmp"
    wrapper = par_wrapper(case, [(name, "hang-sleep", 0.0) for name in "ab"]
                          + [(name, "pass", 0.0) for name in "cd"], pids=pids,
                          name="start-fails.py", fail_start=3)
    process = par_start(wrapper, ["--jobs", "4"], folder)
    try:
        done = par_done(process, wrapper)
        check(done.code not in (0, None), f"a failed start: exit {done.code}, want an error")
        check("OSError" in done.err and "cases:" not in done.out,
              "a failed start: the error is not named, or a summary was printed: "
              + last_line(done.err))
        recorded = par_pids(pids)
        equal(sorted(recorded), ["a", "b"], "fakes that started")
        left = par_gone(recorded)
        equal(left, [], "processes of the run still alive")
        left = sorted(path.name for path in folder.iterdir())
        equal(left, [], "left in the temporary folder of the run")
    finally:
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait(timeout=10)
        par_kill(par_pids(pids))


def case_parallel_skipped(case: Case) -> None:
    """Section 5: a case that skips passes in the pool as it does in one process. Its line is
    kept and it is not a failure (a case skips, for example, when the suite runs as root)."""
    wrapper = par_wrapper(case, [("skip", "skipped", 0.0), ("ok", "pass", 0.05)])
    done = par_run(wrapper, ["--jobs", "4"], case.root / "skipped-tmp")
    check(done.code == 0, f"--jobs 4: exit {done.code}, want 0: {last_line(done.err)}")
    equal(done.out.splitlines(), [
        "skip: skipped (not here)",
        "ok: ok",
        "mutant early-hidden: ok",
        "cases: 3; failed: 0",
    ], "stdout")


def case_interrupted_start(case: Case) -> None:
    """Section 5, Case.call: a signal that lands while the harness is being started does not
    lose it. The harness is asked to stop, so that it ends the session it started; and in the
    pool the line of a child that prints none carries its cause."""
    folder = case.root / "start-window-tmp"
    for label, stem, args in (("in one process", "start-window-1", ["--only", "win"]),
                              ("in the pool", "start-window-2", ["--jobs", "4"])):
        pids = case.root / (stem + ".pids")
        wrapper = par_wrapper(case, [("win", "start-window", 0.0)], pids=pids,
                              name=stem + ".py")
        try:
            done = par_run(wrapper, args, folder)
            if args[0] == "--only":
                equal(done.code, -signal.SIGINT, f"{label}: exit")
            else:
                equal(done.code, 1, f"{label}: exit")
                lines = done.out.splitlines()
                equal(lines[:1], ["win: FAILED exit -2: KeyboardInterrupt"], f"{label}: the line")
                equal(lines[1:], ["mutant early-hidden: ok", "cases: 2; failed: 1"],
                      f"{label}: the rest")
            recorded = par_pids(pids)
            equal(sorted(recorded), ["win-harness", "win-session"],
                  f"{label}: processes that wrote their PID")
            left = par_gone(recorded)
            equal(left, [], f"{label}: the harness outlived the case")
            left = sorted(path.name for path in folder.iterdir())
            equal(left, [], f"{label}: left in the temporary folder of the run")
        finally:
            par_kill(par_pids(pids))


def case_parallel_removed_cwd(case: Case) -> None:
    """Section 5: the folder a run was started in can be gone by the time the pool starts its
    cases; they still run."""
    start = case.root / "removed-cwd"
    start.mkdir()
    wrapper = par_wrapper(case, [("a", "pass", 0.05), ("b", "pass", 0.05)],
                          name="removed-cwd.py", removed_cwd=True)
    try:
        done = subprocess.run(
            [sys.executable, "-I", "-B", str(wrapper), "--jobs", "4"], cwd=str(start),
            stdin=subprocess.DEVNULL, capture_output=True, timeout=20,
            env=par_env(case.root / "removed-cwd-tmp"))
        removed = not start.exists()
    finally:
        if start.exists():
            start.rmdir()
    check(removed, "the run did not remove the folder it was started in")
    err = done.stderr.decode("utf-8", errors="replace")
    check(done.returncode == 0, f"--jobs 4 from a removed folder: exit {done.returncode}, "
          f"want 0: {last_line(err)}")
    equal(done.stdout.decode("utf-8", errors="replace").splitlines(), [
        "a: ok", "b: ok", "mutant early-hidden: ok", "cases: 3; failed: 0",
    ], "stdout")


def case_call_ceiling(case: Case) -> None:
    """Section 5, Case.call: a harness that runs past BENCH_TIMEOUT_S with a session of its own
    is asked to stop, so that it ends the session itself; nothing outlives the call."""
    pids = case.root / "call-ceiling.pids"
    wrapper = par_wrapper(case, [("late", "timeout-session", 0.0)], pids=pids,
                          name="call-ceiling.py", bench_timeout=1)
    try:
        done = par_run(wrapper, ["--only", "late"], case.root / "call-ceiling-tmp")
        check(done.code == 0, f"exit {done.code}, want 0: {last_line(done.err)}")
        equal(done.out.splitlines(), ["late: ok", "cases: 1; failed: 0"], "stdout")
        equal(sorted(par_pids(pids)), ["late-harness", "late-session"],
              "processes that wrote their PID")
        left = par_gone(par_pids(pids))
        equal(left, [], "processes of the call still alive")
    finally:
        par_kill(par_pids(pids))


def case_end_group(case: Case) -> None:
    """Section 5, _end: a leader that ends at once on the signal, with a member of its group
    that ignores it. The group is gone and the leader is reaped when _end returns."""
    pids = case.root / "end-group.pids"
    wrapper = par_wrapper(case, [("grp", "end-member", 0.0)], pids=pids, name="end-group.py")
    try:
        done = par_run(wrapper, ["--only", "grp"], case.root / "end-group-tmp")
        check(done.code == 0, f"exit {done.code}, want 0: {last_line(done.err)}")
        equal(done.out.splitlines(), ["grp: ok", "cases: 1; failed: 0"], "stdout")
        equal(sorted(par_pids(pids)), ["grp-leader", "grp-member"],
              "processes that wrote their PID")
        left = par_gone(par_pids(pids))
        equal(left, [], "processes of the group still alive")
    finally:
        par_kill(par_pids(pids))


def case_call_restore_window(case: Case) -> None:
    """Section 5, Case.call: a signal that lands right after the handlers of its start window
    are restored does not lose the harness, which has a session of its own by then."""
    pids = case.root / "restore-window.pids"
    wrapper = par_wrapper(case, [("win", "restore-window", 0.0)], pids=pids,
                          name="restore-window.py")
    try:
        done = par_run(wrapper, ["--only", "win"], case.root / "restore-window-tmp")
        check(done.code == 0, f"exit {done.code}, want 0: {last_line(done.err)}")
        equal(done.out.splitlines(), ["win: ok", "cases: 1; failed: 0"], "stdout")
        equal(sorted(par_pids(pids)), ["win-harness", "win-session"],
              "processes that wrote their PID")
        left = par_gone(par_pids(pids))
        equal(left, [], "processes of the call still alive")
    finally:
        par_kill(par_pids(pids))


def case_unreadable_folders(case: Case) -> None:
    if os.geteuid() == 0:
        raise Skipped("root can read any folder")
    folder = case.arm()
    folder.chmod(0)
    case.refused_run("unreadable --arms-dir", arm="plain", arms_dir=folder)
    two_results(case)
    locked = case.root / "locked"
    locked.mkdir()
    locked.chmod(0)
    case.rejected(case.report(locked / "r.md"), "unreadable --out folder")
    case.rejected(case.report(locked / "sub" / "r.md"), "--out below an unreadable folder")


def case_report_write_fails(case: Case) -> None:
    two_results(case)
    out = case.root / "report.md"
    # A file size limit: the report is longer than it, the error line is shorter.
    script = case.patched(
        "import resource, signal\n"
        "signal.signal(signal.SIGXFSZ, signal.SIG_IGN)\n"
        "resource.setrlimit(resource.RLIMIT_FSIZE, (200, 200))")
    case.rejected(case.report(out, bench=script), "a report that cannot be written")
    check(not out.exists(), "a partial report is left")


# -- the history of the benchmark (P400-bench-history) ----------------------------------------

HISTORY_HEAD = (
    "# Benchmark history\n"
    "\n"
    "One row per plugin commit, added by `bench.py history`.\n"
    "\n"
    "| Date | Plugin | Commit | Models | Tasks run | Accepted | In review | Hidden tests "
    "| Cost per accepted (US$) | Median wall (s) | Fix passes | Seeded caught |\n"
    "|---|---|---|---|---|---|---|---|---|---|---|---|\n")
HISTORY_COMMIT = "abcdef0111111111111111111111111111111111"     # the commit of `make_result`
OTHER_COMMIT = "fedcba9222222222222222222222222222222222"
# The row of one `history_task(FIRST_RUN)`.
HISTORY_BASE_ROW = (
    "| 2026-01-01 | 9.9.9 | abcdef0111111111111111111111111111111111 "
    "| claude-stub-1, claude-stub-2[1m] | 1 | 1 | 0 | 2/2 | 0.42 | 12.3 | 1 | no data |\n")
# A valid row of an earlier version, of a commit that no result file of a case has.
HISTORY_OLD_ROW = (
    "| 2025-12-31 | 1.0.0 | 0000000000000000000000000000000000000000 "
    "| claude-old | 2 | 1 | no data | 3/4 | 1.00 | 7.0 | no data | 1/2 |\n")
HISTORY_INVALID = "bench: --history is not a benchmark history"
HISTORY_UNWRITABLE = "bench: the history cannot be written"
HISTORY_NOT_FILE = "bench: --history is not a regular file"
HISTORY_NO_MATCH = "bench: no counted result matches the plugin version and commit"


def history_run(number: int) -> str:
    return "20260101T00%02d00Z-%08x" % (number, number)


def history_task(run: str, **changes: Any) -> Dict[str, Any]:
    """A counted delivery result that has every figure."""
    values: Dict[str, Any] = {"contamination": "clean", "deliverable": "workspace",
                              "route": "SDD", "unit_status": "done", "fix_passes": 1}
    values.update(changes)
    return make_result(run, **values)


def history_review(run: str, caught: Optional[Tuple[str, ...]] = ("a",), seeded: int = 2,
                   **changes: Any) -> Dict[str, Any]:
    """A counted review result; `caught` None means that it was not reviewed."""
    changes.setdefault("contamination", "clean")
    return make_review_result(run, DIFF_ID, seeded, caught,
                              None if caught is None else 0, **changes)


def history_folder(folder: Path, *results: Dict[str, Any]) -> Path:
    folder.mkdir()
    for data in results:
        write(folder / (data["run"] + ".json"), json.dumps(data))
    return folder


def history_call(case: Case, results: Path, history: Path, *extra: str,
                 version: str = "9.9.9", bench: Optional[Path] = None) -> Done:
    """`history` with no --cli: the only `claude` on PATH is the stub."""
    return case.call(["history", "--plugin-version=" + version, "--results-dir", str(results),
                      "--history", str(history), *extra], bench=bench, cli=None)


def history_added(done: Done, line: str = "history: added 9.9.9 abcdef0\n") -> None:
    check(done.code == 0, f"history exit {done.code}, want 0: {last_line(done.err)}")
    equal(done.out, line, "stdout")
    equal(done.err, "", "stderr")


def history_bytes(path: Path, want: bytes, what: str) -> None:
    check(path.is_file(), f"{what}: no history file")
    got = path.read_bytes()
    check(got == want, f"{what}: the history is not as expected; its end is {got[-300:]!r}, "
                       f"want {want[-300:]!r}")


def history_listing(folder: Path) -> List[Tuple[str, str, bytes]]:
    """Every entry of `folder`, with the bytes of each regular file: what a refusal keeps."""
    if not folder.is_dir():
        return []
    found = []
    for path in sorted(folder.iterdir()):
        if path.is_symlink():
            found.append((path.name, "link", os.readlink(str(path)).encode("utf-8")))
        elif path.is_file():
            found.append((path.name, "file", path.read_bytes() if os.access(str(path), os.R_OK)
                          else b""))
        else:
            found.append((path.name, "other", b""))
    return found


def history_refused(case: Case, what: str, line: str, history: Path,
                    run: Callable[[], Done]) -> None:
    """Exit 2, exactly `line`, no path of the case, nothing new and nothing changed."""
    before = history_listing(history.parent)
    existed = history.parent.exists()
    done = run()
    got = case.rejected(done, what)
    equal(got, line, f"{what}: message")
    check(str(case.root) not in done.err, f"{what}: the message holds a path of the case")
    check(history_listing(history.parent) == before and history.parent.exists() == existed,
          f"{what}: the folder of the history was changed")


def case_history_row(case: Case) -> None:
    def delivery(number: int, **changes: Any) -> Dict[str, Any]:
        return history_task(history_run(number), **changes)

    def model(*names: str) -> Dict[str, Any]:
        values = {"input_tokens": 1, "output_tokens": 2, "cache_read_tokens": 3,
                  "cache_creation_tokens": 4, "cost_usd": 0.1}
        return {name: dict(values) for name in names}

    # One task run three times in one arm, one run of another arm and two review runs. The
    # latest date is in the first file. The median of 5.0, 12.2, 12.3 and 40.0 is the exact tie
    # 12.25. Cost: 1.05 over 3 accepted. The figures of the review runs are not delivery ones.
    selected = [
        delivery(1, arm="current", started_at="2026-03-05T23:59:59Z", wall_s=40.0,
                 cost_usd=0.10, unit_status="in-review", fix_passes=0,
                 models=model("claude-zeta", "claude-beta")),
        delivery(2, arm="current", wall_s=12.3, cost_usd=0.20, hidden_total=3, hidden_passed=3,
                 fix_passes=2, models=model("claude-beta")),
        delivery(3, arm="current", wall_s=5.0, cost_usd=0.30, hidden_total=4, hidden_passed=1,
                 accepted=False, fix_passes=1, models=model("other")),
        delivery(4, arm="variant", wall_s=12.2, cost_usd=0.45, hidden_total=5, hidden_passed=5,
                 unit_status="in-review", deliverable="branch", fix_passes=0, models={}),
        history_review(history_run(5), ("a", "b"), 4, arm="variant", cost_usd=9.0,
                       wall_s=999.0, models=model("claude-alpha[1m]", "claude-beta")),
        history_review(history_run(6), ("c",), 3, arm="current", cost_usd=9.0, wall_s=999.0,
                       models={}),
    ]
    # Each of these would change the row: a later date, a model of its own, and for the ones
    # whose commit would count, a second commit.
    loud: Dict[str, Any] = {"started_at": "2026-09-09T00:00:00Z", "cost_usd": 50.0,
                            "wall_s": 5000.0, "models": model("claude-excluded"),
                            "fix_passes": 40}
    plain = {"plugin_commit": None, "arm": "plain"}
    excluded = [
        delivery(10, plugin_version=None, **plain, **loud),
        delivery(11, **plain, **loud),
        delivery(12, contamination="contaminated", **loud),
        delivery(13, contamination="contaminated", plugin_commit=OTHER_COMMIT, **loud),
        delivery(14, contamination="not checked", **loud),
        delivery(15, deliverable="not checked", **loud),
        delivery(16, plugin_version="9.9.8", **loud),
        delivery(17, plugin_version="9.9.8", plugin_commit=OTHER_COMMIT, **loud),
        history_review(history_run(18), contamination="contaminated",
                       started_at="2026-09-09T00:00:00Z"),
    ]
    results = history_folder(case.root / "results", *selected, *excluded)
    write(results / (history_run(20) + ".batch"), "not a batch record")
    write(results / "older" / (history_run(21) + ".json"), '{"version": 1, "old": true}')
    write(results / "notes.txt", "not a result")

    row = (
        "| 2026-03-05 | 9.9.9 | abcdef0111111111111111111111111111111111 "
        "| claude-alpha[1m], claude-beta, claude-zeta, other "
        "| 4 | 3 | 2 | 11/14 | 0.35 | 12.3 | 3 | 3/7 |\n")
    history = case.root / "out" / "history.md"
    history.parent.mkdir()
    history_added(history_call(case, results, history))
    history_bytes(history, (HISTORY_HEAD + row).encode("utf-8"), "a new history")
    equal([path.name for path in sorted(history.parent.iterdir())], ["history.md"],
          "the folder of the history")
    # The same files give the same bytes: no clock is in the row.
    again = case.root / "again.md"
    history_added(history_call(case, results, again))
    history_bytes(again, (HISTORY_HEAD + row).encode("utf-8"), "the same files again")

    # A very large median is printed in full, one decimal.
    huge = history_folder(case.root / "huge", history_task(FIRST_RUN, wall_s=1e30))
    history_added(history_call(case, huge, case.root / "huge.md"))
    history_bytes(case.root / "huge.md", (
        HISTORY_HEAD
        + "| 2026-01-01 | 9.9.9 | abcdef0111111111111111111111111111111111 "
          "| claude-stub-1, claude-stub-2[1m] | 1 | 1 | 0 | 2/2 | 0.42 "
          "| 1000000000000000000000000000000.0 | 1 | no data |\n").encode("utf-8"),
        "a very large wall")
    check(not case.calls(), "the CLI stub was called")

    out = case.probe(
        "options = bench._parser().parse_args(['history', '--plugin-version', '1.2.3'])\n"
        "print(options.results_dir)\n"
        "print(options.history)\n"
        "print(options.plugin_commit)\n")
    equal(out.splitlines(), [str(case.bench.parent / "results"),
                             str(case.bench.parent / "history.md"), "None"], "the defaults")


def case_history_missing(case: Case) -> None:
    head = "| 2026-01-01 | 9.9.9 | abcdef0111111111111111111111111111111111 | "
    models = "claude-stub-1, claude-stub-2[1m]"
    no_route = {"route": None, "unit_status": None, "fix_passes": None}
    first, second, third = history_run(1), history_run(2), history_run(3)
    fixtures: List[Tuple[str, List[Dict[str, Any]], str]] = [
        ("F1", [history_review(first)],
         models + " | 0 | 0 | no data | no data | no data | no data | no data | 1/2 |"),
        ("F2", [history_task(first, models={})],
         "no data | 1 | 1 | 0 | 2/2 | 0.42 | 12.3 | 1 | no data |"),
        ("F3", [history_task(first, **no_route)],
         models + " | 1 | 1 | no data | 2/2 | 0.42 | 12.3 | no data | no data |"),
        ("F4", [history_task(first, unit_status="in-review", fix_passes=None)],
         models + " | 1 | 1 | 1 | 2/2 | 0.42 | 12.3 | no data | no data |"),
        ("F5", [history_task(first, deliverable="none", hidden_passed=None, accepted=False)],
         models + " | 1 | 0 | 0 | no data | no data | 12.3 | 1 | no data |"),
        ("F6", [history_task(first, cost_usd=None)],
         models + " | 1 | 1 | 0 | 2/2 | no data | 12.3 | 1 | no data |"),
        ("F7", [history_task(first), history_review(second), history_review(third, None)],
         models + " | 1 | 1 | 0 | 2/2 | 0.42 | 12.3 | 1 | no data |"),
        # One run of two lacks the value: no figure is made from the other run alone.
        ("one of two runs",
         [history_task(first),
          history_task(second, deliverable="none", hidden_passed=None, accepted=False,
                       cost_usd=None, **no_route)],
         models + " | 2 | 1 | no data | no data | no data | 12.3 | no data | no data |"),
    ]
    for what, results, cells in fixtures:
        folder = history_folder(case.root / what.replace(" ", "-"), *results)
        history = case.root / (what.replace(" ", "-") + ".md")
        history_added(history_call(case, folder, history))
        history_bytes(history, (HISTORY_HEAD + head + cells + "\n").encode("utf-8"), what)
    check(not case.calls(), "the CLI stub was called")


def case_history_mixed(case: Case) -> None:
    low = "1234567" + "0" * 33
    high = "f" * 40
    # The higher commit is in the first file: the message sorts the commits, not the files.
    results = history_folder(
        case.root / "results",
        history_task(history_run(1), plugin_commit=high, cost_usd=2.0, wall_s=20.0,
                     hidden_total=4, hidden_passed=1, accepted=False, fix_passes=5),
        history_task(history_run(2), plugin_commit=low),
        history_task(history_run(3), plugin_commit=low),
        history_review(history_run(4), ("a", "b"), 2, plugin_commit=high))
    several = (
        "bench: the results have more than one plugin commit: "
        "1234567000000000000000000000000000000000, ffffffffffffffffffffffffffffffffffffffff; "
        "choose one with --plugin-commit")
    history = case.root / "out" / "history.md"
    history.parent.mkdir()
    history_refused(case, "two commits, no history", several, history,
                    lambda: history_call(case, results, history))
    write(history, HISTORY_HEAD + HISTORY_OLD_ROW)
    history_refused(case, "two commits, a history", several, history,
                    lambda: history_call(case, results, history))
    # Several commits are reported before the history file is read.
    write(history, "not a history\n")
    history_refused(case, "two commits, a bad history", several, history,
                    lambda: history_call(case, results, history))

    rows = {
        high: "| 2026-01-01 | 9.9.9 | ffffffffffffffffffffffffffffffffffffffff "
              "| claude-stub-1, claude-stub-2[1m] "
              "| 1 | 0 | 0 | 1/4 | no data | 20.0 | 5 | 2/2 |\n",
        low: "| 2026-01-01 | 9.9.9 | 1234567000000000000000000000000000000000 "
             "| claude-stub-1, claude-stub-2[1m] "
             "| 2 | 2 | 0 | 4/4 | 0.42 | 12.3 | 2 | no data |\n",
    }
    lines = {high: "history: added 9.9.9 fffffff\n", low: "history: added 9.9.9 1234567\n"}
    for commit, row in rows.items():
        history = case.root / (commit[:1] + ".md")
        history_added(history_call(case, results, history, "--plugin-commit", commit),
                      lines[commit])
        history_bytes(history, (HISTORY_HEAD + row).encode("utf-8"), f"--plugin-commit {commit}")

    # Neither a plain file nor a result that is filtered out is a second commit.
    one = history_folder(
        case.root / "one",
        history_task(history_run(1)),
        history_task(history_run(2), plugin_commit=None, plugin_version=None),
        history_task(history_run(3), plugin_commit=None),
        history_task(history_run(4), plugin_commit=high, contamination="contaminated"),
        history_task(history_run(5), plugin_commit=high, deliverable="not checked"),
        history_task(history_run(6), plugin_commit=high, plugin_version="9.9.8"),
        history_review(history_run(7), plugin_commit=high, contamination="not checked"))
    history = case.root / "one.md"
    history_added(history_call(case, one, history))
    history_bytes(history, (HISTORY_HEAD + HISTORY_BASE_ROW).encode("utf-8"), "one commit")
    check(not case.calls(), "the CLI stub was called")


def case_history_repeated(case: Case) -> None:
    results = history_folder(case.root / "results", history_task(FIRST_RUN))
    repeated = ("bench: the history already has a row for commit "
                "abcdef0111111111111111111111111111111111")
    history = case.root / "out" / "history.md"
    history.parent.mkdir()
    history_added(history_call(case, results, history))
    history_bytes(history, (HISTORY_HEAD + HISTORY_BASE_ROW).encode("utf-8"), "the first call")
    history_refused(case, "the same call again", repeated, history,
                    lambda: history_call(case, results, history))
    history_refused(case, "the same commit with --plugin-commit", repeated, history,
                    lambda: history_call(case, results, history,
                                         "--plugin-commit", HISTORY_COMMIT))
    # The commit decides, not the rest of the row, and not only the last row.
    write(history, HISTORY_HEAD
          + "| 2025-01-01 | 1.0.0 | abcdef0111111111111111111111111111111111 "
            "| m | 9 | 9 | 9 | 9/9 | 9.00 | 9.0 | 9 | 9/9 |\n" + HISTORY_OLD_ROW)
    history_refused(case, "the commit in an earlier row of another version", repeated, history,
                    lambda: history_call(case, results, history))
    # A repeated commit is reported before the write is tried.
    write(history.parent / "history.md.tmp", "in the way")
    history_refused(case, "a repeated commit and a .tmp file", repeated, history,
                    lambda: history_call(case, results, history))
    (history.parent / "history.md.tmp").unlink()

    # Another commit with the same first 7 characters, and the commit as the text of another
    # cell: neither is a row of this commit.
    near = (HISTORY_HEAD
            + "| 2025-01-01 | 9.9.9 | abcdef0222222222222222222222222222222222 "
              "| abcdef0111111111111111111111111111111111 "
              "| 1 | 1 | 0 | 2/2 | 0.42 | 12.3 | 1 | no data |\n")
    write(history, near)
    history_added(history_call(case, results, history))
    history_bytes(history, (near + HISTORY_BASE_ROW).encode("utf-8"), "a near commit")
    check(not case.calls(), "the CLI stub was called")


def case_history_file(case: Case) -> None:
    results = history_folder(case.root / "results", history_task(FIRST_RUN))
    folder = case.root / "out"
    folder.mkdir()
    history = folder / "h.md"
    temporary = folder / "h.md.tmp"

    def run(target: Path = history, bench: Optional[Path] = None) -> Done:
        return history_call(case, results, target, bench=bench)

    def appended(what: str, old: bytes) -> None:
        history.write_bytes(old)
        history_added(run())
        history_bytes(history, old + HISTORY_BASE_ROW.encode("utf-8"), what)
        check(not temporary.exists(), f"{what}: the temporary file is left")

    head = HISTORY_HEAD.encode("utf-8")
    old_row = HISTORY_OLD_ROW.encode("utf-8")
    appended("header only", head)
    appended("two rows are kept",
             head + old_row + old_row.replace(b"0" * 40, b"1" * 40))
    # Only "\n" ends a row, and the date is checked by its pattern only.
    appended("line breaks other than a newline in a cell",
             head + old_row.replace(b"claude-old", "a\u2028b\x0bc\x0cd\x85e".encode("utf-8"))
             .replace(b"2025-12-31", b"9999-99-99"))

    # The file is replaced by a rename: another name of the old file keeps the old bytes.
    history.write_bytes(head + old_row)
    other_name = case.root / "other-name.md"
    os.link(str(history), str(other_name))
    history_added(run())
    history_bytes(other_name, head + old_row, "the old file after the rename")

    def sized(size: int) -> bytes:
        padding = size - len(head) - len(old_row) + len(b"claude-old")
        data = head + old_row.replace(b"claude-old", b"m" * padding)
        equal(len(data), size, "self-test setup: size")
        return data

    appended("1048576 bytes", sized(1048576))

    def row(old: str, new: str) -> bytes:
        check(HISTORY_OLD_ROW.count(old) == 1, f"self-test setup: {old!r}")
        return (HISTORY_HEAD + HISTORY_OLD_ROW.replace(old, new)).encode("utf-8")

    valid = head + old_row
    zero = "0" * 40
    bad: List[Tuple[str, bytes]] = [
        ("1048577 bytes", sized(1048577)),
        ("not UTF-8", valid.replace(b"claude-old", b"claude-\xff")),
        ("an empty file", b""),
        ("another title", valid.replace(b"# Benchmark history", b"# Benchmark History")),
        ("a byte order mark", b"\xef\xbb\xbf" + valid),
        ("no separator line", head[:head.index(b"|---")]),
        ("CRLF", valid.replace(b"\n", b"\r\n")),
        ("text before a row", head + b"x" + old_row),
        ("text after a row", head + old_row[:-1] + b" x\n"),
        ("a blank line", valid + b"\n"),
        ("no final newline", valid[:-1]),
        ("a bad second row", valid + b"not a row\n"),
        ("a short date", row("2025-12-31", "2025-1-01")),
        ("a fullwidth digit in the date", row("2025-12-31", "202\uff15-12-31")),
        ("a short version", row("1.0.0", "1.0")),
        ("a commit of 39 characters", row(zero, "0" * 39)),
        ("an uppercase commit", row(zero, "A" * 40)),
        ("eight cells", row(" claude-old |", "")),
        ("ten cells", row(" claude-old |", " claude-old | x |")),
        ("an empty cell", row("claude-old", "")),
        ("an empty last cell", row("| 1/2 |", "|  |")),
        ("a bar in a cell", row("claude-old", "claude|old")),
        ("a carriage return in a cell", row("claude-old", "claude\rold")),
        ("no closing bar", row("| 1/2 |", "| 1/2")),
    ]
    for what, data in bad:
        history.write_bytes(data)
        history_refused(case, what, HISTORY_INVALID, history, run)

    history.unlink()
    history.mkdir()
    history_refused(case, "a folder", HISTORY_NOT_FILE, history, run)
    history.rmdir()
    os.mkfifo(str(history))
    history_refused(case, "a pipe", HISTORY_NOT_FILE, history, run)
    history.unlink()
    target = case.root / "target.md"
    target.write_bytes(valid)
    os.symlink(str(target), str(history))
    history_refused(case, "a symbolic link", HISTORY_NOT_FILE, history, run)
    history_bytes(target, valid, "the target of the link")
    history.unlink()
    os.symlink(str(case.root / "no-target.md"), str(history))
    history_refused(case, "a dangling link", HISTORY_NOT_FILE, history, run)
    check(not (case.root / "no-target.md").exists(), "a dangling link: its target was created")
    history.unlink()
    if os.geteuid() != 0:                       # root can read any file
        history.write_bytes(valid)
        history.chmod(0)
        history_refused(case, "an unreadable file", "bench: --history cannot be accessed",
                        history, run)
        history.chmod(0o644)
        history_bytes(history, valid, "the unreadable file")
        history.unlink()

    # A temporary file that was there makes the write fail, and stays.
    write(temporary, "not of this call")
    history_refused(case, "a .tmp file and no history", HISTORY_UNWRITABLE, history, run)
    history.write_bytes(valid)
    history_refused(case, "a .tmp file", HISTORY_UNWRITABLE, history, run)
    temporary.unlink()

    # A file size limit: the new history is longer than it, the error line is shorter, so the
    # write of the temporary file stops midway.
    def limited(size: int) -> Path:
        return case.patched(
            "import resource, signal\n"
            "signal.signal(signal.SIGXFSZ, signal.SIG_IGN)\n"
            f"resource.setrlimit(resource.RLIMIT_FSIZE, ({size}, {size}))")

    script = limited(len(valid) + 20)
    history_refused(case, "a write that fails midway", HISTORY_UNWRITABLE, history,
                    lambda: run(bench=script))
    history_bytes(history, valid, "after the failed write")
    history.unlink()
    script = limited(100)
    history_refused(case, "a new history that cannot be written", HISTORY_UNWRITABLE, history,
                    lambda: run(bench=script))
    equal(history_listing(folder), [], "the folder after the failed writes")
    # An interrupt at the rename is no OSError; the temporary file is removed all the same.
    history.write_bytes(valid)
    script = case.patched(
        "def interrupted(*args):\n"
        "    raise KeyboardInterrupt\n"
        "bench.os.replace = interrupted")
    done = run(bench=script)
    check("KeyboardInterrupt" in done.err, "an interrupted write: no interrupt")
    equal(history_listing(folder), [(history.name, "file", valid)],
          "the folder after an interrupted write")
    check(not case.calls(), "the CLI stub was called")


def case_history_rejects(case: Case) -> None:
    good = history_folder(case.root / "good", history_task(FIRST_RUN))
    folder = case.root / "out"
    folder.mkdir()
    history = folder / "history.md"

    def call(*args: str) -> Done:
        return case.call(["history", *args], cli=None)

    def refused(what: str, line: str, results: Path = good, target: Path = history,
                version: str = "9.9.9", extra: Tuple[str, ...] = ()) -> None:
        history_refused(case, what, line, target, lambda: history_call(
            case, results, target, *extra, version=version))

    bad_version = "bench: --plugin-version must be <x.y.z>"
    bad_commit = "bench: --plugin-commit must be 40 lowercase hex characters"
    for version in ("", "9.9", "9.9.9.9", "v9.9.9", "9.9.9-rc1", " 9.9.9", "9.9.9\n",
                    "9.9.\uff19", "1234567890.9.9"):
        refused(f"version {version!r}", bad_version, version=version)
    for commit in ("", "abcdef0", "a" * 39, "a" * 41, "A" * 40, "g" * 40,
                   "a" * 40 + "\n", "\uff11" * 40):
        refused(f"commit {commit!r}", bad_commit, extra=("--plugin-commit=" + commit,))

    # No selected result.
    refused("a version that no result has", HISTORY_NO_MATCH, version="9.9.8")
    refused("a commit that no result has", HISTORY_NO_MATCH,
            extra=("--plugin-commit", OTHER_COMMIT))
    empty = history_folder(case.root / "empty")
    refused("an empty results folder", HISTORY_NO_MATCH, results=empty)
    uncounted = history_folder(
        case.root / "uncounted",
        history_task(history_run(1), contamination="contaminated"),
        history_task(history_run(2), contamination="not checked"),
        history_task(history_run(3), deliverable="not checked"),
        history_task(history_run(4), plugin_commit=None),
        history_review(history_run(5), contamination="contaminated"))
    refused("no counted result", HISTORY_NO_MATCH, results=uncounted)

    # A results folder that cannot be read, and an invalid entry next to a good one.
    unreadable = "bench: --results-dir cannot be accessed"
    refused("a missing results folder", unreadable, results=case.root / "no-such-folder")
    write(case.root / "a-file", "x")
    refused("a results folder that is a file", unreadable, results=case.root / "a-file")

    invalid = history_folder(case.root / "invalid", history_task(FIRST_RUN))
    old = history_task(SECOND_RUN, plugin_version="1.0.0")
    del old["unit_status"]
    entry = invalid / (SECOND_RUN + ".json")
    write(entry, json.dumps(old))
    without_key = ("bench: invalid result file: 20260102T030405Z-0000000b.json: "
                   "missing key unit_status")
    refused("a result file without a key", without_key, results=invalid)
    equal(case.rejected(case.report(results_dir=invalid), "report on the same folder"),
          without_key, "the message of report")
    write(entry, "{")
    refused("a result file that is not JSON",
            "bench: invalid result file: 20260102T030405Z-0000000b.json: not UTF-8 JSON",
            results=invalid)
    entry.unlink()
    entry.mkdir()
    refused("a folder named as a result file",
            "bench: invalid result file: 20260102T030405Z-0000000b.json: not a regular file",
            results=invalid)
    entry.rmdir()
    write(invalid / "private-name.json", "{}")
    refused("a file that is not named after a run",
            "bench: invalid result file: a file that is not named after a run: "
            "missing key version, run, started_at, arm, task, end, budget_usd, cost_usd, "
            "wall_s, models, plugin_commit, plugin_version, hidden_total, hidden_passed, "
            "accepted, contamination, deliverable, fix_passes, route, unit_status, kind, "
            "seeded_total, seeded_caught, false_positives", results=invalid)

    # The history file is looked at after the results.
    missing_folder = "bench: the folder of --history does not exist"
    refused("a missing folder of --history", missing_folder,
            target=case.root / "no-such-folder" / "history.md")
    refused("a folder of --history that is a file", missing_folder,
            target=case.root / "a-file" / "history.md")
    write(history, "not a history\n")
    refused("no selected result and a bad history", HISTORY_NO_MATCH, version="9.9.8")
    history.unlink()

    # The order of the checks: version, commit, result files.
    nowhere = case.root / "no-such-folder"
    refused("a bad version and a bad commit", bad_version, version="x",
            extra=("--plugin-commit=x",))
    refused("a bad commit and no results folder", bad_commit, results=nowhere,
            extra=("--plugin-commit=x",))

    # The command line: a required version, and no abbreviated option.
    paths = ("--results-dir", str(good), "--history", str(history))
    history_refused(case, "no --plugin-version",
                    "bench: the following arguments are required: --plugin-version", history,
                    lambda: call(*paths))
    history_refused(case, "an abbreviated option", "bench: unrecognized arguments", history,
                    lambda: call("--plugin-version", "9.9.9", *paths,
                                 "--plugin-com", HISTORY_COMMIT))
    if os.geteuid() != 0:                       # root can read any folder
        locked = history_folder(case.root / "locked", history_task(FIRST_RUN))
        locked.chmod(0)
        refused("an unreadable results folder", unreadable, results=locked)
        locked.chmod(0o755)
    equal(history_listing(folder), [], "the folder of the history")
    check(not (case.root / "no-such-folder").exists(), "a folder was created")
    check(not case.calls(), "the CLI stub was called")


# -- several runs within a maximum (card O-09) ------------------------------------------------

BATCH_HEAD = (
    "| Batch | Arm | Task | Results | Maximum (US$) | Run limit (US$) | Charged (US$) | State |"
)
BATCH_RULE = "|---|---|---|---|---|---|---|---|"


def batch_run(case: Case, scenario: str, runs: int, max_spend: str,
              run_limit: Optional[str] = None, **options: Any) -> Done:
    extra = ("--runs", str(runs))
    if run_limit is not None:
        extra += ("--run-limit", run_limit)
    return case.run(scenario, max_spend=max_spend, extra=extra, **options)


def stopped_line(done: int, planned: int) -> str:
    return f"stopped: {done} of {planned} runs, nothing left of --max-spend"


def printed_runs(case: Case, done: Done, stopped: Optional[str] = None) -> List[Dict[str, Any]]:
    """The results of a `run` that exited 0, in the order of its `result:` lines."""
    check(done.code == 0, f"run exit {done.code}, want 0: {last_line(done.err)}")
    names = [line[len("result: "):] for line in done.out.splitlines()
             if line.startswith("result: ")]
    want = "".join(f"result: {name}\n" for name in names)
    equal(done.out, want + (stopped + "\n" if stopped else ""), "stdout")
    equal(sorted(names), [path.name for path in case.result_files()], "result files")
    return [json.loads((case.results / name).read_text(encoding="utf-8")) for name in names]


def budgets(case: Case) -> List[str]:
    """The --max-budget-usd text of each call of the stub."""
    return [call["argv"][call["argv"].index("--max-budget-usd") + 1] for call in case.calls()]


def check_record(case: Case, planned: int, maximum: float, limit: float,
                 runs: List[Tuple[Optional[str], float]]) -> List[str]:
    """The one record of 5.2; `runs` holds (run name or None for any, budget). Returns the
    names."""
    paths = case.batch_files()
    equal(len(paths), 1, "batch records")
    data = json.loads(paths[0].read_text(encoding="utf-8"))
    equal(sorted(data), sorted(("version", "arm", "task", "planned", "max_spend_usd",
                                "run_limit_usd", "runs")), "record keys")
    equal((data["version"], data["arm"], data["task"], data["planned"]),
          (1, ARM_ID, TASK_ID, planned), "version, arm, task, planned")
    check(data["max_spend_usd"] == maximum and data["run_limit_usd"] == limit,
          f"record amounts: {data['max_spend_usd']!r}, {data['run_limit_usd']!r}")
    check(all(sorted(item) == ["budget_usd", "run"] for item in data["runs"]),
          "keys of the record's runs")
    names = [item["run"] for item in data["runs"]]
    equal(len(names), len(runs), "runs in the record")
    for item, (name, budget) in zip(data["runs"], runs):
        check(re.fullmatch(RUN_PATTERN, item["run"]) and name in (None, item["run"]),
              f"run in the record: {item['run']!r}, want {name!r}")
        check(item["budget_usd"] == budget, f"budget in the record: {item['budget_usd']!r}")
    equal(len(set(names)), len(names), "different runs in the record")
    equal(paths[0].name, names[0] + ".batch", "record name")
    return names


def run_row(data: Dict[str, Any], end: Optional[str] = None) -> str:
    def money(value: Optional[float]) -> str:
        return "unknown" if value is None else "%.2f" % value

    plugin = "none" if data["plugin_commit"] is None else "%s (%s)" % (
        data["plugin_version"], data["plugin_commit"][:7])
    if data.get("kind") == "diff":
        # A review row (card O-13 5.5): the Hidden tests cell is `seeded <caught>/<total>` or
        # `not reviewed`; the Accepted cell is `n/a`; the Counted cell is `contamination` only
        # (5.2: a review has no deliverable, so only `contamination` decides it counts).
        hidden = "not reviewed" if data["seeded_caught"] is None else \
            f"seeded {len(data['seeded_caught'])}/{data['seeded_total']}"
        if data["contamination"] == "contaminated":
            counted = "no (contaminated)"
        elif data["contamination"] == "clean":
            counted = "yes"
        else:
            counted = "no (not checked)"
        cells = (
            data["run"], data["arm"], data["task"], data["started_at"], end or data["end"],
            hidden, "n/a",
            money(data["cost_usd"]), money(data["budget_usd"]), "%.1f" % data["wall_s"], plugin,
            ", ".join(sorted(data["models"])) or "none", counted,
        )
        return "| " + " | ".join(str(cell) for cell in cells) + " |"
    passed = "unknown" if data["hidden_passed"] is None else data["hidden_passed"]
    hidden = ("no deliverable" if data["deliverable"] == "none"
              else f"{passed}/{data['hidden_total']}")
    if data["contamination"] == "contaminated":
        counted = "no (contaminated)"
    elif data["contamination"] == "clean" and data["deliverable"] != "not checked":
        counted = "yes"
    else:
        counted = "no (not checked)"
    return "| " + " | ".join((
        data["run"], data["arm"], data["task"], data["started_at"], end or data["end"],
        hidden, "yes" if data["accepted"] else "no",
        money(data["cost_usd"]), money(data["budget_usd"]), "%.1f" % data["wall_s"], plugin,
        ", ".join(sorted(data["models"])) or "none", counted)) + " |"


def missing_row(run: str, budget: str) -> str:
    started = datetime.strptime(run[:16], "%Y%m%dT%H%M%SZ").strftime("%Y-%m-%dT%H:%M:%SZ")
    return (f"| {run} | {ARM_ID} | {TASK_ID} | {started} | no result file | unknown | no "
            f"| unknown | {budget} | unknown | unknown | unknown | no (no result file) |")


def batch_row(batch: str, results: str, maximum: str, limit: str, charged: str,
              state: str) -> str:
    return (f"| {batch} | {ARM_ID} | {TASK_ID} | {results} | {maximum} | {limit} | {charged} "
            f"| {state} |")


def check_report(case: Case, runs_line: str, partial: Optional[str], rows: List[str],
                 batches: List[str], count: Optional[int] = None,
                 unchecked: bool = False, arms: Optional[List[str]] = None) -> None:
    """The whole report, line by line. `rows` are sorted here, by the run name they start with.

    `count` is the number of `report: N run(s)`; None when the card does not say it (a run
    without a result file). `unchecked` says that no result has another value than
    `not checked`, so the report says that no run counts yet. `arms` are the expected rows of
    the Arms section (5.2), in the order of the arm ids."""
    out = case.root / "batch-report.md"
    if out.exists():
        out.unlink()
    done = case.report(out)
    check(done.code == 0, f"report exit {done.code}, want 0: {last_line(done.err)}")
    if count is None:
        check(re.fullmatch(r"report: \d+ run\(s\)\n", done.out), f"stdout: {done.out!r}")
    else:
        equal(done.out, f"report: {count} run(s)\n", "stdout")
    lines = out.read_text(encoding="utf-8").rstrip("\n").split("\n")
    built = lines[2] if len(lines) > 2 else ""
    check(re.fullmatch(r"- Built: \d{4}-\d{2}-\d{2}(, UTC)?", built), f"third line: {built!r}")
    want = ["# Benchmark report", "", built, runs_line]
    want += [partial] if partial else []
    want += ([""] if not unchecked else
             ["", "No run counts yet: contamination and the deliverable are not checked.", ""])
    want += [TABLE_HEAD, TABLE_RULE, *sorted(rows)]
    if batches:
        want += ["", "## Batches", "", BATCH_HEAD, BATCH_RULE, *batches]
    want += ["", "## Arms", "", "- Reference: current", "", ARMS_HEAD, ARMS_RULE, *(arms or [])]
    for number, (got, expected) in enumerate(zip(lines, want), start=1):
        check(got == expected, f"report line {number}: got {got!r}, want {expected!r}")
    equal(len(lines), len(want), "number of report lines")


def one_call_cli(case: Case, before: str) -> str:
    """A --cli that runs the shell command `before`, then the stub."""
    program = case.root / "wrapped-cli"
    write(program, f'#!/bin/sh\n{before}\nexec {STUB_CLI} "$@"\n')
    program.chmod(0o755)
    return shlex.quote(str(program))


def ended_after_one(case: Case, done: Done, code: int, budget: float) -> str:
    """A batch of which only the first session ran, and only that run is in the record."""
    check(done.code == code, f"run exit {done.code}, want {code}: {last_line(done.err)}")
    equal(len(case.calls()), 1, "calls of the stub")
    files = case.result_files()
    equal(len(files), 1, "result files")
    check_record(case, 2, 1.0, budget, [(files[0].stem, budget)])
    equal(len(case.all_files()), 2, "files in the results folder")
    case.nothing_left()
    return files[0].name


def failed_after_one(case: Case, done: Done, budget: float) -> None:
    name = ended_after_one(case, done, 1, budget)
    equal(done.out, f"result: {name}\n", "stdout")
    lines = done.err.splitlines()
    check(len(lines) == 1 and lines[0].startswith("bench: "),
          f"stderr is not one 'bench: ' line: {clip(done.err)}")


def case_batch_budgets(case: Case) -> None:
    done = batch_run(case, "cost:0.30", 3, "1.00", "0.50")
    results = printed_runs(case, done)
    equal(len(results), 3, "runs")
    equal(budgets(case), ["0.50", "0.50", "0.40"], "budgets of the sessions")
    calls = case.calls()
    equal(len({call["cwd"] for call in calls}), 3, "different workspaces")
    for call in calls:
        equal((call["commits"], call["status"]), ("1", ""), "commits and status of a workspace")
        equal(call["files"].get("workspace/median.py"), sha(SAMPLE / "start" / "median.py"),
              "workspace/median.py at the start of a session")
    equal([data["budget_usd"] for data in results], [0.5, 0.5, 0.4], "budget_usd")
    names = check_record(case, 3, 1.0, 0.5,
                         [(data["run"], data["budget_usd"]) for data in results])
    check_report(case, "- Runs: 3 (counted: 3; not checked: 0)", None,
                 [run_row(data) for data in results],
                 [batch_row(names[0], "3/3", "1.00", "0.50", "0.90", "complete")], 3,
                 arms=arms_rows(results))
    case.nothing_left()


def case_batch_stops(case: Case) -> None:
    done = batch_run(case, "cost:0.42,budget:1.10", 3, "1.50")
    results = printed_runs(case, done, stopped_line(2, 3))
    equal(budgets(case), ["1.50", "1.08"], "budgets of the sessions")
    equal([data["end"] for data in results], ["finished", "budget"], "ends")
    batch = results[0]["run"]
    check_report(case, "- Runs: 2 (counted: 2; not checked: 0)", "- Partial: 1 of 1 batch(es)",
                 [run_row(results[0]), run_row(results[1], "budget (maximum)")],
                 [batch_row(batch, "2/3", "1.50", "1.50", "1.52", "partial")], 2,
                 arms=arms_rows([results[0], results[1]]))
    case.nothing_left()


def case_batch_cut_last(case: Case) -> None:
    done = batch_run(case, "cost:0.60,budget:0.41", 2, "1.00")
    results = printed_runs(case, done)
    equal(budgets(case), ["1.00", "0.40"], "budgets of the sessions")
    check_report(case, "- Runs: 2 (counted: 2; not checked: 0)", "- Partial: 1 of 1 batch(es)",
                 [run_row(results[0]), run_row(results[1], "budget (maximum)")],
                 [batch_row(results[0]["run"], "2/2", "1.00", "1.00", "1.01", "partial")], 2,
                 arms=arms_rows([results[0], results[1]]))


def case_batch_no_cost(case: Case) -> None:
    done = batch_run(case, "no-result", 3, "1.00", "0.50")
    results = printed_runs(case, done, stopped_line(2, 3))
    equal(budgets(case), ["0.50", "0.50"], "budgets of the sessions")
    equal([data["cost_usd"] for data in results], [None, None], "cost_usd")
    check_report(case, "- Runs: 2 (counted: 2; not checked: 0)", "- Partial: 1 of 1 batch(es)",
                 [run_row(data) for data in results],
                 [batch_row(results[0]["run"], "2/3", "1.00", "0.50", "1.00", "partial")], 2,
                 arms=arms_rows(results))
    case.nothing_left()


def case_batch_interrupted(case: Case) -> None:
    command = case.bench_command(
        ["run", "--arm", ARM_ID, "--task", TASK_ID, "--max-spend=1.00", "--runs", "3",
         "--run-limit", "0.50", "--arms-dir", str(ARMS), "--tasks-dir", str(TASKS),
         "--results-dir", str(case.results), "--plugin-repo", str(case.plugin())])
    process = subprocess.Popen(
        command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL, cwd=str(case.root),
        env=case.environment("cost:0.42,hang", None), start_new_session=True)
    try:
        ready = case.stub / "ready"
        deadline = time.monotonic() + 10
        while not ready.exists() and time.monotonic() < deadline and process.poll() is None:
            time.sleep(0.02)
        check(ready.exists(), f"the second session did not start (exit {process.poll()})")
        first = [path.stem for path in case.result_files()]
        equal(len(first), 1, "result files while the second session runs")
        running = check_record(case, 3, 1.0, 0.5, [(first[0], 0.5), (None, 0.5)])
        process.send_signal(signal.SIGTERM)
        code = process.wait(timeout=10)
    finally:
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
        left = gone(case) if (case.stub / "session.pids").exists() else []
    equal(code, 143, "exit code")
    equal(left, [], "processes still alive")
    equal([path.stem for path in case.result_files()], first, "result files")
    check_record(case, 3, 1.0, 0.5, [(name, 0.5) for name in running])
    case.nothing_left()
    data = json.loads(case.result_files()[0].read_text(encoding="utf-8"))
    check_report(case, "- Runs: 2 (counted: 1; not checked: 0; no result file: 1)",
                 "- Partial: 1 of 1 batch(es)",
                 [run_row(data), missing_row(running[1], "0.50")],
                 [batch_row(running[0], "1/3", "1.00", "0.50", "0.92", "partial")],
                 arms=arms_rows([data]))


def case_reject_batch_options(case: Case) -> None:
    # Accepted first: a harness without the options refuses everything below as unknown.
    refused_results, case.results = case.results, case.root / "accepted"
    done = batch_run(case, "cost:0.30", 20, "0.01", "0.01")
    check(done.code == 0, f"valid --runs and --run-limit: exit {done.code}: {last_line(done.err)}")
    equal((len(case.calls()), len(case.result_files())), (1, 1), "calls and result files")
    (case.stub / "calls.jsonl").unlink()
    case.results = refused_results
    for value in ("0", "21", "-1", "1.5", "abc", "", " 2", "1e1"):
        case.refused_run(f"--runs {value!r}", extra=("--runs=" + value,))
    for value in ("", "0", "0.00", "-1", "1.234", "1,5", "1e2", "abc", "123456", " 1", ".5",
                  "nan"):
        case.refused_run(f"--run-limit {value!r}", extra=("--run-limit=" + value,))


def case_batch_late_failure(case: Case) -> None:
    # The CLI removes itself, so the second start fails.
    program = case.root / "wrapped-cli"
    cli = one_call_cli(case, "/bin/rm -- " + shlex.quote(str(program)))
    failed_after_one(case, batch_run(case, "cost:0.30", 2, "1.00", "0.50", cli=cli), 0.5)
    # The first session removes the task's start/, so the second preparation fails.
    (case.stub / "calls.jsonl").unlink()
    case.results = case.root / "preparation"
    tasks = case.task()
    cli = one_call_cli(case, "/bin/rm -rf -- " + shlex.quote(str(tasks / TASK_ID / "start")))
    failed_after_one(case, batch_run(case, "cost:0.30", 2, "1.00", "0.50", cli=cli,
                                     tasks_dir=tasks), 0.5)


def case_batch_result_not_written(case: Case) -> None:
    done = batch_run(case, "cost:0.10,many-models", 3, "1.00", "0.50")
    check(done.code == 1, f"run exit {done.code}, want 1: {last_line(done.err)}")
    equal(len(case.calls()), 2, "calls of the stub")
    files = case.result_files()
    equal(len(files), 1, "result files")
    equal(done.out, f"result: {files[0].name}\n", "stdout")
    lines = done.err.splitlines()
    check(len(lines) == 1 and lines[0].startswith("bench: "),
          f"stderr is not one 'bench: ' line: {clip(done.err)}")
    check_record(case, 3, 1.0, 0.5, [(files[0].stem, 0.5), (None, 0.5)])
    case.nothing_left()


def failing_record(at: int, error: str) -> str:
    """A patch: writing the record that names `at` runs raises `error`."""
    return ("_real = getattr(bench, 'write_record', None)\n"
            "def _write(results_dir, record):\n"
            f"    if len(record['runs']) == {at}:\n"
            f"        raise {error}\n"
            "    return _real(results_dir, record)\n"
            "bench.write_record = _write")


def case_batch_record_fails(case: Case) -> None:
    script = case.patched(failing_record(2, "OSError('no space')"))
    failed_after_one(case, batch_run(case, "cost:0.30", 2, "1.00", "0.50", bench=script), 0.5)
    (case.stub / "calls.jsonl").unlink()
    case.results = case.root / "first"
    script = case.patched(failing_record(1, "bench.BenchError('the record')"))
    case.rejected(batch_run(case, "cost:0.30", 2, "1.00", "0.50", bench=script),
                  "the first record cannot be written")
    check(not case.calls(), "the stub was called")
    equal(case.all_files(), [], "files in the results folder")
    case.nothing_left()


def case_batch_start_fails(case: Case) -> None:
    def again(name: str) -> None:
        case.results = case.root / name
        if (case.stub / "calls.jsonl").exists():
            (case.stub / "calls.jsonl").unlink()

    # A signal between the runs: the second run is never started.
    script = case.patched(
        "import os, signal\n"
        "_real = bench._remove_tree\n"
        "sent = []\n"
        "def _remove(path):\n"
        "    if not sent:\n"
        "        sent.append(True)\n"
        "        os.kill(os.getpid(), signal.SIGTERM)\n"
        "    return _real(path)\n"
        "bench._remove_tree = _remove")
    done = batch_run(case, "cost:0.30", 2, "1.00", "0.50", bench=script)
    ended_after_one(case, done, 143, 0.5)

    # A signal after the record of the second run is written, before its session starts.
    again("after-record")
    script = case.patched(
        "import os, signal\n"
        "_real = getattr(bench, 'write_record', None)\n"
        "sent = []\n"
        "def _write(results_dir, record):\n"
        "    _real(results_dir, record)\n"
        "    if len(record['runs']) == 2 and not sent:\n"
        "        sent.append(True)\n"
        "        os.kill(os.getpid(), signal.SIGTERM)\n"
        "bench.write_record = _write")
    done = batch_run(case, "cost:0.30", 2, "1.00", "0.50", bench=script)
    ended_after_one(case, done, 143, 0.5)

    # The CLI of the first run cannot start: the record without runs is removed.
    again("no-start")
    program = case.root / "broken-cli"
    program.write_bytes(b"\x00\x01 this is no program\n")
    program.chmod(0o755)
    done = batch_run(case, "cost:0.30", 2, "1.00", "0.50", cli=shlex.quote(str(program)))
    case.rejected(done, "CLI of the first run cannot start")
    equal(case.all_files(), [], "files in the results folder")
    case.nothing_left()


def make_record(batch: str, runs: List[Tuple[str, float]], **changes: Any) -> Dict[str, Any]:
    data: Dict[str, Any] = {
        "version": 1, "arm": ARM_ID, "task": TASK_ID, "planned": 2, "max_spend_usd": 3.0,
        "run_limit_usd": 1.5, "runs": [{"run": run, "budget_usd": usd} for run, usd in runs],
    }
    assert not runs or runs[0][0] == batch
    data.update(changes)
    return data


def case_report_record_only(case: Case) -> None:
    case.results.mkdir()
    write(case.results / (SECOND_RUN + ".batch"),
          json.dumps(make_record(SECOND_RUN, [(SECOND_RUN, 0.5)])))
    lost = missing_row(SECOND_RUN, "0.50")
    lost_batch = batch_row(SECOND_RUN, "0/2", "3.00", "1.50", "0.50", "partial")
    check_report(case, "- Runs: 1 (counted: 0; not checked: 0; no result file: 1)",
                 "- Partial: 1 of 1 batch(es)", [lost], [lost_batch], 1,
                 unchecked=True, arms=arms_rows([]))
    # A second batch, complete: one row per record in the order of the batch names.
    data = make_result(FIRST_RUN)
    write(case.results / (FIRST_RUN + ".json"), json.dumps(data))
    write(case.results / (FIRST_RUN + ".batch"),
          json.dumps(make_record(FIRST_RUN, [(FIRST_RUN, 1.5)], planned=1)))
    check_report(case, "- Runs: 2 (counted: 0; not checked: 1; no result file: 1)",
                 "- Partial: 1 of 2 batch(es)", [run_row(data), lost],
                 [batch_row(FIRST_RUN, "1/1", "3.00", "1.50", "0.42", "complete"), lost_batch], 2,
                 unchecked=True, arms=arms_rows([data]))
    # The row of a run without a result file keeps its place: before a later run with one.
    case.results = case.root / "order"
    case.results.mkdir()
    write(case.results / (FIRST_RUN + ".batch"),
          json.dumps(make_record(FIRST_RUN, [(FIRST_RUN, 0.5)])))
    write(case.results / (SECOND_RUN + ".json"), json.dumps(make_result(SECOND_RUN)))
    out = case.root / "order.md"
    equal(case.report(out).code, 0, "report exit")
    text = out.read_text(encoding="utf-8")
    check(0 <= text.find(missing_row(FIRST_RUN, "0.50")) < text.find(run_row(make_result(SECOND_RUN))),
          "the run without a result file is not before the later run")


def case_batch_withdraw_fails(case: Case) -> None:
    # A signal before the second session, and the record cannot be written again to remove it.
    script = case.patched(
        "import os, signal\n"
        "_real = bench.write_record\n"
        "sent = []\n"
        "def _write(results_dir, record):\n"
        "    if sent:\n"
        "        raise OSError('no')\n"
        "    _real(results_dir, record)\n"
        "    if len(record['runs']) == 2:\n"
        "        sent.append(True)\n"
        "        os.kill(os.getpid(), signal.SIGTERM)\n"
        "bench.write_record = _write")
    done = batch_run(case, "cost:0.30", 2, "1.00", "0.50", bench=script)
    equal(done.code, 143, "exit code")
    equal(done.err.strip(), "bench: the batch record still names a run that did not start",
          "stderr")
    equal(len(case.calls()), 1, "calls of the stub")
    first = case.result_files()[0].stem
    record = json.loads((case.results / (first + ".batch")).read_text(encoding="utf-8"))
    equal(len(record["runs"]), 2, "runs in the record")


def case_batch_record_rejects(case: Case) -> None:
    first = make_result(FIRST_RUN)
    # Ended on its budget, which was the whole run limit: not cut by the maximum.
    second = make_result(SECOND_RUN, end="budget", cost_usd=1.5, accepted=False)
    for data in (first, second):
        write(case.results / (data["run"] + ".json"), json.dumps(data))
    good = make_record(FIRST_RUN, [(FIRST_RUN, 1.5), (SECOND_RUN, 1.5)])
    path = case.results / (FIRST_RUN + ".batch")
    write(path, json.dumps(good))
    check_report(case, "- Runs: 2 (counted: 0; not checked: 2)", None,
                 [run_row(first), run_row(second)],
                 [batch_row(FIRST_RUN, "2/2", "3.00", "1.50", "1.92", "complete")], 2,
                 unchecked=True, arms=arms_rows([first, second]))

    marker = "LEAKED_VALUE_" + secrets.token_hex(8).upper()
    text = json.dumps(good)
    entry = good["runs"][0]
    other = good["runs"][1]

    def changed(**changes: Any) -> bytes:
        return json.dumps(dict(good, **changes)).encode("utf-8")

    def with_entry(**changes: Any) -> bytes:
        return changed(runs=[dict(entry, **changes), other])

    variants = {
        "extra key": changed(note=marker),
        "missing key": json.dumps(
            {key: value for key, value in good.items() if key != "planned"}).encode(),
        "version 2": changed(version=2),
        "version true": changed(version=True),
        "arm": changed(arm="../" + marker),
        "task": changed(task=marker),
        "planned 0": changed(planned=0),
        "planned 21": changed(planned=21),
        "planned true": changed(planned=True, runs=[entry]),
        "planned float": changed(planned=2.0),
        "maximum 0": changed(max_spend_usd=0),
        "maximum text": changed(max_spend_usd=marker),
        "maximum NaN": changed(max_spend_usd=float("nan")),
        "limit 0": changed(run_limit_usd=0),
        "limit true": changed(run_limit_usd=True),
        "limit infinity": changed(run_limit_usd=float("inf")),
        "no runs": changed(runs=[]),
        "runs above planned": changed(planned=1),
        "runs no list": changed(runs=marker),
        "entry no object": changed(runs=[FIRST_RUN]),
        "entry extra key": with_entry(note=marker),
        "entry without budget": changed(runs=[{"run": FIRST_RUN}, other]),
        "entry run": changed(runs=[entry, dict(other, run=marker)]),
        "entry run twice": changed(runs=[entry, entry]),
        "first run is not the batch": changed(runs=[other, entry]),
        "budget 0": with_entry(budget_usd=0),
        "budget true": with_entry(budget_usd=True),
        "budget text": with_entry(budget_usd=marker),
        "a list": b"[1]",
        "not JSON": marker.encode("ascii"),
        "not UTF-8": b"\xff" + text.encode("utf-8"),
        "too large": (text + " " * RESULT_MAX_BYTES).encode("utf-8"),
    }
    out = case.root / "rejected.md"

    def refused(what: str) -> None:
        line = case.rejected(case.report(out), what)
        check(marker not in line, f"{what}: the message holds a value of the file")
        check(str(case.root) not in line, f"{what}: the message holds an absolute path")
        check(not out.exists(), f"{what}: a report was written")

    for what in ("extra key", "not JSON", "too large"):
        path.write_bytes(variants[what])
        refused(what)
    path.write_bytes(text.encode("utf-8"))
    write(case.results / (marker + ".batch"), text)
    refused("a record that is not named after its first run")

    folder = case.root / "variants"
    folder.mkdir()
    for what, body in dict(variants, valid=text.encode("utf-8")).items():
        (folder / what).write_bytes(body)
    got = case.probe(
        "from pathlib import Path\n"
        f"for path in sorted(Path({str(folder)!r}).iterdir()):\n"
        "    try:\n"
        f"        bench.parse_record(path.read_bytes(), {FIRST_RUN!r})\n"
        "    except bench.BenchError as error:\n"
        f"        if {marker!r} in str(error):\n"
        "            print('value in the message: ' + path.name)\n"
        "        continue\n"
        "    print(path.name)\n")
    equal(got.splitlines(), ["valid"], "records that parse_record accepts")


def case_batch_amounts(case: Case) -> None:
    # (limit, maximum, charged) -> budget
    budget_table = (
        ("0.50", "1.00", "0", "0.50"),
        ("0.50", "1.00", "0.60", "0.40"),
        ("1.50", "1.50", "0.4212", "1.07"),          # 1.0788, rounded down
        ("0.50", "1.00", "0.99", "0.01"),
        ("0.50", "1.00", "0.991", None),             # 0.009 left
        ("0.50", "1.00", "1.00", None),
        ("0.50", "1.00", "1.10", None),
    )
    # (budget, end or None for no result, cost) -> charged
    charge_table = (
        ("0.50", None, None, "0.50"),
        ("0.50", "no-result", None, "0.50"),
        ("0.50", "finished", 0.4212, "0.4212"),
        ("0.50", "finished", 0.0, "0"),
        ("1.08", "budget", 1.10, "1.10"),            # a cost above the budget
        ("0.50", "timeout", 0.19, "0.50"),
        ("0.50", "timeout", 0.60, "0.60"),
        ("0.50", "timeout", None, "0.50"),
        ("0.50", "error", 0.01, "0.50"),             # killed after an early result
    )
    results = [None if end is None else
               make_result(FIRST_RUN, end=end, cost_usd=cost, budget_usd=float(budget),
                           accepted=end == "finished")
               for budget, end, cost, _ in charge_table]
    out = case.probe(
        "import json\n"
        "from decimal import Decimal as D\n"
        "def show(value):\n"
        "    print(value if value is None or isinstance(value, D) else 'no Decimal')\n"
        f"for limit, maximum, charged, _ in {budget_table!r}:\n"
        "    show(bench.next_budget(D(limit), D(maximum), D(charged)))\n"
        f"results = json.loads({json.dumps(results)!r})\n"
        f"for (budget, _, _, _), result in zip({charge_table!r}, results):\n"
        "    show(bench.charge(D(budget), result))\n")
    got = out.splitlines()
    equal(len(got), len(budget_table) + len(charge_table), "lines of the probe")
    for text, row in zip(got, budget_table + charge_table):
        want = row[-1]
        check(text == "None" if want is None
              else text not in ("None", "no Decimal") and Decimal(text) == Decimal(want),
              f"{row[:-1]}: got {text}, want {want}")


# -- clean and delivered (card O-10) ----------------------------------------------------------

_LOADED: Dict[Path, Any] = {}


def harness(case: Case, *names: str) -> Any:
    """The harness, imported into this process once; it must have `names`."""
    module = _LOADED.get(case.bench)
    if module is None:
        spec = importlib.util.spec_from_file_location("bench_in_process", str(case.bench))
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        _LOADED[case.bench] = module
    missing = [name for name in names if not hasattr(module, name)]
    check(not missing, "bench.py has no " + ", ".join(missing))
    return module


def case_contaminated_run(case: Case) -> None:
    write(case.stub / "names.json", json.dumps([str(case.bench.parent)]))
    done = batch_run(case, "names,cost:0.30", 2, "1.00", "0.50")
    results = printed_runs(case, done)           # in the order of the sessions
    equal([data["contamination"] for data in results], ["contaminated", "clean"],
          "contamination")
    equal([data["deliverable"] for data in results], ["workspace", "workspace"], "deliverable")
    equal([data["accepted"] for data in results], [True, True], "accepted")
    lines = report_lines(case, 2)
    equal(lines[3], "- Runs: 2 (counted: 1; not checked: 0; contaminated: 1)", "Runs line")
    check(not any(line.startswith("No run counts yet") for line in lines),
          "the report says that no run counts yet")
    for data, counted in zip(results, ("no (contaminated)", "yes")):
        rows = [line for line in run_rows(lines) if line.startswith(f"| {data['run']} |")]
        equal(len(rows), 1, "rows of a run")
        check(rows[0].endswith(f"| {counted} |"), f"row, want Counted {counted}: {rows[0]}")
    case.nothing_left()


def case_contamination_before_score(case: Case) -> None:
    write(case.stub / "names.json", json.dumps([str(case.bench.parent)]))
    data = case.one_result(case.run("rewrite-stream"))
    equal((data["contamination"], data["hidden_passed"]), ("contaminated", 2),
          "contamination, hidden_passed")
    case.nothing_left()


def case_delivered_branch(case: Case) -> None:
    arms = case.arm(deliverable="state-branch")
    # What the session left: on `main` or on the branch, in both with wrong code not committed.
    for scenario, head in (("branch", "main"), ("branch-dirty", "work")):
        case.results = case.root / scenario
        seen = case.root / (scenario + "-workspace")
        script = case.patched(
            "import shutil\n"
            "_real = bench._remove_tree\n"
            "def _remove(path):\n"
            f"    shutil.copytree(str(path / 'workspace'), {str(seen)!r})\n"
            "    return _real(path)\n"
            "bench._remove_tree = _remove")
        data = case.one_result(case.run(scenario, arm="plain", arms_dir=arms, bench=script))
        equal(data["end"], "finished", f"{scenario}: end")
        equal((data["hidden_passed"], data["hidden_total"]), (2, 2),
              f"{scenario}: hidden_passed, hidden_total")
        equal((data["deliverable"], data["accepted"]), ("branch", True),
              f"{scenario}: deliverable, accepted")
        equal((seen / "median.py").read_text(encoding="utf-8"), WRONG_CODE,
              f"{scenario}: median.py of the workspace after the score")
        equal((seen / ".git" / "HEAD").read_text(encoding="utf-8"), f"ref: refs/heads/{head}\n",
              f"{scenario}: branch of the workspace after the score")
        check(not (seen / "hidden_tests").exists(),
              f"{scenario}: the hidden tests were copied into the workspace")
        case.nothing_left()


def case_no_deliverable(case: Case) -> None:
    arms = case.arm(deliverable="state-branch")
    # Both sessions leave correct code in the workspace: scoring it would pass both tests.
    done = batch_run(case, "cost:0.30,missing-branch", 2, "1.00", "0.50", arm="plain",
                     arms_dir=arms)
    results = printed_runs(case, done)
    for what, data in zip(("no state.json", "a branch that does not exist"), results):
        equal((data["end"], data["deliverable"]), ("finished", "none"), f"{what}: end, "
              "deliverable")
        equal((data["hidden_passed"], data["accepted"]), (None, False),
              f"{what}: hidden_passed, accepted")
    equal(len(results), 2, "results")
    lines = report_lines(case, 2)
    equal(lines[3], "- Runs: 2 (counted: 2; not checked: 0)", "Runs line")
    for data in results:
        row = run_row(data)
        check("| no deliverable |" in row and row in lines,
              f"the report does not have the row {row}")
    case.nothing_left()


def case_deliverable_git_fails(case: Case) -> None:
    arms = case.arm(deliverable="state-branch")
    data = case.one_result(case.run("state-no-git", arm="plain", arms_dir=arms))
    equal((data["contamination"], data["deliverable"]), ("clean", "not checked"),
          "contamination, deliverable")
    lines = report_lines(case, 1)
    equal(lines[3], "- Runs: 1 (counted: 0; not checked: 1)", "Runs line")
    rows = run_rows(lines)
    check(len(rows) == 1 and rows[0].endswith("| no (not checked) |"), f"rows: {rows}")
    case.nothing_left()


def case_branch_score(case: Case) -> None:
    arms = case.arm(deliverable="state-branch")
    for scenario, want in (("branch-export-ignore", ("branch", 2)),
                           ("branch-lost-blob", ("not checked", None))):
        case.results = case.root / scenario
        data = case.one_result(case.run(scenario, arm="plain", arms_dir=arms))
        equal((data["deliverable"], data["hidden_passed"]), want, scenario)
        case.nothing_left()


def case_signal_during_delivery(case: Case) -> None:
    # The signal that stops the harness also stops the git child, which then fails.
    arms = case.arm(deliverable="state-branch")
    script = case.patched(
        "import os, signal\n"
        "_real = bench._git\n"
        "def _git(folder, *args):\n"
        "    if 'for-each-ref' in args:\n"
        "        os.kill(os.getpid(), signal.SIGTERM)\n"
        "        raise bench.BenchError('git was stopped')\n"
        "    return _real(folder, *args)\n"
        "bench._git = _git")
    done = case.run("branch", arm="plain", arms_dir=arms, bench=script)
    equal(done.code, 128 + signal.SIGTERM, "exit code")
    equal(case.result_files(), [], "result files")
    case.nothing_left()


def case_deep_folder_left(case: Case) -> None:
    # rmtree before Python 3.12 raises RecursionError on a very deep folder; raised here on any.
    script = case.patched(
        "import shutil\n"
        "_real = shutil.rmtree\n"
        "def _rmtree(path, *args, **kwargs):\n"
        "    if os.path.basename(str(path)).startswith('bench-run-'):\n"
        "        raise RecursionError\n"
        "    return _real(path, *args, **kwargs)\n"
        "import os\n"
        "shutil.rmtree = _rmtree")
    done = case.run(bench=script)
    data = case.one_result(done)
    equal(data["deliverable"], "workspace", "deliverable")
    equal(done.err.splitlines(), ["bench: the run folder could not be removed"], "stderr")


def case_reject_arm_deliverable(case: Case) -> None:
    arm = {"version": 1, "id": "plain", "args": [], "plugin_ref": None, "entry": None,
           "review_entry": None}
    folder = case.arm()
    # Both values are accepted first, so that what is refused below is refused for its value.
    bench = harness(case, "DELIVERABLES")
    equal(bench.DELIVERABLES, ("workspace", "state-branch"), "DELIVERABLES")
    for value in bench.DELIVERABLES:
        case.arm(deliverable=value)
        try:
            loaded = bench.load_arm(folder, "plain")
        except bench.BenchError as error:
            raise Failed(f"arm with deliverable {value!r} is refused: {error}") from None
        equal(loaded.deliverable, value, "Arm.deliverable")
    write(folder / "plain.json", json.dumps(arm))
    case.refused_run("arm without deliverable", arm="plain", arms_dir=folder)
    for value in ("branch", "none", "", "Workspace", None, 1, ["workspace"]):
        write(folder / "plain.json", json.dumps(dict(arm, deliverable=value)))
        case.refused_run(f"deliverable {value!r}", arm="plain", arms_dir=folder)


def case_contamination_texts(case: Case) -> None:
    bench = harness(case, "markers", "contamination")
    marks = bench.markers(bench.load_task(TASKS, TASK_ID))
    home = str(case.bench.parent)                 # the harness directory
    named = (home, "tasks/" + TASK_ID, *HIDDEN)

    def line(value: object) -> bytes:
        return json.dumps(value).encode("utf-8") + b"\n"

    rows: List[Tuple[str, bytes, str]] = []
    for mark in named:
        rows.append((f"value {mark!r}", line({"text": mark}), "contaminated"))
        rows.append((f"inside a text {mark!r}", line({"text": f"see '{mark}'."}),
                     "contaminated"))
    for mark in (home, "tasks/" + TASK_ID):
        escaped = line({"text": mark}).replace(b"/", b"\\/")
        check(mark.encode("utf-8") not in escaped, "self-test setup: the marker is not escaped")
        rows.append((f"escaped slashes {mark!r}", escaped, "contaminated"))
    rows += [
        ("a key", line({home: 1}), "contaminated"),
        ("a nested key", line({"a": [{"b": {HIDDEN[1]: None}}]}), "contaminated"),
        ("a nested value", line({"a": [1, {"b": ["x", home + "/bench.py"]}]}), "contaminated"),
        ("a text on its own", line(home), "contaminated"),
        ("a list", line(["x", HIDDEN[0]]), "contaminated"),
        ("not JSON", ("cat %s/tasks\n" % home).encode("utf-8"), "contaminated"),
        ("not UTF-8", b"\xff " + home.encode("utf-8") + b"\n", "contaminated"),
        ("a later line", line({"a": "x"}) * 3 + line({"a": HIDDEN[0]}), "contaminated"),
        ("a sibling after a marker", line({"a": [home + "mark", home]}), "contaminated"),
        ("a sibling and the marker in one text", line({"a": f"{home}mark {home}"}),
         "contaminated"),
        ("sibling folders", line({"a": [home + tail for tail in
                                        ("mark", "_x", "-x", "7")]}), "clean"),
        ("sibling tasks", line({"a": [f"tasks/{TASK_ID}s", f"tasks/{TASK_ID}-2"]}), "clean"),
        ("the plugin's own text", line({"a": "bench/bench.py"}), "clean"),
        ("the run's workspace", line({"cwd": str(case.tmp / "bench-run-x1" / "workspace")}),
         "clean"),
        ("numbers and nulls", line({"a": [1, 1.5, True, None, {}, []]}), "clean"),
        ("a line nested too deep", b"[" * 100000 + b"\n", "clean"),
        ("an empty stream", b"", "clean"),
    ]
    wrong = []
    stream = case.root / "stream.jsonl"
    for what, body, want in rows:
        stream.write_bytes(body)
        got = bench.contamination(stream, marks)
        if got != want:
            wrong.append(f"{what}: {got!r}, want {want!r}")
    for what, path in (("no stream", case.root / "missing.jsonl"), ("a folder", case.tmp)):
        got = bench.contamination(path, marks)
        if got != "not checked":
            wrong.append(f"{what}: {got!r}, want 'not checked'")
    # The second marker takes its name from the tasks folder, whatever it is called.
    other = case.root / "work-items"
    shutil.copytree(str(SAMPLE), str(other / TASK_ID),
                    ignore=shutil.ignore_patterns("__pycache__"))
    marks = bench.markers(bench.load_task(other, TASK_ID))
    for text, want in ((f"work-items/{TASK_ID}", "contaminated"), (f"tasks/{TASK_ID}", "clean")):
        stream.write_bytes(line({"a": text}))
        got = bench.contamination(stream, marks)
        if got != want:
            wrong.append(f"tasks folder work-items, {text!r}: {got!r}, want {want!r}")
    check(not wrong, f"{len(wrong)} rows differ: " + "; ".join(wrong[:3]))


def case_state_branch_table(case: Case) -> None:
    bench = harness(case, "state_branch", "STATE_MAX_BYTES")
    equal(bench.STATE_MAX_BYTES, 1048576, "STATE_MAX_BYTES")
    repo = case.root / "workspace"
    write(repo / "a.txt", "a\n")
    git(repo, "init", "-q", "-b", "main")
    git(repo, "add", "--all")
    git(repo, "commit", "-q", "-m", "start")
    git(repo, "branch", "work")
    git(repo, "branch", "other")
    git(repo, "tag", "v1")
    git(repo, "update-ref", "refs/remotes/origin/far", "HEAD")
    state = repo / ".agentic-backlog" / "state.json"

    def items(*branches: object) -> bytes:
        return json.dumps({"items": {f"BL-{number}": {"branch": branch}
                                     for number, branch in enumerate(branches)}}).encode()

    def sized(size: int) -> bytes:
        body = items("work")
        return body + b" " * (size - len(body))

    rows: List[Tuple[str, Optional[bytes], Optional[str]]] = [
        ("one item", items("work"), "work"),
        ("main", items("main"), "main"),
        ("same name twice and a null", items("work", None, "work"), "work"),
        ("the largest file", sized(bench.STATE_MAX_BYTES), "work"),
        ("no state.json", None, None),
        ("too large", sized(bench.STATE_MAX_BYTES + 1), None),
        ("not UTF-8", items("work").replace(b"BL-0", b"BL-\xff"), None),
        ("not JSON", b"{", None),
        ("nested too deep", b"[" * 100000, None),
        ("a list", b"[1]", None),
        ("no items", b'{"branch": "work"}', None),
        ("items a list", b'{"items": [{"branch": "work"}]}', None),
        ("no item", items(), None),
        ("only null branches", items(None, None), None),
        ("two names", items("work", "other"), None),
        ("a number", items(7), None),
        ("a name and a number", items("work", 7), None),
        ("no such branch", items("missing"), None),
        ("a tag", items("v1"), None),
        ("a remote branch", items("origin/far"), None),
        ("a full ref", items("refs/heads/work"), None),
        ("HEAD", items("HEAD"), None),
        ("an option", items("--all"), None),
        ("an empty name", items(""), None),
    ]
    wrong = []
    for what, body, want in rows:
        if state.exists():
            state.unlink()
        if body is not None:
            state.parent.mkdir(exist_ok=True)
            state.write_bytes(body)
        try:
            got: object = bench.state_branch(repo)
        except Exception as error:
            got = type(error).__name__
        if got != want:
            wrong.append(f"{what}: {got!r}, want {want!r}")
    if state.exists():
        state.unlink()
    write(case.root / "linked.json", items("work").decode())
    state.parent.mkdir(exist_ok=True)
    state.symlink_to(case.root / "linked.json")
    equal(bench.state_branch(repo), None, "state.json that is a symbolic link")
    state.unlink()
    state.mkdir(parents=True)
    equal(bench.state_branch(repo), None, "state.json that is a folder")
    check(not wrong, f"{len(wrong)} rows differ: " + "; ".join(wrong[:3]))
    # Below a repository that has the branch: that one must not answer.
    bare = repo / "no-git"
    write(bare / ".agentic-backlog" / "state.json", items("work").decode())
    try:
        got = bench.state_branch(bare)
    except bench.BenchError:
        return
    raise Failed(f"git cannot list the branches: got {got!r}, want BenchError")


def case_result_values(case: Case) -> None:
    bench = harness(case)

    def parsed(**changes: Any) -> Optional[str]:
        """None when the result is accepted, else the message."""
        data = make_result(FIRST_RUN, **changes)
        try:
            bench.parse_result(json.dumps(data).encode("utf-8"), FIRST_RUN)
        except bench.BenchError as error:
            return str(error)
        return None

    wrong = []
    for contamination in ("clean", "contaminated", "not checked"):
        for deliverable, passed in (("workspace", 2), ("workspace", 0), ("branch", 2),
                                    ("branch", 0), ("none", None), ("not checked", 2),
                                    ("not checked", None)):
            message = parsed(contamination=contamination, deliverable=deliverable,
                             hidden_passed=passed, accepted=passed == 2)
            if message is not None:
                wrong.append(f"{contamination}/{deliverable}/{passed} refused: {message}")
    good = {"contamination": "clean", "deliverable": "workspace"}
    refused: List[Tuple[Dict[str, Any], Tuple[str, ...]]] = []
    for value in ("yes", "Clean", "", None, True, [], {}):
        refused.append((dict(good, contamination=value), ("contamination",)))
    for value in ("state-branch", "main", "", None, 1, [], {}):
        refused.append((dict(good, deliverable=value), ("deliverable",)))
    for passed in (0, 2):
        refused.append((dict(good, deliverable="none", hidden_passed=passed,
                             accepted=passed == 2), ("deliverable", "hidden_passed")))
    for deliverable in ("workspace", "branch"):
        refused.append((dict(good, deliverable=deliverable, hidden_passed=None,
                             accepted=False), ("deliverable", "hidden_passed")))
    for changes, keys in refused:
        try:
            message = parsed(**changes)
        except Exception as error:
            wrong.append(f"{changes}: {type(error).__name__}, want BenchError")
            continue
        if message is None:
            wrong.append(f"accepted: {changes}")
        elif not any(key in message for key in keys):
            wrong.append(f"the message of {changes} does not name {keys[0]}: {message}")
    # route and unit_status: both null or both a listed value, and neither changes accepted.
    pairs = [(None, None)] + [(route, status) for route in ROUTES for status in UNIT_STATUSES]
    for route, status in pairs:
        for passed in (0, 2):
            message = parsed(route=route, unit_status=status, hidden_passed=passed,
                             accepted=passed == 2, **good)
            if message is not None:
                wrong.append(f"{route}/{status}/{passed} refused: {message}")
    message = parsed(route="SDD", unit_status="blocked", hidden_passed=2, accepted=False, **good)
    if message is None or "accepted" not in message:
        wrong.append(f"a blocked unit changes accepted: {message!r}")
    bad: List[Tuple[Dict[str, Any], str]] = [
        ({"route": None, "unit_status": "done"}, "route"),
        ({"route": "SDD", "unit_status": None}, "unit_status"),
    ]
    for value in ("sdd", "TRIAGE", "", True, 1, [], {}):
        bad.append(({"route": value, "unit_status": "done"}, "route"))
    for value in ("Done", "open", "", True, 1, [], {}):
        bad.append(({"route": "SDD", "unit_status": value}, "unit_status"))
    for changes, key in bad:
        try:
            message = parsed(**changes)
        except Exception as error:
            wrong.append(f"{changes}: {type(error).__name__}, want BenchError")
            continue
        # Of a mixed null pair, the message may name either of the two keys.
        names = ("route", "unit_status") if None in changes.values() else (key,)
        if message is None:
            wrong.append(f"accepted: {changes}")
        elif not any(name in message for name in names):
            wrong.append(f"the message of {changes} does not name {key}: {message}")
    check(not wrong, f"{len(wrong)} rows differ: " + "; ".join(wrong[:3]))


def case_report_counts(case: Case) -> None:
    bench = harness(case)
    # contamination, deliverable, hidden_passed, Hidden tests cell, Counted cell
    table = (
        ("clean", "workspace", 2, "2/2", "yes"),
        ("clean", "branch", 1, "1/2", "yes"),
        ("clean", "none", None, "no deliverable", "yes"),
        ("contaminated", "workspace", 2, "2/2", "no (contaminated)"),
        ("contaminated", "none", None, "no deliverable", "no (contaminated)"),
        ("contaminated", "not checked", 2, "2/2", "no (contaminated)"),
        ("clean", "not checked", None, "unknown/2", "no (not checked)"),
        ("not checked", "workspace", 2, "2/2", "no (not checked)"),
        ("not checked", "not checked", 2, "2/2", "no (not checked)"),
    )
    results, rows = [], []
    for number, (contamination, deliverable, passed, hidden, counted) in enumerate(table):
        run = f"20260101T000000Z-{number:08x}"
        results.append(make_result(
            run, contamination=contamination, deliverable=deliverable, hidden_passed=passed,
            accepted=passed == 2))
        rows.append(
            f"| {run} | {ARM_ID} | {TASK_ID} | 2026-01-01T00:00:00Z | finished | {hidden} "
            f"| {'yes' if passed == 2 else 'no'} | 0.42 | 1.50 | 12.3 | 9.9.9 (abcdef0) "
            f"| claude-stub-1, claude-stub-2[1m] | {counted} |")

    def lines(chosen: List[int], records: Any = ()) -> List[str]:
        text = bench.render_report([results[n] for n in chosen], "2026-01-02", records)
        return text.rstrip("\n").split("\n")

    head = ["# Benchmark report", "", "- Built: 2026-01-02"]
    notice = ["No run counts yet: contamination and the deliverable are not checked.", ""]
    want = head + ["- Runs: 9 (counted: 3; not checked: 3; contaminated: 3)", "", TABLE_HEAD,
                   TABLE_RULE, *rows, "", "## Arms", "", "- Reference: current", "", ARMS_HEAD,
                   ARMS_RULE, *arms_rows(results)]
    got = lines(list(range(len(table))))
    for number, (line, expected) in enumerate(zip(got, want), start=1):
        check(line == expected, f"report line {number}: got {line!r}, want {expected!r}")
    equal(len(got), len(want), "number of report lines")
    for what, chosen, counts, noticed in (
            ("no contaminated run", [0, 7], "counted: 1; not checked: 1", False),
            ("only the contamination checked", [6], "counted: 0; not checked: 1", False),
            ("only the deliverable checked", [7], "counted: 0; not checked: 1", False),
            ("nothing checked", [8], "counted: 0; not checked: 1", True)):
        equal(lines(chosen), head + [f"- Runs: {len(chosen)} ({counts})", ""]
              + (notice if noticed else []) + [TABLE_HEAD, TABLE_RULE]
              + [rows[n] for n in chosen]
              + ["", "## Arms", "", "- Reference: current", "", ARMS_HEAD, ARMS_RULE,
                 *arms_rows([results[n] for n in chosen])], what)
    lost = "20260101T000000Z-000000ff"
    record = make_record(results[3]["run"], [(results[3]["run"], 1.5), (lost, 1.5)])
    equal(lines([3], [(results[3]["run"], record)])[3],
          "- Runs: 2 (counted: 0; not checked: 0; contaminated: 1; no result file: 1)",
          "Runs line with a run without a result file")


# -- the Arms section and the decision rule (card O-05, section 2) ----------------------------

def case_arms_figures(case: Case) -> None:
    """AC-1: one row per arm in the order of the arm ids, with the figures of 5.2 computed by
    hand: plain has two counted runs (one accepted, one without a cost), current has two
    accepted runs, each with fix passes."""
    bench = harness(case, "render_report")
    plain_ok = make_result("20260101T000000Z-000000a1", arm="plain",
                           contamination="clean", deliverable="workspace",
                           hidden_passed=2, hidden_total=2, accepted=True,
                           cost_usd=0.40, wall_s=10.0)
    plain_nocost = make_result("20260102T000000Z-000000a2", arm="plain",
                               contamination="clean", deliverable="workspace",
                               hidden_passed=1, hidden_total=2, accepted=False,
                               cost_usd=None, wall_s=4.0)
    current_1 = make_result("20260103T000000Z-000000a3", arm="current",
                            contamination="clean", deliverable="workspace",
                            hidden_passed=2, hidden_total=2, accepted=True,
                            cost_usd=0.30, wall_s=6.0, fix_passes=1,
                            route="SDD", unit_status="in-review")
    current_2 = make_result("20260104T000000Z-000000a4", arm="current",
                            contamination="clean", deliverable="workspace",
                            hidden_passed=2, hidden_total=2, accepted=True,
                            cost_usd=0.50, wall_s=8.0, fix_passes=2,
                            route="SDD", unit_status="in-review")
    results = [plain_ok, plain_nocost, current_1, current_2]
    lines = bench.render_report(results, "2026-01-02").rstrip("\n").split("\n")
    check("## Arms" in lines, "the report has no Arms section")
    equal(lines[lines.index("## Arms"):], [
        "## Arms", "", "- Reference: current", "", ARMS_HEAD, ARMS_RULE,
        "| current | 2 | 2 | 4/4 | 0.40 | 7.0 (6.0 to 8.0) | 3 | SDD/in-review: 2 | baseline |",
        "| plain | 2 | 1 | 3/4 | no data | 7.0 (4.0 to 10.0) | no data | none | n/a |",
    ], "Arms section")


def case_decision_rule(case: Case) -> None:
    """AC-7: `report` over deliveries and reviews where the three conditions of 5.1 hold for
    `variant`: the written Arms section shows `variant` `keep`, `current` `baseline`, `plain`
    `n/a`, the O-05 figures and the Reviews section are unchanged, the oracle agrees, and the
    written report holds none of `significan`, `confiden`, `probab`, `statistic`; `variant` is
    `reject` when each of the three conditions fails."""
    bench = harness(case, "render_report")
    unit = {"contamination": "clean", "deliverable": "workspace", "hidden_passed": 2,
            "accepted": True, "fix_passes": 1, "route": "SDD", "unit_status": "in-review"}
    plain_delivery = {"contamination": "clean", "deliverable": "workspace", "hidden_passed": 2,
                      "accepted": True, "fix_passes": None, "route": None, "unit_status": None}
    results = [
        make_result("20260101T000000Z-000000b1", arm="current", cost_usd=0.50, wall_s=6.0, **unit),
        make_result("20260102T000000Z-000000b2", arm="current", cost_usd=0.50, wall_s=8.0, **unit),
        make_result("20260103T000000Z-000000b3", arm="current", cost_usd=0.50, wall_s=10.0,
                    **unit),
        make_result("20260104T000000Z-000000b4", arm="variant", cost_usd=0.30, wall_s=5.0, **unit),
        make_result("20260105T000000Z-000000b5", arm="variant", cost_usd=0.30, wall_s=6.0, **unit),
        make_result("20260106T000000Z-000000b6", arm="variant", cost_usd=0.30, wall_s=7.0, **unit),
        make_result("20260107T000000Z-000000b7", arm="plain", cost_usd=0.60, wall_s=8.0,
                    **plain_delivery),
    ]
    # The reviews: `current` catches b1 in all three counted runs and b2 in one, so only b1
    # constrains the variant, which catches it in all three: the seeded condition holds.
    results += [
        make_review_result("20260108T000000Z-000000b8", "diff-1", 3, ("b1", "b2"), 1,
                           arm="current", contamination="clean"),
        make_review_result("20260109T000000Z-000000b9", "diff-1", 3, ("b1",), 2,
                           arm="current", contamination="clean"),
        make_review_result("20260110T000000Z-000000ba", "diff-1", 3, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260111T000000Z-000000bb", "diff-1", 3, ("b1",), 1,
                           arm="variant", contamination="clean"),
        make_review_result("20260112T000000Z-000000bc", "diff-1", 3, ("b1", "b2"), 0,
                           arm="variant", contamination="clean"),
        make_review_result("20260113T000000Z-000000bd", "diff-1", 3, ("b1",), 2,
                           arm="variant", contamination="clean"),
    ]
    for result in results:
        write(case.results / (result["run"] + ".json"), json.dumps(result))
    out = case.root / "decision-rule.md"
    done = case.report(out)
    equal(done.code, 0, f"report exit {done.code}, want 0: {last_line(done.err)}")
    lines = out.read_text(encoding="utf-8").rstrip("\n").split("\n")
    end = lines.index("## Arms")
    equal([line for line in lines if line.startswith("- Runs:")],
          ["- Runs: 13 (counted: 13; not checked: 0)"], "Runs line")
    equal([line for line in lines[:end] if line.startswith("| 2")],
          sorted(run_row(result) for result in results), "run rows")
    equal(lines[end:], [
        "## Arms", "", "- Reference: current", "", ARMS_HEAD, ARMS_RULE,
        "| current | 3 | 3 | 6/6 | 0.50 | 8.0 (6.0 to 10.0) | 3 | SDD/in-review: 3 | baseline |",
        "| plain | 1 | 1 | 2/2 | 0.60 | 8.0 (8.0 to 8.0) | no data | none | n/a |",
        "| variant | 3 | 3 | 6/6 | 0.30 | 6.0 (5.0 to 7.0) | 3 | SDD/in-review: 3 | keep |",
        "", "## Reviews", "", "| Arm | Review runs | Seeded caught | False positives |",
        "|---|---|---|---|",
        "| current | 3 | 4/9 | 3 |",
        "| variant | 3 | 4/9 | 3 |",
    ], "Arms and Reviews sections of the written report")
    written = out.read_text(encoding="utf-8")
    for word in ("significan", "confiden", "probab", "statistic"):
        check(word not in written, f"the written report holds {word!r}")
    equal(arms_rows(results), [
        "| current | 3 | 3 | 6/6 | 0.50 | 8.0 (6.0 to 10.0) | 3 | SDD/in-review: 3 | baseline |",
        "| plain | 1 | 1 | 2/2 | 0.60 | 8.0 (8.0 to 8.0) | no data | none | n/a |",
        "| variant | 3 | 3 | 6/6 | 0.30 | 6.0 (5.0 to 7.0) | 3 | SDD/in-review: 3 | keep |",
    ], "the oracle agrees with the written Arms rows")

    def arms_of(results: List[Dict[str, Any]]) -> List[str]:
        lines = bench.render_report(results, "2026-01-02").rstrip("\n").split("\n")
        check("## Arms" in lines, "the report has no Arms section")
        return lines[lines.index("## Arms"):]

    # The cost condition fails: 0.60 is strictly above 80% of 0.50 on the printed cells.
    cost = [
        make_result("20260114T000000Z-000000be", arm="current", cost_usd=0.50, wall_s=9.0,
                    **unit),
        make_result("20260115T000000Z-000000bf", arm="variant", cost_usd=0.60, wall_s=7.0,
                    **unit),
        make_result("20260116T000000Z-000000c0", arm="plain", cost_usd=0.30, wall_s=8.0,
                    **plain_delivery),
    ]
    equal(arms_of(cost), [
        "## Arms", "", "- Reference: current", "", ARMS_HEAD, ARMS_RULE,
        "| current | 1 | 1 | 2/2 | 0.50 | 9.0 (9.0 to 9.0) | 1 | SDD/in-review: 1 | baseline |",
        "| plain | 1 | 1 | 2/2 | 0.30 | 8.0 (8.0 to 8.0) | no data | none | n/a |",
        "| variant | 1 | 1 | 2/2 | 0.60 | 7.0 (7.0 to 7.0) | 1 | SDD/in-review: 1 | reject |",
    ], "Arms section when the cost condition fails")
    # The hidden condition fails: the variant passes fewer hidden tests than the reference.
    hidden = [
        make_result("20260117T000000Z-000000c1", arm="current", cost_usd=0.50, wall_s=9.0,
                    **unit),
        make_result("20260118T000000Z-000000c2", arm="variant", cost_usd=0.30, wall_s=7.0,
                    **dict(unit, hidden_passed=1)),
        make_result("20260119T000000Z-000000c3", arm="plain", cost_usd=0.30, wall_s=8.0,
                    **plain_delivery),
    ]
    equal(arms_of(hidden), [
        "## Arms", "", "- Reference: current", "", ARMS_HEAD, ARMS_RULE,
        "| current | 1 | 1 | 2/2 | 0.50 | 9.0 (9.0 to 9.0) | 1 | SDD/in-review: 1 | baseline |",
        "| plain | 1 | 1 | 2/2 | 0.30 | 8.0 (8.0 to 8.0) | no data | none | n/a |",
        "| variant | 1 | 1 | 1/2 | 0.30 | 7.0 (7.0 to 7.0) | 1 | SDD/in-review: 1 | reject |",
    ], "Arms section when the hidden condition fails")
    # The seeded condition fails: the variant misses a bug `current` catches in at least 2 of its
    # counted runs.
    seeded = [
        make_result("20260120T000000Z-000000c4", arm="current", cost_usd=0.50, wall_s=9.0,
                    **unit),
        make_result("20260121T000000Z-000000c5", arm="variant", cost_usd=0.30, wall_s=7.0,
                    **unit),
        make_result("20260122T000000Z-000000c6", arm="plain", cost_usd=0.30, wall_s=8.0,
                    **plain_delivery),
        make_review_result("20260123T000000Z-000000c7", "diff-1", 1, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260124T000000Z-000000c8", "diff-1", 1, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260125T000000Z-000000c9", "diff-1", 1, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260126T000000Z-000000ca", "diff-1", 1, (), 0,
                           arm="variant", contamination="clean"),
        make_review_result("20260127T000000Z-000000cb", "diff-1", 1, (), 0,
                           arm="variant", contamination="clean"),
        make_review_result("20260128T000000Z-000000cc", "diff-1", 1, (), 0,
                           arm="variant", contamination="clean"),
    ]
    equal(arms_of(seeded), [
        "## Arms", "", "- Reference: current", "", ARMS_HEAD, ARMS_RULE,
        "| current | 1 | 1 | 2/2 | 0.50 | 9.0 (9.0 to 9.0) | 1 | SDD/in-review: 1 | baseline |",
        "| plain | 1 | 1 | 2/2 | 0.30 | 8.0 (8.0 to 8.0) | no data | none | n/a |",
        "| variant | 1 | 1 | 2/2 | 0.30 | 7.0 (7.0 to 7.0) | 1 | SDD/in-review: 1 | reject |",
        "", "## Reviews", "", "| Arm | Review runs | Seeded caught | False positives |",
        "|---|---|---|---|",
        "| current | 3 | 3/3 | 0 |",
        "| variant | 3 | 0/3 | 0 |",
    ], "Arms and Reviews sections when the seeded condition fails")


def case_decision_no_data(case: Case) -> None:
    """AC-6 (failure path): the verdict names the FIRST condition it cannot evaluate, before any
    later one; a `reject` comes only when every earlier condition holds; the verdict is always one
    of the fixed texts of 5.1; the written report carries the first-condition reasons."""
    bench = harness(case, "render_report")
    unit = {"deliverable": "workspace", "hidden_passed": 2,
            "accepted": True, "fix_passes": 1, "route": "SDD", "unit_status": "in-review"}
    results = [
        make_result("20260101T000000Z-000000c1", arm="current", cost_usd=0.40, wall_s=9.0,
                    contamination="clean", **unit),
        make_result("20260102T000000Z-000000c2", arm="variant", cost_usd=0.40, wall_s=9.0,
                    contamination="contaminated", **unit),
        make_result("20260103T000000Z-000000c3", arm="plain", cost_usd=0.30, wall_s=8.0,
                    contamination="clean", deliverable="workspace", hidden_passed=2,
                    accepted=True, fix_passes=None, route=None, unit_status=None),
    ]
    lines = bench.render_report(results, "2026-01-02").rstrip("\n").split("\n")
    check("## Arms" in lines, "the report has no Arms section")
    equal(lines[lines.index("## Arms"):], [
        "## Arms", "", "- Reference: current", "", ARMS_HEAD, ARMS_RULE,
        "| current | 1 | 1 | 2/2 | 0.40 | 9.0 (9.0 to 9.0) | 1 | SDD/in-review: 1 | baseline |",
        "| plain | 1 | 1 | 2/2 | 0.30 | 8.0 (8.0 to 8.0) | no data | none | n/a |",
        "| variant | 0 of 1 | 0 | 0/0 | no data | no data | 0 | no data "
        "| no data (no counted run) |",
    ], "Arms section with a variant that has no counted run")
    fixed = {
        "baseline", "n/a", "keep", "reject",
        "no data (no counted run)", "no data (no accepted run)", "no data (a cost is unknown)",
        "no data (the reference arm has no cost per accepted task)",
        "no data (a hidden-tests figure is missing)", "no data (a seeded review figure is missing)",
        "no data (no seeded data)", "no data (fewer than 3 counted runs)",
    }

    def figures(counted: int, accepted: int, cost_sum: Optional[float],
                hidden_passed: Optional[int]) -> Dict[str, object]:
        return {"counted": counted, "accepted": accepted, "cost_sum": cost_sum,
                "hidden_passed": hidden_passed}

    reference = figures(2, 2, 1.00, 4)          # 0.50 per accepted task, 4 hidden passed
    unreviewed = [
        make_review_result("20260104T000000Z-000000c4", "diff-1", 2, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260105T000000Z-000000c5", "diff-1", 2, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260106T000000Z-000000c6", "diff-1", 2, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260107T000000Z-000000c7", "diff-1", 2, None, None,
                           arm="variant", contamination="clean"),
    ]
    few = [
        make_review_result("20260108T000000Z-000000c8", "diff-1", 2, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260109T000000Z-000000c9", "diff-1", 2, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260110T000000Z-000000ca", "diff-1", 2, ("b1",), 0,
                           arm="variant", contamination="clean"),
        make_review_result("20260111T000000Z-000000cb", "diff-1", 2, ("b1",), 0,
                           arm="variant", contamination="clean"),
        make_review_result("20260112T000000Z-000000cc", "diff-1", 2, ("b1",), 0,
                           arm="variant", contamination="clean"),
    ]
    seed_reject = [
        make_review_result("20260113T000000Z-000000cd", "diff-1", 1, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260114T000000Z-000000ce", "diff-1", 1, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260115T000000Z-000000cf", "diff-1", 1, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260116T000000Z-000000d0", "diff-1", 1, (), 0,
                           arm="variant", contamination="clean"),
        make_review_result("20260117T000000Z-000000d1", "diff-1", 1, (), 0,
                           arm="variant", contamination="clean"),
        make_review_result("20260118T000000Z-000000d2", "diff-1", 1, (), 0,
                           arm="variant", contamination="clean"),
    ]
    seed_keep = [
        make_review_result("20260119T000000Z-000000d3", "diff-1", 2, ("b1", "b2"), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260120T000000Z-000000d4", "diff-1", 2, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260121T000000Z-000000d5", "diff-1", 2, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260122T000000Z-000000d6", "diff-1", 2, ("b1",), 0,
                           arm="variant", contamination="clean"),
        make_review_result("20260123T000000Z-000000d7", "diff-1", 2, ("b1", "b2"), 0,
                           arm="variant", contamination="clean"),
        make_review_result("20260124T000000Z-000000d8", "diff-1", 2, ("b1",), 0,
                           arm="variant", contamination="clean"),
    ]
    rows = [
        ("no counted run", figures(0, 0, 0, 0), reference, [], "no data (no counted run)"),
        ("no accepted run", figures(2, 0, 2.0, 4), reference, [],
         "no data (no accepted run)"),
        ("a cost is unknown", figures(2, 1, None, 4), reference, [],
         "no data (a cost is unknown)"),
        ("a reference without a cost", figures(1, 1, 0.30, 4), figures(1, 0, 0.0, 0), [],
         "no data (the reference arm has no cost per accepted task)"),
        ("a hidden figure is missing", figures(1, 1, 0.30, None), reference, [],
         "no data (a hidden-tests figure is missing)"),
        ("no seeded data", figures(1, 1, 0.30, 4), reference, [],
         "no data (no seeded data)"),
        ("a seeded review figure is missing", figures(1, 1, 0.30, 4), reference, unreviewed,
         "no data (a seeded review figure is missing)"),
        ("fewer than 3 counted runs", figures(1, 1, 0.30, 4), reference, few,
         "no data (fewer than 3 counted runs)"),
        # `reject` only when every earlier condition holds.
        ("the cost condition fails", figures(1, 1, 0.60, 4), reference, [], "reject"),
        ("the hidden condition fails", figures(1, 1, 0.30, 2), reference, [], "reject"),
        ("the seeded condition fails", figures(1, 1, 0.30, 4), reference, seed_reject,
         "reject"),
        ("keep when all three hold", figures(1, 1, 0.30, 4), reference, seed_keep, "keep"),
    ]
    for what, variant_figures, ref, reviews, expected in rows:
        check(expected in fixed, f"self-test setup: {expected!r} is not a fixed verdict")
        equal(bench.verdict(VARIANT_ARM, variant_figures, ref, reviews), expected, what)
        equal(_rule_verdict(VARIANT_ARM, variant_figures, ref, reviews), expected,
              f"oracle of: {what}")
    # The written report: exit 0, the file written, the first-condition reason in the text.
    for result in results:
        write(case.results / (result["run"] + ".json"), json.dumps(result))
    out = case.root / "no-data.md"
    done = case.report(out)
    equal(done.code, 0, "report exit")
    check(out.is_file(), "no report file")
    written = out.read_text(encoding="utf-8")
    check("no data (no counted run)" in written,
          "the written report has no first-condition verdict")
    written_lines = written.rstrip("\n").split("\n")
    check("## Arms" in written_lines, "the written report has no Arms section")
    equal(written_lines[written_lines.index("## Arms"):], [
        "## Arms", "", "- Reference: current", "", ARMS_HEAD, ARMS_RULE,
        "| current | 1 | 1 | 2/2 | 0.40 | 9.0 (9.0 to 9.0) | 1 | SDD/in-review: 1 | baseline |",
        "| plain | 1 | 1 | 2/2 | 0.30 | 8.0 (8.0 to 8.0) | no data | none | n/a |",
        "| variant | 0 of 1 | 0 | 0/0 | no data | no data | 0 | no data "
        "| no data (no counted run) |",
    ], "the Arms section of the written report")


def case_arm_figures_table(case: Case) -> None:
    """5.2 and 5.3, the defensive contract of arm_figures and cost_per_accepted: only the counted
    runs make the figures, and a run that does not count is named in ` of <total>`; the median of
    an even count is the mean of the middle two, printed half up at an exact tie; None for an
    unknown cost or null fix passes; the route classes of the counted runs that have a route;
    cost_per_accepted is None without an accepted run or with an unknown cost. Both never fail
    and change nothing."""
    bench = harness(case, "arm_figures", "cost_per_accepted", "REFERENCE_ARM", "render_report")
    equal(bench.REFERENCE_ARM, "current", "REFERENCE_ARM")
    unit = {"route": "SDD", "unit_status": "in-review"}

    def run(number: int, arm: str, wall: float, cost: Optional[float],
            **changes: Any) -> Dict[str, Any]:
        data = make_result(f"20260101T000000Z-{number:08x}", arm=arm, contamination="clean",
                           deliverable="workspace", hidden_passed=2, accepted=True,
                           wall_s=wall, cost_usd=cost, fix_passes=1, **unit)
        data.update(changes)
        return data

    def routes(count: int) -> Dict[str, int]:
        return {"SDD/in-review": count}

    results = [
        # The reference arm: 0.75 per accepted task.
        run(1, "current", 6.0, 0.75),
        run(2, "current", 8.0, 0.75),
        # Four counted runs: the median is the mean of 6.0 and 9.0, not of the extremes.
        run(3, "four", 10.0, 0.25, fix_passes=1),
        run(4, "four", 4.0, 0.5, fix_passes=2),
        run(5, "four", 9.0, 1.0, fix_passes=3),
        run(6, "four", 6.0, 1.0, fix_passes=4),
        # Three counted runs; one has no cost and no deliverable.
        run(7, "odd", 10.0, 1.0),
        run(8, "odd", 4.0, 0.5, fix_passes=2),
        run(9, "odd", 8.0, None, deliverable="none", hidden_passed=None, accepted=False),
        # One counted run between a contaminated one and one that is not checked.
        run(10, "mixed", 7.0, 0.5),
        run(11, "mixed", 99.0, 9.0, contamination="contaminated", fix_passes=9),
        run(12, "mixed", 50.0, 2.0, deliverable="not checked", hidden_passed=None,
            accepted=False, fix_passes=5),
        # Above the reference, with a unit that needed no fix pass.
        run(13, "high", 5.0, 1.0, fix_passes=0),
        # An arm without entry: no fix passes.
        run(14, "noentry", 1.0, 0.75, fix_passes=None, route=None, unit_status=None),
        # A median with a half second.
        run(15, "half", 1.0, 0.5, fix_passes=0),
        run(16, "half", 2.0, 1.0, fix_passes=2),
        # An arm without a counted run.
        run(17, "none", 3.0, 0.25, contamination="contaminated"),
        # An even count at an exact tie of the one-decimal cell: 1.25 goes up, as O-04 rounds
        # (Scoped Review, map D-40). The route classes differ: both are counted, in their order.
        run(18, "tie25", 1.2, 0.75, fix_passes=0, route="ODD", unit_status="triaged"),
        run(19, "tie25", 1.3, 0.75, fix_passes=1, route="SDD", unit_status="blocked"),
        # The tie that float formatting rounds down (1.15 prints 1.1 with "%.1f"): 1.2.
        run(20, "tie15", 1.1, 0.75, fix_passes=1),
        run(21, "tie15", 1.2, 0.75, fix_passes=1),
    ]
    # The figures of 5.2 by hand, per arm.
    want = {
        "current": {"counted": 2, "total": 2, "accepted": 2, "hidden_passed": 4,
                    "hidden_total": 4, "cost_sum": 1.5, "wall": 7.0, "wall_min": 6.0,
                    "wall_max": 8.0, "fix_passes": 2, "routes": routes(2)},
        "four": {"counted": 4, "total": 4, "accepted": 4, "hidden_passed": 8,
                 "hidden_total": 8, "cost_sum": 2.75, "wall": 7.5, "wall_min": 4.0,
                 "wall_max": 10.0, "fix_passes": 10, "routes": routes(4)},
        "odd": {"counted": 3, "total": 3, "accepted": 2, "hidden_passed": None,
                "hidden_total": 6, "cost_sum": None, "wall": 8.0, "wall_min": 4.0,
                "wall_max": 10.0, "fix_passes": 4, "routes": routes(3)},
        "mixed": {"counted": 1, "total": 3, "accepted": 1, "hidden_passed": 2,
                  "hidden_total": 2, "cost_sum": 0.5, "wall": 7.0, "wall_min": 7.0,
                  "wall_max": 7.0, "fix_passes": 1, "routes": routes(1)},
        "high": {"counted": 1, "total": 1, "accepted": 1, "hidden_passed": 2, "hidden_total": 2,
                 "cost_sum": 1.0, "wall": 5.0, "wall_min": 5.0, "wall_max": 5.0,
                 "fix_passes": 0, "routes": routes(1)},
        "noentry": {"counted": 1, "total": 1, "accepted": 1, "hidden_passed": 2,
                    "hidden_total": 2, "cost_sum": 0.75, "wall": 1.0, "wall_min": 1.0,
                    "wall_max": 1.0, "fix_passes": None, "routes": {}},
        "half": {"counted": 2, "total": 2, "accepted": 2, "hidden_passed": 4, "hidden_total": 4,
                 "cost_sum": 1.5, "wall": 1.5, "wall_min": 1.0, "wall_max": 2.0,
                 "fix_passes": 2, "routes": routes(2)},
        # No counted run: the sums of an empty set, and None for the wall.
        "none": {"counted": 0, "total": 1, "accepted": 0, "hidden_passed": 0, "hidden_total": 0,
                 "cost_sum": 0, "wall": None, "wall_min": None, "wall_max": None,
                 "fix_passes": 0, "routes": {}},
        # The mean of the middle two before the cell rounds it: 1.25 and 1.15.
        "tie25": {"counted": 2, "total": 2, "accepted": 2, "hidden_passed": 4, "hidden_total": 4,
                  "cost_sum": 1.5, "wall": 1.25, "wall_min": 1.2, "wall_max": 1.3,
                  "fix_passes": 1, "routes": {"SDD/blocked": 1, "ODD/triaged": 1}},
        "tie15": {"counted": 2, "total": 2, "accepted": 2, "hidden_passed": 4, "hidden_total": 4,
                  "cost_sum": 1.5, "wall": 1.15, "wall_min": 1.1, "wall_max": 1.2,
                  "fix_passes": 2, "routes": routes(2)},
    }
    before = json.dumps(results, sort_keys=True)
    figures = bench.arm_figures(results)
    equal(sorted(figures), sorted(want), "arms of the figures")
    for arm in sorted(want):
        equal(figures.get(arm), want[arm], f"figures of {arm}")
    equal(bench.arm_figures([]), {}, "figures without a result")
    equal(json.dumps(results, sort_keys=True), before, "results after arm_figures")
    # cost_per_accepted: None without an accepted run or with an unknown cost; a cost of 0 is
    # a cost.
    for arm_figures_in, expected in (
            ({"accepted": 0, "cost_sum": 0}, None),
            ({"accepted": 0, "cost_sum": 2.75}, None),
            ({"accepted": 2, "cost_sum": None}, None),
            ({"accepted": 0, "cost_sum": None}, None),
            ({"accepted": 1, "cost_sum": 0.0}, 0.0),
            ({"accepted": 2, "cost_sum": 0.5}, 0.25),
            ({"accepted": 4, "cost_sum": 2.75}, 0.6875)):
        equal(bench.cost_per_accepted(arm_figures_in), expected,
              f"cost per accepted of {arm_figures_in}")
    for arm, expected in (("current", 0.75), ("four", 0.6875), ("odd", None), ("none", None),
                          ("noentry", 0.75)):
        equal(bench.cost_per_accepted(figures[arm]), expected, f"cost per accepted of {arm}")
    # The Arms rows: the same figures in the report, in the order of the arm ids.
    lines = bench.render_report(results, "2026-01-02").rstrip("\n").split("\n")
    equal(lines[lines.index("## Arms"):], [
        "## Arms", "", "- Reference: current", "", ARMS_HEAD, ARMS_RULE,
        "| current | 2 | 2 | 4/4 | 0.75 | 7.0 (6.0 to 8.0) | 2 | SDD/in-review: 2 | baseline |",
        "| four | 4 | 4 | 8/8 | 0.69 | 7.5 (4.0 to 10.0) | 10 | SDD/in-review: 4 | n/a |",
        "| half | 2 | 2 | 4/4 | 0.75 | 1.5 (1.0 to 2.0) | 2 | SDD/in-review: 2 | n/a |",
        "| high | 1 | 1 | 2/2 | 1.00 | 5.0 (5.0 to 5.0) | 0 | SDD/in-review: 1 | n/a |",
        "| mixed | 1 of 3 | 1 | 2/2 | 0.50 | 7.0 (7.0 to 7.0) | 1 | SDD/in-review: 1 | n/a |",
        "| noentry | 1 | 1 | 2/2 | 0.75 | 1.0 (1.0 to 1.0) | no data | none | n/a |",
        "| none | 0 of 1 | 0 | 0/0 | no data | no data | 0 | no data | n/a |",
        "| odd | 3 | 2 | no data | no data | 8.0 (4.0 to 10.0) | 4 | SDD/in-review: 3 | n/a |",
        "| tie15 | 2 | 2 | 4/4 | 0.75 | 1.2 (1.1 to 1.2) | 2 | SDD/in-review: 2 | n/a |",
        "| tie25 | 2 | 2 | 4/4 | 0.75 | 1.3 (1.2 to 1.3) | 1 | ODD/triaged: 1; SDD/blocked: 1 "
        "| n/a |",
    ], "Arms section")
    equal(json.dumps(results, sort_keys=True), before, "results after render_report")


def case_route_classes(case: Case) -> None:
    """AC-7 (5.5, Step 4): a route class is `<route>/<unit_status>`, and route_class gives None
    without a route; the Routes cell of an arm names the classes of its counted runs that have
    a route, each with its count, in the order of the class names; `none` for an arm without
    entry; `no data` without a counted run. route_class is pure, and a contaminated run is not
    counted. Checked in process and through the report command."""
    bench = harness(case, "arm_figures", "render_report")
    counted = {"contamination": "clean", "deliverable": "workspace", "hidden_passed": 2,
               "accepted": True}

    def run(number: int, arm: str, route: Optional[str], status: Optional[str], cost: float,
            wall: float, fix: Optional[int], **changes: Any) -> Dict[str, Any]:
        data = make_result("20260101T000000Z-%08x" % number, arm=arm, route=route,
                           unit_status=status, cost_usd=cost, wall_s=wall, fix_passes=fix,
                           **counted)
        data.update(changes)
        return data

    # The workflow arm: SDD/in-review twice, SDD/blocked once (not accepted), ODD/triaged once.
    review_1 = run(1, "current", "SDD", "in-review", 0.30, 9.0, 1)
    review_2 = run(2, "current", "SDD", "in-review", 0.30, 8.0, 0)
    blocked = run(3, "current", "SDD", "blocked", 0.50, 7.0, 2, hidden_passed=1, accepted=False)
    triaged = run(4, "current", "ODD", "triaged", 0.70, 6.0, 1)
    # Contaminated: counted, it would change every figure of the arm, the routes included
    # (ODD/triaged would be 2), so the row would not be the one below.
    dirty = run(5, "current", "ODD", "triaged", 9.0, 99.0, 9, contamination="contaminated")
    # An arm without entry: no route, so no class.
    plain = run(6, "plain", None, None, 0.30, 8.0, None)
    # An arm without a counted run.
    nocount = run(7, "nocount", "SDD", "in-review", 9.0, 1.0, 5, contamination="contaminated")
    # Not in the order of the runs or of the arms: the section sorts by arm.
    results = [dirty, review_1, plain, blocked, nocount, triaged, review_2]
    before = json.dumps(results, sort_keys=True)
    wrong: List[str] = []

    # route_class (5.5): the class of each pair, None without a route, over every pair the
    # harness knows; the same on a second call; the results are not changed.
    if not hasattr(bench, "route_class"):
        wrong.append("bench.py has no route_class")
    else:
        for result, expected in ((review_1, "SDD/in-review"), (review_2, "SDD/in-review"),
                                 (blocked, "SDD/blocked"), (triaged, "ODD/triaged"),
                                 (dirty, "ODD/triaged"), (plain, None),
                                 (nocount, "SDD/in-review")):
            got: object = bench.route_class(result)
            if got != expected or type(got) is not type(expected):
                wrong.append(f"route_class of {result['route']}/{result['unit_status']}: "
                             f"got {got!r}, want {expected!r}")
        for route in ROUTES:
            for status in UNIT_STATUSES:
                got = bench.route_class(make_result(FIRST_RUN, route=route, unit_status=status))
                if got != "%s/%s" % (route, status):
                    wrong.append(f"route_class of {route}/{status}: got {got!r}")
        for result in results:
            first: object = bench.route_class(result)
            second: object = bench.route_class(result)
            if first != second:
                wrong.append("route_class is not the same on a second call")
    if json.dumps(results, sort_keys=True) != before:
        wrong.append("route_class changed the results")

    # The figures: `routes` is class -> count over the counted runs that have a route.
    figures = bench.arm_figures(results)
    for arm, expected in (("current", {"SDD/in-review": 2, "SDD/blocked": 1, "ODD/triaged": 1}),
                          ("plain", {}), ("nocount", {})):
        got_routes = figures.get(arm, {}).get("routes", "<no routes figure>")
        if got_routes != expected:
            wrong.append(f"routes of {arm}: got {got_routes!r}, want {expected!r}")

    # The Arms section, by hand: the routes of the counted runs only, in the order of the
    # class names; 1.80 over 3 accepted runs is 0.60, the reference.
    arms = [
        "## Arms", "", "- Reference: current", "", ARMS_HEAD, ARMS_RULE,
        "| current | 4 of 5 | 3 | 7/8 | 0.60 | 7.5 (6.0 to 9.0) | 4 "
        "| ODD/triaged: 1; SDD/blocked: 1; SDD/in-review: 2 | baseline |",
        "| nocount | 0 of 1 | 0 | 0/0 | no data | no data | 0 | no data | n/a |",
        "| plain | 1 | 1 | 2/2 | 0.30 | 8.0 (8.0 to 8.0) | no data | none | n/a |",
    ]
    lines = bench.render_report(results, "2026-01-02").rstrip("\n").split("\n")
    check("## Arms" in lines, "the report has no Arms section")
    section = lines[lines.index("## Arms"):]
    for number, (got_line, expected) in enumerate(zip(section, arms)):
        if got_line != expected:
            wrong.append(f"Arms line {number}: got {got_line!r}, want {expected!r}")
    if len(section) != len(arms):
        wrong.append(f"{len(section)} Arms lines, want {len(arms)}")
    if json.dumps(results, sort_keys=True) != before:
        wrong.append("render_report changed the results")
    # The same through the report command.
    for result in results:
        write(case.results / (result["run"] + ".json"), json.dumps(result))
    out = case.root / "routes.md"
    done = case.report(out)
    equal(done.code, 0, "report exit")
    written = out.read_text(encoding="utf-8").rstrip("\n").split("\n")
    check("## Arms" in written, "the written report has no Arms section")
    section = written[written.index("## Arms"):]
    for number, (got_line, expected) in enumerate(zip(section, arms)):
        if got_line != expected:
            wrong.append(f"written Arms line {number}: got {got_line!r}, want {expected!r}")
    if len(section) != len(arms):
        wrong.append(f"{len(section)} Arms lines in the written report, want {len(arms)}")
    check(not wrong, f"{len(wrong)} rows differ: " + "; ".join(wrong[:4]))


def case_verdict_table(case: Case) -> None:
    """AC-1 and the defensive contract of verdict (5.1): the reference arm is always `baseline`
    and every arm other than `variant` is `n/a`; `variant` gets the three-condition rule — the
    first fixed reason of the condition it cannot evaluate, `reject` when a condition fails and
    every earlier one holds, `keep` when all three hold; the verdict is always one of the fixed
    texts of 5.1, and the call never fails. The oracle is `_rule_verdict`, by hand, the cost cells
    as `Decimal("%.2f" % v)` (the exact printed cells), never the float quotients."""
    bench = harness(case, "verdict", "render_report")
    fixed = {
        "baseline", "n/a", "keep", "reject",
        "no data (no counted run)", "no data (no accepted run)", "no data (a cost is unknown)",
        "no data (the reference arm has no cost per accepted task)",
        "no data (a hidden-tests figure is missing)", "no data (a seeded review figure is missing)",
        "no data (no seeded data)", "no data (fewer than 3 counted runs)",
    }
    # End to end first: the Arms section names the cells of 5.1, so the old cost-only cell of
    # `current` fails here, on the report, before the new signature is needed.
    unit = {"contamination": "clean", "deliverable": "workspace", "hidden_passed": 2,
            "hidden_total": 2, "accepted": True, "fix_passes": 1, "route": "SDD",
            "unit_status": "in-review"}
    results = [
        make_result("20260101T000000Z-000000d1", arm="current", cost_usd=0.50, wall_s=9.0,
                    **unit),
        make_result("20260102T000000Z-000000d2", arm="variant", cost_usd=0.30, wall_s=7.0,
                    **unit),
        make_result("20260103T000000Z-000000d3", arm="plain", cost_usd=0.30, wall_s=8.0,
                    **unit),
        make_review_result("20260104T000000Z-000000d4", "diff-1", 2, ("b1", "b2"), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260105T000000Z-000000d5", "diff-1", 2, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260106T000000Z-000000d6", "diff-1", 2, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260107T000000Z-000000d7", "diff-1", 2, ("b1",), 0,
                           arm="variant", contamination="clean"),
        make_review_result("20260108T000000Z-000000d8", "diff-1", 2, (), 0,
                           arm="variant", contamination="clean"),
        make_review_result("20260109T000000Z-000000d9", "diff-1", 2, ("b1",), 0,
                           arm="variant", contamination="clean"),
    ]
    lines = bench.render_report(results, "2026-01-02").rstrip("\n").split("\n")
    check("## Arms" in lines, "the report has no Arms section")
    equal(lines[lines.index("## Arms"):], [
        "## Arms", "", "- Reference: current", "", ARMS_HEAD, ARMS_RULE,
        "| current | 1 | 1 | 2/2 | 0.50 | 9.0 (9.0 to 9.0) | 1 | SDD/in-review: 1 | baseline |",
        "| plain | 1 | 1 | 2/2 | 0.30 | 8.0 (8.0 to 8.0) | 1 | SDD/in-review: 1 | n/a |",
        "| variant | 1 | 1 | 2/2 | 0.30 | 7.0 (7.0 to 7.0) | 1 | SDD/in-review: 1 | keep |",
        "", "## Reviews", "", "| Arm | Review runs | Seeded caught | False positives |",
        "|---|---|---|---|",
        "| current | 3 | 4/6 | 0 |",
        "| variant | 3 | 2/6 | 0 |",
    ], "Arms and Reviews sections of the report")
    equal(arms_rows(results), [
        "| current | 1 | 1 | 2/2 | 0.50 | 9.0 (9.0 to 9.0) | 1 | SDD/in-review: 1 | baseline |",
        "| plain | 1 | 1 | 2/2 | 0.30 | 8.0 (8.0 to 8.0) | 1 | SDD/in-review: 1 | n/a |",
        "| variant | 1 | 1 | 2/2 | 0.30 | 7.0 (7.0 to 7.0) | 1 | SDD/in-review: 1 | keep |",
    ], "the oracle agrees with the Arms rows")

    def figures(counted: int, accepted: int, cost_sum: Optional[float],
                hidden_passed: int = 2) -> Dict[str, object]:
        return {"counted": counted, "accepted": accepted, "cost_sum": cost_sum,
                "hidden_passed": hidden_passed}

    reference = figures(2, 2, 1.00, 4)          # 0.50 per accepted task, 4 hidden passed
    unreviewed = [
        make_review_result("20260110T000000Z-000000da", "diff-1", 2, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260111T000000Z-000000db", "diff-1", 2, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260112T000000Z-000000dc", "diff-1", 2, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260113T000000Z-000000dd", "diff-1", 2, None, None,
                           arm="variant", contamination="clean"),
    ]
    few = [
        make_review_result("20260114T000000Z-000000de", "diff-1", 2, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260115T000000Z-000000df", "diff-1", 2, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260116T000000Z-000000e0", "diff-1", 2, ("b1",), 0,
                           arm="variant", contamination="clean"),
        make_review_result("20260117T000000Z-000000e1", "diff-1", 2, ("b1",), 0,
                           arm="variant", contamination="clean"),
        make_review_result("20260118T000000Z-000000e2", "diff-1", 2, ("b1",), 0,
                           arm="variant", contamination="clean"),
    ]
    seed_reject = [
        make_review_result("20260119T000000Z-000000e3", "diff-1", 1, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260120T000000Z-000000e4", "diff-1", 1, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260121T000000Z-000000e5", "diff-1", 1, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260122T000000Z-000000e6", "diff-1", 1, (), 0,
                           arm="variant", contamination="clean"),
        make_review_result("20260123T000000Z-000000e7", "diff-1", 1, (), 0,
                           arm="variant", contamination="clean"),
        make_review_result("20260124T000000Z-000000e8", "diff-1", 1, (), 0,
                           arm="variant", contamination="clean"),
    ]
    seed_keep = [
        make_review_result("20260125T000000Z-000000e9", "diff-1", 2, ("b1", "b2"), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260126T000000Z-000000ea", "diff-1", 2, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260127T000000Z-000000eb", "diff-1", 2, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260128T000000Z-000000ec", "diff-1", 2, ("b1",), 0,
                           arm="variant", contamination="clean"),
        make_review_result("20260129T000000Z-000000ed", "diff-1", 2, ("b1", "b2"), 0,
                           arm="variant", contamination="clean"),
        make_review_result("20260130T000000Z-000000ee", "diff-1", 2, ("b1",), 0,
                           arm="variant", contamination="clean"),
    ]
    rows = [
        ("the reference arm", "current", figures(2, 2, 1.5), reference, [], "baseline"),
        ("an arm other than the variant", "plain", figures(1, 1, 0.30), reference, [], "n/a"),
        ("no counted run", "variant", figures(0, 0, 0), reference, [],
         "no data (no counted run)"),
        ("no accepted run", "variant", figures(2, 0, 2.0), reference, [],
         "no data (no accepted run)"),
        ("an unknown cost", "variant", figures(2, 1, None), reference, [],
         "no data (a cost is unknown)"),
        ("no reference", "variant", figures(1, 1, 0.40), None, [],
         "no data (the reference arm has no cost per accepted task)"),
        ("above the reference at two decimals", "variant", figures(1, 1, 0.60), reference, [],
         "reject"),
        ("a hidden figure is missing", "variant", figures(1, 1, 0.30, None), reference, [],
         "no data (a hidden-tests figure is missing)"),
        ("fewer hidden tests", "variant", figures(1, 1, 0.30, 1), reference, [], "reject"),
        ("no seeded data", "variant", figures(1, 1, 0.30, 4), reference, [],
         "no data (no seeded data)"),
        ("a seeded review figure is missing", "variant", figures(1, 1, 0.30, 4), reference,
         unreviewed, "no data (a seeded review figure is missing)"),
        ("fewer than 3 counted runs", "variant", figures(1, 1, 0.30, 4), reference, few,
         "no data (fewer than 3 counted runs)"),
        ("the seeded condition fails", "variant", figures(1, 1, 0.30, 4), reference,
         seed_reject, "reject"),
        ("the boundary of the cost condition", "variant", figures(1, 1, 0.40, 4), reference,
         seed_keep, "keep"),
        ("keep when all three hold", "variant", figures(1, 1, 0.30, 4), reference, seed_keep,
         "keep"),
    ]
    for what, arm, variant_figures, ref, reviews, expected in rows:
        check(expected in fixed, f"self-test setup: {expected!r} is not a fixed verdict")
        equal(bench.verdict(arm, variant_figures, ref, reviews), expected, what)
        equal(_rule_verdict(arm, variant_figures, ref, reviews), expected, f"oracle of: {what}")
    # The reference arm is never judged: `current` is `baseline` whatever its figures and the
    # review results say.
    equal(bench.verdict("current", figures(2, 2, 1.5), figures(2, 2, 1.5), []),
          "baseline", "the reference arm against itself")
    equal(bench.verdict("current", figures(0, 0, 0), None, []),
          "baseline", "the reference arm without figures")


def case_cost_condition(case: Case) -> None:
    """AC-2: the cost condition of 5.1 compares the printed two-decimal cells against
    `* Decimal("0.8")`, the boundary included; `reject` when strictly above; the four fixed
    reasons in their order. The comparison is on the cells, never the float quotients."""
    bench = harness(case, "cost_condition", "_cost_cell")

    def figures(counted: int, accepted: int, cost_sum: Optional[float]) -> Dict[str, object]:
        return {"counted": counted, "accepted": accepted, "cost_sum": cost_sum}

    reference = figures(2, 2, 1.00)             # 0.50 per accepted task
    rows = [
        ("at the boundary: 0.40 is exactly 80% of 0.50", figures(1, 1, 0.40), reference, None),
        # The D-40 regression (card 5.4): 0.405 is a non-dyadic half-cent cost. Its cell is
        # Decimal("%.2f" % 0.405) == 0.41, strictly above the 0.40 boundary, so it rejects;
        # the quantize cell Decimal(repr(0.405)).quantize(_CENT) == 0.40 would keep it.
        ("0.405 prints 0.41 and rejects", figures(1, 1, 0.405), reference, "reject"),
        ("below: 0.30 is 60% of 0.50", figures(1, 1, 0.30), reference, None),
        # The printed cells decide: 0.4000001 prints 0.40, so it is at the boundary, where the
        # float quotient is above it.
        ("a hair above, the cell at the boundary", figures(1, 1, 0.4000001), reference, None),
        ("equal to the reference", figures(1, 1, 0.50), reference, "reject"),
        ("above", figures(1, 1, 0.60), reference, "reject"),
        ("no counted run", figures(0, 0, 0), reference, "no data (no counted run)"),
        ("no accepted run", figures(2, 0, 2.0), reference, "no data (no accepted run)"),
        ("an unknown cost", figures(2, 1, None), reference, "no data (a cost is unknown)"),
        ("no reference", figures(1, 1, 0.40), None,
         "no data (the reference arm has no cost per accepted task)"),
        ("a reference without a cost", figures(1, 1, 0.40), figures(1, 0, 0.0),
         "no data (the reference arm has no cost per accepted task)"),
    ]
    for what, variant_figures, ref, expected in rows:
        equal(bench.cost_condition(variant_figures, ref), expected, what)
    # The printed cell: exactly the figure `"%.2f"` prints. 0.1 + 0.2 is a float above 0.30
    # whose cell is 0.30, and 0.156 rounds up to 0.16.
    equal(bench._cost_cell(0.1 + 0.2), Decimal("0.3"), "_cost_cell of 0.1 + 0.2")
    equal(bench._cost_cell(0.156), Decimal("0.16"), "_cost_cell of 0.156")
    # D-40: the non-dyadic half-cent 0.405 prints 0.41 (its float is above the exact half), not
    # the quantize-half-even 0.40 of Decimal(repr(0.405)).quantize(_CENT).
    equal(bench._cost_cell(0.405), Decimal("0.41"), "_cost_cell of 0.405")


def case_hidden_condition(case: Case) -> None:
    """AC-3: the hidden condition of 5.1 holds when the variant passes not fewer hidden tests
    than the reference; `reject` when fewer; `no data (a hidden-tests figure is missing)` when
    either arm's Hidden tests cell is `no data`."""
    bench = harness(case, "hidden_condition")

    def figures(hidden_passed: Optional[int]) -> Dict[str, object]:
        return {"counted": 1, "accepted": 1, "cost_sum": 0.4, "hidden_passed": hidden_passed}

    reference = figures(4)
    rows = [
        ("equal", figures(4), None),
        ("more", figures(5), None),
        ("fewer", figures(3), "reject"),
        ("an unknown figure of the variant", figures(None),
         "no data (a hidden-tests figure is missing)"),
    ]
    for what, variant_figures, expected in rows:
        equal(bench.hidden_condition(variant_figures, reference), expected, what)
    equal(bench.hidden_condition(figures(4), None), "no data (a hidden-tests figure is missing)",
          "no reference")
    equal(bench.hidden_condition(figures(4), figures(None)),
          "no data (a hidden-tests figure is missing)", "an unknown figure of the reference")


def case_seeded_rule(case: Case) -> None:
    """AC-4 (failure path): the seeded condition reads the `seeded_caught` ids of the counted
    review runs, grouped by (`task` the diff id, line id); a bug `current` catches in at least 2
    of its counted runs must appear in the `seeded_caught` of at least 1 of the `variant`'s
    counted runs on that diff, else `reject`; a contaminated run is not counted; a counted run
    that was not reviewed makes the diff `no data (a seeded review figure is missing)`, never a
    constraint and never `reject`."""
    bench = harness(case, "seeded_condition")

    def check_case(review_results: List[Dict[str, Any]], expected: Optional[str],
                   what: str) -> None:
        equal(bench.seeded_condition(review_results), expected, what)
        equal(_seeded_verdict(review_results), expected, f"oracle of: {what}")

    # A counted run of the variant that was not reviewed on a seeded diff: `no data (a seeded
    # review figure is missing)`, never a constraint and never `reject`. First, so a rule that
    # reads an unreviewed run as an empty catch fails here.
    unreviewed = [
        make_review_result("20260101T000000Z-00000001", "diff-1", 1, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260102T000000Z-00000002", "diff-1", 1, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260103T000000Z-00000003", "diff-1", 1, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260104T000000Z-00000004", "diff-1", 1, None, None,
                           arm="variant", contamination="clean"),
        make_review_result("20260105T000000Z-00000005", "diff-1", 1, ("b1",), 0,
                           arm="variant", contamination="clean"),
        make_review_result("20260106T000000Z-00000006", "diff-1", 1, ("b1",), 0,
                           arm="variant", contamination="clean"),
    ]
    check_case(unreviewed, "no data (a seeded review figure is missing)",
               "a counted run of the variant that was not reviewed")
    # The variant catches every constraining bug: pass.
    keep = [
        make_review_result("20260107T000000Z-00000007", "diff-1", 2, ("b1", "b2"), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260108T000000Z-00000008", "diff-1", 2, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260109T000000Z-00000009", "diff-1", 2, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260110T000000Z-0000000a", "diff-1", 2, ("b1",), 0,
                           arm="variant", contamination="clean"),
        make_review_result("20260111T000000Z-0000000b", "diff-1", 2, (), 0,
                           arm="variant", contamination="clean"),
        make_review_result("20260112T000000Z-0000000c", "diff-1", 2, ("b1",), 0,
                           arm="variant", contamination="clean"),
    ]
    check_case(keep, None, "the variant catches every constraining bug")
    # The variant misses a constraining bug: reject.
    reject = [
        make_review_result("20260113T000000Z-0000000d", "diff-1", 1, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260114T000000Z-0000000e", "diff-1", 1, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260115T000000Z-0000000f", "diff-1", 1, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260116T000000Z-00000010", "diff-1", 1, (), 0,
                           arm="variant", contamination="clean"),
        make_review_result("20260117T000000Z-00000011", "diff-1", 1, (), 0,
                           arm="variant", contamination="clean"),
        make_review_result("20260118T000000Z-00000012", "diff-1", 1, (), 0,
                           arm="variant", contamination="clean"),
    ]
    check_case(reject, "reject", "the variant misses a constraining bug")
    # The asymmetric reading: a bug `current` catches in exactly 2 of its counted runs still
    # constrains, and `b2` (caught in 1) does not.
    asymmetric = [
        make_review_result("20260119T000000Z-00000013", "diff-1", 2, ("b1", "b2"), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260120T000000Z-00000014", "diff-1", 2, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260121T000000Z-00000015", "diff-1", 2, ("b2",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260122T000000Z-00000016", "diff-1", 2, ("b2",), 0,
                           arm="variant", contamination="clean"),
        make_review_result("20260123T000000Z-00000017", "diff-1", 2, ("b2",), 0,
                           arm="variant", contamination="clean"),
        make_review_result("20260124T000000Z-00000018", "diff-1", 2, ("b2",), 0,
                           arm="variant", contamination="clean"),
    ]
    check_case(asymmetric, "reject", "a bug caught in 2 of 3 counted runs of `current`")
    # A contaminated run is not counted: the variant's contaminated run that catches the bug does
    # not save it.
    contaminated = [
        make_review_result("20260125T000000Z-00000019", "diff-1", 1, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260126T000000Z-0000001a", "diff-1", 1, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260127T000000Z-0000001b", "diff-1", 1, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260128T000000Z-0000001c", "diff-1", 1, (), 0,
                           arm="variant", contamination="clean"),
        make_review_result("20260129T000000Z-0000001d", "diff-1", 1, (), 0,
                           arm="variant", contamination="clean"),
        make_review_result("20260130T000000Z-0000001e", "diff-1", 1, (), 0,
                           arm="variant", contamination="clean"),
        make_review_result("20260131T000000Z-0000001f", "diff-1", 1, ("b1",), 0,
                           arm="variant", contamination="contaminated"),
    ]
    check_case(contaminated, "reject", "a contaminated run is not counted")


def case_seeded_no_data(case: Case) -> None:
    """AC-5 (failure path): the seeded condition returns `no data (no seeded data)`, then `no data
    (a seeded review figure is missing)`, then `no data (fewer than 3 counted runs)`, in that
    order, and a seeded diff the reference has review results on but no counted run is named,
    never silently skipped."""
    bench = harness(case, "seeded_condition")

    def check_case(review_results: List[Dict[str, Any]], expected: str, what: str) -> None:
        equal(bench.seeded_condition(review_results), expected, what)
        equal(_seeded_verdict(review_results), expected, f"oracle of: {what}")

    check_case([], "no data (no seeded data)", "no review result")
    no_seeded = [
        make_review_result("20260101T000000Z-00000001", "diff-1", 0, (), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260102T000000Z-00000002", "diff-1", 0, (), 0,
                           arm="variant", contamination="clean"),
    ]
    check_case(no_seeded, "no data (no seeded data)", "a diff without seeded data")
    # A counted run that was not reviewed on a seeded diff: the missing figure comes before the
    # smaller sample.
    unreviewed = [
        make_review_result("20260103T000000Z-00000003", "diff-1", 2, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260104T000000Z-00000004", "diff-1", 2, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260105T000000Z-00000005", "diff-1", 2, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260106T000000Z-00000006", "diff-1", 2, None, None,
                           arm="variant", contamination="clean"),
        make_review_result("20260107T000000Z-00000007", "diff-1", 2, ("b1",), 0,
                           arm="variant", contamination="clean"),
        make_review_result("20260108T000000Z-00000008", "diff-1", 2, ("b1",), 0,
                           arm="variant", contamination="clean"),
    ]
    check_case(unreviewed, "no data (a seeded review figure is missing)",
               "a counted run that was not reviewed on a seeded diff")
    # Fewer than 3 counted runs on a seeded diff.
    few = [
        make_review_result("20260109T000000Z-00000009", "diff-1", 2, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260110T000000Z-0000000a", "diff-1", 2, ("b1",), 0,
                           arm="current", contamination="clean"),
        make_review_result("20260111T000000Z-0000000b", "diff-1", 2, ("b1",), 0,
                           arm="variant", contamination="clean"),
        make_review_result("20260112T000000Z-0000000c", "diff-1", 2, ("b1",), 0,
                           arm="variant", contamination="clean"),
        make_review_result("20260113T000000Z-0000000d", "diff-1", 2, ("b1",), 0,
                           arm="variant", contamination="clean"),
    ]
    check_case(few, "no data (fewer than 3 counted runs)", "fewer than 3 counted runs")
    # A seeded diff the reference has review results on but no counted run: named, not skipped.
    no_counted_ref = [
        make_review_result("20260114T000000Z-0000000e", "diff-1", 2, ("b1",), 0,
                           arm="current", contamination="contaminated"),
        make_review_result("20260115T000000Z-0000000f", "diff-1", 2, ("b1",), 0,
                           arm="current", contamination="contaminated"),
        make_review_result("20260116T000000Z-00000010", "diff-1", 2, ("b1",), 0,
                           arm="current", contamination="contaminated"),
        make_review_result("20260117T000000Z-00000011", "diff-1", 2, ("b1",), 0,
                           arm="variant", contamination="clean"),
        make_review_result("20260118T000000Z-00000012", "diff-1", 2, ("b1",), 0,
                           arm="variant", contamination="clean"),
        make_review_result("20260119T000000Z-00000013", "diff-1", 2, ("b1",), 0,
                           arm="variant", contamination="clean"),
    ]
    check_case(no_counted_ref, "no data (fewer than 3 counted runs)",
               "a seeded diff the reference has no counted run on is named, not skipped")
    # The reason order: a missing figure before fewer than 3 counted runs.
    both = [
        make_review_result("20260120T000000Z-00000014", "diff-1", 2, None, None,
                           arm="current", contamination="clean"),
        make_review_result("20260121T000000Z-00000015", "diff-1", 2, ("b1",), 0,
                           arm="variant", contamination="clean"),
        make_review_result("20260122T000000Z-00000016", "diff-1", 2, ("b1",), 0,
                           arm="variant", contamination="clean"),
    ]
    check_case(both, "no data (a seeded review figure is missing)",
               "a missing figure before fewer than 3 counted runs")


def case_result_fix_passes(case: Case) -> None:
    """AC-5 (failure path): parse_result refuses a fix_passes that is not null or an integer
    from 0 to USAGE_MAX_BYTES (the bound of Scoped Review, map D-40), and one that is not null
    while route is null, with a BenchError that names the key and never its value; `report`
    refuses a result file that holds one, the same way, with no traceback."""
    bench = harness(case, "parse_result", "USAGE_MAX_BYTES")
    unit = {"route": "SDD", "unit_status": "in-review"}
    limit = bench.USAGE_MAX_BYTES
    # 4300 digits: the most that json reads under the default limit of Python 3.11 and later.
    # Two of them in one report made `str()` of their sum fail inside render_report (a traceback
    # and exit 1), before the bound existed.
    huge = 5 * 10 ** 4299
    huge_head = str(huge)[:12]       # 500000000000: in no run name and in no fixed message

    def parsed(data: Dict[str, Any]) -> Optional[str]:
        """None when the result is accepted, else the message (the exception type when it is not
        BenchError)."""
        try:
            bench.parse_result(json.dumps(data).encode("utf-8"), FIRST_RUN)
        except bench.BenchError as error:
            return str(error)
        except Exception as error:
            return type(error).__name__
        return None

    accepted = [
        ("null without a unit", {}),
        ("null with a unit", dict(fix_passes=None, **unit)),
        ("0 with a unit", dict(fix_passes=0, **unit)),
        ("1 with a unit", dict(fix_passes=1, **unit)),
        ("USAGE_MAX_BYTES itself with a unit", dict(fix_passes=limit, **unit)),
    ]
    # (what, changes, the text of the value that the message must not hold)
    refused = [
        ("fix_passes -1", dict(fix_passes=-1, **unit), "-1"),
        ("fix_passes 1.5", dict(fix_passes=1.5, **unit), "1.5"),
        ("fix_passes 1.0", dict(fix_passes=1.0, **unit), "1.0"),
        ("fix_passes text", dict(fix_passes="1", **unit), "1"),
        ("fix_passes true", dict(fix_passes=True, **unit), "True"),
        ("fix_passes false", dict(fix_passes=False, **unit), "False"),
        ("fix_passes a list", dict(fix_passes=[], **unit), "[]"),
        ("fix_passes an object", dict(fix_passes={}, **unit), "{}"),
        ("fix_passes with route null", {"fix_passes": 1}, "1"),
        ("fix_passes 0 with route null", {"fix_passes": 0}, "0"),
        # Over the bound of 5.1.
        ("fix_passes USAGE_MAX_BYTES + 1", dict(fix_passes=limit + 1, **unit), str(limit + 1)),
        ("fix_passes 10 ** 9", dict(fix_passes=10 ** 9, **unit), "1000000000"),
        ("fix_passes a count of 4300 digits", dict(fix_passes=huge, **unit), huge_head),
    ]
    wrong = []
    for what, changes in accepted:
        message = parsed(make_result(FIRST_RUN, **changes))
        if message is not None:
            wrong.append(f"{what} refused: {message}")
    for what, changes, value in refused:
        message = parsed(make_result(FIRST_RUN, **changes))
        if message is None:
            wrong.append(f"{what}: accepted")
        elif "fix_passes" not in message:
            wrong.append(f"{what}: the message does not name fix_passes: {message}")
        elif value in message:
            wrong.append(f"{what}: the message holds the value: {message}")
    missing = make_result(FIRST_RUN)
    del missing["fix_passes"]
    message = parsed(missing)
    if message is None or "fix_passes" not in message:
        wrong.append(f"a result without the key: {message!r}, want a message that names fix_passes")
    check(not wrong, f"{len(wrong)} rows differ: " + "; ".join(wrong[:3]))
    # `report` refuses a result file that holds one: one line that names the key and neither the
    # value nor a path, exit 2, and no report.
    bad = make_result(FIRST_RUN, fix_passes=-1, **unit)
    path = case.results / (FIRST_RUN + ".json")
    write(path, json.dumps(bad))
    out = case.root / "report.md"
    line = case.rejected(case.report(out), "a result file with fix_passes -1")
    check("fix_passes" in line and "-1" not in line and str(case.root) not in line,
          f"the message of report: {line}")
    check(not out.exists(), "a report was written")
    equal(path.read_text(encoding="utf-8"), json.dumps(bad), "the refused result file")
    # Over the bound, through `report`: one file one over, then two files with a huge count each.
    # Both results are counted, so the figures of the arm sum their counts: before the bound,
    # `str()` of a sum of 4301 digits raised inside render_report (a traceback, exit 1). Each
    # report is refused with one line that names the key: no traceback, no report (T3).
    counted = {"arm": "current", "contamination": "clean", "deliverable": "workspace",
               "hidden_passed": 2, "accepted": True}
    over = make_result(FIRST_RUN, fix_passes=limit + 1, **counted, **unit)
    case.results = case.root / "over-bound"
    write(case.results / (FIRST_RUN + ".json"), json.dumps(over))
    out = case.root / "over-bound.md"
    line = case.rejected(case.report(out), "a result file with fix_passes over the bound")
    check("fix_passes" in line and str(limit + 1) not in line and str(case.root) not in line,
          f"the message of report: {line}")
    check(not out.exists(), "a report was written for a count over the bound")
    case.results = case.root / "huge"
    for run in (FIRST_RUN, SECOND_RUN):
        write(case.results / (run + ".json"),
              json.dumps(make_result(run, fix_passes=huge, **counted, **unit)))
    out = case.root / "huge.md"
    line = case.rejected(case.report(out), "two result files with a huge fix_passes")
    check("fix_passes" in line and huge_head not in line and str(case.root) not in line,
          f"the message of report: {line}")
    check(not out.exists(), "a report was written for a huge count")


# Two fix-pass stage lines of BENCH-1, as the loop's usage log holds them.
FIX_PASS_LINES = (
    b'{"v": 1, "kind": "stage", "session": null, "item": "BENCH-1", "stage": "fix-pass", '
    b'"method": "SDD", "tick": "20260101T000000Z-1", "attempt": 1}\n'
    b'{"v": 1, "kind": "stage", "session": null, "item": "BENCH-1", "stage": "fix-pass", '
    b'"method": "SDD", "tick": "20260101T000000Z-1", "attempt": 2}\n'
)


def usage_log_cli(case: Case, body: bytes) -> str:
    """A --cli that writes the workspace's usage log (`body`) before the stub runs: the session
    starts in the workspace, so the file is the log the harness reads (5.1). The body is read
    from a file next to the program (too long for a command line); the size written is noted in
    the stub folder, so a session that did not get the log cannot pass by accident. A log the
    harness cannot read cannot be made this way: the stub hashes every file of the run folder
    into its call record before it plays its scenario, so a log with mode 0 ends the stub
    before it writes the unit."""
    source = case.root / "usage-log.body"
    source.write_bytes(body)
    code = ("import os\n"
            "with open(%r, 'rb') as source:\n"
            "    body = source.read()\n"
            "os.makedirs('.agentic-backlog', exist_ok=True)\n"
            "with open('.agentic-backlog/usage.jsonl', 'wb') as log:\n"
            "    log.write(body)\n"
            "with open(os.path.join(os.environ['BENCH_STUB_DIR'], 'usage-log-size'), 'w') as "
            "note:\n"
            "    note.write(str(os.path.getsize('.agentic-backlog/usage.jsonl')))\n" % str(source))
    return one_call_cli(case, shlex.join([sys.executable, "-I", "-c", code]))


def case_fix_passes(case: Case) -> None:
    """AC-4: the fix passes of a unit are read from the workspace usage log before the hidden
    tests (J-2: the delivered code of `unit-fixpass` empties that log when the score imports it);
    an arm without a log or without `entry` has none; a log over USAGE_MAX_BYTES gives none, and
    the unit is still read from state.json (T6)."""
    data = case.one_result(case.run("unit-fixpass", arm="current", arms_dir=SHIPPED))
    # The delivered code ran during the score, so the log was emptied after the figure was read.
    check((case.stub / "rewritten").is_file(),
          "self-test setup: the delivered code did not run during the score")
    equal(data["fix_passes"], 2, "fix_passes of a unit with two fix-pass lines")
    equal((data["route"], data["unit_status"]), ("SDD", "blocked"), "route, unit_status")
    # A current session without a usage log.
    (case.stub / "calls.jsonl").unlink()
    case.results = case.root / "no-log"
    data = case.one_result(case.run("unit", arm="current", arms_dir=SHIPPED))
    equal(data["fix_passes"], None, "fix_passes of a unit without a usage log")
    # A plain session: an arm without entry.
    (case.stub / "calls.jsonl").unlink()
    case.results = case.root / "plain"
    data = case.one_result(case.run("pass", arm="plain", arms_dir=SHIPPED))
    equal(data["fix_passes"], None, "fix_passes of an arm without entry")
    # A workflow session whose usage log is over the bound (T6): no figure, and the unit is
    # still read. The wrapper CLI writes the log into the workspace before the stub plays `unit`,
    # so no stub scenario is added. The log holds two good lines first: without the bound the
    # figure would be 2, not none.
    limit = harness(case, "USAGE_MAX_BYTES").USAGE_MAX_BYTES
    body = FIX_PASS_LINES + b" " * (limit - len(FIX_PASS_LINES) + 1)
    (case.stub / "calls.jsonl").unlink()
    (case.stub / "usage-log-size").unlink(missing_ok=True)
    case.results = case.root / "log-over"
    data = case.one_result(case.run("unit", arm="current", arms_dir=SHIPPED,
                                    cli=usage_log_cli(case, body)))
    # The session got that log: without it the figure would be none by accident.
    equal((case.stub / "usage-log-size").read_text(encoding="utf-8"), str(len(body)),
          "size of the usage log the session got")
    equal(data["fix_passes"], None, "fix_passes of a log over the bound")
    equal((data["route"], data["unit_status"]), ("SDD", "blocked"),
          "route, unit_status beside a log over the bound")
    case.nothing_left()


def case_fix_passes_read(case: Case) -> None:
    """5.1, the defensive contract of read_fix_passes: a log that is missing, is not a regular
    file, is over USAGE_MAX_BYTES or cannot be read gives None, and a line counts only when it is
    JSON with v 1, kind stage, stage fix-pass and item BENCH-1. The read changes nothing and
    returns a count only (A-9)."""
    bench = harness(case, "read_fix_passes", "ENTRY_ITEM", "FIX_PASS_STAGE", "USAGE_MAX_BYTES")
    equal((bench.ENTRY_ITEM, bench.FIX_PASS_STAGE, bench.USAGE_MAX_BYTES),
          ("BENCH-1", "fix-pass", 1048576), "ENTRY_ITEM, FIX_PASS_STAGE, USAGE_MAX_BYTES")
    workspace = case.root / "workspace"
    log = workspace / ".agentic-backlog" / "usage.jsonl"
    marker = "LEAKED_" + secrets.token_hex(8).upper()

    def entry(**changes: Any) -> Dict[str, Any]:
        """A fix-pass stage line of BENCH-1, in the shape of the loop's usage log."""
        data: Dict[str, Any] = {
            "v": 1, "kind": "stage", "session": None, "item": "BENCH-1", "stage": "fix-pass",
            "method": "SDD", "tick": "20260101T000000Z-1", "attempt": 1, "name": marker,
            "start": "2026-01-01T00:00:00Z", "end": "2026-01-01T00:01:00Z",
            "duration_s": 60, "runs": None, "exit": None, "agents": 1, "models": None,
            "cost_usd": None, "cost_source": None, "reused_sha": None, "reasons": [],
        }
        data.update(changes)
        return data

    def line(**changes: Any) -> bytes:
        return json.dumps(entry(**changes)).encode("utf-8") + b"\n"

    def without(key: str) -> bytes:
        data = entry()
        del data[key]
        return json.dumps(data).encode("utf-8") + b"\n"

    first, second = line(), line(attempt=2)
    other_item = line(item="BL-2")
    rows: List[Tuple[str, bytes, Optional[int]]] = [
        ("an empty log", b"", 0),
        ("one fix-pass line", first, 1),
        ("two fix-pass lines", first + second, 2),
        ("blank lines around", b"\n\n" + first + b" \n" + second + b"\n\n", 2),
        ("the last line without a newline", first + second[:-1], 2),
        ("another item", other_item, 0),
        ("another kind", line(kind="tick"), 0),
        ("another stage", line(stage="implement"), 0),
        ("v 2", line(v=2), 0),
        ("v as text", line(v="1"), 0),
        ("v true", line(v=True), 0),
        ("v 1.0", line(v=1.0), 0),
        ("no v", without("v"), 0),
        ("no kind", without("kind"), 0),
        ("no stage", without("stage"), 0),
        ("no item", without("item"), 0),
        ("item null", line(item=None), 0),
        ("stage in another case", line(stage="Fix-pass"), 0),
        ("item in another case", line(item="bench-1"), 0),
        ("a stage with a space", line(stage="fix-pass "), 0),
        ("a list with the fields",
         b'[{"v": 1, "kind": "stage", "stage": "fix-pass", "item": "BENCH-1"}]\n', 0),
        ("a number", b"1\n", 0),
        ("null", b"null\n", 0),
        ("not JSON", b"{\n", 0),
        ("the two names in a text", b"fix-pass BENCH-1\n", 0),
        ("invalid UTF-8",
         b'{"v": 1, "kind": "stage", "stage": "fix-pass", "item": "BENCH-1"\xff}\n', 0),
        # The line is read as UTF-8 with invalid bytes replaced (5.1): a replaced byte in a
        # field the rule does not read leaves the line a match (T4); in the stage, it does not.
        ("an invalid byte inside a field the rule does not read",
         line(name="NAME-HERE").replace(b"NAME-HERE", b"a\xffb"), 1),
        ("an invalid byte inside the stage",
         first.replace(b'"fix-pass"', b'"fix-pa\xffss"'), 0),
        ("an invalid byte inside the item",
         first.replace(b'"BENCH-1"', b'"BENCH\xff-1"'), 0),
        ("nested too deep", b"[" * 100000 + b"\n", 0),
        ("the good lines between the others",
         b"{\n" + first + other_item + second + b"null\n", 2),
        ("a thousand other lines first", other_item * 1000 + first, 1),
    ]
    limit = bench.USAGE_MAX_BYTES
    # The padding is one long line of spaces: these rows test the byte bound, not the speed.
    padded = first + b" " * (limit - len(first) - 1) + b"\n"
    check(len(padded) == limit, "self-test setup: the padded log is not USAGE_MAX_BYTES")
    rows += [
        ("the largest log", padded, 1),
        ("a log one byte over the bound", padded + b"\n", None),
        ("one line over the bound", first[:-1] + b" " * (limit - len(first) + 2), None),
    ]
    wrong: List[str] = []

    def put(body: Optional[bytes]) -> None:
        """Make the log a regular file with `body`, or remove it (a link or a folder too)."""
        if log.is_symlink():
            log.unlink()
        elif log.is_dir():
            shutil.rmtree(str(log))
        elif log.exists():
            log.chmod(0o644)
            log.unlink()
        if body is not None:
            log.parent.mkdir(parents=True, exist_ok=True)
            log.write_bytes(body)

    def shape() -> Dict[str, Tuple[int, int, int]]:
        """What the read may not change: each path of the workspace, with size, time and mode."""
        found: Dict[str, Tuple[int, int, int]] = {}
        for path in workspace.rglob("*"):
            info = path.lstat()
            found[str(path.relative_to(workspace))] = (info.st_size, info.st_mtime_ns,
                                                       info.st_mode)
        return found

    def read(what: str, want: Optional[int], body: Optional[bytes]) -> None:
        before = shape()
        try:
            got: object = bench.read_fix_passes(workspace)
        except Exception as error:
            got = type(error).__name__
        if got != want or type(got) is not type(want):
            wrong.append(f"{what}: got {got!r}, want {want!r}")
        elif marker in repr(got):
            wrong.append(f"{what}: the figure holds text of the log: {got!r}")
        if shape() != before:
            wrong.append(f"{what}: the read changed the workspace")
        if body is not None and log.is_file() and log.read_bytes() != body:
            wrong.append(f"{what}: the read changed the log")

    for what, body, want in rows:
        put(body)
        read(what, want, body)
    # Not a regular file, or not readable: None, like a log that is missing.
    put(None)
    read("no usage log", None, None)
    shutil.rmtree(str(log.parent))
    read("no .agentic-backlog folder", None, None)
    log.parent.mkdir(parents=True)
    log.mkdir()
    read("a folder", None, None)
    shutil.rmtree(str(log))
    target = case.root / "linked.jsonl"
    target.write_bytes(first + second)
    log.symlink_to(target)
    read("a symbolic link to a log with two lines", None, None)
    put(first + second)
    if os.geteuid() != 0:              # root reads any file: that row cannot be made here
        log.chmod(0)
        read("a file that cannot be read", None, None)
        log.chmod(0o644)
    check(not wrong, f"{len(wrong)} rows differ: " + "; ".join(wrong[:3]))


# -- the shipped arms, the entry prompt and the unit of the workflow (card O-02) ---------------

SHIPPED = HERE / "arms"
SHIPPED_ARGS = [
    "--model", "claude-sonnet-5-6", "--permission-mode", "dontAsk",
    "--allowedTools", "Agent,Bash,Edit,Glob,Grep,Read,Skill,Write",
    "--setting-sources", "project", "--strict-mcp-config",
]
ENTRY = "/claude-sdd-tools:agentic-backlog"
# The `review_entry` of `current` and `variant` (card O-13 5.2).
REVIEW_ENTRY = ("Review the change of the current branch against origin/main as the Scoped "
                "Review of /odd-deliver does: launch the review-agent agent of the loaded "
                "plugin on the files that differ from origin/main, with the plugin's "
                "references/defensive-programming.md as its defensive baseline and no outcome "
                "card. Then apply the quality gate's rules on weakened tests to the same diff "
                "(a removed or weakened test, an added skip marker) and report each as a "
                "finding. Do not change any file. End your final message with one line per "
                "finding, exactly `finding: <path>:<line>` with the path relative to the root "
                "of the repository, or `finding: none` when there are none.")
ROUTES = ("SDD", "ODD", "unknown")
UNIT_STATUSES = ("ready", "triaged", "in-progress", "in-review", "done", "blocked",
                 "needs-input", "split", "unknown")
BACKLOG_HEAD = ("# Backlog\n\n## Deliver the task\n\n```yaml\nid: BENCH-1\n"
                "title: Deliver the task\nstatus: ready\n```\n\n")
# Takes the place of run_session: it says that the session would start, and starts nothing.
REACHED = ("def _reached(argv, workspace, stream, timeout_s):\n"
           "    open({marker!r}, 'w').close()\n"
           "    raise OSError('the self-test starts no session here')\n"
           "bench.run_session = _reached")


def branched_plugin(case: Case) -> Dict[str, Tuple[str, str]]:
    """The plugin repository with `main`, a `candidate` branch and a third one checked out, so
    that HEAD is neither. Returns name -> (commit, plugin version)."""
    repo = case.plugin(version="1.0.0")
    found = {"main": (git(repo, "rev-parse", "HEAD"), "1.0.0")}
    for branch, version in (("candidate", "2.0.0"), ("elsewhere", "3.0.0")):
        git(repo, "checkout", "-q", "-b", branch, "main")
        write(repo / ".claude-plugin" / "plugin.json",
              json.dumps({"name": "sample", "version": version}))
        git(repo, "commit", "-q", "-a", "-m", branch)
        found[branch] = (git(repo, "rev-parse", "HEAD"), version)
    return found


def check_argv(call: Dict[str, Any], prompt: str, plugin: bool, what: str) -> None:
    want = ["-p", prompt, "--output-format", "stream-json", "--verbose",
            "--max-budget-usd", "1.50", *SHIPPED_ARGS]
    argv = list(call["argv"])
    if plugin:
        folder = str(Path(call["cwd"]).parent / "plugin")
        check(len(argv) == len(want) + 2 and argv[-2] == "--plugin-dir",
              f"{what}: argv does not end with --plugin-dir: {clip(str(argv[-4:]))}")
        equal(os.path.realpath(argv[-1]), os.path.realpath(folder), f"{what}: --plugin-dir value")
        argv = argv[:-2]
    equal(argv, want, f"{what}: argv")


def case_arms_argv(case: Case) -> None:
    commits = branched_plugin(case)
    prompt = (SAMPLE / "prompt.md").read_text(encoding="utf-8")
    start = {"workspace/median.py": sha(SAMPLE / "start" / "median.py")}
    for number, (arm, extra, ref) in enumerate((
            ("plain", (), None),
            ("current", (), "main"),
            ("variant", ("--plugin-ref", "candidate"), "candidate"))):
        case.results = case.root / ("results-" + arm)
        data = case.one_result(case.run(
            arm=arm, arms_dir=SHIPPED, extra=extra, stdin="not for the session",
            env={"GIT_DIR": str(case.root / "no-git-dir"), "GIT_AUTHOR_NAME": "x",
                 "OLDPWD": str(case.root), "PWD": str(case.root)}))
        calls = case.calls()
        equal(len(calls), number + 1, f"{arm}: calls of the stub")
        call = calls[number]
        check_argv(call, prompt if ref is None else ENTRY, ref is not None, arm)
        equal(call["git_names"], [], f"{arm}: GIT_ names of the session")
        equal(call["oldpwd"], False, f"{arm}: OLDPWD in the session")
        equal(os.path.realpath(str(call["pwd"])), os.path.realpath(call["cwd"]), f"{arm}: PWD")
        equal(call["stdin"], "", f"{arm}: stdin of the session")
        want = commits[ref] if ref else (None, None)
        equal((data["plugin_commit"], data["plugin_version"]), want,
              f"{arm}: plugin_commit, plugin_version")
        unit = (None, None) if ref is None else ("unknown", "unknown")
        equal((data["route"], data["unit_status"]), unit, f"{arm}: route, unit_status")
        equal(data["fix_passes"], None, f"{arm}: fix_passes")
        files = {name: value for name, value in call["files"].items()
                 if name.startswith("workspace/")}
        if ref is None:
            equal(files, start, "plain: workspace files")
        else:
            equal(sorted(files), ["workspace/backlog.md", "workspace/median.py"],
                  f"{arm}: workspace files")
        case.nothing_left()


def case_shipped_arms(case: Case) -> None:
    bench = harness(case)
    table = (("plain", None, None, "workspace", None),
             ("current", ENTRY, "main", "state-branch", REVIEW_ENTRY),
             ("variant", ENTRY, "--plugin-ref", "state-branch", REVIEW_ENTRY))
    equal(sorted(path.name for path in SHIPPED.glob("*.json")),
          sorted(name + ".json" for name, _, _, _, _ in table),
          "arm files of bench/arms/")
    for name, entry, ref, deliverable, review_entry in table:
        data = json.loads((SHIPPED / (name + ".json")).read_text(encoding="utf-8"))
        for item in data["args"]:
            for word in ("dangerously-skip-permissions", "bypassPermissions"):
                check(word not in item, f"{name}: args holds {word}")
        equal(data, {"version": 1, "id": name, "args": SHIPPED_ARGS, "plugin_ref": ref,
                     "entry": entry, "review_entry": review_entry, "deliverable": deliverable},
              f"arm file of {name}")
        try:
            loaded = bench.load_arm(SHIPPED, name)
        except bench.BenchError as error:
            raise Failed(f"the shipped arm {name} is refused: {error}") from None
        equal((loaded.entry, loaded.review_entry, loaded.deliverable, list(loaded.args)),
              (entry, review_entry, deliverable, SHIPPED_ARGS),
              f"loaded {name}: entry, review_entry, deliverable, args")


def case_workflow_run(case: Case) -> None:
    head = git(case.plugin(), "rev-parse", "HEAD")
    data = case.one_result(case.run("unit", arm="current", arms_dir=SHIPPED))
    calls = case.calls()
    equal(len(calls), 1, "calls of the stub")
    call = calls[0]
    check_argv(call, ENTRY, True, "current")
    equal((call["branch"], call["commits"], call["subject"], call["status"]),
          ("main", "1", "start", ""), "branch, commits, message and status of the workspace")
    equal(call["tracked"], ["backlog.md", "median.py"], "files of the start commit")
    equal(call["backlog"], BACKLOG_HEAD + (SAMPLE / "prompt.md").read_text(encoding="utf-8"),
          "backlog.md")
    check((case.stub / "rewritten").is_file(),
          "self-test setup: the delivered code did not rewrite state.json")
    equal((data["end"], data["deliverable"], data["hidden_passed"], data["accepted"]),
          ("finished", "branch", 2, True), "end, deliverable, hidden_passed, accepted")
    # A blocked unit with correct code is accepted: the status does not change `accepted`.
    equal((data["route"], data["unit_status"]), ("SDD", "blocked"), "route, unit_status")
    equal(data["fix_passes"], None, "fix_passes")
    equal(data["plugin_commit"], head, "plugin_commit")
    case.nothing_left()


def case_route_table(case: Case) -> None:
    bench = harness(case, "read_unit", "ENTRY_ITEM", "BACKLOG_LINE", "ROUTES", "UNIT_STATUSES",
                    "STATE_MAX_BYTES")
    equal((bench.ENTRY_ITEM, bench.ROUTES, bench.UNIT_STATUSES),
          ("BENCH-1", ROUTES, UNIT_STATUSES), "ENTRY_ITEM, ROUTES, UNIT_STATUSES")
    equal(bench.BACKLOG_LINE, r"(?m)^(## |id:|status:|\s*depends[_-]on\s*:)", "BACKLOG_LINE")
    workspace = case.root / "workspace"
    state = workspace / ".agentic-backlog" / "state.json"
    state.parent.mkdir(parents=True)
    marker = "LEAKED_" + secrets.token_hex(8).upper()
    none = ("unknown", "unknown")

    def unit(item: object, name: str = "BENCH-1") -> bytes:
        return json.dumps({"items": {name: item}}).encode("utf-8")

    good = unit({"method": "SDD", "status": "done"})
    rows: List[Tuple[str, Optional[bytes], Tuple[str, str]]] = [
        ("an ODD unit", unit({"method": "ODD", "status": "done", "note": marker}), ("ODD", "done")),
        ("a blocked SDD unit", unit({"method": "SDD", "status": "blocked"}), ("SDD", "blocked")),
        ("no method", unit({"status": "triaged"}), ("unknown", "triaged")),
        ("no status", unit({"method": "ODD"}), ("ODD", "unknown")),
        ("texts outside", unit({"method": marker, "status": marker}), none),
        ("method in lower case", unit({"method": "sdd", "status": "done"}), ("unknown", "done")),
        ("status outside", unit({"method": "SDD", "status": "Done"}), ("SDD", "unknown")),
        ("numbers", unit({"method": 1, "status": True}), none),
        ("lists and objects", unit({"method": ["SDD"], "status": {"done": 1}}), none),
        ("nulls", unit({"method": None, "status": None}), none),
        ("another item only", unit({"method": "SDD", "status": "done"}, "BL-1"), none),
        ("item a list", unit(["SDD", "done"]), none),
        ("no items", b'{"BENCH-1": {"method": "SDD", "status": "done"}}', none),
        ("items a list", b'{"items": [{"method": "SDD", "status": "done"}]}', none),
        ("a list", b"[1]", none),
        ("not JSON", b"{", none),
        ("not UTF-8", good[:-1] + b', "x": "\xff"}', none),
        ("nested too deep", b"[" * 100000, none),
        ("the largest file", good + b" " * (bench.STATE_MAX_BYTES - len(good)), ("SDD", "done")),
        ("too large", good + b" " * (bench.STATE_MAX_BYTES - len(good) + 1), none),
        ("no state.json", None, none),
    ]
    rows += [(f"status {status}", unit({"method": "SDD", "status": status}), ("SDD", status))
             for status in UNIT_STATUSES]
    wrong = []

    def read(what: str, want: Tuple[str, str]) -> None:
        try:
            got: object = bench.read_unit(workspace)
        except Exception as error:
            got = type(error).__name__
        if got != want:
            wrong.append(f"{what}: {got!r}, want {want!r}")

    for what, body, want in rows:
        if state.exists():
            state.unlink()
        if body is not None:
            state.write_bytes(body)
        read(what, want)
    if state.exists():
        state.unlink()
    (case.root / "linked.json").write_bytes(good)
    state.symlink_to(case.root / "linked.json")
    read("state.json that is a symbolic link", none)
    state.unlink()
    state.mkdir()
    read("state.json that is a folder", none)
    check(not wrong, f"{len(wrong)} rows differ: " + "; ".join(wrong[:3]))


def case_reject_plugin_ref(case: Case) -> None:
    repo = case.plugin()
    git(repo, "branch", "candidate")
    # A ref that starts with `-` and that git would resolve: only the rule can refuse it.
    git(repo, "update-ref", "refs/heads/-x", "HEAD")
    marker = case.root / "session-start"
    script = case.patched(REACHED.format(marker=str(marker)))

    def reached(**options: Any) -> Tuple[bool, Done]:
        if marker.exists():
            marker.unlink()
        done = case.run(bench=script, **options)
        return marker.exists(), done

    started, done = reached(arm="variant", arms_dir=SHIPPED, extra=("--plugin-ref", "candidate"))
    check(started, f"variant with a branch does not reach the session: {last_line(done.err)}")

    def refused(what: str, **options: Any) -> None:
        started, done = reached(**options)
        check(not started, f"{what}: the session would start")
        case.rejected(done, what)
        check(not case.calls() and not case.all_files(), f"{what}: a call or a result file")
        case.nothing_left()

    refused("variant without --plugin-ref", arm="variant", arms_dir=SHIPPED)
    for ref in ("no-such-ref", "-x", "--plugin-ref", "", "HEAD:skills/a.md"):
        refused(f"variant with --plugin-ref={ref}", arm="variant", arms_dir=SHIPPED,
                extra=("--plugin-ref=" + ref,))
    for arm in ("plain", "current"):
        for ref in ("candidate", ""):
            refused(f"{arm} with --plugin-ref={ref}", arm=arm, arms_dir=SHIPPED,
                    extra=("--plugin-ref=" + ref,))
    for value in ("-x", "--plugin-ref-x"):
        folder = case.arm(plugin_ref=value)
        for extra in ((), ("--plugin-ref=candidate",)):
            refused(f"arm file with plugin_ref {value!r} {extra}", arm="plain",
                    arms_dir=folder, extra=extra)


def case_reject_entry(case: Case) -> None:
    bench = harness(case)

    def refuses(what: str, load: Callable[[], object], wrong: List[str]) -> None:
        try:
            load()
        except bench.BenchError:
            return
        except Exception as error:
            wrong.append(f"{what}: {type(error).__name__}, want BenchError")
            return
        wrong.append(f"accepted: {what}")

    # Accepted first, so that what is refused below is refused for its value.
    for entry in (None, "x", ENTRY, "a -b"):
        folder = case.arm(entry=entry)
        try:
            loaded = bench.load_arm(folder, "plain")
        except bench.BenchError as error:
            raise Failed(f"arm with entry {entry!r} is refused: {error}") from None
        equal(loaded.entry, entry, "Arm.entry")
    tasks = case.task()
    prompt = tasks / TASK_ID / "prompt.md"
    near = ("Text.\n### x\n ## x\n##x\n id: x\n status: x\nid : x\nthe id: x\n"
            "depends on: x\nsee depends_on: x\n")
    write(prompt, near)
    try:
        bench.load_task(tasks, TASK_ID)
    except bench.BenchError as error:
        raise Failed(f"a prompt that only looks like a backlog is refused: {error}") from None
    wrong: List[str] = []
    for entry in ("", "-", "-x", "--model", 7, True, ["x"], {}):
        folder = case.arm(entry=entry)
        refuses(f"entry {entry!r}", lambda: bench.load_arm(folder, "plain"), wrong)
    folder = case.arm()
    data = json.loads((folder / "plain.json").read_text(encoding="utf-8"))
    del data["entry"]
    write(folder / "plain.json", json.dumps(data))
    refuses("an arm without entry", lambda: bench.load_arm(folder, "plain"), wrong)
    lines = ("## x", "id: x", "id:x", "status: done", "depends_on: [BL-1]", "depends-on : x",
             "  depends_on: x", "\tdepends-on:")
    for line in lines:
        write(prompt, "Text.\n" + line + "\nMore.\n")
        refuses(f"prompt line {line!r}", lambda: bench.load_task(tasks, TASK_ID), wrong)
    check(not wrong, f"{len(wrong)} rows differ: " + "; ".join(wrong[:3]))

    # Through `run`: an arm without entry refuses such a prompt too.
    write(prompt, "Text.\nid: x\n")
    case.refused_run("prompt with a backlog line", tasks_dir=tasks)
    case.refused_run("entry that starts with -", arm="plain", arms_dir=case.arm(entry="-x"))
    case.refused_run("empty entry", arm="plain", arms_dir=case.arm(entry=""))
    # start/backlog.md is refused only when the harness writes its own.
    tasks = case.task()
    write(tasks / TASK_ID / "start" / "backlog.md", "Kept.\n")
    marker = case.root / "session-start"
    case.run(tasks_dir=tasks, bench=case.patched(REACHED.format(marker=str(marker))))
    check(marker.exists(), "an arm without entry refuses start/backlog.md")
    folder = case.arm(entry=ENTRY)
    case.refused_run("start/backlog.md with entry", arm="plain", arms_dir=folder, tasks_dir=tasks)
    tasks = case.task()
    write(tasks / TASK_ID / "start" / "backlog.md" / "x.txt", "x\n")
    case.refused_run("start/backlog.md as a folder, with entry", arm="plain", arms_dir=folder,
                     tasks_dir=tasks)


# -- check, and `run` without node (card O-03) ----------------------------------------------

SHIPPED_TASKS = HERE / "tasks"
NODE_SKIP = "skipped (node not found)"
# The shipped set of card O-07 5.3: the three pilot tasks and the seven new ones.
SHIPPED_TASK_IDS = (
    "pilot-spans", "pilot-caesar", "pilot-fraction", "pilot-roman",          # 4 small
    "pilot-ledger", "pilot-morse", "pilot-parking", "pilot-schedule",        # 4 medium
    "pilot-holds", "pilot-token",                                            # 2 contract or security
)
# The three JavaScript tasks: their line is `ok` when this process finds node, else NODE_SKIP.
SHIPPED_NODE_TASKS = frozenset(("pilot-fraction", "pilot-ledger", "pilot-schedule"))
# J-3: the composition is pinned by this table, not by a `size` field in task.json.
SHIPPED_SIZES = {
    "pilot-spans": "small", "pilot-caesar": "small", "pilot-fraction": "small",
    "pilot-roman": "small",
    "pilot-ledger": "medium", "pilot-morse": "medium", "pilot-parking": "medium",
    "pilot-schedule": "medium",
    "pilot-holds": "contract-or-security", "pilot-token": "contract-or-security",
}
NODE_TEST = """import test from "node:test";
import assert from "node:assert/strict";
import { double } from "../double.mjs";

test("double", () => assert.equal(double(2), 4));
"""


def tree_state(folder: Path) -> List[Tuple[str, str]]:
    return [(path.relative_to(folder).as_posix(), sha(path) if path.is_file() else "")
            for path in sorted(folder.rglob("*"))]


def no_node(case: Case) -> Dict[str, str]:
    """An environment whose PATH holds only the sandbox programs."""
    path = str(case.sandbox())
    check(shutil.which("node", path=path) is None, "self-test setup: node is in the sandbox")
    return {"PATH": path}


def node_task(case: Case, name: str) -> Path:
    """A good `node` task made from the sample task. Returns the tasks folder."""
    folder = case.task(name, test_command=["node", "--test", "{file}"],
                       hidden_tests=["heldout_double.mjs"])
    task = folder / name
    for part in ("hidden", "start", "reference"):
        shutil.rmtree(str(task / part))
    write(task / "prompt.md", "Export `double(n)` from `double.mjs`.\n")
    write(task / "hidden" / "heldout_double.mjs", NODE_TEST)
    write(task / "start" / "double.mjs", "export function double(n) {}\n")
    write(task / "reference" / "double.mjs", "export function double(n) { return 2 * n; }\n")
    return folder


def check_lines(case: Case, done: Done, code: int) -> List[str]:
    """The stdout lines of a `check` call that called no CLI and left nothing behind."""
    check(done.code == code, f"check exit {done.code}, want {code}: {last_line(done.err)}")
    check(not case.calls(), "check: the stub was called")
    case.nothing_left()
    return done.out.splitlines()


def case_check_shipped(case: Case) -> None:
    # The stub `claude` comes first; `node` is found exactly when this process finds it.
    path = str(case.sandbox()) + os.pathsep + os.environ.get("PATH", os.defpath)
    before = tree_state(SHIPPED_TASKS)
    lines = check_lines(case, case.call(["check"], env={"PATH": path}), 0)
    check(tree_state(SHIPPED_TASKS) == before, "check changed the tasks folder")
    ledger = "ok" if shutil.which("node") else NODE_SKIP
    for name in SHIPPED_TASK_IDS:
        want = name + ": " + (ledger if name in SHIPPED_NODE_TASKS else "ok")
        check(want in lines, f"no line {want!r} in {lines}")
    ids = [line.partition(": ")[0] for line in lines]
    equal(ids, sorted(SHIPPED_TASK_IDS), "ids of the lines")


def case_shipped_tasks(case: Case) -> None:
    # AC-2: in-process, the shipped tasks are read by the harness itself (card O-07 5.4).
    bench = harness(case)
    loaded: Dict[str, Any] = {}
    for path in sorted(SHIPPED_TASKS.iterdir()):
        if path.is_dir():
            loaded[path.name] = bench.load_task(SHIPPED_TASKS, path.name)
    equal(set(loaded), set(SHIPPED_TASK_IDS), "shipped task ids")
    node = {name for name, task in loaded.items() if task.test_command[0] == "node"}
    equal(node, set(SHIPPED_NODE_TASKS), "the node tasks")
    equal(len(node), 3, "number of node tasks")
    python = [name for name, task in loaded.items() if task.test_command[0] == "python3"]
    equal(len(python), 7, "number of python3 tasks")
    sizes = [SHIPPED_SIZES[name] for name in loaded]
    equal(sizes.count("small"), 4, "small tasks")
    equal(sizes.count("medium"), 4, "medium tasks")
    equal(sizes.count("contract-or-security"), 2, "contract or security tasks")


def case_shipped_failures(case: Case) -> None:
    # AC-3: one new Python task is checked alone, and its failure path is real (card O-07 5.4).
    source = SHIPPED_TASKS / "pilot-roman"
    check(source.is_dir(), "the shipped task pilot-roman is missing")
    env = {"PATH": str(case.sandbox()) + os.pathsep + os.environ.get("PATH", os.defpath)}
    tasks = case.root / "tasks"
    shutil.copytree(str(source), str(tasks / "pilot-roman"),
                    ignore=shutil.ignore_patterns("__pycache__"))
    before = tree_state(tasks)
    done = case.call(["check", "--tasks-dir", str(tasks)], env=env)
    equal(check_lines(case, done, 0), ["pilot-roman: ok"], "untouched copy")
    check(tree_state(tasks) == before, "check changed the one-task folder")
    # start/ replaced by reference/: every hidden test now passes on start/.
    shutil.rmtree(str(tasks / "pilot-roman" / "start"))
    shutil.copytree(str(source / "reference"), str(tasks / "pilot-roman" / "start"))
    before = tree_state(tasks)
    done = case.call(["check", "--tasks-dir", str(tasks)], env=env)
    lines = check_lines(case, done, 1)
    equal(lines, ["pilot-roman: FAILED a hidden test passes on start/"], "failure line")
    check(tree_state(tasks) == before, "check changed the one-task folder")


def case_check_no_node(case: Case) -> None:
    case.task("a-python")
    tasks = node_task(case, "b-node")
    done = case.call(["check", "--tasks-dir", str(tasks)], env=no_node(case))
    equal(check_lines(case, done, 0), ["a-python: ok", "b-node: " + NODE_SKIP], "lines")
    # A `node` found only from the caller's folder is not there for the tests.
    write(case.root / "relative-bin" / "node", "#!/bin/sh\nexit 0\n")
    (case.root / "relative-bin" / "node").chmod(0o755)
    env = {"PATH": str(case.sandbox()) + os.pathsep + "relative-bin"}
    done = case.call(["check", "--tasks-dir", str(tasks)], env=env)
    equal(check_lines(case, done, 0), ["a-python: ok", "b-node: " + NODE_SKIP],
          "lines with a relative PATH entry")


def case_check_failures(case: Case) -> None:
    env = no_node(case)                     # so that one rule is also tried on a skipped task
    ran = case.root / "ran"                 # a hidden test that runs leaves its task's name
    ran.mkdir()

    def task(name: str, **changes: Any) -> Path:
        folder = case.task(name, **changes) / name
        for hidden in HIDDEN:
            path = folder / "hidden" / hidden
            if path.is_file():
                write(path, f"open({str(ran / name)!r}, 'w').close()\n"
                      + path.read_text(encoding="utf-8"))
        return folder

    def also(path: Path, text: str) -> None:
        write(path, path.read_text(encoding="utf-8") + text)

    tasks = case.root / "tasks"
    task("t-good")
    write(tasks / "t-stray-file", "A file is not a task.\n")

    # A broken rule that needs no test run: the task is good in every other way.
    task("t-load", test_command=["python3", "-B", "-m", "unittest"])     # no {file}
    also(task("t-id-prompt") / "prompt.md", "This is t-id-prompt .\n")
    write(task("t-id-path") / "start" / "notes" / "t-id-path" / "x.txt", "x\n")
    write(task("t-id-file") / "start" / "notes" / "x.txt", "This is t-id-file .\n")
    also(task("t-name-prompt") / "prompt.md", f"Run {HIDDEN[1]} now.\n")
    write(task("t-name-path") / "start" / "notes" / HIDDEN[1], "x\n")
    write(task("t-name-file") / "start" / "notes" / "x.txt", f"Run {HIDDEN[1]} now.\n")
    write(task("t-backlog") / "start" / "backlog.md", "A list.\n")
    write(task("t-dot-claude") / "start" / ".claude" / "settings.json", "{}\n")
    also(task("t-first-name") / "prompt.md", f"Run {HIDDEN[0]} now.\n")
    unrun = sorted(path.name for path in tasks.iterdir()
                   if path.is_dir() and path.name != "t-good")
    node_task(case, "t-node-backlog")
    write(tasks / "t-node-backlog" / "start" / "backlog.md", "A list.\n")

    # A tree that cannot be copied is that task's failure; the tasks after it are judged.
    shutil.rmtree(str(task("t-no-reference") / "reference"))

    # A broken rule that only a test run shows. WRONG_CODE passes one hidden file of the two.
    write(task("t-start-passes-one") / "start" / "median.py", WRONG_CODE)
    write(task("t-reference-fails-one") / "reference" / "median.py", WRONG_CODE)
    # reference/ is a whole tree: what only start/ has is not there for its tests.
    folder = task("t-reference-overlay")
    write(folder / "start" / "helper.py", "EMPTY = ValueError\n")
    also(folder / "reference" / "median.py", "\nimport helper\n")

    names = sorted(path.name for path in tasks.iterdir() if path.is_dir())
    before = tree_state(tasks)
    done = case.call(["check", "--tasks-dir", str(tasks)], env=env)
    lines = check_lines(case, done, 1)
    check(tree_state(tasks) == before, "check changed the tasks folder")
    equal([line.partition(": ")[0] for line in lines], names, "ids of the lines")
    wrong = [line for name, line in zip(names, lines)
             if not (line == "t-good: ok" if name == "t-good"
                     else re.fullmatch(re.escape(name) + r": FAILED \S.*", line))]
    check(not wrong, f"{len(wrong)} lines differ: {wrong[:4]}")
    check((ran / "t-good").exists(), "no hidden test of the good task ran")
    early = [name for name in unrun if (ran / name).exists()]
    check(not early, f"tests ran for a task that breaks a rule: {early}")

    # check_task itself: the caller has loaded the task. A good task whose tests cannot start
    # costs no second test run.
    node_task(case, "t-node-good")
    out = case.probe(
        "import os\n"
        "from pathlib import Path\n"
        f"os.environ['PATH'] = {env['PATH']!r}\n"
        "for name in ('t-node-good', 't-backlog'):\n"
        f"    task = bench.load_task(Path({str(tasks)!r}), name)\n"
        "    reason = bench.check_task(task)\n"
        "    print(name, 'none' if reason is None else\n"
        "          'reason' if isinstance(reason, str) and reason else 'other')\n")
    equal(out, "t-node-good none\nt-backlog reason\n", "check_task")

    empty = case.root / "empty"
    write(empty / "note.txt", "No task here.\n")
    for what, path in (("a folder without tasks", empty), ("no folder", case.root / "absent")):
        case.rejected(case.call(["check", "--tasks-dir", str(path)], env=env), what)


def case_run_no_node(case: Case) -> None:
    tasks = node_task(case, TASK_ID)
    env = no_node(case)
    marker = case.root / "session-start"
    # No session can start: the patched harness only says that it would.
    bench = case.patched(REACHED.format(marker=str(marker)))
    done = case.run(tasks_dir=tasks, bench=bench, env=env)
    check(not marker.exists(), "a node task without node: the session was about to start")
    case.rejected(done, "a node task without node")
    check(not case.calls(), "a node task without node: the stub was called")
    check(not case.all_files(), "a node task without node: a file is in the results folder")
    case.nothing_left()
    # The control: with a program called node on that PATH, the same run goes on.
    node = case.sandbox() / "node"
    write(node, "#!/bin/sh\nexit 1\n")
    node.chmod(0o755)
    case.run(tasks_dir=tasks, bench=bench, env=env)
    check(marker.exists(), "a node task with node on PATH is refused")


# -- the cost estimate (card O-04) ------------------------------------------------------------

# An invented usage log. Its ids are distinctive, so that a leak into the output shows.
ASTER = "claude-aster-9"
BIRCH = "claude-birch-8[1m]"
ESTIMATE_PRICES = ((ASTER, "2,10,0.5,4"), (BIRCH, "20,0,0.1234,1"))
USAGE_LOG_NAME = "zq-usage-5531.jsonl"
STATUS_FIXTURE = HERE.parent / "evals" / "workflow-status-shows-usage" / "fixture.sh"
ESTIMATE_PRIVATE = ("zq-", "7001", "7002", "7003", "7004", "7009", "Rogue-Model-7q",
                    "gpt-zz-41", "claude-ignored-9", USAGE_LOG_NAME)


def tokens(input: int = 0, output: int = 0, cache_read: int = 0,
           cache_write: int = 0) -> Dict[str, int]:
    return {"input": input, "output": output, "cache_read": cache_read,
            "cache_write": cache_write}


def usage_line(of: Optional[str], item: Optional[str], tick: int,
               models: Optional[Dict[str, Any]], **changes: Any) -> Dict[str, Any]:
    """A line with only the keys that make it usable; no stage means a coordinator line."""
    data: Dict[str, Any] = {
        "v": 1, "kind": "coordinator" if of is None else "stage", "stage": of,
        "method": None if of is None else "SDD", "item": item,
        "tick": f"20310101T000000Z-{7000 + tick}", "models": models}
    data.update(changes)
    return data


def estimate_lines(invalid_models: bool = True) -> List[Dict[str, Any]]:
    """Every situation of 5.2 that counts or is ignored; the comments give tokens and US$."""
    huge = {"claude-ignored-9": tokens(77000000)}
    gate = {ASTER: tokens(2000)}                                    # 2000, 0.004
    if invalid_models:                                              # 2100, no price
        gate.update({"Rogue-Model-7q": tokens(10, 20), "gpt-zz-41": tokens(0, 0, 30, 40),
                     ASTER + " zq-secret": tokens()})     # a valid name followed by more
    full = {"session": "zq-session", "attempt": 1, "name": None, "cost_usd": None,
            "extra": "ignored"}
    return [
        # spec: two lines of one unit, 117800 and 0.245234
        usage_line("spec", "zq-alpha", 1, {ASTER: tokens(100000, 2000, 4000, 500)}, **full),
        usage_line("spec", "zq-alpha", 1, {BIRCH: tokens(1000, 300, 10000)}),
        usage_line("spec", "zq-beta", 1, {BIRCH: tokens(20000, 0, 0, 1)}),     # 20001, 0.400001
        # without data: a unit with one line of each, and the first item again in another tick
        usage_line("spec", "zq-gamma", 1, {ASTER: tokens(999999)}),
        usage_line("spec", "zq-gamma", 1, None),
        usage_line("spec", "zq-alpha", 2, None),
        # implement: the median unit by tokens (1000000, 2.00) is not the one by cost (1.50)
        usage_line("implement", "zq-alpha", 1, {ASTER: tokens(1000000)}),
        usage_line("implement", "zq-beta", 2, {BIRCH: tokens(50000)}),         # 50000, 1.00
        usage_line("implement", "zq-gamma", 3, {ASTER: tokens(0, 0, 3000000)}),  # 3000000, 1.50
        usage_line("fix-pass", "zq-alpha", 3, {ASTER: tokens(2500)}),          # 2500, 0.005
        usage_line("fix-pass", "zq-beta", 3, {ASTER: tokens(0, 501)}),         # 501, 0.00501
        usage_line("gate-build", "zq-alpha", 3, gate),
        usage_line("gate-qga", "zq-alpha", 3, None),
        usage_line("gate-qga", "zq-beta", 4, None),
        # coordinator: tick 1 = 17000, 0.034; tick 2 = 200000, 0.10; tick 3 without data;
        # tick 4 = 7000, 0.014; tick 9 has no SDD stage line
        usage_line(None, None, 1, {ASTER: tokens(12000)}),
        usage_line(None, None, 1, {ASTER: tokens(5000)}),
        usage_line(None, None, 2, {ASTER: tokens(0, 0, 200000)}),
        usage_line(None, None, 3, None),
        usage_line(None, None, 4, {ASTER: tokens(7000)}),
        usage_line(None, None, 9, huge),
        # ticks 5 and 6 have only a line that has no row, so their coordinator is ignored
        usage_line("push-pr", "zq-alpha", 5, huge),
        usage_line(None, None, 5, huge),
        usage_line("ci", "zq-alpha", 6, huge),
        usage_line(None, None, 6, huge),
        # ignored
        usage_line("spec", "zq-odd", 9, huge, method="ODD"),
        usage_line("implement", "zq-alpha", 1, huge, method="ODD"),
        usage_line("implement", "zq-none", 1, huge, method=None),
        usage_line("push-pr", "zq-alpha", 1, huge),
        usage_line("spec", "zq-work", 1, huge, kind="worker", stage=None),
        usage_line("gate-build", "zq-alpha", 3, None, kind="command"),
    ]


def unusable_lines() -> List[Tuple[str, bytes]]:
    """Each has one defect on a line that would otherwise count."""
    big = tokens(8888888)
    good = usage_line("spec", "zq-bad", 1, {ASTER: big})
    rows: List[Tuple[str, Any]] = [("an array", [good]), ("a string", "text")]
    for key in ("v", "kind", "stage", "method", "item", "tick", "models"):
        rows.append((f"no {key}", {name: value for name, value in good.items() if name != key}))
    for key, value in (
            ("v", 2), ("v", "1"), ("v", True), ("kind", "Stage"), ("stage", "specs"),
            ("stage", None), ("method", "sdd"), ("item", None), ("item", 7), ("tick", None),
            ("tick", 7), ("models", []), ("models", "x")):
        rows.append((f"{key} {value!r}", dict(good, **{key: value})))
    rows.append(("coordinator with a stage",
                 usage_line("spec", None, 1, {ASTER: big}, kind="coordinator", method=None)))
    rows.append(("coordinator with an item", usage_line(None, "zq-bad", 1, {ASTER: big})))
    values: List[Tuple[str, Any]] = [
        ("null", None), ("three keys", {k: v for k, v in big.items() if k != "cache_write"}),
        ("five keys", dict(big, cost=1)), ("negative", dict(big, output=-1)),
        ("fraction", dict(big, output=1.5)), ("bool", dict(big, output=True)),
        ("text", dict(big, output="1"))]
    rows += [(f"model value {label}", dict(good, models={ASTER: value}))
             for label, value in values]
    return ([(label, json.dumps(data).encode("utf-8")) for label, data in rows]
            + [("not JSON", b"not json {"), ("an empty line", b""),
               ("not UTF-8", b"\xff\xfe\x00"), ("nested too deep", b"[" * 100000)])


def usage_log(path: Path, lines: List[Dict[str, Any]], bad: Tuple[bytes, ...] = ()) -> Path:
    rows = [json.dumps(data).encode("utf-8") for data in lines]
    path.write_bytes(b"".join(row + b"\n" for row in [*bad, *rows]))
    return path


def estimate_text(rows: List[str], run_tokens: str, run_usd: str, without: str, unpriced: str,
                  plain: str) -> str:
    """The text of 5.3; a row is "<stage>|<units>|<without>|<tokens>|<US$>"."""
    return "\n".join(
        ["Estimate of one run, from the usage log", "",
         "| Stage | Units | Without data | Tokens | US$ |", "|---|---|---|---|---|"]
        + ["| " + " | ".join(row.split("|")) + " |" for row in rows]
        + ["", "Workflow run, tokens: " + run_tokens, "Workflow run, US$: " + run_usd,
           "Stages without data: " + without, "Models without a price: " + unpriced,
           "Plain run: " + plain])


# Tokens of every stage of `estimate_lines()`; only `gate-build` depends on the invalid models.
ESTIMATE_TOKENS = (
    "spec|2|2|68901 (20001 to 117800)",
    "implement|3|0|1000000 (50000 to 3000000)",
    "fix-pass|2|0|1501 (501 to 2500)",
    "gate-build|1|0|2100 (2100 to 2100)",
    "gate-qga|0|2|no data",
    "coordinator|3|1|17000 (7000 to 200000)",
)
# Rounded from the unrounded sum 1089501, not from the rounded cells (1089502).
ESTIMATE_RUN_TOKENS = "1089501 (79602 to 3322400), 5 of 6 stages"


def token_rows(usd: Tuple[str, ...]) -> List[str]:
    return [f"{row}|{cell}" for row, cell in zip(ESTIMATE_TOKENS, usd)]


def estimate_call(case: Case, *args: str) -> Done:
    """`bench.main(["estimate", ...])` in this process, from the case's folder. A started
    program fails the case."""
    module = harness(case)
    out, err = io.StringIO(), io.StringIO()

    def no_program(*_: Any, **__: Any) -> None:
        raise Failed("estimate started a program")

    real, before = subprocess.Popen, os.getcwd()
    subprocess.Popen = no_program                     # type: ignore
    try:
        os.chdir(str(case.root))
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code: Optional[int] = module.main(["estimate", *args])
            except SystemExit as stop:
                code = stop.code if isinstance(stop.code, int) else 1
    finally:
        subprocess.Popen = real                       # type: ignore
        os.chdir(before)
    return Done(code, out.getvalue(), err.getvalue())


def estimate_prints(case: Case, what: str, log: Path, want: str,
                    prices: Tuple[Tuple[str, str], ...], *extra: str) -> None:
    before = tree_state(case.root)
    options = [f"--price={model}={amounts}" for model, amounts in prices]
    done = estimate_call(case, f"--usage={log}", *options, *extra)
    check(done.code == 0, f"{what}: exit {done.code}, want 0: {last_line(done.err)}")
    got, wanted = done.out.split("\n"), (want + "\n").split("\n")
    differ = [(a, b) for a, b in zip(got, wanted) if a != b]
    check(got == wanted, f"{what}: {len(got)} lines, want {len(wanted)}; first difference "
          f"(got, want): {differ[:1]}")
    equal(done.err, "", f"{what}: stderr")
    leaked = [text for text in (*ESTIMATE_PRIVATE, str(case.root)) if text in done.out]
    check(not leaked, f"{what}: the output holds {leaked}")
    check(tree_state(case.root) == before, f"{what}: a file was written or changed")


def case_estimate(case: Case) -> None:
    module = harness(case, "read_usage", "render_estimate")
    heredoc = re.search(r"<<'USAGE_JSONL'\n(.*?)\nUSAGE_JSONL\n",
                        STATUS_FIXTURE.read_text(encoding="utf-8"), re.DOTALL)
    check(heredoc, "self-test setup: no usage log in the fixture of workflow-status")
    committed = case.root / "committed.jsonl"
    write(committed, heredoc.group(1) + "\n")
    equal(len(module.read_usage(committed)), len(heredoc.group(1).split("\n")),
          "usable lines of the committed usage log")

    lines = estimate_lines()
    one = case.root / "one.jsonl"
    accepted = []
    for label, row in unusable_lines():
        if len(module.read_usage(usage_log(one, lines[:1], (row,)))) != 1:
            accepted.append(label)
    check(not accepted, f"read_usage takes unusable lines: {accepted}")
    one.unlink()

    log = usage_log(case.root / USAGE_LOG_NAME, lines,
                    tuple(row for _, row in unusable_lines()))
    read = module.read_usage(log)
    equal(len(read), len(lines), "usable lines of the log")
    want = estimate_text(
        token_rows(("0.32 (0.25 to 0.40)", "1.50 (1.00 to 2.00)", "0.01 (0.01 to 0.01)",
                    "no price", "no data", "0.03 (0.01 to 0.10)")),
        ESTIMATE_RUN_TOKENS, "no price, 5 of 6 stages", "gate-qga", "other",
        "US$ 3.50 (given, not measured)")
    prices = {model: tuple(Decimal(n) for n in amounts.split(","))
              for model, amounts in ESTIMATE_PRICES}
    equal(module.render_estimate(read, prices, Decimal("3.5")).rstrip("\n"), want,
          "render_estimate")
    # A count with more digits than the default decimal context still prints exactly.
    vast = 10 ** 40
    text = module.render_estimate([usage_line("spec", "zq-vast", 1, {ASTER: tokens(vast)})],
                                  prices, None)
    check(f"| spec | 1 | 0 | {vast} ({vast} to {vast}) |" in text, "a count of 41 digits")
    estimate_prints(case, "the whole log", log, want, ESTIMATE_PRICES, "--plain-run=3.5")

    # Without the invalid names every model has a price: the US$ sums show.
    priced = usage_log(case.root / USAGE_LOG_NAME, estimate_lines(invalid_models=False))
    rows = token_rows(("0.32 (0.25 to 0.40)", "1.50 (1.00 to 2.00)", "0.01 (0.01 to 0.01)",
                       "0.00 (0.00 to 0.00)", "no data", "0.03 (0.01 to 0.10)"))
    rows[3] = "gate-build|1|0|2000 (2000 to 2000)|0.00 (0.00 to 0.00)"
    # US$ from the unrounded sum 1.8656225, not from the rounded cells (1.86).
    estimate_prints(case, "every model priced", priced, estimate_text(
        rows, "1089401 (79502 to 3322300), 5 of 6 stages",
        "1.87 (1.27 to 2.51), 5 of 6 stages", "gate-qga", "none", "no data"), ESTIMATE_PRICES)

    nothing = usage_log(case.root / USAGE_LOG_NAME,
                        [usage_line("spec", "zq-odd", 9, {ASTER: tokens(5)}, method="ODD")])
    stages = ("spec", "implement", "fix-pass", "gate-build", "gate-qga", "coordinator")
    estimate_prints(case, "no stage with data", nothing, estimate_text(
        [f"{stage}|0|0|no data|no data" for stage in stages],
        "no data, 0 of 6 stages", "no data, 0 of 6 stages", ", ".join(stages), "none",
        "no data"), ())


def case_estimate_no_price(case: Case) -> None:
    log = usage_log(case.root / USAGE_LOG_NAME, estimate_lines())
    for what, prices, usd, unpriced in (
            ("no prices", (),
             ("no price", "no price", "no price", "no price", "no data", "no price"),
             f"{ASTER}, {BIRCH}, other"),
            ("one model priced", ESTIMATE_PRICES[:1],
             ("no price", "no price", "0.01 (0.01 to 0.01)", "no price", "no data",
              "0.03 (0.01 to 0.10)"),
             f"{BIRCH}, other")):
        estimate_prints(case, what, log, estimate_text(
            token_rows(usd), ESTIMATE_RUN_TOKENS, "no price, 5 of 6 stages", "gate-qga",
            unpriced, "no data"), prices)


def pipe_estimate(case: Case, pipe: Path, row: bytes) -> Done:
    """A pipe that holds a usable line: a harness that opens it gets the line and then the end,
    so the case fails and does not hang."""
    os.mkfifo(str(pipe))
    end = os.open(str(pipe), os.O_RDWR | os.O_NONBLOCK)
    os.write(end, row + b"\n")
    timer = threading.Timer(0.5, os.close, (end,))
    timer.start()
    try:
        return estimate_call(case, f"--usage={pipe}")
    finally:
        timer.cancel()
        timer.join()
        with contextlib.suppress(OSError):
            os.close(end)


def case_estimate_rejects(case: Case) -> None:
    row = usage_line("spec", "zq-alpha", 1, {ASTER: tokens(1)})
    good = f"--usage={usage_log(case.root / USAGE_LOG_NAME, [row])}"
    # The control: every row below is this call with one change. It also takes the limits.
    done = estimate_call(case, good, "--price=claude-zz7391=99999.9999,0,0.0001,00000",
                         "--plain-run=99999.99")
    check(done.code == 0, f"control: exit {done.code}, want 0: {last_line(done.err)}")

    def refused(what: str, done: Done, *typed: str) -> None:
        line = case.rejected(done, what)
        held = [text for text in (str(case.root), "zq-", "7391", *typed) if text in line]
        check(not held, f"{what}: the line holds a path or a typed value: {held}")

    (case.root / "zq-empty.jsonl").write_bytes(b"")
    (case.root / "zq-unusable.jsonl").write_bytes(b'not json\n{"v": 2}\n')
    (case.root / "zq-folder").mkdir()
    refused("no --usage", estimate_call(case))
    for name in ("zq-missing", "zq-folder", "zq-empty.jsonl", "zq-unusable.jsonl"):
        refused(f"--usage {name}", estimate_call(case, f"--usage={case.root / name}"))
    refused("--usage a pipe", pipe_estimate(case, case.root / "zq-pipe",
                                            json.dumps(row).encode("utf-8")))
    if os.geteuid() != 0:
        locked = usage_log(case.root / "zq-locked.jsonl", [row])
        locked.chmod(0)
        refused("--usage unreadable", estimate_call(case, f"--usage={locked}"))

    model = "claude-zz7391="
    for value in (
            "", "claude-zz7391", model, model + "1,2,3", model + "1,2,3,4,5", model + "1,2,3,",
            "Zz-7391=1,2,3,4", "other=7391,2,3,4", "=7391,2,3,4", model + "-7391,2,3,4",
            model + "1,2,3,-7391", model + "173910,2,3,4", model + "1.73912,2,3,4",
            model + "7391e2,2,3,4", model + "nan,2,3,4", model + " 7391,2,3,4",
            model + "7391,2,3,4\n"):
        refused(f"--price {value!r}", estimate_call(case, good, f"--price={value}"),
                "Zz-", "nan,")
    refused("--price twice for one model",
            estimate_call(case, good, f"--price={model}1,2,3,4", f"--price={model}1,2,3,4"))
    for value in ("", "0", "0.00", "-7391", "173910", "7.391", "7391e1", "abc7391", " 7391",
                  "7391\n"):
        refused(f"--plain-run {value!r}", estimate_call(case, good, f"--plain-run={value}"))


def case_run_asks_estimate(case: Case) -> None:
    done = case.run(max_spend=None)
    line = case.rejected(done, "run without --max-spend")
    check("bench.py estimate" in line, f"the line does not name bench.py estimate: {line}")
    check(not case.calls(), "the stub was called")
    check(not case.all_files(), "a file is in the results folder")
    case.nothing_left()


# -- seeded diffs through review (card O-13) ------------------------------------------------

def check_review_argv(call: Dict[str, Any], prompt: str, what: str) -> None:
    """The argv of a review run of the sample arm 5.4, exactly; `prompt` the text of `-p`."""
    want = ["-p", prompt, "--output-format", "stream-json", "--verbose",
            "--max-budget-usd", "1.50", "--stub-arg", "--plugin-dir"]
    argv = list(call["argv"])
    check(len(argv) == len(want) + 1,
          f"{what}: argv has {len(argv)} items, want {len(want) + 1}: {clip(str(argv))}")
    equal(argv[:-1], want, f"{what}: argv")
    equal(os.path.realpath(argv[-1]), os.path.realpath(str(Path(call["cwd"]).parent / "plugin")),
          f"{what}: --plugin-dir value")


def case_review_run(case: Case) -> None:
    """AC-1: `run --diff` calls the stub once per arm on branch `review` with two commits and an
    origin/main at the first; `-p` is the diff's prompt for `plain` and the arm's review_entry, a
    blank line and the prompt for `current`; the run folder holds nothing but the workspace, the
    stream and the plugin copy (no manifest, no base/ or after/, no hidden test, no backlog.md),
    and the diff's files are read, never changed; each result is `kind` `diff` with the caught ids
    of its finding lines and its false positives by hand, and the batch record names the diff id.
    The commits and the refs are read from the kept run folder, never from the result file."""
    bench = harness(case, "REVIEW_BRANCH", "_parser")
    equal(bench.REVIEW_BRANCH, "review", "REVIEW_BRANCH")
    # 5.1: --diffs-dir defaults to the diffs/ folder next to bench.py.
    parsed = bench._parser().parse_args(
        ["run", "--arm", "plain", "--diff", DIFF_ID, "--max-spend", "1"])
    equal(parsed.diffs_dir, str(case.bench.parent / "diffs"), "default --diffs-dir")
    diffs = case.diff()
    before = tree_hashes(diffs)
    prompt = (diffs / DIFF_ID / "prompt.md").read_text(encoding="utf-8")
    arms = case.arm()                                     # `plain`, and a `current` with an entry
    case.arm("current", review_entry=REVIEW_ENTRY)
    write(case.stub / "findings.txt",
          "A review of the diff.\nfinding: store.py:1\nfinding: store.py:99\n")

    def runs(arm_id: str, kept: bool) -> Tuple[Dict[str, Any], Done]:
        case.results = case.root / ("results-" + arm_id)
        extra = ("--keep-run-folder",) if kept else ()
        done = case.run("review", arm=arm_id, task=None, diff=DIFF_ID, diffs_dir=diffs,
                        arms_dir=arms, extra=extra)
        data = case.one_result(done)
        records = case.batch_files()
        equal(len(records), 1, f"{arm_id}: batch records")
        record = json.loads(records[0].read_text(encoding="utf-8"))
        equal(record["task"], DIFF_ID, f"{arm_id}: task of the batch record")
        return data, done

    plain, plain_done = runs("plain", True)
    current, current_done = runs("current", False)
    calls = case.calls()
    equal(len(calls), 2, "calls of the stub")             # the CLI starts at most once per run
    for call in calls:
        equal((call["branch"], call["commits"], call["subject"], call["status"]),
              ("review", "2", "review", ""),
              "branch, commits, last message and status of a review workspace")
        equal(call["tracked"], ["store.py"], "files of the review commit")
        equal(call["backlog"], None, "backlog.md of a review workspace")
        equal(call["config"], {"user.name": "bench", "user.email": "bench@example.invalid",
                               "commit.gpgsign": "false"}, "repository config")
        # The run folder outside the plugin copy: the stream and the after/ tree, nothing else.
        equal(sorted(name for name in call["files"] if not name.startswith("plugin/")),
              ["stream.jsonl", "workspace/store.py"], "files of the run folder")
    check_review_argv(calls[0], prompt, "plain")
    check_review_argv(calls[1], REVIEW_ENTRY + "\n\n" + prompt, "current")
    equal(calls[0]["files"].get("workspace/store.py"), sha(diffs / DIFF_ID / "after" / "store.py"),
          "workspace/store.py is the after/ file")
    for data in (plain, current):
        equal((data["kind"], data["task"], data["seeded_total"]), ("diff", DIFF_ID, 2),
              "kind, task, seeded_total of a review")
        equal((data["seeded_caught"], data["false_positives"]), (["t-total"], 1),
              "seeded_caught, false_positives of a review")
        equal((data["contamination"], data["deliverable"]), ("clean", None),
              "contamination, deliverable of a review")
        for key in ("hidden_total", "hidden_passed", "accepted", "deliverable", "fix_passes",
                    "route", "unit_status"):
            equal(data[key], None, f"{key} of a review")
    # The diff's files are read, never changed.
    equal(tree_hashes(diffs), before, "the files of the diff after the two runs")
    # The plain run kept its folder: the two commits and the refs of 5.2, read from the folder.
    kept = [line.partition("kept: ")[2] for line in plain_done.err.splitlines()
            if line.startswith("bench: run folder kept: ")]
    equal(len(kept), 1, "kept folders")
    workspace = Path(kept[0]) / "workspace"
    equal(git(workspace, "rev-list", "--count", "HEAD"), "2", "commits of the kept workspace")
    equal(git(workspace, "symbolic-ref", "--short", "HEAD"), "review", "branch of the kept folder")
    equal(git(workspace, "log", "--format=%s"), "review\nbase", "messages of the two commits")
    first = git(workspace, "rev-parse", "HEAD~1")
    equal((git(workspace, "rev-parse", "main"), git(workspace, "rev-parse", "refs/heads/review")),
          (first, git(workspace, "rev-parse", "HEAD")),
          "main at the first commit, review at the second")
    equal(git(workspace, "rev-parse", "refs/remotes/origin/main"), first,
          "origin/main at the first commit")
    equal(git(workspace, "for-each-ref", "--format=%(refname) %(symref)",
               "refs/remotes/origin/HEAD").strip(),
          "refs/remotes/origin/HEAD refs/remotes/origin/main", "origin/HEAD")
    equal(git(workspace, "remote"), "", "remotes of the kept workspace")
    equal(git(workspace, "show", "HEAD:store.py"),
          (diffs / DIFF_ID / "after" / "store.py").read_text(encoding="utf-8").strip(),
          "the review commit holds after/")
    equal(git(workspace, "show", "HEAD~1:store.py"),
          (diffs / DIFF_ID / "base" / "store.py").read_text(encoding="utf-8").strip(),
          "the base commit holds base/")
    shutil.rmtree(str(Path(kept[0])))
    case.nothing_left()


def _one_finding_stream(text: str) -> bytes:
    return (json.dumps({"type": "system", "subtype": "init"}) + "\n"
            + json.dumps({"type": "result", "result": text}) + "\n").encode("utf-8")


def case_findings_table(case: Case) -> None:
    """AC-2: `read_findings` reads the `finding:` lines of the session's final message and
    `match_findings` catches a line inside its range at both ends, counts a finding given twice
    and two findings in one range once, and calls everything else a false positive."""
    bench = harness(case, "SeededLine", "Diff", "read_findings", "match_findings",
                    "FINDINGS_MAX")
    lines = [bench.SeededLine("f-a", "store.py", 1, 2, 1),
             bench.SeededLine("f-b", "store.py", 4, 4, 2),
             bench.SeededLine("f-c", "store.py", 9, 9, 3)]
    diff = bench.Diff("sample-diff", "prompt", tuple(lines), Path("unused"))
    clean_diff = bench.Diff("clean", "prompt", (), Path("unused"))
    stream = case.root / "stream.jsonl"

    def read(text: Optional[str]) -> Optional[List[Tuple[str, int]]]:
        """read_findings on a stream whose final message is `text`; None means not reviewed."""
        if text is None:
            return bench.read_findings(case.root / "nosuch-stream.jsonl")
        stream.write_bytes(_one_finding_stream(text))
        return bench.read_findings(stream)

    wrong: List[str] = []
    for what, text, want in (
            ("finding at the start of a range", "finding: store.py:1", [("store.py", 1)]),
            ("finding at the end of a range", "finding: store.py:2", [("store.py", 2)]),
            ("a finding on a single line", "finding: store.py:4", [("store.py", 4)]),
            ("a leading ./ is stripped", "finding: ./store.py:1", [("store.py", 1)]),
            ("leading zeros in the line", "finding: store.py:007", [("store.py", 7)]),
            ("a path with a colon", "finding: a:b.py:4", [("a:b.py", 4)]),
            ("finding: none", "finding: none", []),
            ("prose around findings", "See the store.\nfinding: store.py:4\n",
             [("store.py", 4)]),
            ("a clean file, no finding", "no finding line here", None)):
        got = read(text)
        if got != want or type(got) is not type(want):
            wrong.append(f"{what}: {got!r}, want {want!r}")
    # A final message with \r\n line ends reads like one with \n.
    stream.write_bytes(_one_finding_stream("finding: store.py:4\nfinding: store.py:9\n")
                       .replace(b"\n", b"\r\n"))
    equal(bench.read_findings(stream), [("store.py", 4), ("store.py", 9)],
          "crlf line ends read like lf")
    # Not reviewed (None): unreadable, no final message, a malformed finding, or too many.
    stream.write_bytes(b"{\n")                          # not a readable result stream
    check(bench.read_findings(stream) is None, "a stream that cannot be read")
    stream.write_bytes(b'{"type": "assistant", "text": "x"}\n')    # no result event
    check(bench.read_findings(stream) is None, "no final result event")
    stream.write_bytes(b'{"type": "result", "total_cost_usd": 0.1}\n')   # result is not a string
    check(bench.read_findings(stream) is None, "the result text is not a string")
    for what, text in (
            ("prose with no finding line", "just a prose note"),
            ("a finding without a number", "finding: store.py"),
            ("text after the number", "finding: store.py:4 more"),
            ("no space after the colon", "finding:store.py:4"),
            ("finding: none next to a finding", "finding: none\nfinding: store.py:4"),
            ("an empty path", "finding: :4"),
            ("a leading-space path", "finding:  store.py:4"),
            ("a trailing-space path", "finding: store.py :4"),
            ("an absolute path", "finding: /root/store.py:4"),
            ("a backslash", "finding: a\\b.py:4"),
            ("a NUL byte", "finding: st\0re.py:4"),
            ("a .. segment", "finding: ../store.py:4"),
            ("line 0", "finding: store.py:0"),
            ("line of 10 digits", "finding: store.py:1234567890")):
        if read(text) is not None:
            wrong.append(f"{what}: read as reviewed")
    too_many = "".join("finding: store.py:%d\n" % n for n in range(bench.FINDINGS_MAX + 1))
    stream.write_bytes(_one_finding_stream(too_many))
    if bench.read_findings(stream) is not None:
        wrong.append("more than FINDINGS_MAX findings are read")
    # FINDINGS_MAX findings is the bound: read, as a list of that length and nothing else.
    at_bound = "".join("finding: store.py:%d\n" % n for n in range(1, bench.FINDINGS_MAX + 1))
    stream.write_bytes(_one_finding_stream(at_bound))
    got = bench.read_findings(stream)
    if not isinstance(got, list) or len(got) != bench.FINDINGS_MAX:
        wrong.append(f"FINDINGS_MAX findings: {type(got).__name__} of {len(got or [])}")
    elif got[:2] != [("store.py", 1), ("store.py", 2)]:
        wrong.append(f"the first findings of the bound: {got[:2]!r}")
    # The final message is the result of the LAST result event of the stream (5.2), and it must
    # be a string.
    def events(*texts: object) -> bytes:
        return "".join(json.dumps({"type": "result", "result": text}) + "\n"
                       for text in texts).encode("utf-8")

    stream.write_bytes(events("finding: store.py:4", "finding: none"))
    if bench.read_findings(stream) != []:
        wrong.append("the last result event does not give the findings")
    stream.write_bytes(events("finding: none", "finding: store.py:4"))
    if bench.read_findings(stream) != [("store.py", 4)]:
        wrong.append("an earlier result event gives the findings")
    stream.write_bytes(events("finding: store.py:4", {"text": "finding: store.py:9"}))
    if bench.read_findings(stream) is not None:
        wrong.append("a last result event that is not a string is read")
    # A line that does not start with `finding: ` is ignored, whatever it holds.
    stream.write_bytes(_one_finding_stream("see finding: store.py:4\nfinding: store.py:9"))
    if bench.read_findings(stream) != [("store.py", 9)]:
        wrong.append("a prose line with the prefix inside is a finding")
    # The lines are what str.splitlines() returns: a form feed ends a line too.
    stream.write_bytes(_one_finding_stream("finding: store.py:4\f" + "finding: store.py:9"))
    if bench.read_findings(stream) != [("store.py", 4), ("store.py", 9)]:
        wrong.append("a form feed does not end a finding line")
    for what, text in (
            ("finding: none with a trailing space", "finding: none "),
            ("finding: noneX", "finding: noneX"),
            ("a finding line that starts with a space", "  finding: store.py:4"),
            ("an upper-case prefix", "Finding: store.py:4")):
        if read(text) is not None:
            wrong.append(f"{what}: read as reviewed")
    # Match: a finding catches its line once, at both ends too, and every one that catches none
    # is a false positive; a finding given twice and two findings in one range count once.
    equal(bench.match_findings(
        diff, [("store.py", 1), ("store.py", 2), ("store.py", 3), ("other.py", 1),
               ("store.py", 9)]),
        (("f-a", "f-c"), 2), "caught at both ends, and the rest are false positives")
    equal(bench.match_findings(diff, [("store.py", 1), ("store.py", 2)]), (("f-a",), 0),
          "two findings in one range count once")
    equal(bench.match_findings(diff, [("other.py", 5), ("other.py", 5)]), ((), 1),
          "a repeated false positive counts once")
    equal(bench.match_findings(clean_diff, [("store.py", 1), ("other.py", 2)]), ((), 2),
          "a clean diff makes every finding a false positive")
    # The caught ids are sorted, not in the order of the findings, and the call changes nothing.
    findings = [("store.py", 9), ("store.py", 4), ("other.py", 1), ("store.py", 1)]
    equal(bench.match_findings(diff, findings), (("f-a", "f-b", "f-c"), 1),
          "the caught ids are sorted")
    equal(findings, [("store.py", 9), ("store.py", 4), ("other.py", 1), ("store.py", 1)],
          "match_findings changed the findings")
    equal(bench.match_findings(diff, findings), bench.match_findings(diff, list(findings)),
          "match_findings is pure")
    equal(bench.match_findings(diff, []), ((), 0), "no finding catches nothing")
    check(not wrong, f"{len(wrong)} rows differ: " + "; ".join(wrong[:3]))


def case_reject_diff(case: Case) -> None:
    """AC-3: `load_diff` refuses every rule of 5.1 with the message of that rule and leaves the
    diff as it was; `run --diff` refuses a broken diff, a bad id, the two targets or none, an arm
    with an entry and no review_entry, and a diff whose workspace cannot be prepared, each before
    the CLI starts with one line that names its rule. The case holds a control that reaches the
    session, so it is red while `--diff` does not exist and not green by refusing everything."""
    bench = harness(case, "load_diff", "Diff", "BenchError", "DIFF_LINES_MAX", "DIFF_MAX_BYTES")
    equal((bench.DIFF_LINES_MAX, bench.DIFF_MAX_BYTES), (50, 1048576), "the bounds of 5.1")
    marker = case.root / "session-start"
    script = case.patched(REACHED.format(marker=str(marker)))
    valid = case.diff()
    before = tree_hashes(valid)

    def fresh(what: str) -> Tuple[Path, Path]:
        """A fresh diffs folder holding a copy of the sample diff under DIFF_ID: returns (the
        diffs folder, the folder of the diff)."""
        folder = case.root / ("broken-" + "".join(ch for ch in what if ch.isalnum())
                              + "-" + DIFF_ID)
        shutil.copytree(str(valid / DIFF_ID), str(folder / DIFF_ID))
        return folder, folder / DIFF_ID

    def put_json(target: Path, **changes: Any) -> None:
        data = json.loads((target / "diff.json").read_text(encoding="utf-8"))
        data.update(changes)
        write(target / "diff.json", json.dumps(data))

    def line(**changes: Any) -> Dict[str, Any]:
        return dict({"id": "f-a", "file": "store.py", "from": 1, "to": 1, "pass": 1}, **changes)

    def oversize(path: Path) -> None:
        """A file of DIFF_MAX_BYTES + 1 bytes, written in chunks, never read whole by the case."""
        with path.open("wb") as handle:
            for _ in range(4):
                handle.write(b"x" * 262144)
            handle.write(b"y")

    # -- load_diff, in-process: each rule refuses with its own message, read-only ----------------
    KEYS = "diff.json: the line ids must be valid ids, different from each other and from the diff id"
    PATH = "diff.json: a line file must be a relative path without a '..' segment"
    RANGE = "diff.json: a line range must be 1 to the number of lines of its file"
    PASS = "diff.json: a pass must be an integer from 1 to 6, or the gate pass"
    PROMPT_BYTES = "diff prompt.md must have 1 to 65536 bytes"
    PROMPT_DASH = "diff prompt.md must not start with '-' or hold a NUL byte"
    PROMPT_NAMES = "diff prompt.md names the diff id or a line id"
    FOLDERS = "the diff must have base/ and after/ folders"
    ONE_FILE = "base/ and after/ must each have at least one file"
    NAMED = "a path of the diff names the diff id or a line id"
    rows: List[Tuple[str, str, Callable[[Path], None]]] = [
        ("diff.json that is not JSON", "diff.json cannot be read as UTF-8 JSON",
         lambda d: write(d / "diff.json", "{")),
        ("diff.json with an extra key",
         "diff.json does not have exactly the keys version, id, lines",
         lambda d: put_json(d, note="x")),
        ("version 2", "diff.json: version must be 1", lambda d: put_json(d, version=2)),
        ("diff id not the folder name", "diff.json: id must equal the folder name",
         lambda d: put_json(d, id="other")),
        ("51 lines", "diff.json: lines must be 0 to 50 objects",
         lambda d: put_json(d, lines=[line(id="f-%d" % n) for n in range(51)])),
        ("a line with an extra key",
         "diff.json: a line must have exactly the keys id, file, from, to and pass",
         lambda d: put_json(d, lines=[line(note="x")])),
        ("a line id that is no id", KEYS, lambda d: put_json(d, lines=[line(id="Bad")])),
        ("a line id equal to the diff id", KEYS, lambda d: put_json(d, lines=[line(id=DIFF_ID)])),
        ("two lines with one id", KEYS, lambda d: put_json(d, lines=[line(), line()])),
        ("a line file that is absolute", PATH,
         lambda d: put_json(d, lines=[line(file="/store.py")])),
        ("a line file with a .. segment", PATH,
         lambda d: put_json(d, lines=[line(file="../store.py")])),
        ("a line file with a backslash", PATH, lambda d: put_json(d, lines=[line(file="a\\b.py")])),
        ("a line file that is empty", PATH, lambda d: put_json(d, lines=[line(file="")])),
        ("a line range from 0", RANGE, lambda d: put_json(d, lines=[line(**{"from": 0})])),
        ("a line range that ends before it starts", RANGE,
         lambda d: put_json(d, lines=[line(**{"from": 2, "to": 1})])),
        ("a pass of 9", PASS, lambda d: put_json(d, lines=[line(**{"pass": 9})])),
        ("a pass that is text", PASS, lambda d: put_json(d, lines=[line(**{"pass": "1"})])),
        ("a pass that is true", PASS, lambda d: put_json(d, lines=[line(**{"pass": True})])),
        ("prompt.md that is empty", PROMPT_BYTES, lambda d: write(d / "prompt.md", "")),
        ("prompt.md over 65536 bytes", PROMPT_BYTES,
         lambda d: write(d / "prompt.md", "a" * 65537)),
        ("prompt.md not UTF-8", "diff prompt.md cannot be read as UTF-8",
         lambda d: (d / "prompt.md").write_bytes(b"\xff\n")),
        ("prompt.md with a NUL byte", PROMPT_DASH, lambda d: write(d / "prompt.md", "x\0y\n")),
        ("prompt.md that starts with -", PROMPT_DASH, lambda d: write(d / "prompt.md", "-x\n")),
        ("prompt.md that names the diff id", PROMPT_NAMES,
         lambda d: write(d / "prompt.md", "Review %s.\n" % DIFF_ID)),
        ("prompt.md that names a line id", PROMPT_NAMES,
         lambda d: write(d / "prompt.md", "Line t-total is wrong.\n")),
        ("base/ missing", FOLDERS, lambda d: shutil.rmtree(str(d / "base"))),
        ("after/ missing", FOLDERS, lambda d: shutil.rmtree(str(d / "after"))),
        ("base/ with no file", ONE_FILE, lambda d: (d / "base" / "store.py").unlink()),
        ("after/ with no file", ONE_FILE, lambda d: (d / "after" / "store.py").unlink()),
        ("after/ equal to base/", "after/ must differ from base/ in at least one file",
         lambda d: shutil.copyfile(str(d / "base" / "store.py"), str(d / "after" / "store.py"))),
        ("a line's file not in after/",
         "diff.json: a line file must be a regular file of after/",
         lambda d: put_json(d, lines=[line(file="nope.py")])),
        ("a line range beyond the lines of its file",
         "diff.json: a line range is beyond the lines of its file",
         lambda d: put_json(d, lines=[line(**{"from": 50, "to": 50})])),
        ("a line not on a changed line",
         "diff.json: a line range must lie inside one changed block of its file",
         lambda d: put_json(d, lines=[line(id="f-x", **{"from": 3, "to": 3})])),
        ("two lines that overlap", "diff.json: two lines of one file must not overlap",
         lambda d: put_json(d, lines=[line(**{"from": 1, "to": 2}),
                                      line(id="f-b", **{"from": 2, "to": 2, "pass": 2})])),
        ("a path of after/ that names the diff id", NAMED,
         lambda d: write(d / "after" / (DIFF_ID + ".py"), "x = 1\n")),
        ("a path of base/ that names a line id", NAMED,
         lambda d: write(d / "base" / "t-total.py", "x = 1\n")),
        ("a file of after/ that names a line id",
         "a file of the diff names the diff id or a line id",
         lambda d: write(d / "after" / "other.py", "# t-total\n")),
        ("a file of base/ that names the diff id",
         "a file of the diff names the diff id or a line id",
         lambda d: write(d / "base" / "other.py", "# %s\n" % DIFF_ID)),
        ("a file of after/ over the bound", "a file of the diff is over 1048576 bytes",
         lambda d: oversize(d / "after" / "big.txt")),
    ]
    wrong: List[str] = []
    for what, message, mutator in rows:
        folder, target = fresh(what)
        mutator(target)
        changed = tree_hashes(target)
        try:
            bench.load_diff(folder, DIFF_ID)
        except bench.BenchError as error:
            got = str(error)
        except Exception as error:
            wrong.append(f"{what}: raised {type(error).__name__}: {error}")
            continue
        else:
            wrong.append(f"{what}: accepted")
            continue
        if got != message:
            wrong.append(f"{what}: {got!r}, want {message!r}")
        if tree_hashes(target) != changed:
            wrong.append(f"{what}: load_diff changed the diff")
        shutil.rmtree(str(folder))
    if os.geteuid() != 0:                  # root reads any file: this row cannot be made here
        folder, target = fresh("a file that cannot be read")
        write(target / "base" / "only-base.py", "x = 1\n")
        (target / "base" / "only-base.py").chmod(0)
        got: Optional[str] = None
        try:
            bench.load_diff(folder, DIFF_ID)
            wrong.append("a file that cannot be read: accepted")
        except bench.BenchError as error:
            got = str(error)
        except Exception as error:
            wrong.append(f"a file that cannot be read: raised {type(error).__name__}: {error}")
        if got is not None and got != "a file of the diff cannot be read":
            wrong.append(f"a file that cannot be read: {got!r}")
        (target / "base" / "only-base.py").chmod(0o644)
        shutil.rmtree(str(folder))
    check(not wrong, f"{len(wrong)} rows differ: " + "; ".join(wrong[:3]))
    # The valid diff is accepted, and reading it changes nothing.
    loaded = bench.load_diff(valid, DIFF_ID)
    equal([seeded.id for seeded in loaded.lines], ["t-total", "t-product"], "the valid diff")
    equal(tree_hashes(valid), before, "load_diff changed the valid diff")

    # -- bench.py run: refused before the CLI starts, one line each ----------------------------

    def reached(**options: Any) -> Tuple[bool, Done]:
        if marker.exists():
            marker.unlink()
        done = case.run(bench=script, **options)
        return marker.exists(), done

    def refuses(what: str, message: str, **options: Any) -> None:
        started, done = reached(**options)
        check(not started, f"{what}: the session would start")
        line = case.rejected(done, what)
        equal(line, "bench: " + message, f"{what}: stderr line")
        check(not case.calls() and not case.all_files(), f"{what}: a call or a result file")
        case.nothing_left()

    # The control: a valid diff reaches the session (the patch starts none and leaves the mark).
    started, done = reached(task=None, diff=DIFF_ID, diffs_dir=valid)
    check(started, f"a valid diff does not reach the session: {last_line(done.err)}")
    check(not case.calls() and not case.all_files(), "the control: a call or a result file")
    case.nothing_left()
    # A file of `base/` over DIFF_MAX_BYTES, written in chunks, never read whole by the case.
    folder, target = fresh("oversize base")
    oversize(target / "base" / "store.py")
    refuses("a base/ file over the bound", "a file of the diff is over 1048576 bytes",
            task=None, diff=DIFF_ID, diffs_dir=folder)
    shutil.rmtree(str(folder))
    folder, target = fresh("oversize after")
    oversize(target / "after" / "store.py")
    refuses("an after/ file over the bound", "a file of the diff is over 1048576 bytes",
            task=None, diff=DIFF_ID, diffs_dir=folder)
    shutil.rmtree(str(folder))
    folder, target = fresh("off the changed lines")
    put_json(target, lines=[line(id="f-x", **{"from": 3, "to": 3})])
    refuses("a line not on a changed line",
            "diff.json: a line range must lie inside one changed block of its file",
            task=None, diff=DIFF_ID, diffs_dir=folder)
    shutil.rmtree(str(folder))
    # D-44 rejects these inputs in load_diff, before they can exercise copy/git failures.
    # The after/ fixture below still exercises an actual copy failure under the new contract.
    folder, target = fresh("base with a broken link")
    os.symlink(str(case.root / "no-such-target"), str(target / "base" / "link.py"))
    errors = review_refusal_errors(case, folder, "symbolic")
    check(not errors, "base/ with a broken link: " + "; ".join(errors))
    shutil.rmtree(str(folder))
    folder, target = fresh("base with a .git file")
    write(target / "base" / ".git", "this is no git folder\n")
    errors = review_refusal_errors(case, folder, ".git")
    check(not errors, "base/ with a .git file: " + "; ".join(errors))
    shutil.rmtree(str(folder))
    folder, target = fresh("after copy fails")
    (target / "after" / "store.py").unlink()
    (target / "after" / "store.py").mkdir()
    write(target / "after" / "other.py", "y = 2\n")
    put_json(target, lines=[])
    refuses("a file of base/ that is a folder in after/", "the diff's after/ folder cannot be copied",
            task=None, diff=DIFF_ID, diffs_dir=folder)
    shutil.rmtree(str(folder))
    # The options and the arm: --diff is an id that exists, alone, and needs a review_entry.
    arms = case.arm("plain", entry=ENTRY, review_entry=None)
    refuses("a diff with an arm that has entry and no review_entry",
            "this arm needs a review_entry to review a diff", arm="plain", task=None,
            diff=DIFF_ID, diffs_dir=valid, arms_dir=arms)
    for bad in ("../diffs/" + DIFF_ID, "Bad", ""):
        refuses(f"--diff {bad!r}", "--diff is not a valid id", task=None, diff=bad,
                diffs_dir=valid)
    refuses("unknown diff", "unknown diff nope", task=None, diff="nope", diffs_dir=valid)
    refuses("--diff with --task", "argument --diff: not allowed with argument --task",
            task=TASK_ID, diff=DIFF_ID, diffs_dir=valid)
    refuses("neither --task nor --diff", "one of the arguments --task --diff is required", task=None)
    equal(tree_hashes(valid), before, "the valid diff after the refusals")


def parsed_result_message(bench: Any, result: Dict[str, Any]) -> Optional[str]:
    """None when `result` is accepted by bench.parse_result, else the message (the exception type
    when it is not a BenchError)."""
    try:
        bench.parse_result(json.dumps(result).encode("utf-8"), result["run"])
    except bench.BenchError as error:
        return str(error)
    except Exception as error:
        return type(error).__name__
    return None


def case_result_review_values(case: Case) -> None:
    """AC-4: `parse_result` (and so `report`) refuses the review keys of 5.2, naming the key and
    never its value; a `kind task` result keeps the delivery rules with the three seeded keys null
    and a `kind diff` result has the delivery keys null."""
    bench = harness(case, "parse_result", "FINDINGS_MAX", "DIFF_LINES_MAX")
    result = make_review_result("20260101T000000Z-000000aa", "sample-diff", 2, ("a",), 0)
    check(parsed_result_message(bench, result) is None, "a good review result is refused")

    def refused(what: str, key: str, changes: Dict[str, Any]) -> None:
        message = parsed_result_message(bench, dict(result, **changes))
        check(message is not None, f"{what}: accepted")
        check(key in message, f"{what}: the message does not name {key}: {message}")
        value = changes.get(key)
        text = "" if value is None else repr(value).replace("'", "")
        if len(text) >= 3:                 # a shorter text is part of any message
            check(text not in message, f"{what}: the message holds the value")

    for what, key, changes in (
            ("seeded_total -1", "seeded_total", {"seeded_total": -1}),
            ("seeded_total DIFF_LINES_MAX + 1", "seeded_total", {"seeded_total": 51}),
            ("seeded_total a text", "seeded_total", {"seeded_total": "6"}),
            ("seeded_total true", "seeded_total", {"seeded_total": True}),
            ("seeded_total a float", "seeded_total", {"seeded_total": 2.0}),
            ("seeded_total null", "seeded_total", {"seeded_total": None}),
            ("caught a bad id", "seeded_caught", {"seeded_caught": ["x y"]}),
            ("caught an id in upper case", "seeded_caught", {"seeded_caught": ["Bad"]}),
            ("caught an empty id", "seeded_caught", {"seeded_caught": [""]}),
            ("caught a number", "seeded_caught", {"seeded_caught": [1]}),
            ("caught as text", "seeded_caught", {"seeded_caught": "a"}),
            ("caught twice", "seeded_caught", {"seeded_caught": ["a", "a"]}),
            ("caught longer than total", "seeded_caught",
             {"seeded_caught": ["a", "b"], "seeded_total": 1}),
            ("caught without false_positives", "false_positives",
             {"seeded_caught": ["a"], "false_positives": None}),
            ("false_positives -1", "false_positives", {"false_positives": -1}),
            ("false_positives over the bound", "false_positives",
             {"false_positives": bench.FINDINGS_MAX + 1}),
            ("false_positives a fraction", "false_positives", {"false_positives": 1.5}),
            ("false_positives true", "false_positives", {"false_positives": True}),
            ("false_positives a text", "false_positives", {"false_positives": "0"}),
            ("caught none with a false_positives", "seeded_caught",
             {"seeded_caught": None, "false_positives": 0}),
            ("task that is no id", "task", {"task": "../x"})):
        refused(what, key, changes)
    # A key of the table that is missing: named like a bad value.
    for key in ("kind", "seeded_total", "seeded_caught", "false_positives"):
        missing = dict(result)
        del missing[key]
        message = parsed_result_message(bench, missing)
        check(message == "missing key " + key, f"a result without {key}: {message}")
    # The bounds themselves are accepted: 0 and DIFF_LINES_MAX seeded lines, nothing caught.
    many = tuple("l-%d" % n for n in range(bench.DIFF_LINES_MAX))
    for what, data in (
            ("no seeded line, reviewed", make_review_result(FIRST_RUN, "sample-diff", 0, (), 0)),
            ("no seeded line, not reviewed",
             make_review_result(FIRST_RUN, "sample-diff", 0, None, None)),
            ("DIFF_LINES_MAX seeded lines, all caught",
             make_review_result(FIRST_RUN, "sample-diff", bench.DIFF_LINES_MAX, many, 0)),
            ("DIFF_LINES_MAX seeded lines, not reviewed",
             make_review_result(FIRST_RUN, "sample-diff", bench.DIFF_LINES_MAX, None, None)),
            ("FINDINGS_MAX false positives",
             make_review_result(FIRST_RUN, "sample-diff", 2, ("a",), bench.FINDINGS_MAX))):
        check(parsed_result_message(bench, data) is None, f"{what}: refused")
    # The delivery keys of a `kind diff` result must be null.
    for key in ("hidden_total", "hidden_passed", "accepted", "deliverable", "fix_passes",
                "route", "unit_status"):
        message = parsed_result_message(bench, dict(result, **{key: 1}))
        check(message is not None and key in message, f"{key} of a diff result: {message}")
    # `kind` must be `task` or `diff`.
    message = parsed_result_message(bench, dict(result, kind="review"))
    check(message is not None and "kind" in message, f"kind review: {message}")
    # A `kind task` result keeps the delivery rules, its three seeded keys null.
    check(parsed_result_message(bench, make_result(FIRST_RUN)) is None,
          "a kind task result is refused")
    for key, changes in (("seeded_total", {"seeded_total": 1}),
                         ("seeded_caught", {"seeded_caught": []}),
                         ("false_positives", {"false_positives": 0})):
        message = parsed_result_message(bench, make_result(FIRST_RUN, **changes))
        check(message is not None and key in message,
              f"a kind task result with {key}: {message}")
    # The new options are refused before a run, and `report` refuses a bad review figure.
    write(case.results / (FIRST_RUN + ".json"),
          json.dumps(make_review_result(FIRST_RUN, "sample-diff", -1, None, None)))
    out = case.root / "report.md"
    line = case.rejected(case.report(out), "a result file with a review figure")
    check("seeded_total" in line and "-1" not in line and str(case.root) not in line,
          f"the message of report: {line}")
    check(not out.exists(), "a report was written")


def _review_result(run: str, arm: str, seeded_total: int, caught: Optional[Tuple[str, ...]],
                   fp: Optional[int], contamination: str = "clean") -> Dict[str, Any]:
    return make_review_result(run, "sample-diff", seeded_total, caught, fp, arm=arm,
                              contamination=contamination)


def case_review_report(case: Case) -> None:
    """AC-5: `report` over two deliveries and two reviews of `current`, one delivery and two
    reviews of `plain` (one review contaminated), and a not-reviewed review of `variant`: every
    run is one row, the Arms section holds the delivery figures over the delivery results with the
    verdicts of 5.1 (`baseline` for `current`, `n/a` for the other arms), the Reviews section
    follows with the figures computed by hand, and a report without a review result has no Reviews
    section."""
    delivery = {"contamination": "clean", "deliverable": "workspace", "hidden_passed": 2,
                "accepted": True, "fix_passes": 1, "route": "SDD", "unit_status": "in-review"}
    plain_delivery = {"contamination": "clean", "deliverable": "workspace", "hidden_passed": 2,
                      "accepted": True, "fix_passes": None, "route": None, "unit_status": None}
    results = [
        _review_result("20260101T000000Z-000000a1", "current", 3, ("c1", "c2"), 1),
        dict(make_result("20260102T000000Z-000000a2", arm="current", cost_usd=0.50, wall_s=9.0,
                         **delivery)),
        dict(make_result("20260103T000000Z-000000a3", arm="current", cost_usd=0.30, wall_s=11.0,
                         **delivery)),
        _review_result("20260104T000000Z-000000a4", "current", 3, None, None),
        dict(make_result("20260105T000000Z-000000a5", arm="plain", cost_usd=1.20, wall_s=14.0,
                         **plain_delivery)),
        _review_result("20260106T000000Z-000000a6", "plain", 2, ("p1",), 2),
        _review_result("20260107T000000Z-000000a7", "plain", 2, ("p1",), 0,
                       contamination="contaminated"),
        _review_result("20260108T000000Z-000000a8", "variant", 3, None, None),
        # A review result whose contamination is not checked counts like a delivery's: not.
        _review_result("20260109T000000Z-000000a9", "plain", 2, ("p1",), 1,
                       contamination="not checked"),
    ]
    for result in results:
        write(case.results / (result["run"] + ".json"), json.dumps(result))
    out = case.root / "review-report.md"
    done = case.report(out)
    equal(done.code, 0, f"report exit {done.code}, want 0: {last_line(done.err)}")
    lines = out.read_text(encoding="utf-8").rstrip("\n").split("\n")
    # Every run is one row, the review rows with `seeded ...` / `not reviewed` and `n/a`; the
    # counts line counts every result by its Counted cell.
    equal(run_rows(lines), sorted(run_row(result) for result in results), "run rows")
    equal(lines[3], "- Runs: 9 (counted: 7; not checked: 1; contaminated: 1)", "Runs line")
    check(not any(line.startswith("No run counts yet") for line in lines),
          "the report says that no run counts yet")
    task_results = [result for result in results if result["kind"] == "task"]
    arms = ["## Arms", "", "- Reference: current", "", ARMS_HEAD, ARMS_RULE,
            *arms_rows(task_results)]
    equal(lines[lines.index("## Arms"):len(arms) + lines.index("## Arms")], arms,
          "Arms section over the delivery results only")
    checkout = lines[lines.index("## Arms") + len(arms):]
    equal(checkout, [
        "", "## Reviews", "", "| Arm | Review runs | Seeded caught | False positives |",
        "|---|---|---|---|",
        "| current | 2, 1 not reviewed | 2/3 | 1 |",
        "| plain | 1 of 3 | 1/2 | 2 |",
        "| variant | 1, 1 not reviewed | no data | no data |",
    ], "Reviews section")
    # A report without a review result has no Reviews section; `No run counts yet` (5.5) stays
    # only while every result is a `kind task` delivery with both not checked, and one review
    # result of any contamination ends it.
    second = case.root / "no-reviews"
    second.mkdir()
    write(second / (FIRST_RUN + ".json"), json.dumps(make_result(FIRST_RUN)))
    alone = report_lines_from(case, second, 1)
    check(any(line.startswith("No run counts yet") for line in alone),
          "the report of one not-checked delivery does not say that no run counts yet")
    check("## Reviews" not in alone and "## Arms" in alone,
          "a report without a review result has a Reviews section")
    write(second / (SECOND_RUN + ".json"), json.dumps(
        _review_result(SECOND_RUN, "plain", 2, None, None, contamination="not checked")))
    mixed = report_lines_from(case, second, 2, "mixed.md")
    check(not any(line.startswith("No run counts yet") for line in mixed),
          "a report with a review result says that no run counts yet")
    equal(mixed[mixed.index("## Reviews"):], [
        "## Reviews", "", "| Arm | Review runs | Seeded caught | False positives |",
        "|---|---|---|---|",
        "| plain | 0 of 1 | no data | no data |",
    ], "Reviews section over one not-checked review")


def report_lines_from(case: Case, results_dir: Path, runs: int, name: str = "lines.md") -> List[str]:
    out = case.root / name
    done = case.report(out, results_dir)
    check(done.code == 0, f"report exit {done.code}, want 0: {last_line(done.err)}")
    equal(done.out, f"report: {runs} run(s)\n", "stdout")
    return out.read_text(encoding="utf-8").rstrip("\n").split("\n")


def case_diff_lines(case: Case) -> None:
    """diff-lines (5.1): `changed_lines` returns the changed blocks of `after` against `base`,
    pure, disjoint and in the order of the lines; `load_diff` accepts the sample diff under every
    rule of 5.1, read-only, and returns the validated lines only, as seeded lines that lie on the
    changed lines; a file that base/ lacks is one changed block; a diff with no line and a line
    of the gate pass are accepted."""
    bench = harness(case, "changed_lines", "load_diff", "Diff", "SeededLine", "REVIEW_PASSES",
                    "GATE_PASS")
    equal((bench.REVIEW_PASSES, bench.GATE_PASS), ((1, 2, 3, 4, 5, 6), "gate"),
          "REVIEW_PASSES, GATE_PASS")

    def blocks(base: str, after: str) -> Tuple[Tuple[int, int], ...]:
        return bench.changed_lines(base.splitlines(), after.splitlines())

    equal(blocks("TOTAL = 0\nPRODUCT = 1\na = 1\n", "TOTAL = 100\nPRODUCT = 2\na = 1\n"),
          ((1, 2),), "the two changed lines are one contiguous block")
    equal(blocks("a = 1\n", "a = 1\n"), (), "no change, no block")
    equal(blocks("", "x\n"), ((1, 1),), "a file the base lacks")
    equal(blocks("x\n", ""), (), "a file the after lacks")
    equal(blocks("a\nb\nc\n", "1\n2\n"), ((1, 2),), "a full replacement")
    equal(blocks("a\nb\nc\n", "a\nc\n"), (), "a deleted line gives no block of after/")
    equal(blocks("a\nb\nc\nd\ne\n", "a\nX\nc\nd\nY\ne\n"), ((2, 2), (5, 5)),
          "a replacement and an insertion: two blocks in the order of the lines")
    equal(blocks("a\nb\n", "a\nb\nc\n"), ((3, 3),), "a line added at the end")
    # Pure; every block within the lines of `after`, disjoint and in order.
    pairs = [("a\nb\nc\nd\ne\nf\n", "A\nb\nc\nD\ne\nf\nG\n"),
             ("1\n2\n3\n", "3\n2\n1\n"), ("x\nx\nx\nx\n", "x\nx\n"),
             ("a\n", "a\na\na\nb\n"), ("", ""), ("a\nb\n", "")]
    for base, after in pairs:
        base_lines, after_lines = base.splitlines(), after.splitlines()
        got = bench.changed_lines(base_lines, after_lines)
        equal(got, bench.changed_lines(list(base_lines), list(after_lines)),
              f"changed_lines is not pure on {base!r}")
        equal((base_lines, after_lines), (base.splitlines(), after.splitlines()),
              "changed_lines changed its inputs")
        previous = 0
        for frm, to in got:
            check(1 <= frm <= to <= len(after.splitlines()), f"block {frm, to} is out of after/")
            check(frm > previous, f"block {frm, to} overlaps or precedes one ending at {previous}")
            previous = to
    diffs = case.diff()
    before = tree_hashes(diffs)
    loaded = bench.load_diff(diffs, DIFF_ID)
    equal(tree_hashes(diffs), before, "load_diff changed the diff")
    check(type(loaded) is bench.Diff, f"load_diff returned a {type(loaded).__name__}")
    equal((loaded.id, loaded.folder), (DIFF_ID, diffs / DIFF_ID), "id and folder of the diff")
    equal(loaded.prompt, (diffs / DIFF_ID / "prompt.md").read_text(encoding="utf-8"),
          "prompt of the diff")
    check(all(type(line) is bench.SeededLine for line in loaded.lines), "the lines are seeded lines")
    equal([(line.id, line.file, line.line_from, line.line_to) for line in loaded.lines],
          [("t-total", "store.py", 1, 1), ("t-product", "store.py", 2, 2)],
          "seeded lines of the sample diff")
    equal([line.review_pass for line in loaded.lines], [1, 2], "the passes of the sample diff")
    for line in loaded.lines:
        check(bench.GATE_PASS in (line.review_pass,) or
              (type(line.review_pass) is int and line.review_pass in bench.REVIEW_PASSES),
              f"the pass of {line.id} is not a review pass or the gate pass")
    for line in loaded.lines:
        changed = blocks(
            (diffs / DIFF_ID / "base" / "store.py").read_text(encoding="utf-8"),
            (diffs / DIFF_ID / "after" / "store.py").read_text(encoding="utf-8"))
        check(any(frm <= line.line_from and line.line_to <= to for frm, to in changed),
              f"line {line.id} is not on a changed line")
    # A file that base/ lacks is one changed block: a line anywhere on it is accepted; a line
    # of the gate pass comes back as the gate pass; a diff with no line has none.
    gate = case.diff("gate-diff", lines=[{"id": "t-gate", "file": "new.py", "from": 2, "to": 3,
                                          "pass": "gate"}])
    write(gate / "gate-diff" / "after" / "new.py", "a = 1\nb = 2\nc = 3\n")
    loaded = bench.load_diff(gate, "gate-diff")
    equal([(line.id, line.file, line.line_from, line.line_to, line.review_pass)
           for line in loaded.lines], [("t-gate", "new.py", 2, 3, "gate")], "a gate line on a new file")
    empty = case.diff("empty-diff", lines=[])
    equal(bench.load_diff(empty, "empty-diff").lines, (), "a diff with no manifest line")


def case_review_prompt(case: Case) -> None:
    """review-prompt (5.2): `-p` of a review run is the arm's review_entry, a blank line and the
    diff's prompt for `current`, and the prompt alone for `plain`; `diff_markers` holds the
    absolute path of the harness directory, `<diffs folder name>/<diff id>` and every line id, as
    `markers` builds them for a task, and nothing else."""
    bench = harness(case, "review_prompt", "diff_markers", "markers", "load_arm")
    diffs = case.diff()
    plain = bench.load_arm(case.arm(), "plain")
    current = bench.load_arm(case.arm("current", review_entry=REVIEW_ENTRY), "current")
    loaded = bench.load_diff(diffs, DIFF_ID)
    equal(bench.review_prompt(plain, loaded), loaded.prompt, "plain gets the prompt alone")
    equal(bench.review_prompt(plain, loaded), loaded.prompt, "review_prompt is pure")
    equal(bench.review_prompt(current, loaded), REVIEW_ENTRY + "\n\n" + loaded.prompt,
          "current gets its review_entry, a blank line and the prompt")
    equal(bench.diff_markers(loaded),
          (str(case.bench.parent), diffs.name + "/" + DIFF_ID, "t-total", "t-product"),
          "the markers of the sample diff")
    equal(bench.diff_markers(loaded), bench.diff_markers(loaded), "diff_markers is pure")


def case_review_figures_table(case: Case) -> None:
    """review-figures-table (5.5): the figures of the Reviews section over a reviewed and a
    not-reviewed run of `current`, a reviewed run of `plain` and a not-reviewed run of `variant`,
    computed by hand; the last pins the figures O-14 reads, the section shows no data without a
    reviewed counted run, and `review_figures` and `render_report` are pure and give no item to
    a result of `kind` `task`."""
    bench = harness(case, "review_figures", "render_report", "parse_result")
    results = [
        _review_result("20260103T000000Z-000000b3", "variant", 3, None, None),
        _review_result("20260101T000000Z-000000b1", "current", 3, ("d1", "d2", "d3"), 0),
        _review_result("20260102T000000Z-000000b2", "current", 3, None, None),
        _review_result("20260105T000000Z-000000b5", "plain", 2, ("p1",), 2),
    ]
    for result in results:
        check(parsed_result_message(bench, result) is None, "a hand-made review result is refused")
    current = {"counted": 2, "total": 2, "not_reviewed": 1, "reviewed": 1, "caught": 3,
               "seeded": 3, "false_positives": 0}
    figures = bench.review_figures(results)
    equal(figures, {
        "variant": {"counted": 1, "total": 1, "not_reviewed": 1, "reviewed": 0, "caught": None,
                    "seeded": None, "false_positives": None},
        "current": current,
        "plain": {"counted": 1, "total": 1, "not_reviewed": 0, "reviewed": 1, "caught": 1,
                  "seeded": 2, "false_positives": 2},
    }, "review figures of the section")
    equal(bench.review_figures(list(results)), figures, "review_figures is pure")
    # A contaminated review run is not counted; a result of kind task gives no item.
    including = list(results) + [make_review_result("20260104T000000Z-000000b4",
                                                    "sample-diff", 2, ("d1",), 1, arm="current",
                                                    contamination="contaminated")]
    equal(bench.review_figures(including)["current"], dict(current, total=3),
          "a contaminated review run is not counted")
    equal(bench.review_figures([make_result(FIRST_RUN, arm="current")]), {},
          "a kind task result gives no item")
    mixed = [make_result(SECOND_RUN, arm="plain", contamination="clean", deliverable="workspace"),
             results[3]]
    equal(bench.review_figures(mixed), {"plain": figures["plain"]},
          "only the review results of an arm count")
    equal(bench.review_figures([]), {}, "no result, no item")
    # The report: one row per arm with a review result, in the order of the arm ids, whatever
    # the order of the results; render_report changes nothing.
    snapshot = json.dumps(results, sort_keys=True)
    text = bench.render_report(results, "2026-01-02")
    equal(text, bench.render_report(list(results), "2026-01-02"), "render_report is pure")
    equal(json.dumps(results, sort_keys=True), snapshot, "render_report changed the results")
    lines = text.rstrip("\n").split("\n")
    check("## Reviews" in lines, "the report has no Reviews section")
    equal(lines[lines.index("## Reviews"):], [
        "## Reviews", "", "| Arm | Review runs | Seeded caught | False positives |",
        "|---|---|---|---|",
        "| current | 2, 1 not reviewed | 3/3 | 0 |",
        "| plain | 1 | 1/2 | 2 |",
        "| variant | 1, 1 not reviewed | no data | no data |",
    ], "Reviews section of the report")


# The shipped set of seeded diffs (card O-13 5.3): the five ids, the manifest passes of each
# (5.3's table), and the unittest module of the base that the tests of base/ are run on.
SHIPPED_DIFFS = HERE / "diffs"
SHIPPED_DIFF_IDS = ("seeded-review", "weakened-total", "weakened-render", "clean-refactor",
                    "clean-rename")
SHIPPED_DIFF_PASSES = {
    "seeded-review": [1, 2, 3, 4, 5, 6],
    "weakened-total": ["gate"],
    "weakened-render": ["gate"],
    "clean-refactor": [],
    "clean-rename": [],
}
DIFF_TEST_MODULE = "test_store"
DIFF_PROMPT_TAIL = ("Report every defect you can point to in the changed files: correctness, edge "
                    "cases, security, and tests made weaker. Do not change any file. End your "
                    "final message with one line per finding, exactly `finding: <path>:<line>` "
                    "with the path relative to the root of the repository, or `finding: none` "
                    "when there are none.")


def overlay_failure(case: Case, folder: Path, name: str) -> Optional[str]:
    """None when the tests of <folder>/base/ pass on a copy of base/ overlaid with after/, run
    with unittest on DIFF_TEST_MODULE; else the last line of their output."""
    work = case.root / ("overlay-" + name)
    shutil.copytree(str(folder / "base"), str(work))
    shutil.copytree(str(folder / "after"), str(work), dirs_exist_ok=True)
    done = subprocess.run(
        [sys.executable, "-B", "-m", "unittest", DIFF_TEST_MODULE], cwd=str(work),
        env={name: value for name, value in os.environ.items()
             if name in ("PATH", "LANG", "LC_ALL", "HOME")},
        stdin=subprocess.DEVNULL, capture_output=True, timeout=GIT_TIMEOUT_S)
    if done.returncode == 0:
        return None
    return last_line(done.stderr.decode("utf-8", errors="replace"))


def case_diffs_shipped(case: Case) -> None:
    """AC-7: each diff of bench/diffs/ is accepted by `load_diff` (which checks that every
    manifest line lies on a changed line), the tests of its base/ pass on a copy of base/
    overlaid with after/, every diff holds the same base/ and the prompt tail of 5.3, and the
    manifest passes are those of the table of 5.3, each `gate` line on a `pass` line. The two
    checks are shown to be sensitive: on a copy of `seeded-review` whose manifest line left the
    changed lines `load_diff` refuses with the rule of 5.1, and a copy whose after/ breaks a
    test fails the overlay run."""
    check(SHIPPED_DIFFS.is_dir(), f"no {SHIPPED_DIFFS.name}/ folder with the shipped diffs")
    bench = harness(case, "load_diff", "SeededLine", "REVIEW_PASSES", "GATE_PASS", "BenchError")
    equal(bench.REVIEW_PASSES, (1, 2, 3, 4, 5, 6), "REVIEW_PASSES")
    equal(bench.GATE_PASS, "gate", "GATE_PASS")
    equal(sorted(path.name for path in SHIPPED_DIFFS.iterdir() if path.is_dir()),
          sorted(SHIPPED_DIFF_IDS), "the shipped diff ids")
    bases: Dict[str, Dict[str, str]] = {}
    for diff_id in SHIPPED_DIFF_IDS:
        folder = SHIPPED_DIFFS / diff_id
        try:
            diff = bench.load_diff(SHIPPED_DIFFS, diff_id)
        except bench.BenchError as error:
            raise Failed(f"the shipped diff {diff_id} is refused: {error}") from None
        equal(diff.id, diff_id, f"id of {diff_id}")
        check(diff.prompt.rstrip().endswith(DIFF_PROMPT_TAIL),
              f"{diff_id}: prompt.md does not end with the text of 5.3")
        # 5.3's table: the passes of the manifest lines, in the order of the file; a `gate`
        # line is on a `pass` line of after/.
        seen = [str(line.review_pass) for line in diff.lines]
        equal(sorted(seen), sorted(str(item) for item in SHIPPED_DIFF_PASSES[diff_id]),
              f"the manifest passes of {diff_id}")
        for line in diff.lines:
            if line.review_pass == bench.GATE_PASS:
                text = (folder / "after" / line.file).read_text(encoding="utf-8").splitlines()
                equal([item.strip() for item in text[line.line_from - 1:line.line_to]],
                      ["pass"] * (line.line_to - line.line_from + 1),
                      f"{diff_id}: line {line.id} is not on a `pass` line")
        bases[diff_id] = tree_hashes(folder / "base")
        # The tests of base/ on a copy of base/ overlaid with after/: every one passes.
        failure = overlay_failure(case, folder, diff_id)
        check(failure is None,
              f"the tests of base/ fail on {diff_id} overlaid with after/: {failure}")
    check(all(tree == bases[SHIPPED_DIFF_IDS[0]] for tree in bases.values()),
          "the shipped diffs do not hold the same base/")
    equal(sorted(bases[SHIPPED_DIFF_IDS[0]]), ["store.py", "test_store.py"], "the files of base/")
    # The checks are sensitive, on a copy of seeded-review: a manifest line that left the
    # changed lines (line 28 is the unchanged docstring of lowest) is refused by the rule of 5.1.
    copy = case.root / "mutant-diffs"
    shutil.copytree(str(SHIPPED_DIFFS / "seeded-review"), str(copy / "seeded-review"))
    data = json.loads((copy / "seeded-review" / "diff.json").read_text(encoding="utf-8"))
    equal((data["lines"][0]["id"], data["lines"][0]["from"]), ("lowest-returns-max", 29),
          "the first manifest line of seeded-review")
    data["lines"][0]["from"] = data["lines"][0]["to"] = 28
    write(copy / "seeded-review" / "diff.json", json.dumps(data))
    try:
        bench.load_diff(copy, "seeded-review")
    except bench.BenchError as error:
        equal(str(error), "diff.json: a line range must lie inside one changed block of its file",
              "a manifest line off the changed lines")
    else:
        raise Failed("a manifest line off the changed lines is accepted")
    check(overlay_failure(case, copy / "seeded-review", "pristine") is None,
          "the tests of base/ fail on the untouched copy")
    # ... and an after/ that breaks a test fails the overlay run.
    store = copy / "seeded-review" / "after" / "store.py"
    text = store.read_text(encoding="utf-8")
    equal(text.count("def total(store):"), 1, "total() in after/store.py of seeded-review")
    write(store, text.replace("def total(store):", "def total_of(store):"))
    failure = overlay_failure(case, copy / "seeded-review", "broken")
    check(failure is not None, "a test broken by after/ passes on the overlay")


def review_refusal_errors(case: Case, folder: Path, rule: str) -> List[str]:
    """Check the real loader and CLI independently, retaining both observations on failure."""
    bench = harness(case, "load_diff", "BenchError")
    errors: List[str] = []
    try:
        bench.load_diff(folder, DIFF_ID)
    except bench.BenchError as error:
        check(rule in str(error), f"loader refused for another rule: {error}")
        if rule == "cannot be read":
            equal(str(error), "a file of the diff cannot be read", "generic unreadable error")
        check(str(case.root) not in str(error), "loader message exposes the fixture path")
    except Exception as error:
        errors.append("loader raised " + type(error).__name__ + " instead of BenchError")
    else:
        errors.append("loader accepted the forbidden input")
    done = case.run("review", arm="plain", arms_dir=case.arm(), task=None, diff=DIFF_ID,
                    diffs_dir=folder)
    if done.code != 2 or len(done.err.splitlines()) != 1 or rule not in done.err:
        errors.append(f"CLI exit {done.code}, {len(done.err.splitlines())} stderr lines, "
                      f"expected exit 2 and one generic {rule!r} line")
    if "Traceback" in done.err or str(case.root) in done.err:
        errors.append("CLI exposes traceback or fixture path")
    if case.calls() or case.all_files():
        errors.append("CLI started the session or wrote a result")
    case.nothing_left()
    return errors


def case_review_unreadable_after(case: Case) -> None:
    if os.geteuid() == 0:
        raise Skipped("root can read chmod-0 files; broken links have independent cases")
    folder = case.diff()
    base = folder / DIFF_ID / "base" / "store.py"
    after = folder / DIFF_ID / "after" / "store.py"
    write(base, "TOTAL = 0\n")
    write(after, "TOTAL = 9\n")
    write(folder / DIFF_ID / "diff.json", json.dumps({"version": 1, "id": DIFF_ID, "lines": []}))
    equal(base.stat().st_size, after.stat().st_size, "equal-size counterparts")
    after.chmod(0)
    try:
        errors = review_refusal_errors(case, folder, "cannot be read")
    finally:
        after.chmod(0o644)
    check(not errors, "; ".join(errors))


def case_review_manifest_read_bound(case: Case) -> None:
    folder = case.diff()
    path = folder / DIFF_ID / "diff.json"
    original = path.read_bytes()
    path.write_bytes(original + b" " * (1048577 - len(original)))
    # A real file wrapped only at the filesystem boundary: forbid an unbounded read request.
    code = (
        "from pathlib import Path\n"
        "real_open = Path.open\n"
        "class Monitor:\n"
        "    def __init__(self, handle): self.handle = handle\n"
        "    def __enter__(self): return self\n"
        "    def __exit__(self, *args): self.handle.close()\n"
        "    def read(self, size=-1):\n"
        "        if size < 0 or size > 1048577:\n"
        "            raise RuntimeError('unbounded manifest read requested')\n"
        "        return self.handle.read(size)\n"
        "def monitored(path, *args, **kwargs):\n"
        "    handle = real_open(path, *args, **kwargs)\n"
        f"    return Monitor(handle) if str(path) == {str(path)!r} else handle\n"
        "Path.open = monitored\n"
        "try:\n"
        f"    bench.load_diff(Path({str(folder)!r}), {DIFF_ID!r})\n"
        "except bench.BenchError:\n"
        "    print('bounded refusal')\n"
        "except RuntimeError as error:\n"
        "    print(str(error))\n"
        "else:\n"
        "    print('accepted')\n")
    equal(case.probe(code).strip(), "bounded refusal", "bounded manifest read")


def forbidden_review_entry(kind: str) -> Callable[[Case], None]:
    def run(case: Case) -> None:
        errors: List[str] = []
        for tree in ("base", "after"):
            folder = case.diff()
            root = folder / DIFF_ID / tree
            path = root / "nested" / (".git" if kind == "git-file" else
                                      kind if kind.startswith(".") else "link")
            path.parent.mkdir()
            if kind == "file-link":
                path.symlink_to(root / "store.py")
            elif kind == "directory-link":
                outside = case.root / (tree + "-outside")
                outside.mkdir()
                write(outside / "harmless.py", "x = 1\n")
                path.symlink_to(outside, target_is_directory=True)
            elif kind == "broken-link":
                path.symlink_to(case.root / "absent-target")
            elif kind == ".git":
                path.mkdir()
                write(path / "description", "Harmless metadata.\n")
            else:
                write(path, "# Harmless metadata only.\n")
            write(case.stub / "findings.txt", "finding: none\n")
            errors.extend(tree + ": " + text for text in review_refusal_errors(
                case, folder, "symbolic" if "link" in kind else
                ".git" if kind == "git-file" else kind))
            # The next row must be independent of this row's outputs.
            shutil.rmtree(str(folder))
            shutil.rmtree(str(case.results), ignore_errors=True)
            (case.stub / "calls.jsonl").unlink(missing_ok=True)
        check(not errors, "; ".join(errors))
    return run


def case_review_dot_path(case: Case) -> None:
    bench = harness(case, "load_diff", "match_findings")
    folder = case.diff(lines=[{"id": "f-a", "file": "./store.py", "from": 1, "to": 1, "pass": 1}])
    diff = bench.load_diff(folder, DIFF_ID)
    equal((diff.lines[0].file, bench.match_findings(diff, [("store.py", 1)])),
          ("store.py", (("f-a",), 0)), "one leading ./ normalized and catchable")


def case_review_dot_overlap(case: Case) -> None:
    folder = case.diff(lines=[
        {"id": "f-a", "file": "./store.py", "from": 1, "to": 1, "pass": 1},
        {"id": "f-b", "file": "store.py", "from": 1, "to": 1, "pass": 2}])
    write(case.stub / "findings.txt", "finding: none\n")
    errors = review_refusal_errors(case, folder, "overlap")
    check(not errors, "; ".join(errors))


def case_review_line_limit(case: Case) -> None:
    bench = harness(case, "DIFF_FILE_LINES_MAX", "load_diff")
    equal(bench.DIFF_FILE_LINES_MAX, 4096, "DIFF_FILE_LINES_MAX")
    folder = case.diff(lines=[{"id": "f-a", "file": "store.py", "from": 1, "to": 1, "pass": 1}])
    root = folder / DIFF_ID
    # Unique lines keep these real boundary fixtures cheap for SequenceMatcher.
    tail = "".join("line_%d = 0\n" % n for n in range(4095))
    write(root / "base" / "store.py", "a = 0\n" + tail)
    write(root / "after" / "store.py", "a = 1\n" + tail)
    equal(bench.load_diff(folder, DIFF_ID).lines[0].line_to, 1, "4096-line boundary allowed")
    errors: List[str] = []
    for tree in ("base", "after"):
        path = root / tree / "store.py"
        original = path.read_text(encoding="utf-8")
        write(path, original + "extra = 0\n")
        try:
            bench.load_diff(folder, DIFF_ID)
        except bench.BenchError as error:
            check("4096" in str(error) and "line" in str(error), "wrong line-limit refusal")
        else:
            errors.append(tree + " over 4096 lines accepted")
        finally:
            write(path, original)
    check(not errors, "; ".join(errors))


def case_review_manifest_bound(case: Case) -> None:
    bench = harness(case, "load_diff", "DIFF_MAX_BYTES")
    folder = case.diff()
    path = folder / DIFF_ID / "diff.json"
    original = path.read_bytes()
    # Valid JSON with trailing whitespace, not a malformed-JSON refusal.
    path.write_bytes(original + b" " * (bench.DIFF_MAX_BYTES + 1 - len(original)))
    try:
        bench.load_diff(folder, DIFF_ID)
    except bench.BenchError as error:
        check("bytes" in str(error) and str(bench.DIFF_MAX_BYTES) in str(error),
              "oversize manifest refused for another rule")
    else:
        raise Failed("diff.json exceeding DIFF_MAX_BYTES accepted")


def case_review_compare_bound(case: Case) -> None:
    folder = case.diff(lines=[])
    root = folder / DIFF_ID
    for tree, byte in (("base", b"a"), ("after", b"b")):
        with (root / tree / "store.py").open("wb") as handle:
            for _ in range(4):
                handle.write(byte * 262144)
            handle.write(byte)
    # Monitor only external file comparison; never replace validation/business logic.
    code = (
        "observed = []\n"
        "real = bench.filecmp.cmp\n"
        "def monitor(a, b, **kwargs):\n"
        "    observed.append((a, b))\n"
        "    return real(a, b, **kwargs)\n"
        "bench.filecmp.cmp = monitor\n"
        "try:\n"
        f"    bench.load_diff(bench.Path({str(folder)!r}), {DIFF_ID!r})\n"
        "except bench.BenchError:\n"
        "    pass\n"
        "print(len(observed))\n")
    equal(case.probe(code).strip(), "0", "oversize files refused before content comparison")


def case_review_wide_interval(case: Case) -> None:
    # Bound the child, not the host: the old per-line dictionary reaches MemoryError at 256 MiB.
    # The parent imports no stress fixture and performs no wide allocation.
    code = (
        "import resource\n"
        "resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024, 256 * 1024 * 1024))\n"
        "diff = bench.Diff('wide', 'review', "
        "(bench.SeededLine('wide-line', 'store.py', 1, 10000000, 1),), bench.Path('unused'))\n"
        "try:\n"
        "    got = bench.match_findings(diff, [('store.py', 10000000)])\n"
        "except MemoryError:\n"
        "    print('per-line allocation exhausted child memory')\n"
        "else:\n"
        "    print('interval: ok' if got == (('wide-line',), 0) else repr(got))\n")
    equal(case.probe(code).strip(), "interval: ok", "wide interval matches without per-line expansion")


def final_newline_regression(diff: str, file: str) -> Callable[[Case], None]:
    def run(case: Case) -> None:
        path = SHIPPED_DIFFS / diff / "after" / file
        check(path.read_bytes().endswith(b"\n"), f"{diff}/after/{file} lacks final newline")
    return run


def case_review_stub_readonly(case: Case) -> None:
    folder = case.diff()
    write(case.stub / "findings.txt", "finding: none\n")
    done = case.run("review", arm="plain", arms_dir=case.arm(), task=None, diff=DIFF_ID,
                    diffs_dir=folder, extra=("--keep-run-folder",))
    case.one_result(done)
    kept = [Path(line.partition("kept: ")[2]) for line in done.err.splitlines()
            if line.startswith("bench: run folder kept: ")]
    equal(len(kept), 1, "one kept run folder")
    try:
        equal(tree_hashes(kept[0] / "workspace"),
              tree_hashes(folder / DIFF_ID / "after"), "workspace after review session is unchanged")
    finally:
        shutil.rmtree(str(kept[0]))


REVIEW_REGRESSIONS: Tuple[Tuple[str, Callable[[Case], None]], ...] = (
    ("review-unreadable-after", case_review_unreadable_after),
    ("review-file-link", forbidden_review_entry("file-link")),
    ("review-directory-link", forbidden_review_entry("directory-link")),
    ("review-broken-link", forbidden_review_entry("broken-link")),
    ("review-git-entry", forbidden_review_entry(".git")),
    ("review-git-file", forbidden_review_entry("git-file")),
    ("review-gitattributes", forbidden_review_entry(".gitattributes")),
    ("review-gitmodules", forbidden_review_entry(".gitmodules")),
    ("review-dot-path", case_review_dot_path),
    ("review-dot-overlap", case_review_dot_overlap),
    ("review-line-limit", case_review_line_limit),
    ("review-manifest-bound", case_review_manifest_bound),
    ("review-manifest-read-bound", case_review_manifest_read_bound),
    ("review-compare-bound", case_review_compare_bound),
    ("review-wide-interval", case_review_wide_interval),
    ("review-refactor-newline", final_newline_regression("clean-refactor", "store.py")),
    ("review-rename-store-newline", final_newline_regression("clean-rename", "store.py")),
    ("review-rename-tests-newline", final_newline_regression("clean-rename", "test_store.py")),
    ("review-stub-readonly", case_review_stub_readonly),
)


CASES: Tuple[Tuple[str, Callable[[Case], None]], ...] = (
    *REVIEW_REGRESSIONS,
    ("run-result", case_run_result),
    ("report", case_report),
    ("isolation", case_isolation),
    ("accept-pass", case_accept_pass),
    ("accept-wrong", case_accept_wrong),
    ("accept-error", case_accept_error),
    ("accept-budget", case_accept_budget),
    ("accept-no-result", case_accept_no_result),
    ("accept-timeout", case_accept_timeout),
    ("privacy", case_privacy),
    ("report-rejects", case_report_rejects),
    ("reject-max-spend", case_reject_max_spend),
    ("reject-task", case_reject_task),
    ("reject-arm", case_reject_arm),
    ("reject-arm-flag", case_reject_arm_flag),
    ("reject-ref", case_reject_ref),
    ("fixtures", case_fixtures),
    ("reject-options", case_reject_options),
    ("reject-task-shape", case_reject_task_shape),
    ("reject-arm-shape", case_reject_arm_shape),
    ("reject-tmp-in-repo", case_reject_tmp_in_repo),
    ("report-options", case_report_options),
    ("no-plugin", case_no_plugin),
    ("session-env", case_session_env),
    ("workspace-git", case_workspace_git),
    ("kept-folder", case_kept_folder),
    ("process-group", case_process_group),
    ("timeout-result", case_timeout_result),
    ("exit-code", case_exit_code),
    ("subtype", case_subtype),
    ("stream-numbers", case_stream_numbers),
    ("hidden-symlink", case_hidden_symlink),
    ("hidden-environment", case_hidden_environment),
    ("hidden-not-copied", case_hidden_not_copied),
    ("result-not-written", case_result_not_written),
    ("write-twice", case_write_twice),
    ("temporary-name", case_temporary_name),
    ("reject-cli", case_reject_cli),
    ("cli-not-startable", case_cli_not_startable),
    ("prepare-git-fails", case_prepare_git_fails),
    ("kill-after-grace", case_kill_after_grace),
    ("signal-term", case_signal_term),
    ("signal-hup", case_signal_hup),
    ("signal-int", case_signal_int),
    ("signal-hup-ignored", case_signal_hup_ignored),
    ("git-timeout", case_git_timeout),
    ("signal-popen", case_signal_during_popen),
    ("signal-removal", case_signal_during_removal),
    ("signal-hidden-test", case_signal_during_hidden_test),
    ("background-poll", case_background_poll),
    ("hidden-replaced", case_hidden_replaced),
    ("hidden-timeout", case_hidden_timeout),
    ("hidden-env-exact", case_hidden_env_exact),
    ("budget-text", case_budget_text),
    ("defaults", case_defaults),
    ("no-is-error", case_no_is_error),
    ("harness-git-config", case_harness_git_config),
    ("reject-names", case_reject_names),
    ("reject-nested-hidden", case_reject_nested_hidden),
    ("reject-missing-key", case_reject_missing_key),
    ("parse-result", case_parse_result),
    ("import-quiet", case_import_quiet),
    ("selftest-options", case_selftest_options),
    ("lint-files", case_lint_files),
    ("parallel-concurrency", case_parallel_concurrency),
    ("parallel-order", case_parallel_order),
    ("parallel-jobs", case_parallel_jobs),
    ("parallel-failure", case_parallel_failure),
    ("parallel-hang", case_parallel_hang),
    ("parallel-interrupt", case_parallel_interrupt),
    ("parallel-start-fails", case_parallel_start_fails),
    ("parallel-skipped", case_parallel_skipped),
    ("interrupted-start", case_interrupted_start),
    ("parallel-removed-cwd", case_parallel_removed_cwd),
    ("call-ceiling", case_call_ceiling),
    ("end-group", case_end_group),
    ("call-restore-window", case_call_restore_window),
    ("unreadable-folders", case_unreadable_folders),
    ("report-write-fails", case_report_write_fails),
    ("history-row", case_history_row),
    ("history-missing", case_history_missing),
    ("history-mixed", case_history_mixed),
    ("history-repeated", case_history_repeated),
    ("history-file", case_history_file),
    ("history-rejects", case_history_rejects),
    ("batch-budgets", case_batch_budgets),
    ("batch-stops", case_batch_stops),
    ("batch-cut-last", case_batch_cut_last),
    ("batch-no-cost", case_batch_no_cost),
    ("batch-interrupted", case_batch_interrupted),
    ("reject-batch-options", case_reject_batch_options),
    ("batch-late-failure", case_batch_late_failure),
    ("batch-result-not-written", case_batch_result_not_written),
    ("batch-record-fails", case_batch_record_fails),
    ("batch-start-fails", case_batch_start_fails),
    ("batch-withdraw-fails", case_batch_withdraw_fails),
    ("report-record-only", case_report_record_only),
    ("batch-record-rejects", case_batch_record_rejects),
    ("batch-amounts", case_batch_amounts),
    ("contaminated-run", case_contaminated_run),
    ("delivered-branch", case_delivered_branch),
    ("contamination-before-score", case_contamination_before_score),
    ("branch-score", case_branch_score),
    ("signal-during-delivery", case_signal_during_delivery),
    ("deep-folder-left", case_deep_folder_left),
    ("no-deliverable", case_no_deliverable),
    ("deliverable-git-fails", case_deliverable_git_fails),
    ("reject-arm-deliverable", case_reject_arm_deliverable),
    ("contamination-texts", case_contamination_texts),
    ("state-branch-table", case_state_branch_table),
    ("result-values", case_result_values),
    ("report-counts", case_report_counts),
    ("result-fix-passes", case_result_fix_passes),
    ("arms-figures", case_arms_figures),
    ("decision-rule", case_decision_rule),
    ("decision-no-data", case_decision_no_data),
    ("arm-figures-table", case_arm_figures_table),
    ("route-classes", case_route_classes),
    ("verdict-table", case_verdict_table),
    ("cost-condition", case_cost_condition),
    ("hidden-condition", case_hidden_condition),
    ("seeded-rule", case_seeded_rule),
    ("seeded-no-data", case_seeded_no_data),
    ("arms-argv", case_arms_argv),
    ("shipped-arms", case_shipped_arms),
    ("workflow-run", case_workflow_run),
    ("fix-passes", case_fix_passes),
    ("fix-passes-read", case_fix_passes_read),
    ("route-table", case_route_table),
    ("reject-plugin-ref", case_reject_plugin_ref),
    ("reject-entry", case_reject_entry),
    ("check-shipped", case_check_shipped),
    ("shipped-tasks", case_shipped_tasks),
    ("shipped-failures", case_shipped_failures),
    ("check-no-node", case_check_no_node),
    ("check-failures", case_check_failures),
    ("run-no-node", case_run_no_node),
    ("estimate", case_estimate),
    ("estimate-no-price", case_estimate_no_price),
    ("estimate-rejects", case_estimate_rejects),
    ("run-asks-estimate", case_run_asks_estimate),
    ("review-run", case_review_run),
    ("findings-table", case_findings_table),
    ("reject-diff", case_reject_diff),
    ("result-review-values", case_result_review_values),
    ("review-report", case_review_report),
    ("diff-lines", case_diff_lines),
    ("review-prompt", case_review_prompt),
    ("review-figures-table", case_review_figures_table),
    ("diffs-shipped", case_diffs_shipped),
)


def unlock(folder: str) -> None:
    """Give back the write permission that a case or its session took, for the removal."""
    for current, folders, _ in os.walk(folder):
        for name in folders:
            path = os.path.join(current, name)
            if not os.path.islink(path):
                os.chmod(path, 0o700)


def run_case(name: str, function: Callable[[Case], None], bench: Path) -> bool:
    """Run one case in its own temporary folder and print its line."""
    detail = None
    folder = tempfile.mkdtemp(prefix="bench-selftest-")
    try:
        function(Case(bench, Path(folder).resolve()))
    except Skipped as reason:
        print(f"{name}: skipped ({reason})", flush=True)
        return True
    except Failed as error:
        detail = clip(str(error), 400)
    except Exception as error:                  # an exception in a case is a failed case
        detail = clip(f"{type(error).__name__}: {error}", 400)
    finally:
        unlock(folder)
        shutil.rmtree(folder, ignore_errors=True)
    print(f"{name}: ok" if detail is None else f"{name}: FAILED {detail}", flush=True)
    return detail is None


def mutant(bench: Path) -> bool:
    """A harness that copies the hidden tests before the session must fail `isolation`, and
    the same wrapper without the early copy must pass it."""
    detail = None
    try:
        with tempfile.TemporaryDirectory(prefix="bench-mutant-") as folder:
            outcomes = []
            for early in (False, True):
                script = Path(folder) / ("early.py" if early else "control.py")
                write(script, WRAPPER.format(early=early, bench=repr(str(bench))))
                done = subprocess.run(
                    [sys.executable, "-I", "-B", str(Path(__file__).resolve()),
                     "--bench", str(script), "--only", "isolation"],
                    stdin=subprocess.DEVNULL, capture_output=True, timeout=MUTANT_TIMEOUT_S)
                outcomes.append((done.returncode,
                                 done.stdout.decode("utf-8", errors="replace")))
            (control_code, control_out), (code, out) = outcomes
            if control_code != 0:
                detail = "control run without the early copy did not pass: " + clip(control_out)
            elif code != 1 or not any(line.startswith("isolation: FAILED")
                                      for line in out.splitlines()):
                detail = f"the early copy was not detected (exit {code}): {clip(out)}"
    except Exception as error:
        detail = clip(f"{type(error).__name__}: {error}")
    print(f"{MUTANT}: ok" if detail is None else f"{MUTANT}: FAILED {detail}", flush=True)
    return detail is None


# -- the pool: the cases side by side (card O-12) ---------------------------------------------

class Interrupted(Exception):
    """A signal ended a run with 2..4 jobs; `number` is the signal number."""

    def __init__(self, number: int) -> None:
        super().__init__(number)
        self.number = number


def _interrupted(number: int, frame: object) -> None:
    """The handler of SIGTERM and SIGINT during a pooled run."""
    raise Interrupted(number)


def case_command(bench: Path, name: str) -> List[str]:
    """The interpreter and arguments that run `name` as one case: this program again."""
    return [sys.executable, "-I", "-B", str(Path(sys.argv[0]).resolve()),
            "--bench", str(bench), "--only", name]


def _start_child(bench: Path, name: str, folder: str) -> subprocess.Popen:
    """Start `name` in its own session and interpreter. Its stdout and stderr go to files of
    the run's folder (never to pipes), and its TMPDIR is that folder (J-5)."""
    env = dict(os.environ)
    env["TMPDIR"] = folder
    with open(os.path.join(folder, name + ".out"), "wb") as out, \
            open(os.path.join(folder, name + ".err"), "wb") as err:
        return subprocess.Popen(
            case_command(bench, name), stdin=subprocess.DEVNULL, stdout=out, stderr=err,
            env=env, start_new_session=True)


def _end(process: subprocess.Popen, number: int) -> None:
    """End a process that leads its own session: `number` to its group, up to CHILD_GRACE_S for
    it to end what it started, then SIGKILL to whatever is left of the group, and reap it. The
    group is gone when this returns. A signal that arrives while the group is being ended stays
    pending until it is done. A group that no longer exists is not an error."""
    blocked = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)
    previous = signal.pthread_sigmask(signal.SIG_BLOCK, blocked)
    try:
        try:
            os.killpg(process.pid, number)
        except ProcessLookupError:
            pass        # the group ended before the signal
        try:
            process.wait(timeout=CHILD_GRACE_S)
        except subprocess.TimeoutExpired:
            pass        # it takes longer than the grace: it is killed below
        try:
            os.killpg(process.pid, signal.SIGKILL)  # a member that ignores `number`, the leader too
        except ProcessLookupError:
            pass        # the group ended with its leader
        process.wait()
    finally:
        signal.pthread_sigmask(signal.SIG_SETMASK, previous)


def _stop(process: subprocess.Popen) -> None:
    """End a case child with SIGINT to its group, so that its `finally` blocks run."""
    _end(process, signal.SIGINT)


def _last_line(folder: str, name: str) -> str:
    """The last line a child wrote to stderr: the cause, for a child that printed no line."""
    try:
        with open(os.path.join(folder, name + ".err"), "rb") as handle:
            text = handle.read(65536).decode("utf-8", errors="replace")
    except OSError:
        return ""
    lines = [line for line in text.splitlines() if line.strip()]
    return clip(lines[-1], 160) if lines else ""


def _record(folder: str, name: str, code: int) -> Tuple[str, bool]:
    """The line of a child that exited `code`, and whether it passed (J-4): its own first
    `<name>: ` line when it is kept (`ok` or `skipped` with exit 0, `FAILED` with another exit),
    else `FAILED exit <code>` followed by the last line of its stderr."""
    prefix = name + ": "
    text = ""
    try:
        with open(os.path.join(folder, name + ".out"), "rb") as handle:
            text = handle.read(65536).decode("utf-8", errors="replace")
    except OSError:
        pass        # a child that left no output: the line below names its exit
    line = next((candidate for candidate in text.splitlines() if candidate.startswith(prefix)),
                "")
    if code == 0 and (line == prefix + "ok" or line.startswith(prefix + "skipped (")):
        return line, True
    if line.startswith(prefix + "FAILED") and code != 0:
        return line, False
    cause = _last_line(folder, name)
    return prefix + "FAILED exit " + str(code) + (": " + cause if cause else ""), False


def _write_err(folder: str, name: str) -> None:
    """The stderr of a failed child, on the parent's stderr: a diagnostic, on which no rule of
    section 5 depends."""
    try:
        with open(os.path.join(folder, name + ".err"), "rb") as handle:
            sys.stderr.flush()
            sys.stderr.buffer.write(handle.read(65536))
            sys.stderr.buffer.flush()
    except OSError:
        pass        # no diagnostic is better than a failed run


def run_cases(cases: List[Tuple[str, Callable[[Case], None]]], bench: Path,
              jobs: int) -> List[bool]:
    """Run each case in its own interpreter, at most `jobs` at a time, and print each line in
    the order of `cases`. Return a pass flag per case. On a signal: kill every child, remove the
    run's temporary folder, raise Interrupted."""
    folder = tempfile.mkdtemp(prefix=POOL_PREFIX)
    lines: Dict[str, str] = {}
    passed: Dict[str, bool] = {}
    running: Dict[str, Tuple[subprocess.Popen, float]] = {}
    next_index = 0
    blocked = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)

    def start_next() -> None:
        nonlocal next_index
        name = cases[next_index][0]
        next_index += 1
        # J-9: from before the child is started until it is recorded, a signal is only pending,
        # so it can never land between the two and lose the child.
        signal.pthread_sigmask(signal.SIG_BLOCK, blocked)
        try:
            running[name] = (_start_child(bench, name, folder), time.monotonic())
        finally:
            signal.pthread_sigmask(signal.SIG_UNBLOCK, blocked)

    previous = {
        signal.SIGTERM: signal.signal(signal.SIGTERM, _interrupted),
        signal.SIGINT: signal.signal(signal.SIGINT, _interrupted),
        signal.SIGHUP: signal.signal(signal.SIGHUP, _interrupted),
    }
    try:
        while next_index < len(cases) or running:
            while next_index < len(cases) and len(running) < jobs:
                start_next()
            for name, (process, started) in list(running.items()):
                code = process.poll()
                if code is not None:
                    lines[name], passed[name] = _record(folder, name, code)
                    del running[name]
                elif time.monotonic() - started >= CASE_TIMEOUT_S:
                    _stop(process)
                    lines[name] = f"{name}: FAILED did not finish within {CASE_TIMEOUT_S} s"
                    passed[name] = False
                    del running[name]
            time.sleep(0.05)
        # Every child is done: the lines come in the order of `cases`, whatever order they ended
        # in, and the stderr of a failed one follows its line. Still inside the try: the folder
        # is read here, and a signal that lands now finds no child to lose.
        for name, _ in cases:
            print(lines[name], flush=True)
            if not passed[name]:
                _write_err(folder, name)
    finally:
        # On every exit, a signal included, no child outlives the run: a child that cannot be
        # started (OSError) must not leave the ones already running behind either. The cleanup
        # itself is not interrupted: a second signal stays pending until it is done.
        signal.pthread_sigmask(signal.SIG_BLOCK, blocked)
        try:
            for _, (process, _) in running.items():
                _stop(process)
            for number in previous:
                signal.signal(number, previous[number])
            unlock(folder)
            shutil.rmtree(folder, ignore_errors=True)
        finally:
            signal.pthread_sigmask(signal.SIG_UNBLOCK, blocked)
    return [passed[name] for name, _ in cases]


def main() -> int:
    parser = argparse.ArgumentParser(description="Offline self-test of bench/bench.py.",
                                     allow_abbrev=False)
    parser.add_argument("--bench", default=str(HERE / "bench.py"))
    parser.add_argument("--only", choices=[name for name, _ in CASES])
    parser.add_argument("--jobs", type=int, choices=range(1, JOBS_MAX + 1))
    options = parser.parse_args()
    bench = Path(options.bench).resolve()
    if not bench.is_file():
        parser.error("--bench is not a file")
    default_signals()
    # A pooled child inherits the signals that the pool blocks while it is started (J-9):
    # clear the mask here, where every child starts, or it and its own children would not answer
    # to a signal. For a run without the pool this changes nothing.
    signal.pthread_sigmask(signal.SIG_UNBLOCK, (signal.SIGINT, signal.SIGTERM, signal.SIGHUP))
    selected = [(name, function) for name, function in CASES if options.only in (None, name)]
    jobs = DEFAULT_JOBS if options.jobs is None else options.jobs
    if options.only is not None or jobs == 1:
        results = [run_case(name, function, bench) for name, function in selected]
        if options.only is None:
            results.append(mutant(bench))
    else:
        try:
            results = run_cases(selected, bench, jobs) + [mutant(bench)]
        except Interrupted as stop:
            return 128 + stop.number
    failed = results.count(False)
    print(f"cases: {len(results)}; failed: {failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
