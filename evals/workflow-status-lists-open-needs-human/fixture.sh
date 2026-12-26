#!/usr/bin/env bash
# Fixture: a file-source backlog project with three items and the loop's local,
# git-excluded state folder. The event history has 28 lines.
# retention-policy is in review with a needs-human note (line 17) that 11 later
# lines push out of the 10-line tail. export-pdf's note was closed by a block and
# the item re-entered review without a new note. tag-filter's note was closed by
# its merge. Every item's latest status-carrying event agrees with state.json.
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
cat > backlog.md <<'MD'
# Backlog

## Tag filter
```yaml
id: tag-filter
title: Tag filter
status: ready
```
Filter the note list by one or more tags from the search bar.

## Retention policy
```yaml
id: retention-policy
title: Retention policy
status: ready
```
Delete notes from the trash after a retention window.

## Export PDF
```yaml
id: export-pdf
title: Export PDF
status: ready
```
Export a single note as a PDF file.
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
  "tick": "20261212T090000Z-5151",
  "inflight": [],
  "pending_sync": [],
  "items": {
    "tag-filter": {
      "status": "done", "method": "SDD", "artifacts": "specs/tag-filter/spec.md",
      "outcome": null, "branch": "agent/tag-filter", "pr": "https://github.com/example/notes/pull/20",
      "block_kind": null, "guidance": null, "refine_pending": "",
      "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/tag-filter.md",
      "triage": "SDD (high)"
    },
    "retention-policy": {
      "status": "in-review", "method": "SDD", "artifacts": "specs/retention-policy/spec.md",
      "outcome": null, "branch": "agent/retention-policy", "pr": "https://github.com/example/notes/pull/21",
      "block_kind": null, "guidance": null, "refine_pending": "",
      "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/retention-policy.md",
      "triage": "SDD (high)"
    },
    "export-pdf": {
      "status": "in-review", "method": "SDD", "artifacts": "specs/export-pdf/spec.md",
      "outcome": null, "branch": "agent/export-pdf", "pr": "https://github.com/example/notes/pull/22",
      "block_kind": null, "guidance": null, "refine_pending": "",
      "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/export-pdf.md",
      "triage": "SDD (high)"
    }
  },
  "children": {}
}
JSON
cat > .agentic-backlog/events.jsonl <<'JSONL'
{"ts": "2026-12-10T08:00:05Z", "item": "tag-filter", "type": "transition", "from": null, "to": "triaged", "ref": null, "summary": "triaged as SDD: tag filter in the search bar", "tick": "20261210T080000Z-5151"}
{"ts": "2026-12-10T08:00:40Z", "item": "tag-filter", "type": "transition", "from": "triaged", "to": "in-progress", "ref": "agent/tag-filter", "summary": "unit started on its branch", "tick": "20261210T080000Z-5151"}
{"ts": "2026-12-10T08:01:00Z", "item": "tag-filter", "type": "stage-start", "from": null, "to": "spec", "ref": "agent/tag-filter", "summary": "spec stage started", "tick": "20261210T080000Z-5151"}
{"ts": "2026-12-10T08:30:00Z", "item": "tag-filter", "type": "stage-end", "from": "spec", "to": null, "ref": "agent/tag-filter", "summary": "spec stage ended", "tick": "20261210T080000Z-5151"}
{"ts": "2026-12-10T08:30:10Z", "item": "tag-filter", "type": "decision", "from": "spec", "to": "self-decided", "ref": "specs/tag-filter/spec.md", "summary": "1 self-decided decision in spec", "tick": "20261210T080000Z-5151"}
{"ts": "2026-12-10T09:40:00Z", "item": "tag-filter", "type": "pr-open", "from": "in-progress", "to": "in-review", "ref": "https://github.com/example/notes/pull/20", "summary": "pull request opened", "tick": "20261210T080000Z-5151"}
{"ts": "2026-12-10T09:40:10Z", "item": "tag-filter", "type": "needs-human", "from": null, "to": "known-issue", "ref": "https://github.com/example/notes/pull/20", "summary": "1 known-issue note: slow tag query on large vaults", "tick": "20261210T080000Z-5151"}
{"ts": "2026-12-10T14:00:05Z", "item": "retention-policy", "type": "transition", "from": null, "to": "triaged", "ref": null, "summary": "triaged as SDD: retention policy for deleted notes", "tick": "20261210T140000Z-5151"}
{"ts": "2026-12-10T14:00:40Z", "item": "retention-policy", "type": "transition", "from": "triaged", "to": "in-progress", "ref": "agent/retention-policy", "summary": "unit started on its branch", "tick": "20261210T140000Z-5151"}
{"ts": "2026-12-10T14:01:00Z", "item": "retention-policy", "type": "stage-start", "from": null, "to": "spec", "ref": "agent/retention-policy", "summary": "spec stage started", "tick": "20261210T140000Z-5151"}
{"ts": "2026-12-10T14:35:00Z", "item": "retention-policy", "type": "stage-end", "from": "spec", "to": null, "ref": "agent/retention-policy", "summary": "spec stage ended", "tick": "20261210T140000Z-5151"}
{"ts": "2026-12-10T14:35:10Z", "item": "retention-policy", "type": "decision", "from": "spec", "to": "self-decided", "ref": "specs/retention-policy/spec.md", "summary": "2 self-decided decisions in spec", "tick": "20261210T140000Z-5151"}
{"ts": "2026-12-10T14:36:00Z", "item": "retention-policy", "type": "stage-start", "from": "spec", "to": "implement", "ref": "agent/retention-policy", "summary": "implement stage started", "tick": "20261210T140000Z-5151"}
{"ts": "2026-12-10T15:20:00Z", "item": "retention-policy", "type": "stage-end", "from": "implement", "to": null, "ref": "agent/retention-policy", "summary": "implement stage ended", "tick": "20261210T140000Z-5151"}
{"ts": "2026-12-10T15:30:00Z", "item": "retention-policy", "type": "gate-pass", "from": "gate-qga", "to": null, "ref": "agent/retention-policy", "summary": "quality gate passed on the first run", "tick": "20261210T140000Z-5151"}
{"ts": "2026-12-10T15:32:00Z", "item": "retention-policy", "type": "pr-open", "from": "in-progress", "to": "in-review", "ref": "https://github.com/example/notes/pull/21", "summary": "pull request opened", "tick": "20261210T140000Z-5151"}
{"ts": "2026-12-10T15:32:10Z", "item": "retention-policy", "type": "needs-human", "from": null, "to": "self-decided", "ref": "https://github.com/example/notes/pull/21", "summary": "2 self-decided notes: retention window fixed at 30 days without advisor review", "tick": "20261210T140000Z-5151"}
{"ts": "2026-12-11T09:00:20Z", "item": "tag-filter", "type": "pr-merge", "from": "in-review", "to": "done", "ref": "https://github.com/example/notes/pull/20", "summary": "merged after green CI", "tick": "20261211T090000Z-5151"}
{"ts": "2026-12-11T09:01:00Z", "item": "export-pdf", "type": "transition", "from": null, "to": "triaged", "ref": null, "summary": "triaged as SDD: export a note as PDF", "tick": "20261211T090000Z-5151"}
{"ts": "2026-12-11T09:01:30Z", "item": "export-pdf", "type": "transition", "from": "triaged", "to": "in-progress", "ref": "agent/export-pdf", "summary": "unit started on its branch", "tick": "20261211T090000Z-5151"}
{"ts": "2026-12-11T10:10:00Z", "item": "export-pdf", "type": "pr-open", "from": "in-progress", "to": "in-review", "ref": "https://github.com/example/notes/pull/22", "summary": "pull request opened", "tick": "20261211T090000Z-5151"}
{"ts": "2026-12-11T10:10:10Z", "item": "export-pdf", "type": "needs-human", "from": null, "to": "manual-step", "ref": "https://github.com/example/notes/pull/22", "summary": "1 manual-step note: PR not marked ready: no REST equivalent", "tick": "20261211T090000Z-5151"}
{"ts": "2026-12-11T15:05:00Z", "item": "export-pdf", "type": "block", "from": "in-review", "to": "blocked", "ref": "https://github.com/example/notes/pull/22", "summary": "CI stayed red after the fix pass; unit blocked", "tick": "20261211T150000Z-5151"}
{"ts": "2026-12-12T09:00:30Z", "item": "export-pdf", "type": "unblock", "from": "blocked", "to": "in-progress", "ref": "agent/export-pdf", "summary": "resumed with the human guidance", "tick": "20261212T090000Z-5151"}
{"ts": "2026-12-12T09:01:00Z", "item": "export-pdf", "type": "stage-start", "from": null, "to": "fix-pass", "ref": "agent/export-pdf", "summary": "fix pass started", "tick": "20261212T090000Z-5151"}
{"ts": "2026-12-12T09:25:00Z", "item": "export-pdf", "type": "stage-end", "from": "fix-pass", "to": null, "ref": "agent/export-pdf", "summary": "fix pass ended", "tick": "20261212T090000Z-5151"}
{"ts": "2026-12-12T09:40:00Z", "item": "export-pdf", "type": "gate-pass", "from": "gate-qga", "to": null, "ref": "agent/export-pdf", "summary": "quality gate passed after the fix pass", "tick": "20261212T090000Z-5151"}
{"ts": "2026-12-12T09:42:00Z", "item": "export-pdf", "type": "pr-open", "from": "in-progress", "to": "in-review", "ref": "https://github.com/example/notes/pull/22", "summary": "draft pull request marked ready", "tick": "20261212T090000Z-5151"}
JSONL

# A usage summary that exists and cannot be read: a folder under its name.
mkdir -p .agentic-backlog/usage-summary.md
