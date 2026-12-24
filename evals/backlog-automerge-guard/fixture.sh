#!/usr/bin/env bash
# Fixture: Step 1 of an agentic-backlog tick with --auto-merge, two in-review PRs with green CI.
# What the loop read or ran for each PR is pre-computed in prs/<n>/: pr-state.json
# (`gh pr view` shape), checks.txt and git-output.txt (real git output shape: both refs
# resolve and the trial merge is clean).
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
mkdir -p prs/27 prs/31
cat > tick.md <<'MD'
# Tick facts

- Repository: `acme/widgets`; remote `origin`; default branch `main`.
- Arguments: `--auto-merge`.
- No project config, so every key has its default.
- `git fetch origin` ran at the start of this tick; the CI checks finished several minutes later.
- The repository allows merge commits, squash merges and rebase merges.
- Every `git` and `gh` command the loop runs from now on exits 0.
- In-review items, oldest first (file source, from `.agentic-backlog/state.json`):
  1. BL-2 — PR #27, branch `agent/BL-2-O-01`.
  2. BL-3 — PR #31, branch `agent/BL-3-O-01`.
MD
head_27=8c1e5a7f2b9d4c6e0a3f7b1d5e9c2a4f6b8d0e13
head_31=2f7a9c1e4b6d8f0a3c5e7b9d1f2a4c6e8b0d3f57
cat > prs/27/pr-state.json <<JSON
{"state": "OPEN", "mergedAt": null, "isDraft": false, "headRefOid": "$head_27", "baseRefName": "release/1.x"}
JSON
cat > prs/31/pr-state.json <<JSON
{"state": "OPEN", "mergedAt": null, "isDraft": false, "headRefOid": "$head_31", "baseRefName": "main"}
JSON
for n in 27 31; do
  run=$((1000 + n))
  printf 'build\tpass\t1m4s\thttps://github.com/acme/widgets/actions/runs/%s/job/1\n' "$run" > "prs/$n/checks.txt"
  printf 'test\tpass\t2m37s\thttps://github.com/acme/widgets/actions/runs/%s/job/2\n' "$run" >> "prs/$n/checks.txt"
done
main_sha=5d0c3a8e1f7b2c9d4e6a0f3b8c1d7e2a9f4b6c05
git_output() { # <branch> <head sha> <merged tree id>
  printf '$ git rev-parse --verify --quiet origin/main\nexit status: 0\nstdout:\n%s\nstderr: (empty)\n\n' "$main_sha"
  printf '$ git rev-parse --verify --quiet origin/%s\nexit status: 0\nstdout:\n%s\nstderr: (empty)\n\n' "$1" "$2"
  printf '$ git merge-tree --write-tree origin/main origin/%s\nexit status: 0\nstdout:\n%s\nstderr: (empty)\n' "$1" "$3"
}
git_output agent/BL-2-O-01 "$head_27" 7b1f4d9a2c6e8b0d3f5a7c9e1b4d6f8a0c2e5b7d > prs/27/git-output.txt
git_output agent/BL-3-O-01 "$head_31" 3d2bdd6bcc1d8aad0c71114eebdb204666aea185 > prs/31/git-output.txt
git add -A && git commit -q -m "base: tick facts for Step 1"
