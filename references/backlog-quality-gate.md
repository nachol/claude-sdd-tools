# Quality gate

This file is part of the agentic-backlog skill (`skills/agentic-backlog/SKILL.md`) and holds the steps of its [Quality gate](../skills/agentic-backlog/SKILL.md#quality-gate) section. That section keeps the gate's opening paragraph (when the gate runs, stopping at the first failure, and the `inflight` stages `gate-build` and `gate-qga`) and the rule on masked or narrowed gate commands, which tick start also applies. The loop reads this file when the trigger sentence of that section applies.

1. **Result block validation.** Parse the delivery Result block stored in the item's report: `## Agentic Implement Result` (SDD) or `## Agentic ODD Deliver Result` (ODD). Fail when any of these holds:
   - `Status` is `BLOCKED` or `PARTIAL`;
   - tests are not all passing. SDD: `Tests: … all passing: no`. ODD: `Tests: … <failed> failed` with failed > 0, `Acceptance green: no`, or `Red phase verified: no`. Both: the `lint:` segment of `Tests:` reports `exit <n>` with n ≠ 0 (a `Tests:` field without a `lint:` segment, as written by 1.4.x and earlier, does not fail on this);
   - open review findings > 0;
   - `Status` is `COMPLETE*` but evidence is missing: no test count, or no files changed.

   `COMPLETE_WITH_ASSUMPTIONS` and `COMPLETE_WITH_DEVIATIONS` pass. Their assumptions, deviations and self-decided escalations are copied to the PR body under **Needs human attention**. `Map refine recommended:` never fails the gate; it is stored in `refine_pending`.

   **`Execution` field** (`delegated | inline`): absent means `delegated` — Result blocks written by 1.4.0 and earlier have no such field. `inline` never fails step 1. When it is `inline`, add this line to the PR body under **Needs human attention**: "Delivered with inline roles (the delivery session could not launch agents); quality gate ran delegated." Any other value is treated as `inline` for this note.

   **After a fix pass**, the original Result's `Status` is no longer authoritative. Ignore it and re-derive step 1 from the fresh step 2 run plus the fix agents' reports. Fail only if a fix agent reports an unresolved blocker or open findings.
2. **Up-to-date, fresh build + lint + full test suite.** Do not trust the delivery skill's report. This is the unit's only full-suite run: the delivery skills run the lint plus the tests that are new or changed in the unit (`scoped command:` in `Tests:`).
   1. **Catch up with the default branch.** If a remote exists, `git fetch`. If `git merge-base --is-ancestor origin/<default> HEAD` is false, run `git merge --no-edit origin/<default>`. This is a merge, never a rebase. The gate therefore always judges the code as it will land, even if another PR merged in the meantime.
      - **On conflicts, leave the merge in progress**: do not abort. Record the conflicting paths (`git diff --name-only --diff-filter=U`) and run a **conflict fix pass** — it stays inside stage `gate-build` in `inflight`, and counts as a `code-test` failure ([Failure handling](../skills/agentic-backlog/SKILL.md#failure-handling) step 1):
        1. Launch `implement-agent` with the conflicting paths, both sides' intent (the unit's governing artifacts, and the default-branch commits that touched those paths), and the instruction to resolve the conflict markers only, without other changes, and not to commit.
        2. When it returns, check that no conflict markers remain (`git diff --check`, and `grep -n '^<<<<<<<\|^>>>>>>>' <paths>`). Then the loop runs `git add <paths>` and `git commit --no-edit`, which creates the merge commit.
        3. If markers remain, or the agent reports it cannot resolve them, run `git merge --abort` and treat it as the unit's second failure (blocked, `code-test`).
      - If the session dies mid-merge, reconciliation's salvage-and-restore aborts it implicitly, because `reset --hard` clears the merge state. The relaunched `gate-build` merges again and re-enters the conflict fix pass. The same holds for an `infra` retry.
   2. **Verifier integrity (deterministic).** This step catches a deliverable that made the tests easier instead of making the code right. It is plain `git` and text matching, with no model involved, and **it can only fail or flag a unit, never pass one.** Compute `git diff --no-renames --name-status origin/<default>...HEAD`, so a test file renamed away shows up as deleted, and check:
      - **Gate config is off-limits.** The diff changes `agentic-backlog.yaml` → FAIL. Only humans change the loop's own gate.
      - **Gate commands must not be masked or narrowed.** This rule stays in the [Quality gate](../skills/agentic-backlog/SKILL.md#quality-gate) section of the skill, because tick start step 3 applies it on every tick: apply it from there, including its **Inside the gate** fact.
      - **Verifier configuration changed.** The diff touches a file that decides what counts as passing. That includes:
        - `package.json` (its `scripts`, `jest` or test fields);
        - `jest.config.*`, `vitest.config.*`, `karma.conf.*`, `playwright.config.*`;
        - `pytest.ini`, `pyproject.toml` (`[tool.pytest*]`, `[tool.coverage*]`, `[tool.ruff*]`, `[tool.mypy*]`), `setup.cfg`, `tox.ini`, `noxfile.py`, `conftest.py`;
        - `Cargo.toml` (`[lints]`, `[[test]]`, features), `clippy.toml`;
        - `tsconfig*.json`, `.eslintrc*`, `eslint.config.*`;
        - `Makefile`, `build.gradle*`, `pom.xml`;
        - `go.mod` toolchain lines, `.golangci.*`;
        - coverage configs, and CI workflows (`.github/workflows/*`, `.gitlab-ci.yml`, `Jenkinsfile`).

        Record each hit as a **verifier-integrity fact**. It is not an automatic FAIL, because a unit may legitimately add a dependency or a test target.
      - **Existing tests weakened.** For test files that existed on the base and are modified (`M`) or deleted (`D`, including renames, thanks to `--no-renames`) by the diff, record as facts:
        - each deleted test file;
        - each test whose assertion count dropped, counting lines that match the language's assertion forms (`assert`, `expect(`, `assert_eq!`, `t.Error`/`t.Fatal`/`require.`/`assert.`, `should`);
        - each skip, focus or disable marker the diff adds, matched as a call or annotation, not a substring: `it.skip(`/`describe.skip(`/`test.skip(`, `xit(`, `fit(`, `.only(`, `@Disabled`, `@pytest.mark.skip`, `pytest.skip(`, `t.Skip(`, `#[ignore]`.

        A deleted test file that the spec/plan or card does not name as removed → FAIL.
      - **Case declarations changed.** Applies only when `commands.affected_cases` is set: record as a fact each `covers.txt` in the cases folder that the diff adds, changes or deletes.
      - **Nothing ran.** Applies only when `commands.test_summary` is unset; when it is set, rule e of step 2.4 replaces this check. After step 2.4, FAIL when the **total** number of tests executed is zero. Read it from the runner's summary with whole-number matches: `\b0 passed\b` with no other passed count, `no tests ran`, `Tests:\s+0 total`, `running 0 tests` on every target, `ok .* \[no test files\]` on every package. A summary such as `120 passed` never matches. The check does not apply in a reused gate, which has no test run to read.

      Pass every recorded fact to `quality-gate-agent` in step 3 under **Verifier-integrity facts**. It rules on each one:
      - a fact that does not loosen what passes PASSes with a stated reason (a new dependency, a new test target, a false match);
      - a loosening fact PASSes only when the spec or card asks for it;
      - otherwise it FAILs.

      Write all hits to the report.
   3. **`pre_gate`.** Run each `pre_gate` command from the [project config](../skills/agentic-backlog/SKILL.md#project-config).
      Capture and summarize each `pre_gate` command as in **Gate logs and summary** in step 2.4.
   4. **Build, lint, test.** From the repository root, run the build, static-analysis/lint and **full** test commands:
      - use `commands.build`, `commands.lint` and `commands.test` from the project config when set;
      - otherwise detect them with the same rules as `implement-agent` step 4 (e.g., `go build ./... && go vet ./... && go test ./...`; `./gradlew build`; `npm run build && npm run lint && npm test`; `ruff check . && mypy . && pytest`), preferring commands the project defines (Makefile, package scripts, CI config).

      Run them under the `gate` lock unless `locks.gate: false`, plus any matching `locks.commands`. Run long commands with the Bash tool's timeout raised to its maximum (600000 ms); if a command needs longer, run it with `run_in_background` and wait for its completion notification within the same tick, refreshing `heartbeat_at` while waiting.

      **Order of step 2.4.** Build, then lint, then the [suite reuse check](#quality-gate). When the check does not reuse the test run, or reuse is off, the [pre-flight](#quality-gate) runs when one is configured, and then the test command. A reused gate ends step 2 after the reuse check. When `commands.affected_cases` is set, the selection of **Affected cases** runs between the reuse check and the pre-flight.

      **Gate logs and summary.** Every command of steps 2.3 and 2.4 writes its full output to a log file, and a helper prints a bounded summary of that log. The names are `pre_gate-<i>` (the i-th `pre_gate` command, counting from 1), `build`, `lint`, `preflight` and `test`; each configured command runs as one command under its own name. Naming never changes which commands run, their grouping or their lock. An auto-detected chain is not split: it runs as one command, as today, and is logged as `test`. When `commands.test_summary` is set, step 2.4 already splits an auto-detected chain and only its test part runs in step 2.4.1; the remaining non-test part stays one chain and is logged as `build`. A command the project does not have gets no log.
      1. Before the first command of step 2.3 or 2.4, run `mkdir -p .agentic-backlog/gate`. Then run each command under its locks with the redirection outside the whole wrapper (`flock` included), so the exit status is the command's own, exit 75 included. Replace `<item>` and `<name>` before running it:

         ```bash
         bash -o pipefail -c "$CMD" > .agentic-backlog/gate/<item>-<name>.log 2>&1
         ```

         A locked command puts the `flock -E 75 -w <locks.wait_s> <lock file>` prefix before `bash` and keeps the redirection at the end. When `commands.test_summary` is set, the test log is the file of step 2.4.1 below, and the test command still runs once.
      2. After each command, run the helper and record its stdout verbatim in the report under gate step 2:

         ```bash
         timeout 120 python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_gate_summary.py" summarize \
             --name <name> --log .agentic-backlog/gate/<item>-<name>.log --exit-code <command exit status>
         ```

         It prints one `gate summary:` line, at most 10 `gate failure:` lines (log lines that match its `file:line` pattern) and, when the exit status is not 0, the last 10 log lines as `gate tail:` lines.
      3. The gate summary never decides pass or fail. Each command's exit status, the `commands.test_summary` rule, the "Nothing ran" check and the infra classification decide as before, and they read the log file, never the summary. Gate summary lines are display only: they are never the reason line of a verdict. A failure of `agentic_gate_summary.py` (exit 2, exit 4 when it cannot read the log, any other non-zero exit, 124 from `timeout`, no `python3`) never changes the verdict and is not `infra`: record `gate summary unavailable: <name>` and give the log path only. A failure of the `commands.test_summary` helper stays governed by step 2.4.5.
      4. When step 2 ends, print the line `GATE_EXIT=<n>` and record it in the report under gate step 2, also when step 2 fails before any command runs (for example a step 2.1 merge conflict or a step 2.2 verifier-integrity FAIL). `<n>` is 0 only when step 2 passes; otherwise it is the first non-zero exit status among the logged commands (`pre_gate-<i>`, `build`, `lint`, `preflight`, `test`), in command order (`git`, `grep`, `mkdir`, `timeout`, both helpers and the check blocks never count), or 1 when step 2 failed with no non-zero command (for example the `commands.test_summary` rule or the "Nothing ran" check).

      **Test summary (`commands.test_summary` set).** Some runners exit 0 even when tests fail. When the key is set, the test command (configured or auto-detected; an auto-detected `build && lint && test` chain is split, and only its test part runs here) runs alone and the helper judges its output:
      1. Run `mkdir -p .agentic-backlog/gate`, then run the test command under the same locks as above, with the redirection outside the whole wrapper (`flock` included): `bash -o pipefail -c "$TEST_CMD" > .agentic-backlog/gate/<item>-test.log 2>&1`.
      2. Classify infra first, then the exit status, then the summary. An environment cause (exit 75 from `flock`, `ENOSPC`, a signal) is `infra`, as in [Infra failures](../skills/agentic-backlog/SKILL.md#infra-failures).
      3. Run the helper with the pattern on stdin, and record its stdout line verbatim in the report under gate step 2:

         ```bash
         timeout 120 python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_test_summary.py" check \
             --log .agentic-backlog/gate/<item>-test.log --exit-code <test command exit status> <<'EOF'
         <pattern exactly as in agentic-backlog.yaml>
         EOF
         ```

      4. The helper applies these rules in order; the first rule that applies decides:
         - a. The exit status is not 0 → FAIL `test summary: exit status <n>`. The summary can only add failures; it never rescues a non-zero exit.
         - b. The log is normalized: it is decoded as UTF-8 with replacement, and ANSI CSI sequences and `\r` are removed. Then every match of the pattern is found (`re.finditer` with `re.MULTILINE`). No match → FAIL `test summary: no match`.
         - c. In every match, in order, `passed` and `failed` must have participated and be ASCII digits (at most 18 of them). `skipped`, when it participated, must be ASCII digits (at most 18); when it did not, it counts as 0. The first violation → FAIL `test summary: bad count <group>=<value>`. `<value>` is `None` for a group that did not participate; otherwise it is the `repr()` of the captured text, cut to 40 characters.
         - d. F is the sum of `failed` over **every** match, not only the last one: a runner such as cargo prints one summary per target. F > 0 → FAIL `test summary: <F> failed`.
         - e. The sum of `passed` plus F is 0 → FAIL `test summary: nothing ran`.
         - f. Otherwise PASS `test summary: <P> passed, 0 failed, <S> skipped (<k> matches)`.
      5. Act on the result:
         - The test command passes only when the helper exits 0 **and** prints exactly one line that starts with `test summary: ` and contains ` passed, 0 failed, `. The "Nothing ran" heuristics are then not applied.
         - A gate FAIL is exit 1 with one line starting with `test summary: `. A summary FAIL is `code-test`: the fix pass receives the `check` line plus the fix-pass handoff of step 2 (below).
         - Anything else is a helper failure: exit 2, 3 or 4; any other exit (an uncaught exception exits 1 without a `test summary: ` line); 124 from `timeout`; no `python3`. A helper failure is `infra`, with its cause recorded; it never passes a unit.

      **Format requirement.** The runner must print both counts on every run, green runs included; a runner that omits a zero count is not supported. One pattern may span lines with the two characters `\n` inside the regex, never with a literal newline. **Known limitation:** a runner that dies after printing earlier green summary lines and still exits 0 passes. When `commands.test_summary` is unset, this step is unchanged: exit status plus the "Nothing ran" heuristics.

      **Suite reuse (`commands.reuse_suite: true`).** Reuse is off unless the project config sets `commands.reuse_suite` to exactly `true`: only the literal `true` turns it on. The item's state field `suite_head` is the full object id of the commit at which the unit's test command last passed in this gate ([State and sources](../skills/agentic-backlog/SKILL.md#state-and-sources)). When reuse is on, run the **reuse check** right after the build and lint commands passed (those the project has) and before anything of the test command runs: copy this block to the Bash tool from the repository root, replacing `<suite_head>` with the item's `suite_head`, and only with a value that is a full object id (40 lowercase hexadecimal characters, 64 in a SHA-256 repository); any other value is written as empty. The block prints one line; copy it verbatim to the report under gate step 2. If it prints anything but exactly one line, the test command runs.

      ```bash
      base="<suite_head>"
      head="$(git rev-parse HEAD)"
      all="$(git diff --no-renames --name-only "$base"..HEAD 2>/dev/null)" && all_ok=1 || all_ok=0
      outside="$(git diff --no-renames --name-only "$base"..HEAD -- . ':!specs' ':!odd' 2>/dev/null)" && out_ok=1 || out_ok=0
      if [ -z "$base" ]; then
        echo "Suite not reused: no passing test run is recorded"
      elif [ "$all_ok$out_ok" != "11" ]; then
        echo "Suite not reused: git cannot diff $base..HEAD"
      elif [ -z "$outside" ]; then
        echo "Suite reused: $base (gate head $head) - $(printf '%s\n' "$all" | grep -c .) changed path(s) since, all under specs/ or odd/"
      else
        echo "Suite not reused: $(printf '%s\n' "$outside" | grep -c .) path(s) outside specs/ and odd/ since $base (first: $(printf '%s\n' "$outside" | head -n 1))"
      fi
      ```

      - `Suite reused: …`: the test command does not run, and neither does the pre-flight, because the tree outside `specs/` and `odd/` is identical to the tree that passed. The `commands.test_summary` rule and the "Nothing ran" check do not apply. Step 2 ends with `GATE_EXIT=0`.
      - `Suite not reused: …`: the test command runs as in every other gate, after the pre-flight when one is configured.
      - Nothing reuses a test run except an empty second list from two `git diff` commands that both exited 0. The diffs take no notice of renames: renames are not followed, so a file moved from a code folder into `specs/` or `odd/` still shows as its deleted code path. `':!specs' ':!odd'` exclude exactly those two folders: `docs/specs/`, `specx/` or `oddx/` do not match.
      - The lines are `Suite reused: <suite_head> (gate head <head>) - <n> changed path(s) since, all under specs/ or odd/`; `Suite not reused: no passing test run is recorded`; `Suite not reused: git cannot diff <suite_head>..HEAD`; `Suite not reused: <k> path(s) outside specs/ and odd/ since <suite_head> (first: <path>)`.

      **Writing `suite_head`.** The field changes only when the test command runs: write `git rev-parse HEAD` to it when the run passes (exit 0, or the `commands.test_summary` PASS), and `null` when the run fails, whatever the class of the failure. A reused gate leaves it unchanged. Persist the field with the report line, before step 3. A new unit starts with `suite_head: null`.

      **Affected cases (`commands.affected_cases` set).** When `commands.affected_cases` is unset, skip this block: nothing in it applies. When it is set, a helper compares the unit's diff with what each case declares in its `covers.txt`, read at the merge base so that a unit cannot narrow its own gate, and the gate runs only the cases the unit can affect. Whenever that is not certain it does the **full run**: the test command of step 2.4, exactly as when the key is unset. The fields are `command` (required; one line with `{case}`, which runs one case), `cases_dir` (default `evals`), `tag` (the cases that belong to the suite; unset: every case), `no_case_paths` (changed paths that no case exercises) and `full_paths` (paths that force the full run, besides `agentic-backlog.yaml` and `.claude-plugin/plugin.json`).

         A case is a direct child folder of `cases_dir` that holds a `prompt.md` or a `case.yaml`; `{case}` is its folder name.

         Two settings always give the full run, without a selection. Write the line to the report under gate step 2:
         - `commands.test` is unset: `affected cases: full run - commands.test is unset`. An auto-detected command may also hold the build and the lint, which a subset would drop.
         - `commands.test_summary` is set: `affected cases: full run - commands.test_summary is set`. That runner's exit status does not show a failure, and one case's summary would hide another case that ran nothing.

      1. Otherwise run the selection right after the reuse check and before the pre-flight. A gate that reused the test run has already ended step 2 and runs no selection. From the repository root, with each value in single quotes, `--tag` only when `tag` is set, and one `--no-case-path` or `--full-path` per list entry (`command` is copied from the YAML value by hand, as the `commands.test_summary` pattern is at tick start):

         ```bash
         mkdir -p .agentic-backlog/gate
         timeout 120 python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_affected_cases.py" select \
             --base origin/<default> --cases-dir '<cases_dir>' --tag '<tag>' \
             --no-case-path '<entry>' --full-path '<entry>' \
             --script .agentic-backlog/gate/<item>-affected.sh <<'EOF'
         <command exactly as in agentic-backlog.yaml>
         EOF
         ```

      2. Copy its stdout verbatim to the report under gate step 2. With exit 0 it is either the one line `affected cases: full run - <reason>` or these three lines:

         ```text
         affected cases: <k> of <n> suite cases, <c> changed path(s) since <base, 12 characters>
         run: <names sorted, separated by ", ", or "none">
         skip: <names sorted, separated by ", ", or "none">
         ```

         The reasons are `full-run path changed: <path>`, `case left the suite: <name>`, `unsupported case layout: <path>`, `no suite case found` and `no case declares <path>`.
      3. A `full run` line: do the full run. A non-zero exit (3 prints `config: invalid commands.affected_cases (<reason>)`, 4 is a git or file error, 124 is the timeout) or any other output: write `affected cases: full run - helper failed (exit <n>)` to the report and do the full run. A helper failure is never `infra` and never passes a unit.
      4. `<k>` is 0: neither the pre-flight nor any test command runs. The "Nothing ran" check does not apply. The build and the lint decide step 2, which ends with `GATE_EXIT=0` when they passed.
      5. `<k>` is 1 or more: after the pre-flight, when one is configured, run `bash -o pipefail .agentic-backlog/gate/<item>-affected.sh` once in place of the test command: under the same locks, with the log name `test`, the same failure classes and fix-pass handoff. The "Nothing ran" check applies to each case on its own: to the part of the log after its `affected case: <name>` line, up to the next one. The script runs every selected case and exits with the status of the last one that failed.
      6. `suite_head` records full runs only: a passing subset, or a selection of 0 cases, leaves `suite_head` unchanged; a failing subset sets it to `null`; a full run writes it as in **Writing `suite_head`**.

      **Pre-flight (`commands.preflight` set).** When the project config sets `commands.preflight`, run that command once right before the test command, never in a gate that reused the test run: under the same locks as the test command, with the capture line of **Gate logs and summary** (`<name>` is `preflight`, so the log is `.agentic-backlog/gate/<item>-preflight.log`), then the same gate summary helper. It is one more command of step 2.4 for `heartbeat_at`, the logs and `GATE_EXIT`.

      1. Exit status 75 (the lock wait timed out) is `infra` as for every locked command. The pre-flight command did not run, so no `Pre-flight:` line is written.
      2. Otherwise copy this block to the Bash tool, replacing `<item>` and `<preflight exit status>` (the command's own exit status). It prints one line; copy it verbatim to the report under gate step 2. If it prints anything but exactly one line, go on to the test command.

         ```bash
         status=<preflight exit status>
         log=".agentic-backlog/gate/<item>-preflight.log"
         if [ "$status" -eq 0 ]; then
           echo "Pre-flight: exit 0"
         elif grep -q -F -e 'API Error:' -e 'ended on an API error' "$log"; then
           echo "Pre-flight: exit $status, infra (API error) - the test command did not run"
         else
           echo "Pre-flight: exit $status, not infra - the test command runs and decides"
         fi
         ```

      - `Pre-flight: exit 0` and `… not infra …`: the pre-flight never decides the gate. A failing case is part of what the full run decides: go on to the test command.
      - `… infra (API error) …`: the gate stops there with an `infra` failure ([Infra failures](../skills/agentic-backlog/SKILL.md#infra-failures)). The test command did not run, `GATE_EXIT` is the pre-flight's exit status, and the stage is retried or blocked like any `infra` failure.
      - An **API error** is a non-zero exit together with a log line that contains `API Error:` or `ended on an API error`: fixed strings, case-sensitive (the model client's error prefix and the eval runner's summary line). Any other non-zero exit is not an API error, even when the log mentions a rate limit in other words.
      - The lines are `Pre-flight: exit 0`; `Pre-flight: exit <n>, infra (API error) - the test command did not run`; `Pre-flight: exit <n>, not infra - the test command runs and decides`.

   Fail on any non-zero exit, except a pre-flight whose line says `not infra`: there the test command decides. First classify the failure ([Infra failures](../skills/agentic-backlog/SKILL.md#infra-failures)): an environment cause is `infra`, anything else is `code-test`.

   **Fix-pass handoff.** For a `code-test` failure of step 2, the fix agent gets, for each command whose log decided the failure (a non-zero exit, the `commands.test_summary` rule, the "Nothing ran" check), the gate summary lines recorded for it by the latest run of step 2, verbatim (**Gate logs and summary** item 2 in step 2.4), or the line `gate summary unavailable: <name>` in their place, followed by the fixed line `Full gate log: <path> (read it by line ranges)`. `<path>` is that command's log, `.agentic-backlog/gate/<item>-<name>.log`, as in the `log=` field of its `gate summary:` line. When the `commands.test_summary` rule failed the unit, the `check` line comes first; a runner that exited 0 has no `gate tail:` lines. The fix agent never gets the log body in its prompt: give it no other log line, and it reads the log file itself, by line ranges. A failure of a step 2.2 rule other than the "Nothing ran" check has no command log and is handed over with its gate report; the step 2.1 conflict fix pass keeps its own handoff (step 2.1).
3. **`quality-gate-agent`.** Launch it with:
   - the base ref `origin/<default>` (just fetched; never the local default branch, which may be behind and would show other people's merged changes as scope creep) and the head ref (unit branch);
   - the governing artifacts: for SDD the spec + plan folder, for ODD the map + the outcome card;
   - the defensive baseline path `${CLAUDE_PLUGIN_ROOT}/references/defensive-programming.md`;
   - the note that gate step 2 passed: the build and lint ran at this head, and the test run is this head's own or, when the report has a `Suite reused:` line, the run recorded at `suite_head`, reused because nothing outside `specs/` and `odd/` changed since (copy that line);
   - when `commands.affected_cases` is set and the test run was a subset, the note that it was a subset, with the helper's `affected cases:`, `run:` and `skip:` lines copied verbatim (with `run: none`, no case ran);
   - the **Verifier-integrity facts** from step 2.2, or "none".

   **Do not pass the delivery skill's Result block or its conclusions.** Parse `## Quality Gate Result`; fail when `Overall: FAIL`. Copy each entry of the `Artifact notes` item to the PR body under **Needs human attention**; artifact notes never fail the gate. On PASS, copy the notes of the latest step-3 run; a note never starts a fix pass. A Result block without an `Artifact notes` item, or with `none`, has no notes. This thread always launches `quality-gate-agent` itself, whatever the delivery's `Execution` value.
4. **PR CI.** After the PR is opened, CI is the final gate. Later ticks service it in Step 1; a red CI is a gate failure of that unit (see [CI failures](../skills/agentic-backlog/SKILL.md#ci-failures)).
