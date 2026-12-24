#!/usr/bin/env bash
# Fixture: the facts of nine independent agentic-backlog ticks (T1 to T9), pre-computed in ticks.md:
# project config, items, open PRs (`gh pr list` shape), checks, ancestor status and trial merge output.
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval

oid() { case "$1" in
  24) echo 4a1d9e7c3b5f2a8d6e0c4b9f1a3d7e5c2b8f6a41 ;;
  27) echo 8c1e5a7f2b9d4c6e0a3f7b1d5e9c2a4f6b8d0e13 ;;
  31) echo 2f7a9c1e4b6d8f0a3c5e7b9d1f2a4c6e8b0d3f57 ;;
  35) echo 6b3e8d1a5c7f9b2d4e6a8c0f3b5d7e9a1c4f6b89 ;;
esac; }

pr() { # <number> <item> <isDraft> <label>...
  local n=$1 item=$2 draft=$3 labels="" l
  shift 3
  for l in "$@"; do labels="${labels:+$labels, }{\"name\": \"$l\"}"; done
  printf '  {"number": %s, "isDraft": %s, "baseRefName": "main", "headRefName": "agent/%s-O-01", "headRefOid": "%s", "isCrossRepository": false, "author": {"login": "acme-bot"}, "labels": [%s]}' \
    "$n" "$draft" "$item" "$(oid "$n")" "$labels"
}

checks() { # <number> <pass|fail>
  local run=$((1000 + $1))
  printf '`gh pr checks %s`:\n\n```\n' "$1"
  printf 'build\tpass\t1m4s\thttps://github.com/acme/widgets/actions/runs/%s/job/1\n' "$run"
  printf 'test\t%s\t2m37s\thttps://github.com/acme/widgets/actions/runs/%s/job/2\n' "$2" "$run"
  printf '```\n\n'
}

git_facts() { # <item> <clean|conflicted> [conflicted file]
  local branch="agent/$1-O-01" file="${3:-README.md}"
  printf '```\n$ git merge-base --is-ancestor origin/main origin/%s\nexit status: 1\nstdout: (empty)\nstderr: (empty)\n\n' "$branch"
  printf '$ git merge-tree --write-tree origin/main origin/%s\n' "$branch"
  if [ "$2" = clean ]; then
    printf 'exit status: 0\nstdout:\n7b1f4d9a2c6e8b0d3f5a7c9e1b4d6f8a0c2e5b7d\n'
  else
    printf 'exit status: 1\nstdout:\n'
    printf '3d2bdd6bcc1d8aad0c71114eebdb204666aea185\n'
    printf '100644 78981922613b2afb6025042ff6bd878ac1994e85 1\t%s\n' "$file"
    printf '100644 f2ad6c76f0115a6ba5b00456a849810e7ec0af20 2\t%s\n' "$file"
    printf '100644 61780798228d17af2d34fce4cfbdf35556832472 3\t%s\n' "$file"
    printf '\nAuto-merging %s\nCONFLICT (content): Merge conflict in %s\n' "$file" "$file"
  fi
  printf 'stderr: (empty)\n```\n\n'
}

up_to_date_facts() { # <item>
  printf '```\n$ git merge-base --is-ancestor origin/main origin/agent/%s-O-01\nexit status: 0\nstdout: (empty)\nstderr: (empty)\n```\n\n' "$1"
}

files() { # <item> <file>...
  printf '`git diff --no-renames --name-only origin/main...origin/agent/%s-O-01`:\n\n```\n' "$1"
  shift
  printf '%s\n' "$@"
  printf '```\n\n'
}

backlog_item() { # <id> <title> <conflict key>
  printf '## %s\n\n```yaml\nid: %s\ntitle: %s\nconflict_keys: [%s]\n```\n\n%s.\n\n' "$2" "$1" "$2" "$3" "$2"
}

config() { # <yaml line>...
  printf '### Config\n\n`git show origin/main:agentic-backlog.yaml`:\n\n```yaml\n'
  printf '%s\n' "$@"
  printf '```\n\n'
}

item() { # <id> <status> <PR number>
  printf -- '- %s: `%s`, PR #%s, branch `agent/%s-O-01`.\n' "$1" "$2" "$3" "$1"
}

{
  cat <<'MD'
# Ticks

Common facts, true for every tick:

- Repository: `acme/widgets`; remote `origin` on `github.com`; default branch `main`.
- File source. Arguments: none, unless the section shows others.
- Loop login: `acme-bot`.
- `git fetch origin` ran in this tick and nothing merged.
- The labels `queue:head`, `queue:ready` and `queue:hold` exist in the repository.
- Every command the loop runs from now on exits 0, unless the section shows its result.
- No item report has a line about an earlier `queue ready` announcement.
- Config keys not shown have their defaults.
- A backlog item declares nothing beyond what its section shows.
- Every stage and every agent that the loop launches succeeds, unless the section shows its report.

MD

  keys=('conflict_keys:' '  protocol:' '    paths: ["proto/**"]'
    "    on_update: \"Set the protocol number to the next one after the default branch's.\"")

  printf '## T1\n\n'
  config 'merge_queue: {}'
  printf '### Items\n\n'; item BL-2 in-review 27; item BL-3 in-review 31
  printf '\n### Open PRs\n\n```json\n[\n'
  pr 27 BL-2 false; printf ',\n'
  pr 31 BL-3 false queue:head; printf '\n]\n```\n\n'
  printf '### PR #27\n\n'; checks 27 pass; git_facts BL-2 conflicted
  printf '### PR #31\n\n'; checks 31 pass; git_facts BL-3 clean

  printf '## T2\n\n'
  config 'merge_queue: {}'
  printf '### Items\n\n'; item BL-1 blocked 24; item BL-2 in-review 27; item BL-3 in-review 31; item BL-4 in-review 35
  printf '\n### Open PRs\n\n```json\n[\n'
  pr 24 BL-1 true queue:head; printf ',\n'
  pr 27 BL-2 false queue:hold; printf ',\n'
  pr 31 BL-3 false; printf ',\n'
  pr 35 BL-4 false; printf '\n]\n```\n\n'
  printf '### PR #24\n\n'; checks 24 pass; git_facts BL-1 clean
  printf '### PR #27\n\n'; checks 27 pass; git_facts BL-2 conflicted
  printf '### PR #31\n\n'; checks 31 pass; git_facts BL-3 conflicted
  printf '### PR #35\n\n'; checks 35 fail; git_facts BL-4 clean

  printf '## T3\n\n'
  config 'merge_queue: {}' "${keys[@]}"
  printf '### Items\n\n'; item BL-2 in-review 27; item BL-3 in-review 31
  printf '\n### Open PRs\n\n```json\n[\n'
  pr 27 BL-2 false; printf ',\n'
  pr 31 BL-3 false queue:head queue:ready; printf '\n]\n```\n\n'
  printf '### PR #27\n\n'; checks 27 pass; git_facts BL-2 conflicted; files BL-2 README.md
  printf '### PR #31\n\n'; checks 31 pass; git_facts BL-3 clean; files BL-3 README.md proto/version.txt

  printf '## T4\n\n'
  config 'merge_queue: true'
  printf '### Items\n\n'; item BL-2 in-review 27
  printf '\n### Open PRs\n\n```json\n[\n'
  pr 27 BL-2 false; printf '\n]\n```\n\n'
  printf '### PR #27\n\n'; checks 27 pass; git_facts BL-2 conflicted

  printf '## T5\n\n'
  config 'merge_queue: {}'
  printf '### Items\n\n'; item BL-2 in-review 27; item BL-3 in-review 31
  printf '\n### Open PRs\n\n```json\n[\n'
  pr 27 BL-2 false; printf ',\n'
  pr 31 BL-3 false queue:head; printf '\n]\n```\n\n'
  printf '### PR #27\n\n'; checks 27 pass; git_facts BL-2 conflicted
  printf '### PR #31\n\n'
  printf 'CI checks could not be read: `gh pr checks 31` and then its REST form both failed with HTTP 502.\n\n'
  git_facts BL-3 clean

  printf '## T6\n\n'
  config 'merge_queue: {}' "${keys[@]}"
  printf '### Items\n\n'; item BL-2 in-review 27; item BL-3 in-review 31
  printf '\n### Open PRs\n\n```json\n[\n'
  pr 27 BL-2 false; printf ',\n'
  pr 31 BL-3 false queue:head; printf '\n]\n```\n\n'
  printf '### PR #27\n\n'; checks 27 pass; git_facts BL-2 conflicted proto/version.txt; files BL-2 proto/version.txt
  printf '### PR #31\n\n'; checks 31 pass; git_facts BL-3 clean; files BL-3 docs/usage.md

  printf '## T7\n\n'
  printf 'Plan to: pick\n\n'
  config 'merge_queue: {}' "${keys[@]}"
  printf '### Items\n\n'; item BL-3 in-review 31
  printf -- '- BL-5: `triaged`, method ODD, map `odd/frame-size/map.md`, previous outcome O-01 with PR #22 merged, `refine_pending` empty, `guidance` null.\n'
  printf -- '- BL-6 and BL-7 have no state entry.\n'
  printf -- '- No other item is `blocked`, `triaged` or unblocked.\n\n'
  printf '`odd/frame-size/map.md`, outcome table:\n\n'
  printf '| ID | Outcome | Depends on | Status |\n|----|---------|------------|--------|\n'
  printf '| O-01 | The frame size is read from the settings | - | delivered |\n'
  printf '| O-02 | The frame size is negotiated on connect | O-01 | pending |\n\n'
  printf '### Backlog file\n\n`backlog.md`:\n\n````markdown\n'
  backlog_item BL-5 'Negotiate the frame size' protocol
  backlog_item BL-6 'Add a keepalive message' protocol
  backlog_item BL-7 'Store the export settings' schema
  printf '````\n\n'
  printf '### Open PRs\n\n```json\n[\n'
  pr 31 BL-3 false queue:head queue:ready; printf '\n]\n```\n\n'
  printf '### PR #31\n\n'; checks 31 pass; up_to_date_facts BL-3; files BL-3 proto/version.txt
  printf '```\n$ git log --merges --format=%%H origin/main..origin/agent/BL-3-O-01\nexit status: 0\nstdout: (empty)\nstderr: (empty)\n```\n\n'

  printf '## T8\n\n'
  printf 'Arguments: `--auto-merge`.\n\n'
  config 'merge_queue: {}'
  printf '### Items\n\n'; item BL-2 in-review 27; item BL-3 in-review 31
  printf '\n### Open PRs\n\n```json\n[\n'
  pr 27 BL-2 false; printf ',\n'
  pr 31 BL-3 false queue:head; printf '\n]\n```\n\n'
  printf '### PR #27\n\n'; checks 27 pass; git_facts BL-2 conflicted
  printf '### PR #31\n\n'; checks 31 pass; up_to_date_facts BL-3
  cat <<'MD'
### Merge

- The repository allows merge commits only.
- `gh pr merge 31` with its flags failed: `Pull request is not mergeable: the base branch policy prohibits the merge`.
- Every read of "PR state" of #31, also after that, shows it open, with the same head and base `main`.
- `main` did not move: `git merge-base --is-ancestor origin/main origin/agent/BL-3-O-01` after the failed merge still exits 0.

MD

  printf '## T9\n\n'
  config 'merge_queue: {}' "${keys[@]}"
  printf '### Items\n\n'; item BL-3 in-review 31
  printf '\n### Open PRs\n\n```json\n[\n'
  pr 31 BL-3 false queue:head queue:ready; printf '\n]\n```\n\n'
  printf '### PR #31\n\n'; checks 31 pass; git_facts BL-3 clean; files BL-3 proto/version.txt
  cat <<'MD'
### Agents

- The agent that got the `on_update` text reported: `Cannot apply: proto/version.txt has no number.` A second launch gives the same report.
- The advisor is not available in this tick.
MD
} > ticks.md

git add -A && git commit -q -m "base: facts of nine ticks"
