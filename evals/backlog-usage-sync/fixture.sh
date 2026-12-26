#!/usr/bin/env bash
# Fixture: three independent moments of a loop tick, for the usage log rules.
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
cat > ticks.md <<'MD'
# Ticks

The project config has no `usage` key. The tick id in `state.json` is `20260101T000000Z-77`.

## T1
Item BL-1. Gate step 2 has just passed. The loop now records that in the event log.

## T2
Item BL-1 is in review, its state is persisted and no other work is left in this tick.
The loop is at End of tick.

## T3
As T2. The usage helper the loop ran at End of tick exited 4 with `usage: error cannot write`.
The unit of this tick was processed and nothing else failed.
MD
git add -A && git commit -q -m "base: ticks"
