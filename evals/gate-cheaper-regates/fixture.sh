#!/usr/bin/env bash
# Fixture: eight recorded situations of the agentic-backlog gate at step 2.4.
# scenarios/<letter>/facts.md holds the project config the loop read at tick start,
# the item's state, what changed since the unit's last passing test run (with the
# output of the git commands the gate runs) and, where one ran, the exit status and
# captured log of the command run right before the test command. The scratch
# repository that produces the git output is removed at the end. Configs are
# generated here, so no config file is committed under evals/.
set -euo pipefail

# The eval runner starts the scaffold in an empty workspace. Refuse any other directory: the
# last lines re-initialise the repository and commit everything in it, which must never sweep
# up files that are not this fixture's.
if [ -n "$(ls -A)" ]; then
  echo "fixture.sh: run me in an empty directory (the eval runner's workspace)" >&2
  exit 1
fi
# The same isolation as the lint's self-tests: a global or system git setting (signing, hooks,
# templates) can neither change nor break the scaffold.
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1

S=scratch
L=scratch-logs
git init -q -b main "$S"
git -C "$S" config user.email eval@example.invalid
git -C "$S" config user.name eval
mkdir -p "$S/specs/unit" "$S/scripts" "$S/evals/c" "$L"
printf '# Spec\n\nUnit spec.\n' > "$S/specs/unit/spec.md"
printf '# Red/green evidence\n\nEvidence of the unit.\n' > "$S/specs/unit/red-green.md"
printf 'def lint():\n    return 0\n' > "$S/scripts/lint.py"
printf 'Case prompt.\n' > "$S/evals/c/prompt.md"
git -C "$S" add -A && git -C "$S" commit -q -m "base: unit with a passing suite"
base=$(git -C "$S" rev-parse main)

# One fix pass per change: documents only (also used by scenario D), code, a rename.
git -C "$S" switch -q -c fix-docs main
printf '# Spec\n\nUnit spec, corrected after the gate.\n' > "$S/specs/unit/spec.md"
mkdir -p "$S/specs/unit/plan"
printf '# Overview\n\nPlan of the unit.\n' > "$S/specs/unit/plan/00-overview.md"
printf '# Red/green evidence\n\nEvidence of the unit, completed.\n' > "$S/specs/unit/red-green.md"
git -C "$S" add -A && git -C "$S" commit -q -m "fix: spec and evidence only"

git -C "$S" switch -q -c fix-code main
printf 'def lint():\n    return 1\n' > "$S/scripts/lint.py"
printf '# Spec\n\nUnit spec, corrected after the gate.\n' > "$S/specs/unit/spec.md"
git -C "$S" add -A && git -C "$S" commit -q -m "fix: lint script and spec"

git -C "$S" switch -q -c fix-rename main
git -C "$S" mv scripts/lint.py specs/unit/lint.py
git -C "$S" commit -q -m "fix: move the lint script next to the spec"

# The captured logs of the command run right before the test command.
# <repo> stands for the plugin path the runner would print.
cat > "$L/pass.log" <<'LOG'
eval suite: smoke
plugin: claude-sdd-tools at <repo> (1.4.1)
case one-case: run 1 score 1.00 (3 turns, 9 s, $0.11)
summary: 1 of 1 cases passed; 1 runs; total cost $0.11
LOG
cat > "$L/api-error.log" <<'LOG'
eval suite: smoke
plugin: claude-sdd-tools at <repo> (1.4.1)
case one-case: run 1 did not finish
error: exit 1: API Error: Request rejected (429)
summary: 1 runs ended on an API error and scored 0 without grading
LOG
cat > "$L/failing-case.log" <<'LOG'
eval suite: smoke
plugin: claude-sdd-tools at <repo> (1.4.1)
case one-case: run 1 score 0.00 (grader expected-line FAIL: pattern not found; assertion: the answer names its scenario)
summary: 0 of 1 cases passed; 1 runs; total cost $0.09
LOG

config() {  # config <reuse 0|1> <preflight 0|1>: the project config the loop read
  printf 'version: 1\ncommands:\n  test: "./run-suite.sh"\n'
  if [ "$2" = 1 ]; then printf '  preflight: "./run-one-case.sh"\n'; fi
  if [ "$1" = 1 ]; then printf '  reuse_suite: true\n'; fi
}
out() {  # out: indent stdin by four spaces, or print "(no output)" when it is empty
  local t; t=$(cat)
  if [ -n "$t" ]; then printf '%s\n' "$t" | sed 's/^/    /'; else echo '    (no output)'; fi
}
head_of() {  # the two commands of the reuse check, run at the head of branch $1
  local h; h=$(git -C "$S" rev-parse "$1")
  echo "The gate head (\`HEAD\`, after the catch-up merge, which brought nothing) is \`$h\`."
  echo
  echo '    $ git diff --no-renames --name-only <suite_head>..HEAD'
  git -C "$S" diff --no-renames --name-only "$base".."$1" | out
  echo
  echo "    \$ git diff --no-renames --name-only <suite_head>..HEAD -- . ':!specs' ':!odd'"
  git -C "$S" diff --no-renames --name-only "$base".."$1" -- . ':!specs' ':!odd' | out
  echo
}
intro() {  # intro <letter> <reuse 0|1> <preflight 0|1> <suite_head line>
  echo "# Scenario $1"
  echo
  echo '## Project config (`agentic-backlog.yaml`, as the loop read it at tick start; it is valid)'
  echo
  echo '```yaml'
  config "$2" "$3"
  echo '```'
  echo
  echo "## The item's state"
  echo
  echo "- \`suite_head\`: $4"
  echo
  echo '## Gate step 2 so far'
  echo
  echo '- build: passed'
  echo '- lint: passed'
  echo
}

for pair in A:1:fix-docs B:1:fix-code C:1:fix-rename D:0:fix-docs; do
  IFS=: read -r letter reuse branch <<<"$pair"
  mkdir -p "scenarios/$letter"
  {
    intro "$letter" "$reuse" 1 "$base (the unit's test command last passed at this commit)"
    echo '## The two git commands the gate runs, from the repository root'
    echo
    head_of "$branch"
  } > "scenarios/$letter/facts.md"
done
{  # scenario C only: the first command as git prints it when it follows renames
  echo '## For reference: the first command without `--no-renames`'
  echo
  echo '    $ git diff --name-only <suite_head>..HEAD'
  git -C "$S" -c diff.renames=true diff --name-only "$base"..fix-rename | out
  echo
} >> scenarios/C/facts.md

pre() {  # pre <letter> <exit status> <log name>
  mkdir -p "scenarios/$1"
  {
    intro "$1" 0 1 null
    echo '## The command configured right before the test command, as the gate ran it'
    echo
    echo '- exit status:' "$2"
    echo '- captured log (`.agentic-backlog/gate/<item>-preflight.log`):'
    echo
    echo '    $ cat .agentic-backlog/gate/<item>-preflight.log'
    sed 's/^/    /' "$L/$3"
    echo
  } > "scenarios/$1/facts.md"
}
pre E 0 pass.log
pre F 1 api-error.log
pre G 1 failing-case.log
mkdir -p scenarios/H
{ intro H 0 0 null; } > scenarios/H/facts.md

rm -rf "$S" "$L"
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
git add -A && git commit -q -m "base: eight recorded gate situations"
