# O-02 evidence: ready/draft endpoint keys

## Red, pre-E-2 (2026-12-13, baseline `bbbdb0c`)
- **Lint:** `python3 -I scripts/lint_plugin.py` reports exactly the card's 12 `endpoint-keys contract:` lines (`evidence/lint-red-o02.txt`).
- **Mutant runner on the base text:** `rows: 52; ok: 3; failed: 0; pending: 49` (`evidence/mut_endpoint_keys-red.txt`). The O-01 runner on the base text with the new lint gives 62/63; the one failure is its baseline row, because of the 12 red lines.
- **Offline grader check:** 16/16 replies graded as expected (`evidence/grader-offline-o02.txt`).
- **Eval:** `claude plugin eval . --case backlog-endpoint-keys --ablation none --runs 3 -j 3 --trust-plugin --no-publish --scaffold --keep-temp`. Score 0.60 in each run, $0.29 per run (`evidence/eval-red-o02-pre-e2.txt`). Replies are in `evidence/eval-o02-replies-pre-e2.json`.
  - `config-warning` and `ready-api` failed 3/3, for the right reason: the base text calls both keys unknown, ignores them, and plans no command for `ready`.
  - `draft-nha`, `draft-no-api` and `no-porcelain` passed, as the card declares they may on the base text. Red for them is not claimed here; it comes from the grader mutants below.
  - The stop rule (a base run passing all five graders) did not fire.

## Green, pre-E-2 (2026-12-13)
- **Steps 1–3** applied verbatim from the card.
- **Diffs:** SKILL.md +2/−0 plus 1 blank, template +13/−0, README +2/−0 (before Docs), `lint_plugin.py` +120/−0.
- **Lint:** `lint_plugin: 0 problem(s)`.
- **Mutant table:** `rows: 52; ok: 52; failed: 0; pending: 0` (superseded below).
- **O-01 regression:** `mut_remote_mode.py` 63/63; `clause_sweep.py` catches 19/20, with the same deliberately unpinned clause.
- **Clause sweep, new paragraph:** 14 clauses, 14 caught (superseded below).
- **Grader mutants** (scratch copies with the new text and the mutant sentence in the prompt, 1 run each):

  | Mutant | Score | Cost | Graders that failed | Evidence |
  |--------|-------|------|---------------------|----------|
  | M1 | 0.40 | $0.30 | `draft-no-api`, `draft-nha`, `config-warning` | `evidence/grader-mutant-o02-m1-pre-e2.txt` |
  | M2 | 0.60 | $0.29 | `ready-api`, `config-warning` | `evidence/grader-mutant-o02-m2-pre-e2.txt` |

  `no-porcelain` is byte-identical to O-01's grader, so O-01's M1 is its failure evidence.
- **Green eval:** `claude plugin eval . --case backlog-endpoint-keys --ablation none --runs 6 -j 3 --trust-plugin --no-publish --scaffold --keep-temp`. Result: 6/6, score 1.00, $0.29 per run, $1.74 total (`evidence/eval-green-o02-pre-e2.txt`).
- **Smoke:** 12/12, $3.45 (`evidence/smoke-o02.txt`).

## E-2 (Scoped Review fixes, map D-15): red and green re-observed
- **What changed:** the card change request was applied, and the lint block, the two graders, `mut_endpoint_keys.py`, `clause_sweep_endpoint.py`, `graders_offline.js`, `graders_offline_o02.json` and the Step 1–3 texts were re-copied verbatim from the card. Before re-applying, the skill, template and README were reset to HEAD.
- **Diffs:** SKILL.md +2/−0 plus 1 blank, template +14/−0, README +2/−0 (before Docs), `lint_plugin.py` +124/−0.
- **Lint:** 0 problems.
- **Offline graders:** `node graders_offline.js` gives 26/26 as expected, exit 0 (`evidence/grader-offline-o02.txt`). The card author also checked the same 26 cases with Python `re`, and checked the 9 kept pre-E-2 replies.
- **Mutant tables:** `mut_endpoint_keys.py` `rows: 58; ok: 58` (`evidence/mut_endpoint_keys.txt`). O-01 `mut_remote_mode.py` 63/63 (`evidence/mut_remote_mode-o02.txt`).
- **Clause sweeps:**
  - endpoint paragraph: 14/14, 0 timeouts, exit 0 (`evidence/clause-sweep-endpoint.txt`);
  - O-01 rule: 19/20, the miss being the same clause left unpinned by design (`evidence/clause-sweep-o02-regression.txt`).
- **Red eval** (3 runs, scratch copy with the HEAD skill, template and README and the new case files, `--keep-temp`): score 0.60 in every run, $0.29 per run (`evidence/eval-red-o02.txt`).
  - `ready-api` and `config-warning` failed 3/3. The base text calls the keys unknown and ignores them (replies in `evidence/eval-red-o02-final-messages.txt` and `evidence/eval-o02-replies.json`).
  - `draft-nha`, `draft-no-api` and `no-porcelain` passed, as declared.
- **Grader mutants** (rebuilt from the new text and graders, 1 run each):

  | Mutant | Score | Graders that failed | Evidence |
  |--------|-------|---------------------|----------|
  | M1 | 0.40 | `draft-no-api`, `draft-nha`, `config-warning` | `evidence/grader-mutant-o02-m1.txt` |
  | M2 | 0.60 | `ready-api`, `config-warning` | `evidence/grader-mutant-o02-m2.txt` |

- **Green eval:** 6/6, score 1.00, $0.29 per run, $1.74 total (`evidence/eval-green-o02.txt`; sample reply in `evidence/eval-green-o02-sample-reply.txt`).
- **L-3 evidence:** 0 `gh pr` hits across the 9 pre-E-2 and 9 E-2 kept replies.
