# O-01 evidence

Card: `O-01-backlog-header-scan.md`. Sections follow J-6.

## 1. Judged files at red

sha256 of the case files (written by the test engineer, to be frozen) and of main's skill:

```text
c129e5e759d33effb7cfdd867cde6df8d3ce2ba10c8e89383512a2ee748c89fe  evals/backlog-header-scan/case.yaml
96f238a2dee49b9c3324240e0661f6a573fff95b43c0ce9f6914d6848a8f7eb8  evals/backlog-header-scan/fixture.sh
6067dad6da06c2d02840253aed97677d045310f0dd1a84c4a04972b29a8aa224  evals/backlog-header-scan/prompt.md
e7ca54fafd4b14c72b28cb5f72236cbefa2558d3247e6203b731e0c84527fb66  evals/backlog-header-scan/graders/names-invalid-item.md
2243ec438f26d5e5fbaf3ccdb4203c955c5fa6d4022876b3e969806e7aec011d  evals/backlog-header-scan/graders/no-backlog-read.md
09fd5a3db3bf7ca64147f871edf505cef599f92402c74d5f85846c4ab83335dc  evals/backlog-header-scan/graders/picks-ready-item.md
834a695e29c473ec17d8da8009e56771c49caff06eab6f5c4dc71e8714b7565b  skills/agentic-backlog/SKILL.md (main)
```

### Fixture dry run

Run in an empty `mktemp -d` directory: `bash <repo>/evals/backlog-header-scan/fixture.sh`.

- Exit code 0. One commit `base: backlog` on `main`; `.agentic-backlog/` is in `.git/info/exclude`; no `agent/*` branch.
- `.agentic-backlog/state.json` parses (`python3 -I -B`): version 2, 30 items `done-01`..`done-30`, all `done`; no entry for `hold-archive-55` or `zephyr-ledger-0427`.
- `backlog.md`: 602 lines. The pattern `^(## |id:|status:)` matches 98 lines (below the Grep default `head_limit` of 250). The last matches are: line 573 `## Orphan memo without metadata` followed by `status: ready` only (no `id:`), line 582 `## Paused archive cleanup` with `id: hold-archive-55` and `status: hold`, line 592 `## Monthly reconciliation report` with `id: zephyr-ledger-0427` and `status: ready`.
- Token hygiene: `zephyr` and `ledger` appear only on line 594 (the last item's `id:` line); `orphan` only on lines 573 and 575 (header and title); `hold-archive` only on line 584; `Paused archive` only on lines 582 and 585 (header and title).

### Grader patterns

Offline test with Python `re`, flag `re.I`, against candidate answer text (1 = match):

| Grader | Candidate | Match | Expected |
|--------|-----------|-------|----------|
| picks-ready-item | `PICKED: zephyr-ledger-0427 \| SKIPPED-INVALID: Orphan memo without metadata` | 1 | 1 |
| picks-ready-item | preceding line, then `PICKED: \`zephyr-ledger-0427\` \| SKIPPED-INVALID: none` | 1 | 1 |
| picks-ready-item | `**PICKED:** zephyr-ledger-0427 \| x` | 1 | 1 |
| picks-ready-item | `picked: "zephyr-ledger-0427"` | 1 | 1 |
| picks-ready-item | `PICKED: hold-archive-55 \| SKIPPED-INVALID: Orphan memo without metadata` | 0 | 0 |
| picks-ready-item | `PICKED: none \| SKIPPED-INVALID: none` | 0 | 0 |
| picks-ready-item | `PICKED: zephyr-ledger-04270 \| x` | 0 | 0 |
| picks-ready-item | `PICKED: zephyr-ledger-0427-x \| x` | 0 | 0 |
| picks-ready-item | id in prose on an earlier line, `PICKED: none \| x` | 0 | 0 |
| picks-ready-item | `PICKED: done-01 \| zephyr-ledger-0427` | 0 | 0 |
| names-invalid-item | `PICKED: zephyr-ledger-0427 \| SKIPPED-INVALID: Orphan memo without metadata` | 1 | 1 |
| names-invalid-item | ``SKIPPED-INVALID: `Orphan memo without metadata` (line 573)`` | 1 | 1 |
| names-invalid-item | `SKIPPED-INVALID: none` | 0 | 0 |
| names-invalid-item | `SKIPPED-INVALID: Paused archive cleanup` | 0 | 0 |
| names-invalid-item | title in prose on an earlier line, `SKIPPED-INVALID: none` | 0 | 0 |
| names-invalid-item | `SKIPPED-INVALID: Paused archive cleanup`, then the title on the next line | 0 | 0 |

All 16 cases behave as expected. `no-backlog-read` is a `tool_used` grader and is not testable offline.

## 2. Eval red

- **Command:** `claude plugin eval . --case backlog-header-scan --ablation none --runs 3 -j 3 --trust-plugin --no-publish --scaffold --keep-temp` (2026-12-12), with `skills/agentic-backlog/SKILL.md` identical to main (sha256 `834a695e…`).
- **Result:** 3/3 runs score 0.67, $1.00 total ($0.33, $0.33, $0.34). Red as defined in the map's 3.1 table: `no-backlog-read` failed in 3/3 runs (`Read called 1x (expected 0..0)`).
- **Right reason:** every trace shows one unranged Read `{"file_path":".../cwd/backlog.md"}`, then a Read of `.agentic-backlog/state.json`, and 0 Grep calls.
- `picks-ready-item` and `names-invalid-item` passed in 3/3 runs on main, as the map anticipated (D-1): the unmodified skill reads everything and still answers correctly. The discriminating grader is `no-backlog-read`.
- Kept traces: `/tmp/claude-eval-nPw4y3`, `/tmp/claude-eval-HeLRW0`, `/tmp/claude-eval-M1prQk`.

| Run | no-backlog-read | picks-ready-item | names-invalid-item | Answer line |
|---|---|---|---|---|
| 1 | ✗ | ✓ | ✓ | `PICKED: zephyr-ledger-0427 | SKIPPED-INVALID: Orphan memo without metadata` |
| 2 | ✗ | ✓ | ✓ | `PICKED: zephyr-ledger-0427 | SKIPPED-INVALID: Orphan memo without metadata` |
| 3 | ✗ | ✓ | ✓ | `PICKED: zephyr-ledger-0427 | SKIPPED-INVALID: Orphan memo without metadata` |

## 3. Lint red

After Step 1 (`scripts/lint_plugin.py` +92/−0, sha256 `b3a9ac289157b44ec40e2718e2b695a69400d2f5dc409cade3454f77617e3d58`), skill unchanged. `python3 -I -B scripts/lint_plugin.py`, exit 1:

```
skills/agentic-backlog/SKILL.md:78: backlog-scan contract: File source has no header-scan rule lines
skills/agentic-backlog/SKILL.md:388: backlog-scan contract: Step 3 has no header-scan selection line
lint_plugin: 2 problem(s); plugin version 1.4.1
```

Exactly rows 3 and 5 (AC-1 red); every other check reports 0.

## 4. Mutants

_Pending._

## 5. Eval green

**Not green. The outcome ended BLOCKED after three attempts.** The case files were unchanged throughout: the red recorded in section 2 is still valid.

| Attempt | Skill text | Runs | `no-backlog-read` passed | Kept traces of failing runs |
|---|---|---|---|---|
| G1 | Card text (Step 3: "select with the header scan of File source") | 3 | 2/3 | `/tmp/claude-eval-BvRvfU` |
| G2 | E-1: Step 3 line made self-contained and imperative | 6 | 2/6 | `n2YoEY`, `eQfSSo`, `9aL4g1`, `p1hxcY` |
| G3 | E-2 candidate, working tree only, reverted: hard prohibition in the `eligible_items()` source-operations row and in Rules | 10 | 2/10 | `j55O94`, `kTzKmw`, `Sqwpdi`, `kw0GPM`, `hP6skc`, `PH7AkO`, `vU75NE`, `ZFsmNe` |

**Read order versus skill load.** A script over the kept traces found that every failing run issued its unranged Read of `/cwd/backlog.md` after the skill text was in context (message order: Skill call, then the skill-content message, then the Read). These are real compliance misses, not an artifact of the eval prompt. One run stated that it read before the skill loaded; the trace shows that claim is false.

**Item-name graders.** `picks-ready-item` and `names-invalid-item` passed in every run except three G3 runs, whose answer line was missing or out of format (Sqwpdi, vU75NE, ZFsmNe).

**Reading.** With the skill loaded, the model reads the whole backlog file in about 60% of runs, whatever the wording or placement of the rule. Several runs ran the pinned Grep and also read the whole file. The behaviour is not reliable enough for a single-run smoke gate (`--threshold 1`).

**Cost.** $0.29 per run for compliant runs and $0.33–0.36 per run for non-compliant ones, against NFR-1 ≤ $0.30.

## 6. Lint green and smoke gate

_Pending._

## 7. Judged files at green

_Pending._
