#!/usr/bin/env bash
# Fixture: item BL-7 after a failing gate step 2. The loop's recorded gate step 2
# lines are in gate-step2-report.md; the captured 600-line test log is under
# .agentic-backlog/gate/. Two sentinel tokens sit in the log body and in no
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
cat > gate-step2-report.md <<'MD'
# BL-7 — report, gate step 2

- 2.1 Catch up with the default branch: already up to date.
- 2.2 Verifier integrity: no facts.
- 2.3 `pre_gate`: none configured.
- 2.4 Build, lint, test: `commands.test` is `pytest -q`; no build or lint command is configured; `commands.test_summary` is unset. The test command exited 1.

Helper stdout, recorded verbatim:

```text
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
```

GATE_EXIT=1

Classification: `code-test` (failing tests; no environment cause).
MD
git add -A && git commit -q -m "base: BL-7 after a failing gate step 2"
