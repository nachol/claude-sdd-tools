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
    - `open | a pull request from <branch> into <default> (gh pr create, the REST API or the web UI; on GitLab, a merge request in the web UI)`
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
