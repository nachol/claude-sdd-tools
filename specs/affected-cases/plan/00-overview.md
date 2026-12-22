# Implementation Plan — Run only the affected eval cases at the gate

Spec: `specs/affected-cases/spec.md`. Read all of it before any step. This plan fixes signatures, texts and test rows; for behaviour it points to the spec section. Lint check 19 (with the helper's self-tests), the smoke case, the template, README and CLAUDE.md edits are spec deliverables (spec 3.1, 8.1, 8.3), so they are ordinary steps here.

## Execution Order

```
Phase 1 RED                    Phase 2 GREEN                                        Phase 3 VERIFY
1.1 lint check 19         ──►  2.1 helper ──► 2.2 gate reference ──► 2.3 skill  ──►  3.1 lint, mutants, timing
1.2 smoke case, red run        ──► 2.4 template, README, CLAUDE.md ──► 2.5 covers    3.2 new case green (after review and docs)
```

## Phases

| Phase | File | Type | Description |
|-------|------|------|-------------|
| 1 | `01-red.md` | Sequential | Check 19 with its self-tests, and the smoke case `gate-affected-cases`; both seen failing |
| 2 | `02-green.md` | Sequential | The helper, the gate text, the config row, the template, README, CLAUDE.md and the declarations |
| 3 | `03-verify.md` | Sequential | Clean lint, mutants, NFR checks, and one green run of the new case |

## Dependencies Graph

```
1.1 ──► 2.1 ──► 2.2 ──► 2.3 ──► 2.4 ──► 2.5 ──► 3.1 ──► [review-agent, docs-agent] ──► 3.2
1.2 ────────────▲  (the red run must be recorded before the gate reference changes)
```

2.1 comes before 2.2 because lint check 4 rejects a `${CLAUDE_PLUGIN_ROOT}` path that does not exist.

## Conventions

- All content in English. Edits are anchored on quoted text, never on line numbers. Do not renumber lists.
- Do not touch `agentic-backlog.yaml`, `.claude-plugin/plugin.json`, `CORE_CEILING_BYTES`, `CG_REUSE_BLOCK`, `CG_PREFLIGHT_BLOCK`, `CG_LINES`, or any existing eval file. The only change to an existing case folder is its new `covers.txt`.
- An installed hook rejects any command or file content with a literal absolute home path. Use relative paths and run from the repository root.
- Python: standard library only, 3.8 syntax (`from __future__ import annotations`; `typing` names in runtime expressions; no `match`, no `removeprefix`). Run it as `python3 -I -B`.
- Every docstring has the `Validates` / `Fails with` / `Invariants` block, as in `scripts/agentic_test_summary.py`.
- Every check-19 message starts with `affected-cases contract: `. The lint never imports the helper; it runs it as a process.
- Free test: `python3 -I -B scripts/lint_plugin.py`. **Never run the full smoke suite in this plan; the gate runs it once at the end.** The only paid runs are the two runs of the new case (1.2 and 3.2).
- Evidence goes to `specs/affected-cases/red-green.md`, with the headings that the steps name. Never record a run that did not happen: write `not run — <reason>`.
- Check-19 problems expected on the real tree: 31 after 1.1 and 1.2, 30 after 2.1, 9 after 2.2, 7 after 2.3, 0 after 2.4 and later. Every other check stays at 0. One existing gate is sensitive to machine load (`clean-latency: … >= 50 ms`, hook contract): when only that line appears in addition, run the lint again and do not change it. No `self-test` line may remain from 2.1 on.

### Assumptions this plan fixes

These close details that the spec leaves open. Each one leans to a full run.

- **A-1, layout checks at both revisions.** Reason 3 is checked at the base and at `HEAD`. Printed path: the file for a file that is too deep, a wrong `name` or unreadable tags; the case folder without a final `/` for a bad folder name.
- **A-2, reason 2 against unreadable tags.** A base suite case "left the suite" only when it is absent at `HEAD` or its `HEAD` tags are readable and lack the tag. Unreadable tags at either revision are reason 3.
- **A-3, tags in both files.** When `prompt.md` and `case.yaml` both set `tags` and the sets differ, the tags cannot be read. No `tags` key in either file means no tags.
- **A-4, readable tags.** Only `[a, b]` on one line, or a block list of `- a` lines. Items may be quoted and match `[A-Za-z0-9_.:/-]+`. A trailing ` # comment` is allowed. A scalar, an empty value, a duplicate key or an unterminated frontmatter cannot be read.
- **A-5, repository root.** `git rev-parse --show-prefix` must print an empty line; otherwise exit 4 (`not at the repository root`). `git ls-tree` depends on the current folder, so a wrong folder would hide every case.
- **A-6, old script.** It is removed right after argument parsing, so also before exits 3 and 4. The helper does not create the parent folder; the gate already did.
- **A-7, corrected declarations.** The table of spec 8.1 misses files that the cases read. Step 2.5 has the corrected table.
- **A-8, skill rows.** The ceiling leaves no room for every phrase of the `commands.preflight` row. Its mask and narrowing rule is dropped from the row only: the skill still states it twice, at tick start step 3 (`commands.preflight` included, for masks only) and in its Quality gate section (`it names one case by design`).

## Delivery Checklist

- [ ] All steps completed and verified against their Done-when criteria
- [ ] No compiler/interpreter errors
- [ ] All exported symbols have doc comments
- [ ] No internal types leaked through public API
- [ ] Code follows project conventions defined above
- [ ] `python3 -I -B scripts/lint_plugin.py` prints 0 problems and exits 0
- [ ] `git diff --name-only origin/main` lists neither `agentic-backlog.yaml` nor `.claude-plugin/plugin.json`
- [ ] The full smoke suite was not run during delivery

## Changes after the review

The review found 12 defects, 4 of them serious. `spec.md` holds the corrected behaviour, and it wins over the texts of `01-red.md` and `02-green.md` where they differ:

| Change | Rows or text |
|--------|--------------|
| A folder is a case only when it was one at the base or is new | `S-hijack-untagged`, `S-hijack-tagged` |
| A declaration of a file in another case's folder counts | `S-shared-suite`, `S-shared-manual` |
| No suite case at all is a full run (`no suite case found`) | `S-no-folder`, `S-wrong-tag` |
| Full run when `commands.test` is unset or `commands.test_summary` is set | gate text |
| A declaration entry that names nothing at the base makes the declaration invalid | `S-entry-type` |
| Submodule changes are always listed | `S-submodule` |
| A link in place of a case or of a file that the helper reads is an unsupported layout | `L-link-*` |
| Flow-style or indented metadata cannot be read | `L-flow`, `L-indented` |
| The case command has its own line in the script | `X-status`, with a trailing comment |
| The gate creates the script folder; the skill names the case command in its mask check | gate text, skill |
| The `agentic-implement-reports-*` cases declare `references/defensive-programming.md` | `covers.txt` |
| The template's example is a plugin eval command | template |
