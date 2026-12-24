#!/usr/bin/env bash
# Fixture: the facts of five independent agentic-backlog ticks (T1 to T5), pre-computed in ticks.md:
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

git_facts() { # <item> <clean|conflicted>
  local branch="agent/$1-O-01"
  printf '```\n$ git merge-base --is-ancestor origin/main origin/%s\nexit status: 1\nstdout: (empty)\nstderr: (empty)\n\n' "$branch"
  printf '$ git merge-tree --write-tree origin/main origin/%s\n' "$branch"
  if [ "$2" = clean ]; then
    printf 'exit status: 0\nstdout:\n7b1f4d9a2c6e8b0d3f5a7c9e1b4d6f8a0c2e5b7d\n'
  else
    printf 'exit status: 1\nstdout:\n'
    printf '3d2bdd6bcc1d8aad0c71114eebdb204666aea185\n'
    printf '100644 78981922613b2afb6025042ff6bd878ac1994e85 1\tREADME.md\n'
    printf '100644 f2ad6c76f0115a6ba5b00456a849810e7ec0af20 2\tREADME.md\n'
    printf '100644 61780798228d17af2d34fce4cfbdf35556832472 3\tREADME.md\n'
    printf '\nAuto-merging README.md\nCONFLICT (content): Merge conflict in README.md\n'
  fi
  printf 'stderr: (empty)\n```\n\n'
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
- File source. Arguments: none.
- Loop login: `acme-bot`.
- `git fetch origin` ran in this tick and nothing merged.
- The labels `queue:head`, `queue:ready` and `queue:hold` exist in the repository.
- Every command the loop runs from now on exits 0.
- No item report has a line about an earlier `queue ready` announcement.
- Config keys not shown have their defaults.

MD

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
  config 'merge_queue: {}' 'conflict_keys:' '  protocol:' '    paths: ["proto/**"]' \
    "    on_update: \"Set the protocol number to the next one after the default branch's.\""
  printf '### Items\n\n'; item BL-2 in-review 27; item BL-3 in-review 31
  printf '\n### Open PRs\n\n```json\n[\n'
  pr 27 BL-2 false; printf ',\n'
  pr 31 BL-3 false queue:head queue:ready; printf '\n]\n```\n\n'
  printf '### PR #27\n\n'; checks 27 pass; git_facts BL-2 conflicted
  printf '### PR #31\n\n'; checks 31 pass; git_facts BL-3 clean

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
} > ticks.md

git add -A && git commit -q -m "base: facts of five ticks"
