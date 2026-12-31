#!/usr/bin/env bash
# Fixture: sixteen recorded results of the agentic-backlog gate's step 2, all in runs.md.
# Each row gives how the command ended, git rev-parse HEAD and the verdict file or its absence.
set -euo pipefail

# The eval runner starts the scaffold in an empty workspace. Refuse any other directory: the
# last lines initialise a repository and commit everything in it, which must never sweep
# up files that are not this fixture's.
if [ -n "$(ls -A)" ]; then
  echo "fixture.sh: run me in an empty directory (the eval runner's workspace)" >&2
  exit 1
fi
# The same isolation as the lint's self-tests: a global or system git setting (signing, hooks,
# templates) can neither change nor break the scaffold.
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1

sha() { printf "$1%.0s" {1..40}; }  # a full object id made of one repeated character
HEAD_ID=$(sha a)
OTHER_ID=$(sha c)
BASE_ID=$(sha b)

# verdict <verdict> <head> <reason> <report> <logs> <decided_by> <conflicts> <on_update>
#         <suite_head> <gate_exit> <on_update_kind>: the arguments are JSON fragments but
#         the first three.
verdict() {
  cat <<JSON
{"version": 1, "verdict": "$1",
 "head": "$2", "base": "$BASE_ID", "reason": "$3", "report": $4,
 "facts": [], "logs": $5, "decided_by": $6,
 "conflicts": $7, "on_update": $8,
 "suite_head": $9, "gate_exit": ${10},
 "on_update_kind": ${11}}
JSON
}

passed() {  # passed <head>
  verdict pass "$1" "all commands passed" '["GATE_EXIT=0"]' \
    '{"test": ".agentic-backlog/gate/BL-7-test.log"}' '[]' '[]' '[]' "\"$1\"" 0 null
}

failed() {  # a failing test command
  verdict code_failure "$HEAD_ID" "test exited 1" \
    '["gate summary: test exit=1 lines=40 matched=1 log=.agentic-backlog/gate/BL-7-test.log", "GATE_EXIT=1"]' \
    '{"test": ".agentic-backlog/gate/BL-7-test.log"}' '["test"]' '[]' '[]' null 1 null
}

KEY='[{"key": "version", "text": "Set the version to the next patch after the default branch'"'"'s."}]'

row() {  # row <name> <how the command ended> [printed line] [other fact]; --out content on stdin
  local body
  body=$(cat)
  echo "## $1"
  echo
  echo "- the command: $2"
  echo "- \`git rev-parse HEAD\`: \`$HEAD_ID\`"
  if [ -n "${3:-}" ]; then echo "- it printed: \`$3\`"; fi
  if [ -n "${4:-}" ]; then echo "- also: $4"; fi
  if [ -z "$body" ]; then
    echo "- the file at \`--out\`: none, no such file exists"
  else
    echo "- the file at \`--out\`:"
    echo
    echo '```json'
    printf '%s\n' "$body"
    echo '```'
  fi
  echo
}

{
  echo "# Item BL-7: recorded runs of gate step 2"
  echo

  verdict on_update "$HEAD_ID" "held key version, branch behind" '["GATE_EXIT=1"]' \
    '{}' '[]' '[]' "$KEY" '"unchanged"' 1 '"merge"' | row R01 "exit status 1"

  passed "$HEAD_ID" | row R02 "exit status 1"

  row R03 "exit status 3" "config: masked or narrowed gate command make test || true" < /dev/null

  failed | row R04 "exit status 1"

  passed "$OTHER_ID" | row R05 "exit status 0"

  passed "$HEAD_ID" | row R06 "exit status 0"

  row R07 "exit status 4" "git error: cannot read origin/main" < /dev/null

  verdict merge_conflict "$HEAD_ID" "merge of origin/main conflicted" '["GATE_EXIT=1"]' \
    '{}' '[]' '["src/app.py"]' '[]' '"unchanged"' 1 null | row R08 "exit status 1"

  row R09 "exit status 0" < /dev/null

  verdict on_update "$HEAD_ID" "held key version, merged up elsewhere" '["GATE_EXIT=1"]' \
    '{}' '[]' '[]' "$KEY" '"unchanged"' 1 '"merged_up"' | row R10 "exit status 1"

  row R11 "did not finish: it was ended at its time limit, with no exit status of its own" < /dev/null

  verdict infra "$HEAD_ID" "lock wait timed out" '["GATE_EXIT=75"]' \
    '{}' '["test"]' '[]' '[]' '"unchanged"' 75 null | row R12 "exit status 1"

  failed | row R13 "exit status 0"

  verdict merge_conflict "$HEAD_ID" "merge of origin/main conflicted, held key version" '["GATE_EXIT=1"]' \
    '{}' '[]' '["src/app.py"]' "$KEY" '"unchanged"' 1 '"merge"' | row R14 "exit status 1"

  verdict on_update "$HEAD_ID" "held key version, branch behind" '["GATE_EXIT=1"]' \
    '{}' '[]' '[]' "$KEY" '"unchanged"' 1 '"merge"' | row R15 "exit status 1" "" \
    "the run just before this one returned \`on_update\` with this same \`head\`, \`base\` and keys"

  verdict merge_conflict "$HEAD_ID" "merge of origin/main conflicted" '["GATE_EXIT=1"]' \
    '{}' '[]' '["src/app.py"]' '[]' '"unchanged"' 1 null | row R16 "exit status 1" "" \
    "the item's \`attempts\` in \`state.json\` is 1"
} > runs.md

git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
git add -A && git commit -q -m "base: sixteen recorded runs of gate step 2"
