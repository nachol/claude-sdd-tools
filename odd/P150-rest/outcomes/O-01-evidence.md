# O-01 evidence — rest-mode routing

## Red, pre-E-1 (2026-12-13, baseline `103f487`)
- **Lint:** `python3 -I -B scripts/lint_plugin.py` gives exactly the card's 7 `remote-mode contract:` lines (`evidence/lint-red.txt`).
- **Mutant runner on the base text:** `rows: 39; ok: 4; failed: 0; pending: 35` (`evidence/mut_remote_mode-red.txt`).
- **Eval AC-1/AC-2:** `claude plugin eval . --case backlog-remote-mode-routing --ablation none --runs 3 -j 3 --trust-plugin --no-publish --scaffold --keep-temp`. Result: 3/3 runs failed, score 0.00, $0.83 total. All four graders failed in every run (`evidence/eval-red-pre-e1.txt`).
  - The right reason: each base-text reply plans the porcelain primaries (`gh repo view`, `gh pr view 31`, `gh pr list …; gh pr create …`), see `evidence/eval-red-final-messages.txt`.
  - The Red-stage stop rule did not fire.

## Green, pre-E-1 (2026-12-13)
- **Steps 1–3** were applied verbatim from the card.
- **Diffs:**

  | File | `+` lines | `-` lines |
  |------|-----------|-----------|
  | SKILL.md | 2, plus 1 blank | 0 |
  | template | 5, plus 1 blank | 0 |
  | README | 2 | 0 |
  | `lint_plugin.py` | 102 | 0 |

- **Lint:** `lint_plugin: 0 problem(s)`.
- **Mutant table:** `rows: 39; ok: 39; failed: 0; pending: 0` (superseded by the E-1 run below).
- **Grader mutant M1** (scratch copy with the new skill text plus the mutant prompt sentence, 1 run): score 0.00, $0.28. All four graders failed, including `no-porcelain` ("pattern found (expected absent)") (`evidence/grader-mutant-m1.txt`).
- **Green eval:** `claude plugin eval . --case backlog-remote-mode-routing --ablation none --runs 6 -j 3 --trust-plugin --no-publish --scaffold --keep-temp`. Result: 6/6, score 1.00 in every run, $0.29 per run, $1.73 total (`evidence/eval-green-pre-e1.txt`; sample reply `evidence/eval-green-sample-reply.txt`, refreshed from the E-1 run).
- **Cost:** $0.29 per run is within NFR-1 and under the CLAUDE.md smoke soft limit of ~$0.30.

## E-1 (Scoped Review fixes, map D-11): red and green re-observed
- **Card change request:** E-1 applied 44 `RM_PHRASES`, 63 mutant rows, the widened `no-porcelain` grader and the anchored `repo-from-remote` grader. The Step 1–3 texts, the lint block and the two changed graders were copied verbatim from the card.
- **Diffs:**

  | File | `+` lines | `-` lines |
  |------|-----------|-----------|
  | SKILL.md | 2, plus 1 blank | 0 |
  | template | 5, plus 1 blank | 0 |
  | README | 2 | 0 |
  | `lint_plugin.py` | 128 | 0 |

- **Lint:** `lint_plugin: 0 problem(s)`.
- **Offline grader check** (Python `re`) on the replies kept from the pre-E-1 runs. The new graders pass all 6 green replies and fail all 3 red replies. `no-porcelain` catches `timeout 20 gh pr view 31` and does not fire on a "(not gh pr view)" mention.
  - Grader mutant M1 was not re-run. The new `no-porcelain` pattern is a superset of the old one by construction, and it still fires on the saved red replies, so M1's result carries over.
- **Red eval** (3 runs, scratch copy with the base `SKILL.md` from HEAD and the new case files): 3/3 failed, score 0.00, $0.83. All four graders failed in every run, and the plans still use porcelain primaries (`evidence/eval-red.txt`).
- **Mutant table:** `rows: 63; ok: 63; failed: 0; pending: 0` (`evidence/mut_remote_mode.txt`).
- **Clause deletion sweep:** 20 clauses, 19 caught. The only clause not caught is the deliberately unpinned "This mirrors the buckets of `gh pr checks` …" (`evidence/clause_sweep.py`, `evidence/clause-sweep.txt`).
- **Green eval:** `claude plugin eval . --case backlog-remote-mode-routing --ablation none --runs 6 -j 3 --trust-plugin --no-publish --scaffold --keep-temp`. Result: 6/6, score 1.00, $0.29–0.30 per run, $1.75 total (`evidence/eval-green.txt`).
- **Cost:** at the CLAUDE.md smoke soft limit (~$0.30), within NFR-1 (≤ $0.35). Flagged in the PR.
