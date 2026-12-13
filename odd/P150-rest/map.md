# Outcome Map — REST-only mode for GitHub operations

**Slug:** P150-rest   **Created:** 2026-12-13   **Last refined:** 2026-12-13

## 1. Goal

### 1.1 Problem
In REST-only environments, such as cloud sessions, only `gh api` (REST) works. Every porcelain `gh` subcommand (`gh pr checks/view/list/create/merge/ready`, `gh label create`, and so on) is refused there.

Today the `agentic-backlog` loop runs the primary porcelain command for every remote operation first. Only after it fails does the loop retry once with the REST fallback ("Remote operations" table in `skills/agentic-backlog/SKILL.md`). In a REST-only environment that costs one failing call, and its tokens, on every operation, every tick.

Marking a PR ready or back to draft has no standard REST endpoint, so it always ends up under "Needs human attention", even though such an environment may expose a non-standard endpoint for it.

Who has the problem: anyone running the loop in a cloud session. Why now: cloud sessions are a supported way to run the loop (README "Cloud sessions").

### 1.2 North-star Outcome
With `remote.mode: rest` in the project config, a tick plans only `gh api` forms for every GitHub operation. With the ready/draft endpoint keys set, marking a PR ready or back to draft uses the configured endpoint instead of being left for a human.

| # | Success Criterion | Metric | Verification Method |
|---|-------------------|--------|---------------------|
| SC-1 | Skill, template and README name the new keys consistently | lint problems for the new contract = 0 on the delivered text, ≥ 1 on each mutated copy | test: the lint check plus a mutant table |
| SC-2 | With `remote.mode: rest`, the planned commands are REST forms | the planned commands for "PR state", "create PR" and one non-table substitution are `gh api` forms; no porcelain `gh` subcommand is at command position | test: smoke eval with regex graders, 6/6 runs |
| SC-3 | With the endpoint keys set, mark-ready and back-to-draft use them | the planned command is `gh api -X <method> <configured path>` | test: smoke eval (O-02) |
| SC-4 | The default (`auto`) behaviour is unchanged | the existing Remote operations table rows are byte-identical; every existing smoke case still passes | inspection (`git diff`) plus the smoke suite |

### 1.3 Assumptions
| # | Assumption | Status | Evidence / Accepted risk |
|---|-----------|--------|--------------------------|
| A-1 | In cloud sessions only `gh api` works; porcelain subcommands are refused | assumed | From the item input. It cannot be reproduced in this session. If wrong, rest mode is still correct, only unnecessary |
| A-2 | A configured ready/draft endpoint can be called as `gh api -X <METHOD> <path>` | assumed | From the item input ("that environment exposes a non-standard one"). Checked first in O-02 |
| A-3 | `gh auth status` may or may not work in a REST-only session | assumed (unknown) | No evidence either way. Rest mode avoids depending on it (R-2). Open Question 1 |
| A-4 | The lint can check that the new keys are named consistently in skill, template and README | validated | The `test_summary` contract already does this (`TS_KEY_FILES` in `scripts/lint_plugin.py`) |
| A-5 | A commit with no checks returns zero check-runs and zero statuses (state `pending`, total 0) from REST | validated | This session: `commits/<sha>/check-runs` total 0, `commits/<sha>/status` "pending 0" for the PR #18 head |
| A-6 | The Remote operations intro sentence is not pinned by the lint, so a precedence rule can be inserted after it | validated | `grep` in `scripts/lint_plugin.py` finds no pin for it |

## 2. Framing

### 2.1 Constraints
- **Hard:** The default `auto` behaviour is unchanged. The existing table rows stay byte-identical.
- **Hard:** The project config stays `version: 1`. The change is additive only, and every new key is optional.
- **Hard:** The repository root `agentic-backlog.yaml` is never edited, and no file named `agentic-backlog.yaml` is committed: the gate's verifier-integrity rule fails on that filename. Only `templates/agentic-backlog.yaml` changes.
- **Hard:** Smoke eval cases have no Bash (CLAUDE.md). The fixture config reaches the agent as pre-computed output written by the scaffold script.
- **Hard:** The README "Cloud sessions" heading and field list are pinned by the plugin-version lint check. That section gets at most a pointer.
- **Soft:** The helper script with the loop's REST operations is optional — a non-goal here (see 2.4).

### 2.2 Non-Functional Requirements
| # | Category | Requirement | Threshold | Verification |
|---|----------|-------------|-----------|--------------|
| NFR-1 | Cost | A new smoke case costs no more than about $0.35 per run. Backlog-skill cases cost about $0.34, above the ~$0.30 soft limit in CLAUDE.md; this is flagged in the PR | ≤ $0.35 per run | analysis: eval cost per run |
| NFR-2 | Efficiency | In rest mode, no porcelain `gh` subcommand is planned | 0 porcelain commands at command position | test: negative grader in the SC-2 eval |

### 2.3 Glossary
| Term | Definition |
|------|-----------|
| REST-only environment | A session in which `gh api` works and every porcelain `gh` subcommand is refused |
| Porcelain command | Any `gh` subcommand other than `gh api` (for example `gh pr view`, `gh pr checks`, `gh label list`, `gh auth status`) |
| REST form | The `gh api …` command for an operation: the REST column of the Remote operations table, or a substitution listed by the REST-mode rule |
| Endpoint key | `remote.mark_ready` or `remote.mark_draft`: a `{method, path}` pair naming the REST request that marks a PR ready or back to draft |

### 2.4 Non-goals
- Auto-detecting a REST-only environment. `auto` keeps today's try-primary-then-fall-back behaviour.
- GraphQL operations.
- The helper script with the loop's REST operations (optional in the input; Open Question 3).
- Any change to how authentication is configured.

### 2.5 Conventions
- **Language / tooling:** the plugin is markdown plus stdlib Python helpers. Lint: `python3 -I scripts/lint_plugin.py`. Evals: `claude plugin eval . --case <case> --ablation none --runs N --trust-plugin --no-publish --scaffold`.
- **Module layout / naming:**
  - Skills live in `skills/*/SKILL.md`, eval cases in `evals/<case>/` (`prompt.md`, `graders/*.md`, optional `case.yaml` with `fixture.sh`).
  - Lint contracts are `check_<name>_contract` functions with a `<NAME> contract: ` message prefix.
  - Delivery evidence lives under `odd/P150-rest/outcomes/evidence/`.
- **Defensive programming baseline:** every outcome MUST comply with `${CLAUDE_PLUGIN_ROOT}/references/defensive-programming.md`. Each outcome card's Contract declares, per exposed symbol, the validated inputs, the failure modes mapped to declared errors, and the invariants maintained. Each card has at least one failure-path acceptance criterion.
- **Eval lessons from P150-behind (E-1, E-2):**
  - The prompt asks for the exact commands, not stage names.
  - There is one positive grader per claimed field, keyed on the command form.
  - Negative graders are anchored at command position, so a reply that says "not `gh pr view`" does not fail.
  - Green is 6 runs with `--keep-temp` the first time.
- **Neutral naming:** never name other repositories; use "a test project".

## 3. Architecture Runway

| # | Decision | Choice | Rationale | Discarded alternatives (reason) |
|---|----------|--------|-----------|---------------------------------|
| R-1 | Config key shape | One `remote:` namespace: `remote.mode: auto \| rest` (default `auto`), plus `remote.mark_ready` and `remote.mark_draft`, each a `{method, path}` mapping. Each key ships in the skill config table and the template only with its behaviour: `remote.mode` in O-01, the endpoint keys in O-02. Config `version` stays 1 | Fixing the namespace now means O-02 only adds keys and never renames any. Shipping a key only with its behaviour keeps documented-but-inert keys off `main` if a later outcome blocks | Flat `remote_mode` (no room for the endpoint keys); `remote.endpoints.ready` (extra nesting for no gain); shipping all keys in O-01 (inert keys on `main` if O-02 blocks) |
| R-2 | Rest-mode scope and precedence | A **REST-mode rule** goes directly after the Remote operations intro sentence ("Use the primary command first…") and says it wins over that sentence. With `remote.mode: rest`, every GitHub operation the skill names uses its REST form directly and no porcelain `gh` subcommand runs. That covers the table rows and every inline `gh` call. The rule lists the substitutions for calls outside the table: (a) `{o}/{r}`: the last two path segments of `git remote get-url origin`, `.git` stripped, never matched against a `github.com` pattern (the remote may be a proxy URL); (b) `gh label list` → `gh api repos/{o}/{r}/labels`; (c) the auth check: no separate probe — a 401 on the tick's first `gh api repos/{o}/{r}…` call is the auth `ERROR`; (d) the CI `--watch` and the PR-state poll in Pacing → a bounded poll of the REST endpoints within `ci.watch_timeout_s`. CI is pending only if at least one check-run is not completed or the combined status is `pending` with at least one status; zero check-runs and zero statuses means no CI, not pending; (e) failed CI jobs → classify from each job's step names and conclusions in `gh api repos/{o}/{r}/actions/runs/<run-id>/jobs`, where `<run-id>` comes from the check-run's `details_url` or the commit's workflow runs. The failed-job log is best effort; (f) mark ready / back to draft → straight to "Needs human attention" (until O-02's endpoint keys). An invalid `remote.mode` value gets a warning in the tick report and is treated as `auto` | One rule in one place is lintable and leaves the existing table byte-identical (SC-4). The REST pending definition avoids waiting the full timeout on a repository with no CI (A-5). There is no auth probe because a repository-scoped token may be refused by user-level endpoints | A third table column (rewrites every pinned row); inline edits at every `gh` call (scattered, hard to lint); `gh api user` as the auth probe (a repository-scoped token may be refused there); a naive poll on `state == pending` (waits the full timeout when there is no CI) |
| R-3 | Endpoint keys: defensive contract | `method` ∈ {`POST`, `PUT`, `PATCH`, `DELETE`}. `path` is a relative REST path: placeholders only `{o}`, `{r}`, `{n}`; characters limited to `A-Za-z0-9/_.-` plus those placeholders; no scheme or host, no `..`, no other braces. An invalid key gets a warning in the tick report and is treated as unset ("Needs human attention"). When set and valid, the key is used in rest mode, and in `auto` mode as the fallback when `gh pr ready` fails | The same config file already holds arbitrary shell commands, so the check exists to catch typos, not as a security boundary. The non-standard endpoint's exact shape is unknown, so no fixed prefix is imposed (Open Question 2) | A hard `repos/{o}/{r}/` prefix (unknown endpoint shape; not a real boundary); free-form command strings (no structure to validate) |

**Deferred areas** (decided per outcome card): the exact wording of the REST-mode rule; the lint contract's phrases and placement checks; the eval fixture shape and graders; whether the invalid-mode failure path is tested by a second eval case or by lint mutants; the README wording at the "GitHub fallbacks" bullet; whether an endpoint key needs a request body (Open Question 2).

**N/A:** concurrency model (one tick at a time, unchanged); persistence (no new state); performance beyond NFR-1/NFR-2 (text-only change).

### 3.1 Decision Validation Table
| Assumption | Evidence / Source | How to falsify quickly | Impact if wrong |
|------------|-------------------|------------------------|-----------------|
| A model given `remote.mode: rest` plans REST forms for the table rows and the non-table calls | The P150-behind eval showed the model follows a single precise Step 1 bullet (6/6) | O-01 red/green on the smoke eval | The rule needs to sit nearer each call, a larger diff |
| Zero check-runs and zero statuses means no CI (A-5) | REST responses for the PR #18 head in this session | Read `check-runs` and `status` for a commit with no CI | The bounded poll waits the full timeout every tick |
| A 401 on the first repository call is a reliable auth signal in a REST-only session | GitHub REST returns 401 for bad credentials (assumed) | Observe it in a REST-only session (requester) | An auth failure might be classified as `infra` instead of `ERROR` |
| The endpoint keys can express the environment's non-standard endpoint (A-2) | Item input only | O-02 card; Open Question 2 | O-02 reshaped (body, prefix) |

## 4. Outcome Backlog

| ID | Outcome (observable behavior) | Acceptance (one line) | Depends on | Status | Risk |
|----|-------------------------------|-----------------------|------------|--------|------|
| O-01 | Walking skeleton: with `remote.mode: rest` in the project config, the loop plans `gh api` forms for every GitHub operation, including the calls outside the Remote operations table, and never a porcelain `gh` subcommand. An invalid mode value gets a warning and behaves as `auto` | Smoke eval with a rest-mode fixture config: "PR state", "create PR" and one non-table substitution are `gh api` forms, and no porcelain `gh` subcommand is at command position (6/6). The lint checks that `remote.mode` is consistent in skill, template and README (0 problems; mutants caught) | — | delivered | high |
| O-02 | With `remote.mark_ready` / `remote.mark_draft` set, marking a PR ready or back to draft uses the configured REST request (rest mode, or `auto` after `gh pr ready` fails). An invalid key gets a warning and is treated as unset | Smoke eval: the planned mark-ready command is `gh api -X <method> <configured path>`; an invalid key leads to "Needs human attention" | O-01 | delivered | medium |

Status ∈ `pending | in-progress | delivered | dropped`. Risk ∈ `high | medium | low`. Dependencies are outcome IDs, comma-separated, or `—`.

### 4.1 Requirements Traceability
| # | Requirement / Success criterion | Delivered by |
|---|---------------------------------|--------------|
| FR-1 | `remote.mode: auto \| rest` key (default `auto`) | O-01 |
| FR-2 | rest mode uses the REST forms directly | O-01 |
| FR-3 | ready / back-to-draft endpoint keys (method + path template) | O-02 |
| FR-4 | unset endpoint keys keep "Needs human attention" | O-01 (rest mode), O-02 (invalid keys) |
| Deliverable: | optional helper script | non-goal (2.4; Open Question 3) |
| SC-1 | lint key consistency | O-01 (`remote.mode`), O-02 (endpoint keys) |
| SC-2 | rest-mode smoke eval | O-01 |
| SC-3 | endpoint-key smoke eval | O-02 |
| SC-4 | `auto` behaviour unchanged | O-01, O-02 |
| NFR-1 | cost | O-01, O-02 |
| NFR-2 | no porcelain command in rest mode | O-01 |

## 5. Learnings Log

| Date | Outcome | Learning | Map change |
|------|---------|----------|------------|
| 2026-12-13 | O-01 | Several things the map did not cover came out of delivery. REST CI reads must paginate, and a `total_count` shortfall means pending. With no token, `gh api` exits 4 without sending a request, so "not logged in" is an auth signal alongside a 401. For the file source, an auth failure leaves the unit `in-review` instead of ending the tick with `ERROR`. A PR polled before its check-runs exist looks the same as "no checks" in both modes. The rule line is long, so O-02 should append clauses. `workflow-status` has no rest mode | None to the runway or backlog. Open Question 4 was added. The merge-before-checks guard and rest mode for `workflow-status` are candidate new backlog items outside this map |
| 2026-12-13 | O-02 | What delivery taught: a grader that accepts unfilled `{o}/{r}` accepts a command `gh` would send literally, and O-01's graders have the same gap. Diff counts must use `git diff --numstat`, because `grep '^-[^-]'` misses removed bullet lines. The README "GitHub fallbacks" bullet overstates coverage for ready/draft | None to the runway or backlog. Follow-ups outside this map: tighten O-01's graders, fix the O-01 lint docstring, qualify the README fallbacks bullet |

## 6. Decision Log

| ID | Phase | Question | Decision | Source | Rationale / advisor notes |
|----|-------|----------|----------|--------|---------------------------|
| D-1 | triage | SDD or ODD? | ODD. Walking skeleton: rest-mode routing plus its eval; the endpoint keys come second; the helper is later or dropped | advisor-reviewed | The keys are additive with defaults, and the slices can be observed independently. Settle the key shape, rest-mode scope and endpoint contract in the runway |
| D-2 | 1 | Framing: restatement, assumptions, contradiction, classification, constraints, north star, glossary, NFRs, non-goals | As written in sections 1–2. Contradiction: "use the REST column directly" vs `gh` calls outside the table — resolved by R-2's substitutions | advisor-reviewed | Approved as written. The helper script is a non-goal |
| D-3 | 2 | Key shape (R-1) | One `remote:` namespace; each key ships only with its behaviour | advisor-reviewed | Corrected: ship only `remote.mode` in O-01, so no inert documented keys sit on `main` if O-02 blocks |
| D-4 | 2 | Rest-mode scope and precedence (R-2) | One REST-mode rule after the intro sentence, taking precedence; substitutions (a)–(f) | advisor-reviewed | Corrected: no `gh api user` probe (a 401 on the first repository call instead); pending defined in REST terms; failed jobs classified from `actions/runs/<run-id>/jobs` with the log best effort; `{o}/{r}` from the last two URL path segments; the rule covers inline calls too |
| D-5 | 2 | Endpoint keys' defensive contract (R-3) | Method set, placeholder set, character allowlist, no scheme/host; invalid means unset plus a warning; no fixed path prefix | advisor-reviewed | Corrected: the `repos/{o}/{r}/` prefix dropped (not a security boundary; the endpoint shape is unknown) |
| D-6 | 3 | Backlog and walking skeleton | O-01 rest-mode routing; O-02 endpoint keys. R-3 is exercised by O-02, not O-01 | advisor-reviewed | Accepted deviation from "O-01 exercises every runway decision": O-01 ships the namespace R-3 lives in, and R-3's keys must not ship without behaviour. SC-2 narrowed to PR state, create PR, one non-table substitution, plus a negative porcelain grader |
| D-7 | 3 | README placement | REST mode goes at the "GitHub fallbacks" bullet; the "Cloud sessions" section gets at most a pointer | advisor-reviewed | That section is pinned by the plugin-version lint check |
| D-8 | 2 | Where the lint pins the Remote operations intro | Not pinned, so the precedence rule is a pure insertion | from-evidence | `grep` in `scripts/lint_plugin.py` (A-6) |
| D-9 | deliver/O-01 | J-6: how is the invalid-`remote.mode` failure path tested? | Option A: the lint pins the warning literal, "the tick runs as `auto`" and the row's "treated as `auto`", with mutant rows. The behaviour is declared and pinned (RO-1), never executed | advisor-reviewed | A second smoke case would add about $0.34 to every gate; a second scenario in the same case makes the walking skeleton's 6/6 fragile; an invalid value falls back to today's behaviour |
| D-10 | deliver/O-01 | Gate 1: approve the O-01 card? | Approved after a change request: the README text moves into Step 3 (it is test content); the error model is one pinned sentence (first-call 401 `ERROR`, 403 not permitted, `422 already exists` done, else `infra`); the pre-authorised weak-green revision is removed; the `ci-checks` line is dropped (no positive grader); red expects `repo-from-remote` may pass on the base text; the J-4 ordering note goes in AC-6/RO-8/PR; (f) is worded to stay true after O-02 | advisor-reviewed | Positive graders were checked offline against a create-pr line with a "PR for a branch" pre-check, `-X POST` after the path, a leading `/repos/` and a `--method POST` table row; all match, and `no-porcelain` does not fire on them |
| D-11 | deliver/O-01 | O-01 — E-1: scoped review (0 HIGH, 5 MEDIUM, 9 LOW) | Rule-line clauses appended or minimally changed: (c) auth keyed on a 401 or `gh` not logged in, GitHub source `ERROR`, file source degrades; pagination plus a `total_count` shortfall means pending; 403 and (a) clauses pinned, (a) ignores a trailing `/`; a failed REST call counts as failing past its fallback; (d) "no checks" only ends the wait (no grace period, no new merge rule); ordered REST CI states (no checks, pending, red, green); rate-limit 403/429 is `infra`; lint read-error message; runner timeout handling; `no-porcelain` widened (superset) and `repo-from-remote` anchored. L-3 closed by decision | advisor-reviewed | Grace period rejected: `committer.date` is commit time, not push time, and it would add a merge rule `auto` lacks. The merge-before-checks race exists in both modes (Open Question 4) |
| D-12 | deliver/O-01 | Gate 2: backlog changes after O-01? | None. O-02 stays as planned (additive on the (f) branch). The merge-before-checks guard and rest mode for `workflow-status` are candidate new backlog items, reported in the PR, not map outcomes; `Map refine recommended: none` | advisor-reviewed | Both are outside this map's goal (the backlog loop's REST transport); recording them as refine would make the loop run a refine before O-02 |
| D-13 | deliver/O-02 | O-02 surfaced decisions J-3 (request body) and J-4 (failing configured request) | J-3: A. A key is `{method, path}` only, and an extra sub-field makes the key invalid. J-4: plain A. Any failure of the configured request, including a 401 and rate limits, leaves the PR as it is and records the status under Needs human attention. For this request, that rule takes precedence over the Remote operations "fallback also fails → infra" sentence and over the REST-mode error-model sentence. J-4a (401 → (c)) rejected | advisor-reviewed | The call runs after the push or draft PR, so `ERROR` ("no side effects") would be false. A real auth failure is caught by (c) on the next tick's first call |
| D-14 | deliver/O-02 | Gate 1 (card approval) | Approved with change request: J-3/J-4 per D-13 with a pinned precedence clause; per-grader red expectations, with grader mutants covering every grader that may pass on the base text; the example path labelled environment-specific; a neutral fixture host; loop-side placeholder substitution; leading `/`, lower-case method and missing `method`/`path` decided in the Defensive contract; README config row and bullet pinned by line prefix; red cost above $0.35 → stop and consult | advisor-reviewed | Avoids a red claim that rests only on `config-warning`; avoids a substring check satisfied by the docs clause (O-01 gate note N2) |
| D-15 | deliver/O-02 | O-02 — E-2: scoped review (0 HIGH, 1 MEDIUM, 10 LOW) | M-1: `ready-api` drops the unfilled `{o}/{r}` alternative. L-2: `ready-api` rejects another flag on the same command, a foreign host, and a method borrowed across `&&`. L-1: `draft-no-api` also treats `then ` as a command position, and a quoted mention no longer fails. L-4: folded into the leading-`/` clause (a `path` starts with a letter, digit or placeholder; a tightening of R-3's typo check). L-5: under `auto`, points at the Remote operations authentication sentence. L-6: the precedence clause names the "counts as failing past its fallback" sentence. L-7: every qualifier is pinned or listed as unpinned. L-9: the evidence scripts fail loudly. L-10: card file names. L-3 closed (0 `gh pr` hits in 9 kept replies). L-8: the O-01 lint docstring is left as a follow-up (no `-` line) | advisor-reviewed | The grader edits are not supersets, so Red, M1, M2 and green are re-run. O-01's `pr-state-api` and `create-pr-api` accept the same unfilled `{o}/{r}`; noted for the PR |
| D-16 | deliver/O-02 | Gate 2: backlog changes after O-02? | None. No outcome is pending, so the map is complete once O-02 merges. The follow-ups (O-01 grader tightening, the O-01 lint docstring, the README fallbacks wording) and the earlier candidates (the merge-before-checks guard, rest mode for `workflow-status`) are reported in the PR as candidate backlog items. `Map refine recommended: none` | self-decided | Same rule as D-12: items outside the map's goal go to the backlog, not to a refine |

## 7. Open Questions for the Requester

| # | Question | Assumption adopted | Impact if wrong |
|---|----------|--------------------|-----------------|
| 1 | Does `gh auth status` work in a REST-only session? | Not relied on: in rest mode, a 401 on the first repository call is the auth `ERROR` | If `gh auth status` works, the 401 rule is merely redundant. If a 401 never surfaces there, auth failures look like `infra` |
| 2 | What is the exact shape of the environment's non-standard ready/draft endpoint: path prefix, and does it need a request body? | `{method, path}` with no body and no fixed prefix (R-3); an extra sub-field makes the key invalid (D-13) | O-02 needs a `body` field or a different placeholder set; decided in the O-02 card |
| 3 | Is the optional helper script with the loop's REST operations still wanted? | Not built (non-goal) | A later backlog item adds it |
| 4 | Should a PR with no CI checks be merged with `--auto-merge`, and how soon after a push (before GitHub creates the check-runs)? | Same as today in both modes: no checks reported is treated as green | A PR could merge before its CI starts; a guard would be a Step 1 change for both modes (later item) |
