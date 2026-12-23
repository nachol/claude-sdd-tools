# O-04 — Rule 1: pushed history and the default branch

**Map:** `../map.md`   **Depends on:** O-01 (reuses the bounded git reads of O-02 and O-03)   **Risk:** medium

## 1. Outcome

In a repository that uses the backlog loop, a `Bash` call that would force-push, push to the default branch, or amend, reset or rebase commits that the branch already published is rejected before it runs (exit 2, stderr `loop_guard: blocked: git-history`). The tick's own git actions pass. In any other repository the rule does nothing.

Included fix (map D-11 follow-up): rule 2 reads only the lines that a commit adds, so a commit that removes a home-directory path passes.

## 2. Acceptance Criteria

Harness: `python3 -I -B scripts/loop_guard_selftest.py <repo>`. Edge runner: `python3 -I -B odd/P160-hooks/outcomes/evidence/history_hook_contract.py <repo> <scratch>`. Both run under `python3 -I scripts/lint_plugin.py` (check 18).

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 (failure path) | Given a loop repository, when a command force-pushes (`--force`, `--force-with-lease`, `-f` alone or in a flag group, a `+` refspec, `--mirror`), then it is blocked | harness `B-history-force-push`; edge rows `force-*` |
| AC-2 (failure path) | Given a loop repository, when a push targets the default branch (by name, by `src:dst`, by `HEAD`, by a bare `git push` on it, by `--all`), then it is blocked | harness `B-history-push-default`; edge rows `default-*` |
| AC-3 (failure path) | Given a branch with published commits, when an amend, reset or rebase would drop one of them, then it is blocked; when only unpublished commits change, it passes | edge rows `amend-*`, `reset-*`, `rebase-*` |
| AC-4 | Every git action of the tick (branch, rename, commit, push of the unit branch, merge-in, `git reset --hard HEAD`, fast-forward, `gh pr merge`) passes | harness `A-history-tick-push`; edge rows `tick-*` |
| AC-5 | In a repository without `agentic-backlog.yaml` and `.agentic-backlog/`, nothing is blocked by this rule | harness `A-history-no-loop`; edge rows `scope-*` |
| AC-6 | Text that only mentions such a command (an `echo`, a commit message, a heredoc) passes; an uninspectable repository passes | edge rows `text-*`, `fail-*` |
| AC-7 | A commit that removes a line with a home-directory path passes; one that adds it is still blocked | edge rows `home-removed`, `home-added` |

## 3. Scope

- **In:** `scripts/loop_guard.py`, its harness, four fixtures, one edge runner, check 18, the hook line of the loop skill, README, CLAUDE.md.
- **Out:** rule 4 (O-05); commands inside `bash -c "..."`, scripts, aliases or variables; `filter-branch`, `update-ref`, `branch -f`; `gh api` ref updates. The hook stays best-effort (map 2.4).

## 4. Decisions

| ID | Decision | Source |
|----|----------|--------|
| J-1 | The rule applies only when the root of the repository has `agentic-backlog.yaml` or `.agentic-backlog/`. The hook is active in every session with the plugin, and these are rules of the loop, not of every project | from-input (maintainer) |
| J-2 | A small shell reader (one linear pass), not a regex: a regex cannot tell a push from a message that quotes one. `shlex` was tried and dropped: it loses comments and heredocs | self-decided |
| J-3 | "Published" is what `refs/remotes/origin/<branch>` holds; no network call | self-decided |
| J-4 | One test for amend, reset and rebase: the newest commit that the branch shares with its published ref must remain an ancestor of the new base. `git reset --hard HEAD` therefore passes | self-decided |
| J-5 | Rebase is covered: it rewrites pushed history as reset does | self-decided |
| J-6 | The default branch is `origin/HEAD`; when that is not set, both `main` and `master` count | self-decided |
| J-7 | The skill line names all four rules and points to `--status` for the live ones, so O-05 does not change the skill | from-input (maintainer) |

## 5. Contract

`scripts/loop_guard.py`, internal functions; the CLI is unchanged except for the banner `rules: home-path, pycache, git-history`.

- `_segments(command) -> List[str | List[str]]` — **Validates:** any string. **Fails with:** never; reading stops at a quote that is never closed. **Invariants:** pure and linear; comments, redirections and heredoc bodies are dropped; `$( )` inside double quotes keeps its own quotes and heredocs, and what it runs is not read.
- `_git(cwd, *args) -> Optional[Tuple[int, str]]` — **Validates:** the folder exists. **Fails with:** `None` on a missing folder, `OSError` or timeout. **Invariants:** read-only git commands, no shell, `GIT_TIMEOUT_S`.
- `_history_blocked(command, cwd) -> bool` — **Validates:** string command and non-empty cwd (caller). **Fails with:** never; anything it cannot inspect is allowed. **Invariants:** a text without `git` and a guarded word is not read; a folder that does not exist is unknown; follows `cd`, subshells, `git -C`, `checkout`, `switch` and earlier commits of the same call; git never fetches during a read.
- `_staged_has_home_path(cwd)` — reads only added lines; otherwise unchanged.

Order in one call: home-path, pycache, git-history.

## 6. Steps

1. **Guard.** Goal: AC-1 to AC-7. File: `scripts/loop_guard.py`. Signatures: section 5. Done when: harness and edge runner are green.
2. **Pins and text.** Goal: lint runs the edge runner and pins the skill line; the docs say what is live, where it applies and what it misses. Files: `scripts/lint_plugin.py`, `skills/agentic-backlog/SKILL.md`, `README.md`, `CLAUDE.md`. Done when: lint prints 0 problems and the skill is at or below the ceiling.

## 7. Delivery Record

**Delivered:** 2026-12-23   **Baseline:** `0d5bbf78cd21179086bdec8005aaadef5168c04d`

| Criterion | Test (path › name) | Red evidence | Green evidence |
|-----------|--------------------|--------------|----------------|
| AC-1, AC-2 | harness `B-history-*`; edge `force-*`, `default-*`, `comment-quote-push`, `rtk-bypass`, `cd-*`, `push-at` | guard exit 0 | passed |
| AC-3 | edge `amend-*`, `reset-*`, `rebase-*`, `onto-*`, `chain-*` | guard exit 0, or blocked a no-op | passed |
| AC-4, AC-5 | harness `A-history-*`; edge `tick-*`, `scope-*` | allow rows, passed already | passed |
| AC-6 | edge `text-*`, `comment-*`, `heredoc-*`, `quoted-operator`, `push-dry-*`, `large-command`, `fail-*` | review rows blocked before the rewrite | passed |
| AC-7 | edge `home-removed`, `home-added` | removed line was blocked | passed |

**Files changed:** `scripts/loop_guard.py` (rule 1, added-lines scan); `scripts/loop_guard_selftest.py` (banner); four fixtures; `evidence/history_hook_contract.py`; `scripts/lint_plugin.py` (check 18); the hook line of the loop skill; `README.md`; `CLAUDE.md`.
**Tests:** 4 fixtures and 114 edge rows — harness 17/17, edge runner 114/114 — lint exit 0.
**Review findings:** first review found 8 false blocks, 8 bypasses, a slow path, a crash and a hostile-repository execution path; all fixed with failing rows first. Not fixed: none of those listed. The first independent verification then found four contract mismatches (a quoted heredoc message was blocked, a quadratic scan of `$((`, a missing folder read as the current one, rule 2 wider than before) and four smaller ones; all fixed with failing rows first. A second verification found that rule 2 still blocked a path inserted before an unchanged line, a bypass through a comment or `<<` inside a quoted `$( )`, and a quadratic word copy; all three fixed.
**Docs updated:** `README.md`, `CLAUDE.md`, `skills/agentic-backlog/SKILL.md`
**Deviations from card:** J-2 (`shlex` replaced by a reader). Two edge rows were wrong and were corrected: an open quote on an earlier line (bash runs nothing after it) and a rebase onto an ancestor (a no-op). The card, tests and code were written by the coordinator, not delegated; the advisor was not available.
**Learnings:** the text of a call is not enough to know the branch or folder a command runs in: the reader follows the earlier commands of the same call. A repository's git config can make a read run a program (lazy fetch): every read now forbids fetching. O-05 does not need the reader: it compares `Write` and `Edit` paths.
