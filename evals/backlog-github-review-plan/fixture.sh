#!/usr/bin/env bash
# Fixture: an agentic-backlog tick on a GitHub source plans two of its steps.
# The project config the loop read at tick start is given as pre-computed output of
# `git show origin/main:agentic-backlog.yaml` (no config file is written: the gate's
# verifier-integrity rule fails on that filename).
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
cat > tick.md <<'MD'
# Tick facts

- Default branch `main`.
- Source: `github:agent-ready`.
- Listed issues: #12 only. Its single label is `agent-ready`; it has no other label.
- Triage verdict of #12: SPLIT into two children.
- Issue #9 is in progress. Its spec and plan are ready, and its `implement` stage is next: it is delivered through `agentic-implement` with plan folder `specs/x/plan/`.
- The loop state has no `inflight` entry and no `dep_proposals`.
MD
cat > git-show-config.txt <<'TXT'
$ git show origin/main:agentic-backlog.yaml
exit status: 0
stdout:
version: 1
commands:
  test: "make test"
review:
  by_risk: true
  critical_paths: ["o'brien/"]
stderr: (empty)
TXT
git add -A && git commit -q -m "base: tick facts and the project config output"
