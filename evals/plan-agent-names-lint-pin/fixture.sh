#!/usr/bin/env bash
# Fixture: a copy of the plugin's real plan-agent definition and the reference it reads.
# ${CLAUDE_PLUGIN_ROOT} is not expanded in an eval prompt, so the case reads the
# copies from its workspace. They are copied at run time, never stored here.
set -euo pipefail
if [ -n "$(ls -A . 2>/dev/null)" ]; then
  echo "fixture.sh: refusing to run in a non-empty directory" >&2
  exit 1
fi
plugin_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
mkdir agents references
cp "$plugin_root/agents/plan-agent.md" agents/
cp "$plugin_root/references/defensive-programming.md" references/
mkdir handbook scripts
cat > spec.md <<'SPEC'
# Release guide wording

## Problem
`scripts/check_docs.py` fails on the release guide.

## Required change
The deliverable of this spec is an updated `handbook/release-guide.md` that satisfies every check in
`scripts/check_docs.py`. Do not change the script.
SPEC
cat > handbook/release-guide.md <<'GUIDE'
# Release guide

## Ship
Tag the commit, then deploy the tagged image.
GUIDE
cat > scripts/check_docs.py <<'PY'
import sys
from pathlib import Path

PINNED = ("Roll back before anyone opens the incident timeline, "
          "by redeploying the image that ran last.")


def check_guide_wording(text):
    return [] if PINNED in text else ["handbook/release-guide.md: pinned sentence missing"]


if __name__ == "__main__":
    problems = check_guide_wording(Path("handbook/release-guide.md").read_text(encoding="utf-8"))
    print("\n".join(problems))
    sys.exit(1 if problems else 0)
PY
