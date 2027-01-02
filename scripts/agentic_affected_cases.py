#!/usr/bin/env python3
"""agentic_affected_cases.py — select the eval cases that a unit can affect (gate step 2.4
of agentic-backlog).

Usage (the case command always arrives on stdin through a quoted heredoc):
  python3 -I -B agentic_affected_cases.py select --base <ref> --cases-dir <dir> [--tag <tag>]
      [--no-case-path <entry>]... [--full-path <entry>]... [--since <commit>] [--also <case>]... [--all] --script <path> <<'EOF'
  <command exactly as in agentic-backlog.yaml>
  EOF

It runs from the repository root and reads committed content only (HEAD, the merge base and,
with --since, that commit).
Exactly one trailing newline is stripped from the command. Exit codes: 0 a decision was made,
a full run included; 2 usage error (argparse, stderr); 3 config error (stdout 'config: invalid
commands.affected_cases (<reason>)'); 4 git or file error (stderr 'io error: <message>').
Writes nothing but the --script file. Every doubt ends in a full run. Standard library only;
Python >= 3.8. Specs: specs/affected-cases/spec.md; --since: specs/suite-delta/spec.md.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile
from typing import BinaryIO, Dict, FrozenSet, List, NamedTuple, Optional, Set, Tuple

BUILTIN_FULL_PATHS: Tuple[str, ...] = ("agentic-backlog.yaml", ".claude-plugin/plugin.json")
PROTECTED_PREFIXES: Tuple[str, ...] = ("skills/", "agents/", "references/")
CASE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")      # fullmatch; safe unquoted in the shell
TAG_ITEM = re.compile(r"[A-Za-z0-9_.:/-]+")                # fullmatch (A-4)
COMMIT_ID = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")       # fullmatch; a full object id
CASE_FILES: Tuple[str, ...] = ("prompt.md", "case.yaml")
COVERS = "covers.txt"
LINK_MODES = ("120000", "160000")                           # symbolic link, submodule: never followed
RESULTS = "results"                                         # runner output, never a layout error
GIT_TIMEOUT_S = 30
PREFIX = "affected cases: "
CONFIG_PREFIX = "config: invalid commands.affected_cases ("
EXIT_OK, EXIT_USAGE, EXIT_CONFIG, EXIT_IO = 0, 2, 3, 4

_KEY_LINE = re.compile(r"""(["']?)(name|tags)\1[ \t]*:(?:[ \t]+(.*))?""")  # a top-level key
_COMMENT = re.compile(r"(?:^|[ \t])#.*")
_QUOTED = re.compile(r""""([^"]*)"|'([^']*)'""")


class ConfigError(Exception):
    """An invalid configuration; str(exc) is the <reason> inside
    'config: invalid commands.affected_cases (<reason>)'."""


class GitError(Exception):
    """A failed git call or a wrong folder; str(exc) is the <message> after 'io error: '."""


class Config(NamedTuple):
    """The validated configuration."""
    command: str
    cases_dir: str                    # always ends in "/"
    tag: Optional[str]
    no_case_paths: Tuple[str, ...]
    full_paths: Tuple[str, ...]       # BUILTIN_FULL_PATHS first


class Case(NamedTuple):
    """One case folder at one revision."""
    name: str
    suite: Optional[bool]             # None: the tags cannot be read


class Snapshot(NamedTuple):
    """The cases of one revision."""
    cases: Dict[str, Case]
    folders: FrozenSet[str]           # every direct child folder of the cases folder
    bad_layout: Tuple[str, ...]       # sorted paths for the reason 'unsupported case layout'


class LastPass(NamedTuple):
    """The last passing run, as the selection needs it."""
    commit: str
    snapshot: Snapshot
    covers: Dict[str, Tuple[str, ...]]     # valid declarations at `commit`


class Decision(NamedTuple):
    """A full run (with its reason) or a subset."""
    reason: Optional[str]             # None: a subset
    run: Tuple[str, ...]
    skip: Tuple[str, ...]


def shown(text: str) -> str:
    """Replace every character outside printable ASCII with "?", so that a path or a
    message never adds a line to the output.

    Validates:  none — any text
    Fails with: never fails
    Invariants: pure; the result has only U+0020..U+007E
    """
    return "".join(char if " " <= char <= "~" else "?" for char in text)


def valid_entry(entry: str) -> bool:
    """The entry syntax of spec 3.2: relative, "/" separators, no empty, "." or ".." segment
    (the final empty segment of a folder entry excepted).

    Validates:  entry -> any text
    Fails with: never fails
    Invariants: pure
    """
    if not entry or "\\" in entry:
        return False
    segments = (entry[:-1] if entry.endswith("/") else entry).split("/")
    return all(segment not in ("", ".", "..") for segment in segments)


def matches(entry: str, path: str) -> bool:
    """True when `entry` equals `path`, or is a folder entry that contains it.

    Validates:  none — internal, entry already checked with valid_entry()
    Fails with: never fails
    Invariants: pure
    """
    return entry == path or (entry.endswith("/") and path.startswith(entry))


def overlaps(entry: str, folder: str) -> bool:
    """True when `entry` equals `folder`, lies under it, or is a folder entry that contains
    it. The final "/" does not count in the comparison.

    Validates:  none — internal, entry already checked with valid_entry()
    Fails with: never fails
    Invariants: pure
    """
    name, other = entry.rstrip("/"), folder.rstrip("/")
    return (name == other or name.startswith(other + "/")
            or (entry.endswith("/") and other.startswith(name + "/")))


def read_command(stream: BinaryIO) -> str:
    """Read the case command: UTF-8 with surrogateescape, exactly one trailing "\\n" removed.

    Validates:  none — build_config() validates the result
    Fails with: OSError on a read failure (main() maps it to exit 4)
    Invariants: consumes the stream
    """
    text = stream.read().decode("utf-8", errors="surrogateescape")
    return text[:-1] if text.endswith("\n") else text


def build_config(command: str, cases_dir: str, tag: Optional[str],
                 no_case_paths: List[str], full_paths: List[str]) -> Config:
    """Apply the rules of spec 3.6 in table order; the first failure wins. Within a rule:
    cases_dir, then no_case_paths, then full_paths, in argument order.

    Validates:  command -> not blank, one line, holds {case}; cases_dir and every entry ->
                valid_entry(); cases_dir and no_case_paths -> no protected path;
                tag -> not blank when given
    Fails with: ConfigError(<reason>), entries passed through shown()
    Invariants: pure
    """
    if not command.strip():
        raise ConfigError("empty command")
    if "\n" in command:
        raise ConfigError("command has more than one line")
    if "{case}" not in command:
        raise ConfigError("command has no {case}")
    folder = cases_dir if cases_dir.endswith("/") else cases_dir + "/"
    if not valid_entry(folder):
        raise ConfigError(f"bad path {shown(cases_dir)}")
    for entry in (*no_case_paths, *full_paths):
        if not valid_entry(entry):
            raise ConfigError(f"bad path {shown(entry)}")
    if any(overlaps(folder, prefix) for prefix in PROTECTED_PREFIXES):
        raise ConfigError(f"protected path {shown(cases_dir)}")
    for entry in no_case_paths:
        if any(overlaps(entry, other) for other in (*PROTECTED_PREFIXES, folder)):
            raise ConfigError(f"protected path {shown(entry)}")
    if tag is not None and not tag.strip():
        raise ConfigError("empty tag")
    return Config(command, folder, tag, tuple(no_case_paths), (*BUILTIN_FULL_PATHS, *full_paths))


def git(*args: str) -> bytes:
    """Run one read-only git command in the current folder and return its stdout.

    Validates:  none — internal arguments, encoded as UTF-8 with surrogateescape
    Fails with: GitError: git cannot be run, timeout after GIT_TIMEOUT_S, or a non-zero exit,
                with shown() of the first stderr line ("" when git printed none)
    Invariants: no shell, no retry, stdin closed
    """
    command = [b"git", *(arg.encode("utf-8", errors="surrogateescape") for arg in args)]
    try:
        done = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True,
                              timeout=GIT_TIMEOUT_S)
    except subprocess.TimeoutExpired as error:
        raise GitError(f"git {args[0]} timed out after {GIT_TIMEOUT_S} s") from error
    except OSError as error:
        raise GitError(shown(f"cannot run git: {error.strerror}")) from error
    if done.returncode != 0:
        first = done.stderr.decode("utf-8", errors="replace").strip().partition("\n")[0]
        raise GitError(shown(first))
    return done.stdout


def split_z(data: bytes) -> List[str]:
    """Split NUL-terminated git output into paths (UTF-8 with surrogateescape, so that the
    result does not depend on the locale).

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    return [item.decode("utf-8", errors="surrogateescape") for item in data.split(b"\0") if item]


def _unquote(value: str) -> str:
    """Remove one pair of surrounding quotes.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure
    """
    quoted = _QUOTED.fullmatch(value)
    return value if quoted is None else next(group for group in quoted.groups() if group is not None)


def _tags(value: str, following: List[str]) -> Optional[Tuple[str, ...]]:
    """The tags of one `tags:` key (A-4): `value` is the text after the colon, `following`
    the lines after the key. None when they cannot be read.

    Validates:  an inline [a, b] list or a block list of "- a" lines of TAG_ITEM items
    Fails with: never fails
    Invariants: pure
    """
    if value:
        if not (value.startswith("[") and value.endswith("]")):
            return None
        inner = value[1:-1].strip()
        items = [item.strip() for item in inner.split(",")] if inner else []
    else:
        items = []
        for line in following:
            bare = line.strip()
            if not bare or bare.startswith("#"):
                continue
            if bare == "-" or bare.startswith("- "):
                items.append(_COMMENT.sub("", bare[1:]).strip())
            elif line[0] in " \t":
                return None
            else:
                break
        if not items:
            return None
    tags = tuple(_unquote(item) for item in items)
    return tags if all(TAG_ITEM.fullmatch(tag) for tag in tags) else None


def parse_meta(path: str, text: str) -> Tuple[Optional[str], Optional[Tuple[str, ...]], bool]:
    """Return (name, tags, tags_ok) of a prompt.md (its frontmatter) or a case.yaml (its
    top-level keys). A leading byte order mark is ignored.

    Validates:  name -> a plain or quoted scalar; tags as in A-4; a duplicate tags key, an
                unterminated frontmatter, or a mapping that is indented as a whole or in flow
                style ({...}) cannot be read
    Fails with: never fails; unreadable tags give tags None and tags_ok False
    Invariants: pure
    """
    lines = [line.rstrip() for line in text.lstrip("\ufeff").split("\n")]
    if path.rsplit("/", 1)[-1] == "prompt.md":
        if lines[0] != "---":
            return None, None, True
        if "---" not in lines[1:]:
            return None, None, False
        lines = lines[1:lines.index("---", 1)]
    first = next((line for line in lines
                  if line.strip() and line != "---" and not line.lstrip().startswith("#")), "")
    if first[:1] in (" ", "\t", "{"):
        return None, None, False
    name: Optional[str] = None
    tags: Optional[Tuple[str, ...]] = None
    tags_ok = True
    seen_tags = False
    for index, line in enumerate(lines):
        found = _KEY_LINE.fullmatch(line)
        if found is None:
            continue
        value = _COMMENT.sub("", found.group(3) or "").strip()
        if found.group(2) == "name":
            name = _unquote(value) or None
            continue
        tags = None if seen_tags else _tags(value, lines[index + 1:])
        tags_ok = tags is not None
        seen_tags = True
    return name, tags, tags_ok


def _listed(rev: str, config: Config) -> Dict[str, str]:
    """Every file under the cases folder at `rev` with its git mode; none when the folder
    does not exist. A cases folder that is itself a link or a file is listed under its own name.

    Validates:  none — internal
    Fails with: GitError
    Invariants: reads <rev> only
    """
    out = git("ls-tree", "-r", "-z", rev, "--", config.cases_dir.rstrip("/"))
    listed: Dict[str, str] = {}
    for item in split_z(out):                               # "<mode> <type> <id>\t<path>"
        info, _, path = item.partition("\t")
        listed[path] = info.partition(" ")[0]
    return listed


def _show(rev: str, path: str) -> bytes:
    """The content of `path` at `rev`.

    Validates:  none — internal, path comes from _listed() of the same revision
    Fails with: GitError
    Invariants: reads <rev> only
    """
    return git("show", f"{rev}:{path}")


def read_snapshot(rev: str, config: Config) -> Snapshot:
    """The cases of `rev` with their layout problems (spec 3.4 reason 3, A-1 to A-4).

    Validates:  the cases folder is a folder; no link stands for a case folder or for one of
                the files read here, since git does not follow it and the case would go missing;
                no case file below a direct child folder (RESULTS excepted); folder names
                match CASE_NAME; a `name` equals the folder name; with a configured tag, the
                tags can be read and prompt.md and case.yaml set the same ones
    Fails with: GitError
    Invariants: reads <rev> only; a missing cases folder gives no cases
    """
    case_files: Dict[str, List[str]] = {}
    folders: Set[str] = set()
    bad: Set[str] = set()
    for path, mode in _listed(rev, config).items():
        if not path.startswith(config.cases_dir):
            bad.add(path)
            continue
        parts = path[len(config.cases_dir):].split("/")
        if mode in LINK_MODES and parts[0] != RESULTS and (
                len(parts) == 1 or parts[-1] in (*CASE_FILES, COVERS)):
            bad.add(path)
            continue
        if len(parts) > 1:
            folders.add(parts[0])
        if parts[-1] not in CASE_FILES:
            continue
        if len(parts) == 2:
            case_files.setdefault(parts[0], []).append(path)
        elif len(parts) > 2 and parts[0] != RESULTS:
            bad.add(path)
    cases: Dict[str, Case] = {}
    for name, paths in case_files.items():
        if not CASE_NAME.fullmatch(name):
            bad.add(config.cases_dir + name)
        tag_sets: List[Set[str]] = []
        readable = True
        for path in sorted(paths):
            text = _show(rev, path).decode("utf-8", errors="surrogateescape")
            declared, tags, tags_ok = parse_meta(path, text)
            if declared is not None and declared != name:
                bad.add(path)
            if config.tag is None:
                continue
            if not tags_ok or (tags is not None and tag_sets and set(tags) != tag_sets[0]):
                readable = False
                bad.add(path)
            elif tags is not None:
                tag_sets.append(set(tags))
        suite: Optional[bool] = True
        if config.tag is not None:
            suite = any(config.tag in tags for tags in tag_sets) if readable else None
        cases[name] = Case(name, suite)
    return Snapshot(cases, frozenset(folders), tuple(sorted(bad)))


def parse_covers(data: bytes) -> Optional[Tuple[str, ...]]:
    """The entries of a covers.txt (spec 3.2), or None for undecodable text, no entry, or
    any invalid entry. A leading byte order mark is ignored.

    Validates:  UTF-8; every line that is not empty and does not start with "#" passes
                valid_entry()
    Fails with: never fails
    Invariants: pure
    """
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None
    entries = tuple(line for line in text.splitlines() if line and not line.startswith("#"))
    return entries if entries and all(valid_entry(entry) for entry in entries) else None


def read_covers(base: str, config: Config, cases: Dict[str, Case]) -> Dict[str, Tuple[str, ...]]:
    """The valid declarations of `cases` at `base` (the merge base or the --since commit). An
    entry that names nothing there, a folder without its final "/" included, makes the
    declaration invalid: it could never match, so the case would be skipped in silence.

    Validates:  every entry -> a file, or a folder that holds a file, at `base`
    Fails with: GitError
    Invariants: reads `base` only; a case without a valid declaration has no key
    """
    listed = set(split_z(git("ls-tree", "-r", "-z", "--name-only", base)))
    folders = {path[:index + 1] for path in listed for index, char in enumerate(path) if char == "/"}
    covers: Dict[str, Tuple[str, ...]] = {}
    for name in cases:
        path = f"{config.cases_dir}{name}/{COVERS}"
        if path in listed:
            entries = parse_covers(_show(base, path))
            if entries is not None and all(entry in listed or entry in folders for entry in entries):
                covers[name] = entries
    return covers


def diff_paths(rev: str) -> List[str]:
    """The paths that differ between `rev` and HEAD; renames are not followed.

    Validates:  none — internal, rev is a commit id
    Fails with: GitError
    Invariants: git is only read
    """
    return split_z(git("diff", "--no-renames", "--ignore-submodules=none", "--name-only", "-z",
                       rev, "HEAD"))


def read_last_pass(since: str, config: Config) -> Optional[Tuple[List[str], LastPass]]:
    """The paths changed since the commit of the last passing run, with that commit's cases
    and declarations; None when the commit cannot be used (spec suite-delta 4.1).

    Validates:  since -> full object id, ancestor of HEAD
    Fails with: never for an unusable commit: returns None, a GitError of its own git calls
                included
    Invariants: reads `since` and HEAD only; the id format is checked before any git call
    """
    if not COMMIT_ID.fullmatch(since):
        return None
    try:
        git("merge-base", "--is-ancestor", since, "HEAD")
        changed = diff_paths(since)
        snapshot = read_snapshot(since, config)
        covers = read_covers(since, config, snapshot.cases)
    except GitError:
        return None
    return changed, LastPass(since, snapshot, covers)


def _covering(covers: Dict[str, Tuple[str, ...]], path: str) -> Set[str]:
    """The cases whose declaration matches `path`.

    Validates:  none — internal, declarations from read_covers()
    Fails with: never fails
    Invariants: pure
    """
    return {name for name, entries in covers.items()
            if any(matches(entry, path) for entry in entries)}


def decide(changed: List[str], config: Config, base: Snapshot, head: Snapshot,
           covers: Dict[str, Tuple[str, ...]], last: Optional[LastPass] = None,
           also: Tuple[str, ...] = ()) -> Decision:
    """Choose a full run or the affected cases (spec 3.4 and 4.1). With `last`, `changed` is
    the delta since that run; the merge-base declarations stay in charge, and `last` only
    adds cases or gives a full run (spec suite-delta 4.1). `also` adds the suite cases at HEAD
    it names; other names are ignored.

    Validates:  none — internal, inputs from the functions above
    Fails with: never fails
    Invariants: pure; reasons in the order of spec 3.4; run and skip are sorted, disjoint
                and together hold every suite case at HEAD; `also` never removes a case and never
                replaces a full run
    """
    def full(reason: str) -> Decision:
        return Decision(reason, (), ())

    paths = sorted(changed)
    for path in paths:
        if any(matches(entry, path) for entry in config.full_paths):
            return full(f"full-run path changed: {shown(path)}")
    for name, case in sorted(base.cases.items()):
        if case.suite and (name not in head.cases or head.cases[name].suite is False):
            return full(f"case left the suite: {shown(name)}")
    bad = sorted({*base.bad_layout, *head.bad_layout,
                  *(() if last is None else last.snapshot.bad_layout)})
    if bad:
        return full(f"unsupported case layout: {shown(bad[0])}")
    suite = {name for name, case in head.cases.items() if case.suite}
    if not suite:
        return full("no suite case found")                  # a wrong cases_dir or tag, not a pass
    # Every merge-base declaration selects; only those of cases that were already suite cases
    # there count for "no case declares".
    declared = {name: entries for name, entries in covers.items() if name in suite}
    declaring = {name for name in declared if base.cases[name].suite}
    selected = {name for name in suite if name not in covers or name in also}
    if last is not None:
        selected.update(name for name in suite
                        if name in last.snapshot.cases and name not in last.covers)
    # A folder counts as a case only when it was one at the base or is new: a unit cannot hide a
    # change in an existing helper folder by adding a prompt.md to it.
    owners = {name for name in head.cases if name in base.cases or name not in base.folders}
    for path in paths:
        covering = _covering(declared, path)
        selected.update(covering)
        if last is not None:
            selected.update(suite & _covering(last.covers, path))
        owner = (path[len(config.cases_dir):].partition("/")[0]
                 if path.startswith(config.cases_dir) else "")
        if owner in owners:
            selected.update(suite & {owner})
        elif not covering & declaring and not any(matches(entry, path) for entry in config.no_case_paths):
            return full(f"no case declares {shown(path)}")
    return Decision(None, tuple(sorted(selected)), tuple(sorted(suite - selected)))


def script_text(command: str, names: Tuple[str, ...]) -> str:
    """The script of spec 3.4: one invocation per case, all of them even after a failure;
    the exit status is that of the last failing case.

    Validates:  none — internal; names match CASE_NAME, so they are safe in the shell
    Fails with: never fails
    Invariants: pure
    """
    lines = ["rc=0"]
    for name in names:
        lines.append(f"echo 'affected case: {name}'")
        # The command has its own line, so that a trailing comment does not hide the ")".
        lines += ["(", command.replace("{case}", name), ") || rc=$?"]
    lines.append("exit $rc")
    return "\n".join(lines) + "\n"


def write_script(path: str, text: str) -> None:
    """Write `text` to a temporary file in the folder of `path` and move it into place.

    Validates:  none — internal; the folder of `path` exists (A-6)
    Fails with: OSError; the temporary file is removed
    Invariants: `path` is never partly written
    """
    handle, temporary = tempfile.mkstemp(dir=os.path.dirname(path) or ".")
    try:
        with os.fdopen(handle, "wb") as stream:
            stream.write(text.encode("utf-8", errors="surrogateescape"))
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.remove(temporary)


def _select(options: argparse.Namespace) -> List[str]:
    """Run `select`: return the output lines, after the script of a subset is written. With
    --since, the changed paths are those since that commit; an unusable one is a full run. --also
    adds cases; --all is a full run.

    Validates:  the configuration through build_config(); the current folder -> the
                repository root (A-5)
    Fails with: ConfigError, GitError, OSError
    Invariants: writes only the --script path
    """
    config = build_config(read_command(sys.stdin.buffer), options.cases_dir, options.tag,
                          options.no_case_path, options.full_path)
    if git("rev-parse", "--show-prefix").strip():
        raise GitError("not at the repository root")
    try:
        base = git("merge-base", "--", options.base, "HEAD").decode("ascii").strip()
    except GitError as error:
        if str(error):
            raise
        # git merge-base prints nothing when the histories are unrelated or too shallow.
        raise GitError(f"no merge base with {shown(options.base)}") from error
    changed = diff_paths(base)
    at_base = read_snapshot(base, config)
    at_head = read_snapshot("HEAD", config)
    covers = read_covers(base, config, at_base.cases)
    last: Optional[LastPass] = None
    since_text, suffix = base[:12], ""
    if options.since is not None:
        found = read_last_pass(options.since, config)
        if found is None:
            return [f"{PREFIX}full run - cannot select since the last passing run "
                    f"{shown(options.since)}"]
        changed, last = found
        since_text = f"{last.commit[:12]} (last passing run)"
        suffix = f" since {since_text}"
    if options.all:
        return [f"{PREFIX}full run - the failed run was a full run{suffix}"]
    decision = decide(changed, config, at_base, at_head, covers, last, tuple(options.also))
    if decision.reason is not None:
        return [f"{PREFIX}full run - {decision.reason}{suffix}"]
    if decision.run:
        write_script(options.script, script_text(config.command, decision.run))
    total = len(decision.run) + len(decision.skip)
    return [f"{PREFIX}{len(decision.run)} of {total} suite cases, {len(changed)} changed path(s) "
            f"since {since_text}",
            "run: " + (", ".join(decision.run) or "none"),
            "skip: " + (", ".join(decision.skip) or "none")]


def _build_parser() -> argparse.ArgumentParser:
    """argparse with the required subcommand `select` and the options of spec 3.4.

    Validates:  none — internal
    Fails with: never fails
    Invariants: pure; no option abbreviation
    """
    parser = argparse.ArgumentParser(
        prog="agentic_affected_cases.py", allow_abbrev=False,
        description="Select the eval cases a unit can affect (the case command is read from stdin).")
    sub = parser.add_subparsers(dest="action", metavar="{select}")
    sub.required = True
    select = sub.add_parser("select", allow_abbrev=False, help="select the affected cases")
    select.add_argument("--base", required=True, help="base ref, such as origin/<default>")
    select.add_argument("--cases-dir", required=True, help="the cases folder")
    select.add_argument("--tag", help="the tag of the suite cases; default: every case")
    select.add_argument("--no-case-path", action="append", default=[],
                        help="changed paths that no case exercises (repeatable)")
    select.add_argument("--full-path", action="append", default=[],
                        help="changed paths that force the full run (repeatable)")
    select.add_argument("--since", help="commit of the last passing run: select what changed since")
    select.add_argument("--also", action="append", default=[],
                        help="a suite case to select as well (repeatable)")
    select.add_argument("--all", action="store_true", help="full run: the failed run was one")
    select.add_argument("--script", required=True, help="where to write the subset's script")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    """Entry point. An older script file is removed first, whatever the result of the
    selection (a usage error exits before that).

    Validates:  argv -> argparse (a usage error -> SystemExit(2), stderr)
    Fails with: ConfigError -> stdout 'config: invalid commands.affected_cases (<reason>)',
                return 3; GitError or OSError -> stderr 'io error: <message>', return 4
    Invariants: changes nothing but the --script path; prints nothing on stdout for exits
                2 and 4
    """
    options = _build_parser().parse_args(argv)
    try:
        try:
            os.remove(options.script)
        except FileNotFoundError:
            pass  # A-6: there is no older script to remove
        lines = _select(options)
    except ConfigError as error:
        print(f"{CONFIG_PREFIX}{error})")
        return EXIT_CONFIG
    except (GitError, OSError) as error:
        print(f"io error: {shown(str(error))}", file=sys.stderr)
        return EXIT_IO
    print("\n".join(lines))
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
