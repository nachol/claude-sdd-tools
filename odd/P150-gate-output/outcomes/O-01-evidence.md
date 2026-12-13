# O-01 evidence

## Red (2026-12-12)
- Harness `scripts/lint_plugin.py` sha256 f609f75f9c04b288b60485545b60c594d6447f499de586424a8bc386d8aae0b5 (frozen at red); stub helper (`import sys; sys.exit(0)`); `skills/agentic-backlog/SKILL.md` unedited.
- Command: `python3 -I scripts/lint_plugin.py` → exit 1, 24 problems, all `gate-output contract:`; no other check affected.

```
skills/agentic-backlog/SKILL.md:1: gate-output contract: missing section '**Gate logs and summary.**'
skills/agentic-backlog/SKILL.md:1: gate-output contract: missing anchor 'as in **Gate logs and summary** in step 2.4'
scripts/lint_plugin.py:1: gate-output contract: self-test G-pass: stdout '', expected 'gate summary: unit exit=0 lines=4 matched=2 log=/tmp/tmp7xutu69g/G-pass.log\ngate failure: unit src/a.py:3: E1 boom\ngate failure: unit lib/b.go:10: undefined: x\n'
scripts/lint_plugin.py:1: gate-output contract: self-test G-noise: stdout '', expected 'gate summary: unit exit=0 lines=6 matched=2 log=/tmp/tmp7xutu69g/G-noise.log\ngate failure: unit example.com:443: refused\ngate failure: unit src/app.test.js:12: )\n'
scripts/lint_plugin.py:1: gate-output contract: self-test G-bounds: stdout '', expected 'gate summary: unit exit=1 lines=25 matched=12 log=/tmp/tmp7xutu69g/G-bounds.log\ngate failure: unit f1.py:1: err 1\ngate failure: unit f2.py:2: err 2\ngate failure: unit f3.py:3: err 3\ngate failure: unit f4.py:4: err 4\ngate failure: unit f5.py:5: err 5\ngate failure: unit f6.py:6: err 6\ngate failure: unit f7.py:7: err 7\ngate failure: unit f8.py:8: err 8\ngate failure: unit f9.py:9: err 9\ngate failure: unit f10.py:10: err 10\ngate tail: unit tail 16\ngate tail: unit tail 17\ngate tail: unit tail 18\ngate tail: unit tail 19\ngate tail: unit tail 20\ngate tail: unit tail 21\ngate tail: unit tail 22\ngate tail: unit tail 23\ngate tail: unit tail 24\ngate tail: unit tail 25\n'
scripts/lint_plugin.py:1: gate-output contract: self-test G-truncate: stdout '', expected 'gate summary: unit exit=1 lines=1 matched=1 log=/tmp/tmp7xutu69g/G-truncate.log\ngate failure: unit x.py:1: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\ngate tail: unit x.py:1: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\n'
scripts/lint_plugin.py:1: gate-output contract: self-test G-long-path: stdout '', expected 'gate summary: unit exit=0 lines=1 matched=0 log=/tmp/tmp7xutu69g/G-long-path-pppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppppp.log\n'
scripts/lint_plugin.py:1: gate-output contract: self-test G-window: stdout '', expected 'gate summary: unit exit=0 lines=2 matched=1 log=/tmp/tmp7xutu69g/G-window.log\ngate failure: unit z.py:2: early\n'
scripts/lint_plugin.py:1: gate-output contract: self-test G-tail-only: stdout '', expected 'gate summary: unit exit=3 lines=3 matched=0 log=/tmp/tmp7xutu69g/G-tail-only.log\ngate tail: unit alpha\ngate tail: unit \ngate tail: unit omega\n'
scripts/lint_plugin.py:1: gate-output contract: self-test G-empty: stdout '', expected 'gate summary: unit exit=1 lines=0 matched=0 log=/tmp/tmp7xutu69g/G-empty.log\n'
scripts/lint_plugin.py:1: gate-output contract: self-test G-normalize: stdout '', expected 'gate summary: unit exit=1 lines=2 matched=1 log=/tmp/tmp7xutu69g/G-normalize.log\ngate failure: unit src/?.py:7: bad ?\ngate tail: unit src/?.py:7: bad ?\ngate tail: unit ?bell? end\n'
scripts/lint_plugin.py:1: gate-output contract: self-test G-name-max: stdout '', expected 'gate summary: Ab9_.-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx exit=0 lines=0 matched=0 log=/tmp/tmp7xutu69g/G-name-max.log\n'
scripts/lint_plugin.py:1: gate-output contract: self-test E-name-space: exit 0, expected 2; stdout: 
scripts/lint_plugin.py:1: gate-output contract: self-test E-name-empty: exit 0, expected 2; stdout: 
scripts/lint_plugin.py:1: gate-output contract: self-test E-name-long: exit 0, expected 2; stdout: 
scripts/lint_plugin.py:1: gate-output contract: self-test E-name-nonascii: exit 0, expected 2; stdout: 
scripts/lint_plugin.py:1: gate-output contract: self-test E-exit-256: exit 0, expected 2; stdout: 
scripts/lint_plugin.py:1: gate-output contract: self-test E-exit-neg: exit 0, expected 2; stdout: 
scripts/lint_plugin.py:1: gate-output contract: self-test E-exit-word: exit 0, expected 2; stdout: 
scripts/lint_plugin.py:1: gate-output contract: self-test E-exit-plus: exit 0, expected 2; stdout: 
scripts/lint_plugin.py:1: gate-output contract: self-test E-no-log: exit 0, expected 2; stdout: 
scripts/lint_plugin.py:1: gate-output contract: self-test E-no-sub: exit 0, expected 2; stdout: 
scripts/lint_plugin.py:1: gate-output contract: self-test E-io-missing: exit 0, expected 4; stdout: 
scripts/lint_plugin.py:1: gate-output contract: self-test E-io-dir: exit 0, expected 4; stdout: 
lint_plugin: 24 problem(s); plugin version 1.4.1
```

- Passing on the stub (expected): W-no-writes (the stub writes nothing), C-exit0, C-exit3 (shell-only).
- Test-agent reading of a card ambiguity: E-no-log / E-no-sub write no log file (bytes None); later made explicit in the card (E-1).

## Green (2026-12-12)
- Step 1 (helper) and Step 2 (SKILL.md, insert-only: +20/−0) done. `python3 -I scripts/lint_plugin.py` → 0 problems.
- `claude plugin eval . --case gate-reads-test-summary --ablation none --runs 3 -j 3 --trust-plugin --no-publish --scaffold` → 3/3 score 1.00 ($0.87).
- Smoke suite `--tag smoke --runs 1 --threshold 1` → 8/8 ($2.50).
- First mutant run (harness f609f75f): 56/57; the "bash missing" row mismatched (stray space in the message). Five declared failure modes had no case.

## E-1: harness reopened once, additively (advisor-reviewed)
- New cases: E-opt-unknown, E-sub-unknown, E-no-name, E-no-exit, E-exit-4digit, G-exit-255. Bash check moved into the check (`capture self-test: bash not found`).
- Diff against the frozen copy: `evidence/e1-harness.diff` (only the bash-check move removes lines; the 24 original cases are byte-identical).
- Red re-run on the stub: `evidence/go-red-e1.txt` — 30 problems; the first 24 identical to the original red; one per new case.
- Harness sha256 after E-1: 14d97b02c335c73380b9e5abdc62e6e3b36a94bad9c1fc5c02636cd1878b98a8. Real repo lint: 0 problems.

## E-2: review fixes (advisor-reviewed)
- Step 2 items 3 and 4 reworded (helper named; GATE_EXIT counts logged commands only); helper skips the regex when the window has no `:`. Harness unchanged.
- `gate-reads-test-summary` ×3 on the final text → 3/3 ($0.87). Full mutant table re-run: 57/57 rows (56 mutants + baseline).

## Gate step 3 fix pass (2026-12-13)
- Quality gate found: `<file>` truncation untested (AC-2), block placement not pinned (AC-7), and these evidence files committed empty (a loop scrub bug truncated them; restored from the scratch copies).
- See the fix-pass section below for the new case, the placement check and the re-run mutant table (`evidence/mut_gate_output.txt`).

## Fix pass (2026-12-13)
- Added case `G-truncate-file` (a `<file>` part of 253 characters is cut to 200) and the placement check (`section not before '**Test summary (`commands.test_summary` set).**'` when no Test summary line follows the block).
- Each new check is caught by its own mutant: "file truncation" (helper drops `[:TEXT_MAX]` on the file part) → `self-test G-truncate-file:`; "block moved after Test summary" → `section not before`.
- Harness sha256 9e6dd3d8821e59d5a969c74d9de5e1b5d07e2ff2bcc96852a3f71c48f4bd6902; diff vs the E-1 harness +6/−1 (the EOF fallback line now also reports). Lint: 0 problems.
- Full mutant table: `evidence/mut_gate_output.txt` — 59 rows (58 mutants + baseline), all caught.
