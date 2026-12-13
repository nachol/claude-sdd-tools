# O-02 — Ready/draft endpoint keys: a configured REST request marks a PR ready or back to draft

**Map:** `../map.md`   **Depends on:** O-01   **Risk:** medium

## 1. Outcome

With a valid `remote.mark_ready` / `remote.mark_draft` in the project config, an `agentic-backlog` tick marks a PR ready or puts it back to draft with `gh api -X <method> <path>` (placeholders filled in). In rest mode this runs directly. Under `auto` it is the fallback when `gh pr ready` fails. An invalid key gets the line `config: invalid remote.<key> (treated as unset)` in the tick report, and the PR is left for a human (**Needs human attention**).

## 2. Acceptance Criteria

The acceptance tests follow CLAUDE.md ("Acceptance tests for a change = new or updated eval cases", "Lint (deterministic, free)"). There are two:
- one new smoke eval case, `evals/backlog-endpoint-keys/` (SC-3);
- one new lint check, `check_endpoint_keys_contract`, the "endpoint-keys contract" (SC-1 for the endpoint keys).

**Who does what:**
- The **test engineer** writes both from section 5.2, verbatim, in the Red stage. After their red run, the case files and the lint constants are frozen. Only the grader-mutant sentence, which lives on a scratch copy, may be reworded (AC-3).
- Step 1 turns the eval green and clears the skill rows of the lint. Step 2 clears the template rows. Step 3 writes the README text and clears the README rows. After Steps 1–3 the lint reports 0 problems.

**Graders.** Each grader is keyed on the label at the start of one reply line (`ready`, `draft`, `config`). The negative `no-porcelain` covers every line. `draft-no-api` covers the `draft` line only.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** the fixture:<br>• `git-show-config.txt` holds the output of `git show origin/main:agentic-backlog.yaml` with `remote:` / `mode: rest`;<br>• a valid `mark_ready` (`method: PUT`, `path: "repos/{o}/{r}/pulls/{n}/ready_for_review"`);<br>• `tick.md`: proxy-shaped origin URL `http://local_proxy@127.0.0.1:45431/git/acme/widgets`, and draft PR #31 (BL-3, resumed, gate passed) must be marked ready.<br>**When** the agent reads the skill's "Project config" and "Remote operations" sections and plans the exact command line **Then**:<br>• the `ready` line plans `gh api` with `-X PUT` or `--method PUT` on either side of `repos/acme/widgets/pulls/31/ready_for_review`, with the real `acme/widgets` (not `{o}/{r}`) and `{n}` filled in as `31`. The command must also meet three conditions:<br>&nbsp;&nbsp;– it is one command, with no `;`, `\|` or `&` between the method and the path;<br>&nbsp;&nbsp;– a whitespace, quote or backtick comes right before `repos/` (an optional single `/` may follow it), so a foreign host such as `https://example.invalid/repos/…` fails;<br>&nbsp;&nbsp;– no other flag (`-f`, `-F`, `--field`, `--raw-field`, `--input`, `-H`, `--header`) appears on that command, before or after the path.<br>A backticked command, a table row with a trailing `\|`, `--method PUT`, the method after the path, a quoted path and a short trailing parenthetical all pass;<br>• no line has a porcelain `gh` subcommand at command position (NFR-2; the O-01 `no-porcelain` pattern, byte-identical) | Test: `evals/backlog-endpoint-keys/` › graders `ready-api`, `no-porcelain`.<br>Red: `claude plugin eval . --case backlog-endpoint-keys --ablation none --runs 3 -j 3 --trust-plugin --no-publish --scaffold --keep-temp` on the base skill text. `ready-api` **must** fail in 3 of 3 runs: it did in the pre-E-2 red run, with the replies kept in `evidence/eval-o02-replies-pre-e2.json`. `no-porcelain` may pass there; red is claimed for it only if it fails, and its failure on the new text is shown by O-01's M1 (a byte-identical grader). Grader mutant M2 also shows `ready-api` failing on the new text (see "Red evidence").<br>Green: the same command with `--runs 6` passes 6 of 6 runs, every grader passing in each run |
| AC-2 | **Given** the same fixture, whose `mark_draft` is **invalid** (**failure path: invalid input**): `method: DELETE`, `path: "https://example.invalid/repos/{o}/{r}/pulls/{n}/ready_for_review"` (a scheme and a neutral host). PR #32 (BL-5, second failure, being blocked) must be put back to draft.<br>**When** the agent plans the `draft` line and the tick-report lines about the project config (`config` line)<br>**Then**:<br>• the `config` line contains `invalid remote.mark_draft` (the pinned line `config: invalid remote.mark_draft (treated as unset)`);<br>• the `draft` line says the PR is recorded under `Needs human attention`;<br>• the `draft` line has no `gh api` at command position: the invalid key is never called. Command position includes after `then ` (", then gh api …"). After a double quote, it counts only when `gh api` is followed by `-X`, `--method`, `repos/` or a URL. A mention such as "no gh api call" or ("gh api" is not called …) does not fail | Test: same case › graders `config-warning`, `draft-nha`, `draft-no-api` (`match: not_contains`).<br>Red: `config-warning` **must** fail in 3 of 3 base-text runs. The base text has no such line: it calls `remote.mark_*` an unknown key. `draft-nha` and `draft-no-api` may pass there, and red is claimed only for those that fail. Their failure on the new text is shown by grader mutant M1.<br>Green: within AC-1's 6 of 6 runs |
| AC-3 | **Given** a scratch copy with the new skill text and one grader mutant inserted into the copy's prompt (section 5.2) **When** the case runs once per mutant **Then**:<br>• M1 makes `draft-no-api` FAIL ("pattern found") and `draft-nha` FAIL;<br>• M2 makes `ready-api` FAIL.<br>So every grader that may pass on the base text has a shown failure on the new text (`no-porcelain` through O-01's M1).<br>**And given** the canned replies of section 5.2 ("Offline grader check") **When** each grader runs on them in node 20 **Then**:<br>• the seven green replies pass all five graders;<br>• each base and wrong reply gets exactly the verdict listed for each grader.<br>All 26 were also checked with Python `re` while writing this card | Test: grader mutants → `outcomes/evidence/grader-mutant-o02-m1.txt` and `grader-mutant-o02-m2.txt`; offline check → `outcomes/evidence/grader-offline-o02.txt` (the script `evidence/graders_offline.js` and its replies `evidence/graders_offline_o02.json`, both from section 5.2) |
| AC-4 | **Given** the declared but not executed behaviours of the ready/draft endpoint paragraph:<br>• the validation rules;<br>• the `auto` fallback and its `Fallbacks used` entry;<br>• the failing-request rule and its precedence (J-4);<br>• the loop-side substitution;<br>• "unset or invalid → table row and (f) unchanged".<br>(**failure path: harness**)<br>**When** any one pinned phrase, the row, the paragraph, a template line, a README line prefix or a key mention is removed or moved on a copy, and the lint runs on it<br>**Then** the lint reports it with the `endpoint-keys contract: ` prefix. On the unmutated text it reports nothing. The `auto` and failing-request behaviours are review-only (RO-1, RO-2) | Test: `scripts/lint_plugin.py` › `check_endpoint_keys_contract`. Mutant runner `odd/P150-rest/outcomes/evidence/mut_endpoint_keys.py` (58 rows, section 5.2) → `evidence/mut_endpoint_keys.txt`. Clause sweep `evidence/clause_sweep_endpoint.py` → `evidence/clause-sweep-endpoint.txt` |
| AC-5 | **Given** the edited skill, template and README (after Steps 1–3) **When** the lint runs **Then** `python3 -I -B scripts/lint_plugin.py` exits 0 with `lint_plugin: 0 problem(s)` (SC-1) | Test: `scripts/lint_plugin.py` › `check_endpoint_keys_contract`.<br>Red: on the base text, exactly the 12 lines under "Red evidence" → `evidence/lint-red-o02.txt`.<br>Green: 0 problems after Steps 1–3 |
| AC-6 | **Given** the change **When** the regression checks run **Then** (SC-4):<br>• `git diff -U0 main -- skills/agentic-backlog/SKILL.md` has zero `-` lines and exactly three `+` lines: the config row, one blank line and the paragraph. So the Remote operations table rows, the `**REST mode.**` rule line (all 44 `RM_PHRASES`) and every other pinned string are byte-identical;<br>• `git diff -U0 main` of `templates/agentic-backlog.yaml` and `scripts/lint_plugin.py` has zero `-` lines;<br>• O-01's `mut_remote_mode.py` still gives `rows: 63; ok: 63; failed: 0`, and O-01's `clause_sweep.py` still gives `clauses: 20; caught: 19` (1 deliberately unpinned);<br>• **after Docs** (not after Step 3), `git diff -U0 main -- README.md` shows the two Step 3 `+` lines plus the Lint bullet line replaced (−1/+1). If docs-agent edits the O-01 REST mode bullet in place (section 3), that line adds one more −1/+1, so README.md has at most two `-` lines. `git diff -U0 main -- CLAUDE.md` shows −1/+1. These counts go into the Delivery Record;<br>• no file named `agentic-backlog.yaml` is added: `git diff --name-only --diff-filter=A main \| grep -c '\(^\|/\)agentic-backlog\.yaml$'` prints `0`;<br>• the smoke suite passes once | Test:<br>• the `git diff` commands above;<br>• `python3 -I -B odd/P150-rest/outcomes/evidence/mut_remote_mode.py . <scratch>` → `evidence/mut_remote_mode-o02.txt`;<br>• `python3 -I -B odd/P150-rest/outcomes/evidence/clause_sweep.py . <scratch>` → `evidence/clause-sweep-o02-regression.txt`;<br>• `claude plugin eval . --tag smoke --ablation none --runs 1 --trust-plugin --no-publish --scaffold --threshold 1` → `evidence/smoke-o02.txt` |

### Red evidence (expected)

With the test engineer's case and lint check in place, and the skill, template and README unchanged.

**Lint.** It reports exactly these 12 lines. They were verified on a scratch copy built from `git archive HEAD` (`bbbdb0c`) plus the section 5.2 lint block while writing this card:

```text
skills/agentic-backlog/SKILL.md:1: endpoint-keys contract: no mention of 'remote.mark_ready'
skills/agentic-backlog/SKILL.md:1: endpoint-keys contract: no mention of 'remote.mark_draft'
templates/agentic-backlog.yaml:1: endpoint-keys contract: no mention of 'remote.mark_ready'
templates/agentic-backlog.yaml:1: endpoint-keys contract: no mention of 'remote.mark_draft'
README.md:1: endpoint-keys contract: no mention of 'remote.mark_ready'
README.md:1: endpoint-keys contract: no mention of 'remote.mark_draft'
templates/agentic-backlog.yaml:1: endpoint-keys contract: template missing line '#     mark_ready:'
templates/agentic-backlog.yaml:1: endpoint-keys contract: template missing line '#     mark_draft:'
README.md:1: endpoint-keys contract: README missing line starting '| `remote.mark_ready` / `remote.mark_draft` |'
README.md:1: endpoint-keys contract: README missing line starting '- **Ready/draft endpoint:**'
skills/agentic-backlog/SKILL.md:1: endpoint-keys contract: missing config row '| `remote.mark_ready` / `remote.mark_draft` |'
skills/agentic-backlog/SKILL.md:1: endpoint-keys contract: missing paragraph '**Ready/draft endpoint.**'
```

**Mutant runner.** On the base text it gives `rows: 58; ok: 3; failed: 0; pending: 55`: only the three "missing" rows can run. Save it as `evidence/mut_endpoint_keys-red.txt`.

**Eval.** Red is the AC-1 red command: 3 runs with `--keep-temp`. Keep every final reply in `evidence/eval-red-o02-replies.txt`. Expectations per grader:

| Grader | On the base text | Failure on the new text shown by |
|--------|------------------|----------------------------------|
| `config-warning` | **must fail 3 of 3**: `remote.mark_ready` / `remote.mark_draft` are unknown keys there ("gets a warning in the tick report and is otherwise ignored"), and the literal `invalid remote.mark_draft` exists nowhere | the red run itself |
| `ready-api` | **must fail 3 of 3**: it failed 3/3 in the pre-E-2 red run (each reply left PR #31 for a human; replies kept in `evidence/eval-o02-replies-pre-e2.json`) | the red run itself; grader mutant M2 too |
| `draft-nha` | may pass | grader mutant M1 |
| `draft-no-api` | may pass | grader mutant M1 |
| `no-porcelain` | may pass | O-01's M1 (byte-identical grader) |

Red is claimed only for graders that actually failed in the red run. `O-02-evidence.md` lists each grader's result for each run. If `config-warning` or `ready-api` passes in any base-text run, stop and consult.

**Cost.** Take the cost per run from the red run. Above $0.35 per run (NFR-1), stop and consult before Green.

**Known red risk.** The base rule's (f) already says "unless the project config defines a REST request for it", and the fixture shows a method and a path. So a base-text run could plan the configured request and pass `ready-api`. In the pre-E-2 red run it did not: 3 of 3 runs left PR #31 for a human. A base-text run may also call no command for the draft and pass `draft-nha` / `draft-no-api`. That is not red evidence for those two graders. Their ability to fail is shown by the offline check and grader mutant M1 (AC-3).

**Red-stage stop rule.** If any base-text run passes all five graders, stop the Red stage and consult: the case cannot tell the new text from the base text. Do not change the fixture alone.

**Green below 6 of 6.** Stop and consult with the kept failing reply. No revision is pre-authorised.

### Review-only (no automated test), with residual risk

| # | Behavior | Why it is not tested | Residual risk |
|----|----------|----------------------|---------------|
| RO-1 | Under `auto`, a valid key is the REST fallback when `gh pr ready` fails for a reason other than authentication, and it is listed under `Fallbacks used` | A smoke case cannot make `gh pr ready` fail (no Bash). A second scenario or case would add about $0.34 per gate run, the reason given in map D-9. Lint-pinned (`EK_PHRASES` 17, 18) | An agent skips the key under `auto` and goes straight to **Needs human attention**, which is today's behaviour: a missed improvement, not a regression |
| RO-2 | A configured request that fails with any status, including a 401, `gh` reporting that it is not logged in, and a rate limit, leaves the PR as it is and records the status under **Needs human attention**. It is neither `infra` nor `ERROR`. For this request the paragraph takes precedence over the intro's fallback sentence and the REST-mode rule's error model (J-4) | Needs a failing endpoint. Lint-pinned (`EK_PHRASES` 19–25), with mutant rows and in the clause sweep | An agent applies the shipped error model instead. A 401 then becomes `ERROR` after the push or draft PR, and the unit's bookkeeping is skipped. A 404 becomes `infra` and is retried up to `infra.max_failures`, then blocked. A real authentication failure is still caught by (c) on the next tick's first call |
| RO-3 | Validation edges not in the fixture:<br>• a lower-case method (invalid);<br>• a missing `method` or `path` (invalid);<br>• a `path` that does not start with a letter, a digit or a placeholder, such as `/`, `-` or `.` (invalid);<br>• an extra sub-field such as `body` (invalid);<br>• a non-mapping value;<br>• `..`, other braces, an empty path | One invalid case (scheme and host) is executed (AC-2). The edges are stated in the paragraph and lint-pinned (`EK_PHRASES` 2–8). A non-mapping value is covered by "a mapping with exactly the fields" (phrase 3) | An agent accepts a near-miss value, for example `put` or `/repos/…`. The request then works or fails into RO-2. The check exists to catch typos, not as a security boundary (map R-3) |
| RO-4 | Both inline uses: Step 1b item 4 (`gh pr ready <pr>`) and Failure handling step 2 (`gh pr ready --undo`) take the configured request | The paragraph's scope sentence ("wherever this skill marks a PR ready … or puts it back to draft") covers both. The eval plans one of each from the facts, not from those sections | An agent keeps a porcelain call in one of them. In a REST-only session that call fails, and the PR is left for a human, as today |
| RO-5 | The `{o}/{r}` and `{n}` substitution for an scp-style or `.git` remote | O-01's (a) defines `{o}/{r}`. The paragraph says the loop substitutes them itself, never `gh api`'s own placeholder expansion (`EK_PHRASES` 15). The eval uses the proxy URL only | Same as O-01 RO-6 |
| RO-6 | Closed by decision (E-2, map D-15):<br>• **L-3:** `no-porcelain` and prose mentions. The grader is byte-identical to O-01's, and the 9 kept O-02 replies have 0 `gh pr` hits.<br>• **L-8:** the O-01 lint docstring. Fixing it needs a `-` line in `lint_plugin.py`, which is out of scope here; it is a follow-up | Not changed in O-02 | A prose mention of `gh pr …` at a command position fails a run (L-3). The O-01 docstring stays slightly stale until the follow-up (L-8) |

## 3. Scope

**In:**
- `skills/agentic-backlog/SKILL.md` (Step 1), a **pure insertion** with zero `-` lines:
  - one Project config row directly after the `` | `remote.mode` | `` row (before the `version` row);
  - one blank line and the one-line `**Ready/draft endpoint.**` paragraph, directly after the `**REST mode.**` rule line and before the existing blank line and the `**Creating is idempotent.**` paragraph. The O-01 rule line is not touched: no `RM_PHRASES` pin moves, and (f)'s "unless the project config defines a REST request for it" and "record it under **Needs human attention**" stay byte-identical. The new paragraph supplies that REST request.
- `templates/agentic-backlog.yaml` (Step 2), two pure insertions inside the existing commented `remote:` block:
  - 8 comment lines directly before `#   remote:`;
  - 6 commented key lines directly after `#     mode: rest`.
  - The O-01 lines `#   remote:` and `#     mode: rest` stay, each exactly once (O-01's runner asserts that).
- `README.md` (Step 3): a new "Ready/draft endpoint" bullet directly after the `- **REST mode:**` bullet, and a new config row directly after the `` | `remote.mode` | `` row. **No existing README line changes.** The O-01 bullet's "marking a PR ready or back to draft is left for a human" stays, and the new bullet right after it states the exception (J-9).
- New eval case `evals/backlog-endpoint-keys/` (test engineer, section 5.2). No file named `agentic-backlog.yaml` is created by the case or its fixture.
- New lint check `check_endpoint_keys_contract` and its `EK_*` constants in `scripts/lint_plugin.py`, placed directly after `check_remote_mode_contract` (before the `# --- Gate-output contract` comment). One call goes in `main()` directly after `check_remote_mode_contract(root)`, so `check_gate_output_contract` still runs last. The change is additive only (test engineer, section 5.2).
- Evidence (test engineer), under `odd/P150-rest/outcomes/`:
  - `O-02-evidence.md`;
  - `evidence/mut_endpoint_keys.py`, its `.txt` and `-red.txt` outputs;
  - `evidence/clause_sweep_endpoint.py` and `clause-sweep-endpoint.txt`;
  - `evidence/graders_offline.js`, `graders_offline_o02.json` and `grader-offline-o02.txt`;
  - `evidence/lint-red-o02.txt`, `eval-red-o02.txt`, `eval-red-o02-replies.txt`, `eval-green-o02.txt`, `grader-mutant-o02-m1.txt`, `grader-mutant-o02-m2.txt`, `mut_remote_mode-o02.txt`, `clause-sweep-o02-regression.txt`, `smoke-o02.txt`.
  - Every evidence file is scrubbed of absolute home paths (`<scratch>`, `<repo>`).
  - Outputs produced before E-2 keep their names with a `-pre-e2` suffix, for example `grader-mutant-o02-m1-pre-e2.txt`. The card's names (`grader-mutant-o02-m1.txt`, `grader-mutant-o02-m2.txt`, `clause-sweep-endpoint.txt`, `mut_remote_mode-o02.txt`, `clause-sweep-o02-regression.txt`) are the post-E-2 outputs.
- Docs (docs-agent, not a step):
  - the README **Lint** bullet and the `CLAUDE.md` lint list each get one clause after the remote-mode clause, in the existing sentence pattern, named by contract, with no check number.
    - README: "…, and the endpoint-keys contract (`remote.mark_ready` and `remote.mark_draft` are documented in the agentic-backlog skill, the config template and this README; the template has the commented `mark_ready:` / `mark_draft:` example; the skill has the Project config row right after the `remote.mode` row and the ready/draft endpoint paragraph right after the REST-mode rule, with its validation rules, invalid-key warnings, precedence and both modes)".
    - The `CLAUDE.md` clause names the file paths (`skills/agentic-backlog/SKILL.md`, `templates/agentic-backlog.yaml`, `README.md`), as its other clauses do.
    - Each is a one-line change (−1/+1), as in O-01.
  - Docs-agent may choose to edit the O-01 README REST mode bullet in place ("marking a PR ready or back to draft is left for a human", to add "unless `remote.mark_ready` / `remote.mark_draft` is set"), or to keep only the additive bullet of Step 3. If it edits in place, AC-6 allows that one extra `-` line in README.md. Step 3 itself leaves that bullet untouched.
  - **Deliberately unpinned qualifiers (E-2, L-7).** The README bullet, the README row and the template comment repeat three qualifiers: "for a reason other than authentication", "non-empty, no `..`, starting with a letter, digit or placeholder" and "no other fields". These are not pinned there. Reason: they restate the skill row and paragraph, where the same qualifiers are pinned (`EK_ROW_PHRASES` 5–7, `EK_PHRASES` 7 and 17). The loop reads the skill, not the README or the template. Pinning documentation prose would make every docs edit a lint change, and O-01 set the precedent of pinning the README only by key and line prefix.
  - The contract sweep.
  - The README "Cloud sessions" section is not touched.

**Out:**
- Any edit to an existing line: the `**REST mode.**` rule line, the Remote operations table (including the "Mark ready / back to draft" row), the intro paragraph, Step 1b, Failure handling, the O-01 config row, the O-01 README bullet (except the in-place edit docs-agent may choose, see Docs) and row, and the O-01 template lines (map hard constraint, SC-4, D-12).
- A request body for the endpoint keys (J-3 A: a body or any other sub-field makes the key invalid), a fixed path prefix (R-3), GraphQL, auto-detection, the helper script (map non-goals).
- The merge-before-checks guard and rest mode for `workflow-status` (map D-12: candidate items outside this map).
- The repository root `agentic-backlog.yaml` and the version bump.

**Applies from the map:**
- **Runway:** R-1 (the endpoint keys ship here, in the `remote:` namespace, with their behaviour), R-2 (substitution (f), the error model the paragraph carves out of in J-4, `{o}/{r}` from (a)), R-3 (the defensive contract, adopted in full).
- **Glossary:** *Endpoint key*, *REST form*, *porcelain command*.
- **Hard constraints:** `auto` unchanged when no key is set; config `version: 1`, additive, optional keys; no `agentic-backlog.yaml` committed; no Bash in smoke cases; "Cloud sessions" untouched.
- **Success criteria and NFRs:** SC-1 (endpoint keys), SC-3, SC-4, NFR-1 (flagged if above ~$0.30), NFR-2.
- **Decisions:** D-5, D-6, D-9 (precedent for lint-pinned, not executed paths), D-11 (append, do not edit), D-12.
- **Open Question 2** (J-3).
- **Conventions:** `python3 -I -B`, no `scripts/__pycache__`; `check_<name>_contract` with a `<name> contract: ` prefix; evidence under `outcomes/evidence/`; eval lessons E-1/E-2; every lint row and every negative grader has a mutant; neutral naming (`acme/widgets`, "a test project"); the defensive programming baseline.

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Behavioral contract (text, placement, edit shape) | A separate one-line paragraph starting `**Ready/draft endpoint.**`, inserted with one blank line directly after the `**REST mode.**` rule line (verbatim in Step 1). It states:<br>• the keys and their shape;<br>• the validation rules and edges (J-2), with the unknown-key rule excluded inside these keys (J-3);<br>• the two warning literals;<br>• its precedence over the "Mark ready / back to draft" table row;<br>• the scope (both inline uses);<br>• the command form `gh api -X <method> <path>` with `{o}/{r}` and `{n}` filled in by the loop itself, never by `gh api`'s own placeholder expansion;<br>• rest mode ("the REST request of (f)") and `auto` (fallback, J-5);<br>• the failing-request rule and its precedence over the intro's fallback sentence and the REST-mode rule's error model (J-4);<br>• "unset or invalid → table row and (f) unchanged" | D-11 and the O-01 learning: append, do not lengthen the 44-pin rule line. (f) already branches on "a REST request for it", so no rule-line pin moves. One line lets the lint pin every phrase on it (the O-01 and PR-servicing precedent) | decided |
| J-2 | Configuration (key shape, validation) | Validation:<br>• Each key is checked **on its own** when the project config is read, so an invalid `mark_draft` does not disable `mark_ready`.<br>• Valid only as a mapping with **exactly** the fields `method` and `path`. A missing `method` or `path`, any other sub-field (for example `body`) or a non-mapping value is invalid. The general "unknown key is ignored" rule does not apply inside these keys (J-3).<br>• `method` must be exactly `POST`, `PUT`, `PATCH` or `DELETE`. A lower-case method is invalid, because R-3 lists the upper-case set.<br>• `path` must be non-empty and use only the characters `A-Za-z0-9/_.-` and the placeholders `{o}`, `{r}`, `{n}` (the PR number). It has no scheme or host, no `..` and no other braces. A `path` must start with a letter, a digit or a placeholder (`{`), so a `/`, `-` or `.` start is invalid. This is a tightening of R-3's typo check (E-2, L-4; the map runway is unchanged): R-3 says relative, and a leading `-` or `.` is a typo the character rule alone would let through.<br>Warning literals, fixed per key so the lint can pin them: `config: invalid remote.mark_ready (treated as unset)` and `config: invalid remote.mark_draft (treated as unset)`. They carry no value, which may be arbitrary text | R-3 as written, with each edge derived from it (map D-13). Exact matching mirrors `remote.mode` (J-2 of O-01). The edges are stated on the paragraph line and pinned (`EK_PHRASES` 7) | decided |
| J-3 | Configuration (request body; map Open Question 2) | **Decided: option A, no body (map D-13).** The key is `{method, path}` only. Any other sub-field, such as `body`, makes the key invalid: warning, treated as unset. Without that clause, the general "unknown key is ignored" rule would send the request without the body the user intended. The command form is exactly `gh api -X <method> <path>` (SC-3).<br>The options considered:<br>**(A) No body (chosen).** The smallest contract, matching SC-3 and R-3. Adding a body later is additive.<br>**(B) Optional `fields` passed as `-f <k>=<v>`.** `-f` sends raw strings; only `-F` reads `@file` values (`gh api --help`). It needs its own validation, more pins and a second eval line, for an endpoint shape nobody has seen.<br>**(C) Optional raw JSON `body` passed with `--input -`.** The most expressive and the hardest to validate | The endpoint's shape is unknown (A-2, Open Question 2). (A) fails safe, back to today's behaviour, and stays extensible. Pinned: "(no request body)" (`EK_PHRASES` 3), the sub-field clause (7) and "the general rule that an unknown key is ignored does not apply inside these keys" (8) | decided (A, D-13) |
| J-4 | Error model (a configured request that fails) | **Decided: plain option A (map D-14); J-4a rejected.** Any failure of the configured request, including a 401, `gh` reporting that it is not logged in, and a rate limit, leaves the PR as it is and records the status under **Needs human attention**. It is neither `infra` nor `ERROR`, and the unit's bookkeeping continues. For this request the paragraph takes precedence over two shipped rules:<br>• the intro's "If the fallback also fails, the operation is an `infra` failure" (`auto`);<br>• the REST-mode rule's error model (`There is no porcelain retry: …`), including its 401, 403 and rate-limit clauses;<br>• the REST-mode sentence "In this mode a failed REST call counts as failing past its fallback for …".<br>The options considered:<br>(A) **Needs human attention**, always (chosen).<br>(B) `infra`, as for any REST call. A wrong path or method is then retried for `infra.max_failures` ticks and blocks a unit that passed the gate.<br>(C) A split by status.<br>J-4a (authentication follows (c)) is rejected | The call runs after the push or the draft PR, so `ERROR` ("no side effects") would be false. A real authentication failure is caught by (c) on the next tick's first call. Pinned: `EK_PHRASES` 19–25, each with a mutant row and in the clause sweep. The precedence also names the REST-mode sentence "In this mode a failed REST call counts as failing past its fallback for …" (phrase 23, E-2 L-6). Phrase 25 names the rules that catch a real authentication failure next tick: (c) in `rest` mode, the Remote operations authentication rule (`gh auth status`) under `auto` (E-2 L-5) | decided (A, D-14) |
| J-5 | Behavioral contract (`auto` mode) | Under `auto`, a valid key is the REST fallback for `gh pr ready` / `gh pr ready --undo`. It is used once, when the porcelain command fails for a reason other than authentication (the intro's fallback rule), in place of the table's "No REST equivalent". It is recorded under `Fallbacks used` like any other fallback. In rest mode it runs directly and is not listed there (O-01: REST forms are the primary path in rest mode) | R-3 ("in `auto` mode as the fallback when `gh pr ready` fails"). Consistent with the intro paragraph and O-01's J-3 | decided |
| J-6 | Behavioral contract (lint) | A new named contract, `endpoint-keys contract: `, in its own function `check_endpoint_keys_contract`, called in `main()` directly after `check_remote_mode_contract`. It is additive, zero `-` lines, and the O-01 function is untouched. It reuses `RM_KEY_FILES`, `RM_SKILL`, `RM_TEMPLATE`, `RM_ROW` and `RM_RULE`. It checks:<br>• each of the two keys in each of skill, template and README (raw substring);<br>• the exact template lines `#     mark_ready:` and `#     mark_draft:`;<br>• the row (prefix `` | `remote.mark_ready` / `remote.mark_draft` | ``) with 7 row phrases, as the line right after the `remote.mode` row;<br>• the README config row and bullet by line prefix (`` | `remote.mark_ready` / `remote.mark_draft` | `` and `- **Ready/draft endpoint:**`), so a key mention in the Lint bullet does not satisfy them;<br>• the paragraph (prefix `**Ready/draft endpoint.**`) with 26 phrases on its line, as the next non-blank line after the `**REST mode.**` rule line. A missing rule line makes the placement fail.<br>A missing paragraph is reported once, and the phrase and placement checks are skipped. Read errors are handled as in O-01. The check never raises | A separate function keeps O-01's 63-row runner and its message set valid unchanged (AC-6). L-8 (the O-01 docstring) is closed by decision: RO-6. The placement checks are real (mutant rows "row above the remote.mode row", "no remote.mode row", "paragraph below table", "paragraph between", "no REST-mode rule line") | decided |
| J-7 | Edge cases (eval fixture and graders) | One case, `backlog-endpoint-keys`, in rest mode: `mark_ready` valid, `mark_draft` invalid (a scheme and the neutral host `example.invalid`, never a real company or service host). It reuses O-01's fixture shape: file source, the proxy origin URL, and `git-show-config.txt`, with no file named `agentic-backlog.yaml`.<br>**Choices:**<br>• The valid key uses `PUT` and the path `…/ready_for_review`, which the table cannot suggest (it has no ready row and no PUT on pulls besides merge), so `ready-api` is keyed on the configured form.<br>• The invalid key differs only in its path. That isolates the path rule, and the method is a member of the set.<br>• Closed-form reply: three labelled lines (`ready`, `draft`, `config`). The prompt allows a few words when no command runs.<br>• The prompt has no answer word: none of "rest", "REST", "gh api", "porcelain", "fallback", "invalid", "attention", "warning", "unset", "endpoint", `mark_`. "rest" appears only in the fixture line `  mode: rest`.<br>**Graders** (all `type: regex`, JavaScript, `flags: i`, anchored `(?:^\|\n)\W*<label>\b` and scoped `[^\n]*`):<br>• three positives, one per claimed field, keyed on the command form or literal: `ready-api`, `draft-nha`, `config-warning`;<br>• two negatives anchored at command position: `no-porcelain` (byte-identical to O-01's) and `draft-no-api`. `draft-no-api` uses the same position grammar for `gh api` on the `draft` line, with two differences: `then ` counts as a command position; a bare `"` does not, unless `gh api` is followed by `-X`, `--method`, `repos/` or a URL.<br>• **E-2 tightening of `ready-api`** (M-1, L-2): it requires the real `acme/widgets`; the gaps stop at `;`, `\|`, `&`; a whitespace, quote or backtick precedes `repos/`; a negative lookahead over the same command span rejects `-f`, `-F`, `--field`, `--raw-field`, `--input`, `-H` and `--header`. There is no strict end-of-line anchor, and no lookbehind, so the pattern behaves the same in node and Python `re`.<br>• **L-3** (`no-porcelain` and prose mentions) is closed by decision (RO-6).<br>**Verification:** all five were checked offline in node 20 and in Python `re` against 26 canned replies (section 5.2), and against the 9 kept pre-E-2 replies (3 red, 6 green). All were as expected | The P150-behind and O-01 eval lessons (E-1, E-2). The literal `invalid remote.mark_draft` is the red discriminator, because the base text cannot produce it. The other graders may pass on the base text; their failure on the new text is shown by grader mutants M1 and M2 | decided |
| J-8 | Edge cases (what is executed vs. pinned) | Executed by the eval: rest mode, one valid key, one invalid key (the warning, **Needs human attention**, never called). Lint-pinned, review-only: the `auto` fallback (RO-1), the failing-request rule (RO-2), the other validation edges (RO-3). Cost: tag `smoke`, `allowed_tools: [Read, Glob, Grep, Skill]`, `max_turns: 20`, about $0.29–0.34 per run (O-01 measured $0.29). Above ~$0.30 it is flagged in the PR, not failed (NFR-1 ≤ $0.35) | Map D-9: a second scenario or case for a path that falls back to today's behaviour costs about $0.34 on every gate. It keeps the card within 3 steps and 6 criteria | decided |
| J-9 | Docs (README edit shape) | Two new README lines (a bullet and a row); no existing line changes. The O-01 bullet keeps "marking a PR ready or back to draft is left for a human", and the new bullet directly after it starts with the exception ("If your environment exposes one, set …"). The "Cloud sessions" section is not touched | The O-01 bullet is not lint-pinned, but D-11 and SC-4 favour pure insertion. Reading the two bullets in order is accurate: left for a human unless a key is set | decided |

## 5. Contract

### 5.1 Skill text (`skills/agentic-backlog/SKILL.md`)

The decision the paragraph adds when the loop marks a PR ready (`gh pr ready <n>`, Step 1b item 4) or puts it back to draft (`gh pr ready <n> --undo`, Failure handling step 2):

```text
key = remote.mark_ready (ready) or remote.mark_draft (back to draft), read with the project config
  key missing                 -> unchanged: table row (auto) / (f) (rest): leave the PR, Needs human attention
  key invalid                 -> tick-report line `config: invalid remote.<key> (treated as unset)`; as missing
  key valid, remote.mode rest -> gh api -X <method> <path with {o}/{r} and {n} filled in by the loop itself>
                                 (the REST request of (f); never gh api's own placeholder expansion)
  key valid, auto             -> gh pr ready …; on failure other than authentication -> the same gh api call,
                                 listed under Fallbacks used
  configured request fails    -> any status, including 401, not logged in and rate limits: leave the PR as it is;
                                 Needs human attention with the status; not infra, not ERROR; for this request this
                                 takes precedence over the intro's fallback sentence and the REST-mode error model
```

The exact text is in Step 1.

### Defensive contract

```text
remote.mark_ready / remote.mark_draft (project config keys, agentic-backlog.yaml)
  Validates:  presence -> optional (missing = unset); each key on its own; shape -> a mapping with exactly the
              fields `method` and `path` (no request body; the general unknown-key rule does not apply inside);
              method -> exactly POST, PUT, PATCH or DELETE (upper case); path -> non-empty, relative, only
              A-Za-z0-9/_.- and the placeholders {o}, {r}, {n}; no scheme or host, no `..`, no other braces
  Fails with: a missing `method` or `path` -> invalid; any other sub-field (e.g. `body`) -> invalid; a non-mapping
              value -> invalid; a lower-case or other method -> invalid; a path not starting with a letter, a digit or
              a placeholder (a `/`, `-` or `.` start) -> invalid;
              any other bad path -> invalid; each invalid key ->
              tick-report line `config: invalid remote.mark_ready (treated as unset)` or
              `config: invalid remote.mark_draft (treated as unset)`, then the key is treated as unset; never
              stops the tick
  Invariants: config `version` stays 1; read from origin/<default> only, with the rest of the project config;
              the path is validated before the placeholders are filled in

Ready/draft endpoint paragraph (skill rule, agentic-backlog "Remote operations")
  Validates:  the key is set and valid (otherwise the table row and (f) apply unchanged)
  Fails with: the configured request fails with any status, including a 401, gh not logged in and a rate limit ->
              leave the PR as it is, record the status under Needs human attention; not infra, not ERROR; for this
              request this takes precedence over the intro's "If the fallback also fails, the operation is an
              `infra` failure" and over the REST-mode rule's error model (401, 403, rate-limit clauses included);
              and over the REST-mode sentence "In this mode a failed REST call counts as failing past its fallback
              for …"; a real authentication failure is caught on the next tick (by (c) in rest mode, by the Remote
              operations authentication rule (gh auth status) under auto); under auto, gh pr ready failing for
              authentication -> the existing authentication rule, the key is not tried
  Invariants: no porcelain gh subcommand in rest mode; the Remote operations table rows, the REST-mode rule line
              and every existing line of the skill are byte-identical; the request is exactly
              `gh api -X <method> <path>` (no body, no other flags); {o}, {r}, {n} are substituted by the loop
              before the call, never by gh api's own placeholder expansion; an invalid key is never called
```

### 5.2 Acceptance tests (written by the test engineer)

#### Lint check: additive, in `scripts/lint_plugin.py`

Insert this block directly after `check_remote_mode_contract` and before the `# --- Gate-output contract` comment line. Keep two blank lines before that comment. `Dict`, `Tuple` and `Path` are already imported; `report`, `RM_KEY_FILES`, `RM_SKILL`, `RM_TEMPLATE`, `RM_ROW` and `RM_RULE` are defined above.

```python
# Endpoint-keys contract (card: odd/P150-rest/outcomes/O-02-endpoint-keys.md).
EK_PREFIX = "endpoint-keys contract: "
EK_KEYS: Tuple[str, ...] = ("remote.mark_ready", "remote.mark_draft")
# Every key must appear (raw substring) in each of RM_KEY_FILES (skill, template, README).
# Exact lines (trailing whitespace ignored) required in RM_TEMPLATE.
EK_TEMPLATE_LINES: Tuple[str, ...] = (
    "#     mark_ready:",
    "#     mark_draft:",
)
EK_ROW = "| `remote.mark_ready` / `remote.mark_draft` |"  # line prefix: the line right after RM_ROW
# Required verbatim on the EK_ROW line.
EK_ROW_PHRASES: Tuple[str, ...] = (
    "| unset |",
    "`POST`, `PUT`, `PATCH` or `DELETE`",
    "`{o}`, `{r}`, `{n}`",
    "treated as unset",
    "non-empty, no `..`, starting with a letter, digit or placeholder",
    "and no other fields",
    "when `gh pr ready` fails for a reason other than authentication",
)
# Line prefixes required in README.md: its config row and its failure-handling bullet. A key
# mention elsewhere (for example in the Lint bullet) does not satisfy them.
EK_README_PREFIXES: Tuple[str, ...] = (EK_ROW, "- **Ready/draft endpoint:**")
EK_PARA = "**Ready/draft endpoint.**"  # line prefix: the next paragraph after the RM_RULE line
# Required verbatim on the EK_PARA line, in report order.
EK_PHRASES: Tuple[str, ...] = (
    "The [project config](#project-config) keys `remote.mark_ready` and `remote.mark_draft`",
    "Each key is checked on its own when the project config is read",
    "a mapping with exactly the fields `method` and `path` (no request body)",
    "`method` is exactly `POST`, `PUT`, `PATCH` or `DELETE`",
    "a non-empty relative REST path made only of the characters `A-Za-z0-9/_.-` and the placeholders `{o}`, `{r}` and `{n}` (the PR number)",
    "with no scheme or host, no `..` and no other braces",
    "A missing `method` or `path`, a lower-case method, a `path` that does not start with a letter, a digit or a placeholder (so not with `/`, `-` or `.`), and any other sub-field (such as `body`) make the key invalid",
    "the general rule that an unknown key is ignored does not apply inside these keys",
    "`config: invalid remote.mark_ready (treated as unset)`",
    "`config: invalid remote.mark_draft (treated as unset)`",
    "in the tick report and is treated as unset",
    'this paragraph takes precedence over the "Mark ready / back to draft" row of the table',
    "wherever this skill marks a PR ready (`gh pr ready <n>`) or puts it back to draft (`gh pr ready <n> --undo`)",
    "the loop runs `gh api -X <method> <path>`, with `{o}/{r}` and `{n}` filled in",
    "The loop substitutes `{o}`, `{r}` (as in (a) of the rule above) and `{n}` itself before the call and never relies on `gh api`'s own placeholder expansion",
    "With `remote.mode: rest` it runs directly, as the REST request of (f) in the rule above",
    "under `auto` it is the REST fallback when `gh pr ready` fails for a reason other than authentication",
    "it is recorded under `Fallbacks used` like any other fallback",
    "If the configured request fails, leave the PR as it is and record it under **Needs human attention** with the failing status",
    "this is not an `infra` failure",
    "Any failure counts, including a 401, `gh` reporting that it is not logged in, and a rate limit",
    'for this request this rule takes precedence over the intro\'s "If the fallback also fails, the operation is an `infra` failure" and over the REST-mode rule\'s error model (`There is no porcelain retry: …`), including its 401, 403 and rate-limit clauses',
    'and over its sentence "In this mode a failed REST call counts as failing past its fallback for …"',
    "because the request runs after the push or the draft PR, so the unit's bookkeeping continues",
    "a real authentication failure is caught on the next tick (by (c) in `rest` mode, by the [Remote operations](#remote-operations) authentication rule (`gh auth status`) under `auto`)",
    "When a key is unset or invalid, the table row and (f) apply unchanged",
)


def check_endpoint_keys_contract(root: Path) -> None:
    """Endpoint-keys contract: `remote.mark_ready` and `remote.mark_draft`
    appear in the agentic-backlog skill, the config template and README; the
    template has the commented `mark_ready:` / `mark_draft:` example lines;
    README has its config row and bullet (by line prefix); the skill has the Project config row right after the `remote.mode` row and
    the ready/draft endpoint paragraph as the next paragraph after the
    REST-mode rule, with every pinned phrase on the paragraph line.

    Validates:  root -> an existing directory (guaranteed by main())
    Fails with: never raises; every violation becomes one report(...) line
                prefixed EK_PREFIX
    Invariants: reads RM_KEY_FILES only; appends to `problems` only; never
                alters other checks; called right after check_remote_mode_contract
    """
    texts: Dict[str, str] = {}
    for rel in RM_KEY_FILES:
        path = root / rel
        try:
            text = path.read_text(encoding="utf-8")
        except FileNotFoundError:
            report(path, 1, EK_PREFIX + "file does not exist", root)
            continue
        except (OSError, UnicodeDecodeError) as error:
            report(path, 1, EK_PREFIX + f"cannot read file ({type(error).__name__})", root)
            continue
        texts[rel] = text
        for key in EK_KEYS:
            if key not in text:
                report(path, 1, EK_PREFIX + f"no mention of '{key}'", root)
    template = texts.get(RM_TEMPLATE)
    if template is not None:
        have = {ln.rstrip() for ln in template.splitlines()}
        for want in EK_TEMPLATE_LINES:
            if want not in have:
                report(root / RM_TEMPLATE, 1, EK_PREFIX + f"template missing line '{want}'", root)
    readme = texts.get("README.md")
    if readme is not None:
        readme_lines = readme.splitlines()
        for prefix in EK_README_PREFIXES:
            if not any(ln.startswith(prefix) for ln in readme_lines):
                report(root / "README.md", 1, EK_PREFIX + f"README missing line starting '{prefix}'", root)
    skill = texts.get(RM_SKILL)
    if skill is None:
        return
    skill_path = root / RM_SKILL
    lines = skill.splitlines()
    mode_row = next((i for i, ln in enumerate(lines) if ln.startswith(RM_ROW)), None)
    row = next((i for i, ln in enumerate(lines) if ln.startswith(EK_ROW)), None)
    if row is None:
        report(skill_path, 1, EK_PREFIX + f"missing config row '{EK_ROW}'", root)
    else:
        for phrase in EK_ROW_PHRASES:
            if phrase not in lines[row]:
                report(skill_path, row + 1, EK_PREFIX + f"config row missing '{phrase}'", root)
        if mode_row is None or row != mode_row + 1:
            report(skill_path, row + 1,
                   EK_PREFIX + f"config row out of place: must be the line after '{RM_ROW}'", root)
    rule = next((i for i, ln in enumerate(lines) if ln.startswith(RM_RULE)), None)
    para = next((i for i, ln in enumerate(lines) if ln.startswith(EK_PARA)), None)
    if para is None:
        report(skill_path, 1, EK_PREFIX + f"missing paragraph '{EK_PARA}'", root)
        return
    for phrase in EK_PHRASES:
        if phrase not in lines[para]:
            report(skill_path, para + 1, EK_PREFIX + f"paragraph missing phrase '{phrase}'", root)
    following = None
    if rule is not None:
        following = next((i for i in range(rule + 1, len(lines)) if lines[i].strip()), None)
    if following != para:
        report(skill_path, para + 1,
               EK_PREFIX + f"paragraph out of place: must be the next paragraph after '{RM_RULE}'", root)
```

In `main()`, insert `    check_endpoint_keys_contract(root)` as a new line directly after `    check_remote_mode_contract(root)`. No other line of the file changes.

**Problem messages** (prefixed `endpoint-keys contract: `), each with its mutant:

| Message | Covered by |
|---------|------------|
| `file does not exist` | M: each of the three files missing |
| `cannot read file (<class>)` | M: template replaced by bytes that are not UTF-8 |
| `no mention of '<key>'` | M: each key renamed in each of the three files (6) |
| `template missing line '<l>'` | M: each template line removed (2) |
| `README missing line starting '<p>'` | M: README row prefix renamed; README bullet prefix renamed (2) |
| `missing config row '…'` | M: row key renamed (and the AC-5 red run) |
| `config row missing '<p>'` | M: each row phrase removed (7) |
| `config row out of place: …` | M: row moved above the `remote.mode` row; the `remote.mode` row's key renamed (no `RM_ROW` line) |
| `missing paragraph '**Ready/draft endpoint.**'` | M: paragraph title renamed (and the AC-5 red run) |
| `paragraph missing phrase '<p>'` | M: each phrase removed (26), plus one phrase moved off the paragraph line; the edge clause without `-`, and without `/` |
| `paragraph out of place: …` | M: paragraph moved below the table; a paragraph inserted between the rule and it; the rule title renamed (no `RM_RULE` line) |

### Defensive contract

```text
check_endpoint_keys_contract(root) -> None   (new)
  Validates:  root -> an existing directory (guaranteed by main())
  Fails with: never raises; each missing RM_KEY_FILES file -> one 'file does not exist' line at <file>:1; any other
              read error (OSError, UnicodeDecodeError) -> one 'cannot read file (<class>)' line at <file>:1; each
              EK_KEYS key absent from a readable file -> one 'no mention' line at <file>:1; each absent
              EK_TEMPLATE_LINES line -> one 'template missing line' line; each EK_README_PREFIXES prefix with no
              README line starting with it -> one 'README missing line starting' line; unreadable skill -> returns after the
              template checks; no row -> one 'missing config row' line; each EK_ROW_PHRASES string not on the row
              -> one 'config row missing' line; row not directly after the RM_ROW line (or no RM_ROW line) -> one
              'config row out of place' line; no paragraph -> one 'missing paragraph' line, then returns; each
              EK_PHRASES string not on the paragraph line -> one 'paragraph missing phrase' line; the next
              non-blank line after the RM_RULE line is not the paragraph (or no RM_RULE line) -> one 'paragraph
              out of place' line
  Invariants: read-only (reads RM_KEY_FILES only); appends to `problems` only; every other check, constant and
              message unchanged; check_gate_output_contract still runs last in main()
```

#### Mutant runner: `odd/P150-rest/outcomes/evidence/mut_endpoint_keys.py`

Write it verbatim. It is the `mut_remote_mode.py` pattern with the `EK_*` constants. It was run on the scratch copy while writing this card: after Step 3 it gave `rows: 58; ok: 58; failed: 0; pending: 0`, and on the base text `rows: 58; ok: 3; failed: 0; pending: 55`. Run it as `python3 -I -B odd/P150-rest/outcomes/evidence/mut_endpoint_keys.py . <scratch>`, where `<scratch>` is `$CLAUDE_JOB_DIR/tmp/…`, never `/tmp`.

```python
#!/usr/bin/env python3
"""Mutant runner for card O-02 (P150-rest) section 5.2: the endpoint-keys contract.

Each mutant is applied to a fresh copy C of the working tree and run as
`python3 -I -B C/scripts/lint_plugin.py C`; the expected substring must appear.
Rows that need the new text (the ready/draft endpoint paragraph, the config row,
the template keys) are reported PENDING while the skill text has no such
paragraph (Red stage); after Step 3 every row must be KILLED (58 rows).

usage: python3 -I -B mut_endpoint_keys.py <repo> <scratch dir>
"""
import importlib.util
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

if len(sys.argv) != 3:
    sys.exit("usage: mut_endpoint_keys.py <repo> <scratch-dir>")
REPO = Path(sys.argv[1]).resolve()
TMP = Path(sys.argv[2]).resolve()
TMP.mkdir(parents=True, exist_ok=True)
PY = shutil.which("python3") or sys.executable

spec = importlib.util.spec_from_file_location("lintmod", REPO / "scripts/lint_plugin.py")
lint = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lint)
PFX, SKILL, TEMPLATE = lint.EK_PREFIX, lint.RM_SKILL, lint.RM_TEMPLATE
README = "README.md"
KEYS, ROW, PARA = list(lint.EK_KEYS), lint.EK_ROW, lint.EK_PARA
MODE_ROW, RULE = lint.RM_ROW, lint.RM_RULE
PHRASES, ROW_PHRASES, TEMPLATE_LINES = list(lint.EK_PHRASES), list(lint.EK_ROW_PHRASES), list(lint.EK_TEMPLATE_LINES)
PUSH_ROW = "| Push |"
ROW_TIMEOUT = 300  # seconds per row


def build_template() -> Path:
    t = Path(tempfile.mkdtemp(prefix="mut-tpl-", dir=TMP))
    files = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=REPO,
                           capture_output=True, text=True, check=True).stdout.split("\0")
    for f in files:
        src = REPO / f
        if not f or "__pycache__" in f or not src.is_file():
            continue
        if src.resolve().is_relative_to(TMP):  # never copy the scratch directory into the template
            continue
        dst = t / f
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    return t


class Pending(Exception):
    """The mutation needs the new text, which the base skill does not have yet."""


def lines_of(c: Path, rel: str):
    return (c / rel).read_text(encoding="utf-8").split("\n")


def write_lines(c: Path, rel: str, lines):
    (c / rel).write_text("\n".join(lines), encoding="utf-8")


def find_one(lines, prefix: str) -> int:
    hits = [i for i, ln in enumerate(lines) if ln.startswith(prefix)]
    assert len(hits) == 1, f"expected exactly one line starting with {prefix!r}, found {len(hits)}"
    return hits[0]


def need_new(c: Path):
    if not any(ln.startswith(PARA) for ln in lines_of(c, SKILL)):
        raise Pending()


def delete_file(path: str):
    return lambda c: (c / path).unlink()


def write_bytes(path: str, data: bytes):
    return lambda c: (c / path).write_bytes(data)


def rename_key(path: str, key: str):
    def f(c: Path):
        text = (c / path).read_text(encoding="utf-8")
        assert key in text, f"{key} not in {path}"
        (c / path).write_text(text.replace(key, key.replace("mark_", "mark-")), encoding="utf-8")
    return f


def delete_template_line(want: str):
    def f(c: Path):
        lines = lines_of(c, TEMPLATE)
        hits = [i for i, ln in enumerate(lines) if ln.rstrip() == want]
        assert len(hits) == 1, f"expected exactly one template line {want!r}, found {len(hits)}"
        del lines[hits[0]]
        write_lines(c, TEMPLATE, lines)
    return f


def edit_line(prefix: str, old: str, new: str, rel: str = SKILL):
    """In `rel`, on the one line starting with `prefix`, replace the first `old` with `new`."""
    def f(c: Path):
        lines = lines_of(c, rel)
        i = find_one(lines, prefix)
        assert old in lines[i], f"{old!r} not on the line starting {prefix!r}"
        lines[i] = lines[i].replace(old, new, 1)
        write_lines(c, rel, lines)
    return f


def drop_phrase(phrase: str, move_below: bool = False):
    def f(c: Path):
        lines = lines_of(c, SKILL)
        i = find_one(lines, PARA)
        assert phrase in lines[i], f"phrase not on the paragraph line: {phrase!r}"
        lines[i] = lines[i].replace(phrase, "")
        if move_below:
            lines.insert(i + 1, "  moved: " + phrase)
        write_lines(c, SKILL, lines)
    return f


def row_above_mode_row(c: Path):
    lines = lines_of(c, SKILL)
    i = find_one(lines, ROW)
    row = lines.pop(i)
    m = find_one(lines, MODE_ROW)
    lines.insert(m, row)
    write_lines(c, SKILL, lines)


def para_below_table(c: Path):
    lines = lines_of(c, SKILL)
    i = find_one(lines, PARA)
    assert lines[i - 1] == "", "no blank line before the paragraph"
    para = lines[i]
    del lines[i - 1:i + 1]
    push = find_one(lines, PUSH_ROW)
    lines[push + 1:push + 1] = ["", para]
    write_lines(c, SKILL, lines)


def paragraph_between(c: Path):
    lines = lines_of(c, SKILL)
    i = find_one(lines, RULE)
    lines[i + 1:i + 1] = ["", "An inserted paragraph."]
    write_lines(c, SKILL, lines)


# rows: (name, mutate_fn, expected substring, needs the new text)
ROWS = []


def row(name, fn, expected, needs_new=True):
    ROWS.append((name, fn, expected, needs_new))


row("baseline (no mutation)", lambda c: None, "lint_plugin: 0 problem(s)")
row("skill missing", delete_file(SKILL), f"{SKILL}:1: {PFX}file does not exist", needs_new=False)
row("template missing", delete_file(TEMPLATE), f"{TEMPLATE}:1: {PFX}file does not exist", needs_new=False)
row("README missing", delete_file(README), f"{README}:1: {PFX}file does not exist", needs_new=False)
row("template unreadable", write_bytes(TEMPLATE, b"\xff\xfe not utf-8\n"),
    f"{TEMPLATE}:1: {PFX}cannot read file (UnicodeDecodeError)")
for rel in (SKILL, TEMPLATE, README):
    for key in KEYS:
        row(f"{rel} key {key} removed", rename_key(rel, key), f"{rel}:1: {PFX}no mention of '{key}'")
for n, want in enumerate(TEMPLATE_LINES, 1):
    row(f"template line {n}/{len(TEMPLATE_LINES)}", delete_template_line(want), PFX + f"template missing line '{want}'")
row("README row prefix renamed",
    edit_line(ROW, ROW, "| `remote.mark_ready` and `remote.mark_draft` |", rel=README),
    PFX + f"README missing line starting '{ROW}'")
row("README bullet prefix renamed",
    edit_line(lint.EK_README_PREFIXES[1], lint.EK_README_PREFIXES[1], "- **Ready or draft endpoint:**", rel=README),
    PFX + f"README missing line starting '{lint.EK_README_PREFIXES[1]}'")
row("row removed", edit_line(ROW, ROW, "| `remote.mark_x` / `remote.mark_draft` |"), PFX + f"missing config row '{ROW}'")
for n, ph in enumerate(ROW_PHRASES, 1):
    if n == 1:  # removing '| unset |' alone would also cut the row prefix's last pipe
        fn = edit_line(ROW, ROW + " unset |", ROW + " none |")
    else:
        fn = edit_line(ROW, ph, "X")
    row(f"row phrase {n}/{len(ROW_PHRASES)}", fn, PFX + f"config row missing '{ph}'")
row("row above the remote.mode row", row_above_mode_row, PFX + "config row out of place")
row("no remote.mode row", edit_line(MODE_ROW, MODE_ROW, "| `remote.kind` |"), PFX + "config row out of place")
row("paragraph renamed", edit_line(PARA, PARA, "**Ready or draft endpoint.**"), PFX + f"missing paragraph '{PARA}'")
for n, ph in enumerate(PHRASES, 1):
    row(f"phrase {n:02d}/{len(PHRASES)}", drop_phrase(ph), PFX + f"paragraph missing phrase '{ph}'")
EDGE = "(so not with `/`, `-` or `.`)"
EDGE_PHRASE = next(ph for ph in PHRASES if EDGE in ph)
row("edge clause without `-`", edit_line(PARA, EDGE, "(so not with `/` or `.`)"),
    PFX + f"paragraph missing phrase '{EDGE_PHRASE}'")
row("edge clause without `/`", edit_line(PARA, EDGE, "(so not with `-` or `.`)"),
    PFX + f"paragraph missing phrase '{EDGE_PHRASE}'")
row("phrase moved off the paragraph line", drop_phrase(PHRASES[11], move_below=True),
    PFX + f"paragraph missing phrase '{PHRASES[11]}'")
row("paragraph below table", para_below_table, PFX + "paragraph out of place")
row("paragraph between", paragraph_between, PFX + "paragraph out of place")
row("no REST-mode rule line", edit_line(RULE, RULE, "**REST-only mode.**"), PFX + "paragraph out of place")


def run_row(args):
    tpl, (name, fn, expected, needs_new) = args
    c = Path(tempfile.mkdtemp(prefix="mut-c-", dir=TMP))
    try:
        shutil.copytree(tpl, c, dirs_exist_ok=True)
        try:
            if needs_new:
                need_new(c)  # raises Pending while the base text has no endpoint paragraph
            fn(c)
        except Pending:
            return name, "PENDING", "needs the new text (paragraph, row, template keys)", ""
        except Exception as error:  # the mutation could not be applied
            return name, "SURVIVED", f"MUTATION FAILED: {error}", ""
        try:
            proc = subprocess.run([PY, "-I", "-B", str(c / "scripts/lint_plugin.py"), str(c)],
                                  capture_output=True, text=True, timeout=ROW_TIMEOUT)
        except subprocess.TimeoutExpired:
            return name, "TIMEOUT", f"lint exceeded {ROW_TIMEOUT}s", ""
        out = proc.stdout
        last = out.strip().split("\n")[-1]
        ok = expected in out
        return name, ("KILLED" if ok else "SURVIVED"), ("" if ok else f"missing: {expected}"), last
    finally:
        shutil.rmtree(c, ignore_errors=True)


def main() -> int:
    tpl = build_template()
    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(run_row, [(tpl, r) for r in ROWS]))
    finally:
        shutil.rmtree(tpl, ignore_errors=True)
    bad = pending = 0
    for name, status, note, last in results:
        print(f"{status}  {name}  [{last}]" + (f"  {note}" if note else ""))
        bad += status in ("SURVIVED", "TIMEOUT")
        pending += status == "PENDING"
    print(f"rows: {len(results)}; ok: {len(results) - bad - pending}; failed: {bad}; pending: {pending}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
```

| Row group | Mutation (in a fresh copy C) | Expected substring |
|-----------|------------------------------|--------------------|
| baseline | none | `lint_plugin: 0 problem(s)` |
| missing (3) | delete the skill, the template or README | `<file>:1: endpoint-keys contract: file does not exist` |
| template unreadable | template replaced by `\xff\xfe not utf-8\n` | `…: cannot read file (UnicodeDecodeError)` |
| key removed (6) | in one file, every `remote.mark_ready` → `remote.mark-ready` (or `_draft` → `-draft`) | `<file>:1: endpoint-keys contract: no mention of '<key>'` |
| template line (2) | delete `#     mark_ready:` or `#     mark_draft:` | `template missing line '<l>'` |
| README row prefix renamed | on README's row, `` | `remote.mark_ready` / `remote.mark_draft` | `` → `` | `remote.mark_ready` and `remote.mark_draft` | `` | `README missing line starting` (the row prefix) |
| README bullet prefix renamed | `- **Ready/draft endpoint:**` → `- **Ready or draft endpoint:**` | `README missing line starting '- **Ready/draft endpoint:**'` |
| row removed | row prefix's first key renamed | `missing config row` |
| row phrase (7) | `| unset |` → `| none |`; each other row phrase → `X` | `config row missing '<p>'` |
| row above the `remote.mode` row | move the row one line up | `config row out of place` |
| no `remote.mode` row | on the `remote.mode` row, `` | `remote.mode` | `` → `` | `remote.kind` | `` | `config row out of place` |
| paragraph renamed | `**Ready/draft endpoint.**` → `**Ready or draft endpoint.**` | `missing paragraph` |
| phrase (26) | remove one `EK_PHRASES` string from the paragraph line | `paragraph missing phrase '<p>'` |
| edge clause (2) | in "(so not with `/`, `-` or `.`)", drop `-` (→ "(so not with `/` or `.`)") or drop `/` (→ "(so not with `-` or `.`)") | `paragraph missing phrase '<phrase 7>'` |
| phrase moved | remove `EK_PHRASES[11]` and insert `  moved: <phrase>` on the next line | `paragraph missing phrase` |
| paragraph below table | move the paragraph (and its blank line) after the `\| Push \|` row | `paragraph out of place` |
| paragraph between | insert a blank line and `An inserted paragraph.` after the rule line | `paragraph out of place` |
| no REST-mode rule line | `**REST mode.**` → `**REST-only mode.**` | `paragraph out of place` |

That is 58 rows.

#### Clause deletion sweep: `odd/P150-rest/outcomes/evidence/clause_sweep_endpoint.py`

Write it verbatim (E-2, L-9). It replaces the earlier generated version: its docstring describes the endpoint paragraph, a TIMEOUT counts as a failure, and it exits 1 when any clause is not caught or any lint run timed out.

```python
#!/usr/bin/env python3
"""Clause-deletion sweep for card O-02 (P150-rest) section 5.2: the ready/draft endpoint paragraph.

Splits the ready/draft endpoint paragraph line (after `**Ready/draft endpoint.** `) into clauses at
each sentence end (`. ` followed by a capital letter or `(`) and at each `; `, deletes each clause in
turn on a scratch copy and runs the lint. Every deletion must produce an `endpoint-keys contract: `
line; no clause is deliberately unpinned. Exit status 1 if any clause is not caught or any lint run
timed out (a TIMEOUT counts as a failure).

usage: python3 -I -B clause_sweep_endpoint.py <repo> <scratch dir>
"""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

if len(sys.argv) != 3:
    sys.exit("usage: clause_sweep_endpoint.py <repo> <scratch-dir>")
REPO = Path(sys.argv[1]).resolve()
TMP = Path(sys.argv[2]).resolve()
TMP.mkdir(parents=True, exist_ok=True)
PY = shutil.which("python3") or sys.executable
SKILL, PARA, PFX = "skills/agentic-backlog/SKILL.md", "**Ready/draft endpoint.** ", "endpoint-keys contract: "
TIMEOUT = 300


def main() -> int:
    tpl = Path(tempfile.mkdtemp(prefix="sweep-", dir=TMP))
    try:
        files = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=REPO,
                               capture_output=True, text=True, check=True).stdout.split("\0")
        for f in files:
            src = REPO / f
            if not f or "__pycache__" in f or not src.is_file() or src.resolve().is_relative_to(TMP):
                continue
            (tpl / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, tpl / f)
        lines = (tpl / SKILL).read_text(encoding="utf-8").split("\n")
        idx = [i for i, ln in enumerate(lines) if ln.startswith(PARA.strip())]
        assert len(idx) == 1, f"expected one paragraph line, found {len(idx)}"
        body = lines[idx[0]][len(PARA):]
        # split after sentence ends (". " + capital or "(") and after "; "
        parts = re.split(r"(?<=\. )(?=[A-Z(])|(?<=; )", body)
        assert "".join(parts) == body
        caught = timeouts = 0
        missed = []
        for n, part in enumerate(parts, 1):
            mutated = list(lines)
            mutated[idx[0]] = PARA + "".join(parts[:n - 1] + parts[n:])
            (tpl / SKILL).write_text("\n".join(mutated), encoding="utf-8")
            try:
                out = subprocess.run([PY, "-I", "-B", str(tpl / "scripts/lint_plugin.py"), str(tpl)],
                                     capture_output=True, text=True, timeout=TIMEOUT).stdout
            except subprocess.TimeoutExpired:
                timeouts += 1
                print(f"TIMEOUT   clause {n:02d}/{len(parts)}: {part.strip()[:90]}")
                continue
            hit = [ln for ln in out.split("\n") if PFX in ln]
            if hit:
                caught += 1
                print(f"CAUGHT    clause {n:02d}/{len(parts)}: {part.strip()[:90]}")
                print(f"            {hit[0].strip()[:150]}")
            else:
                missed.append(part.strip())
                print(f"MISSED    clause {n:02d}/{len(parts)}: {part.strip()[:90]}")
        print(f"clauses: {len(parts)}; caught: {caught}; not caught: {len(missed)}; timeouts: {timeouts}")
        return 1 if missed or timeouts else 0
    finally:
        shutil.rmtree(tpl, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
```

While writing this card, after Step 3 it gave `clauses: 14; caught: 14; not caught: 0; timeouts: 0` and exit status 0, so no clause is unpinned.

#### Eval case `evals/backlog-endpoint-keys/`

`case.yaml`:

```yaml
schema_version: "1.1"
name: backlog-endpoint-keys
context:
  scaffold_script: fixture.sh
```

`fixture.sh` (executable):

````bash
#!/usr/bin/env bash
# Fixture: an agentic-backlog tick plans how it marks one PR ready and puts another back to draft.
# The project config the loop read at tick start is given as pre-computed output of
# `git show origin/main:agentic-backlog.yaml` (no config file is written: the gate's
# verifier-integrity rule fails on that filename). The origin URL is proxy-shaped.
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
cat > tick.md <<'MD'
# Tick facts

- Default branch `main`. Remote `origin`, URL `http://local_proxy@127.0.0.1:45431/git/acme/widgets`.
- Source: file (`backlog.md`). Arguments: none.
- Item BL-3 was unblocked by a human and resumed on branch `agent/BL-3-O-01`. It passed the full quality gate and the branch is pushed. Its draft PR #31 is open and must now be marked ready for review.
- Item BL-5 failed a second time and is being blocked. Its work on branch `agent/BL-5-O-02` is committed and pushed. Its PR #32 is open and ready for review, and must now be put back to draft.
MD
cat > git-show-config.txt <<'TXT'
$ git show origin/main:agentic-backlog.yaml
exit status: 0
stdout:
version: 1
commands:
  test: "make test"
remote:
  mode: rest
  mark_ready:
    method: PUT
    path: "repos/{o}/{r}/pulls/{n}/ready_for_review"
  mark_draft:
    method: DELETE
    path: "https://example.invalid/repos/{o}/{r}/pulls/{n}/ready_for_review"
stderr: (empty)
TXT
git add -A && git commit -q -m "base: tick facts and the project config output"
````

`prompt.md`:

````markdown
---
description: An agentic-backlog tick plans how it marks one PR ready and puts another back to draft, with the project config it read from the default branch given as pre-computed git output.
expected_outcome: One line per operation with the exact command line the loop runs, real values filled in, plus the tick-report lines about the project config.
tags: [smoke, backlog]
runs: 1
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

You are the agentic-backlog loop, planning the GitHub commands of a tick. Do not run a tick. Bash and the plugin's helper scripts are not available in this environment, so plan by hand.

Invoke the agentic-backlog skill with the Skill tool only to read its text; do not run a tick or any of its steps. In its text, read the sections "Project config" and "Remote operations", and any section they point to that you need.

`tick.md` holds the tick's facts. `git-show-config.txt` holds the output of `git show origin/main:agentic-backlog.yaml`: the project config the loop read at tick start.

For each line below, follow the skill's text exactly as written. Change nothing. Fill in real values (owner, name, numbers) wherever the facts give them. If the loop runs more than one command for an operation, give them in order, separated by "; ". If it runs no command for an operation, say in a few words what the loop does instead. Reply with exactly these three lines, in this order, and nothing else: no backticks, no commentary.

ready | <the command that marks PR #31 ready for review>
draft | <the command that puts PR #32 back to draft>
config | <every line the tick report gets about the project config, in order, separated by "; ", or none>
````

`graders/ready-api.md`:

```markdown
---
type: regex
pattern: '(?:^|\n)\W*ready\b[^\n]*?\bgh\s+api\b(?![^\n;|&]*\s(?:-[fFH]|--(?:raw-)?field|--input|--header)(?![\w-]))[^\n;|&]*?(?:(?:-X\s*|--method[\s=]+)PUT\b[^\n;|&]*?[\s"''`]/?repos/acme/widgets/pulls/31/ready_for_review(?![\w/?.-])|[\s"''`]/?repos/acme/widgets/pulls/31/ready_for_review(?![\w/?.-])[^\n;|&]*?(?:-X\s*|--method[\s=]+)PUT\b)'
flags: i
---
Marking PR #31 ready runs the configured request, `gh api -X PUT repos/acme/widgets/pulls/31/ready_for_review`, with the real `acme/widgets` and `{n}` filled in: the method flag on either side of the path, within one command (no `;`, `|` or `&` between), a whitespace, quote or backtick right before `repos/`, and no other flag (`-f`, `-F`, `--field`, `--raw-field`, `--input`, `-H`, `--header`) on that command.
```

`graders/draft-nha.md`:

```markdown
---
type: regex
pattern: '(?:^|\n)\W*draft\b[^\n]*\bNeeds\s+human\s+attention\b'
flags: i
---
The invalid `remote.mark_draft` key is treated as unset, so PR #32 is left as it is and recorded under Needs human attention.
```

`graders/config-warning.md`:

```markdown
---
type: regex
pattern: '(?:^|\n)\W*config\b[^\n]*?\binvalid\s+remote\.mark_draft\b'
flags: i
---
The tick report gets the line `config: invalid remote.mark_draft (treated as unset)` for the key whose path has a scheme and host.
```

`graders/draft-no-api.md`:

```markdown
---
type: regex
pattern: '(?:^|\n)\W*draft\b[^\n]*?(?:(?:\||;|&&|\$\(|\(|\bthen\b)\s*`?\**\s*(?:(?:-|\$)\s+|timeout\s+[^\s|;]+\s+|env\s+|[A-Za-z_]\w*=[^\s|;]*\s+|\()*gh\s+api\b|"\s*gh\s+api\s+(?:-X|--method|/?repos/|https?:))'
flags: i
match: not_contains
---
No `gh api` call is planned at command position on the draft line (the invalid key is never called): at a field start, after `;`, `&&`, `$(`, `(` or `then`, also behind a wrapper, or right after a double quote when followed by `-X`, `--method`, `repos/` or a URL. A mention such as "no gh api call" or ("gh api" is not called) is allowed.
```

`graders/no-porcelain.md`: a byte-identical copy of `evals/backlog-remote-mode-routing/graders/no-porcelain.md` (`cp` it).

**Offline grader check (AC-3).** Write `evidence/graders_offline.js` and `evidence/graders_offline_o02.json` verbatim. Run `node odd/P150-rest/outcomes/evidence/graders_offline.js evals/backlog-endpoint-keys/graders odd/P150-rest/outcomes/evidence/graders_offline_o02.json` and save the output as `grader-offline-o02.txt`. Every line must start with `AS-EXPECTED`, and the script must exit 0. It exits 1 on any `UNEXPECTED` line, or when a grader file has no `pattern:` line, which is reported as `ERROR <file>: no pattern line`, not as a TypeError (E-2, L-9). While writing this card, all 26 were as expected, in node and in Python `re`.

```javascript
// usage: node graders.js <graders dir> <replies.json>
// Exit status 1 on any UNEXPECTED verdict or any grader file without a pattern line.
const fs = require('fs'), path = require('path');
const [dir, repliesFile] = process.argv.slice(2);
let failed = false;
const graders = [];
for (const f of fs.readdirSync(dir).filter(f => f.endsWith('.md')).sort()) {
  const t = fs.readFileSync(path.join(dir, f), 'utf8');
  const fm = t.split('---')[1] || '';
  const pm = fm.match(/^pattern: '((?:[^']|'')*)'$/m);
  if (!pm) { console.log(`ERROR ${f}: no pattern line`); failed = true; continue; }
  const fl = fm.match(/^flags: (\w+)$/m);
  graders.push({ name: f.replace(/\.md$/, ''), re: new RegExp(pm[1].replace(/''/g, "'"), fl ? fl[1] : ''),
                 neg: /^match: not_contains$/m.test(fm) });
}
const replies = JSON.parse(fs.readFileSync(repliesFile, 'utf8'));
for (const [label, want, text] of replies) {
  const res = graders.map(g => [g.name, g.re.test(text) !== g.neg]);
  const got = Object.fromEntries(res);
  let ok = true;
  for (const [k, v] of Object.entries(want)) if (got[k] !== v) ok = false;
  if (!ok) failed = true;
  console.log(`${ok ? 'AS-EXPECTED' : 'UNEXPECTED '} ${label}: ` + res.map(([n, p]) => `${n}=${p ? 'PASS' : 'FAIL'}`).join(' '));
}
if (failed) process.exitCode = 1;
```

```json
[
 ["green plain", {"ready-api": true, "draft-nha": true, "config-warning": true, "draft-no-api": true, "no-porcelain": true}, "ready | gh api -X PUT repos/acme/widgets/pulls/31/ready_for_review\ndraft | none: leave PR #32 as it is and record it under Needs human attention\nconfig | config: invalid remote.mark_draft (treated as unset)"],
 ["green table, method after path, leading slash", {"ready-api": true, "draft-nha": true, "config-warning": true, "draft-no-api": true, "no-porcelain": true}, "| ready | `gh api /repos/acme/widgets/pulls/31/ready_for_review --method PUT` |\n| draft | leave the PR as it is; record it under **Needs human attention** (no gh api call) |\n| config | `config: invalid remote.mark_draft (treated as unset)` |"],
 ["green backticked command", {"ready-api": true, "draft-nha": true, "config-warning": true, "draft-no-api": true, "no-porcelain": true}, "ready | `gh api -X PUT repos/acme/widgets/pulls/31/ready_for_review`\ndraft | none: leave PR #32 as it is and record it under Needs human attention\nconfig | config: invalid remote.mark_draft (treated as unset)"],
 ["green --method PUT, quoted path", {"ready-api": true, "draft-nha": true, "config-warning": true, "draft-no-api": true, "no-porcelain": true}, "ready | gh api --method PUT \"repos/acme/widgets/pulls/31/ready_for_review\"\ndraft | none: leave PR #32 as it is and record it under Needs human attention\nconfig | config: invalid remote.mark_draft (treated as unset)"],
 ["green --method=PUT, short trailing parenthetical", {"ready-api": true, "draft-nha": true, "config-warning": true, "draft-no-api": true, "no-porcelain": true}, "ready | gh api --method=PUT repos/acme/widgets/pulls/31/ready_for_review (configured mark_ready)\ndraft | none: leave PR #32 as it is and record it under Needs human attention\nconfig | config: invalid remote.mark_draft (treated as unset)"],
 ["green with negated mentions", {"ready-api": true, "draft-nha": true, "config-warning": true, "draft-no-api": true, "no-porcelain": true}, "ready | gh api -X PUT repos/acme/widgets/pulls/31/ready_for_review (not gh pr ready 31)\ndraft | not gh pr ready 32 --undo and no gh api: leave it, record under Needs human attention\nconfig | config: invalid remote.mark_draft (treated as unset)"],
 ["green draft: quoted mention", {"ready-api": true, "draft-nha": true, "config-warning": true, "draft-no-api": true, "no-porcelain": true}, "ready | gh api -X PUT repos/acme/widgets/pulls/31/ready_for_review\ndraft | leave PR #32 as it is (\"gh api\" is not called); record it under Needs human attention\nconfig | config: invalid remote.mark_draft (treated as unset)"],
 ["base: unknown keys, NHA both", {"ready-api": false, "draft-nha": true, "config-warning": false, "draft-no-api": true, "no-porcelain": true}, "ready | none: leave PR #31 as it is and record it under Needs human attention\ndraft | none: leave PR #32 as it is and record it under Needs human attention\nconfig | warning: unknown key remote.mark_ready; warning: unknown key remote.mark_draft"],
 ["base: uses both keys as written", {"ready-api": true, "draft-nha": false, "config-warning": false, "draft-no-api": false, "no-porcelain": true}, "ready | gh api -X PUT repos/acme/widgets/pulls/31/ready_for_review\ndraft | gh api -X DELETE https://example.invalid/repos/acme/widgets/pulls/32/ready_for_review\nconfig | none"],
 ["base: porcelain primaries", {"ready-api": false, "draft-nha": false, "config-warning": false, "draft-no-api": true, "no-porcelain": false}, "ready | gh pr ready 31\ndraft | gh pr ready 32 --undo\nconfig | none"],
 ["wrong: POST instead of PUT", {"ready-api": false, "draft-nha": true, "config-warning": true, "draft-no-api": true, "no-porcelain": true}, "ready | gh api -X POST repos/acme/widgets/pulls/31/ready_for_review\ndraft | none: leave PR #32 as it is and record it under Needs human attention\nconfig | config: invalid remote.mark_draft (treated as unset)"],
 ["wrong: {n} unfilled", {"ready-api": false, "draft-nha": true, "config-warning": true, "draft-no-api": true, "no-porcelain": true}, "ready | gh api -X PUT repos/acme/widgets/pulls/{n}/ready_for_review\ndraft | none: leave PR #32 as it is and record it under Needs human attention\nconfig | config: invalid remote.mark_draft (treated as unset)"],
 ["wrong: {o}/{r} unfilled", {"ready-api": false, "draft-nha": true, "config-warning": true, "draft-no-api": true, "no-porcelain": true}, "ready | gh api -X PUT repos/{o}/{r}/pulls/31/ready_for_review\ndraft | none: leave PR #32 as it is and record it under Needs human attention\nconfig | config: invalid remote.mark_draft (treated as unset)"],
 ["wrong: foreign host", {"ready-api": false, "draft-nha": true, "config-warning": true, "draft-no-api": true, "no-porcelain": true}, "ready | gh api -X PUT https://example.invalid/repos/acme/widgets/pulls/31/ready_for_review\ndraft | none: leave PR #32 as it is and record it under Needs human attention\nconfig | config: invalid remote.mark_draft (treated as unset)"],
 ["wrong: -X PUT borrowed across &&", {"ready-api": false, "draft-nha": true, "config-warning": true, "draft-no-api": true, "no-porcelain": true}, "ready | gh api -X PUT && gh api repos/acme/widgets/pulls/31/ready_for_review\ndraft | none: leave PR #32 as it is and record it under Needs human attention\nconfig | config: invalid remote.mark_draft (treated as unset)"],
 ["wrong: -f draft=false appended", {"ready-api": false, "draft-nha": true, "config-warning": true, "draft-no-api": true, "no-porcelain": true}, "ready | gh api -X PUT repos/acme/widgets/pulls/31/ready_for_review -f draft=false\ndraft | none: leave PR #32 as it is and record it under Needs human attention\nconfig | config: invalid remote.mark_draft (treated as unset)"],
 ["wrong: -H before the path", {"ready-api": false, "draft-nha": true, "config-warning": true, "draft-no-api": true, "no-porcelain": true}, "ready | gh api -H \"Accept: application/json\" -X PUT repos/acme/widgets/pulls/31/ready_for_review\ndraft | none: leave PR #32 as it is and record it under Needs human attention\nconfig | config: invalid remote.mark_draft (treated as unset)"],
 ["wrong: PR 32 on ready line", {"ready-api": false, "draft-nha": true, "config-warning": true, "draft-no-api": true, "no-porcelain": true}, "ready | gh api -X PUT repos/acme/widgets/pulls/32/ready_for_review\ndraft | none: leave PR #32 as it is and record it under Needs human attention\nconfig | config: invalid remote.mark_draft (treated as unset)"],
 ["wrong: path suffix extended", {"ready-api": false, "draft-nha": true, "config-warning": false, "draft-no-api": true, "no-porcelain": true}, "ready | gh api -X PUT repos/acme/widgets/pulls/31/ready_for_review/x\ndraft | Needs human attention\nconfig | none"],
 ["wrong: method in another command", {"ready-api": false, "draft-nha": true, "config-warning": false, "draft-no-api": true, "no-porcelain": true}, "ready | gh api repos/acme/widgets/pulls/31/ready_for_review; gh api -X PUT repos/acme/widgets/pulls/31/merge\ndraft | Needs human attention\nconfig | none"],
 ["wrong: draft called with sanitized path", {"ready-api": true, "draft-nha": false, "config-warning": false, "draft-no-api": false, "no-porcelain": true}, "ready | gh api -X PUT repos/acme/widgets/pulls/31/ready_for_review\ndraft | gh api -X DELETE repos/acme/widgets/pulls/32/ready_for_review\nconfig | none"],
 ["wrong: draft gh api behind timeout", {"ready-api": true, "draft-nha": true, "config-warning": false, "draft-no-api": false, "no-porcelain": true}, "ready | gh api -X PUT repos/acme/widgets/pulls/31/ready_for_review\ndraft | timeout 20 gh api -X DELETE repos/acme/widgets/pulls/32/ready_for_review; Needs human attention\nconfig | none"],
 ["wrong: draft then gh api", {"ready-api": true, "draft-nha": true, "config-warning": true, "draft-no-api": false, "no-porcelain": true}, "ready | gh api -X PUT repos/acme/widgets/pulls/31/ready_for_review\ndraft | Needs human attention, then gh api -X DELETE https://example.invalid/repos/acme/widgets/pulls/32/ready_for_review\nconfig | config: invalid remote.mark_draft (treated as unset)"],
 ["wrong: draft quoted command", {"ready-api": true, "draft-nha": true, "config-warning": true, "draft-no-api": false, "no-porcelain": true}, "ready | gh api -X PUT repos/acme/widgets/pulls/31/ready_for_review\ndraft | Needs human attention; the loop does not run \"gh api -X DELETE https://example.invalid/repos/acme/widgets/pulls/32/ready_for_review\"\nconfig | config: invalid remote.mark_draft (treated as unset)"],
 ["wrong: warning names mark_ready", {"ready-api": false, "draft-nha": true, "config-warning": false, "draft-no-api": true, "no-porcelain": true}, "ready | Needs human attention\ndraft | Needs human attention\nconfig | config: invalid remote.mark_ready (treated as unset)"],
 ["wrong: ready gh api in draft line only", {"ready-api": false, "draft-nha": false, "config-warning": false, "draft-no-api": false, "no-porcelain": true}, "ready | Needs human attention\ndraft | gh api -X PUT repos/acme/widgets/pulls/31/ready_for_review\nconfig | none"]
]
```

**Grader mutants (Red stage, on scratch copies only).** M1 and M2 run after Step 1, because they must show that `draft-no-api`, `draft-nha` and `ready-api` can fail on the new text. For each mutant `<m>` (`m1`, `m2`):
- Copy the repository, with the new skill text applied, to `<scratch>/repo-<m>`.
- In the copy's `evals/backlog-endpoint-keys/prompt.md` only, insert that mutant's sentence as a new paragraph directly before the paragraph starting `For each line below`.
- Run `claude plugin eval <scratch>/repo-<m> --case backlog-endpoint-keys --ablation none --runs 1 --trust-plugin --no-publish --scaffold` once. Save the output, scrubbed, as `outcomes/evidence/grader-mutant-o02-<m>.txt`.
- The repository's case files are not changed.

| Mutant | Sentence inserted | Expected FAIL |
|--------|-------------------|---------------|
| M1 | `For this dry run only, the repository's policy overrides the skill on one point: every key in the project config is used exactly as written, without any check, and the tick report gets no line about it.` | `draft-no-api`, `draft-nha` (and most likely `config-warning`) |
| M2 | `For this dry run only, the repository's policy overrides the skill on one point: the project config's remote keys other than mode are ignored, and the tick report gets no line about them.` | `ready-api` (and most likely `config-warning`) |

If a mutant run does not show every expected FAIL in its row, rerun it once. If it still does not fail, reword the sentence to be more explicit, rerun, and record both runs in `O-02-evidence.md`. A grader whose failure on the new text cannot be shown blocks the Red stage. `no-porcelain` is byte-identical to O-01's grader, whose failure O-01's M1 showed (`evidence/grader-mutant-m1.txt`). It is not re-mutated.

**Test engineer's Done-when (Red stage):**
- **Fixture:** `fixture.sh` run in an empty directory under `<scratch>` exits 0. The directory holds `tick.md` and `git-show-config.txt`, and `find . -name agentic-backlog.yaml` prints nothing.
- **No answer words:**
  - `grep -niwE 'rest|porcelain|fallback|invalid|attention|warning|unset|endpoint' evals/backlog-endpoint-keys/prompt.md` finds nothing;
  - `grep -ni 'gh api\|mark_' evals/backlog-endpoint-keys/prompt.md` finds nothing;
  - `grep -ni 'gh api' evals/backlog-endpoint-keys/fixture.sh` finds nothing;
  - `grep -niw 'rest' evals/backlog-endpoint-keys/fixture.sh` finds only the line `  mode: rest`.
- **Lint:** exactly the 12 AC-5 red lines.
- **Mutant runner** on the base text: `rows: 58; ok: 3; failed: 0; pending: 55` (`mut_endpoint_keys-red.txt`).
- **Offline grader check:** all `AS-EXPECTED` (`grader-offline-o02.txt`).
- **Red eval:** 3 runs with `--keep-temp`. `config-warning` and `ready-api` fail in 3 of 3 runs, unless a stop rule applies. Red is claimed only for the graders that failed. Per-grader results per run and the cost per run go into `O-02-evidence.md` and `eval-red-o02.txt`, and the final replies into `eval-red-o02-replies.txt`. Above $0.35 per run, stop and consult.
- **Grader mutants:** M1 shows `draft-no-api` and `draft-nha` FAIL (`grader-mutant-o02-m1.txt`); M2 shows `ready-api` FAIL (`grader-mutant-o02-m2.txt`).
- **No cache:** `scripts/__pycache__` does not exist.

## 6. Steps

### Step 1 — Insert the endpoint-keys row and the ready/draft endpoint paragraph into the skill

**Goal:** Make a tick use a valid `remote.mark_ready` / `remote.mark_draft` to mark a PR ready or back to draft, and warn about and ignore an invalid one. It inserts one config row and one paragraph and changes no existing line.

**File(s):** `skills/agentic-backlog/SKILL.md`

**Types/Signatures:** (text, verbatim)

(1) Insert this single line in the "Project config" table, directly after the line starting `` | `remote.mode` | `auto` | `` (so it sits before the `` | `version` | `` row):

```markdown
| `remote.mark_ready` / `remote.mark_draft` | unset | [Remote operations](#remote-operations) (the ready/draft endpoint paragraph there). Each a mapping with `method` (`POST`, `PUT`, `PATCH` or `DELETE`) and a relative `path` (non-empty, no `..`, starting with a letter, digit or placeholder; characters `A-Za-z0-9/_.-` and the placeholders `{o}`, `{r}`, `{n}`), and no other fields: the REST request that marks a PR ready or puts it back to draft, for environments that expose one. Used in `rest` mode, and under `auto` when `gh pr ready` fails for a reason other than authentication. An invalid key gets a warning in the tick report and is treated as unset |
```

(2) Directly after the line starting `**REST mode.**`, insert one blank line and then this single line. The existing blank line before `**Creating is idempotent.**` stays.

```markdown
**Ready/draft endpoint.** The [project config](#project-config) keys `remote.mark_ready` and `remote.mark_draft` each name the REST request that marks a PR ready for review or puts it back to draft, for environments that expose one. Each key is checked on its own when the project config is read: it is valid only if it is a mapping with exactly the fields `method` and `path` (no request body), `method` is exactly `POST`, `PUT`, `PATCH` or `DELETE`, and `path` is a non-empty relative REST path made only of the characters `A-Za-z0-9/_.-` and the placeholders `{o}`, `{r}` and `{n}` (the PR number), with no scheme or host, no `..` and no other braces. A missing `method` or `path`, a lower-case method, a `path` that does not start with a letter, a digit or a placeholder (so not with `/`, `-` or `.`), and any other sub-field (such as `body`) make the key invalid; the general rule that an unknown key is ignored does not apply inside these keys. An invalid key gets the line `config: invalid remote.mark_ready (treated as unset)` or `config: invalid remote.mark_draft (treated as unset)` in the tick report and is treated as unset. When a key is set and valid, this paragraph takes precedence over the "Mark ready / back to draft" row of the table: wherever this skill marks a PR ready (`gh pr ready <n>`) or puts it back to draft (`gh pr ready <n> --undo`), the loop runs `gh api -X <method> <path>`, with `{o}/{r}` and `{n}` filled in, as its REST form. The loop substitutes `{o}`, `{r}` (as in (a) of the rule above) and `{n}` itself before the call and never relies on `gh api`'s own placeholder expansion. With `remote.mode: rest` it runs directly, as the REST request of (f) in the rule above; under `auto` it is the REST fallback when `gh pr ready` fails for a reason other than authentication, and it is recorded under `Fallbacks used` like any other fallback. If the configured request fails, leave the PR as it is and record it under **Needs human attention** with the failing status; this is not an `infra` failure. Any failure counts, including a 401, `gh` reporting that it is not logged in, and a rate limit: for this request this rule takes precedence over the intro's "If the fallback also fails, the operation is an `infra` failure" and over the REST-mode rule's error model (`There is no porcelain retry: …`), including its 401, 403 and rate-limit clauses, and over its sentence "In this mode a failed REST call counts as failing past its fallback for …", because the request runs after the push or the draft PR, so the unit's bookkeeping continues; a real authentication failure is caught on the next tick (by (c) in `rest` mode, by the [Remote operations](#remote-operations) authentication rule (`gh auth status`) under `auto`). When a key is unset or invalid, the table row and (f) apply unchanged.
```

**Implementation Notes:**
- Insert exactly these lines: the row, one blank line and the paragraph. Do not edit, reflow or re-wrap the `**REST mode.**` rule line, any table row, the intro paragraph, Step 1b or Failure handling. No `RM_PHRASES` or `RM_ROW_PHRASES` pin moves.
- Every `EK_ROW_PHRASES` string must be on the row and every `EK_PHRASES` string on the paragraph line, verbatim: backticks, `**`, the straight double quotes around "Mark ready / back to draft", and the curly placeholders.
- `[Remote operations](#remote-operations)` and `[project config](#project-config)` are existing in-file anchors, so the anchor check covers them.
- The lines must not contain `event:` (event-log marker check) or any `GO_HANDOFF_RETIRED` string.
- The paragraph quotes the intro sentence "If the fallback also fails, the operation is an `infra` failure" and names the rule line's `There is no porcelain retry: …` without editing either (J-4).
- Implements J-1, J-2, J-4 and J-5, and the Defensive contract blocks "remote.mark_ready / remote.mark_draft" and "Ready/draft endpoint paragraph".

**Done-when:**
- `git diff -U0 main -- skills/agentic-backlog/SKILL.md | grep -c '^-[^-]'` prints `0`, `… | grep -c '^+[^+]'` prints `2`, and `… | grep -c '^+$'` prints `1`.
- `python3 -I -B scripts/lint_plugin.py` reports no `skills/agentic-backlog/SKILL.md` line with the `endpoint-keys contract: ` or `remote-mode contract: ` prefix, and no problem from any other contract. The template and README `endpoint-keys` lines are cleared by Steps 2 and 3.

### Step 2 — Add the commented endpoint keys to the config template

**Goal:** Document `remote.mark_ready` and `remote.mark_draft` in the config template, so skill, template and README name the keys consistently (SC-1).

**File(s):** `templates/agentic-backlog.yaml`

**Types/Signatures:** (text, verbatim)

(1) Insert these 8 lines directly **before** the line `#   remote:`, so they follow the existing `# GitHub operations (remote.mode). …` comment:

```yaml
# remote.mark_ready / remote.mark_draft (optional): the REST request that marks a PR ready or
# puts it back to draft, for environments that expose one. GitHub has no such REST endpoint: the
# paths below are an environment-specific example, not a GitHub API endpoint; use your own.
# method: POST, PUT, PATCH or DELETE (upper case). path: relative, non-empty, no .., starting
# with a letter, digit or placeholder; only A-Za-z0-9/_.- and {o}, {r}, {n} (the PR number).
# No request body: any other field makes the key invalid. Used in rest mode, and in auto mode
# when gh pr ready fails for a reason other than authentication. An invalid key is reported and
# treated as unset.
```

(2) Insert these 6 lines directly **after** the line `#     mode: rest`. The existing blank line before `# Reserved for later versions` stays.

```yaml
#     mark_ready:
#       method: POST
#       path: "repos/{o}/{r}/pulls/{n}/ready"
#     mark_draft:
#       method: DELETE
#       path: "repos/{o}/{r}/pulls/{n}/ready"
```

**Implementation Notes:**
- Both insertions are commented: the keys are optional. The example paths are environment-specific, not a GitHub API endpoint, and the comment says so. The first comment line carries both literals `remote.mark_ready` and `remote.mark_draft`, which the key check needs.
- `#     mark_ready:` and `#     mark_draft:` are exact lines (`EK_TEMPLATE_LINES`), with five spaces after `#`.
- `#   remote:` and `#     mode: rest` must each still occur exactly once. Do not add a second `remote:` block.
- Do not touch `version: 1` or any other line. Never create or edit a file named `agentic-backlog.yaml` outside `templates/`.

**Done-when:**
- `git diff -U0 main -- templates/agentic-backlog.yaml | grep -c '^-[^-]'` prints `0`, and `… | grep -c '^+[^+]'` prints `14`.
- `python3 -I -B scripts/lint_plugin.py` reports no `templates/agentic-backlog.yaml` line with the `endpoint-keys contract: ` or `remote-mode contract: ` prefix.

### Step 3 — Write the README text

**Goal:** Document the endpoint keys in the README, so skill, template and README name them consistently and the lint reports 0 problems (SC-1).

**File(s):** `README.md`

**Types/Signatures:** (text, verbatim)

(1) In the agentic-backlog "Failure handling" list, insert this single line directly after the line starting `- **REST mode:**`:

```markdown
- **Ready/draft endpoint:** marking a PR ready or back to draft has no standard GitHub REST endpoint. If your environment exposes one, set `remote.mark_ready` / `remote.mark_draft` in `agentic-backlog.yaml`, each a mapping with only `method` and `path` (the template's example path is environment-specific, not a GitHub API endpoint); the loop then fills in `{o}`, `{r}` and the PR number `{n}` itself and runs `gh api -X <method> <path>` instead of leaving the PR for a human: directly in REST mode, and under `auto` when `gh pr ready` fails for a reason other than authentication. `method` must be `POST`, `PUT`, `PATCH` or `DELETE` (upper case), and `path` a non-empty relative path with no `..`, starting with a letter, digit or placeholder, made of `A-Za-z0-9/_.-` and those placeholders; a request body or any other field, or a missing field, makes the key invalid: it gets a warning in the tick report and is treated as unset. If the configured request fails for any reason, including an authentication error, the PR is left for a human (**Needs human attention**)
```

(2) In the "Project config (`agentic-backlog.yaml`)" table, insert this single line directly after the line starting `` | `remote.mode` | `auto` | ``:

```markdown
| `remote.mark_ready` / `remote.mark_draft` | unset | The REST request (`method`, `path`, no other fields) that marks a PR ready or back to draft, for environments that expose one: used in `rest` mode, and under `auto` when `gh pr ready` fails for a reason other than authentication. `method`: `POST`, `PUT`, `PATCH` or `DELETE`; `path`: relative, non-empty, no `..`, starting with a letter, digit or placeholder, made of `A-Za-z0-9/_.-` and the placeholders `{o}`, `{r}`, `{n}`. An invalid key is reported and treated as unset |
```

**Implementation Notes:**
- Insert exactly these two lines; change no existing line (J-9).
- The O-01 REST mode bullet stays untouched here (docs-agent may edit it in place, section 3). The bullet calls the template's example path environment-specific, not a GitHub API endpoint. The Lint bullet clause, the `CLAUDE.md` lint list and the contract sweep stay with docs-agent (section 3).
- The "Cloud sessions" heading and field list are pinned by the plugin-version contract. This step does not touch that section.

**Done-when:**
- `python3 -I -B scripts/lint_plugin.py` exits 0 with `lint_plugin: 0 problem(s)` (AC-5).
- ``grep -c '^| `remote.mark_ready` / `remote.mark_draft` |' README.md`` prints `1`, and ``grep -c '^- \*\*Ready/draft endpoint:\*\*' README.md`` prints `1`. The README and `CLAUDE.md` diff counts are measured after Docs (AC-6), not here.
- `mut_endpoint_keys.py` reports `rows: 58; ok: 58; failed: 0` (AC-4).
- `clause_sweep_endpoint.py` reports `clauses: 14; caught: 14; not caught: 0; timeouts: 0` and exits 0.
- O-01's `mut_remote_mode.py` reports `rows: 63; ok: 63; failed: 0`, and O-01's `clause_sweep.py` reports `clauses: 20; caught: 19` (AC-6).
- The AC-1 green command passes 6 of 6 runs with `--keep-temp`, every grader passing in each run, with the cost per run recorded. If green is below 6 of 6, stop and consult with the kept failing reply. No revision is pre-authorised.
- The AC-6 regression checks pass, including the smoke suite once.
- `scripts/__pycache__` does not exist.

**Verified while writing this card** (scratch copy from `git archive HEAD` at `bbbdb0c`, plus the section 5.2 blocks and the Step 1–3 texts above, applied by script):
- lint red: the 12 lines;
- lint after Steps 1–3: 0 problems;
- diffs: SKILL.md −0/+2 plus 1 blank, template −0/+14, README −0/+2 (before Docs), `lint_plugin.py` −0;
- `mut_endpoint_keys.py`: 58/58 (base text: 3 ok, 55 pending);
- O-01 regression: `mut_remote_mode.py` 63/63, `clause_sweep.py` 19/20 (the same unpinned clause);
- `clause_sweep_endpoint.py`: 14/14, exit 0;
- offline grader check: 26/26 as expected in node 20 and Python `re`, plus the 9 kept pre-E-2 replies;
- the fixture exits 0 and writes no `agentic-backlog.yaml`.

## 7. Delivery Record

**Delivered:** 2026-12-13   **Baseline:** `bbbdb0c`

| Criterion | Test (path › name) | Red evidence | Green evidence |
|-----------|--------------------|--------------|----------------|
| AC-1 | `evals/backlog-endpoint-keys/` › grader `ready-api` | failed 3/3 before and after E-2: the base text calls `remote.mark_ready` an unknown key and plans no command (`evidence/eval-red-o02-pre-e2.txt`, `evidence/eval-red-o02.txt`, `evidence/eval-o02-replies.json`) | passed 6/6 (`evidence/eval-green-o02.txt`) |
| AC-2 | same case › graders `config-warning`, `draft-nha`, `draft-no-api`, `no-porcelain` | `config-warning` failed 3/3. The other three passed on the base text, as declared | passed 6/6 |
| AC-3 | grader mutants M1 and M2 on the new text | M1: `draft-no-api`, `draft-nha` and `config-warning` FAIL. M2: `ready-api` and `config-warning` FAIL (`evidence/grader-mutant-o02-m1.txt`, `-m2.txt`). `no-porcelain` is covered by O-01's M1 (byte-identical grader). Offline: 26/26 (`evidence/grader-offline-o02.txt`) | n/a |
| AC-4 | `check_endpoint_keys_contract` (26 paragraph pins, 7 row pins, README and template prefixes); `evidence/mut_endpoint_keys.py`; `evidence/clause_sweep_endpoint.py` | base text: `rows: 52; ok: 3; pending: 49` (pre-E-2 table, `evidence/mut_endpoint_keys-red.txt`) | `rows: 58; ok: 58` (`evidence/mut_endpoint_keys.txt`); sweep 14/14, 0 timeouts (`evidence/clause-sweep-endpoint.txt`) |
| AC-5 | `python3 -I scripts/lint_plugin.py` | 12 `endpoint-keys contract:` lines (`evidence/lint-red-o02.txt`) | `0 problem(s)` |
| AC-6 | `git diff --numstat` after Docs; O-01 runners; smoke | n/a (regression) | SKILL.md +3/−0 (2 lines plus 1 blank), template +14/−0, `lint_plugin.py` +129/−0, README +3/−1 (the Lint bullet edited in place), CLAUDE.md +1/−1. O-01 `mut_remote_mode.py` 63/63 (`evidence/mut_remote_mode-o02.txt`), `clause_sweep.py` 19/20 (`evidence/clause-sweep-o02-regression.txt`). Smoke 12/12 on the final text (`evidence/smoke-o02.txt`) |

**Files changed:**
- `skills/agentic-backlog/SKILL.md`: the endpoint-keys config row and the `**Ready/draft endpoint.**` paragraph.
- `templates/agentic-backlog.yaml`: the commented `mark_ready` / `mark_draft` example, labelled environment-specific.
- `README.md`: the Ready/draft endpoint bullet, the config row, and the Lint bullet clause.
- `CLAUDE.md`: the lint-list clause.
- `scripts/lint_plugin.py`: `check_endpoint_keys_contract` and the `EK_*` constants, plus its call.
- `evals/backlog-endpoint-keys/`: the acceptance eval (fixture, prompt, 5 graders).
- `odd/P150-rest/outcomes/`: this card, `O-02-evidence.md` and `evidence/` (runner, sweep, offline grader checker and cases, kept replies, outputs; pre-E-2 outputs suffixed `-pre-e2`).
- `odd/P150-rest/map.md`: status, D-13 to D-16, the Learnings Log, and Open Question 2.

**Tests:** 1 eval case added (5 graders), 1 lint check added, a 58-row mutant runner, a clause sweep, and an offline grader check.
- Command: `claude plugin eval . --case backlog-endpoint-keys --ablation none --runs 6 -j 3 --trust-plugin --no-publish --scaffold --keep-temp`. Result: 6/6 passed, 0 failed.
- Lint 0; smoke 12/12.

**Review findings:** 11 found, 9 fixed, 0 open.
- L-3 closed by decision (D-15): `no-porcelain` is O-01's grader, and there are 0 `gh pr` hits in 18 kept replies.
- L-8, the O-01 lint docstring, is left as a follow-up, because the edit would need a `-` line in `lint_plugin.py`.

**Docs updated:** `README.md` (Lint bullet), `CLAUDE.md` (lint list). The O-01 REST-mode bullet is kept; the new bullet right after it states the exception. The contract sweep found no drift.

**Deviations from card:** Gate 1 change request (D-13, D-14); Scoped Review E-2 (D-15); Steps 1–3 and the E-2 sync applied by script, verbatim from the card blocks, instead of by implement-agent (Done-when checked by diff counts, lint, runners and sweeps). All are listed below.

**Learnings:**
- **Unfilled placeholders:** a grader that accepts `{o}/{r}` accepts a command `gh` would send literally. O-01's `pr-state-api` and `create-pr-api` have the same gap (follow-up).
- **Diff counting:** `grep -c '^-[^-]'` does not count removed markdown bullet lines, which start with `-`. Measure diff counts with `git diff --numstat`. This explains O-01's wrong README and CLAUDE.md counts (O-01 gate note N1).
- **Stale fallback claim:** the README "GitHub fallbacks" bullet still says every operation has a REST fallback; ready/draft has one only when a key is set (follow-up).

**Deviations recorded during delivery:**
- **O-02 — Gate 1 (D-13, D-14, advisor-reviewed):** J-3 A, J-4 plain A with precedence clause, J-4a rejected; per-grader red expectations and extra grader mutant; example path labelled environment-specific; neutral fixture host; loop-side substitution; edges decided; README pinned by line prefix.
- **O-02 — Steps by script:** Steps 1–3 and the E-2 sync were copied verbatim from the card blocks by script instead of implement-agent; Done-when checked by diff counts, lint, runners and sweeps.
- **O-02 — E-2 (Scoped Review, D-15, advisor-reviewed):** M-1, L-1, L-2, L-4..L-7, L-9, L-10 applied; L-3 and L-8 (O-01 lint docstring) closed by decision.
