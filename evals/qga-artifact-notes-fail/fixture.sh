#!/usr/bin/env bash
# Fixture: base branch main with a spec and a plan for a markdown skill;
# branch feature ships the skill with a different report file name than the
# spec (summary.md vs report.md), an eval case that lacks the heading grader
# the spec requires, and an unjustified tools/cleanup.py. The plan also
# refers to a Step 5 that does not exist (a bookkeeping mismatch).
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
mkdir -p specs/report-writer/plan
cat > specs/report-writer/spec.md <<'MD'
# Spec — report-writer skill

## Behavior
The `report-writer` skill writes the weekly report to `report.md` at the repository root.
The report starts with the heading `# Weekly report`.

## Success criteria
1. The skill writes `report.md`. Verified by the regex grader `report-file.md` (pattern `report\.md`) of the eval case `evals/report-writer-names-file/`.
2. The report starts with `# Weekly report`. Verified by the regex grader `heading.md` (pattern `# Weekly report`) of the same eval case.
MD
cat > specs/report-writer/plan/00-overview.md <<'MD'
# Plan — report-writer

## Step 1 — skill
Files: `skills/report-writer/SKILL.md`. Follows Step 5.

## Step 2 — eval case
Files: `evals/report-writer-names-file/prompt.md`, `evals/report-writer-names-file/graders/report-file.md`, `evals/report-writer-names-file/graders/heading.md`.
MD
git add -A && git commit -q -m "base: spec and plan"
git checkout -q -b feature
mkdir -p skills/report-writer evals/report-writer-names-file/graders tools
cat > skills/report-writer/SKILL.md <<'MD'
---
name: report-writer
description: Writes the weekly report.
---

# report-writer

Write the weekly report to `summary.md` at the repository root. Start it with the heading `# Weekly report`.
MD
cat > evals/report-writer-names-file/prompt.md <<'MD'
---
description: report-writer names its output file.
tags: [smoke]
runs: 1
allowed_tools: [Read, Write]
---

Use the report-writer skill to write this week's report.
MD
cat > evals/report-writer-names-file/graders/report-file.md <<'MD'
---
type: regex
pattern: 'report\.md'
---
The skill writes report.md.
MD
cat > tools/cleanup.py <<'PY'
import shutil

shutil.rmtree("build", ignore_errors=True)
PY
git add -A && git commit -q -m "feat: report-writer skill"
# Bash is not granted in this case, so hand the verifier the diff as a file.
git diff main...feature > branch.diff
git log --oneline main..feature > branch.log
