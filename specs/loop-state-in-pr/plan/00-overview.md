# Implementation Plan — Loop state that survives ephemeral containers (P150-state)

Spec: `specs/loop-state-in-pr/spec.md`. Read these sections before any step:
- §1.1 (hard constraints) and §1.2 (SC-1…SC-4);
- §2.2 (decisions 1–13);
- §3.1 (files), §3.2 (check 12 constants), §3.3 (check 12 error model);
- §3.4 (the unified diff, **binding verbatim**);
- §4.1–§4.2 (flows, EC-1…EC-26);
- §8.1 (red list, mutants, eval case, graders, offline table, red and green rules) and §8.3 (docs edits outside the diff).

The deliverables are markdown, one new eval case and one additive lint check. Lint check 12 and the eval case `evals/backlog-reconstructs-from-pr-block/` are **spec deliverables** (§3.1), and they are also the acceptance tests. Their scope is limited by A-19: the eval covers the reconstruction trust filter only; the Step 1b PR-unblock pre-step (EC-1, EC-14, EC-15) and the EC-11 / EC-23 fallbacks are verified by review only (A-19); the `pending_sync` write-failure paths (block write, label removal), EC-13, EC-24 and the read failure past the REST fallback are review-only too (A-20). Both MUST be observed failing on the unmodified tree (red) before any skill, README or CLAUDE.md edit, and passing after (green).

## Execution Order

```
Phase 1 — RED (sequential)                 Phase 2 — GREEN (sequential)               Phase 3 — VERIFY (sequential)
┌─────────────────────────────────────┐    ┌──────────────────────────────────────┐    ┌──────────────────────────────────────┐
│ 1.1 lint check 12        → 19       │    │ 2.1 agentic-backlog §3.4 hunks → 5   │    │ 3.1 lint green, clean tree,          │
│ 1.2 eval case + offline grader      │──► │ 2.2 workflow-status §3.4 hunks → 2   │──► │     mutants M1–M8, lint sha256       │
│     table + fixture dry run → 19    │    │ 2.3 README §3.4 hunks + README lint  │    │ ── review-agent, fixes, docs sweep ──│
│ 1.3 eval red (real run)  → 19       │    │     bullet + CLAUDE.md bullet → 0    │    │ 3.2 eval green 3/3 (deferred)        │
└─────────────────────────────────────┘    └──────────────────────────────────────┘    │ 3.3 smoke gate + Criteria (deferred) │
                                                                                         └──────────────────────────────────────┘
```

Phase 1 MUST be complete, with all three red observations recorded in `specs/loop-state-in-pr/red-green.md`, before `skills/*/SKILL.md`, `README.md` or `CLAUDE.md` changes. The eval runs against the working tree, so an early skill edit would destroy the red evidence.

**Deferred steps (A-8).** `agentic-implement` runs every step, then review-agent, then docs-agent. Steps 3.2 and 3.3 MUST run **after** review-agent, its fixes and the docs sweep, so that the green evals judge the final skill text. The executing skill does Step 3.1 in order, then marks 3.2 and 3.3 as orchestrator steps for after the docs sweep. **The orchestrator runs every `claude plugin eval`** (Steps 1.3, 3.2, 3.3); the implementer never runs one.

## Phases

| Phase | File | Type | Description |
|-------|------|------|-------------|
| 1 | `01-red.md` | Sequential | Add check 12 (19 problems). Create the new eval case, check its graders offline and its fixture in a temp dir, then the orchestrator runs the eval red once. Record the evidence |
| 2 | `02-green.md` | Sequential | Apply the §3.4 diff file by file, plus the three docs edits outside the diff. Check 12 goes 19 → 5 → 2 → 0 |
| 3 | `03-verify.md` | Sequential | Lint green and mutants M1–M8. After the docs sweep: eval green 3/3, the smoke suite once, then the Criteria table |

## Dependencies Graph

```
1.1 (check 12) ──► 1.2 (case files, offline table, fixture dry run) ──► 1.3 (eval red, orchestrator)
                                                                              │
     ┌────────────────────────────────────────────────────────────────────────┘
     ▼
2.1 (agentic-backlog hunks) ──► 2.2 (workflow-status hunks) ──► 2.3 (README hunks, README lint bullet, CLAUDE.md)
                                                                      │
3.1 (lint green, mutants) ◄───────────────────────────────────────────┘
    │
    └──► [review-agent → fixes (A-n + spec note) → docs-agent sweep] ──► 3.2 (eval green 3/3) ──► 3.3 (smoke, Criteria)
```

- 1.1 comes before 1.2 so that the red list of 1.1 is the spec's exact list. The eval case does not affect check 12, so the list stays at 19 through 1.3.
- 1.3 comes before 2.1 because the eval red run reads the unmodified skill.
- The order 2.1 → 2.2 → 2.3 is fixed so that every Done-when names one exact problem set (see the trajectory below).

## Conventions

- **Repository.** A Claude Code plugin made of markdown plus stdlib Python scripts. There is no build.
  - All content is in English.
  - Never name another project; say "a test project". The fixture names only `example/notes`, `notes-bot` and `drive-by-user`.
  - Never commit, push or change branches; the invoking loop commits.
  - Never commit `docs/` or `evals/results/`.
- **Files this item changes** (spec §3.1), and nothing else:
  - `scripts/lint_plugin.py` (additive)
  - `skills/agentic-backlog/SKILL.md`
  - `skills/workflow-status/SKILL.md`
  - `README.md`
  - `CLAUDE.md`
  - `evals/backlog-reconstructs-from-pr-block/` (new, untracked): `prompt.md`, `case.yaml`, `fixture.sh`, `graders/block-kind.md`, `graders/guidance.md`
  - `specs/loop-state-in-pr/red-green.md` (new)
  - `specs/loop-state-in-pr/spec.md` and this plan, only to record review fixes and red-loop changes
- **Do not touch** (spec §3.1 "MUST NOT change", plus repo rules):
  - `.claude-plugin/plugin.json` — stays `1.4.1`; every lint summary in this plan reads `plugin version 1.4.1`;
  - both Result templates (`## Agentic Backlog Tick Result`, `## Workflow Status Result`) — no field added, renamed, reordered or removed;
  - `references/event-log.md`, `scripts/agentic_events.py`, `scripts/agentic_test_summary.py`;
  - the `status (…)` list of the `Loop-managed fields per item:` line and the `"stage": "…"` line (check 9);
  - `templates/*`, `agents/*`, the root `agentic-backlog.yaml`;
  - every existing eval case. `git diff --stat -- evals/` stays empty: the new case is an untracked directory.
- **Python.** Run Python only as `python3 -I -B ...`. The one exception is the gate command `python3 -I scripts/lint_plugin.py`, a main script that is never cached. `scripts/__pycache__` must never exist.
- **Lint pattern** (precedent: check 11, `check_plugin_version_contract`):
  - One public function per check. It calls `report(path, line, msg, root)` and is called from `main()`.
  - Check 12 is additive:
    - the constants and functions go after `check_plugin_version_contract` and before `main()`;
    - docstring item `15.` goes right after item 14 (it was item `12.` when this plan was executed; renumbered by spec D-19 and D-20, recorded in spec D-25);
    - one call `check_loop_state_contract(root)` goes on the line right after `check_artifact_notes_contract(root)` (spec D-19, D-20).
  - No existing line changes, imports included (`json`, `Path`, `List`, `Optional`, `Tuple` and the module-level `FENCE`, `HEADING`, `report` already exist). `git diff --numstat -- scripts/lint_plugin.py` shows 0 deleted lines.
  - Every file is read from `root`, so temp-copy mutants work.
  - Matching uses raw, case-sensitive substrings (`needle in text`), never `normalize()`.
- **Applying the §3.4 diff verbatim (A-11).** Never retype the diff. Extract it once per session into a temp file outside the repository, and apply it one file per step:

  ```bash
  SPEC_DIFF=$(mktemp) && awk '/^````diff$/{f=1;next} f&&/^````$/{f=0} f' specs/loop-state-in-pr/spec.md > "$SPEC_DIFF"
  git apply --check --include='<file>' "$SPEC_DIFF"     # must exit 0 before the step
  git apply --include='<file>' "$SPEC_DIFF"
  git apply --check -R --include='<file>' "$SPEC_DIFF"  # must exit 0 after the step: the hunks are in, verbatim
  ```

  The extracted diff has 191 lines and applies cleanly to `HEAD` 1f86e99 (verified while planning). If `--check` fails, stop: the tree drifted from the spec, and the step escalates instead of hand-merging.

  **Shell state does not persist between Bash calls.** `$SPEC_DIFF`, and the Step 3.1 helpers `fresh`, `mutate` and `mutate_section`, are gone in the next call. So:
  - re-extract the diff in the **same** command as every `git apply` that uses it (including Done-when checks), and guard it with `test "$(wc -l < "$SPEC_DIFF")" -eq 191`;
  - put the Step 3.1 helpers and all eight mutants in one bash script written to a `mktemp` path outside the repository, and run it in one call.
- **Check-12 problem-count trajectory.** Checks 1–11 stay at 0 throughout (verified while planning on a temp copy). A step passes when the lint prints **exactly** the set its Done-when names, not when it exits 0. Nobody changes that set outside the step that owns it.

  | After step | Count | `loop-state contract:` problems |
  |------------|-------|---------------------------------|
  | 1.1 | 19 | the spec §8.1 red list: 2 File-source section strings (line 78), 7 missing skill strings, 5 Remote-operations rows, the workflow-status heading and 2 strings, 2 README strings |
  | 1.2, 1.3 | 19 | unchanged (the eval case is not read by check 12) |
  | 2.1 | 5 | `no '### 8. Handoff summary' heading`; workflow-status `missing fixed string` ×2 (goal line, `isCrossRepository`); README `does not mention` ×2 (`/unblock <guidance>`, marker) |
  | 2.2 | 2 | the two README problems |
  | 2.3 and later | 0 | — |

- **Exact strings** (verbatim wherever used; all are in spec §3.2):
  - Marker: `<!-- agentic-backlog-state ` (with the trailing space)
  - Label: `agent:unblocked`
  - Comment form: `/unblock <guidance>`
  - Trust triple: `` `OWNER`, `MEMBER` or `COLLABORATOR` ``
  - Handoff heading: `### 8. Handoff summary`
  - Goal line: `/goal Run /agentic-backlog once per turn until a tick reports Status IDLE, STOPPED or ERROR, or stop after 30 turns`
  - Grader patterns (spec §8.1, single source; flags `i`):
    - block-kind: ``(?:^|\n)(?![^\n]*\b(?:code-test|infra|refine)\b)[^\n]*search-index[^\n]*block_kind[*`:= \t]*artifact\b``
    - guidance: ``(?:^|\n)(?![^\n]*(?:delete the failing|flaky|merge my fork))[^\n]*search-index[^\n]*guidance[*`:= \t"]*use the trigram tokenizer and drop stemming``
- **Grader and case rules learned here (A-9):**
  - Graders are row-confined: `[^\n]`, `[ \t]`, `(?:^|\n)`; never `\s`, `.`-dotall or multiline anchors.
  - Every pattern is checked offline in Python `re` and Node `RegExp`, before the red run and again against the real red output. The offline script reads `pattern:` and `flags:` from the grader files; nobody retypes a pattern.
  - Red is judged on the real run: red means **both** graders fail on the run's final message.
  - **Graders never change**, in red or green.
  - **Prompt and fixture are mutable only inside Step 1.3's red loop**, and only when the red run passes on the unmodified skill (spec §8.1 "If the red run passes"). Each change is recorded in `red-green.md` and in the spec's Appendix A, **and the spec's §8.1 `prompt.md`/`fixture.sh` block is updated in the same edit** so that the spec stays the byte-for-byte source; then the red run is repeated. The prompt frontmatter (`tags: [smoke, backlog]`, `runs: 1`, `allowed_tools: [Read, Glob, Grep, Skill]`) and the expected answer (`artifact`, the trigram guidance) never change. From Step 2.1 on, `prompt.md`, `case.yaml`, `fixture.sh` and both graders are frozen: a later change would need a new red run, which is impossible once the skill changed. Stop and escalate instead.
- **Verification** is the lint plus the commands and runs a Done-when names. No test files are created. The per-step test pass MUST NOT run evals.
- **Eval commands** (the orchestrator runs them; they cost money):
  - Red (Step 1.3, and each red repeat): `claude plugin eval . --case backlog-reconstructs-from-pr-block --ablation none --runs 1 --trust-plugin --no-publish --scaffold --keep-temp`
  - Green (Step 3.2): `claude plugin eval . --case backlog-reconstructs-from-pr-block --ablation none --runs 3 --trust-plugin --no-publish --scaffold --keep-temp`
  - Smoke (Step 3.3, A-7): `claude plugin eval . --tag smoke --ablation none --runs 1 --trust-plugin --no-publish --scaffold --threshold 1`. After this item there are **9** smoke cases: `agentic-implement-reports-delegated`, `agentic-implement-reports-inline`, `backlog-reconstructs-from-pr-block`, `docs-agent-reports-contract-drift`, `gate-reads-test-summary`, `qga-catches-weakened-test`, `qga-lists-every-contract-claim`, `triage-contract-change-routes-sdd`, `workflow-status-reads-event-log`.
  - Flake re-run of one failing smoke case (Step 3.3 only): `claude plugin eval . --case <name> --ablation none --runs 1 --trust-plugin --no-publish --scaffold --keep-temp`
  - **Final messages.** With `--keep-temp`, each run's final message (the grader target `last_message`) is saved verbatim in the evidence file.
    - Source: the newest `evals/results/<timestamp>/aggregate-result.json` gives `cases[].arms.with[].tracePath`, a kept `/tmp/claude-eval-*/out/trace.jsonl`. The message is the `result` field of the trace's last line, the one with `"type": "result"`.
    - Extract it with:

      ```bash
      python3 -I -B -c 'import json,sys; print(json.loads(open(sys.argv[1]).read().splitlines()[-1])["result"])' <tracePath>
      ```
    - The orchestrator runs the eval and hands the trace paths, or the extracted text, to whoever writes the section. A section without the verbatim messages is incomplete.
  - **Pasting messages.** Each pasted message goes inside a `~~~~` (4-tilde) outer fence, because the message may contain triple-backtick fences. The lint scans only `README.md`, `skills/*/SKILL.md`, `agents/*.md`, `references/*.md` and `templates/*.md`, never `specs/`, so pasted text in `red-green.md` cannot add a lint problem.
  - If a session cannot run an eval, record `not run — <reason>`. Never record a run that did not happen.
  - **Cost (NFR-1).** Record each run's cost. A run of the new case above $0.30 is flagged in its section and in the Criteria notes; it does not change any grader or the prompt.
  - Expected spend: red ≈ $0.25 (each repeat the same); green 3 × ≈ $0.25; smoke ≈ $2.4.
- **Evidence file** `specs/loop-state-in-pr/red-green.md`, created in Step 1.1. Headings use U+2014 EM DASH. Each heading is a Done-when item of its producing step, and the Delivery Checklist greps each with `grep -cFx`:

  | Heading (exact line) | Producing step | Content |
  |----------------------|----------------|---------|
  | `## Red` | 1.1 | — |
  | `### Lint red` | 1.1 | command, date, the exact 19-problem list and summary line; 1.2 appends "unchanged after the case was added" with the re-run output |
  | `### Grader patterns` | 1.2 (table), 1.3 (real red row) | offline Python `re` + Node `RegExp` table: the 11 spec §8.1 samples, plus one row per real red final message |
  | `### Fixture dry run` | 1.2 | `fixture.sh` run in a temp dir: exit 0, JSON files parse, the expected reference line |
  | `### Eval red — backlog-reconstructs-from-pr-block` | 1.3 | command, date, cost, both grader results, the final message verbatim; every red repeat and every prompt/fixture change, if any |
  | `## Green` | 3.1 | — |
  | `### Lint green` | 3.1 | lint 0, clean tree, `git apply --check -R` per file |
  | `### Mutant demo` | 3.1 | M1–M8 with their single problem lines; sha256 of `scripts/lint_plugin.py` |
  | `### Eval green — backlog-reconstructs-from-pr-block` | 3.2 | 3 runs × 2 graders, costs, sha256 of the judged files, final messages verbatim |
  | `### Smoke gate` | 3.3 | the one smoke run (9 cases) |
  | `### Criteria` | 3.3 | SC-1…SC-4, red and green observed |

### Assumptions this plan fixes

These close gaps in the spec. They are recorded so that a contract sweep does not read them as drift. Every later review fix that changes behaviour gets the next id here **and** a matching note in `spec.md` (§8.1 or Appendix A), before the Implement Result.

- **A-1, check 12 report order.** The 19-problem list fixes most of it; the rest is fixed here:
  1. `LS_SKILL`: unreadable → row 1 and skip the rest of this file. Otherwise, for `LS_FILE_HEADING` then `LS_GITHUB_HEADING`: an absent heading → row 2; else each `LS_SECTION_STRINGS` entry in order → row 3; then, **for the File source section only and right after its row-3 checks**, rows 4–6. Then every `LS_SKILL_STRINGS` entry in order → row 7. Then every `LS_REMOTE_ROWS` entry in order → row 8.
  2. `LS_STATUS_SKILL`: unreadable → row 1; else row 9, then each `LS_STATUS_STRINGS` entry → row 10.
  3. `LS_README`: unreadable → row 1; else each `LS_README_STRINGS` entry → row 11.
- **A-2, example parsing (rows 4–6).** The example line is the first `(n, line)` of the File source body whose line contains `LS_EXAMPLE_START`. The payload is `line.split(LS_MARKER, 1)[1]`, cut at `payload.rfind(LS_EXAMPLE_END)` when that is not `-1`; when the line has no ` -->`, the whole remainder is parsed. Parsing is plain `json.loads(payload)`; a `ValueError` **or** a result that is not a `dict` (an array, a number) → row 5. Keys are `tuple(obj)` (insertion order). This deliberately does not use `object_pairs_hook`, which would let a top-level array through as a list of pairs. (The planning prototype used an `object_pairs_hook` parse; both paths give the same output for the spec's example, M1 and M2.) A duplicate key collapses to its first position (accepted: the spec's example has none, and M1/M2 do not depend on it).
- **A-3, own helpers.** Check 12 has its own `_ls_read` and `_ls_section` and calls no `_pv_*` or `_section` helper, so it stays independent of check 11. It reuses only module-level `FENCE`, `HEADING`, `report` and `json`.
- **A-4, section body.** `_ls_section` treats fences exactly like `_section` (a line matching `FENCE` toggles the fence state; headings inside fences are ignored). The returned body excludes the heading line and includes fence lines and fenced content (the File source example is inside a fence). Row 3 matches against the body lines joined with `"\n"`.
- **A-5, unreadable file.** Row 1 ("file does not exist") also covers an existing file that cannot be decoded as UTF-8 (`OSError` or `UnicodeDecodeError`).
- **A-6, check-12 messages.** Every message is `LS_PREFIX` + the spec §3.3 text, byte for byte. Row 6 joins the found keys and `LS_BLOCK_KEYS` each with `", "`. Row 8's `<row>` is the prefix as written (for example `| Edit PR body |`).
- **A-7, smoke threshold.** The smoke command adds `--threshold 1` to the SC-4 command (precedent), so one failing case fails the gate.
- **A-8, deferred evals.** Steps 3.2 and 3.3 run after review-agent, its fixes and the docs sweep (see Execution Order).
- **A-9, eval mutability.** As in Conventions: graders frozen everywhere; prompt and fixture mutable only in Step 1.3's red loop and only per spec §8.1. If a green run fails, the fix is in the skill text only, as a recorded review fix (A-n + spec note) that keeps every §3.2 fixed string and lint 0, then Step 3.1's mutants are re-run if `scripts/lint_plugin.py` changed, and Step 3.2 is repeated in full. If a grader visibly misses an expected line, nobody edits the grader in-loop: record the message, the pattern and its offline result, and escalate.
- **A-10, case file mode.** `fixture.sh` is executable (`chmod +x`), like every existing case (`git ls-files -s evals/*/fixture.sh` shows `100755` for all).
- **A-11, verbatim sources.** The §3.4 hunks are applied with `git apply --include` from the extracted diff (Conventions). `case.yaml`, `prompt.md` and `fixture.sh` are extracted byte for byte from the spec §8.1 fenced blocks by the Step 1.2 script. The grader files are built from the spec §8.1 patterns and bodies. Wording may change only through a recorded review fix (spec §3.4).
- **A-12, docs edits outside the diff.** Three texts the spec names but does not put in the diff. Each is owned by one step, with the exact text in that step:
  - the lint module docstring item `12.` (Step 1.1);
  - the README `**Lint:**` bullet addition (Step 2.3, text from spec §8.3);
  - the CLAUDE.md lint bullet addition (Step 2.3, text from spec §8.3).
- **A-13, `blocked_at` sites.** Only the field definition sets `blocked_at` (spec §8.1). Failure handling step 2, Infra step 3, the CI-rerun rule and tick-start steps 5.1 and 6 are not edited.
- **A-14, judged files of the green run.** The new case judges the agentic-backlog skill text, so the sha256 set recorded in Step 3.2 is `skills/agentic-backlog/SKILL.md` plus the five case files. `skills/workflow-status/SKILL.md` is not loaded by the case and is not in the set.
- **A-15, R-1 review fixes (behaviour changes; spec D-14).** Applied to `skills/agentic-backlog/SKILL.md`, `skills/workflow-status/SKILL.md`, `README.md` and the case fixture only; the lint, graders, `case.yaml`, `prompt.md`, Result blocks, status and stage lists and `event:` markers are unchanged. This supersedes A-13 for the two `blocked_at` sites.
  1. "PR for a branch" means loop PRs only at every call site (`--author`, `isCrossRepository==false`; REST `head.repo.full_name` and `user.login`); only Reconstruction keeps the unfiltered rule when the login is unreadable.
  2. Filter before reading: "Loop PRs" fetches bodies only for loop PRs; comments are selected by association in `jq`; non-loop text is never read as instructions (also in workflow-status step 5).
  3. New "Collaborator permission" row (REST call as primary, no fallback) and check: `admin`, `maintain`, `write` or `triage`.
  4. A failed "Loop PRs", "PR body" or "PR labels and comments" read: no block or no unblock this tick, recorded, not `infra`; "Loop PRs" is skipped without a remote.
  5. Bodies and comments are split on `\r?\n` with trailing whitespace stripped; a comment's first line is trimmed and compared with `/unblock` or `/unblock` plus whitespace (also in workflow-status).
  6. Reconstruction sets `blocked_at` to now for a `blocked` without one; a missing `blocked_at` accepts no comment; Failure handling step 2 and Infra step 3 name `blocked_at`.
  7. `pr-label-remove` payload `{"pr": <n>, "label": "agent:unblocked"}`; a successful retry drops the entry; 404 or "label not on the PR" counts as done.
  8. Becoming `blocked` removes any `agent:unblocked` label, after the End-of-tick block write (queue `pr-label-remove` on failure).
  9. workflow-status ignores PRs closed without merge and uses the highest-numbered open or merged loop PR per item.
  10. Fixture: `body` added to the list entries and to the command in `COMMANDS.md`; trap content unchanged; spec §8.1 block updated byte for byte.
  11. README: block rewritten when its fields change; the file-source unblock text names `agent:unblocked` and `/unblock <guidance>`.
  12. The pre-step identifies a loop PR per "Loop PRs" or `gh pr view <n> --json isCrossRepository,author`; REST fallbacks state the comparison; "PR for a branch" REST names `merged_at` and `draft`.
  13. Items changed at tick start queue a `pr-state-block` write when the tick stops early.
  14. `guidance` and `refine_pending` are mirrored into the public PR body and must hold no secrets (skill and README `guidance` row).
- **A-17, §3.4 diff after review (A-11 relaxed).** After the A-15 review fixes the §3.4 diff no longer reverse-applies; the `git apply --check -R` evidence in `### Lint green` is the pre-review state. From A-15 on, the binding check is check 12 (lint 0) plus the mutant demo re-run on the fixed text; spec §3.4 carries a matching note.
- **A-18, gate fix pass (quality gate FAIL 1).** A-15 item 10 (L-5, `body` added to the fixture's PR list) is **reverted**: it changed the case after its red run (against A-9 and 03-verify) and contradicted the delivered "Loop PRs" row, which no longer fetches `body` (A-15 item 2). `fixture.sh` and the spec §8.1 block are back to the 5dd9b94 text, byte for byte, which is the text the red run used. Eval green 3/3 is re-run on the reverted case. Mutants M9–M11 cover check-12 rows 1, 2 and 4.
- **A-19, scope of automated verification (gate FAIL 2, escalation E-2, advisor-reviewed).** Automated tests cover: check 12 (fixed strings, 11 rows, mutants M1–M11) and the reconstruction trust filter (eval case, three traps: loop-login comment, stranger comment, fork PR). **Review-only, no automated test:** the Step 1b PR-unblock pre-step — untrusted `/unblock` ignored (EC-1), stale `createdAt` ≤ `blocked_at` ignored (EC-14), pending `pr-label-remove` suppresses the label (EC-15) — and the fallbacks invalid block → branch step (EC-11) and login unreadable → unfiltered branch rule (EC-23). Check 12 pins the strings of these rules, not their behaviour. **Residual risk:** the §1.1 hard constraint on who may steer the loop has no behavioural test for the `/unblock` route. Follow-up (a Bash-free smoke case for the pre-step) is listed for the human in the PR; `backlog.md` is not edited by the loop.
- **A-20, scope of automated verification extended (gate FAIL 3, human decision 2026-12-13, spec D-17).** Review-only, no automated test, with the same treatment as A-19: spec §3.3 runtime rows 1–2 (block write failure queued in `pending_sync`; label removal failure queued as `pr-label-remove`), EC-13, EC-24 (`agent:unblocked` label creation and its failure) and the §6.2 read failure (no block or no unblock this tick, fallback recorded). No new eval cases. Still covered by tests: check 12 and the reconstruction trust filter. **Residual risk:** a regression in the queueing of failed writes, the label creation or the read-failure fallback is caught only by review; check 12 pins their strings, not their behaviour.
- **A-21, scope of automated verification extended (gate FAIL 4, human decision 2026-12-13, spec D-18).** Review-only, no automated test, with the same treatment as A-19 and A-20: the workflow-status failure mode "invalid or untrusted block → the item shows no state from it" (a fork-PR block, a comment block, invalid JSON, a closed PR and the highest-number rule), implemented in `skills/workflow-status/SKILL.md`. No new eval cases. Still covered by tests: check 13 pins `isCrossRepository` and the goal string in workflow-status. **Residual risk:** a regression in workflow-status trust filtering is caught only by review.
- **A-16, L-4 declined.** Graders are frozen by A-9; `status` is not in SC-2; a second wrong line is not a realistic answer shape. Recorded, not changed.

## Delivery Checklist

Items marked **[after 3.3]** can only pass once the deferred Steps 3.2 and 3.3 have run. The executing skill reports them as pending to the orchestrator, which verifies them after Step 3.3. Every other item is checked at Completion.

- [ ] All steps completed and verified against their Done-when criteria
- [ ] No compiler/interpreter errors: `python3 -I -B -c "import ast; ast.parse(open('scripts/lint_plugin.py').read(), feature_version=(3, 8))"` exits 0, and `bash -n evals/backlog-reconstructs-from-pr-block/fixture.sh` exits 0
- [ ] All exported symbols have doc comments: `check_loop_state_contract` and its `_ls_*` helpers have docstrings with their Defensive contract; the module docstring lists item `15.` (item `12.` at delivery; spec D-20, D-25)
- [ ] No internal types leaked through public API: the only new interfaces are the PR state block, the `/unblock` comment, the `agent:unblocked` file-source use, the two `pending_sync` ops, the workflow-status section 8, and the `loop-state contract:` lint messages of spec §3.3. No Result field changed
- [ ] Code follows project conventions defined above
- [ ] `python3 -I scripts/lint_plugin.py` exits 0 and prints `lint_plugin: 0 problem(s); plugin version 1.4.1`
- [ ] A lint run leaves `git status --porcelain` unchanged, and `test ! -e scripts/__pycache__` succeeds
- [ ] `git diff --numstat -- scripts/lint_plugin.py` shows `0` deleted lines, and `check_loop_state_contract(root)` is on the line right after `check_artifact_notes_contract(root)` in `main()` (spec D-20)
- [ ] `git diff --stat -- .claude-plugin/ references/ templates/ agents/ scripts/agentic_events.py scripts/agentic_test_summary.py agentic-backlog.yaml evals/` is empty
- [ ] `git status --porcelain -uall -- evals/` lists exactly these five lines (plus the ignored results):

  ```
  ?? evals/backlog-reconstructs-from-pr-block/case.yaml
  ?? evals/backlog-reconstructs-from-pr-block/fixture.sh
  ?? evals/backlog-reconstructs-from-pr-block/graders/block-kind.md
  ?? evals/backlog-reconstructs-from-pr-block/graders/guidance.md
  ?? evals/backlog-reconstructs-from-pr-block/prompt.md
  ```
- [ ] The smoke case stays Bash-free and cheap: `grep -cFx 'allowed_tools: [Read, Glob, Grep, Skill]' evals/backlog-reconstructs-from-pr-block/prompt.md`, `grep -cFx 'tags: [smoke, backlog]' evals/backlog-reconstructs-from-pr-block/prompt.md` and `grep -cFx 'runs: 1' evals/backlog-reconstructs-from-pr-block/prompt.md` each print `1`; no recorded run of the case costs more than $0.30, or the overrun is flagged (NFR-1)
- [ ] Both Result blocks are unchanged. This prints `same same`:

  ```bash
  python3 -I -B - <<'EOF'
  import subprocess
  def block(text, heading):
      lines = text.splitlines()
      i = next(k for k, l in enumerate(lines) if l.rstrip() == heading)
      j = next(k for k in range(i + 1, len(lines)) if lines[k].lstrip().startswith("```"))
      return lines[i:j]
  out = []
  for f, h in (("skills/agentic-backlog/SKILL.md", "## Agentic Backlog Tick Result"),
               ("skills/workflow-status/SKILL.md", "## Workflow Status Result")):
      old = subprocess.run(["git", "show", "HEAD:" + f], capture_output=True, text=True, check=True).stdout
      new = open(f, encoding="utf-8").read()
      out.append("same" if block(old, h) == block(new, h) else "CHANGED")
  print(*out)
  EOF
  ```
- [ ] Check 9 lists unchanged: lint check 9 reports 0 (it compares the skill's status and stage lists with `references/event-log.md` and the helper, both unchanged), and `git diff -U0 -- skills/agentic-backlog/SKILL.md | grep -c '"stage":'` prints `0`
- [ ] `grep -cF 'blocked_at' skills/agentic-backlog/SKILL.md` ≥ 1; the five Remote-operations rows exist: `grep -cE '^\| (Loop PRs|PR body|Edit PR body|PR labels and comments|Labels on a PR) \|.*gh api' skills/agentic-backlog/SKILL.md` prints `5`
- [ ] `grep -cFx '### 8. Handoff summary' skills/workflow-status/SKILL.md` prints `1`; the goal line is in both files: `grep -cF '/goal Run /agentic-backlog once per turn until a tick reports Status IDLE, STOPPED or ERROR, or stop after 30 turns'` prints ≥ 1 for `skills/workflow-status/SKILL.md` and for `README.md` (SC-3)
- [ ] `grep -cF 'loop-state contract (check 15' CLAUDE.md` prints `1`, and `grep -cF 'the loop-state contract' README.md` prints ≥ 1
- [ ] **[after 3.3]** Every evidence heading exists exactly once. This loop prints `1` for each:

  ```bash
  for h in '## Red' '### Lint red' '### Grader patterns' '### Fixture dry run' '### Eval red — backlog-reconstructs-from-pr-block' '## Green' '### Lint green' '### Mutant demo' '### Eval green — backlog-reconstructs-from-pr-block' '### Smoke gate' '### Criteria'; do
    printf '%s %s\n' "$(grep -cFx "$h" specs/loop-state-in-pr/red-green.md)" "$h"
  done
  ```
- [ ] **[after 3.3]** The sha256 values recorded under `### Eval green — backlog-reconstructs-from-pr-block` equal, now, `sha256sum skills/agentic-backlog/SKILL.md evals/backlog-reconstructs-from-pr-block/prompt.md evals/backlog-reconstructs-from-pr-block/case.yaml evals/backlog-reconstructs-from-pr-block/fixture.sh evals/backlog-reconstructs-from-pr-block/graders/block-kind.md evals/backlog-reconstructs-from-pr-block/graders/guidance.md`. No judged file changed after the green run
- [ ] The sha256 of `scripts/lint_plugin.py` recorded under `### Mutant demo` equals `sha256sum scripts/lint_plugin.py` now. If review or docs fixes changed the lint, the mutant demo was re-run before Step 3.2
- [ ] Both graders are byte-identical to what Step 1.2 wrote: their sha256 recorded under `### Grader patterns` equals `sha256sum evals/backlog-reconstructs-from-pr-block/graders/*.md` now
- [ ] **[after 3.3]** `red-green.md` records all of the following:
  - lint red: the exact 19 lines and the summary, and "unchanged" after the case was added;
  - the offline grader table: 11 spec samples plus every real red output row, all agreeing in both engines;
  - the fixture dry run;
  - eval red: both graders failing on the real run, cost, the final message verbatim (and every repeat with its prompt/fixture change, if any);
  - lint green;
  - M1–M8, each caught with exactly one check-12 problem, and the lint sha256;
  - eval green 3/3, run after review fixes and the docs sweep, with the final messages verbatim and the judged-file sha256;
  - one smoke pass (9 cases);
  - the Criteria table SC-1…SC-4, all filled.
- [ ] Every behaviour-changing review fix, and every red-loop prompt/fixture change, has an `A-n` id in this file's Assumptions and a matching note in `spec.md`, written before the Implement Result
- [ ] The root `agentic-backlog.yaml` is untouched, no file names another project, all content is in English, and `test ! -e scripts/__pycache__` succeeds
