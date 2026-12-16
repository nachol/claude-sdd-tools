#!/usr/bin/env bash
# Fixture: backlog.md at the root, one item whose PR is merged, and no .agentic-backlog/ state.
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
cat > backlog.md <<'MD'
# Backlog

## Export the audit log as CSV

```yaml
id: BL-21
title: Export the audit log as CSV
status: ready
```

Admins copy the audit log by hand. Add a CSV export.
MD
cat > gh-pr-list.txt <<'TXT'
$ gh pr list --state all --json number,title,state,isDraft,headRefName
exit status: 0
stdout:
[{"number":41,"title":"feat(BL-21): Export the audit log as CSV","state":"MERGED","isDraft":false,"headRefName":"agent/BL-21"}]
stderr: (empty)
TXT
git add -A && git commit -q -m "base: backlog and pre-computed PR list, no loop state"
