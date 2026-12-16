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
- Kept traces: `<eval-tmp>/claude-eval-nPw4y3`, `<eval-tmp>/claude-eval-HeLRW0`, `<eval-tmp>/claude-eval-M1prQk`.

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

Procedure as in J-6: the working tree is copied (without `.git`, `evals/results` and `__pycache__`) into a fresh `tempfile.mkdtemp()` directory under `<scratch>`, one mutation is applied, and `python3 -I -B scripts/lint_plugin.py` runs with the copy as working directory; lines containing `backlog-scan contract: ` are counted (run 2026-12-16, by a small Python driver kept under `<scratch>`).

| Mutant | Mutation | Exit | `backlog-scan contract:` lines |
|---|---|---|---|
| M1 | `skills/agentic-backlog/SKILL.md` deleted | 1 | 1 — `SKILL.md:1: … file does not exist` |
| M2 | `### File source` → `### File sources` | 1 | 1 — `SKILL.md:1: … missing section '### File source'` |
| M3a | `- **Header scan.**` bullet deleted | 1 | 1 — `SKILL.md:80: … File source has no header-scan rule lines` |
| M3b | `- **Invalid item.**` bullet deleted | 1 | 1 — `SKILL.md:80: … File source has no header-scan rule lines` |
| M4 | `### Step 3 — Start the next ready item` → `### Step 3 — Start the next item` | 1 | 1 — `SKILL.md:1: … missing section '### Step 3 — Start the next ready item'` |
| M5 | Step 3 `File source: do not Read the backlog file …` line deleted | 1 | 1 — `SKILL.md:472: … Step 3 has no header-scan selection line` |

Every mutant prints exactly one problem of the check, with its row's message (AC-2). `scripts/__pycache__` does not exist afterwards.

## 5. Eval green

**Not green. The outcome ended BLOCKED after three attempts.** The case files were unchanged throughout: the red recorded in section 2 is still valid.

| Attempt | Skill text | Runs | `no-backlog-read` passed | Kept traces of failing runs |
|---|---|---|---|---|
| G1 | Card text (Step 3: "select with the header scan of File source") | 3 | 2/3 | `<eval-tmp>/claude-eval-BvRvfU` |
| G2 | E-1: Step 3 line made self-contained and imperative | 6 | 2/6 | `n2YoEY`, `eQfSSo`, `9aL4g1`, `p1hxcY` |
| G3 | E-2 candidate, working tree only, reverted: hard prohibition in the `eligible_items()` source-operations row and in Rules | 10 | 2/10 | `j55O94`, `kTzKmw`, `Sqwpdi`, `kw0GPM`, `hP6skc`, `PH7AkO`, `vU75NE`, `ZFsmNe` |

**Read order versus skill load.** A script over the kept traces found that every failing run issued its unranged Read of `/cwd/backlog.md` after the skill text was in context (message order: Skill call, then the skill-content message, then the Read). These are real compliance misses, not an artifact of the eval prompt. One run stated that it read before the skill loaded; the trace shows that claim is false.

**Item-name graders.** `picks-ready-item` and `names-invalid-item` passed in every run except three G3 runs, whose answer line was missing or out of format (Sqwpdi, vU75NE, ZFsmNe).

**Reading.** With the skill loaded, the model reads the whole backlog file in about 60% of runs, whatever the wording or placement of the rule. Several runs ran the pinned Grep and also read the whole file. The behaviour is not reliable enough for a single-run smoke gate (`--threshold 1`).

**Cost.** $0.29 per run for compliant runs and $0.33–0.36 per run for non-compliant ones, against NFR-1 ≤ $0.30.

### E-4: maintainer decision (2026-12-13) and confirmation run

AC-3 is review-only / non-gating: the case is retagged `[smoke, backlog]` → `[manual, backlog]` (the only case-file change; see section 7). No more skill wording was tried. The committed skill text is the G2 (E-1) text.

Confirmation run on the branch, 2026-12-16: `claude plugin eval . --case backlog-header-scan --ablation none --runs 1 --trust-plugin --no-publish --scaffold` → score 1.00, $0.37: `no-backlog-read` ✓ (Read called 0x), `picks-ready-item` ✓, `names-invalid-item` ✓. One compliant run does not change the measured reliability of AC-3 (2/3, 2/6, 2/10).

AC-4 / AC-5 on the branch text: passed in every G1 and G2 run (9/9) and in the confirmation run (10/10 overall), and in the E-5 run (11/11).

### E-5: `names-invalid-item` tightened (review finding 1-1)

New pattern `(?:^|\n)(?![^\n]*Paused archive)[^\n]*SKIPPED-INVALID:[^\n]*Orphan memo without metadata[^\n]*` (flag `i`). Offline with Python `re`: the six earlier `names-invalid-item` candidates of section 1 give the same results, the new candidate `PICKED: zephyr-ledger-0427 | SKIPPED-INVALID: Orphan memo without metadata, Paused archive cleanup` gives 0 (expected 0), and a line about the hold item before a correct answer line gives 1 (expected 1). The three recorded red answer lines (section 2) still match, so the grader's red-phase result (pass on main, not red evidence) is unchanged.

Branch run after E-5, 2026-12-16 (same command): score 1.00, $0.37; all three graders ✓ (`no-backlog-read`: Read called 0x).

## 6. Lint green and smoke gate

`python3 -I -B scripts/lint_plugin.py` on the final working tree (2026-12-16), exit 0:

```
lint_plugin: 0 problem(s); plugin version 1.4.1
```

The smoke suite (AC-6) is not run by the delivery: the loop's gate step 2 runs it right after delivery. The `backlog-header-scan` case is tagged `manual` (E-4) and is not part of it.

## 7. Judged files at green

```text
c129e5e759d33effb7cfdd867cde6df8d3ce2ba10c8e89383512a2ee748c89fe  evals/backlog-header-scan/case.yaml               (= red)
96f238a2dee49b9c3324240e0661f6a573fff95b43c0ce9f6914d6848a8f7eb8  evals/backlog-header-scan/fixture.sh              (= red)
1f7dade6604e1ac4b72087f8b7ab1a38d1129cb3262982af201532c36ab14dcb  evals/backlog-header-scan/prompt.md               (E-4: only the tags line changed)
3ca0bfe77d8222a5ab7cf93a46f4d2cc7b2a22042bef74f6da938bc846c13bd5  evals/backlog-header-scan/graders/names-invalid-item.md  (E-5)
2243ec438f26d5e5fbaf3ccdb4203c955c5fa6d4022876b3e969806e7aec011d  evals/backlog-header-scan/graders/no-backlog-read.md     (= red)
09fd5a3db3bf7ca64147f871edf505cef599f92402c74d5f85846c4ab83335dc  evals/backlog-header-scan/graders/picks-ready-item.md    (= red)
98f2b65fc42fc08e571387be6fb8894ff820355fbbe0ac513c032e60d5b22bd5  skills/agentic-backlog/SKILL.md (branch)
5078cda4f8c7396fc7d6456a2c4e02a96ba84cb80621bc6f2ccb43ed1e2c15aa  scripts/lint_plugin.py (branch)
```

`git diff` of `prompt.md` against the red commit shows only `-tags: [smoke, backlog]` / `+tags: [manual, backlog]`.
