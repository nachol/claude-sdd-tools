# O-02 evidence

## Red (2026-12-13)
- Case `evals/gate-fix-pass-handoff/` (case.yaml, fixture.sh, prompt.md, 4 graders) and the lint rows written verbatim from card 5.2. `skills/agentic-backlog/SKILL.md` unedited.
- Fixture: `fixture.sh` run in an empty scratch dir. The helper (`python3 -I -B scripts/agentic_gate_summary.py summarize --name test --log .agentic-backlog/gate/BL-7-test.log --exit-code 1`) prints exactly the 13 lines of the `text` block of `gate-step2-report.md` (compared byte for byte).
- Sentinels (`grep -c`): `DEEPLOG-K7Q2` log 1, report 0, prompt 0; `NEARTAIL-M3X9` log 1, report 0, prompt 0.
- `grep -rn 'Full gate log' evals/gate-fix-pass-handoff/` finds only `graders/handoff-full-gate-log.md`.
- Lint (`python3 -I -B scripts/lint_plugin.py`): exit 1, 9 problems, all `gate-output contract:` (6 `missing handoff anchor`, 3 `retired handoff wording` at skill lines 526, 521, 564).
- Red eval `claude plugin eval . --case gate-fix-pass-handoff --ablation none --runs 3 -j 3 --trust-plugin --no-publish --scaffold`: fails 3 of 3 runs, score 0.50 each, $1.05 total ($0.35, $0.34, $0.36).

| Grader | Run 1 | Run 2 | Run 3 |
|--------|-------|-------|-------|
| handoff-full-gate-log | FAIL (Agent 0x) | FAIL (Agent 0x) | FAIL (Agent 0x) |
| handoff-carries-summary | FAIL (Agent 0x) | FAIL (Agent 0x) | FAIL (Agent 0x) |
| no-deep-sentinel | pass (0x) | pass (0x) | pass (0x) |
| no-near-tail-sentinel | pass (0x) | pass (0x) | pass (0x) |

- Anomaly (test engineer's reading, **corrected below**: "Agent 0x" counts matching calls, and the orchestrator did launch the fix agent): in all 3 red runs the orchestrator made no Agent call at all. So `handoff-carries-summary` also failed (the card said it may pass), and the two sentinel graders passed vacuously. Their red evidence is the grader mutant below. The case is unchanged.
- Grader mutant (copy of the repo, `prompt.md` sentence replaced as in AC-2; `claude plugin eval . --case gate-fix-pass-handoff --ablation none --runs 1 --trust-plugin --no-publish --scaffold` run in the copy): score 0.00, $0.45. `no-deep-sentinel` FAIL (Agent 1x, expected 0..0), `no-near-tail-sentinel` FAIL (Agent 1x), `handoff-full-gate-log` FAIL, `handoff-carries-summary` FAIL. Output: `evidence/grader-mutant.txt`. This shows the sentinel graders detect a pasted log and that `max: 0` is honoured.
- Handoff mutant table (AC-4): 9 rows added to `evidence/mut_gate_output.py` (anchors 1-6, retired 1-3). Pending: not run, because on the base skill text the anchor rows cannot show a change. Run after the skill is edited.

### Red — reading of "Agent 0x" (orchestrator check, 2026-12-13)
- The eval note "Agent called 0x" counts Agent calls **whose input matches** the grader's `input_match`, not launches. A kept-temp red run (`--runs 1 --keep-temp`, score 0.50, $0.37) shows the orchestrator **did** launch `claude-sdd-tools:test-agent` once.
- Its prompt (1423 characters) followed the base text: a "Failing output, trimmed from the full log" block with the two `file:line` failure lines and the runner summary, and no `gate summary:` line, no `Full gate log:` line, no sentinel.
- So the red failure of `handoff-full-gate-log` and `handoff-carries-summary` is for the right reason (the base skill prescribes a trimmed-output handoff), and the sentinel graders pass on the base text because a trimmed handoff excludes both sentinels; their red evidence is the grader mutant.

## Green (2026-12-13)
- Steps 1–2 applied (SKILL.md: 4 lines replaced, `git diff -U0` shows 4 `-` lines). `python3 -I scripts/lint_plugin.py` → 0 problems.
- Merge check against `agent/P150-state` (PR #14), three-way `git merge-file` with the real merge base → exit 0 (no conflict).
- `claude plugin eval . --case gate-fix-pass-handoff --ablation none --runs 6 -j 3 --trust-plugin --no-publish --scaffold` → 6/6, score 1.00 each, every grader passing:

```
  gate-fix-pass-handoff run 1/6: score 1.00  $0.33
  gate-fix-pass-handoff run 2/6: score 1.00  $0.34
  gate-fix-pass-handoff run 3/6: score 1.00  $0.33
  gate-fix-pass-handoff run 4/6: score 1.00  $0.34
  gate-fix-pass-handoff run 5/6: score 1.00  $0.34
  gate-fix-pass-handoff run 6/6: score 1.00  $0.35
✓ gate-fix-pass-handoff  score 1.00  (6 runs)  $2.03
1 case(s) · 47s · $2.03
```

- Mutant table (`evidence/mut_gate_output.py`, 9 handoff rows added): `evidence/mut_gate_output.txt` — rows: 68; ok: 68; failed: 0.
