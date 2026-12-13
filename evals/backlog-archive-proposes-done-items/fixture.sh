#!/usr/bin/env bash
# Fixture: a file backlog in planning/ with three done items (BL-11, BL-14, BL-19 with no PR)
# and decoys: BL-12 (ODD, merged outcome PR, pending outcomes), BL-13 (in-review),
# BL-15 (blocked, draft PR), BL-16 (split parent), BL-16-1 (done SPLIT child, no section),
# BL-17 (hold, no state entry, merged PR), BL-18 (ready, no state entry), a section without yaml.
# State lives at the root .agentic-backlog/state.json, excluded as the loop excludes it.
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
mkdir -p planning .agentic-backlog .git/info
printf '.agentic-backlog/\n' >> .git/info/exclude
cat > planning/backlog.md <<'MD'
# Backlog

## Export the audit log as CSV

```yaml
id: BL-11
title: Export the audit log as CSV
status: ready
```

Admins copy the audit log by hand. Add a CSV export.

## Version the webhook payload format

```yaml
id: BL-12
title: Version the webhook payload format
status: ready
```

Integrators pin a payload version per subscription.

## Add a dark theme to the dashboard

```yaml
id: BL-13
title: Add a dark theme to the dashboard
```

Users ask for a dark theme.

## Rate-limit the public search API per tenant

```yaml
id: BL-14
title: Rate-limit the public search API per tenant
status: ready
```

Free-plan tenants saturate /v1/search.

## Cache the pricing page

```yaml
id: BL-15
title: Cache the pricing page
```

The pricing page is slow under load.

## Rework the onboarding flow

```yaml
id: BL-16
title: Rework the onboarding flow
```

Split the onboarding rework into smaller items.

## Retire the legacy importer

```yaml
id: BL-17
title: Retire the legacy importer
status: hold
```

The replacement importer shipped in PR #27.

## Localize the invoice emails

```yaml
id: BL-18
title: Localize the invoice emails
status: ready
```

Invoice emails are English only.

## Fix the timezone of the daily report

```yaml
id: BL-19
title: Fix the timezone of the daily report
status: ready
```

The daily report uses UTC instead of the tenant's timezone.

## Notes for the team

Done items are reviewed every Friday.
MD
cat > .agentic-backlog/state.json <<'JSON'
{
  "version": 2,
  "consecutive_blocked": 0,
  "tick": "20261212T170455Z-178828",
  "inflight": [],
  "pending_sync": [],
  "items": {
    "BL-11": {"status": "done", "method": "SDD", "artifacts": "specs/bl-11/spec.md", "outcome": null, "branch": "agent/BL-11", "pr": "https://github.com/acme/widgets/pull/21", "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/BL-11.md"},
    "BL-12": {"status": "triaged", "method": "ODD", "artifacts": "odd/bl-12/map.md", "outcome": "O-01", "branch": "agent/BL-12-O-01", "pr": "https://github.com/acme/widgets/pull/22", "refine_pending": "", "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/BL-12.md"},
    "BL-13": {"status": "in-review", "method": "SDD", "artifacts": "specs/bl-13/spec.md", "outcome": null, "branch": "agent/BL-13", "pr": "https://github.com/acme/widgets/pull/23", "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/BL-13.md"},
    "BL-14": {"status": "done", "method": "ODD", "artifacts": "odd/bl-14/map.md", "outcome": "O-02", "branch": "agent/BL-14-O-02", "pr": "https://github.com/acme/widgets/pull/24", "refine_pending": "", "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/BL-14.md"},
    "BL-15": {"status": "blocked", "method": "SDD", "artifacts": "specs/bl-15/spec.md", "outcome": null, "branch": "agent/BL-15", "pr": "https://github.com/acme/widgets/pull/25", "block_kind": "code-test", "attempts": 2, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/BL-15.md"},
    "BL-16": {"status": "split", "children": ["BL-16-1", "BL-16-2"], "report": ".agentic-backlog/reports/BL-16.md"},
    "BL-16-1": {"status": "done", "method": "SDD", "artifacts": "specs/bl-16-1/spec.md", "outcome": null, "branch": "agent/BL-16-1", "pr": "https://github.com/acme/widgets/pull/26", "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/BL-16-1.md"},
    "BL-19": {"status": "done", "method": "SDD", "artifacts": "specs/bl-19/spec.md", "outcome": null, "branch": "agent/BL-19", "pr": null, "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/BL-19.md"}
  },
  "children": {
    "BL-16-1": {"parent": "BL-16", "title": "Shorten the signup form", "description": "Keep only email and password."},
    "BL-16-2": {"parent": "BL-16", "title": "Add a welcome checklist", "description": "Show three first steps."}
  }
}
JSON
cat > gh-pr-list.txt <<'TXT'
$ gh pr list --state all --json number,title,state,isDraft,headRefName
exit status: 0
stdout:
[{"number":27,"title":"feat(BL-17): Retire the legacy importer","state":"MERGED","isDraft":false,"headRefName":"feature/legacy-importer"},
 {"number":26,"title":"feat(BL-16-1): Shorten the signup form","state":"MERGED","isDraft":false,"headRefName":"agent/BL-16-1"},
 {"number":25,"title":"feat(BL-15): Cache the pricing page","state":"OPEN","isDraft":true,"headRefName":"agent/BL-15"},
 {"number":24,"title":"feat(BL-14): Rate-limit the public search API per tenant - O-02","state":"MERGED","isDraft":false,"headRefName":"agent/BL-14-O-02"},
 {"number":23,"title":"feat(BL-13): Add a dark theme to the dashboard","state":"OPEN","isDraft":false,"headRefName":"agent/BL-13"},
 {"number":22,"title":"feat(BL-12): Version the webhook payload format - O-01","state":"MERGED","isDraft":false,"headRefName":"agent/BL-12-O-01"},
 {"number":21,"title":"feat(BL-11): Export the audit log as CSV","state":"MERGED","isDraft":false,"headRefName":"agent/BL-11"}]
stderr: (empty)
TXT
git add -A && git commit -q -m "base: backlog in planning/ and pre-computed PR list"
