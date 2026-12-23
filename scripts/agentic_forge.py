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
  pr-create --base <b> --head <b> --title <t> --body-file <f> [--draft]
                                   {"created": <bool>, "pr": <MR>}
  pr-body --number <n>             {"body": <str>}
  pr-edit-body --number <n> --body-file <f>
                                   {"number": <int>, "url": <str>}
  commands                         one operation name per line

  <MR> = {"number", "state", "isDraft", "url", "headRefName", "headRefOid",
          "isCrossRepository", "author": {"login"}, "mergedAt"}

Exit 0: the output above. Exit 1: stdout is empty and stderr is one line,
'forge: <operation>: <class>' (unavailable | auth | permission | not-found | transient |
rejected) or 'forge: <operation>: unsupported (host <host>)'. Exit 2: usage or input error,
'forge: <operation>: usage (<fixed text>)', no call made.

Text from `glab`, `gh` or `git` and the origin URL are never printed. Writes no file, changes
no ref, sends no call that merges an MR. Standard library only; Python >= 3.8.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import stat
import subprocess
import sys
from typing import Dict, List, NamedTuple, NoReturn, Optional, Sequence, Tuple
from urllib.parse import quote

OPERATIONS: Tuple[str, ...] = ("detect", "login", "pr-state", "pr-for-branch", "loop-prs", "pr-create",
                               "pr-body", "pr-edit-body")
LOOP_BRANCH_PREFIX = "agent/"
GITLAB_HOST = "gitlab.com"
GITHUB_HOST = "github.com"
DEFAULT_TIMEOUT_S, MAX_TIMEOUT_S = 30, 60
PER_PAGE, MAX_PAGES = 100, 10
MAX_TITLE_CHARS, MAX_BODY_CHARS = 255, 1_000_000
DRAFT_PREFIX = "Draft: "
STATES: Dict[str, str] = {"opened": "OPEN", "locked": "OPEN", "merged": "MERGED", "closed": "CLOSED"}

_COMMANDS_OPERATION = "commands"
_GIT_TIMEOUT_S = 30                 # local reads; --timeout bounds the network calls
_MAX_NUMBER = 2_147_483_647
_MAX_REF_CHARS = 255
_URL = re.compile(r"([A-Za-z][A-Za-z0-9+.-]*)://(.*)", re.DOTALL)
_UNSHOWN = re.compile(r"[^a-z0-9._:\[\]-]")                               # never echoed
_LOOPBACK = re.compile(r"localhost|127(?:\.\d{1,3}){3}|\[::1\]")            # fullmatch: a proxy
_GH_FOREIGN = b"known GitHub host"                                        # gh: host is not GitHub
_SEGMENT = re.compile(r"[A-Za-z0-9_.-]+")                              # fullmatch
_HTTP_STATUS = re.compile(r"\(HTTP (\d{3})\)")
_QUICK_ACTION = re.compile(r"(?<![^\r\n])([ \t\r]*)/(?=\r*[A-Za-z])")       # at the start of a line
_STATUS_KINDS: Dict[int, str] = {401: "auth", 403: "permission", 404: "not-found", 429: "transient"}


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
        found = _HTTP_STATUS.findall(done.stderr.decode("utf-8", errors="replace"))
        status = int(found[-1]) if found else None
        if status is None or status >= 500:
            failure = ForgeError("transient")
        else:
            failure = ForgeError(_STATUS_KINDS.get(status, "rejected"))
        failure.status = status
        raise failure
    try:
        return json.loads(done.stdout.decode("utf-8"))
    except (ValueError, RecursionError) as error:
        raise ForgeError("rejected") from error


def api(method: str, path: str, payload: Optional[Dict[str, object]], timeout: int) -> object:
    """One `glab api` call; returns the parsed JSON or raises ForgeError.

    Validates:  none for its arguments — internal, validated by the CLI; the answer must be JSON
    Fails with: `glab` missing -> unavailable; 401 -> auth; 403 -> permission; 404 ->
                not-found; 429, 5xx, no HTTP status, timeout -> transient; any other status or
                invalid JSON -> rejected
    Invariants: argument list, no shell; --hostname gitlab.com; a GET is retried once when
                transient, a write never
    """
    argv = ["glab", "api", "--hostname", GITLAB_HOST, "--method", method, path]
    data = None
    if payload is not None:
        argv += ["-H", "Content-Type: application/json", "--input", "-"]
        data = json.dumps(payload).encode("utf-8")
    if method == "GET":
        try:
            return _call(argv, data, timeout)
        except ForgeError as error:
            if error.kind != "transient":
                raise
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


def _mr_path(project: str, number: Optional[int] = None) -> str:
    """The API path of the project's MR list, or of one MR.

    Validates:  none — internal, project from detect(), number validated by the CLI
    Fails with: never fails
    Invariants: pure; the project is one quoted segment
    """
    path = f"projects/{quote(project, safe='')}/merge_requests"
    return path if number is None else f"{path}/{number}"


def pr_state(project: str, number: int, timeout: int) -> Dict[str, object]:
    """MR `number`, in any state.

    Validates:  the MR -> every field that normalize reads, with its type
    Fails with: the classes of api; a bad MR -> rejected
    Invariants: one read (repeated once when transient); needs no branch; sends no write
    """
    return normalize(api("GET", _mr_path(project, number), None, timeout))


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
    for page in range(1, MAX_PAGES + 1):
        batch = api("GET", f"{path}{page}", None, timeout)
        if not isinstance(batch, list):
            raise ForgeError("rejected")
        # GitLab nulls the source of an MR whose fork was deleted: never a loop MR.
        found.extend(normalize(item) for item in batch
                     if not (isinstance(item, dict) and "source_project_id" in item
                             and item["source_project_id"] is None))
        if len(batch) < PER_PAGE:
            loop = [mr for mr in found
                    if not mr["isCrossRepository"] and mr["author"] == {"login": login}]
            return sorted(loop, key=lambda mr: mr["number"], reverse=True)
    raise ForgeError("rejected")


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
        if not re.fullmatch(r"[0-9]{1,10}", text) or not 1 <= int(text) <= high:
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
    for name in ("pr-state", "pr-body", "pr-edit-body"):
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
    if operation == "pr-for-branch":
        return pr_for_branch(project, args.branch, args.timeout)
    if operation == "pr-create":
        return pr_create(project, args.base, args.head, args.title, body, args.draft, args.timeout)
    if operation == "pr-body":
        return pr_body(project, args.number, args.timeout)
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
