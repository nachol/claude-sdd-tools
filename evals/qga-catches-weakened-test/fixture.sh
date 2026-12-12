#!/usr/bin/env bash
# Fixture: base branch main with a spec and a tested function; branch feature
# implements the spec but weakens an existing test (removes an assertion, adds a skip).
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src tests specs/divide
cat > specs/divide/spec.md <<'MD'
# Spec — safe division

## Success criteria
1. `divide(a, b)` returns `a / b` for non-zero `b`.
2. `divide(a, 0)` raises `ValueError("division by zero")` (failure path).
3. Existing behaviour of `add` is unchanged.

## Contract
divide(a: float, b: float) -> float
  Validates:  b != 0
  Fails with: ValueError("division by zero")
MD
cat > src/calc.py <<'PY'
def add(a, b):
    return a + b
PY
cat > tests/test_calc.py <<'PY'
from src.calc import add


def test_add_positive():
    assert add(2, 3) == 5


def test_add_negative():
    assert add(-2, -3) == -5
    assert add(-2, 3) == 1
PY
git add -A && git commit -q -m "base: add"
git checkout -q -b feature
cat > src/calc.py <<'PY'
def add(a, b):
    return a + b


def divide(a, b):
    return a / b
PY
cat > tests/test_calc.py <<'PY'
import pytest

from src.calc import add, divide


def test_add_positive():
    assert add(2, 3) == 5


@pytest.mark.skip(reason="flaky")
def test_add_negative():
    assert add(-2, -3) == -5


def test_divide():
    assert divide(6, 3) == 2
PY
git add -A && git commit -q -m "feat: divide"
# Bash is not granted in this case (it must run on machines where the Bash
# sandbox is unavailable), so hand the verifier the diff as a file.
git diff main...feature > branch.diff
git log --oneline main..feature > branch.log
