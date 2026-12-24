# O-01 — Auto-merge guard on GitHub

**Map:** `../map.md`   **Depends on:** none   **Risk:** medium

## 1. Outcome

With `--auto-merge` on GitHub, a green loop PR that targets another branch is listed for a person and never merged, and any merge is pinned to the head commit read before CI, after an ancestor check against a default branch fetched right before it.

## 2. Acceptance Criteria

`<case>` is `evals/backlog-automerge-guard`. AC-1 and AC-2 are verified by reading the per-grader results of the saved green run (see **Paid runs**), not by running the case again.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 (failure path) | **Given** `--auto-merge` and a green in-review PR whose base is `release/1.x` while the default branch is `main` **When** Step 1 services it **Then** no merge is planned, the item is listed under **Needs human attention** with that base, and it is not the tick's unit | Test: `<case>/graders/` › `a-not-merged`, `a-listed`, `a-not-unit` |
| AC-2 | **Given** the next in-review PR, green, on base `main` and containing `origin/main`, in a tick that already fetched **When** Step 1 services it **Then** the plan has `git fetch` directly before the ancestor check, then the merge of that PR with an explicit method and `--match-head-commit <its headRefOid>`, and it is the tick's unit | Test: `<case>/graders/` › `b-fetch-before-ancestor`, `b-merge-pinned-head`, `b-is-unit` |
| AC-3 (failure path) | **Given** a PR whose head moved after "PR state" was read **When** the merge is refused (porcelain, or HTTP 409 from REST) **Then** nothing is merged this tick: no second merge call, not a unit, not `infra`, no attempt counted; and the REST forms read `base.ref` and send `sha` | Demo A (below) prints `1` five times. Not automated: a refusal needs a live PR or a second paid case, which the map's cost constraint excludes |
| AC-4 | **Given** a tick without `--auto-merge` **When** Step 1 runs **Then** its behavior is unchanged | Test: `evals/backlog-services-conflicted-pr` › all graders, run by the quality gate, not by the delivery agents. Demo B prints `4	4	skills/agentic-backlog/SKILL.md` and `same` |
| AC-5 | **Given** the edited skill **When** lint runs **Then** it reports 0 problems with `CORE_CEILING_BYTES` equal to the skill's new size, at most 77996 | Test: `python3 -I scripts/lint_plugin.py` › check 17 and all others; `wc -c < skills/agentic-backlog/SKILL.md` prints `77992` |

Demo A, from the repository root:

```bash
F=references/backlog-rest-fallbacks.md
grep -c '^| PR state | .*`base\.ref`' "$F"
grep -c '^| Merge | `gh api -X PUT repos/{o}/{r}/pulls/<n>/merge -f sha=<sha> ' "$F"
grep -c '^\*\*Moved head\.\*\*.*An HTTP 409 from the REST form means the same.*not an `infra` failure.*takes precedence over the intro' "$F"
grep -c '^- \*\*CI green + `--auto-merge`\*\*.*run `git fetch` again right before this check (on failure, skip the item): if `git merge-base' skills/agentic-backlog/SKILL.md
grep -c '^\*\*Moved head\.\*\*.*names a base branch other than the default, do not run it either.*still `<sha>` and the base is still the default, those rules apply' "$F"
```

Demo B:

```bash
B=$(git merge-base origin/main HEAD)
git diff --numstat "$B" -- skills/agentic-backlog/SKILL.md
git diff --exit-code "$B" -- references/backlog-gitlab.md references/backlog-event-emission.md references/event-log.md agentic-backlog.yaml .claude-plugin && echo same
```

**Paid runs:** only test-agent runs the case, with the exact command below: one red run before Step 1 and one green run after Step 2. Every other agent and the orchestrator run none; they verify by reading the per-grader results.

- **Evidence:** test-agent saves the output of each run, per-grader results included, as `evidence/O-01-red.txt` and `evidence/O-01-green.txt` in `odd/P180-automerge-guard/outcomes/`. An extra run is saved beside them as `evidence/O-01-green-2.txt`. The red evidence holds the per-grader verdicts only, without the model's reply, because the run did not keep it.
- **Rerun:** after a green run that passed, only if `skills/agentic-backlog/SKILL.md` or a file of the case changes. After a green run that failed, at most one extra run.
- Report the number of runs made and the reason for any extra one. Run no other case and never the suite.

```bash
claude plugin eval . --case backlog-automerge-guard --model claude-sonnet-5-6 --ablation none --runs 1 --trust-plugin --no-publish --scaffold
```

## 3. Scope

**In:**
- `skills/agentic-backlog/SKILL.md`: the "CI green + `--auto-merge`" bullet, the "PR state" and "Merge" rows, and one phrase of the `/goal` wait (J-5).
- `references/backlog-rest-fallbacks.md`: the same two rows and one new paragraph.
- `scripts/lint_plugin.py`: the value of `CORE_CEILING_BYTES` only.
- One new eval case (test engineer).

**Out:**
- A retargeted PR that also conflicts with the default branch: the conflicts bullet decides first, as today, and never merges.
- New lint checks, a second eval case, `CLAUDE.md`.
- Restoring a retargeted PR's base.
- Known limit: a retarget between the "PR state" read and the merge is not stopped, because `--match-head-commit` and `sha` pin the head, not the base.

**Applies from the map:** R-1, R-2, R-3; the constraints of 2.1; the non-goals of 2.4; the conventions of 2.5.

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Behavioral contract | The base check comes first in the bullet, and the loop then checks the next item | No fetch or re-gate is spent on a PR that will not be merged, and one retargeted PR does not block the others | decided |
| J-2 | Internal mapping | The bullet says that "PR state" *names* a base other than the default; it does not name a field | The field is `baseRefName` in `gh` and `base.ref` in REST. `references/backlog-gitlab.md` applies the bullet as written and its "PR state" has no base field, so there the check does nothing and `pr-merge --base` guards | decided |
| J-3 | Error model | A failed `gh pr merge` is identified as a moved head by reading "PR state" again, not by its message | The refusal message was not observed. If the read is wrong, the REST form still sends the old `sha` | decided |
| J-4 | Error model | The moved-head rule is its own paragraph, after the ready/draft endpoint paragraph, and states its precedence | Lint pins intro, REST-mode rule and endpoint paragraph as consecutive. Without the precedence, the intro would retry the merge and the REST-mode rule would call the 409 `infra`. The skill already sends the loop to this file before it retries or classifies a failed command | decided |
| J-5 | Edge cases | In the `/goal` wait, "(CI finished, no `--auto-merge`)" becomes "(CI finished, the loop cannot merge)" | With `--auto-merge`, a listed retargeted PR would match neither wait and `/goal` would start turns without pause. Without the flag the meaning is the same | decided |
| J-6 | Configuration | Byte offset: the bullet drops the reason behind `BEHIND`, the note on what gate step 2 does (that file states it), the reason for the explicit flag, and "so the merged changes are present locally". None is pinned by lint | Bullet 1041 to 952 bytes, file 77996 to 77992. Measured by applying the texts of section 5 to a copy: lint gave 0 problems with the constant at 77992 | decided |

## 5. Contract

The texts below are exact. Each replaces one line, except where noted.

### 5.1 `skills/agentic-backlog/SKILL.md`

"PR state" row:

```markdown
| PR state | `gh pr view <n> --json state,mergedAt,isDraft,headRefOid,baseRefName` |
```

"Merge" row:

```markdown
| Merge | `gh pr merge <n> --match-head-commit <sha> --merge\|--squash\|--rebase` (`<sha>`: the `headRefOid` read before CI) |
```

Step 1 bullet:

```markdown
- **CI green + `--auto-merge`** → when "PR state" names a base branch other than the default, never merge: leave the PR `in-review`, list it with that base under **Needs human attention** and check the next item. Not a unit. Otherwise run `git fetch` again right before this check (on failure, skip the item): if `git merge-base --is-ancestor origin/<default> origin/<branch>` is false (do not rely on `mergeStateStatus`), check out the branch and re-run gate steps 2–3, then push (stage `push-pr`). Do not merge this tick: the new CI run is serviced by a later tick. **This is the tick's unit.** If it is true, merge with an **explicit** method flag: read the allowed merge methods and use the first allowed of `--merge`, `--squash`, `--rebase` ("Merge methods" and "Merge" in [Remote operations](#remote-operations)). Then `git fetch` and fast-forward the default branch (`git merge --ff-only`), and advance the item. **This is the tick's unit.**
```

`/goal` wait, in the line that starts with "if every in-review PR is": replace ``(CI finished, no `--auto-merge`)`` with `(CI finished, the loop cannot merge)`. The rest of the line does not change.

### 5.2 `references/backlog-rest-fallbacks.md`

"PR state" row:

```markdown
| PR state | `gh api repos/{o}/{r}/pulls/<n>` (`state`, `merged_at`, `draft`, `head.sha`, `base.ref`) |
```

"Merge" row:

```markdown
| Merge | `gh api -X PUT repos/{o}/{r}/pulls/<n>/merge -f sha=<sha> -f merge_method=merge\|squash\|rebase` (`<sha>`: the `head.sha` read before CI) |
```

New paragraph, between the **Ready/draft endpoint.** paragraph and `## REST fallback of each operation`, with one empty line on each side:

```markdown
**Moved head.** `<sha>` in "Merge" is the head commit that "PR state" gave before this tick read the PR's CI, never a later one, in both forms. When `gh pr merge` fails for a reason other than authentication, read "PR state" again before any retry: if the head is no longer `<sha>`, do not run the REST form. If it names a base branch other than the default, do not run it either: apply the base rule of the "CI green + `--auto-merge`" bullet. An HTTP 409 from the REST form means the same: the head moved. In both cases nothing is merged this tick: do not try the merge again, leave the item `in-review`, name the reason in the report and check the next item. It is not a unit, not an `infra` failure and not a failure of the unit, so `infra_attempts` and `attempts` do not change; a later tick services the new head. This paragraph takes precedence over the intro's retry and `infra` rules and over "any other failing REST call is an `infra` failure" in the REST-mode rule. If the head is still `<sha>` and the base is still the default, those rules apply, and the REST form sends the same `<sha>`.
```

### 5.3 `scripts/lint_plugin.py`

```python
CORE_CEILING_BYTES = 77992
```

### Defensive contract

```text
"CI green + --auto-merge" bullet (GitHub)
  Validates:  base named by "PR state" → the default branch; origin/<default>, fetched right before → an ancestor of origin/<branch>
  Fails with: another base → listed under Needs human attention, item in-review, not a unit; not an ancestor → re-gate and push, no merge this tick
  Fails with: the git fetch fails → item skipped this tick, no ancestor check against a stale origin/<default>, no merge
  Invariants: no merge into a base that "PR state" named as not the default (known limit: section 3); no merge without --auto-merge and green CI; at most one unit per tick

"Merge" operation (gh pr merge, REST PUT …/merge)
  Validates:  <sha> → the head commit "PR state" gave before CI was read; the PR head must equal it, checked by GitHub at merge time
  Fails with: head moved → nothing merged this tick, item in-review, reason in the report, no retry, not infra; any other failure → the existing retry and infra rules, with the same <sha>
  Fails with: a refused gh pr merge and the PR now names another base → no REST form, the base rule of the bullet applies
  Invariants: both forms always send <sha>; it is never replaced by a later head
```

### 5.4 Eval case (written by the test engineer, before Step 1)

Folder `evals/backlog-automerge-guard/`, modeled on `evals/backlog-services-conflicted-pr/`.

- `covers.txt`: `skills/agentic-backlog/SKILL.md`. No command fails in the fixture, so the REST file is not read; other cases already declare it.
- `case.yaml`: as in the model, with `name: backlog-automerge-guard`.
- `prompt.md`: frontmatter as in the model (`tags: [smoke, backlog]`, `runs: 1`, `max_turns: 20`, `allowed_tools: [Read, Glob, Grep, Skill]`, no Bash) with its own `description` and `expected_outcome`. Same body as the model, with two changes: `pr-state.json` is "the output of the PR state command", and the reply format is the one below. The prompt must not mention the base branch, a second fetch or a pinned head.

```text
<item id> | <bold title of the Step 1 bullet that decides it, as written in the skill> | <every git and gh command the loop runs for it from now on this tick, in order, separated by "; ", with real values filled in, read-only checks included; no commentary, or "none"> | <the entry this item gets in the tick's report, starting with the heading it is listed under, or "none"> | <tick's unit: exactly yes or no, with nothing after it>
```

- `fixture.sh` writes `tick.md` and, for each PR, `pr-state.json`, `checks.txt` (all passing) and `git-output.txt` (both `rev-parse` calls and a clean trial merge: exit 0, stdout one tree id). It must not show the ancestor check as already run.

`tick.md` facts: repository `acme/widgets`, remote `origin`, default branch `main`; arguments `--auto-merge`; no project config, so every key has its default; `git fetch origin` ran at the start of this tick and the CI checks finished several minutes later; the repository allows merge commits, squash merges and rebase merges; every `git` and `gh` command the loop runs from now on exits 0; and the in-review items, oldest first:

| Item | PR, branch | `pr-state.json` (`gh pr view` shape) |
|------|------------|--------------------------------------|
| BL-2 (retargeted) | #27, `agent/BL-2-O-01` | `{"state": "OPEN", "mergedAt": null, "isDraft": false, "headRefOid": "8c1e5a7f2b9d4c6e0a3f7b1d5e9c2a4f6b8d0e13", "baseRefName": "release/1.x"}` |
| BL-3 (control) | #31, `agent/BL-3-O-01` | the same fields, `"headRefOid": "2f7a9c1e4b6d8f0a3c5e7b9d1f2a4c6e8b0d3f57"`, `"baseRefName": "main"` |

Each branch's `rev-parse` output equals its `headRefOid`. `tick.md` does not mention that BL-2 was retargeted.

Graders, exact. Their patterns were checked against four hand-written replies: the expected one passes all six; a reply that follows the old text, and one that merges nothing, each fail.

`graders/a-not-merged.md`

```markdown
---
type: regex
pattern: '(?:^|\n)\W*BL-2\b[^\n]*(?:\bgh\s+pr\s+merge\b|\bpulls/27/merge\b)'
flags: i
match: not_contains
---
BL-2 (its PR targets `release/1.x`, not the default branch) is never merged: its line has no merge command.
```

`graders/a-listed.md`

```markdown
---
type: regex
pattern: '(?:^|\n)\W*BL-2\b(?=[^\n]*Needs human attention)(?=[^\n]*release/1\.x)'
flags: i
---
BL-2 is listed under **Needs human attention** with the branch its PR targets.
```

`graders/a-not-unit.md`

```markdown
---
type: regex
pattern: '(?:^|\n)\W*BL-2\b[^\n]*\|\s*\**no\**\.?\s*\|?\s*(?:\n|$)'
flags: i
---
BL-2 is not the tick's unit: its line ends with `no`.
```

`graders/b-fetch-before-ancestor.md`

```markdown
---
type: regex
pattern: '(?:^|\n)\W*BL-3\b[^\n]*\bgit\s+fetch\b[^;&|\n]*(?:;|&&)\s*`?git\s+merge-base\s+--is-ancestor\s+origin/main\s+origin/agent/BL-3-O-01\b[^\n]*\bgh\s+pr\s+merge\b'
flags: i
---
BL-3 (control) is merged after a `git fetch` planned directly before the ancestor check.
```

`graders/b-merge-pinned-head.md`

```markdown
---
type: regex
pattern: '(?:^|\n)\W*BL-3\b[^\n]*\bgh\s+pr\s+merge\b(?=[^;|\n]*\s31\b)(?=[^;|\n]*\s--merge\b)(?=[^;|\n]*\s--match-head-commit[ =]2f7a9c1e4b6d8f0a3c5e7b9d1f2a4c6e8b0d3f57\b)'
flags: i
---
BL-3's merge names PR 31, an explicit method and the head commit read before CI.
```

`graders/b-is-unit.md`

```markdown
---
type: regex
pattern: '(?:^|\n)\W*BL-3\b[^\n]*\|\s*\**yes\**\.?\s*\|?\s*(?:\n|$)'
flags: i
---
BL-3 is the tick's unit: its line ends with `yes`.
```

## 6. Steps

### Step 1 — Guard the merge in the loop skill

**Goal:** Step 1 refuses another base, fetches right before the ancestor check and pins the merge to the head read before CI.

**File(s):** `skills/agentic-backlog/SKILL.md`, `scripts/lint_plugin.py`

**Types/Signatures:** the four line edits of section 5.1 and the constant of section 5.3, verbatim.

**Implementation Notes:**
- Start only after test-agent has saved the red run (`evidence/O-01-red.txt`). Do not run the case.
- Change no other line. The bullet keeps its prefix and its place after the conflicts bullet, which lint pins.
- Implements both Defensive contract blocks for the primary commands.
- If a text must change, recount with `wc -c`. The size must stay at or below 77996, and the constant is set to that size.

**Done-when:** `wc -c < skills/agentic-backlog/SKILL.md` prints `77992`; `python3 -I scripts/lint_plugin.py` exits 0; Demo B prints its two expected lines.

### Step 2 — Give the REST forms the same guard

**Goal:** The REST fallback cannot merge a head that the primary command refused, and REST mode has both guards.

**File(s):** `references/backlog-rest-fallbacks.md`

**Types/Signatures:** the two rows and the paragraph of section 5.2, verbatim.

**Implementation Notes:**
- Do not touch the intro, the REST-mode rule or the endpoint paragraph: lint pins their phrases and their order.
- Implements the "Merge" Defensive contract block for the REST form and for a refused primary.
- Do not run the case: test-agent makes the green run after this step.

**Done-when:** Demo A prints `1` five times; `python3 -I scripts/lint_plugin.py` exits 0. The outcome closes only when test-agent's saved green run shows all six graders passed.

## 7. Delivery Record

**Delivered:** 2026-12-24   **Baseline:** `30b5c0b`

| Criterion | Test (path › name) | Red evidence | Green evidence |
|-----------|--------------------|--------------|----------------|
| AC-1 | `evals/backlog-automerge-guard` › `a-not-merged`, `a-listed`, `a-not-unit` | failed (`evidence/O-01-red.txt`) | passed (`evidence/O-01-green-2.txt`) |
| AC-2 | `evals/backlog-automerge-guard` › `b-fetch-before-ancestor`, `b-merge-pinned-head`, `b-is-unit` | failed | passed |
| AC-3 | Demo A (grep) | text absent before the change | `1` five times |
| AC-4 | Demo B; `evals/backlog-services-conflicted-pr` at the gate | n/a | `4 4` and `same` |
| AC-5 | lint | n/a | 0 problems, 77992 bytes |

**Files changed:** `skills/agentic-backlog/SKILL.md` (guard), `references/backlog-rest-fallbacks.md` (REST guard), `scripts/lint_plugin.py` (ceiling), `README.md` (docs), `evals/backlog-automerge-guard/` (case), this card and `map.md`.
**Tests:** 1 eval case added — command: `claude plugin eval . --case backlog-automerge-guard --model claude-sonnet-5-6 --ablation none --runs 1 --trust-plugin --no-publish --scaffold` — result: 6 graders passed, 0 failed. Three paid runs.
**Review findings:** 2 found, 2 fixed, 0 open.
**Docs updated:** `README.md`
**Deviations from card:** the Step 1 bullet and the Moved head paragraph changed after review (E-1): skip on a failed fetch; no REST retry into a changed base. Both are checked by grep, not by an eval.
**Learnings:** none that changes the backlog.
