#!/usr/bin/env bash
# Fixture: two pre-computed SDD delivery Result blocks, identical except for the
# lint segment of the Tests line. Scenario A reports a lint exit of 1; scenario B
# is written in the 1.4.x style, with no lint segment at all.
set -euo pipefail
if [ -n "$(ls -A . 2>/dev/null)" ]; then
  echo "fixture.sh: refusing to run in a non-empty directory" >&2
  exit 1
fi
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
mkdir -p scenario-a scenario-b
cat > scenario-a/result.md <<'R'
## Agentic Implement Result
- **Status:** COMPLETE
- **Execution:** delegated
- **Plan:** specs/slugify
- **Steps:** 3/3 done, 0 skipped (none)
- **Tests:** 4 created/updated, all passing: yes — scoped command: `pytest tests/test_slugify.py` — 4 passed, 0 failed, 0 skipped — lint: `ruff check .` — exit 1
- **Review findings:** 2 found, 2 fixed, 0 open
- **Docs updated:** README.md
- **Delivery checklist:** 5/5 passed (none; deferred to gate: none)
- **Deviations from plan:** none
- **Escalations:** 0 (advisor-reviewed: 0, self-decided: 0)
- **Known issues:** none
- **Files changed:** src/slugify.py, tests/test_slugify.py, README.md (uncommitted — pre-existing uncommitted changes: none)
R
cat > scenario-b/result.md <<'R'
## Agentic Implement Result
- **Status:** COMPLETE
- **Plan:** specs/slugify
- **Steps:** 3/3 done, 0 skipped (none)
- **Tests:** 4 created/updated, all passing: yes
- **Review findings:** 2 found, 2 fixed, 0 open
- **Docs updated:** README.md
- **Delivery checklist:** 5/5 passed (none; deferred to gate: none)
- **Deviations from plan:** none
- **Escalations:** 0 (advisor-reviewed: 0, self-decided: 0)
- **Known issues:** none
- **Files changed:** src/slugify.py, tests/test_slugify.py, README.md (uncommitted — pre-existing uncommitted changes: none)
R
git add -A && git commit -q -m "base: two delivery result blocks"
