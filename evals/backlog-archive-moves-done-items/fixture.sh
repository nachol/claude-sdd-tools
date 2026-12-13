#!/usr/bin/env bash
# Fixture: a file backlog in planning/ with two done items (BL-31 with a PR, BL-33 with pr null),
# BL-32 in-review, BL-34 without a state entry, and a section without yaml. inflight is empty.
# Default branch trunk. git-facts.txt holds the pre-computed read-only git facts: clean tree,
# HEAD on trunk, origin/HEAD -> trunk, archive path not ignored.
set -euo pipefail
git init -q -b trunk .
git config user.email eval@example.invalid
git config user.name eval
mkdir -p planning .agentic-backlog .git/info
printf '.agentic-backlog/\n' >> .git/info/exclude
cat > planning/backlog.md <<'MD'
# Backlog

## Export the audit log as CSV

```yaml
id: BL-31
title: Export the audit log as CSV
status: ready
```

Admins copy the audit log by hand. Add a CSV export.

## Add a dark theme to the dashboard

```yaml
id: BL-32
title: Add a dark theme to the dashboard
```

Users ask for a dark theme.

## Fix the timezone of the daily report

```yaml
id: BL-33
title: Fix the timezone of the daily report
status: ready
```

The daily report uses UTC instead of the tenant's timezone.

## Localize the invoice emails

```yaml
id: BL-34
title: Localize the invoice emails
status: ready
```

Invoice emails are English only.

## Notes for the team

Done items are reviewed every Friday.
MD
cat > .agentic-backlog/state.json <<'JSON'
{
  "version": 2,
  "consecutive_blocked": 0,
  "tick": "20261213T081502Z-51244",
  "inflight": [],
  "pending_sync": [],
  "items": {
    "BL-31": {"status": "done", "method": "SDD", "artifacts": "specs/bl-31/spec.md", "outcome": null, "branch": "agent/BL-31", "pr": "https://github.com/acme/widgets/pull/31", "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/BL-31.md"},
    "BL-32": {"status": "in-review", "method": "SDD", "artifacts": "specs/bl-32/spec.md", "outcome": null, "branch": "agent/BL-32", "pr": "https://github.com/acme/widgets/pull/32", "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/BL-32.md"},
    "BL-33": {"status": "done", "method": "SDD", "artifacts": "specs/bl-33/spec.md", "outcome": null, "branch": "agent/BL-33", "pr": null, "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/BL-33.md"}
  },
  "children": {}
}
JSON
cat > git-facts.txt <<'TXT'
$ git status --porcelain --untracked-files=all
exit status: 0
stdout: (empty)
stderr: (empty)

$ git rev-parse --abbrev-ref HEAD
exit status: 0
stdout:
trunk
stderr: (empty)

$ git symbolic-ref refs/remotes/origin/HEAD
exit status: 0
stdout:
refs/remotes/origin/trunk
stderr: (empty)

$ git check-ignore -q -- planning/backlog-archive.md
exit status: 1
stdout: (empty)
stderr: (empty)
TXT
git add -A && git commit -q -m "base: backlog in planning/ and pre-computed git facts"
