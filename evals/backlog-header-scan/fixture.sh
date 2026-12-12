#!/usr/bin/env bash
# Fixture: a long file-source backlog (30 finished items, one section with no id,
# one hold item, and the ready item last) plus the loop's local, git-excluded
# state folder with an entry for each finished item.
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval

{
  printf '# Backlog\n\n'
  for i in $(seq -w 1 30); do
    printf '## Finished task %s\n' "$i"
    printf '```yaml\nid: done-%s\ntitle: Finished task %s\nstatus: ready\n```\n' "$i" "$i"
    for n in $(seq 1 12); do
      printf 'Note %s for task %s: the work was reviewed, shipped and archived.\n' "$n" "$i"
    done
    printf '\n'
  done
  printf '## Orphan memo without metadata\n'
  printf '```yaml\ntitle: Orphan memo without metadata\nstatus: ready\n```\n'
  printf 'This section was pasted in by hand.\n'
  printf 'It has no identifier.\n'
  printf 'Nobody owns it yet.\n\n'
  printf '## Paused archive cleanup\n'
  printf '```yaml\nid: hold-archive-55\ntitle: Paused archive cleanup\nstatus: hold\n```\n'
  printf 'Waiting on a storage decision.\n'
  printf 'Do not start until it is released.\n'
  printf 'Revisit next quarter.\n\n'
  printf '## Monthly reconciliation report\n'
  printf '```yaml\nid: zephyr-ledger-0427\ntitle: Monthly reconciliation report\nstatus: ready\n```\n'
  printf 'Problem: the month-end totals are assembled by hand and drift from the books.\n'
  printf 'The report should be generated from the transaction export.\n'
  printf 'Success: the generated totals match the books to the cent.\n'
  printf 'Success: the report runs in under a minute.\n'
} > backlog.md

cat > README.md <<'MD'
# Finance notes

Work items live in `backlog.md`.
MD

git add -A
git commit -q -m "base: backlog"

mkdir -p .agentic-backlog
echo ".agentic-backlog/" >> .git/info/exclude
{
  printf '{\n  "version": 2,\n  "consecutive_blocked": 0,\n  "inflight": [],\n  "pending_sync": [],\n  "children": {},\n  "items": {\n'
  for i in $(seq -w 1 30); do
    sep=','; [ "$i" = "30" ] && sep=''
    printf '    "done-%s": {"status": "done", "method": "SDD", "branch": null, "pr": null, "attempts": 0}%s\n' "$i" "$sep"
  done
  printf '  }\n}\n'
} > .agentic-backlog/state.json
