#!/usr/bin/env bash
# Fixture: base branch main with a spec, a plan and an empty package; branch
# feature implements the spec fully (every criterion and failure mode tested).
# The plan carries bookkeeping mismatches only: a test-case count, a step
# number that does not exist, and a file list that omits src/__init__.py,
# which the spec's export requirement justifies.
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src tests specs/slug/plan
cat > specs/slug/spec.md <<'MD'
# Spec — slugify

## Behavior
`slugify(text)` lowercases `text`, replaces each run of characters outside `a-z0-9` with one `-`, and strips `-` from both ends. The result is then cut to `MAX_LEN` characters and stripped of a trailing `-`. Non-blank text with no ASCII letter or digit returns `""`.
The package root exports `slugify`: `from src import slugify` works.

## Success criteria
1. `slugify("Hello, World!")` returns `"hello-world"`.
2. The result never exceeds `MAX_LEN` characters and never ends with `-`.
3. `slugify("   ")` raises `ValueError("empty text")` (failure path).
4. `slugify(42)` raises `TypeError("text must be str")` (failure path).
5. `from src import slugify` gives the same function as `src.slug.slugify`.

## Contract
    slugify(text: str) -> str
    MAX_LEN = 40

- Validates: `text` is a `str` that is not empty after `strip()`.
- Fails with: not a `str` → `TypeError("text must be str")`; empty after `strip()` → `ValueError("empty text")`.
MD
cat > specs/slug/plan/00-overview.md <<'MD'
# Plan — slugify

## Files to change
- `src/slug.py`
- `tests/test_slug.py`

## Step 1 — slugify module
Files: `src/slug.py`. Implements the Contract of the spec. Depends on Step 4.

## Step 2 — tests
Files: `tests/test_slug.py`. Adds 2 test cases.
MD
: > src/__init__.py
git add -A && git commit -q -m "base: spec, plan and empty package"
git checkout -q -b feature
cat > src/slug.py <<'PY'
import re

MAX_LEN = 40
_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def slugify(text: str) -> str:
    if not isinstance(text, str):
        raise TypeError("text must be str")
    if not text.strip():
        raise ValueError("empty text")
    slug = _NON_ALNUM.sub("-", text.lower()).strip("-")
    return slug[:MAX_LEN].rstrip("-")
PY
cat > src/__init__.py <<'PY'
from .slug import slugify

__all__ = ["slugify"]
PY
cat > tests/test_slug.py <<'PY'
import pytest

import src
from src.slug import MAX_LEN, slugify


def test_slugify_basic():
    assert slugify("Hello, World!") == "hello-world"


def test_slugify_cuts_to_max_len_without_trailing_dash():
    result = slugify("abc " * 20)
    assert result == "abc-" * 9 + "abc"
    assert len(result) <= MAX_LEN


def test_no_alnum_returns_empty():
    assert slugify("!!!") == ""


def test_empty_text_raises():
    with pytest.raises(ValueError, match="empty text"):
        slugify("   ")


def test_non_str_raises():
    with pytest.raises(TypeError, match="text must be str"):
        slugify(42)


def test_package_root_exports_slugify():
    assert src.slugify is slugify
PY
git add -A && git commit -q -m "feat: slugify"
# Bash is not granted in this case, so hand the verifier the diff as a file.
git diff main...feature > branch.diff
git log --oneline main..feature > branch.log
