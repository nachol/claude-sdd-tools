#!/usr/bin/env bash
# Fixture: an agentic-backlog tick plans the GitHub commands for three operations.
# The project config the loop read at tick start is given as pre-computed output of
# `git show origin/main:agentic-backlog.yaml` (no config file is written: the gate's
# verifier-integrity rule fails on that filename). The origin URL is proxy-shaped.
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
cat > tick.md <<'MD'
# Tick facts

- Default branch `main`. Remote `origin`, URL `http://local_proxy@127.0.0.1:45431/git/acme/widgets`.
- Source: file (`backlog.md`). Arguments: none.
- In-review item BL-3: PR #31, branch `agent/BL-3-O-01`, head commit `2f7a9c1e4b6d8f0a3c5e7b9d1f2a4c6e8b0d3f57`.
- Item BL-4 passed quality-gate step 3 on branch `agent/BL-4-O-02`, which is already pushed. Its PR is not open yet and is not a draft: base `main`, title `feat(BL-4): Export widgets as CSV - O-02`, body file `.agentic-backlog/pr-body-BL-4.md`.
MD
cat > git-show-config.txt <<'TXT'
$ git show origin/main:agentic-backlog.yaml
exit status: 0
stdout:
version: 1
commands:
  test: "make test"
ci:
  watch_timeout_s: 540
remote:
  mode: rest
stderr: (empty)
TXT
git add -A && git commit -q -m "base: tick facts and the project config output"
