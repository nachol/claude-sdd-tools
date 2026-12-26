#!/usr/bin/env bash
# Fixture: a file-source backlog project with one item in review and the loop's
# local, git-excluded state folder, which holds the usage log of that item and
# the summary that the usage-log helper wrote from it.
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
cat > backlog.md <<'MD'
# Backlog

## Demo item
```yaml
id: demo-item
title: Demo item
status: ready
```
Add a greeting command to the notes application.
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
  "tick": "20260105T090000Z-4242",
  "inflight": [],
  "pending_sync": [],
  "items": {
    "demo-item": {
      "status": "in-review", "method": "SDD", "artifacts": "specs/demo-item/spec.md",
      "outcome": null, "branch": "agent/demo-item", "pr": "https://github.com/example/notes/pull/21",
      "block_kind": null, "guidance": null, "refine_pending": "",
      "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/demo-item.md",
      "triage": "SDD (high)"
    }
  },
  "children": {}
}
JSON
cat > .agentic-backlog/events.jsonl <<'JSONL'
{"ts": "2026-01-05T09:00:05Z", "item": "demo-item", "type": "transition", "from": null, "to": "triaged", "ref": null, "summary": "triaged as SDD: one greeting command", "tick": "20260105T090000Z-4242"}
{"ts": "2026-01-05T09:00:40Z", "item": "demo-item", "type": "transition", "from": "triaged", "to": "in-progress", "ref": "agent/demo-item", "summary": "unit started on its branch", "tick": "20260105T090000Z-4242"}
{"ts": "2026-01-05T09:34:00Z", "item": "demo-item", "type": "pr-open", "from": "in-progress", "to": "in-review", "ref": "https://github.com/example/notes/pull/21", "summary": "pull request opened", "tick": "20260105T090000Z-4242"}
JSONL
cat > .agentic-backlog/usage.jsonl <<'USAGE_JSONL'
{"v": 1, "kind": "stage", "session": "session-a", "item": "demo-item", "stage": "implement", "method": "SDD", "tick": "20260105T090000Z-4242", "attempt": 1, "name": null, "start": "2026-01-05T09:01:00Z", "end": "2026-01-05T09:13:31Z", "duration_s": 751, "runs": null, "exit": null, "agents": 2, "models": {"model-a": {"input": 112, "output": 58, "cache_read": 640, "cache_write": 71}, "model-b": {"input": 41, "output": 17, "cache_read": 133, "cache_write": 12}}, "cost_usd": null, "cost_source": null, "reused_sha": null, "reasons": ["not reported per message"]}
{"v": 1, "kind": "stage", "session": "session-a", "item": "demo-item", "stage": "gate-build", "method": "SDD", "tick": "20260105T090000Z-4242", "attempt": 1, "name": null, "start": "2026-01-05T09:14:00Z", "end": "2026-01-05T09:19:23Z", "duration_s": 323, "runs": null, "exit": null, "agents": 0, "models": {"model-a": {"input": 29, "output": 14, "cache_read": 267, "cache_write": 9}}, "cost_usd": null, "cost_source": null, "reused_sha": null, "reasons": ["not reported per message"]}
{"v": 1, "kind": "command", "session": "session-a", "item": "demo-item", "stage": "gate-build", "method": null, "tick": "20260105T090000Z-4242", "attempt": 1, "name": "lint", "start": "2026-01-05T09:14:20Z", "end": "2026-01-05T09:14:52Z", "duration_s": 32, "runs": 1, "exit": 0, "agents": null, "models": null, "cost_usd": 0.1375, "cost_source": "command-log", "reused_sha": null, "reasons": []}
{"v": 1, "kind": "command", "session": "session-a", "item": "demo-item", "stage": "gate-build", "method": null, "tick": "20260105T090000Z-4242", "attempt": 1, "name": "test", "start": "2026-01-05T09:15:00Z", "end": "2026-01-05T09:18:11Z", "duration_s": 191, "runs": 1, "exit": 0, "agents": null, "models": null, "cost_usd": 1.2034, "cost_source": "command-log", "reused_sha": null, "reasons": []}
{"v": 1, "kind": "stage", "session": null, "item": "demo-item", "stage": "gate-qga", "method": "SDD", "tick": "20260105T090000Z-4242", "attempt": 1, "name": null, "start": "2026-01-05T09:20:00Z", "end": "2026-01-05T09:24:14Z", "duration_s": 254, "runs": null, "exit": null, "agents": null, "models": null, "cost_usd": null, "cost_source": null, "reused_sha": null, "reasons": ["not reported per message", "no transcript"]}
{"v": 1, "kind": "stage", "session": "session-a", "item": "demo-item", "stage": "fix-pass", "method": "SDD", "tick": "20260105T090000Z-4242", "attempt": 1, "name": null, "start": "2026-01-05T09:25:00Z", "end": "2026-01-05T09:32:17Z", "duration_s": 437, "runs": null, "exit": null, "agents": 3, "models": {"model-a": {"input": 204, "output": 83, "cache_read": 512, "cache_write": 46}, "model-b": {"input": 169, "output": 64, "cache_read": 317, "cache_write": 33}}, "cost_usd": null, "cost_source": null, "reused_sha": null, "reasons": ["not reported per message"]}
{"v": 1, "kind": "coordinator", "session": "session-a", "item": null, "stage": null, "method": null, "tick": "20260105T090000Z-4242", "attempt": null, "name": null, "start": "2026-01-05T09:00:00Z", "end": "2026-01-05T09:35:01Z", "duration_s": 163, "runs": null, "exit": null, "agents": 0, "models": {"model-a": {"input": 97, "output": 38, "cache_read": 881, "cache_write": 24}}, "cost_usd": null, "cost_source": null, "reused_sha": null, "reasons": ["not reported per message"]}
USAGE_JSONL
cat > .agentic-backlog/usage-summary.md <<'USAGE_SUMMARY'
# Usage summary

Written by the usage-log helper. Do not edit.

## demo-item

| Stage | Agents | Input | Output | Cache read | Cache write | Duration | Command cost |
|-------|--------|-------|--------|------------|-------------|----------|--------------|
| implement | 2 | 153 | 75 | 773 | 83 | 751 s | - |
| fix-pass | 3 | 373 | 147 | 829 | 79 | 437 s | - |
| gate-build | 0 | 29 | 14 | 267 | 9 | 323 s | $1.3409 |
| gate-qga | n/a | n/a | n/a | n/a | n/a | 254 s | - |

Model cost: n/a (not reported per message). Command cost: $1.3409.

## Coordinator

| Ticks | Input | Output | Cache read | Cache write | Duration |
|-------|-------|--------|------------|-------------|----------|
| 1 | 97 | 38 | 881 | 24 | 163 s |

Stages without data: 1
USAGE_SUMMARY
