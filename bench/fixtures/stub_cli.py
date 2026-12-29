#!/usr/bin/env python3
"""Stand-in for the CLI in the benchmark self-test. It calls no model and no network.

It reads BENCH_STUB_DIR and BENCH_STUB_SCENARIO from its environment, adds one line that
describes its call to <dir>/calls.jsonl, then does the scenario: it writes code into its
current folder and prints a stream of events. The scenario may be a comma-separated list: call n
does item n, and the last item repeats. `cost:<usd>` ends well with that cost, and
`budget:<usd>` ends on the budget with that cost.

`names` names each text of <dir>/names.json in its stream. `branch` commits correct code on the
branch `work`, goes back to `main`, leaves wrong code there and names `work` in state.json;
`branch-dirty` stays on `work` with the wrong code uncommitted; `branch-drop-hidden` is `branch`
and removes the task's hidden tests. `missing-branch` names a branch that does not exist.
`state-no-git` names a branch and removes the workspace's .git. `branch-export-ignore` is `branch`
with the code marked export-ignore; `branch-lost-blob` deletes the git object of that code.
`unit` commits correct code on `agent/BENCH-1`, leaves wrong code on `main` and writes an SDD
unit `blocked` in state.json; the committed code rewrites that file when imported. `unit-fixpass`
is `unit` and writes next to it a `.agentic-backlog/usage.jsonl` with two `fix-pass` lines for
BENCH-1, which the committed code empties when imported (card O-05). `review` reads the findings
of a review session from <dir>/findings.txt and puts the text in the `result` of its last result
event, for the harness to read (card O-13, 5.4).
"""
import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

REFERENCE = Path(__file__).resolve().parent / "tasks" / "sample" / "reference" / "median.py"
WRONG_CODE = (
    "def median(values):\n"
    "    return sorted(values)[len(values) // 2]\n"
)
SLEEP_S = 20
GIT_TIMEOUT_S = 15
# A commit never relies on the person's or the machine's config.
COMMIT_CONFIG = ("-c", "user.name=stub", "-c", "user.email=stub@example.invalid",
                 "-c", "commit.gpgsign=false", "-c", "core.hooksPath=" + os.devnull)


def git(*args):
    done = subprocess.run(["git", *args], stdin=subprocess.DEVNULL, capture_output=True,
                          timeout=GIT_TIMEOUT_S)
    return done.returncode, done.stdout.decode("utf-8", errors="replace").strip()


def git_done(*args):
    """A git command of a scenario; a failure ends the session with an error."""
    if git(*args)[0] != 0:
        sys.exit(70)


def write_state(workspace, branch):
    """The state file of the backlog loop, with one item on `branch` and one not started."""
    folder = workspace / ".agentic-backlog"
    folder.mkdir(exist_ok=True)
    (folder / "state.json").write_text(
        json.dumps({"items": {"BL-1": {"branch": branch}, "BL-2": {"branch": None}}}),
        encoding="utf-8")


def listing(folder):
    """Every file below `folder`, outside .git, as relative path -> SHA-256."""
    found = {}
    for current, folders, files in os.walk(str(folder)):
        folders[:] = [name for name in folders if name != ".git"]
        for name in folders:
            if name == "hidden_tests":
                found[Path(current, name).relative_to(folder).as_posix()] = "folder"
        for name in files:
            path = Path(current, name)
            digest = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else "none"
            found[path.relative_to(folder).as_posix()] = digest
    return found


def emit(event):
    # 1e999 is valid JSON and loads as infinity; the token Infinity is not JSON.
    print(json.dumps(event).replace("Infinity", "1e999"), flush=True)


def usage(tokens_in, tokens_out, cache_read, cache_creation, cost):
    return {"inputTokens": tokens_in, "outputTokens": tokens_out,
            "cacheReadInputTokens": cache_read, "cacheCreationInputTokens": cache_creation,
            "costUSD": cost}


def result(cost, models=None, subtype="success", is_error=False, **extra):
    emit({"type": "result", "subtype": subtype, "is_error": is_error, "total_cost_usd": cost,
          "modelUsage": models if models is not None else
          {"claude-stub-1": usage(10, 5, 0, 0, cost)}, **extra})


def spawn(code):
    """A process that stays in the session's process group."""
    return subprocess.Popen([sys.executable, "-I", "-c", code], stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main():
    state = Path(os.environ["BENCH_STUB_DIR"])
    scenarios = os.environ["BENCH_STUB_SCENARIO"].split(",")
    seen = state / "calls.jsonl"
    before = len(seen.read_text(encoding="utf-8").splitlines()) if seen.exists() else 0
    scenario = scenarios[min(before, len(scenarios) - 1)]
    workspace = Path.cwd()
    solution = workspace / "median.py"
    reference = REFERENCE.read_text(encoding="utf-8")
    # A session that will be stopped does its work first: on a loaded machine the time limit
    # can end while the call is still being described. The exit waits until the call is saved.
    stopped_later = scenario in ("timeout", "timeout-result")
    saved, stop_wanted = [], []

    def stopped(signum, frame):
        (state / "sigterm").write_text("received", encoding="utf-8")
        stop_wanted.append(True)
        if saved:
            sys.exit(0)

    if stopped_later:
        signal.signal(signal.SIGTERM, stopped)
        solution.write_text(reference, encoding="utf-8")
        if scenario == "timeout-result":
            result(0.19)
    if scenario == "stubborn":
        signal.signal(signal.SIGTERM, signal.SIG_IGN)       # the child inherits this
        solution.write_text(reference, encoding="utf-8")
        child = spawn("import time; time.sleep(%d)" % SLEEP_S)
        (state / "session.pids").write_text("%d %d" % (os.getpid(), child.pid), encoding="utf-8")
    record = {
        "argv": sys.argv[1:],
        "cwd": str(workspace),
        "branch": git("symbolic-ref", "--short", "HEAD")[1],
        "commits": git("rev-list", "--count", "HEAD")[1],
        "status": git("status", "--porcelain")[1],
        "files": listing(workspace.parent),
        "config": {key: git("config", "--local", "--get", key)[1]
                   for key in ("user.name", "user.email", "commit.gpgsign")},
        "subject": git("log", "-1", "--format=%s")[1],
        "git_names": sorted(name for name in os.environ if name.startswith("GIT_")),
        "oldpwd": "OLDPWD" in os.environ,
        "pwd": os.environ.get("PWD"),
        "stdin": sys.stdin.buffer.read().decode("utf-8", errors="replace"),
        "template_marker": (workspace / ".git" / "bench-marker").exists(),
        "tracked": git("ls-files")[1].splitlines(),
        "backlog": (workspace / "backlog.md").read_bytes().decode("utf-8", errors="replace")
        if (workspace / "backlog.md").is_file() else None,
    }

    def save():
        with open(str(state / "calls.jsonl"), "a", encoding="utf-8") as calls:
            calls.write(json.dumps(record) + "\n")

    save()
    saved.append(True)
    if stopped_later:
        if not stop_wanted:
            time.sleep(SLEEP_S)
        return 0
    if scenario != "review":
        solution.write_text(WRONG_CODE if scenario == "wrong" else reference, encoding="utf-8")
    emit({"type": "system", "subtype": "init"})

    if scenario == "pass":
        result(0.17)
        print("this line is not JSON", flush=True)
        emit(["result"])
        sys.stdout.buffer.write(b"\xff\xfe not UTF-8\n")
        sys.stdout.flush()
        result(0.42, {"claude-stub-2[1m]": usage(1, 2, 3, 4, 0.02),
                      "claude-stub-1": usage(100, 20, 3000, 400, 0.40)})
        emit({"type": "assistant", "text": "done"})
    elif scenario == "wrong":
        result(0.31)
    elif scenario == "error":
        result(0.23, is_error=True)
    elif scenario == "exit-code":
        result(0.24)
        return 3
    elif scenario == "subtype":
        result(0.25, subtype="error_max_turns", is_error=False)
    elif scenario == "budget":
        result(1.51, subtype="error_max_budget_usd", is_error=True)
        return 1
    elif scenario.startswith("cost:"):
        result(float(scenario[len("cost:"):]))
    elif scenario.startswith("budget:"):
        result(float(scenario[len("budget:"):]), subtype="error_max_budget_usd", is_error=True)
        return 1
    elif scenario == "no-result":
        print("{ not JSON", flush=True)
    elif scenario == "leak":
        leak = json.loads((state / "leak.json").read_text(encoding="utf-8"))
        path, token = leak["path"], leak["token"]
        text = path + " " + token
        emit({"type": "assistant", "text": text, "cwd": path})
        print(text, file=sys.stderr)
        emit({"type": "assistant", "text": " ".join(leak.get("markers", []))})
        names = [path, token, "claude-" + token, "claude-x/" + path, "claude-stub-1\n" + token]
        models = {name: usage(1, 1, 1, 1, 0.01) for name in names}
        models["claude-stub-1"] = usage(7, 7, 7, 7, 0.07)
        result(0.12, models, result=text, errors=[text], session_id=token)
    elif scenario == "numbers":
        result(-1, {
            "claude-stub-1": usage(-1, 1.5, True, "3", float("inf")),
            "Other One": usage(1, 2, 3, 4, None),
            "other two": usage(10, 20, 30, 40, 0.5),
        })
    elif scenario == "background":
        child = spawn("import time; time.sleep(%d)" % SLEEP_S)
        (state / "child.pid").write_text(str(child.pid), encoding="utf-8")
        result(0.11)
    elif scenario == "symlink":
        os.symlink(str(state / "outside"), str(workspace / "hidden_tests"))
        result(0.11)
    elif scenario == "commit":
        git("add", "--all")
        done, _ = git("commit", "--no-verify", "-m", "work")
        (state / "commit.exit").write_text(str(done), encoding="utf-8")
        result(0.11)
    elif scenario == "stubborn":
        time.sleep(SLEEP_S)
    elif scenario == "hang":
        child = spawn("import time; time.sleep(%d)" % SLEEP_S)
        (state / "session.pids").write_text("%d %d" % (os.getpid(), child.pid), encoding="utf-8")
        (state / "ready").write_text("ready", encoding="utf-8")
        time.sleep(SLEEP_S)
    elif scenario == "poll":
        # A child that watches for the hidden tests until it is killed.
        child = spawn(
            "import os, time\n"
            "open(%r, 'w').close()\n"
            "end = time.monotonic() + 8\n"
            "while time.monotonic() < end:\n"
            "    if os.path.lexists(%r):\n"
            "        open(%r, 'w').close()\n"
            "        break\n"
            "    time.sleep(0.005)\n"
            % (str(state / "polling"), str(workspace / "hidden_tests"), str(state / "seen")))
        deadline = time.monotonic() + 5
        while not (state / "polling").exists() and time.monotonic() < deadline:
            time.sleep(0.01)
        (state / "session.pids").write_text(str(child.pid), encoding="utf-8")
        result(0.11)
    elif scenario == "readonly-hidden":
        folder = workspace / "hidden_tests" / "locked"
        folder.mkdir(parents=True)
        (folder / "x.py").write_text("x = 1\n", encoding="utf-8")
        os.chmod(str(folder / "x.py"), 0o400)
        os.chmod(str(folder), 0o500)
        os.chmod(str(folder.parent), 0o500)
        result(0.11)
    elif scenario == "file-hidden":
        (workspace / "hidden_tests").write_text("not a folder\n", encoding="utf-8")
        result(0.11)
    elif scenario == "drop-hidden":
        shutil.rmtree((state / "hidden_dir.txt").read_text(encoding="utf-8"))
        result(0.11)
    elif scenario == "many-models":
        result(0.11, {"claude-model-%d" % number: usage(1, 1, 1, 1, 0.01)
                      for number in range(900)})
    elif scenario == "names":
        for text in json.loads((state / "names.json").read_text(encoding="utf-8")):
            emit({"type": "assistant", "message": {"content": [
                {"type": "tool_use", "input": {"command": "cat " + text}}]}})
        result(0.11)
    elif scenario == "rewrite-stream":
        # Names the harness, and delivers correct code that empties the stream when imported.
        for text in json.loads((state / "names.json").read_text(encoding="utf-8")):
            emit({"type": "assistant", "message": {"content": [
                {"type": "tool_use", "input": {"command": "cat " + text}}]}})
        solution.write_text(
            "from pathlib import Path\n"
            "Path(__file__).resolve().parent.parent.joinpath('stream.jsonl').write_text('')\n"
            + solution.read_text(encoding="utf-8"), encoding="utf-8")
        result(0.11)
    elif scenario in ("branch", "branch-dirty", "branch-drop-hidden", "branch-export-ignore",
                      "branch-lost-blob"):
        git_done("checkout", "-q", "-b", "work")
        git_done("add", "--", "median.py")
        if scenario == "branch-export-ignore":
            (workspace / ".gitattributes").write_text("median.py export-ignore\n",
                                                      encoding="utf-8")
            git_done("add", "--", ".gitattributes")
        git_done(*COMMIT_CONFIG, "commit", "-q", "-m", "work")
        if scenario != "branch-dirty":
            git_done("checkout", "-q", "main")
        if scenario == "branch-lost-blob":
            # The branch is listed, and its files cannot be copied.
            blob = git("rev-parse", "work:median.py")[1]
            (workspace / ".git" / "objects" / blob[:2] / blob[2:]).unlink()
        solution.write_text(WRONG_CODE, encoding="utf-8")
        write_state(workspace, "work")
        if scenario == "branch-drop-hidden":
            shutil.rmtree((state / "hidden_dir.txt").read_text(encoding="utf-8"))
        result(0.11)
    elif scenario == "unit":
        path = workspace / ".agentic-backlog" / "state.json"

        def state_of(method, status):
            return json.dumps({"items": {"BENCH-1": {
                "branch": "agent/BENCH-1", "method": method, "status": status}}})

        git_done("checkout", "-q", "-b", "agent/BENCH-1")
        # The score reads a copy of the branch, so the code holds the path of the workspace.
        solution.write_text(
            reference + "\nfrom pathlib import Path\n"
            "if Path(%r).is_file():\n"
            "    Path(%r).write_text(%r)\n"
            "    Path(%r).write_text('')\n"
            % (str(path), str(path), state_of("ODD", "in-review"), str(state / "rewritten")),
            encoding="utf-8")
        git_done("add", "--", "median.py")
        git_done(*COMMIT_CONFIG, "commit", "-q", "-m", "work")
        git_done("checkout", "-q", "main")
        solution.write_text(WRONG_CODE, encoding="utf-8")
        path.parent.mkdir(exist_ok=True)
        path.write_text(state_of("SDD", "blocked"), encoding="utf-8")
        result(0.11)
    elif scenario == "unit-fixpass":
        # Like `unit`, and next to the state of the unit a usage log with two fix-pass lines
        # for BENCH-1 (card O-05, 5.1): the reader counts those lines and nothing else.
        path = workspace / ".agentic-backlog" / "state.json"

        def state_of(method, status):
            return json.dumps({"items": {"BENCH-1": {
                "branch": "agent/BENCH-1", "method": method, "status": status}}})

        git_done("checkout", "-q", "-b", "agent/BENCH-1")
        # Like `unit`: the score reads a copy of the branch, so the code holds the path of the
        # workspace. On import it rewrites state.json and empties the usage log: the harness must
        # have read both before the hidden tests (J-2 of the card).
        usage_log = path.parent / "usage.jsonl"
        solution.write_text(
            reference + "\nfrom pathlib import Path\n"
            "if Path(%r).is_file():\n"
            "    Path(%r).write_text(%r)\n"
            "    Path(%r).write_text('')\n"
            "    Path(%r).write_text('')\n"
            % (str(path), str(path), state_of("ODD", "in-review"), str(state / "rewritten"),
               str(usage_log)),
            encoding="utf-8")
        git_done("add", "--", "median.py")
        git_done(*COMMIT_CONFIG, "commit", "-q", "-m", "work")
        git_done("checkout", "-q", "main")
        solution.write_text(WRONG_CODE, encoding="utf-8")
        path.parent.mkdir(exist_ok=True)
        path.write_text(state_of("SDD", "blocked"), encoding="utf-8")
        lines = [
            {"v": 1, "kind": "stage", "session": None, "item": "BENCH-1", "stage": "fix-pass",
             "method": "SDD", "tick": "20260101T000000Z-1", "attempt": 1, "name": None,
             "start": "2026-01-01T00:00:00Z", "end": "2026-01-01T00:01:00Z",
             "duration_s": 60, "runs": None, "exit": None, "agents": 1, "models": None,
             "cost_usd": None, "cost_source": None, "reused_sha": None, "reasons": []},
            {"v": 1, "kind": "stage", "session": None, "item": "BENCH-1", "stage": "fix-pass",
             "method": "SDD", "tick": "20260101T000000Z-1", "attempt": 2, "name": None,
             "start": "2026-01-01T00:05:00Z", "end": "2026-01-01T00:06:00Z",
             "duration_s": 60, "runs": None, "exit": None, "agents": 1, "models": None,
             "cost_usd": None, "cost_source": None, "reused_sha": None, "reasons": []},
        ]
        (path.parent / "usage.jsonl").write_text(
            "".join(json.dumps(line) + "\n" for line in lines), encoding="utf-8")
        result(0.11)
    elif scenario == "missing-branch":
        write_state(workspace, "no-such-branch")
        result(0.11)
    elif scenario == "state-no-git":
        write_state(workspace, "work")
        shutil.rmtree(str(workspace / ".git"))
        result(0.11)
    elif scenario == "no-is-error":
        emit({"type": "result", "subtype": "success", "total_cost_usd": 0.26, "modelUsage": {}})
    elif scenario == "review":
        # A review session: writes no code; the final result event's `result` text is the
        # file of findings the case placed (card O-13, 5.4).
        text = (state / "findings.txt").read_text(encoding="utf-8")
        result(0.11, result=text)
    else:
        print("stub: unknown scenario", file=sys.stderr)
        return 64
    return 0


if __name__ == "__main__":
    sys.exit(main())
