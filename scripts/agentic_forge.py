#!/usr/bin/env python3
"""agentic_forge.py — the GitLab form of the agentic-backlog remote operations (forge helper).

Usage (the working directory is the repository):
  python3 -I -B agentic_forge.py [--timeout <1..60>] <operation>     default: 30 s per call

  detect [--rest]                  {"provider": "github"|"gitlab", "host": <str|null>,
                                    "project": <str|null>}
  login                            {"login": <str>}
  pr-state --number <n>            <MR>
  pr-for-branch --branch <branch>  [<MR>, ...]          newest first
  loop-prs                         [<MR>, ...]          newest first; loop MRs whose headRefName
                                                        starts with "agent/"
  open-prs                         [<MR> + {"baseRefName", "labels": [{"name": <str>}, ...],
                                    "updatedAt"}, ...]  newest first; open same-project MRs on
                                                        agent/ branches, of every author;
                                                        only `queue:` labels
  pr-create --base <b> --head <b> --title <t> --body-file <f> [--draft]
                                   {"created": <bool>, "pr": <MR>}
  pr-body --number <n>             {"body": <str>}
  pr-edit-body --number <n> --body-file <f>
                                   {"number": <int>, "url": <str>}
  ci-state --number <n> --head <sha>
                                   <CI>
  ci-log --job <id>                {"job": <int>, "truncated": <bool>, "log": <str>}
  ci-rerun --number <n> --head <sha>
                                   {"started": <bool>, "state": <str>}
  pr-merge --number <n> --head <sha> --base <branch>
                                   {"result": "merged"|"waiting"|"blocked",
                                    "reason": <str|null>, "pr": <MR>}
  pr-draft --number <n>            {"changed": <bool>, "pr": <MR>}
  pr-ready --number <n>            {"changed": <bool>, "pr": <MR>}
  pr-comments --number <n> [--since <YYYY-MM-DDTHH:MM:SSZ>]
                                   {"labels": [{"name": <str>}, ...], "comments": [<note>]}
                                   at most one note
  pr-label --number <n> --label <l>
                                   {"changed": <bool>}
  pr-unlabel --number <n> --label <l>
                                   {"changed": <bool>}
  label-create --name <l>          {"created": <bool>}
  commands                         one operation name per line

  <MR> = {"number", "state", "isDraft", "url", "headRefName", "headRefOid",
          "isCrossRepository", "author": {"login"}, "mergedAt"}
  <CI> = {"state": "green"|"pending"|"red"|"none", "reason", "headRefOid",
          "pipeline": {"id", "url", "createdAt"}|null, "kind": "project"|"infra"|null,
          "failedJobs": [{"id", "name", "failureReason"}, ...]}
  <note> = {"author": {"login"}, "authorAssociation": "MEMBER",
            "permission": "write"|"maintain"|"admin", "body", "createdAt"}

Exit 0: the output above. Exit 1: stdout is empty and stderr is one line,
'forge: <operation>: <class>' (unavailable | auth | permission | not-found | transient |
rejected) or 'forge: <operation>: unsupported (host <host>)'. Exit 2: usage or input error,
'forge: <operation>: usage (<fixed text>)', no call made.

Text from `glab`, `gh` or `git` and the origin URL are never printed. Writes no file, changes
no ref. Only pr-merge sends a call that merges an MR; no call sets auto-merge. Standard
library only; Python >= 3.8.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import stat
import subprocess
import sys
import threading
import time
from datetime import datetime
from typing import (IO, Callable, Dict, FrozenSet, Iterator, List, NamedTuple, NoReturn, Optional,
                    Sequence, Set, Tuple, TypeVar)
from urllib.parse import quote

OPERATIONS: Tuple[str, ...] = ("detect", "login", "pr-state", "pr-for-branch", "loop-prs", "open-prs",
                               "pr-create",
                               "pr-body", "pr-edit-body", "ci-state", "ci-log", "ci-rerun", "pr-merge",
                               "pr-draft", "pr-ready", "pr-comments", "pr-label",
                               "pr-unlabel", "label-create")
LOOP_BRANCH_PREFIX = "agent/"
GITLAB_HOST = "gitlab.com"
GITHUB_HOST = "github.com"
DEFAULT_TIMEOUT_S, MAX_TIMEOUT_S = 30, 60
PER_PAGE, MAX_PAGES = 100, 10
MAX_TITLE_CHARS, MAX_BODY_CHARS = 255, 1_000_000
DRAFT_PREFIX = "Draft: "
STATES: Dict[str, str] = {"opened": "OPEN", "locked": "OPEN", "merged": "MERGED", "closed": "CLOSED"}
CI_STATES: Dict[str, str] = {
    "success": "green", "failed": "red", "canceled": "red", "skipped": "none", "manual": "none",
    "created": "pending", "waiting_for_resource": "pending", "preparing": "pending",
    "waiting_for_callback": "pending", "pending": "pending", "running": "pending",
    "canceling": "pending", "scheduled": "pending"}
INFRA_REASONS: FrozenSet[str] = frozenset((
    "api_failure", "stuck_or_timeout_failure", "runner_system_failure", "runner_unsupported",
    "scheduler_failure", "data_integrity_failure", "ci_quota_exceeded", "no_matching_runner",
    "stuck_pending_with_matching_runners", "stuck_pending_no_matching_runners",
    "no_updates_running", "no_updates_canceling", "runner_external_dependency_failure",
    "runner_interrupted", "runtime_environment_unavailable", "job_router_failure"))
MERGE_WAITING: FrozenSet[str] = frozenset((
    "unchecked", "checking", "preparing", "approvals_syncing", "ci_still_running",
    "conflict", "need_rebase"))
MAX_LOG_BYTES, MAX_LOG_CHARS = 262_144, 20_000
MAX_JOB_NAME_CHARS = 255
MIN_UNBLOCK_LEVEL = 30                  # Developer (R-5)
MAX_UNBLOCK_AUTHORS = 20
LABEL_COLOR = "#6699CC"
LOOP_LABEL_PREFIX = "agent:"
QUEUE_LABEL_PREFIX = "queue:"

_COMMANDS_OPERATION = "commands"
_GIT_TIMEOUT_S = 30                 # local reads; --timeout bounds the network calls
_MAX_NUMBER = 2_147_483_647
_MAX_REF_CHARS = 255
_MAX_JOB_ID = 9_223_372_036_854_775_807
_BLOCK_BYTES = 65_536                                   # one read of a log, and the stderr tail kept
_COMMIT = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")                              # fullmatch
_REASON = re.compile(r"[a-z0-9_]{1,64}")                                        # fullmatch
_ANSI = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b\n]*(?:\x07|\x1b\\)|[@-_])")
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")                  # all but tab and newline
_TOKEN = re.compile(r"gl[a-z]{1,16}-[A-Za-z0-9_.-]{20,}")
_URL = re.compile(r"([A-Za-z][A-Za-z0-9+.-]*)://(.*)", re.DOTALL)
_UNSHOWN = re.compile(r"[^a-z0-9._:\[\]-]")                               # never echoed
_LOOPBACK = re.compile(r"localhost|127(?:\.\d{1,3}){3}|\[::1\]")            # fullmatch: a proxy
_LOOP_BRANCH = re.compile(r"agent/[A-Za-z0-9._/-]+")                          # fullmatch
_GH_FOREIGN = b"known GitHub host"                                        # gh: host is not GitHub
_SEGMENT = re.compile(r"[A-Za-z0-9_.-]+")                              # fullmatch
_HTTP_STATUS = re.compile(r"\(HTTP (\d{3})\)")
_QUICK_ACTION = re.compile(r"(?<![^\r\n])([ \t\r]*)/(?=\r*[A-Za-z])")       # at the start of a line
_DRAFT_TITLE = re.compile(r"(?:\s*(?:\[draft\]|\(draft\)|draft:))+\s*", re.IGNORECASE)     # match at the start
_LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9:_.-]{0,62}")                                   # fullmatch
_SINCE = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", re.ASCII)                              # fullmatch
_TIME = re.compile(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d+))?(Z|[+-]\d\d:?\d\d)", re.ASCII)      # fullmatch
_STATUS_KINDS: Dict[int, str] = {401: "auth", 403: "permission", 404: "not-found", 429: "transient"}


_Result = TypeVar("_Result")


class ForgeError(Exception):
    """A failed operation; `kind` is one of the classes of the CLI contract, and
    `detail` is "" or a text built by this file, never text from a child process.
    `status` is the HTTP status of a failed API call, when there is one."""

    def __init__(self, kind: str, detail: str = "") -> None:
        super().__init__(kind, detail)
        self.kind, self.detail = kind, detail
        self.status: Optional[int] = None


class UsageError(Exception):
    """A wrong argument or body file; str(exc) is a fixed text."""


class Origin(NamedTuple):
    """The parts of an origin URL that the helper reads."""
    host: Optional[str]       # lower case, no user or port; None: no origin or a local path
    path: str                 # no leading or trailing "/", no ".git"; "" when host is None


def parse_origin(url: str) -> Origin:
    """Read scheme://[user@]host[:port]/path, [user@]host:path, file:// or a local path.

    Validates:  url -> any text
    Fails with: never fails
    Invariants: pure; credentials are dropped
    """
    found = _URL.fullmatch(url)
    if found:
        if found.group(1).lower() == "file":
            return Origin(None, "")
        authority, _, path = found.group(2).partition("/")
        host = authority.rpartition("@")[2]
        if host.startswith("["):
            host = host.partition("]")[0] + "]"
        else:
            # Cut at the first ":" so that a malformed credential is never taken as the host.
            host = host.partition(":")[0]
    else:
        authority, colon, path = url.partition(":")
        if not colon or "/" in authority:
            return Origin(None, "")
        host = authority.rpartition("@")[2]
    host = host.lower()
    path = path.rstrip("/")
    if path.endswith(".git"):
        path = path[:-len(".git")]
    return Origin(host, path.strip("/"))


def _valid_project(path: str) -> bool:
    """True when `path` is at least two safe segments, none "." or "..".

    Validates:  path -> any text
    Fails with: never fails
    Invariants: pure
    """
    segments = path.split("/")
    return len(segments) >= 2 and all(
        _SEGMENT.fullmatch(segment) and segment not in (".", "..") for segment in segments)


def _git(*args: str) -> str:
    """Run one read-only git command in the current folder and return its stdout.

    Validates:  none — internal, fixed arguments
    Fails with: ForgeError("unavailable"): git cannot be run, times out or exits non-zero
    Invariants: no shell, no retry, stdin closed; git output is never printed
    """
    try:
        done = subprocess.run(["git", *args], stdin=subprocess.DEVNULL, capture_output=True,
                              timeout=_GIT_TIMEOUT_S)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ForgeError("unavailable") from error
    if done.returncode != 0:
        raise ForgeError("unavailable")
    return done.stdout.decode("utf-8", errors="replace")


def _gh_says_foreign(timeout: int) -> bool:
    """True only when `gh repo view` says that no remote points to a known GitHub host.

    Validates:  none — internal
    Fails with: never fails; a missing, hanging or otherwise failing `gh` -> False, so a
                transient or login problem stays with the loop's own GitHub handling
    Invariants: bounded by `timeout`; `gh` output is matched, never printed
    """
    try:
        done = subprocess.run(["gh", "repo", "view", "--json", "nameWithOwner"],
                              stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                              stderr=subprocess.PIPE, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return done.returncode != 0 and _GH_FOREIGN in done.stderr


def detect(rest: bool, timeout: int) -> Dict[str, Optional[str]]:
    """Decide the provider from `origin` (R-4).

    Validates:  a gitlab.com path -> at least two segments of [A-Za-z0-9_.-]+, none "." or ".."
    Fails with: `git` missing or not a repository -> unavailable; a bad gitlab.com path ->
                rejected; another host, not loopback and without `rest`, that `gh` calls
                unknown -> unsupported
    Invariants: read-only; calls no network tool for gitlab.com, github.com, no origin or a
                local path
    """
    origin = Origin(None, "")
    if "origin" in _git("remote").splitlines():
        origin = parse_origin(_git("remote", "get-url", "origin").rstrip("\r\n"))
    project = origin.path if _valid_project(origin.path) else None
    if origin.host == GITLAB_HOST:
        if project is None:
            raise ForgeError("rejected")
        return {"provider": "gitlab", "host": origin.host, "project": project}
    shown = None if origin.host is None else _UNSHOWN.sub("?", origin.host) or "none"
    if (origin.host not in (None, GITHUB_HOST) and not rest
            and not _LOOPBACK.fullmatch(origin.host) and _gh_says_foreign(timeout)):
        raise ForgeError("unsupported", f"host {shown}")
    return {"provider": "github", "host": shown, "project": project}


def _gitlab_project(timeout: int) -> str:
    """The project path of a gitlab.com origin.

    Validates:  origin -> on gitlab.com
    Fails with: the classes of detect(); any other provider -> unsupported
    Invariants: never calls `gh` (detect() runs with rest=True)
    """
    found = detect(True, timeout)
    project = found["project"]
    if found["provider"] != "gitlab" or project is None:
        raise ForgeError("unsupported", f"host {found['host'] or 'none'}")
    return project


def _status_error(stderr: bytes) -> ForgeError:
    """The failure of a `glab api` process that exited non-zero.

    Validates:  none — any bytes; only the last HTTP status is read
    Fails with: never fails; returns the error for the caller to raise
    Invariants: pure; no stderr text enters the error
    """
    found = _HTTP_STATUS.findall(stderr.decode("utf-8", errors="replace"))
    status = int(found[-1]) if found else None
    if status is None or status >= 500:
        failure = ForgeError("transient")
    else:
        failure = ForgeError(_STATUS_KINDS.get(status, "rejected"))
    failure.status = status
    return failure


def _retried(read: Callable[[], _Result]) -> _Result:
    """`read()`, repeated once when it fails as transient; for reads only.

    Validates:  none — internal
    Fails with: the errors of `read`
    Invariants: at most two calls
    """
    try:
        return read()
    except ForgeError as error:
        if error.kind != "transient":
            raise
    return read()


def _call(argv: List[str], data: Optional[bytes], timeout: int) -> object:
    """Run one `glab api` process and classify its result.

    Validates:  none — internal, built by api()
    Fails with: the classes of api()
    Invariants: no shell; stderr is read for the HTTP status only
    """
    try:
        done = subprocess.run(argv, input=data or b"", capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired as error:
        raise ForgeError("transient") from error
    except OSError as error:
        raise ForgeError("unavailable") from error
    if done.returncode != 0:
        raise _status_error(done.stderr)
    try:
        return json.loads(done.stdout.decode("utf-8"))
    except (ValueError, RecursionError) as error:
        raise ForgeError("rejected") from error


def _api_argv(method: str, path: str) -> List[str]:
    """The `glab api` argument list of one call to gitlab.com.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    return ["glab", "api", "--hostname", GITLAB_HOST, "--method", method, path]


def api(method: str, path: str, payload: Optional[Dict[str, object]], timeout: int) -> object:
    """One `glab api` call; returns the parsed JSON or raises ForgeError.

    Validates:  none for its arguments — internal, validated by the CLI; the answer must be JSON
    Fails with: `glab` missing -> unavailable; 401 -> auth; 403 -> permission; 404 ->
                not-found; 429, 5xx, no HTTP status, timeout -> transient; any other status or
                invalid JSON -> rejected
    Invariants: argument list, no shell; --hostname gitlab.com; a GET is retried once when
                transient, a write never
    """
    argv = _api_argv(method, path)
    data = None
    if payload is not None:
        argv += ["-H", "Content-Type: application/json", "--input", "-"]
        data = json.dumps(payload).encode("utf-8")
    if method == "GET":
        return _retried(lambda: _call(argv, data, timeout))
    return _call(argv, data, timeout)


def _field(record: object, name: str, kind: type) -> object:
    """record[name], which must be exactly of type `kind` (a bool is not an int).

    Validates:  record -> an object that holds `name` with that type
    Fails with: ForgeError("rejected")
    Invariants: pure
    """
    if not isinstance(record, dict) or type(record.get(name)) is not kind:
        raise ForgeError("rejected")
    return record[name]


def _login(timeout: int) -> str:
    """The user name of the `glab` login (`GET user`).

    Validates:  the answer's `username` -> non-empty text
    Fails with: the classes of api(); a bad answer -> rejected
    Invariants: one read
    """
    name = _field(api("GET", "user", None, timeout), "username", str)
    if not name:
        raise ForgeError("rejected")
    return str(name)


def normalize(mr: object) -> Dict[str, object]:
    """Convert one GitLab MR to <MR>, or raise ForgeError("rejected").

    Validates:  mr -> an object with every field read here, with its type; merged_at may be
                null; state -> a key of STATES
    Fails with: ForgeError("rejected")
    Invariants: pure
    """
    state = str(_field(mr, "state", str))
    if state not in STATES or not isinstance(mr, dict) or "merged_at" not in mr:
        raise ForgeError("rejected")
    merged_at = mr["merged_at"]
    if merged_at is not None and not isinstance(merged_at, str):
        raise ForgeError("rejected")
    return {
        "number": _field(mr, "iid", int),
        "state": STATES[state],
        "isDraft": _field(mr, "draft", bool),
        "url": _field(mr, "web_url", str),
        "headRefName": _field(mr, "source_branch", str),
        "headRefOid": _field(mr, "sha", str),
        "isCrossRepository": _field(mr, "source_project_id", int) != _field(mr, "target_project_id", int),
        "author": {"login": _field(_field(mr, "author", dict), "username", str)},
        "mergedAt": merged_at,
    }


def escape_quick_actions(body: str) -> str:
    """Escape the slash of every line that GitLab could read as a quick action (J-7).

    Validates:  none — any text
    Fails with: never fails
    Invariants: pure; idempotent; other characters are unchanged
    """
    return _QUICK_ACTION.sub(r"\1\\/", body)


def _project_path(project: str) -> str:
    """The API path of the project.

    Validates:  none — internal, project from detect()
    Fails with: never fails
    Invariants: pure; the project is one quoted segment
    """
    return f"projects/{quote(project, safe='')}"


def _mr_path(project: str, number: Optional[int] = None) -> str:
    """The API path of the project's MR list, or of one MR.

    Validates:  none — internal, project from detect(), number validated by the CLI
    Fails with: never fails
    Invariants: pure; the project is one quoted segment
    """
    path = f"{_project_path(project)}/merge_requests"
    return path if number is None else f"{path}/{number}"


def _pages(path: str, timeout: int) -> Iterator[List[object]]:
    """The pages of the list at `path`, which ends with "page=", up to the first short one.

    Validates:  each page -> a list
    Fails with: the classes of api; a page that is no list, or more than MAX_PAGES pages ->
                rejected
    Invariants: a caller that reads to the end has all pages or an error; sends no write
    """
    for page in range(1, MAX_PAGES + 1):
        batch = api("GET", f"{path}{page}", None, timeout)
        if not isinstance(batch, list):
            raise ForgeError("rejected")
        yield batch
        if len(batch) < PER_PAGE:
            return
    raise ForgeError("rejected")


def pr_state(project: str, number: int, timeout: int) -> Dict[str, object]:
    """MR `number`, in any state.

    Validates:  the MR -> every field that normalize reads, with its type
    Fails with: the classes of api; a bad MR -> rejected
    Invariants: one read (repeated once when transient); needs no branch; sends no write
    """
    return normalize(api("GET", _mr_path(project, number), None, timeout))


def _has_source(item: object) -> bool:
    """False for an MR whose source project is null: GitLab nulls it when the fork was
    deleted, so it is never a loop MR.

    Validates:  none — any value; one without the field is left for normalize to reject
    Fails with: never fails
    Invariants: pure
    """
    return not (isinstance(item, dict) and "source_project_id" in item
                and item["source_project_id"] is None)


def _loop_mrs(project: str, query: str, login: str, timeout: int) -> List[Dict[str, object]]:
    """All pages of the MR list for `query`, reduced to loop MRs, newest first.
    `query` is already quoted and has no page fields.

    Validates:  each MR has every field that normalize reads, with its type (an MR whose
                source project is null is skipped)
    Fails with: the classes of api; a bad MR, or more than MAX_PAGES pages -> rejected
    Invariants: returns only MRs with source project = target project and author = `login`;
                all pages or an error, never a partial list
    """
    path = f"{_mr_path(project)}?{query}&per_page={PER_PAGE}&page="
    found: List[Dict[str, object]] = []
    for batch in _pages(path, timeout):
        found.extend(normalize(item) for item in batch if _has_source(item))
    loop = [mr for mr in found
            if not mr["isCrossRepository"] and mr["author"] == {"login": login}]
    return sorted(loop, key=lambda mr: mr["number"], reverse=True)


def pr_for_branch(project: str, branch: str, timeout: int) -> List[Dict[str, object]]:
    """The loop MRs of `branch`, in every state, newest first.

    Validates:  see _loop_mrs
    Fails with: the classes of api; a bad MR, or more than MAX_PAGES pages -> rejected
    Invariants: returns only loop MRs (author = the `GET user` login); all pages or an error
    """
    login = _login(timeout)
    return _loop_mrs(project, f"state=all&source_branch={quote(branch, safe='')}", login, timeout)


def loop_prs(project: str, timeout: int) -> List[Dict[str, object]]:
    """The loop MRs on `agent/` branches, in every state, newest first.

    Validates:  see _loop_mrs
    Fails with: the classes of api; a bad MR, or more than MAX_PAGES pages -> rejected
    Invariants: returns only loop MRs (author = the `GET user` login) whose source branch starts
                with LOOP_BRANCH_PREFIX; all pages or an error; sends no write
    """
    login = _login(timeout)
    # The server filter only keeps the list short; the filter of _loop_mrs is the trusted one.
    found = _loop_mrs(project, f"state=all&author_username={quote(login, safe='')}", login, timeout)
    return [mr for mr in found if str(mr["headRefName"]).startswith(LOOP_BRANCH_PREFIX)]


def _queue_mr(item: object) -> Dict[str, object]:
    """One entry of the open-MR list, as an entry of open-prs.

    Validates:  item -> as normalize, plus `target_branch` text, `labels` list of text and
                `updated_at` a time (see _time)
    Fails with: ForgeError("rejected")
    Invariants: pure; keeps only `queue:` labels; `updated_at` is passed on as sent
    """
    found = normalize(item)
    base = _field(item, "target_branch", str)
    labels = [{"name": name} for name in _label_names(item)
              if name.startswith(QUEUE_LABEL_PREFIX) and _LABEL.fullmatch(name)]
    updated = str(_field(item, "updated_at", str))
    _time(updated)
    return dict(found, baseRefName=base, labels=labels, updatedAt=updated)


def open_prs(project: str, timeout: int) -> List[Dict[str, object]]:
    """The open same-project MRs on loop branches, of every author, newest first: <MR> plus
    "baseRefName", "labels" ([{"name": <str>}, ...], only `queue:` labels) and "updatedAt".

    Validates:  each MR -> as normalize, plus `target_branch` text, `labels` list of text and
                `updated_at` a time (see _time); an MR whose source project is null is skipped
    Fails with: the classes of api; a bad MR, or more than MAX_PAGES pages -> rejected
    Invariants: all pages or an error (an MR that changes state or page between reads can still be
                missing); drops MRs of other source projects and source branches that do not fully
                match _LOOP_BRANCH; sends no write
    """
    path = f"{_mr_path(project)}?state=opened&per_page={PER_PAGE}&page="
    found = [_queue_mr(item) for batch in _pages(path, timeout) for item in batch if _has_source(item)]
    loop = [mr for mr in found
            if not mr["isCrossRepository"] and _LOOP_BRANCH.fullmatch(str(mr["headRefName"]))]
    return sorted(loop, key=lambda mr: mr["number"], reverse=True)


def _open_loop_mr(project: str, head: str, timeout: int) -> Optional[Dict[str, object]]:
    """The newest open loop MR of `head`, or None.

    Validates:  none — internal
    Fails with: the classes of pr_for_branch()
    Invariants: read-only
    """
    return next((mr for mr in pr_for_branch(project, head, timeout) if mr["state"] == "OPEN"), None)


def pr_create(project: str, base: str, head: str, title: str, body: str, draft: bool,
              timeout: int) -> Dict[str, object]:
    """Create the loop MR of `head`, unless an open one exists.

    Validates:  the CLI rules; `body` is already escaped
    Fails with: the classes of api; 409 without an open loop MR on re-read -> rejected
    Invariants: at most one POST; an existing open loop MR is returned unchanged with
                "created": false, also when it is found after a failed POST
    """
    existing = _open_loop_mr(project, head, timeout)
    if existing is not None:
        return {"created": False, "pr": existing}
    payload: Dict[str, object] = {"source_branch": head, "target_branch": base,
                                  "title": _full_title(title, draft), "description": body}
    try:
        created = api("POST", _mr_path(project), payload, timeout)
    except ForgeError as error:
        if error.kind != "transient" and error.status != 409:
            raise
        existing = _open_loop_mr(project, head, timeout)
        if existing is None:
            raise
        return {"created": False, "pr": existing}
    return {"created": True, "pr": normalize(created)}


def pr_body(project: str, number: int, timeout: int) -> Dict[str, object]:
    """The description of MR `number`.

    Validates:  the MR's `description` -> text, or null (read as "")
    Fails with: the classes of api; a bad answer -> rejected
    Invariants: one read
    """
    mr = api("GET", _mr_path(project, number), None, timeout)
    if not isinstance(mr, dict) or "description" not in mr:
        raise ForgeError("rejected")
    text = mr["description"]
    if text is None:
        return {"body": ""}
    if not isinstance(text, str):
        raise ForgeError("rejected")
    return {"body": text}


def pr_edit_body(project: str, number: int, body: str, timeout: int) -> Dict[str, object]:
    """Replace the description of MR `number`.

    Validates:  `body` is already checked and escaped; the edited MR's `iid` and `web_url`
    Fails with: the classes of api; a bad answer -> rejected
    Invariants: changes the description only; one write, never repeated
    """
    mr = api("PUT", _mr_path(project, number), {"description": body}, timeout)
    return {"number": _field(mr, "iid", int), "url": _field(mr, "web_url", str)}


def _optional_text(record: Dict[str, object], name: str) -> Optional[str]:
    """record[name], which must be text, null or absent.

    Validates:  record[name] -> str or None
    Fails with: ForgeError("rejected")
    Invariants: pure
    """
    value = record.get(name)
    if value is not None and not isinstance(value, str):
        raise ForgeError("rejected")
    return value


def _failed_job(job: object) -> Optional[Dict[str, object]]:
    """One job of a pipeline as an entry of "failedJobs"; None unless it failed the pipeline.

    Validates:  job -> `id` integer, `name`, `status` text, `allow_failure` boolean,
                `failure_reason` text, null or absent
    Fails with: ForgeError("rejected")
    Invariants: pure; the name is one printable line of at most MAX_JOB_NAME_CHARS; a reason
                that does not look like one is None
    """
    iid = _field(job, "id", int)
    name = str(_field(job, "name", str))
    status = _field(job, "status", str)
    allowed = _field(job, "allow_failure", bool)
    reason = _optional_text(job, "failure_reason") if isinstance(job, dict) else None
    if status != "failed" or allowed:
        return None
    line = "".join(char if char.isprintable() else " " for char in name[:MAX_JOB_NAME_CHARS])
    if reason is not None and not _REASON.fullmatch(reason):
        reason = None
    return {"id": iid, "name": line, "failureReason": reason}


def _failed_jobs(project: str, pipeline: object, timeout: int) -> List[Dict[str, object]]:
    """The failed jobs of `pipeline`, without the `allow_failure` ones.

    Validates:  see _failed_job; each page -> a list
    Fails with: the classes of api; a bad page or job, or more than MAX_PAGES pages -> rejected
    Invariants: all pages or an error, never a partial list; sends no write
    """
    path = f"{_project_path(project)}/pipelines/{pipeline}/jobs?per_page={PER_PAGE}&page="
    found: List[Dict[str, object]] = []
    for batch in _pages(path, timeout):
        found.extend(entry for entry in map(_failed_job, batch) if entry is not None)
    return found


def ci_state(project: str, number: int, head: str, timeout: int) -> Dict[str, object]:
    """The CI result of MR `number` for commit `head`, as <CI>.

    Validates:  the MR -> `sha` text, `head_pipeline` present, null or an object; the pipeline ->
                `id` integer, `sha`, `status`, `web_url` text, `created_at` text, null or absent;
                status -> a key of CI_STATES; the jobs -> see _failed_job
    Fails with: the classes of api; `head_pipeline` absent (GitLab hides it from a user who
                cannot view pipelines) -> permission; any other bad answer, or more than
                MAX_PAGES job pages -> rejected
    Invariants: green or red only when `head` = MR sha = pipeline sha; all failed jobs or an
                error; sends no write
    """
    mr = api("GET", _mr_path(project, number), None, timeout)
    return _ci_result(project, number, mr, head, timeout)


def _ci_result(project: str, number: int, mr: object, head: str, timeout: int) -> Dict[str, object]:
    """<CI> for an MR answer that was already read; the body of ci_state after its first read.

    Validates:  as ci_state
    Fails with: as ci_state
    Invariants: as ci_state
    """
    sha = str(_field(mr, "sha", str))
    if not isinstance(mr, dict):
        raise ForgeError("rejected")
    if "head_pipeline" not in mr:
        raise ForgeError("permission")
    pipeline = mr["head_pipeline"]
    if pipeline is not None and not isinstance(pipeline, dict):
        raise ForgeError("rejected")
    result: Dict[str, object] = {"state": "pending", "reason": "head-moved", "headRefOid": sha,
                                 "pipeline": None, "kind": None, "failedJobs": []}
    if sha != head:
        return result
    if pipeline is None:
        result.update(state="none", reason="no-pipeline")
        return result
    iid = _field(pipeline, "id", int)
    built = _field(pipeline, "sha", str)
    status = str(_field(pipeline, "status", str))
    result["pipeline"] = {"id": iid, "url": _field(pipeline, "web_url", str),
                          "createdAt": _optional_text(pipeline, "created_at")}
    if status not in CI_STATES:
        raise ForgeError("rejected")
    # J-11: a merged-results pipeline runs on a temporary commit, so it stays pending.
    if built != sha:
        result["reason"] = "other-commit"
        return result
    result.update(state=CI_STATES[status], reason=status)
    if result["state"] == "red":
        failed = _failed_jobs(project, iid, timeout)
        if not failed:
            # A retry between the two reads hides the failed jobs: read the MR again.
            again = api("GET", _mr_path(project, number), None, timeout)
            now = again.get("head_pipeline") if isinstance(again, dict) else None
            if not isinstance(now, dict) or (now.get("id"), now.get("status")) != (iid, status):
                result.update(state="pending", reason="head-moved")
                return result
        if failed:
            infra = all(job["failureReason"] in INFRA_REASONS for job in failed)
        else:
            infra = status == "canceled"
        result.update(kind="infra" if infra else "project", failedJobs=failed)
    return result


def _drain(stream: IO[bytes], keep: int, tail: bytearray, ends: List[bool]) -> None:
    """Read `stream` to its end, holding its last `keep` bytes in `tail`.

    Validates:  none — internal
    Fails with: OSError ends the thread with nothing added to `ends`
    Invariants: `tail` holds at most `keep` bytes plus one block; on the end of the stream,
                appends to `ends` whether earlier bytes were dropped
    """
    cut = False
    for block in iter(lambda: stream.read(_BLOCK_BYTES), b""):
        tail.extend(block)
        if len(tail) > keep:
            del tail[:-keep]
            cut = True
    ends.append(cut)


def _trace(argv: List[str], timeout: int) -> Tuple[bytes, bool]:
    """Run one `glab api` log read: (the last MAX_LOG_BYTES of stdout, earlier bytes dropped).

    Validates:  none — internal, built by ci_log()
    Fails with: the classes of api, without the JSON rule
    Invariants: no shell; both pipes are drained; the process is killed and reaped at the
                timeout and on every other path
    """
    deadline = time.monotonic() + timeout
    try:
        process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, bufsize=0)
    except OSError as error:
        raise ForgeError("unavailable") from error
    out, err = bytearray(), bytearray()
    out_end: List[bool] = []
    err_end: List[bool] = []
    readers = [threading.Thread(target=_drain, args=args, daemon=True)
               for args in ((process.stdout, MAX_LOG_BYTES, out, out_end),
                            (process.stderr, _BLOCK_BYTES, err, err_end))]
    try:
        for reader in readers:
            reader.start()
        process.wait(timeout=timeout)
        for reader in readers:
            reader.join(max(0.0, deadline - time.monotonic()))
    except subprocess.TimeoutExpired as error:
        raise ForgeError("transient") from error
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
    if not out_end or not err_end:          # a pipe is still open, or could not be read
        raise ForgeError("transient")
    if process.returncode != 0:
        raise _status_error(bytes(err))
    return bytes(out), out_end[0]


def clean_log(data: bytes, cut: bool) -> Tuple[str, bool]:
    """(text, truncated) for the last bytes of a log; `cut`: earlier bytes were dropped.

    Validates:  none — internal, any bytes
    Fails with: never fails
    Invariants: pure; redacts before it cuts to MAX_LOG_CHARS; no control character except
                newline and tab
    """
    if cut:
        first, newline, rest = data.partition(b"\n")
        data = rest if rest else first
    text = _ANSI.sub("", data.decode("utf-8", errors="replace")).replace("\r\n", "\n").replace("\r", "\n")
    text = _TOKEN.sub("[redacted]", _CONTROL.sub("", text))
    return text[-MAX_LOG_CHARS:], cut or len(text) > MAX_LOG_CHARS


def ci_log(project: str, job: int, timeout: int) -> Dict[str, object]:
    """The cleaned end of the log of `job`.

    Validates:  the log -> any bytes
    Fails with: the classes of api, without the JSON rule (no log -> not-found)
    Invariants: holds at most MAX_LOG_BYTES of the log plus one read block; one GET, repeated
                once when transient; writes no file
    """
    argv = _api_argv("GET", f"{_project_path(project)}/jobs/{job}/trace")
    text, truncated = clean_log(*_retried(lambda: _trace(argv, timeout)))
    return {"job": job, "truncated": truncated, "log": text}


def ci_rerun(project: str, number: int, head: str, timeout: int) -> Dict[str, object]:
    """Retry the failed and canceled jobs of the red head pipeline of MR `number`.

    Validates:  as ci_state
    Fails with: the classes of ci_state; a refused retry (403) -> permission
    Invariants: at most one POST, never repeated; no POST unless the state is red; 409 (another
                retry is running) -> "started": false
    """
    found = ci_state(project, number, head, timeout)
    pipeline = found["pipeline"]
    if found["state"] != "red" or not isinstance(pipeline, dict):
        return {"started": False, "state": found["state"]}
    try:
        api("POST", f"{_project_path(project)}/pipelines/{pipeline['id']}/retry", None, timeout)
    except ForgeError as error:
        if error.status != 409:
            raise
        return {"started": False, "state": found["state"]}
    return {"started": True, "state": found["state"]}


def _merge_gate(project: str, number: int, mr: object, head: str, base: str,
                timeout: int) -> Optional[Dict[str, object]]:
    """The output of pr-merge by the gate table, or None when nothing prevents the merge.

    Validates:  the MR -> as normalize and, while it is open, as ci_state;
                `detailed_merge_status` -> text, read only when no earlier row matched
    Fails with: the classes of ci_state
    Invariants: sends no write; the first matching row decides
    """
    found = normalize(mr)

    def stop(result: str, reason: object = None) -> Dict[str, object]:
        return {"result": result, "reason": reason, "pr": found}

    # normalize maps `locked` to OPEN, so the raw state is read here.
    state = _field(mr, "state", str)
    if state == "merged":
        return stop("merged")
    if state == "locked":
        return stop("waiting", "merging")
    if state == "closed":
        return stop("blocked", "not_open")
    # The loop gated the branch against `base`; a retargeted MR must not be merged.
    if _field(mr, "target_branch", str) != base:
        return stop("blocked", "other-target")
    ci = _ci_result(project, number, mr, head, timeout)
    if ci["state"] != "green":
        return stop("waiting" if ci["state"] == "pending" else "blocked", ci["reason"])
    if found["isDraft"]:
        return stop("blocked", "draft_status")
    status = str(_field(mr, "detailed_merge_status", str))
    if status == "mergeable":
        return None
    if status in MERGE_WAITING:
        return stop("waiting", status)
    return stop("blocked", status if _REASON.fullmatch(status) else "unknown")


def pr_merge(project: str, number: int, head: str, base: str, timeout: int) -> Dict[str, object]:
    """Merge MR `number` at commit `head`, once, when its CI is green and GitLab says it is mergeable.

    Validates:  as _merge_gate
    Fails with: the classes of ci_state; merge call 401 or 403 -> permission; 400 -> rejected;
                404 -> not-found; no answer, 429 or 5xx, with the MR still open and no obstacle
                -> transient; a failed read after the merge call -> the class of that read
    Invariants: at most one write, the merge call, never repeated; no write unless the gate
                passes; the body is exactly {"sha": head}; "merged" only when an MR read says so
    """
    path = _mr_path(project, number)
    stopped = _merge_gate(project, number, api("GET", path, None, timeout), head, base, timeout)
    if stopped is not None:
        return stopped
    failure: Optional[ForgeError] = None
    try:
        api("PUT", f"{path}/merge", {"sha": head}, timeout)
    except ForgeError as error:
        # The read before succeeded with this login: 401 means the user may not accept the MR.
        if error.status == 401:
            raise ForgeError("permission") from error
        if error.status in (400, 403, 404) or error.kind == "unavailable":
            raise
        failure = error
    # Neither a success body nor a lost answer is trusted: a second read decides.
    mr = api("GET", path, None, timeout)
    stopped = _merge_gate(project, number, mr, head, base, timeout)
    if stopped is not None:
        return stopped
    if failure is not None and failure.kind == "transient":
        raise failure
    if failure is None or failure.status is None:       # accepted, or an answer that is not JSON
        result, reason = "waiting", "merging"
    elif failure.status == 409:                         # the MR `sha` may lag
        result, reason = "waiting", "head-moved"
    else:
        result, reason = "blocked", "refused"
    return {"result": result, "reason": reason, "pr": normalize(mr)}


def _loop_mr(project: str, number: int, timeout: int) -> Tuple[Dict[str, object], Dict[str, object]]:
    """(the raw MR, its <MR>); raises ForgeError("rejected") unless it is a loop MR.

    Validates:  the MR -> as normalize; source project = target project; author = the login
    Fails with: the classes of api; a bad answer, or not a loop MR -> rejected
    Invariants: two reads (`GET user`, the MR); sends no write
    """
    login = _login(timeout)
    mr = api("GET", _mr_path(project, number), None, timeout)
    found = normalize(mr)
    if not isinstance(mr, dict) or found["isCrossRepository"] or found["author"] != {"login": login}:
        raise ForgeError("rejected")
    return mr, found


def _label_names(mr: object) -> List[str]:
    """The MR's `labels`, which must be a list of text.

    Validates:  mr -> an object whose `labels` is a list of text
    Fails with: ForgeError("rejected")
    Invariants: pure; returns a copy
    """
    names = _field(mr, "labels", list)
    if not isinstance(names, list) or not all(isinstance(name, str) for name in names):
        raise ForgeError("rejected")
    return list(names)


def set_draft(project: str, number: int, draft: bool, timeout: int) -> Dict[str, object]:
    """Make loop MR `number` a draft, or ready, through its title.

    Validates:  the MR -> as _loop_mr, plus `title` text
    Fails with: the classes of api; not a loop MR, a bad answer, a title that is blank without
                its draft prefixes, or an answer whose `draft` is not the wanted one -> rejected
    Invariants: at most one write, never repeated; its body holds only `title`, of at most
                MAX_TITLE_CHARS; no write when the MR is not open or already in the wanted state
    """
    mr, found = _loop_mr(project, number, timeout)
    title = str(_field(mr, "title", str))
    if found["state"] != "OPEN" or found["isDraft"] == draft:
        return {"changed": False, "pr": found}
    prefixes = _DRAFT_TITLE.match(title)
    rest = title[prefixes.end():] if prefixes else title
    if not rest.strip():
        raise ForgeError("rejected")
    wanted = (_full_title(rest, True) if draft else rest)[:MAX_TITLE_CHARS]
    changed = normalize(api("PUT", _mr_path(project, number), {"title": wanted}, timeout))
    if changed["isDraft"] != draft:
        raise ForgeError("rejected")
    return {"changed": True, "pr": changed}


def _time(text: str) -> datetime:
    """An ISO 8601 time with `Z` or a numeric offset and optional fraction; else ForgeError("rejected").

    Validates:  text -> that form, and a date and time that exist
    Fails with: ForgeError("rejected")
    Invariants: pure; the result has a time zone; digits after the sixth of a fraction are cut
    """
    found = _TIME.fullmatch(text)
    if not found:
        raise ForgeError("rejected")
    # fromisoformat of Python 3.8 takes neither "Z" nor every fraction length.
    moment, fraction, zone = found.groups()
    offset = "+00:00" if zone == "Z" else f"{zone[:3]}:{zone[-2:]}"
    try:
        return datetime.fromisoformat(f"{moment}.{(fraction or '')[:6]:0<6}{offset}")
    except ValueError as error:
        raise ForgeError("rejected") from error


def _is_unblock(body: str) -> bool:
    """True when the first line, split on \\r?\\n and trimmed, is /unblock or /unblock plus a blank.

    Validates:  none — any text
    Fails with: never fails
    Invariants: pure
    """
    first = re.split(r"\r?\n", body, maxsplit=1)[0].strip()
    return re.match(r"/unblock(?:\s|\Z)", first) is not None


def _access_level(project: str, user: int, timeout: int) -> int:
    """The member's access level, inherited included; 0 when GitLab answers 404.

    Validates:  the answer -> `id` equal to `user`, `access_level` integer
    Fails with: the classes of api other than 404; a bad answer -> rejected
    Invariants: one read
    """
    try:
        member = api("GET", f"{_project_path(project)}/members/all/{user}", None, timeout)
    except ForgeError as error:
        if error.status != 404:
            raise
        return 0
    if _field(member, "id", int) != user:
        raise ForgeError("rejected")
    return int(str(_field(member, "access_level", int)))


class _Note(NamedTuple):
    """The checked fields of one MR note."""
    time: datetime
    iid: int
    system: bool
    body: str
    created_at: str
    author: int
    username: str


def _note(record: object) -> _Note:
    """One note of the notes list.

    Validates:  `id`, `author.id` integer; `system` boolean; `body`, `created_at`,
                `author.username` text; `created_at` -> see _time
    Fails with: ForgeError("rejected")
    Invariants: pure
    """
    author = _field(record, "author", dict)
    created = str(_field(record, "created_at", str))
    # An internal note is visible to members only; its text would become public in the MR body.
    hidden = any(isinstance(record, dict) and record.get(key) not in (None, False)
                 for key in ("internal", "confidential"))
    return _Note(_time(created), int(str(_field(record, "id", int))),
                 bool(_field(record, "system", bool)) or hidden, str(_field(record, "body", str)), created,
                 int(str(_field(author, "id", int))), str(_field(author, "username", str)))


def _unblock_note(project: str, number: int, since: datetime, timeout: int) -> List[Dict[str, object]]:
    """The newest trusted /unblock note of MR `number` after `since`, as a list of at most one <note>.

    Validates:  each note -> see _note; a member -> see _access_level
    Fails with: the classes of api; a bad answer, more than MAX_PAGES note pages or more than
                MAX_UNBLOCK_AUTHORS authors to look up -> rejected
    Invariants: all pages or an error; one member read per distinct author of a candidate,
                newest first, up to the first trusted one; sends no write
    """
    path = (f"{_mr_path(project, number)}/notes?activity_filter=only_comments&order_by=created_at"
            f"&sort=desc&per_page={PER_PAGE}&page=")
    notes = [_note(record) for batch in _pages(path, timeout) for record in batch]
    # The server filter only shortens the list: `system` (system or internal) is checked here.
    candidates = sorted((note for note in notes
                         if not note.system and note.time > since and _is_unblock(note.body)),
                        key=lambda note: (note.time, note.iid), reverse=True)
    looked_up: Set[int] = set()
    for note in candidates:
        if note.author in looked_up:
            continue
        if len(looked_up) == MAX_UNBLOCK_AUTHORS:
            raise ForgeError("rejected")
        looked_up.add(note.author)
        level = _access_level(project, note.author, timeout)
        if level >= MIN_UNBLOCK_LEVEL:
            permission = "admin" if level >= 50 else "maintain" if level >= 40 else "write"
            return [{"author": {"login": note.username}, "authorAssociation": "MEMBER",
                     "permission": permission, "body": note.body, "createdAt": note.created_at}]
    return []


def pr_comments(project: str, number: int, since: Optional[datetime], timeout: int) -> Dict[str, object]:
    """The `agent:` labels of loop MR `number` and its newest trusted /unblock note after `since`.

    Validates:  the MR -> as _loop_mr, plus `labels` list of text; the notes -> see _unblock_note
    Fails with: the classes of api; not a loop MR or a bad answer -> rejected; see _unblock_note
    Invariants: sends no write; prints no text of a note that fails a check; without `since`
                no note is read; an MR that is not open gives empty lists
    """
    mr, found = _loop_mr(project, number, timeout)
    names = _label_names(mr)
    if found["state"] != "OPEN":
        return {"labels": [], "comments": []}
    labels = [{"name": name} for name in names
              if name.startswith(LOOP_LABEL_PREFIX) and _LABEL.fullmatch(name)]
    comments = [] if since is None else _unblock_note(project, number, since, timeout)
    return {"labels": labels, "comments": comments}


def pr_label(project: str, number: int, label: str, timeout: int) -> Dict[str, object]:
    """Add `label` to loop MR `number`: {"changed": <bool>}.

    Validates:  the MR -> as _loop_mr, plus `labels` list of text; `label` is checked by the CLI
    Fails with: the classes of api; not a loop MR, a bad answer, or a label that is missing
                after the write -> rejected
    Invariants: at most one write, never repeated; it sends only `add_labels`; no write when the
                MR already has the label
    """
    mr, _ = _loop_mr(project, number, timeout)
    if label in _label_names(mr):
        return {"changed": False}
    changed = api("PUT", _mr_path(project, number), {"add_labels": label}, timeout)
    if label not in _label_names(changed):
        raise ForgeError("rejected")
    return {"changed": True}


def pr_unlabel(project: str, number: int, label: str, timeout: int) -> Dict[str, object]:
    """Remove `label` from loop MR `number`.

    Validates:  the MR -> as _loop_mr, plus `labels` list of text; `label` is checked by the CLI
    Fails with: the classes of api; not a loop MR, a bad answer, or a label that is still there
                after the write -> rejected
    Invariants: at most one write, never repeated; it sends only `remove_labels`; no write when
                the label is absent
    """
    mr, _ = _loop_mr(project, number, timeout)
    if label not in _label_names(mr):
        return {"changed": False}
    changed = api("PUT", _mr_path(project, number), {"remove_labels": label}, timeout)
    if label in _label_names(changed):
        raise ForgeError("rejected")
    return {"changed": True}


def label_create(project: str, name: str, timeout: int) -> Dict[str, object]:
    """Create the project label `name`, unless it exists.

    Validates:  `name` is checked by the CLI; the created label's `name` -> the one asked for
    Fails with: the classes of api; a bad answer -> rejected
    Invariants: one write, never repeated; 409 (the label exists) -> "created": false
    """
    try:
        created = api("POST", f"{_project_path(project)}/labels",
                      {"name": name, "color": LABEL_COLOR}, timeout)
    except ForgeError as error:
        if error.status != 409:
            raise
        return {"created": False}
    if _field(created, "name", str) != name:
        raise ForgeError("rejected")
    return {"created": True}


# --- CLI ---------------------------------------------------------------------

def _full_title(title: str, draft: bool) -> str:
    """`title`, with DRAFT_PREFIX once when `draft`.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    return DRAFT_PREFIX + title if draft and not title.startswith(DRAFT_PREFIX) else title


def _integer(option: str, high: int):
    """An argparse type for a plain decimal integer from 1 to `high`.

    Validates:  the argument -> digits only, 1..high
    Fails with: UsageError(<fixed text>)
    Invariants: pure
    """
    def convert(text: str) -> int:
        if not re.fullmatch(r"[0-9]{1,19}", text) or not 1 <= int(text) <= high:
            raise UsageError(f"{option} must be an integer from 1 to {high}")
        return int(text)
    return convert


def _ref(option: str):
    """An argparse type for a branch name.

    Validates:  the argument -> 1..255 characters, no blanks or control characters, no
                leading "-"
    Fails with: UsageError(<fixed text>)
    Invariants: pure
    """
    def convert(text: str) -> str:
        if (not 1 <= len(text) <= _MAX_REF_CHARS or not text.isprintable() or " " in text
                or text.startswith("-")):
            raise UsageError(f"{option} is not a valid branch name")
        return text
    return convert


def _commit(option: str):
    """An argparse type for a full commit id.

    Validates:  the argument -> 40 or 64 lower-case hex digits
    Fails with: UsageError(<fixed text>)
    Invariants: pure
    """
    def convert(text: str) -> str:
        if not _COMMIT.fullmatch(text):
            raise UsageError(f"{option} must be a full lower-case commit id")
        return text
    return convert


def _label(option: str):
    """An argparse type for a label name.

    Validates:  the argument -> [A-Za-z0-9][A-Za-z0-9:_.-]{0,62}
    Fails with: UsageError(<fixed text>)
    Invariants: pure
    """
    def convert(text: str) -> str:
        if not _LABEL.fullmatch(text):
            raise UsageError(f"{option} is not a valid label name")
        return text
    return convert


def _since(option: str):
    """An argparse type for a UTC time as YYYY-MM-DDTHH:MM:SSZ.

    Validates:  the argument -> that exact form, and a date and time that exist
    Fails with: UsageError(<fixed text>)
    Invariants: pure
    """
    def convert(text: str) -> datetime:
        message = f"{option} must be a UTC time as YYYY-MM-DDTHH:MM:SSZ"
        if not _SINCE.fullmatch(text):
            raise UsageError(message)
        try:
            return _time(text)
        except ForgeError as error:
            raise UsageError(message) from error
    return convert


def _check_title(title: str, draft: bool) -> None:
    """Validates:  title -> one non-blank UTF-8 line, at most MAX_TITLE_CHARS with the prefix
    Fails with: UsageError(<fixed text>)
    Invariants: pure
    """
    try:
        title.encode("utf-8")
    except UnicodeEncodeError as error:
        raise UsageError("--title is not UTF-8") from error
    if not title.strip() or title.splitlines() != [title]:
        raise UsageError("--title must be one non-blank line")
    if len(_full_title(title, draft)) > MAX_TITLE_CHARS:
        raise UsageError(f"--title is longer than {MAX_TITLE_CHARS} characters")


def _read_body(path: str) -> str:
    """Read the body file and escape its quick actions.

    Validates:  path -> a regular UTF-8 file, not blank, at most MAX_BODY_CHARS after escaping
    Fails with: UsageError(<fixed text>)
    Invariants: reads at most 4 * MAX_BODY_CHARS + 1 bytes; line endings are unchanged
    """
    limit = 4 * MAX_BODY_CHARS          # no UTF-8 text of MAX_BODY_CHARS characters is longer
    try:
        if not stat.S_ISREG(os.stat(path).st_mode):
            raise UsageError("--body-file is not a regular file")
        with open(path, "rb") as handle:
            data = handle.read(limit + 1)
    except (OSError, ValueError) as error:
        raise UsageError("--body-file cannot be read") from error
    too_long = f"--body-file is longer than {MAX_BODY_CHARS} characters"
    if len(data) > limit:
        raise UsageError(too_long)
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as error:
        raise UsageError("--body-file is not UTF-8") from error
    if not text.strip():
        raise UsageError("--body-file is blank")
    body = escape_quick_actions(text)
    if len(body) > MAX_BODY_CHARS:
        raise UsageError(too_long)
    return body


class _Parser(argparse.ArgumentParser):
    """argparse without its own error output, which echoes the argument."""

    def error(self, message: str) -> NoReturn:
        raise UsageError("invalid arguments")


def _parser() -> _Parser:
    """The command line of the module docstring.

    Validates:  none — builds the parser only
    Fails with: never fails
    Invariants: no abbreviations, no help action
    """
    parser = _Parser(prog="agentic_forge.py", add_help=False, allow_abbrev=False)
    parser.add_argument("--timeout", type=_integer("--timeout", MAX_TIMEOUT_S), default=DEFAULT_TIMEOUT_S)
    operations = parser.add_subparsers(dest="operation", required=True, parser_class=_Parser)
    commands = {name: operations.add_parser(name, add_help=False, allow_abbrev=False)
                for name in (*OPERATIONS, _COMMANDS_OPERATION)}
    commands["detect"].add_argument("--rest", action="store_true")
    commands["pr-for-branch"].add_argument("--branch", type=_ref("--branch"), required=True)
    create = commands["pr-create"]
    create.add_argument("--base", type=_ref("--base"), required=True)
    create.add_argument("--head", type=_ref("--head"), required=True)
    create.add_argument("--title", required=True)
    create.add_argument("--draft", action="store_true")
    commands["pr-merge"].add_argument("--base", type=_ref("--base"), required=True)
    for name in ("ci-state", "ci-rerun", "pr-merge"):
        commands[name].add_argument("--head", type=_commit("--head"), required=True)
    commands["ci-log"].add_argument("--job", type=_integer("--job", _MAX_JOB_ID), required=True)
    commands["pr-comments"].add_argument("--since", type=_since("--since"))
    for name in ("pr-label", "pr-unlabel"):
        commands[name].add_argument("--label", type=_label("--label"), required=True)
    commands["label-create"].add_argument("--name", type=_label("--name"), required=True)
    for name in ("pr-state", "pr-body", "pr-edit-body", "ci-state", "ci-rerun", "pr-merge",
                 "pr-draft", "pr-ready", "pr-comments", "pr-label", "pr-unlabel"):
        commands[name].add_argument("--number", type=_integer("--number", _MAX_NUMBER), required=True)
    for name in ("pr-create", "pr-edit-body"):
        commands[name].add_argument("--body-file", required=True)
    return parser


def _run(args: argparse.Namespace) -> object:
    """Run one validated operation and return its JSON value.

    Validates:  the title and the body file, before any call
    Fails with: UsageError; ForgeError
    Invariants: see each operation
    """
    operation = args.operation
    if operation == "detect":
        return detect(args.rest, args.timeout)
    body = _read_body(args.body_file) if operation in ("pr-create", "pr-edit-body") else ""
    if operation == "pr-create":
        _check_title(args.title, args.draft)
    project = _gitlab_project(args.timeout)
    if operation == "login":
        return {"login": _login(args.timeout)}
    if operation == "pr-state":
        return pr_state(project, args.number, args.timeout)
    if operation == "loop-prs":
        return loop_prs(project, args.timeout)
    if operation == "open-prs":
        return open_prs(project, args.timeout)
    if operation == "pr-for-branch":
        return pr_for_branch(project, args.branch, args.timeout)
    if operation == "pr-create":
        return pr_create(project, args.base, args.head, args.title, body, args.draft, args.timeout)
    if operation == "pr-body":
        return pr_body(project, args.number, args.timeout)
    if operation == "ci-state":
        return ci_state(project, args.number, args.head, args.timeout)
    if operation == "ci-log":
        return ci_log(project, args.job, args.timeout)
    if operation == "ci-rerun":
        return ci_rerun(project, args.number, args.head, args.timeout)
    if operation == "pr-merge":
        return pr_merge(project, args.number, args.head, args.base, args.timeout)
    if operation in ("pr-draft", "pr-ready"):
        return set_draft(project, args.number, operation == "pr-draft", args.timeout)
    if operation == "pr-comments":
        return pr_comments(project, args.number, args.since, args.timeout)
    if operation == "pr-label":
        return pr_label(project, args.number, args.label, args.timeout)
    if operation == "pr-unlabel":
        return pr_unlabel(project, args.number, args.label, args.timeout)
    if operation == "label-create":
        return label_create(project, args.name, args.timeout)
    return pr_edit_body(project, args.number, body, args.timeout)


def main(argv: Sequence[str]) -> int:
    """Run the command line; returns the exit status.

    Validates:  operation -> one of OPERATIONS or `commands`; every option as in the card
    Fails with: never raises; invalid input -> 2; every other failure -> 1 with one class line
    Invariants: never prints a token, an origin URL or child output
    """
    name = next((arg for arg in argv if arg in (*OPERATIONS, _COMMANDS_OPERATION)), "cli")
    try:
        args = _parser().parse_args(list(argv))
        if args.operation == _COMMANDS_OPERATION:
            print("\n".join(OPERATIONS))
        else:
            print(json.dumps(_run(args)))
    except UsageError as error:
        sys.stderr.write(f"forge: {name}: usage ({error})\n")
        return 2
    except ForgeError as error:
        detail = f" ({error.detail})" if error.detail else ""
        sys.stderr.write(f"forge: {name}: {error.kind}{detail}\n")
        return 1
    except Exception:  # boundary: a traceback could show child output or the origin URL
        sys.stderr.write(f"forge: {name}: rejected\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
