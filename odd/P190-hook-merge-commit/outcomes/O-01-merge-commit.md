# O-01 — Merge commits judged by what the merge introduces

**Map:** `../map.md`   **Depends on:** none   **Risk:** medium

## 1. Outcome

A `git commit` that closes a merge passes the `home-path` rule when every matching staged line is already in a parent, and is rejected (exit 2, stderr `loop_guard: blocked: home-path`) when the merge introduces one. This holds only when the whole command has an accepted form (J-7); any other command keeps the old verdict.

## 2. Acceptance Criteria

Harness: `python3 -I -B scripts/loop_guard_selftest.py .`, also run by the lint (check 18). Fixtures: `hooks/fixtures/cases/<id>.json`.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** a merge whose matching lines are all inherited from the merged branch, in a repository whose `.git` is a folder or a pointer file **When** the commit runs as `git commit --no-edit`, `git commit --no-edit && git log -1` or `cd sub && git commit -q -m "a" -m "b"` (`sub` is a folder of the repository) **Then** exit 0, no output | Test: harness › `A-merge-inherited`, `A-merge-git-file`, `A-merge-then-log`, `A-merge-cd-messages` |
| AC-2 | **Given** one file that both sides changed, whose result holds one matching line from each side, each in only one parent **When** the commit runs **Then** exit 0, no output | Test: harness › `A-merge-both-sides` |
| AC-3 (failure path) | **Given** a merge that adds a matching line: in a file that also inherits one; in no parent at all; copied into another file; in a file that is binary in the merged parent; in a file that is binary in `HEAD`, beside another file with an inherited match; outside the payload `cwd` with `diff.relative` set; in a copy of a `HEAD` file with `diff.renames` set to `copies`; as a bare home token that ends its line but not the diff against `HEAD` **When** the commit runs **Then** exit 2, empty stdout, exactly the stderr line of section 1 | Test: harness › `B-merge-same-file`, `B-merge-new-line`, `B-merge-other-file`, `B-merge-binary-parent`, `B-merge-binary-head`, `B-merge-relative`, `B-merge-copies`, `B-merge-bare-token` |
| AC-4 (failure path) | **Given** the merge of AC-1, but with a second parent that cannot be read, or with more than `MAX_MERGE_PARENTS` entries that can all be read, or with a command that has no accepted form (table below), or with a `cd` that leaves the repository **When** the commit runs **Then** the same rejection | Test: harness › `B-merge-absent-parent`, `B-merge-too-many`, `B-merge-cd-outside`, and the fixtures of the table below |
| AC-5 | **Given** a commit that is not a merge **When** it runs **Then** the verdict and the git reads are the same as before | Test: harness › the 21 existing fixtures, unedited; `odd/P160-hooks/outcomes/evidence/pycache_hook_contract.py . <scratch> --full` › `home-precedence`, `read-commands`, unedited |
| AC-6 (failure path) | **Given** a guard that allows every merge **When** the harness runs the blocking merge fixtures against it **Then** each one exits 0 (so each fixture would fail) and the harness prints `--merge-mutant: ok`; otherwise, or with no blocking merge fixture, it prints `--merge-mutant: FAILED <detail>` and exits 1. The lint reports a problem when a merge fixture or the ok line is missing | Test: harness › `--merge-mutant`; `scripts/lint_plugin.py` › check 18 |

Commands of AC-4 (JSON strings), each on the merge of AC-1:

| Fixture | `command` | What it would commit or change |
|---------|-----------|--------------------------------|
| `B-merge-branch-first` | `"git checkout -b x && git commit --no-edit"` | runs something first |
| `B-merge-add-first` | `"git add -A && git commit --no-edit"` | the index changes first |
| `B-merge-commit-all` | `"git commit -a --no-edit"` | unstaged changes |
| `B-merge-line-continuation` | `"git commit -m x\\\n-m -a"` | the shell joins `x-m`, so `-a` is an option |
| `B-merge-carriage-return` | `"git commit -q\r--no-edit"` | a carriage return is not a blank for the shell |
| `B-merge-quoted-digit` | `"git commit --no-edit \"5\">out.txt"` | `5` is an argument, not a descriptor |
| `B-merge-close-redirect` | `"git commit --no-edit >&--a"` | the shell reads `>&-` and then `-a` |
| `B-merge-glob` | `"git commit -m *"` | the shell expands the argument |
| `B-merge-redirect-merge-head` | `"git commit --no-edit >.git/MERGE_HEAD"` | the shell empties `MERGE_HEAD` first |
| `B-merge-later-shell` | `"git commit --no-edit && git add -A && bash -c 'git commit --no-edit'"` | a second commit |

**Red phase.** On the unchanged guard only the five `A-merge-*` fixtures fail. The twenty-one `B-merge-*` fixtures, `--merge-mutant` and AC-5 are **expected green before the implementation**: today's guard blocks every such merge. AC-6 is what proves that the `B-merge-*` fixtures can fail.

**Change after the second review** (J-7, J-8). On the implementation with the word parser and the binary marker, exactly the ten fixtures that this change adds fail: `B-merge-cd-outside`, `B-merge-relative`, `B-merge-copies` and the last seven of the table. That is its red evidence. `A-merge-cd-messages` changes: its messages get double quotes, the folder is `sub`, and `notes.md` moves to `sub/notes.md` in `theirs` and `result`, so that the folder exists. It must pass before and after.

## 3. Scope

**In:** `scripts/loop_guard.py`; the harness (merge sandbox, mutation check) and twenty-six fixtures; check 18; the `home-path` row of README `### Hook`; the check 18 text in the lint docstring and in `CLAUDE.md`.

**Out:**
- `skills/`, `agentic-backlog.yaml`, the plugin version, everything under `odd/P160-hooks`.
- The latency code of the harness and its module docstring: another unit in review edits them.
- A matching line that both parents hold as separate copies in one file, or that the merge moves: it may still be rejected (map 3.1 accepts a false block).
- An inherited last line without a newline, when the result puts text after it: it counts as added and is rejected (accepted false block).
- A merge commit whose command has no accepted form (J-7): it keeps the old verdict, so inherited lines still block it. This includes `-a`, `--amend`, `--message`, `-F -`, a message in single quotes, without quotes, from a heredoc or with a non-ASCII character, `!`, `$`, a backtick or a backslash, any redirection or pipe (`2>&1`, `| tail`), any other command in the same call, and paths with a space or `~`.
- A commit in a repository other than the payload `cwd`: it is not read, as today, and the exemption does not apply to it. Aliases, shell functions, `CDPATH`, git hooks and processes that change the index at the same time are not seen, as today.

**Applies from the map:** R-1, R-2, NFR-1, the hard constraint on added lines, the non-goals, the git read conventions of 2.5.

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Internal mapping | `MERGE_HEAD` is found and read as a file (nearest `.git` above the real path of `cwd`, following a pointer file), with no git call | A git call to locate it turned the `home-precedence` row of the P160 runner red, which allows exactly one read there. The pointer file is the linked-worktree case | decided |
| J-2 | Internal mapping | A read against a named commit (`HEAD` or a parent) is the first read's arguments plus `--no-renames --text --no-relative <commit> --`. The first read does not change | Without any one of the three options, one block fixture passes (tried): a file that is binary on one side, `diff.renames` and `diff.relative` each hide an added line. P160's `read-commands` row pins the first read | decided |
| J-3 | Behavioral contract | An added line is identified by its file header line and its text. Lines that are not added against every parent are blanked. With parents, the pattern runs on each line, before and after blanking; without parents it runs once over the joined text, as today | The pattern has end-of-text alternatives. Without parents, matching line by line would change verdicts. With parents, the joined text of the read against `HEAD` can end in another file, so a bare token that ends its line was missed | decided |
| J-4 | Error model | Every entry is read, even when nothing is left to block. A command with no accepted form (J-7), a `cd` that leaves the repository, a missing, oversized or malformed `MERGE_HEAD` and a failed read against `HEAD` give the first read and its verdict. A failed parent read blocks | R-2 | decided |
| J-5 | Edge cases | `MAX_MERGE_PARENTS = 4` | Real merges have one or two entries, and the bound limits the total of the read timeouts | decided |
| J-6 | Behavioral contract | Cost, in git reads for the rule: 1 for a command with no accepted form or outside a merge, as before; 1 in a merge with an accepted command and no match (the read against `HEAD` replaces the first read); one more per `MERGE_HEAD` entry on a match; one more if the read against `HEAD` fails. A command with an accepted form also costs at most 2 small file reads, with or without a match | NFR-1 | decided |
| J-7 | Behavioral contract | The exemption applies only when the whole command matches `MERGE_COMMIT_RE` with `fullmatch`. Accepted forms, with single spaces: `git commit`, then any of `--no-edit`, `-q`, `-s`, `-m "<text>"`, `-F <path>`; before it, optionally `cd <path> && `; after it, optionally ` && git log -<N>` or ` && git log --oneline -<N>`. `<text>` is printable ASCII without `"`, `$`, `!`, a backtick or a backslash; `<path>` has only ASCII letters, digits and `._/+@-` and does not start with `-`. The `cd` folder must have the same nearest `.git` as the payload `cwd` | Two reviews found commands that a parser reads differently from the shell. A closed list of literal forms has no such gap, and a false block is accepted (map 3.1). The check is pure and runs first | decided |
| J-8 | Internal mapping | In a merge with an accepted command, the candidate lines come from the read against `HEAD` of J-2, instead of the first read | The first read follows the user's `diff.*` settings and attributes, so it can hide an added line. Replacing it removes every such case and adds no read. A merge can now be blocked for a line that today's rule could not see, which is correct: the merge introduces it | decided |

## 5. Contract

### `scripts/loop_guard.py`

```python
OBJECT_ID_RE = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")     # used with fullmatch
MAX_MERGE_PARENTS = 4
MAX_MERGE_CHARS = 1024          # of MERGE_HEAD
MERGE_PATH = r"[A-Za-z0-9._/+@][A-Za-z0-9._/+@-]*"
MERGE_COMMIT_RE = re.compile(                               # J-7, used with fullmatch
    rf"(?:cd (?P<folder>{MERGE_PATH}) && )?git commit"
    rf'(?: --no-edit| -q| -s| -m "[ #%-\[\]-_a-~]+"| -F {MERGE_PATH})*'
    r"(?: && git log(?: --oneline)? -[0-9]+)?")


def _read_staged(cwd: str, args: Tuple[str, ...], parent: str = "") -> Optional[bytes]:
    """As before; with `parent` (an id or "HEAD"), the staged diff against that commit, without
    renames, with every file as text and never relative to a folder."""


def _added_lines(diff: bytes) -> List[Tuple[str, str]]:
    """(file header line, line) for each line of a diff; "=" replaces a line that is not added."""


def _working_tree(folder: str) -> str:
    """The nearest folder at or above `folder` that has a .git, or ""."""


def _merge_parents(cwd: str, command: str) -> List[str]:
    """The ids in MERGE_HEAD, or [] when the command has no accepted form, there is no merge or
    its parents cannot be trusted."""


def _staged_has_home_path(cwd: str, command: str) -> bool:
    """As before; in a merge closed by an accepted command, only lines added against every parent
    count."""
```

### `scripts/loop_guard_selftest.py` (test engineer, red phase)

```python
def _merge_declared(data: object) -> bool:
    """True iff `data` declares a valid merge sandbox."""


def _make_merge_sandbox(merge: dict) -> Optional[Path]:
    """A throwaway repository in the middle of a merge, or None when it cannot be prepared."""


def _fixture_cwd(fixture: dict, sandbox: Path) -> Path:
    """The payload cwd of a case: its sandbox, or the folder that "merge.cwd" names in it."""


def _merge_mutant(guard: Path, fixtures: List[dict]) -> str:
    """"ok" when a guard that allows every merge allows each blocking merge fixture."""
```

A merge fixture has `"cwd_repo": "merge"`, no `staged_files`, and:

```json
"merge": {
  "ours":   {"ours.md": "ours\n"},
  "theirs": {"notes.md": "copied from @HOME_DIR@/alice/a\n"},
  "result": {"ours.md": "ours\n", "notes.md": "copied from @HOME_DIR@/alice/a\n"},
  "merge_head": ["theirs", "absent"],
  "git_file": true,
  "config": {"diff.relative": "true"},
  "cwd": "sub"
}
```

`ours`, `theirs` and `result` are whole trees: `HEAD`, the merged commit and the index. `merge_head` is optional (default `["theirs"]`): one entry per line of `MERGE_HEAD`, where `absent` is a well-formed id of no object. `git_file` is optional (default false): `.git` becomes a pointer file. `config` is optional: settings written to the repository's own configuration, `diff.<name>` keys only. `cwd` is optional: a folder of `result` that becomes the payload `cwd` (the example shows every key; its trees have no `sub`). The builder replaces `@HOME_DIR@` with a home folder that it joins from two strings.

The two configuration fixtures, with `git commit --no-edit`:
- `B-merge-relative`: `diff.relative` is `true` and `cwd` is `sub`; `sub/notes.md` is inherited with its matching line, and the result adds a matching line to `ours.md`, outside `sub`.
- `B-merge-copies`: `diff.renames` is `copies`; `base.md` of `ours` has six plain lines and a matching one; the result changes `base.md` (git looks for copies only of changed files) and adds `copy.md` with the old text of `base.md`, beside an inherited `notes.md` with a matching line.

### Defensive contract

```text
_read_staged(cwd, args, parent)
  Validates:  as before; parent -> empty, or "HEAD" or a full OBJECT_ID_RE match, both only with
              args == GIT_DIFF_ARGS
  Fails with: None on an invalid parent and on every failure of today
  Invariants: one read-only git call, GIT_TIMEOUT_S, GIT_ENV (no lazy fetch), the payload cwd;
              the argv without a parent does not change

_added_lines(diff)
  Validates:  none - internal, input is git output; undecodable bytes are replaced
  Fails with: never fails
  Invariants: pure; without parents, the second items, joined with newlines, are the text that
              today's rule scans

_working_tree(folder)
  Validates:  none - internal, folder checked by _merge_parents
  Fails with: "" when there is none; OSError or ValueError (caller)
  Invariants: read-only; no git call; starts from the real path

_merge_parents(cwd, command)
  Validates:  command -> a MERGE_COMMIT_RE full match, before any file access; its cd folder -> an
              existing folder with the same _working_tree as cwd; MERGE_HEAD and a .git pointer ->
              regular files, bounded by MAX_MERGE_CHARS and MAX_PATH_CHARS; entries ->
              1..MAX_MERGE_PARENTS, each a full OBJECT_ID_RE match
  Fails with: never fails; [] on any violation, OSError or ValueError
  Invariants: read-only; no git call

_staged_has_home_path(cwd, command)
  Validates:  none - internal, inputs validated by _blocking_rule
  Fails with: no parents, or the read against HEAD fails -> the first read and its verdict (False
              when it is unavailable, as before); a parent read that fails -> True
  Invariants: without parents, the read and the verdict are today's; with parents, True may also
              come from a line that today's rule cannot see; parents are read only after a match;
              at most MAX_MERGE_PARENTS + 1 git reads, or 2 when the read against HEAD fails

_merge_declared(data)
  Validates:  the keys above and no others in "merge"; trees -> non-empty {relative path without
              "..", ".git" or empty parts: non-empty text}; merge_head -> non-empty list of
              "theirs" or "absent"; git_file -> bool; config -> {diff.<ASCII letters>: non-empty
              text}; cwd -> a folder that holds a file of "result"
  Fails with: never fails; False, reported as a malformed fixture
  Invariants: pure

_make_merge_sandbox(merge)
  Validates:  none - internal, shape checked by _merge_declared
  Fails with: None on a git or OS failure or a timeout; the folder is deleted
  Invariants: writes only in its temporary folder; every git call has a timeout; no hook, signing
              or merge driver of the machine runs

_merge_mutant(guard, fixtures)
  Validates:  none - internal
  Fails with: "FAILED <detail>" when there is no blocking merge fixture, a sandbox fails, or the
              mutant does not exit 0 on one of them
  Invariants: never changes the guard; deletes its folders
```

**Harness placement** (keeps the merge with the other unit clean, both in text and in meaning):
- New functions and constants go together between `_live_values` and `_make_sandbox`, and document the fixture format in their own docstrings.
- Edit existing code in four places only, besides `import re`: the `_make_sandbox(...)` call and the payload `cwd` (now `_fixture_cwd`) in `_check_fixture`; the guard's own working directory stays the sandbox root, the `cwd_ok` term of `well_formed` in `main`, and a new block after the `--status` block.
- Call only `_run_guard`, never `_check_fixture` or the latency code, and use only typing names that are already imported.
- Build the parents with `commit-tree` and `update-ref`, stage `result` with `add -A -f`, then write `config` and `MERGE_HEAD`. `config` comes last, so it cannot affect the build.
- The mutant is a temporary script that exits 0 when `.git/MERGE_HEAD` exists in its working directory and otherwise runs the real guard.
- Print `--merge-mutant: ok` or `--merge-mutant: FAILED <detail>`. The leading dashes matter: check 18 counts every `<word>: ok` line as a fixture. A failure adds to `failed`.

## 6. Steps

### Step 1 — Guard rule

**Goal:** In a merge, `loop_guard.py` blocks only a line that is added against every parent (AC-1 to AC-5).

**File(s):** `scripts/loop_guard.py`

**Types/Signatures:** the first code block of section 5.

**Implementation Notes:**
- `_staged_has_home_path`, in this order: get the parents (command check, then files); with parents, read against `HEAD`; without parents, or if that read fails, drop the parents and do the first read as today; without parents, scan the joined text as today and return; with parents, scan each line and return `False` without a match; for each parent, read and blank the added lines that are not in its `_added_lines` set; scan each line again.
- Remove `_plain_commit`, `MERGE_OPAQUE_RE` and the test for the binary marker. `_segments` stays as it is, for rule 1.
- `MERGE_COMMIT_RE`: only `fullmatch`, never `match` with `$`, which accepts a final newline. No `\s`, `\w`, `\d` or `.`: they accept non-ASCII characters.
- The `cd` folder: join it to `cwd`, apply `os.path.normpath` (the shell resolves `..` in the same way), require a folder, and compare its `_working_tree` with that of `cwd`.
- `_blocking_rule` passes the command to `_staged_has_home_path`.
- Blank only lines that start with `+`. Leave the others, the empty last line included, so the end of the text does not move.
- `_added_lines`: a `diff --git ` line starts a header and `@@` ends it. The `+++ ` line inside a header names the file. After the header, a line that looks like `+++ ` is content.
- `_working_tree` walks up from `os.path.realpath(folder)` to the first folder with a `.git`. If that `.git` is not a folder, `_merge_parents` follows its `gitdir: ` value, relative to the folder that holds it. Read with `_read_text`, one character over the bound, to detect an oversized file.
- Do not use `_git` or `_read` for a parent diff: they strip the output, and a changed last line would pass as inherited.
- Correct the docstrings that become false: the external reads in the module docstring, the two fixed argument tuples in `_read_staged`, the caller in `_read_text`, the number of staged reads in `_blocking_rule`, and everything that mentions the plain command or the binary marker.

**Done-when:** the harness exits 0 with 47 fixtures; the P160 runner of AC-5 prints `pycache: ok`; the added-lines scan below exits 0.

### Step 2 — Pins and text

**Goal:** The lint keeps the merge fixtures and the mutation check, and the documentation states the new rule (AC-6).

**File(s):** `scripts/lint_plugin.py`, `README.md`, `CLAUDE.md`

**Types/Signatures:**

```python
HOOK_MERGE_IDS = {"A-merge-inherited", "A-merge-git-file", "A-merge-both-sides",
                  "B-merge-same-file", "B-merge-new-line", "B-merge-other-file",
                  "B-merge-binary-parent", "B-merge-absent-parent", "B-merge-too-many",
                  "A-merge-then-log", "A-merge-cd-messages", "B-merge-binary-head",
                  "B-merge-branch-first", "B-merge-add-first", "B-merge-commit-all",
                  "B-merge-line-continuation", "B-merge-carriage-return", "B-merge-quoted-digit",
                  "B-merge-close-redirect", "B-merge-glob", "B-merge-redirect-merge-head",
                  "B-merge-later-shell", "B-merge-cd-outside", "B-merge-relative",
                  "B-merge-copies", "B-merge-bare-token"}
```

**Implementation Notes:**
- In the semantic gate of `check_hook_contract`, require `HOOK_MERGE_IDS.issubset(expected_ids)` and the output line `--merge-mutant: ok`, next to the existing terms.
- Add the merge fixtures and the mutation check to the check 18 text in the lint docstring, in `check_hook_contract` and in `CLAUDE.md`.
- README, `home-path` row: in a merge commit, a line that a parent already has in the same file does not count, but only when the whole command is one of these forms: `git commit` with any of `--no-edit`, `-q`, `-s`, `-m "<text>"` and `-F <path>`, optionally after `cd <path> && ` (same repository) and before ` && git log -<N>` or ` && git log --oneline -<N>`. Name the limits of `<text>` and `<path>` (J-7) in a sentence below the table.

**Done-when:** `python3 -I scripts/lint_plugin.py` prints 0 problems; in a copy of the repository it reports a problem when one merge fixture is deleted, and when the `--merge-mutant` line is not printed; the added-lines scan exits 0; `git diff --name-only` lists nothing that section 3 puts out of scope.

**Added-lines scan** (both steps, with every changed file staged; exit 1 means that an added line matches the rule):

```bash
git diff --cached | python3 -I -c 'import runpy, sys
match = runpy.run_path("scripts/loop_guard.py")["_home_path_in"]
sys.exit(any(line[:1] == "+" and match(line) for line in sys.stdin.read().split("\n")))'
```

## 7. Delivery Record

**Delivered:** 2026-12-24   **Baseline:** `c1c44fe`

All acceptance criteria pass on their fixtures (harness, 47 of 47).

**Red evidence:** `evidence/red.txt`. **Green evidence:** the harness and the lint.
**Files changed:** `scripts/loop_guard.py`, `scripts/loop_guard_selftest.py`, `scripts/lint_plugin.py`, `README.md`, `CLAUDE.md`, the merge fixtures under `hooks/fixtures/cases/`, `map.md`, this card and `evidence/red.txt`.
**Review findings:** three rounds; 0 open.
**Docs updated:** `README.md`
**Deviations from card:** the card was changed twice after review (binary and diff options, strict command form).
**Learnings:** parsing shell words cannot prove what bash will run; match the whole command strictly. A verdict over joined diff text depends on file order.
**Fix pass:** the open finding is closed. In a merge, a new line with a bare home token was missed when the diff against `HEAD` ended differently from the first read. With parents the guard now matches each line on its own (J-3); without parents the joined scan is unchanged. `B-merge-bare-token` failed before the fix and passes after it. The harness builds its token from the new `@ROOT_DIR@` fixture token.
