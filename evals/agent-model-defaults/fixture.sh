#!/usr/bin/env bash
# Fixture: copies of the plugin's real triage-agent and docs-agent definitions.
# ${CLAUDE_PLUGIN_ROOT} is not expanded in an eval prompt, so the case reads the
# copies from its workspace. They are copied at run time, never stored here.
set -euo pipefail
if [ -n "$(ls -A . 2>/dev/null)" ]; then
  echo "fixture.sh: refusing to run in a non-empty directory" >&2
  exit 1
fi
plugin_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
mkdir agents
cp "$plugin_root/agents/triage-agent.md" "$plugin_root/agents/docs-agent.md" agents/
