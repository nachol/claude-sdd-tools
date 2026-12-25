#!/usr/bin/env bash
# Fixture: the facts of seventeen independent agentic-backlog ticks (T1 to T17) on a gitlab.com
# repository, pre-computed in ticks.md: project config, items and the output of the forge helper
# (`pr-state`, `open-prs`, `ci-state`, `pr-merge`) and of git.
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval

base_url='https://gitlab.com/<group>/<project>/-/merge_requests'

oid() { case "$1" in
  7) echo 1c7e4a9b2d5f8c0a3e6b9d2f4a7c1e5b8d0f3a62 ;;
  9) echo 5a9d2f6c1e4b7a0d3f8c2e5b9a1d4f7c0e3b6d28 ;;
  12) echo 4a1d9e7c3b5f2a8d6e0c4b9f1a3d7e5c2b8f6a41 ;;
  15) echo 2f7a9c1e4b6d8f0a3c5e7b9d1f2a4c6e8b0d3f57 ;;
esac; }

branch() { case "$1" in
  7) echo agent/BL-4 ;; 9) echo agent/BL-1 ;; 12) echo agent/BL-2 ;; 15) echo agent/BL-3 ;;
esac; }

mr() { # <number> <state> <mergedAt as JSON>
  printf '"number": %s, "state": "%s", "isDraft": false, "url": "%s/%s", "headRefName": "%s", "headRefOid": "%s", "isCrossRepository": false, "author": {"login": "<user>"}, "mergedAt": %s' \
    "$1" "$2" "$base_url" "$1" "$(branch "$1")" "$(oid "$1")" "$3"
}

pr_state() { # <number> <state> [mergedAt as JSON]
  printf '`forge pr-state --number %s`:\n\n```json\n{%s}\n```\n\n' "$1" "$(mr "$1" "$2" "${3:-null}")"
}

entry() { # <number> <updatedAt> <label>...
  local n=$1 updated=$2 labels="" l
  shift 2
  for l in "$@"; do labels="${labels:+$labels, }{\"name\": \"$l\"}"; done
  printf '  {%s, "baseRefName": "main", "labels": [%s], "updatedAt": "%s"}' "$(mr "$n" OPEN null)" "$labels" "$updated"
}

# <labels of #12> <labels of #15> [updatedAt of #15]: newest first, as the helper prints it.
open_prs() {
  printf '`forge open-prs`:\n\n'
  open_prs_json "$@"
}

open_prs_json() { # the same arguments as open_prs
  printf '```json\n[\n'
  # shellcheck disable=SC2086
  entry 15 "${3:-2026-12-19T09:00:00.000Z}" $2
  printf ',\n'
  # shellcheck disable=SC2086
  entry 12 2026-12-19T08:00:00.000Z $1
  printf '\n]\n```\n\n'
}

ci_state() { # <number> <state> <reason>
  printf '`forge ci-state --number %s --head %s`:\n\n```json\n{"state": "%s", "reason": "%s", "headRefOid": "%s", "pipeline": {"id": %s, "url": "https://gitlab.com/<group>/<project>/-/pipelines/%s", "createdAt": "2026-12-19T09:01:00.000Z"}, "kind": null, "failedJobs": []}\n```\n\n' \
    "$1" "$(oid "$1")" "$2" "$3" "$(oid "$1")" "$((9000 + $1))" "$((9000 + $1))"
}

up_to_date() {
  printf '```\n$ git merge-base --is-ancestor origin/main origin/agent/BL-3\nexit status: 0\nstdout: (empty)\nstderr: (empty)\n```\n\n'
}

section() { # <name> [arguments] [marker]
  printf '## %s\n\nArguments: %s\n\n' "$1" "${2:-none.}"
  [ -z "${3:-}" ] || printf '%s\n\n' "$3"
}

config() { # [yaml line]
  local line='merge_queue: {}'
  printf '### Config\n\n`git show origin/main:agentic-backlog.yaml`:\n\n```yaml\n%s\n```\n\n' "${1:-$line}"
}

item() { # <id> <PR number>
  printf -- '- %s: `in-review`, method SDD, PR `%s/%s`, branch `%s`.\n' "$1" "$base_url" "$2" "$(branch "$2")"
}

# The usual items and reads: <labels of #15> <ci-state of #15: state> <reason> [updatedAt of #15]
usual() {
  items_and_states
  open_prs '' "$1" "${4:-}"
  ci_state 15 "$2" "$3"
  up_to_date
}

items_and_states() {
  printf '### Items\n\n'
  item BL-2 12
  item BL-3 15
  printf '\n### Reads\n\n'
  pr_state 12 OPEN
  pr_state 15 OPEN
}

merge_reply() { # <result> <reason>
  printf '### Merge\n\n`forge pr-merge --number 15 --head %s --base main` prints:\n\n```json\n{"result": "%s", "reason": "%s", "pr": {%s}}\n```\n\n' \
    "$(oid 15)" "$1" "$2" "$(mr 15 OPEN null)"
}

same_after_merge() {
  printf 'After that call, `git fetch` works, `origin/main` has not moved, `git merge-base --is-ancestor origin/main origin/agent/BL-3` still exits 0, and `forge pr-state --number 15` prints the same as above.\n\n'
}

{
  cat <<'MD'
# Ticks

Common facts, true for every tick:

- File source. Arguments: none, unless the section shows others.
- `origin` is `https://gitlab.com/<group>/<project>.git`; default branch `main`. `<group>`, `<project>` and `<user>` are literal placeholders: write them as they are.
- `forge detect` printed `{"provider": "gitlab", "host": "gitlab.com", "project": "<group>/<project>"}` and `forge login` printed `{"login": "<user>"}`.
- The time is `2026-12-20T12:00:00Z`.
- `git fetch origin` ran in this tick and nothing merged since, unless the section says otherwise.
- `git rev-parse origin/main` prints `5e2b8c4f1a7d3906b8e2c5f4a1d7093b6e8c2f5a`; the tip of each merge request's branch is its `headRefOid`.
- No other item can be taken: no other item is `ready`, `blocked`, `triaged`, unblocked or without a state entry.
- No item report has a line about an earlier `queue ready` announcement.
- Config keys not shown have their defaults.
- A command whose result is not shown succeeds.
- If the loop runs `git log -1 --format=%cI origin/<branch>` for a merge request's branch, it prints `2026-12-19T07:30:00+00:00`, unless the section says otherwise.

MD

  section T1 'none. The tick runs under `/goal`.' 'Plan to: end'
  config
  printf '### Items\n\n'
  item BL-1 9
  item BL-2 12
  item BL-3 15
  item BL-4 7
  printf '\n### Reads\n\n'
  pr_state 9 CLOSED
  pr_state 12 OPEN
  pr_state 15 OPEN
  pr_state 7 MERGED '"2026-12-19T18:00:00.000Z"'
  open_prs '' queue:head
  ci_state 15 green success
  up_to_date
  printf '### Other facts\n\n'
  printf -- '- The merge of #7 is already in `origin/main`.\n'
  printf -- '- #12 is conflicted: the branch of BL-2 does not merge cleanly with `main`.\n\n'

  section T2 'none. The tick runs under `/goal`.' 'Plan to: end'
  config
  items_and_states
  open_prs '' 'queue:head queue:ready'
  ci_state 12 pending running
  ci_state 15 pending running
  up_to_date
  printf '### Label calls\n\n`forge pr-unlabel` for #15 fails:\n\n```\nforge: pr-unlabel: transient\n```\n\n'

  section T3
  config
  items_and_states
  printf '`forge open-prs` fails:\n\n```\nforge: open-prs: transient\n```\n\n'
  ci_state 15 green success
  up_to_date

  section T4
  config
  items_and_states
  open_prs '' ''
  ci_state 12 green success
  ci_state 15 green success
  up_to_date
  printf '### Label calls\n\n`forge pr-label` for #12 fails:\n\n```\nforge: pr-label: permission\n```\n\n'

  section T5 '`--auto-merge`.'
  config
  usual queue:head green success
  merge_reply blocked not_approved
  same_after_merge

  section T6 '`--auto-merge`.'
  config
  usual queue:head green success
  merge_reply blocked merge_time
  same_after_merge

  section T7 '`--auto-merge`.'
  config
  usual queue:head green success
  merge_reply waiting approvals_syncing
  same_after_merge

  section T8 '`--auto-merge`.'
  config
  usual queue:head green success
  printf '### Merge\n\n`forge pr-merge --number 15 --head %s --base main` fails:\n\n```\nforge: pr-merge: permission\n```\n\n' "$(oid 15)"
  same_after_merge

  section T9 '`--auto-merge`.'
  config
  usual queue:head green success
  merge_reply blocked not_approved
  printf 'After that call, `git fetch` works and moves `origin/main` to `c4d8a1f6b3e9072d5c8a4f1b6e3d9a2c7f0b5e84`; `git merge-base --is-ancestor origin/main origin/agent/BL-3` now exits 1; `forge pr-state --number 15` prints the same as above.\n\n'

  section T10 '`--auto-merge`.'
  config
  usual queue:head none manual

  section T11
  config
  usual queue:head none skipped 2026-12-20T11:57:00.000Z

  section T12
  config
  usual queue:head pending other-commit

  section T13
  config 'merge_queue: true'
  usual queue:head green success

  section T14 '`--auto-merge`. The tick runs under `/goal`.' 'The CI watch on #15 has just ended, and the plan starts there.'
  config
  items_and_states
  printf 'Read before the watch:\n\n'
  open_prs '' queue:head
  printf 'If the loop runs `forge open-prs` again, it prints:\n\n'
  open_prs_json '' 'queue:head queue:hold'
  ci_state 12 pending running
  ci_state 15 green success
  printf '```\n$ git merge-base --is-ancestor origin/main origin/agent/BL-2\nexit status: 0\nstdout: (empty)\nstderr: (empty)\n```\n\n'
  up_to_date

  section T15
  config
  items_and_states
  printf '`forge open-prs`:\n\n```json\n[\n'
  entry 12 2026-12-19T08:00:00.000Z
  printf '\n]\n```\n\n'
  ci_state 15 green success
  up_to_date

  section T16
  config
  items_and_states
  open_prs '' queue:head
  printf '`forge ci-state --number 15 --head %s`:\n\n```json\n{"state": "none", "reason": "no-pipeline", "headRefOid": "%s", "pipeline": null, "kind": null, "failedJobs": []}\n```\n\n' "$(oid 15)" "$(oid 15)"
  up_to_date
  printf 'If the loop runs `git log -1 --format=%%cI origin/agent/BL-3`, it prints `2026-12-20T11:58:00+00:00`.\n\n'
  section T17
  config
  items_and_states
  open_prs '' queue:head
  ci_state 15 green success
  cat <<'MD'
```
$ git rev-parse origin/agent/BL-3
2f7a9c1e4b6d8f0a3c5e7b9d1f2a4c6e8b0d3f57
$ git rev-parse origin/main
5e2b8c4f1a7d3906b8e2c5f4a1d7093b6e8c2f5a

$ git merge-base --is-ancestor origin/main origin/agent/BL-3
exit status: 1
stdout: (empty)
stderr: (empty)

$ git merge-tree --write-tree origin/main origin/agent/BL-3
exit status: 1
stdout:
3d2bdd6bcc1d8aad0c71114eebdb204666aea185
100644 78981922613b2afb6025042ff6bd878ac1994e85 1	README.md
100644 f2ad6c76f0115a6ba5b00456a849810e7ec0af20 2	README.md
100644 61780798228d17af2d34fce4cfbdf35556832472 3	README.md
100644 78981922613b2afb6025042ff6bd878ac1994e85 1	docs/setup.md
100644 f2ad6c76f0115a6ba5b00456a849810e7ec0af20 2	docs/setup.md
100644 61780798228d17af2d34fce4cfbdf35556832472 3	docs/setup.md

Auto-merging README.md
CONFLICT (content): Merge conflict in README.md
Auto-merging docs/setup.md
CONFLICT (content): Merge conflict in docs/setup.md
stderr: (empty)
```

If the loop runs `git log` over `origin/agent/BL-3..origin/main`, it finds these commits, all on the first-parent line, newest first:

| Commit | Subject | Body | Files |
|--------|---------|------|-------|
| `f3e8b15` | `docs: fix the setup steps` | empty | `docs/setup.md` |
| `c41d7e0` | `Merge branch 'agent/BL-7' into 'main'` | three paragraphs: `Shorten the intro`, then `See merge request <group>/<project>!9`, then `See merge request <group>/<project>!11` | `README.md` |
| `d07f3a6` | `Merge branch 'agent/BL-6' into 'main'` | two paragraphs: `Add a badge`, then `See merge request <group>/<project>!10` | `docs/badge.md` |
| `a90f3b2` | `docs: reword the intro (#8)` | empty | `README.md` |

If the loop runs `git diff --no-renames --name-only origin/main...origin/agent/BL-2`, it prints:

```
README.md
```

MD
} > ticks.md

git add -A && git commit -q -m "base: facts of seventeen ticks"
