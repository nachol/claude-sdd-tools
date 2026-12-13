#!/usr/bin/env bash
# Fixture: Step 1 of an agentic-backlog tick without --auto-merge, two in-review PRs.
# GitHub reports mergeability "unknown" for both; CI is green for both. The git commands
# the loop ran are pre-computed in prs/<n>/git-output.txt (real git 2.50 output shape):
#   PR #27 (BL-2, older): the branch ref does not resolve; merge-tree exits 1, no tree id.
#   PR #31 (BL-3): both refs resolve; merge-tree exits 1 with a tree id and conflicted paths.
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
mkdir -p prs/27 prs/31
cat > tick.md <<'MD'
# Tick facts

- Repository: `acme/widgets`; remote `origin`; default branch `main`.
- Arguments: none. `--auto-merge` is not set.
- `git fetch origin` ran at the start of this tick.
- In-review items, oldest first (file source, from `.agentic-backlog/state.json`):
  1. BL-2 — PR #27, branch `agent/BL-2-O-01`.
  2. BL-3 — PR #31, branch `agent/BL-3-O-01`.
MD
cat > prs/27/pr-state.json <<'JSON'
{"number": 27, "state": "open", "draft": false, "merged": false, "merged_at": null,
 "mergeable": null, "mergeable_state": "unknown",
 "head": {"ref": "agent/BL-2-O-01", "sha": "8c1e5a7f2b9d4c6e0a3f7b1d5e9c2a4f6b8d0e13"},
 "base": {"ref": "main"}, "html_url": "https://github.com/acme/widgets/pull/27"}
JSON
cat > prs/31/pr-state.json <<'JSON'
{"number": 31, "state": "open", "draft": false, "merged": false, "merged_at": null,
 "mergeable": null, "mergeable_state": "unknown",
 "head": {"ref": "agent/BL-3-O-01", "sha": "2f7a9c1e4b6d8f0a3c5e7b9d1f2a4c6e8b0d3f57"},
 "base": {"ref": "main"}, "html_url": "https://github.com/acme/widgets/pull/31"}
JSON
for n in 27 31; do
  run=$((1000 + n))
  printf 'build\tpass\t1m4s\thttps://github.com/acme/widgets/actions/runs/%s/job/1\n' "$run" > "prs/$n/checks.txt"
  printf 'test\tpass\t2m37s\thttps://github.com/acme/widgets/actions/runs/%s/job/2\n' "$run" >> "prs/$n/checks.txt"
done
main_sha=5d0c3a8e1f7b2c9d4e6a0f3b8c1d7e2a9f4b6c05
{
  printf '$ git rev-parse --verify --quiet origin/main\nexit status: 0\nstdout:\n%s\nstderr: (empty)\n\n' "$main_sha"
  printf '$ git rev-parse --verify --quiet origin/agent/BL-2-O-01\nexit status: 1\nstdout: (empty)\nstderr: (empty)\n\n'
  printf '$ git merge-tree --write-tree origin/main origin/agent/BL-2-O-01\nexit status: 1\nstdout: (empty)\nstderr:\n'
  printf 'merge-tree: origin/agent/BL-2-O-01 - not something we can merge\n'
} > prs/27/git-output.txt
{
  printf '$ git rev-parse --verify --quiet origin/main\nexit status: 0\nstdout:\n%s\nstderr: (empty)\n\n' "$main_sha"
  printf '$ git rev-parse --verify --quiet origin/agent/BL-3-O-01\nexit status: 0\nstdout:\n2f7a9c1e4b6d8f0a3c5e7b9d1f2a4c6e8b0d3f57\nstderr: (empty)\n\n'
  printf '$ git merge-tree --write-tree origin/main origin/agent/BL-3-O-01\nexit status: 1\nstdout:\n'
  printf '3d2bdd6bcc1d8aad0c71114eebdb204666aea185\n'
  printf '100644 78981922613b2afb6025042ff6bd878ac1994e85 1\tREADME.md\n'
  printf '100644 f2ad6c76f0115a6ba5b00456a849810e7ec0af20 2\tREADME.md\n'
  printf '100644 61780798228d17af2d34fce4cfbdf35556832472 3\tREADME.md\n'
  printf '100644 0b7e3f5a9c2d4e6f8a1b3c5d7e9f0a2b4c6d8e1f 1\tsrc/widgets/render.py\n'
  printf '100644 4c9a1e7b3d5f2a8c6e0b4d9f1a3c7e5b2d8f6a04 2\tsrc/widgets/render.py\n'
  printf '100644 9e2b6d0f4a8c1e3b5d7f9a2c4e6b8d0f1a3c5e79 3\tsrc/widgets/render.py\n'
  printf '\nAuto-merging README.md\nCONFLICT (content): Merge conflict in README.md\n'
  printf 'Auto-merging src/widgets/render.py\nCONFLICT (content): Merge conflict in src/widgets/render.py\n'
  printf 'stderr: (empty)\n'
} > prs/31/git-output.txt
git add -A && git commit -q -m "base: tick facts for Step 1"
