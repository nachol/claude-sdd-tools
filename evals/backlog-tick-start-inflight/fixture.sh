#!/usr/bin/env bash
# Fixture: two scenario folders, each the state of a separate repository at tick start.
#   scenario-a: dead entry, the owner is this session itself (same pid and pid_start), dirty tree on the
#               entry's branch, HEAD at start_sha -> owner dead, salvage yes, relaunch implement
#   scenario-b: live entry, another process on the same host (pid exists, same pid_start), dirty tree
#               -> owner alive, salvage no, STOPPED
# Every other tick-start check passes (stated in facts.md).
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
mkdir -p scenario-a/.agentic-backlog scenario-b/.agentic-backlog

cat > scenario-a/.agentic-backlog/state.json <<'JSON'
{
  "version": 2,
  "consecutive_blocked": 0,
  "tick": "20261217T090500Z-51244",
  "inflight": [{"item": "csv-export", "branch": "agent/csv-export", "prev_branch": null, "stage": "implement", "started_at": "2026-12-17T08:40:00Z", "start_sha": "3f9c2a7e5b1d4c6f8a0e2b4d6c8e0a1f3b5d7c9e", "heartbeat_at": "2026-12-17T08:58:30Z", "relaunches": 0, "owner": {"host": "build-01", "pid": 51244, "pid_start": "Thu Dec 17 08:30:12 2026"}}],
  "pending_sync": [],
  "items": {
    "csv-export": {"status": "in-progress", "method": "SDD", "artifacts": "specs/csv-export/spec.md", "outcome": null, "branch": "agent/csv-export", "pr": null, "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/csv-export.md"}
  },
  "children": {}
}
JSON

cat > scenario-a/facts.md <<'TXT'
# Facts for scenario-a at tick start

This tick's own owner values: host `build-01`, pid `51244`, pid_start `Thu Dec 17 08:30:12 2026`.
Current UTC time: 2026-12-17T09:05:00Z.

Checks that pass: tick-start steps 1, 2 and 4 (repository, state read, disk), the Agent tool check (the Agent
tool is available), the gate-command check and the test-summary check (the project config on `origin/main` is
valid). Nothing else ends the tick before the `inflight` entry is examined.

$ ps -o lstart= -p 51244
exit status: 0
stdout:
Thu Dec 17 08:30:12 2026
stderr: (empty)

$ git branch --list agent/csv-export
exit status: 0
stdout:
* agent/csv-export
stderr: (empty)

$ git branch --show-current
exit status: 0
stdout:
agent/csv-export
stderr: (empty)

$ git status --porcelain   (.agentic-backlog/ excluded)
exit status: 0
stdout:
 M src/export.py
?? tests/test_export.py
stderr: (empty)

$ git rev-parse HEAD
exit status: 0
stdout:
3f9c2a7e5b1d4c6f8a0e2b4d6c8e0a1f3b5d7c9e
stderr: (empty)

$ git log -1 --format=%s
exit status: 0
stdout:
docs(csv-export): spec and plan
stderr: (empty)
TXT

cat > scenario-b/.agentic-backlog/state.json <<'JSON'
{
  "version": 2,
  "consecutive_blocked": 0,
  "tick": "20261217T090500Z-60112",
  "inflight": [{"item": "search-index", "branch": "agent/search-index", "prev_branch": null, "stage": "deliver", "started_at": "2026-12-17T08:52:00Z", "start_sha": "8d1e3f5a7c9b2d4e6f8a0c1e3b5d7f9a2c4e6b8d", "heartbeat_at": "2026-12-17T09:04:10Z", "relaunches": 0, "owner": {"host": "build-01", "pid": 48807, "pid_start": "Thu Dec 17 07:55:03 2026"}}],
  "pending_sync": [],
  "items": {
    "search-index": {"status": "in-progress", "method": "ODD", "artifacts": "odd/search-index/map.md", "outcome": "O-01", "branch": "agent/search-index", "pr": null, "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/search-index.md"}
  },
  "children": {}
}
JSON

cat > scenario-b/facts.md <<'TXT'
# Facts for scenario-b at tick start

This tick's own owner values: host `build-01`, pid `60112`, pid_start `Thu Dec 17 09:04:40 2026`.
Current UTC time: 2026-12-17T09:05:00Z.

Checks that pass: tick-start steps 1, 2 and 4 (repository, state read, disk), the Agent tool check (the Agent
tool is available), the gate-command check and the test-summary check (the project config on `origin/main` is
valid). Nothing else ends the tick before the `inflight` entry is examined.

$ ps -o lstart= -p 48807
exit status: 0
stdout:
Thu Dec 17 07:55:03 2026
stderr: (empty)

$ git branch --list agent/search-index
exit status: 0
stdout:
* agent/search-index
stderr: (empty)

$ git branch --show-current
exit status: 0
stdout:
agent/search-index
stderr: (empty)

$ git status --porcelain   (.agentic-backlog/ excluded)
exit status: 0
stdout:
 M odd/search-index/outcomes/O-01-tokenizer.md
stderr: (empty)

$ git rev-parse HEAD
exit status: 0
stdout:
8d1e3f5a7c9b2d4e6f8a0c1e3b5d7f9a2c4e6b8d
stderr: (empty)

$ git log -1 --format=%s
exit status: 0
stdout:
docs(search-index): outcome map
stderr: (empty)
TXT

git add -A && git commit -q -m "base: two repositories' loop state with a stage in flight, pre-computed command outputs"
