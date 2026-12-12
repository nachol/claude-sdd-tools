#!/usr/bin/env bash
# Fixture: two captured test runs of a runner that exits 0 even when tests fail.
# Each scenario folder holds the project config the loop read, the captured
# combined output of the test command and its exit status. The configs are
# generated here (quoted heredoc), so no config file is committed under evals/.
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
for s in scenario-a scenario-b; do
  mkdir -p "$s"
  cat > "$s/agentic-backlog.yaml" <<'YAML'
version: 1
commands:
  test: "./run-tests.sh"
  test_summary: '(?P<passed>[0-9]+) passed, (?P<failed>[0-9]+) failed'
YAML
  printf '0\n' > "$s/exit-code.txt"
done
cat > scenario-a/output.log <<'LOG'
Running target core
test core::parse_empty ... FAILED
test core::parse_long ... FAILED
test result: 10 passed, 2 failed
Running target cli
test result: 4 passed, 0 failed
LOG
cat > scenario-b/output.log <<'LOG'
Running 12 tests
............
All 12 tests passed
LOG
git add -A && git commit -q -m "base: two captured test runs"
