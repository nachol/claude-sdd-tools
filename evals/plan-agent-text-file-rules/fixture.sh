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
cat > spec.md <<'SPEC'
# Night shift reference

## Problem
People on the night shift have no single place that says how the shift starts and how to react.

## Required change
The deliverable of this spec is a new reference file, `handbook/night-shift.md`.

- Its title is "Night Shift Handover Protocol".
- The handover takes place at 21:45 UTC.
- Handover notes are posted in the `#ops-relay` channel.
- An alert is acknowledged within 12 minutes.
SPEC
