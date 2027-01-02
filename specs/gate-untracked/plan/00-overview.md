# Implementation Plan — Untracked Python bytecode does not block the gate

Governing spec: `specs/gate-untracked/spec.md` ("the spec" below). Complexity: simple, one file, sequential.

## Execution Order

```
Step 1.1 (gate script) -> Step 1.2 (lint pins) -> Step 1.3 (text files)
```

## Phases

| Phase | File | Type | Description |
|-------|------|------|-------------|
| 1 | `00-overview.md` | Sequential | Steps 1.1 to 1.3 |

## Dependencies Graph

```
1.1 <- 1.2   the lint requires the new self-test case to pass
1.1 <- 1.3   the texts describe the new behaviour
```

## Conventions

- All content in English. No home-directory path and no private name in a committed file.
- `scripts/agentic_gate.py`: standard library only, Python >= 3.8, no new import (the lint pins the import list). Every function, self-test cases included, has the docstring lines `Validates:`, `Fails with:` and `Invariants:`.
- Do not edit `skills/agentic-backlog/SKILL.md`. The only edit of `references/backlog-quality-gate.md` removes "(the tree is clean)" from its exit 3 row (spec 1.1).
- Run Python with `-B`; leave no `__pycache__` behind.
- Run every build, lint and test command from the repository root, in the background, under the gate lock:

  ```bash
  CMD='python3 -I -B scripts/agentic_gate.py self-test'
  flock -E 75 -w 1800 "$(git rev-parse --git-common-dir)/agentic-backlog/locks/gate.lock" bash -o pipefail -c "$CMD"
  ```

  The second command is `CMD='python3 -I -B scripts/lint_plugin.py'`. Exit 75 is a lock timeout, not a test failure: run it again.
- Never push. Commits belong to the caller.

---

## Step 1.1 — Exclude build caches and report a dirty tree as a verdict

**Goal:** `run` tolerates untracked build caches and ends with `code_failure` on any other dirty tree.

**File(s):** `scripts/agentic_gate.py`

**Types/Signatures:**

```python
BUILD_CACHE_PATTERN: bytes     # the pattern of spec 2
DIRTY_ENTRIES_MAX = 20         # spec 3.3

def refuse_merge() -> None: ...
def exclude_build_cache() -> None: ...
def require_clean_tree() -> None: ...      # existing name, new failure
def _case_f19_build_cache(tmp: str) -> None: ...
def _case_f19_dirty_tree(tmp: str) -> None: ...    # existing, rewritten
```

```text
refuse_merge
  Validates:  none — internal
  Fails with: GateError when a merge is in progress (message unchanged) or git fails
  Invariants: read-only
exclude_build_cache
  Validates:  none — internal
  Fails with: GateError when git cannot name the exclude file; an OSError on that file or its folder is ignored
  Invariants: only appends; a file that already has the line is not changed
require_clean_tree
  Validates:  none — internal
  Fails with: Stop(code_failure) with the reason of spec 3.3 and an empty decided_by; GateError when git fails
  Invariants: changes no file
_case_f19_build_cache, _case_f19_dirty_tree
  Validates:  none — internal
  Fails with: AssertionError, OSError
  Invariants: writes only inside `tmp`
run (command line unchanged)
  Validates:  as today
  Fails with: as today, except that a dirty tree is a verdict (exit 1), not exit 4
  Invariants: a dirty tree ends the run before the catch-up merge and before any project command
```

**Implementation Notes:**
- Order in `run`: root check, `refuse_merge`, `exclude_build_cache`, fetch, base and config, `Gate`, then `require_clean_tree` as the first call inside the existing `try`, before `catch_up`. The existing `except Stop` writes the verdict. So a bad config with a dirty tree is exit 3, and a failed fetch stays exit 4.
- `check_commands` calls none of the three functions.
- Exclude file:
  - Take the path from git (spec 4.1 item 2), never a literal `.git/` path: in a worktree `.git` is a file. Remove only the final newline of git's output.
  - Read and write bytes, so that a non-UTF-8 file is no error. Compare whole lines split at `\n`.
  - Append in place, in one write; add a newline first when the content is not empty and lacks a final one. Do not replace the file through a temporary one: that would overwrite a read-only file (EC-9).
  - Create the folder when absent. The ignored `OSError` has a comment with its reason: the tree check decides.
- Status call: keep the current options and pathspecs and add `--no-renames` (spec 8.1). Decode with `_nul`; `run` already passes the reason through `one_line`.
- Update the docstrings of the module and of `run` where they describe the writes and the exits.
- `f19-build-cache` is new: register it in `_CASES` right after `f19-dirty-tree`. It covers the cases that spec 4.2 assigns to it. For EC-9, probe whether the user can write a read-only file and skip only that part if so.
- `f19-dirty-tree` asserts exit 4 today; rewrite it for the cases of spec 4.2 and these:
  - an untracked source file and a modified tracked file, also with `status.showUntrackedFiles` set to `no`: `code_failure`, exit 1, empty `decided_by`, the path in the reason, no command ran;
  - 20 entries give no suffix, and 21 entries give the suffix for one more;
  - a dirty tree on a branch behind the default branch: `HEAD` does not move and no merge starts;
  - a change under `.agentic-backlog/` is not dirty;
  - a merge in progress is still exit 4, with no verdict file.
- EC-3 fixture: commit the tracked `.pyc` before the first `run`; after it, `git add -A` skips the file.

**Done-when:** the self-test exits 0, its output has `f19-build-cache: ok` and `f19-dirty-tree: ok`, and its last line ends with `failed: 0`.

---

## Step 1.2 — Pin the new case and the handoff rule

**Goal:** the lint fails when the new case or the loop's handling of an empty `decided_by` disappears.

**File(s):** `scripts/lint_plugin.py`

**Types/Signatures:**

```python
GS_CASES: Tuple[str, ...]        # add "f19-build-cache" right after "f19-dirty-tree"
GS_LOOP_RULES: Tuple[str, ...]   # add the reference line that spec 3.1 names
```

```text
GS_CASES, GS_LOOP_RULES
  Validates:  none — internal constants
  Fails with: an absent case or rule -> one lint finding, through the existing functions
  Invariants: every entry is checked on each lint run
```

**Pinned by:** `_gs_rule_findings` in `scripts/lint_plugin.py`; the rule on what the fix agent gets when no command decided.

**Implementation Notes:**
- The sentence is already in `references/backlog-quality-gate.md`; copy it from there exactly.
- The check's own self-test iterates both tuples, so it needs no change.

**Done-when:** the lint exits 0.

---

## Step 1.3 — Update the texts that state the old behaviour

**Goal:** no shipped text says that a dirty tree is exit 4 or that `run` writes nothing outside its own files.

**File(s):** `specs/gate-script/spec.md`, `references/usage-log.md`, `references/backlog-quality-gate.md`, `README.md`

**Types/Signatures:** N/A — text only, no exposed symbol.

**Text rules:**
- `specs/gate-script/spec.md`
  - Section 4.1 gives the order of spec 4.1: merge in progress (exit 4), exclude line, fetch and config, then the dirty tree as `code_failure` before the catch-up.
  - Row F-19 gives exit 3 for the config syntax and `code_failure` for the dirty tree.
  - Row D-3 says that `run` also appends one line to git's exclude file, and that this is not a git command.
  - The `infra` and exit tables do not contradict these rules.
- `references/backlog-quality-gate.md`, exit 3 row
  - The row no longer says that the tree is clean: a bad config with a dirty tree is exit 3.
- `references/usage-log.md`, `verifier` row of Gate causes
  - The gate path names the dirty tree next to the verifier-integrity failure. The reason, class and event cells do not change.
- `README.md`, step 2 of the quality gate
  - `run` adds the pattern to the repository's git exclude file, where it stays, so that untracked bytecode does not fail the gate.
  - Any other uncommitted change outside `.agentic-backlog/` that git does not ignore is a `code_failure` whose reason names the paths, before any project command.
  - A merge in progress is still an infrastructure failure.
- `README.md`, gate-script contract in the lint description
  - The list of pinned loop rules includes the handoff with an empty `decided_by`.

**Implementation Notes:**
- Do not change the README or skill texts about the clean tree at tick start: that check stays (spec Appendix B, question 2).

**Done-when:** the lint exits 0; each text rule can be confirmed by reading its place; `grep -n "exit 3; exit 4" specs/gate-script/spec.md` finds nothing.

---

## Delivery Checklist

- [ ] All steps completed and verified against their Done-when criteria
- [ ] No compiler/interpreter errors
- [ ] All exported symbols have doc comments
- [ ] No internal types leaked through public API
- [ ] Code follows project conventions defined above
