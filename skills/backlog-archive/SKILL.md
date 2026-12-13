---
name: backlog-archive
description: Use only when a human explicitly asks to archive the finished items of an agentic-backlog file backlog (backlog.md or another file-source path). Human-run only; the backlog loop and other agents never run it on their own. Proposes the items whose loop state is done; read-only on .agentic-backlog/state.json; never infers done from PRs.
argument-hint: "[<backlog file, default backlog.md>] [--archive <path>]"
allowed-tools: Read, Glob, Grep
---
# Backlog Archive Skill

Proposes the finished items of an `agentic-backlog` file backlog for archiving.

- **Human-run only.** Run this skill only when a human asks to archive backlog items. The loop never runs this skill, and no agent runs it on its own initiative.
- **File source only.** It works on the human-authored backlog file of the file source. GitHub-source items are archived by closing their issues.
- **Read-only on `.agentic-backlog/state.json`.** It never writes, edits or deletes the loop's state file. An archived item keeps its state entry, so the loop never restarts it.
- **Never infer done from PRs.** A merged PR, a branch or a `gh` result never makes an item done. Only the loop's state decides.
- This version proposes only. It writes no file and stops after the proposal.

## Arguments

`[<backlog file>] [--archive <path>]`, paths relative to the repository root (the working directory).

- `<backlog file>`: optional, default `backlog.md`.
- `--archive <path>`: optional. Default: `backlog-archive.md` in the backlog file's directory (`backlog.md` → `backlog-archive.md`; `planning/backlog.md` → `planning/backlog-archive.md`).

## Procedure

Stop at the first step that prints a message from the [Messages](#messages) table: print that one line and nothing else. The one exception: skip lines printed before the no-candidates line.

1. **Arguments.** An argument that starts with `github:` (or `--source github:`) → GitHub source. More than one backlog file, an unknown flag, or `--archive` without a path → invalid arguments. An archive path equal to the backlog file, compared after normalizing both to repository-relative paths (strip a leading `./`, collapse `x/..`) → same file.
2. **Backlog file.** Read it with the Read tool. Missing or unreadable (for example a directory) → missing backlog file.
3. **State.** Read `.agentic-backlog/state.json` at the repository root with the Read tool, by that exact path (Glob may skip hidden directories). Missing → missing state. Not valid JSON, or no `items` object → unreadable state.
4. **Sections.** Each `## ` heading starts a section. Its first fenced `yaml` block gives `id` and `title`. A section without a yaml block or without an `id` is never proposed.
5. **Done items.** A done item is a section whose `id` has an entry in `items` with `status` exactly `done`. Nothing else is a done item: not another status, not an entry in `children`, not a state entry without a section, not a PR's state. An `id` that appears in more than one section is never proposed; it is reported in step 6 if it has a `done` state entry.
6. **Proposal.** No propose line → print the skip lines, if any, then the no-candidates line. Otherwise print, as plain text without backticks, bullets or commentary:
   - one line per done item, in backlog-file order: `propose | <id> | <title> | <pr>`. `<title>` is the yaml `title` (the heading text when it is missing). `<pr>` is the state entry's `pr` verbatim, or `none` when it is missing, null or empty;
   - then one `skip | <id> | duplicate id in the backlog file` line for each duplicated id that has a `done` state entry; `<n>` counts propose lines only;
   - then `archive | <archive path>`;
   - then `backlog-archive: <n> item(s) proposed; nothing was written.`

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

## Rules

- Never write, edit, create or delete any file in this version.
- Never write `.agentic-backlog/state.json`, reports or branches.
- Never run `git`, `gh` or any command that queries PRs.
