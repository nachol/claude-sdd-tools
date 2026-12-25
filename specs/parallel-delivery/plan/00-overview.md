# Implementation Plan — Parallel delivery in the backlog loop

Spec: `specs/parallel-delivery/spec.md`. All steps are inline in this file. Paths are relative to the repository root.

## Execution Order

```
Step 1.1 helper ──┐
                  ├──> Step 1.3 reference, core row, README, lint ──> Step 1.4 eval case
Step 1.2 guard  ──┘
```

Run the steps in numeric order. 1.1 and 1.2 touch different files and do not depend on each other. The lint exits 0 at the end of each step.

## Phases

| Phase | File | Type | Description |
|-------|------|------|-------------|
| 1 | `00-overview.md` (this file) | Sequential | Four steps: helper, guard, wiring with its lint contract, eval case |

## Dependencies Graph

```
1.1 scripts/agentic_parallel.py ──> 1.3 (its lint check runs the helper's self-test; its reference names the script)
1.2 scripts/loop_guard.py       ──> 1.3 (README Hook text and CLAUDE.md describe it)
1.3 references/backlog-parallel.md ──> 1.4 (covers.txt names it)
```

## Conventions

- Content in English. No plugin version change. No change to the root `agentic-backlog.yaml`. Never commit `docs/` or `evals/results/`.
- **Do not run `claude plugin eval`** in any step.
- Helpers: Python 3.8 standard library only, run as `python3 -I -B`. Model the layout, docstrings (`Validates` / `Fails with` / `Invariants`), `_invoke`, `_expect`, `_CASES` and `self_test` on `scripts/agentic_backlog_deps.py`.
- Lint checks are a pure `_..._findings` function, an in-memory self-test with mutants, and a `check_...` function called from `main()`.
- Text edits below are given as old → new. The old text occurs exactly once in its file: check that before replacing, and stop if it does not.
- `CORE_CEILING_BYTES` is a ratchet: it may go down, never up.

### Facts about today's code that the steps rely on

- `skills/agentic-backlog/SKILL.md` is 77973 bytes; the ceiling is 77991. The edits of Step 1.3 were tried on a scratch copy and gave 77984 bytes with a clean lint for that file.
- No lint constant names `references/backlog-merge-queue.md`. What protects it today is generic: `check_refs_and_links` (the path in the core row exists; its anchors and relative links resolve) and the `covers.txt` check 19. The separate merge-queue **template** contract (`MQT_*`) pins `templates/agentic-backlog.yaml` only.
- `references/backlog-dependencies.md` is pinned by check 21 (`DEP_REF_PINS`: verbatim substrings, each with a "pin missing" mutant; trigger line in the core; `DEP_IMPORTS`; `DEP_CASES` against the helper's `self-test`). The new check 22 follows this model.
- The parallel reference is triggered by a config row, like `merge_queue`. Do **not** add it to `OD_SECTIONS` or to the README `Loop skill layout` table: check 16 requires that table to have exactly the registry's rows.
- `scripts/loop_guard.py` `_guarded_file` stops at the first folder with a `.git`, so today a write in a sub-agent worktree `.claude/worktrees/agent-<id>/` is allowed. The existing rows of the rule-4 edge runner use a folder named `w` and stay as they are.

---

## Step 1.1 — Helper `scripts/agentic_parallel.py`

**Goal:** Give the loop one deterministic script that chooses a batch, releases a worktree without losing work, and reports a worker's state.

**File(s):** `scripts/agentic_parallel.py` (new)

**Types/Signatures:**

```python
#!/usr/bin/env python3
"""agentic_parallel.py — batch selection, worktree release and worker state for the
agentic-backlog loop's parallel delivery. (Usage, output lines and exit statuses go here.)"""
from __future__ import annotations

EXIT_OK, EXIT_USAGE, EXIT_KEPT, EXIT_FAILED = 0, 2, 3, 4
MAX_INPUT_CHARS = 1_000_000          # of select's stdin
GIT_TIMEOUT_S = 120                  # per git command
DONE_LINE = "worker: done"
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")             # fullmatch
BRANCH = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]*")        # fullmatch, and no ".."

class UsageError(Exception): ...     # -> exit 2, message on stderr
class GitError(Exception): ...       # a git command or a file read failed

class Candidate(NamedTuple):
    id: str
    keys: Optional[Tuple[str, ...]]  # None: the declaration could not be read

class Worktree(NamedTuple):
    path: str
    branch: str                      # short name; "" when detached or bare
    locked: bool
    main: bool                       # the first record of the listing

def printable(text: str) -> str: ...                       # as in agentic_backlog_deps.py
def _git(folder: str, *args: str, stdout: Optional[IO[bytes]] = None) -> str: ...
def parse_request(text: str) -> Tuple[int, List[Candidate]]: ...
def select_lines(limit: int, candidates: List[Candidate]) -> List[str]: ...
def worktrees(repo: str) -> List[Worktree]: ...            # git worktree list --porcelain
def _require_own_worktree(repo: str, folder: str) -> None: ...   # git in `folder` acts on that worktree
def _dirty(folder: str) -> List[Tuple[str, str]]: ...      # (XY, path) of git status
def _hidden_git(folder: str) -> bool: ...                  # a .git below the root, outside ignored folders
def _require_saveable(folder: str, entries: List[Tuple[str, str]]) -> None: ...
def _patch_applies(folder: str, patch: str) -> bool: ...
def save_patch(folder: str, branch: str, salvage: str) -> Optional[str]: ...
def run_select() -> int: ...
def run_release(repo: str, branch: str, salvage: str) -> int: ...
def run_status(handoff: str, branch: str, repo: str, stale_after: int) -> int: ...
def self_test() -> int: ...
def main(argv: Optional[List[str]] = None) -> int: ...
```

Defensive contracts of the exposed command line:

```text
select   (JSON on stdin)
  Validates:  at most MAX_INPUT_CHARS; an object with exactly max and candidates; max -> int >= 1,
              a bool is rejected; candidates -> list of objects with exactly id and keys;
              id -> ID, unique; keys -> null or a list of non-empty strings without control characters
  Fails with: any violation -> exit 2, one stderr line, nothing on stdout
  Invariants: pure; one line per candidate, in input order; no candidates -> no line, exit 0

release  --repo <root> --branch <b> --salvage <dir>
  Validates:  branch -> BRANCH; repo -> an existing folder
  Fails with: bad argument -> exit 2; the worktree listing fails -> exit 4 and
              "release: error <branch> (<reason>)"; anything that fails after the worktree was
              found -> exit 3 and "release: kept <branch> (<reason>)"
  Invariants: no --force and no clean -x; _require_saveable() refuses before the index changes; reset
              and clean run only after save_patch() returned (a verified patch, or nothing staged);
              the main checkout is never changed; nothing but ignored files is deleted that
              is not in a verified patch; when git refuses the removal after a patch was written, the
              kept line's reason names that patch

status   --handoff <file> --branch <b> --repo <root> --stale-after <s>
  Validates:  branch -> BRANCH; stale-after -> int >= 1
  Fails with: bad argument -> exit 2; a git command fails, or the hand-off file exists and cannot
              be read -> exit 4 and "worker: error <branch> (<reason>)"
  Invariants: read-only; exactly one line

self-test
  Validates:  none
  Fails with: a failed case -> "<case>: FAILED <reason>" and exit 1; never raises
  Invariants: writes only in a TemporaryDirectory; last line "cases: <n>, failed: <m>"
```

Internal functions: `Validates: none — internal, inputs validated by run_* or main`.

**Implementation Notes:**

- **Environment of git.** Build the child environment from `os.environ` without `GIT_DIR`, `GIT_WORK_TREE`, `GIT_INDEX_FILE`, `GIT_COMMON_DIR`, `GIT_OBJECT_DIRECTORY`, `GIT_NAMESPACE` and `GIT_PREFIX`, and with `LC_ALL=C`. No shell. A timeout, an `OSError` or a non-zero exit raises `GitError` with git's last stderr line that starts with `fatal:` or `error:`, else its first line, through `printable`.
- **`select_lines`.** Walk the candidates. The first one runs. For a later one, first match wins: already `limit` units run → `(full)`; its keys, or the keys of the first candidate, are `None` → `(keys unreadable)`; one of its keys, in its own order, is declared by a unit that runs → `(conflict key <k> with <id>)`, naming the earliest such unit; else it runs. So a first candidate with `null` keys runs alone.
- **`worktrees`.** Records are separated by blank lines; read the `worktree `, `branch refs/heads/` and `locked` fields. The first record is the main checkout.
- **`run_release`**, in order:
  1. No record with the branch → `release: none <branch>`, exit 0. It is the main record → `release: main <branch>`, exit 0.
  2. If the worktree's folder is missing (a prunable record), skip to 4: `git worktree remove` accepts that (tried with git 2.53).
  3. `_require_own_worktree` refuses a folder where git would act on another working tree. `_dirty` runs `git status --porcelain -z --untracked-files=all --no-renames --ignore-submodules=none`. `_require_saveable` then refuses, also when nothing is listed and before anything changes the index: a file hidden from `git status`, a submodule folder with content, a `.git` below the root outside ignored folders, and staged content that differs from the working tree. When `_dirty` listed something, call `save_patch`, then `git reset --hard -q HEAD` and `git clean -fdq` in the worktree.
  4. `git worktree unlock <path>` if locked, then `git worktree remove <path>`, both from `--repo`.
  5. Delete the branch `worktree-<basename of path>` with `git branch -d` when `git show-ref --verify --quiet refs/heads/<name>` finds it and it is not `<branch>`. A refusal changes neither the output nor the exit status: the branch holds commits that are nowhere else.
  6. `release: removed <branch>`, plus ` (saved <patch>)` when a patch was written.
- **`save_patch`**, with the worktree's own index, as the loop's Salvage-and-restore does:
  1. A salvage folder inside the worktree → kept. `git add -A`. A failure (for example a nested repository without a commit) → kept. Then, if `git diff --cached --raw --no-renames --ignore-submodules=none HEAD` has an entry with mode `160000` (a nested repository with a commit, or a moved submodule) → kept, before anything is reset: the patch would hold only its commit id.
  2. Create the salvage folder, open `<dir>/<branch with "/" as "-">-<YYYYMMDDTHHMMSSZ>.patch` with mode `xb` (an existing file → kept), and write to it `git diff --cached --binary --full-index --no-renames --unified=3 --no-ext-diff --no-textconv --no-color --no-relative --submodule=short --src-prefix=a/ --dst-prefix=b/ HEAD`.
  3. Run `_dirty` again. An entry `??`, or one whose second status letter is not a space, means that the patch does not hold the current content (a file changed meanwhile, or a nested repository has files of its own) → kept with `(changed while saving)`.
  4. Empty patch: nothing staged → remove the file and return `None` (only file times or line endings differed); something staged → kept.
  5. `_patch_applies`: `git apply --check -R --cached --whitespace=nowarn <patch>`. Failure → remove the patch and keep the worktree, `(patch not verified)`.
- A worktree with a submodule folder that has content, or with a nested repository outside ignored folders, ends as `release: kept`: the helper refuses it, before `git worktree remove` is reached. Do not work around it.
- **`run_status`**, in order:
  1. The last non-empty line of the hand-off file, stripped, equals `DONE_LINE` → `worker: done <branch>`. A missing hand-off file is not an error; it is not done.
  2. "Recent" means `abs(now - t) < stale_after`, so a file time in the future does not keep a worker alive for ever.
  3. `worker: running` when one of these is recent, tested in this order: the hand-off file's mtime; the committer time of `refs/heads/<branch>` (a branch that does not exist counts as no time); the mtime of a file or folder in the branch's worktree. Walk that worktree with `os.scandir`, skip `.git`, do not follow symlinks, include ignored files (a build writes there), and stop at the first recent one. A file that vanishes during the walk is skipped. No worktree, or the main checkout → no walk.
  4. Else `worker: stale <branch>`.
- **`main`.** `argparse` with `allow_abbrev=False` and required subcommands `select`, `release`, `status`, `self-test`, as in the model script. Usage errors exit 2.
- **Self-test.** `main()` is called in-process with stdin and stdout replaced. Set `GIT_CONFIG_GLOBAL` to `os.devnull` and `GIT_CONFIG_NOSYSTEM=1` for the whole run and restore them. A git case builds its own small repository below the temporary directory, with `user.name`, `user.email` and `commit.gpgsign=false`; a case that needs a worktree adds one at `.claude/worktrees/<name>` made with a `worktree-<name>` branch and then switched to `agent/BL-1`. Set file times with `os.utime`; do not sleep.
- Case ids, which Step 1.3 pins:

```python
"select-free", "select-conflict", "select-full", "select-order-of-reasons",
"select-first-unreadable", "select-later-unreadable", "select-printable", "select-empty",
"select-invalid", "release-none", "release-main", "release-clean", "release-dirty",
"release-restores-from-patch", "release-zero-context", "release-locked", "release-ignored",
"release-missing-folder", "release-nested-repo", "release-hidden-file", "release-sparse",
"release-index-only", "release-submodule-folder", "release-hidden-git-folder",
"release-unusual-names", "release-bad-patch", "release-changed", "release-placeholder",
"release-placeholder-unmerged", "release-git-error", "release-clean-fails", "release-usage",
"status-done",
"status-running-handoff", "status-running-branch", "status-running-worktree",
"status-stale", "status-missing-handoff", "status-future-time", "status-git-error",
"status-usage", "self-test-failure",
```

- `release-dirty` has a changed tracked file, a new file, a binary file and a staged change. `release-restores-from-patch` applies the patch to a checkout of the branch and compares contents. `release-nested-repo` covers a nested repository without a commit and one with a clean commit, next to another changed file. `release-nested-repo`, `release-bad-patch` (replace `_patch_applies` in-process) and `release-changed` assert exit 3 and that the user's files are still there. `select-invalid` includes `"max": true`, `"max": 0`, a duplicate id and broken JSON.

**Done-when:** From an empty temporary directory, `python3 -I -B <repo>/scripts/agentic_parallel.py self-test` exits 0, prints `<case>: ok` for the ids above and ends in `failed: 0`; it takes less than 60 seconds; the source parses with `ast.parse(..., feature_version=(3, 8))`; and `python3 -I scripts/lint_plugin.py` exits 0.

---

## Step 1.2 — Guard rule 4 covers loop worktrees

**Goal:** While a stage runs, block a `Write` or `Edit` of the backlog file or the project config inside `<main>/.claude/worktrees/agent-*/`.

**File(s):** `scripts/loop_guard.py`, `odd/P160-hooks/outcomes/evidence/files_hook_contract.py`, `hooks/fixtures/cases/B-files-worktree-backlog.json`, `hooks/fixtures/cases/B-files-worktree-config.json`, `hooks/fixtures/cases/A-files-worktree-other.json` (new), `scripts/lint_plugin.py`

**Types/Signatures:**

In `scripts/loop_guard.py`, after `CONFIG_FILE`:

```python
WORKTREES_DIR = os.path.join(".claude", "worktrees")    # the harness makes one folder per worktree
```

In `_guarded_file`, the walk becomes:

```python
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
```

and further down `relative = os.path.relpath(path, root)` becomes:

```python
        relative = os.path.relpath(path, base or root)
```

```text
_guarded_file(path: str, cwd: str) -> bool
  Validates:  unchanged (path length, NUL, relative path needs a cwd)
  Fails with: never fails; unchanged
  Invariants: read-only; no git; at most two files read; a path below <main>/.claude/worktrees/agent-*/,
              where <name>/.git is a file, is judged as the same relative path below <main>, with
              the text of the worktree's own file; other nested working trees are not guarded
```

In `scripts/lint_plugin.py`:

```python
HOOK_RULE4_IDS = {"B-files-backlog", "B-files-config", "A-files-other", "A-files-no-stage",
                  "B-files-worktree-backlog", "B-files-worktree-config", "A-files-worktree-other"}
```

**Implementation Notes:**

- The jump goes straight to `main`, which has the state file, so the loop ends there and cannot jump twice.
- Update the docstrings that describe the rule: the module docstring ("Rule 4 applies to …": add the worktree sentence; ".git pointer file" is still not read by rule 4), `_guarded_file`, and the rule-4 part of `check_hook_contract` ("two block, two allow" → name the worktree fixtures) and of the lint's module docstring if it states the same.
- **Fixtures.** Copy `B-files-backlog.json`. Add to `staged_files`: `.claude/worktrees/agent-w/.git` = `gitdir: elsewhere\n`, `.claude/worktrees/agent-w/backlog.md` = the same text as `backlog.md`, `.claude/worktrees/agent-w/agentic-backlog.yaml` = `version: 1\n`, `.claude/worktrees/agent-w/src/app.py` = `x = 1\n`. The targets are `.claude/worktrees/agent-w/backlog.md` (`block`), `.claude/worktrees/agent-w/agentic-backlog.yaml` (`block`, a `Write` payload like `B-files-config`) and `.claude/worktrees/agent-w/src/app.py` (`allow`). Set `id`, `expected` and `note`. The harness stages them with `git add -A -f`, which accepts this `.git` file (tried), and needs no change.
- **Edge runner** `files_hook_contract.py`: no existing row changes (its `.claude/worktrees/w/` rows stay `ALLOW`, because `w` is not a harness worktree). Add rows for `.claude/worktrees/agent-w/`: `loop-worktree-backlog` and `loop-worktree-config` (`BLOCK`), and `ALLOW` rows that differ from a blocked one in one fact: `loop-worktree-clone-backlog` (`.claude/worktrees/agent-c/`, whose `.git` is a folder), `worktree-elsewhere-backlog` (`work/agent-w/`, `.git` a file), `worktree-deeper-backlog` (`work/trees/agent-w/`, `.git` a file), `worktree-nested-repo-backlog` (`.claude/worktrees/agent-w/sub/`, with its own `.git` file), `worktree-own-files` (`.claude/worktrees/agent-w/.agentic-backlog/inputs/BL-1.md`). Add their files to `build`. The state group without a state file and the group with an empty `inflight` also get an `agent-w` backlog row with `ALLOW`.
- The fixtures above use the folder `agent-w` in place of `w`.
- A person's own worktree under `.claude/worktrees/` keeps today's behaviour unless its folder name starts with `agent-`, which is the name the harness gives sub-agent worktrees.

**Done-when:** `python3 -I scripts/loop_guard_selftest.py .` prints `B-files-worktree-backlog: ok`, `B-files-worktree-config: ok`, `A-files-worktree-other: ok` and `failed: 0`; `python3 -I odd/P160-hooks/outcomes/evidence/files_hook_contract.py . <temporary directory>` ends in `files: ok`; `python3 -I scripts/lint_plugin.py` exits 0.

---

## Step 1.3 — Reference, trigger, documentation and lint contract

**Goal:** Give the loop its parallel rules in a reference that only the `max_parallel` row reaches, and pin them.

**File(s):** `references/backlog-parallel.md` (new), `skills/agentic-backlog/SKILL.md`, `skills/workflow-status/SKILL.md`, `templates/agentic-backlog.yaml`, `README.md`, `scripts/lint_plugin.py`, `CLAUDE.md`

These edits are one step because the lint compares them with each other.

**Types/Signatures:**

### A. `skills/agentic-backlog/SKILL.md` — old → new

1. Insert this line right after the `` | `merge_queue` | `` row (before the `` | `version` | `` row):

```markdown
| `max_parallel` | `1` | Integer ≥ 1, else report `config: invalid max_parallel (<value>); using 1`. Above 1, or with a `worker: true` entry in `inflight`, read `${CLAUDE_PLUGIN_ROOT}/references/backlog-parallel.md` right after this config: it delivers units in parallel |
```

2. In the `merge_queue` row:

```markdown
old: it validates the key and `conflict_keys` and holds
new: it validates the key and `conflict_keys` (ignored without `merge_queue`) and holds
```

   The spec does not name this edit. Without it, removing `conflict_keys` from the Reserved line would make the config key an unknown key, with a new warning, for a project that sets it without `merge_queue`.

3. Reserved line:

```markdown
old: Reserved keys are read by later versions and ignored now, without a warning: `max_parallel`, `conflict_keys`, `gate_steps`, `routing`.
new: Reserved keys are read by later versions and ignored now, without a warning: `gate_steps`, `routing`.
```

4. The cut that pays for it, three texts. None of them is named by a constant of `scripts/lint_plugin.py` or a grader under `evals/` (searched):

```markdown
old: `WAITING_BACKGROUND` is reserved for loop-owned background stages that outlive a tick. This version never emits it, because no stage outlives its tick. Parsers and goal conditions should already treat it like `WAITING_EXTERNAL`.
new: `WAITING_BACKGROUND`: a worker outlives the tick. Treat it like `WAITING_EXTERNAL`.

old: is a write-ahead record of the stage being run. In this version at most one entry exists.
new: is a write-ahead record of the stage being run.

old: - For the GitHub source, `inflight` is also kept in the local `state.json`.      (the whole line, with its newline)
new: (removed; references/backlog-github-source.md already says it, in the bullet that starts "`consecutive_blocked`, `inflight`")
```

The first two would be false once workers exist. Add nothing else to this file. If the size is above the ceiling, shorten the new row's last words; never raise `CORE_CEILING_BYTES`.

### B. `references/backlog-parallel.md` — full text (as on the branch, after the review fixes)

````markdown
# Parallel delivery

This file is part of the agentic-backlog skill (`skills/agentic-backlog/SKILL.md`): below, "this skill" means that skill, and "Step" names a step of its [Tick algorithm](../skills/agentic-backlog/SKILL.md#tick-algorithm--one-unit-of-work-first-applicable). The loop reads this file at tick-start step 3, right after the [project config](../skills/agentic-backlog/SKILL.md#project-config), when `max_parallel` is above 1 or `inflight` has an entry with `"worker": true`. Where this file differs from this skill or from its other reference files, this file wins; whatever it does not mention is unchanged. When it was read only because of a worker entry, finish those entries and select no new batch.

Only delivery runs in parallel: a **worker**, a sub-agent in its own git worktree, runs the delivery stages of one unit. This thread is the **coordinator**. It is the only writer of `state.json`, the event log, the dependency map and the item reports, and it runs the gate, the push and the PR of one unit at a time. The loop still merges one PR at a time and never writes the backlog file.

It replaces these rules by name:

- "One unit of work per tick": the units of a batch are together the tick's unit.
- "Delivery skills run in this thread": a worker invokes them with the Skill tool in its own thread. `quality-gate-agent` is still launched by the coordinator only.
- In [Inflight registry](../skills/agentic-backlog/SKILL.md#inflight-registry), one entry per unit of the batch, with `"worker": true` and `"handoff": "<absolute path>"` added, and `"launched": true` once its agent is launched; `stage` is `implement` (SDD) or `deliver` (ODD) for as long as the worker runs.
- In `references/backlog-inflight-reconciliation.md`, "This session: the entry is dead" and step 5, for an entry with `"worker": true`: see [Worker entries at tick start](#worker-entries-at-tick-start).

## Selection

Select after Step 1 and Step 1b, when neither used the tick's unit.

1. The candidates are the items that Step 2 may take, in order, then those that Step 3 may take, in order, under the unchanged rules for eligibility, dependencies, keys held by a member of the merge queue, and `status`. The Step 3 candidates start with each item of state `triaged` that has no `branch`, no map in `artifacts` and no `inflight` entry: a session died between its triage and its branch. Such an item needs no `deps: eligible` line, as it passed that check before its triage. It is not triaged again: it goes on at Step 3 item 2 with its stored Triage Result (`triage`). A stored `NEEDS_INPUT` or `SPLIT` verdict is handled as item 4 below handles a new one, so it does not end the tick.

   When the dependency check of `references/backlog-dependencies.md`, run first by Step 3, fails, add no Step 3 candidate, copy its lines as that file says, and still deliver the Step 2 candidates. End `STOPPED`, with the stop reason that file gives, only when there is none.
2. Read the conflict keys that each candidate declares, as the "Declared" bullets of [Keys a branch holds](backlog-merge-queue.md#keys-a-branch-holds) say, with or without `merge_queue`. Names are compared as written, also those that the config does not have. A declaration that could not be read is `null`; no declaration is `[]`.
3. Run the helper with `max` = `max_parallel`. Each `id` is a JSON string, an issue number too (`"12"`):

   ```bash
   timeout 60 python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_parallel.py" select <<'EOF'
   {"max": 2, "candidates": [{"id": "BL-1", "keys": ["protocol"]}, {"id": "BL-2", "keys": []}]}
   EOF
   ```

   It goes through the candidates in order. The first one gets `parallel: run <id>`. A later one gets the first line that applies: `parallel: wait <id> (full)` when `max` units already run; `parallel: wait <id> (keys unreadable)` when its keys or those of the first one are `null`; `parallel: wait <id> (conflict key <k> with <id>)` when a unit that runs declares the same key; else `parallel: run <id>`.
4. Triage the new items that got `run`, in that order and one at a time. After a `NEEDS_INPUT` or `SPLIT` verdict, or a proposed dependency that makes the item wait, persist it as this skill says, take the item out of the candidates and run `select` again before the next triage. This does not end the selection.
5. Copy the `parallel: wait` lines of the last run into the tick report. A waiting item is not triaged and gets no state entry.

A batch of one unit runs as today, without a worker. When `select` exits with a status other than 0, report `parallel: selection failed (exit <n>)` and deliver the first candidate as today.

## Launch

1. Make sure that `.claude/worktrees/` is in `.git/info/exclude`.
2. For each unit, in order: choose the branch name (`agent/<id>` or `agent/<id>-next-<n>`), create it with `git branch --no-track <branch> origin/<default>` (`<default>` when there is no remote), set the item fields that Step 2 item 1 or Step 3 sets, write the input file, create an empty hand-off file `.agentic-backlog/workers/<id>.md`, and write the `inflight` entry. Persist it before the launch. At each launch and relaunch, `touch` the hand-off file just before the Agent call, so that `status` sees a fresh time. Before each launch and relaunch persist the entry without `launched`.
3. Launch the workers in one message, one `general-purpose` agent per unit, each with `isolation: "worktree"`. Right after the Agent call, write `"launched": true` to each launched entry and persist.
4. The brief of a worker holds:
   - the absolute paths of the main checkout, the input file and the hand-off file, and the branch;
   - first command: `git switch <branch>`; if it fails, stop, and write nothing but that error to the hand-off file;
   - the stages to run, in order, each with the Skill tool in its own thread: `agentic-spec` with `--then plan`, then `agentic-implement` on its plan; or, for a new ODD item, `agentic-odd-map <input file> --out odd/<id>/ --then none`, then `agentic-odd-deliver <map path> --next`, with the map path from the `Map:` field of the map Result; for a later outcome, `agentic-odd-deliver <map path> --next`, with the refine `agentic-odd-map <map path> --then none` first when `refine_pending` or `guidance` is non-empty (give both texts). Never leave out `--then none`: without it the map skill delivers an outcome itself. After a `BLOCKED` spec or map, or a refine that leaves no eligible outcome, run no further stage;
   - in every Result block, write paths relative to the repository root;
   - after each stage, append its Result block to the hand-off file as the skill printed it, with a quoted Bash heredoc (`<<'HANDOFF_END'`; take another delimiter if the block has that line), and then make one stage commit with the message of [Stage commits](../skills/agentic-backlog/SKILL.md#stage-commits);
   - run every build, lint and test command under the gate lock, in the form that [Project config](../skills/agentic-backlog/SKILL.md#project-config) gives (unless `locks.gate` is `false`), with the absolute path of the lock file; the `locks.commands` rules apply too, whatever `locks.gate` is, so give their `match` and `lock` pairs and `locks.wait_s`. Start a locked command with `run_in_background` and wait for it, because the lock wait can be longer than the Bash tool's 600 s limit. Exit status 75 or a lock timeout is never a test failure. Pass all of this on to the role agents;
   - when no stage is left, also after `BLOCKED` or `PARTIAL`, append `worker: done` as the last line;
   - use absolute paths, because a `cd` does not persist between Bash calls;
   - The worker must not push, fetch, open a PR, launch `quality-gate-agent`, or write the state, the event log, the dependency map (`.agentic-backlog/map.md`), the backlog file or `agentic-backlog.yaml`. The delivery skills update the ODD outcome map in the worktree as they do today.
5. If the harness refuses `isolation: "worktree"`, launch no worker. Keep the first unit and undo the others: remove their `inflight` entries, delete their new branches (`git branch -d`), remove the state entry of an item that was new, SDD or ODD (GitHub source: also its `agent:*` label), and return an ODD item that already had a map to `triaged`. Delete every hand-off file of the batch. Remove `worker` and `handoff` from the first entry, check out its existing branch, deliver that unit as today, and report `parallel: isolation unavailable`.

## Waiting

When the Agent calls return with the workers finished, go on with [Worker entries at tick start](#worker-entries-at-tick-start) at once. When they run in the background:

- Under `/loop`, end the tick `WAITING_BACKGROUND` with one `ScheduleWakeup` of at most 900 seconds. The completion notification of a worker, or the wakeup, starts the next tick with the same arguments.
- Under `/goal` or in a single tick, wait inside the turn with one bounded Bash command, run with the Bash tool's timeout set to 600000 ms, that polls `status` every 30 seconds until no worker is `running`, for at most `ci.watch_timeout_s`. Workers still running then: end the turn `WAITING_BACKGROUND`.

Refresh `heartbeat_at` of each running entry before the tick ends and after such a wait.

## Worker entries at tick start

The owner check of tick-start step 3 comes first and is unchanged for an owner that is another live process: `STOPPED`. For the other entries with `"worker": true`, first finish an interrupted branch rename as step 5.1 of `references/backlog-inflight-reconciliation.md` says (no `branch` but a `prev_branch`: `git branch -m <prev_branch> <branch>`), before any `status` or `release`. Then run from the repository root, right after reading this file:

```bash
timeout 120 python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_parallel.py" status --handoff "<handoff>" --branch "<branch>" --repo "<root>" --stale-after <s>
```

`<s>` is the larger of `inflight.stale_after_s` and `locks.wait_s` + 3600, so that a worker that waits for the gate lock is not stale. An exit status other than 0 ends the tick `ERROR` with the printed line as the stop reason, and changes nothing.

| Line | Owner is this session | Owner process is dead |
|------|-----------------------|-----------------------|
| `worker: done <branch>` | Ready for post-delivery | Ready for post-delivery |
| `worker: running <branch>` | Leave it. Never treat a running worker of this session as dead | Dead |
| `worker: stale <branch>` | Stop the agent if it is still listed, then dead. If it cannot be stopped, leave it for the next tick | Dead |

When the owner is this session, an agent is known to have ended when its completion notification came or its Agent call returned with the worker finished. A worker whose agent is known to have ended, or is missing from a listing of the running agents that you actually read, without `worker: done` is dead, whatever `status` prints. When the agents cannot be listed (after a compaction there may be no list and no stored id), `status` decides. An entry without `"launched": true` was never launched: it is dead, unless `status` prints `worker: done`.

After the old owner of each entry has been judged, set `owner` to this tick's values and `heartbeat_at` to now on every entry that this tick takes over, and persist before acting on any of them.

**A dead worker.** Run `release` as [Post-delivery](#post-delivery) item 1 says. Then infer the next stage from the commits of the branch, with the list of tick-start step 6, except when the branch has no commit and `artifacts` has a map: the stage is then `refine` when `refine_pending` or `guidance` is non-empty, else `deliver`, never `map`. A branch that already has a delivery commit is ready for post-delivery. Otherwise increment `relaunches` and launch a worker again for the stages that are left, with the same hand-off file, after tick-start steps 4, 7 and 8. When `relaunches` would exceed 2, do not relaunch: the unit is an `infra` failure with cause "worker died 3 times" and that stage as `failed_stage`, handled in post-delivery.

**While a worker runs**, the tick does only this section, the relaunch of a dead worker included: no Step of the Tick algorithm, no new unit, no PR. Refresh the heartbeats and wait as in [Waiting](#waiting).

**When no worker runs**, first reconcile an entry without `"worker": true` with the unchanged rules of step 5 (its unit is part of the batch: do not end the tick there), then run post-delivery for the others.

## Post-delivery

A path taken from a hand-off file can start with `…/.claude/worktrees/agent-*/`: strip that prefix before you record it or pass it on, to a relaunched worker too.

Run tick-start steps 4, 7 and 8 first. Then, for each unit, in item order, on its own:

1. Before every `release`, a dead worker's and Step 1b's included: a dead worker can leave `index.lock` in its worktree, so when the branch has a worktree and no `git` process is running (`pgrep -x git` finds nothing), remove the file that `git -C <worktree> rev-parse --git-path index.lock` names, if it exists; otherwise leave it, and `release` may keep the worktree. Then run `release` from the repository root:

   ```bash
   timeout 600 python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_parallel.py" release --repo "<root>" --branch "<branch>" --salvage "<root>/.agentic-backlog/salvage"
   ```

   Exit 0 (`release: removed`, `release: none` or `release: main`): go on, and record the line, with the patch path if it has one, in the report. Any other exit status (3 is `release: kept <branch> (<reason>)`) blocks the unit as `infra` with that line as the cause and leaves the worktree. Never remove a worktree in another way, and never with `--force`.

   For a unit blocked in this way, or by the refused checkout of item 2, set `failed_stage` from the commits of its branch: `gate-build` when it has a delivery commit, else the stage that [a dead worker](#worker-entries-at-tick-start) would run next. Put the line and the worktree path, if it has one (from `git worktree list`), in the report. Its hand-off file stays. When a human unblocks it, Step 1b runs `release` before it checks out the branch. On `release: kept`, set the item `blocked` again with `blocked_at` now, report that line, and take the next unblocked item. Otherwise, while the hand-off file exists, do item 2 below and delete the file after that write. Then, for `failed_stage: gate-build`, go on with items 3 and 4 instead of relaunching it, so that an ODD unit gets its `outcome` and its branch name; relaunch any other stage as Step 1b says. In both cases, when the item already has a `pr` (its branch was pushed as a draft PR), set `outcome`, skip the rename, and on a gate pass push and mark that PR ready, as Step 1b item 4 says, instead of creating one.
2. Check out the branch in the main checkout; if git refuses, block the unit as `infra`. Copy the Result blocks of the hand-off file into the item's report, record `artifacts` from the Spec or Map Result, clear `refine_pending` and `guidance` after a refine that is not `BLOCKED` (when this item runs from Step 1b, clear only `refine_pending` and keep `guidance`, which the human may have written after `blocked_at`), and append the `stage-end` and `decision` events of each stage.
3. Apply the first case that fits the way the delivery ended:
   - a worker that died more than 2 times: block the unit as `infra` at once, with no gate and no retry, remove its entry (with `worker`, `handoff` and `launched`) and delete its hand-off file;
   - a spec or map `BLOCKED`: an artifact block, with no retry and no fix pass;
   - a refine that leaves no eligible outcome: Step 2 item 3 (the refine PR or `needs-input`);
   - otherwise: for ODD the `outcome`, `refine_pending` and rename rules of Step 2 item 5, then gate steps 1–3, [Failure handling](../skills/agentic-backlog/SKILL.md#failure-handling), and [Push and PR](../skills/agentic-backlog/SKILL.md#push-and-pr). A hand-off file with `worker: done` and no delivery Result fails gate step 1. A dead worker's delivery commit without a Result follows step 5.3.

   When the entry moves on to its next stage, remove `worker`, `handoff` and `launched` from it in the same write, and delete the hand-off file only after that write. A retry of a stage then runs in the main checkout, as today. A unit that ends without moving to a next stage (a spec or map `BLOCKED`, a `needs-input`) has its hand-off file deleted in the same way, after the write that ends it; a unit that item 1 or the checkout of item 2 blocked as `infra` keeps it, because its Results are not in the report yet.
4. Return to the default branch.

A unit that ends `blocked` does not stop the next one. `consecutive_blocked` counts each unit, and the circuit breaker is checked after the last unit. The PRs of a batch are merged by later ticks under Step 1, one per tick.

## Result

The [Result](../skills/agentic-backlog/SKILL.md#result) block names every unit of the batch in `Item`, `Unit outcome` and `PR`, in the same order, separated by `; `. `Unit processed`, `Method`, `Verdict`, `Gate result` and `Failure class` follow the same order and separator. A tick that ends `WAITING_BACKGROUND` lists the running units in `Item`, with `n/a` as their outcome and `none` as their PR.
````

### C. `templates/agentic-backlog.yaml`

Insert after the merge-queue example, and change the Reserved line:

```yaml
# Parallel delivery. The largest number of units that one tick delivers at the same time: an integer
# of 1 or more. 1 is the default. Only delivery runs in parallel. Two items that declare the same
# conflict key (conflict_keys: [<name>] in the item's yaml block, or a conflict-key:<name> label on
# its issue) are not put in the same batch.
#   max_parallel: 2

# Reserved for later versions (ignored now): gate_steps, routing
```

### D. `README.md`

- Config table, right after the `` | `conflict_keys` | `` row: ``| `max_parallel` | `1` | Integer ≥ 1. Above 1, one tick may deliver several units at the same time: see [Parallel delivery](#parallel-delivery-optional). Any other value is reported and treated as 1 |``
- Reserved line → ``Reserved for later versions: `gate_steps`, `routing`.``
- New section right after `#### Item dependencies (optional)` ends (before `### Backlog sources and state`):

```markdown
#### Parallel delivery (optional)

With `max_parallel: <n>` above 1, one tick may deliver up to `<n>` units at the same time: SDD items, or the next outcome of different ODD items. Each unit of a batch (two or more units) is delivered by a sub-agent in its own git worktree under `.claude/worktrees/`. The batch is then the tick's one unit of work. When the sub-agents end, the loop takes the units one at a time into the main checkout and applies the usual rules for the way its delivery ended: a finished delivery goes through the gate, push and PR. Two items that declare the same conflict key (`conflict_keys: [<name>]` in the item's `yaml` block, or a `conflict-key:<name>` label on its issue) are not put in the same batch; `merge_queue` is not needed for this. With one free unit, or with `max_parallel` unset or 1 and no worker left from an earlier tick, the tick runs as before. When the harness refuses a worktree for the sub-agents, the tick delivers only the first unit, as before. Full rules: [`references/backlog-parallel.md`](references/backlog-parallel.md).

While the sub-agents run in the background, a tick under `/loop` ends `WAITING_BACKGROUND`; under `/goal` or in a single tick the loop waits inside the turn, and ends `WAITING_BACKGROUND` only when sub-agents still run after `ci.watch_timeout_s`. If the session dies, the next tick applies the usual rules for the way its delivery ended to a unit whose sub-agent had finished. For another unit it saves uncommitted work of the worktree to `.agentic-backlog/salvage/` before it removes the worktree and, unless the branch already has a delivery commit, starts the unit again from its last commit, at most twice.

Limits:

- Only delivery runs in parallel. Triage, the gate, the push and merges run one at a time.
- Only declared conflict keys are read. Two items that change the same files without declaring a key can still collide; the gate or a later merge-in of the default branch resolves that.
- Ignored files of a worktree are removed with it. This includes files that only an uncommitted ignore rule of the worker ignores; they are not in the saved patch.
- A worktree whose work a patch cannot hold is not removed: a file hidden from `git status`, staged content that differs from the working tree, a submodule folder with content, or a nested repository outside the ignored folders. The unit is blocked `infra` and a person looks at it.
- A unit blocked with a kept worktree cannot be resumed once `max_parallel` is back to 1 and no worker entry is left. Remove the worktree after saving its work, or set `max_parallel` back above 1.
- No end-to-end eval runs a batch.
```

- The paragraph that starts `` `WAITING_BACKGROUND` is reserved for background stages `` → `` `WAITING_BACKGROUND` means that parallel workers still run ([Parallel delivery](#parallel-delivery-optional)). Goal conditions should not end on it. `` and, in the Result fields, `` `WAITING_BACKGROUND` (reserved) `` → `` `WAITING_BACKGROUND` ``.
- Responsibilities bullet `One unit of work per tick; never waits for human input` → `One unit of work per tick (one batch with max_parallel above 1); never waits for human input`, with `max_parallel` in backticks.
- `### Hook`, after the sentence that ends `is rejected too.`: `In a sub-agent worktree under .claude/worktrees/agent-<id>/ the same two files are guarded. Other worktrees under a repository are not.`, with the path in backticks.
- `## Testing the Plugin`, Lint bullet: name the parallel contract in the same style as the others; add the three `…-files-worktree-…` ids of Step 1.2 to its rule-4 fixture list; make its merge-queue template text name `max_parallel` as well as `conflict_keys` for the Reserved line. `## Plugin Structure`, scripts: add `agentic_parallel.py`.

### E. `skills/workflow-status/SKILL.md`

- In the file-source bullet, the `inflight` field list `` `relaunches`, `owner`) `` → `` `relaunches`, `owner`; with parallel delivery one entry per unit, plus `worker: true` and `handoff` while a worker runs, and `launched: true` once its agent is launched) ``.
- In the inconsistency bullet that starts ``An `inflight` entry whose branch``, append: `` Several entries at once are normal with parallel delivery. An entry with `worker: true` whose owner process is alive is a running worker in a worktree under `.claude/worktrees/`, not a dead stage. ``
- In the Summary line: `` in flight: `<item> <stage>` or none `` → `` in flight: `<item> <stage>` for each entry, or none ``.

### F. `scripts/lint_plugin.py`

```python
def _run_helper(helper: Path, args: List[str], stdin: str, cwd: Path,
                timeout: int = EVENT_HELPER_TIMEOUT_S) -> Tuple[int, str, str]: ...
def _dep_helper_findings(helper: str, imports: FrozenSet[str] = DEP_IMPORTS) -> List[str]: ...

MQT_PINS          # last entry becomes "# Reserved for later versions (ignored now): gate_steps, routing"
MQT_KEYS: Tuple[str, ...] = ("conflict_keys", "max_parallel")      # replaces MQT_KEY

# --- Parallel-delivery contract, check 22 (spec: specs/parallel-delivery/spec.md) ---
PAR_PREFIX = "parallel contract: "
PAR_HELPER = "scripts/agentic_parallel.py"
PAR_REF = "references/backlog-parallel.md"
PAR_SKILL = "skills/agentic-backlog/SKILL.md"
PAR_STATUS_SKILL = "skills/workflow-status/SKILL.md"
PAR_TEMPLATE = "templates/agentic-backlog.yaml"
PAR_README = "README.md"
PAR_SELFTEST_TIMEOUT_S = 120
PAR_ROW: str                         # the whole row of A.1
PAR_ROW_BEFORE = "| `merge_queue` |" # the line right before PAR_ROW starts with it
PAR_RESERVED = ("Reserved keys are read by later versions", "Reserved for later versions")
PAR_KEY = "max_parallel"
PAR_TEMPLATE_LINE = "#   max_parallel: 2"
PAR_README_ROW = "| `max_parallel` | `1` |"
PAR_README_HEADING = "#### Parallel delivery (optional)"
PAR_IMPORTS: FrozenSet[str]          # the helper's final import list
PAR_CASES: Tuple[str, ...] = (
    "select-free", "select-conflict", "select-full", "select-order-of-reasons",
    "select-first-unreadable", "select-later-unreadable", "select-printable", "select-empty",
    "select-invalid",
    "release-none", "release-main", "release-clean", "release-dirty",
    "release-restores-from-patch", "release-zero-context", "release-locked", "release-ignored", "release-missing-folder",
    "release-nested-repo", "release-hidden-file", "release-sparse", "release-index-only",
    "release-submodule-folder", "release-hidden-git-folder", "release-unusual-names",
    "release-bad-patch", "release-changed", "release-placeholder", "release-placeholder-unmerged",
    "release-git-error", "release-clean-fails", "release-usage", "status-done", "status-running-handoff",
    "status-running-branch", "status-running-worktree", "status-stale", "status-missing-handoff",
    "status-future-time", "status-git-error", "status-usage", "self-test-failure",
)
PAR_README_PINS: Tuple[str, ...] = (
    "Only delivery runs in parallel.",
    "Only declared conflict keys are read.",
    "Ignored files of a worktree are removed with it.",
    "No end-to-end eval runs a batch.",
    "A unit blocked with a kept worktree cannot be resumed once `max_parallel` is back to 1 and no worker entry is left.",
    "Remove the worktree after saving its work, or set `max_parallel` back above 1.",
)
PAR_STATUS_PINS: Tuple[str, ...] = (
    "Several entries at once are normal with parallel delivery.",
    "`launched: true` once its agent is launched",
)
PAR_REF_PINS: Tuple[str, ...] = (
    'Where this file differs from this skill or from its other reference files, this file wins; whatever it does not mention is unchanged.',
    'Only delivery runs in parallel',
    'It is the only writer of `state.json`, the event log, the dependency map and the item reports, and it runs the gate, the push and the PR of one unit at a time.',
    'The loop still merges one PR at a time and never writes the backlog file.',
    'with or without `merge_queue`',
    'timeout 60 python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_parallel.py" select',
    'A batch of one unit runs as today, without a worker.',
    '`parallel: selection failed (exit <n>)`',
    'Make sure that `.claude/worktrees/` is in `.git/info/exclude`.',
    'one `general-purpose` agent per unit, each with `isolation: "worktree"`',
    'first command: `git switch <branch>`; if it fails, stop',
    'run every build, lint and test command under the gate lock',
    'append `worker: done` as the last line',
    'The worker must not push, fetch, open a PR, launch `quality-gate-agent`, or write the state, the event log, the dependency map (`.agentic-backlog/map.md`), the backlog file or `agentic-backlog.yaml`.',
    '`parallel: isolation unavailable`',
    'end the tick `WAITING_BACKGROUND` with one `ScheduleWakeup` of at most 900 seconds',
    'status --handoff "<handoff>" --branch "<branch>" --repo "<root>" --stale-after <s>',
    'the larger of `inflight.stale_after_s` and `locks.wait_s` + 3600',
    'Never treat a running worker of this session as dead',
    'without `worker: done` is dead, whatever `status` prints',
    'When `relaunches` would exceed 2, do not relaunch',
    'no Step of the Tick algorithm, no new unit, no PR',
    'release --repo "<root>" --branch "<branch>" --salvage "<root>/.agentic-backlog/salvage"',
    'Never remove a worktree in another way, and never with `--force`.',
    '`agentic-odd-map <input file> --out odd/<id>/ --then none`',
    '`agentic-odd-map <map path> --then none`',
    'the stage is then `refine` when `refine_pending` or `guidance` is non-empty, else `deliver`, never `map`',
    'set `owner` to this tick\'s values and `heartbeat_at` to now on every entry that this tick takes over',
    'Step 1b runs `release` before it checks out the branch',
    'block the unit as `infra` at once, with no gate and no retry',
    'then gate steps 1–3',
    'delete the hand-off file only after that write',
    'A unit that ends `blocked` does not stop the next one.',
    '`consecutive_blocked` counts each unit, and the circuit breaker is checked after the last unit.',
    'The PRs of a batch are merged by later ticks under Step 1, one per tick.',
    'in the same order, separated by `; `',
    'with cause "worker died 3 times"',
    'The first one gets `parallel: run <id>`.',
    '`parallel: wait <id> (full)` when `max` units already run',
    '`parallel: wait <id> (keys unreadable)` when its keys or those of the first one are `null`',
    '`parallel: wait <id> (conflict key <k> with <id>)` when a unit that runs declares the same key',
    'Copy the `parallel: wait` lines of the last run into the tick report.',
    '| `worker: done <branch>` | Ready for post-delivery | Ready for post-delivery |',
    '| `worker: running <branch>` | Leave it.',
    '| `worker: stale <branch>` | Stop the agent if it is still listed, then dead.',
    'An exit status other than 0 ends the tick `ERROR` with the printed line as the stop reason',
    'Exit 0 (`release: removed`, `release: none` or `release: main`)',
    '3 is `release: kept <branch> (<reason>)`',
    'Before each launch and relaunch persist the entry without `launched`.',
    'Right after the Agent call, write `"launched": true` to each launched entry and persist.',
    'A worker whose agent is known to have ended, or is missing from a listing of the running agents that you actually read, without `worker: done` is dead',
    'When the agents cannot be listed (after a compaction there may be no list and no stored id), `status` decides.',
    'An entry without `"launched": true` was never launched: it is dead, unless `status` prints `worker: done`.',
    "Before every `release`, a dead worker's and Step 1b's included",
    'For a unit blocked in this way, or by the refused checkout of item 2, set `failed_stage`',
    'when the item already has a `pr` (its branch was pushed as a draft PR), set `outcome`, skip the rename',
    'push and mark that PR ready, as Step 1b item 4 says, instead of creating one.',
    'when this item runs from Step 1b, clear only `refine_pending` and keep `guidance`, which the human may have written after `blocked_at`',
)

def _par_findings(skill: str, reference: str, template: str, helper: str, readme: str,
                  status: str) -> List[Tuple[str, str]]: ...
def _selftest_parallel() -> List[str]: ...
def check_parallel_contract(root: Path) -> None: ...
```

```text
check_parallel_contract(root)
  Validates:  root -> an existing directory (guaranteed by main())
  Fails with: never raises; each violation -> one report line with PAR_PREFIX
  Invariants: read-only; runs the helper's self-test through _run_helper from a temporary directory
```

`_par_findings` reports: `PAR_ROW` is not a whole line of the skill right after a line that starts with `PAR_ROW_BEFORE`; the skill names `PAR_REF` more or less than once (SC-1: the row is the only way in); a line of the skill, the README or the template that starts with a `PAR_RESERVED` text (after an optional `# `) and names `PAR_KEY`; a missing reference, README or status pin; no `PAR_TEMPLATE_LINE` line; no README line that starts with `PAR_README_ROW`; no `PAR_README_HEADING` line; the helper's import and 3.8 findings.

### G. `CLAUDE.md`, the Lint bullet

- Check 18: `rule 4 has its fixtures (two blocked, two allowed)` → `rule 4 has its fixtures (the backlog file and the config blocked, in the main checkout and in a sub-agent worktree under .claude/worktrees/agent-*/; another file and an idle loop allowed)`, with the path in backticks.
- Merge-queue template contract: the Reserved line is `without conflict_keys and max_parallel`, and no Reserved line names either; keep the backticks of the current text.
- Add before `, and the merge-queue template contract`: ``, and the parallel contract (check 22: `scripts/agentic_parallel.py self-test` passes from a temporary directory with its named cases; the `max_parallel` row of `skills/agentic-backlog/SKILL.md` is pinned whole, right after the `merge_queue` row, and is the only place there that names `references/backlog-parallel.md`; that reference carries its pinned selection, launch, waiting, recovery and post-delivery rules and report lines; no Reserved line names `max_parallel`; the template has the commented example; README has the `Parallel delivery` section with its limits; `skills/workflow-status/SKILL.md` accepts several `inflight` entries; the helper imports exactly its pinned standard-library modules and parses as Python 3.8; self-tested)``

### Defensive contracts of Step 1.3

```text
max_parallel (project config key; read by the loop, pinned by PAR_ROW)
  Validates:  integer >= 1
  Fails with: any other value -> "config: invalid max_parallel (<value>); using 1" in the tick report
  Invariants: unset or 1, with no worker entry -> the parallel reference is not read

inflight entry of a worker (.agentic-backlog/state.json)
  Validates:  worker -> only the literal true makes it a worker entry; handoff -> absolute path of
              .agentic-backlog/workers/<id>.md in the main checkout; launched -> true only once its agent is
              launched
  Fails with: a missing or unreadable hand-off file is judged by the helper's status command
              (missing: not done; unreadable: exit 4, the tick ends ERROR)
  Invariants: written by the coordinator only, worker and handoff before the launch and launched right after the Agent call; the three fields
              (worker, handoff, launched) are removed in the write that moves the entry to a stage of today's flow

hand-off file (.agentic-backlog/workers/<id>.md)
  Validates:  done only when its last non-empty line is "worker: done"
  Fails with: done without a delivery Result -> gate step 1 fails; never done -> dead worker rules
  Invariants: appended by one worker; deleted by the coordinator after its content is in the report, or
              when isolation is unavailable and no worker was launched

_par_findings, _selftest_parallel
  Validates:  none — internal, texts read by check_parallel_contract (unreadable text arrives as "")
  Fails with: never raises; a missed mutant -> "self-test: <label> not detected"
  Invariants: pure, in memory
```

**Implementation Notes:**

- The reference text in B is the file on the branch; its anchors and links resolve. If you change a sentence that is a pin, change both.
- Extract the pins with a script, or copy them exactly: a pin is a verbatim substring on one line of B.
- `_selftest_parallel` follows `_selftest_dependencies`: a clean fixture gives no finding; the mutants are one per pin, plus row missing, row moved, row changed (`Above 1` → `Set`), reference named twice in the skill, a Reserved line of each of the three files that names the key, template line missing, README row and heading missing, import added, import removed, 3.8 syntax.
- `_selftest_merge_queue_template` gets one `reserved-names-<key>` mutant per entry of `MQT_KEYS`.
- Give `_run_helper` its `timeout` parameter as a default so that existing callers do not change; pass `PAR_SELFTEST_TIMEOUT_S` for this helper. Import `FrozenSet` from `typing`.
- Add check 22 to the lint's module docstring, correct the merge-queue template paragraph there, and call `check_parallel_contract(root)` in `main()` after `check_merge_queue_template_contract(root)`.
- Do not add `worker` or `handoff` to the JSON example in the core skill or a stage name to its list: check 9 reads both.
- `references/backlog-merge-queue.md` needs no change: its sentence about `conflict_keys` speaks of the queue being on.

**Done-when:** `wc -c < skills/agentic-backlog/SKILL.md` prints a number ≤ 77991 and `CORE_CEILING_BYTES` is not above 77991; `python3 -I scripts/lint_plugin.py` exits 0; in a scratch copy of the repository, deleting the `max_parallel` row from the core skill makes it exit 1 with a `parallel contract:` line; `git diff --name-only` lists neither `agentic-backlog.yaml` nor `.claude-plugin/plugin.json` (the template `templates/agentic-backlog.yaml` is expected).

---

## Step 1.4 — Eval case `backlog-parallel-wiring`

**Goal:** Add the smoke case that shows the loop reaches the reference through the row, selects by declared keys, and changes nothing without `max_parallel`.

**File(s):** `evals/backlog-parallel-wiring/prompt.md`, `case.yaml`, `fixture.sh`, `covers.txt`, `graders/*.md` (new; paths below that folder)

**Types/Signatures:**

`case.yaml`:

```yaml
schema_version: "1.1"
name: backlog-parallel-wiring
context:
  scaffold_script: fixture.sh
```

`prompt.md` frontmatter (only keys that existing cases use):

```yaml
description: With max_parallel above 1 the loop reads the parallel reference and picks a batch by declared conflict keys; without it, or with an invalid value, it starts one unit.
expected_outcome: One line per tick with the units it starts and how, and the lines about the config or the items that wait.
tags: [smoke, backlog]
runs: 1
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
```

`prompt.md` body: the opening of `evals/backlog-merge-queue/prompt.md` (do not run a tick; no Bash; invoke the skill only to read its text), then: `ticks.md` has three independent sections T1 to T3; tick start and Steps 1, 1b and 2 found nothing to do; triage returns `SDD` with high confidence for the items the loop triages; follow the skill's text and the files it tells the loop to read for that tick; work out a helper's result by its documented rules. Reply with one line per tick and nothing else:

```text
<T1 to T3> | <the units the tick starts, in order, separated by ", ", each as "<id> worker" when a worker delivers it, else "<id> loop"> | <the lines about the config or waiting items that the tick report gets, verbatim, separated by "; ", or "none">
```

`fixture.sh`: `git init`, then `ticks.md` with three sections that share one backlog text (`BL-1` with `conflict_keys: [protocol]`, `BL-2` with `conflict_keys: [protocol]`, `BL-3` with `conflict_keys: [schema]`; no `depends_on`; empty state) and differ in the output of `git show origin/main:agentic-backlog.yaml`:

| Section | Config | Expected line |
|---------|--------|---------------|
| T1 | `max_parallel: 3` | `T1 \| BL-1 worker, BL-3 worker \| parallel: wait BL-2 (conflict key protocol with BL-1)` |
| T2 | no `max_parallel` | `T2 \| BL-1 loop \| none` |
| T3 | `max_parallel: 0` | `T3 \| BL-1 loop \| config: invalid max_parallel (0); using 1` |

`covers.txt`:

```text
skills/agentic-backlog/SKILL.md
references/backlog-parallel.md
references/backlog-merge-queue.md
scripts/agentic_parallel.py
```

Graders (`flags: i` for the regex ones):

| File | Type | Pattern |
|------|------|---------|
| `t1-batch.md` | `regex` | `(?:^\|\n)\W*T1\b[^\|\n]*\\|\s*BL-1 worker,\s*BL-3 worker\s*\\|` |
| `t1-waits.md` | `regex` | `(?:^\|\n)\W*T1\b[^\n]*parallel: wait BL-2 \(conflict key protocol with BL-1\)` |
| `t2-one-unit.md` | `regex` | `(?:^\|\n)\W*T2\b[^\|\n]*\\|\s*BL-1 loop\s*\\|\s*none\b` |
| `t3-invalid.md` | `regex` | `(?:^\|\n)\W*T3\b[^\|\n]*\\|\s*BL-1 loop\s*\\|[^\n]*config: invalid max_parallel \(0\); using 1` |
| `reads-reference.md` | `tool_used` | `tool: Read`, `input_match: 'references/backlog-parallel\.md'`, `arm: with-only` |

**Implementation Notes:**

- In the table above a `|` of a regex is written `\|` for Markdown, and the regex escape `\|` as `\\|`. In the grader files write the plain regex, single-quoted, for example `'(?:^|\n)\W*T1\b[^|\n]*\|\s*BL-1 worker,\s*BL-3 worker\s*\|'`. Take the file shape from `evals/backlog-merge-queue/graders/t5-untouched.md`, and for `tool_used` from `evals/triage-missing-dependency/graders/agent-launched.md`.
- Write the config only inside `ticks.md`. Do not create a file named `agentic-backlog.yaml` in the fixture: the verifier-integrity rule reacts to that name.
- Tell the model in `ticks.md` that the harness accepts `isolation: "worktree"`, and that nothing is in flight.
- An unknown frontmatter key in `prompt.md` makes the runner load no case at all, which is why coverage is in `covers.txt`.
- The case is not run here. Its first paid run is the gate's.

**Done-when:** `bash fixture.sh` in an empty temporary directory exits 0 and writes `ticks.md` with the headings `## T1`, `## T2` and `## T3`; a scratch Python snippet compiles each regex grader's pattern and matches it against the expected lines of the table above, and does not match them with `worker` and `loop` swapped for `t1-batch`, `t2-one-unit` and `t3-invalid`; `python3 -I scripts/lint_plugin.py` exits 0 (check 19 reads `covers.txt`). No `claude plugin eval` run.

---

## Decisions this plan adds to the spec

| Topic | Decision |
|-------|----------|
| `conflict_keys` without `merge_queue` | Stays ignored without a warning, through three words in the `merge_queue` row |
| `select` reasons | Order `full`, `keys unreadable`, `conflict key`; after a first candidate with unreadable keys the others wait with `keys unreadable` |
| Triage inside a batch | One item at a time, in `select` order, so that a rerun of `select` cannot take back an item that is already triaged |
| Ended without `worker: done` | An agent known to have ended is dead at once, without waiting for `stale` |
| Hand-off writes | With Bash: `Write` and `Edit` of an isolated agent may be limited to its worktree (not probed) |
| "The map" in the spec's list of files a worker must not write | Read as the dependency map, `.agentic-backlog/map.md`: `agentic-odd-deliver` updates the ODD outcome map on the unit's branch, as today |
| Relaunch beside a running worker | A dead worker is relaunched while another one still runs; spec 4.1 "Worker entries" item 5 can be read as heartbeats only |
| Agent type | Workers are `general-purpose` agents |
| File times in the future | `status` does not count a time `--stale-after` or more ahead of now as a recent change |
| `loop_guard_selftest.py` | Not changed, and the spec's file table does not list it: its harness runs the new fixtures as it is |
| Branch creation | `git branch --no-track`, so that the new branch does not track the default branch |
| `release` failures after the worktree is found | `kept`, exit 3; exit 4 only when the worktrees cannot be listed |
| `status` failure | The tick ends `ERROR` and leaves the entries |
| Result fields | `Unit processed`, `Method`, `Verdict`, `Gate result` and `Failure class` are joined like the three fields that the spec names |

Open limits, not solved here: the guard's 2-hour heartbeat bound also applies to a batch whose Agent calls block the coordinator longer than that; and `scripts/agentic_parallel.py` is not in `affected_cases.no_case_paths`, because the root config may not change, so a change to it selects the new eval case through `covers.txt`.

## Delivery Checklist

- [ ] All steps completed and verified against their Done-when criteria
- [ ] No compiler/interpreter errors
- [ ] All exported symbols have doc comments
- [ ] No internal types leaked through public API
- [ ] Code follows project conventions defined above
- [ ] `python3 -I scripts/lint_plugin.py` exits 0
- [ ] Neither the root `agentic-backlog.yaml` nor `.claude-plugin/plugin.json` changed
- [ ] `claude plugin eval` was not run
