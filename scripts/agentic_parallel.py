#!/usr/bin/env python3
"""agentic_parallel.py — batch selection, worktree release and worker state for the
agentic-backlog loop's parallel delivery.

Usage:
  python3 -I -B agentic_parallel.py select                          # JSON on stdin
  python3 -I -B agentic_parallel.py release --repo <root> --branch <b> --salvage <dir>
  python3 -I -B agentic_parallel.py status --handoff <file> --branch <b> --repo <root> --stale-after <s>
  python3 -I -B agentic_parallel.py self-test

`select` reads {"max": <n>, "candidates": [{"id": "<id>", "keys": [...] | null}, ...]} and prints
one line per candidate, in order: `parallel: run <id>`, or `parallel: wait <id> (full)`,
`(conflict key <k> with <id>)` or `(keys unreadable)`.
`release` removes the worktree that has the branch checked out, after it saved uncommitted work
as a verified patch. It prints `release: none <branch>`, `release: main <branch>`,
`release: removed <branch>` with ` (saved <patch>)` when it wrote one,
`release: kept <branch> (<reason>)` or `release: error <branch> (<reason>)`. It keeps a worktree
whose work a patch cannot hold: a file hidden from `git status`, staged content that differs
from the working tree, a nested repository, or files in a submodule folder. Ignored files are
removed with the worktree.
`status` prints `worker: done <branch>`, `worker: running <branch>`, `worker: stale <branch>` or
`worker: error <branch> (<reason>)`.
`self-test` runs the built-in tests in a temporary directory: 0 when all pass, else 1.

Exit codes: 0 done; 2 usage error or invalid input (stderr); 3 `release` kept the worktree;
4 a git command or a file read failed.
Standard library only; Python >= 3.8; needs git. Spec: specs/parallel-delivery/spec.md.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from typing import IO, Callable, Dict, List, NamedTuple, Optional, Tuple

EXIT_OK, EXIT_USAGE, EXIT_KEPT, EXIT_FAILED = 0, 2, 3, 4
MAX_INPUT_CHARS = 1_000_000          # of select's stdin
GIT_TIMEOUT_S = 120                  # per git command
DONE_LINE = "worker: done"
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")             # fullmatch
BRANCH = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]*")        # fullmatch, and no ".."
# Variables that would point git at another repository than the folder it runs in.
_GIT_VARIABLES = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR",
                  "GIT_OBJECT_DIRECTORY", "GIT_NAMESPACE", "GIT_PREFIX")
_GITLINK = "160000"                  # the index mode of a nested repository or submodule


class UsageError(Exception):
    """An invalid argument or input; str(exc) is the message of exit 2."""


class GitError(Exception):
    """A git command or a file read failed; str(exc) is the reason, which `release` also uses
    for its own refusals."""


class Candidate(NamedTuple):
    """One item that `select` may start."""
    id: str
    keys: Optional[Tuple[str, ...]]  # None: the declaration could not be read


class Worktree(NamedTuple):
    """One record of `git worktree list`."""
    path: str
    branch: str                      # short name; "" when detached or bare
    locked: bool
    main: bool                       # the first record of the listing


def printable(text: str) -> str:
    """Replace every non-printable character with "?", so that a value from a file or from git
    never adds a line to the output. Non-ASCII printable characters stay, so that a path in the
    output still names its file.

    Validates:  none — any text
    Fails with: never fails
    Invariants: pure; every character of the result is str.isprintable()
    """
    return "".join(char if char.isprintable() else "?" for char in text)


def _git(folder: str, *args: str, stdout: Optional[IO[bytes]] = None) -> str:
    """Run git in `folder`, without a shell. Returns its output, unstripped, or "" when the
    output goes to `stdout`.

    Validates:  none — internal, inputs validated by run_* or main
    Fails with: GitError (timeout, OSError or non-zero exit) with git's last stderr line that
                starts with `fatal:` or `error:`, else its first line
    Invariants: the environment of this process is not changed
    """
    environment = {name: value for name, value in os.environ.items() if name not in _GIT_VARIABLES}
    environment["LC_ALL"] = "C"
    try:
        done = subprocess.run(
            ["git", *args], cwd=folder, env=environment, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE if stdout is None else stdout, stderr=subprocess.PIPE,
            timeout=GIT_TIMEOUT_S, check=False)
    except subprocess.TimeoutExpired as error:
        raise GitError(f"git {args[0]} timed out after {GIT_TIMEOUT_S} s") from error
    except OSError as error:
        raise GitError(printable(f"git {args[0]}: {error.strerror}")) from error
    if done.returncode != 0:
        lines = [line.strip() for line in os.fsdecode(done.stderr).splitlines() if line.strip()]
        marked = [line for line in lines if line.startswith(("fatal:", "error:"))]
        reason = marked[-1] if marked else lines[0] if lines else f"git {args[0]}: exit {done.returncode}"
        raise GitError(printable(reason))
    return "" if stdout is not None else os.fsdecode(done.stdout)


# ---------------------------------------------------------------- select


def parse_request(text: str) -> Tuple[int, List[Candidate]]:
    """The limit and the candidates of a `select` request.

    Validates:  at most MAX_INPUT_CHARS; an object with exactly max and candidates; max -> int
                >= 1, not a bool; candidates -> list of objects with exactly id and keys;
                id -> ID, unique; keys -> null or a list of non-empty strings without control
                characters
    Fails with: UsageError
    Invariants: pure; input order
    """
    if len(text) > MAX_INPUT_CHARS:
        raise UsageError(f"input is longer than {MAX_INPUT_CHARS} characters")
    try:
        data = json.loads(text)
    except (ValueError, RecursionError) as error:
        raise UsageError("input is not valid JSON") from error
    if not isinstance(data, dict) or set(data) != {"max", "candidates"}:
        raise UsageError("input must be an object with exactly max and candidates")
    limit = data["max"]
    if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
        raise UsageError("max must be an integer of 1 or more")
    if not isinstance(data["candidates"], list):
        raise UsageError("candidates must be a list")
    candidates: List[Candidate] = []
    seen = set()
    for position, entry in enumerate(data["candidates"], 1):
        if not isinstance(entry, dict) or set(entry) != {"id", "keys"}:
            raise UsageError(f"candidate {position} must be an object with exactly id and keys")
        item, keys = entry["id"], entry["keys"]
        if not isinstance(item, str) or not ID.fullmatch(item):
            raise UsageError(f"candidate {position} has an invalid id")
        if item in seen:
            raise UsageError(f"candidate id {item} is listed twice")
        seen.add(item)
        if keys is not None and not (isinstance(keys, list) and all(
                isinstance(key, str) and key
                and not any(char < " " or "\x7f" <= char <= "\x9f" for char in key) for key in keys)):
            raise UsageError(f"keys of {item} must be null or a list of non-empty strings "
                             "without control characters")
        candidates.append(Candidate(item, None if keys is None else tuple(keys)))
    return limit, candidates


def select_lines(limit: int, candidates: List[Candidate]) -> List[str]:
    """One line per candidate: it runs, or why it waits. The first candidate always runs.

    Validates:  none — internal, inputs validated by parse_request
    Fails with: never fails
    Invariants: pure; input order; at most `limit` run lines; no key is shared by two units
                that run
    """
    lines: List[str] = []
    running: List[Candidate] = []
    for candidate in candidates:
        reason = ""
        if running:
            if len(running) >= limit:
                reason = "full"
            elif candidate.keys is None or candidates[0].keys is None:
                reason = "keys unreadable"
            else:
                reason = next((f"conflict key {key} with {unit.id}" for key in candidate.keys
                               for unit in running if key in (unit.keys or ())), "")
        if reason:
            lines.append(printable(f"parallel: wait {candidate.id} ({reason})"))
        else:
            running.append(candidate)
            lines.append(f"parallel: run {candidate.id}")
    return lines


def run_select() -> int:
    """The `select` subcommand: read the request from stdin and print the lines.

    Validates:  stdin -> UTF-8 text that parse_request() accepts
    Fails with: UsageError, before any output
    Invariants: reads at most MAX_INPUT_CHARS + 1 characters
    """
    try:
        text = sys.stdin.read(MAX_INPUT_CHARS + 1)
    except UnicodeDecodeError as error:
        raise UsageError("input is not valid text") from error
    for line in select_lines(*parse_request(text)):
        print(line)
    return EXIT_OK


# ---------------------------------------------------------------- release


def worktrees(repo: str) -> List[Worktree]:
    """The records of `git worktree list --porcelain`; the first one is the main checkout.

    Validates:  none — internal, inputs validated by run_* or main
    Fails with: GitError
    Invariants: read-only
    """
    found: List[Worktree] = []
    for record in _git(repo, "worktree", "list", "--porcelain").split("\n\n"):
        fields = record.split("\n")
        path = next((line[9:] for line in fields if line.startswith("worktree ")), None)
        if path is None:
            continue
        branch = next((line[18:] for line in fields if line.startswith("branch refs/heads/")), "")
        locked = any(line == "locked" or line.startswith("locked ") for line in fields)
        found.append(Worktree(path, branch, locked, not found))
    return found


def _require_own_worktree(repo: str, folder: str) -> None:
    """Refuse a folder where git would act on another working tree: without its `.git` file, git
    in `.claude/worktrees/<name>` finds the main checkout above it.

    Validates:  none — internal, `folder` exists
    Fails with: GitError
    Invariants: read-only
    """
    found = _git(folder, "rev-parse", "--show-toplevel", "--git-common-dir").splitlines()
    expected = _git(repo, "rev-parse", "--git-common-dir").splitlines()
    if (len(found) != 2 or len(expected) != 1
            or os.path.realpath(found[0]) != os.path.realpath(folder)
            or os.path.realpath(os.path.join(folder, found[1]))
            != os.path.realpath(os.path.join(repo, expected[0]))):
        raise GitError("not a worktree of this repository")


def _dirty(folder: str) -> List[Tuple[str, str]]:
    """The (XY, path) entries of `git status`: tracked changes and untracked files that are not
    ignored.

    Validates:  none — internal, inputs validated by run_* or main
    Fails with: GitError
    Invariants: changes no file of the working tree
    """
    output = _git(folder, "status", "--porcelain", "-z", "--untracked-files=all", "--no-renames",
                  "--ignore-submodules=none")
    return [(entry[:2], entry[3:]) for entry in output.split("\0") if entry]


def _hidden_git(folder: str) -> bool:
    """Whether a `.git` entry lies below the root of the worktree, outside the ignored folders.
    Git never lists what it holds, whether or not it is a repository.

    Validates:  none — internal
    Fails with: OSError (a folder cannot be listed)
    Invariants: read-only; symlinks are not followed
    """
    def fail(error: OSError) -> None:
        """Do not let os.walk skip a folder.

        Validates:  none — internal
        Fails with: `error`, always
        Invariants: pure
        """
        raise error

    for root, folders, names in os.walk(folder, onerror=fail):
        found = ".git" in folders or ".git" in names
        if ".git" in folders:
            folders.remove(".git")
        if found and root != folder:
            try:
                _git(folder, "check-ignore", "-q", "--", "./" + os.path.relpath(root, folder))
            except GitError:  # not ignored, or unknown: the caller keeps the worktree
                return True
    return False


def _require_saveable(folder: str, entries: List[Tuple[str, str]]) -> None:
    """Refuse what a patch of the working tree against HEAD cannot hold: a file hidden from
    `git status` (assume-unchanged or skip-worktree and present), files in the folder of a
    submodule or below a `.git` that is not ignored, and staged content that the working tree no longer has (unmerged paths included).

    Validates:  none — internal, `entries` come from _dirty(folder)
    Fails with: GitError, OSError (a submodule folder cannot be listed)
    Invariants: changes no file and no index entry
    """
    for line in _git(folder, "ls-files", "-s", "-v", "-z").split("\0"):
        if not line:
            continue
        meta, _, path = line.partition("\t")
        tag, mode = meta.split()[:2]
        full = os.path.join(folder, path)
        if (tag == "S" or tag.islower()) and os.path.lexists(full):
            raise GitError("file hidden from git status")
        if mode == _GITLINK and os.path.isdir(full) and not os.path.islink(full) and os.listdir(full):
            raise GitError("nested repository or submodule")
    if _hidden_git(folder):
        raise GitError("nested repository or submodule")
    if any(state[0] not in " ?" and state[1] != " " for state, _ in entries):
        raise GitError("staged content differs from the working tree")


def _patch_applies(folder: str, patch: str) -> bool:
    """Whether the patch can be taken back out of the index, that is, it holds the staged changes.

    Validates:  none — internal, `patch` is absolute
    Fails with: never fails; a git failure -> False
    Invariants: read-only (--check)
    """
    try:
        _git(folder, "apply", "--check", "-R", "--cached", "--whitespace=nowarn", patch)
    except GitError:  # any failure means "not verified": the caller keeps the worktree
        return False
    return True


def save_patch(folder: str, branch: str, salvage: str) -> Optional[str]:
    """Stage everything in the worktree and write it as a verified patch in `salvage`. Returns
    the patch path, or None when nothing is staged (only file times or line endings differ).

    Validates:  none — internal, inputs validated by run_release
    Fails with: GitError (nested repository or submodule, salvage inside the worktree, content
                changed while saving, patch empty or not verified), OSError (salvage folder or
                patch file)
    Invariants: changes the worktree's index, never a file of its working tree; never replaces a
                file; leaves no empty, partial or unverified patch
    """
    salvage = os.path.abspath(salvage)
    if (os.path.realpath(salvage) + os.sep).startswith(os.path.realpath(folder) + os.sep):
        raise GitError("salvage folder is inside the worktree")
    _git(folder, "add", "-A")
    staged = _git(folder, "diff", "--cached", "--raw", "--no-renames", "--ignore-submodules=none", "HEAD")
    for line in filter(None, staged.split("\n")):  # a path may hold other line separators
        old_mode, new_mode = line.split()[:2]
        if _GITLINK in (old_mode.lstrip(":"), new_mode):
            raise GitError("nested repository or submodule")
    os.makedirs(salvage, exist_ok=True)
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    patch = os.path.join(salvage, f"{branch.replace('/', '-')}-{stamp}.patch")
    handle = open(patch, "xb")
    try:
        with handle:
            _git(folder, "diff", "--cached", "--binary", "--full-index", "--no-renames", "--unified=3",
                 "--no-ext-diff", "--no-textconv", "--no-color", "--no-relative", "--submodule=short",
                 "--src-prefix=a/", "--dst-prefix=b/", "HEAD", stdout=handle)
        if any(state == "??" or state[1] != " " for state, _ in _dirty(folder)):
            raise GitError("changed while saving")
    except (GitError, OSError):
        os.remove(patch)
        raise
    if os.path.getsize(patch) == 0:
        os.remove(patch)
        if staged:
            raise GitError("empty patch for staged changes")
        return None
    if not _patch_applies(folder, patch):
        os.remove(patch)
        raise GitError("patch not verified")
    return patch


def _require_branch(branch: str) -> None:
    """Reject a branch name that could be read as an option, a path or a revision range.

    Validates:  branch -> BRANCH, no ".."
    Fails with: UsageError
    Invariants: pure
    """
    if not BRANCH.fullmatch(branch) or ".." in branch:
        raise UsageError(f"invalid branch name: {printable(branch)}")


def _delete_placeholder(repo: str, path: str, branch: str) -> None:
    """Delete the harness's `worktree-<folder name>` branch of a removed worktree, when it is
    merged.

    Validates:  none — internal
    Fails with: never fails
    Invariants: never deletes `branch`; never forces a deletion
    """
    name = f"worktree-{os.path.basename(path)}"
    if name == branch:
        return
    # A failure is left alone on purpose: the branch does not exist, or it holds commits that are
    # nowhere else. The worktree is already gone, so this never changes the result.
    with contextlib.suppress(GitError):
        _git(repo, "show-ref", "--verify", "--quiet", f"refs/heads/{name}")
        _git(repo, "branch", "-d", name)


def run_release(repo: str, branch: str, salvage: str) -> int:
    """The `release` subcommand: remove the worktree of `branch` without losing work.

    Validates:  branch -> BRANCH; repo -> an existing folder
    Fails with: UsageError (exit 2); the worktree listing fails -> EXIT_FAILED and
                `release: error`; a failure after the worktree was found -> EXIT_KEPT and
                `release: kept`, whose reason names the patch when one was written
    Invariants: no --force and no clean -x; _require_saveable() refuses before the index changes;
                reset and clean run only after save_patch() returned; the main checkout is never
                changed
    """
    _require_branch(branch)
    if not os.path.isdir(repo):
        raise UsageError(f"repo is not a folder: {printable(repo)}")
    repo = os.path.abspath(repo)
    try:
        record = next((each for each in worktrees(repo) if each.branch == branch), None)
    except GitError as error:
        print(f"release: error {branch} ({printable(str(error))})")
        return EXIT_FAILED
    if record is None or record.main:
        print(f"release: {'none' if record is None else 'main'} {branch}")
        return EXIT_OK
    patch: Optional[str] = None
    try:
        if os.path.isdir(record.path):   # a missing folder has nothing to save
            _require_own_worktree(repo, record.path)
            entries = _dirty(record.path)
            _require_saveable(record.path, entries)   # before anything changes the index
            if entries:
                patch = save_patch(record.path, branch, salvage)
                _git(record.path, "reset", "--hard", "-q", "HEAD")
                _git(record.path, "clean", "-fdq")
        if record.locked:
            _git(repo, "worktree", "unlock", record.path)
        _git(repo, "worktree", "remove", record.path)
    except (GitError, OSError) as error:
        reason = str(error) + (f"; saved {patch}" if patch else "")
        print(f"release: kept {branch} ({printable(reason)})")
        return EXIT_KEPT
    _delete_placeholder(repo, record.path, branch)
    print(f"release: removed {branch}" + (f" (saved {printable(patch)})" if patch else ""))
    return EXIT_OK


# ---------------------------------------------------------------- status


def _done(handoff: str) -> bool:
    """Whether the last non-empty line of the hand-off file is DONE_LINE.

    Validates:  none — internal
    Fails with: OSError (the file exists and cannot be read)
    Invariants: read-only; a missing file is not done; holds one line at a time
    """
    last = b""
    try:
        with open(handoff, "rb") as stream:
            for line in stream:
                last = line.strip() or last
    except FileNotFoundError:
        return False
    return last == DONE_LINE.encode()


def _committed_at(repo: str, branch: str) -> Optional[int]:
    """The committer time of the branch head, or None when the branch does not exist.

    Validates:  none — internal
    Fails with: GitError
    Invariants: read-only
    """
    ref = f"refs/heads/{branch}"
    # The pattern also matches the refs below `ref`, so the name is compared.
    for line in _git(repo, "for-each-ref", "--format=%(refname) %(committerdate:unix)", ref).splitlines():
        name, _, stamp = line.partition(" ")
        if name == ref:
            return int(stamp)
    return None


def _changed_in(folder: str, recent: Callable[[float], bool]) -> bool:
    """Whether the folder, or a file or folder below it, has a recent mtime. `.git` is skipped,
    symlinks are not followed, ignored files count.

    Validates:  none — internal
    Fails with: never fails; what vanishes or cannot be read is skipped
    Invariants: read-only; stops at the first recent one; no recursion
    """
    with contextlib.suppress(OSError):  # a missing folder has no change
        if recent(os.lstat(folder).st_mtime):
            return True
    pending = [folder]
    while pending:
        # A build may delete or replace entries during the walk; they say nothing either way.
        with contextlib.suppress(OSError), os.scandir(pending.pop()) as entries:
            for entry in entries:
                if entry.name == ".git":
                    continue
                with contextlib.suppress(OSError):
                    if recent(entry.stat(follow_symlinks=False).st_mtime):
                        return True
                    if entry.is_dir(follow_symlinks=False):
                        pending.append(entry.path)
    return False


def _alive(handoff: str, branch: str, repo: str, stale_after: int) -> bool:
    """Whether the hand-off file, the branch head or the branch's worktree changed recently,
    looked at in this order.

    Validates:  none — internal
    Fails with: GitError, OSError (the hand-off file cannot be read)
    Invariants: read-only
    """
    now = time.time()

    def recent(stamp: float) -> bool:
        """Whether `stamp` is near now; a time far in the future is not.

        Validates:  none — internal
        Fails with: never fails
        Invariants: pure
        """
        return abs(now - stamp) < stale_after

    with contextlib.suppress(FileNotFoundError):  # not written yet: no time from it
        if recent(os.stat(handoff).st_mtime):
            return True
    committed = _committed_at(repo, branch)
    if committed is not None and recent(committed):
        return True
    return any(_changed_in(record.path, recent) for record in worktrees(repo)
               if record.branch == branch and not record.main)


def run_status(handoff: str, branch: str, repo: str, stale_after: int) -> int:
    """The `status` subcommand: print `worker: done|running|stale <branch>`.

    Validates:  branch -> BRANCH; stale_after -> int >= 1
    Fails with: UsageError (exit 2); a git command fails, or the hand-off file exists and cannot
                be read -> EXIT_FAILED and `worker: error`
    Invariants: read-only; exactly one line
    """
    _require_branch(branch)
    if stale_after < 1:
        raise UsageError("stale-after must be an integer of 1 or more")
    try:
        if _done(handoff):
            word = "done"
        else:
            word = "running" if _alive(handoff, branch, repo, stale_after) else "stale"
    except (GitError, OSError) as error:
        print(f"worker: error {branch} ({printable(str(error))})")
        return EXIT_FAILED
    print(f"worker: {word} {branch}")
    return EXIT_OK


# ---------------------------------------------------------------- self-test

_UNIT = "agent/BL-1"
_OLD_DATE = "@1000000000 +0000"      # a committer date far older than any --stale-after
_OLD_TIME = 1_000_000_000
_STALE_S = 3600


def _expect(got: object, expected: object) -> None:
    """Fail the running case when the values differ.

    Validates:  none — internal
    Fails with: AssertionError("expected <expected> / got <got>"), raised explicitly so that
                -O does not remove it
    Invariants: pure
    """
    if got != expected:
        raise AssertionError(f"expected {expected!r} / got {got!r}")


def _invoke(argv: List[str], stdin: str = "") -> Tuple[int, str, str]:
    """main() with its input given and its output captured; a usage error of argparse gives its
    exit status. Returns (exit, stdout, stderr).

    Validates:  none — internal
    Fails with: whatever main() raises, SystemExit excepted
    Invariants: restores stdin, stdout and stderr
    """
    out, err, real = io.StringIO(), io.StringIO(), sys.stdin
    sys.stdin = io.StringIO(stdin)
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = main(argv)
            except SystemExit as error:
                code = error.code if isinstance(error.code, int) else 1
    finally:
        sys.stdin = real
    return code, out.getvalue(), err.getvalue()


@contextlib.contextmanager
def _environment(**values: str):
    """Set environment variables for a block.

    Validates:  none — internal
    Fails with: never fails
    Invariants: restores the previous values
    """
    before: Dict[str, Optional[str]] = {name: os.environ.get(name) for name in values}
    os.environ.update(values)
    try:
        yield
    finally:
        for name, value in before.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


def _write(folder: str, name: str, content: str) -> str:
    """Write a fixture file, with its parent folders, and return its path.

    Validates:  none — internal
    Fails with: OSError
    Invariants: writes only inside `folder`
    """
    path = os.path.join(folder, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as stream:
        stream.write(content)
    return path


def _files(folder: str) -> Dict[str, bytes]:
    """The content of every file of a working tree, `.git` left out.

    Validates:  none — internal
    Fails with: OSError
    Invariants: read-only
    """
    found: Dict[str, bytes] = {}
    for root, folders, names in os.walk(folder):
        folders[:] = [name for name in folders if name not in (".git", ".claude", ".agentic-backlog")]
        for name in names:
            if name == ".git":
                continue
            with open(os.path.join(root, name), "rb") as stream:
                found[os.path.relpath(os.path.join(root, name), folder)] = stream.read()
    return found


def _repo(tmp: str) -> str:
    """A new repository with one commit on `main` and the unit branch.

    Validates:  none — internal
    Fails with: GitError, OSError
    Invariants: writes only inside a new folder of `tmp`
    """
    repo = os.path.realpath(tempfile.mkdtemp(dir=tmp))
    _git(repo, "init", "-q")
    _git(repo, "symbolic-ref", "HEAD", "refs/heads/main")
    for name, value in (("user.name", "Self Test"), ("user.email", "self-test@example.invalid"),
                        ("commit.gpgsign", "false"), ("core.excludesFile", os.devnull)):
        _git(repo, "config", name, value)
    _write(repo, ".git/info/exclude", ".claude/\n.agentic-backlog/\n")
    _write(repo, ".gitignore", "ignored/\n")
    _write(repo, "tracked.txt", "one\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "base")
    _git(repo, "branch", _UNIT)
    return repo


def _worktree(repo: str, unmerged: bool = False) -> str:
    """A worktree as a worker leaves it: made with a placeholder branch, then switched to the
    unit branch. `unmerged` puts a commit on the placeholder first.

    Validates:  none — internal
    Fails with: GitError
    Invariants: writes only inside `repo`
    """
    path = os.path.join(repo, ".claude", "worktrees", "agent-w")
    _git(repo, "worktree", "add", "-q", "-b", "worktree-agent-w", path)
    if unmerged:
        _git(path, "commit", "-q", "--allow-empty", "-m", "only on the placeholder")
    _git(path, "switch", "-q", _UNIT)
    return path


def _change(path: str) -> None:
    """A changed tracked file, a new file, a binary file and a staged change.

    Validates:  none — internal
    Fails with: GitError, OSError
    Invariants: writes only inside `path`
    """
    _write(path, "tracked.txt", "one\ntwo\n")
    _write(path, "new/file.txt", "new\n")
    with open(os.path.join(path, "blob.bin"), "wb") as stream:
        stream.write(bytes(range(256)) * 4)
    _write(path, "staged.txt", "staged\n")
    _git(path, "add", "staged.txt")


def _salvage(repo: str) -> str:
    """The salvage folder of a fixture repository.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    return os.path.join(repo, ".agentic-backlog", "salvage")


def _release(repo: str, branch: str = _UNIT, salvage: Optional[str] = None) -> Tuple[int, str]:
    """Run `release`. Returns (exit, stdout).

    Validates:  none — internal
    Fails with: whatever main() raises
    Invariants: as `release`
    """
    code, out, _ = _invoke(["release", "--repo", repo, "--branch", branch,
                            "--salvage", salvage or _salvage(repo)])
    return code, out


def _patches(repo: str) -> List[str]:
    """The patch files of a fixture repository.

    Validates:  none — internal
    Fails with: OSError
    Invariants: read-only
    """
    folder = _salvage(repo)
    return [os.path.join(folder, name) for name in sorted(os.listdir(folder))] if os.path.isdir(folder) else []


def _kept(result: Tuple[int, str], path: str, before: Dict[str, bytes], reason: str = "") -> None:
    """`release` kept the worktree and every file of the user.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: read-only
    """
    code, out = result
    _expect((code, out.startswith(f"release: kept {_UNIT} ({reason}"), out.count("\n")), (EXIT_KEPT, True, 1))
    _expect(_files(path), before)


def _removed(repo: str, path: str, result: Tuple[int, str], saved: bool = False) -> None:
    """`release` removed the worktree, naming the only patch when `saved`, and left the main
    checkout clean.

    Validates:  none — internal
    Fails with: AssertionError, GitError, OSError
    Invariants: read-only
    """
    patches = _patches(repo)
    _expect(len(patches), 1 if saved else 0)
    suffix = f" (saved {patches[0]})" if saved else ""
    _expect(result, (EXIT_OK, f"release: removed {_UNIT}{suffix}\n"))
    _expect((os.path.exists(path), len(worktrees(repo))), (False, 1))
    _expect(_dirty(repo), [])


def _select(limit: int, *candidates: Tuple[str, Optional[List[str]]]) -> Tuple[int, str]:
    """Run `select` on (id, keys) pairs. Returns (exit, stdout).

    Validates:  none — internal
    Fails with: whatever main() raises
    Invariants: writes no file
    """
    request = {"max": limit, "candidates": [{"id": item, "keys": keys} for item, keys in candidates]}
    code, out, _ = _invoke(["select"], json.dumps(request))
    return code, out


def _selected(*lines: str) -> Tuple[int, str]:
    """The expected result of `select`: each line is the text after `parallel: `.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    return EXIT_OK, "".join(f"parallel: {line}\n" for line in lines)


def _case_select_free(tmp: str) -> None:
    """Units without a common key all run.

    Validates:  none — internal
    Fails with: AssertionError
    Invariants: writes nothing
    """
    _expect(_select(3, ("A", ["a"]), ("B", ["b"]), ("C", [])), _selected("run A", "run B", "run C"))


def _case_select_conflict(tmp: str) -> None:
    """The key is the first of the candidate's own order, the unit the earliest that declares it.

    Validates:  none — internal
    Fails with: AssertionError
    Invariants: writes nothing
    """
    _expect(_select(3, ("A", ["a"]), ("B", ["b"]), ("C", ["x", "b", "a"])),
            _selected("run A", "run B", "wait C (conflict key b with B)"))
    _expect(_select(3, ("A", ["a"]), ("B", ["a"]), ("C", ["c"])),
            _selected("run A", "wait B (conflict key a with A)", "run C"))


def _case_select_full(tmp: str) -> None:
    """No more than `max` units run.

    Validates:  none — internal
    Fails with: AssertionError
    Invariants: writes nothing
    """
    _expect(_select(2, ("A", []), ("B", []), ("C", [])), _selected("run A", "run B", "wait C (full)"))


def _case_select_order_of_reasons(tmp: str) -> None:
    """`full` comes before `keys unreadable`, which comes before a conflict.

    Validates:  none — internal
    Fails with: AssertionError
    Invariants: writes nothing
    """
    _expect(_select(1, ("A", ["a"]), ("B", ["a"]), ("C", None)),
            _selected("run A", "wait B (full)", "wait C (full)"))
    _expect(_select(3, ("A", None), ("B", ["a"])), _selected("run A", "wait B (keys unreadable)"))


def _case_select_first_unreadable(tmp: str) -> None:
    """A first candidate with unreadable keys runs alone.

    Validates:  none — internal
    Fails with: AssertionError
    Invariants: writes nothing
    """
    _expect(_select(3, ("A", None), ("B", []), ("C", None)),
            _selected("run A", "wait B (keys unreadable)", "wait C (keys unreadable)"))


def _case_select_later_unreadable(tmp: str) -> None:
    """A later candidate with unreadable keys waits and does not stop the next one.

    Validates:  none — internal
    Fails with: AssertionError
    Invariants: writes nothing
    """
    _expect(_select(3, ("A", ["a"]), ("B", None), ("C", ["c"])),
            _selected("run A", "wait B (keys unreadable)", "run C"))


def _case_select_printable(tmp: str) -> None:
    """Non-ASCII printable characters stay; what could break or hide a line becomes "?".

    Validates:  none — internal
    Fails with: AssertionError
    Invariants: writes nothing
    """
    _expect(printable("\u00e9 \u65e5\n\r\x1b\x7f\x85\u2028\udcff"), "\u00e9 \u65e5???????")


def _case_select_empty(tmp: str) -> None:
    """No candidates give no line.

    Validates:  none — internal
    Fails with: AssertionError
    Invariants: writes nothing
    """
    _expect(_select(2), _selected())


def _case_select_invalid(tmp: str) -> None:
    """Each invalid request gives exit 2, one stderr line and no output.

    Validates:  none — internal
    Fails with: AssertionError
    Invariants: writes nothing
    """
    one = '{"id": "A", "keys": []}'
    for text in (
            "{", "[]", '{"max": 1}', '{"max": 1, "candidates": [], "extra": 1}',
            '{"max": true, "candidates": []}', '{"max": 0, "candidates": []}',
            '{"max": 1.5, "candidates": []}', '{"max": 1, "candidates": {}}',
            '{"max": 1, "candidates": [1]}', '{"max": 1, "candidates": [{"id": "A"}]}',
            '{"max": 1, "candidates": [{"id": "-A", "keys": []}]}',
            f'{{"max": 2, "candidates": [{one}, {one}]}}',
            '{"max": 1, "candidates": [{"id": "A", "keys": "a"}]}',
            '{"max": 1, "candidates": [{"id": "A", "keys": [""]}]}',
            '{"max": 1, "candidates": [{"id": "A", "keys": ["a\\n"]}]}',
            '{"max": 1, "candidates": []}' + " " * MAX_INPUT_CHARS):
        code, out, err = _invoke(["select"], text)
        _expect((text[:80], code, out, err.count("\n")), (text[:80], EXIT_USAGE, "", 1))


def _case_release_none(tmp: str) -> None:
    """A branch without a worktree changes nothing.

    Validates:  none — internal
    Fails with: AssertionError, GitError, OSError
    Invariants: writes only inside `tmp`
    """
    repo = _repo(tmp)
    _expect(_release(repo), (EXIT_OK, f"release: none {_UNIT}\n"))
    _expect(_patches(repo), [])


def _case_release_main(tmp: str) -> None:
    """The main checkout is left as it is, uncommitted work included.

    Validates:  none — internal
    Fails with: AssertionError, GitError, OSError
    Invariants: writes only inside `tmp`
    """
    repo = _repo(tmp)
    _change(repo)
    before = (_files(repo), _dirty(repo))
    _expect(_release(repo, "main"), (EXIT_OK, "release: main main\n"))
    _expect((_files(repo), _dirty(repo), _patches(repo)), (*before, []))


def _case_release_clean(tmp: str) -> None:
    """A clean worktree is removed without a patch.

    Validates:  none — internal
    Fails with: AssertionError, GitError, OSError
    Invariants: writes only inside `tmp`
    """
    repo = _repo(tmp)
    path = _worktree(repo)
    _removed(repo, path, _release(repo))


def _case_release_dirty(tmp: str) -> None:
    """Changed, new, binary and staged files go to a patch, then the worktree is removed.

    Validates:  none — internal
    Fails with: AssertionError, GitError, OSError
    Invariants: writes only inside `tmp`
    """
    repo = _repo(tmp)
    path = _worktree(repo)
    _change(path)
    _removed(repo, path, _release(repo), saved=True)


def _case_release_restores_from_patch(tmp: str) -> None:
    """The patch, applied to a checkout of the branch, gives the same files.

    Validates:  none — internal
    Fails with: AssertionError, GitError, OSError
    Invariants: writes only inside `tmp`
    """
    repo = _repo(tmp)
    path = _worktree(repo)
    _change(path)
    os.remove(os.path.join(path, ".gitignore"))
    before = _files(path)
    _removed(repo, path, _release(repo), saved=True)
    check = os.path.join(repo, ".claude", "check")
    _git(repo, "worktree", "add", "-q", check, _UNIT)
    _git(check, "apply", "--index", _patches(repo)[0])
    _expect(_files(check), before)


def _case_release_zero_context(tmp: str) -> None:
    """A `diff.context=0` config does not make the patch of a changed middle line unverifiable.

    Validates:  none — internal
    Fails with: AssertionError, GitError, OSError
    Invariants: writes only inside `tmp`
    """
    repo = _repo(tmp)
    path = _worktree(repo)
    _write(path, "lines.txt", "a\nb\nc\nd\ne\n")
    _git(path, "add", "-A")
    _git(path, "commit", "-q", "-m", "lines")
    _git(repo, "config", "diff.context", "0")
    _write(path, "lines.txt", "a\nb\nchanged\nd\ne\n")
    _removed(repo, path, _release(repo), saved=True)


def _case_release_locked(tmp: str) -> None:
    """A locked worktree is unlocked and removed.

    Validates:  none — internal
    Fails with: AssertionError, GitError, OSError
    Invariants: writes only inside `tmp`
    """
    repo = _repo(tmp)
    path = _worktree(repo)
    _git(repo, "worktree", "lock", "--reason", "agent", path)
    _expect([record.locked for record in worktrees(repo)], [False, True])
    _removed(repo, path, _release(repo))


def _case_release_ignored(tmp: str) -> None:
    """Ignored files go with the worktree and make no patch.

    Validates:  none — internal
    Fails with: AssertionError, GitError, OSError
    Invariants: writes only inside `tmp`
    """
    repo = _repo(tmp)
    path = _worktree(repo)
    _write(path, "ignored/build.log", "log\n")
    _removed(repo, path, _release(repo))


def _case_release_missing_folder(tmp: str) -> None:
    """A record whose folder is gone is removed.

    Validates:  none — internal
    Fails with: AssertionError, GitError, OSError
    Invariants: writes only inside `tmp`
    """
    repo = _repo(tmp)
    path = _worktree(repo)
    shutil.rmtree(path)
    _removed(repo, path, _release(repo))


def _case_release_nested_repo(tmp: str) -> None:
    """A nested repository, without a commit or with a clean one, keeps the worktree.

    Validates:  none — internal
    Fails with: AssertionError, GitError, OSError
    Invariants: writes only inside `tmp`
    """
    for committed in (False, True):
        repo = _repo(tmp)
        path = _worktree(repo)
        _write(path, "tracked.txt", "changed\n")
        nested = os.path.join(path, "nested")
        _write(nested, "inner.txt", "inner\n")
        _git(nested, "init", "-q")
        if committed:
            _git(nested, "add", "-A")
            _git(nested, "-c", "user.name=Self Test", "-c", "user.email=self-test@example.invalid",
                 "-c", "commit.gpgsign=false", "commit", "-q", "-m", "inner")
        before = _files(path)
        _kept(_release(repo), path, before, "nested repository or submodule" if committed else "")
        _expect(_patches(repo), [])


def _state_of(path: str) -> Tuple[Dict[str, bytes], str, List[Tuple[str, str]]]:
    """The files, the index entries with their flags and the status of a working tree.

    Validates:  none — internal
    Fails with: GitError, OSError
    Invariants: changes no file
    """
    return _files(path), _git(path, "ls-files", "-s", "-v", "-z"), _dirty(path)


def _case_release_hidden_file(tmp: str) -> None:
    """A changed file that `git status` does not report keeps the worktree, alone or next to
    another change.

    Validates:  none — internal
    Fails with: AssertionError, GitError, OSError
    Invariants: writes only inside `tmp`
    """
    for flag in ("--assume-unchanged", "--skip-worktree"):
        for other in (False, True):
            repo = _repo(tmp)
            path = _worktree(repo)
            _git(path, "update-index", flag, "tracked.txt")
            _write(path, "tracked.txt", "hidden\n")
            if other:
                _write(path, "other.txt", "other\n")
            before = _state_of(path)
            _kept(_release(repo), path, before[0], "file hidden from git status)")
            _expect((_state_of(path), _patches(repo)), (before, []))


def _case_release_sparse(tmp: str) -> None:
    """Skip-worktree files that a sparse checkout left out do not keep the worktree.

    Validates:  none — internal
    Fails with: AssertionError, GitError, OSError
    Invariants: writes only inside `tmp`
    """
    repo = _repo(tmp)
    path = _worktree(repo)
    _git(path, "update-index", "--skip-worktree", "tracked.txt")
    os.remove(os.path.join(path, "tracked.txt"))
    _removed(repo, path, _release(repo))


def _case_release_index_only(tmp: str) -> None:
    """Staged content that the working tree no longer has keeps the worktree and its index:
    staged then changed, changed back, or deleted.

    Validates:  none — internal
    Fails with: AssertionError, GitError, OSError
    Invariants: writes only inside `tmp`
    """
    for name, later in (("tracked.txt", "later\n"), ("tracked.txt", "one\n"), ("tracked.txt", None),
                        ("added.txt", None)):
        repo = _repo(tmp)
        path = _worktree(repo)
        _write(path, name, "staged\n")
        _git(path, "add", name)
        if later is None:
            os.remove(os.path.join(path, name))
        else:
            _write(path, name, later)
        before = _state_of(path)
        _kept(_release(repo), path, before[0], "staged content differs from the working tree)")
        _expect((_state_of(path), _patches(repo)), (before, []))


def _case_release_submodule_folder(tmp: str) -> None:
    """Git reports nothing inside the folder of a submodule that is not initialized: a file there
    keeps the worktree, an empty folder does not.

    Validates:  none — internal
    Fails with: AssertionError, GitError, OSError
    Invariants: writes only inside `tmp`
    """
    for used in (True, False):
        repo = _repo(tmp)
        path = _worktree(repo)
        head = _git(path, "rev-parse", "HEAD").strip()
        _git(path, "update-index", "--add", "--cacheinfo", f"160000,{head},sub")
        _git(path, "commit", "-q", "-m", "submodule")
        os.makedirs(os.path.join(path, "sub"))
        if not used:
            _removed(repo, path, _release(repo))
            continue
        _write(path, "sub/work.txt", "work\n")
        before = _files(path)
        _kept(_release(repo), path, before, "nested repository or submodule)")
        _expect(_patches(repo), [])


def _case_release_hidden_git_folder(tmp: str) -> None:
    """Git never lists what a `.git` below the root holds: the worktree stays, unless an ignored
    folder holds it.

    Validates:  none — internal
    Fails with: AssertionError, GitError, OSError
    Invariants: writes only inside `tmp`
    """
    for name in ("fx/.git/notes", "fx/.git"):
        repo = _repo(tmp)
        path = _worktree(repo)
        inside = _write(path, name, "not a repository\n")
        _kept(_release(repo), path, _files(path), "nested repository or submodule)")
        _expect((os.path.isfile(inside), _patches(repo)), (True, []))
    repo = _repo(tmp)
    path = _worktree(repo)
    _write(path, "ignored/vendor/.git/notes", "vendored\n")
    _removed(repo, path, _release(repo))


def _case_release_unusual_names(tmp: str) -> None:
    """Paths with spaces, newlines and Unicode line separators come back from the patch.

    Validates:  none — internal
    Fails with: AssertionError, GitError, OSError
    Invariants: writes only inside `tmp`
    """
    repo = _repo(tmp)
    path = _worktree(repo)
    _git(repo, "config", "core.quotePath", "false")
    for name in ("a b/c d.txt", "new\nline.txt", "line\u2028separator.txt"):
        _write(path, name, "content\n")
    before = _files(path)
    _removed(repo, path, _release(repo), saved=True)
    check = os.path.join(repo, ".claude", "check")
    _git(repo, "worktree", "add", "-q", check, _UNIT)
    _git(check, "apply", "--index", _patches(repo)[0])
    _expect(_files(check), before)


def _case_release_bad_patch(tmp: str) -> None:
    """A patch that does not verify is removed and the worktree stays.

    Validates:  none — internal
    Fails with: AssertionError, GitError, OSError
    Invariants: writes only inside `tmp`; restores _patch_applies
    """
    global _patch_applies
    repo = _repo(tmp)
    path = _worktree(repo)
    _change(path)
    before, real = _files(path), _patch_applies
    _patch_applies = lambda folder, patch: False
    try:
        _kept(_release(repo), path, before, "patch not verified)")
    finally:
        _patch_applies = real
    _expect(_patches(repo), [])


def _case_release_changed(tmp: str) -> None:
    """A file written while the patch is saved keeps the worktree.

    Validates:  none — internal
    Fails with: AssertionError, GitError, OSError
    Invariants: writes only inside `tmp`; restores _dirty
    """
    global _dirty
    repo = _repo(tmp)
    path = _worktree(repo)
    _change(path)
    before, real, calls = _files(path), _dirty, []

    def late(folder: str) -> List[Tuple[str, str]]:
        """_dirty(), with a write just before its second call.

        Validates:  none — internal
        Fails with: GitError, OSError
        Invariants: writes only inside `folder`
        """
        calls.append(folder)
        if len(calls) == 2:
            _write(folder, "late.txt", "late\n")
        return real(folder)

    _dirty = late
    try:
        result = _release(repo)
    finally:
        _dirty = real
    _kept(result, path, {**before, "late.txt": b"late\n"}, "changed while saving)")
    _expect(_patches(repo), [])


def _case_release_placeholder(tmp: str) -> None:
    """The merged placeholder branch is deleted with the worktree.

    Validates:  none — internal
    Fails with: AssertionError, GitError, OSError
    Invariants: writes only inside `tmp`
    """
    repo = _repo(tmp)
    path = _worktree(repo)
    _removed(repo, path, _release(repo))
    _expect(_git(repo, "branch", "--format=%(refname:short)").split(), [_UNIT, "main"])


def _case_release_placeholder_unmerged(tmp: str) -> None:
    """A placeholder branch with its own commits stays and changes nothing else.

    Validates:  none — internal
    Fails with: AssertionError, GitError, OSError
    Invariants: writes only inside `tmp`
    """
    repo = _repo(tmp)
    path = _worktree(repo, unmerged=True)
    _removed(repo, path, _release(repo))
    _expect(_git(repo, "branch", "--format=%(refname:short)").split(),
            [_UNIT, "main", "worktree-agent-w"])


def _case_release_git_error(tmp: str) -> None:
    """A listing that fails is exit 4; a failure after the worktree was found keeps it: a folder
    that lost its `.git` file, and a salvage folder inside the worktree.

    Validates:  none — internal
    Fails with: AssertionError, GitError, OSError
    Invariants: writes only inside `tmp`
    """
    broken = tempfile.mkdtemp(dir=tmp)
    _write(broken, ".git", "not a git file\n")
    code, out = _release(broken)
    _expect((code, out.startswith(f"release: error {_UNIT} (fatal: ")), (EXIT_FAILED, True))

    repo = _repo(tmp)
    path = _worktree(repo)
    _change(path)
    before = _files(path)
    _kept(_release(repo, salvage=os.path.join(path, "ignored")), path, before, "salvage folder is inside")
    os.remove(os.path.join(path, ".git"))
    _write(repo, "tracked.txt", "uncommitted in the main checkout\n")
    main_before = (_files(repo), _dirty(repo))
    _kept(_release(repo), path, before, "not a worktree of this repository)")
    _expect((_files(repo), _dirty(repo)), main_before)


def _case_release_clean_fails(tmp: str) -> None:
    """A git step that fails after the patch was written keeps the worktree and names the patch:
    a `clean.requireForce` that is not a boolean stops `git clean` only.

    Validates:  none — internal
    Fails with: AssertionError, GitError, OSError
    Invariants: writes only inside `tmp`
    """
    repo = _repo(tmp)
    path = _worktree(repo)
    _change(path)
    _git(repo, "config", "clean.requireForce", "not-a-boolean")
    code, out = _release(repo)
    patches = _patches(repo)
    _expect((len(patches), os.path.isfile(patches[0]) if patches else False), (1, True))
    _expect((code, out.startswith(f"release: kept {_UNIT} ("), out.endswith(f"; saved {patches[0]})\n"),
             out.count("\n")), (EXIT_KEPT, True, True, 1))
    _expect((os.path.isdir(path), len(worktrees(repo))), (True, 2))


def _case_release_usage(tmp: str) -> None:
    """Bad arguments give exit 2 and no output.

    Validates:  none — internal
    Fails with: AssertionError, GitError, OSError
    Invariants: writes only inside `tmp`
    """
    repo, salvage = _repo(tmp), os.path.join(tmp, "unused")
    for argv in (["--repo", repo, "--branch", "a..b", "--salvage", salvage],
                 ["--repo", repo, "--branch", "a b", "--salvage", salvage],
                 ["--repo", os.path.join(repo, "absent"), "--branch", _UNIT, "--salvage", salvage],
                 ["--repo", repo, "--branch", _UNIT],
                 ["--repo", repo, "--branch", _UNIT, "--salv", salvage]):
        code, out, err = _invoke(["release", *argv])
        _expect((argv, code, out, bool(err)), (argv, EXIT_USAGE, "", True))


def _age(*paths: str) -> None:
    """Give each file, and each folder with all it holds, an old time.

    Validates:  none — internal
    Fails with: OSError
    Invariants: changes only times
    """
    for path in paths:
        for root, folders, names in os.walk(path):
            for name in (*folders, *names):
                os.utime(os.path.join(root, name), (_OLD_TIME, _OLD_TIME))
        os.utime(path, (_OLD_TIME, _OLD_TIME))


def _worker(tmp: str) -> Tuple[str, str, str]:
    """A worker that has done nothing for a long time: (repo, worktree, hand-off file), with an
    ignored file in the worktree and every time old.

    Validates:  none — internal
    Fails with: GitError, OSError
    Invariants: writes only inside `tmp`
    """
    with _environment(GIT_COMMITTER_DATE=_OLD_DATE):
        repo = _repo(tmp)
    path = _worktree(repo)
    _write(path, "ignored/out/build.log", "log\n")
    handoff = _write(repo, ".agentic-backlog/workers/BL-1.md", "")
    _age(path, handoff)
    return repo, path, handoff


def _status(repo: str, handoff: str, branch: str = _UNIT) -> Tuple[int, str]:
    """Run `status`. Returns (exit, stdout).

    Validates:  none — internal
    Fails with: whatever main() raises
    Invariants: writes nothing
    """
    code, out, _ = _invoke(["status", "--handoff", handoff, "--branch", branch, "--repo", repo,
                            "--stale-after", str(_STALE_S)])
    return code, out


def _state(word: str) -> Tuple[int, str]:
    """The expected result of `status` for the unit branch.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    return EXIT_OK, f"worker: {word} {_UNIT}\n"


def _case_status_done(tmp: str) -> None:
    """Done when the last non-empty line says so, however old; not when a line follows it.

    Validates:  none — internal
    Fails with: AssertionError, GitError, OSError
    Invariants: writes only inside `tmp`
    """
    repo, _, handoff = _worker(tmp)
    _write(repo, ".agentic-backlog/workers/BL-1.md", "Result\n  worker: done  \r\n\n")
    _age(handoff)
    _expect(_status(repo, handoff), _state("done"))
    _write(repo, ".agentic-backlog/workers/BL-1.md", "worker: done\nmore\n")
    _age(handoff)
    _expect(_status(repo, handoff), _state("stale"))


def _case_status_running_handoff(tmp: str) -> None:
    """A recent hand-off file means running.

    Validates:  none — internal
    Fails with: AssertionError, GitError, OSError
    Invariants: writes only inside `tmp`
    """
    repo, _, handoff = _worker(tmp)
    os.utime(handoff)
    _expect(_status(repo, handoff), _state("running"))


def _case_status_running_branch(tmp: str) -> None:
    """A recent commit on the branch means running.

    Validates:  none — internal
    Fails with: AssertionError, GitError, OSError
    Invariants: writes only inside `tmp`
    """
    repo, path, handoff = _worker(tmp)
    _git(path, "commit", "-q", "--allow-empty", "-m", "stage")
    _age(path)
    _expect(_status(repo, handoff), _state("running"))


def _case_status_running_worktree(tmp: str) -> None:
    """A recent file in the worktree means running, an ignored one too.

    Validates:  none — internal
    Fails with: AssertionError, GitError, OSError
    Invariants: writes only inside `tmp`
    """
    repo, path, handoff = _worker(tmp)
    os.utime(os.path.join(path, "ignored", "out", "build.log"))
    _expect(_status(repo, handoff), _state("running"))


def _case_status_stale(tmp: str) -> None:
    """Nothing recent means stale, for a branch without a worktree too.

    Validates:  none — internal
    Fails with: AssertionError, GitError, OSError
    Invariants: writes only inside `tmp`
    """
    repo, _, handoff = _worker(tmp)
    _expect(_status(repo, handoff), _state("stale"))
    _expect(_status(repo, handoff, "agent/BL-9"), (EXIT_OK, "worker: stale agent/BL-9\n"))


def _case_status_missing_handoff(tmp: str) -> None:
    """A missing hand-off file is not an error and not done.

    Validates:  none — internal
    Fails with: AssertionError, GitError, OSError
    Invariants: writes only inside `tmp`
    """
    repo, _, handoff = _worker(tmp)
    os.remove(handoff)
    _expect(_status(repo, handoff), _state("stale"))


def _case_status_future_time(tmp: str) -> None:
    """A time far in the future does not keep a worker alive.

    Validates:  none — internal
    Fails with: AssertionError, GitError, OSError
    Invariants: writes only inside `tmp`
    """
    repo, _, handoff = _worker(tmp)
    ahead = time.time() + 10 * _STALE_S
    os.utime(handoff, (ahead, ahead))
    _expect(_status(repo, handoff), _state("stale"))


def _case_status_git_error(tmp: str) -> None:
    """A git failure, and a hand-off file that cannot be read, are exit 4 with one line.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes only inside `tmp`
    """
    broken = tempfile.mkdtemp(dir=tmp)
    _write(broken, ".git", "not a git file\n")
    handoff = _write(broken, "handoff.md", "")
    _age(handoff)
    for path, reason in ((handoff, "fatal: "), (broken, "")):   # a folder cannot be read as a file
        code, out = _status(broken, path)
        _expect((code, out.startswith(f"worker: error {_UNIT} ({reason}"), out.count("\n")),
                (EXIT_FAILED, True, 1))


def _case_status_usage(tmp: str) -> None:
    """Bad arguments give exit 2 and no output.

    Validates:  none — internal
    Fails with: AssertionError
    Invariants: writes nothing
    """
    good = ["--handoff", "h", "--repo", tmp]
    for argv in ([*good, "--branch", "a..b", "--stale-after", "1"],
                 [*good, "--branch", "/a", "--stale-after", "1"],
                 [*good, "--branch", _UNIT, "--stale-after", "0"],
                 [*good, "--branch", _UNIT, "--stale-after", "x"],
                 [*good, "--branch", _UNIT],
                 [*good, "--branch", _UNIT, "--stale", "1"]):
        code, out, err = _invoke(["status", *argv])
        _expect((argv, code, out, bool(err)), (argv, EXIT_USAGE, "", True))
    _expect(_invoke([])[0], EXIT_USAGE)


def _case_self_test_failure(tmp: str) -> None:
    """A case that raises makes self_test() return 1.

    Validates:  none — internal
    Fails with: AssertionError, OSError
    Invariants: writes no file (the nested self_test() makes and removes its own empty
                temporary directory); restores _CASES and stdout
    """
    def broken(folder: str) -> None:
        """A case that raises.

        Validates:  none — internal
        Fails with: ValueError("broken"), always
        Invariants: writes nothing
        """
        raise ValueError("broken")

    global _CASES
    cases, out = _CASES, io.StringIO()
    _CASES = (("broken", broken),)
    try:
        with contextlib.redirect_stdout(out):
            code = self_test()
    finally:
        _CASES = cases
    _expect((code, out.getvalue()), (1, "broken: FAILED broken\ncases: 1, failed: 1\n"))


_CASES: Tuple[Tuple[str, Callable[[str], None]], ...] = (
    ("select-free", _case_select_free),
    ("select-conflict", _case_select_conflict),
    ("select-full", _case_select_full),
    ("select-order-of-reasons", _case_select_order_of_reasons),
    ("select-first-unreadable", _case_select_first_unreadable),
    ("select-later-unreadable", _case_select_later_unreadable),
    ("select-printable", _case_select_printable),
    ("select-empty", _case_select_empty),
    ("select-invalid", _case_select_invalid),
    ("release-none", _case_release_none),
    ("release-main", _case_release_main),
    ("release-clean", _case_release_clean),
    ("release-dirty", _case_release_dirty),
    ("release-restores-from-patch", _case_release_restores_from_patch),
    ("release-zero-context", _case_release_zero_context),
    ("release-locked", _case_release_locked),
    ("release-ignored", _case_release_ignored),
    ("release-missing-folder", _case_release_missing_folder),
    ("release-nested-repo", _case_release_nested_repo),
    ("release-hidden-file", _case_release_hidden_file),
    ("release-sparse", _case_release_sparse),
    ("release-index-only", _case_release_index_only),
    ("release-submodule-folder", _case_release_submodule_folder),
    ("release-hidden-git-folder", _case_release_hidden_git_folder),
    ("release-unusual-names", _case_release_unusual_names),
    ("release-bad-patch", _case_release_bad_patch),
    ("release-changed", _case_release_changed),
    ("release-placeholder", _case_release_placeholder),
    ("release-placeholder-unmerged", _case_release_placeholder_unmerged),
    ("release-git-error", _case_release_git_error),
    ("release-clean-fails", _case_release_clean_fails),
    ("release-usage", _case_release_usage),
    ("status-done", _case_status_done),
    ("status-running-handoff", _case_status_running_handoff),
    ("status-running-branch", _case_status_running_branch),
    ("status-running-worktree", _case_status_running_worktree),
    ("status-stale", _case_status_stale),
    ("status-missing-handoff", _case_status_missing_handoff),
    ("status-future-time", _case_status_future_time),
    ("status-git-error", _case_status_git_error),
    ("status-usage", _case_status_usage),
    ("self-test-failure", _case_self_test_failure),
)


def self_test() -> int:
    """Run every case on repositories in a temporary directory, without the user's and the
    system's git config.

    Validates:  none
    Fails with: never raises; an exception in a case is a failed case, exit 1
    Invariants: writes only inside a TemporaryDirectory; restores the environment
    """
    failed = 0
    with _environment(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1"), \
            tempfile.TemporaryDirectory() as tmp:
        for case_id, case in _CASES:
            try:
                case(tmp)
            except Exception as error:  # a broken case must not stop the others
                failed += 1
                print(f"{case_id}: FAILED {printable(str(error))}")
            else:
                print(f"{case_id}: ok")
    print(f"cases: {len(_CASES)}, failed: {failed}")
    return 1 if failed else 0


def main(argv: Optional[List[str]] = None) -> int:
    """Entry point.

    Validates:  argv through argparse (allow_abbrev=False, required subcommand
                select|release|status|self-test) -> SystemExit(2)
    Fails with: the exit statuses of the module docstring
    Invariants: a UsageError prints one line on stderr
    """
    parser = argparse.ArgumentParser(
        prog="agentic_parallel.py", allow_abbrev=False,
        description="Batch selection, worktree release and worker state for parallel delivery.")
    sub = parser.add_subparsers(dest="action", metavar="{select,release,status,self-test}")
    sub.required = True
    sub.add_parser("select", allow_abbrev=False, help="choose a batch from JSON on stdin")
    release = sub.add_parser("release", allow_abbrev=False, help="remove the worktree of a branch")
    release.add_argument("--repo", required=True, help="the repository root")
    release.add_argument("--branch", required=True, help="the unit's branch")
    release.add_argument("--salvage", required=True, help="the folder for patches")
    status = sub.add_parser("status", allow_abbrev=False, help="the state of a worker")
    status.add_argument("--handoff", required=True, help="the worker's hand-off file")
    status.add_argument("--branch", required=True, help="the unit's branch")
    status.add_argument("--repo", required=True, help="the repository root")
    status.add_argument("--stale-after", required=True, type=int, help="seconds without a change")
    sub.add_parser("self-test", allow_abbrev=False, help="run the built-in tests")
    options = parser.parse_args(argv)
    # A stdout encoding without a character of a path must not lose the result line.
    with contextlib.suppress(AttributeError):    # not a text file: the self-test's buffer
        sys.stdout.reconfigure(errors="backslashreplace")
    try:
        if options.action == "self-test":
            return self_test()
        if options.action == "select":
            return run_select()
        if options.action == "release":
            return run_release(options.repo, options.branch, options.salvage)
        return run_status(options.handoff, options.branch, options.repo, options.stale_after)
    except UsageError as error:
        print(f"usage error: {printable(str(error))}", file=sys.stderr)
        return EXIT_USAGE


if __name__ == "__main__":
    sys.exit(main())
