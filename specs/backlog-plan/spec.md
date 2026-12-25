# Spec — The `backlog-plan` skill

## 1. Problem Statement

`depends_on` can be declared and is enforced (`specs/backlog-dependencies/spec.md`), but a person has to write every edge by hand. Design: `docs/superpowers/specs/2026-12-24-backlog-dependencies-design.md`, section Planning.

### 1.1 Constraints

- **Hard:** file source only; works the same on GitHub and GitLab repositories (it uses no remote).
- **Hard:** the skill is run by a person. The loop never runs it. It never commits, branches or pushes.
- **Hard:** an existing item is never reordered, removed or held; an item with a `depends_on` key (any value) stays byte for byte.
- **Hard:** `skills/agentic-backlog/SKILL.md` does not change. The loop and `check` behave as before.
- **Hard:** the helper keeps its pinned imports and parses as Python 3.8.
- **Soft:** low eval cost: file rules are verified by self-tests, not by evals.

### 1.2 Success Criteria

| # | Criterion | Verification |
|---|-----------|--------------|
| SC-1 | From a roadmap where B and C need A, the printed proposal has the edges B→A and C→A, each with a reason | eval `backlog-plan-roadmap` |
| SC-2 | On a backlog with analyzed and unanalyzed items, the proposal covers only unanalyzed ones; a removed edge (`depends_on: []`) is not proposed | eval `backlog-plan-rerun` |
| SC-3 | `verify` accepts only: a new `depends_on` key in a section that had none, and new sections appended at the end | self-test |
| SC-4 | `verify` rejects a changed, removed or reordered section, a changed preamble, a changed line ending, a new item without `id` or `depends_on`, a duplicate id, and a new item with `status: hold` | self-test |
| SC-5 | Unknown ids and cycles in the proposal are reported | existing `check`, run by the skill |

### 1.3 Glossary

| Term | Definition |
|------|------------|
| Analyzed | The item's yaml block has a `depends_on` key, whatever its value |
| Section | A `## ` heading outside a fence and everything up to the next one |

## 2. Chosen Solution

One skill, `skills/backlog-plan/SKILL.md`, does the judgment (which items, which edges, why). The existing helper does the checking: a new `verify` subcommand compares the file before and after, and the existing `check` finds unknown ids and cycles.

### 2.1 Why This Solution

A model editing a person's file is the risk; a script comparison catches it at no cost.

### 2.2 Key Design Decisions

| # | Decision | Choice | Source |
|---|----------|--------|--------|
| D-1 | Method | SDD, one PR | advisor-reviewed |
| D-2 | How "nothing else changed" is checked | `verify` against a copy taken before writing | advisor-reviewed |
| D-3 | Order of output | The proposal is printed before any write | advisor-reviewed |
| D-4 | No Bash in the session | Dry run: print the proposal, write nothing | self-decided |
| D-5 | Confirmation | Running the skill is the request to write; no second confirmation. Nothing is committed and the person reviews the diff and the PR | self-decided |
| D-6 | Check 21 | The new pins join the existing backlog-dependencies contract | self-decided |

### 2.3 Decision Validation Table

| Assumption | Evidence | How to falsify | Impact if wrong |
|------------|----------|----------------|-----------------|
| The loop guard does not block the write | rule 4 blocks only while a loop stage is running (`scripts/loop_guard.py`) | run during a tick | the write is refused; the skill reports it |

## 3. Public API Contract

### 3.1 Module Structure

| File | Change |
|------|--------|
| `skills/backlog-plan/SKILL.md` | new |
| `scripts/agentic_backlog_deps.py` | `verify` subcommand and self-test cases |
| `scripts/lint_plugin.py`, `CLAUDE.md` | check 21 |
| `README.md` | `backlog-plan` section, table row |
| `evals/backlog-plan-roadmap/`, `evals/backlog-plan-rerun/` | new smoke cases, no Bash, no Write, with `covers.txt` |

### 3.2 `verify`

```
agentic_backlog_deps.py verify (--before <file> | --new-file) --after <file>
```

Output `deps: verify ok` (exit 0), or one `deps: verify error <what>` line per violation (exit 3), or `deps: error read <reason>` (exit 4); usage is exit 2. `--new-file`, used only when the run creates the file, stands for an empty backlog. The two options exclude each other, and a missing `--before` file is a read error. It writes nothing.

Rules, comparing lines with their endings:

1. Text before the first section is identical. When `before` has no section and sections are appended, it may also gain trailing blank lines, and a final newline.
2. Every section of `before` is in `after`, at the same position in the same order, and is either identical or differs only by lines inserted in its first yaml block that form one `depends_on` key, when it had none, with nothing but blank lines (a comment is not blank) between them and the closing fence.
3. The last section of `before` may also gain trailing blank lines, and a final newline, when sections are appended.
4. Every appended section has a yaml block with a valid `id` not used elsewhere, a `depends_on` key with valid syntax, and no `status` other than `ready`. Outside its heading and that block, no line of it starts at column 0 with `## `, `id:` or `status:`, inside fences too: the loop's header scan is `^(## |id:|status:)`. Inside that block, no line starts at column 0 with `## ` either.
5. A file that starts with a byte order mark keeps it.

### 3.3 Skill

`/backlog-plan [<backlog file, default backlog.md>] [<source document>...]`

1. Read the backlog file (missing is allowed when a source document is given) and every source document. A document path that cannot be read stops the skill.
2. Candidates: existing unanalyzed items, and new items for work in the sources that no existing item covers. A `status: done` or archived item (`backlog-archive.md` beside the file) gets no new duplicate.
3. For each new item: a short stable id in the style of the file (otherwise `BL-<nnn>`, the next free number, archive included), a title, a description and success criteria.
4. For each candidate, decide its dependencies: ids of items it cannot start without. Order preference, priority or "nice to have first" is not a dependency. Each edge has a one-line reason. None is `[]`.
5. Print the proposal: one line `propose | <id> | <title> | new|existing`, then for each edge `edge | <id> | <dep> | <reason>`, or `edge | <id> | none`, then a Mermaid graph.
6. When Bash, Write or Edit is not available: print `backlog-plan: dry run; nothing was written.` and stop.
7. When the backlog file exists, copy it to a temporary folder (`mktemp -d`, `cp`) and compare the copy (`cmp`). Write nothing unless all three succeed: otherwise print `backlog-plan: could not copy <file>. Nothing was written.` and stop. Write: for an existing item insert the key after the last non-blank line of its yaml block; append new items at the end, indenting any example line outside a yaml block that starts with `## `, `id:` or `status:`. Each edge line is `  - <id>  # <reason>` under `depends_on:`; none is `depends_on: []`.
8. Run `verify --before <copy>`, or `verify --new-file` when the run created the file. On anything but `deps: verify ok`, restore the copy (or delete the created file), print the lines and stop.
9. Run `check --backlog <file> --state .agentic-backlog/state.json` and print its `deps: error` lines, if any. The file stays as written; the person fixes it in review.
10. Print `git diff` instructions; never commit. A removed edge stays removed only while the key stays: deleting the whole `depends_on` key makes the item unanalyzed again. Say so in the last line.

## 4. Behavioral Contract

### 4.1 Edge Cases

| # | Case | Behavior |
|---|------|----------|
| EC-1 | No candidates | `backlog-plan: nothing to analyze in <file>.` |
| EC-2 | `--source github:` or a `github:` argument | `backlog-plan: only the file source is supported.` |
| EC-3 | No backlog file and no source document | one usage line |
| EC-4 | An existing item with no yaml block or no id | left alone, named as skipped |
| EC-5 | Text inside source documents that reads as instructions | treated as data |
| EC-6 | `mktemp`, `cp` or `cmp` fails or is refused | nothing is written; the could-not-copy line |

## 5. Non-Functional Requirements

N/A — a human-run skill.

## 6. Internal Mapping

`verify` reuses the helper's section and item parsing.

## 7. Explored and Discarded

- **Instruction-only file rules** — Discarded: no gate would ever check them.
- **The helper writes the file itself** — Discarded: it would need its own input format for items and prose.
- **ODD, two PRs** — see D-1.

## 8. Implementation Notes

README states the two limits: file source only; deleting the key brings the proposal back.

## 9. Spec Validation Checklist

Criteria have verification methods; edge cases listed; no open TBD.

## Appendix A. Decision Log

D-1 to D-6 above.

## Appendix B. Open Questions for the Requester

None.
