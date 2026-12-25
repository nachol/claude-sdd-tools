#!/usr/bin/env python3
"""agentic_forge_selftest.py — self-test of the forge helper, scripts/agentic_forge.py.

Usage:
  agentic_forge_selftest.py <repo>

Prints '<case>: ok|FAILED <detail>' per case, then 'cases: <n>; ok: <n>; failed: <n>'.
Exit 0 iff every case passes; 2 on wrong usage.

Each case runs the helper as a subprocess (never imports it) inside a throwaway git
repository. PATH holds only a temporary directory with a `git` link and fake `glab`
and `gh` executables, so the real tools cannot be reached; both fakes log argv and
stdin. Cards: odd/P170-gitlab/outcomes/O-01-gitlab-mr-and-host-stop.md (AC-1 to AC-6) and
O-02-gitlab-merge-detection-and-reconstruction.md (AC-1 to AC-5, `state-*` and `loop-*`) and
O-03-gitlab-pipeline-results.md (AC-1 to AC-6, `ci-*`, `log-*` and `rerun-*`) and
O-04-gitlab-auto-merge.md (AC-1 to AC-6, `merge-*`) and
O-05-gitlab-block-and-unblock.md (AC-1 to AC-6, `draft-*`, `comments-*` and `label-*`) and
odd/P200-merge-queue/outcomes/O-05-gitlab-queue.md (AC-1 and AC-2, `loop-open-*` and
`label-add-*`). Only a `merge-*` sandbox may call the
merge endpoint, and only as `PUT` on MR 7.
"""
from __future__ import annotations

import json
import os
import runpy
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

HELPER_REL = Path("scripts") / "agentic_forge.py"
HARNESS_TIMEOUT_S = 12      # the harness's own bound on one helper run
HANG_BOUND_S = 8.0          # a hanging call with --timeout 1 (one retry) ends well within this
FAKE_HANG_S = 20            # how long a hanging fake sleeps

PROJECT = "example-group/example-project"
NESTED = "example-group/example-subgroup/example-project"
ENCODED = "example-group%2Fexample-project"
ORIGIN = "https://gitlab.com/" + PROJECT + ".git"
ME = "example-loop-user"
TOKEN = "glpat-FAKE-SECRET-TOKEN-0000"
URL_SECRET = "FAKE-URL-SECRET-0000"
BRANCH = "agent/P1-item"
MR_LIST = "projects/" + ENCODED + "/merge_requests"
MERGE_PATH = MR_LIST + "/7/merge"
BLOCK = ('<!-- agentic-backlog-state {"version":1,"item":"P1-item","status":"in-review",'
         '"method":"ODD","artifacts":"odd/<slug>/map.md","outcome":"O-01",'
         '"branch":"agent/P1-item","pr":"https://gitlab.com/' + PROJECT + '/-/merge_requests/7",'
         '"attempts":1,"block_kind":null,"blocked_at":null,"guidance":"a \\"b\\" \\\\ /c \u00e9",'
         '"refine_pending":"","failed_stage":null} -->')

# The fake is one program installed as `glab` and `gh`; it reads ../scenario.json and
# appends one JSON line per call to ../<name>.log. A PUT stores the description so that a
# later GET of the same MR returns it.
FAKE = r'''
import json, os, sys, time, urllib.parse
name = os.path.basename(sys.argv[0])
root = os.path.dirname(os.path.dirname(os.path.abspath(sys.argv[0])))
argv = sys.argv[1:]
stdin = sys.stdin.buffer.read().decode("utf-8", "replace") if not sys.stdin.isatty() else ""
method, hostname, path, rest = None, None, None, list(argv[1:])
while rest:
    arg = rest.pop(0)
    key, eq, value = arg.partition("=") if arg.startswith("--") else (arg, "", "")
    if key in ("--method", "-X", "--hostname", "-H", "--header", "--input"):
        if not eq:
            value = rest.pop(0) if rest else ""
        if key in ("--method", "-X"):
            method = value
        elif key == "--hostname":
            hostname = value
    elif not arg.startswith("-") and path is None:
        path = arg
with open(os.path.join(root, "scenario.json"), encoding="utf-8") as handle:
    scenario = json.load(handle)
log = os.path.join(root, name + ".log")
with open(log, "a", encoding="utf-8") as handle:
    handle.write(json.dumps({"argv": argv, "stdin": stdin, "method": method,
                             "hostname": hostname, "path": path, "pid": os.getpid()}) + "\n")
if name == "gh":
    spec = scenario["gh"]
    if spec.get("hang"):
        time.sleep(%d)
    sys.stderr.write("gh: %s\n")
    sys.stderr.write(spec.get("err", ""))
    sys.exit(spec.get("exit", 1))
method = method or "GET"
split = urllib.parse.urlsplit((path or "").lstrip("/"))
query = dict(urllib.parse.parse_qsl(split.query))
reply = None
for route in scenario["routes"]:
    if route["method"] == method and route["path"] == split.path:
        with open(log, encoding="utf-8") as handle:
            calls = [json.loads(line) for line in handle]
        seen = sum(1 for c in calls if (c["method"] or "GET") == method
                   and urllib.parse.urlsplit((c["path"] or "").lstrip("/")).path == split.path)
        if "pages" in route:
            index = int(query.get("page", "1")) - 1
            reply = route["pages"][index] if index < len(route["pages"]) else {"body": []}
        else:
            reply = route["replies"][min(seen, len(route["replies"])) - 1]
        break
if reply is None:
    reply = {"status": 404, "body": {"message": "404 Not Found"}}
if reply.get("hang"):
    sys.stderr.write("PRIVATE-TOKEN: %s\n")
    sys.stderr.flush()
    time.sleep(%d)
store = os.path.join(root, "store-" + urllib.parse.quote(split.path, safe=""))
body = reply.get("body")
if reply.get("stateful"):
    if method == "PUT":
        with open(store, "w", encoding="utf-8") as handle:
            handle.write(json.loads(stdin)["description"])
    elif os.path.exists(store):
        with open(store, encoding="utf-8") as handle:
            body = dict(body, description=handle.read())
status = reply.get("status", 200)
if "file" in reply:
    sys.stderr.write("n" * reply.get("noise", 0))
    sys.stderr.flush()
    with open(reply["file"], "rb") as handle:
        sys.stdout.buffer.write(handle.read())
    sys.stdout.flush()
    if reply.get("then_hang"):
        time.sleep(%d)
else:
    sys.stdout.write(reply["raw"] if "raw" in reply else json.dumps(body))
sys.stderr.write("debug: PRIVATE-TOKEN: %s\n")
if status is None:
    sys.stderr.write("glab: Get \"https://gitlab.com/api/v4/\": dial tcp: connection refused %s\n")
    sys.exit(1)
if status >= 300:
    sys.stderr.write("glab: %%d Failure %s (HTTP %%d)\n" %% (status, status))
    sys.exit(1)
''' % (FAKE_HANG_S, TOKEN, TOKEN, FAKE_HANG_S, FAKE_HANG_S, TOKEN, TOKEN, TOKEN)


class Failed(Exception):
    """One assertion of a case did not hold."""


def check(condition: bool, detail: str) -> None:
    if not condition:
        raise Failed(detail)


def short(value: object) -> str:
    text = repr(value)
    return text if len(text) <= 200 else text[:200] + "..."


def equal(actual: object, expected: object, what: str) -> None:
    check(actual == expected, "{}: expected {}, got {}".format(what, short(expected), short(actual)))


# --- Sandbox -----------------------------------------------------------------

class Result:
    def __init__(self, code: int, out: str, err: str, seconds: float) -> None:
        self.code, self.out, self.err, self.seconds = code, out, err, seconds


class Sandbox:
    """A temporary git repository plus a private PATH with the fakes."""

    def __init__(self, tmp: Path, helper: Path, origin: Optional[str] = ORIGIN,
                 routes: Optional[List[Dict[str, Any]]] = None,
                 gh: Optional[Dict[str, Any]] = None, tools: Tuple[str, ...] = ("glab", "gh"),
                 merge: bool = False) -> None:
        self.root, self.helper = tmp, helper
        self.merge = merge          # the merge call of MR 7 is allowed
        self.repo, self.bin = tmp / "repo", tmp / "bin"
        self.repo.mkdir()
        self.bin.mkdir()
        git = shutil.which("git")
        if git is None:
            raise Failed("setup: git not found")
        (self.bin / "git").symlink_to(git)
        for name in tools:
            fake = self.bin / name
            fake.write_text("#!{} -IS\n{}".format(sys.executable, FAKE), encoding="utf-8")
            fake.chmod(0o755)
        (tmp / "scenario.json").write_text(
            json.dumps({"routes": routes or [], "gh": gh or {"exit": 1}}), encoding="utf-8")
        self.env = {"PATH": str(self.bin), "HOME": str(tmp), "LANG": "C.UTF-8",
                    "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}
        self.git("init", "-q", "-b", "main")
        (self.repo / "tracked.txt").write_text("one\n", encoding="utf-8")
        self.git("add", "-A")
        self.git("-c", "user.name=Example", "-c", "user.email=example@example.invalid",
                 "commit", "-q", "-m", "init")
        (self.repo / "tracked.txt").write_text("two\n", encoding="utf-8")   # dirty tree
        (self.repo / "untracked.txt").write_text("new\n", encoding="utf-8")
        if origin is not None:
            self.git("remote", "add", "origin", origin)

    def git(self, *args: str) -> str:
        done = subprocess.run([str(self.bin / "git"), *args], cwd=str(self.repo), env=self.env,
                              capture_output=True, timeout=HARNESS_TIMEOUT_S)
        if done.returncode != 0:
            raise Failed("setup: git {} failed: {}".format(args[0], done.stderr.decode(errors="replace")))
        return done.stdout.decode("utf-8", errors="replace")

    def snapshot(self) -> Tuple[object, ...]:
        files = sorted((p.name, p.read_bytes()) for p in self.repo.iterdir() if p.is_file())
        return (self.git("for-each-ref"), self.git("symbolic-ref", "HEAD"),
                self.git("rev-parse", "HEAD"), self.git("status", "--porcelain"), files)

    def file(self, name: str, data: bytes) -> str:
        path = self.root / name
        path.write_bytes(data)
        return str(path)

    def run(self, *args: str, timeout: int = 10) -> Result:
        started = time.monotonic()
        process = subprocess.Popen(
            [sys.executable, "-I", "-B", str(self.helper), "--timeout", str(timeout), *args],
            cwd=str(self.repo), env=self.env, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
        try:
            out, err = process.communicate(timeout=HARNESS_TIMEOUT_S)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.communicate()
            raise Failed("helper still running after {} s".format(HARNESS_TIMEOUT_S))
        result = Result(process.returncode, out.decode("utf-8", errors="replace"),
                        err.decode("utf-8", errors="replace"), time.monotonic() - started)
        for secret, what in ((TOKEN, "token"), (URL_SECRET, "URL credential")):
            check(secret not in result.out + result.err, what + " in the output")
        return result

    def calls(self, name: str) -> List[Dict[str, Any]]:
        log = self.root / (name + ".log")
        if not log.exists():
            return []
        return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]

    def glab_calls(self) -> List[Dict[str, Any]]:
        """The glab log, after the checks that hold for every call: `api` only, pinned
        hostname, no merge endpoint (but the exact merge call in a `merge` sandbox) and no
        merge-when-pipeline-succeeds field."""
        calls = self.calls("glab")
        for call in calls:
            check(call["argv"][:1] == ["api"], "glab subcommand is not `api`: " + short(call["argv"]))
            equal(call["hostname"], "gitlab.com", "glab --hostname")
            path = urllib.parse.urlsplit(call["path"] or "").path
            if path.rstrip("/").endswith("/merge"):
                check(self.merge and (call["method"], (call["path"] or "").lstrip("/")) == ("PUT", MERGE_PATH),
                      "merge endpoint called")
            check("merge_when_pipeline_succeeds" not in call["stdin"] + short(call["argv"])
                  and "auto_merge" not in call["stdin"] + short(call["argv"]), "merge field sent")
        return calls

    def writes(self) -> List[Dict[str, Any]]:
        return [c for c in self.glab_calls() if (c["method"] or "GET") != "GET"]


def success(result: Result) -> Any:
    check(result.code == 0, "exit {} (stderr {})".format(result.code, short(result.err)))
    try:
        return json.loads(result.out)
    except ValueError:
        raise Failed("stdout is not one JSON value: " + short(result.out))


def failure(result: Result, line: str) -> None:
    equal(result.code, 1, "exit status")
    equal(result.err, line + "\n", "stderr")
    equal(result.out, "", "stdout")


def usage(result: Result, operation: str) -> None:
    equal(result.code, 2, "exit status")
    prefix = "forge: {}: usage (".format(operation)
    check(result.err.startswith(prefix) and result.err.endswith(")\n") and result.err.count("\n") == 1,
          "stderr is not one usage line: " + short(result.err))
    equal(result.out, "", "stdout")


# --- Fixtures ----------------------------------------------------------------

def gitlab_mr(iid: int, state: str = "opened", draft: bool = False, author: str = ME,
              source: int = 1) -> Dict[str, Any]:
    return {"iid": iid, "state": state, "draft": draft,
            "web_url": "https://gitlab.com/{}/-/merge_requests/{}".format(PROJECT, iid),
            "source_branch": BRANCH, "target_branch": "main", "sha": "{:040x}".format(iid),
            "source_project_id": source, "target_project_id": 1,
            "author": {"username": author},
            "merged_at": "2026-01-02T03:04:05Z" if state == "merged" else None}


def normalized(iid: int, state: str = "OPEN", draft: bool = False) -> Dict[str, Any]:
    return {"number": iid, "state": state, "isDraft": draft,
            "url": "https://gitlab.com/{}/-/merge_requests/{}".format(PROJECT, iid),
            "headRefName": BRANCH, "headRefOid": "{:040x}".format(iid),
            "isCrossRepository": False, "author": {"login": ME},
            "mergedAt": "2026-01-02T03:04:05Z" if state == "MERGED" else None}


def route(method: str, path: str, *replies: Dict[str, Any]) -> Dict[str, Any]:
    return {"method": method, "path": path, "replies": list(replies)}


def user_route(*replies: Dict[str, Any]) -> Dict[str, Any]:
    return route("GET", "user", *(replies or ({"body": {"username": ME, "id": 5}},)))


def listed(*pages: List[Dict[str, Any]]) -> Dict[str, Any]:
    """The MR list route, one reply per page."""
    return {"method": "GET", "path": MR_LIST, "pages": [{"body": page} for page in pages]}


Case = Callable[[Path, Path], None]
CASES: List[Tuple[str, Case]] = []


def case(name: str) -> Callable[[Case], Case]:
    def register(function: Case) -> Case:
        CASES.append((name, function))
        return function
    return register


# --- AC-1: detect ------------------------------------------------------------

def detect_case(name: str, origin: Optional[str], provider: str, project: Optional[str] = None,
                no_host: bool = False, flags: Tuple[str, ...] = ()) -> None:
    def run(tmp: Path, helper: Path) -> None:
        sandbox = Sandbox(tmp, helper, origin=origin)
        value = success(sandbox.run("detect", *flags))
        check(isinstance(value, dict) and set(value) == {"provider", "host", "project"},
              "keys: " + short(value))
        if provider == "gitlab":
            equal(value, {"provider": "gitlab", "host": "gitlab.com", "project": project}, "result")
        else:
            equal(value["provider"], provider, "provider")
        if no_host:
            equal((value["host"], value["project"]), (None, None), "host and project")
        equal(sandbox.calls("gh"), [], "gh calls")
        equal(sandbox.calls("glab"), [], "glab calls")
    case(name)(run)


_AUTH = "oauth2:" + URL_SECRET + "@"
detect_case("detect-gitlab-https", "https://gitlab.com/" + PROJECT, "gitlab", PROJECT)
detect_case("detect-gitlab-https-credentials", "https://" + _AUTH + "gitlab.com/" + PROJECT + ".git",
            "gitlab", PROJECT)
detect_case("detect-gitlab-scp", "git@gitlab.com:" + PROJECT + ".git", "gitlab", PROJECT)
detect_case("detect-gitlab-ssh-port", "ssh://git@gitlab.com:22/" + PROJECT + ".git", "gitlab", PROJECT)
detect_case("detect-gitlab-nested", "git@gitlab.com:" + NESTED + ".git", "gitlab", NESTED)
detect_case("detect-gitlab-dot-git", "https://gitlab.com/" + PROJECT + ".git", "gitlab", PROJECT)
detect_case("detect-gitlab-trailing-slash", "https://gitlab.com/" + PROJECT + "/", "gitlab", PROJECT)
detect_case("detect-github-https", "https://" + _AUTH + "github.com/" + PROJECT + ".git", "github")
detect_case("detect-github-scp", "git@github.com:" + PROJECT + ".git", "github")
detect_case("detect-local-no-origin", None, "github", no_host=True)
detect_case("detect-local-path", "/srv/git/example-project.git", "github", no_host=True)
detect_case("detect-local-relative", "../gitlab.com:example-project.git", "github", no_host=True)
detect_case("detect-local-file", "file:///srv/git/example-project.git", "github", no_host=True)
detect_case("detect-rest-other-host", "https://" + _AUTH + "git.example.com/" + PROJECT, "github",
            flags=("--rest",))
detect_case("detect-rest-gitlab", ORIGIN, "gitlab", PROJECT, flags=("--rest",))


# --- AC-2: other hosts -------------------------------------------------------

OTHER = "https://" + _AUTH + "git.example.com/" + PROJECT + ".git"


@case("detect-other-gh-ok")
def _other_gh_ok(tmp: Path, helper: Path) -> None:
    sandbox = Sandbox(tmp, helper, origin=OTHER, gh={"exit": 0})
    equal(success(sandbox.run("detect"))["provider"], "github", "provider")
    calls = sandbox.calls("gh")
    check(len(calls) == 1 and calls[0]["argv"][:2] == ["repo", "view"], "gh calls: " + short(calls))
    equal(sandbox.calls("glab"), [], "glab calls")


@case("detect-other-underscore-alias")
def _other_underscore(tmp: Path, helper: Path) -> None:
    sandbox = Sandbox(tmp, helper, origin="git@github_work:" + PROJECT + ".git", gh={"exit": 0})
    equal(success(sandbox.run("detect"))["provider"], "github", "provider")


def foreign_case(name: str, origin: str, host: str, gh: Optional[Dict[str, Any]], timeout: int = 10) -> None:
    def run(tmp: Path, helper: Path) -> None:
        tools = ("glab", "gh") if gh is not None else ("glab",)
        sandbox = Sandbox(tmp, helper, origin=origin, gh=gh, tools=tools)
        before = sandbox.snapshot()
        result = sandbox.run("detect", timeout=timeout)
        failure(result, "forge: detect: unsupported (host {})".format(host))
        check(result.seconds < HANG_BOUND_S, "took {:.1f} s".format(result.seconds))
        equal(sandbox.snapshot(), before, "repository state")
        equal(sandbox.calls("glab"), [], "glab calls")
    case(name)(run)


FOREIGN = {"exit": 1, "err": "none of the git remotes configured for this repository point to a "
           "known GitHub host.\n"}

foreign_case("detect-foreign-gh-unknown", OTHER, "git.example.com", FOREIGN)
foreign_case("detect-foreign-lookalike", "git@gitlab.com.example.org:" + PROJECT + ".git",
             "gitlab.com.example.org", FOREIGN)


def kept_case(name: str, origin: str, gh: Optional[Dict[str, Any]], timeout: int = 10) -> None:
    """A repository that works on GitHub today stays `github`."""
    def run(tmp: Path, helper: Path) -> None:
        tools = ("glab", "gh") if gh is not None else ("glab",)
        sandbox = Sandbox(tmp, helper, origin=origin, gh=gh, tools=tools)
        result = sandbox.run("detect", timeout=timeout)
        equal(success(result)["provider"], "github", "provider")
        check(result.seconds < HANG_BOUND_S, "took {:.1f} s".format(result.seconds))
    case(name)(run)


kept_case("detect-other-gh-transient", OTHER, {"exit": 1, "err": "HTTP 502\n"})
kept_case("detect-other-gh-hangs", OTHER, {"hang": True}, timeout=1)
kept_case("detect-other-gh-missing", OTHER, None)
kept_case("detect-other-loopback", "http://p@127.0.0.1:8080/git/o/r", FOREIGN)
kept_case("detect-other-loopback-ipv6", "http://p@[::1]:80/git/o/r", FOREIGN)
kept_case("detect-other-odd-alias", "gh+work:o/r.git", {"exit": 0})


# --- AC-3: login -------------------------------------------------------------

@case("login-ok")
def _login_ok(tmp: Path, helper: Path) -> None:
    sandbox = Sandbox(tmp, helper, routes=[user_route()])
    equal(success(sandbox.run("login")), {"login": ME}, "result")
    equal([(c["method"] or "GET", c["path"].lstrip("/")) for c in sandbox.glab_calls()],
          [("GET", "user")], "glab calls")
    equal(sandbox.calls("gh"), [], "gh calls")


def login_case(name: str, kind: str, reply: Optional[Dict[str, Any]], timeout: int = 10) -> None:
    def run(tmp: Path, helper: Path) -> None:
        if reply is None:
            sandbox = Sandbox(tmp, helper, tools=("gh",))
        else:
            sandbox = Sandbox(tmp, helper, routes=[user_route(reply)])
        result = sandbox.run("login", timeout=timeout)
        failure(result, "forge: login: " + kind)
        check(result.seconds < HANG_BOUND_S, "took {:.1f} s".format(result.seconds))
        if reply is not None:
            count = len(sandbox.glab_calls())
            check(1 <= count <= (2 if kind == "transient" else 1), "glab calls: {}".format(count))
        equal(sandbox.calls("gh"), [], "gh calls")
    case(name)(run)


def _error(status: Optional[int]) -> Dict[str, Any]:
    return {"status": status, "body": {"message": "failure " + TOKEN}}


login_case("login-unavailable", "unavailable", None)
login_case("login-401", "auth", _error(401))
login_case("login-403", "permission", _error(403))
login_case("login-404", "not-found", _error(404))
login_case("login-500", "transient", _error(500))
login_case("login-503", "transient", _error(503))
login_case("login-no-status", "transient", _error(None))
login_case("login-hang", "transient", {"hang": True}, timeout=1)


# --- AC-4: pr-create ---------------------------------------------------------

REPORT = "Report line\n\n" + BLOCK + "\n"


def create(sandbox: Sandbox, *extra: str, timeout: int = 10, title: str = "P1 item",
           body: str = REPORT) -> Result:
    return sandbox.run("pr-create", "--base", "main", "--head", BRANCH, "--title", title,
                       "--body-file", sandbox.file("body.md", body.encode("utf-8")), *extra,
                       timeout=timeout)


def posts(sandbox: Sandbox) -> List[Dict[str, Any]]:
    writes = sandbox.writes()
    for call in writes:
        equal((call["method"], call["path"].lstrip("/")), ("POST", MR_LIST), "write call")
    return writes


def created_case(name: str, draft: bool) -> None:
    def run(tmp: Path, helper: Path) -> None:
        # A fork MR and another author's MR on the branch are not loop MRs: still create.
        others = [gitlab_mr(3, source=2), gitlab_mr(2, author="example-other-user"),
                  gitlab_mr(1, state="closed")]
        sandbox = Sandbox(tmp, helper, routes=[
            user_route(), listed(others),
            route("POST", MR_LIST, {"status": 201, "body": gitlab_mr(7, draft=draft)})])
        value = success(create(sandbox, *(("--draft",) if draft else ())))
        equal(value, {"created": True, "pr": normalized(7, draft=draft)}, "result")
        sent = posts(sandbox)
        equal(len(sent), 1, "POST count")
        equal(json.loads(sent[0]["stdin"]),
              {"source_branch": BRANCH, "target_branch": "main",
               "title": ("Draft: " if draft else "") + "P1 item", "description": REPORT},
              "POST payload")
        equal(sandbox.calls("gh"), [], "gh calls")
    case(name)(run)


created_case("create-new", False)
created_case("create-draft", True)


@case("create-existing")
def _create_existing(tmp: Path, helper: Path) -> None:
    sandbox = Sandbox(tmp, helper, routes=[user_route(), listed([gitlab_mr(7)])])
    equal(success(create(sandbox)), {"created": False, "pr": normalized(7)}, "result")
    equal(posts(sandbox), [], "writes")
    equal(sandbox.calls("gh"), [], "gh calls")


def failed_post_case(name: str, reply: Dict[str, Any], found: bool, kind: str, timeout: int = 10) -> None:
    """The list is empty before the POST; the re-read finds the MR only when `found`."""
    def run(tmp: Path, helper: Path) -> None:
        after = [gitlab_mr(7)] if found else []
        sandbox = Sandbox(tmp, helper, routes=[
            user_route(), route("GET", MR_LIST, {"body": []}, {"body": after}),
            route("POST", MR_LIST, reply)])
        result = create(sandbox, timeout=timeout)
        if found:
            value = success(result)
            equal(value.get("pr"), normalized(7), "pr")
        else:
            failure(result, "forge: pr-create: " + kind)
        check(result.seconds < HANG_BOUND_S, "took {:.1f} s".format(result.seconds))
        equal(len(posts(sandbox)), 1, "POST count")
        lists = [c for c in sandbox.glab_calls()
                 if (c["method"] or "GET") == "GET" and "merge_requests" in c["path"]]
        check(len(lists) >= 2, "no re-read after the failed POST")
        equal(sandbox.calls("gh"), [], "gh calls")
    case(name)(run)


failed_post_case("create-post-500-found", _error(500), True, "")
failed_post_case("create-post-500-missing", _error(500), False, "transient")
failed_post_case("create-post-409-found", _error(409), True, "")
failed_post_case("create-post-409-missing", _error(409), False, "rejected")
failed_post_case("create-post-hang-found", {"hang": True}, True, "", timeout=1)


# --- AC-5: descriptions ------------------------------------------------------

MR_ONE = MR_LIST + "/7"


def edit(sandbox: Sandbox, data: bytes) -> Result:
    return sandbox.run("pr-edit-body", "--number", "7", "--body-file", sandbox.file("body.md", data))


def mr_routes() -> List[Dict[str, Any]]:
    body = dict(gitlab_mr(7), description="old")
    return [user_route(), listed([]),
            route("GET", MR_ONE, {"body": body, "stateful": True}),
            route("PUT", MR_ONE, {"body": body, "stateful": True}),
            route("POST", MR_LIST, {"status": 201, "body": gitlab_mr(7)})]


@case("body-roundtrip")
def _body_roundtrip(tmp: Path, helper: Path) -> None:
    sandbox = Sandbox(tmp, helper, routes=mr_routes())
    equal(success(edit(sandbox, REPORT.encode("utf-8"))),
          {"number": 7, "url": gitlab_mr(7)["web_url"]}, "pr-edit-body result")
    value = success(sandbox.run("pr-body", "--number", "7"))
    equal(set(value), {"body"}, "pr-body keys")
    lines = [l for l in value["body"].split("\n") if l.startswith("<!-- agentic-backlog-state ")]
    equal(lines, [BLOCK], "state block line")
    writes = sandbox.writes()
    equal([(c["method"], c["path"].lstrip("/")) for c in writes], [("PUT", MR_ONE)], "writes")
    equal(json.loads(writes[0]["stdin"]), {"description": REPORT}, "PUT payload")
    equal(sandbox.calls("gh"), [], "gh calls")


@case("body-null-description")
def _body_null(tmp: Path, helper: Path) -> None:
    sandbox = Sandbox(tmp, helper, routes=[
        route("GET", MR_ONE, {"body": dict(gitlab_mr(7), description=None)})])
    equal(success(sandbox.run("pr-body", "--number", "7")), {"body": ""}, "result")


QUICK = "/merge\n  /close\n\t/Approve\ntext /merge stays\n// comment\n/ spaced\n" + BLOCK + "\n"
QUICK_SENT = "\\/merge\n  \\/close\n\t\\/Approve\ntext /merge stays\n// comment\n/ spaced\n" + BLOCK + "\n"


@case("body-quick-action")
def _body_quick_action(tmp: Path, helper: Path) -> None:
    sandbox = Sandbox(tmp, helper, routes=mr_routes())
    success(edit(sandbox, QUICK.encode("utf-8")))
    equal([json.loads(c["stdin"]) for c in sandbox.writes()], [{"description": QUICK_SENT}], "PUT payload")
    equal(sandbox.calls("gh"), [], "gh calls")


@case("body-quick-action-create")
def _body_quick_action_create(tmp: Path, helper: Path) -> None:
    sandbox = Sandbox(tmp, helper, routes=mr_routes())
    success(create(sandbox, body=QUICK))
    equal([json.loads(c["stdin"])["description"] for c in posts(sandbox)], [QUICK_SENT], "description")
    equal(sandbox.calls("gh"), [], "gh calls")


def invalid_body_case(name: str, data: Optional[bytes]) -> None:
    """Both writing operations refuse the body file before any call."""
    def run(tmp: Path, helper: Path) -> None:
        sandbox = Sandbox(tmp, helper, routes=mr_routes())
        path = str(tmp / "absent.md") if data is None else sandbox.file("body.md", data)
        usage(sandbox.run("pr-edit-body", "--number", "7", "--body-file", path), "pr-edit-body")
        usage(sandbox.run("pr-create", "--base", "main", "--head", BRANCH, "--title", "P1 item",
                          "--body-file", path), "pr-create")
        equal(sandbox.calls("glab"), [], "glab calls")
        equal(sandbox.calls("gh"), [], "gh calls")
    case(name)(run)


invalid_body_case("body-invalid-empty", b"")
invalid_body_case("body-invalid-blank", b" \n\t\n")
invalid_body_case("body-invalid-non-utf8", b"report \xff\xfe\n")
invalid_body_case("body-invalid-oversized", b"a" * 1_000_001)
invalid_body_case("body-invalid-oversized-escaped", b"/x\n" + b"a" * 999_997)
invalid_body_case("body-invalid-missing", None)


# --- AC-6: pr-for-branch -----------------------------------------------------

def for_branch(sandbox: Sandbox) -> Result:
    return sandbox.run("pr-for-branch", "--branch", BRANCH)


def fork_page(first: int, count: int) -> List[Dict[str, Any]]:
    return [gitlab_mr(first - n, source=2) for n in range(count)]


@case("branch-two-pages")
def _branch_two_pages(tmp: Path, helper: Path) -> None:
    first = [gitlab_mr(500)] + fork_page(499, 99)
    sandbox = Sandbox(tmp, helper, routes=[user_route(), listed(first, [gitlab_mr(5, state="merged")])])
    equal(success(for_branch(sandbox)), [normalized(500), normalized(5, "MERGED")], "result")
    lists = [c["path"] for c in sandbox.glab_calls() if "merge_requests" in c["path"]]
    queries = [dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(p).query)) for p in lists]
    equal([q.get("page") for q in queries], ["1", "2"], "pages requested")
    for query in queries:
        equal((query.get("state"), query.get("source_branch"), query.get("per_page")),
              ("all", BRANCH, "100"), "list query")
    check(all("agent%2FP1-item" in p for p in lists), "branch is not quoted in the query")
    equal(sandbox.writes(), [], "writes")
    equal(sandbox.calls("gh"), [], "gh calls")


@case("branch-loop-only")
def _branch_loop_only(tmp: Path, helper: Path) -> None:
    page = [gitlab_mr(9, source=2), gitlab_mr(8, author="example-other-user"),
            gitlab_mr(7, draft=True), gitlab_mr(6, state="locked"),
            gitlab_mr(5, state="merged"), gitlab_mr(4, state="closed")]
    sandbox = Sandbox(tmp, helper, routes=[user_route(), listed(page)])
    equal(success(for_branch(sandbox)),
          [normalized(7, draft=True), normalized(6), normalized(5, "MERGED"), normalized(4, "CLOSED")],
          "result")
    equal(sandbox.calls("gh"), [], "gh calls")


def _without(*keys: str) -> Dict[str, Any]:
    mr = gitlab_mr(5)
    for key in keys:
        del mr[key]
    return mr


MR_FIELDS = ("iid", "state", "draft", "web_url", "source_branch", "sha", "source_project_id",
             "target_project_id", "author", "merged_at")

def invalid_branch_case(name: str, second: Dict[str, Any], kind: str = "rejected") -> None:
    """Page 1 is full and holds a loop MR; the bad answer is page 2, so a partial list shows."""
    def run(tmp: Path, helper: Path) -> None:
        pages = {"method": "GET", "path": MR_LIST,
                 "pages": [{"body": [gitlab_mr(500)] + fork_page(499, 99)}, second]}
        sandbox = Sandbox(tmp, helper, routes=[user_route(), pages])
        failure(for_branch(sandbox), "forge: pr-for-branch: " + kind)
        equal(sandbox.writes(), [], "writes")
        equal(sandbox.calls("gh"), [], "gh calls")
    case(name)(run)


invalid_branch_case("branch-invalid-not-json", {"raw": "<html>" + TOKEN + "</html>"})
invalid_branch_case("branch-invalid-not-a-list", {"body": {"message": "unexpected"}})
for _field in MR_FIELDS:
    invalid_branch_case("branch-invalid-missing-" + _field.replace("_", "-"), {"body": [_without(_field)]})
invalid_branch_case("branch-invalid-unknown-state", {"body": [gitlab_mr(5, state="reopened")]})
invalid_branch_case("branch-invalid-field-type", {"body": [dict(gitlab_mr(5), iid="5")]})
invalid_branch_case("branch-invalid-page-2-500", _error(500), "transient")


@case("branch-deleted-fork")
def _branch_deleted_fork(tmp: Path, helper: Path) -> None:
    gone = dict(gitlab_mr(9, author="somebody"), source_project_id=None)
    sandbox = Sandbox(tmp, helper, routes=[user_route(), listed([gone, gitlab_mr(3)])])
    equal(success(for_branch(sandbox)), [normalized(3)], "loop MRs")


@case("body-quick-action-carriage-return")
def _body_quick_action_cr(tmp: Path, helper: Path) -> None:
    sandbox = Sandbox(tmp, helper, routes=mr_routes())
    success(edit(sandbox, b"/\rmerge\n"))
    sent = json.loads(sandbox.writes()[0]["stdin"])["description"]
    check(sent.startswith("\\/"), "slash not escaped: " + short(sent))


@case("branch-invalid-too-many-pages")
def _branch_too_many_pages(tmp: Path, helper: Path) -> None:
    pages = [fork_page(2000 - 100 * n, 100) for n in range(11)]
    sandbox = Sandbox(tmp, helper, routes=[user_route(), listed(*pages)])
    failure(for_branch(sandbox), "forge: pr-for-branch: rejected")


# --- O-02: pr-state ----------------------------------------------------------

def read_only(sandbox: Sandbox) -> None:
    """The checks that every O-02 case makes."""
    equal(sandbox.writes(), [], "writes")
    equal(sandbox.calls("gh"), [], "gh calls")


def read_paths(sandbox: Sandbox) -> List[Tuple[str, str]]:
    return [(c["method"] or "GET", c["path"].lstrip("/")) for c in sandbox.glab_calls()]


def pr_state(sandbox: Sandbox, timeout: int = 10) -> Result:
    return sandbox.run("pr-state", "--number", "7", timeout=timeout)


def state_case(name: str, state: str, expected: str, draft: bool = False) -> None:
    def run(tmp: Path, helper: Path) -> None:
        mr = gitlab_mr(7, state=state, draft=draft)
        sandbox = Sandbox(tmp, helper, routes=[route("GET", MR_ONE, {"body": mr})])
        result = pr_state(sandbox)
        equal(success(result), normalized(7, expected, draft), "result")
        # The merge watch of the reference greps the raw output for this text.
        equal('"state": "OPEN"' in result.out, expected == "OPEN", "raw output says open")
        equal(read_paths(sandbox), [("GET", MR_ONE)], "glab calls")
        read_only(sandbox)
    case(name)(run)


state_case("state-open", "opened", "OPEN")
state_case("state-draft", "opened", "OPEN", draft=True)
state_case("state-locked", "locked", "OPEN")
state_case("state-merged", "merged", "MERGED")
state_case("state-closed", "closed", "CLOSED")


def failed_state_case(name: str, reply: Dict[str, Any], kind: str = "rejected", timeout: int = 10) -> None:
    def run(tmp: Path, helper: Path) -> None:
        sandbox = Sandbox(tmp, helper, routes=[route("GET", MR_ONE, reply)])
        result = pr_state(sandbox, timeout=timeout)
        failure(result, "forge: pr-state: " + kind)
        check(result.seconds < HANG_BOUND_S, "took {:.1f} s".format(result.seconds))
        paths = read_paths(sandbox)
        check(1 <= len(paths) <= (2 if kind == "transient" else 1) and set(paths) == {("GET", MR_ONE)},
              "glab calls: " + short(paths))
        read_only(sandbox)
    case(name)(run)


failed_state_case("state-401", _error(401), "auth")
failed_state_case("state-404", _error(404), "not-found")
failed_state_case("state-500", _error(500), "transient")
failed_state_case("state-hang", {"hang": True}, "transient", timeout=1)
for _field in MR_FIELDS:
    failed_state_case("state-invalid-missing-" + _field.replace("_", "-"), {"body": _without(_field)})
failed_state_case("state-invalid-unknown-state", {"body": gitlab_mr(7, state="reopened")})


def usage_state_case(name: str, *args: str) -> None:
    def run(tmp: Path, helper: Path) -> None:
        sandbox = Sandbox(tmp, helper, routes=[route("GET", MR_ONE, {"body": gitlab_mr(7)})])
        usage(sandbox.run("pr-state", *args), "pr-state")
        equal(sandbox.calls("glab"), [], "glab calls")
        read_only(sandbox)
    case(name)(run)


usage_state_case("state-invalid-number-missing")
usage_state_case("state-invalid-number-zero", "--number", "0")
usage_state_case("state-invalid-number-text", "--number", "seven")


# --- O-02: loop-prs ----------------------------------------------------------

PLUS_LOGIN = "example-loop+user"      # an unquoted "+" would reach the server as a blank


def loop_prs(sandbox: Sandbox) -> Result:
    return sandbox.run("loop-prs")


def list_queries(sandbox: Sandbox, login: str) -> List[Optional[str]]:
    """Check every list call and return the pages requested."""
    paths = [path for _, path in read_paths(sandbox) if path != "user"]
    pages = []
    for path in paths:
        split = urllib.parse.urlsplit(path)
        equal(split.path, MR_LIST, "list path")
        query = dict(urllib.parse.parse_qsl(split.query))
        equal((query.get("state"), query.get("author_username"), query.get("per_page")),
              ("all", login, "100"), "list query")
        check("author_username=" + urllib.parse.quote(login, safe="") in split.query,
              "login is not quoted in the query: " + short(split.query))
        pages.append(query.get("page"))
    return pages


@case("loop-two-pages")
def _loop_two_pages(tmp: Path, helper: Path) -> None:
    states = (("opened", "OPEN"), ("locked", "OPEN"), ("merged", "MERGED"), ("closed", "CLOSED"))

    def branch(iid: int) -> str:
        return "agent/P{}-item".format(iid)

    def raw(iid: int) -> Dict[str, Any]:
        return dict(gitlab_mr(iid, state=states[iid % 4][0], author=PLUS_LOGIN), source_branch=branch(iid))

    # Ascending in the answers, so the order of the output is the helper's own.
    sandbox = Sandbox(tmp, helper, routes=[
        user_route({"body": {"username": PLUS_LOGIN, "id": 5}}),
        listed([raw(n) for n in range(1, 101)], [raw(n) for n in range(101, 104)])])
    value = success(loop_prs(sandbox))
    check(isinstance(value, list), "result is not a list: " + short(value))
    equal([mr.get("number") for mr in value], list(range(103, 0, -1)), "numbers")
    for mr in value:
        iid = mr["number"]
        equal(mr, dict(normalized(iid, states[iid % 4][1]), headRefName=branch(iid),
                       author={"login": PLUS_LOGIN}), "MR {}".format(iid))
    equal(list_queries(sandbox, PLUS_LOGIN), ["1", "2"], "pages requested")
    read_only(sandbox)


@case("loop-empty")
def _loop_empty(tmp: Path, helper: Path) -> None:
    sandbox = Sandbox(tmp, helper, routes=[user_route(), listed([])])
    equal(success(loop_prs(sandbox)), [], "result")
    equal(list_queries(sandbox, ME), ["1"], "pages requested")
    read_only(sandbox)


@case("loop-only")
def _loop_only(tmp: Path, helper: Path) -> None:
    page = [gitlab_mr(9, source=2),
            dict(gitlab_mr(8), source_project_id=None),
            gitlab_mr(7, author="example-other-user"),
            dict(gitlab_mr(6), source_branch="feature/agent/x"),
            gitlab_mr(3)]          # the one loop MR
    sandbox = Sandbox(tmp, helper, routes=[user_route(), listed(page)])
    equal(success(loop_prs(sandbox)), [normalized(3)], "loop MRs")
    read_only(sandbox)


def failed_loop_case(name: str, pages: List[Dict[str, Any]], kind: str = "rejected") -> None:
    def run(tmp: Path, helper: Path) -> None:
        listing = {"method": "GET", "path": MR_LIST, "pages": pages}
        sandbox = Sandbox(tmp, helper, routes=[user_route(), listing])
        failure(loop_prs(sandbox), "forge: loop-prs: " + kind)
        read_only(sandbox)
    case(name)(run)


# Page 1 is full and holds a loop MR, so a partial list would show.
_FIRST = {"body": [gitlab_mr(500)] + [gitlab_mr(499 - n, source=2) for n in range(99)]}

failed_loop_case("loop-invalid-page-2-500", [_FIRST, _error(500)], "transient")
failed_loop_case("loop-invalid-not-json", [_FIRST, {"raw": "<html>" + TOKEN + "</html>"}])
failed_loop_case("loop-invalid-not-a-list", [_FIRST, {"body": {"message": "unexpected"}}])
for _field in MR_FIELDS:
    failed_loop_case("loop-invalid-missing-" + _field.replace("_", "-"), [_FIRST, {"body": [_without(_field)]}])
failed_loop_case("loop-invalid-unknown-state", [_FIRST, {"body": [gitlab_mr(5, state="reopened")]}])
failed_loop_case("loop-invalid-field-type", [_FIRST, {"body": [dict(gitlab_mr(5), iid="5")]}])
failed_loop_case("loop-invalid-too-many-pages",
                 [_FIRST] + [{"body": [gitlab_mr(2000 - 100 * p - n, source=2) for n in range(100)]}
                             for p in range(10)])


# --- O-03: ci-state ----------------------------------------------------------

HEAD = "{:040x}".format(7)               # the `sha` of gitlab_mr(7)
OTHER_SHA = "f" * 40
PIPELINE_ID = 11
PIPELINES = "projects/" + ENCODED + "/pipelines/11"
JOBS = PIPELINES + "/jobs"
RETRY = PIPELINES + "/retry"
CREATED_AT = "2026-01-02T03:04:05.000Z"
PIPELINE_URL = "https://gitlab.com/" + PROJECT + "/-/pipelines/11"
INFRA = ("api_failure", "stuck_or_timeout_failure", "runner_system_failure", "runner_unsupported",
         "scheduler_failure", "data_integrity_failure", "ci_quota_exceeded", "no_matching_runner",
         "stuck_pending_with_matching_runners", "stuck_pending_no_matching_runners",
         "no_updates_running", "no_updates_canceling", "runner_external_dependency_failure",
         "runner_interrupted", "runtime_environment_unavailable", "job_router_failure")
PENDING = ("created", "waiting_for_resource", "preparing", "waiting_for_callback", "pending",
           "running", "canceling", "scheduled")


def pipeline(status: str, sha: str = HEAD) -> Dict[str, Any]:
    return {"id": PIPELINE_ID, "sha": sha, "status": status, "web_url": PIPELINE_URL,
            "created_at": CREATED_AT}


def job(iid: int, reason: Optional[str] = "script_failure", status: str = "failed",
        allow: bool = False, name: str = "example-job") -> Dict[str, Any]:
    return {"id": iid, "name": name, "status": status, "allow_failure": allow, "failure_reason": reason}


def failed_job(iid: int, reason: Optional[str] = "script_failure") -> Dict[str, Any]:
    return {"id": iid, "name": "example-job", "failureReason": reason}


def ci_value(state: str, reason: str, shown: bool = True, kind: Optional[str] = None,
             failed: Tuple[Dict[str, Any], ...] = (), sha: str = HEAD) -> Dict[str, Any]:
    found = {"id": PIPELINE_ID, "url": PIPELINE_URL, "createdAt": CREATED_AT} if shown else None
    return {"state": state, "reason": reason, "headRefOid": sha, "pipeline": found, "kind": kind,
            "failedJobs": list(failed)}


def ci_routes(head_pipeline: Optional[Dict[str, Any]], *pages: List[Dict[str, Any]],
              sha: str = HEAD) -> List[Dict[str, Any]]:
    """The MR with its head pipeline, and the job pages of that pipeline."""
    mr = dict(gitlab_mr(7), sha=sha, head_pipeline=head_pipeline)
    return [route("GET", MR_ONE, {"body": mr}),
            {"method": "GET", "path": JOBS, "pages": [{"body": page} for page in pages or ([job(1)],)]}]


def ci_state(sandbox: Sandbox, timeout: int = 10, head: str = HEAD) -> Result:
    return sandbox.run("ci-state", "--number", "7", "--head", head, timeout=timeout)


def job_pages(sandbox: Sandbox) -> List[Optional[str]]:
    """The pages of the job list that were requested, after checking each query."""
    pages = []
    for _, path in read_paths(sandbox):
        split = urllib.parse.urlsplit(path)
        if split.path == JOBS:
            query = dict(urllib.parse.parse_qsl(split.query))
            equal(query.get("per_page"), "100", "per_page")
            pages.append(query.get("page"))
        else:
            equal(path, MR_ONE, "read path")
    return pages


def state_of(name: str, head_pipeline: Optional[Dict[str, Any]], expected: Dict[str, Any],
             jobs: Optional[List[Dict[str, Any]]] = None, sha: str = HEAD) -> None:
    """One `ci-state` answer; jobs are read exactly when the expected state is red."""
    def run(tmp: Path, helper: Path) -> None:
        pages = () if jobs is None else (jobs,)
        sandbox = Sandbox(tmp, helper, routes=ci_routes(head_pipeline, *pages, sha=sha))
        result = ci_state(sandbox)
        value = success(result)
        equal(value, expected, "result")
        # The CI watch of the reference greps the raw output for this text.
        equal('"state": "pending"' in result.out, expected["state"] == "pending", "raw output says pending")
        equal(job_pages(sandbox), ["1"] if expected["state"] == "red" else [], "job pages read")
        read_only(sandbox)
    case(name)(run)


_ALLOWED = [job(1, allow=True)]
state_of("ci-green", pipeline("success"), ci_value("green", "success"), jobs=_ALLOWED)
state_of("ci-green-no-created-at",
         {k: v for k, v in pipeline("success").items() if k != "created_at"},
         dict(ci_value("green", "success"),
              pipeline={"id": PIPELINE_ID, "url": PIPELINE_URL, "createdAt": None}))
for _status in PENDING:
    state_of("ci-pending-" + _status.replace("_", "-"), pipeline(_status), ci_value("pending", _status))
for _status in ("skipped", "manual"):
    state_of("ci-none-" + _status, pipeline(_status), ci_value("none", _status))
state_of("ci-none-no-pipeline", None, ci_value("none", "no-pipeline", shown=False))
for _status in ("failed", "canceled"):
    state_of("ci-red-" + _status, pipeline(_status),
             ci_value("red", _status, kind="project", failed=(failed_job(1),)))


# AC-2
for _name, _status in (("ci-stale-green", "success"), ("ci-stale-red", "failed")):
    state_of(_name, pipeline(_status, sha=OTHER_SHA), ci_value("pending", "other-commit"))
state_of("ci-head-moved", pipeline("failed", sha=OTHER_SHA),
         ci_value("pending", "head-moved", shown=False, sha=OTHER_SHA), sha=OTHER_SHA)


# AC-3
@case("ci-jobs-two-pages")
def _ci_jobs_two_pages(tmp: Path, helper: Path) -> None:
    first = [job(1, "runner_system_failure"), job(2, allow=True), job(3, None, status="success")]
    first += [job(n, None, status="success") for n in range(4, 101)]
    second = [job(101, "api_failure"), job(102, allow=True)]
    sandbox = Sandbox(tmp, helper, routes=ci_routes(pipeline("failed"), first, second))
    equal(success(ci_state(sandbox)),
          ci_value("red", "failed", kind="infra",
                   failed=(failed_job(1, "runner_system_failure"), failed_job(101, "api_failure"))),
          "result")
    equal(job_pages(sandbox), ["1", "2"], "job pages read")
    read_only(sandbox)


def kind_case(name: str, jobs: List[Dict[str, Any]], kind: str,
              failed: Tuple[Dict[str, Any], ...], status: str = "failed") -> None:
    state_of(name, pipeline(status), ci_value("red", status, kind=kind, failed=failed), jobs=jobs)


kind_case("ci-kind-infra", [job(n, r) for n, r in enumerate(INFRA, 1)], "infra",
          tuple(failed_job(n, r) for n, r in enumerate(INFRA, 1)))
for _name, _reason in (("script-failure", "script_failure"), ("job-timeout", "job_execution_timeout"),
                       ("server-timeout", "job_execution_server_timeout"),
                       ("runner-configuration", "runner_configuration_error"),
                       ("unknown-reason", "example_new_reason"), ("null-reason", None)):
    kind_case("ci-kind-" + _name, [job(1, _reason)], "project", (failed_job(1, _reason),))
kind_case("ci-kind-missing-reason", [{k: v for k, v in job(1).items() if k != "failure_reason"}],
          "project", (failed_job(1, None),))
kind_case("ci-kind-unprintable-reason", [job(1, "Example reason\n!")], "project", (failed_job(1, None),))
kind_case("ci-kind-mix", [job(1, "api_failure"), job(2)], "project",
          (failed_job(1, "api_failure"), failed_job(2)))
kind_case("ci-kind-failed-no-job", [job(1, allow=True)], "project", ())
kind_case("ci-kind-canceled-no-job", [job(1, None, status="canceled")], "infra", (), status="canceled")


@case("ci-kind-job-name")
def _ci_job_name(tmp: Path, helper: Path) -> None:
    raw = "example\njob\x1b[31m\r" + "x" * 400
    sandbox = Sandbox(tmp, helper, routes=ci_routes(pipeline("failed"), [job(1, name=raw)]))
    name = success(ci_state(sandbox))["failedJobs"][0]["name"]
    check(name.startswith("example") and name.isprintable() and len(name) <= 255,
          "name is not one printable line of at most 255 characters: " + short(name))
    read_only(sandbox)


# AC-6
def failed_ci_case(name: str, routes: List[Dict[str, Any]], kind: str = "rejected", timeout: int = 10) -> None:
    def run(tmp: Path, helper: Path) -> None:
        sandbox = Sandbox(tmp, helper, routes=routes)
        result = ci_state(sandbox, timeout=timeout)
        failure(result, "forge: ci-state: " + kind)
        check(result.seconds < HANG_BOUND_S, "took {:.1f} s".format(result.seconds))
        check(len(sandbox.glab_calls()) >= 1, "no call was made")
        read_only(sandbox)
    case(name)(run)


def _mr_reply(reply: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [route("GET", MR_ONE, reply)]


failed_ci_case("ci-invalid-401", _mr_reply(_error(401)), "auth")
failed_ci_case("ci-invalid-404", _mr_reply(_error(404)), "not-found")
failed_ci_case("ci-invalid-500", _mr_reply(_error(500)), "transient")
failed_ci_case("ci-invalid-hang", _mr_reply({"hang": True}), "transient", timeout=1)
failed_ci_case("ci-invalid-no-head-pipeline-field", _mr_reply({"body": gitlab_mr(7)}), "permission")
failed_ci_case("ci-invalid-unknown-status", ci_routes(pipeline("example_status")))
failed_ci_case("ci-invalid-mr-sha", _mr_reply({"body": dict(gitlab_mr(7), sha=None, head_pipeline=None)}))
failed_ci_case("ci-invalid-pipeline-not-object", _mr_reply({"body": dict(gitlab_mr(7), head_pipeline=[])}))
for _field in ("id", "sha", "status", "web_url"):
    failed_ci_case("ci-invalid-pipeline-missing-" + _field.replace("_", "-"),
                   ci_routes({k: v for k, v in pipeline("failed").items() if k != _field}))
for _field, _bad in (("id", "11"), ("created_at", 5)):
    failed_ci_case("ci-invalid-pipeline-type-" + _field.replace("_", "-"),
                   ci_routes(dict(pipeline("failed"), **{_field: _bad})))
for _field in ("id", "name", "status", "allow_failure"):
    failed_ci_case("ci-invalid-job-missing-" + _field.replace("_", "-"),
                   ci_routes(pipeline("failed"), [{k: v for k, v in job(1).items() if k != _field}]))
for _field, _bad in (("id", True), ("allow_failure", "false"), ("failure_reason", 5)):
    failed_ci_case("ci-invalid-job-type-" + _field.replace("_", "-"),
                   ci_routes(pipeline("failed"), [dict(job(1), **{_field: _bad})]))
failed_ci_case("ci-invalid-jobs-not-a-list",
               _mr_reply({"body": dict(gitlab_mr(7), head_pipeline=pipeline("failed"))})
               + [route("GET", JOBS, {"body": {"message": "unexpected"}})])
# Page 1 is full and holds a failed job, so a partial list would show.
_JOB_PAGE = [job(n) for n in range(1, 101)]
failed_ci_case("ci-invalid-jobs-page-2-500",
               _mr_reply({"body": dict(gitlab_mr(7), head_pipeline=pipeline("failed"))})
               + [{"method": "GET", "path": JOBS, "pages": [{"body": _JOB_PAGE}, _error(500)]}],
               "transient")
failed_ci_case("ci-invalid-too-many-pages", ci_routes(pipeline("failed"), *([_JOB_PAGE] * 11)))


def usage_case(name: str, operation: str, *args: str) -> None:
    def run(tmp: Path, helper: Path) -> None:
        sandbox = Sandbox(tmp, helper, routes=ci_routes(pipeline("failed")))
        usage(sandbox.run(operation, *args), operation)
        equal(sandbox.calls("glab"), [], "glab calls")
        read_only(sandbox)
    case(name)(run)


_BAD_OPTIONS = (("number-missing", ("--head", HEAD)), ("number-zero", ("--number", "0", "--head", HEAD)),
                ("number-text", ("--number", "seven", "--head", HEAD)),
                ("number-too-large", ("--number", "2147483648", "--head", HEAD)),
                ("head-missing", ("--number", "7")), ("head-short", ("--number", "7", "--head", "a" * 39)),
                ("head-length", ("--number", "7", "--head", "a" * 41)),
                ("head-uppercase", ("--number", "7", "--head", "A" * 40)),
                ("head-not-hex", ("--number", "7", "--head", "g" * 40)))
for _name, _args in _BAD_OPTIONS:
    usage_case("ci-invalid-" + _name, "ci-state", *_args)
    usage_case("rerun-invalid-" + _name, "ci-rerun", *_args)
for _name, _args in (("job-missing", ()), ("job-zero", ("--job", "0")), ("job-text", ("--job", "seven")),
                     ("job-negative", ("--job=-1",)), ("job-too-large", ("--job", str(2 ** 63)))):
    usage_case("log-invalid-" + _name, "ci-log", *_args)


# --- O-03: ci-log ------------------------------------------------------------

def trace_path(iid: int = 5) -> str:
    return "projects/{}/jobs/{}/trace".format(ENCODED, iid)


def log_sandbox(tmp: Path, helper: Path, data: bytes, iid: int = 5, **reply: Any) -> Sandbox:
    source = tmp / "trace.bin"
    source.write_bytes(data)
    return Sandbox(tmp, helper, routes=[route("GET", trace_path(iid), dict(reply, file=str(source)))])


def ci_log(sandbox: Sandbox, iid: int = 5, timeout: int = 10) -> Result:
    return sandbox.run("ci-log", "--job", str(iid), timeout=timeout)


def log_value(sandbox: Sandbox, iid: int = 5) -> Dict[str, Any]:
    """The answer of one good `ci-log`, after the checks that hold for every log."""
    value = success(ci_log(sandbox, iid))
    check(isinstance(value, dict) and set(value) == {"job", "truncated", "log"}, "keys: " + short(value))
    equal(value["job"], iid, "job")
    check(len(value["log"]) <= 20_000, "log has {} characters".format(len(value["log"])))
    bad = sorted({c for c in value["log"] if c not in "\n\t" and (ord(c) < 32 or 127 <= ord(c) < 160)})
    equal(bad, [], "control characters")
    equal(read_paths(sandbox), [("GET", trace_path(iid))], "glab calls")
    read_only(sandbox)
    return value


@case("log-large")
def _log_large(tmp: Path, helper: Path) -> None:
    tokens = (TOKEN, "glcbt-64_" + "a1B2" * 6, "glrt-" + "Z" * 24)
    line = b"\x1b[32;1mexample output\x1b[0;m\r\n\x00\x07\x7f\xff\xfe\n"
    tail = "\x1b[31mERROR\x1b[0m {}\n{} {}\nlast line\n".format(*tokens).encode("utf-8")
    # The stderr noise is larger than a pipe buffer: it must be drained while the log is read.
    value = log_value(log_sandbox(tmp, helper, line * 100_000 + tail, noise=300_000))
    equal(value["truncated"], True, "truncated")
    equal(len(value["log"]), 20_000, "log length")
    check(value["log"].endswith("ERROR [redacted]\n[redacted] [redacted]\nlast line\n"),
          "end of the log: " + short(value["log"][-120:]))
    check("example output\n" in value["log"] and "[32" not in value["log"], "ANSI codes are left")


@case("log-short")
def _log_short(tmp: Path, helper: Path) -> None:
    data = b"\x1b[0Ksection\x1b[31m red\x1b[0m\rdone\tok\x00\x08\nbad \xff byte\n"
    value = log_value(log_sandbox(tmp, helper, data))
    equal(value, {"job": 5, "truncated": False, "log": "section red\ndone\tok\nbad \ufffd byte\n"}, "result")


@case("log-empty")
def _log_empty(tmp: Path, helper: Path) -> None:
    equal(log_value(log_sandbox(tmp, helper, b"")), {"job": 5, "truncated": False, "log": ""}, "result")


@case("log-json-text")
def _log_json_text(tmp: Path, helper: Path) -> None:
    equal(log_value(log_sandbox(tmp, helper, b'{"a": 1}\n'))["log"], '{"a": 1}\n', "log")


@case("log-large-job-id")
def _log_large_job_id(tmp: Path, helper: Path) -> None:
    iid = 2 ** 63 - 1
    equal(log_value(log_sandbox(tmp, helper, b"ok\n", iid=iid), iid=iid)["log"], "ok\n", "log")


@case("log-cut-partial-line")
def _log_cut_line(tmp: Path, helper: Path) -> None:
    value = log_value(log_sandbox(tmp, helper, b"x" * 400_000 + b"\nlast line\n"))
    equal(value, {"job": 5, "truncated": True, "log": "last line\n"}, "result")


@case("log-redact-before-cut")
def _log_redact_cut(tmp: Path, helper: Path) -> None:
    # A cut before the redaction would leave the token without its prefix.
    rest = " " + "y" * 19_990
    value = log_value(log_sandbox(tmp, helper, ("head\n" + TOKEN + rest).encode("utf-8")))
    equal(value["truncated"], True, "truncated")
    check(value["log"].endswith("]" + rest) and "SECRET" not in value["log"] and "0000" not in value["log"],
          "token is not redacted before the cut: " + short(value["log"][:60]))


def failed_log_case(name: str, reply: Dict[str, Any], kind: str, timeout: int = 10,
                    partial: bool = False) -> None:
    def run(tmp: Path, helper: Path) -> None:
        answer = dict(reply)
        if partial:
            source = tmp / "trace.bin"
            source.write_bytes(b"partial output\n")
            answer["file"] = str(source)
        sandbox = Sandbox(tmp, helper, routes=[route("GET", trace_path(), answer)])
        result = ci_log(sandbox, timeout=timeout)
        failure(result, "forge: ci-log: " + kind)
        check(result.seconds < HANG_BOUND_S, "took {:.1f} s".format(result.seconds))
        equal(read_paths(sandbox), [("GET", trace_path())] * (2 if kind == "transient" else 1), "glab calls")
        for call in sandbox.glab_calls():
            try:
                os.kill(call["pid"], 0)
            except ProcessLookupError:
                continue
            os.kill(call["pid"], signal.SIGKILL)
            raise Failed("a glab process is left running")
        read_only(sandbox)
    case(name)(run)


failed_log_case("log-missing", _error(404), "not-found")
failed_log_case("log-401", _error(401), "auth")
failed_log_case("log-403", _error(403), "permission")
failed_log_case("log-500", _error(500), "transient")
failed_log_case("log-hang", {"hang": True}, "transient", timeout=1)
failed_log_case("log-hang-after-output", {"then_hang": True}, "transient", timeout=1, partial=True)


# --- O-03: ci-rerun ----------------------------------------------------------

def ci_rerun(sandbox: Sandbox, timeout: int = 10) -> Result:
    return sandbox.run("ci-rerun", "--number", "7", "--head", HEAD, timeout=timeout)


def one_retry(sandbox: Sandbox) -> None:
    equal([(c["method"], c["path"].lstrip("/"), c["stdin"]) for c in sandbox.writes()],
          [("POST", RETRY, "")], "writes")
    equal(sandbox.calls("gh"), [], "gh calls")


def rerun_case(name: str, status: str, reply: Dict[str, Any], started: Optional[bool], kind: str = "",
               timeout: int = 10) -> None:
    """A red pipeline: exactly one POST, whatever it answers."""
    def run(tmp: Path, helper: Path) -> None:
        sandbox = Sandbox(tmp, helper, routes=ci_routes(pipeline(status)) + [route("POST", RETRY, reply)])
        result = ci_rerun(sandbox, timeout=timeout)
        if started is None:
            failure(result, "forge: ci-rerun: " + kind)
        else:
            equal(success(result), {"started": started, "state": "red"}, "result")
        check(result.seconds < HANG_BOUND_S, "took {:.1f} s".format(result.seconds))
        one_retry(sandbox)
    case(name)(run)


_RETRIED = {"status": 201, "body": pipeline("running")}
rerun_case("rerun-failed", "failed", _RETRIED, True)
rerun_case("rerun-canceled", "canceled", _RETRIED, True)
rerun_case("rerun-403", "failed", _error(403), None, "permission")
rerun_case("rerun-409", "failed", _error(409), False)
rerun_case("rerun-500", "failed", _error(500), None, "transient")
rerun_case("rerun-503", "failed", _error(503), None, "transient")
rerun_case("rerun-hang", "failed", {"hang": True}, None, "transient", timeout=1)


def no_retry_case(name: str, head_pipeline: Optional[Dict[str, Any]], state: str, sha: str = HEAD) -> None:
    def run(tmp: Path, helper: Path) -> None:
        routes = ci_routes(head_pipeline, sha=sha) + [route("POST", RETRY, _RETRIED)]
        sandbox = Sandbox(tmp, helper, routes=routes)
        equal(success(ci_rerun(sandbox)), {"started": False, "state": state}, "result")
        read_only(sandbox)
    case(name)(run)


no_retry_case("rerun-green", pipeline("success"), "green")
no_retry_case("rerun-pending", pipeline("running"), "pending")
no_retry_case("rerun-none", None, "none")
no_retry_case("rerun-other-commit", pipeline("failed", sha=OTHER_SHA), "pending")
no_retry_case("rerun-head-moved", pipeline("failed", sha=OTHER_SHA), "pending", sha=OTHER_SHA)


# --- O-04: pr-merge ----------------------------------------------------------

def merge_mr(status: Any = "mergeable", pipe: Optional[str] = "success", state: str = "opened",
             draft: bool = False, sha: str = HEAD, pipe_sha: Optional[str] = None) -> Dict[str, Any]:
    """MR 7 with its head pipeline (`pipe` is its status; None: no pipeline)."""
    head_pipeline = None if pipe is None else pipeline(pipe, sha=pipe_sha or sha)
    return dict(gitlab_mr(7, state=state, draft=draft), sha=sha, head_pipeline=head_pipeline,
                detailed_merge_status=status)


_MERGED = merge_mr("not_open", state="merged")
_ACCEPTED = {"status": 200, "body": _MERGED}


def merge_sandbox(tmp: Path, helper: Path, reads: Tuple[Dict[str, Any], ...],
                  merge: Dict[str, Any] = _ACCEPTED) -> Sandbox:
    """`reads`: the replies to the successive MR reads; `merge`: the reply to the merge call."""
    return Sandbox(tmp, helper, merge=True, routes=[
        route("GET", MR_ONE, *reads), route("PUT", MERGE_PATH, merge),
        {"method": "GET", "path": JOBS, "pages": [{"body": [job(1)]}]}])


def pr_merge(sandbox: Sandbox, timeout: int = 10) -> Result:
    return sandbox.run("pr-merge", "--number", "7", "--head", HEAD, "--base", "main", timeout=timeout)


def merge_output(result: str, reason: Optional[str], mr: Dict[str, Any]) -> Dict[str, Any]:
    state = {"opened": "OPEN", "locked": "OPEN", "merged": "MERGED", "closed": "CLOSED"}[mr["state"]]
    return {"result": result, "reason": reason,
            "pr": dict(normalized(7, state, mr["draft"]), headRefOid=mr["sha"])}


def merge_calls(sandbox: Sandbox, count: int) -> None:
    """Exactly `count` writes, each the merge call with the body {"sha": head}; no `gh`."""
    writes = sandbox.writes()
    equal([(c["method"], c["path"].lstrip("/")) for c in writes], [("PUT", MERGE_PATH)] * count, "writes")
    for call in writes:
        equal(json.loads(call["stdin"]), {"sha": HEAD}, "merge body")
    equal(sandbox.calls("gh"), [], "gh calls")


def reads_after_merge(sandbox: Sandbox) -> int:
    paths = read_paths(sandbox)
    check(("PUT", MERGE_PATH) in paths, "no merge call: " + short(paths))
    return paths[paths.index(("PUT", MERGE_PATH)) + 1:].count(("GET", MR_ONE))


# AC-1
@case("merge-ok")
def _merge_ok(tmp: Path, helper: Path) -> None:
    sandbox = merge_sandbox(tmp, helper, ({"body": merge_mr()}, {"body": _MERGED}))
    equal(success(pr_merge(sandbox)), merge_output("merged", None, _MERGED), "result")
    merge_calls(sandbox, 1)
    equal(reads_after_merge(sandbox), 1, "MR reads after the merge call")


def merge_gate_case(name: str, mr: Dict[str, Any], result: str, reason: Optional[str]) -> None:
    """One MR answer that the gate stops: no write."""
    def run(tmp: Path, helper: Path) -> None:
        sandbox = merge_sandbox(tmp, helper, ({"body": mr},))
        equal(success(pr_merge(sandbox)), merge_output(result, reason, mr), "result")
        merge_calls(sandbox, 0)
    case(name)(run)


# AC-2
merge_gate_case("merge-head-moved", merge_mr(sha=OTHER_SHA), "waiting", "head-moved")


@case("merge-conflict-409")
def _merge_conflict(tmp: Path, helper: Path) -> None:
    moved = merge_mr("checking", pipe="running", sha=OTHER_SHA)
    sandbox = merge_sandbox(tmp, helper, ({"body": merge_mr()}, {"body": moved}), _error(409))
    equal(success(pr_merge(sandbox)), merge_output("waiting", "head-moved", moved), "result")
    merge_calls(sandbox, 1)


# AC-3
merge_gate_case("merge-already", _MERGED, "merged", None)
merge_gate_case("merge-already-other-head",
                {k: v for k, v in dict(_MERGED, sha=OTHER_SHA).items()
                 if k not in ("head_pipeline", "detailed_merge_status")}, "merged", None)
merge_gate_case("merge-gate-locked", merge_mr(state="locked"), "waiting", "merging")
merge_gate_case("merge-gate-closed", merge_mr(state="closed"), "blocked", "not_open")
for _status in ("running", "pending", "manual", "skipped", "failed", "canceled"):
    merge_gate_case("merge-gate-pipeline-" + _status, merge_mr(pipe=_status),
                    "waiting" if _status in ("running", "pending") else "blocked", _status)
merge_gate_case("merge-gate-other-commit", merge_mr(pipe_sha=OTHER_SHA), "waiting", "other-commit")
merge_gate_case("merge-gate-no-pipeline", merge_mr(pipe=None), "blocked", "no-pipeline")
merge_gate_case("merge-gate-draft", merge_mr(draft=True), "blocked", "draft_status")
merge_gate_case("merge-gate-draft-red", merge_mr(draft=True, pipe="failed"), "blocked", "failed")
for _status in ("unchecked", "checking", "preparing", "approvals_syncing", "ci_still_running",
                "conflict", "need_rebase"):
    merge_gate_case("merge-gate-status-" + _status.replace("_", "-"), merge_mr(_status), "waiting", _status)
for _status in ("not_approved", "discussions_not_resolved", "ci_must_pass", "draft_status",
                "example_new_status"):
    merge_gate_case("merge-gate-status-" + _status.replace("_", "-"), merge_mr(_status), "blocked", _status)
for _name, _status in (("empty", ""), ("unprintable", "Example status\n!"), ("too-long", "a" * 65)):
    merge_gate_case("merge-gate-status-" + _name, merge_mr(_status), "blocked", "unknown")


# AC-4
def merge_reread_case(name: str, reply: Dict[str, Any], after: Dict[str, Any], result: str = "",
                      reason: Optional[str] = None, kind: str = "", timeout: int = 10) -> None:
    """A merge call without a clear answer: sent once, then the MR `after` decides.
    With `kind` the operation fails with that class."""
    def run(tmp: Path, helper: Path) -> None:
        sandbox = merge_sandbox(tmp, helper, ({"body": merge_mr()}, {"body": after}), reply)
        done = pr_merge(sandbox, timeout=timeout)
        if kind:
            failure(done, "forge: pr-merge: " + kind)
        else:
            equal(success(done), merge_output(result, reason, after), "result")
        check(done.seconds < HANG_BOUND_S, "took {:.1f} s".format(done.seconds))
        merge_calls(sandbox, 1)
        equal(reads_after_merge(sandbox), 1, "MR reads after the merge call")
    case(name)(run)


_NOT_JSON = {"status": 200, "raw": "<html>" + TOKEN + "</html>"}
merge_reread_case("merge-ambiguous-hang-open", {"hang": True}, merge_mr(), kind="transient", timeout=1)
merge_reread_case("merge-ambiguous-500-merged", _error(500), _MERGED, "merged")
merge_reread_case("merge-ambiguous-500-open", _error(500), merge_mr(), kind="transient")
merge_reread_case("merge-ambiguous-500-gate", _error(500), merge_mr("need_rebase"), "waiting", "need_rebase")
merge_reread_case("merge-ambiguous-429-open", _error(429), merge_mr(), kind="transient")
merge_reread_case("merge-ambiguous-not-json-merged", _NOT_JSON, _MERGED, "merged")
merge_reread_case("merge-ambiguous-not-json-open", _NOT_JSON, merge_mr(), "waiting", "merging")
merge_reread_case("merge-ambiguous-200-open", {"status": 200, "body": _MERGED}, merge_mr(),
                  "waiting", "merging")
for _code in (405, 422):
    merge_reread_case("merge-refused-{}-merged".format(_code), _error(_code), _MERGED, "merged")
    merge_reread_case("merge-refused-{}-open".format(_code), _error(_code), merge_mr(), "blocked", "refused")
    merge_reread_case("merge-refused-{}-gate".format(_code), _error(_code), merge_mr("not_approved"),
                      "blocked", "not_approved")
merge_reread_case("merge-conflict-409-lagging", _error(409), merge_mr(), "waiting", "head-moved")


# AC-5
def merge_refusal_case(name: str, status: int, kind: str) -> None:
    """A clear refusal of the merge call: its class, and no second read."""
    def run(tmp: Path, helper: Path) -> None:
        sandbox = merge_sandbox(tmp, helper, ({"body": merge_mr()},), _error(status))
        failure(pr_merge(sandbox), "forge: pr-merge: " + kind)
        merge_calls(sandbox, 1)
        equal(reads_after_merge(sandbox), 0, "MR reads after the merge call")
    case(name)(run)


merge_refusal_case("merge-denied-401", 401, "permission")
merge_refusal_case("merge-denied-403", 403, "permission")
merge_refusal_case("merge-invalid-merge-400", 400, "rejected")
merge_refusal_case("merge-invalid-merge-404", 404, "not-found")


@case("merge-invalid-reread-404")
def _merge_reread_fails(tmp: Path, helper: Path) -> None:
    sandbox = merge_sandbox(tmp, helper, ({"body": merge_mr()}, _error(404)))
    failure(pr_merge(sandbox), "forge: pr-merge: not-found")
    merge_calls(sandbox, 1)


def merge_bad_read_case(name: str, reply: Dict[str, Any], kind: str = "rejected") -> None:
    """A first read that fails or lacks what the gate needs: no write."""
    def run(tmp: Path, helper: Path) -> None:
        sandbox = merge_sandbox(tmp, helper, (reply,))
        failure(pr_merge(sandbox), "forge: pr-merge: " + kind)
        check(len(sandbox.glab_calls()) >= 1, "no call was made")
        merge_calls(sandbox, 0)
    case(name)(run)


merge_bad_read_case("merge-invalid-read-401", _error(401), "auth")
merge_bad_read_case("merge-invalid-read-404", _error(404), "not-found")
merge_bad_read_case("merge-invalid-read-500", _error(500), "transient")
merge_bad_read_case("merge-invalid-status-missing",
                    {"body": {k: v for k, v in merge_mr().items() if k != "detailed_merge_status"}})
merge_bad_read_case("merge-invalid-status-null", {"body": merge_mr(None)})
merge_bad_read_case("merge-invalid-status-type", {"body": merge_mr(5)})
merge_bad_read_case("merge-invalid-no-head-pipeline-field",
                    {"body": {k: v for k, v in merge_mr().items() if k != "head_pipeline"}}, "permission")
for _name, _args in _BAD_OPTIONS:
    usage_case("merge-invalid-" + _name, "pr-merge", *_args, "--base", "main")
usage_case("merge-invalid-no-base", "pr-merge", "--number", "7", "--head", HEAD)
merge_gate_case("merge-gate-other-target", dict(merge_mr(), target_branch="release/x"), "blocked",
                "other-target")


# --- O-05: pr-draft and pr-ready ---------------------------------------------

def titled_mr(title: str = "P1 item", draft: bool = False, labels: Tuple[str, ...] = (),
              **kwargs: Any) -> Dict[str, Any]:
    return dict(gitlab_mr(7, draft=draft, **kwargs), title=title, labels=list(labels))


def block_sandbox(tmp: Path, helper: Path, reply: Dict[str, Any], *routes: Dict[str, Any]) -> Sandbox:
    """`reply` answers the read of MR 7."""
    return Sandbox(tmp, helper, routes=[user_route(), route("GET", MR_ONE, reply), *routes])


_READS = [("GET", "user"), ("GET", MR_ONE)]


def one_write(sandbox: Sandbox, method: str, path: str) -> Dict[str, Any]:
    """The JSON body of the only write."""
    writes = sandbox.writes()
    equal([(c["method"], c["path"].lstrip("/")) for c in writes], [(method, path)], "writes")
    equal(sandbox.calls("gh"), [], "gh calls")
    return json.loads(writes[0]["stdin"])


def toggle_case(name: str, operation: str, before: str, after: str) -> None:
    def run(tmp: Path, helper: Path) -> None:
        draft = operation == "pr-draft"
        sandbox = block_sandbox(tmp, helper, {"body": titled_mr(before, draft=not draft)},
                                route("PUT", MR_ONE, {"body": titled_mr(after, draft=draft)}))
        result = sandbox.run(operation, "--number", "7")
        equal(success(result), {"changed": True, "pr": normalized(7, draft=draft)}, "result")
        equal(one_write(sandbox, "PUT", MR_ONE), {"title": after}, "PUT body")
        equal(read_paths(sandbox), _READS + [("PUT", MR_ONE)], "glab calls")
    case(name)(run)


toggle_case("draft-on", "pr-draft", "P1 item", "Draft: P1 item")
toggle_case("draft-off", "pr-ready", "Draft: P1 item", "P1 item")
toggle_case("draft-off-all-prefixes", "pr-ready", "[DRAFT] (Draft) draft:  P1 draft: item",
            "P1 draft: item")
toggle_case("draft-on-long-title", "pr-draft", "t" * 255, "Draft: " + "t" * 248)


def toggle_kept_case(name: str, operation: str, state: str, draft: bool) -> None:
    def run(tmp: Path, helper: Path) -> None:
        mr = titled_mr("Draft: P1 item" if draft else "P1 item", draft=draft, state=state)
        sandbox = block_sandbox(tmp, helper, {"body": mr})
        value = success(sandbox.run(operation, "--number", "7"))
        shown = {"opened": "OPEN", "merged": "MERGED", "closed": "CLOSED"}[state]
        equal(value, {"changed": False, "pr": normalized(7, shown, draft)}, "result")
        equal(read_paths(sandbox), _READS, "glab calls")
        read_only(sandbox)
    case(name)(run)


toggle_kept_case("draft-already-draft", "pr-draft", "opened", True)
toggle_kept_case("draft-already-ready", "pr-ready", "opened", False)
toggle_kept_case("draft-not-open-closed", "pr-draft", "closed", False)
toggle_kept_case("draft-not-open-merged", "pr-ready", "merged", True)


def foreign_mr_case(name: str, args: Tuple[str, ...], mr: Dict[str, Any]) -> None:
    def run(tmp: Path, helper: Path) -> None:
        sandbox = block_sandbox(tmp, helper, {"body": mr})
        failure(sandbox.run(args[0], "--number", "7", *args[1:]), "forge: {}: rejected".format(args[0]))
        equal(read_paths(sandbox), _READS, "glab calls")
        read_only(sandbox)
    case(name)(run)


SINCE = "2026-03-01T10:00:00Z"
UNBLOCKED = "agent:unblocked"
for _kind, _mr in (("fork", titled_mr(labels=(UNBLOCKED,), source=2)),
                   ("author", titled_mr(labels=(UNBLOCKED,), author="example-other-user"))):
    foreign_mr_case("draft-foreign-{}-draft".format(_kind), ("pr-draft",), _mr)
    foreign_mr_case("draft-foreign-{}-ready".format(_kind), ("pr-ready",), dict(_mr, draft=True))
    foreign_mr_case("comments-foreign-" + _kind, ("pr-comments", "--since", SINCE), _mr)
    foreign_mr_case("label-foreign-" + _kind, ("pr-unlabel", "--label", UNBLOCKED), _mr)


def block_failure_case(name: str, args: Tuple[str, ...], reply: Dict[str, Any], kind: str,
                       put: Optional[Dict[str, Any]] = None) -> None:
    """A bad MR read (no write), or with `put` a bad write that is sent once."""
    def run(tmp: Path, helper: Path) -> None:
        routes = [] if put is None else [route("PUT", MR_ONE, put)]
        sandbox = block_sandbox(tmp, helper, reply, *routes)
        failure(sandbox.run(args[0], "--number", "7", *args[1:]),
                "forge: {}: {}".format(args[0], kind))
        check(("GET", MR_ONE) in read_paths(sandbox), "the MR was not read")
        equal(len(sandbox.writes()), 0 if put is None else 1, "write count")
        equal(sandbox.calls("gh"), [], "gh calls")
    case(name)(run)


def _lacking(mr: Dict[str, Any], key: str) -> Dict[str, Any]:
    return {k: v for k, v in mr.items() if k != key}


for _name, _reply, _kind in (
        ("read-401", _error(401), "auth"), ("read-404", _error(404), "not-found"),
        ("read-500", _error(500), "transient"),
        ("mr-missing-iid", {"body": _lacking(titled_mr(), "iid")}, "rejected"),
        ("title-missing", {"body": _lacking(titled_mr(), "title")}, "rejected"),
        ("title-type", {"body": dict(titled_mr(), title=5)}, "rejected")):
    block_failure_case("draft-invalid-" + _name, ("pr-draft",), _reply, _kind)
block_failure_case("draft-invalid-blank-title", ("pr-ready",),
                   {"body": titled_mr("Draft:  ", draft=True)}, "rejected")
for _name, _put, _kind in (
        ("write-403", _error(403), "permission"), ("write-500", _error(500), "transient"),
        ("write-no-effect", {"body": titled_mr()}, "rejected"),
        ("write-answer", {"body": {"message": "unexpected"}}, "rejected")):
    block_failure_case("draft-invalid-" + _name, ("pr-draft",), {"body": titled_mr()}, _kind, put=_put)


def block_usage_case(name: str, operation: str, *args: str) -> None:
    def run(tmp: Path, helper: Path) -> None:
        sandbox = block_sandbox(tmp, helper, {"body": titled_mr()})
        usage(sandbox.run(operation, *args), operation)
        equal(sandbox.calls("glab"), [], "glab calls")
        read_only(sandbox)
    case(name)(run)


_BAD_NUMBERS = (("missing", ()), ("zero", ("--number", "0")), ("text", ("--number", "seven")),
                ("too-large", ("--number", "2147483648")))
for _name, _args in _BAD_NUMBERS:
    block_usage_case("draft-invalid-number-" + _name, "pr-draft", *_args)
    block_usage_case("draft-invalid-ready-number-" + _name, "pr-ready", *_args)
    block_usage_case("comments-invalid-number-" + _name, "pr-comments", *_args)
    block_usage_case("label-invalid-number-" + _name, "pr-unlabel", *_args, "--label", UNBLOCKED)
for _name, _since in (("date-only", "2026-03-01"), ("no-zone", "2026-03-01T10:00:00"),
                      ("offset", "2026-03-01T10:00:00+00:00"), ("fraction", "2026-03-01T10:00:00.5Z"),
                      ("impossible", "2026-02-30T10:00:00Z"), ("text", "yesterday"), ("empty", "")):
    block_usage_case("comments-invalid-since-" + _name, "pr-comments", "--number", "7", "--since", _since)


# --- O-05: pr-comments -------------------------------------------------------

NOTES = MR_ONE + "/notes"
MEMBERS = "projects/" + ENCODED + "/members/all/"
MARKER = "FAKE-IGNORED-NOTE-TEXT"
LATER = "2026-03-01T10:05:00Z"
GUIDANCE = "/unblock use the other example"


def note(iid: int, body: str = GUIDANCE, user: int = 21, created: str = LATER,
         system: bool = False) -> Dict[str, Any]:
    return {"id": iid, "body": body, "system": system, "created_at": created, "updated_at": created,
            "author": {"id": user, "username": "example-user-{}".format(user)}}


def member(user: int, level: int) -> Dict[str, Any]:
    return route("GET", MEMBERS + str(user), {"body": {"id": user, "access_level": level}})


def comment_sandbox(tmp: Path, helper: Path, pages: List[List[Dict[str, Any]]],
                    members: Dict[int, int], mr: Optional[Dict[str, Any]] = None) -> Sandbox:
    """`members`: user id to access level; any other user gets the fake's 404."""
    return block_sandbox(tmp, helper, {"body": mr or titled_mr()},
                         {"method": "GET", "path": NOTES, "pages": [{"body": page} for page in pages]},
                         *(member(user, level) for user, level in members.items()))


def pr_comments(sandbox: Sandbox, since: Optional[str] = SINCE, timeout: int = 10) -> Result:
    args = () if since is None else ("--since", since)
    return sandbox.run("pr-comments", "--number", "7", *args, timeout=timeout)


def looked_up(sandbox: Sandbox) -> List[int]:
    return [int(path[len(MEMBERS):]) for _, path in read_paths(sandbox) if path.startswith(MEMBERS)]


def note_pages(sandbox: Sandbox) -> List[Optional[str]]:
    pages = []
    for _, path in read_paths(sandbox):
        split = urllib.parse.urlsplit(path)
        if split.path == NOTES:
            query = dict(urllib.parse.parse_qsl(split.query))
            equal({k: v for k, v in query.items() if k != "page"},
                  {"activity_filter": "only_comments", "order_by": "created_at", "sort": "desc",
                   "per_page": "100"}, "notes query")
            pages.append(query.get("page"))
    return pages


def printed(found: Dict[str, Any], permission: str = "write") -> Dict[str, Any]:
    return {"author": {"login": found["author"]["username"]}, "authorAssociation": "MEMBER",
            "permission": permission, "body": found["body"], "createdAt": found["created_at"]}


def level_case(level: int, permission: str) -> None:
    def run(tmp: Path, helper: Path) -> None:
        found = note(1)
        mr = titled_mr(labels=("bug", UNBLOCKED, "Agent:other", "team::agent:x"))
        sandbox = comment_sandbox(tmp, helper, [[found]], {21: level}, mr=mr)
        value = success(pr_comments(sandbox))
        equal(value, {"labels": [{"name": UNBLOCKED}], "comments": [printed(found, permission)]}, "result")
        equal(note_pages(sandbox), ["1"], "note pages")
        equal(looked_up(sandbox), [21], "member calls")
        read_only(sandbox)
    case("comments-trusted-level-{}".format(level))(run)


for _level, _permission in ((30, "write"), (40, "maintain"), (50, "admin")):
    level_case(_level, _permission)


def found_case(name: str, pages: List[List[Dict[str, Any]]], members: Dict[int, int],
               expected: Dict[str, Any], lookups: List[int], exact_time: bool = True) -> None:
    """The one note printed is `expected`; no text with MARKER is on either stream."""
    def run(tmp: Path, helper: Path) -> None:
        sandbox = comment_sandbox(tmp, helper, pages, members)
        result = pr_comments(sandbox)
        comments = success(result)["comments"]
        wanted = [printed(expected)]
        if not exact_time:          # the card does not fix the form of a fraction or an offset
            comments = [_lacking(c, "createdAt") for c in comments]
            wanted = [_lacking(c, "createdAt") for c in wanted]
        equal(comments, wanted, "comments")
        check(MARKER not in result.out + result.err, "ignored text in the output")
        equal(note_pages(sandbox), [str(n) for n in range(1, len(pages) + 1)], "note pages")
        equal(looked_up(sandbox), lookups, "member calls")
        read_only(sandbox)
    case(name)(run)


_NEW = note(2, created="2026-03-01T10:09:00Z", user=22)
_OLD = note(1, "/unblock " + MARKER)
found_case("comments-trusted-newest", [[_OLD, _NEW]], {21: 30, 22: 30}, _NEW, [22])
_TIE = note(9, "/unblock later id", user=22)
found_case("comments-trusted-same-time", [[note(8, "/unblock " + MARKER), _TIE]], {21: 30, 22: 30},
           _TIE, [22])
_FIRST_LINE = note(1, "  /unblock \r\nsecond line")
found_case("comments-trusted-first-line", [[_FIRST_LINE]], {21: 30}, _FIRST_LINE, [21])
_FRACTION = note(1, created="2026-03-01T10:00:00.5Z")
found_case("comments-trusted-fraction", [[_FRACTION]], {21: 30}, _FRACTION, [21], exact_time=False)
_OFFSET = note(1, created="2026-03-01T09:30:00.123456789-01:00")
found_case("comments-trusted-offset", [[_OFFSET]], {21: 30}, _OFFSET, [21], exact_time=False)
_CHATTER = [note(1000 - n, "note " + MARKER, user=23) for n in range(100)]
found_case("comments-trusted-second-page", [_CHATTER, [note(1)]], {21: 30}, note(1), [21])
_STRANGERS = [note(100 - n, "/unblock " + MARKER, user=100 + n,
                   created="2026-03-01T11:00:00Z") for n in range(19)]
found_case("comments-trusted-twentieth-author", [_STRANGERS + [note(1)]], {21: 30}, note(1),
           list(range(100, 119)) + [21])


def ignored_case(name: str, notes: List[Dict[str, Any]], members: Dict[int, int],
                 lookups: List[int]) -> None:
    def run(tmp: Path, helper: Path) -> None:
        sandbox = comment_sandbox(tmp, helper, [notes], members)
        result = pr_comments(sandbox)
        equal(success(result), {"labels": [], "comments": []}, "result")
        check(MARKER not in result.out + result.err, "ignored text in the output")
        equal(note_pages(sandbox), ["1"], "note pages")
        equal(looked_up(sandbox), lookups, "member calls")
        read_only(sandbox)
    case(name)(run)


_MARKED = "/unblock " + MARKER
ignored_case("comments-ignored-non-member", [note(1, _MARKED)], {}, [21])
for _level in (5, 20, 25, 29):
    ignored_case("comments-ignored-level-{}".format(_level), [note(1, _MARKED)], {21: _level}, [21])
ignored_case("comments-ignored-once-per-author", [note(2, _MARKED), note(1, _MARKED)], {}, [21])
for _name, _note in (
        ("system", note(1, _MARKED, system=True)),
        ("at-since", note(1, _MARKED, created=SINCE)),
        ("at-since-fraction", note(1, _MARKED, created="2026-03-01T10:00:00.000Z")),
        ("before-since", note(1, _MARKED, created="2026-03-01T09:59:59Z")),
        ("before-since-offset", note(1, _MARKED, created="2026-03-01T10:30:00+01:00")),
        ("edited", dict(note(1, _MARKED, created="2026-02-01T10:00:00Z"), updated_at=LATER)),
        ("plain-text", note(1, "please " + _MARKED)),
        ("longer-word", note(1, "/unblocked " + MARKER)),
        ("second-line", note(1, MARKER + "\n/unblock"))):
    ignored_case("comments-ignored-" + _name, [_note], {21: 50}, [])
found_case("comments-ignored-newer-untrusted",
           [[note(3, _MARKED, user=22, created="2026-03-01T10:20:00Z"),
             note(2, MARKER, created="2026-03-01T10:10:00Z"), note(1)]],
           {21: 30, 22: 20}, note(1), [22, 21])


@case("comments-ignored-no-since")
def _comments_no_since(tmp: Path, helper: Path) -> None:
    sandbox = comment_sandbox(tmp, helper, [[note(1, _MARKED)]], {21: 50},
                              mr=titled_mr(labels=(UNBLOCKED,)))
    result = pr_comments(sandbox, since=None)
    equal(success(result), {"labels": [{"name": UNBLOCKED}], "comments": []}, "result")
    check(MARKER not in result.out + result.err, "ignored text in the output")
    equal(read_paths(sandbox), _READS, "glab calls")
    read_only(sandbox)


@case("comments-ignored-not-open")
def _comments_not_open(tmp: Path, helper: Path) -> None:
    sandbox = comment_sandbox(tmp, helper, [[note(1, _MARKED)]], {21: 50},
                              mr=titled_mr(labels=(UNBLOCKED,), state="closed"))
    result = pr_comments(sandbox)
    equal(success(result), {"labels": [], "comments": []}, "result")
    equal(read_paths(sandbox), _READS, "glab calls")
    read_only(sandbox)


def failed_comments_case(name: str, pages: List[Dict[str, Any]], kind: str = "rejected",
                         reply: Optional[Dict[str, Any]] = None, timeout: int = 10) -> None:
    """`pages`: the note replies; `reply`: the answer of the member call of user 21."""
    def run(tmp: Path, helper: Path) -> None:
        routes = [{"method": "GET", "path": NOTES, "pages": pages},
                  route("GET", MEMBERS + "21", reply or {"body": {"id": 21, "access_level": 30}})]
        sandbox = block_sandbox(tmp, helper, {"body": titled_mr()}, *routes)
        result = pr_comments(sandbox, timeout=timeout)
        failure(result, "forge: pr-comments: " + kind)
        check(result.seconds < HANG_BOUND_S, "took {:.1f} s".format(result.seconds))
        check(any(path.startswith(NOTES) for _, path in read_paths(sandbox)), "no note was read")
        read_only(sandbox)
    case(name)(run)


for _name, _mr, _kind in (
        ("read-500", _error(500), "transient"),
        ("labels-missing", {"body": _lacking(titled_mr(), "labels")}, "rejected"),
        ("labels-type", {"body": dict(titled_mr(), labels="bug")}, "rejected"),
        ("label-type", {"body": dict(titled_mr(), labels=[5])}, "rejected")):
    block_failure_case("comments-invalid-" + _name, ("pr-comments", "--since", SINCE), _mr, _kind)

# Page 1 is full and holds a trusted candidate, so a partial result would show.
_NOTE_PAGE = {"body": [note(1000, _MARKED)] + _CHATTER[1:]}
failed_comments_case("comments-invalid-page-2-500", [_NOTE_PAGE, _error(500)], "transient")
failed_comments_case("comments-invalid-not-json", [_NOTE_PAGE, {"raw": "<html>" + MARKER + "</html>"}])
failed_comments_case("comments-invalid-not-a-list", [_NOTE_PAGE, {"body": {"message": MARKER}}])
failed_comments_case("comments-invalid-too-many-pages", [{"body": _CHATTER}] * 11)
failed_comments_case("comments-invalid-hang", [{"hang": True}], "transient", timeout=1)
for _field in ("system", "body", "created_at", "author"):
    failed_comments_case("comments-invalid-note-missing-" + _field.replace("_", "-"),
                         [_NOTE_PAGE, {"body": [_lacking(note(1, MARKER), _field)]}])
for _name, _bad in (("system", {"system": "false"}), ("body", {"body": None}),
                    ("author-id", {"author": {"id": "21", "username": "example-user"}}),
                    ("author-username", {"author": {"id": 21}}),
                    ("time-no-offset", {"created_at": "2026-03-01T10:05:00"}),
                    ("time-impossible", {"created_at": "2026-02-30T10:05:00Z"}),
                    ("time-text", {"created_at": MARKER})):
    failed_comments_case("comments-invalid-note-" + _name,
                         [_NOTE_PAGE, {"body": [dict(note(1, MARKER), **_bad)]}])
for _name, _reply, _kind in (
        ("401", _error(401), "auth"), ("403", _error(403), "permission"),
        ("500", _error(500), "transient"),
        ("other-id", {"body": {"id": 22, "access_level": 30}}, "rejected"),
        ("no-level", {"body": {"id": 21}}, "rejected"),
        ("level-type", {"body": {"id": 21, "access_level": "30"}}, "rejected")):
    failed_comments_case("comments-invalid-member-" + _name, [{"body": [note(1, _MARKED)]}], _kind,
                         reply=_reply)


@case("comments-invalid-too-many-authors")
def _comments_too_many_authors(tmp: Path, helper: Path) -> None:
    notes = [note(100 - n, _MARKED, user=100 + n) for n in range(21)]
    sandbox = comment_sandbox(tmp, helper, [notes], {})
    failure(pr_comments(sandbox), "forge: pr-comments: rejected")
    equal(looked_up(sandbox), list(range(100, 120)), "member calls")
    read_only(sandbox)


# --- O-05: pr-unlabel and label-create ---------------------------------------

LABELS = "projects/" + ENCODED + "/labels"
_LABELLED = {"body": titled_mr(labels=("bug", UNBLOCKED))}


def pr_unlabel(sandbox: Sandbox) -> Result:
    return sandbox.run("pr-unlabel", "--number", "7", "--label", UNBLOCKED)


@case("label-remove")
def _label_remove(tmp: Path, helper: Path) -> None:
    sandbox = block_sandbox(tmp, helper, _LABELLED,
                            route("PUT", MR_ONE, {"body": titled_mr(labels=("bug",))}))
    equal(success(pr_unlabel(sandbox)), {"changed": True}, "result")
    sent = one_write(sandbox, "PUT", MR_ONE)
    # GitLab takes `remove_labels` as text or as a list.
    check(sent in ({"remove_labels": UNBLOCKED}, {"remove_labels": [UNBLOCKED]}), "PUT body: " + short(sent))


@case("label-remove-absent")
def _label_remove_absent(tmp: Path, helper: Path) -> None:
    sandbox = block_sandbox(tmp, helper, {"body": titled_mr(labels=("bug",))})
    equal(success(pr_unlabel(sandbox)), {"changed": False}, "result")
    equal(read_paths(sandbox), _READS, "glab calls")
    read_only(sandbox)


_UNLABEL = ("pr-unlabel", "--label", UNBLOCKED)
block_failure_case("label-invalid-read-404", _UNLABEL, _error(404), "not-found")
block_failure_case("label-invalid-labels-missing", _UNLABEL,
                   {"body": _lacking(titled_mr(), "labels")}, "rejected")
for _name, _put, _kind in (
        ("write-403", _error(403), "permission"), ("write-500", _error(500), "transient"),
        ("write-no-effect", _LABELLED, "rejected"),
        ("write-answer", {"body": {"message": "unexpected"}}, "rejected")):
    block_failure_case("label-invalid-remove-" + _name, _UNLABEL, _LABELLED, _kind, put=_put)


def create_label_case(name: str, reply: Dict[str, Any], created: Optional[bool], kind: str = "") -> None:
    """Exactly one POST, whatever it answers."""
    def run(tmp: Path, helper: Path) -> None:
        sandbox = Sandbox(tmp, helper, routes=[user_route(), route("POST", LABELS, reply)])
        result = sandbox.run("label-create", "--name", UNBLOCKED)
        if created is None:
            failure(result, "forge: label-create: " + kind)
        else:
            equal(success(result), {"created": created}, "result")
        equal(one_write(sandbox, "POST", LABELS), {"name": UNBLOCKED, "color": "#6699CC"}, "POST body")
    case(name)(run)


create_label_case("label-create-new", {"status": 201, "body": {"id": 3, "name": UNBLOCKED}}, True)
create_label_case("label-create-exists", _error(409), False)
for _name, _reply, _kind in (
        ("401", _error(401), "auth"), ("403", _error(403), "permission"),
        ("500", _error(500), "transient"),
        ("other-name", {"status": 201, "body": {"id": 3, "name": "other"}}, "rejected"),
        ("answer", {"status": 201, "body": []}, "rejected")):
    create_label_case("label-invalid-create-" + _name, _reply, None, _kind)
for _name, _label in (("empty", ""), ("blank", "agent unblocked"), ("comma", "a,b"), ("dash", "-x"),
                      ("too-long", "a" * 64)):
    block_usage_case("label-invalid-name-" + _name, "label-create", "--name=" + _label)
    block_usage_case("label-invalid-label-" + _name, "pr-unlabel", "--number", "7", "--label=" + _label)
block_usage_case("label-invalid-name-missing", "label-create")
block_usage_case("label-invalid-label-missing", "pr-unlabel", "--number", "7")


# --- P200 O-05: open-prs -----------------------------------------------------

QUEUE_HEAD = "queue:head"
OTHER_USER = "example-other-user"


def queue_mr(iid: int, labels: Tuple[str, ...] = (), updated: str = "2026-03-01T10:00:00.000Z",
             target: str = "main", **kwargs: Any) -> Dict[str, Any]:
    """An open MR as the list returns it, on its own loop branch."""
    return dict(gitlab_mr(iid, **kwargs), source_branch="agent/P{}-item".format(iid),
                target_branch=target, labels=list(labels), updated_at=updated)


def open_mr(iid: int, labels: Tuple[str, ...] = (), updated: str = "2026-03-01T10:00:00.000Z",
            target: str = "main", author: str = ME, draft: bool = False) -> Dict[str, Any]:
    """What `open-prs` prints for queue_mr."""
    return dict(normalized(iid, draft=draft), headRefName="agent/P{}-item".format(iid),
                author={"login": author}, baseRefName=target,
                labels=[{"name": name} for name in labels], updatedAt=updated)


def open_prs(sandbox: Sandbox, *args: str) -> Result:
    return sandbox.run("open-prs", *args)


def open_pages(sandbox: Sandbox) -> List[Optional[str]]:
    """Every call is a list read of the open MRs of every author; returns the pages requested."""
    pages = []
    for method, path in read_paths(sandbox):
        split = urllib.parse.urlsplit(path)
        equal((method, split.path), ("GET", MR_LIST), "call")
        query = dict(urllib.parse.parse_qsl(split.query))
        equal((query.get("state"), query.get("per_page")), ("opened", "100"), "list query")
        check("author_username" not in query and "author_id" not in query,
              "the query filters on the author: " + short(split.query))
        pages.append(query.get("page"))
    return pages


def by_label_name(found: object) -> object:
    """The card does not fix the order of the labels of one MR."""
    if not isinstance(found, list):
        return found
    return [dict(mr, labels=sorted(mr["labels"], key=lambda label: label["name"]))
            if isinstance(mr, dict) and isinstance(mr.get("labels"), list) else mr for mr in found]


@case("loop-open-two-pages")
def _loop_open_two_pages(tmp: Path, helper: Path) -> None:
    def fields(iid: int) -> Dict[str, Any]:
        return {"labels": (QUEUE_HEAD,) if iid == 2 else (), "draft": iid % 5 == 0,
                "author": OTHER_USER if iid % 2 else ME, "target": "release/x" if iid == 3 else "main",
                # A fraction and an offset: the time is printed as GitLab sent it.
                "updated": "2026-03-01T{:02d}:{:02d}:00.123+02:00".format(10 + iid // 60, iid % 60)}

    # Ascending in the answers, so the order of the output is the helper's own.
    sandbox = Sandbox(tmp, helper, routes=[
        user_route(), listed([queue_mr(n, **fields(n)) for n in range(1, 101)],
                             [queue_mr(n, **fields(n)) for n in range(101, 104)])])
    value = success(open_prs(sandbox))
    check(isinstance(value, list), "result is not a list: " + short(value))
    equal([mr.get("number") for mr in value], list(range(103, 0, -1)), "numbers")
    for mr in value:
        equal(mr, open_mr(mr["number"], **fields(mr["number"])), "MR {}".format(mr["number"]))
    equal(open_pages(sandbox), ["1", "2"], "pages requested")
    read_only(sandbox)


@case("loop-open-filter")
def _loop_open_filter(tmp: Path, helper: Path) -> None:
    no_source = dict(queue_mr(19), source_project_id=None)
    del no_source["updated_at"]
    branches = ("feature/agent/x", "agent/", "agent/a b", "agent/a;b", "agent/$(x)")
    page = ([queue_mr(20, source=2), no_source]
            + [dict(queue_mr(30 + n), source_branch=branch) for n, branch in enumerate(branches)]
            + [queue_mr(1, labels=("bug", UNBLOCKED, QUEUE_HEAD, "queue:hold"))])
    sandbox = Sandbox(tmp, helper, routes=[user_route(), listed(page)])
    equal(by_label_name(success(open_prs(sandbox))), [open_mr(1, labels=(QUEUE_HEAD, "queue:hold"))],
          "loop MRs")
    equal(open_pages(sandbox), ["1"], "pages requested")
    read_only(sandbox)


@case("loop-open-empty")
def _loop_open_empty(tmp: Path, helper: Path) -> None:
    sandbox = Sandbox(tmp, helper, routes=[user_route(), listed([])])
    equal(success(open_prs(sandbox)), [], "result")
    equal(open_pages(sandbox), ["1"], "pages requested")
    read_only(sandbox)


def failed_open_case(name: str, pages: List[Dict[str, Any]], kind: str = "rejected") -> None:
    def run(tmp: Path, helper: Path) -> None:
        listing = {"method": "GET", "path": MR_LIST, "pages": pages}
        sandbox = Sandbox(tmp, helper, routes=[user_route(), listing])
        failure(open_prs(sandbox), "forge: open-prs: " + kind)
        check(any(path.startswith(MR_LIST) for _, path in read_paths(sandbox)), "no list was read")
        read_only(sandbox)
    case(name)(run)


# Page 1 is full and holds a loop MR, so a partial list would show.
_OPEN_FIRST = {"body": [queue_mr(500)] + [queue_mr(499 - n, source=2) for n in range(99)]}


def _bad_open_mr(name: str, record: Dict[str, Any]) -> None:
    """`record` is page 2; without its one defect it would be printed."""
    failed_open_case("loop-open-invalid-" + name, [_OPEN_FIRST, {"body": [record]}])


for _name, _status, _kind in (("401", 401, "auth"), ("403", 403, "permission"),
                              ("404", 404, "not-found"), ("500", 500, "transient")):
    failed_open_case("loop-open-invalid-page-2-" + _name, [_OPEN_FIRST, _error(_status)], _kind)
failed_open_case("loop-open-invalid-not-json", [_OPEN_FIRST, {"raw": "<html>" + TOKEN + "</html>"}])
failed_open_case("loop-open-invalid-not-a-list", [_OPEN_FIRST, {"body": {"message": "unexpected"}}])
for _field in MR_FIELDS + ("target_branch", "labels", "updated_at"):
    _bad_open_mr("missing-" + _field.replace("_", "-"), _lacking(queue_mr(5), _field))
_bad_open_mr("label-type", dict(queue_mr(5), labels=[5]))
_bad_open_mr("labels-not-a-list", dict(queue_mr(5), labels=QUEUE_HEAD))
_bad_open_mr("target-type", dict(queue_mr(5), target_branch=None))
_bad_open_mr("updated-not-a-time", queue_mr(5, updated="yesterday"))
_bad_open_mr("unknown-state", queue_mr(5, state="reopened"))
failed_open_case("loop-open-invalid-too-many-pages",
                 [_OPEN_FIRST] + [{"body": [queue_mr(2000 - 100 * p - n, source=2) for n in range(100)]}
                                  for p in range(10)])


@case("loop-open-invalid-extra-option")
def _loop_open_extra_option(tmp: Path, helper: Path) -> None:
    sandbox = Sandbox(tmp, helper, routes=[user_route(), listed([])])
    usage(open_prs(sandbox, "--number", "7"), "open-prs")
    equal(sandbox.calls("glab"), [], "glab calls")
    read_only(sandbox)


# --- P200 O-05: pr-label -----------------------------------------------------

def pr_label(sandbox: Sandbox) -> Result:
    return sandbox.run("pr-label", "--number", "7", "--label", QUEUE_HEAD)


_UNQUEUED = {"body": titled_mr(labels=("bug",))}
_QUEUED = {"body": titled_mr(labels=("bug", QUEUE_HEAD))}


@case("label-add-new")
def _label_add_new(tmp: Path, helper: Path) -> None:
    sandbox = block_sandbox(tmp, helper, _UNQUEUED, route("PUT", MR_ONE, _QUEUED))
    equal(success(pr_label(sandbox)), {"changed": True}, "result")
    equal(one_write(sandbox, "PUT", MR_ONE), {"add_labels": QUEUE_HEAD}, "PUT body")
    equal(read_paths(sandbox), _READS + [("PUT", MR_ONE)], "glab calls")


@case("label-add-present")
def _label_add_present(tmp: Path, helper: Path) -> None:
    sandbox = block_sandbox(tmp, helper, _QUEUED)
    equal(success(pr_label(sandbox)), {"changed": False}, "result")
    equal(read_paths(sandbox), _READS, "glab calls")
    read_only(sandbox)


_LABEL_ADD = ("pr-label", "--label", QUEUE_HEAD)
for _kind, _mr in (("fork", titled_mr(labels=("bug",), source=2)),
                   ("author", titled_mr(labels=("bug",), author=OTHER_USER))):
    foreign_mr_case("label-add-foreign-" + _kind, _LABEL_ADD, _mr)

block_failure_case("label-add-invalid-read-404", _LABEL_ADD, _error(404), "not-found")
block_failure_case("label-add-invalid-labels-missing", _LABEL_ADD,
                   {"body": _lacking(titled_mr(), "labels")}, "rejected")
for _name, _put, _kind in (
        ("write-403", _error(403), "permission"), ("write-500", _error(500), "transient"),
        ("write-no-effect", _UNQUEUED, "rejected"),
        ("write-answer", {"body": {"message": "unexpected"}}, "rejected")):
    block_failure_case("label-add-invalid-" + _name, _LABEL_ADD, _UNQUEUED, _kind, put=_put)

for _name, _args in _BAD_NUMBERS:
    block_usage_case("label-add-invalid-number-" + _name, "pr-label", *_args, "--label", QUEUE_HEAD)
for _name, _label in (("empty", ""), ("blank", "queue head"), ("comma", "queue:head,bug"),
                      ("dash", "-x"), ("too-long", "a" * 64)):
    block_usage_case("label-add-invalid-label-" + _name, "pr-label", "--number", "7", "--label=" + _label)
block_usage_case("label-add-invalid-label-missing", "pr-label", "--number", "7")


# --- Runner ------------------------------------------------------------------

@case("log-newline-only-last")
def _log_newline_last(tmp: Path, helper: Path) -> None:
    module = runpy.run_path(str(helper))
    text, cut = module["clean_log"](b"x" * 100 + b"\n", True)
    check(cut and text.startswith("xxxx"), "log discarded: " + short(text))


@case("comments-note-internal-hidden")
def _comments_internal(tmp: Path, helper: Path) -> None:
    module = runpy.run_path(str(helper))
    for key in ("internal", "confidential"):
        check(module["_note"](dict(note(1), **{key: True})).system, key + " note not hidden")
    check(not module["_note"](dict(note(1), internal=False)).system, "public note hidden")


def run_case(item: Tuple[str, Case], helper: Path) -> str:
    name, function = item
    try:
        with tempfile.TemporaryDirectory() as tmp:
            function(Path(tmp), helper)
    except Failed as error:
        return "{}: FAILED {}".format(name, str(error).replace("\n", "\\n"))
    except Exception as error:  # a broken answer must fail its case, not the run
        return "{}: FAILED {}: {}".format(name, type(error).__name__, short(str(error)))
    return name + ": ok"


def main(argv: List[str]) -> int:
    if len(argv) != 1 or not Path(argv[0]).is_dir():
        sys.stderr.write("usage: agentic_forge_selftest.py <repo>\n")
        return 2
    helper = Path(argv[0]).resolve() / HELPER_REL
    if not helper.is_file():
        sys.stderr.write("missing {}\n".format(HELPER_REL.as_posix()))
        return 1
    with ThreadPoolExecutor(max_workers=8) as pool:
        lines = list(pool.map(lambda item: run_case(item, helper), CASES))
    passed = sum(1 for line in lines if line.endswith(": ok"))
    print("\n".join(lines))
    print("cases: {}; ok: {}; failed: {}".format(len(lines), passed, len(lines) - passed))
    return 0 if passed == len(lines) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
