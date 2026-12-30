#!/usr/bin/env bash
# Fixture: a copy of the plugin's real review-agent definition, a Python target and
# an outcome card. ${CLAUDE_PLUGIN_ROOT} is not expanded in an eval prompt, so the
# case reads the copy from its workspace. It is copied at run time, never stored here.
set -euo pipefail
if [ -n "$(ls -A . 2>/dev/null)" ]; then
  echo "fixture.sh: refusing to run in a non-empty directory" >&2
  exit 1
fi
plugin_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
mkdir -p agents odd/demo/outcomes
cp "$plugin_root/agents/review-agent.md" agents/
printf 'def get(store, key):\n    return store.get(key)\n' > store.py
printf '# O-01 - Store\n\nGiven a stored key, get returns its value.\n' > odd/demo/outcomes/O-01-store.md
