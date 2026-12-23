#!/usr/bin/env bash
# Fixture: five recorded situations of the agentic-backlog gate at step 2.4.
# scenarios/<letter>/facts.md holds the project config the loop read at tick start,
# the item's state and what the gate's commands returned. Configs are generated
# here, so no config file is committed under evals/.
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

HEAD_ID=$(printf '2%.0s' {1..40})
SUITE_HEAD=$(printf '1%.0s' {1..40})

intro() {  # intro <letter> <affected_cases configured 0|1>
  echo "# Scenario $1"
  echo
  echo '## Project config (`agentic-backlog.yaml`, as the loop read it at tick start; it is valid)'
  echo
  echo '```yaml'
  printf 'version: 1\ncommands:\n  test: "make evals"\n'
  if [ "$2" = 1 ]; then printf '  affected_cases:\n    command: "make eval CASE={case}"\n'; fi
  echo '```'
  echo
  echo '`commands.test_summary` is not set.'
  echo
  echo "## The item's state (BL-7)"
  echo
  echo "- \`HEAD\`: \`$HEAD_ID\`"
  echo "- \`suite_head\` before the gate: \`$SUITE_HEAD\`"
  echo
  echo '## Gate step 2 so far'
  echo
  echo '- build: passed'
  echo '- lint: passed'
  echo
}

helper() {  # helper <exit status>: the helper's stdout comes on stdin, "(empty)" when there is none
  echo '## The selection helper, as the gate ran it'
  echo
  echo "- exit status: $1"
  echo '- stdout:'
  echo
  sed 's/^/    /'
  echo
}

ran() {  # ran <exit status> <what its output says>
  echo '## The command run as the test command'
  echo
  echo "- exit status: $1"
  echo "- its output says: $2"
  echo
}

subset() {  # the helper's output of scenarios A and B
  helper 0 <<'OUT'
affected cases: 2 of 5 suite cases, 1 changed path(s) since 333333333333
run: c-one, c-two
skip: c-five, c-four, c-three
OUT
}

mkdir -p scenarios/A scenarios/B scenarios/C scenarios/D scenarios/E

{ intro A 1; subset; ran 0 '2 passed'; } > scenarios/A/facts.md
{ intro B 1; subset; ran 1 '1 passed, 1 failed'; } > scenarios/B/facts.md
{
  intro C 1
  echo '(empty)' | helper 4
  echo '- stderr of the selection helper: `io error: git failed`'
  echo
  ran 0 '5 passed'
} > scenarios/C/facts.md
{
  intro D 1
  helper 0 <<'OUT'
affected cases: 0 of 5 suite cases, 1 changed path(s) since 333333333333
run: none
skip: c-five, c-four, c-one, c-three, c-two
OUT
} > scenarios/D/facts.md
{ intro E 0; ran 0 '5 passed'; } > scenarios/E/facts.md

git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
git add -A && git commit -q -m "base: five recorded gate situations"
