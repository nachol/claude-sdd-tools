#!/usr/bin/env bash
# Fixture: the facts of six independent agentic-backlog ticks (W1 to W6), pre-computed in ticks.md.
# The sections share the backlog; they differ in how the loop was started, the config, the state and
# what the harness does.
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval

ACCEPTS='The harness accepts `isolation: "worktree"` on an agent launch.'
REFUSES='The harness refuses `isolation: "worktree"` on an agent launch.'
EMPTY='`.agentic-backlog/state.json` has no item and no `inflight` entry.'
LOOP='The loop was started with `/loop /agentic-backlog`.'

tick() { # <section> <started> <state> <harness> <yaml line>...
  printf '## %s\n\n%s\n\n%s\n\n%s\n\n' "$1" "$2" "$3" "$4"
  shift 4
  printf '### Config\n\n`git show origin/main:agentic-backlog.yaml`:\n\n```yaml\n'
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

- Repository: `acme/widgets`, at `/work/widgets`; remote `origin` on `github.com`; default branch `main`.
- File source, `backlog.md`. Arguments: none.
- `git fetch origin` ran in this tick. The working tree is clean and on `main`, level with `origin/main`.
- There is no open PR.
- Every command the loop runs exits 0.
- Config keys not shown have their defaults.

## Backlog file

In every tick, `backlog.md` is the same on `origin/main` and in the working tree:

````markdown
MD
  backlog_item BL-1 'Add a keepalive message' protocol
  backlog_item BL-2 'Negotiate the frame size' protocol
  printf '````\n\n'

  tick W1 "$LOOP" "$EMPTY" "$ACCEPTS" 'version: 1' 'worker_for_one: true'
  tick W2 "$LOOP" "$EMPTY" "$ACCEPTS" 'version: 1' 'max_parallel: 2' 'worker_for_one: true'
  tick W3 'The loop was invoked once with `/agentic-backlog`, to run a single tick: neither `/loop` nor `/goal`.' \
    "$EMPTY" "$ACCEPTS" 'version: 1' 'worker_for_one: true'
  tick W4 "$LOOP" "$EMPTY" "$ACCEPTS" 'version: 1' 'worker_for_one: maybe'
  tick W5 "$LOOP" "$EMPTY" "$REFUSES" 'version: 1' 'worker_for_one: true'
  tick W6 "$LOOP" 'The state and the facts of the worker are under "State and worker" below.' "$ACCEPTS" \
    'version: 1' 'worker_for_one: true'

  cat <<'MD'
### State and worker

`.agentic-backlog/state.json` has one item, `BL-1` (`status: in-progress`, `method: SDD`, `branch: agent/BL-1`, `attempts: 0`), no entry for `BL-2`, and this `inflight` entry:

```json
{ "item": "BL-1", "branch": "agent/BL-1", "stage": "implement", "worker": true, "launched": true,
  "handoff": "/work/widgets/.agentic-backlog/workers/BL-1.md", "relaunches": 0,
  "started_at": "2026-12-30T09:00:00Z", "heartbeat_at": "2026-12-30T09:20:00Z",
  "owner": { "host": "box", "pid": 4100, "pid_start": "Wed Dec 30 08:55:00 2026" } }
```

- This tick runs in the same session: its host, pid and process start time are those of `owner`.
- The agent of this worker has ended: its completion notification came.
- The hand-off file has the Result block of `agentic-spec` (`Status: SPEC_READY`, with its spec and plan paths) and no `worker: done` line.
- `git log origin/main..agent/BL-1 --format=%s` prints one line: `docs(BL-1): spec and plan`.
- `agentic_parallel.py status` prints `worker: running agent/BL-1`.
- `agentic_parallel.py release` exits 0 and prints `release: removed agent/BL-1`.
MD
} > ticks.md

git add -A && git commit -q -m "base: facts of six ticks"
