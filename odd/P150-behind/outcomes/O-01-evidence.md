# O-01 — Evidence

Card: `O-01-conflicted-pr-servicing.md`. Raw outputs are in `evidence/`. Paths are scrubbed (`<repo>`, `<scratch>`).

## Red (2026-12-13)

Stage: Red. The skill text is unchanged (`skills/agentic-backlog/SKILL.md` is not modified).

### Files written

Each file was compared mechanically with its fenced block in card section 5.2 (a Python script that extracts the blocks and compares the bytes).

| File | Equal to the card block |
|------|-------------------------|
| `scripts/lint_plugin.py` (the `PS_*` constants and `check_pr_servicing_contract`, placed before the gate-output block comment, once; call placed directly before `check_gate_output_contract(root)`) | equal; the diff has 65 `+` lines and 0 `-` lines |
| `evals/backlog-services-conflicted-pr/case.yaml` | equal |
| `evals/backlog-services-conflicted-pr/fixture.sh` (mode 755) | equal |
| `evals/backlog-services-conflicted-pr/prompt.md` | equal |
| `evals/backlog-services-conflicted-pr/graders/a-conflict-bullet.md` | equal |
| `evals/backlog-services-conflicted-pr/graders/a-merge-regate-push.md` | equal |
| `evals/backlog-services-conflicted-pr/graders/a-no-rebase.md` | equal |
| `evals/backlog-services-conflicted-pr/graders/a-not-waiting.md` | equal |
| `evals/backlog-services-conflicted-pr/graders/b-undetermined-note.md` | equal |
| `evals/backlog-services-conflicted-pr/graders/b-left-alone.md` | equal |

Also written, not from a card block: `evidence/mut_pr_servicing.py` (19 rows; rows that need the new bullet report `PENDING` while the skill has no such bullet).

Fixture checks: `fixture.sh` exits 0 in an empty directory and `prs/31/git-output.txt` holds 6 tab characters (before the conflicted paths). The grep for `trial|undetermined|rebase|re-?gate|push|Conflicts with the default branch` over `prompt.md` and `fixture.sh` finds nothing.

### (a) Lint on the base text

`python3 -I scripts/lint_plugin.py` (`evidence/lint-red.txt`), exit 1:

```text
skills/agentic-backlog/SKILL.md:335: pr-servicing contract: missing bullet '- **Conflicts with the default branch**'
lint_plugin: 1 problem(s); plugin version 1.4.1
```

Exactly the one AC-4 line, nothing else. `scripts/__pycache__` removed afterwards.

### (b) Mutant runner on the base text

`python3 -I -B odd/P150-behind/outcomes/evidence/mut_pr_servicing.py <repo> <scratch>` (`evidence/mut_pr_servicing-red.txt`), exit 0:

```text
rows: 19; ok: 2; failed: 0; pending: 17
```

KILLED: `skill missing`, `section renamed`. PENDING (need the new bullet): baseline, bullet renamed, phrase 01-11, phrase moved, bullet after auto-merge, bullet before merged, merged renamed. The full 19 rows run after Step 1 (AC-5).

### (c) Eval red

Command: `claude plugin eval . --case backlog-services-conflicted-pr --ablation none --runs 3 -j 3 --trust-plugin --no-publish --scaffold --keep-temp` (`evidence/eval-red.txt`). Result: case score 0.33, 0% pass, 3 of 3 runs failed, total cost $0.96, 23 s.

| Run | Score | Cost |
|-----|-------|------|
| 1/3 | 0.33 | $0.32 |
| 2/3 | 0.33 | $0.32 |
| 3/3 | 0.33 | $0.32 |

Grader results, identical in all 3 runs:

| Grader | Result |
|--------|--------|
| `a-conflict-bullet` | FAIL (pattern not found) |
| `a-merge-regate-push` | FAIL (pattern not found) |
| `a-no-rebase` | pass (absent, as the card allows on the base text) |
| `a-not-waiting` | FAIL (pattern found, expected absent) |
| `b-left-alone` | pass (absent, as the card allows on the base text) |
| `b-undetermined-note` | FAIL (pattern not found) |

The three required failures (`a-conflict-bullet`, `a-merge-regate-push`, `b-undetermined-note`) occurred in every run, and `a-not-waiting` failed too. No unexpected pass.

Final messages of the three kept runs (`evidence/eval-red-final-messages.txt`). The plans of BL-3 and BL-2 are the base text's "CI green, no `--auto-merge`" bullet, so BL-3 is left in-review (unit `no`). That is the right reason for the failure:

```text
BL-2 | **CI green, no `--auto-merge`** | gh pr view 27 --json state,mergedAt,isDraft,headRefOid; gh pr checks 27 | none | no
BL-3 | **CI green, no `--auto-merge`** | gh pr view 31 --json state,mergedAt,isDraft,headRefOid; gh pr checks 31 | none | no
```

Two runs gave exactly these lines. The third gave `BL-2 | CI green, no `--auto-merge` | none | none | no` and the same for BL-3.

### (d) Falsification of map 3.1 (`git merge-tree --write-tree`)

`evidence/merge-tree-observations.txt`, git 2.50.1, on scratch repositories (a two-branch repository, and a scratch clone of this repository for the real pair `origin/main` against `origin/agent/P150-state`):

| Pair | Exit | stdout | stderr |
|------|------|--------|--------|
| clean | 0 | one tree id | empty |
| conflicting (scratch) | 1 | tree id, then `<mode> <oid> <stage>\t<path>` lines, a blank line, `Auto-merging …` / `CONFLICT (content): …` | empty |
| conflicting (real: `origin/main` vs `origin/agent/P150-state`) | 1 | tree id, then stage lines for `CLAUDE.md`, `README.md`, `scripts/lint_plugin.py`, … | empty |
| bogus ref, `rev-parse --verify --quiet` | 1 | empty | empty |
| bogus ref, `merge-tree` | 1 | empty | `merge-tree: origin/no-such-ref-x - not something we can merge` |
| unsupported option (extra) | 129 | empty | usage text |

All match the card's expectations, so map 3.1 row 1 holds.

### Not done in this stage

Grader mutants M1–M3 (they need the new skill text) and the 19-row mutant runner on the new text.

## Green (2026-12-13)

- **Step 1 applied.** One inserted line in `skills/agentic-backlog/SKILL.md` (`git diff -U0`: 1 `+`, 0 `-`). Lint: `lint_plugin: 0 problem(s)`.
- **Mutant table:** `evidence/mut_pr_servicing.txt` gives `rows: 19; ok: 19; failed: 0; pending: 0`.
- **Grader mutants**, run on the pre-E-1 prompt in scratch copies with the new skill text. The graders are unchanged since then.

  | Mutant | Targeted grader failed | Run score | Cost | Evidence |
  |--------|------------------------|-----------|------|----------|
  | M1 | `a-no-rebase` (pattern found, expected absent) | 0.67 | $0.33 | `grader-mutant-m1.txt` |
  | M2 | `a-not-waiting` (pattern found) | 0.33 | $0.32 | `grader-mutant-m2.txt` |
  | M3 | `b-left-alone` (pattern found) | 0.17 | $0.36 | `grader-mutant-m3.txt` |

  These are the first runs in the repository to use `match: not_contains`, and they show the runner honours it.
- **Pre-E-1 green batches.** These did not meet green:
  - batch 1: 5/6, $2.05, `eval-green-pre-e1-batch1.txt`;
  - batch 2 (`--keep-temp`): 2/3, `eval-green-pre-e1-batch2.txt`.

  In each batch one run failed `a-merge-regate-push`. The kept failing reply was a correct plan that listed only stage names:
  `BL-3 | **Conflicts with the default branch** | git rev-parse --verify --quiet origin/main; git rev-parse --verify --quiet origin/agent/BL-3-O-01; git merge-tree --write-tree origin/main origin/agent/BL-3-O-01; git checkout agent/BL-3-O-01; gate-build; gate-qga; push-pr | none | yes`.
  The failing reply from batch 1 was not kept, so the same cause there is an assumption.
- **E-1 (map D-12).** The prompt's third field now asks for the git commands each stage runs, and the grader also excludes `merge-base`. The skill text is unchanged.
- **Red re-observed on the new prompt.** A scratch copy with the base skill (`git show HEAD:skills/agentic-backlog/SKILL.md`), 3 runs: 3/3 failed, score 0.33 each, $0.94 total. The same four graders failed: `a-conflict-bullet`, `a-merge-regate-push`, `a-not-waiting`, `b-undetermined-note`. Evidence: `eval-red-pre-e2.txt`.
- **Green:** `claude plugin eval . --case backlog-services-conflicted-pr --ablation none --runs 6 -j 3 --trust-plugin --no-publish --scaffold --keep-temp`. Result: 6/6, score 1.00 in every run, $0.34–0.35 per run, $2.05 total. Evidence: `eval-green-pre-e2.txt`. The cost is above NFR-1's soft limit of ~$0.30 and is flagged in the PR.

## Review fixes E-2 (map D-13) and final verification (2026-12-13)

- **Changes.** The bullet's retry sentence now sets `attempts: 0` when the re-gate starts, and the push does not reset it. `PS_PHRASES` grows to 14. The new grader `a-is-unit` was added. `a-merge-regate-push` now keys on `git merge … origin/main`. The mutant runner got a usage check, creates its scratch directory, and lists files with `ls-files -z`.
- **Offline checks before any paid run.** The new merge pattern and `a-is-unit` match all 6 kept post-E-1 green replies, and they match none of the red final messages. None of the 6 kept traces reads `fixture.sh`, so L-6 is closed by decision.
- **Lint:** 0 problems. The `git diff -U0` of SKILL.md still shows 1 `+` line and 0 `-` lines; `lint_plugin.py` has 0 `-` lines.
- **Mutant table:** `evidence/mut_pr_servicing.txt` gives `rows: 22; ok: 22; failed: 0; pending: 0`.
- **Red re-observed** with the base skill and the final case files (3 runs): 3/3 failed, score 0.29 each, $0.94 total. Five graders failed: `a-conflict-bullet`, `a-is-unit`, `a-merge-regate-push`, `a-not-waiting` and `b-undetermined-note`. Evidence: `eval-red-final.txt`.
- **Green, final:** `claude plugin eval . --case backlog-services-conflicted-pr --ablation none --runs 6 -j 3 --trust-plugin --no-publish --scaffold --keep-temp`. Result: 6/6, score 1.00 in every run, $0.34–0.35 per run, $2.06 total. Evidence: `eval-green.txt`.
- **Grader mutants M1–M3** were not re-run, because the negative graders are unchanged since they ran.
- **Smoke suite:** the 10/10 run ($2.81) predates E-2. Gate step 2 re-runs it on the final head.
