# Phase 2 — Green: apply the §3.4 diff and the docs edits (Sequential)

This phase makes check 12 green through three steps, and its problem count goes 19 → 5 → 2 → 0. It MUST start only after Phase 1's red evidence (lint red, grader table, fixture dry run, eval red) is recorded. Check 12, the eval case and its graders are not edited here (A-9). Every skill and README hunk comes from the extracted spec diff via `git apply --include` (Conventions "Applying the §3.4 diff verbatim", A-11); nothing is retyped. Conventions, the exact strings and the assumptions (A-n) are in `00-overview.md`.

---

## Step 2.1 — agentic-backlog: `blocked_at`, PR unblock, PR state block, Reconstruction, Remote operations, Step 1b pre-step, End of tick

**Goal:** The agentic-backlog skill specifies the file-source PR state block, its trusted reading in Reconstruction, the PR unblock route and the new Remote-operations rows, exactly as spec §3.4 (decisions 2–8, 10, 13; EC-1…EC-26).

**File(s):** `skills/agentic-backlog/SKILL.md`

**Types/Signatures:**

The spec §3.4 hunks for this file, applied with `git apply --include='skills/agentic-backlog/SKILL.md' "$SPEC_DIFF"`:

```text
@@ -73,7  Loop-managed fields per item: … `failed_stage` (…), `blocked_at` (UTC YYYY-MM-DDTHH:MM:SSZ of the latest
          transition to `blocked`, `date -u +%Y-%m-%dT%H:%M:%SZ`, kept when the item leaves `blocked`).
          The status list `status (…)` is untouched; the inserted text contains no `status (`.
@@ -92,7  state.json example: + "blocked_at": null   (the inflight `"stage":` line is untouched)
@@ -104,9 File source: Unblock bullet gains the PR route (label `agent:unblocked`, `/unblock <guidance>`, trust triple,
          newer than `blocked_at`) and the new restart rule (close the PR without merging first);
          new bullet **PR state block** (example line, Fields, Encoding, Writing, Loop PRs only, Validity,
          "never read from a comment", Precedence); Reconstruction rewritten: "Reconstruction reads the PR state
          block first", steps 1 Blocks / 2 Branches / 3 fresh-container globals, and the source per item.
@@ -146,16 Remote operations: idempotency sentence (+ "A PR state block is replaced in place, never added twice"),
          pending_sync sentence (+ file-source `pr-state-block`, `pr-label-remove`), "PR for a branch" row
          (+ isCrossRepository,author; REST head.repo.full_name, user.login), five new rows:
          | Loop PRs | | PR body | | Edit PR body | | PR labels and comments | | Labels on a PR |
@@ -277,7 tick start: "retry `pending_sync` writes (both sources)."
@@ -352,6 Step 1b: new paragraph **Unblock from the PR** (file source; bookkeeping, not a unit) before
          "Then pick the first item a human unblocked".
@@ -604,7 End of tick step 3: file source also rewrites the PR state block of every item whose block fields changed.
```

Defensive contracts of the exposed formats this step defines (wire formats and a trust-boundary rule; the skill text is their implementation):

```text
PR state block — `<!-- agentic-backlog-state <json> -->`, last line of a loop PR's body (wire format)
  Validates:  on read → exactly one line starting with the marker and ending with " -->"; the payload is a JSON
              object with version 1; branch == PR head; head is agent/<item> or agent/<item>-…; the PR is a
              loop PR (isCrossRepository false, author == `gh api user --jq .login`); never read from a comment
  Fails with: any validation failure → "no block", reason recorded in the report, branch step runs (EC-11; review-only, D-16/A-19);
              login unreadable → no loop PRs this tick, unfiltered "PR for a branch" (EC-23; review-only, D-16/A-19)
  Invariants: keys exactly LS_BLOCK_KEYS in order; one line; `<`/`>` in strings written as </> (EC-12);
              written only at End of tick, only when item.branch == PR head (EC-20, EC-26); state.json stays
              authoritative over the block (EC-5)

/unblock comment and agent:unblocked label on a loop PR (file source, trust boundary)
  Validates:  item status blocked and pr an open loop PR; label present and no pending `pr-label-remove` for the
              item (EC-15; review-only, D-16/A-19); or comment first line `/unblock` or starting `/unblock `, author_association in
              {OWNER, MEMBER, COLLABORATOR} + Collaborator permission (A-15), createdAt > blocked_at (missing blocked_at accepts no comment, A-15) (EC-1, EC-14; review-only, D-16/A-19)
  Fails with: untrusted or stale comment → ignored; read failure past REST fallback → not unblocked this tick,
              fallback recorded (spec §6.2; review-only, D-17/A-20); label removal failure → queued `pr-label-remove` (review-only, D-17/A-20)
  Invariants: result is exactly state `status: ready` (+ guidance from the newest trusted comment; empty text
              keeps guidance, EC-16); no event from the pre-step (Step 1b's `unblock` event as today)

pending_sync ops (file source, persisted in state.json)
  {"item": "<id>", "op": "pr-state-block", "payload": {"pr": <n>}}
  {"item": "<id>", "op": "pr-label-remove", "payload": {"pr": <n>, "label": "agent:unblocked"}}
  Validates:  none — internal, written only by the loop after a failed write
  Fails with: a retry that fails again stays queued (not a unit failure, not infra; EC-13, review-only, D-17/A-20)
  Invariants: a pr-state-block retry rebuilds from current state; a successful write drops every queued
              pr-state-block entry of the item (EC-25)
```

**Implementation Notes:**
- Extract the diff (Conventions), run `git apply --check --include='skills/agentic-backlog/SKILL.md' "$SPEC_DIFF"`, apply, then run `git apply --check -R` with the same include. No hand edits in this step.
- The `@@ -73,7` hunk replaces the whole `Loop-managed fields per item:` line. Check 9 reads that line's `status (…)` list; the inserted `blocked_at` text has no `status (`, so check 9 stays at 0 (verified while planning).
- New in-file links target existing anchors only: `#github-source`, `#end-of-tick`, `#remote-operations`, `#file-source`, `#step-1b--resume-unblocked-items` (check 5 stays at 0).
- Do not edit any block site to set `blocked_at` (A-13), the Result template, any `event:` marker, or the GitHub source section (decision 13, EC-22).
- After applying, the File source heading is still line 78 and the example line is line 112 on this tree (used by Step 3.1's mutant expectations).

**Done-when:**
- `git apply --check -R --include='skills/agentic-backlog/SKILL.md' "$SPEC_DIFF"` exits 0.
- `python3 -I scripts/lint_plugin.py` exits 1 and prints exactly these lines, with no problem from checks 1–11:

  ```
  skills/workflow-status/SKILL.md:1: loop-state contract: no '### 8. Handoff summary' heading
  skills/workflow-status/SKILL.md:1: loop-state contract: missing fixed string '/goal Run /agentic-backlog once per turn until a tick reports Status IDLE, STOPPED or ERROR, or stop after 30 turns'
  skills/workflow-status/SKILL.md:1: loop-state contract: missing fixed string 'isCrossRepository'
  README.md:1: loop-state contract: README does not mention '/unblock <guidance>'
  README.md:1: loop-state contract: README does not mention '<!-- agentic-backlog-state '
  lint_plugin: 5 problem(s); plugin version 1.4.1
  ```
- `grep -cE '^\| (Loop PRs|PR body|Edit PR body|PR labels and comments|Labels on a PR) \|.*gh api' skills/agentic-backlog/SKILL.md` prints `5`, and `git diff -U0 -- skills/agentic-backlog/SKILL.md | grep -c '"stage":'` prints `0`.
- `git diff --stat -- skills/workflow-status/ README.md CLAUDE.md evals/ .claude-plugin/ references/` is empty.

---

## Step 2.2 — workflow-status: `blocked_at`, PR state block read, loop-PR fields, unblock action, section 8 Handoff summary

**Goal:** workflow-status reads PR state blocks of loop PRs when `state.json` is missing, shows the file-source PR unblock action, and has the handoff summary with the `/goal` line (decision 9, SC-3).

**File(s):** `skills/workflow-status/SKILL.md`

**Types/Signatures:**

The spec §3.4 hunks for this file, applied with `git apply --include='skills/workflow-status/SKILL.md' "$SPEC_DIFF"`:

```text
@@ -22,17 What you read, item 1: state fields + `blocked_at`; pending_sync wording (GitHub-source labels and comments,
          file-source PR state blocks and label removals); new sub-bullet "File source with no `state.json` …":
          read the PR state block only from a loop PR (isCrossRepository false, author `gh api user --jq .login`),
          never from a comment, labelled "source: PR state block".
          Item 5: `gh pr list … --json …,isCrossRepository,author,body --limit 100`.
          Allowed read-only commands: + `gh api user`.
@@ -81,7  §2 Blocked items: file-source unblock action (label the draft PR `agent:unblocked`, or comment
          `/unblock <guidance>` as an owner, member or collaborator).
@@ -106,6 new report section before "## Result":
          ### 8. Handoff summary
          - one line per non-done item: `<id> — <status> — PR <url | none> — block: <…> — guidance: <…>`
          - pending human decisions (`kind — id — action`) or "none"
          - the goal line, verbatim, in a fence:
            /goal Run /agentic-backlog once per turn until a tick reports Status IDLE, STOPPED or ERROR, or stop after 30 turns
```

Defensive contract of the exposed report section and read rule:

```text
workflow-status "### 8. Handoff summary" and the PR-state-block read rule
  Validates:  a PR state block is read only from a loop PR's body, with the validity rule of the agentic-backlog
              File source (one marker line, JSON object, version 1, branch == head); `gh api user` read-only
  Fails with: invalid or untrusted block → the item shows no state from it (review-only, D-18/A-21); `gh auth status` failing → PR fields
              "not checked" (existing rule)
  Invariants: read-only (no write command added to the allowed list besides `gh api user`); no Result field
              added or changed; the goal line equals LS_GOAL byte for byte
```

**Implementation Notes:**
- Extract and apply exactly as in Step 2.1, with `--include='skills/workflow-status/SKILL.md'`.
- The Result template (`## Workflow Status Result`) and the "Plugin version pin" sub-bullet are not touched; the `@@ -106,6` hunk inserts section 8 before `## Result`.
- The goal line sits inside a fence in section 8. Check 12 row 10 matches raw substrings of the whole file, so the fence does not matter; row 9 needs the heading line itself outside any indentation change (`strip()` equality).

**Done-when:**
- `git apply --check -R --include='skills/workflow-status/SKILL.md' "$SPEC_DIFF"` exits 0.
- `python3 -I scripts/lint_plugin.py` exits 1 and prints exactly these lines, with no problem from checks 1–11:

  ```
  README.md:1: loop-state contract: README does not mention '/unblock <guidance>'
  README.md:1: loop-state contract: README does not mention '<!-- agentic-backlog-state '
  lint_plugin: 2 problem(s); plugin version 1.4.1
  ```
- `grep -cFx '### 8. Handoff summary' skills/workflow-status/SKILL.md` prints `1`.
- `git diff --stat -- README.md CLAUDE.md evals/ .claude-plugin/ references/` is empty.

---

## Step 2.3 — README (§3.4 hunks and the Lint bullet) and CLAUDE.md

**Goal:** The README documents the PR state block, `blocked_at`, the PR unblock route and the new restart rule, and both README and CLAUDE.md list check 12 (spec §3.4, §8.3). The lint reaches 0.

**File(s):** `README.md`, `CLAUDE.md`

**Types/Signatures:**

1. The spec §3.4 README hunks, applied with `git apply --include='README.md' "$SPEC_DIFF"`:

```text
@@ -805,7  file-source state paragraph: reconstructed from the loop's PRs and branches; hidden state block
          `<!-- agentic-backlog-state {...} -->` rewritten at the end of every tick; only the body of a PR the loop
          opened from this repository is trusted; comments never carry state.
@@ -817,6  state.json field table: + | `blocked_at` | … only `/unblock` comments made after it count |
@@ -829,10 unblock table: file-source blocked row + PR route (`agent:unblocked`, `/unblock <guidance>`, owners,
          members and collaborators); restart row: "Close its PR without merging, then delete …".
```

2. README `**Lint:**` bullet (line 1188), A-12. Replace the bullet's ending

```text
this README has the Cloud sessions section and the field).
```

with (exact text from spec §8.3, joined by ", and"):

```text
this README has the Cloud sessions section and the field), and the loop-state contract (the agentic-backlog File and GitHub source sections both name the state block marker and `agent:unblocked`; the skill carries the `/unblock` form, the trust rule, the loop-PR filter, the PR-state-block rows of Remote operations and a state block example with the full key set; workflow-status has the handoff summary and the recommended `/goal` condition, which this README also carries).
```

3. CLAUDE.md lint bullet, A-12. Replace

```text
heading and field list). Must exit 0.
```

with (exact text from spec §8.3):

```text
heading and field list), and the loop-state contract (check 12: the PR state block marker and `agent:unblocked` in both source sections of `skills/agentic-backlog/SKILL.md`, the `/unblock <guidance>` form, the `OWNER`/`MEMBER`/`COLLABORATOR` trust rule, `isCrossRepository`, five Remote-operations rows with REST fallbacks, the state block example's key set; workflow-status `### 8. Handoff summary` and the README `/goal` line in both files). Must exit 0.
```

Defensive contract: n/a. These are documentation edits that check 12 enforces; they expose no new symbol beyond the formats defined in Step 2.1.

**Implementation Notes:**
- Apply the README hunks first (`git apply --check`, apply, `git apply --check -R`), then make edits 2 and 3 with the Edit tool. Each `old_string` above occurs exactly once (verified while planning).
- The README `/goal` line at README line 698 already exists and is not edited (check 12 row 11 already finds it).
- The README "Key fields" table of Result blocks and the Cloud sessions section are not changed. Any new in-file link must resolve (check 5).

**Done-when:**
- `git apply --check -R --include='README.md' "$SPEC_DIFF"` exits 0.
- `python3 -I scripts/lint_plugin.py` exits 0 and prints `lint_plugin: 0 problem(s); plugin version 1.4.1`.
- `grep -cF 'loop-state contract (check 15' CLAUDE.md` prints `1`, and `grep -cF 'and the loop-state contract (the agentic-backlog File and GitHub source sections' README.md` prints `1`.
- `grep -cF '<!-- agentic-backlog-state ' README.md` ≥ 1 and `grep -cF '/unblock <guidance>' README.md` ≥ 1.
- `git diff --stat -- agentic-backlog.yaml agents/ references/ templates/ evals/ .claude-plugin/ scripts/agentic_events.py` is empty.
