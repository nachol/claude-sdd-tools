# Phase 2 — Green: skill, template, README and CLAUDE.md (Sequential)

This phase writes the cheap-gate contract. It starts only when Phase 1 is complete and both red observations are in `specs/cheap-regates/red-green.md` (`### Lint red`, `### Eval red — gate-cheaper-regates`). The check-13 problem count falls from 33 to 0 across Steps 2.1–2.3 (9 → 5 → 0). Until Step 2.2 the lint exits 1 **by design**, and each step passes when the lint prints exactly the problem set its Done-when names. No eval runs in this phase; Phase 3 runs them.

Edits to existing files are anchored on quoted text. Do not renumber existing numbered lists. Do not change any Result field, the "Loop-managed fields per item:" status list, the inflight `"stage":` line or any `event:` marker (check 9 reads them). Do not add an `inflight` stage. The texts below are inserted as given; the two bash blocks are the lint's `CG_REUSE_BLOCK` and `CG_PREFLIGHT_BLOCK`, line for line.

---

## Step 2.1 — The `agentic-backlog` skill: config rows, `suite_head`, the two check blocks, report lines, amended sentences

**Goal:** The skill documents the two keys, the state field and its resets, carries both check blocks and the seven report lines verbatim, and states the order and the fail-closed rules of gate step 2.4 (spec §3.4 E-1…E-15, §4.1; SC-1…SC-5).

**File(s):** `skills/agentic-backlog/SKILL.md` (modify)

**Types/Signatures:**

Fifteen edits. "Insert" text is given exactly as it must appear in the file, indentation included (A-5). Each `Replace` names text that occurs once.

**E-1 — Project config table.** Insert two rows directly after the row that starts with ``| `commands.test_summary` |`` (so they come before the `ci.watch_timeout_s` row, far from the `remote.mode` and `remote.mark_ready` rows, which stay adjacent):

```markdown
| `commands.preflight` | unset (no pre-flight) | Gate step 2.4: one cheap test case, run right before the test command. When it exits non-zero and its log has an API error, the gate fails `infra` there and the test command does not run. Checked for masks like every gate command, never for narrowing: it names one case by design |
| `commands.reuse_suite` | `false` | Gate step 2.4 ([Suite reuse](#quality-gate)). Only the literal `true` turns it on: when nothing outside `specs/` and `odd/` changed since the unit's last passing test run, the test command is not run again |
```

**E-2 — Locks.** In the paragraph that starts "**Locks.**", replace:

```text
(`pre_gate`, build, lint, test)
```
with:
```text
(`pre_gate`, build, lint, `preflight`, test)
```

**E-3 — Tick start.** In the sentence that starts "Then **check the gate commands**", replace "(or detection on the default branch) defines" with:

```text
(or detection on the default branch) defines (`commands.preflight` included, for masks only)
```

**E-4 — Step 2.2, narrowing.** Replace "Narrowing is allowed when `commands.allow_narrowing: true`." with:

```text
Narrowing is allowed when `commands.allow_narrowing: true`. The pre-flight command (`commands.preflight`) is checked for masks like any gate command and never for narrowing: it names one case by design.
```

**E-5 — Step 2.2, Nothing ran.** Replace "A summary such as `120 passed` never matches." with:

```text
A summary such as `120 passed` never matches. The check does not apply in a reused gate, which has no test run to read.
```

**E-6 — Order.** Insert one blank line and this paragraph between the paragraph that ends "refreshing `heartbeat_at` while waiting." and the paragraph that starts "**Gate logs and summary.**":

```markdown
      **Order of step 2.4.** Build, then lint, then the [suite reuse check](#quality-gate). When the check does not reuse the test run, or reuse is off, the [pre-flight](#quality-gate) runs when one is configured, and then the test command. A reused gate ends step 2 after the reuse check.
```

**E-7 — Log names.** In the paragraph that starts "**Gate logs and summary.**", replace:

```text
`build`, `lint` and `test`; each configured command
```
with:
```text
`build`, `lint`, `preflight` and `test`; each configured command
```

**E-8 — GATE_EXIT.** In the same paragraph, replace:

```text
(`pre_gate-<i>`, `build`, `lint`, `test`), in command order (`git`, `grep`, `mkdir`, `timeout` and both helpers never count)
```
with:
```text
(`pre_gate-<i>`, `build`, `lint`, `preflight`, `test`), in command order (`git`, `grep`, `mkdir`, `timeout`, both helpers and the check blocks never count)
```

**E-9 — The two rules.** Insert the text below between the paragraph that starts "**Format requirement.**" and the paragraph that starts "Fail on any non-zero exit": one blank line, the text, one blank line. The first line of the text follows the existing blank line after the **Format requirement** paragraph.

~~~~markdown
      **Suite reuse (`commands.reuse_suite: true`).** Reuse is off unless the project config sets `commands.reuse_suite` to exactly `true`: only the literal `true` turns it on. The item's state field `suite_head` is the full object id of the commit at which the unit's test command last passed in this gate ([State and sources](#state-and-sources)). When reuse is on, run the **reuse check** right after the build and lint commands passed (those the project has) and before anything of the test command runs: copy this block to the Bash tool from the repository root, replacing `<suite_head>` with the item's `suite_head`, and only with a value that is a full object id (40 lowercase hexadecimal characters, 64 in a SHA-256 repository); any other value is written as empty. The block prints one line; copy it verbatim to the report under gate step 2. If it prints anything but exactly one line, the test command runs.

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
      - `… infra (API error) …`: the gate stops there with an `infra` failure ([Infra failures](#infra-failures)). The test command did not run, `GATE_EXIT` is the pre-flight's exit status, and the stage is retried or blocked like any `infra` failure.
      - An **API error** is a non-zero exit together with a log line that contains `API Error:` or `ended on an API error`: fixed strings, case-sensitive (the model client's error prefix and the eval runner's summary line). Any other non-zero exit is not an API error, even when the log mentions a rate limit in other words.
      - The lines are `Pre-flight: exit 0`; `Pre-flight: exit <n>, infra (API error) - the test command did not run`; `Pre-flight: exit <n>, not infra - the test command runs and decides`.
~~~~

**E-10 — Fail on any non-zero exit.** Replace:

```text
Fail on any non-zero exit. First classify the failure
```
with:
```text
Fail on any non-zero exit, except a pre-flight whose line says `not infra`: there the test command decides. First classify the failure
```

**E-11 — Step 3 note.** Replace the bullet "- the note that gate step 2 already ran the build and the full suite and passed;" with:

```markdown
   - the note that gate step 2 passed: the build and lint ran at this head, and the test run is this head's own or, when the report has a `Suite reused:` line, the run recorded at `suite_head`, reused because nothing outside `specs/` and `odd/` changed since (copy that line);
```

**E-12 — Infra failures.** Insert directly after the bullet that starts "- a test-summary helper failure at":

```markdown
- a pre-flight run that ended on an API error ([Quality gate](#quality-gate) step 2.4);
```

**E-13 — Rules.** Replace the bullet that starts "- Never trust a delivery skill's self-assessment" with:

```markdown
- Never trust a delivery skill's self-assessment — the gate runs the build and lint itself and runs the test command, skipping it only when the [reuse check](#quality-gate) proves that nothing outside `specs/` and `odd/` changed since the unit's last passing run, and the quality-gate-agent never sees the delivery conclusions.
```

**E-14 — State and sources.**
1. Insert this paragraph, followed by one blank line, between the blank line that follows the "Loop-managed fields per item" paragraph and the line `### File source` (no indentation; the "Loop-managed fields per item" line itself is not touched):

   ```markdown
   One more loop-managed field per item is `suite_head`: the full object id of the commit at which the unit's test command last passed in [Quality gate](#quality-gate) step 2, or `null` when it never passed, failed since, or the unit is new. Only the gate writes it; a state file or state block without the field is read as `null`.
   ```
   The paragraph is written flush left (no leading spaces); it is shown indented here only because it sits inside this numbered item.
2. In the `state.json` example, replace `"failed_stage": null, "report":` with `"failed_stage": null, "suite_head": null, "report":`. The `"block_kind": null, …` line is not touched.

**E-15 — Unit starts.** Three replacements:

| Where | Replace | With |
|-------|---------|------|
| Step 2, item 1 | "Set state `in-progress`, `branch`." | "Set state `in-progress`, `branch`, `suite_head: null`." |
| Step 3, SDD, item 1 | "`status: in-progress`, `method: SDD`." | "`status: in-progress`, `method: SDD`, `suite_head: null`." |
| Step 3, ODD, item 1 | "`status: in-progress`, `method: ODD`." | "`status: in-progress`, `method: ODD`, `suite_head: null`." |

Defensive contract of the surface this step exposes (the two config keys, the state field and the two blocks):

```text
commands.reuse_suite
  Validates:  read from the config on origin/<default>; reuse is on only for the literal `true`
  Fails with: never: any other value (absent, false, text) leaves reuse off, with no warning
  Invariants: off unless exactly `true`; nothing outside specs/ and odd/ may change without a new test run
commands.preflight
  Validates:  masks at tick start (like every gate command); narrowing is never checked
  Fails with: a mask → tick STOPPED, "config: masked or narrowed gate command `<cmd>`"; a run with an
              API-error log line → gate step 2 fails `infra`, test command not run, GATE_EXIT=<exit>
  Invariants: exit 0 or any other non-zero exit never decides the gate (the test command does)
suite_head
  Validates:  written into the reuse block only as a full object id (40 lowercase hex, 64 in SHA-256);
              any other value, null included, is written as empty
  Fails with: never: an unusable value yields "Suite not reused: no passing test run is recorded"
  Invariants: changed only when the test command runs (pass → HEAD, fail → null); null at unit start
```

**Implementation Notes:**
- **Where the pinned strings land.**
  - The two config-row prefixes are in E-1. The seven `CG_LINES` templates are in the two "The lines are …" bullets of E-9. The eleven `CG_ANCHORS` anchors are in E-1 (the first), E-9 (the next nine) and E-12 (the last).
  - The blocks are in E-9, each line equal to the lint constant after `strip()` (check 13, T6). The reuse block sits at 6 spaces, the pre-flight block at 9.
  - **Keep the two copies equal.** The skill's block and the lint's `CG_REUSE_BLOCK` / `CG_PREFLIGHT_BLOCK` must stay identical; changing one without the other fails check 13.
- **Fail closed.** The skill text says it in three places the eval relies on: "only the literal `true` turns it on" (E-1, E-9), "any other value is written as empty" and "If it prints anything but exactly one line, the test command runs" (E-9), and "the pre-flight never decides the gate" (E-9). Keep these wordings.
- **Gate-output contract (`check_gate_output_contract`).** Its span runs from the "**Gate logs and summary.**" line to the "**Test summary (`commands.test_summary` set).**" line. E-6 sits before the span and E-9 after it, so neither moves a pinned sentence. E-7 and E-8 edit two sentences inside the span; none of the pinned `GO_SENTENCES` is among them. E-9's "**Gate logs and summary**" has no period inside the bold markers, so it is not a second span start.
- **Endpoint-keys contract.** The `remote.mode` row and the `remote.mark_ready` row stay adjacent; E-1 inserts next to `commands.test_summary` only.
- **Links.** `#quality-gate`, `#state-and-sources` and `#infra-failures` already resolve in this file (check 5).
- **Fences inside list items.** `FENCE` accepts indented fences, so `_section` and the heading scan stay correct. Keep each fence's indentation equal to its list item's text: 6 spaces for the reuse block, 9 for the pre-flight block.
- **Event log.** No event type is added and no `event:` marker changes: a pre-flight API error produces the `gate-fail` and `infra-retry` events of any `infra` failure of step 2 (spec §4.1 F).
- **Net size.** The fifteen edits add about 48 net lines. If the count of the Done-when is above 70, tighten prose in E-9 without dropping an anchor, a template or a block line.

**Done-when:**
- `python3 -I scripts/lint_plugin.py` exits 1 and prints exactly these 9 problems, in this order, and nothing else:
  ```
  templates/agentic-backlog.yaml:1: cheap-gate contract: no mention of 'commands.preflight'
  templates/agentic-backlog.yaml:1: cheap-gate contract: no mention of 'commands.reuse_suite'
  README.md:1: cheap-gate contract: no mention of 'commands.preflight'
  README.md:1: cheap-gate contract: no mention of 'commands.reuse_suite'
  templates/agentic-backlog.yaml:1: cheap-gate contract: template missing line '#     preflight: "pytest tests/smoke -q"'
  templates/agentic-backlog.yaml:1: cheap-gate contract: template missing line '#     reuse_suite: true'
  README.md:1: cheap-gate contract: missing config row '| `commands.preflight` |'
  README.md:1: cheap-gate contract: missing config row '| `commands.reuse_suite` |'
  README.md:1: cheap-gate contract: README missing line starting '| `suite_head` |'
  lint_plugin: 9 problem(s); plugin version 1.4.1
  ```
  No `missing block`, `block … differs`, `missing fixed string`, `missing anchor`, `config row out of place` or `self-test` line, and no problem from any other check.
- `git diff --numstat -- skills/agentic-backlog/SKILL.md | awk '{print $1-$2}'` prints a number ≤ 70.
- `grep -c 'suite_head: null' skills/agentic-backlog/SKILL.md` prints `4` (the three unit starts of E-15 and the last sentence of **Writing `suite_head`**), and `grep -c '"suite_head": null' skills/agentic-backlog/SKILL.md` prints `1` (E-14.2).
- `grep -cF '**Order of step 2.4.**' skills/agentic-backlog/SKILL.md` prints `1`, and this command prints `True` (E-6 precedes the gate-logs paragraph, E-9 follows the test-summary block):
  ~~~bash
  python3 -I -B -c "t=open('skills/agentic-backlog/SKILL.md').read(); print(t.index('**Order of step 2.4.**') < t.index('**Gate logs and summary.**') < t.index('**Format requirement.**') < t.index('**Suite reuse') < t.index('Fail on any non-zero exit, except a pre-flight'))"
  ~~~
- `git diff --stat -- agentic-backlog.yaml .claude-plugin/plugin.json` is empty.

---

## Step 2.2 — The config template

**Goal:** The template shows a commented example of the two keys (spec §8.1 "Template addition", §8.3).

**File(s):** `templates/agentic-backlog.yaml` (modify)

**Types/Signatures:**

Insert directly after the line `#     test_summary: 'test result: \w+\. (?P<passed>[0-9]+) passed; (?P<failed>[0-9]+) failed'`, with no blank line before it and keeping the blank line that follows:

```yaml
# Cheaper re-gates at gate step 2.4: commands.preflight and commands.reuse_suite.
# Both keys are optional and off when unset.
#   commands:
#     # One cheap test case, run right before the test command. A non-zero exit whose log has an
#     # API error is an infra failure: the test command does not run.
#     preflight: "pytest tests/smoke -q"
#     # Only the literal true turns it on. When nothing outside specs/ and odd/ changed since the
#     # unit's last passing test run, the test command is not run again (build and lint still run).
#     reuse_suite: true
```

The first sentence names the two keys (A-9 in `00-overview.md`; escalation E-3). As first planned, the block's first line read `# Cheaper re-gates at gate step 2.4. Both keys are optional and off when unset.`, and check 13 step 1 then reported `no mention of 'commands.preflight'` and `no mention of 'commands.reuse_suite'` for the template: 7 problems after this step instead of the 5 its Done-when names, and no way to reach 0.

Defensive contract: n/a — a commented configuration example. It documents the keys of spec §3.5–§3.6 and exposes no symbol.

**Implementation Notes:**
- The two `CG_TEMPLATE_LINES` are whole lines of this block; check 13 compares them after `rstrip()`.
- The example is commented out. The template's live `commands:` block stays unchanged, so copying the template never turns a rule on by accident.
- This file is the template, not the root gate config. The root `agentic-backlog.yaml` is not touched.

**Done-when:**
- `python3 -I scripts/lint_plugin.py` exits 1 and prints exactly these 5 problems, in this order, and nothing else:
  ```
  README.md:1: cheap-gate contract: no mention of 'commands.preflight'
  README.md:1: cheap-gate contract: no mention of 'commands.reuse_suite'
  README.md:1: cheap-gate contract: missing config row '| `commands.preflight` |'
  README.md:1: cheap-gate contract: missing config row '| `commands.reuse_suite` |'
  README.md:1: cheap-gate contract: README missing line starting '| `suite_head` |'
  lint_plugin: 5 problem(s); plugin version 1.4.1
  ```
- `grep -cE '^#     (preflight|reuse_suite): ' templates/agentic-backlog.yaml` prints `2`, and `grep -cE '^(  )?(preflight|reuse_suite):' templates/agentic-backlog.yaml` prints `0` (nothing live was added).
- `git diff --stat -- agentic-backlog.yaml` is empty.

---

## Step 2.3 — README and CLAUDE.md

**Goal:** The README explains both rules, documents the two keys and the state field, the infra class and the lint check; CLAUDE.md's lint bullet lists the cheap-gate contract (spec §8.3; this closes SC-7 and the docs side of SC-5).

**File(s):** `README.md` (modify), `CLAUDE.md` (modify)

**Types/Signatures:**

Edits, each anchored on quoted existing text (A-6 fixes the wording):

1. **README — Quality gate step 2.** Directly after the step 2 text (the paragraph of item 2 that ends "it reads the log file itself"), insert one blank line and this paragraph, indented by 3 spaces so it stays inside item 2:
   ```markdown
      **Cheaper re-gates (both optional; off unless the project config turns them on).** *Suite reuse:* reuse is off unless `commands.reuse_suite: true`. When nothing outside `specs/` and `odd/` changed since the unit's last passing test run, the test command is skipped; one `git diff --no-renames` decides and the gate report names the reused commit. Anything else, a file renamed into those folders included, runs the full suite; build and lint always run. *Pre-flight:* with `commands.preflight` set, one cheap test case runs right before the test command; a non-zero exit with an API error in its log fails the gate as `infra` before the suite is paid for, and any other pre-flight outcome leaves the decision to the test command.
   ```
2. **README — Project config table.** Directly after the row that starts with ``| `commands.test_summary` |``, insert:
   ```markdown
   | `commands.preflight` | unset | One cheap test case, run at gate step 2 right before the test command. A non-zero exit whose log has an API error fails the gate as `infra` and the test command does not run; any other outcome leaves the decision to the test command. Checked for masks like every gate command, never for narrowing |
   | `commands.reuse_suite` | `false` | Suite reuse at gate step 2. Only the literal `true` turns it on: when nothing outside `specs/` and `odd/` changed since the unit's last passing test run, the test command is not run again; build and lint still run |
   ```
3. **README — `state.json` fields table.** Directly after the row that starts with ``| `infra_attempts`, `failed_stage` |``, insert:
   ```markdown
   | `suite_head` | The full object id of the commit at which the unit's test command last passed in gate step 2, or `null`; used by suite reuse (`commands.reuse_suite`) |
   ```
4. **README — Infrastructure failures.** Replace "a stale git lock, a killed process, or a CI runner failure is not the deliverable's fault." with "a stale git lock, a killed process, a CI runner failure, or a pre-flight run that ends on an API error is not the deliverable's fault." (the list keeps its leading "A full disk, a network or GitHub outage,").
5. **README — quality-gate-agent.** Replace "because the gate already ran the full suite under lock before calling it." with:
   ```markdown
   because the gate already ran the full suite under lock before calling it, or reused the unit's last passing test run because nothing outside `specs/` and `odd/` had changed since (the gate report names that run).
   ```
6. **README — Verifier integrity list.** Directly after the bullet that starts "- with `commands.test_summary` set, a deterministic helper", insert:
   ```markdown
   - suite reuse is off unless a project turns it on (`commands.reuse_suite: true`); when the gate reuses a test run, one `git diff --no-renames` decides and the gate report names the reused commit, so a change anywhere else, a renamed file included, still runs the full suite;
   ```
7. **README — Testing the Plugin, Lint bullet.** The bullet's last sentence ends "file source only, and never infers done from PRs).". Replace that ending with:
   ```markdown
   file source only, and never infers done from PRs), and the cheap-gate contract (`commands.preflight` and `commands.reuse_suite` are documented in the agentic-backlog skill, the config template and this README; the skill carries the reuse and pre-flight blocks verbatim, the seven fixed report lines and the rule anchors; both blocks are executed in temporary directories, the reuse block on temporary git repositories including a file renamed into `specs/`).
   ```
8. **CLAUDE.md — lint bullet.** In the `- **Lint (deterministic, free):**` bullet, replace "file source only, and never infers done from PRs). Must exit 0." with:
   ```markdown
   file source only, and never infers done from PRs), and the cheap-gate contract (`commands.preflight` and `commands.reuse_suite` are documented in `skills/agentic-backlog/SKILL.md`, `templates/agentic-backlog.yaml` and `README.md`; the skill carries the reuse and pre-flight blocks verbatim, the seven fixed report lines and the rule anchors; both blocks are executed in temporary directories, the reuse block on temporary git repositories including a file renamed into `specs/`). Must exit 0.
   ```

Defensive contract: n/a — documentation; it exposes no symbol.

**Implementation Notes:**
- README edits 2 and 3 are the line prefixes check 13 requires; edits 1, 4, 5 and 6 carry the facts of spec §8.3; edit 7 is the Lint bullet. If a sentence is reworded, keep every fact of its row and the two row prefixes.
- Edit 4's sentence is the "infra mention" of SC-7; edit 1 names both folders.
- Add no markdown link. Backticks are enough: lint check 5 resolves links in README, and none is needed. No structure-tree entry changes (no new script).
- Do not edit the root `agentic-backlog.yaml`, even though this repository's gate could use both keys. For the PR body, under **Needs human attention**, note (a) that a human may add these two keys to this repository's `agentic-backlog.yaml` after the release (spec Q-1, Q-2):
  ```yaml
  commands:
    preflight: "claude plugin eval . --case backlog-archive-no-state --ablation none --runs 1 --trust-plugin --no-publish --scaffold --threshold 1"
    reuse_suite: true
  ```
  and (b) that backlog item P150-cheap-gate's third change (the delivery skills running fewer cases) is outside this unit: the spec covers the two gate rules only.
- If an anchor sentence was reworded since this plan was written, anchor on the equivalent text and keep the inserted text.

**Done-when:**
- `python3 -I scripts/lint_plugin.py` exits 0 and prints `lint_plugin: 0 problem(s); plugin version 1.4.1`.
- In README:
  - `grep -n "commands.preflight" README.md` matches the config table row, the step 2 paragraph and the Lint bullet;
  - `grep -n "commands.reuse_suite" README.md` matches the config table row, the step 2 paragraph, the Verifier-integrity bullet, the `state.json` row and the Lint bullet;
  - `grep -n '^| `suite_head` |' README.md` matches one line;
  - `grep -n "pre-flight run that ends on an API error" README.md` matches one line;
  - `grep -n "git diff --no-renames" README.md` matches the step 2 paragraph and the Verifier-integrity bullet.
- `grep -c "cheap-gate contract" README.md CLAUDE.md` prints `1` for each file, and `grep -c "check 13" CLAUDE.md` prints `0` (the new bullet text names the contract, not the number).
- `git diff --stat -- agentic-backlog.yaml .claude-plugin/plugin.json agents/ references/` is empty.
