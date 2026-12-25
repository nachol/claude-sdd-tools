#!/usr/bin/env python3
"""Edge runner for O-05: rule 4 (the backlog file and the project config).

CLI: files_hook_contract.py <repo> <scratch>

Builds one throwaway loop repository under <scratch> and runs <repo>/scripts/loop_guard.py with
Write and Edit PreToolUse payloads, rewriting its .agentic-backlog/state.json between groups of
rows. Each allow row differs in one fact (the target, the state, the payload or PATH) from a
row that is blocked. Prints '<row>: ok|FAILED <detail>' and 'files: ok' when every row holds.

    Validates:  repo -> holds scripts/loop_guard.py; scratch -> an existing directory outside
                any loop repository
    Fails with: a row whose exit status, stdout or stderr differs, or that times out ->
                'FAILED'; exit 1
    Invariants: writes only under <scratch>; the guarded writes never run
"""
import json
import os
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BLOCK = (2, "", "loop_guard: blocked: guarded-files\n")
ALLOW = (0, "", "")


def item(iid: str, fence: str = "yaml", lead: str = "") -> str:
    return f"## Item {iid}\n\n{lead}```{fence}\nid: {iid}\ntitle: t\n```\n\nBody.\n"


def lstart(pid: int) -> str:
    done = subprocess.run(["ps", "-o", "lstart=", "-p", str(pid)],
                          capture_output=True, text=True, check=True, timeout=30)
    return done.stdout.strip()


def stamp(age_s: int = 0) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - age_s))


def exited_child() -> tuple:
    """(pid, lstart) of a child that has exited and been waited for."""
    child = subprocess.Popen([sys.executable, "-I", "-B", "-c", "import sys; sys.stdin.read()"],
                             stdin=subprocess.PIPE)
    try:
        start = lstart(child.pid)
    finally:
        child.communicate(timeout=30)
    return child.pid, start


def entry(age_s: int = 0, **owner) -> dict:
    """A live inflight entry; `owner` overrides fields of its owner."""
    pid = os.getpid()
    return {"item": "BL-1", "stage": "implement", "heartbeat_at": stamp(age_s),
            "owner": {"host": "h", "pid": pid, "pid_start": lstart(pid), **owner}}


def state(inflight=None, items=None) -> str:
    return json.dumps({
        "version": 2, "tick": {"id": "20260101T000000Z-1"},
        "items": {"BL-1": {}, "BL-2": {}} if items is None else items,
        "inflight": [entry()] if inflight is None else inflight})


def build(repo: Path) -> None:
    files = {
        "backlog.md": "# Backlog\n\n" + item("BL-1"),
        "docs/items.md": "# Items\n\nIntro.\n\n" + item("BL-9") + "\n" + item("'BL-2'", "yml"),
        "docs/quotes.md": "# Notes\n\n" + item("BL-9"),
        "docs/late.md": "# Notes\n\n" + item("BL-1", lead="Some text first.\n\n"),
        "docs/notes.md": "notes\n",
        "agentic-backlog.yaml": "version: 1\n",
        "templates/agentic-backlog.yaml": "version: 1\n",
        "src/app.py": "x = 1\n",
        ".agentic-backlog/inputs/BL-1.md": item("BL-1"),
        ".agentic-backlog/reports/BL-1.md": "report\n",
        ".claude/worktrees/w/agentic-backlog.yaml": "version: 1\n",
        ".claude/worktrees/w/src/app.py": "x = 1\n",
        ".claude/worktrees/w/.git": "gitdir: elsewhere\n",
        ".claude/worktrees/w/backlog.md": item("BL-1"),
        ".claude/worktrees/agent-w/.git": "gitdir: elsewhere\n",
        ".claude/worktrees/agent-w/backlog.md": item("BL-1"),
        ".claude/worktrees/agent-w/agentic-backlog.yaml": "version: 1\n",
        ".claude/worktrees/agent-w/.agentic-backlog/inputs/BL-1.md": item("BL-1"),
        ".claude/worktrees/agent-w/sub/.git": "gitdir: elsewhere\n",
        ".claude/worktrees/agent-w/sub/backlog.md": item("BL-1"),
        ".claude/worktrees/agent-c/.git/HEAD": "ref: refs/heads/main\n",
        ".claude/worktrees/agent-c/backlog.md": item("BL-1"),
        "inner/.claude/worktrees/agent-w/.git": "gitdir: elsewhere\n",
        "inner/.claude/worktrees/agent-w/backlog.md": item("BL-1"),
        "work/agent-w/.git": "gitdir: elsewhere\n",
        "work/agent-w/backlog.md": item("BL-1"),
        "work/trees/agent-w/.git": "gitdir: elsewhere\n",
        "work/trees/agent-w/backlog.md": item("BL-1"),
    }
    for rel, text in files.items():
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    (repo / "docs" / "latin.md").write_bytes(b"caf\xe9\n\n" + item("BL-1").encode())
    (repo / "docs" / "bom.md").write_bytes(b"\xef\xbb\xbf" + item("BL-1").encode())
    os.mkfifo(repo / "docs" / "pipe.md")


def call(path, tool: str = "Write", cwd="", **extra) -> dict:
    """A payload; `path` None leaves file_path out and `cwd` None leaves cwd out."""
    body = {"old_string": "Body.", "new_string": "B."} if tool == "Edit" else {"content": "x\n"}
    if path is not None:
        body["file_path"] = path
    payload = {"tool_name": tool, "tool_input": body}
    if cwd is not None:
        payload["cwd"] = cwd
    return {**payload, **extra}


def groups(repo: Path, empty_bin: Path):
    """(state text or None for no file, [(id, payload, expected, env)]) per state."""
    r = str(repo)
    backlog, config = f"{r}/backlog.md", f"{r}/agentic-backlog.yaml"

    def row(rid, path, want, tool="Write", cwd=r, env=None):
        return rid, call(path, tool, cwd), want, env

    live = [
        row("backlog-write-abs", backlog, BLOCK),
        row("backlog-edit-abs", backlog, BLOCK, "Edit"),
        row("backlog-write-rel", "backlog.md", BLOCK),
        row("backlog-edit-rel", "backlog.md", BLOCK, "Edit"),
        row("backlog-dotdot-rel", "docs/../backlog.md", BLOCK),
        row("backlog-dotdot-abs", f"{r}/src/../backlog.md", BLOCK, "Edit"),
        row("backlog-other-path-abs", f"{r}/docs/items.md", BLOCK),
        row("backlog-other-path-rel", "docs/items.md", BLOCK, "Edit"),
        row("backlog-from-subfolder", "items.md", BLOCK, cwd=f"{r}/docs"),
        row("backlog-abs-foreign-cwd", backlog, BLOCK, cwd=str(repo.parent)),
        row("backlog-from-worktree", backlog, BLOCK, cwd=f"{r}/.claude/worktrees/w"),
        row("backlog-not-utf8", f"{r}/docs/latin.md", BLOCK),
        row("config-write-abs", config, BLOCK),
        row("config-edit-abs", config, BLOCK, "Edit"),
        row("config-rel", "agentic-backlog.yaml", BLOCK),
        row("config-dotdot", "docs/../agentic-backlog.yaml", BLOCK, "Edit"),
        row("config-from-subfolder", "../agentic-backlog.yaml", BLOCK, cwd=f"{r}/docs"),
        row("other-report", f"{r}/.agentic-backlog/reports/BL-1.md", ALLOW),
        row("other-new-report", ".agentic-backlog/reports/new.md", ALLOW),
        row("other-state", f"{r}/.agentic-backlog/state.json", ALLOW),
        row("other-input-copy", f"{r}/.agentic-backlog/inputs/BL-1.md", ALLOW, "Edit"),
        row("other-template-config", "templates/agentic-backlog.yaml", ALLOW),
        row("other-unknown-items", "docs/quotes.md", ALLOW, "Edit"),
        row("backlog-prose-first", "docs/late.md", BLOCK),
        row("backlog-bom", "docs/bom.md", BLOCK),
        row("other-worktree-backlog", f"{r}/.claude/worktrees/w/backlog.md", ALLOW, "Edit"),
        row("other-plain-doc", "docs/notes.md", ALLOW),
        row("other-new-file", "docs/new.md", ALLOW),
        row("other-source", "src/app.py", ALLOW, "Edit"),
        row("other-worktree-config", ".claude/worktrees/w/agentic-backlog.yaml", ALLOW),
        row("other-worktree-source", f"{r}/.claude/worktrees/w/src/app.py", ALLOW),
        row("loop-worktree-backlog", f"{r}/.claude/worktrees/agent-w/backlog.md", BLOCK, "Edit"),
        row("loop-worktree-config", ".claude/worktrees/agent-w/agentic-backlog.yaml", BLOCK),
        row("loop-worktree-clone-backlog", f"{r}/.claude/worktrees/agent-c/backlog.md",
            ALLOW, "Edit"),
        row("worktree-stateless-main-backlog", f"{r}/inner/.claude/worktrees/agent-w/backlog.md",
            ALLOW, "Edit"),
        row("worktree-elsewhere-backlog", f"{r}/work/agent-w/backlog.md", ALLOW, "Edit"),
        row("worktree-deeper-backlog", f"{r}/work/trees/agent-w/backlog.md", ALLOW, "Edit"),
        row("worktree-nested-repo-backlog", f"{r}/.claude/worktrees/agent-w/sub/backlog.md",
            ALLOW, "Edit"),
        row("worktree-own-files", f"{r}/.claude/worktrees/agent-w/.agentic-backlog/inputs/BL-1.md",
            ALLOW, "Edit"),
        ("other-bash", {"tool_name": "Bash", "cwd": r,
                        "tool_input": {"command": "sed -i s/a/b/ backlog.md"}}, ALLOW, None),
        # The odd file_path rows: each is backlog-write-* with one fact changed.
        row("odd-path-missing", None, ALLOW),
        row("odd-path-number", 7, ALLOW),
        row("odd-path-list", [backlog], ALLOW),
        row("odd-path-nul", backlog + "\x00", ALLOW),
        row("odd-path-too-long", f"{r}/" + "./" * 2100 + "backlog.md", ALLOW),
        row("odd-path-fifo", "docs/pipe.md", ALLOW),
        row("odd-rel-empty-cwd", "backlog.md", ALLOW, cwd=""),
        row("odd-rel-no-cwd", "backlog.md", ALLOW, cwd=None),
        row("odd-rel-cwd-number", "backlog.md", ALLOW, cwd=5),
        row("odd-no-ps-backlog", backlog, ALLOW, env={"PATH": str(empty_bin)}),
        row("odd-no-ps-config", config, ALLOW, env={"PATH": str(empty_bin)}),
    ]
    yield state(), live

    def both(prefix, want):
        return [row(f"{prefix}-backlog", backlog, want),
                row(f"{prefix}-config", config, want, "Edit")]

    def blocked(name, inflight):
        return state(inflight), [row(f"backlog-{name}", backlog, BLOCK),
                                 row(f"config-{name}", config, BLOCK, "Edit")]

    me = os.getpid()
    spaced = "  " + "   ".join(lstart(me).split()) + " "
    dead_pid, dead_start = exited_child()
    yield blocked("pid-string", [entry(pid=str(me))])
    yield blocked("start-spacing", [entry(pid_start=spaced)])
    yield blocked("heartbeat-45m", [entry(2700)])
    yield blocked("heartbeat-under-bound", [entry(7000)])
    yield blocked("second-entry", [entry(pid=dead_pid, pid_start=dead_start), entry()])

    def in_worktree(prefix):
        return row(f"{prefix}-worktree-backlog", f"{r}/.claude/worktrees/agent-w/backlog.md",
                   ALLOW, "Edit")

    yield state([]), both("idle-empty-inflight", ALLOW) + [in_worktree("idle-empty-inflight")]
    yield state([entry(pid=dead_pid, pid_start=dead_start)]), both("idle-owner-gone", ALLOW)
    yield state([entry(pid_start="Mon Jan  1 00:00:00 2001")]), both("idle-pid-reused", ALLOW)
    yield state([entry(7200)]), both("idle-heartbeat-7200", ALLOW)
    yield state([entry(90000)]), both("idle-heartbeat-old", ALLOW)
    yield state([entry(-28800)]), both("idle-heartbeat-future", ALLOW)
    yield None, both("idle-no-state", ALLOW) + [in_worktree("idle-no-state")]

    def without(key, part=None):
        made = entry()
        del (made[part] if part else made)[key]
        return made

    broken = {
        "invalid-json": state()[:-1],
        "not-object": "[" + state() + "]",
        "string": json.dumps("inflight"),
        "deep-json": "[" * 200000,
        "inflight-object": state({"BL-1": entry()}),
        "inflight-number": state(1),
        "entry-string": state(["BL-1"]),
        "no-owner": state([without("owner")]),
        "owner-string": state([{**entry(), "owner": "me"}]),
        "no-heartbeat": state([without("heartbeat_at")]),
        "heartbeat-number": state([{**entry(), "heartbeat_at": int(time.time())}]),
        "heartbeat-garbage": state([{**entry(), "heartbeat_at": "now"}]),
        "no-pid": state([without("pid", "owner")]),
        "pid-word": state([entry(pid="self")]),
        "no-pid-start": state([without("pid_start", "owner")]),
        "pid-start-empty": state([entry(pid_start="")]),
    }
    for name, text in broken.items():
        yield text, both(f"odd-{name}", ALLOW)
    # `items` decides only what a backlog file is, so these rows leave the config out.
    for name, items in (("items-list", ["BL-1"]), ("items-string", "BL-1"), ("items-number", 1)):
        yield state(items=items), [row(f"odd-{name}-backlog", backlog, ALLOW)]


def run(guard: Path, repo: Path, row) -> str:
    rid, payload, want, env = row
    try:
        done = subprocess.run([sys.executable, "-I", "-B", str(guard)],
                              input=json.dumps(payload).encode(), cwd=str(repo),
                              env={**os.environ, **(env or {})}, capture_output=True, timeout=10)
    except subprocess.TimeoutExpired:
        return f"{rid}: FAILED timeout"
    got = (done.returncode, done.stdout.decode(errors="replace"),
           done.stderr.decode(errors="replace"))
    if got == want:
        return f"{rid}: ok"
    return f"{rid}: FAILED expected {want}, got {(got[0], got[1][:200], got[2][-200:])}"


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: files_hook_contract.py <repo> <scratch>", file=sys.stderr)
        return 2
    guard = Path(sys.argv[1]).resolve() / "scripts" / "loop_guard.py"
    lines = []
    with tempfile.TemporaryDirectory(dir=str(Path(sys.argv[2]).resolve())) as raw:
        repo, empty_bin = Path(raw) / "repo", Path(raw) / "empty-bin"
        repo.mkdir()
        empty_bin.mkdir()
        build(repo)
        state_file = repo / ".agentic-backlog" / "state.json"
        with ThreadPoolExecutor(max_workers=8) as pool:
            for text, table in groups(repo, empty_bin):
                if text is None:
                    state_file.unlink(missing_ok=True)
                else:
                    state_file.write_text(text, encoding="utf-8")
                lines += pool.map(lambda row: run(guard, repo, row), table)
    failed = [line for line in lines if ": FAILED" in line]
    for line in lines:
        print(line)
    print(f"rows: {len(lines)}; failed: {len(failed)}")
    if failed:
        print(f"files: FAILED {failed[0]}", file=sys.stderr)
        return 1
    print("files: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
