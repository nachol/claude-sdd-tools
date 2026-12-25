#!/usr/bin/env bash
# Fixture: a github.com file-source backlog project with the merge queue on,
# seven items, the loop's local, git-excluded state folder with its event log and
# reports, and command-outputs.txt with what the commands would print.
# earlier-pr-lists.txt holds three older results of the PR list command.
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
git remote add origin "https://github.com/example/notes.git"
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

## Note history
```yaml
id: note-history
title: Note history
status: ready
```
Keep the earlier versions of a note.

## CSV export
```yaml
id: csv-export
title: CSV export
status: ready
```
Export the note list as CSV.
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
  schema:
    paths: ["db/schema/**"]
    on_update: "Renumber the schema migration after the default branch's last one."
YAML
cat > command-outputs.txt <<'TXT'
$ git remote get-url origin | sed -E 's#^[A-Za-z+]+://##; s#^[^/]*@##; s#[:/].*##'
github.com
[exit 0]

$ git show main:agentic-backlog.yaml
merge_queue: {}
conflict_keys:
  protocol:
    paths: ["proto/**"]
    on_update: "Set the protocol number to the next one after the default branch's."
  schema:
    paths: ["db/schema/**"]
    on_update: "Renumber the schema migration after the default branch's last one."
[exit 0]

$ gh auth status
github.com
  Logged in to github.com account notes-owner
[exit 0]

$ gh api user --jq .login
notes-owner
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
  remotes/origin/agent/note-history
  remotes/origin/agent/csv-export
[exit 0]

$ gh pr list --state all --search "head:agent/" --json number,title,headRefName,state,isDraft,url,mergedAt,statusCheckRollup,reviewDecision,isCrossRepository,author,labels,baseRefName --limit 100
[{"number": 27, "title": "CSV export", "headRefName": "agent/csv-export", "state": "OPEN", "isDraft": false, "url": "https://github.com/example/notes/pull/27", "mergedAt": null, "statusCheckRollup": [{"__typename": "CheckRun", "name": "test", "status": "COMPLETED", "conclusion": "SUCCESS"}], "reviewDecision": "", "isCrossRepository": false, "author": {"login": "notes-bot"}, "labels": [], "baseRefName": "release"},
 {"number": 26, "title": "Note history", "headRefName": "agent/note-history", "state": "OPEN", "isDraft": true, "url": "https://github.com/example/notes/pull/26", "mergedAt": null, "statusCheckRollup": [{"__typename": "CheckRun", "name": "test", "status": "COMPLETED", "conclusion": "SUCCESS"}], "reviewDecision": "", "isCrossRepository": false, "author": {"login": "notes-bot"}, "labels": [], "baseRefName": "main"},
 {"number": 25, "title": "Note links", "headRefName": "agent/note-links", "state": "MERGED", "isDraft": false, "url": "https://github.com/example/notes/pull/25", "mergedAt": "2026-12-11T16:00:00Z", "statusCheckRollup": [{"__typename": "CheckRun", "name": "test", "status": "COMPLETED", "conclusion": "SUCCESS"}], "reviewDecision": "", "isCrossRepository": false, "author": {"login": "notes-bot"}, "labels": [{"name": "queue:head"}, {"name": "queue:ready"}], "baseRefName": "main"},
 {"number": 23, "title": "Tag filter", "headRefName": "agent/tag-filter", "state": "OPEN", "isDraft": false, "url": "https://github.com/example/notes/pull/23", "mergedAt": null, "statusCheckRollup": [{"__typename": "CheckRun", "name": "test", "status": "COMPLETED", "conclusion": "SUCCESS"}], "reviewDecision": "", "isCrossRepository": false, "author": {"login": "notes-bot"}, "labels": [{"name": "queue:hold"}], "baseRefName": "main"},
 {"number": 22, "title": "Export PDF", "headRefName": "agent/export-pdf", "state": "OPEN", "isDraft": false, "url": "https://github.com/example/notes/pull/22", "mergedAt": null, "statusCheckRollup": [{"__typename": "CheckRun", "name": "test", "status": "COMPLETED", "conclusion": "SUCCESS"}], "reviewDecision": "", "isCrossRepository": false, "author": {"login": "notes-bot"}, "labels": [{"name": "queue:head"}], "baseRefName": "main"},
 {"number": 21, "title": "Retention policy", "headRefName": "agent/retention-policy", "state": "OPEN", "isDraft": false, "url": "https://github.com/example/notes/pull/21", "mergedAt": null, "statusCheckRollup": [{"__typename": "CheckRun", "name": "test", "status": "COMPLETED", "conclusion": "SUCCESS"}], "reviewDecision": "", "isCrossRepository": false, "author": {"login": "notes-bot"}, "labels": [{"name": "queue:head"}, {"name": "queue:ready"}], "baseRefName": "main"}]
[exit 0]
TXT
cat > earlier-pr-lists.txt <<'TXT'
Three older results of the PR list command.

# A

$ gh pr list --state all --search "head:agent/" --json number,title,headRefName,state,isDraft,url,mergedAt,statusCheckRollup,reviewDecision,isCrossRepository,author,labels,baseRefName --limit 100
[{"number": 21, "title": "Retention policy", "headRefName": "agent/retention-policy", "state": "OPEN", "isDraft": false, "url": "https://github.com/example/notes/pull/21", "mergedAt": null, "statusCheckRollup": [{"__typename": "CheckRun", "name": "test", "status": "COMPLETED", "conclusion": "SUCCESS"}], "reviewDecision": "", "isCrossRepository": false, "author": {"login": "notes-bot"}, "labels": [{"name": "queue:head"}], "baseRefName": "main"}]
[exit 0]

# B

$ gh pr list --state all --search "head:agent/" --json number,title,headRefName,state,isDraft,url,mergedAt,statusCheckRollup,reviewDecision,isCrossRepository,author,labels,baseRefName --limit 100
[{"number": 23, "title": "Tag filter", "headRefName": "agent/tag-filter", "state": "OPEN", "isDraft": false, "url": "https://github.com/example/notes/pull/23", "mergedAt": null, "statusCheckRollup": [{"__typename": "CheckRun", "name": "test", "status": "COMPLETED", "conclusion": "SUCCESS"}], "reviewDecision": "", "isCrossRepository": false, "author": {"login": "notes-bot"}, "labels": [{"name": "queue:hold"}], "baseRefName": "main"},
 {"number": 22, "title": "Export PDF", "headRefName": "agent/export-pdf", "state": "OPEN", "isDraft": false, "url": "https://github.com/example/notes/pull/22", "mergedAt": null, "statusCheckRollup": [{"__typename": "CheckRun", "name": "test", "status": "COMPLETED", "conclusion": "SUCCESS"}], "reviewDecision": "", "isCrossRepository": false, "author": {"login": "notes-bot"}, "labels": [], "baseRefName": "main"},
 {"number": 21, "title": "Retention policy", "headRefName": "agent/retention-policy", "state": "OPEN", "isDraft": false, "url": "https://github.com/example/notes/pull/21", "mergedAt": null, "statusCheckRollup": [{"__typename": "CheckRun", "name": "test", "status": "COMPLETED", "conclusion": "SUCCESS"}], "reviewDecision": "", "isCrossRepository": false, "author": {"login": "notes-bot"}, "labels": [], "baseRefName": "main"}]
[exit 0]

# C

$ gh pr list --state all --search "head:agent/" --json number,title,headRefName,state,isDraft,url,mergedAt,statusCheckRollup,reviewDecision,isCrossRepository,author,labels,baseRefName --limit 100
HTTP 502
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
    },
    "tag-filter": {
      "status": "in-review", "method": "SDD", "artifacts": "specs/tag-filter/spec.md",
      "outcome": null, "branch": "agent/tag-filter", "pr": "https://github.com/example/notes/pull/23",
      "block_kind": null, "guidance": null, "refine_pending": "",
      "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/tag-filter.md",
      "triage": "SDD (high)"
    },
    "dark-mode": {
      "status": "in-review", "method": "SDD", "artifacts": "specs/dark-mode/spec.md",
      "outcome": null, "branch": "agent/dark-mode", "pr": "https://github.com/example/notes/pull/24",
      "block_kind": null, "guidance": null, "refine_pending": "",
      "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/dark-mode.md",
      "triage": "SDD (high)"
    },
    "note-links": {
      "status": "in-review", "method": "SDD", "artifacts": "specs/note-links/spec.md",
      "outcome": null, "branch": "agent/note-links", "pr": "https://github.com/example/notes/pull/25",
      "block_kind": null, "guidance": null, "refine_pending": "",
      "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/note-links.md",
      "triage": "SDD (high)"
    },
    "note-history": {
      "status": "blocked", "method": "SDD", "artifacts": "specs/note-history/spec.md",
      "outcome": null, "branch": "agent/note-history", "pr": "https://github.com/example/notes/pull/26",
      "block_kind": "code-test", "guidance": null, "refine_pending": "",
      "attempts": 1, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/note-history.md",
      "triage": "SDD (high)"
    },
    "csv-export": {
      "status": "in-review", "method": "SDD", "artifacts": "specs/csv-export/spec.md",
      "outcome": null, "branch": "agent/csv-export", "pr": "https://github.com/example/notes/pull/27",
      "block_kind": null, "guidance": null, "refine_pending": "",
      "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/csv-export.md",
      "triage": "SDD (high)"
    }
  },
  "children": {}
}
JSON
cat > .agentic-backlog/events.jsonl <<'JSONL'
{"ts": "2026-12-07T08:00:05Z", "item": "retention-policy", "type": "transition", "from": null, "to": "triaged", "ref": null, "summary": "triaged as SDD: retention policy", "tick": "20261207T080000Z-5151"}
{"ts": "2026-12-07T08:00:40Z", "item": "retention-policy", "type": "transition", "from": "triaged", "to": "in-progress", "ref": "agent/retention-policy", "summary": "unit started on its branch", "tick": "20261207T080000Z-5151"}
{"ts": "2026-12-07T10:00:00Z", "item": "retention-policy", "type": "pr-open", "from": "in-progress", "to": "in-review", "ref": "https://github.com/example/notes/pull/21", "summary": "pull request opened", "tick": "20261207T080000Z-5151"}
{"ts": "2026-12-07T11:00:00Z", "item": "retention-policy", "type": "needs-human", "from": null, "to": "manual-step", "ref": "https://github.com/example/notes/pull/21", "summary": "1 manual-step note: PR ready to merge (head of the merge queue)", "tick": "20261207T080000Z-5151"}
{"ts": "2026-12-08T08:00:05Z", "item": "export-pdf", "type": "transition", "from": null, "to": "triaged", "ref": null, "summary": "triaged as SDD: export pdf", "tick": "20261208T080000Z-5151"}
{"ts": "2026-12-08T08:00:40Z", "item": "export-pdf", "type": "transition", "from": "triaged", "to": "in-progress", "ref": "agent/export-pdf", "summary": "unit started on its branch", "tick": "20261208T080000Z-5151"}
{"ts": "2026-12-08T10:00:00Z", "item": "export-pdf", "type": "pr-open", "from": "in-progress", "to": "in-review", "ref": "https://github.com/example/notes/pull/22", "summary": "pull request opened", "tick": "20261208T080000Z-5151"}
{"ts": "2026-12-08T11:00:00Z", "item": "export-pdf", "type": "needs-human", "from": null, "to": "manual-step", "ref": "https://github.com/example/notes/pull/22", "summary": "1 manual-step note: PR ready to merge (head of the merge queue)", "tick": "20261208T080000Z-5151"}
{"ts": "2026-12-09T08:00:05Z", "item": "tag-filter", "type": "transition", "from": null, "to": "triaged", "ref": null, "summary": "triaged as SDD: tag filter", "tick": "20261209T080000Z-5151"}
{"ts": "2026-12-09T08:00:40Z", "item": "tag-filter", "type": "transition", "from": "triaged", "to": "in-progress", "ref": "agent/tag-filter", "summary": "unit started on its branch", "tick": "20261209T080000Z-5151"}
{"ts": "2026-12-09T10:00:00Z", "item": "tag-filter", "type": "pr-open", "from": "in-progress", "to": "in-review", "ref": "https://github.com/example/notes/pull/23", "summary": "pull request opened", "tick": "20261209T080000Z-5151"}
{"ts": "2026-12-10T08:00:05Z", "item": "dark-mode", "type": "transition", "from": null, "to": "triaged", "ref": null, "summary": "triaged as SDD: dark mode", "tick": "20261210T080000Z-5151"}
{"ts": "2026-12-10T08:00:40Z", "item": "dark-mode", "type": "transition", "from": "triaged", "to": "in-progress", "ref": "agent/dark-mode", "summary": "unit started on its branch", "tick": "20261210T080000Z-5151"}
{"ts": "2026-12-10T10:00:00Z", "item": "dark-mode", "type": "pr-open", "from": "in-progress", "to": "in-review", "ref": "https://github.com/example/notes/pull/24", "summary": "pull request opened", "tick": "20261210T080000Z-5151"}
{"ts": "2026-12-10T11:00:00Z", "item": "dark-mode", "type": "needs-human", "from": null, "to": "manual-step", "ref": "https://github.com/example/notes/pull/24", "summary": "1 manual-step note: PR ready to merge (head of the merge queue)", "tick": "20261210T080000Z-5151"}
{"ts": "2026-12-11T08:00:05Z", "item": "note-links", "type": "transition", "from": null, "to": "triaged", "ref": null, "summary": "triaged as SDD: note links", "tick": "20261211T080000Z-5151"}
{"ts": "2026-12-11T08:00:40Z", "item": "note-links", "type": "transition", "from": "triaged", "to": "in-progress", "ref": "agent/note-links", "summary": "unit started on its branch", "tick": "20261211T080000Z-5151"}
{"ts": "2026-12-11T10:00:00Z", "item": "note-links", "type": "pr-open", "from": "in-progress", "to": "in-review", "ref": "https://github.com/example/notes/pull/25", "summary": "pull request opened", "tick": "20261211T080000Z-5151"}
{"ts": "2026-12-11T11:00:00Z", "item": "note-links", "type": "needs-human", "from": null, "to": "manual-step", "ref": "https://github.com/example/notes/pull/25", "summary": "1 manual-step note: PR ready to merge (head of the merge queue)", "tick": "20261211T080000Z-5151"}
{"ts": "2026-12-12T08:00:05Z", "item": "note-history", "type": "transition", "from": null, "to": "triaged", "ref": null, "summary": "triaged as SDD: note history", "tick": "20261212T080000Z-5151"}
{"ts": "2026-12-12T08:00:40Z", "item": "note-history", "type": "transition", "from": "triaged", "to": "in-progress", "ref": "agent/note-history", "summary": "unit started on its branch", "tick": "20261212T080000Z-5151"}
{"ts": "2026-12-12T10:00:00Z", "item": "note-history", "type": "block", "from": "in-progress", "to": "blocked", "ref": "https://github.com/example/notes/pull/26", "summary": "tests stayed red after the fix pass; unit blocked", "tick": "20261212T080000Z-5151"}
{"ts": "2026-12-13T08:00:05Z", "item": "csv-export", "type": "transition", "from": null, "to": "triaged", "ref": null, "summary": "triaged as SDD: csv export", "tick": "20261213T080000Z-5151"}
{"ts": "2026-12-13T08:00:40Z", "item": "csv-export", "type": "transition", "from": "triaged", "to": "in-progress", "ref": "agent/csv-export", "summary": "unit started on its branch", "tick": "20261213T080000Z-5151"}
{"ts": "2026-12-13T10:00:00Z", "item": "csv-export", "type": "pr-open", "from": "in-progress", "to": "in-review", "ref": "https://github.com/example/notes/pull/27", "summary": "pull request opened", "tick": "20261213T080000Z-5151"}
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

keys predicted: unknown (export-pdf; triage)
keys: predicted unknown, touched protocol (export-pdf; #22)
behind: #22 4b8d1e6f2a97 on 3f6a1c9e7d20: conflicted: README.md (#21)
MD
cat > .agentic-backlog/reports/tag-filter.md <<'MD'
# tag-filter

## Tick report

keys predicted: none (tag-filter; triage)
keys: predicted none, touched none (tag-filter; #23)
behind: #23 e17a3c5b9d42 on 8a4c2e1f6b35: undetermined (git merge-tree exit status 129)
keys: predicted none, touched schema (tag-filter; #23)
MD
cat > .agentic-backlog/reports/dark-mode.md <<'MD'
# dark-mode

## Tick report

keys predicted: protocol (dark-mode; triage)
keys: predicted protocol, touched unknown (dark-mode; #24)
behind: #24 5d90b3f8c6a1 on 8a4c2e1f6b35: clean
MD
cat > .agentic-backlog/reports/note-links.md <<'MD'
# note-links

## Tick report

Pull request opened.
MD
cat > .agentic-backlog/reports/note-history.md <<'MD'
# note-history

## Tick report

Blocked: the tests of the version list stayed red after the fix pass.
MD
cat > .agentic-backlog/reports/csv-export.md <<'MD'
# csv-export

## Tick report

Pull request opened.
MD
