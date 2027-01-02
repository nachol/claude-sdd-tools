# Quality gate

This file is part of the agentic-backlog skill (`skills/agentic-backlog/SKILL.md`) and holds the steps of its [Quality gate](../skills/agentic-backlog/SKILL.md#quality-gate) section. That section keeps the gate's opening paragraph (when the gate runs, stopping at the first failure, and the `inflight` stages `gate-build` and `gate-qga`). The loop reads this file when the trigger sentence of that section applies.

1. **Result block validation.** Parse the delivery Result block stored in the item's report: `## Agentic Implement Result` (SDD) or `## Agentic ODD Deliver Result` (ODD). Fail when any of these holds:
   - `Status` is `BLOCKED` or `PARTIAL`;
   - tests are not all passing. SDD: `Tests: … all passing: no`. ODD: `Tests: … <failed> failed` with failed > 0, `Acceptance green: no`, or `Red phase verified: no`. Both: the `lint:` segment of `Tests:` reports `exit <n>` with n ≠ 0 (a `Tests:` field without a `lint:` segment, as written by 1.4.x and earlier, does not fail on this);
   - open review findings > 0;
   - `Status` is `COMPLETE*` but evidence is missing: no test count, or no files changed.

   `COMPLETE_WITH_ASSUMPTIONS` and `COMPLETE_WITH_DEVIATIONS` pass. Their assumptions, deviations and self-decided escalations are copied to the PR body under **Needs human attention**. `Map refine recommended:` never fails the gate; it is stored in `refine_pending`.

   **`Execution` field** (`delegated | inline`): absent means `delegated` — Result blocks written by 1.4.0 and earlier have no such field. `inline` never fails step 1. When it is `inline`, add this line to the PR body under **Needs human attention**: "Delivered with inline roles (the delivery session could not launch agents); quality gate ran delegated." Any other value is treated as `inline` for this note.

   **After a fix pass**, the original Result's `Status` is no longer authoritative. Ignore it and re-derive step 1 from the fresh step 2 run plus the fix agents' reports. Fail only if a fix agent reports an unresolved blocker or open findings.
2. **Up-to-date, fresh build + lint + full test suite.** Do not trust the delivery skill's report. This is the unit's only full-suite run: the delivery skills run the lint plus the tests that are new or changed in the unit (`scoped command:` in `Tests:`).
   One script runs step 2: the loop calls it and acts on its verdict. Other files name its parts: **2.1** catch-up merge (`git fetch`, then a merge of `origin/<default>`, never a rebase, so the gate judges the code as it will land), **2.2** verifier integrity, **2.3** `pre_gate`, **2.4** build, lint and tests. It reads the gate config from `origin/<default>`, takes the locks, writes the logs and judges every command: the loop runs none of these itself, wraps the script in no lock and overrides none of its decisions.

   **The call.** From the repository root, each value quoted as one shell word:

   ```bash
   python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_gate.py" run \
       --default <default> --item <id> --report .agentic-backlog/reports/<id>.md \
       --out .agentic-backlog/gate/<item>-verdict.json \
       [--artifact <path>]... [--suite-head <sha>] [--declared-key <name>]... \
       [--command build|lint|test=<cmd>]...
   ```

   Run it with `run_in_background` and wait for its completion notification within the same tick, refreshing `heartbeat_at` while waiting. The exit status and the printed line are those of the background task's result. Under `/goal` or in a single tick, wait inside the turn: one Bash command (Bash tool timeout 600000 ms) polls every 30 seconds until the script's process has ended (the verdict file is no sign: not every exit writes it), for at most `ci.watch_timeout_s`; repeat it while the script still runs.

   - `--artifact`, once for each governing artifact that exists: SDD the spec and the plan folder, ODD the map and the outcome card.
   - `--suite-head`: the item's `suite_head`, when it is not `null`.
   - `--declared-key`, with `merge_queue` set: each conflict key that the item declares, read as [Keys a branch holds](backlog-merge-queue.md#keys-a-branch-holds) says. If they cannot be read, the stage fails as `infra` without a run.
   - `--command`: only for a command that the config leaves unset and that detection finds, as below.

   **Command detection.** When `commands.build`, `commands.lint` or `commands.test` is unset, detect it with the same rules as `implement-agent` step 4 (e.g., `go build ./... && go vet ./... && go test ./...`; `./gradlew build`; `npm run build && npm run lint && npm test`; `ruff check . && mypy . && pytest`), preferring commands the project defines (Makefile, package scripts, CI config). An auto-detected chain is not split: it runs as one command, as today, and is logged as `test`. When `commands.test_summary` is set, the chain is split: its test part is the test command, and the remaining non-test part stays one chain and is logged as `build`, except a detected lint, which goes as `lint=`. The chain is split the same way when `commands.test` is set. An unsplit chain goes whole as `--command test=<chain>`. Drop from a detected chain each part whose key the config sets, and pass a `--command` only for a key that is unset.

   **The result.** Act on a verdict only when the verdict file parses, its `head` equals `git rev-parse HEAD` and the exit status agrees with it: 0 with `pass`, 1 with any other verdict. Then first:

   - append every line of `report`, verbatim, to the item's report under gate step 2, and the `facts` too;
   - write the verdict's `suite_head` to the item, before step 3; `unchanged` writes nothing. A new unit starts with `suite_head: null`.

   | Result | Loop action |
   |--------|-------------|
   | exit 0, `pass` | run step 3 with `facts` |
   | exit 1, `code_failure` | a `code-test` failure: [Failure handling](../skills/agentic-backlog/SKILL.md#failure-handling), with the fix-pass handoff below |
   | exit 1, `merge_conflict` | conflict fix pass; apply `on_update` when it is listed; commit; run again |
   | exit 1, `on_update`, `on_update_kind: merge` | apply it; write the `on_update applied:` line; always commit the merge, also with no file changed; run again |
   | exit 1, `on_update`, `on_update_kind: merged_up` | apply it; commit only when files changed; then write the same line; run again |
   | exit 1, `infra` | [Infra failures](../skills/agentic-backlog/SKILL.md#infra-failures) |
   | exit 3 | end the tick `STOPPED` with the printed line as stop reason. Mid-unit, first keep the `inflight` entry at `gate-build` and check out the default branch: the next tick relaunches the stage |
   | any other: exit 2 or 4, a signal, a timeout, no `python3`, a missing or unparsable verdict file, a `head` mismatch, exit status and verdict that disagree | an `infra` failure of `gate-build`, its cause recorded; [salvage-and-restore](../skills/agentic-backlog/SKILL.md#salvage-and-restore) aborts a merge left in progress. Never a fix pass, never a push |

   "Run again" is the whole call, from the start.

   **`on_update`.** The texts are in the verdict's `on_update` list. Apply them as [Running `on_update`](backlog-merge-queue.md#running-on_update) says: its agent and instructions, its commit and its failure procedure. The script has already detected the keys and, for `merge`, started the merge: the loop does neither. The line is `on_update applied: <name>, … (<item id>) at <base>`, with the verdict's `base`, in the tick report and the item's report; in the item's report it starts at the first column and ends with the full sha.

   An `on_update` verdict is not a failure: no `gate-fail` event, no `classify`, no change of `attempts` or `infra_attempts`. But a second `on_update` verdict with the same `head`, `base` and keys is an `infra` failure of `gate-build`, its cause recorded.

   **Conflict fix pass** (2.1). The merge is left in progress and `conflicts` lists the paths. The pass stays inside stage `gate-build` in `inflight` and counts as a `code-test` failure ([Failure handling](../skills/agentic-backlog/SKILL.md#failure-handling) step 1). With `attempts` already 1 or more, it is the unit's second failure: launch no pass and do as item 3 below.

   1. Launch `implement-agent` with the conflicting paths, both sides' intent (the unit's governing artifacts, and the default-branch commits that touched those paths), and the instruction to resolve the conflict markers only, without other changes, and not to commit.
   2. When it returns, check that no conflict markers remain (`git diff --check`, and `grep -n '^<<<<<<<\|^>>>>>>>' <paths>`). Then the loop runs `git add <paths>` and `git commit --no-edit`, which creates the merge commit. With `on_update` listed, the commit waits for it.
   3. If markers remain, or the agent reports it cannot resolve them, run `git merge --abort` (with `on_update` listed, `git add -A` first) and treat it as the unit's second failure (blocked, `code-test`).

   If the session dies mid-merge, reconciliation's salvage-and-restore aborts it implicitly, because `reset --hard` clears the merge state. The relaunched `gate-build` runs the script again.

   Before every retry or relaunch of `gate-build`: when `MERGE_HEAD` exists or the tree is dirty outside `.agentic-backlog/`, run [salvage-and-restore](../skills/agentic-backlog/SKILL.md#salvage-and-restore); when clean, do not.

   **Gate cause reason** ([Failure handling](../skills/agentic-backlog/SKILL.md#failure-handling), Record the cause), for a failure that is not `infra`, first match: `conflict` for `merge_conflict`; `nothing-ran` when the verdict's `reason` starts with `nothing ran`; `verifier` when `decided_by` is empty; else its first name (`pre_gate-<i>` is `pre-gate`).

   **Fix-pass handoff.** For a `code_failure`, the fix agent gets, for each command whose log decided the failure (`decided_by`), the gate summary lines recorded for it by the latest run of step 2, verbatim, or the line `gate summary unavailable: <name>` in their place, followed by the fixed line `Full gate log: <path> (read it by line ranges)`. `<path>` is that command's log, `.agentic-backlog/gate/<item>-<name>.log`, as in `logs` and in the `log=` field of its `gate summary:` line. When `test` decided and there is a `test summary:` line, that line comes first; a runner that exited 0 has no `gate tail:` lines. The fix agent never gets the log body in its prompt: give it no other log line, and it reads the log file itself, by line ranges. With `decided_by` empty, hand over the verdict's `reason` and `report` lines. The conflict fix pass keeps its own handoff.
3. **`quality-gate-agent`.** Launch it with:
   - the base ref `origin/<default>` (just fetched; never the local default branch, which may be behind and would show other people's merged changes as scope creep) and the head ref (unit branch);
   - the governing artifacts: for SDD the spec + plan folder, for ODD the map + the outcome card;
   - the defensive baseline path `${CLAUDE_PLUGIN_ROOT}/references/defensive-programming.md`;
   - the note that gate step 2 passed: the build and lint ran at this head, and the test run is this head's own or, when the report has a `Suite reused:` line, the run recorded at `suite_head`, reused because nothing outside `specs/` and `odd/` changed since (copy that line). With `since_last_pass`, that recorded run may itself be a subset;
   - when `commands.affected_cases` is set and the test run was a subset, the note that it was a subset, with the helper's `affected cases:`, `run:` and `skip:` lines copied verbatim (with `run: none`, no case ran). An `affected cases:` line ending `(last passing run)` means the subset covers only the changes after that commit, where an earlier run passed;
   - the **Verifier-integrity facts** from step 2.2, or "none".

   **Do not pass the delivery skill's Result block or its conclusions.** Parse `## Quality Gate Result`; fail when `Overall: FAIL`. Copy each entry of the `Artifact notes` item to the PR body under **Needs human attention**; artifact notes never fail the gate. On PASS, copy the notes of the latest step-3 run; a note never starts a fix pass. A Result block without an `Artifact notes` item, or with `none`, has no notes. This thread always launches `quality-gate-agent` itself, whatever the delivery's `Execution` value.
4. **PR CI.** After the PR is opened, CI is the final gate. Later ticks service it in Step 1; a red CI is a gate failure of that unit (see [CI failures](../skills/agentic-backlog/SKILL.md#ci-failures)).
