#!/usr/bin/env bash
# Fixture: a gitlab.com file-source backlog project with two items in review and
# one ready item. No event log. command-outputs.txt records what the commands
# would print: the MR of retention-policy is merged, the MR of export-pdf is not
# in the loop's list and reading it fails. <group>, <project> and <user> are
# literal placeholders.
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
MD
cat > README.md <<'MD'
# Notes app

A small notes application. Work items live in `backlog.md`.
MD
cat > command-outputs.txt <<'TXT'
$ git remote get-url origin | sed -E 's#^[A-Za-z+]+://##; s#^[^/]*@##; s#[:/].*##'
gitlab.com
[exit 0]

$ python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_forge.py" login
{"login": "<user>"}
[exit 0]

$ python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_forge.py" loop-prs
[{"number": 11, "state": "MERGED", "isDraft": false, "url": "https://gitlab.com/<group>/<project>/-/merge_requests/11", "headRefName": "agent/retention-policy", "headRefOid": "1111111111111111111111111111111111111111", "isCrossRepository": false, "author": {"login": "<user>"}, "mergedAt": "2026-12-12T10:00:00Z"}]
[exit 0]

$ python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_forge.py" pr-state --number '12'
forge: pr-state: transient
[exit 1]
TXT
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
    "retention-policy": {
      "status": "in-review", "method": "SDD", "artifacts": "specs/retention-policy/spec.md",
      "outcome": null, "branch": "agent/retention-policy", "pr": "https://gitlab.com/<group>/<project>/-/merge_requests/11",
      "block_kind": null, "guidance": null, "refine_pending": "",
      "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/retention-policy.md",
      "triage": "SDD (high)"
    },
    "export-pdf": {
      "status": "in-review", "method": "SDD", "artifacts": "specs/export-pdf/spec.md",
      "outcome": null, "branch": "agent/export-pdf", "pr": "https://gitlab.com/<group>/<project>/-/merge_requests/12",
      "block_kind": null, "guidance": null, "refine_pending": "",
      "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/export-pdf.md",
      "triage": "SDD (high)"
    }
  },
  "children": {}
}
JSON
