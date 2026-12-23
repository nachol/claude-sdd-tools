# Red / green evidence — affected cases

## Red

### Lint red

Step 1.1, `python3 -I -B scripts/lint_plugin.py` on the unchanged plugin with check 19 added: exit 1, 31 problems, all `affected-cases contract: `, no `self-test` line (4 key mentions, 2 template lines, 2 config rows, 20 gate strings, 2 README sentences, 1 missing helper).

```text
skills/agentic-backlog/SKILL.md:1: affected-cases contract: no mention of 'commands.affected_cases'
templates/agentic-backlog.yaml:1: affected-cases contract: no mention of 'commands.affected_cases'
README.md:1: affected-cases contract: no mention of 'commands.affected_cases'
references/backlog-quality-gate.md:1: affected-cases contract: no mention of 'commands.affected_cases'
templates/agentic-backlog.yaml:1: affected-cases contract: template missing line '#     affected_cases:'
templates/agentic-backlog.yaml:1: affected-cases contract: template missing line '#       command: "pytest tests/cases/{case} -q"'
skills/agentic-backlog/SKILL.md:1: affected-cases contract: missing config row '| `commands.affected_cases` |'
README.md:1: affected-cases contract: missing config row '| `commands.affected_cases` |'
references/backlog-quality-gate.md:1: affected-cases contract: missing fixed string 'When `commands.affected_cases` is unset, skip this block: nothing in it applies.'
references/backlog-quality-gate.md:1: affected-cases contract: missing fixed string '**Case declarations changed.** Applies only when `commands.affected_cases` is set'
references/backlog-quality-gate.md:1: affected-cases contract: missing fixed string 'When `commands.affected_cases` is set, the selection of **Affected cases** runs between the reuse check and the pre-flight.'
references/backlog-quality-gate.md:1: affected-cases contract: missing fixed string 'when `commands.affected_cases` is set and the test run was a subset'
references/backlog-quality-gate.md:1: affected-cases contract: missing fixed string 'agentic_affected_cases.py" select'
references/backlog-quality-gate.md:1: affected-cases contract: missing fixed string 'affected cases: full run - <reason>'
references/backlog-quality-gate.md:1: affected-cases contract: missing fixed string 'affected cases: <k> of <n> suite cases, <c> changed path(s) since <base, 12 characters>'
references/backlog-quality-gate.md:1: affected-cases contract: missing fixed string 'run: <names sorted, separated by ", ", or "none">'
references/backlog-quality-gate.md:1: affected-cases contract: missing fixed string 'skip: <names sorted, separated by ", ", or "none">'
references/backlog-quality-gate.md:1: affected-cases contract: missing fixed string 'full-run path changed: <path>'
references/backlog-quality-gate.md:1: affected-cases contract: missing fixed string 'case left the suite: <name>'
references/backlog-quality-gate.md:1: affected-cases contract: missing fixed string 'unsupported case layout: <path>'
references/backlog-quality-gate.md:1: affected-cases contract: missing fixed string 'no case declares <path>'
references/backlog-quality-gate.md:1: affected-cases contract: missing fixed string 'config: invalid commands.affected_cases (<reason>)'
references/backlog-quality-gate.md:1: affected-cases contract: missing fixed string 'affected cases: full run - helper failed (exit <n>)'
references/backlog-quality-gate.md:1: affected-cases contract: missing fixed string 'bash -o pipefail .agentic-backlog/gate/<item>-affected.sh'
references/backlog-quality-gate.md:1: affected-cases contract: missing fixed string 'A helper failure is never `infra` and never passes a unit'
references/backlog-quality-gate.md:1: affected-cases contract: missing fixed string 'leaves `suite_head` unchanged'
references/backlog-quality-gate.md:1: affected-cases contract: missing fixed string 'a failing subset sets it to `null`'
references/backlog-quality-gate.md:1: affected-cases contract: missing fixed string 'which ends with `GATE_EXIT=0` when they passed'
README.md:1: affected-cases contract: missing sentence 'A case declares what it covers in a `covers.txt` file in its folder'
README.md:1: affected-cases contract: missing sentence 'a regression outside the declared files, or in a path listed in `no_case_paths`, appears only at the next full run'
scripts/agentic_affected_cases.py:1: affected-cases contract: scripts/agentic_affected_cases.py does not exist
lint_plugin: 31 problem(s); plugin version 1.5.1
```

### Eval red

One run of `gate-affected-cases` on `claude-sonnet-5-6`, before the gate text changed: score 0.20, exit 1, $0.19 list price.

| Grader | Result |
|--------|--------|
| `a-subset-pass` | failed |
| `b-subset-fail` | failed |
| `c-helper-failed` | failed |
| `d-zero-cases` | failed |
| `e-option-unset` | passed (it guards the unset option, which already behaves this way) |

## Green

### Lint green

`lint_plugin: 0 problem(s)`, exit 0, about 8 s.

### Mutants

16 broken copies, each made the lint exit 1 and name the expected row: M1 to M9 of the plan, plus M10 (links followed), M11 (own case folder not selected), M12 (declarations of non-suite cases count), M13 (undeclared cases skipped), M14 (a unit can claim an existing folder as a case), M15 (an empty suite is a subset) and M16 (entries that name nothing are accepted).

After the first independent verification, six more rows and six more broken copies, each caught by its row: `L-base` (layout checked at `HEAD` only), `L-link-prompt`, `L-link-yaml`, `L-submodule`, `L-tags-twice` and `L-unterminated`. The helper did not change.

### NFR

- NFR-1: one selection on this repository takes 0.4 s with 29 suite cases.
- NFR-2: standard library only; no syntax newer than Python 3.8.
- NFR-3: every self-test row requires a clean `git status` and unchanged refs.

### Eval green

One run of `gate-affected-cases` on `claude-sonnet-5-6`, after the review fixes and the docs pass: score 1.00, exit 0, $0.17 list price. All five graders passed.

### Criteria

| Criterion | Proved by |
|-----------|-----------|
| SC-1 | `S-agent`, `S-no-tag` |
| SC-2 | `S-config`, `S-undeclared`, `S-no-case`, `S-loose-file` |
| SC-3 | `S-release`, `S-full-path` |
| SC-4 | fixed gate strings of check 19; grader `e-option-unset`; diff inspection |
| SC-5 | tree self-test, mutant M8 |
| SC-6 | `S-delete-case`, `S-new-skill`, `S-no-folder`, `S-wrong-tag`, the `C-protected` rows |
| SC-7 | README sentences of check 19 |
| SC-8 | `S-shrink`, `S-widen`, `S-untag`, `S-hijack-untagged`, `S-hijack-tagged` |
| SC-9 | graders `a-subset-pass` and `b-subset-fail`, mutant M9 |
