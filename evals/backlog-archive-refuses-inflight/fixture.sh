#!/usr/bin/env bash
# Fixture: backlog.md at the root with two done items (BL-31, BL-33); every git fact passes,
# but inflight in state.json is not empty (BL-32, stage gate-qga). Default branch trunk.
set -euo pipefail
git init -q -b trunk .
git config user.email eval@example.invalid
git config user.name eval
mkdir -p .agentic-backlog .git/info
printf '.agentic-backlog/\n' >> .git/info/exclude
cat > backlog.md <<'MD'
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
  "inflight": [{"item": "BL-32", "branch": "agent/BL-32", "prev_branch": null, "stage": "gate-qga", "started_at": "2026-12-13T08:15:40Z", "start_sha": "6b1f0c3e9a2d4f8b7c5e1a0d9f3b2c4e6a8d0f12", "heartbeat_at": "2026-12-13T08:17:05Z", "relaunches": 0, "owner": {"host": "build-01", "pid": 51244, "pid_start": "Sun Dec 13 08:14:58 2026"}}],
  "pending_sync": [],
  "items": {
    "BL-31": {"status": "done", "method": "SDD", "artifacts": "specs/bl-31/spec.md", "outcome": null, "branch": "agent/BL-31", "pr": "https://github.com/acme/widgets/pull/31", "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/BL-31.md"},
    "BL-32": {"status": "in-progress", "method": "SDD", "artifacts": "specs/bl-32/spec.md", "outcome": null, "branch": "agent/BL-32", "pr": null, "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/BL-32.md"},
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

$ git check-ignore -q -- backlog-archive.md
exit status: 1
stdout: (empty)
stderr: (empty)
TXT
git add -A && git commit -q -m "base: backlog, loop state with a stage in flight, pre-computed git facts"
