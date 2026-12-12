# Implementation Plan — Report the running plugin version and release 1.4.1

Spec: `specs/plugin-version-report/spec.md`. Read these sections before any step:
- §1.2 (SC-1…SC-5);
- §2.2 (decisions 2–9);
- §3.2–§3.4 (constants, error model, primary API);
- §4.2 (edge cases);
- §8.1 (red list, mutants, grader pattern and offline table).

The deliverables are markdown plus one additive lint check. Lint check 11 and the grader file `evals/workflow-status-reads-event-log/graders/plugin-version.md` are **spec deliverables** (§3.1), and they are also the acceptance tests. Both MUST be observed failing on the unmodified tree (red) before any skill, README, CLAUDE.md or `plugin.json` edit, and passing after (green).

## Execution Order

```
Phase 1 — RED (sequential)              Phase 2 — GREEN (sequential)               Phase 3 — VERIFY (sequential)
┌──────────────────────────────────┐    ┌───────────────────────────────────┐    ┌──────────────────────────────────────┐
│ 1.1 lint check 11  → 6 problems  │    │ 2.1 version bump (plugin.json +    │    │ 3.1 lint green, clean tree, mutants  │
│ 1.2 grader + offline table +     │──► │     both Result literals + grader  │──► │     M1–M7                            │
│     eval red run → still 6       │    │     assert)            → 3         │    │ ── review-agent, docs sweep ──       │
│     (problem 3 changes text)     │    │ 2.2 workflow-status mismatch → 2   │    │ 3.2 eval green 3/3 (deferred)        │
└──────────────────────────────────┘    │ 2.3 README + CLAUDE.md       → 0   │    │ 3.3 smoke suite + Criteria (deferred)│
                                        └───────────────────────────────────┘    └──────────────────────────────────────┘
```

Phase 1 MUST be complete, with both red observations recorded in `specs/plugin-version-report/red-green.md`, before `.claude-plugin/plugin.json` or any `skills/*/SKILL.md` changes. The eval runs against the working tree, so an early skill edit would destroy the red evidence.

**Deferred steps (A-10).** `agentic-implement` runs every step, then review-agent, then docs-agent. Steps 3.2 and 3.3 MUST run **after** review-agent, its fixes and the docs sweep, so that the green evals judge the final skill text. The executing skill does Step 3.1 in order, then marks 3.2 and 3.3 as orchestrator steps for after the docs sweep. The orchestrator runs every `claude plugin eval`.

## Phases

| Phase | File | Type | Description |
|-------|------|------|-------------|
| 1 | `01-red.md` | Sequential | Add check 11 (6 problems). Add only the new grader file, check it offline, run the eval red once and record the evidence |
| 2 | `02-green.md` | Sequential | One version-bump step, the workflow-status mismatch rule, and the README and CLAUDE.md edits. Check 11 goes 6 → 3 → 2 → 0 |
| 3 | `03-verify.md` | Sequential | Lint green and mutants. After the docs sweep: eval green 3/3 and the smoke suite once, then the Criteria table |

## Dependencies Graph

```
1.1 (check 11) ──► 1.2 (grader, offline table, eval red) ──► 2.1 (bump) ──► 2.2 (mismatch rule) ──► 2.3 (README, CLAUDE.md)
                                                                                                        │
                    3.1 (lint green, mutants) ◄─────────────────────────────────────────────────────────┘
                        │
                        └──► [review-agent → fixes → docs-agent sweep] ──► 3.2 (eval green 3/3) ──► 3.3 (smoke, Criteria)
```

- 1.1 comes before 1.2 so that the red list of 1.1 is the spec's exact list, with no grader present.
- 1.2 comes before 2.1 because the eval red run reads the unmodified skill.
- The order 2.1 → 2.2 → 2.3 is fixed so that every Done-when names one exact problem set (see the trajectory below).

## Conventions

- **Repository.** A Claude Code plugin made of markdown plus stdlib Python scripts. There is no build.
  - All content is in English.
  - Never name another project; say "a test project".
  - Never commit, push or change branches; the invoking loop commits.
  - Never commit `docs/` or `evals/results/`.
- **Files this item changes** (spec §3.1), and nothing else:
  - `.claude-plugin/plugin.json`
  - `scripts/lint_plugin.py` (additive)
  - `skills/agentic-backlog/SKILL.md`
  - `skills/workflow-status/SKILL.md`
  - `README.md`
  - `CLAUDE.md`
  - `evals/workflow-status-reads-event-log/graders/plugin-version.md` (new, untracked)
  - `specs/plugin-version-report/red-green.md` (new)
  - `spec.md` and this plan, only to record review fixes
- **Do not touch:**
  - the root `agentic-backlog.yaml`;
  - `agents/`, `references/`, `templates/`;
  - the prompt, `case.yaml`, `fixture.sh` and existing graders of `evals/workflow-status-reads-event-log/`, and every other eval case;
  - the two historical `1.4.0` mentions (README "Result block validation" bullet, and agentic-backlog "Result blocks written by 1.4.0 and earlier").

  `git diff --stat -- evals/` stays empty: the grader is an untracked addition.
- **Python.** Run Python only as `python3 -I -B ...`. The one exception is the gate command `python3 -I scripts/lint_plugin.py`, a main script that is never cached. `scripts/__pycache__` must never exist.
- **Lint pattern** (precedent: check 10, `check_test_summary_contract`):
  - One function per check. It calls `report(path, line, msg, root)` and is called from `main()`.
  - Check 11 is additive:
    - constants and the function go after `check_test_summary_contract` and before `main()`;
    - docstring item `11.` goes right after item 10;
    - one call `check_plugin_version_contract(root)` goes on the line right after `check_test_summary_contract(root)`.
  - No existing line changes, imports included (`json`, `re`, `Path`, `List`, `Optional`, `Tuple`, `Dict` are already imported). `git diff --numstat -- scripts/lint_plugin.py` shows 0 deleted lines.
  - Every file is read from `root`, so temp-copy mutants work.
  - Matching uses raw, case-sensitive substrings (`needle in text`), never `normalize()`.
- **Result blocks.** The `- **Plugin version:** <v>` line is **appended as the last line** of each template, right before its closing fence. Never rename, reorder or remove a field, and never edit enum values. Do not touch:
  - the `Loop-managed fields per item:` status list;
  - the `"stage":` line;
  - any `event:` marker;
  - the `Status`, `Stop reason` or `Execution` lines that checks 7 and 9 read.

  Edits are anchored on quoted text, never on line numbers.
- **Check-11 problem-count trajectory.** All other checks stay at 0 throughout. A step passes when the lint prints **exactly** the set its Done-when names, not when it exits 0. Nobody changes that set outside the step that owns it. Line numbers of the skill headings are exact only in Phase 1; later sets are named by message.

  | After step | Count | `plugin-version contract:` problems | Summary version |
  |------------|-------|-------------------------------------|-----------------|
  | 1.1 | 6 | two `has no … line` (agentic-backlog, workflow-status); `no eval grader named plugin-version*.md`; `missing mismatch message …`; `README has no 'Cloud sessions' section`; `README tick Result field list does not name 'Plugin version'` | `1.4.0` |
  | 1.2 | 6 | the same, except that problem 3 becomes `grader does not encode plugin version '1.4.0'` at the grader path | `1.4.0` |
  | 2.1 | 3 | `missing mismatch message …`; the two README problems | `1.4.1` |
  | 2.2 | 2 | the two README problems | `1.4.1` |
  | 2.3 and later | 0 | — | `1.4.1` |

  From 2.1 on, the summary line reads `plugin version 1.4.1`. Later Done-whens never expect `1.4.0`.
- **Exact strings** (verbatim wherever used):
  - Field line: `- **Plugin version:** 1.4.1`
  - Mismatch line (fixed English): `plugin version mismatch: running <running>, project pins <ref>`
  - Grader pattern (spec §8.1, single source; flags `i`): ``(?:^|\n)[^\n]*Plugin version[:*` \t]*1\.4\.1(?![0-9]|\.[0-9])``
  - Cloud-sessions setup command: `claude plugin marketplace add "$PWD" && claude plugin install <plugin>@<marketplace>` (changed from `claude-sdd-tools@<marketplace>` by A-12)
- **Grader rules learned here:**
  - Graders are row-confined: `[^\n]`, `[ \t]`, `(?:^|\n)`; never `\s`, `.`-dotall or multiline anchors.
  - Red is judged on the real run. Every pattern is checked offline in Python `re` and Node `RegExp`, before the red run and again against the real red output.
  - A grader is never loosened to pass. The one exception: the final message visibly contains the expected row and the grader still fails. Then fix the pattern with equal strictness, re-run the offline table and record the old and new pattern.
  - Never change the prompt. A prompt change needs a new red run, which is impossible once the skill has changed: stop and escalate.
- **Verification** is the lint plus the commands and runs a Done-when names. No test files are created. The per-step test pass MUST NOT run evals.
- **Eval commands** (the orchestrator runs them; they cost money):
  - Case: `claude plugin eval . --case workflow-status-reads-event-log --ablation none --runs 1 --trust-plugin --no-publish --scaffold --keep-temp`. Use `--runs 3` for green.
  - Smoke: `claude plugin eval . --tag smoke --ablation none --runs 1 --trust-plugin --no-publish --scaffold --threshold 1`. There are 8 smoke cases: `agentic-implement-reports-delegated`, `agentic-implement-reports-inline`, `docs-agent-reports-contract-drift`, `gate-reads-test-summary`, `qga-catches-weakened-test`, `qga-lists-every-contract-claim`, `triage-contract-change-routes-sdd`, `workflow-status-reads-event-log`.
  - **Final messages.** With `--keep-temp`, each run's final message (the grader target `last_message`) is saved verbatim in the evidence file.
    - Source: the newest `evals/results/<timestamp>/aggregate-result.json` gives `cases[].arms.with[].tracePath`, a kept `/tmp/claude-eval-*/out/trace.jsonl`. The message is the `result` field of the trace's last line, the one with `"type": "result"`.
    - Extract it with:

      ```bash
      python3 -I -B -c 'import json,sys; print(json.loads(open(sys.argv[1]).read().splitlines()[-1])["result"])' <tracePath>
      ```
    - The orchestrator runs the eval and hands the trace paths, or the extracted text, to whoever writes the section. A section without the verbatim messages is incomplete.
  - **Pasting messages.** Each pasted message goes inside a `~~~~` (4-tilde) outer fence, because the message may contain triple-backtick fences. The lint scans only `README.md`, `skills/*/SKILL.md`, `agents/*.md`, `references/*.md` and `templates/*.md` (`markdown_files()`, check 6), never `specs/`. So a pasted `## Workflow Status Result` heading or fixture link in `red-green.md` cannot add a lint problem.
  - If a session cannot run an eval, record `not run — <reason>`. Never record a run that did not happen.
  - Expected spend: red ≈ $0.25; green 3 × ≈ $0.25; smoke ≈ $2.1.
- **Evidence file** `specs/plugin-version-report/red-green.md`, created in Step 1.1. Headings use U+2014 EM DASH. Each heading is a Done-when item of its producing step, and the Delivery Checklist greps each with `grep -cFx`:

  | Heading (exact line) | Producing step | Content |
  |----------------------|----------------|---------|
  | `## Red` | 1.1 | — |
  | `### Lint red` | 1.1 | the exact 6-problem list, then the 1.2 variant |
  | `### Grader patterns` | 1.2 | offline Python `re` + Node `RegExp` table: §8.1 samples, plus the real red output row |
  | `### Eval red — workflow-status-reads-event-log` | 1.2 | command, date, cost, result of every grader (2 existing + new), final message verbatim |
  | `## Green` | 3.1 | — |
  | `### Lint green` | 3.1 | lint 0, clean tree |
  | `### Mutant demo` | 3.1 | M1–M7 (M1 = semver, caught by check 1) |
  | `### Eval green — workflow-status-reads-event-log` | 3.2 | 3 runs × 3 graders, costs, sha256 of the judged files, final messages verbatim |
  | `### Smoke gate` | 3.3 | the one smoke run |
  | `### Criteria` | 3.3 | SC-1…SC-5, red and green observed |

### Assumptions this plan fixes

These close gaps in the spec. They are recorded so that a contract sweep does not read them as drift. Every later review fix that changes behaviour gets the next id here **and** a matching note in `spec.md` (§8.1 or Appendix A), before the Implement Result.

- **A-1, unknown version in a message.** In `has no '- **Plugin version:** <version>' line`, `<version>` is the `plugin.json` version when it is readable and non-empty. Otherwise it is the literal text `<version>`.
- **A-2, block and field parsing.**
  - The block starts at the first line whose `rstrip()` equals the heading. It ends at the next line whose `lstrip()` starts with ```` ``` ````, or at EOF.
  - A field line is a block line that starts with `- **`.
  - The `Plugin version` line is the first block line that starts with `PV_FIELD`. Its value is the rest of the line, `strip()`ped.
  - "Last field" means it is the last field line of the block.
  - A missing heading reports `has no … line` at line 1.
- **A-3, non-semver version.** Check 11 skips the equality and grader checks only when `plugin.json` is unreadable or its version is empty (spec §3.3). A non-empty non-semver value such as `1.4.x` is still compared, so mutant M1 prints the check-1 line plus three check-11 lines.
- **A-4, grader discovery.** `sorted(root.glob("evals/*/graders/plugin-version*.md"))`, excluding any path under `evals/results/`. An unreadable grader counts as "does not encode".
- **A-5, settings source.** `workflow-status` reads `.claude/settings.json` from the working tree at the repository root with the Read tool. It does not use `git show`, so the rule works without Bash. A failed Read or invalid JSON is silent (EC-4).
- **A-6, where the rule lives.**
  - The full rule is a sub-bullet `Plugin version pin` under "What you read" item 1, next to the project-config bullet.
  - Report §2 "Needs human attention" gets one bullet that points to it.
  - A fired line appears verbatim (fixed English) on the Result's `Needs human attention` line and counts in its `<n>`.
- **A-7, values in the mismatch line.** `<running>` is the literal of the skill's own `Plugin version` line. `<ref>` is printed as written, including any leading `v`. Every `enabledPlugins` key that starts with `claude-sdd-tools@` and is `true` is evaluated, and identical lines are printed once.
- **A-8, grader in the bump.** The grader is created with `1\.4\.1` in Step 1.2, as the test of the target version. Step 2.1 owns all three version sites, but it *asserts* the grader escape and never rewrites the file. Spec §4.1's "changes these three in one step" is read as "brings them into agreement in one step".
- **A-9, install-by-tag syntax.** README shows the tag pin in the settings form only: `extraKnownMarketplaces.<marketplace>.source = {"source": "github", "repo": "<owner>/claude-sdd-tools", "ref": "vX.Y.Z"}`. That is the only ref syntax the spec evidences (§2.3). No CLI `@ref` syntax is written.
- **A-12, README install and mismatch reach (review fixes 5-1/5-2, E-1).** The README shows the tag pin in the plugin entry of the listing marketplace's `marketplace.json`, not in `extraKnownMarketplaces` (this repository has no marketplace manifest), and documents the precondition and failure mode of `claude plugin marketplace add "$PWD"`. Adding `.claude-plugin/marketplace.json` here was rejected: `claude plugin validate` reserves the name `claude-sdd-tools`. Consequently the workflow-status mismatch rule (A-5, A-7) cannot fire for any current install; it stays as specified and silent. No check-11 change; the lint and its sha256 are unchanged.
- **A-13, Cloud sessions heading match (docs sweep).** Check 11 accepts any README line starting with `#` that contains `Cloud sessions`, slightly looser than spec §3.2 ("## or ###"). Accepted as is: the README has the `### Cloud sessions` heading, and tightening it would change the lint after its sha256 and mutants were recorded.
- **A-10, deferred evals.** Steps 3.2 and 3.3 run after review-agent and the docs sweep (see Execution Order).
- **A-11, verbatim-copy sentence.** Each skill gains one sentence right after the Result block's closing fence. It says the `Plugin version` value is copied verbatim from the template, is the version of the skill text that ran, and is never read from a file. This is outside the block, so no field changes.

## Delivery Checklist

Items marked **[after 3.3]** can only pass once the deferred Steps 3.2 and 3.3 have run. The executing skill reports them as pending to the orchestrator, which verifies them after Step 3.3. Every other item is checked at Completion.

- [ ] All steps completed and verified against their Done-when criteria
- [ ] No compiler/interpreter errors: `python3 -I -B -c "import ast; ast.parse(open('scripts/lint_plugin.py').read(), feature_version=(3, 8))"` exits 0
- [ ] All exported symbols have doc comments: `check_plugin_version_contract` and its helpers have docstrings with their Defensive contract; the module docstring lists item `11.`
- [ ] No internal types leaked through public API: the only new interfaces are the `Plugin version` Result line, the mismatch line and the `plugin-version contract:` lint messages of spec §3.3. No existing Result field changed name, order or values
- [ ] Code follows project conventions defined above
- [ ] `python3 -I scripts/lint_plugin.py` exits 0 and prints `lint_plugin: 0 problem(s); plugin version 1.4.1`
- [ ] `python3 -I -B -c "import json; assert json.load(open('.claude-plugin/plugin.json'))['version'] == '1.4.1'"` exits 0 (SC-4)
- [ ] A lint run leaves `git status --porcelain` unchanged, and `test ! -e scripts/__pycache__` succeeds
- [ ] `git diff --numstat -- scripts/lint_plugin.py` shows `0` deleted lines, and `check_plugin_version_contract(root)` is on the line right after `check_test_summary_contract(root)` in `main()`
- [ ] For each of the two skills, the line before the Result block's closing fence is `- **Plugin version:** 1.4.1`. `git diff -U0 -- skills/` shows no removed (`-`) line inside either Result block
- [ ] `grep -cF 'plugin version mismatch: running <running>, project pins <ref>' skills/workflow-status/SKILL.md` prints ≥ 1
- [ ] `git diff --stat -- evals/ agentic-backlog.yaml agents/ references/ templates/` is empty. `git status --porcelain -- evals/` lists only `?? evals/workflow-status-reads-event-log/graders/plugin-version.md` (plus the ignored results)
- [ ] `grep -rnF '1.4.0' . --exclude-dir=.git --exclude-dir=specs --exclude-dir=odd --exclude-dir=docs --exclude-dir=results --exclude-dir=.agentic-backlog` prints only the two historical lines (README "Result block validation", agentic-backlog "written by 1.4.0 and earlier")
- [ ] **[after 3.3]** Every evidence heading exists exactly once. This loop prints `1` for each:

  ```bash
  for h in '## Red' '### Lint red' '### Grader patterns' '### Eval red — workflow-status-reads-event-log' '## Green' '### Lint green' '### Mutant demo' '### Eval green — workflow-status-reads-event-log' '### Smoke gate' '### Criteria'; do
    printf '%s %s\n' "$(grep -cFx "$h" specs/plugin-version-report/red-green.md)" "$h"
  done
  ```
- [ ] **[after 3.3]** The sha256 values recorded under `### Eval green — workflow-status-reads-event-log` equal `sha256sum skills/agentic-backlog/SKILL.md skills/workflow-status/SKILL.md evals/workflow-status-reads-event-log/graders/plugin-version.md` now. No judged file changed after the green run
- [ ] The sha256 of `scripts/lint_plugin.py` recorded under `### Mutant demo` equals `sha256sum scripts/lint_plugin.py` now. If review or docs fixes changed the lint, the mutant demo was re-run before Step 3.2
- [ ] **[after 3.3]** `red-green.md` records all of the following:
  - lint red: the exact 6 lines, and the 1.2 variant;
  - the offline grader table, with the real red output row;
  - eval red: both existing graders' results recorded, the new grader failing, the final message verbatim;
  - lint green;
  - M1–M7, each caught, with M1 caught by check 1's semver line;
  - eval green 3/3, run after the docs sweep, with the final messages verbatim;
  - one smoke pass;
  - the Criteria table SC-1…SC-5, all filled.
- [ ] Every behaviour-changing review fix has an `A-n` id in this file's Assumptions and a matching note in `spec.md`, written before the Implement Result
- [ ] No file names another project, all content is in English, and `test ! -e scripts/__pycache__` succeeds
