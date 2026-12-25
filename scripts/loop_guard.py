#!/usr/bin/env python3
"""Read-only PreToolUse guard: rules 1-4 (git-history, home-path, pycache, guarded-files).

CLI:
  loop_guard.py --status              print the active banner, exit 0
  loop_guard.py                       read one PreToolUse JSON payload on stdin:
                                        no rule match   -> exit 0, no stdout (allow)
                                        rule 2 match    -> exit 2, stderr 'loop_guard: blocked: home-path'
                                        rule 3 match    -> exit 2, stderr 'loop_guard: blocked: pycache'
                                        rule 1 match    -> exit 2, stderr 'loop_guard: blocked: git-history'
                                        rule 4 match    -> exit 2, stderr 'loop_guard: blocked: guarded-files'
                                        malformed input -> exit 2, stderr 'loop_guard: malformed input: <reason>'
Rules 2/3 (J-1/J-2): both apply to a git `commit` command only. Rule 2 blocks a home-directory
absolute path or $HOME-prefixed token in the command text from the word `commit` on, or in the staged
content (git diff --cached) when the payload carries a `cwd`. Any other call may name a home directory:
Write and Edit always get absolute paths, so scanning them would block every edit there. Only added
lines of the diff count. Rule 3 blocks a git `commit` whose payload cwd's
index occupies the root scripts/__pycache__ path or a slash-delimited descendant (git ls-files
--cached --full-name -z -- ':(top,literal)scripts/__pycache__').
Rule 1 applies only in a repository that uses the backlog loop (agentic-backlog.yaml or
.agentic-backlog/ at its root): it blocks a force push, a push to the default branch, and an amend,
reset or rebase that drops a commit of refs/remotes/origin/<branch>.
Rule 4 applies to Write and Edit only, the one rule that does: while a stage of the loop is running
(an inflight entry with a live owner and a heartbeat under HEARTBEAT_MAX_S old) it blocks a write of
the repository's backlog file or of its root agentic-backlog.yaml. It also blocks these two files in
a sub-agent worktree of that repository (.claude/worktrees/agent-*/ whose .git is a file).
Never writes state; the only external reads are the loop state and the target file of a Write or Edit
(MAX_READ_CHARS each), in a merge MERGE_HEAD and a .git pointer file, and bounded read-only git and
ps subprocesses (GIT_TIMEOUT_S, PS_TIMEOUT_S).
In a merge closed by an accepted command (MERGE_COMMIT_RE), rule 2 counts only the staged lines
that are added against every parent.
Best-effort: `bash -c`, scripts, aliases and variables are not read;
relative/symlink indirection is out of scope (Q-3); an uninspectable repo never false-blocks.
"""
import calendar
import json
import os
import re
import subprocess
import sys
import time
from typing import List, NamedTuple, Optional, Tuple, Union

GUARD_NAME = "loop_guard"
REQUIRED_TOOLS = ("Bash", "Write", "Edit")          # the wired matcher surface (J-1)

RULES = ("home-path", "pycache", "git-history", "guarded-files")      # rules 2/3/1/4

# Q-3: absolute home paths (/home/<user>, /root) and exact $HOME-prefixed tokens; a leading
# path-element char (letter/digit/._/) makes the position relative -> not flagged; the +/-
# diff-line prefixes and whitespace / quote / '=' boundaries are allowed so a cached-diff
# line carrying a home path is caught (J-1).
HOME_PATH_RE = re.compile(
    r"(?<![A-Za-z0-9._/])"
    r"(?:\$HOME(?:/|$)|/(?:home/[A-Za-z0-9._~+-]+|root(?:/|$)))"
)

# Commit-causing Bash command: `git … commit` with an optional flag run, each flag possibly
# taking a value (`git -q commit`, `git -C <path> commit`, `git -c <k=v> commit`) (J-4, review
# fix). Rules 2 and 3 apply to these commands only; the staged reads also need a payload cwd (J-5).
GIT_COMMIT_RE = re.compile(
    r"(?:^|[\s;&|])(?:git|git\.exe)(?:\s+-[^\s]+(?:\s+[^-\s][^\s]*)?)*\s+commit(?:\s|$)", re.IGNORECASE
)

GIT_TIMEOUT_S = 5                                       # DP5: bounded git read
GIT_DIFF_ARGS = ("diff", "--cached", "--no-color", "--no-ext-diff", "--no-textconv")
GIT_INDEX_ARGS = ("ls-files", "--cached", "--full-name", "-z", "--",
                  ":(top,literal)scripts/__pycache__")
PYCACHE_PATH = b"scripts/__pycache__"

# Rule 2 in a merge: the entries of MERGE_HEAD and their bounds.
OBJECT_ID_RE = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")     # used with fullmatch
MAX_MERGE_PARENTS = 4
MAX_MERGE_CHARS = 1024          # of MERGE_HEAD
MERGE_PATH = r"[A-Za-z0-9._/+@][A-Za-z0-9._/+@-]*"
MERGE_COMMIT_RE = re.compile(                               # J-7, used with fullmatch
    rf"(?:cd (?P<folder>{MERGE_PATH}) && )?git commit"
    rf'(?: --no-edit| -q| -s| -m "[ #%-\[\]-_a-~]+"| -F {MERGE_PATH})*'
    r"(?: && git log(?: --oneline)? -[0-9]+)?")

# Rule 1: the shell reader, one linear pass over the command.
LEXEME_RE = re.compile(
    r"""(?P<blank>(?:[ \t\r]|\\\n)+)|(?P<plain>[^ \t\r\n\\'"#$;&|()<>]+)|(?P<single>'[^']*')"""
    r"""|(?P<double>")|(?P<escape>\\.)"""
    r"""|(?P<redirect><<<|<<-?|&>>?|>>|>&|>\||<&|<>|<|>)|(?P<operator>[;&|()\n])|(?P<other>.)""",
    re.DOTALL)
# Inside double quotes: what can matter. A $( ) opens a new context with its own quotes and heredocs.
QUOTED_RE = re.compile(r"""\\.|\$\(\(|\$\(|["'()#\n]|<<<|<<-?[ \t]*\\?["']?(?P<mark>[A-Za-z_][\w-]*)["']?""",
                       re.DOTALL)
UNESCAPE_RE = re.compile(r"""\\([\\"$`])""")
ASSIGNMENT_RE = re.compile(r"[A-Za-z_]\w*=")
PREFIXES = {"env", "command", "sudo", "nice", "nohup", "time", "timeout", "rtk", "if", "then",
            "elif", "else", "while", "do", "!", "{"}
GIT_VALUE_OPTIONS = {"-c", "--git-dir", "--work-tree", "--namespace"}
PUSH_VALUE_OPTIONS = {"-o", "--push-option", "--receive-pack", "--exec"}
COMMIT_VALUE_OPTIONS = {"--message", "--file", "--reuse-message", "--reedit-message"}
COMMIT_VALUE_LETTERS = "mFCct"
REBASE_VALUE_OPTIONS = {"--onto", "-s", "--strategy", "-X", "--strategy-option", "-x", "--exec"}
REBASE_CONTROL = {"--abort", "--continue", "--skip", "--quit", "--edit-todo",
                  "--show-current-patch"}
HEAD_RE = re.compile(r"(?:HEAD|@)(?P<steps>\^|~\d*)?$")
GUARDED_WORDS = ("push", "reset", "rebase", "--amend")
# Git must never fetch a missing object for a read: a repository config could name a program.
GIT_ENV = {"GIT_NO_LAZY_FETCH": "1", "GIT_ALLOW_PROTOCOL": ""}
LOOP_MARKERS = ("agentic-backlog.yaml", ".agentic-backlog")

# Rule 4: the files it guards and the bounds of its reads.
STATE_FILE = os.path.join(".agentic-backlog", "state.json")
CONFIG_FILE = "agentic-backlog.yaml"
WORKTREES_DIR = os.path.join(".claude", "worktrees")    # the harness makes one folder per worktree
HEARTBEAT_MAX_S = 7200          # J-2
MAX_PATH_CHARS = 4096
MAX_READ_CHARS = 4_000_000      # per file; a longer state is unreadable, a longer backlog is cut
PS_TIMEOUT_S = 2

# J-3: a "## " section whose first fenced block is a yaml block with an id. No line of the match
# may start another section or fence, which also keeps the search linear.
BACKLOG_ITEM_RE = re.compile(
    r"^## [^\n]*\n(?:(?!## |[ \t]*```)[^\n]*\n)*[ \t]*```ya?ml[ \t]*\n"
    r"(?:(?!## |[ \t]*```)[^\n]*\n)*?id:[ \t]*[\"']?([^\s\"'#]+)",
    re.MULTILINE)


def _parse_payload(raw: str) -> Optional[dict]:
    """Return the validated PreToolUse payload dict, or None if malformed (O-01 J-3)."""
    try:
        obj = json.loads(raw)
    except (ValueError, RecursionError):
        return None
    if not (isinstance(obj, dict)
            and isinstance(obj.get("tool_name"), str) and len(obj["tool_name"]) > 0
            and isinstance(obj.get("tool_input"), dict)):
        return None
    return obj


def _is_valid_payload(raw: str) -> bool:
    """Kept for O-01 compatibility; True iff `_parse_payload(raw)` is not None."""
    return _parse_payload(raw) is not None


def _home_path_in(text: str, start: int = 0) -> bool:
    """True iff `text`, from index `start` on, carries a home-directory absolute path token."""
    return HOME_PATH_RE.search(text, start) is not None


def _read_staged(cwd: str, args: Tuple[str, ...], parent: str = "") -> Optional[bytes]:
    """Run one read-only Git argv at the payload `cwd`; return the raw stdout bytes,
    or None when the repo is uninspectable (missing cwd, git unavailable/error, timeout).
    A successful empty read is b""; a nonzero exit or timeout discards any partial stdout
    (no match). Shared by the home-path cached-diff read and the pycache index read (O-03
    J-1/J-2); internal, `args` is one of the two declared tuples. With `parent` (an id or "HEAD"),
    the read is the staged diff against that commit, without renames, with every file as text and
    never relative to a folder.

    Validates:  cwd type/non-emptiness validated by _blocking_rule; args are the two internal
                fixed tuples (GIT_DIFF_ARGS/GIT_INDEX_ARGS); parent -> empty, or "HEAD" or a
                full OBJECT_ID_RE match, both only with args == GIT_DIFF_ARGS; directory
                existence checked before Git
    Fails with: invalid parent, nonexistent cwd, OSError, subprocess.TimeoutExpired or nonzero
                Git exit -> None (delivered best-effort no-match policy, partial stdout
                discarded); success -> raw stdout bytes
    Invariants: at most one read-only Git subprocess per call, timeout GIT_TIMEOUT_S,
                no retries/shell; never forwards dependency output; cached diff disables
                both external diff and textconv; never substitutes the process cwd; the argv
                without a parent does not change
    """
    if not os.path.isdir(cwd):
        return None
    if args not in (GIT_DIFF_ARGS, GIT_INDEX_ARGS):
        return None                                  # internal: only the two fixed tuples
    if parent:
        if args != GIT_DIFF_ARGS or not (parent == "HEAD" or OBJECT_ID_RE.fullmatch(parent)):
            return None
        args = (*args, "--no-renames", "--text", "--no-relative", parent, "--")
    try:
        done = subprocess.run(
            ["git", "-C", cwd, *args],
            capture_output=True, timeout=GIT_TIMEOUT_S, env={**os.environ, **GIT_ENV},
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if done.returncode != 0:
        return None
    return done.stdout


def _added_lines(diff: bytes) -> List[Tuple[str, str]]:
    """(file header line, line) for each line of a diff; "=" replaces a line that is not added.

    Validates:  none - internal, input is git output; undecodable bytes are replaced
    Fails with: never fails
    Invariants: pure; outside a merge, the second items, joined with newlines, are the text that
                rule 2 scans
    """
    found: List[Tuple[str, str]] = []
    name = ""
    header = False
    for line in diff.decode("utf-8", errors="replace").split("\n"):
        if line.startswith("diff --git "):
            header, name = True, ""
        elif line.startswith("@@"):
            header = False
        elif header and line.startswith("+++ "):
            name = line
        found.append((name, line if line.startswith("+") or not line else "="))
    return found


def _working_tree(folder: str) -> str:
    """The nearest folder at or above `folder` that has a .git, or "".

    Validates:  none - internal, folder checked by _merge_parents
    Fails with: "" when there is none; OSError or ValueError (caller)
    Invariants: read-only; no git call; starts from the real path
    """
    root = os.path.realpath(folder)
    while not os.path.lexists(os.path.join(root, ".git")):
        above = os.path.dirname(root)
        if above == root:
            return ""
        root = above
    return root


def _merge_parents(cwd: str, command: str) -> List[str]:
    """The ids in MERGE_HEAD, or [] when the command has no accepted form, there is no merge or
    its parents cannot be trusted.

    Validates:  command -> a MERGE_COMMIT_RE full match, before any file access; its cd folder ->
                an existing folder with the same _working_tree as cwd; MERGE_HEAD and a .git
                pointer -> regular files, bounded by MAX_MERGE_CHARS and MAX_PATH_CHARS; entries
                -> 1..MAX_MERGE_PARENTS, each a full OBJECT_ID_RE match
    Fails with: never fails; [] on any violation, OSError or ValueError
    Invariants: read-only; no git call
    """
    accepted = MERGE_COMMIT_RE.fullmatch(command)
    if not accepted:
        return []
    try:
        root = _working_tree(cwd)
        if not root:
            return []
        folder = accepted.group("folder")
        if folder:
            folder = os.path.normpath(os.path.join(cwd, folder))
            if not os.path.isdir(folder) or _working_tree(folder) != root:
                return []
        git_dir = os.path.join(root, ".git")
        if not os.path.isdir(git_dir):
            pointer = _read_text(git_dir, MAX_PATH_CHARS + 1)
            if (pointer is None or len(pointer) > MAX_PATH_CHARS
                    or not pointer.startswith("gitdir: ")):
                return []
            git_dir = os.path.join(root, pointer[len("gitdir: "):].rstrip("\r\n"))
        text = _read_text(os.path.join(git_dir, "MERGE_HEAD"), MAX_MERGE_CHARS + 1)
    except (OSError, ValueError):
        return []
    if text is None or len(text) > MAX_MERGE_CHARS:
        return []
    entries = text.splitlines()
    if not (0 < len(entries) <= MAX_MERGE_PARENTS
            and all(OBJECT_ID_RE.fullmatch(entry) for entry in entries)):
        return []
    return entries


def _staged_has_home_path(cwd: str, command: str) -> bool:
    """True iff the repo at `cwd` has staged content whose cached-diff text carries a home
    path; in a merge closed by an accepted command, only lines added against every parent count,
    and the candidate lines come from the read against HEAD. Not a git repo / git unavailable /
    git error / timeout on the first read -> False (best-effort, never false-blocks on an
    uninspectable repo, map §2.4; J-3). Keeps the O-02 cached-diff detection (UTF-8 replacement
    decoding + HOME_PATH_RE) through the shared bounded read; GIT_DIFF_ARGS retains
    --no-textconv (D-8).

    Validates:  none - internal, inputs validated by _blocking_rule
    Fails with: no parents, or the read against HEAD fails -> the first read and its verdict
                (False when it is unavailable); a parent read that fails -> True
    Invariants: without parents, the read and the verdict are those of the first read; with
                parents, True may also come from a line that the first read cannot see, and each
                line is matched on its own, so the order of the files does not move a verdict;
                parents are read only after a match; at most MAX_MERGE_PARENTS + 1 git reads, or
                2 when the read against HEAD fails
    """
    parents = _merge_parents(cwd, command)
    out = _read_staged(cwd, GIT_DIFF_ARGS, "HEAD") if parents else None
    if out is None:
        parents = []
        out = _read_staged(cwd, GIT_DIFF_ARGS)
        if out is None:
            return False
    lines = _added_lines(out)
    if not parents:
        return _home_path_in("\n".join(line for _, line in lines))
    if not any(_home_path_in(line) for _, line in lines):
        return False
    for parent in parents:                   # every entry is read, so a bad one is always seen
        against = _read_staged(cwd, GIT_DIFF_ARGS, parent)
        if against is None:
            return True
        added = set(_added_lines(against))
        lines = [(name, "=" if line.startswith("+") and (name, line) not in added else line)
                 for name, line in lines]
    return any(_home_path_in(line) for _, line in lines)


def _staged_has_pycache(cwd: str) -> bool:
    """True iff the index at `cwd` occupies the root scripts/__pycache__ path or a
    slash-delimited descendant (rule 3, J-1): an index path name exactly equal to
    b'scripts/__pycache__' or starting with b'scripts/__pycache__/' blocks; near-matches
    (scripts/__pycache__.py, scripts/__pycache__suffix/, other/scripts/__pycache__/, a
    staged deletion absent from the index) do not. Never consults the worktree filesystem
    as a substitute for index presence; a failed read -> False (best-effort, map §2.4).

    Validates:  none - internal, inputs validated by _blocking_rule
    Fails with: unavailable read -> False; successful read -> declared boolean match
    Invariants: uses shared _read_staged only; root-relative NUL-separated index paths and
                exact slash boundary; no git quote decoding; independent of the home-path read
    """
    out = _read_staged(cwd, GIT_INDEX_ARGS)
    if out is None:
        return False
    for name in out.split(b"\x00"):
        if name == PYCACHE_PATH or name.startswith(PYCACHE_PATH + b"/"):
            return True
    return False


def _after_heredocs(command: str, position: int, delimiters: List[str]) -> int:
    """The position after the heredoc bodies that start at `position`; empties `delimiters`."""
    while delimiters and position < len(command):
        newline = command.find("\n", position)
        line = command[position:] if newline < 0 else command[position:newline]
        position = len(command) if newline < 0 else newline + 1
        if line.strip() == delimiters[0]:
            delimiters.pop(0)
    delimiters.clear()
    return position


def _quoted_end(command: str, position: int) -> int:
    """The position after the quote that closes the string opened before `position`, or -1.

    Validates:  any string
    Fails with: never fails
    Invariants: pure and linear; quotes and heredocs inside $( ) do not close the string
    """
    stack = ['"']
    delimiters: List[str] = []
    arithmetic = True                                    # a "))" may still be ahead
    while True:
        match = QUOTED_RE.search(command, position)
        if match is None:
            return -1
        text, position = match.group(), match.end()
        if text == "$((":
            closing = command.find("))", position) if arithmetic else -1
            arithmetic = closing >= 0
            if arithmetic:
                position = closing + 2
                continue
            stack += ["(", "("]
        elif text == '"':
            if stack[-1] == '"':
                stack.pop()
                if not stack:
                    return position
            else:
                stack.append('"')
        elif text == "$(":
            stack.append("(")
        elif stack[-1] == '"':
            continue                                     # plain text of the string
        elif text == "(":
            stack.append("(")
        elif text == ")":
            stack.pop()
        elif text == "#" and command[match.start() - 1] in " \t\n(;&|":
            newline = command.find("\n", position)
            position = len(command) if newline < 0 else newline
        elif text == "'":
            position = command.find("'", position) + 1
            if not position:
                return -1
        elif match.group("mark"):
            delimiters.append(match.group("mark"))
        elif text == "\n" and delimiters:
            position = _after_heredocs(command, position, delimiters)


def _segments(command: str) -> List[Union[str, List[str]]]:
    """The simple commands of a shell text, each as its words, in order, with "(" and ")"
    where a subshell opens and closes.

    Validates:  any string
    Fails with: never fails; reading stops at a quote that is never closed
    Invariants: pure and linear; comments, redirections and heredoc bodies are dropped
    """
    found: List[Union[str, List[str]]] = []
    words: List[str] = []
    parts: List[str] = []                                # the word being read
    target = heredoc = False                  # the next word: a redirection target, a delimiter
    delimiters: List[str] = []
    position = 0
    arithmetic = True                                    # a "))" may still be ahead

    def end_word() -> None:
        nonlocal target, heredoc
        if not parts:
            return
        if heredoc:
            delimiters.append("".join(parts))
        elif not target:
            words.append("".join(parts))
        parts.clear()
        target = heredoc = False

    while position < len(command):
        if arithmetic and command.startswith("$((", position):
            closing = command.find("))", position + 3)
            arithmetic = closing >= 0
            if arithmetic:
                parts.append(command[position:closing + 2])
                position = closing + 2
                continue
        match = LEXEME_RE.match(command, position)
        assert match is not None                             # "other" takes any character
        kind, text = match.lastgroup, match.group()
        position = match.end()
        if kind == "blank":
            end_word()
        elif kind == "other" and text == "#" and not parts:
            newline = command.find("\n", position)
            position = len(command) if newline < 0 else newline
        elif kind == "other" and text == "'":
            break
        elif kind == "double":
            closing = _quoted_end(command, position)
            if closing < 0:
                break
            parts.append(UNESCAPE_RE.sub(r"\1", command[position:closing - 1]))
            position = closing
        elif kind == "redirect":
            if parts and "".join(parts).isdigit():
                parts.clear()
            end_word()
            heredoc = text in ("<<", "<<-")
            target = not heredoc
        elif kind == "operator":
            end_word()
            if words:
                found.append(words)
                words = []
            target = heredoc = False
            if text in "()":
                found.append(text)
            if text == "\n" and delimiters:
                position = _after_heredocs(command, position, delimiters)
        else:
            if kind == "single":
                text = text[1:-1]
            elif kind == "escape":
                text = text[1:]
            parts.append(text)
    end_word()
    if words:
        found.append(words)
    return found


def _git(cwd: str, *args: str) -> Optional[Tuple[int, str]]:
    """(exit status, stripped stdout) of one read-only git command in `cwd`, or None.

    Validates:  the folder exists
    Fails with: None on a missing folder, OSError or timeout
    Invariants: callers pass read-only commands only; no shell; GIT_TIMEOUT_S
    """
    if not os.path.isdir(cwd):
        return None
    try:
        done = subprocess.run(["git", "-C", cwd, *args], capture_output=True,
                              timeout=GIT_TIMEOUT_S, env={**os.environ, **GIT_ENV})
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None
    return done.returncode, done.stdout.decode("utf-8", errors="replace").strip()


def _read(cwd: str, *args: str) -> Optional[str]:
    """The output of a git command that exited 0 and printed something, else None."""
    done = _git(cwd, *args)
    return done[1] if done and done[0] == 0 and done[1] else None


def _commit_of(cwd: str, rev: str) -> Optional[str]:
    return _read(cwd, "rev-parse", "--verify", "--quiet", "--end-of-options", rev + "^{commit}")


def _folder(cwd: str, path: str) -> str:
    """`path` seen from `cwd`. A variable or a command substitution cannot be followed, so
    `cwd` stays; a folder that does not exist is unknown (""), and nothing is read there."""
    if "$" in path or "`" in path:
        return cwd
    try:
        path = os.path.expanduser(path)
        if not cwd and not os.path.isabs(path):
            return ""
        joined = os.path.join(cwd, path)
        return joined if os.path.isdir(joined) else ""
    except ValueError:
        return cwd


def _git_words(words: List[str], cwd: str) -> Optional[Tuple[str, List[str], str]]:
    """(subcommand, arguments, folder) when `words` run git, else None."""
    index = 0
    while index < len(words) and (
            ASSIGNMENT_RE.match(words[index]) or words[index] in PREFIXES
            or (index and words[index][:1] in "-0123456789")
            or (index and words[index - 1] == "rtk" and words[index] in ("bypass", "proxy"))):
        index += 1
    if index >= len(words) or os.path.basename(words[index]) != "git":
        return None
    index += 1
    while index < len(words) and words[index].startswith("-"):
        if words[index] == "-C" and index + 1 < len(words):
            cwd = _folder(cwd, words[index + 1])
            index += 2
        else:
            index += 2 if words[index] in GIT_VALUE_OPTIONS else 1
    return (words[index], words[index + 1:], cwd) if index < len(words) else None


class _State(NamedTuple):
    """What the earlier commands of the same call changed."""
    cwd: str
    branch: str = "HEAD"        # "HEAD": as the repository says now; "": unknown
    commits: int = 0            # commits added, which no remote has


def _head(state: _State) -> Optional[str]:
    """The branch a command runs on at this point of the call, or None."""
    if state.branch != "HEAD":
        return state.branch or None
    return _read(state.cwd, "symbolic-ref", "--quiet", "--short", "HEAD")


def _switched(subcommand: str, args: List[str], state: _State) -> _State:
    """The state after `git checkout` or `git switch`."""
    for arg in args:
        if arg.startswith(("--create=", "--orphan=")):
            return state._replace(branch=arg.partition("=")[2], commits=0)
    for index, arg in enumerate(args[:-1]):
        if arg in ("-b", "-B", "-c", "-C", "--create", "--orphan"):
            return state._replace(branch=args[index + 1], commits=0)
    if "--" in args:
        return state                                     # paths are restored
    if "--detach" in args or "-" in args:
        return state._replace(branch="")
    names = [arg for arg in args if not arg.startswith("-")]
    if len(names) == 1:
        for ref in ("refs/heads/", "refs/remotes/origin/"):
            if _commit_of(state.cwd, ref + names[0]):
                return state._replace(branch=names[0], commits=0)
        if subcommand == "switch" or _commit_of(state.cwd, names[0]):
            return state._replace(branch="")
    return state


def _push_blocked(args: List[str], state: _State) -> bool:
    """True for a force push or a push that updates the default branch."""
    positional: List[str] = []
    skip = everything = tags_only = force = False
    for arg in args:
        if skip:
            skip = False
        elif arg in PUSH_VALUE_OPTIONS:
            skip = True
        elif arg.startswith("--"):
            if arg == "--dry-run":
                return False
            force = force or arg == "--mirror" or arg == "--force" or arg.startswith(
                "--force-with-lease")
            everything = everything or arg in ("--all", "--branches")
            tags_only = tags_only or arg == "--tags"
        elif arg.startswith("-") and not arg.startswith("-o"):
            if "n" in arg:
                return False
            force = force or "f" in arg
        elif not arg.startswith("-"):
            positional.append(arg)
    refspecs = positional[1:]
    if force or everything or any(spec.startswith("+") for spec in refspecs):
        return True
    head = _head(state)
    origin = _read(state.cwd, "symbolic-ref", "--quiet", "refs/remotes/origin/HEAD")
    defaults = {origin[len("refs/remotes/origin/"):]} if origin else {"main", "master"}
    if not refspecs:
        return not tags_only and head in defaults
    targets = (spec.rpartition(":")[2] for spec in refspecs)
    return any((head if target in ("HEAD", "@") else re.sub("^(?:refs/)?heads/", "", target))
               in defaults for target in targets)


def _new_base(subcommand: str, args: List[str]) -> Optional[Tuple[str, str, bool]]:
    """(revision the branch will stand on, branch, plain rebase) for an amend, reset or
    rebase, else None. An empty revision means that nothing is kept."""
    options = args[:args.index("--")] if "--" in args else args
    positional: List[str] = []
    flags: List[str] = []
    onto = ""
    skip = ""
    for arg in options:
        if skip:
            onto = arg if skip == "--onto" else onto
            skip = ""
        elif arg.startswith("-"):
            flags.append(arg)
            if subcommand == "rebase":
                onto = arg[len("--onto="):] if arg.startswith("--onto=") else onto
                skip = arg if arg in REBASE_VALUE_OPTIONS else ""
            elif subcommand == "commit":
                letters = [n for n, char in enumerate(arg[1:], 1) if char in COMMIT_VALUE_LETTERS]
                glued = arg.startswith("--") or not letters or letters[0] != len(arg) - 1
                skip = arg if arg in COMMIT_VALUE_OPTIONS or not glued else ""
        else:
            positional.append(arg)
    if subcommand == "commit":
        amend = "--amend" in flags and "--dry-run" not in flags
        return ("HEAD^", "HEAD", False) if amend else None
    if subcommand == "reset":
        if "--" in args or len(positional) > 1:
            return None                                  # paths are reset, not the branch
        return (positional[0] if positional else "HEAD"), "HEAD", False
    if REBASE_CONTROL.intersection(flags):
        return None
    if "--root" in flags:
        return "", (positional[0] if positional else "HEAD"), False
    upstream = positional[0] if positional else "@{upstream}"
    branch = positional[1] if len(positional) > 1 else "HEAD"
    quiet = {"-q", "--quiet", "-v", "--verbose"}
    return onto or upstream, branch, not onto and quiet.issuperset(flags)


def _rewrite_blocked(subcommand: str, args: List[str], state: _State) -> bool:
    """True when the newest commit shared with the published branch would be dropped."""
    change = _new_base(subcommand, args)
    if change is None:
        return False
    base, branch, plain = change
    name = _head(state) if branch == "HEAD" else branch
    if not name:
        return False                                     # detached: no published branch
    relative = HEAD_RE.match(base)
    if relative:
        steps = relative.group("steps") or ""
        back = 0 if not steps else int(steps[1:] or 1) if steps[0] == "~" else 1
        if state.commits and (subcommand == "commit" or back <= state.commits):
            return False                                 # only commits of this call change
        base = f"{name}~{back - state.commits}"
    published = _commit_of(state.cwd, "refs/remotes/origin/" + name)
    tip = _commit_of(state.cwd, name)
    shared = _read(state.cwd, "merge-base", tip, published) if tip and published else None
    if not shared:
        return False
    if not base:
        return True
    target = _commit_of(state.cwd, base)
    if not target:
        return False
    if plain and subcommand == "rebase":
        ahead = _git(state.cwd, "merge-base", "--is-ancestor", target, tip)
        merges = _git(state.cwd, "rev-list", "--merges", "--max-count=1", f"{target}..{tip}")
        if ahead and ahead[0] == 0 and merges == (0, ""):
            return False                                 # already up to date: a no-op
    done = _git(state.cwd, "merge-base", "--is-ancestor", shared, target)
    return bool(done) and done[0] == 1


def _history_blocked(command: str, cwd: str) -> bool:
    """True iff a git command of `command` breaks rule 1 in a repository that uses the loop.

    Validates:  string command and non-empty cwd (caller)
    Fails with: never fails; anything that cannot be inspected is allowed
    Invariants: a text without git and a guarded word is not read, and git does not run;
                follows cd, subshells, `git -C`, checkout, switch and commit
    """
    if "git" not in command or not any(word in command for word in GUARDED_WORDS):
        return False
    state = _State(cwd)
    outer: List[_State] = []
    for words in _segments(command):
        if words == "(":
            outer.append(state)
        elif words == ")":
            state = outer.pop() if outer else state
        elif words[0] == "cd":
            paths = [word for word in words[1:] if word not in ("--", "-L", "-P")]
            if paths:
                folder = _folder(state.cwd, paths[0])
                state = state if folder == state.cwd else _State(folder)
        else:
            found = _git_words(words, state.cwd)
            if found is None:
                continue
            subcommand, args, folder = found
            here = state if folder == state.cwd else _State(folder)
            guarded = subcommand in ("push", "reset", "rebase") or (
                subcommand == "commit" and "--amend" in args)
            if guarded:
                root = _read(folder, "rev-parse", "--show-toplevel")
                if root and any(os.path.exists(os.path.join(root, mark))
                                for mark in LOOP_MARKERS):
                    if subcommand == "push":
                        if _push_blocked(args, here):
                            return True
                    elif _rewrite_blocked(subcommand, args, here):
                        return True
            elif folder == state.cwd and subcommand in ("checkout", "switch"):
                state = _switched(subcommand, args, state)
            elif folder == state.cwd and subcommand == "commit":
                state = state._replace(commits=state.commits + 1)
    return False


def _stage_running(state: dict) -> bool:
    """True iff an inflight entry has a live owner process and a recent heartbeat.

    Validates:  inflight -> list; entry -> dict; owner -> dict; owner.pid -> decimal digits (int
                or string); owner.pid_start -> non-empty string; heartbeat_at -> UTC
                YYYY-MM-DDTHH:MM:SS..., less than HEARTBEAT_MAX_S away from now
    Fails with: never fails; an invalid entry, a missing ps, a ps error or timeout -> not running
    Invariants: read-only; ps runs without a shell, bounded by PS_TIMEOUT_S, and only for an
                entry whose other fields are valid
    """
    inflight = state.get("inflight")
    if not isinstance(inflight, list):
        return False
    for entry in inflight:
        owner = entry.get("owner") if isinstance(entry, dict) else None
        if not isinstance(owner, dict):
            continue
        pid, start, beat = owner.get("pid"), owner.get("pid_start"), entry.get("heartbeat_at")
        if not (isinstance(pid, (int, str)) and isinstance(start, str) and start
                and isinstance(beat, str)):
            continue
        try:
            pid_text = str(pid)
            if not re.fullmatch(r"[0-9]+", pid_text):
                continue
            beat_at = calendar.timegm(time.strptime(beat[:19], "%Y-%m-%dT%H:%M:%S"))
            if abs(time.time() - beat_at) >= HEARTBEAT_MAX_S:
                continue
            # The unchanged environment: the time zone affects lstart, and the loop wrote it.
            done = subprocess.run(["ps", "-o", "lstart=", "-p", pid_text],
                                  capture_output=True, timeout=PS_TIMEOUT_S)
        except (OSError, ValueError, OverflowError, subprocess.TimeoutExpired):
            continue
        if (done.returncode == 0
                and done.stdout.decode("utf-8", errors="replace").split() == start.split()):
            return True
    return False


def _read_text(path: str, limit: int) -> Optional[str]:
    """At most `limit` characters of the regular file `path`, or None if it is not one.

    Validates:  none - internal, inputs built by _guarded_file and _merge_parents
    Fails with: OSError or ValueError from the read (caller)
    Invariants: read-only; a FIFO or a device is never opened
    """
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8-sig", errors="replace") as handle:
        return handle.read(limit)


def _guarded_file(path: str, cwd: str) -> bool:
    """True iff `path` is the backlog file or the project config of a repository in which a
    stage of the loop is running.

    Validates:  path -> at most MAX_PATH_CHARS; a relative path needs a non-empty cwd
    Fails with: never fails; OSError, ValueError or RecursionError while reading -> False
    Invariants: read-only; no git; at most two files read, MAX_READ_CHARS each; ps runs only when
                the path is already known to be guarded; a path below
                <main>/.claude/worktrees/agent-*/, where <name>/.git is a file, is judged as the
                same relative path below <main>, with the text of the worktree's own file; other
                nested working trees are not guarded
    """
    if len(path) > MAX_PATH_CHARS or "\x00" in path or not (cwd or os.path.isabs(path)):
        return False
    try:
        path = os.path.normpath(os.path.join(cwd, path))
        root = os.path.dirname(path)
        base = ""                            # the loop worktree that holds the path
        while not os.path.isfile(os.path.join(root, STATE_FILE)):
            parent = os.path.dirname(root)
            if os.path.lexists(os.path.join(root, ".git")):
                main = os.path.dirname(os.path.dirname(parent))
                if (not os.path.isfile(os.path.join(root, ".git"))
                        or parent != os.path.join(main, WORKTREES_DIR)
                        or not os.path.basename(root).startswith("agent-")
                        or not os.path.isfile(os.path.join(main, STATE_FILE))):
                    return False             # no loop state for this working tree
                base, parent = root, main
            elif parent == root:
                return False
            root = parent
        text = _read_text(os.path.join(root, STATE_FILE), MAX_READ_CHARS + 1)
        if text is None or len(text) > MAX_READ_CHARS:
            return False
        state = json.loads(text)
        if not isinstance(state, dict) or not state.get("inflight"):
            return False
        relative = os.path.relpath(path, base or root)
        if relative.split(os.sep)[0] == os.path.dirname(STATE_FILE):
            return False                                 # the loop's own files
        if relative != CONFIG_FILE:
            items, body = state.get("items"), _read_text(path, MAX_READ_CHARS)
            if not (isinstance(items, dict) and body is not None
                    and any(found.group(1) in items for found in BACKLOG_ITEM_RE.finditer(body))):
                return False
        return _stage_running(state)
    except (OSError, ValueError, RecursionError):
        return False


def _blocking_rule(payload: dict) -> Optional[str]:
    """Return the rule name to block this payload for, else None (allow). Write and Edit can only
    be blocked by guarded-files (rule 4). For a Bash command order matters: home-path and pycache
    for a commit, then git-history (rule 1). A home path after its `commit` word blocks without
    touching git; the staged scans run only when the payload carries a non-empty `cwd` (J-5),
    home-path first and then pycache. The two staged reads are independent (O-03 J-2): a home-path
    match wins and the pycache read is skipped; a home-path read failure (no match) never
    suppresses the pycache read.

    Validates:  Write/Edit -> file_path is a string, cwd is a string or ignored; Bash -> envelope
                validated by main, optional command/cwd fields inspected with type guards
    Fails with: never fails; a rule name or None
    Invariants: rules 1-3 never apply to Write or Edit; rule 4 never applies to Bash; at most two
                staged reads per recognized commit, ordered home-path first and skipped after a
                home-path hit; in a merge with an accepted command the read against HEAD replaces
                the first home-path read, a match adds one read per MERGE_HEAD entry, and a failed
                read against HEAD adds the first read
    """
    ti = payload.get("tool_input")
    tool = payload.get("tool_name")
    if tool not in REQUIRED_TOOLS or not isinstance(ti, dict):
        return None
    cwd = payload.get("cwd")
    cwd = cwd if isinstance(cwd, str) else ""
    if tool != "Bash":
        path = ti.get("file_path")
        return "guarded-files" if isinstance(path, str) and _guarded_file(path, cwd) else None
    command = ti.get("command")
    if not isinstance(command, str):
        return None
    commit = GIT_COMMIT_RE.search(command)
    if commit:
        # The text before it (`cd <repo> &&`, `git -C <repo>`) never enters the commit.
        if _home_path_in(command, commit.end()):
            return "home-path"
        if cwd and _staged_has_home_path(cwd, command):
            return "home-path"
        if cwd and _staged_has_pycache(cwd):
            return "pycache"
    if cwd and _history_blocked(command, cwd):
        return "git-history"
    return None


def main() -> int:
    """Keep the hook/CLI boundary; report the rule name, never offending data.

    Validates:  stdin -> delivered JSON-object/tool_name/tool_input rules; command -> str
                before matching; cwd -> non-empty str before staged reads; --status -> sole
                recognized argument; other tool fields retain O-02 validation/ignore behavior
    Fails with: malformed envelope -> exit 2 and delivered malformed-input reason; invalid
                argv -> exit 2 usage; rule hit -> exit 2 and exactly one reason line that names
                the rule; no hit -> exit 0 with empty stdout/stderr
    Invariants: no mutation of payload/index/tree; no guarded command execution; home-path
                precedence; status prints the exact declared banner; no sensitive path output
    """
    if len(sys.argv) == 2 and sys.argv[1] == "--status":
        print(f"{GUARD_NAME} active; allow-by-default; rules: {', '.join(RULES)}")
        return 0
    if len(sys.argv) != 1:
        print(f"{GUARD_NAME}: usage: loop_guard.py [--status]", file=sys.stderr)
        return 2
    payload = sys.stdin.read()
    obj = _parse_payload(payload)
    if obj is None:
        print(f"{GUARD_NAME}: malformed input: not a valid PreToolUse JSON object", file=sys.stderr)
        return 2                                        # deny on malformed, safe default (DP6)
    rule = _blocking_rule(obj)
    if rule:
        print(f"{GUARD_NAME}: blocked: {rule}", file=sys.stderr)
        return 2
    return 0                                             # allow, silent


if __name__ == "__main__":
    sys.exit(main())
