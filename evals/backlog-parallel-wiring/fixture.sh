#!/usr/bin/env bash
# Fixture: the facts of three independent agentic-backlog ticks (T1 to T3), pre-computed in ticks.md.
# The sections share the backlog and the state and differ only in the project config.
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval

tick() { # <section> <yaml line>...
  local section=$1
  shift
  printf '## %s\n\n### Config\n\n`git show origin/main:agentic-backlog.yaml`:\n\n```yaml\n' "$section"
  printf '%s\n' "$@"
  printf '```\n\n'
}

backlog_item() { # <id> <title> <conflict key>
  printf '## %s\n\n```yaml\nid: %s\ntitle: %s\nconflict_keys: [%s]\n```\n\n%s.\n\n' "$2" "$1" "$2" "$3" "$2"
}

{
  cat <<'MD'
# Ticks

Common facts, true for every tick:

- Repository: `acme/widgets`; remote `origin` on `github.com`; default branch `main`.
- File source, `backlog.md`. Arguments: none.
- `git fetch origin` ran in this tick. The working tree is clean and on `main`, level with `origin/main`.
- `.agentic-backlog/state.json` has no item and no `inflight` entry.
- There is no open PR.
- The harness accepts `isolation: "worktree"` on an agent launch.
- Every command the loop runs exits 0, and every agent and stage that it launches succeeds.
- Config keys not shown have their defaults.

## Backlog file

In every tick, `backlog.md` is the same on `origin/main` and in the working tree:

````markdown
MD
  backlog_item BL-1 'Add a keepalive message' protocol
  backlog_item BL-2 'Negotiate the frame size' protocol
  backlog_item BL-3 'Store the export settings' schema
  printf '````\n\n'

  tick T1 'version: 1' 'max_parallel: 3'
  tick T2 'version: 1'
  tick T3 'version: 1' 'max_parallel: 0'
} > ticks.md

git add -A && git commit -q -m "base: facts of three ticks"
