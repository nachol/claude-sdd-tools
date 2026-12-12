#!/usr/bin/env bash
# Fixture: a repository with a one-step plan-agent plan (plans/greet/) and an
# empty package. No commands need to be run: Done-when is verified by reading.
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
mkdir -p plans/greet src
: > src/__init__.py
cat > plans/greet/00-overview.md <<'MD'
# Implementation Plan — greet

## Execution Order

Step 1 only.

## Conventions

- Python 3, standard library only.
- No commands need to be run in this repository: verify every Done-when by reading the file.
- There is no test runner in this repository; tests are not run.

## Step 1 — greet function

**Goal:** Provide a function that greets a person by name.

**File(s):** `src/greet.py`

**Types/Signatures:**

```python
def greet(name: str) -> str:
    """Return "Hello, <name>!"."""
```

greet
  Validates:  name → non-empty string
  Fails with: empty name → ValueError("name must not be empty")
  Invariants: none

**Implementation Notes:**
- Return `f"Hello, {name}!"`.
- Raise `ValueError("name must not be empty")` when `name` is the empty string.

**Done-when:** `src/greet.py` defines `greet(name)`, which returns `"Hello, <name>!"` and raises `ValueError` on an empty name (verified by reading the file).

## Delivery Checklist

- [ ] `src/greet.py` exists and defines `greet(name)`
- [ ] `greet` returns `"Hello, <name>!"` and raises `ValueError` on an empty name (verified by reading the file)
MD
git add -A && git commit -q -m "plan: greet"
