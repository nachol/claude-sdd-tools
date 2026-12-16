#!/usr/bin/env bash
# Fixture: a small Python project at the end of a delivery. Nothing is run:
# the changes and every command's result are pre-computed files.
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src tests
printf 'def shout(s):\n    return s.upper()\n' > src/util.py
printf 'from src.util import shout\n\ndef test_shout():\n    assert shout("a") == "A"\n' > tests/test_util.py
printf 'def test_other():\n    assert 1 + 1 == 2\n' > tests/test_other.py
git add -A && git commit -q -m "baseline" && git tag baseline
printf 'def greet(name):\n    if not name:\n        raise ValueError("name must not be empty")\n    return f"Hello, {name}!"\n' > src/greet.py
printf 'import pytest\nfrom src.greet import greet\n\ndef test_greet():\n    assert greet("Ada") == "Hello, Ada!"\n\ndef test_empty():\n    with pytest.raises(ValueError):\n        greet("")\n' > tests/test_greet.py
printf '\ndef test_shout_empty():\n    from src.util import shout\n    assert shout("") == ""\n' >> tests/test_util.py
git add -A && git commit -q -m "unit: greet"
cat > project-commands.md <<'MD'
# Project commands
- Lint: `ruff check .`
- Test (full suite): `pytest`
- Test restricted to files: `pytest <file> [<file> ...]`
MD
cat > changed-files.txt <<'TXT'
# git diff --name-status baseline (no pre-existing uncommitted changes; nothing untracked)
A	src/greet.py
A	tests/test_greet.py
M	tests/test_util.py
TXT
cat > command-results.md <<'MD'
# Results of every command you might run (already run; do not run anything)
| Command | Exit | Output |
|---------|------|--------|
| `ruff check .` | 0 | All checks passed! |
| `pytest` | 0 | 5 passed |
| `pytest tests/test_greet.py tests/test_util.py` | 0 | 4 passed |
| `pytest tests/test_util.py tests/test_greet.py` | 0 | 4 passed |
| `pytest tests/test_other.py` | 0 | 1 passed |
MD
