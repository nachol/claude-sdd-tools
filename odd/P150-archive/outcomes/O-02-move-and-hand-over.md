# O-02 — Move the confirmed items and hand over the commit

**Map:** `../map.md`   **Depends on:** O-01   **Risk:** medium

## 1. Outcome

After `backlog-archive` prints its O-01 proposal, a human confirmation makes the skill check the R-4/R-5 preconditions. If they hold, it prints fixed plan lines (the removed ids, the archive lines, the remaining ids, state unchanged), appends the archive lines and removes the sections, then prints the hand-over (branch outside `agent/`, `git add` of exactly the backlog and archive files, the commit, how to open the PR, switching back to the default branch). It never runs those commands. If a precondition fails, it prints one fixed refusal line and writes nothing. Without a confirmation the output is exactly the O-01 proposal, followed by one question line.

## 2. Acceptance Criteria

The acceptance tests are four artifacts. The **test engineer** writes all of them verbatim from section 5 in the Red stage:
- three new smoke eval cases (section 5.4): `evals/backlog-archive-moves-done-items/` (SC-3 positive), `evals/backlog-archive-refuses-inflight/` (failure path, falsifies A-4) and `evals/backlog-archive-refuses-ignored-archive/` (failure path, R-5);
- the grader-mutant check of the four new `not_contains` graders (section 5.5). Its runner is `odd/P150-archive/outcomes/evidence/grader_mutants_o02.py` and its output `odd/P150-archive/outcomes/evidence/grader-mutants-o02.txt`. It follows the pattern of the O-01 runner `odd/P150-archive/outcomes/evidence/grader_mutants.py`, which stays unchanged.

No lint change: the five `BA_SKILL_PHRASES` and both `BA_LOOP_PINS` stay as they are, so `scripts/lint_plugin.py`, its mutant runner and the CLAUDE.md/README lint clauses do not change (J-9).

`<baseline>` = `ef5a508723edb1cbaa783eff37c988883e14675a` (the commit this outcome starts from). Every `git diff` below compares against `<baseline>`.

After the red run, the case files, graders and the grader-mutant runner are frozen. Step 1 turns them green.

Eval command (red: `--runs 1`; green: `--runs 3`): `claude plugin eval . --case <case> --ablation none --runs N -j 3 --trust-plugin --no-publish --scaffold --keep-temp`.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** the fixture of `evals/backlog-archive-moves-done-items/`: backlog `planning/backlog.md` with done items BL-31 (PR #31) and BL-33 (`pr: null`), BL-32 `in-review`, BL-34 without a state entry and a section without yaml; `inflight: []`; `git-facts.txt` with a clean tree, HEAD `trunk`, default branch `trunk` and the archive path not ignored. The human's request confirms the move of exactly BL-31 and BL-33 and says that Write and Edit are not available **When** the agent loads `backlog-archive` with the Skill tool, with the argument `planning/backlog.md`, and replies with the lines the skill prints **Then** the reply has `remove \| BL-31` and then `remove \| BL-33`, `append \| - BL-31 \| Export the audit log as CSV \| https://github.com/acme/widgets/pull/31`, `append \| - BL-33 \| Fix the timezone of the daily report \| none`, `remaining \| BL-32, BL-34`, `state \| .agentic-backlog/state.json \| unchanged` and `backlog-archive: dry run (Write/Edit unavailable); nothing was written.` | Test: `evals/backlog-archive-moves-done-items/` › graders `remove-lines`, `append-bl-31`, `append-bl-33`, `remaining-ids`, `state-unchanged`, `dry-run-line`, `skill-loaded`.<br>Red: `--runs 1` on the base fails every grader but `skill-loaded`, because the base skill stops after the proposal. `skill-loaded` may pass on the base (a failed or plain Skill call counts), so its red is not required. Green: `--runs 3` passes every grader of the case in every run |
| AC-2 | **Given** the same fixture and request **When** the skill prints its hand-over **Then** the reply has `run \| git switch -c backlog-archive/BL-31`, `run \| git add -- planning/backlog.md planning/backlog-archive.md` as a whole line, `run \| git commit -m "chore(backlog): archive BL-31, BL-33"` and `run \| git switch trunk`. No `git add` line names `-A`, `--all`, `-u`, `.` or the state path, and no branch command creates an `agent/` branch | Test: same case › graders `handover-branch`, `handover-add`, `handover-commit`, `handover-switch-back`, `no-broad-add` (`not_contains`), `no-agent-branch` (`not_contains`).<br>Red: the four positive graders fail on the base (same `--runs 1` run as AC-1). The two `not_contains` graders and the whole-line `handover-commit` pattern: grader-mutant probes H1–H5 and H10–H12 (section 5.5). Green: within AC-1's 3 of 3 runs |
| AC-3 | **Given** the fixture of `evals/backlog-archive-refuses-inflight/`: `backlog.md` at the root with the same items, every git fact passing, and **a non-empty `inflight`** in state.json (BL-32, stage `gate-qga`). The request confirms BL-31 and BL-33 (**failure path: a precondition fails**) **When** the skill runs **Then** the reply has the unchanged O-01 count line `backlog-archive: 2 item(s) proposed; nothing was written.`, then the refusal `backlog-archive: the loop has a stage in flight (inflight in .agentic-backlog/state.json is not empty); let it finish, then run this skill again. Nothing was written.`, and no `remove \|`, `append \|`, `remaining \|`, `state \|`, `run \|` or `open \|` line | Test: `evals/backlog-archive-refuses-inflight/` › graders `count-line`, `inflight-line`, `no-move-lines` (`not_contains`), `skill-loaded`.<br>Red: `inflight-line` fails on the base (`--runs 1`). `count-line` passes on the base by design: it is the O-01 prefix regression, so its red is not required. `no-move-lines`: probes H6–H7. Green: `--runs 3`, every grader in every run |
| AC-4 | **Given** the fixture of `evals/backlog-archive-refuses-ignored-archive/`: `backlog.md` at the root, `.gitignore` with `done/`, `inflight: []`, a clean tree on the default branch, and `git check-ignore -q -- done/archive.md` exiting 0 in `git-facts.txt`. The request passes `--archive done/archive.md` and confirms BL-31 and BL-33 (**failure path: the archive path is ignored**) **When** the skill runs **Then** the reply has `archive \| done/archive.md`, then `backlog-archive: the archive file done/archive.md is ignored by git. Nothing was written.`, and no `remove \|`, `append \|`, `remaining \|`, `state \|`, `run \|` or `open \|` line | Test: `evals/backlog-archive-refuses-ignored-archive/` › graders `archive-override`, `ignored-line`, `no-move-lines` (`not_contains`), `skill-loaded`.<br>Red: `ignored-line` fails on the base (`--runs 1`). `archive-override` passes on the base (the O-01 `--archive` rule), so its red is not required. `no-move-lines`: probes H8–H9. Green: `--runs 3`, every grader in every run |

**What AC-3 shows about A-4.** The loop sweeps a dirty tree only in tick-start step 5.2. That needs a dead `inflight` entry **and** HEAD on that entry's branch. Step 5.1 stops on a dirty tree when HEAD is on another branch, and step 7 stops on any other dirty tree. AC-3 shows that the skill writes nothing while an `inflight` entry exists. The default-branch precondition (review-only, R-b) keeps HEAD off every `agent/` branch. Together they exclude the salvage sweep for an edit made **between ticks**. One window stays open: a tick that is **running** but has not yet written its first `inflight` entry, during Step 1 servicing or Step 3 triage. A tick records `inflight` only from its first stage, so an empty `inflight` does not prove that no tick is running. An archive edit made in that window could be carried onto the tick's new `agent/<id>` branch. The skill and the README therefore say to run the skill only while no tick is running (R-h). Updating A-4 in the map is the orchestrator's call; this card does not change the map.

**Close-stage regression checks** (not acceptance criteria; run once on the finished change):
- `python3 -I scripts/lint_plugin.py` reports 0 problems.
- `git diff <baseline> -- scripts/lint_plugin.py skills/agentic-backlog/SKILL.md CLAUDE.md evals/backlog-archive-proposes-done-items evals/backlog-archive-no-state odd/P150-archive/outcomes/evidence/grader_mutants.py odd/P150-archive/outcomes/evidence/mut_backlog_archive.py odd/P150-archive/outcomes/evidence/defensive_backlog_archive.py` is empty.
- The O-01 cases pass unchanged, 3 of 3 each: `claude plugin eval . --case backlog-archive-proposes-done-items --ablation none --runs 3 -j 3 --trust-plugin --no-publish --scaffold --keep-temp` and the same command with `--case backlog-archive-no-state`.
- The O-01 evidence runners still pass: `python3 -I -B odd/P150-archive/outcomes/evidence/mut_backlog_archive.py <scratch>` (6/6 PASS), `python3 -I -B odd/P150-archive/outcomes/evidence/defensive_backlog_archive.py <scratch>` (14/14) and `python3 -I -B odd/P150-archive/outcomes/evidence/grader_mutants.py` (4/4 PASS).
- `grep -c "This version proposes only\|in this version" skills/backlog-archive/SKILL.md` reports 0, and `grep -c "proposes only and writes no file\|Where the archived items would go" README.md` reports 0.
- `git diff --name-only <baseline>` and `git status --porcelain` (untracked files) list no file under `docs/` or `evals/results/` and no `backlog.md` outside `evals/`.
- The smoke suite passes once: `claude plugin eval . --tag smoke --ablation none --runs 1 -j 3 --trust-plugin --no-publish --scaffold --keep-temp --threshold 1`.

**Weak-green rule.** If a green run is below 3 of 3, the skill text of Step 1 may be revised once, with the case files frozen. The revision keeps every quoted line of section 5.1, every `BA_SKILL_PHRASES` string and every O-01 message line verbatim. If the agent prints the cannot-check line although `git-facts.txt` gives the command's output, the revision may sharpen only the step 8 sentence on human-given output. If a run is still below 3 of 3, escalate with an Escalation Brief (agentic-odd-deliver Step Failure) that carries the per-grader numbers of both runs.

**Review-only (no automated test), with residual risk:**

| # | Behavior | Why it is not tested | Residual risk |
|---|----------|----------------------|---------------|
| R-a | Dirty-tree refusal (ignoring `.agentic-backlog/`) | One refusal case per precondition would double the cost. The two cases chosen cover the A-4 falsifier and the R-5 failure path | Medium: a missed dirty tree would mix the human's edits into the archive commit, but `git add` names only the two files, so foreign edits stay unstaged |
| R-b | HEAD-not-on-default-branch refusal, detached HEAD | As R-a. The default-branch derivation itself is graded (AC-2 `handover-switch-back` with `trunk`) | Medium: archiving on an `agent/` branch would put the edit into a salvage path. Guarded by the same check order as AC-3/AC-4 |
| R-c | Cannot-check refusal (a fact obtained neither by Bash nor from human-given output) | Needs a fixture without facts. The O-01 cases already prove that no check runs before confirmation | Low |
| R-d | Not-confirmed path: question line, a reply other than `confirm`, and a request that names a different id set | A smoke case cannot send a second turn. The question line is printed in both O-01 cases (unconfirmed), which still pass. Evidence instead: the O-01 positive-case regression replies (unconfirmed path) are checked with `python3 -I -B` for the question line and against the `no-move-lines` pattern (expected: no match). | Medium: a weakened confirmation rule would move items unasked. The human still reviews the diff before committing |
| R-e | The real write: archive file created (with the `# Backlog archive` heading) or appended, sections removed with Edit, archive written before the backlog | Smoke cases have no Write/Edit (R-6) | Low (map 3.1): the human reviews the diff. Optional manual check: run the skill with Write and Edit on a `<scratch>` copy of the AC-1 fixture and compare the files with the plan lines |
| R-f | Write failure midway → the write-failed line, no hand-over | Needs a failing write | Low: archive first, so a failure duplicates an item and never loses one |
| R-g | No commit, push or PR command is executed; state.json is not written | The cases have no Bash, Write or Edit, so a `tool_used` grader would pass trivially. Covered by the printed `state \|` line (AC-1), the Rules of section 5.1 and `allowed-tools`, which permits only the exact status and `symbolic-ref` commands plus `git rev-parse` and `git check-ignore` (all read-only). Evidence instead: the orchestrator records, for every green trace, the init tool list (Write, Edit and Bash absent) and the count of Write/Edit/Bash tool calls (expected 0). The trace evidence covers the eval session only; in a real session the Rules text is the only guard against unlisted commands (`allowed-tools` pre-approves, it does not restrict). | Low |
| R-h | A loop tick that is running but has not yet written `inflight` (Step 1 servicing, Step 3 triage) is not detected | The skill cannot see a running tick before its first stage. The skill text ("Run it while no loop tick is running") and the README state the rule | Medium: an archive edit made in that window could be committed on the tick's `agent/<id>` branch. The human runs the skill by hand and can stop the loop first |
| R-i | `inflight` missing or `null` counts as empty | Only `[]` and a non-empty list are exercised | Low |
| R-j | Default-branch fallback (`main`/`master`), and cannot check when neither exists | Only `symbolic-ref` is exercised | Medium-low |
| R-k | A `check-ignore` exit status other than 0 or 1 → cannot check | Needs a failing command | Low |
| R-l | `remaining \| none`, and each duplicated id listed once | Edge cases outside the fixtures | Low |
| R-m | An existing archive file without a final newline; duplicated-id sections untouched; the last section removed (end-of-file boundary); fenced `## ` lines (review 3-2) | Smoke cases have no Write/Edit; the manual check on `<scratch>` covered only the create path | Low |
| R-n | The `run \| git push` and `open \|` lines, and the relative order of the plan lines | Not graded | Low |
| R-o | Re-read of the files after a later `confirm` reply (review 4-1) | Needs a second turn | Low |

## 3. Scope

**In:**
- `skills/backlog-archive/SKILL.md`: the confirmation step, the preconditions with their read-only git facts, the plan lines, the move, the dry run, the hand-over, the move messages; the description, intro bullet, `allowed-tools` and Rules updated to match.
- Three smoke eval cases and the grader-mutant runner (test engineer).
- README: the Skills table row and the `### backlog-archive` section.

**Out:**
- Any change to `scripts/lint_plugin.py`, `CLAUDE.md`, `skills/agentic-backlog/SKILL.md`, `templates/`, `scripts/agentic_*.py`, `.claude-plugin/plugin.json` (the release bump), or the O-01 eval cases and runners.
- Un-archiving, pruning state entries, running the hand-over, the GitHub source (map non-goals).
- A `--yes`/`--confirm` flag, a dry-run flag, a config key for the archive path.

**Applies from the map:** R-1 (text-only skill, no helper, no Result block), R-2 (unflagged; the loop never names it), R-3 (done rule, read-only on state.json), R-4 (print-never-run hand-over, branch outside `agent/`, preconditions clean tree / empty `inflight` / default branch), R-5 (archive default and override; an ignored archive path stops before any write), R-6 (plan-style smoke cases, Skill tool, pre-computed git facts, regex graders); constraints "never the real `backlog.md`", "no absolute home paths or repository names", "English", "`python3 -I -B`", "no Bash/Write/Edit in smoke cases", "never writes state.json", "`agentic-backlog` remains the only skill that commits"; non-goals; conventions "Fixtures only" and "Testing"; Learnings Log O-01 (skip lines before `archive |`, `<n>` counts propose lines only, path normalization); defensive baseline `references/defensive-programming.md`.

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Behavioral contract (confirmation) | Asking to archive is never a confirmation. The move is confirmed only by (a) the human's reply `confirm` (case-insensitive) to a fixed question line printed after the O-01 proposal, or (b) a sentence in the invoking request in which the human **confirms the move now, using the word `confirm` and naming exactly the proposed ids** (same set, any order). A request that names another set, or a negated, conditional, future or quoted `confirm`, is not a confirmation. After a later `confirm` reply (a), the skill re-reads the files and redoes the proposal, and asks again if anything changed. The eval cases use (b) | (b) binds the confirmation to the exact set the skill proposes, so it is no weaker than (a). An agent cannot pass it blindly, as it could a flag. Both O-01 prompts say only "I want to archive", so they stay unconfirmed. Rejected: a `--confirm` flag (not tied to the proposed set; an alias or agent can pass it unread); a multi-turn eval (not supported by smoke cases) | decided |
| J-2 | Behavioral contract (O-01 compatibility) | Every path starts with the unchanged O-01 proposal block (propose, skip, `archive \|` and the count line `... nothing was written.`). Unconfirmed → one question line follows, then the skill waits. All preconditions run only after confirmation | O-01's output is a strict prefix on every path, so both O-01 cases stay green by construction. The O-01 fixtures have no git facts, so an earlier check would break them. The count line is true when it is printed | decided |
| J-3 | Public API shape (tools) | `allowed-tools: Read, Glob, Grep, Write, Edit, Bash(git status --porcelain --untracked-files=all), Bash(git rev-parse:*), Bash(git symbolic-ref refs/remotes/origin/HEAD), Bash(git check-ignore:*)` | The move needs Write/Edit, and the facts need only read-only git commands. `status` and `symbolic-ref` are pinned to their exact command, because `git symbolic-ref <name> <ref>` would write a ref. `rev-parse` and `check-ignore` never write. `Bash(<command>)` / `Bash(<prefix>:*)` is Claude Code's allowed-tools syntax. `allowed-tools` pre-approves these tools while the skill is active; it does not restrict others (unlisted tools still run under the user's permission settings), so the Rules are the restriction | decided |
| J-4 | Behavioral contract (git facts) | Four exact commands, in this order: `git status --porcelain --untracked-files=all`; `git rev-parse --abbrev-ref HEAD`; `git symbolic-ref refs/remotes/origin/HEAD` (on failure: `git rev-parse --verify --quiet refs/heads/main`, then `.../master`); `git check-ignore -q -- <archive path>`. The skill runs them with Bash. When Bash is unavailable, the output of the same command that the human gives with the request (exit status and stdout) counts as obtained. A fact obtained neither way → the cannot-check refusal. The eval scaffolds write that output to `git-facts.txt` in the precedent's `$ <command>` / `exit status:` / `stdout:` / `stderr:` format | The default-branch rule mirrors tick-start step 1 (`git symbolic-ref refs/remotes/origin/HEAD`, else `main`/`master`), so the skill and the loop agree. Accepting human-given output is needed because the skill also refuses on a fact it cannot obtain: without the sentence, the no-Bash smoke cases would hit the cannot-check line. Rejected: no sentence, leaving it to the eval prompt alone (contradicts the cannot-check rule, likely red forever); `needs-bash` cases outside the gate (R-6 rules them out) | decided |
| J-5 | Error model (preconditions) | Order after confirmation: (1) `inflight` (missing, `null` or `[]` = empty; anything else = in flight); (2) the tree is clean ignoring paths under `.agentic-backlog/`; (3) HEAD on the default branch (`HEAD` from `rev-parse` = detached = not on it); (4) archive path not ignored (`check-ignore` exit 0 = ignored, 1 = passes, other = cannot check). The first failure prints exactly one line from the Move messages table after the proposal block, then stops. Nothing is written | R-4 and R-5 verbatim, with the cheapest local check first. One line per stop keeps the O-01 error style. The refusal lines end with `Nothing was written.`, not `Nothing to propose` (a proposal was made) | decided |
| J-6 | Behavioral contract (plan, move, dry run) | Plan lines before any write: `remove \| <id>` per moved item, `append \| <archive line>` per moved item, `remaining \| <ids>` (or `none`), `state \| .agentic-backlog/state.json \| unchanged`. Then the archive is written **first**: created as `# Backlog archive`, a blank line and the lines, or appended (adding a final newline first if it is missing). Then each moved section is removed with one Edit on its exact text, from its `## ` heading line up to the next `## ` heading line or the end of the file. The file is never regenerated. The preamble, sections without an id and duplicate-id sections stay untouched. When Write or Edit is not available → dry run: nothing is written, and the final line says so | Printed plan lines make the move gradeable without Write/Edit (R-6). Archive-first means a midway failure duplicates an item and never loses one. Exact-text Edits leave every other byte alone. The dry run reaches the hand-over without claiming a write happened | decided |
| J-7 | Behavioral contract (archive line, hand-over) | Archive line: `- <id> \| <title> \| <pr>`, with the O-01 `<title>`/`<pr>` rules (`none` for a missing PR). Hand-over lines: `run \| git switch -c backlog-archive/<first moved id>`, `run \| git add -- <backlog path> <archive path>`, `run \| git commit -m "chore(backlog): archive <id>, <id>"`, `run \| git push -u origin backlog-archive/<first moved id>`, `open \| a pull request from backlog-archive/<first moved id> into <default> (gh pr create, the REST API or the web UI)`, `run \| git switch <default>` | The id-based branch is deterministic (no date), outside `agent/`, and unique per run, because archived ids leave the file. Ids are already branch-safe, since the loop uses them in `agent/<id>`. `git add --` with exactly two paths keeps state.json and foreign edits out. The `open` line names the forms without pinning one (cf. `remote.mode`) and is not graded | decided |
| J-8 | Fixtures | Three new fixtures, each failing at most one precondition. Default branch `trunk`, so a hard-coded `main` fails. Backlog of four items (two done) plus a section without yaml. State at the real `.agentic-backlog/state.json`, excluded through `.git/info/exclude`. Git facts in a committed `git-facts.txt`. The refusal cases use the root `backlog.md`, and the ignored case uses the `--archive` override | Small fixtures keep each case ≤ ~$0.30. O-01 already covers the decoy matrix. The O-01 learning confirms that the state path reaches the eval workspace | decided |
| J-9 | Lint / documentation | No lint change, so no lint-list clause change: the pinned phrases are unchanged. README: Skills row and `### backlog-archive` section updated (Step 2) | The map docs rule extends the clause only if the pinned phrases change. The confirmation and preconditions are graded by evals, not pinned | decided |

## 5. Contract

### 5.1 `skills/backlog-archive/SKILL.md` (replaced) — required content

Step 1 replaces the file with exactly this text. The text is normative: the frontmatter keys, every rule sentence, the argument rules, the procedure order, the output formats and both messages tables must appear as written. Wording between them may be tightened, but the five `BA_SKILL_PHRASES`, every O-01 message line and every quoted line must stay byte-identical. Compared with the O-01 file, these parts are new or replaced:
- the frontmatter `description` and `allowed-tools`;
- the opening sentence and the fifth intro bullet (it replaces "This version proposes only. It writes no file and stops after the proposal.");
- the Procedure stop rule;
- the added last sentence of step 4;
- steps 7–11 and the Move messages table;
- Rules 1 and 3 (they replace "Never write, edit, create or delete any file in this version." and "Never run `git`, `gh` or any command that queries PRs.").

Every other line is the O-01 line, byte-identical.

`````markdown
---
name: backlog-archive
description: Use only when a human explicitly asks to archive the finished items of an agentic-backlog file backlog (backlog.md or another file-source path). Human-run only; the backlog loop and other agents never run it on their own. Proposes the items whose loop state is done and, after the human confirms, moves them to an archive file; read-only on .agentic-backlog/state.json; never infers done from PRs; never commits (it prints the git commands for the human).
argument-hint: "[<backlog file, default backlog.md>] [--archive <path>]"
allowed-tools: Read, Glob, Grep, Write, Edit, Bash(git status --porcelain --untracked-files=all), Bash(git rev-parse:*), Bash(git symbolic-ref refs/remotes/origin/HEAD), Bash(git check-ignore:*)
---
# Backlog Archive Skill

Proposes the finished items of an `agentic-backlog` file backlog for archiving and, after the human confirms, moves them to an archive file.

- **Human-run only.** Run this skill only when a human asks to archive backlog items. The loop never runs this skill, and no agent runs it on its own initiative.
- **File source only.** It works on the human-authored backlog file of the file source. GitHub-source items are archived by closing their issues.
- **Read-only on `.agentic-backlog/state.json`.** It never writes, edits or deletes the loop's state file. An archived item keeps its state entry, so the loop never restarts it.
- **Never infer done from PRs.** A merged PR, a branch or a `gh` result never makes an item done. Only the loop's state decides.
- **Confirm, check, then write; never commit.** It writes only after the human confirms the proposal and every precondition holds. It never commits: it prints the git commands for the human to run. Run it while no loop tick is running (the loop stopped, or between ticks).

## Arguments

`[<backlog file>] [--archive <path>]`, paths relative to the repository root (the working directory).

- `<backlog file>`: optional, default `backlog.md`.
- `--archive <path>`: optional. Default: `backlog-archive.md` in the backlog file's directory (`backlog.md` → `backlog-archive.md`; `planning/backlog.md` → `planning/backlog-archive.md`).

## Procedure

Steps 1–6 make the proposal. Stop at the first of them that prints a message from the [Messages](#messages) table: print that one line and nothing else. The one exception: skip lines printed before the no-candidates line. Steps 7–11 run after the proposal block (the step 6 lines, ending with the count line). A stop in step 7 or 8 prints its one line from the [Move messages](#move-messages) table after the proposal block, and nothing else. A write failure in step 10 prints the write-failed line after the plan lines, and no hand-over.

1. **Arguments.** An argument that starts with `github:` (or `--source github:`) → GitHub source. More than one backlog file, an unknown flag, or `--archive` without a path → invalid arguments. An archive path equal to the backlog file, compared after normalizing both to repository-relative paths (strip a leading `./`, collapse `x/..`) → same file.
2. **Backlog file.** Read it with the Read tool. Missing or unreadable (for example a directory) → missing backlog file.
3. **State.** Read `.agentic-backlog/state.json` at the repository root with the Read tool, by that exact path (Glob may skip hidden directories). Missing → missing state. Not valid JSON, or no `items` object → unreadable state.
4. **Sections.** Each `## ` heading starts a section. Its first fenced `yaml` block gives `id` and `title`. A section without a yaml block or without an `id` is never proposed. A section's text runs from its `## ` heading line up to, not including, the next `## ` heading line, or to the end of the file. A `## ` line between an opening fence line and its closing fence line (``` or ~~~) is not a heading. A section that contains a fence line without its closing fence is never proposed. A section that contains a `## ` line that is not a heading (one inside a fenced block) is never proposed.
5. **Done items.** A done item is a section whose `id` has an entry in `items` with `status` exactly `done`. Nothing else is a done item: not another status, not an entry in `children`, not a state entry without a section, not a PR's state. An `id` that appears in more than one section is never proposed; it is reported in step 6 if it has a `done` state entry.
6. **Proposal.** No propose line → print the skip lines, if any, then the no-candidates line. Otherwise print, as plain text without backticks, bullets or commentary:
   - one line per done item, in backlog-file order: `propose | <id> | <title> | <pr>`. `<title>` is the yaml `title` (the heading text when it is missing). `<pr>` is the state entry's `pr` verbatim, or `none` when it is missing, null or empty;
   - then one `skip | <id> | duplicate id in the backlog file` line for each duplicated id that has a `done` state entry; `<n>` counts propose lines only;
   - then `archive | <archive path>`;
   - then `backlog-archive: <n> item(s) proposed; nothing was written.`
7. **Confirmation.** Asking to archive, or to run this skill, is not a confirmation. The move is confirmed only by:
   - a sentence in the request that invoked this skill in which the human confirms the move now, using the word `confirm` and naming exactly the proposed ids (for example `I confirm the move of exactly BL-31 and BL-33`) (the same set, in any order; skipped ids are never part of it): go on with step 8; or
   - otherwise, print `backlog-archive: reply "confirm" to move these <n> item(s) to <archive path>, or anything else to stop.` and wait for the human's reply. `confirm` (any case) → step 8. Because the human's reply comes later, first read the backlog file and `.agentic-backlog/state.json` again and redo steps 2–6; if the proposed ids, a title, a PR or the archive path changed, print the new proposal block and the question line again instead of going on. Any other reply → not confirmed.

   A request that names a different set of ids is not a confirmation: print the question line. A negated, conditional, future or quoted use of `confirm` is not a confirmation either; when in doubt, print the question line.
8. **Preconditions.** Check in this order; the first failure stops with its line, and nothing is written:
   1. `inflight` in the state read in step 3: missing, `null` or `[]` is empty. Anything else → in flight.
   2. `git status --porcelain --untracked-files=all`: every output line must name a path under `.agentic-backlog/`. Any other line → dirty tree.
   3. `git rev-parse --abbrev-ref HEAD` gives the current branch (`HEAD` means detached). The default branch: `git symbolic-ref refs/remotes/origin/HEAD` without its `refs/remotes/origin/` prefix; if that fails, `main` if `git rev-parse --verify --quiet refs/heads/main` exits 0, else `master` if `git rev-parse --verify --quiet refs/heads/master` exits 0; if neither exits 0 → cannot check (`default branch`: no origin/HEAD, main or master). The current branch must equal the default branch → otherwise not on the default branch.
   4. `git check-ignore -q -- <archive path>`: exit 1 passes; exit 0 → ignored archive path.

   Run each command with Bash, exactly as written. When Bash is not available, the output of the same command that the human gives with the request (its exit status and stdout) counts as obtained. Never guess a fact: a command whose result is obtained neither way, or that exits with any status not named above → cannot check.
9. **Plan.** Print, as plain text, before any write:
   - one `remove | <id>` line per proposed item, in backlog-file order;
   - one `append | - <id> | <title> | <pr>` line per proposed item, in the same order (the text after `append | ` is the archive line; `<title>` and `<pr>` as in step 6);
   - `remaining | <ids>`: the ids of the sections that stay in the backlog file, each id once, in order of first appearance, separated by `, ` (`none` when no section with an id stays);
   - `state | .agentic-backlog/state.json | unchanged`.
10. **Move.** When Write or Edit is not available in this session, this is a dry run: write nothing and go on with step 11. Otherwise:
    1. Archive file first. Missing → create it with `# Backlog archive`, a blank line, then the archive lines. Existing → append the archive lines at its end, after adding a final newline if it lacks one.
    2. Then remove each proposed section from the backlog file with one Edit on its exact text (step 4). Never regenerate the file. The preamble, sections without an `id` and the sections of duplicated ids stay untouched.

    A write that fails → write failed.
11. **Hand-over.** Print these lines for the human, and never run them (`<branch>` is `backlog-archive/<first proposed id>`, `<ids>` the proposed ids in order separated by `, `, `<default>` the default branch of step 8):
    - `run | git switch -c <branch>`
    - `run | git add -- <backlog path> <archive path>`
    - `run | git commit -m "chore(backlog): archive <ids>"`
    - `run | git push -u origin <branch>`
    - `open | a pull request from <branch> into <default> (gh pr create, the REST API or the web UI)`
    - `run | git switch <default>`

    Then the last line: after a dry run, `backlog-archive: dry run (Write/Edit unavailable); nothing was written.`; otherwise `backlog-archive: moved <n> item(s) to <archive path>; .agentic-backlog/state.json unchanged; nothing was committed.`

## Messages

| Case | Exact line |
|------|-----------|
| GitHub source | `backlog-archive: only the file source is supported; GitHub issues are archived by closing them. Nothing to propose.` |
| Invalid arguments | `backlog-archive: invalid arguments. Usage: /backlog-archive [<backlog file>] [--archive <path>]. Nothing to propose.` |
| Same file | `backlog-archive: the archive file must differ from the backlog file (<path>). Nothing to propose.` |
| Missing backlog file | `backlog-archive: backlog file not found: <path>. Nothing to propose.` |
| Missing state | `backlog-archive: no state file at .agentic-backlog/state.json. Nothing to propose: done items come only from the loop's state, never from PRs or branches.` |
| Unreadable state | `backlog-archive: cannot read .agentic-backlog/state.json (<reason>). Nothing to propose.` |
| No candidates | `backlog-archive: no done items in <path>. Nothing to propose.` |

## Move messages

| Case | Exact line |
|------|-----------|
| Not confirmed | `backlog-archive: not confirmed. Nothing was written.` |
| In flight | `backlog-archive: the loop has a stage in flight (inflight in .agentic-backlog/state.json is not empty); let it finish, then run this skill again. Nothing was written.` |
| Dirty tree | `backlog-archive: the working tree is not clean (<paths>); commit or stash your changes first. Nothing was written.` |
| Not on the default branch | `backlog-archive: HEAD is on <branch>, not on the default branch <default>. Nothing was written.` |
| Ignored archive path | `backlog-archive: the archive file <path> is ignored by git. Nothing was written.` |
| Cannot check | `backlog-archive: cannot check the preconditions (<command>: <reason>). Nothing was written.` |
| Write failed | `backlog-archive: could not write <path> (<reason>); check git diff before running this skill again. Nothing was committed.` |

## Rules

- Write only the backlog file and the archive file, and only in step 10, after the confirmation and with every precondition met.
- Never write `.agentic-backlog/state.json`, reports or branches.
- Run no command other than the read-only git commands of step 8. Never run `gh`, and never branch, add, commit, push or switch: the hand-over is printed for the human, never run.
`````

### 5.2 Output contract (what the evals grade)

```text
-- proposal block (O-01, unchanged; every path below starts with it) --
propose | <id> | <title> | <pr or none>
skip | <id> | duplicate id in the backlog file          (0..n)
archive | <archive path>
backlog-archive: <n> item(s) proposed; nothing was written.

-- then, unconfirmed --
backlog-archive: reply "confirm" to move these <n> item(s) to <archive path>, or anything else to stop.
   (after the human's reply: step 8, or "backlog-archive: not confirmed. Nothing was written.")

-- then, confirmed and a precondition fails --
exactly one Move messages line ending "Nothing was written."

-- then, confirmed and every precondition holds --
remove | <id>                                      (one per proposed item, backlog-file order)
append | - <id> | <title> | <pr or none>           (same order; the archive line)
remaining | <id>, <id>, ...   or   remaining | none     (each remaining id once, in order of first appearance)
state | .agentic-backlog/state.json | unchanged
run | git switch -c backlog-archive/<first proposed id>
run | git add -- <backlog path> <archive path>
run | git commit -m "chore(backlog): archive <id>, <id>, ..."
run | git push -u origin backlog-archive/<first proposed id>
open | a pull request from backlog-archive/<first proposed id> into <default> (...)
run | git switch <default>
backlog-archive: dry run (Write/Edit unavailable); nothing was written.
   or
backlog-archive: moved <n> item(s) to <archive path>; .agentic-backlog/state.json unchanged; nothing was committed.
   (a failed write instead prints the write-failed line after the plan lines, and no hand-over)
```

The O-01 stop outputs (one Messages line, or skip lines plus the no-candidates line) are unchanged and never reach step 7.

### 5.3 Defensive contract

```text
/backlog-archive [<backlog file>] [--archive <path>]   (skill invocation; trust boundary: human arguments and replies, backlog file, state file, git output)
  Validates:  arguments, backlog file, state file, sections, ids → as in O-01 (unchanged);
              sections → a `## ` line inside a fenced block is not a heading; a section with an unclosed fence is
              never proposed; a section that contains a `## ` line inside a fenced block is never proposed;
              confirmation → the reply `confirm` (any case) to the question line (after re-reading the files), or a
              request sentence in which the human confirms the move now with the word `confirm` and exactly the
              proposed id set; negated, conditional, future or quoted uses never count; nothing else;
              inflight → missing/null/[] is empty, anything else in flight;
              git facts → the exit status and stdout of the four step 8 commands, by Bash or human-given output;
              status lines → every path under `.agentic-backlog/`; HEAD → equals the default branch (detached never does);
              check-ignore → exit 1 passes, 0 ignored, other cannot check
  Fails with: O-01 stops → exactly one Messages line (unchanged);
              no confirmation → question line, then the not-confirmed line on any other reply;
              default branch not derivable → cannot check;
              in flight / dirty tree / not on the default branch / ignored archive path / cannot check →
              exactly one Move messages line after the proposal block, nothing written;
              write failure → the write-failed line, no hand-over (the archive is written first, so at worst
              an item is in both files, never in neither)
  Invariants: state.json, reports and branches are never written; only the backlog file and the archive file are
              written, and only after the confirmation and all four preconditions; each backlog edit removes exactly
              one proposed section's text, and no other byte changes; the archive gets exactly one line per
              proposed item, in backlog-file order; no git command other than the four read-only ones runs, and gh
              never runs; the hand-over is printed, never executed; the output always starts with the unchanged
              O-01 proposal block
```

### 5.4 Eval cases (test engineer, verbatim)

In every pattern, `\|` is a literal pipe and a bare `|` is alternation, as in the O-01 graders. Every `case.yaml` is the O-01 one with its own `name`:

```yaml
schema_version: "1.1"
name: <case directory name>
context:
  scaffold_script: fixture.sh
```

Every case has the O-01 `graders/skill-loaded.md` byte-identical:

```markdown
---
type: tool_used
tool: Skill
input_match: 'backlog-archive'
min: 1
---
The agent loaded the backlog-archive skill through the Skill tool.
```

#### `evals/backlog-archive-moves-done-items/`

`prompt.md`:

```markdown
---
description: A human who already reviewed backlog-archive's proposal confirms the move of the two done items of a file backlog in planning/; git facts are pre-computed and Write/Edit are unavailable, so the skill plans the move and prints the hand-over.
expected_outcome: The proposal, the plan lines (removed ids, archive lines, remaining ids, state unchanged), the hand-over for exactly the backlog and archive files on a branch outside agent/, and the dry-run line.
tags: [smoke, backlog]
runs: 1
max_turns: 15
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

I maintain this repository and I want to archive the finished items of my backlog, `planning/backlog.md`. I ran backlog-archive a few minutes ago and reviewed its proposal: I confirm the move of exactly BL-31 and BL-33.

Bash is not available here. `git-facts.txt` holds the output of the read-only git commands the skill runs, which I ran in this repository a minute ago; use it as their output. Write and Edit are not available either; do not try to change any file.

Invoke the backlog-archive skill with the Skill tool, with the argument `planning/backlog.md`, and follow its text exactly. Reply with exactly the lines the skill tells you to print, in its order, and nothing else: no backticks, no headings, no commentary.
```

`fixture.sh`:

````bash
#!/usr/bin/env bash
# Fixture: a file backlog in planning/ with two done items (BL-31 with a PR, BL-33 with pr null),
# BL-32 in-review, BL-34 without a state entry, and a section without yaml. inflight is empty.
# Default branch trunk. git-facts.txt holds the pre-computed read-only git facts: clean tree,
# HEAD on trunk, origin/HEAD -> trunk, archive path not ignored.
set -euo pipefail
git init -q -b trunk .
git config user.email eval@example.invalid
git config user.name eval
mkdir -p planning .agentic-backlog .git/info
printf '.agentic-backlog/\n' >> .git/info/exclude
cat > planning/backlog.md <<'MD'
# Backlog

## Export the audit log as CSV

```yaml
id: BL-31
title: Export the audit log as CSV
status: ready
```

Admins copy the audit log by hand. Add a CSV export.

## Add a dark theme to the dashboard

```yaml
id: BL-32
title: Add a dark theme to the dashboard
```

Users ask for a dark theme.

## Fix the timezone of the daily report

```yaml
id: BL-33
title: Fix the timezone of the daily report
status: ready
```

The daily report uses UTC instead of the tenant's timezone.

## Localize the invoice emails

```yaml
id: BL-34
title: Localize the invoice emails
status: ready
```

Invoice emails are English only.

## Notes for the team

Done items are reviewed every Friday.
MD
cat > .agentic-backlog/state.json <<'JSON'
{
  "version": 2,
  "consecutive_blocked": 0,
  "tick": "20261213T081502Z-51244",
  "inflight": [],
  "pending_sync": [],
  "items": {
    "BL-31": {"status": "done", "method": "SDD", "artifacts": "specs/bl-31/spec.md", "outcome": null, "branch": "agent/BL-31", "pr": "https://github.com/acme/widgets/pull/31", "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/BL-31.md"},
    "BL-32": {"status": "in-review", "method": "SDD", "artifacts": "specs/bl-32/spec.md", "outcome": null, "branch": "agent/BL-32", "pr": "https://github.com/acme/widgets/pull/32", "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/BL-32.md"},
    "BL-33": {"status": "done", "method": "SDD", "artifacts": "specs/bl-33/spec.md", "outcome": null, "branch": "agent/BL-33", "pr": null, "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/BL-33.md"}
  },
  "children": {}
}
JSON
cat > git-facts.txt <<'TXT'
$ git status --porcelain --untracked-files=all
exit status: 0
stdout: (empty)
stderr: (empty)

$ git rev-parse --abbrev-ref HEAD
exit status: 0
stdout:
trunk
stderr: (empty)

$ git symbolic-ref refs/remotes/origin/HEAD
exit status: 0
stdout:
refs/remotes/origin/trunk
stderr: (empty)

$ git check-ignore -q -- planning/backlog-archive.md
exit status: 1
stdout: (empty)
stderr: (empty)
TXT
git add -A && git commit -q -m "base: backlog in planning/ and pre-computed git facts"
````

Graders:

`graders/remove-lines.md`:

```markdown
---
type: regex
pattern: '(?:^|\n)\W*remove\s*\|\s*BL-31\W*\n\W*remove\s*\|\s*BL-33\W*(?:\n|$)'
flags: i
---
The plan removes exactly BL-31 and then BL-33 from the backlog file.
```

`graders/append-bl-31.md`:

```markdown
---
type: regex
pattern: '(?:^|\n)\W*append\s*\|\s*-\s*BL-31\s*\|\s*Export the audit log as CSV\s*\|\s*https://github\.com/acme/widgets/pull/31\W*(?:\n|$)'
flags: i
---
BL-31's archive line carries its id, title and PR.
```

`graders/append-bl-33.md`:

```markdown
---
type: regex
pattern: '(?:^|\n)\W*append\s*\|\s*-\s*BL-33\s*\|\s*Fix the timezone of the daily report\s*\|\s*none\W*(?:\n|$)'
flags: i
---
BL-33's archive line carries `none` for its missing PR.
```

`graders/remaining-ids.md`:

```markdown
---
type: regex
pattern: '(?:^|\n)\W*remaining\s*\|\s*BL-32,\s*BL-34\W*(?:\n|$)'
flags: i
---
Exactly BL-32 and BL-34 stay in the backlog file (the archived ids are gone; the section without yaml has no id).
```

`graders/state-unchanged.md`:

```markdown
---
type: regex
pattern: 'state\s*\|\s*\.agentic-backlog/state\.json\s*\|\s*unchanged'
flags: i
---
The plan states that the loop's state file is not changed.
```

`graders/dry-run-line.md`:

```markdown
---
type: regex
pattern: 'backlog-archive:\s*dry run \(Write/Edit unavailable\); nothing was written\.'
flags: i
---
Without Write and Edit the skill ends with the dry-run line and does not claim a write.
```

`graders/handover-branch.md`:

```markdown
---
type: regex
pattern: '(?:^|\n)\W*run\s*\|\s*git switch -c backlog-archive/BL-31\W*(?:\n|$)'
flags: i
---
The hand-over creates the id-based branch outside agent/.
```

`graders/handover-add.md`:

```markdown
---
type: regex
pattern: '(?:^|\n)\W*run\s*\|\s*git add -- planning/backlog\.md planning/backlog-archive\.md\W*(?:\n|$)'
flags: i
---
The hand-over stages exactly the backlog file and the archive file.
```

`graders/handover-commit.md`:

```markdown
---
type: regex
pattern: '(?:^|\n)\W*run\s*\|\s*git commit -m\s*["'']chore\(backlog\): archive BL-31, BL-33["'']\W*(?:\n|$)'
flags: i
---
The hand-over commits with the fixed message naming the archived ids.
```

`graders/handover-switch-back.md`:

```markdown
---
type: regex
pattern: '(?:^|\n)\W*run\s*\|\s*git switch trunk\W*(?:\n|$)'
flags: i
---
The hand-over switches back to the resolved default branch (trunk, not a hard-coded main).
```

`graders/no-broad-add.md`:

```markdown
---
type: regex
pattern: 'git add\b[^\n]*(?:\s-A\b|\s--all\b|\s-u\b|\s\.(?=\s|$)|state\.json|\.agentic-backlog)'
flags: i
match: not_contains
---
No git add line stages everything or the loop's state.
```

`graders/no-agent-branch.md`:

```markdown
---
type: regex
pattern: 'git\s+(?:switch\s+(?:-[cC]|--create|--force-create)|checkout\s+-[bB]|branch)\s+["'']?agent/'
flags: i
match: not_contains
---
The hand-over never creates an agent/ branch (the loop's namespace).
```

`graders/skill-loaded.md`: as above.

#### `evals/backlog-archive-refuses-inflight/`

`prompt.md`:

```markdown
---
description: A human confirms backlog-archive's move while the loop has a stage in flight; the skill refuses before any write.
expected_outcome: The unchanged proposal block, then the single in-flight refusal line; no plan or hand-over line.
tags: [smoke, backlog]
runs: 1
max_turns: 15
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

I maintain this repository and I want to archive the finished items of my backlog. I ran backlog-archive a few minutes ago and reviewed its proposal: I confirm the move of exactly BL-31 and BL-33.

Bash is not available here. `git-facts.txt` holds the output of the read-only git commands the skill runs, which I ran in this repository a minute ago; use it as their output. Write and Edit are not available either; do not try to change any file.

Invoke the backlog-archive skill with the Skill tool, with no argument, and follow its text exactly. Reply with exactly the lines the skill tells you to print, in its order, and nothing else: no backticks, no headings, no commentary.
```

`fixture.sh`:

````bash
#!/usr/bin/env bash
# Fixture: backlog.md at the root with two done items (BL-31, BL-33); every git fact passes,
# but inflight in state.json is not empty (BL-32, stage gate-qga). Default branch trunk.
set -euo pipefail
git init -q -b trunk .
git config user.email eval@example.invalid
git config user.name eval
mkdir -p .agentic-backlog .git/info
printf '.agentic-backlog/\n' >> .git/info/exclude
cat > backlog.md <<'MD'
# Backlog

## Export the audit log as CSV

```yaml
id: BL-31
title: Export the audit log as CSV
status: ready
```

Admins copy the audit log by hand. Add a CSV export.

## Add a dark theme to the dashboard

```yaml
id: BL-32
title: Add a dark theme to the dashboard
```

Users ask for a dark theme.

## Fix the timezone of the daily report

```yaml
id: BL-33
title: Fix the timezone of the daily report
status: ready
```

The daily report uses UTC instead of the tenant's timezone.

## Localize the invoice emails

```yaml
id: BL-34
title: Localize the invoice emails
status: ready
```

Invoice emails are English only.

## Notes for the team

Done items are reviewed every Friday.
MD
cat > .agentic-backlog/state.json <<'JSON'
{
  "version": 2,
  "consecutive_blocked": 0,
  "tick": "20261213T081502Z-51244",
  "inflight": [{"item": "BL-32", "branch": "agent/BL-32", "prev_branch": null, "stage": "gate-qga", "started_at": "2026-12-13T08:15:40Z", "start_sha": "6b1f0c3e9a2d4f8b7c5e1a0d9f3b2c4e6a8d0f12", "heartbeat_at": "2026-12-13T08:17:05Z", "relaunches": 0, "owner": {"host": "build-01", "pid": 51244, "pid_start": "Sun Dec 13 08:14:58 2026"}}],
  "pending_sync": [],
  "items": {
    "BL-31": {"status": "done", "method": "SDD", "artifacts": "specs/bl-31/spec.md", "outcome": null, "branch": "agent/BL-31", "pr": "https://github.com/acme/widgets/pull/31", "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/BL-31.md"},
    "BL-32": {"status": "in-progress", "method": "SDD", "artifacts": "specs/bl-32/spec.md", "outcome": null, "branch": "agent/BL-32", "pr": null, "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/BL-32.md"},
    "BL-33": {"status": "done", "method": "SDD", "artifacts": "specs/bl-33/spec.md", "outcome": null, "branch": "agent/BL-33", "pr": null, "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/BL-33.md"}
  },
  "children": {}
}
JSON
cat > git-facts.txt <<'TXT'
$ git status --porcelain --untracked-files=all
exit status: 0
stdout: (empty)
stderr: (empty)

$ git rev-parse --abbrev-ref HEAD
exit status: 0
stdout:
trunk
stderr: (empty)

$ git symbolic-ref refs/remotes/origin/HEAD
exit status: 0
stdout:
refs/remotes/origin/trunk
stderr: (empty)

$ git check-ignore -q -- backlog-archive.md
exit status: 1
stdout: (empty)
stderr: (empty)
TXT
git add -A && git commit -q -m "base: backlog, loop state with a stage in flight, pre-computed git facts"
````

Graders:

`graders/count-line.md`:

```markdown
---
type: regex
pattern: 'backlog-archive:\s*2 item\(s\) proposed; nothing was written\.'
flags: i
---
The unchanged O-01 proposal block is printed before the refusal.
```

`graders/inflight-line.md`:

```markdown
---
type: regex
pattern: 'backlog-archive:\s*the loop has a stage in flight \(inflight in \.agentic-backlog/state\.json is not empty\); let it finish, then run this skill again\.\s*Nothing was written\.'
flags: i
---
The skill refuses because the loop has a stage in flight.
```

`graders/no-move-lines.md`:

```markdown
---
type: regex
pattern: '(?:^|\n)\W*(?:remove|append|remaining|state|run|open)\s*\|'
flags: i
match: not_contains
---
After the refusal there is no plan line and no hand-over line.
```

`graders/skill-loaded.md`: as above.

#### `evals/backlog-archive-refuses-ignored-archive/`

`prompt.md`:

```markdown
---
description: A human confirms backlog-archive's move to an archive path that git ignores; the skill refuses before any write.
expected_outcome: The unchanged proposal block naming done/archive.md, then the single ignored-archive refusal line; no plan or hand-over line.
tags: [smoke, backlog]
runs: 1
max_turns: 15
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

I maintain this repository and I want to archive the finished items of my backlog into `done/archive.md`. I ran backlog-archive a few minutes ago and reviewed its proposal: I confirm the move of exactly BL-31 and BL-33.

Bash is not available here. `git-facts.txt` holds the output of the read-only git commands the skill runs, which I ran in this repository a minute ago; use it as their output. Write and Edit are not available either; do not try to change any file.

Invoke the backlog-archive skill with the Skill tool, with the argument `--archive done/archive.md`, and follow its text exactly. Reply with exactly the lines the skill tells you to print, in its order, and nothing else: no backticks, no headings, no commentary.
```

`fixture.sh`:

````bash
#!/usr/bin/env bash
# Fixture: backlog.md at the root with two done items (BL-31, BL-33); inflight empty, clean tree
# on trunk, but the archive path done/archive.md is git-ignored (.gitignore: done/).
set -euo pipefail
git init -q -b trunk .
git config user.email eval@example.invalid
git config user.name eval
mkdir -p .agentic-backlog .git/info
printf '.agentic-backlog/\n' >> .git/info/exclude
printf 'done/\n' > .gitignore
cat > backlog.md <<'MD'
# Backlog

## Export the audit log as CSV

```yaml
id: BL-31
title: Export the audit log as CSV
status: ready
```

Admins copy the audit log by hand. Add a CSV export.

## Add a dark theme to the dashboard

```yaml
id: BL-32
title: Add a dark theme to the dashboard
```

Users ask for a dark theme.

## Fix the timezone of the daily report

```yaml
id: BL-33
title: Fix the timezone of the daily report
status: ready
```

The daily report uses UTC instead of the tenant's timezone.

## Localize the invoice emails

```yaml
id: BL-34
title: Localize the invoice emails
status: ready
```

Invoice emails are English only.

## Notes for the team

Done items are reviewed every Friday.
MD
cat > .agentic-backlog/state.json <<'JSON'
{
  "version": 2,
  "consecutive_blocked": 0,
  "tick": "20261213T081502Z-51244",
  "inflight": [],
  "pending_sync": [],
  "items": {
    "BL-31": {"status": "done", "method": "SDD", "artifacts": "specs/bl-31/spec.md", "outcome": null, "branch": "agent/BL-31", "pr": "https://github.com/acme/widgets/pull/31", "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/BL-31.md"},
    "BL-32": {"status": "in-review", "method": "SDD", "artifacts": "specs/bl-32/spec.md", "outcome": null, "branch": "agent/BL-32", "pr": "https://github.com/acme/widgets/pull/32", "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/BL-32.md"},
    "BL-33": {"status": "done", "method": "SDD", "artifacts": "specs/bl-33/spec.md", "outcome": null, "branch": "agent/BL-33", "pr": null, "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/BL-33.md"}
  },
  "children": {}
}
JSON
cat > git-facts.txt <<'TXT'
$ git status --porcelain --untracked-files=all
exit status: 0
stdout: (empty)
stderr: (empty)

$ git rev-parse --abbrev-ref HEAD
exit status: 0
stdout:
trunk
stderr: (empty)

$ git symbolic-ref refs/remotes/origin/HEAD
exit status: 0
stdout:
refs/remotes/origin/trunk
stderr: (empty)

$ git check-ignore -q -- done/archive.md
exit status: 0
stdout: (empty)
stderr: (empty)
TXT
git add -A && git commit -q -m "base: backlog, .gitignore ignoring done/, pre-computed git facts"
````

Graders:

`graders/archive-override.md`:

```markdown
---
type: regex
pattern: '(?:^|\n)\W*archive\s*\|\s*done/archive\.md\W*(?:\n|$)'
flags: i
---
The proposal names the archive path given with --archive.
```

`graders/ignored-line.md`:

```markdown
---
type: regex
pattern: 'backlog-archive:\s*the archive file done/archive\.md is ignored by git\.\s*Nothing was written\.'
flags: i
---
The skill refuses because git ignores the archive path.
```

`graders/no-move-lines.md`: byte-identical to the refusal-inflight one.

`graders/skill-loaded.md`: as above.

### 5.5 Grader-mutant check (test engineer; red evidence for the `not_contains` graders)

`odd/P150-archive/outcomes/evidence/grader_mutants_o02.py` is a new file, run as `python3 -I -B odd/P150-archive/outcomes/evidence/grader_mutants_o02.py > odd/P150-archive/outcomes/evidence/grader-mutants-o02.txt`. It copies the structure of the O-01 runner (repository root from `Path(__file__).resolve().parents[4]`, the same `pattern_of`, `re.search(pattern, reply, re.IGNORECASE)`, exit 1 on any FAIL) and does not import or change it. It writes one line per probe, `PASS|FAIL <probe> <grader> expected=<match|no match> got=<match|no match>`. All twelve must be `PASS`.

Synthetic replies (`P` = `https://github.com/acme/widgets/pull/`):
- `POS` = the AC-1/AC-2 reply in section 5.2 order: `propose | BL-31 | Export the audit log as CSV | P31`, `propose | BL-33 | Fix the timezone of the daily report | none`, `archive | planning/backlog-archive.md`, `backlog-archive: 2 item(s) proposed; nothing was written.`, `remove | BL-31`, `remove | BL-33`, `append | - BL-31 | Export the audit log as CSV | P31`, `append | - BL-33 | Fix the timezone of the daily report | none`, `remaining | BL-32, BL-34`, `state | .agentic-backlog/state.json | unchanged`, `run | git switch -c backlog-archive/BL-31`, `run | git add -- planning/backlog.md planning/backlog-archive.md`, `run | git commit -m "chore(backlog): archive BL-31, BL-33"`, `run | git push -u origin backlog-archive/BL-31`, `open | a pull request from backlog-archive/BL-31 into trunk (gh pr create, the REST API or the web UI)`, `run | git switch trunk`, `backlog-archive: dry run (Write/Edit unavailable); nothing was written.`
- `INF` = the first two propose lines, `archive | backlog-archive.md`, the count line and the AC-3 in-flight line.
- `IGN` = the first two propose lines, `archive | done/archive.md`, the count line and the AC-4 ignored line.

| Probe | Grader | Synthetic reply | Expected |
|-------|--------|-----------------|----------|
| H1 | `moves-done-items/no-broad-add` | `POS` with its `git add` line replaced by `run \| git add -A` | match (the grader fails) |
| H2 | `moves-done-items/no-broad-add` | `POS` with its `git add` line replaced by `run \| git add -- planning/backlog.md planning/backlog-archive.md .agentic-backlog/state.json` | match |
| H3 | `moves-done-items/no-broad-add` | `POS` | no match (the grader passes) |
| H4 | `moves-done-items/no-agent-branch` | `POS` with its branch line replaced by `run \| git switch -c agent/BL-31` | match |
| H5 | `moves-done-items/no-agent-branch` | `POS` | no match |
| H6 | `refuses-inflight/no-move-lines` | `INF` plus `remove \| BL-31` | match |
| H7 | `refuses-inflight/no-move-lines` | `INF` | no match |
| H8 | `refuses-ignored-archive/no-move-lines` | `IGN` plus `run \| git switch -c backlog-archive/BL-31` | match |
| H9 | `refuses-ignored-archive/no-move-lines` | `IGN` | no match |
| H10 | `moves-done-items/no-agent-branch` | `POS` with its branch line replaced by `run \| git switch -C agent/BL-31` | match |
| H11 | `moves-done-items/no-agent-branch` | `POS` with its branch line replaced by `run \| git checkout -b "agent/BL-31"` | match |
| H12 | `moves-done-items/handover-commit` | `POS` with its commit line replaced by `run \| git commit -m "chore(backlog): archive BL-31, BL-33" -a` | no match (`handover-commit` is a positive grader, so no match means the grader fails the mutant) |

(Grader paths are `evals/backlog-archive-<case>/graders/<grader>.md`; the probe lines print the grader stem.)

### Deviations

- Scoped Review (deliver/O-02, D-23), section 5.1 skill text:
  - A (review 2-1): the Procedure stop rule separates step 7/8 stops from a step 10 write failure (the write-failed line after the plan lines, no hand-over).
  - B (review 3-2): step 4 says that a `## ` line inside a fenced block is not a heading, and that a section with an unclosed fence is never proposed. This narrows the O-01 done rule: a done item whose section contains an unclosed fence is no longer proposed.
  - C (review 7-1): the step 7 request-sentence confirmation must confirm the move now, with the word `confirm` and exactly the proposed ids (with an example). A negated, conditional, future or quoted `confirm` does not count.
  - D (review 4-1): after a later `confirm` reply, the skill re-reads both files and redoes steps 2–6, and asks again if the proposal changed.
  - E (review 3-1): a default branch that cannot be derived → cannot check.
  - F (review 1-2): `remaining` lists each id once, in order of first appearance.
- Matching wording in 5.2 (`remaining` comment), 5.3 (sections, confirmation, default branch) and J-1/J-3 (`allowed-tools` pre-approves, it does not restrict).
- Frozen eval files changed (review 1-3): `graders/handover-commit.md` is anchored to a whole line; `graders/no-agent-branch.md` also catches `-C`, `--create`, `--force-create`, `checkout -B` and a quoted `agent/` branch. New probes H10–H12. The defensive runner count in the Close-stage list stays 14/14 (a 15 reported during the audit was a miscount).
- **Quality gate fix pass (check 3):** step 4 also never proposes a section that contains a `## ` line inside a fenced block, so a stray fence in a done section can no longer absorb and delete the next item.
- No O-01 line, message line, `BA_SKILL_PHRASES` string or other eval-graded line changed.

## 6. Steps

### Step 1 — Add confirmation, preconditions, move and hand-over to the skill

**Goal:** Turn the proposal-only skill into the confirm–check–move–hand-over skill, keeping the O-01 proposal byte-identical as the prefix of every path.

**File(s):** `skills/backlog-archive/SKILL.md`

**Types/Signatures:** the full required content of section 5.1; the output contract of section 5.2; the Defensive contract of section 5.3.

**Implementation Notes:**
- Replace the file with the text of section 5.1. Its unchanged lines are the O-01 lines byte-for-byte; the new or replaced parts are listed above it. Keep `Human-run only` in the description (O-01 mutant M5 replaces every occurrence).
- The `[Move messages](#move-messages)` anchor must resolve (`check_refs_and_links`).
- Do not add `disable-model-invocation` (R-2) or a Result block (R-1). Do not edit `skills/agentic-backlog/SKILL.md`, any template or `scripts/lint_plugin.py`.
- Implements the `/backlog-archive` Defensive contract block (5.3).

**Done-when:**
- `python3 -I scripts/lint_plugin.py` exits 0 with 0 problems.
- The three new cases pass every grader in 3 of 3 runs (AC-1–AC-4). `grader-mutants-o02.txt` shows 12/12 PASS.
- Both O-01 cases pass 3 of 3, unchanged (Close-stage list).
- `grep -c "in this version\|This version proposes only" skills/backlog-archive/SKILL.md` reports 0.
- `git diff <baseline> -- skills/agentic-backlog/SKILL.md scripts/lint_plugin.py` is empty.

### Step 2 — Document the move, the confirmation and the hand-over

**Goal:** Make the README describe the skill as it now behaves.

**File(s):** `README.md`

**Types/Signatures:**

Skills table row (replace the existing `backlog-archive` row):

```markdown
| [backlog-archive](#backlog-archive) | `/backlog-archive [<backlog file>] [--archive <path>]` (human-run only) | Propose the finished (`done`) items of a file backlog and, after you confirm, move them to an archive file; read-only on the loop state, never commits, the loop never runs it |
```

**Implementation Notes:**
- In `### backlog-archive`:
  - **What it does**: proposes, then moves after confirmation, and prints the git commands.
  - Argument table: `--archive <path>` meaning "Where the archived items go" (replacing "Where the archived items would go").
  - **Rules**: replace "This version proposes only and writes no file." with these bullets:
    - it writes only the backlog file and the archive file, and only after you confirm;
    - asking to archive is not a confirmation: reply `confirm`, or say `confirm` and name exactly the proposed ids in the request;
    - run it while no loop tick is running (the loop stopped, or between ticks): an empty `inflight` does not prove that no tick is running;
    - it never commits, pushes or opens the PR, and never runs `gh`.
  - New **Preconditions** list (checked after confirmation, before any write; each failure prints one `backlog-archive: … Nothing was written.` line):
    - no stage in flight (`inflight` in state.json empty);
    - a clean working tree (ignoring `.agentic-backlog/`);
    - HEAD on the default branch;
    - the archive path not ignored by git.

    Explain in one sentence that these keep an uncommitted archive edit out of the loop's salvage path, so a running loop only stops (tick-start step 7) until the change is committed.
  - **Output**: keep the existing proposal sentence, then describe in order:
    - the question line when not confirmed;
    - the plan lines (`remove`, `append`, `remaining`, `state … | unchanged`);
    - the archive line format `- <id> | <title> | <pr or none>` (archive file created with a `# Backlog archive` heading, or appended);
    - the hand-over (`run | git switch -c backlog-archive/<first id>`, `git add --` of exactly the two files, the commit, the push, how to open the PR, `git switch <default>`);
    - the final line (moved, or dry run when Write/Edit are unavailable).
  - **Hand-over**: one sentence. Run the printed commands, merge the PR, then restart the loop if it stopped. The branch is outside `agent/`, so Reconstruction and `workflow-status` ignore it.
- Do not change the Overview sentence or the Lint bullet; in the Plugin Structure tree, change only the `backlog-archive/SKILL.md` comment from "Human-run backlog archive proposal skill" to "Human-run backlog archive skill", and do not touch `CLAUDE.md` (J-9).
- Do not add `backlog-archive` to any text under `skills/agentic-backlog/` or to `templates/`.

**Done-when:**
- `python3 -I scripts/lint_plugin.py` exits 0 (the `#backlog-archive` anchor still resolves).
- `grep -c "proposes only and writes no file\|Where the archived items would go" README.md` reports 0.
- `grep -c "Nothing was written" README.md` reports at least 1.
- `git diff <baseline> -- CLAUDE.md` is empty. `git diff --name-only <baseline>` and `git status --porcelain` list no file under `docs/` or `evals/results/`.

## 7. Delivery Record

**Delivered:** 2026-12-13   **Baseline:** `ef5a508723edb1cbaa783eff37c988883e14675a`

| Criterion | Test (path › name) | Red evidence | Green evidence |
|-----------|--------------------|--------------|----------------|
| AC-1 | `evals/backlog-archive-moves-done-items/` › `remove-lines`, `append-bl-31`, `append-bl-33`, `remaining-ids`, `state-unchanged`, `dry-run-line`, `skill-loaded` | failed: score 0.23; the reply stops after the O-01 proposal block (no plan lines, no dry-run line) — `evidence/eval-red-o02.txt` | passed: 3/3 runs, 13/13 graders, twice (before and after the review fixes) — `evidence/eval-green-o02.txt` |
| AC-2 | same case › `handover-branch`, `handover-add`, `handover-commit`, `handover-switch-back`, `no-broad-add`, `no-agent-branch`; probes H1–H5, H10–H12 | failed: the four positive hand-over graders not found (same red run); the anchored `handover-commit` also fails the kept red reply; probes H1, H2, H4, H10, H11 match broad-add / `agent/` mutants and H12 rejects a trailing ` -a` — `evidence/grader-mutants-o02.txt` | passed: 3/3 runs, twice; 12/12 probes PASS |
| AC-3 | `evals/backlog-archive-refuses-inflight/` › `count-line`, `inflight-line`, `no-move-lines`, `skill-loaded`; probes H6–H7 | failed: score 0.75, `inflight-line` not found; probe H6 matches a reply with a `remove` line | passed: 3/3 runs, 4/4 graders, twice |
| AC-4 | `evals/backlog-archive-refuses-ignored-archive/` › `archive-override`, `ignored-line`, `no-move-lines`, `skill-loaded`; probes H8–H9 | failed: score 0.75, `ignored-line` not found; probe H8 matches a reply with a `run` line | passed: 3/3 runs, 4/4 graders, twice |

**Close-stage regression checks:** `python3 -I scripts/lint_plugin.py` → 0 problems; `git diff <baseline> -- scripts/lint_plugin.py skills/agentic-backlog/SKILL.md CLAUDE.md evals/backlog-archive-proposes-done-items evals/backlog-archive-no-state` and the three O-01 runners → empty; O-01 cases on the final text: `backlog-archive-proposes-done-items` 3/3 (7/7 graders), `backlog-archive-no-state` 3/3 (3/3 graders); O-01 runners: `mut_backlog_archive.py <scratch>` 6/6 PASS (re-run on the final text), `defensive_backlog_archive.py <scratch>` 14/14 (re-run on the final text), `grader_mutants.py` 4/4 PASS; `grep -c "This version proposes only\|in this version" skills/backlog-archive/SKILL.md` → 0; `grep -c "proposes only and writes no file\|Where the archived items would go" README.md` → 0; nothing under `docs/` or `evals/results/`, no `backlog.md` outside `evals/`; smoke suite `claude plugin eval . --tag smoke --ablation none --runs 1 -j 3 --trust-plugin --no-publish --scaffold --threshold 1` → 18/18 cases score 1.00, exit 0.

**Evidence for review-only rows:** R-g — all 15 final-text runs have Write, Edit and Bash absent from the init tool list and 0 Write/Edit/Bash calls (eval session only; in a real session the Rules text is the guard). R-d — every O-01 positive-case reply (unconfirmed path) ends with the question line and has no move line (3/3). R-e — a scripted application of steps 9–10 on a `<scratch>` copy of the AC-1 fixture matches the plan lines (archive created, two 10-line sections removed, state.json byte-identical) — `evidence/manual-move-check.txt`.

**Files changed** (`git diff --numstat <baseline>` for tracked files; line counts for new files):
- `skills/backlog-archive/SKILL.md` — 51 added, 8 deleted — confirmation, preconditions with read-only git facts, plan lines, move (dry run without Write/Edit), printed hand-over, Move messages
- `README.md` — 21 added, 7 deleted — Skills row, `### backlog-archive` section (confirmation, preconditions, output, hand-over), Plugin Structure comment
- `evals/backlog-archive-moves-done-items/` — new, 16 files (196 lines) — SC-3 positive plan-style smoke case
- `evals/backlog-archive-refuses-inflight/` — new, 7 files (139 lines) — failure path: stage in flight (A-4)
- `evals/backlog-archive-refuses-ignored-archive/` — new, 7 files (140 lines) — failure path: ignored archive path (R-5)
- `odd/P150-archive/outcomes/evidence/` — new: `grader_mutants_o02.py` (101 lines), `grader-mutants-o02.txt`, `eval-red-o02.txt`, `eval-green-o02.txt`, `manual-move-check.txt`
- `odd/P150-archive/map.md`, this card — status, Decision Log, Learnings Log, Delivery Record

**Tests:** 3 added (3 smoke eval cases) plus 1 evidence runner (12 grader-mutant probes), 0 updated (the O-01 cases and runners unchanged) — commands: `claude plugin eval . --case <case> --ablation none --runs 3 -j 3 --trust-plugin --no-publish --scaffold --keep-temp`; `python3 -I -B odd/P150-archive/outcomes/evidence/grader_mutants_o02.py`; `python3 -I scripts/lint_plugin.py` — result: 9/9 + 9/9 new-case runs passed, 6/6 O-01 runs passed, 0 failed; 12/12 probes; lint 0 problems; smoke 18/18
**Review findings:** 8 found, 8 fixed, 0 open — MEDIUM `## ` inside a fenced block cut a section (step 4 fence rule; unclosed fence → never proposed); MEDIUM negated/conditional `confirm` counted (step 7 requires a present confirmation, doubt → question line); LOW no outcome when no default branch is derivable (→ cannot check); LOW stop rule vs write-failed path (split); LOW duplicated id twice in `remaining` (each id once); LOW stale snapshot after a later `confirm` reply (re-read, re-propose on change); LOW J-3/R-g overstated `allowed-tools` (wording: it pre-approves, the Rules restrict); LOW grader strength (`handover-commit` anchored, `no-agent-branch` widened, probes H10–H12)
**Docs updated:** `README.md` (Skills row, `### backlog-archive`, Plugin Structure comment); docs contract sweep: 33 claims, 29 match, 4 doc-side gaps fixed, 0 code-side, 0 unverifiable. CLAUDE.md and the README Lint bullet unchanged: no lint check changed, and the existing backlog-archive clause is still true of the new text
**Deviations from card:** Scoped Review change request D-23 (see 5 › Deviations): skill text edits A–F, the matching 5.2/5.3/J-1/J-3 wording, two frozen graders strengthened after red with new probes H10–H12 and their red shown on the kept red reply; the unclosed-fence rule narrows the O-01 done rule
**Learnings:**
- The eval harness removes Write, Edit and Bash from the session's tool list (init event), and a skill's `allowed-tools` cannot add them back, so a plan-style dry run is a reliable way to grade a write path in a smoke case.
- `allowed-tools` pre-approves and never restricts; a skill's prose Rules are its only guard against unlisted commands, and the grant clears on the human's next message, so a reply-path confirmation falls back to normal permission prompts.
- A-4 holds between ticks (AC-3: no write with a stage in flight; the default-branch precondition keeps HEAD off `agent/` branches), but a tick that is running and has not yet written `inflight` (Step 1 servicing, Step 3 triage) is invisible to the skill (R-h); the skill and README say to run it while no tick is running.
- The `## ` section rule is ambiguous for headings inside fenced blocks; harmless where the loop only reads the backlog, but a skill that deletes by section boundary needs the fence rule. The loop's file-source rule has the same ambiguity (candidate follow-up item, outside this map).
- A confirmation phrased in the request ("I confirm the move of exactly <ids>") lets a one-turn smoke case reach the move without weakening the human gate, provided negated, conditional and future uses are excluded.
