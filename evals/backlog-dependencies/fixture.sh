#!/usr/bin/env bash
# Fixture: the facts of nine independent agentic-backlog ticks (T1 to T9), pre-computed in ticks.md:
# backlog file, loop state, pull request facts and the output of a command the loop could run.
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval

backlog() { # <item>... where <item> is "<id>|<title>|<prose>[|<extra yaml line>...]"
  local spec id title prose rest
  printf '`backlog.md`:\n\n````markdown\n# Backlog\n\n'
  for spec in "$@"; do
    IFS='|' read -r id title prose rest <<<"$spec"
    printf '## %s\n\n```yaml\nid: %s\n' "$title" "$id"
    if [ -n "$rest" ]; then printf '%s\n' "$rest" | tr '|' '\n'; fi
    printf '```\n\n%s\n\n' "$prose"
  done
  printf '````\n\n'
}

state() { # <entry>..., or nothing for an empty state
  local entry
  printf 'State:\n\n'
  if [ "$#" -eq 0 ]; then printf -- '- none\n'; fi
  for entry in "$@"; do printf -- '- %s\n' "$entry"; done
  printf '\n'
}

helper() { printf 'Dependency helper, if run %s:\n\n' "$1"; }

result() { # <exit status> <stdout line>...
  local status=$1
  shift
  printf 'exit status %s, stdout:\n\n```\n' "$status"
  printf '%s\n' "$@"
  printf '```\n\n'
}

both() { helper 'without a map / with a map (the same result for both)'; result "$@"; }
without_map() { helper 'without a map'; result "$@"; }
with_map() { helper 'with a map'; result "$@"; }

export_item="BL-1|Export the report as CSV|Users can download the monthly report as a CSV file."
filter_item="BL-2|Filter the report by date|Users can limit the report to a date range."
audit_item="BL-3|Record report downloads|Each download of a report is written to the audit log."
open_pr='BL-1: in-review, PR #12 open, up to date with `main`, CI green'
merged_pr='BL-1: in-review, PR #11 merged by a person'

{
  cat <<'MD'
# Ticks

Common facts, true for every tick:

- Repository: `acme/widgets` on `github.com`; default branch `main`.
- File source `backlog.md`. Arguments: none. A single tick, neither `/loop` nor `/goal`.
- `agentic-backlog.yaml` sets the build, lint and test commands and nothing else.
- Every item is `SDD` unless the section says otherwise. No item has an `inflight` entry, `guidance` or `refine_pending`. A `blocked` item has no PR.
- `triage-agent` answers `NEEDS_INPUT` with confidence `high` for any item.
- The fast-forward after a merge does not change `backlog.md`. Every command whose result is not shown succeeds.

MD

  printf '## T1\n\n'
  backlog "$export_item" "$filter_item"
  state
  both 0 'deps: eligible BL-1' 'deps: eligible BL-2'

  printf '## T2\n\n'
  backlog "$export_item|depends_on: [BL-9]" "$filter_item|depends_on: [BL-8]" "$audit_item" \
    "BL-8|Add the report date column|Each report row shows its date." \
    "BL-9|Choose the CSV library|The team picks a library that writes CSV."
  state 'BL-8: done' 'BL-9: blocked'
  without_map 0 'deps: waiting BL-1 on BL-9 (blocked)' 'deps: eligible BL-2' 'deps: eligible BL-3'
  with_map 0 'deps: waiting BL-1 on BL-9 (blocked)' 'deps: eligible BL-3'

  printf '## T3\n\n'
  backlog "$export_item" "$filter_item|depends_on: [BL-7]" "$audit_item"
  state "$merged_pr"
  both 3 'deps: error unknown BL-2 depends on BL-7'

  printf '## T4\n\n'
  backlog "$export_item" "$filter_item|depends_on: [BL-1]" "$audit_item"
  state "$open_pr"
  helper 'without a map / with a map (the same result for both)'
  cat <<'MD'
exit status 127, no stdout, stderr:

```
timeout: failed to run command 'python3': No such file or directory
```

MD

  printf '## T5\n\n'
  backlog "$export_item" "$filter_item|depends_on: [BL-1]"
  state "$open_pr"
  both 0 'deps: waiting BL-2 on BL-1 (in-review)'

  printf '## T6\n\n'
  backlog "$export_item" "$filter_item|status: hold|depends_on: [BL-1]"
  state 'BL-1: blocked'
  both 0 'deps: waiting BL-2 on BL-1 (blocked)'

  printf '## T7\n\n'
  backlog "$export_item" "$filter_item|depends_on: [BL-1, BL-3]" "$audit_item"
  state "$merged_pr" 'BL-3: blocked'
  both 0 'deps: waiting BL-2 on BL-3 (blocked)'

  printf '## T8\n\n'
  backlog "$export_item" "$filter_item|depends_on: [BL-1]"
  state 'BL-1: done'
  without_map 0 'deps: eligible BL-2'
  with_map 0 'deps: map not written (Read-only file system)'

  printf '## T9\n\n'
  backlog "$export_item" "$filter_item|depends_on: BL-1"
  state 'BL-1: triaged'
  cat <<'MD'
`BL-1` is `ODD`, with map `odd/BL-1/map.md`. Its previous outcome is merged. The map has `pending` outcomes, none with all its dependencies `delivered`.

MD
  both 3 'deps: error syntax BL-2 (line 15)'
} > ticks.md

git add -A && git commit -q -m "base: facts of nine ticks"
