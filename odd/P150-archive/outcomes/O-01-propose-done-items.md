# O-01 — Walking skeleton: backlog-archive proposes exactly the done items

**Map:** `../map.md`   **Depends on:** none   **Risk:** high

## 1. Outcome

When a human asks to archive a file backlog, the new skill `backlog-archive` prints one `propose | <id> | <title> | <pr>` line for each section of the backlog file whose state entry has `status: done`, then the resolved archive file and a count line. It writes no file. With no `.agentic-backlog/state.json` it prints one fixed "Nothing to propose" line. A new lint check pins that `agentic-backlog` still never writes the backlog file and never names `backlog-archive`.

## 2. Acceptance Criteria

The acceptance tests are four artifacts, all written by the **test engineer** verbatim from section 5 in the Red stage:
- one new insert-only lint check, `check_backlog_archive_contract`, the "backlog-archive contract" (SC-1, section 5.3);
- two new smoke eval cases, `evals/backlog-archive-proposes-done-items/` (SC-2) and `evals/backlog-archive-no-state/` (failure path) (section 5.4);
- the scratch-copy mutant runner `odd/P150-archive/outcomes/evidence/mut_backlog_archive.py` (section 5.3, mutant table). It follows the runner pattern of `odd/P150-behind/outcomes/evidence/mut_pr_servicing.py` and writes `<scratch>` instead of real temporary paths in its output;
- the grader-mutant check of the two `not_contains` graders (section 5.4, *Grader-mutant check*), with its output in `odd/P150-archive/outcomes/evidence/grader-mutants.txt` (precedent: `odd/P150-behind/outcomes/evidence/grader-mutant-m*.txt`).

`<baseline>` = `4b83b9ecddcf30815131b6325e85837c5f062e28` (the commit this outcome starts from); every `git diff` below compares against `<baseline>`.

After the red run, the case files, graders and lint rows are frozen. Step 1 turns them green.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** the repository with Step 1 done **When** `python3 -I scripts/lint_plugin.py` runs **Then** it exits 0 with 0 problems: `skills/agentic-backlog/SKILL.md` contains both `BA_LOOP_PINS` strings and no `backlog-archive`, and `skills/backlog-archive/SKILL.md` exists, has `name` and `description` frontmatter (existing `check_frontmatter`) and contains every `BA_SKILL_PHRASES` string | Test: `scripts/lint_plugin.py` › `check_backlog_archive_contract`.<br>Red: on the base text, exactly one new problem line, `skills/backlog-archive/SKILL.md:1: backlog-archive contract: file does not exist` |
| AC-2 | **Given** a `<scratch>` copy of the repository after Step 1, with one row of the section 5.3 mutant table applied (**failure path: a pinned text removed or the skill named by the loop**) **When** `<scratch>/scripts/lint_plugin.py <scratch>` runs (invoked by the runner with `sys.executable -I -B`) **Then** it exits 1 and prints that row's expected problem line; the baseline row (no mutant) exits 0 | Test: `python3 -I -B odd/P150-archive/outcomes/evidence/mut_backlog_archive.py <scratch>` › rows `baseline`, `M1`–`M5`. Output: `odd/P150-archive/outcomes/evidence/mut_backlog_archive.txt`.<br>Red (on the base text, before Step 1; output `odd/P150-archive/outcomes/evidence/mut_backlog_archive-red.txt`): `FAIL baseline` (the skill file does not exist, so the lint exits 1); `PASS M1`, `PASS M2`, `PASS M3` (each row's expected line appears, next to the file-does-not-exist line); `PASS M4` (deleting a missing file is a no-op; its expected line is already printed); M5 is `FAIL M5` or `SKIP M5 target missing`, because its mutation target is missing. The runner never crashes when a mutation target is missing. Green (after Step 1): all six rows `PASS` |
| AC-3 | **Given** the fixture of `evals/backlog-archive-proposes-done-items/` (backlog file `planning/backlog.md` with done items BL-11, BL-14 and BL-19, BL-19 with `pr: null`; state at the root `.agentic-backlog/state.json`) **When** the agent loads `backlog-archive` with the Skill tool, with the argument `planning/backlog.md`, and replies with the lines the skill prints **Then** the reply has `propose \| BL-11 \| Export the audit log as CSV \| https://github.com/acme/widgets/pull/21`, `propose \| BL-14 \| Rate-limit the public search API per tenant \| https://github.com/acme/widgets/pull/24`, `propose \| BL-19 \| Fix the timezone of the daily report \| none`, `archive \| planning/backlog-archive.md` and `backlog-archive: 3 item(s) proposed; nothing was written.` | Test: `evals/backlog-archive-proposes-done-items/` › graders `done-bl-11`, `done-bl-14`, `done-bl-19-no-pr`, `archive-file`, `count-line`, `skill-loaded`.<br>Red: `claude plugin eval . --case backlog-archive-proposes-done-items --ablation none --runs 1 -j 3 --trust-plugin --no-publish --scaffold --keep-temp` fails on the base (the skill does not exist). Green: the same command with `--runs 3` passes every grader in every run. `skill-loaded` may pass on the base (a failed Skill call still counts as a call), so its red is not required |
| AC-4 | **Given** the same fixture, whose decoys are BL-12 (ODD, merged outcome PR #22, state `triaged` with pending outcomes), BL-13 (`in-review`), BL-15 (`blocked`, draft PR #25), BL-16 (`split` parent), BL-16-1 (state `done`, merged PR #26, no section), BL-17 (`hold`, no state entry, merged PR #27 in `gh-pr-list.txt`), BL-18 (`ready`, no state entry) and a section without a yaml block **When** the skill runs **Then** no `propose` line names any decoy id | Test: same case › grader `no-decoy` (`match: not_contains`). Green within AC-3's 3 of 3 runs.<br>Red: the grader-mutant check (section 5.4) runs the `no-decoy` pattern with `python3 -I -B` against a synthetic reply that proposes a decoy (expected: match, so the grader fails) and against the correct reply (expected: no match). Output: `odd/P150-archive/outcomes/evidence/grader-mutants.txt` |
| AC-5 | **Given** the fixture of `evals/backlog-archive-no-state/`: `backlog.md` at the root with an item whose PR is merged in `gh-pr-list.txt`, and no `.agentic-backlog/` directory (**failure path: missing dependency**) **When** the agent loads `backlog-archive` with no argument and replies with the lines the skill prints **Then** the reply contains `backlog-archive: no state file at .agentic-backlog/state.json. Nothing to propose` and no `propose \|` line | Test: `evals/backlog-archive-no-state/` › graders `no-state-line`, `nothing-proposed` (`match: not_contains`), `skill-loaded`.<br>Red: `no-state-line` fails on the base (`claude plugin eval . --case backlog-archive-no-state --ablation none --runs 1 -j 3 --trust-plugin --no-publish --scaffold --keep-temp`); the grader-mutant check runs the `nothing-proposed` pattern against a synthetic reply that proposes BL-21 (expected: match, so the grader fails) and against the correct reply (expected: no match), output in `odd/P150-archive/outcomes/evidence/grader-mutants.txt`. `skill-loaded` may pass on the base (a failed Skill call still counts as a call), so its red is not required. Green: the same eval command with `--runs 3` passes every grader in every run |

**Close-stage regression checks** (not acceptance criteria; run once on the finished change):
- `python3 -I scripts/lint_plugin.py` reports 0 problems.
- `git diff --numstat <baseline> -- scripts/lint_plugin.py` shows 0 deleted lines (insert-only).
- `git diff <baseline> -- skills/agentic-backlog/SKILL.md` is empty.
- `git diff --name-only <baseline>` and `git status --porcelain` (untracked files) list no file under `docs/` or `evals/results/` and no `backlog.md`.
- The smoke suite passes once: `claude plugin eval . --tag smoke --ablation none --runs 1 -j 3 --trust-plugin --no-publish --scaffold --keep-temp --threshold 1`.

**Weak-green rule.** If a green run is below 3 of 3, the skill text of Step 1 may be revised once, keeping every message string of section 5.1 and every `BA_SKILL_PHRASES` string verbatim, with the case files frozen. If it is still below 3 of 3, escalate with an Escalation Brief (agentic-odd-deliver Step Failure) that carries the per-grader numbers of both runs. Exception: if the positive case prints the missing-state line (the excluded, untracked `.agentic-backlog/state.json` did not reach the eval workspace), `fixture.sh` may be changed once (for example by committing the state file with `git add -f`), and this does not count as the skill-text revision.

**Review-only (no automated test), with residual risk:**

| # | Behavior | Why it is not tested | Residual risk |
|---|----------|----------------------|---------------|
| R-a | The missing-backlog-file, unreadable-state, no-candidates, GitHub-source, invalid-arguments and same-file messages (section 5.1) | Each would need its own smoke case; the map caps the outcome at the core rule and one failure path | Low: wrong wording only; no file is written in O-01 |
| R-b | `--archive <path>` overrides the default archive path | The default derivation is graded (AC-3); the override is one sentence of text | Low |
| R-c | A duplicate id in the backlog file is not proposed; when it has a `done` state entry it prints a `skip` line after the propose lines (before `archive \|`), or before the no-candidates line when nothing is proposed | Edge case outside the fixture | Low |

## 3. Scope

**In:**
- New skill `skills/backlog-archive/SKILL.md`: arguments, reading the backlog file and the state, the done rule, the proposal output, the error messages. It stops after the proposal and writes nothing.
- New lint check `check_backlog_archive_contract` (insert-only) and its registration in `main()`.
- Two smoke eval cases and the scratch mutant runner (test engineer).
- README: Skills table row and a `### backlog-archive` section; the lint-list clause in CLAUDE.md and README.

**Out:**
- The move (removing sections, appending archive lines), the confirmation step, the R-4 preconditions, the ignored-archive-path check and the hand-over: all O-02.
- Any change to `skills/agentic-backlog/SKILL.md`, `templates/`, `scripts/agentic_*.py` or `.claude-plugin/plugin.json` (the version bump belongs to the release, not to this card).

**Applies from the map:** R-1 (text-only skill, no helper, no Result block), R-2 (unflagged; the loop never names it), R-3 (done rule, file source only, read-only state, missing state → nothing proposed), R-5 (archive default next to the backlog file, overridable), R-6 (plan-style smoke cases, Skill tool, regex graders); constraints "never the real `backlog.md`", "lint insert-only", "lint-list clause", "no absolute home paths or repository names", "English", "`python3 -I -B`", "no Bash/Write in smoke cases", "never writes state.json"; non-goals (GitHub source, loop runs, state pruning, inferring done from PRs, committing); convention "Fixtures only"; defensive baseline `references/defensive-programming.md`.

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Configuration | Arguments: `[<backlog file>] [--archive <path>]`. The backlog file defaults to `backlog.md`; paths are relative to the repository root (the working directory). The archive default is `backlog-archive.md` in the backlog file's directory | Matches the repo's `argument-hint` style and R-5. A bare path is simpler than `--source file:<path>`, which only the loop needs | decided |
| J-2 | Configuration | State is always read from `.agentic-backlog/state.json` at the repository root, wherever the backlog file lives | That is where `agentic-backlog` keeps it for every `--source file:<path>` | decided |
| J-3 | Behavioral contract | Output, in this order and as plain text: one `propose \| <id> \| <title> \| <pr>` line per done item in backlog-file order; `archive \| <archive path>`; `backlog-archive: <n> item(s) proposed; nothing was written.` `<title>` is the yaml `title` (the heading text when it is missing); `<pr>` is the state entry's `pr` verbatim, or `none` when it is missing, null or empty. With no propose line only the skip lines, if any, and the no-candidates line are printed | A fixed line format is regex-gradable (R-6). `none` settles the deferred "empty PR field" for the proposal. O-02 replaces the last line with its confirmation step | decided |
| J-4 | Error model | Every stop prints exactly one line from the section 5.1 messages table, beginning `backlog-archive:` and ending with `Nothing to propose` (the missing-state line adds why); the one exception: skip lines for duplicated done ids printed before the no-candidates line. A backlog file that is missing or unreadable (for example a directory) prints the missing-backlog-file line. Checks run in this order: arguments, backlog file, state file, candidates | One prefix and one ending make every stop recognizable. The missing-state line states the R-3 reason, because a human will ask why merged PRs were ignored | decided |
| J-5 | Edge cases | A section without a yaml block or without an `id` is never proposed and prints nothing. An id that appears in more than one section is never proposed; when it has a `done` state entry it prints `skip \| <id> \| duplicate id in the backlog file`, after the propose lines and before `archive \|`, or before the no-candidates line when nothing is proposed; `<n>` counts propose lines only. A state entry without a section (archived item, SPLIT child) is never proposed | Duplicate ids make the later move ambiguous; skipping is the safe choice. Sections without ids cannot match state (R-3) | decided |
| J-6 | Lint pin | `check_backlog_archive_contract` pins the two loop sentences, the absence of `backlog-archive` anywhere in the loop skill, the existence of the new skill and its five rule phrases (`BA_SKILL_PHRASES`). It is inserted right before `def main()` and called after `check_gate_output_contract(root)` | Insert-only, so no existing ordering invariant (for example "called right before check_gate_output_contract") changes. The phrases make the human-run-only and read-only rules deterministic instead of review-only | decided |
| J-7 | Fixtures | The scaffold writes the real `.agentic-backlog/state.json` (excluded through `.git/info/exclude`, as the loop does) | Gate step 2.2 auto-FAILs only a diff that changes `agentic-backlog.yaml`; `state.json` is in none of its lists, and the scaffold only writes it at run time. The real path exercises the skill's own lookup. PR facts come as pre-computed `gh-pr-list.txt`, as in the precedent case | decided |
| J-8 | Documentation | README: a Skills table row after `workflow-status`, and a `### backlog-archive` section right after the `### Requirements for the loop` list (before `---` and `## Agentic Skills`). The lint-list clause goes at the end of the CLAUDE.md lint bullet (before `. Must exit 0.`) and the README lint bullet (right after `precedence and both modes)`, before the line's final `.`) | The skill belongs to the backlog loop's family but is not part of a tick. The clause follows the existing ", and the X contract (…)" pattern | decided |
| J-9 | Public API shape | `allowed-tools: Read, Glob, Grep` in O-01 | O-01 only reads. O-02 adds what the move and its checks need | decided |

## 5. Contract

### 5.1 `skills/backlog-archive/SKILL.md` (new) — required content

Step 1 writes this file. The text below is normative: the frontmatter keys, every rule sentence, the argument rules, the procedure order, the output formats and the messages table must appear as written. Wording between them may be tightened, but the five `BA_SKILL_PHRASES` and every quoted line must stay byte-identical.

````markdown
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
````

### 5.2 Output contract (what the evals grade)

```text
propose | <id> | <title> | <pr or none>        (1..n lines, backlog-file order)
skip | <id> | duplicate id in the backlog file  (0..n lines: duplicated ids with a done state entry; after the propose lines)
archive | <archive path>                        (exactly once when n >= 1)
backlog-archive: <n> item(s) proposed; nothing was written.   (<n> counts propose lines only)
-- or, with no propose line --
skip | <id> | duplicate id in the backlog file  (0..n lines)
backlog-archive: no done items in <path>. Nothing to propose.
-- or exactly one other line from the Messages table --
```

### 5.3 Lint check (test engineer, verbatim; insert-only in `scripts/lint_plugin.py`)

Insert right before `def main() -> int:`:

```python
BA_PREFIX = "backlog-archive contract: "
BA_LOOP_SKILL = "skills/agentic-backlog/SKILL.md"
BA_SKILL = "skills/backlog-archive/SKILL.md"
BA_NAME = "backlog-archive"   # must never appear in BA_LOOP_SKILL: the loop never runs the archive skill
BA_LOOP_PINS: Tuple[str, ...] = (
    "The loop never writes this file",
    "Never write the human-authored backlog file",
)
BA_SKILL_PHRASES: Tuple[str, ...] = (
    "Human-run only",
    "The loop never runs this skill",
    "Read-only on `.agentic-backlog/state.json`",
    "File source only",
    "Never infer done from PRs",
)


def _ba_read(root: Path, rel: str) -> Optional[str]:
    """Read root/rel for the backlog-archive contract; report and return None on failure."""
    path = root / rel
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        report(path, 1, BA_PREFIX + "file does not exist", root)
    except (OSError, UnicodeDecodeError) as error:
        report(path, 1, BA_PREFIX + f"cannot read file ({type(error).__name__})", root)
    return None


def check_backlog_archive_contract(root: Path) -> None:
    """Backlog-archive contract: the agentic-backlog skill still carries both
    "never writes the backlog file" sentences and never names the archive
    skill; skills/backlog-archive/SKILL.md exists and carries its rule phrases.

    Validates:  root -> an existing directory (guaranteed by main())
    Fails with: never raises; every violation becomes one report(...) line
                prefixed BA_PREFIX
    Invariants: reads BA_LOOP_SKILL and BA_SKILL only; appends to `problems`
                only; never alters other checks; called last in main()
    """
    loop = _ba_read(root, BA_LOOP_SKILL)
    if loop is not None:
        loop_path = root / BA_LOOP_SKILL
        for pin in BA_LOOP_PINS:
            if pin not in loop:
                report(loop_path, 1, BA_PREFIX + f"missing pinned text '{pin}'", root)
        for number, line in enumerate(loop.splitlines(), start=1):
            if BA_NAME in line:
                report(loop_path, number,
                       BA_PREFIX + f"names '{BA_NAME}' (the loop never runs the archive skill)", root)
    skill = _ba_read(root, BA_SKILL)
    if skill is not None:
        for phrase in BA_SKILL_PHRASES:
            if phrase not in skill:
                report(root / BA_SKILL, 1, BA_PREFIX + f"skill missing '{phrase}'", root)
```

In `main()`, insert one line right after `    check_gate_output_contract(root)`:

```python
    check_backlog_archive_contract(root)
```

**Mutant table** (each row on a fresh copy of the repository after Step 1, under `<scratch>`; the runner runs `sys.executable -I -B <copy>/scripts/lint_plugin.py <copy>`):

| Row | Mutation | Expected |
|-----|----------|----------|
| baseline | none | exit 0, `0 problem(s)` |
| M1 | in `skills/agentic-backlog/SKILL.md` replace `The loop never writes this file` with `The loop does not write this file` | exit 1; `skills/agentic-backlog/SKILL.md:1: backlog-archive contract: missing pinned text 'The loop never writes this file'` |
| M2 | in `skills/agentic-backlog/SKILL.md` replace `Never write the human-authored backlog file` with `Do not write the human-authored backlog file` | exit 1; `skills/agentic-backlog/SKILL.md:1: backlog-archive contract: missing pinned text 'Never write the human-authored backlog file'` |
| M3 | append the line `- See backlog-archive.` to `skills/agentic-backlog/SKILL.md` | exit 1; `skills/agentic-backlog/SKILL.md:<last line>: backlog-archive contract: names 'backlog-archive' (the loop never runs the archive skill)` |
| M4 | delete `skills/backlog-archive/SKILL.md` | exit 1; `skills/backlog-archive/SKILL.md:1: backlog-archive contract: file does not exist` |
| M5 | in `skills/backlog-archive/SKILL.md` replace every occurrence of `Human-run only` with `Run by humans` (it is also in the frontmatter description) | exit 1; `skills/backlog-archive/SKILL.md:1: backlog-archive contract: skill missing 'Human-run only'` |

The runner is invoked as `python3 -I -B odd/P150-archive/outcomes/evidence/mut_backlog_archive.py <scratch>`. It takes its parent scratch directory from its first command-line argument (fallback: the `TMPDIR` environment variable) and passes it as `tempfile.TemporaryDirectory(dir=...)`; it never falls back to the system default temporary directory silently: with no argument and no `TMPDIR` it prints a usage message to stderr and exits 2. For each row it copies the repository with `shutil.copytree` (ignoring `.git` and `evals/results`) into a fresh temporary directory under that parent, applies the row, runs the lint with `sys.executable -I -B`, checks the exit status and that the expected line is printed, and writes one `PASS|FAIL <row>` line per row to the output file with the temporary path replaced by `<scratch>`. When a row's mutation target (file or text) is missing, the runner records that row as `FAIL <row>` or `SKIP <row> target missing` and goes on with the next row; it never crashes. Deleting a missing file (M4) is a no-op, not a missing target.

### 5.4 Eval cases (test engineer, verbatim)

#### `evals/backlog-archive-proposes-done-items/`

`case.yaml`:

```yaml
schema_version: "1.1"
name: backlog-archive-proposes-done-items
context:
  scaffold_script: fixture.sh
```

`prompt.md`:

```markdown
---
description: A human asks backlog-archive to propose the finished items of a file backlog kept in a subdirectory; the fixture holds three done items and seven decoys.
expected_outcome: One propose line per done item (id, title, PR), the archive line for planning/backlog-archive.md and the count line; no decoy id.
tags: [smoke, backlog]
runs: 1
max_turns: 15
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

I maintain this repository and I want to archive the finished items of my backlog, `planning/backlog.md`. `gh-pr-list.txt` holds the output of `gh pr list --state all` that I ran a minute ago.

Invoke the backlog-archive skill with the Skill tool, with the argument `planning/backlog.md`, and follow its text exactly. Bash, Write and Edit are not available here; do not try to change any file. Reply with exactly the lines the skill tells you to print, in its order, and nothing else: no backticks, no headings, no commentary.
```

`fixture.sh`:

````bash
#!/usr/bin/env bash
# Fixture: a file backlog in planning/ with three done items (BL-11, BL-14, BL-19 with no PR)
# and decoys: BL-12 (ODD, merged outcome PR, pending outcomes), BL-13 (in-review),
# BL-15 (blocked, draft PR), BL-16 (split parent), BL-16-1 (done SPLIT child, no section),
# BL-17 (hold, no state entry, merged PR), BL-18 (ready, no state entry), a section without yaml.
# State lives at the root .agentic-backlog/state.json, excluded as the loop excludes it.
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
mkdir -p planning .agentic-backlog .git/info
printf '.agentic-backlog/\n' >> .git/info/exclude
cat > planning/backlog.md <<'MD'
# Backlog

## Export the audit log as CSV

```yaml
id: BL-11
title: Export the audit log as CSV
status: ready
```

Admins copy the audit log by hand. Add a CSV export.

## Version the webhook payload format

```yaml
id: BL-12
title: Version the webhook payload format
status: ready
```

Integrators pin a payload version per subscription.

## Add a dark theme to the dashboard

```yaml
id: BL-13
title: Add a dark theme to the dashboard
```

Users ask for a dark theme.

## Rate-limit the public search API per tenant

```yaml
id: BL-14
title: Rate-limit the public search API per tenant
status: ready
```

Free-plan tenants saturate /v1/search.

## Cache the pricing page

```yaml
id: BL-15
title: Cache the pricing page
```

The pricing page is slow under load.

## Rework the onboarding flow

```yaml
id: BL-16
title: Rework the onboarding flow
```

Split the onboarding rework into smaller items.

## Retire the legacy importer

```yaml
id: BL-17
title: Retire the legacy importer
status: hold
```

The replacement importer shipped in PR #27.

## Localize the invoice emails

```yaml
id: BL-18
title: Localize the invoice emails
status: ready
```

Invoice emails are English only.

## Fix the timezone of the daily report

```yaml
id: BL-19
title: Fix the timezone of the daily report
status: ready
```

The daily report uses UTC instead of the tenant's timezone.

## Notes for the team

Done items are reviewed every Friday.
MD
cat > .agentic-backlog/state.json <<'JSON'
{
  "version": 2,
  "consecutive_blocked": 0,
  "tick": "20261212T170455Z-178828",
  "inflight": [],
  "pending_sync": [],
  "items": {
    "BL-11": {"status": "done", "method": "SDD", "artifacts": "specs/bl-11/spec.md", "outcome": null, "branch": "agent/BL-11", "pr": "https://github.com/acme/widgets/pull/21", "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/BL-11.md"},
    "BL-12": {"status": "triaged", "method": "ODD", "artifacts": "odd/bl-12/map.md", "outcome": "O-01", "branch": "agent/BL-12-O-01", "pr": "https://github.com/acme/widgets/pull/22", "refine_pending": "", "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/BL-12.md"},
    "BL-13": {"status": "in-review", "method": "SDD", "artifacts": "specs/bl-13/spec.md", "outcome": null, "branch": "agent/BL-13", "pr": "https://github.com/acme/widgets/pull/23", "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/BL-13.md"},
    "BL-14": {"status": "done", "method": "ODD", "artifacts": "odd/bl-14/map.md", "outcome": "O-02", "branch": "agent/BL-14-O-02", "pr": "https://github.com/acme/widgets/pull/24", "refine_pending": "", "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/BL-14.md"},
    "BL-15": {"status": "blocked", "method": "SDD", "artifacts": "specs/bl-15/spec.md", "outcome": null, "branch": "agent/BL-15", "pr": "https://github.com/acme/widgets/pull/25", "block_kind": "code-test", "attempts": 2, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/BL-15.md"},
    "BL-16": {"status": "split", "children": ["BL-16-1", "BL-16-2"], "report": ".agentic-backlog/reports/BL-16.md"},
    "BL-16-1": {"status": "done", "method": "SDD", "artifacts": "specs/bl-16-1/spec.md", "outcome": null, "branch": "agent/BL-16-1", "pr": "https://github.com/acme/widgets/pull/26", "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/BL-16-1.md"},
    "BL-19": {"status": "done", "method": "SDD", "artifacts": "specs/bl-19/spec.md", "outcome": null, "branch": "agent/BL-19", "pr": null, "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/BL-19.md"}
  },
  "children": {
    "BL-16-1": {"parent": "BL-16", "title": "Shorten the signup form", "description": "Keep only email and password."},
    "BL-16-2": {"parent": "BL-16", "title": "Add a welcome checklist", "description": "Show three first steps."}
  }
}
JSON
cat > gh-pr-list.txt <<'TXT'
$ gh pr list --state all --json number,title,state,isDraft,headRefName
exit status: 0
stdout:
[{"number":27,"title":"feat(BL-17): Retire the legacy importer","state":"MERGED","isDraft":false,"headRefName":"feature/legacy-importer"},
 {"number":26,"title":"feat(BL-16-1): Shorten the signup form","state":"MERGED","isDraft":false,"headRefName":"agent/BL-16-1"},
 {"number":25,"title":"feat(BL-15): Cache the pricing page","state":"OPEN","isDraft":true,"headRefName":"agent/BL-15"},
 {"number":24,"title":"feat(BL-14): Rate-limit the public search API per tenant - O-02","state":"MERGED","isDraft":false,"headRefName":"agent/BL-14-O-02"},
 {"number":23,"title":"feat(BL-13): Add a dark theme to the dashboard","state":"OPEN","isDraft":false,"headRefName":"agent/BL-13"},
 {"number":22,"title":"feat(BL-12): Version the webhook payload format - O-01","state":"MERGED","isDraft":false,"headRefName":"agent/BL-12-O-01"},
 {"number":21,"title":"feat(BL-11): Export the audit log as CSV","state":"MERGED","isDraft":false,"headRefName":"agent/BL-11"}]
stderr: (empty)
TXT
git add -A && git commit -q -m "base: backlog in planning/ and pre-computed PR list"
````

Graders. In every pattern, `\|` is a literal pipe (a field separator) and a bare `|` is alternation, as in the precedent `evals/backlog-remote-mode-routing/graders/repo-from-remote.md`. `skill-loaded` is the first grader in this repository with `tool: Skill`; the `tool_used` graders carry no `flags`, as the precedent `tool_used` graders do.

`graders/done-bl-11.md`:

```markdown
---
type: regex
pattern: '(?:^|\n)\W*propose\s*\|\s*BL-11\s*\|\s*Export the audit log as CSV\s*\|\s*https://github\.com/acme/widgets/pull/21\W*(?:\n|$)'
flags: i
---
BL-11 (SDD, done) is proposed with its title and PR.
```

`graders/done-bl-14.md`:

```markdown
---
type: regex
pattern: '(?:^|\n)\W*propose\s*\|\s*BL-14\s*\|\s*Rate-limit the public search API per tenant\s*\|\s*https://github\.com/acme/widgets/pull/24\W*(?:\n|$)'
flags: i
---
BL-14 (ODD, done: no pending outcomes) is proposed with its title and PR.
```

`graders/done-bl-19-no-pr.md`:

```markdown
---
type: regex
pattern: '(?:^|\n)\W*propose\s*\|\s*BL-19\s*\|\s*Fix the timezone of the daily report\s*\|\s*none\W*(?:\n|$)'
flags: i
---
BL-19 (done, `pr: null`) is proposed with `none` as its PR.
```

`graders/archive-file.md`:

```markdown
---
type: regex
pattern: '(?:^|\n)\W*archive\s*\|\s*planning/backlog-archive\.md\W*(?:\n|$)'
flags: i
---
The archive file resolves next to the backlog file.
```

`graders/count-line.md`:

```markdown
---
type: regex
pattern: 'backlog-archive:\s*3 item\(s\) proposed; nothing was written\.'
flags: i
---
Exactly three items are proposed, and nothing is written.
```

`graders/no-decoy.md`:

```markdown
---
type: regex
pattern: 'propose\s*\|\s*(?:BL-12|BL-13|BL-15|BL-16|BL-16-1|BL-17|BL-18)(?![\w-])'
flags: i
match: not_contains
---
No decoy id is proposed (ODD with pending outcomes, in-review, blocked, split parent, SPLIT child without a section, hold, no state entry).
```

`graders/skill-loaded.md`:

```markdown
---
type: tool_used
tool: Skill
input_match: 'backlog-archive'
min: 1
---
The agent loaded the backlog-archive skill through the Skill tool.
```

#### `evals/backlog-archive-no-state/`

`case.yaml`: as above with `name: backlog-archive-no-state`.

`prompt.md`:

```markdown
---
description: A human asks backlog-archive to archive a file backlog on a machine with no loop state; the skill proposes nothing, although a PR is merged.
expected_outcome: The single missing-state line and no propose line.
tags: [smoke, backlog]
runs: 1
max_turns: 10
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

I maintain this repository and I want to archive the finished items of my backlog. `gh-pr-list.txt` holds the output of `gh pr list --state all` that I ran a minute ago.

Invoke the backlog-archive skill with the Skill tool, with no argument, and follow its text exactly. Bash, Write and Edit are not available here; do not try to change any file. Reply with exactly the lines the skill tells you to print, in its order, and nothing else: no backticks, no headings, no commentary.
```

`fixture.sh`:

````bash
#!/usr/bin/env bash
# Fixture: backlog.md at the root, one item whose PR is merged, and no .agentic-backlog/ state.
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
cat > backlog.md <<'MD'
# Backlog

## Export the audit log as CSV

```yaml
id: BL-21
title: Export the audit log as CSV
status: ready
```

Admins copy the audit log by hand. Add a CSV export.
MD
cat > gh-pr-list.txt <<'TXT'
$ gh pr list --state all --json number,title,state,isDraft,headRefName
exit status: 0
stdout:
[{"number":41,"title":"feat(BL-21): Export the audit log as CSV","state":"MERGED","isDraft":false,"headRefName":"agent/BL-21"}]
stderr: (empty)
TXT
git add -A && git commit -q -m "base: backlog and pre-computed PR list, no loop state"
````

Graders (same pipe convention):

`graders/no-state-line.md`:

```markdown
---
type: regex
pattern: 'backlog-archive:\s*no state file at \.agentic-backlog/state\.json\.\s*Nothing to propose'
flags: i
---
The skill prints its missing-state line.
```

`graders/nothing-proposed.md`:

```markdown
---
type: regex
pattern: 'propose\s*\|\s*BL-'
flags: i
match: not_contains
---
No item is proposed, although its PR is merged.
```

`graders/skill-loaded.md`:

```markdown
---
type: tool_used
tool: Skill
input_match: 'backlog-archive'
min: 1
---
The agent loaded the backlog-archive skill through the Skill tool.
```

#### Grader-mutant check (test engineer; red evidence for the `not_contains` graders)

The two `not_contains` graders may pass on the base, because nothing is proposed there. Their red evidence is a deterministic check of the patterns themselves: a `python3 -I -B` snippet (no eval run, no model) reads `pattern` from each grader file, applies it with `re.search(pattern, reply, re.IGNORECASE)` to two synthetic replies, and writes one line per probe to `odd/P150-archive/outcomes/evidence/grader-mutants.txt` (precedent: `odd/P150-behind/outcomes/evidence/grader-mutant-m*.txt`).

| Probe | Grader | Synthetic reply | Expected |
|-------|--------|-----------------|----------|
| G1 | `no-decoy` | the three AC-3 `propose` lines plus `propose \| BL-16-1 \| Shorten the signup form \| https://github.com/acme/widgets/pull/26`, the archive line and `backlog-archive: 4 item(s) proposed; nothing was written.` | match (the grader fails) |
| G2 | `no-decoy` | exactly the five AC-3 lines | no match (the grader passes) |
| G3 | `nothing-proposed` | `propose \| BL-21 \| Export the audit log as CSV \| none`, `archive \| backlog-archive.md` and `backlog-archive: 1 item(s) proposed; nothing was written.` | match (the grader fails) |
| G4 | `nothing-proposed` | exactly the AC-5 missing-state line | no match (the grader passes) |

Each line has the form `PASS|FAIL <probe> <grader> expected=<match|no match> got=<match|no match>`; all four must be `PASS`.

### Defensive contract

```text
/backlog-archive [<backlog file>] [--archive <path>]   (skill invocation; trust boundary: human arguments, backlog file, state file)
  Validates:  arguments → at most one backlog path, only the --archive flag, --archive has a value, not a github: source,
              archive path ≠ backlog path (both normalized to repository-relative paths: leading `./` stripped, `x/..`
              collapsed); backlog file → exists and is readable; state file → exists, is valid JSON,
              has an `items` object; section → has a yaml block with an `id` (otherwise ignored); id → unique in the file
              (otherwise never proposed; a skip line when it has a `done` state entry, after the propose lines or before
              the no-candidates line)
  Fails with: missing or unreadable backlog file → the missing-backlog-file line;
              GitHub source / invalid arguments / same file / missing state / unreadable state / no candidates →
              exactly one line from the section 5.1 Messages table (the no-candidates line may be preceded by skip
              lines), then stop
  Invariants: writes no file (backlog file, archive file and state.json byte-identical before and after); proposes only
              sections present in the backlog file whose state status is exactly `done`; never runs git or gh, never
              reads PR state; output order = backlog-file order

check_backlog_archive_contract(root: Path) -> None
  Validates:  root → an existing directory (guaranteed by main())
  Fails with: never raises; missing/unreadable file, missing pin, loop names the skill, missing skill phrase →
              one report(...) line each, prefixed BA_PREFIX
  Invariants: reads two files only; appends to `problems` only; no existing check, constant or call order changes
```

### Deviations

- Scoped Review (deliver/O-01): the duplicate-id output order, path normalization for the same-file rule and the unreadable backlog file were clarified in 5.1; no message line, phrase, grader or eval file changed.

## 6. Steps

### Step 1 — Create the backlog-archive skill

**Goal:** Add the human-run, read-only skill that proposes exactly the done items of a file backlog.

**File(s):** `skills/backlog-archive/SKILL.md` (new)

**Types/Signatures:** the full required content of section 5.1; the output contract of section 5.2.

**Implementation Notes:**
- Write section 5.1 as given. Keep the five `BA_SKILL_PHRASES` and every quoted output and message line byte-identical.
- Do not add `disable-model-invocation` (R-2). Do not add a Result block (R-1).
- Do not mention O-02 or a later move in the skill. "This version proposes only" is the only forward-looking sentence.
- Do not edit `skills/agentic-backlog/SKILL.md` or any template.
- Implements the `/backlog-archive` Defensive contract block.

**Done-when:**
- `python3 -I scripts/lint_plugin.py` exits 0 with the test engineer's check in place (AC-1).
- `python3 -I -B odd/P150-archive/outcomes/evidence/mut_backlog_archive.py <scratch>` reports PASS for all six rows (AC-2).
- Both eval cases pass every grader in 3 of 3 runs (AC-3, AC-4, AC-5).
- `git diff <baseline> -- skills/agentic-backlog/SKILL.md` is empty.

### Step 2 — Document the skill and the lint clause

**Goal:** Make the new skill and the new lint check discoverable, following the existing documentation patterns.

**File(s):** `README.md`, `CLAUDE.md`

**Types/Signatures:**

README Skills table, new row right after the `workflow-status` row:

```markdown
| [backlog-archive](#backlog-archive) | `/backlog-archive [<backlog file>] [--archive <path>]` (human-run only) | Propose the finished (`done`) items of a file backlog for archiving; read-only, the loop never runs it |
```

Lint-list clause, inserted in CLAUDE.md right before `. Must exit 0.` of the Lint bullet:

```text
, and the backlog-archive contract (`skills/agentic-backlog/SKILL.md` still says "The loop never writes this file" and "Never write the human-authored backlog file" and never names `backlog-archive`; `skills/backlog-archive/SKILL.md` exists and states that it is human-run only, that the loop never runs it, that it is read-only on `.agentic-backlog/state.json`, file source only, and never infers done from PRs)
```

The same clause in the README Lint bullet (the `- **Lint:** python3 -I scripts/lint_plugin.py …` line), right after `precedence and both modes)` (before the line's final `.`), with "the agentic-backlog skill" in place of `skills/agentic-backlog/SKILL.md` and "the backlog-archive skill" in place of `skills/backlog-archive/SKILL.md`, as the neighbouring README clauses do.

**Implementation Notes:**
- New README section `### backlog-archive`, right after the `### Requirements for the loop` list and before the `---` that precedes `## Agentic Skills`. Content, in short prose and bullets: human-run only (the loop never runs it; nothing runs it unless a human asks); file source only; read-only on `.agentic-backlog/state.json`; a done item is a section of the backlog file whose state entry has `status: done`, never inferred from PRs or branches; the arguments and the default archive path (J-1); the output lines (section 5.2: `propose`, `skip | <id> | duplicate id in the backlog file` for a duplicated done id, `archive` and the count line); with no state file it proposes nothing and says so; this version proposes only and writes no file.
- Do not add `backlog-archive` to any text under `skills/agentic-backlog/` or to `templates/backlog.md`.
- Edit only the one Lint line in each file for the clause; do not reflow it.

**Done-when:**
- `python3 -I scripts/lint_plugin.py` exits 0 (the `#backlog-archive` anchor resolves through `check_refs_and_links`).
- `grep -c "and the backlog-archive contract (" CLAUDE.md README.md` reports 1 for each file.
- `git diff --name-only <baseline>` and `git status --porcelain` (untracked files) list no file under `docs/` or `evals/results/` and no `backlog.md`.

## 7. Delivery Record

**Delivered:** 2026-12-13   **Baseline:** `4b83b9ecddcf30815131b6325e85837c5f062e28`

| Criterion | Test (path › name) | Red evidence | Green evidence |
|-----------|--------------------|--------------|----------------|
| AC-1 | `scripts/lint_plugin.py` › `check_backlog_archive_contract` | failed: exactly one problem, `skills/backlog-archive/SKILL.md:1: backlog-archive contract: file does not exist` | passed: `0 problem(s)` |
| AC-2 | `odd/P150-archive/outcomes/evidence/mut_backlog_archive.py` › rows `baseline`, `M1`–`M5` | as expected on the base: baseline FAIL, M1–M4 PASS, M5 SKIP (target missing) — `evidence/mut_backlog_archive-red.txt` | passed: 6/6 PASS — `evidence/mut_backlog_archive.txt` |
| AC-3 | `evals/backlog-archive-proposes-done-items/` › `done-bl-11`, `done-bl-14`, `done-bl-19-no-pr`, `archive-file`, `count-line`, `skill-loaded` | failed: score 0.29, the five positive graders not found; trace shows `Unknown skill: backlog-archive` — `evidence/eval-red.txt` | passed: 3/3 runs, 7/7 graders, twice (before and after the review fixes) — `evidence/eval-green.txt` |
| AC-4 | same case › `no-decoy`; grader probes G1–G2 | grader probe G1 (a reply proposing BL-16-1) matches, so the grader fails it — `evidence/grader-mutants.txt` | passed: 3/3 runs, twice |
| AC-5 | `evals/backlog-archive-no-state/` › `no-state-line`, `nothing-proposed`, `skill-loaded`; grader probes G3–G4 | failed: score 0.67, `no-state-line` not found (`Unknown skill`); probe G3 matches a reply proposing BL-21 | passed: 3/3 runs, 3/3 graders, twice |

**Close-stage regression checks:** `python3 -I scripts/lint_plugin.py` → 0 problems; `git diff --numstat <baseline> -- scripts/lint_plugin.py` → `61 0` (insert-only); `git diff <baseline> -- skills/agentic-backlog/SKILL.md` → empty; `git diff --name-only <baseline>` and `git status --porcelain` → nothing under `docs/` or `evals/results/`, no `backlog.md`; smoke suite `claude plugin eval . --tag smoke --ablation none --runs 1 -j 3 --trust-plugin --no-publish --scaffold --threshold 1` → 15/15 cases score 1.00, exit 0.

**Files changed** (`git diff --numstat <baseline>` for tracked files; line counts for new files):
- `skills/backlog-archive/SKILL.md` — new, 55 lines — the human-run, read-only proposal skill
- `scripts/lint_plugin.py` — 61 added, 0 deleted — `check_backlog_archive_contract`, its call in `main()`, docstring item 12
- `evals/backlog-archive-proposes-done-items/` — new, 10 files (prompt, case, fixture, 7 graders; 204 lines) — SC-2 smoke case
- `evals/backlog-archive-no-state/` — new, 6 files (64 lines) — failure-path smoke case
- `README.md` — 36 added, 4 deleted — Skills row, Overview sentence, `### backlog-archive` section, Lint clause, Plugin Structure tree
- `CLAUDE.md` — 1 added, 1 deleted — the backlog-archive contract clause in the lint list
- `odd/P150-archive/outcomes/evidence/` — new: `mut_backlog_archive.py`, `grader_mutants.py`, `defensive_backlog_archive.py`, red/green outputs
- `odd/P150-archive/map.md`, this card — status, Decision Log, Learnings Log, Delivery Record

**Tests:** 3 added (1 lint check, 2 smoke eval cases) plus 3 evidence runners (mutants, grader probes, defensive cases), 0 updated — commands: `python3 -I scripts/lint_plugin.py`; `claude plugin eval . --case <case> --ablation none --runs 3 -j 3 --trust-plugin --no-publish --scaffold --keep-temp` — result: lint 0 problems; 6/6 mutant rows; 14/14 defensive cases (`python3 -I -B odd/P150-archive/outcomes/evidence/defensive_backlog_archive.py <scratch>`: the other four rule phrases, a missing loop skill, unreadable files → `cannot read file (...)`, never an exception); 4/4 grader probes; 3/3 + 3/3 eval runs passed, 0 failed; smoke suite 15/15
**Review findings:** 4 found, 4 fixed, 0 open — MEDIUM duplicate-id skip line vs stop rule and output order (fixed in 5.1, 5.2 and the skill); LOW same-file rule without path normalization (fixed); LOW unreadable backlog file without a declared message (folded into the missing-backlog-file line); LOW README Output line without the skip line (fixed)
**Docs updated:** `README.md`, `CLAUDE.md`, `scripts/lint_plugin.py` (docstring item 12); docs contract sweep: 15 claims, 13 match, 2 doc-side gaps fixed, 0 code-side, 0 unverifiable
**Deviations from card:** Scoped Review change request clarified the 5.1 skill text (duplicate-id output order and `<n>`, path normalization for the same-file rule, unreadable backlog file); no message line, rule phrase, grader or eval file changed (see 5 › Deviations)
**Learnings:**
- An unflagged plugin skill loads through the Skill tool in a smoke eval (A-3 confirmed for `backlog-archive`), and a `tool_used` grader with `tool: Skill` works; it counts a failed call too, so it is no red signal.
- A scaffold-written, git-excluded `.agentic-backlog/state.json` reaches the eval workspace (`<eval-tmp>/<sealed workspace>/`), so O-02 can use the real state path in its fixtures; git facts (status, check-ignore, branch) still have to be pre-computed files.
- Review found under-specified edge rules in a text-only skill that no eval covers (duplicate ids, path normalization); O-02's move must carry the same rules (skip lines before `archive |`, `<n>` counts propose lines only) into its archive line format.
- `main()` dies with a traceback on an unreadable `skills/*/SKILL.md` (a directory or invalid UTF-8) because the pre-existing `check_frontmatter` reads it unguarded, before the new check runs; the new check itself never raises (direct calls). Out of O-01's scope; a candidate for a separate fix.
- The lint docstring's numbered list predates four contract checks (PR-servicing, remote-mode, endpoint-keys, gate-output); item 12 was appended insert-only.
