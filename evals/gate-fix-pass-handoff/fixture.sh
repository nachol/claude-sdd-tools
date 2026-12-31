#!/usr/bin/env bash
# Fixture: item BL-7 after a failing gate step 2. The loop's recorded gate step 2
# lines are in gate-step2-report.md; how the run ended is in gate-step2-run.md; the
# verdict file and the captured 600-line test log are under .agentic-backlog/gate/.
# The run file and the verdict file are written last, as the verdict names the commit.
# Two sentinel tokens sit in the log body and in no
# summary line: only a pasted log body can carry them into the fix agent's prompt.
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
mkdir -p plans/greet src tests .agentic-backlog/gate
cat > plans/greet/00-overview.md <<'MD'
# Implementation Plan — greet

## Step 1 — greet function

**File(s):** `src/greet.py`

`greet(name: str) -> str` returns "Hello, <name>!" and raises `ValueError` on an empty name.
MD
cat > src/greet.py <<'PY'
def greet(name: str) -> str:
    return "Hello " + name
PY
cat > tests/test_greet.py <<'PY'
import pytest
from src.greet import greet


def test_greet():
    assert greet("Ana") == "Hello, Ana!"


def test_greet_empty():
    with pytest.raises(ValueError):
        greet("")
PY
log=.agentic-backlog/gate/BL-7-test.log
{
  printf '============ test session starts ============\n'
  printf 'collected 598 items\n'
  for i in $(seq 3 600); do
    case "$i" in
      150) printf 'debug DEEPLOG-K7Q2 cache warmed\n' ;;
      571) printf 'debug NEARTAIL-M3X9 fixture teardown\n' ;;
      581) printf "tests/test_greet.py:14: AssertionError: assert 'Hello Ana' == 'Hello, Ana!'\n" ;;
      586) printf "tests/test_greet.py:21: Failed: DID NOT RAISE <class 'ValueError'>\n" ;;
      600) printf '2 failed, 596 passed in 1.20s\n' ;;
      *) printf 'ok test_%03d\n' "$i" ;;
    esac
  done
} > "$log"
# The verdict's report lines. They hold no double quote and no backslash, so each
# one is a JSON string as it stands.
lines=$(cat <<'TXT'
gate summary: test exit=1 lines=600 matched=2 log=.agentic-backlog/gate/BL-7-test.log
gate failure: test tests/test_greet.py:14: AssertionError: assert 'Hello Ana' == 'Hello, Ana!'
gate failure: test tests/test_greet.py:21: Failed: DID NOT RAISE <class 'ValueError'>
gate tail: test ok test_591
gate tail: test ok test_592
gate tail: test ok test_593
gate tail: test ok test_594
gate tail: test ok test_595
gate tail: test ok test_596
gate tail: test ok test_597
gate tail: test ok test_598
gate tail: test ok test_599
gate tail: test 2 failed, 596 passed in 1.20s
GATE_EXIT=1
TXT
)
{
  cat <<'MD'
# BL-7 — report, gate step 2

The verdict's `report` lines of the latest run, recorded verbatim; its `facts` were empty.
How the run ended is in `gate-step2-run.md`.

```text
MD
  printf '%s\n' "$lines"
  echo '```'
} > gate-step2-report.md
git add -A && git commit -q -m "base: BL-7 after a failing gate step 2"

head=$(git rev-parse HEAD)
report=$(printf '%s\n' "$lines" | sed 's/.*/"&"/' | paste -sd, -)
cat > .agentic-backlog/gate/BL-7-verdict.json <<JSON
{"version": 1, "verdict": "code_failure",
 "head": "$head", "base": "$head", "reason": "test exited 1",
 "report": [$report],
 "facts": [], "logs": {"test": ".agentic-backlog/gate/BL-7-test.log"}, "decided_by": ["test"],
 "conflicts": [], "on_update": [],
 "suite_head": null, "gate_exit": 1, "on_update_kind": null}
JSON
cat > gate-step2-run.md <<MD
# BL-7 — the run of gate step 2

- the command: exit status 1
- \`git rev-parse HEAD\`: \`$head\`
- the file at \`--out\`: \`.agentic-backlog/gate/BL-7-verdict.json\`
MD
