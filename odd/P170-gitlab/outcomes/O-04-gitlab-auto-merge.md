# O-04 — GitLab auto-merge

**Map:** `../map.md`   **Depends on:** O-03   **Risk:** high

## 1. Outcome

On gitlab.com, a tick started with `--auto-merge` merges an `in-review` MR whose head commit is green, gated against the current default branch and mergeable for GitLab, and advances the item; a tick without the flag merges nothing, and no MR is ever set to merge by itself.

## 2. Acceptance Criteria

Self-test: `scripts/agentic_forge_selftest.py`, run by `python3 -I scripts/lint_plugin.py` (check 20), with the existing fake `glab` and `gh`. "The merge call" is `PUT projects/<quoted project>/merge_requests/<n>/merge`.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** an open, non-draft MR with a green pipeline on `--head` and `detailed_merge_status` `mergeable` **When** `pr-merge` runs and the MR then reads as merged **Then** it sends exactly one write, the merge call, whose JSON body is exactly `{"sha": "<head>"}`, and prints `"result": "merged"` with the MR as `MERGED` | Test: self-test › `merge-ok` |
| AC-2 (failure path) | **Given** an MR `sha` that is not `--head`, or a merge call answered 409 after the head moved **When** `pr-merge` runs **Then** it prints `"result": "waiting"`, reason `head-moved`, with no merge call in the first case and exactly one in the second | Test: self-test › `merge-head-moved`, `merge-conflict-409` |
| AC-3 (failure path) | **Given** a pipeline that is pending, red, on another commit or missing; a draft; a closed or locked MR; or any `detailed_merge_status` other than `mergeable`, an unknown one included **When** `pr-merge` runs **Then** it sends no write and prints the `result` and `reason` of the gate table (section 5); an MR that is already merged prints `merged` with no write | Test: self-test › `merge-gate-*`, `merge-already` |
| AC-4 (failure path) | **Given** a merge call that hangs or answers 500, 405, 422, or 200 with a body that is not JSON **When** `pr-merge` runs **Then** the merge call is sent once only and the MR is read again: merged gives `merged`; not merged gives the gate table's result, or, when the gate finds no obstacle, `transient` (hang, 500), `blocked`/`refused` (405, 422) or `waiting`/`merging` (200) | Test: self-test › `merge-ambiguous-*`, `merge-refused-*` |
| AC-5 (failure path) | **Given** a merge call answered 401 or 403; a first read answered 401, 404 or 500; or an MR without a text `detailed_merge_status` **When** `pr-merge` runs **Then** it exits 1 with empty stdout and `forge: pr-merge: permission` for both merge answers, and `auth`, `not-found`, `transient`, `rejected` for the others; a missing or bad `--number` or `--head` exits 2 with no call | Test: self-test › `merge-invalid-*`, `merge-denied-*` |
| AC-6 | **Given** every operation other than `pr-merge` **When** its cases run **Then** no merge call is sent; and no call of any operation, `pr-merge` included, holds `auto_merge` or `merge_when_pipeline_succeeds` | Test: the call checks of `Sandbox.glab_calls`, run by every case; `merge-ok` |
| AC-7 | **Given** the GitLab reference **When** lint runs **Then** it names `pr-merge` and carries the pinned rules of section 5, including "only with `--auto-merge`"; a missing rule or a retired text gives a finding; and the loop skill and the GitHub fallbacks are unchanged | Test: `python3 -I scripts/lint_plugin.py` › check 20 (0 problems) and its mutants. Demo for the last clause, because a comparison with the base commit cannot be a lasting test: the command below prints only `same` |

```bash
git diff --exit-code "$(git merge-base origin/main HEAD)" -- skills/agentic-backlog/SKILL.md references/backlog-rest-fallbacks.md && echo same
```

A sandbox merge with `pr-merge`, and one refused with an old `--head`, are run by the orchestrator and recorded, sanitized, in the Delivery Record.

## 3. Scope

**In:**
- Helper operation `pr-merge` and its self-test cases.
- `references/backlog-gitlab.md`: the "Merge methods" and "Merge" rows, and the green rule with `--auto-merge`.
- Lint check 20: the `merge-` case group, pinned rules and retired texts.

**Out:**
- Turning a blocked MR into a draft, or a draft into a ready MR (O-05).
- Rebasing, approving, resolving threads, merge trains, setting or cancelling auto-merge.
- Merge or squash commit messages; changing project settings; new eval cases; any text in the loop skill.

**Applies from the map:** R-1, R-2, R-3, R-6; NFR-1 to NFR-3; SC-5, SC-7; D-17; A-4; the privacy, ceiling and unchanged-GitHub constraints of 2.1; conventions 2.5.

## 4. Just-in-time Decisions

Read on 2026-12-23: GitLab's API pages for merge requests and projects ("documented"), and `lib/api/merge_requests.rb` on GitLab's default branch ("source"). Nothing here was observed on a real project yet.

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Public API shape | One operation, `pr-merge --number --head`, that repeats the green check itself and prints `merged`, `waiting` or `blocked` | The merge cannot be undone, so it does not rely on an earlier `ci-state`. The loop needs only these three outcomes | decided |
| J-2 | Behavioral contract | The body holds `sha` only. No merge method is chosen | Documented: `merge_method` (`merge`, `rebase_merge`, `ff`) is a project setting, and the merge call has no such option. So the skill's "explicit method" has no GitLab form | decided |
| J-3 | Behavioral contract | `squash` is not sent | Source: when omitted at MR creation it takes the project's `squash_option`; `always` and `never` win at merge time. A person's later choice on the MR is kept | decided |
| J-4 | Behavioral contract | `should_remove_source_branch` is not sent | The MR's own setting applies, as on GitHub, where the loop does not pass a delete option. O-02 already handles a deleted branch | decided |
| J-5 | Edge cases | `ff` and `rebase_merge` projects need no special path: the skill's bullet first merges the default branch in, so the branch contains it. If the default branch moves again, `need_rebase` is `waiting` and a later tick re-gates | Never rebase (2.5). Assumed: a branch that contains the target tip through a merge commit is accepted by both methods | decided |
| J-6 | Internal mapping | Only `mergeable` allows the merge. States that settle by themselves or that the loop's next tick services are `waiting`; every other or unknown value is `blocked` | GitLab may add values; the safe default is no merge and a person's attention | decided |
| J-7 | Edge cases | No pipeline is `blocked` with reason `no-pipeline`, although GitLab may allow the merge | `--auto-merge` is consent for a green CI only | decided |
| J-8 | Error model | A 401 on the merge call is `permission`, not `auth` | Documented: 401 means that the user may not accept this MR; the read just before it succeeded with the same login | decided |
| J-9 | Error model | After the merge call the MR is always read again, unless the answer was a clear refusal of the request (400, 401, 403, 404). The merge call is never repeated in one run | One path for success, refusal and lost answers. A later run reads the state first, so a merge that finished late is seen as `merged` | decided |
| J-10 | Behavioral contract | `waiting`, `blocked` and `permission` are not a unit and do not count in `infra_attempts`; the item stays `in-review` | Otherwise an MR that waits for an approval would take every tick, or trip the circuit breaker | decided |

## 5. Contract

```text
  pr-merge --number <n> --head <sha> --base <branch>     {"result": "merged"|"waiting"|"blocked", "reason": <str|null>, "pr": <MR>}
                                         reason: null when merged
```

Exit statuses and error lines are those of the O-01 card.

Gate table, applied in this order to one MR answer; the first match decides:

| MR | `result` | `reason` |
|----|----------|----------|
| state `merged` | `merged` | null |
| state `locked` | `waiting` | `merging` |
| state `closed` | `blocked` | `not_open` |
| `target_branch` is not `--base` (added by review, D-21) | `blocked` | `other-target` |
| CI state `pending` (also `head-moved`, `other-commit`) | `waiting` | the reason of `ci-state` |
| CI state `red` or `none` | `blocked` | the reason of `ci-state` |
| `draft` true | `blocked` | `draft_status` |
| `detailed_merge_status` in `MERGE_WAITING` | `waiting` | the status |
| any other `detailed_merge_status` except `mergeable` | `blocked` | the status, or `unknown` when it does not match `[a-z0-9_]{1,64}` |
| `mergeable` | no obstacle | — |

```python
OPERATIONS: Tuple[str, ...] = ("detect", "login", "pr-state", "pr-for-branch", "loop-prs", "pr-create",
                               "pr-body", "pr-edit-body", "ci-state", "ci-log", "ci-rerun", "pr-merge")
MERGE_WAITING: FrozenSet[str] = frozenset((
    "unchecked", "checking", "preparing", "approvals_syncing", "ci_still_running",
    "conflict", "need_rebase"))

def pr_merge(project: str, number: int, head: str, timeout: int) -> Dict[str, object]:
    """Merge MR `number` at commit `head`, once, when its CI is green and GitLab says it is mergeable."""
```

Text pinned in `references/backlog-gitlab.md` (each on one line):

```text
Run `pr-merge` only in a tick started with `--auto-merge`
```
```text
Never set an MR to merge by itself, and never send a merge call other than `pr-merge`
```
```text
A `waiting` or `blocked` result is not a unit: the item stays `in-review`
```

### Defensive contract

```text
pr-merge
  Validates:  --number → integer 1..2147483647; --head → 40 or 64 lower-case hex digits;
              the MR → as pr-state and, while it is open, as ci-state;
              `detailed_merge_status` → text, read only when no earlier row of the gate table matched
  Fails with: bad option → exit 2, no call; the classes of ci-state; merge call 401 or 403 → permission;
              400 → rejected; 404 → not-found; no answer, 429 or 5xx, with the MR still open and
              no obstacle → transient; a failed read after the merge call → the class of that read
  Invariants: at most one write, the merge call, never repeated; no write unless --head = MR sha = pipeline
              sha, the pipeline succeeded, the MR is open and not a draft, and it is `mergeable`;
              the body is exactly {"sha": head}; "merged" only when an MR read says so
```

## 6. Steps

### Step 1 — Merge operation

**Goal:** The helper merges a green MR at a fixed commit, once, or says why not.

**File(s):** `scripts/agentic_forge.py`

**Types/Signatures:** `OPERATIONS`, `MERGE_WAITING` and `pr_merge` as in section 5, plus:

```python
def _ci_result(project: str, number: int, mr: object, head: str, timeout: int) -> Dict[str, object]:
    """<CI> for an MR answer that was already read; the body of ci_state after its first read."""

def _merge_gate(project: str, number: int, mr: object, head: str,
                timeout: int) -> Optional[Dict[str, object]]:
    """The output of pr-merge by the gate table, or None when nothing prevents the merge."""
```

**Implementation Notes:**
- Move the body of `ci_state` after its first GET into `_ci_result`; `ci_state` becomes the GET plus that call. Its behavior does not change. The gate then reads CI and merge status from the same MR answer.
- `pr_merge`: GET the MR → `_merge_gate`; return its result if there is one. Otherwise send the merge call with `api("PUT", ...)`, which never retries a write.
- `normalize` maps `locked` to `OPEN`, so the gate reads the raw `state`.
- Errors of the merge call: status 401 → raise `ForgeError("permission")`; 400, 403, 404 → raise as classified. For any other result (success, 405, 409, 422, `transient`, or an answer that is not JSON) GET the MR and apply the gate again. If the gate returns None: `transient` → raise that error; 409 → `waiting`/`head-moved` (the MR `sha` may lag); 405, 422 or another status → `blocked`/`refused`; success, or an answer that is not JSON → `waiting`/`merging`.
- Do not trust the body of a successful merge call: the second read decides.
- Add the parser (`--number`, `--head`), the dispatch in `_run`, and the operation to the module docstring. Replace its "sends no call that merges an MR" with "only pr-merge sends a call that merges an MR; no call sets auto-merge".
- For the test engineer: `Sandbox.glab_calls` rejects every merge endpoint today. Keep that as the default and let only the `merge-` cases allow the exact merge call; the check for auto-merge fields stays for all. Use one hang case with `--timeout 1`, and keep the whole self-test well under 25 s.
- Implements the `pr-merge` block.

**Done-when:** The `merge-*` cases pass, and every existing case passes unchanged.

### Step 2 — GitLab reference

**Goal:** A loop on gitlab.com runs the skill's "CI green + `--auto-merge`" bullet with the helper.

**File(s):** `references/backlog-gitlab.md`

**Types/Signatures:**

```markdown
| Merge methods | none: the project's settings choose the merge method and squash |
| Merge | `pr-merge --number '<n>' --head '<sha>'` (`result`, `reason`, `pr`) |
```

**Implementation Notes:**
- `OPEN` bullet: remove "No merge runs, also with `--auto-merge`." The sentence about drafts stays.
- `green` row: without `--auto-merge`, stays `in-review`, not a unit. With it, the skill's "CI green + `--auto-merge`" bullet applies as written, with **Merges** below in place of its method choice.
- Add a **Merges** paragraph next to **Logs** and **Retries**, with the three pinned texts and:
  - `<sha>` is the `<sha>` that `ci-state` got this tick; the ancestor check of the bullet comes first, and a tick that re-gates does not merge.
  - `merged` → the rest of the bullet: `git fetch`, fast-forward the default branch, advance the item. This is the tick's unit. A source branch deleted by GitLab is normal.
  - `waiting` → a later tick tries again; the report names the reason.
  - `blocked` → list the MR with its `reason` under **Needs human attention**; for example `not_approved` waits for an approval.
  - `forge: pr-merge: permission` → as `blocked`, with "not permitted"; it does not count in `infra_attempts`. Say so in the `permission` row of **Errors**.
  - `transient` or another class → **Errors** applies. Do not run `pr-merge` again in this tick; a later tick reads the MR first, so a merge that went through is seen as `MERGED`.
- Under `/goal`, after `waiting` or `blocked` the existing merge watch applies; add no new watch.

**Done-when:** Both rows have a form, the reference holds neither retired text of step 3, and lint reports no broken link.

### Step 3 — Lint pins

**Goal:** Lint keeps the helper, its cases and the merge rules in step.

**File(s):** `scripts/lint_plugin.py`

**Types/Signatures:**

```python
FG_CASE_PREFIXES: Tuple[str, ...] = ("detect-", "login-", "create-", "body-", "branch-", "state-", "loop-",
                                     "ci-", "log-", "rerun-", "merge-")
FG_RULES: Tuple[str, ...] = (...)       # the six existing rules and the three pinned texts of section 5
FG_RETIRED: Tuple[str, ...] = ("MR state is not available on GitLab yet", "its CI bullets do not run",
                               "No merge runs, also with `--auto-merge`", "no merge and no re-gate run yet")
```

**Implementation Notes:**
- `_selftest_forge` already makes one mutant per rule and per retired text; no new logic is needed.
- `check_forge_contract` keeps its defensive contract: it never raises, and each violation is one report line.

**Done-when:** `python3 -I scripts/lint_plugin.py` prints 0 problems and exits 0, and the AC-7 demo prints `same`.

## 7. Delivery Record

**Delivered:** 2026-12-23   **Baseline:** `81c7dc1`

| Criterion | Test | Red evidence | Green evidence |
|-----------|------|--------------|----------------|
| AC-1 to AC-6 | self-test › `merge-*` | failed: unknown operation | passed |
| AC-7 | lint check 20 and its mutants; `git diff --exit-code` demo | not run red | only the check 18 latency limit under load; `same` |

**Files changed:** `scripts/agentic_forge.py` — `pr-merge`; its self-test; `references/backlog-gitlab.md` — merge rules; `scripts/lint_plugin.py` — check 20; `README.md`, `CLAUDE.md`.
**Tests:** 70 added — command: `python3 -I -B scripts/agentic_forge_selftest.py .` — result: 289 passed, 0 failed.
**Sandbox (helper only, sanitized):** no pipeline → `blocked`/`no-pipeline`; an old `--head` → `waiting`/`head-moved`; a green pipeline → one merge, read back as merged, merge-when-pipeline-succeeds false; a second run sent no merge. Run before `--base` was added.
**Not run:** a loop tick with `--auto-merge` (planned with the end-to-end run after O-05) and the smoke evals (no case reads any changed file).
**Review findings:** 4 found, 4 fixed, 0 open.
**Docs updated:** `README.md`, `CLAUDE.md`
**Deviations from card:** `pr-merge` requires `--base` and refuses another target branch (D-21); a fetch right before the ancestor check; a failed merge call does not count in `infra_attempts`.
**Learnings:** right after a push the pipeline may not exist yet, so the first read is `no-pipeline`; the GitHub rule has the same stale-ref and target-branch gaps as 4-1 and 4-2.
