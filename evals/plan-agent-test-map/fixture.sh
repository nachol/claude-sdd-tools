#!/usr/bin/env bash
# Fixture: a copy of the plugin's real plan-agent definition and the reference it reads,
# copied at run time, never stored here.
set -euo pipefail
if [ -n "$(ls -A . 2>/dev/null)" ]; then
  echo "fixture.sh: refusing to run in a non-empty directory" >&2
  exit 1
fi
plugin_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
mkdir agents references
cp "$plugin_root/agents/plan-agent.md" agents/
cp "$plugin_root/references/defensive-programming.md" references/
mkdir stock tests
cat > spec.md <<'SPEC'
# Stock reservation

## Success Criteria
| # | Criterion | Metric | Verification Method |
|---|-----------|--------|---------------------|
| SC-1 | A reservation lowers the free stock | free stock drops by the quantity | Test |
| SC-2 | The module docstring states the quota | the docstring names the limit of 10 | Inspection |

## Public API Contract
`reserve(item: str, quantity: int) -> int` in `stock/reserve.py` returns the free stock left.
It raises `QuotaExceeded` when `quantity` is over 10.

Tests use pytest and live in `tests/`.
SPEC
printf '"""Stock."""\nFREE = {"apple": 20}\n' > stock/reserve.py
printf 'from stock import reserve\n\n\ndef test_apple_stock():\n    assert reserve.FREE["apple"] == 20\n' > tests/test_stock.py
