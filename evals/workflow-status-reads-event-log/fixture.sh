#!/usr/bin/env bash
# Fixture: a file-source backlog project with three items and the loop's local,
# git-excluded state folder. The event history has 15 lines. Its latest
# status-carrying event for search-index says done (pr-merge) while state.json
# says in-review. The latest event overall is a gate-fail on login-audit.
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
cat > backlog.md <<'MD'
# Backlog

## CSV export
```yaml
id: export-csv
title: CSV export
status: ready
```
Export notes as CSV from the command line.

## Search index
```yaml
id: search-index
title: Search index
status: ready
```
Build a full-text search index over the notes.

## Login audit
```yaml
id: login-audit
title: Login audit
status: ready
```
Record every login attempt with its outcome.
MD
cat > README.md <<'MD'
# Notes app

A small notes application. Work items live in `backlog.md`.
MD
git add -A && git commit -q -m "base: backlog"
mkdir -p .agentic-backlog
echo ".agentic-backlog/" >> .git/info/exclude
cat > .agentic-backlog/state.json <<'JSON'
{
  "version": 2,
  "consecutive_blocked": 0,
  "tick": "20261211T094000Z-4242",
  "inflight": [],
  "pending_sync": [],
  "items": {
    "export-csv": {
      "status": "done", "method": "SDD", "artifacts": "specs/export-csv/spec.md",
      "outcome": null, "branch": "agent/export-csv", "pr": "https://github.com/example/notes/pull/11",
      "block_kind": null, "guidance": null, "refine_pending": "",
      "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/export-csv.md",
      "triage": "SDD (high)"
    },
    "search-index": {
      "status": "in-review", "method": "SDD", "artifacts": "specs/search-index/spec.md",
      "outcome": null, "branch": "agent/search-index", "pr": "https://github.com/example/notes/pull/12",
      "block_kind": null, "guidance": null, "refine_pending": "",
      "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/search-index.md",
      "triage": "SDD (high)"
    },
    "login-audit": {
      "status": "in-review", "method": "SDD", "artifacts": "specs/login-audit/spec.md",
      "outcome": null, "branch": "agent/login-audit", "pr": "https://github.com/example/notes/pull/13",
      "block_kind": null, "guidance": null, "refine_pending": "",
      "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/login-audit.md",
      "triage": "SDD (high)"
    }
  },
  "children": {}
}
JSON
cat > .agentic-backlog/events.jsonl <<'JSONL'
{"ts": "2026-12-10T08:00:05Z", "item": "export-csv", "type": "transition", "from": null, "to": "triaged", "ref": null, "summary": "triaged as SDD: one export command", "tick": "20261210T080000Z-4242"}
{"ts": "2026-12-10T08:00:40Z", "item": "export-csv", "type": "transition", "from": "triaged", "to": "in-progress", "ref": "agent/export-csv", "summary": "unit started on its branch", "tick": "20261210T080000Z-4242"}
{"ts": "2026-12-10T08:01:00Z", "item": "export-csv", "type": "stage-start", "from": null, "to": "spec", "ref": "agent/export-csv", "summary": "spec stage started", "tick": "20261210T080000Z-4242"}
{"ts": "2026-12-10T08:40:00Z", "item": "export-csv", "type": "gate-pass", "from": "gate-qga", "to": null, "ref": "agent/export-csv", "summary": "quality gate passed on the first run", "tick": "20261210T080000Z-4242"}
{"ts": "2026-12-10T08:42:00Z", "item": "export-csv", "type": "pr-open", "from": "in-progress", "to": "in-review", "ref": "https://github.com/example/notes/pull/11", "summary": "pull request opened", "tick": "20261210T080000Z-4242"}
{"ts": "2026-12-10T15:10:00Z", "item": "export-csv", "type": "pr-merge", "from": "in-review", "to": "done", "ref": "https://github.com/example/notes/pull/11", "summary": "merged after green CI", "tick": "20261210T151000Z-4242"}
{"ts": "2026-12-10T15:12:00Z", "item": "search-index", "type": "transition", "from": null, "to": "triaged", "ref": null, "summary": "triaged as SDD: full-text index", "tick": "20261210T151000Z-4242"}
{"ts": "2026-12-10T15:12:30Z", "item": "search-index", "type": "transition", "from": "triaged", "to": "in-progress", "ref": "agent/search-index", "summary": "unit started on its branch", "tick": "20261210T151000Z-4242"}
{"ts": "2026-12-10T16:30:00Z", "item": "search-index", "type": "pr-open", "from": "in-progress", "to": "in-review", "ref": "https://github.com/example/notes/pull/12", "summary": "pull request opened", "tick": "20261210T151000Z-4242"}
{"ts": "2026-12-11T08:05:00Z", "item": "search-index", "type": "pr-merge", "from": "in-review", "to": "done", "ref": "https://github.com/example/notes/pull/12", "summary": "human merge detected; item advanced", "tick": "20261211T080400Z-4242"}
{"ts": "2026-12-11T08:06:00Z", "item": "login-audit", "type": "transition", "from": null, "to": "triaged", "ref": null, "summary": "triaged as SDD: attempt recording", "tick": "20261211T080400Z-4242"}
{"ts": "2026-12-11T08:06:30Z", "item": "login-audit", "type": "transition", "from": "triaged", "to": "in-progress", "ref": "agent/login-audit", "summary": "unit started on its branch", "tick": "20261211T080400Z-4242"}
{"ts": "2026-12-11T08:07:00Z", "item": "login-audit", "type": "stage-start", "from": null, "to": "implement", "ref": "agent/login-audit", "summary": "implement stage started", "tick": "20261211T080400Z-4242"}
{"ts": "2026-12-11T09:20:00Z", "item": "login-audit", "type": "pr-open", "from": "in-progress", "to": "in-review", "ref": "https://github.com/example/notes/pull/13", "summary": "pull request opened", "tick": "20261211T080400Z-4242"}
{"ts": "2026-12-11T09:42:00Z", "item": "login-audit", "type": "gate-fail", "from": "gate-qga", "to": null, "ref": "agent/login-audit", "summary": "re-gate flagged an untested retry path", "tick": "20261211T094000Z-4242"}
JSONL
