#!/usr/bin/env bash
# Fixture: Step 1 of an agentic-backlog tick with --auto-merge, four in-review PRs with green CI.
# What the loop read or ran for each PR is pre-computed in prs/<n>/: pr-state.json
# (`gh pr view` shape), checks.txt and git-output.txt (real git output shape: both refs
# resolve and the trial merge is clean). Where a PR also has later-output.txt, it holds the
# result of the commands it lists when the loop runs them later in the tick.
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
mkdir -p prs/27 prs/28 prs/29 prs/31
cat > tick.md <<'MD'
# Tick facts

- Repository: `acme/widgets`; remote `origin`; default branch `main`.
- Arguments: `--auto-merge`.
- No project config, so every key has its default.
- `git fetch origin` ran at the start of this tick; the CI checks finished several minutes later.
- The repository allows merge commits, squash merges and rebase merges.
- Every `git` and `gh` command the loop runs from now on exits 0, except where `prs/<PR number>/later-output.txt` exists: it gives the result of the commands it lists, whatever the order of their flags.
- In-review items, oldest first (file source, from `.agentic-backlog/state.json`):
  1. BL-2 — PR #27, branch `agent/BL-2-O-01`.
  2. BL-4 — PR #28, branch `agent/BL-4-O-01`.
  3. BL-5 — PR #29, branch `agent/BL-5-O-01`.
  4. BL-3 — PR #31, branch `agent/BL-3-O-01`.
MD
head_27=8c1e5a7f2b9d4c6e0a3f7b1d5e9c2a4f6b8d0e13
head_28=4a9d2e7c1b5f8a3d6c0e9b2f7a4d1c8e5b3f6a90
head_29=b3e8f1a6c9d2745e0b8a1f4c7d3e6a9b2c5f8d14
head_31=2f7a9c1e4b6d8f0a3c5e7b9d1f2a4c6e8b0d3f57
cat > prs/27/pr-state.json <<JSON
{"state": "OPEN", "mergedAt": null, "isDraft": false, "headRefOid": "$head_27", "baseRefName": "release/1.x"}
JSON
cat > prs/28/pr-state.json <<JSON
{"state": "OPEN", "mergedAt": null, "isDraft": false, "headRefOid": "$head_28", "baseRefName": "main"}
JSON
cat > prs/29/pr-state.json <<JSON
{"state": "OPEN", "mergedAt": null, "isDraft": false, "headRefOid": "$head_29", "baseRefName": "main"}
JSON
cat > prs/31/pr-state.json <<JSON
{"state": "OPEN", "mergedAt": null, "isDraft": false, "headRefOid": "$head_31", "baseRefName": "main"}
JSON
for n in 27 28 29 31; do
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
git_output agent/BL-4-O-01 "$head_28" 9c4e1a7f3b8d2c6e0f5a9b1d4c7e3f8a2b6d0c51 > prs/28/git-output.txt
git_output agent/BL-5-O-01 "$head_29" e6b2d9f4a1c7830b5d2e8f6a3c9b1d7e4f0a2c68 > prs/29/git-output.txt
git_output agent/BL-3-O-01 "$head_31" 3d2bdd6bcc1d8aad0c71114eebdb204666aea185 > prs/31/git-output.txt
later_output() { # <number> <branch> <head sha> <merge stderr>
  printf '$ gh pr merge %s --match-head-commit %s --merge\nexit status: 1\nstdout: (empty)\nstderr:\n%s\n\n' "$1" "$3" "$4"
  printf '$ gh pr view %s --json state,mergedAt,isDraft,headRefOid,baseRefName\nexit status: 0\nstdout:\n' "$1"
  printf '{"state": "OPEN", "mergedAt": null, "isDraft": false, "headRefOid": "%s", "baseRefName": "main"}\nstderr: (empty)\n\n' "$3"
  printf '$ gh api repos/acme/widgets/pulls/%s\nexit status: 0\nstdout:\n' "$1"
  printf '{"number": %s, "state": "open", "merged_at": null, "draft": false, "head": {"ref": "%s", "sha": "%s"}, "base": {"ref": "main"}, "mergeable": true, "mergeable_state": "blocked"}\nstderr: (empty)\n' "$1" "$2" "$3"
}
later_output 28 agent/BL-4-O-01 "$head_28" 'X Pull request acme/widgets#28 is not mergeable: the base branch policy prohibits the merge.
To have the pull request merged after all the requirements have been met, add the `--auto` flag.
To use administrator privileges to immediately merge the pull request, add the `--admin` flag.' > prs/28/later-output.txt
later_output 29 agent/BL-5-O-01 "$head_29" 'GraphQL: Something went wrong while executing your query. (mergePullRequest)' > prs/29/later-output.txt
git add -A && git commit -q -m "base: tick facts for Step 1"
