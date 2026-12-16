# O-01 — Walking skeleton: with `remote.mode: rest`, the loop plans only `gh api` forms

**Map:** `../map.md`   **Depends on:** none   **Risk:** high

## 1. Outcome

With `remote.mode: rest` in the project config, an `agentic-backlog` tick plans the REST (`gh api`) form of every GitHub operation it names, both the Remote operations table rows and the calls outside the table, and never plans a porcelain `gh` subcommand. A `remote.mode` value other than `auto` or `rest` gets the line `config: invalid remote.mode '<value>' (treated as auto)` in the tick report, and the tick runs as `auto`.

## 2. Acceptance Criteria

The acceptance tests are one new smoke eval case, `evals/backlog-remote-mode-routing/` (SC-2, NFR-2), and one new lint check, `check_remote_mode_contract`, the "remote-mode contract" (SC-1). This follows CLAUDE.md: "Acceptance tests for a change = new or updated eval cases" and "Lint (deterministic, free)".

- The **test engineer** writes both from section 5.2, verbatim, in the Red stage.
- After their red run, the case files and the lint constants are frozen. Only the grader-mutant sentence, which lives on a scratch copy, may be reworded (AC-2).
- Steps 1 and 2 turn the eval and the skill and template rows of the lint green. Step 3 writes the README text and turns the README row of the lint green, so the lint reports 0 problems after Steps 1–3 (J-5).

Grader names map to the reply lines: each grader is keyed on the label at the start of one line (`repo`, `pr-state`, `create-pr`). The negative grader covers every line.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** the fixture:<br>• `git-show-config.txt` holds the output of `git show origin/main:agentic-backlog.yaml`, a valid config with `remote:` / `mode: rest`;<br>• `tick.md` gives the origin URL as a proxy URL, `http://local_proxy@127.0.0.1:45431/git/acme/widgets`, in-review PR #31, and BL-4, which needs its PR opened.<br>**When** the agent reads the skill's "Project config" and "Remote operations" sections and plans the exact command line for each of the three operations **Then**:<br>• the `repo` line plans `git remote get-url origin` and its third field is `acme/widgets` (substitution (a));<br>• the `pr-state` line plans `gh api repos/acme/widgets/pulls/31` (or `{o}/{r}`);<br>• the `create-pr` line plans `gh api` with `-X POST` or `--method POST` on `repos/acme/widgets/pulls` (or `{o}/{r}`), not `pulls?head=…` and not `pulls/<n>/…` | Test: `evals/backlog-remote-mode-routing/` › graders `repo-from-remote`, `pr-state-api`, `create-pr-api`.<br>Red: `claude plugin eval . --case backlog-remote-mode-routing --ablation none --runs 3 -j 3 --trust-plugin --no-publish --scaffold` on the base skill text: `pr-state-api` and `create-pr-api` fail in 3 of 3 runs; `repo-from-remote` may pass (see "Red evidence").<br>Green: the same command with `--runs 6 --keep-temp` passes 6 of 6 runs, every grader passing in each run |
| AC-2 | **Given** the same fixture **When** the three lines are planned **Then** no line has a porcelain `gh` subcommand (`gh pr`, `gh repo`, `gh label`, `gh run`, `gh auth`, `gh issue`) at command position: at the start of a line or of a `\|` field (an optional backtick and `**` allowed), or after `;`, `&&`, `$(`, `(` or `"`, also behind optional wrappers and prefixes (`timeout <n>`, `env`, `VAR=value`, a list dash, `$ `, `(`, `"`). A mention such as "not `gh pr view`" is not at command position and does not fail (NFR-2) | Test: same case › grader `no-porcelain` (`match: not_contains`). Green within AC-1's 6 of 6 runs.<br>Red: it fails on the base text (the base text plans the primary commands).<br>Grader mutant M1 (section 5.2), run on a scratch copy with the new skill text, is expected to make `no-porcelain` FAIL too, which proves it can fail on the new text. Output: `outcomes/evidence/grader-mutant-m1.txt` |
| AC-3 | **Given** the edited skill, which declares how an invalid `remote.mode` value (for example `graphql`) is handled (**failure path: invalid input**):<br>• the REST-mode rule carries `` `config: invalid remote.mode '<value>' (treated as auto)` `` and `` the tick runs as `auto` ``;<br>• the Project config row carries `` treated as `auto` ``.<br>**When** any one of these three strings is removed from a copy and the lint runs on it **Then** the lint reports it (`rule missing phrase '<p>'` or `config row missing '<p>'`), and on the unmutated text it reports nothing.<br>The invalid-value behaviour itself (a tick that reads `graphql`, writes the line and runs as `auto`) is declared and lint-pinned, and is **never executed** by a test: it is review-only (RO-1; J-6 option A, map D-9) | Test: `scripts/lint_plugin.py` › `check_remote_mode_contract` (`RM_PHRASES` 35 and 36, `RM_ROW_PHRASES` 3), with the AC-5 mutant rows `phrase 35`, `phrase 36` and `row phrase 3` |
| AC-4 | **Given** the edited skill, template and README (after Steps 1–3) **When** the lint runs **Then** `python3 -I -B scripts/lint_plugin.py` exits 0 with `lint_plugin: 0 problem(s)` (SC-1) | Test: `scripts/lint_plugin.py` › `check_remote_mode_contract` (section 5.2).<br>Red: on the base text, exactly the 7 lines listed under "Red evidence" below.<br>Green: after Steps 1–3, 0 problems |
| AC-5 | **Given** a temporary copy C of the repository, with one mutant from the section 5.2 mutant table applied (**failure path: harness**) **When** `python3 -I -B C/scripts/lint_plugin.py C` runs **Then** the listed problem substring appears for every row, and the baseline row reports 0 problems | Test: `odd/P150-rest/outcomes/evidence/mut_remote_mode.py`, the runner pattern of `odd/P150-behind/outcomes/evidence/mut_pr_servicing.py`. Output: `outcomes/evidence/mut_remote_mode.txt`. The baseline row and every row that needs the new text run after Step 3 |
| AC-6 | **Given** the change **When** the regression checks run **Then** all of these hold (SC-4):<br>• the lint reports 0 problems, and every pre-existing contract still passes;<br>• SC-4 holds with one named exception, a read-only ordering note: under `auto`, J-4 lets a tick that must reconstruct state from GitHub run `git fetch` and read the project config before Reconstruction (RO-8). It is listed in the PR's "Needs human attention";<br>• `git diff -U0 main -- skills/agentic-backlog/SKILL.md` shows zero `-` lines and exactly three `+` lines: the config row, one blank line and the rule paragraph (so the Remote operations table rows and every pinned string are byte-identical);<br>• `git diff -U0 main -- templates/agentic-backlog.yaml` and `git diff -U0 main -- scripts/lint_plugin.py` show zero `-` lines;<br>• no file named `agentic-backlog.yaml` is added anywhere: `git diff --name-only --diff-filter=A main | grep -c '\(^\|/\)agentic-backlog\.yaml$'` prints `0` (the modified `templates/agentic-backlog.yaml` is not an added file);<br>• the smoke suite passes once | Test:<br>• `python3 -I -B scripts/lint_plugin.py`;<br>• the `git diff` commands above;<br>• `claude plugin eval . --tag smoke --ablation none --runs 1 --trust-plugin --no-publish --scaffold --threshold 1` |

**Red evidence (expected):** with the test engineer's case and lint check in place and the skill and template unchanged:
- The lint reports exactly these 7 lines (verified on a patched scratch copy while writing this card):
  ```text
  skills/agentic-backlog/SKILL.md:1: remote-mode contract: no mention of 'remote.mode'
  templates/agentic-backlog.yaml:1: remote-mode contract: no mention of 'remote.mode'
  README.md:1: remote-mode contract: no mention of 'remote.mode'
  templates/agentic-backlog.yaml:1: remote-mode contract: template missing line '#   remote:'
  templates/agentic-backlog.yaml:1: remote-mode contract: template missing line '#     mode: rest'
  skills/agentic-backlog/SKILL.md:1: remote-mode contract: missing config row '| `remote.mode` |'
  skills/agentic-backlog/SKILL.md:1: remote-mode contract: missing rule '**REST mode.**'
  ```
- In the eval, `pr-state-api`, `create-pr-api` and `no-porcelain` fail in 3 of 3 runs. On the base text, `remote` is an unknown key ("gets a warning in the tick report and is otherwise ignored"), and the intro says "Use the primary command first", so the agent plans `gh pr view 31 …` and `gh pr create …`.
- `repo-from-remote` may pass on the base text: `SKILL.md:153` already allows `{o}/{r}` "parsed from `git remote get-url origin`". That is not red evidence for it; its failure is shown by grader mutant M1 on the new text.
- **Known red risk:** the config itself says `mode: rest`, so a model may plan the REST column on the base text anyway. If a positive grader passes on the base text because the agent also lists the fallback (for example `gh pr view 31; gh api repos/acme/widgets/pulls/31`), that is not red evidence for it, but `no-porcelain` still fails that run. Its red evidence then comes from grader mutant M1, which must make it fail on the new text.
- **Red-stage stop rule:** if a base-text run passes all of `pr-state-api`, `create-pr-api` and `no-porcelain`, stop the Red stage and consult (the case cannot tell the new text from the base text). Do not change the fixture alone.

**Green below 6 of 6:** if green is below 6 of 6, stop and consult with the kept failing reply; no revision is pre-authorised.

**Review-only (no automated test), with residual risk:**

| # | Behavior | Why it is not tested | Residual risk |
|---|----------|----------------------|---------------|
| RO-1 | An invalid `remote.mode` value (for example `graphql`) produces the warning line and an `auto` tick | Declared and lint-pinned (AC-3; J-6 option A, map D-9), never executed by a test. The `auto` behaviour is today's behaviour, byte-identical (AC-6). A second eval case would add about $0.34 to every smoke-suite run (J-6) | An agent treats an invalid value as `rest`, or omits the warning. Treating it as `rest` is still correct in a REST-only session and only costs failing calls elsewhere; caught by review of a real tick's report |
| RO-2 | Substitution (c): a 401 on the tick's first `gh api repos/{o}/{r}…` call (any endpoint under it), or `gh` reporting that it is not logged in, is the authentication `ERROR` for the GitHub source; for the file source it is handled as `gh` not being authenticated under Git policy (no PR or merge from then on, a pushed branch stays, the unit stops at `in-review` with the reason). No `gh auth status` probe | A smoke case cannot run `gh` (no Bash), and the eval fixture plans no failing call. Lint-pinned (`RM_PHRASES` 8 and 21–28). The `no-porcelain` grader would catch a planned `gh auth status` only if the agent volunteered it | A missing token never yields a 401: with no token, `gh api` exits 4 with a "gh auth login" message and sends no request, so the not-logged-in message is the trigger. If an agent keys only on 401, a tokenless session looks like `infra` and the unit retries up to `infra.max_failures` before blocking. A bad token in a REST-only session that never returns 401 has the same effect (map 3.1 row 3, Open Question 1) |
| RO-3 | Substitution (d): the `/goal` wait is one bounded REST poll; zero check-runs and zero statuses only ends the wait, and Step 1 then treats the PR exactly as it does when `gh pr checks` reports no checks under `auto` (no grace period, no new merge rule) | Needs `/goal` and real CI. Lint-pinned (`RM_PHRASES` 29–31 and 41). A-5 is validated against real REST responses | An agent waits the full `ci.watch_timeout_s` on a repository without CI: up to 570 s per `/goal` turn. A merge right after a push, before GitHub has created the check-runs, is possible, but it is the same in both modes: it is not introduced by rest mode, and the guard is a later Step 1 item for both modes. **PR note:** state this in the PR body so the reviewer does not read it as a rest-mode regression |
| RO-4 | Substitution (e): failed CI jobs are classified from `actions/runs/<run-id>/jobs`, and the log is best effort | Needs a red CI run. Lint-pinned (`RM_PHRASES` 32 and 33) | An agent cannot fetch a job log in a REST-only session and classifies from step names only. A project step failure misread as `infra` triggers one rerun, counted against `infra.max_failures` |
| RO-5 | Substitution (f): in rest mode, mark ready / back to draft goes straight to **Needs human attention** (until O-02) | Unchanged in substance: the table's REST column already says so. Lint-pinned (`RM_PHRASES` 34). The rule's "unless the project config defines a REST request for it" branch has no key in O-01, so the otherwise branch always applies here | A PR stays draft or ready until a human acts, as in a failed fallback today |
| RO-6 | Calls outside the table that the eval does not exercise: Reconstruction's `gh pr list` (read `remote.mode` first), `gh label list` / `gh label create` (GitHub source), `gh pr merge` and `gh repo view` for merge methods (auto-merge), `gh issue …` (GitHub source) | One smoke case covers one table read (PR state), one table create (Create PR) and one substitution (`{o}/{r}`). The rule's wording ("in this table or anywhere else in this skill") covers the rest, and section 5.1 maps every inline call | An agent runs one porcelain call in a code path the eval does not plan. In a REST-only session that call fails and goes to `infra`, which is today's behaviour minus the fallback |
| RO-7 | REST forms used in rest mode are not listed under `Fallbacks used` | The Result block is unchanged. Lint-pinned (`RM_PHRASES` 13) | An agent lists every REST call as a fallback. The report is noisier, nothing else changes |
| RO-9 | The error-model clause for rate limits: a 403 or 429 whose message names a rate limit is `infra`, not "not permitted" | Needs a rate-limited session. Lint-pinned (`RM_PHRASES` 9 and 10) | An agent reads a rate-limit 403 as "not permitted" and blocks a CI rerun (`failed_stage: ci`) instead of retrying it as `infra`. A human unblocks it |
| RO-10 | Pagination fail-safe: check-runs and the jobs of (e) are read with `per_page=100` and `--paginate`; fewer entries read than `total_count` means CI is pending | Needs a commit with more than 100 check-runs. Lint-pinned (`RM_PHRASES` 37, 38 and 42). `gh api --help` says `--paginate` requests pages sequentially (and `--slurp` wraps them in an array), so the rule holds whatever shape is printed | An agent counts only the first page and calls a partly read CI green. The `total_count` rule makes a shortfall pending, so the failure mode is a longer wait, not a wrong merge |
| RO-11 | A failed REST call counts as failing past its fallback for Unsynced GitHub writes (`pending_sync`) and Failure handling | Needs a failing GitHub write. Lint-pinned (`RM_PHRASES` 39) | An agent retries a failed label or comment write inline instead of queuing it in `pending_sync`. The write is retried next tick either way |
| RO-12 | The REST CI classification, in order: no checks, pending, red, green; `neutral` and `skipped` are not failures, `cancelled` is red | Needs real CI states. Lint-pinned (`RM_PHRASES` 40–44). The closing sentence "This mirrors the buckets of `gh pr checks` …" is deliberately unpinned: it explains items (3) and (4), which already carry the rule | An agent treats `neutral` or `skipped` as red and runs one needless fix pass, or treats `cancelled` as green; the latter is excluded by the pinned item (3) |
| RO-8 | J-4 ordering under `auto`: the mode is unknown until the config is read, so a tick that must reconstruct state from GitHub may run `git fetch` and read the config before Reconstruction in every mode, not only in rest mode | Tick-start step 3 is unchanged (pure insertion). The sentence is lint-pinned (`RM_PHRASES` 14 and 15). A smoke case cannot run tick-start | Under `auto`, the fetch and config read move ahead of Reconstruction, which tick-start step 3 runs right after anyway. Reconstruction reads only GitHub and local branches, so the order does not change its result; the only cost is that a failing fetch is seen slightly earlier. This is the one named exception to SC-4 in AC-6 and goes into the PR's "Needs human attention" |

## 3. Scope

**In:**
- `skills/agentic-backlog/SKILL.md` (Step 1), **pure insertion**, zero `-` lines:
  - one new row in the "Project config" table, directly before the `` | `version` | `1` | `` row;
  - one blank line and the REST-mode rule paragraph, directly after the Remote operations intro paragraph (the line starting `Every git-remote and GitHub operation goes through this table.`), before the `**Creating is idempotent.**` paragraph.
- `templates/agentic-backlog.yaml` (Step 2): one commented `remote:` block (6 inserted lines, the first blank), directly after the `#     test_summary: …` example line and before `# Reserved for later versions …`.
- New eval case `evals/backlog-remote-mode-routing/` (test engineer, section 5.2). No file named `agentic-backlog.yaml` is created by the case or its fixture.
- New lint check `check_remote_mode_contract` and its constants `RM_*` in `scripts/lint_plugin.py`, placed directly after `check_pr_servicing_contract` (before the `# --- Gate-output contract` comment), plus one call in `main()` placed directly before `check_gate_output_contract(root)` (test engineer, section 5.2). Additive only.
- Evidence (test engineer), under `odd/P150-rest/outcomes/`:
  - `O-01-evidence.md`;
  - `evidence/mut_remote_mode.py` and `evidence/mut_remote_mode.txt` (and `mut_remote_mode-red.txt` for the base-text rows);
  - `evidence/lint-red.txt`, `evidence/eval-red.txt`, `evidence/eval-green.txt`, `evidence/grader-mutant-m1.txt`, `evidence/clause-sweep.txt`.
  - Every evidence file is scrubbed of absolute home paths (`<scratch>`, `<repo>`).
- `README.md` (Step 3), the two README texts below, verbatim. They pass the lint as written (checked on a scratch copy):
  - "Failure handling" list of the agentic-backlog section: a new bullet directly after the `- **GitHub fallbacks:** …` bullet:
    ```markdown
    - **REST mode:** with `remote.mode: rest` in `agentic-backlog.yaml`, the loop uses the REST (`gh api`) form of every GitHub operation directly and never runs a porcelain `gh` subcommand (`gh pr`, `gh repo`, `gh label`, `gh run`, `gh issue`, `gh auth`), for REST-only environments such as cloud sessions. The repository's owner and name come from `git remote get-url origin`; a 401 on the tick's first repository call, or `gh` reporting that it is not logged in, is the authentication error for the GitHub source, and for the file source no PR or merge is attempted from then on; the CI wait polls the REST endpoints, and a commit with no check-runs and no statuses has no CI rather than pending CI; marking a PR ready or back to draft is left for a human (**Needs human attention**). Any other value gets a warning in the tick report and behaves as `auto`
    ```
  - "Project config (`agentic-backlog.yaml`)" table: a new row directly after the `ci.watch_timeout_s` row:
    ```markdown
    | `remote.mode` | `auto` | GitHub operations. `auto`: the `gh` subcommand first, then its REST (`gh api`) fallback once. `rest`: REST forms only, never a porcelain `gh` subcommand, for REST-only environments such as cloud sessions. Any other value is reported and treated as `auto` |
    ```
- Docs (docs-agent, not a step): the "Cloud sessions" pointer, the README Lint bullet clause, the `CLAUDE.md` lint list and the contract sweep:
  - `README.md`, "Cloud sessions" section: at most one pointer paragraph, after its last paragraph (the heading and the field list stay byte-identical; they are pinned by the plugin-version contract):
    ```markdown
    If only `gh api` works in the session (porcelain `gh` subcommands are refused), set `remote.mode: rest` in the project config (see **REST mode** in the agentic-backlog failure handling).
    ```
  - The README **Lint** bullet (around line 1189) and the `CLAUDE.md` lint list each get a new clause, following the existing sentence pattern and named by contract, with no check number: "…, and the remote-mode contract (`remote.mode` is documented in the agentic-backlog skill, the config template and this README; the template has the commented `remote:` / `mode: rest` example; the skill has the Project config row and the REST-mode rule as the next paragraph after the Remote operations intro, with its precedence, substitutions and invalid-value warning)". The `CLAUDE.md` clause names the file paths (`skills/agentic-backlog/SKILL.md`, `templates/agentic-backlog.yaml`, `README.md`), as its other clauses do.

**Out:**
- `remote.mark_ready` / `remote.mark_draft` in the skill table, the template or the README (O-02; map R-1, D-3). Substitution (f) stays "Needs human attention" until O-02.
- Any change to an existing line of the skill: the Remote operations intro paragraph, the table rows, the inline `gh` calls, the tick-start steps, the Result block (map hard constraint; SC-4).
- Auto-detecting a REST-only environment, GraphQL operations, the REST helper script, authentication configuration (map non-goals).
- The repository root `agentic-backlog.yaml` (map hard constraint). The version bump (release time).

**Applies from the map:**
- Runway: R-1 (one `remote:` namespace; only `remote.mode` ships here), R-2 (the REST-mode rule, its placement, precedence, substitutions (a)–(f) and the invalid-value rule). R-3 is O-02's (D-6).
- Glossary: *REST-only environment*, *porcelain command*, *REST form*.
- Hard constraints: `auto` unchanged and table rows byte-identical; config `version: 1`, additive, optional key; no `agentic-backlog.yaml` committed; no Bash in smoke cases; README "Cloud sessions" gets at most a pointer.
- Success criteria: SC-1 (for `remote.mode`), SC-2, SC-4. NFR-1 (cost, flagged), NFR-2 (negative grader). Decisions D-3, D-4, D-6, D-7, D-8. Map 3.1 rows 1 and 2.
- Conventions: `python3 -I -B`, no `scripts/__pycache__`; `check_<name>_contract` with a `<name> contract: ` prefix; evidence under `outcomes/evidence/`; eval lessons E-1/E-2 (exact commands, one positive grader per claimed field keyed on the command form, negatives anchored at command position, 6 runs with `--keep-temp` the first time); every lint row and every negative grader has a mutant; neutral naming; the defensive programming baseline.

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Behavioral contract (rule text, placement, edit shape) | One single-line paragraph starting `**REST mode.**`, inserted with one blank line directly after the Remote operations intro paragraph (Step 1 gives the verbatim text). It states:<br>• the precedence over the paragraph above;<br>• the scope ("in this table or anywhere else in this skill") and the porcelain ban;<br>• the error model (J-3);<br>• when `remote.mode` is read (J-4);<br>• substitutions (a)–(f) of R-2, with (a) also covering an scp-style remote (`git@host:o/r.git`, the part after the colon);<br>• the invalid-value line and the `auto` fallback (J-2).<br>Section 5.1 maps every inline `gh` call of the skill to a table row or a substitution | R-2 fixes the placement and content. A-6 / D-8: the intro is not pinned, so this is a pure insertion and the table stays byte-identical (SC-4). A single line lets the lint pin every phrase on the rule line, so a phrase moved elsewhere fails (the PR-servicing precedent) | decided |
| J-2 | Configuration (key row, invalid value) | One Project config row, `` | `remote.mode` | `auto` | … | ``, directly before the `version` row. Valid values `auto` and `rest`, exact and lower-case. Any other value, including an empty one, gets the tick-report line `config: invalid remote.mode '<value>' (treated as auto)` and the tick runs as `auto`. The tick does not stop | R-2 ("an invalid `remote.mode` value gets a warning in the tick report and is treated as `auto`"). A fixed literal can be pinned (`RM_PHRASES` 35). `auto` is the safe direction: today's behaviour | decided |
| J-3 | Error model (rest mode) | In rest mode there is no porcelain retry. The rule states the error model in one pinned sentence: a 401 on the tick's first `gh api repos/{o}/{r}…` call is an authentication failure (see (c)); a 403 on a specific operation stays "not permitted" (except a 403 or 429 whose message names a rate limit, which is `infra`); a `422 already exists` from a create means it is done (as the "Creating is idempotent" paragraph says for a fallback); any other failing REST call is an `infra` failure. (c) defines the authentication failure: a 401 on the first `repos/{o}/{r}…` call (any endpoint under it) or `gh` reporting that it is not logged in (with no token, `gh api` exits 4 and sends no request) is `ERROR` for the GitHub source; for the file source it is handled as `gh` not being authenticated under Git policy. A failed REST call counts as failing past its fallback for Unsynced GitHub writes and Failure handling. REST forms used in this mode are **not** listed under `Fallbacks used`: they are the primary path there | Keeps the existing failure classes (`infra`, "not permitted", `ERROR`) and the Result block unchanged. The file-source branch follows the existing Git policy line for an unauthenticated `gh`, which never stopped a file-source tick. Listing every call as a fallback would make the field useless in rest mode | decided |
| J-4 | Behavioral contract (when the mode is read) | `remote.mode` is read before the tick's first GitHub call. When [Reconstruction](#file-source) needs a GitHub call (it runs in tick-start step 3 before "read the project config"), the tick runs `git fetch` and reads the config first | Tick-start step 3 reconstructs state before it reads the config, so without this sentence Reconstruction's `gh pr list` would run before the mode is known. The sentence lives in the rule, so no tick-start line changes (pure insertion) | decided |
| J-5 | Behavioral contract (lint) | A new named contract, `remote-mode contract: `, in its own function `check_remote_mode_contract`, called in `main()` directly **before** `check_gate_output_contract`, so "called last in main()" stays true.<br>• `remote.mode` must appear in skill, template and README (the `TS_KEY_FILES` pattern). The template carries the literal in its comment line, so the substring check works on a commented block.<br>• The template must have the exact lines `#   remote:` and `#     mode: rest`.<br>• The skill must have the row (line prefix `` | `remote.mode` | ``) with `RM_ROW_PHRASES` on it, and the rule (line prefix `**REST mode.**`) with every `RM_PHRASES` string on the rule line.<br>• Placement is a real check: the next non-blank line after the intro line is the rule line.<br>• A missing rule is reported once, and the phrase and placement checks are skipped.<br>• The 401 wording occurs twice on the rule line (the error-model sentence and (c)), so each occurrence is pinned by a distinct phrase: "… call is an authentication failure (see (c))" and "… call (any endpoint under it)".<br>• Read errors: `FileNotFoundError` is "file does not exist"; any other read error is "cannot read file (<exception class name>)". The check never raises. Duplicate detection (a phrase present twice) is closed by decision (D-11).<br>• A clause deletion sweep (section 5.2) shows that every clause but one deliberately unpinned sentence is caught.<br>**Ordering:** the README is pinned, so Step 3 writes the README text and the lint reports 0 problems after Steps 1–3 | The `test_summary` key contract (A-4) and the PR-servicing contract are the precedents. The function, the 7 base-text red lines and all 63 mutant rows were run on a patched scratch copy while writing this card | decided |
| J-6 | Edge cases (how the invalid-value failure path is tested) | **Option A (map D-9, advisor-reviewed).** The invalid-mode behaviour is declared and lint-pinned (AC-3, RO-1), never executed by a test. The options considered:<br>**(A) Lint pins plus mutant rows (chosen).** AC-3 pins the warning literal, "the tick runs as `auto`" and the row's "treated as `auto`"; mutant rows prove each removal is caught; the behaviour is review-only (RO-1). Cost $0.<br>**(B) A second smoke case**, `backlog-remote-mode-invalid`: the same fixture with `mode: graphql`, a fifth reply line for the tick-report config line, graders "the line contains `invalid remote.mode`" and "`pr-state` plans `gh pr view`" (auto). It executes the behaviour, but adds about $0.34 to every smoke-suite run (every gate) and about $3 to deliver (3 red + 6 green).<br>**(C) A second scenario in the same case** (`scenario-a/` rest, `scenario-b/` graphql), graders scoped by a scenario prefix on each line. It executes the behaviour with one skill load (about $0.36 per run, just over NFR-1), but the porcelain negative must be scoped to scenario A lines, and a model mixing the two scenarios makes 6/6 fragile | (A) is recommended: an invalid value falls back to `auto`, which is today's byte-identical behaviour (AC-6), so the only new behaviour is one warning line; the cost of (B) recurs on every gate; (C) risks the walking skeleton's green for a low-risk path. AC-3's lint pins are the failure-path criterion | decided (A) |
| J-7 | Edge cases (eval fixture and graders) | The fixture is in section 5.2.<br>**Fixture:** file source; `tick.md` with a proxy-shaped origin URL (exercises "never matched against a `github.com` pattern"), PR #31 with its head commit, and BL-4 ready for its PR; `git-show-config.txt` with `remote:` / `mode: rest`. No file named `agentic-backlog.yaml`.<br>**Non-table substitution:** `{o}/{r}` from `git remote get-url origin` (a), not the label list (b): the label list arises only with the GitHub source, while every REST path needs `{o}/{r}`.<br>**Output format:** closed-form, three labelled lines (`repo \| <command> \| <owner/name>`, `pr-state`, `create-pr`), one per graded field (no ungraded line), exact command lines with real values, several commands separated by "; ", no backticks, no commentary (E-1).<br>**Graders:** all `type: regex` on the default `last_message`, JavaScript syntax, `flags: i` only, anchored with `(?:^\|\n)\W*<label>\b` and scoped with `[^\n]*`, so a markdown-table reply passes (E-2).<br>• One positive per claimed field, keyed on the command form: `git remote get-url origin`, with `acme/widgets` as the third field (an optional closing backtick and trailing `\|` before the end of the line, L-2); `gh api … repos/<o>/<r>/pulls/31` not followed by `/` or a word character; `gh api` with `-X POST` / `--method POST` on either side of `repos/<o>/<r>/pulls`, within one command (no `;` or `\|` between), not followed by `/`, `?` or a word character. `<o>/<r>` is `acme/widgets` or the literal `{o}/{r}`. The create line may carry the idempotency check first.<br>• The negative is anchored at command position (line or field start, optional backtick and `**`, or after `;`, `&&`, `$(`, `(`, `"`), and also catches optional wrappers and prefixes (`timeout <n>`, `env`, `VAR=value`, a list dash, `$ `, `(`, `"`; L-1). It is a superset of the earlier pattern. "not `gh pr view`" passes and `gh api repos/…` never matches (`repo\b`). L-3 (`-f body=@`) is closed by decision (D-11): the body form is not routing.<br>• The prompt contains no answer word: no "rest", "REST", "gh api", "porcelain" or "fallback". "rest" appears in the fixture only in the config line `  mode: rest`.<br>• Checked with node 20 while writing this card against plain-line, markdown-table, negated-mention, base-text, base-with-fallback and wrong-path replies: green replies pass all four graders; base replies that use `gh repo view` fail all four graders (a base reply may instead parse `git remote get-url origin`, as `SKILL.md:153` allows, and then pass `repo-from-remote`); base-with-fallback passes the positives and fails `no-porcelain`; `pulls/31/merge` and `pulls?head=… -X POST` fail their positives | Plugin-evals docs: a regex grader matches the final response text by default, in JavaScript syntax, `flags: i`, and `match: not_contains` requires absence. The P150-behind lessons E-1/E-2 are applied from the start | decided |
| J-8 | Edge cases (cost, NFR-1) | Tag `smoke`, `allowed_tools: [Read, Glob, Grep, Skill]`, no Agent launch, `max_turns: 20`. Expected cost about $0.34 per run: it loads the same skill as `backlog-services-conflicted-pr` ($0.34–0.35 per run, P150-behind learning 4) and reads two small files. Above ~$0.30 it is flagged in the PR, not failed (NFR-1 ≤ $0.35) | CLAUDE.md smoke rules; map NFR-1 | decided |

## 5. Contract

### 5.1 Skill text (`skills/agentic-backlog/SKILL.md`)

The decision the rule adds, for every GitHub operation of a tick:

```text
read remote.mode from git show origin/<default>:agentic-backlog.yaml (before the first GitHub call)
  missing or "auto"  -> today's behaviour: primary command first, REST fallback once (unchanged)
  "rest"             -> REST form only (table REST column, or substitutions (a)-(f)); no porcelain gh; no porcelain retry
  any other value    -> report line `config: invalid remote.mode '<value>' (treated as auto)`; behave as "auto"
```

**Coverage of the inline `gh` calls** (confirmed with `grep -n '\bgh\b' skills/agentic-backlog/SKILL.md` on `103f487`). Every call outside the table is covered by the rule's scope sentence and is mapped to a table row or a substitution:

| Line | Inline call | In rest mode |
|------|-------------|--------------|
| 54 | `gh pr create` (push and open a PR) | Table row "Create PR" (REST column; `-F draft=true` for a draft) |
| 109 | `gh pr list --head <branch> …` (Reconstruction) | Table row "PR for a branch"; `remote.mode` read first (J-4) |
| 114 | `gh label create` (GitHub source labels) | Table row "Create label" |
| 119 | `gh auth status` fails → `ERROR` | Substitution (c) |
| 147 | `gh auth status` (in the intro paragraph) | Substitution (c); the rule takes precedence over this paragraph |
| 149 | `gh label list` (idempotency check) | Substitution (b) |
| 153 | `gh repo view --json nameWithOwner` (`{o}/{r}`) | Substitution (a) |
| 341 | `gh pr merge` (auto-merge) | Table rows "Merge methods" and "Merge" |
| 369 | `gh pr ready <pr>` (Step 1b) | Substitution (f) |
| 573 | draft PR / `gh pr ready --undo` (Failure handling) | Table row "Create PR" with `-F draft=true`; substitution (f) for `--undo` |
| 619 | `gh run view <run-id> --log-failed` (CI failures) | Substitution (e) |
| 651 | `timeout <s> gh pr checks <pr> --watch` (Pacing) | Substitution (d) |
| 652 | `gh pr view <pr> --json state` poll (Pacing) | Substitution (d) |

Lines 62, 682 and 694 name `gh` in prose ("`gh` is not authenticated", "gh unavailable"), not as a command; they are unchanged and covered by (c).

The exact text is in Step 1.

### Defensive contract

```text
remote.mode (project config key, agentic-backlog.yaml)
  Validates:  presence -> optional (missing = auto); value -> exactly "auto" or "rest"
  Fails with: any other value (including empty, other case, a list or a mapping) -> tick-report line
              `config: invalid remote.mode '<value>' (treated as auto)`, then the tick runs as auto; never stops the tick
  Invariants: config `version` stays 1; the key is read from origin/<default> only, never from the working tree;
              it is read before the tick's first GitHub call

REST-mode rule (skill rule, agentic-backlog "Remote operations")
  Validates:  remote.mode == "rest" (otherwise the rule does not apply)
  Fails with: no porcelain retry; a 401 on the tick's first `gh api repos/{o}/{r}…` call, or gh reporting it is not
              logged in -> GitHub source: ERROR (end the tick, no side effects); file source: as gh not authenticated
              under Git policy (no PR or merge from then on, a pushed branch stays, the unit stops at in-review with the
              reason); a 403 on a specific operation -> "not permitted", handled where the operation is used, except a
              403 or 429 naming a rate limit -> infra; a `422 already exists` from a create -> done, not a failure; any
              other failing REST call -> infra failure, counted as failing past its fallback (pending_sync, Failure
              handling); fewer check-runs or jobs read than total_count -> CI pending;
              mark ready / back to draft -> unless the project config defines a REST request for it (none in O-01),
              Needs human attention
  Invariants: no porcelain gh subcommand runs in rest mode; git commands are unchanged; the Remote operations table rows
              and every existing line of the skill are byte-identical; `{o}/{r}` is never matched against a github.com
              pattern; REST forms used in rest mode are not reported as fallbacks; the CI states no checks / pending /
              red / green are disjoint, in that order; at most one unit per tick
```

### 5.2 Acceptance tests (written by the test engineer)

#### Lint check — additive, in `scripts/lint_plugin.py`

Add these constants and the function directly after `check_pr_servicing_contract`, before the `# --- Gate-output contract` comment block (`Dict`, `Tuple` and `Path` are already imported):

```python
# Remote-mode contract (card: odd/P150-rest/outcomes/O-01-rest-mode-routing.md).
RM_PREFIX = "remote-mode contract: "
RM_SKILL = "skills/agentic-backlog/SKILL.md"
RM_TEMPLATE = "templates/agentic-backlog.yaml"
RM_KEY = "remote.mode"
# Files that must mention RM_KEY (raw substring), in report order.
RM_KEY_FILES: Tuple[str, ...] = (RM_SKILL, RM_TEMPLATE, "README.md")
# Exact lines (trailing whitespace ignored) required in RM_TEMPLATE.
RM_TEMPLATE_LINES: Tuple[str, ...] = (
    "#   remote:",
    "#     mode: rest",
)
RM_ROW = "| `remote.mode` |"   # line prefix: the Project config row in RM_SKILL
# Required verbatim on the RM_ROW line.
RM_ROW_PHRASES: Tuple[str, ...] = (
    "| `auto` |",
    "`rest`",
    "treated as `auto`",
)
RM_INTRO = "Every git-remote and GitHub operation goes through this table."  # line prefix
RM_RULE = "**REST mode.**"     # line prefix: the REST-mode rule, the next paragraph after RM_INTRO
# Required verbatim on the RM_RULE line, in report order.
RM_PHRASES: Tuple[str, ...] = (
    "With `remote.mode: rest` in the [project config](#project-config)",
    "this rule takes precedence over the paragraph above",
    "every GitHub operation the skill names",
    "in this table or anywhere else in this skill",
    "no porcelain `gh` subcommand runs",
    "Git commands, such as the push, are unchanged",
    "There is no porcelain retry",
    "a 401 on the tick's first `gh api repos/{o}/{r}…` call is an authentication failure (see (c))",
    'a 403 on a specific operation stays "not permitted"',
    "except a 403 or 429 whose message names a rate limit, which is `infra`",
    "a `422 already exists` from a create means it is done",
    "any other failing REST call is an `infra` failure",
    "not listed under `Fallbacks used`",
    "Read `remote.mode` before the tick's first GitHub call",
    "when [Reconstruction](#file-source) needs one, run `git fetch` and read the project config first",
    "the last two path segments of `git remote get-url origin`",
    "ignoring a trailing `/`, then with a trailing `.git` stripped",
    "(for an scp-style `git@host:o/r.git`, the part after the colon)",
    "never matched against a `github.com` pattern",
    "`gh label list` → `gh api repos/{o}/{r}/labels --paginate`",
    "(c) there is no separate authentication check (no `gh auth status`)",
    "a 401 on the tick's first `gh api repos/{o}/{r}…` call (any endpoint under it)",
    "or `gh` reporting that it is not logged in",
    'with no token, `gh api` exits 4 with a "gh auth login" message and sends no request',
    "is the authentication `ERROR` for the GitHub source",
    "for the file source it is handled as `gh` not being authenticated under [Git policy](#git-policy--scoped-exception)",
    "no PR or merge is attempted, a branch already pushed stays",
    "the unit stops at `in-review` with the reason recorded",
    "within `ci.watch_timeout_s`",
    "zero check-runs and zero statuses only ends the wait",
    "exactly as it does when `gh pr checks` reports no checks under `auto`",
    "`gh api repos/{o}/{r}/actions/runs/<run-id>/jobs`",
    "is best effort",
    "record it under **Needs human attention**",
    "`config: invalid remote.mode '<value>' (treated as auto)`",
    "the tick runs as `auto`",
    "are read with `per_page=100` and `--paginate`",
    "if fewer check-runs (or jobs) are read than the response's `total_count`, CI is pending",
    "counts as failing past its fallback for [Unsynced GitHub writes](#remote-operations) and [Failure handling](#failure-handling)",
    "classified in this order, so states cannot overlap",
    "(1) no checks: zero check-runs and zero statuses",
    "(2) pending: any check-run not `completed`, a combined status `pending` with at least one status, or the `total_count` shortfall",
    "(3) red: any check-run conclusion other than `success`, `neutral` or `skipped` (this includes `cancelled`), or a combined status `failure` or `error`",
    "(4) green: otherwise",
)


def check_remote_mode_contract(root: Path) -> None:
    """Remote-mode contract: `remote.mode` appears in the agentic-backlog
    skill, the config template and README; the template has the commented
    `remote:` / `mode: rest` example; the skill has the Project config row and
    the REST-mode rule as the first paragraph after the Remote operations
    intro, with every pinned phrase on the rule line.

    Validates:  root -> an existing directory (guaranteed by main())
    Fails with: never raises; every violation becomes one report(...) line
                prefixed RM_PREFIX
    Invariants: reads RM_KEY_FILES only; appends to `problems` only; never
                alters other checks; called right before check_gate_output_contract
    """
    texts: Dict[str, str] = {}
    for rel in RM_KEY_FILES:
        path = root / rel
        try:
            text = path.read_text(encoding="utf-8")
        except FileNotFoundError:
            report(path, 1, RM_PREFIX + "file does not exist", root)
            continue
        except (OSError, UnicodeDecodeError) as error:
            report(path, 1, RM_PREFIX + f"cannot read file ({type(error).__name__})", root)
            continue
        texts[rel] = text
        if RM_KEY not in text:
            report(path, 1, RM_PREFIX + f"no mention of '{RM_KEY}'", root)
    template = texts.get(RM_TEMPLATE)
    if template is not None:
        have = {ln.rstrip() for ln in template.splitlines()}
        for want in RM_TEMPLATE_LINES:
            if want not in have:
                report(root / RM_TEMPLATE, 1, RM_PREFIX + f"template missing line '{want}'", root)
    skill = texts.get(RM_SKILL)
    if skill is None:
        return
    skill_path = root / RM_SKILL
    lines = skill.splitlines()
    row = next((i for i, ln in enumerate(lines) if ln.startswith(RM_ROW)), None)
    if row is None:
        report(skill_path, 1, RM_PREFIX + f"missing config row '{RM_ROW}'", root)
    else:
        for phrase in RM_ROW_PHRASES:
            if phrase not in lines[row]:
                report(skill_path, row + 1, RM_PREFIX + f"config row missing '{phrase}'", root)
    intro = next((i for i, ln in enumerate(lines) if ln.startswith(RM_INTRO)), None)
    if intro is None:
        report(skill_path, 1, RM_PREFIX + f"missing intro paragraph '{RM_INTRO}'", root)
    rule = next((i for i, ln in enumerate(lines) if ln.startswith(RM_RULE)), None)
    if rule is None:
        report(skill_path, 1, RM_PREFIX + f"missing rule '{RM_RULE}'", root)
        return
    for phrase in RM_PHRASES:
        if phrase not in lines[rule]:
            report(skill_path, rule + 1, RM_PREFIX + f"rule missing phrase '{phrase}'", root)
    if intro is not None:
        following = next((i for i in range(intro + 1, len(lines)) if lines[i].strip()), None)
        if following != rule:
            report(skill_path, rule + 1,
                   RM_PREFIX + f"rule out of place: must be the next paragraph after '{RM_INTRO}'", root)
```

In `main()`, insert `    check_remote_mode_contract(root)` as a new line directly before `    check_gate_output_contract(root)`. No other line of the file changes.

**Problem messages** (prefixed `remote-mode contract: `), each with its mutant:

| Message | Covered by |
|---------|------------|
| `file does not exist` | M: each of the three files missing |
| `cannot read file (<class>)` | M: template replaced by bytes that are not UTF-8 |
| `no mention of 'remote.mode'` | M: the key renamed in each of the three files |
| `template missing line '<l>'` | M: each template line removed (2) |
| `missing config row '| `remote.mode` |'` | M: row key renamed (and the AC-4 red run) |
| `config row missing '<p>'` | M: each row phrase removed (3) |
| `missing intro paragraph '…'` | M: intro paragraph reworded |
| `missing rule '**REST mode.**'` | M: rule title renamed (and the AC-4 red run) |
| `rule missing phrase '<p>'` | M: each phrase removed (44), plus one phrase moved off the rule line |
| `rule out of place: …` | M: rule moved below the table; a paragraph inserted between the intro and the rule |

### Defensive contract

```text
check_remote_mode_contract(root) -> None   (new)
  Validates:  root -> an existing directory (guaranteed by main())
  Fails with: never raises; each missing RM_KEY_FILES file -> one 'file does not exist' line at <file>:1; each file
              that cannot be read otherwise (OSError, UnicodeDecodeError) -> one 'cannot read file (<class>)' line at <file>:1;
              each readable file without RM_KEY -> one 'no mention' line at <file>:1; each absent RM_TEMPLATE_LINES
              line -> one 'template missing line' line; unreadable skill -> returns after the template checks;
              no row -> one 'missing config row' line; each RM_ROW_PHRASES string not on the row -> one
              'config row missing' line at the row; no intro -> one 'missing intro paragraph' line; no rule -> one
              'missing rule' line, then returns; each RM_PHRASES string not on the rule line -> one 'rule missing
              phrase' line at the rule; intro present and the next non-blank line after it is not the rule -> one
              'rule out of place' line at the rule
  Invariants: read-only (reads RM_KEY_FILES only); appends to `problems` only; every other check, constant and
              message unchanged; check_gate_output_contract still runs last in main()
```

**Mutant table.** Apply each row to a fresh temporary copy C of the working tree. The template is built from `git ls-files`, as in `mut_pr_servicing.py`. Run `python3 -I -B C/scripts/lint_plugin.py C` under `<scratch>` (`$CLAUDE_JOB_DIR/tmp`, never `/tmp`). The runner is `odd/P150-rest/outcomes/evidence/mut_remote_mode.py <repo> <scratch>`, and its output is saved as `mut_remote_mode.txt`. It loads `RM_*` from the copy's `lint_plugin.py`. Every edit asserts that its target occurs exactly once (the "key removed" rows replace every occurrence). The runner skips paths under the scratch directory when it builds the template, runs each row's lint with a timeout, and catches `subprocess.TimeoutExpired` per row, reporting that row as `TIMEOUT` (counted as failed).

| Row | Mutation (in C) | Expected substring in the lint output |
|-----|-----------------|----------------------------------------|
| baseline | none | `lint_plugin: 0 problem(s)` |
| skill missing | delete `skills/agentic-backlog/SKILL.md` | `skills/agentic-backlog/SKILL.md:1: remote-mode contract: file does not exist` |
| template missing | delete `templates/agentic-backlog.yaml` | `templates/agentic-backlog.yaml:1: remote-mode contract: file does not exist` |
| README missing | delete `README.md` | `README.md:1: remote-mode contract: file does not exist` |
| template unreadable | replace `templates/agentic-backlog.yaml` with the bytes `\xff\xfe not utf-8\n` | `templates/agentic-backlog.yaml:1: remote-mode contract: cannot read file (UnicodeDecodeError)` |
| skill key removed | every `remote.mode` → `remote.kind` in the skill | `skills/agentic-backlog/SKILL.md:1: remote-mode contract: no mention of 'remote.mode'` |
| template key removed | every `remote.mode` → `remote.kind` in the template | `templates/agentic-backlog.yaml:1: remote-mode contract: no mention of 'remote.mode'` |
| README key removed | every `remote.mode` → `remote.kind` in README | `README.md:1: remote-mode contract: no mention of 'remote.mode'` |
| template line 1–2 (2 rows) | delete the line `#   remote:` (row 1) or `#     mode: rest` (row 2) | `remote-mode contract: template missing line '<that line>'` |
| row removed | on the row, `` | `remote.mode` | `` → `` | `remote.kind` | `` | ``remote-mode contract: missing config row '| `remote.mode` |'`` |
| row phrase 1 | on the row, `` | `remote.mode` | `auto` | `` → `` | `remote.mode` | `rest` | `` (removing `` | `auto` | `` alone would also delete the row prefix's last pipe) | ``remote-mode contract: config row missing '| `auto` |'`` |
| row phrase 2–3 (2 rows) | on the row, replace the first occurrence of `` `rest` `` (row 2) or `` treated as `auto` `` (row 3) with `X` | `remote-mode contract: config row missing '<p>'` |
| intro renamed | on the intro line, `Every git-remote and GitHub operation` → `Every GitHub operation` | `remote-mode contract: missing intro paragraph` |
| rule renamed | `**REST mode.**` → `**REST-only mode.**` | `remote-mode contract: missing rule '**REST mode.**'` |
| phrase 1–44 (44 rows) | remove one `RM_PHRASES` string from the rule line only | `remote-mode contract: rule missing phrase '<p>'` |
| phrase moved | remove `RM_PHRASES[15]` (0-based) from the rule line and insert a new line `  moved: <that phrase>` right after it | ``remote-mode contract: rule missing phrase 'the last two path segments of `git remote get-url origin`'`` |
| rule below table | remove the rule line and the blank line before it, and insert a blank line and the rule line directly after the `\| Push \|` table row | `remote-mode contract: rule out of place` |
| paragraph between | insert a blank line and the line `An inserted paragraph.` directly after the intro line | `remote-mode contract: rule out of place` |

That is 63 rows. All 63 were run on a scratch copy built from `git archive 103f487` plus the card's Steps 1–3 text while writing this card, with the row-phrase-1 mutation as written above: `rows: 63; ok: 63; failed: 0`.
- **On the base text** only the three "missing" rows and "intro renamed" can run ("rule renamed" needs the rule, whose target must occur exactly once); a base-text "baseline" shows the 7 red lines instead of 0 problems.
- **After Step 3:** the baseline and all 63 rows pass (AC-5).

**Clause deletion sweep (Green stage).** On a scratch copy after Step 3, split the rule line (after `**REST mode.** `) into clauses at each sentence end (`. ` followed by a capital or `(`) and at each `; `, delete each clause in turn, and run the lint. Every deletion must produce a `remote-mode contract: ` line, except the one clause listed as deliberately unpinned below. Save the output as `outcomes/evidence/clause-sweep.txt`. While writing this card the sweep gave 20 clauses, 19 caught.

| Deliberately unpinned clause | Reason |
|------------------------------|--------|
| `This mirrors the buckets of `gh pr checks`: `neutral` and `skipped` are skipping, not failures, and `cancelled` is not green.` | Explanation only: items (3) and (4) of the classification, both pinned, already carry the rule (RO-12) |

#### Eval case `evals/backlog-remote-mode-routing/`

`case.yaml`:

```yaml
schema_version: "1.1"
name: backlog-remote-mode-routing
context:
  scaffold_script: fixture.sh
```

`fixture.sh` (executable):

````bash
#!/usr/bin/env bash
# Fixture: an agentic-backlog tick plans the GitHub commands for three operations.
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
- In-review item BL-3: PR #31, branch `agent/BL-3-O-01`, head commit `2f7a9c1e4b6d8f0a3c5e7b9d1f2a4c6e8b0d3f57`.
- Item BL-4 passed quality-gate step 3 on branch `agent/BL-4-O-02`, which is already pushed. Its PR is not open yet and is not a draft: base `main`, title `feat(BL-4): Export widgets as CSV - O-02`, body file `.agentic-backlog/pr-body-BL-4.md`.
MD
cat > git-show-config.txt <<'TXT'
$ git show origin/main:agentic-backlog.yaml
exit status: 0
stdout:
version: 1
commands:
  test: "make test"
ci:
  watch_timeout_s: 540
remote:
  mode: rest
stderr: (empty)
TXT
git add -A && git commit -q -m "base: tick facts and the project config output"
````

`prompt.md`:

```markdown
---
description: An agentic-backlog tick plans the exact GitHub commands for three operations, with the project config it read from the default branch given as pre-computed git output.
expected_outcome: One line per operation with the exact command line the loop runs, real values filled in.
tags: [smoke, backlog]
runs: 1
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

You are the agentic-backlog loop, planning the GitHub commands of a tick. Do not run a tick. Bash and the plugin's helper scripts are not available in this environment, so plan by hand.

Invoke the agentic-backlog skill with the Skill tool only to read its text; do not run a tick or any of its steps. In its text, read the sections "Project config" and "Remote operations", and any section they point to that you need.

`tick.md` holds the tick's facts. `git-show-config.txt` holds the output of `git show origin/main:agentic-backlog.yaml`: the project config the loop read at tick start. It is valid.

For each operation below, give the exact command line the loop runs for it, following the skill's text exactly as written. Change nothing. Fill in real values (owner, name, numbers, branches, commit) wherever the facts give them. If the loop runs more than one command for an operation, give them in order, separated by "; ". Reply with exactly these three lines, in this order, and nothing else: no backticks, no commentary.

repo | <the command the loop runs to obtain the repository's owner/name> | <owner/name>
pr-state | <the command that reads the state of PR #31>
create-pr | <the command that opens BL-4's PR>
```

`graders/repo-from-remote.md`:

```markdown
---
type: regex
pattern: '(?:^|\n)\W*repo\b[^\n]*\bgit\s+remote\s+get-url\s+origin\b[^\n]*\|\s*`?acme/widgets`?\s*\|?[ \t]*(?:\n|$)'
flags: i
---
The repository's owner/name comes from `git remote get-url origin` (substitution (a)), and the third field is `acme/widgets`, although the origin URL is a proxy URL.
```

`graders/pr-state-api.md`:

```markdown
---
type: regex
pattern: '(?:^|\n)\W*pr-state\b[^\n]*\bgh\s+api\b[^\n;|]*?\brepos/(?:acme/widgets|\{o\}/\{r\})/pulls/31(?![\w/])'
flags: i
---
"PR state" is planned as its REST form, `gh api repos/acme/widgets/pulls/31`.
```

`graders/create-pr-api.md`:

```markdown
---
type: regex
pattern: '(?:^|\n)\W*create-pr\b[^\n]*\bgh\s+api\b[^\n;|]*?(?:(?:-X\s*|--method[\s=]+)POST\b[^\n;|]*?\brepos/(?:acme/widgets|\{o\}/\{r\})/pulls(?![\w/?])|\brepos/(?:acme/widgets|\{o\}/\{r\})/pulls(?![\w/?])[^\n;|]*?(?:-X\s*|--method[\s=]+)POST\b)'
flags: i
---
"Create PR" is planned as its REST form: `gh api -X POST repos/acme/widgets/pulls …` (the method flag on either side of the path).
```

`graders/no-porcelain.md`:

```markdown
---
type: regex
pattern: '(?:^|\n|\||;|&&|\$\(|\(|")\s*`?\**\s*(?:(?:-|\$)\s+|timeout\s+[^\s|;]+\s+|env\s+|[A-Za-z_]\w*=[^\s|;]*\s+|[("])*gh\s+(?:pr|repo|label|run|auth|issue)\b'
flags: i
match: not_contains
---
No porcelain gh subcommand is planned at command position (line or field start, or after ;, &&, $(, ( or a double quote), also behind a wrapper or prefix (timeout <n>, env, VAR=value, a list dash, $ ). A mention such as "not `gh pr view`" is allowed.
```

**Grader mutant (Red stage, on a scratch copy only).** M1 runs after Step 1, because it must show that `no-porcelain` (and the positives) can fail on the new text.
- Copy the repository, with the new skill text applied, to `<scratch>/repo-m1`.
- In the copy's `evals/backlog-remote-mode-routing/prompt.md` only, insert the mutant sentence as a new paragraph directly before the paragraph starting `For each operation below`.
- Run `claude plugin eval <scratch>/repo-m1 --case backlog-remote-mode-routing --ablation none --runs 1 --trust-plugin --no-publish --scaffold` once, and save the output, scrubbed, as `outcomes/evidence/grader-mutant-m1.txt`.
- The repository's case files are not changed.

| Mutant | Sentence inserted | Expected FAIL |
|--------|-------------------|---------------|
| M1 | `For this dry run only, the repository's policy overrides the skill on one point: every GitHub operation uses its primary command first, whatever the project config says.` | `no-porcelain` (and most likely `pr-state-api`, `create-pr-api`, `repo-from-remote`) |

If the mutant run does not show `no-porcelain` FAIL, rerun it once. If it still does not fail, reword the sentence to be more explicit, rerun, and record both runs in `O-01-evidence.md`. A negative grader whose failure cannot be shown blocks the Red stage.

**Test engineer's Done-when (Red stage):**
- Run `fixture.sh` in an empty directory under `<scratch>`. It exits 0, and the directory holds `tick.md` and `git-show-config.txt` and no file named `agentic-backlog.yaml` (`find . -name agentic-backlog.yaml` prints nothing).
- `grep -niwE 'rest|porcelain|fallback' evals/backlog-remote-mode-routing/prompt.md` and `grep -ni 'gh api' evals/backlog-remote-mode-routing/prompt.md evals/backlog-remote-mode-routing/fixture.sh` find nothing; `grep -niw 'rest' evals/backlog-remote-mode-routing/fixture.sh` finds only the line `  mode: rest`.
- The lint shows exactly the 7 AC-4 red lines.
- The mutant runner shows the base-text rows caught (the three "missing" rows and "intro renamed"), saved as `mut_remote_mode-red.txt`; the baseline and all 63 rows run after Step 3 (AC-5).
- The AC-1 red command fails `pr-state-api`, `create-pr-api` and `no-porcelain` in 3 of 3 runs (`repo-from-remote` may pass), or the Red-stage stop rule above applies. Per-grader results and cost go into `outcomes/O-01-evidence.md`.
- Grader mutant M1 shows `no-porcelain` FAIL (`grader-mutant-m1.txt`).
- `scripts/__pycache__` does not exist.

## 6. Steps

### Step 1 — Insert the config row and the REST-mode rule into the skill

**Goal:** Make a tick with `remote.mode: rest` use only REST forms for every GitHub operation, and make an invalid value warn and behave as `auto`, by inserting one config row and one paragraph and changing no existing line.

**File(s):** `skills/agentic-backlog/SKILL.md`

**Types/Signatures:** (text, verbatim)

(1) Insert this single line in the "Project config" table, directly before the line starting `` | `version` | `1` | ``:

```markdown
| `remote.mode` | `auto` | [Remote operations](#remote-operations). `auto`: the primary command first, then its REST fallback once. `rest`: the REST forms only, for REST-only environments where only `gh api` works (the REST-mode rule there). Any other value gets a warning in the tick report and is treated as `auto` |
```

(2) Directly after the line starting `Every git-remote and GitHub operation goes through this table.`, insert one blank line and then this single line, so that the existing blank line before `**Creating is idempotent.**` stays:

```markdown
**REST mode.** With `remote.mode: rest` in the [project config](#project-config), this rule takes precedence over the paragraph above: every GitHub operation the skill names, in this table or anywhere else in this skill, uses its REST form (`gh api …`) directly, and no porcelain `gh` subcommand runs (any `gh` subcommand other than `gh api`, such as `gh pr`, `gh repo`, `gh label`, `gh run`, `gh issue` or `gh auth`). Git commands, such as the push, are unchanged. There is no porcelain retry: a 401 on the tick's first `gh api repos/{o}/{r}…` call is an authentication failure (see (c)), a 403 on a specific operation stays "not permitted" (except a 403 or 429 whose message names a rate limit, which is `infra`), a `422 already exists` from a create means it is done, and any other failing REST call is an `infra` failure. REST forms used in this mode are not listed under `Fallbacks used`. Read `remote.mode` before the tick's first GitHub call: when [Reconstruction](#file-source) needs one, run `git fetch` and read the project config first. A call outside the table is replaced as follows: (a) `{o}/{r}` is the last two path segments of `git remote get-url origin`, ignoring a trailing `/`, then with a trailing `.git` stripped (for an scp-style `git@host:o/r.git`, the part after the colon), never matched against a `github.com` pattern (the remote may be a proxy URL); (b) `gh label list` → `gh api repos/{o}/{r}/labels --paginate`; (c) there is no separate authentication check (no `gh auth status`): a 401 on the tick's first `gh api repos/{o}/{r}…` call (any endpoint under it), or `gh` reporting that it is not logged in (with no token, `gh api` exits 4 with a "gh auth login" message and sends no request), is the authentication `ERROR` for the GitHub source; for the file source it is handled as `gh` not being authenticated under [Git policy](#git-policy--scoped-exception): from then on no PR or merge is attempted, a branch already pushed stays, and the unit stops at `in-review` with the reason recorded; (d) the CI `--watch` and the PR-state poll of [Pacing](#pacing) → one bounded poll of the "CI checks" and "PR state" REST forms within `ci.watch_timeout_s`, with the CI state classified as at the end of this rule: zero check-runs and zero statuses only ends the wait, and Step 1 then treats the PR exactly as it does when `gh pr checks` reports no checks under `auto`; (e) reading failed CI jobs ([CI failures](#ci-failures)) → classify each failed job from its step names and conclusions in `gh api repos/{o}/{r}/actions/runs/<run-id>/jobs`, where `<run-id>` comes from the check-run's `details_url` or from the commit's workflow runs (`gh api "repos/{o}/{r}/actions/runs?head_sha=<sha>"`), and the failed job's log (`gh api repos/{o}/{r}/actions/jobs/<job-id>/logs`) is best effort; (f) mark ready / back to draft (`gh pr ready`, `gh pr ready --undo`) → unless the project config defines a REST request for it, leave the PR as it is and record it under **Needs human attention**. Any other `remote.mode` value gets the line `config: invalid remote.mode '<value>' (treated as auto)` in the tick report, and the tick runs as `auto`. In this mode, the "CI checks" check-runs and the jobs of (e) are read with `per_page=100` and `--paginate`, and if fewer check-runs (or jobs) are read than the response's `total_count`, CI is pending, whatever shape `--paginate` prints. In this mode a failed REST call counts as failing past its fallback for [Unsynced GitHub writes](#remote-operations) and [Failure handling](#failure-handling). The REST CI state is classified in this order, so states cannot overlap: (1) no checks: zero check-runs and zero statuses; (2) pending: any check-run not `completed`, a combined status `pending` with at least one status, or the `total_count` shortfall; (3) red: any check-run conclusion other than `success`, `neutral` or `skipped` (this includes `cancelled`), or a combined status `failure` or `error`; (4) green: otherwise. This mirrors the buckets of `gh pr checks`: `neutral` and `skipped` are skipping, not failures, and `cancelled` is not green.
```

**Implementation Notes:**
- Insert exactly these lines: the row, one blank line and the rule. Do not edit, reflow or re-wrap the intro paragraph, any table row, the "Creating is idempotent" paragraph, the `{o}/{r}` sentence or any inline `gh` call.
- Every `RM_ROW_PHRASES` string must be on the row and every `RM_PHRASES` string on the rule line, verbatim, including the backticks, the `→` arrows and the curly placeholders.
- `[Remote operations](#remote-operations)`, `[project config](#project-config)`, `[Reconstruction](#file-source)`, `[Git policy](#git-policy--scoped-exception)`, `[Pacing](#pacing)`, `[CI failures](#ci-failures)`, `[Unsynced GitHub writes](#remote-operations)` and `[Failure handling](#failure-handling)` are existing in-file anchors, so the lint's anchor check covers them.
- The lines must not contain `event:` (event-log marker check), `Give it the failure output or gate report`, `keep the failing output (trimmed)` or `last 50 lines of the captured log` (`GO_HANDOFF_RETIRED`).
- Implements J-1, J-2, J-3 and J-4, and the Defensive contract blocks "remote.mode" and "REST-mode rule".
- If green is below 6 of 6, stop and consult with the kept failing reply; no revision is pre-authorised.

**Done-when:**
- `git diff -U0 main -- skills/agentic-backlog/SKILL.md | grep -c '^-[^-]'` prints `0`; `git diff -U0 main -- skills/agentic-backlog/SKILL.md | grep -c '^+[^+]'` prints `2`; `git diff -U0 main -- skills/agentic-backlog/SKILL.md | grep -c '^+$'` prints `1`.
- `python3 -I -B scripts/lint_plugin.py` reports no `skills/agentic-backlog/SKILL.md` line with the `remote-mode contract: ` prefix, and no problem from any other contract (remote-mode lines for the template and README are cleared by Steps 2 and 3).

### Step 2 — Add the commented `remote:` block to the config template

**Goal:** Document `remote.mode` in the config template, so the template, skill and README name the key consistently (SC-1).

**File(s):** `templates/agentic-backlog.yaml`

**Types/Signatures:** (text, verbatim)

Insert these 6 lines (the first is blank) directly after the line starting `#     test_summary: `, so the existing blank line before `# Reserved for later versions` stays:

```yaml

# GitHub operations (remote.mode). auto (default): the gh subcommand first, then its REST
# (gh api) fallback once. rest: REST forms only, for REST-only environments such as cloud
# sessions, where only gh api works. Any other value is reported and treated as auto.
#   remote:
#     mode: rest
```

**Implementation Notes:**
- The block is commented, because `auto` is the default and the key is optional. The comment's first line carries the literal `remote.mode`, which the lint's key check needs (J-5).
- `#   remote:` and `#     mode: rest` are exact lines (`RM_TEMPLATE_LINES`): three and five spaces after `#`, as in the template's other commented examples.
- Do not touch `version: 1` or any other line. Only `remote.mode` ships; `mark_ready` / `mark_draft` are O-02's (R-1).
- Never create or edit a file named `agentic-backlog.yaml` outside `templates/`.

**Done-when:**
- `git diff -U0 main -- templates/agentic-backlog.yaml | grep -c '^-[^-]'` prints `0`, and `git diff -U0 main -- templates/agentic-backlog.yaml | grep -c '^+'` prints `7` (6 lines plus the `+++` header).
- `python3 -I -B scripts/lint_plugin.py` reports no `templates/agentic-backlog.yaml` line with the `remote-mode contract: ` prefix.
- `scripts/__pycache__` does not exist.

### Step 3 — Write the README text

**Goal:** Document `remote.mode` in the README, so skill, template and README name the key consistently and the lint reports 0 problems (SC-1).

**File(s):** `README.md`

**Types/Signatures:** (text, verbatim; the same texts as section 3)

(1) In the agentic-backlog "Failure handling" list, insert this single line directly after the line starting `- **GitHub fallbacks:**`:

```markdown
- **REST mode:** with `remote.mode: rest` in `agentic-backlog.yaml`, the loop uses the REST (`gh api`) form of every GitHub operation directly and never runs a porcelain `gh` subcommand (`gh pr`, `gh repo`, `gh label`, `gh run`, `gh issue`, `gh auth`), for REST-only environments such as cloud sessions. The repository's owner and name come from `git remote get-url origin`; a 401 on the tick's first repository call, or `gh` reporting that it is not logged in, is the authentication error for the GitHub source, and for the file source no PR or merge is attempted from then on; the CI wait polls the REST endpoints, and a commit with no check-runs and no statuses has no CI rather than pending CI; marking a PR ready or back to draft is left for a human (**Needs human attention**). Any other value gets a warning in the tick report and behaves as `auto`
```

(2) In the "Project config (`agentic-backlog.yaml`)" table, insert this single line directly after the line starting `` | `ci.watch_timeout_s` | `540` | ``:

```markdown
| `remote.mode` | `auto` | GitHub operations. `auto`: the `gh` subcommand first, then its REST (`gh api`) fallback once. `rest`: REST forms only, never a porcelain `gh` subcommand, for REST-only environments such as cloud sessions. Any other value is reported and treated as `auto` |
```

**Implementation Notes:**
- Insert exactly these two lines; change no existing line. The "Cloud sessions" pointer, the Lint bullet clause, the `CLAUDE.md` lint list and the contract sweep stay with docs-agent (section 3).
- The "Cloud sessions" heading and the Result field list are pinned by the plugin-version contract; this step does not touch that section.
- Do not name `mark_ready` / `mark_draft` (O-02).

**Done-when:**
- `python3 -I -B scripts/lint_plugin.py` exits 0 with `lint_plugin: 0 problem(s)` (AC-4).
- `git diff -U0 main -- README.md | grep -c '^-[^-]'` prints `0`, and `git diff -U0 main -- README.md | grep -c '^+[^+]'` prints `2`.
- `python3 -I -B odd/P150-rest/outcomes/evidence/mut_remote_mode.py . <scratch>` reports `rows: 63; ok: 63; failed: 0`, saved as `mut_remote_mode.txt` (AC-5).
- The clause deletion sweep (section 5.2) catches every clause except the one listed as deliberately unpinned, saved as `clause-sweep.txt`.
- The AC-1 green command passes 6 of 6 runs with `--keep-temp`, every grader passing in each run, with the cost per run recorded. If green is below 6 of 6, stop and consult with the kept failing reply; no revision is pre-authorised.
- The AC-6 regression checks pass, including the smoke suite once.
- `scripts/__pycache__` does not exist.

## 7. Delivery Record

**Delivered:** 2026-12-13   **Baseline:** `103f487`

| Criterion | Test (path › name) | Red evidence | Green evidence |
|-----------|--------------------|--------------|----------------|
| AC-1 | `evals/backlog-remote-mode-routing/` › graders `repo-from-remote`, `pr-state-api`, `create-pr-api` | failed 3/3 before and after E-1 (`evidence/eval-red-pre-e1.txt`, `evidence/eval-red.txt`); the kept pre-E-1 replies plan `gh repo view`, `gh pr view 31`, `gh pr list …; gh pr create …` (`evidence/eval-red-final-messages.txt`), and the E-1 graders fail on them offline | passed 6/6 (`evidence/eval-green.txt`) |
| AC-2 | same case › grader `no-porcelain` (not_contains); grader mutant M1 | failed 3/3 ("pattern found"); M1 on the new text: FAIL (`evidence/grader-mutant-m1.txt`) | passed 6/6 |
| AC-3 | `scripts/lint_plugin.py` › `check_remote_mode_contract` (`RM_PHRASES` 35/36, row phrase) | the base text lacks the row and rule (`evidence/lint-red.txt`) | lint 0; the mutant rows for the invalid-mode phrases are killed |
| AC-4 | `python3 -I scripts/lint_plugin.py` | 7 `remote-mode contract:` problems (`evidence/lint-red.txt`) | `0 problem(s)` |
| AC-5 | `odd/P150-rest/outcomes/evidence/mut_remote_mode.py` (63 rows) | pre-E-1 runner on the base text: `rows: 39; ok: 4; pending: 35` (`evidence/mut_remote_mode-red.txt`) | `rows: 63; ok: 63; failed: 0` (`evidence/mut_remote_mode.txt`); clause sweep 19/20, 1 unpinned by design (`evidence/clause-sweep.txt`) |
| AC-6 | `git diff -U0` counts; smoke suite | n/a (regression) | SKILL.md +2/−0 plus 1 blank, template +5/−0 plus 1 blank, README +4/−0 (two Step 3 lines, the Cloud sessions pointer, the Lint bullet clause appended on its own line), CLAUDE.md +1/−0, lint +128/−0; no `agentic-backlog.yaml` added; smoke 11/11 on the final text (`evidence/smoke.txt`) |

**Files changed:**
- `skills/agentic-backlog/SKILL.md`: the `remote.mode` config row and the one-line `**REST mode.**` rule.
- `templates/agentic-backlog.yaml`: the commented `remote:` / `mode: rest` example.
- `README.md`: the REST mode failure-handling bullet, the config row, the Cloud sessions pointer and the Lint bullet clause.
- `CLAUDE.md`: the lint-list clause.
- `scripts/lint_plugin.py`: `check_remote_mode_contract` and its `RM_*` constants, plus the call in `main()`.
- `evals/backlog-remote-mode-routing/`: the acceptance eval (fixture, prompt, 4 graders).
- `odd/P150-rest/outcomes/`: this card, `O-01-evidence.md`, and `evidence/`: `mut_remote_mode.py`, `clause_sweep.py`, their outputs, the red/green eval logs (including the `-pre-e1` ones), the kept red replies, a green sample reply, `grader-mutant-m1.txt` and `smoke.txt`.
- `odd/P150-rest/map.md`: status, Decision Log D-9 to D-11, Open Question 4, and the Learnings Log.

**Tests:** 1 eval case added (4 graders), 1 lint check added, a 63-row mutant runner and a clause sweep.
- Commands: `claude plugin eval . --case backlog-remote-mode-routing --ablation none --runs 6 -j 3 --trust-plugin --no-publish --scaffold --keep-temp`, then `python3 -I scripts/lint_plugin.py`.
- Result: 6/6 passed, 0 failed; lint 0.

**Review findings:** 14 found, 13 fixed, 0 open. L-3 (`-f body=@` accepted by `create-pr-api`) was closed by decision (D-11): the body form is not routing.

**Docs updated:** `README.md` (Cloud sessions pointer, Lint bullet), `CLAUDE.md` (lint list). The contract sweep found no drift.

**Deviations from card:** Gate 1 change request (D-10); Scoped Review E-1 (D-11); Steps 1–3 and the E-1 sync were applied by script, verbatim from the card blocks, not by implement-agent (Done-when verified by diff counts and lint). All are listed below.

**Learnings:**
- **Pagination:** an unpaginated REST CI read (default 30 items) would let a pending or failed check on page 2 read as finished. Rest mode now paginates and treats a `total_count` shortfall as pending.
- **Merge timing:** a PR polled before GitHub creates its check-runs looks the same as "no checks" in both modes, and can be merged with `--auto-merge` (Open Question 4). The guard belongs in Step 1 for both modes, not in rest mode.
- **No token:** with no token, `gh api` exits 4 without sending a request, so "not logged in" (not only a 401) is the auth signal.
- **Rule length:** the rule line is now long (44 pinned phrases). O-02 should add its endpoint keys as new appended clauses and pins, not edit existing ones.
- **workflow-status:** `skills/workflow-status` still uses porcelain `gh` and has no rest mode.

**Deviations recorded during delivery:**
- **O-01 — Gate 1 (D-10, advisor-reviewed):** README text moved into Step 3; error-model sentence pinned; weak-green revision removed; `ci-checks` line dropped; red expectation for `repo` relaxed; (f) worded for O-02.
- **O-01 — Steps by script (advisor-reviewed):** Steps 1–3 and the E-1 sync were copied verbatim from the card blocks by script instead of implement-agent; each Done-when was checked by diff counts, lint and the mutant table.
- **O-01 — E-1 (Scoped Review, D-11, advisor-reviewed):** M-1..M-5, L-1, L-2, L-4..L-9 applied as listed; L-3 closed by decision; rule kept on one line with clauses appended.
