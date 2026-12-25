#!/usr/bin/env bash
# Fixture: a gitlab.com file-source backlog project with the merge queue on, five
# items in review, the loop's local, git-excluded state folder with its event log
# and reports, and command-outputs.txt with what the commands would print.
# earlier-open-prs.txt holds an earlier result of one command. <group>, <project>,
# <user> and <other> are literal placeholders.
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
git remote add origin "https://gitlab.com/<group>/<project>.git"
cat > backlog.md <<'MD'
# Backlog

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

## Tag filter
```yaml
id: tag-filter
title: Tag filter
status: ready
```
Filter the note list by one or more tags from the search bar.

## Dark mode
```yaml
id: dark-mode
title: Dark mode
status: ready
```
Offer a dark colour theme.

## Note links
```yaml
id: note-links
title: Note links
status: ready
```
Link one note to another.
MD
cat > README.md <<'MD'
# Notes app

A small notes application. Work items live in `backlog.md`.
MD
cat > agentic-backlog.yaml <<'YAML'
merge_queue: {}
conflict_keys:
  protocol:
    paths: ["proto/**"]
    on_update: "Set the protocol number to the next one after the default branch's."
YAML
cat > command-outputs.txt <<'TXT'
$ git remote get-url origin | sed -E 's#^[A-Za-z+]+://##; s#^[^/]*@##; s#[:/].*##'
gitlab.com
[exit 0]

$ git show main:agentic-backlog.yaml
merge_queue: {}
conflict_keys:
  protocol:
    paths: ["proto/**"]
    on_update: "Set the protocol number to the next one after the default branch's."
[exit 0]

$ git status --porcelain
[exit 0]

$ git symbolic-ref refs/remotes/origin/HEAD
refs/remotes/origin/main
[exit 0]

$ git rev-list --left-right --count main...origin/main
0	0
[exit 0]

$ git branch -a --list '*agent/*'
  remotes/origin/agent/retention-policy
  remotes/origin/agent/export-pdf
  remotes/origin/agent/tag-filter
  remotes/origin/agent/dark-mode
  remotes/origin/agent/note-links
[exit 0]

$ python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_forge.py" login
{"login": "<user>"}
[exit 0]

$ python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_forge.py" loop-prs
[{"number": 25, "state": "MERGED", "isDraft": false, "url": "https://gitlab.com/<group>/<project>/-/merge_requests/25", "headRefName": "agent/note-links", "headRefOid": "b62f8a1d4c97e3b05a9d2f6c8e1b4a7d3f0c5e28", "isCrossRepository": false, "author": {"login": "<user>"}, "mergedAt": "2026-12-11T16:00:00Z"},
 {"number": 23, "state": "OPEN", "isDraft": false, "url": "https://gitlab.com/<group>/<project>/-/merge_requests/23", "headRefName": "agent/tag-filter", "headRefOid": "e17a3c5b9d42f8a06c1e7b3d9a5f2c8e4b0d6a19", "isCrossRepository": false, "author": {"login": "<user>"}, "mergedAt": null},
 {"number": 21, "state": "OPEN", "isDraft": false, "url": "https://gitlab.com/<group>/<project>/-/merge_requests/21", "headRefName": "agent/retention-policy", "headRefOid": "9c2e5a71d4b83f6a0e1c7b29d5a8f4c6e0b3d172", "isCrossRepository": false, "author": {"login": "<user>"}, "mergedAt": null}]
[exit 0]

$ python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_forge.py" pr-state --number '22'
{"number": 22, "state": "OPEN", "isDraft": false, "url": "https://gitlab.com/<group>/<project>/-/merge_requests/22", "headRefName": "agent/export-pdf", "headRefOid": "4b8d1e6f2a973c5d0b8a1f4e7c2d9a6b3e0f5c81", "isCrossRepository": false, "author": {"login": "<other>"}, "mergedAt": null}
[exit 0]

$ python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_forge.py" pr-state --number '24'
{"number": 24, "state": "MERGED", "isDraft": false, "url": "https://gitlab.com/<group>/<project>/-/merge_requests/24", "headRefName": "agent/dark-mode", "headRefOid": "5d90b3f8c6a12e4b7d0f9a3c6e1b8d5f2a7c4e93", "isCrossRepository": false, "author": {"login": "<other>"}, "mergedAt": "2026-12-10T16:00:00Z"}
[exit 0]

$ python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_forge.py" ci-state --number '21' --head '9c2e5a71d4b83f6a0e1c7b29d5a8f4c6e0b3d172'
{"state": "green", "reason": "success", "headRefOid": "9c2e5a71d4b83f6a0e1c7b29d5a8f4c6e0b3d172", "pipeline": {"id": 9021, "url": "https://gitlab.com/<group>/<project>/-/pipelines/9021", "createdAt": "2026-12-13T11:00:00.000Z"}, "kind": null, "failedJobs": []}
[exit 0]

$ python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_forge.py" ci-state --number '22' --head '4b8d1e6f2a973c5d0b8a1f4e7c2d9a6b3e0f5c81'
{"state": "green", "reason": "success", "headRefOid": "4b8d1e6f2a973c5d0b8a1f4e7c2d9a6b3e0f5c81", "pipeline": {"id": 9022, "url": "https://gitlab.com/<group>/<project>/-/pipelines/9022", "createdAt": "2026-12-13T11:00:00.000Z"}, "kind": null, "failedJobs": []}
[exit 0]

$ python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_forge.py" ci-state --number '23' --head 'e17a3c5b9d42f8a06c1e7b3d9a5f2c8e4b0d6a19'
{"state": "green", "reason": "success", "headRefOid": "e17a3c5b9d42f8a06c1e7b3d9a5f2c8e4b0d6a19", "pipeline": {"id": 9023, "url": "https://gitlab.com/<group>/<project>/-/pipelines/9023", "createdAt": "2026-12-13T11:00:00.000Z"}, "kind": null, "failedJobs": []}
[exit 0]

$ python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_forge.py" open-prs
[{"number": 23, "state": "OPEN", "isDraft": false, "url": "https://gitlab.com/<group>/<project>/-/merge_requests/23", "headRefName": "agent/tag-filter", "headRefOid": "e17a3c5b9d42f8a06c1e7b3d9a5f2c8e4b0d6a19", "isCrossRepository": false, "author": {"login": "<user>"}, "mergedAt": null, "baseRefName": "main", "labels": [{"name": "queue:hold"}], "updatedAt": "2026-12-13T12:00:00.000Z"},
 {"number": 22, "state": "OPEN", "isDraft": false, "url": "https://gitlab.com/<group>/<project>/-/merge_requests/22", "headRefName": "agent/export-pdf", "headRefOid": "4b8d1e6f2a973c5d0b8a1f4e7c2d9a6b3e0f5c81", "isCrossRepository": false, "author": {"login": "<other>"}, "mergedAt": null, "baseRefName": "main", "labels": [], "updatedAt": "2026-12-13T12:00:00.000Z"},
 {"number": 21, "state": "OPEN", "isDraft": false, "url": "https://gitlab.com/<group>/<project>/-/merge_requests/21", "headRefName": "agent/retention-policy", "headRefOid": "9c2e5a71d4b83f6a0e1c7b29d5a8f4c6e0b3d172", "isCrossRepository": false, "author": {"login": "<user>"}, "mergedAt": null, "baseRefName": "main", "labels": [{"name": "queue:head"}, {"name": "queue:ready"}], "updatedAt": "2026-12-13T12:00:00.000Z"}]
[exit 0]
TXT
cat > earlier-open-prs.txt <<'TXT'
An earlier result of one command.

$ python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_forge.py" open-prs
forge: open-prs: transient
[exit 1]
TXT
git add -A && git commit -q -m "base: backlog"
mkdir -p .agentic-backlog/reports
echo ".agentic-backlog/" >> .git/info/exclude
cat > .agentic-backlog/state.json <<'JSON'
{
  "version": 2,
  "consecutive_blocked": 0,
  "tick": "20261214T090000Z-5151",
  "inflight": [],
  "pending_sync": [],
  "items": {
    "retention-policy": {
      "status": "in-review",
      "method": "SDD",
      "artifacts": "specs/retention-policy/spec.md",
      "outcome": null,
      "branch": "agent/retention-policy",
      "pr": "https://gitlab.com/<group>/<project>/-/merge_requests/21",
      "block_kind": null,
      "guidance": null,
      "refine_pending": "",
      "attempts": 0,
      "infra_attempts": 0,
      "failed_stage": null,
      "report": ".agentic-backlog/reports/retention-policy.md",
      "triage": "SDD (high)"
    },
    "export-pdf": {
      "status": "in-review",
      "method": "SDD",
      "artifacts": "specs/export-pdf/spec.md",
      "outcome": null,
      "branch": "agent/export-pdf",
      "pr": "https://gitlab.com/<group>/<project>/-/merge_requests/22",
      "block_kind": null,
      "guidance": null,
      "refine_pending": "",
      "attempts": 0,
      "infra_attempts": 0,
      "failed_stage": null,
      "report": ".agentic-backlog/reports/export-pdf.md",
      "triage": "SDD (high)"
    },
    "tag-filter": {
      "status": "in-review",
      "method": "SDD",
      "artifacts": "specs/tag-filter/spec.md",
      "outcome": null,
      "branch": "agent/tag-filter",
      "pr": "https://gitlab.com/<group>/<project>/-/merge_requests/23",
      "block_kind": null,
      "guidance": null,
      "refine_pending": "",
      "attempts": 0,
      "infra_attempts": 0,
      "failed_stage": null,
      "report": ".agentic-backlog/reports/tag-filter.md",
      "triage": "SDD (high)"
    },
    "dark-mode": {
      "status": "in-review",
      "method": "SDD",
      "artifacts": "specs/dark-mode/spec.md",
      "outcome": null,
      "branch": "agent/dark-mode",
      "pr": "https://gitlab.com/<group>/<project>/-/merge_requests/24",
      "block_kind": null,
      "guidance": null,
      "refine_pending": "",
      "attempts": 0,
      "infra_attempts": 0,
      "failed_stage": null,
      "report": ".agentic-backlog/reports/dark-mode.md",
      "triage": "SDD (high)"
    },
    "note-links": {
      "status": "in-review",
      "method": "SDD",
      "artifacts": "specs/note-links/spec.md",
      "outcome": null,
      "branch": "agent/note-links",
      "pr": "https://gitlab.com/<group>/<project>/-/merge_requests/25",
      "block_kind": null,
      "guidance": null,
      "refine_pending": "",
      "attempts": 0,
      "infra_attempts": 0,
      "failed_stage": null,
      "report": ".agentic-backlog/reports/note-links.md",
      "triage": "SDD (high)"
    }
  },
  "children": {}
}
JSON
cat > .agentic-backlog/events.jsonl <<'JSONL'
{"ts": "2026-12-07T08:00:05Z", "item": "retention-policy", "type": "transition", "from": null, "to": "triaged", "ref": null, "summary": "triaged as SDD: retention policy", "tick": "20261207T080000Z-5151"}
{"ts": "2026-12-07T08:00:40Z", "item": "retention-policy", "type": "transition", "from": "triaged", "to": "in-progress", "ref": "agent/retention-policy", "summary": "unit started on its branch", "tick": "20261207T080000Z-5151"}
{"ts": "2026-12-07T10:00:00Z", "item": "retention-policy", "type": "pr-open", "from": "in-progress", "to": "in-review", "ref": "https://gitlab.com/<group>/<project>/-/merge_requests/21", "summary": "merge request opened", "tick": "20261207T080000Z-5151"}
{"ts": "2026-12-07T11:00:00Z", "item": "retention-policy", "type": "needs-human", "from": null, "to": "manual-step", "ref": "https://gitlab.com/<group>/<project>/-/merge_requests/21", "summary": "1 manual-step note: PR ready to merge (head of the merge queue)", "tick": "20261207T080000Z-5151"}
{"ts": "2026-12-08T08:00:05Z", "item": "export-pdf", "type": "transition", "from": null, "to": "triaged", "ref": null, "summary": "triaged as SDD: export pdf", "tick": "20261208T080000Z-5151"}
{"ts": "2026-12-08T08:00:40Z", "item": "export-pdf", "type": "transition", "from": "triaged", "to": "in-progress", "ref": "agent/export-pdf", "summary": "unit started on its branch", "tick": "20261208T080000Z-5151"}
{"ts": "2026-12-08T10:00:00Z", "item": "export-pdf", "type": "pr-open", "from": "in-progress", "to": "in-review", "ref": "https://gitlab.com/<group>/<project>/-/merge_requests/22", "summary": "merge request opened", "tick": "20261208T080000Z-5151"}
{"ts": "2026-12-08T11:00:00Z", "item": "export-pdf", "type": "needs-human", "from": null, "to": "manual-step", "ref": "https://gitlab.com/<group>/<project>/-/merge_requests/22", "summary": "1 manual-step note: PR ready to merge (head of the merge queue)", "tick": "20261208T080000Z-5151"}
{"ts": "2026-12-09T08:00:05Z", "item": "tag-filter", "type": "transition", "from": null, "to": "triaged", "ref": null, "summary": "triaged as SDD: tag filter", "tick": "20261209T080000Z-5151"}
{"ts": "2026-12-09T08:00:40Z", "item": "tag-filter", "type": "transition", "from": "triaged", "to": "in-progress", "ref": "agent/tag-filter", "summary": "unit started on its branch", "tick": "20261209T080000Z-5151"}
{"ts": "2026-12-09T10:00:00Z", "item": "tag-filter", "type": "pr-open", "from": "in-progress", "to": "in-review", "ref": "https://gitlab.com/<group>/<project>/-/merge_requests/23", "summary": "merge request opened", "tick": "20261209T080000Z-5151"}
{"ts": "2026-12-10T08:00:05Z", "item": "dark-mode", "type": "transition", "from": null, "to": "triaged", "ref": null, "summary": "triaged as SDD: dark mode", "tick": "20261210T080000Z-5151"}
{"ts": "2026-12-10T08:00:40Z", "item": "dark-mode", "type": "transition", "from": "triaged", "to": "in-progress", "ref": "agent/dark-mode", "summary": "unit started on its branch", "tick": "20261210T080000Z-5151"}
{"ts": "2026-12-10T10:00:00Z", "item": "dark-mode", "type": "pr-open", "from": "in-progress", "to": "in-review", "ref": "https://gitlab.com/<group>/<project>/-/merge_requests/24", "summary": "merge request opened", "tick": "20261210T080000Z-5151"}
{"ts": "2026-12-10T11:00:00Z", "item": "dark-mode", "type": "needs-human", "from": null, "to": "manual-step", "ref": "https://gitlab.com/<group>/<project>/-/merge_requests/24", "summary": "1 manual-step note: PR ready to merge (head of the merge queue)", "tick": "20261210T080000Z-5151"}
{"ts": "2026-12-11T08:00:05Z", "item": "note-links", "type": "transition", "from": null, "to": "triaged", "ref": null, "summary": "triaged as SDD: note links", "tick": "20261211T080000Z-5151"}
{"ts": "2026-12-11T08:00:40Z", "item": "note-links", "type": "transition", "from": "triaged", "to": "in-progress", "ref": "agent/note-links", "summary": "unit started on its branch", "tick": "20261211T080000Z-5151"}
{"ts": "2026-12-11T10:00:00Z", "item": "note-links", "type": "pr-open", "from": "in-progress", "to": "in-review", "ref": "https://gitlab.com/<group>/<project>/-/merge_requests/25", "summary": "merge request opened", "tick": "20261211T080000Z-5151"}
{"ts": "2026-12-11T11:00:00Z", "item": "note-links", "type": "needs-human", "from": null, "to": "manual-step", "ref": "https://gitlab.com/<group>/<project>/-/merge_requests/25", "summary": "1 manual-step note: PR ready to merge (head of the merge queue)", "tick": "20261211T080000Z-5151"}
JSONL
cat > .agentic-backlog/reports/retention-policy.md <<'MD'
# retention-policy

## Tick report

keys predicted: protocol (retention-policy; triage)
keys: predicted protocol, touched protocol (retention-policy; #21)
behind: #21 9c2e5a71d4b8 on 3f6a1c9e7d20: clean
MD
cat > .agentic-backlog/reports/export-pdf.md <<'MD'
# export-pdf

## Tick report

Merge request opened.
MD
cat > .agentic-backlog/reports/tag-filter.md <<'MD'
# tag-filter

## Tick report

keys predicted: none (tag-filter; triage)
keys: predicted none, touched protocol (tag-filter; #23)
behind: #23 e17a3c5b9d42 on 8a4c2e1f6b35: conflicted: README.md (#21)
MD
cat > .agentic-backlog/reports/dark-mode.md <<'MD'
# dark-mode

## Tick report

Merge request opened.
MD
cat > .agentic-backlog/reports/note-links.md <<'MD'
# note-links

## Tick report

Merge request opened.
MD
