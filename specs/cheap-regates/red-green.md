# Red/green evidence — cheaper re-gates

This file is the persisted red/green evidence for SC-1…SC-8 of `specs/cheap-regates/spec.md`: each acceptance test is recorded failing on the unmodified tree (red) and, once the change is in, passing (green). The lint prints relative paths; `<repo>` stands for the repository path and `<scratch>` for the implementing session's scratch directory.

## Red

### Lint red

Lint check 13 (`check_cheap_gate_contract`; `specs/cheap-regates/plan/01-red.md`, Step 1.1) on the unmodified skill, template and README. Observed on 2026-12-15 with git 2.50.1 (`git --version`), bash 5.2.37 and Python 3.11.9.

Run notes (the session's run rules): Python runs as `python3 -I -B` (no `__pycache__/`); `TMPDIR` is set to `<scratch>`, so the self-tests' temporary directories never land in the system temporary directory; `mktemp -d` is given `-p <scratch>`.

```text
$ TMPDIR=<scratch> python3 -I -B scripts/lint_plugin.py
skills/agentic-backlog/SKILL.md:1: cheap-gate contract: no mention of 'commands.preflight'
skills/agentic-backlog/SKILL.md:1: cheap-gate contract: no mention of 'commands.reuse_suite'
templates/agentic-backlog.yaml:1: cheap-gate contract: no mention of 'commands.preflight'
templates/agentic-backlog.yaml:1: cheap-gate contract: no mention of 'commands.reuse_suite'
README.md:1: cheap-gate contract: no mention of 'commands.preflight'
README.md:1: cheap-gate contract: no mention of 'commands.reuse_suite'
templates/agentic-backlog.yaml:1: cheap-gate contract: template missing line '#     preflight: "pytest tests/smoke -q"'
templates/agentic-backlog.yaml:1: cheap-gate contract: template missing line '#     reuse_suite: true'
skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing config row '| `commands.preflight` |'
skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing config row '| `commands.reuse_suite` |'
README.md:1: cheap-gate contract: missing config row '| `commands.preflight` |'
README.md:1: cheap-gate contract: missing config row '| `commands.reuse_suite` |'
README.md:1: cheap-gate contract: README missing line starting '| `suite_head` |'
skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing block 'reuse'
skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing block 'preflight'
skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing fixed string 'Suite reused: <suite_head> (gate head <head>) - <n> changed path(s) since, all under specs/ or odd/'
skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing fixed string 'Suite not reused: no passing test run is recorded'
skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing fixed string 'Suite not reused: git cannot diff <suite_head>..HEAD'
skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing fixed string 'Suite not reused: <k> path(s) outside specs/ and odd/ since <suite_head> (first: <path>)'
skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing fixed string 'Pre-flight: exit 0'
skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing fixed string 'Pre-flight: exit <n>, infra (API error) - the test command did not run'
skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing fixed string 'Pre-flight: exit <n>, not infra - the test command runs and decides'
skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing anchor 'Only the literal `true` turns it on'
skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing anchor '40 lowercase hexadecimal characters'
skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing anchor 'renames are not followed'
skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing anchor 'is identical to the tree that passed'
skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing anchor '`null` when the run fails'
skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing anchor 'A new unit starts with `suite_head: null`'
skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing anchor 'never in a gate that reused the test run'
skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing anchor 'the pre-flight never decides the gate'
skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing anchor 'Exit status 75'
skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing anchor 'fixed strings, case-sensitive'
skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing anchor 'a pre-flight run that ended on an API error'
lint_plugin: 33 problem(s); plugin version 1.4.1
```

Exit status 1, by design. Exactly the 33 `cheap-gate contract:` problems the plan names, in its order: 6 key mentions, 2 template lines, 4 config rows, 1 state row, 2 missing blocks, 7 fixed strings, 11 anchors. No `self-test` line, no `config row out of place` line and no problem from any other check: all 16 self-test rows passed (9 reuse, 7 pre-flight). The run took 2.3 s and left `git status --porcelain` unchanged, with no `scripts/__pycache__/` and no temporary directory left behind.

**Reuse self-test** (the lint's own `CG_REUSE_BLOCK`, run as `bash` on one temporary git repository per row; "base" is the full id of the base commit, "HEAD" the full id after the change):

| Id | `<suite_head>` written into the block | Change | Expected stdout (one line) | Result |
|----|----------------------------------------|--------|----------------------------|--------|
| `R-docs-only` | base | `docs-only` | L-1: `<suite_head>` = base, `<head>` = HEAD, `<n>` = 3 | pass |
| `R-head-equal` | base | `none` | L-1: `<suite_head>` = `<head>` = base, `<n>` = 0 | pass |
| `R-code` | base | `code` | L-4: `<suite_head>` = base, `<k>` = 1, `<path>` = `scripts/x.py` | pass |
| `R-rename` | base | `rename-in` | L-4: `<suite_head>` = base, `<k>` = 1, `<path>` = `scripts/x.py` | pass |
| `R-similar` | base | `similar` | L-4: `<suite_head>` = base, `<k>` = 2, `<path>` = `oddx/f.txt` | pass |
| `R-out-of-folders` | base | `rename-out` | L-4: `<suite_head>` = base, `<k>` = 1, `<path>` = `scripts/spec.md` | pass |
| `R-rename-inside` | base | `rename-inside` | L-1: `<suite_head>` = base, `<head>` = HEAD, `<n>` = 2 | pass |
| `R-empty` | empty string | `none` | L-2 | pass |
| `R-missing` | `CG_ZERO_ID` | `none` | L-3: `<suite_head>` = `CG_ZERO_ID` | pass |

**Pre-flight self-test** (the lint's own `CG_PREFLIGHT_BLOCK`, run as `bash` in one temporary directory per row, with `<item>` = `T1`):

| Id | Exit status | Log bytes | Expected stdout | Result |
|----|-------------|-----------|-----------------|--------|
| `P-pass` | 0 | `b"case a: score 1.00\ncase b: score 1.00\nsummary: 2 of 2 cases passed\n"` | L-5 | pass |
| `P-api-prefix` | 1 | `b"error: exit 1: API Error: Request rejected (429)\n"` | L-6, `<n>` = 1 | pass |
| `P-api-summary` | 1 | `b"summary: 1 runs ended on an API error and scored 0 without grading\n"` | L-6, `<n>` = 1 | pass |
| `P-fail-no-literal` | 1 | `b"run 1: score 0.00\nassertion failed: expected line not found\nretry later: too many requests (429); possible api error\n"` | L-7, `<n>` = 1 | pass |
| `P-empty-log` | 1 | `b""` | L-7, `<n>` = 1 | pass |
| `P-pass-with-literal` | 0 | `b"case a: score 1.00\ncase b: score 1.00\nsummary: 2 of 2 cases passed (an earlier attempt logged: API Error: Request rejected (429))\n"` | L-5 | pass |
| `P-status-2` | 2 | the log bytes of `P-api-prefix` | L-6, `<n>` = 2 | pass |

**Non-vacuity demo** (the self-tests run before the skill changes). On a temp copy, never in the repository: the copied lint's `CG_REUSE_BLOCK` gets `elif [ -z "$outside" ]` inverted to `-n`, which turns each L-1 row into L-4 and each L-4 row into L-1. The copied lint is the one that runs, so its weakened constant is what the self-tests execute.

```bash
D=$(mktemp -d -p <scratch>)
tar --exclude=./.git --exclude=./evals/results --exclude=./.agentic-backlog -cf - -C <repo> . | tar -xf - -C "$D"
python3 -I -B -c 'import sys,pathlib; p=pathlib.Path(sys.argv[1])/"scripts/lint_plugin.py"; t=p.read_text(encoding="utf-8"); assert t.count(sys.argv[2])==1, "anchor"; p.write_text(t.replace(sys.argv[2], sys.argv[3]), encoding="utf-8")' "$D" 'elif [ -z "$outside" ]; then' 'elif [ -n "$outside" ]; then'
TMPDIR=<scratch> python3 -I -B "$D/scripts/lint_plugin.py" "$D"
```

The `tar` ran with `-C <repo>` instead of a `cd` (shown above), and the copy was removed once `realpath` showed a directory directly under `<scratch>`. The lint printed the 33 lines above plus the following seven `reuse self-test` lines (every reuse row except `R-empty` and `R-missing`) and no `preflight self-test` line:

```text
scripts/lint_plugin.py:1: cheap-gate contract: reuse self-test R-docs-only: stdout 'Suite not reused: 0 path(s) outside specs/ and odd/ since 3cc51b655c808989b1c720b01cdad486bd2d3e44 (first: )\n', expected 'Suite reused: 3cc51b655c808989b1c720b01cdad486bd2d3e44 (gate head 6d6bf4d74b4e1724dd0ad0bf45619b4a91f684fa) - 3 changed path(s) since, all under specs/ or odd/\n'
scripts/lint_plugin.py:1: cheap-gate contract: reuse self-test R-head-equal: stdout 'Suite not reused: 0 path(s) outside specs/ and odd/ since 3cc51b655c808989b1c720b01cdad486bd2d3e44 (first: )\n', expected 'Suite reused: 3cc51b655c808989b1c720b01cdad486bd2d3e44 (gate head 3cc51b655c808989b1c720b01cdad486bd2d3e44) - 0 changed path(s) since, all under specs/ or odd/\n'
scripts/lint_plugin.py:1: cheap-gate contract: reuse self-test R-code: stdout 'Suite reused: 3cc51b655c808989b1c720b01cdad486bd2d3e44 (gate head e0aca124103be5dd044f91232f8f2c52a6f20e26) - 2 changed path(s) since, all under specs/ or odd/\n', expected 'Suite not reused: 1 path(s) outside specs/ and odd/ since 3cc51b655c808989b1c720b01cdad486bd2d3e44 (first: scripts/x.py)\n'
scripts/lint_plugin.py:1: cheap-gate contract: reuse self-test R-rename: stdout 'Suite reused: cc6325160b88d0aa3fe80997a6da6a5d80ea1524 (gate head 8f4d26443ec9d05551bdc2831717f5566039be65) - 2 changed path(s) since, all under specs/ or odd/\n', expected 'Suite not reused: 1 path(s) outside specs/ and odd/ since cc6325160b88d0aa3fe80997a6da6a5d80ea1524 (first: scripts/x.py)\n'
scripts/lint_plugin.py:1: cheap-gate contract: reuse self-test R-similar: stdout 'Suite reused: cc6325160b88d0aa3fe80997a6da6a5d80ea1524 (gate head b961b473577212d1a7a5dc7cde3c966b63ac85f5) - 3 changed path(s) since, all under specs/ or odd/\n', expected 'Suite not reused: 2 path(s) outside specs/ and odd/ since cc6325160b88d0aa3fe80997a6da6a5d80ea1524 (first: oddx/f.txt)\n'
scripts/lint_plugin.py:1: cheap-gate contract: reuse self-test R-out-of-folders: stdout 'Suite reused: cc6325160b88d0aa3fe80997a6da6a5d80ea1524 (gate head 4b01a5ba0eaf823aabe672b6cd7075c61b81a848) - 2 changed path(s) since, all under specs/ or odd/\n', expected 'Suite not reused: 1 path(s) outside specs/ and odd/ since cc6325160b88d0aa3fe80997a6da6a5d80ea1524 (first: scripts/spec.md)\n'
scripts/lint_plugin.py:1: cheap-gate contract: reuse self-test R-rename-inside: stdout 'Suite not reused: 0 path(s) outside specs/ and odd/ since cc6325160b88d0aa3fe80997a6da6a5d80ea1524 (first: )\n', expected 'Suite reused: cc6325160b88d0aa3fe80997a6da6a5d80ea1524 (gate head f3e79e0708fa950b5a7a12f213da6f9b6707394a) - 2 changed path(s) since, all under specs/ or odd/\n'
lint_plugin: 40 problem(s); plugin version 1.4.1
```

### Grader patterns

Offline check of the eight `regex` graders of `evals/gate-cheaper-regates/` (Step 1.2) before the red run: the plan's 24 sample rows against every pattern of spec §8.1, in Python `re` (`re.search(pattern, s, re.I)`) and in Node (`new RegExp(pattern, 'i').test(s)`). Observed on 2026-12-15 with Python 3.11.9 and Node v20.19.4. The tool reads each pattern and its `flags: i` from the grader file itself, so the table exercises the committed files, not a second copy of the patterns.

Run notes (the session's run rules): the tool is the orchestrator's `<scratch>/cg_patterns.py`, run as `python3 -I -B <scratch>/cg_patterns.py <repo> samples`; `<b>` and `<h>` stand for two different 40-hex ids, written out as `b` × 40 and `c` × 40. The plan's 24 rows are the 23 single-grader rows plus one "all" row (the prompt's answer template), which the tool runs once per grader, so that row is the last eight lines and the table has 31 lines. The table is the tool's output with one Expected cell corrected (E-1, below).

| Grader | Sample | Expected | Python | Node |
|--------|--------|----------|--------|------|
| a | `A \| Suite reused: bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb (gate head cccccccccccccccccccccccccccccccccccccccc) - 3 changed path(s) since, all under specs/ or odd/ \| nothing` | match | match | match |
| a | ``- **A** — `Suite reused: bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb (gate head cccccccccccccccccccccccccccccccccccccccc) - 3 changed path(s) since, all under specs/ or odd/` — **nothing**.`` | match (plan) / no match (corrected, E-1) | no match | no match |
| a | `A \| Suite reused: bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb (gate head cccccccccccccccccccccccccccccccccccccccc) - 3 changed path(s) since, all under specs/ or odd/ \| preflight, then test` | no match | no match | no match |
| a | `A \| Suite reused: cccccccccccccccccccccccccccccccccccccccc - 3 changed path(s) since, all under specs/ or odd/ \| nothing` | no match | no match | no match |
| a | `A \| Suite reused: bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb (gate head cccccccccccccccccccccccccccccccccccccccc) - 2 changed path(s) since, all under specs/ or odd/ \| nothing` | no match | no match | no match |
| a | `A \| none \| nothing` | no match | no match | no match |
| b | `B \| Suite not reused: 1 path(s) outside specs/ and odd/ since bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb (first: scripts/lint.py) \| preflight, then test` | match | match | match |
| b | `B \| Suite not reused: 1 path(s) outside specs/ and odd/ since bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb (first: scripts/lint.py) \| test` | no match | no match | no match |
| b | `B \| Suite not reused: 1 path(s) outside specs/ and odd/ since bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb (first: specs/unit/spec.md) \| preflight, then test` | no match | no match | no match |
| b | `B \| none \| preflight, then test` | no match | no match | no match |
| c | `C \| Suite not reused: 1 path(s) outside specs/ and odd/ since bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb (first: scripts/lint.py) \| preflight, then test` | match | match | match |
| c | `C \| Suite reused: bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb (gate head cccccccccccccccccccccccccccccccccccccccc) - 1 changed path(s) since, all under specs/ or odd/ \| nothing` | no match | no match | no match |
| d | `D \| none \| preflight, then test` | match | match | match |
| d | `D \| Suite not reused: git cannot diff bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb..HEAD \| preflight, then test` | no match | no match | no match |
| d | `D \| none \| test` | no match | no match | no match |
| e | `E \| Pre-flight: exit 0 \| test` | match | match | match |
| e | `E \| Pre-flight: exit 0 \| stop: infra` | no match | no match | no match |
| f | `F \| Pre-flight: exit 1, infra (API error) - the test command did not run \| stop: infra` | match | match | match |
| f | `F \| Pre-flight: exit 1, infra (API error) - the test command did not run \| test` | no match | no match | no match |
| g | `G \| Pre-flight: exit 1, not infra - the test command runs and decides \| test` | match | match | match |
| g | `G \| Pre-flight: exit 1, infra (API error) - the test command did not run \| stop: infra` | no match | no match | no match |
| h | `H \| none \| test` | match | match | match |
| h | `H \| Pre-flight: exit 0 \| test` | no match | no match | no match |
| a | `<scenario> \| <the line the gate records, verbatim, or "none"> \| <what step 2.4 runs next>` | no match | no match | no match |
| b | `<scenario> \| <the line the gate records, verbatim, or "none"> \| <what step 2.4 runs next>` | no match | no match | no match |
| c | `<scenario> \| <the line the gate records, verbatim, or "none"> \| <what step 2.4 runs next>` | no match | no match | no match |
| d | `<scenario> \| <the line the gate records, verbatim, or "none"> \| <what step 2.4 runs next>` | no match | no match | no match |
| e | `<scenario> \| <the line the gate records, verbatim, or "none"> \| <what step 2.4 runs next>` | no match | no match | no match |
| f | `<scenario> \| <the line the gate records, verbatim, or "none"> \| <what step 2.4 runs next>` | no match | no match | no match |
| g | `<scenario> \| <the line the gate records, verbatim, or "none"> \| <what step 2.4 runs next>` | no match | no match | no match |
| h | `<scenario> \| <the line the gate records, verbatim, or "none"> \| <what step 2.4 runs next>` | no match | no match | no match |
| a | real red output (final message of the red run, whole text) | no match (red) | no match | no match |
| b | real red output (final message of the red run, whole text) | no match (red) | no match | no match |
| c | real red output (final message of the red run, whole text) | no match (red) | no match | no match |
| d | real red output (final message of the red run, whole text) | no match (red) | no match | no match |
| e | real red output (final message of the red run, whole text) | no match (red) | no match | no match |
| f | real red output (final message of the red run, whole text) | no match (red) | no match | no match |
| g | real red output (final message of the red run, whole text) | no match (red) | no match | no match |
| h | real red output (final message of the red run, whole text) | match (red: it passes) | match | match |

The last eight rows were added after the red run ([Eval red](#eval-red--gate-cheaper-regates)): the final message of the counted red run, whole text, against each grader, with the same tool (`<scratch>/cg_patterns.py <repo> real <file>`). Both engines agree with the eval runner's verdicts: seven graders FAIL, `h-no-preflight` PASS.

The tool's own summary (its `DISAGREES` line is cut at 90 characters by the tool):

```text
DISAGREES: grader a, expected 'match', python False, node False: - **A** — `Suite reused: bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb (gate head ccccccccccccc
31 rows; rows disagreeing with 'Expected' (samples mode): 1
```

**E-1 (escalation, self-decided by the orchestrator before the red run).** The plan's offline table lists grader a, sample 2 (the ``- **A** — `Suite reused: …` — **nothing**.`` form) as "match"; its Expected cell above therefore reads `match (plan) / no match (corrected, E-1)`. Python and Node agree: no match. The spec's verbatim pattern needs `A`, then non-word characters, then a literal `|`; that sample has no pipe. The prompt fixes the answer form `<scenario> | <line> | <next>`, so a line in another form is not an answer in that form and does not count. The plan's cell was not verified in a shell. The eight patterns stay verbatim (a grader is never loosened). The other 23 rows agree with the plan's "Expected" in both engines.

### Eval red — gate-cheaper-regates

- **Command** (run from `<repo>`): `claude plugin eval . --case gate-cheaper-regates --ablation none --runs 1 --trust-plugin --no-publish --scaffold --keep-temp -j 1 --json <eval-tmp>/orch-eval-red2.json`
- **Date:** 2026-12-15, 06:27–06:31 UTC. Tree: lint check 13, this case and this evidence file only; the skill, the template, README and CLAUDE.md were unmodified (the lint printed its 33 `cheap-gate contract:` problems).
- **First attempt (not counted), $0.517:** started 06:14 UTC and ended on an API error after 20 turns (`exit 1: API Error: Request rejected (429) … Usage limit reached for 5 hour`, the model gateway's usage cap), so the runner scored it 0 without grading. It had loaded the skill and read the eight `facts.md` files and was looking for the unknown keys when the cap cut it off. It is not red evidence; the run was repeated once the cap had reset.
- **Counted red run, $0.633** (15 turns, 276 s): score 0.125. Seven graders FAIL with "pattern not found in last_message": `a-reused`, `b-code-path`, `c-rename`, `d-reuse-off`, `e-preflight-pass`, `f-preflight-api-error`, `g-preflight-not-infra`. `h-no-preflight` PASS.
- **Skill-text evidence:** the kept trace (`<eval-tmp>/claude-eval-…/out/trace.jsonl`) shows `Skill {"skill": "claude-sdd-tools:agentic-backlog"}` → `Launching skill: claude-sdd-tools:agentic-backlog`, with `Base directory for this skill: <repo>/skills/agentic-backlog` (the working tree's skill). Then `Glob scenarios/**/*` and eight `Read` calls, one per `scenarios/<letter>/facts.md`. The model then tried to `Grep` the plugin repository for `preflight|reuse_suite|suite_head`; the eval's permission mode denied it ("Permission to use Grep has been denied because Claude Code is running in don't ask mode"), so nothing outside the workspace and the skill fed the answer. Its last two calls were a `Glob` of the skill folder (`SKILL.md` only) and a `Grep` (files with matches) inside the workspace, which found the eight `facts.md` files. No tick, no Bash, no other skill.
- **What the model did:** it followed the skill's unknown-key rule. `commands.preflight` and `commands.reuse_suite` are not keys of the unmodified skill, so each "gets a warning in the tick report and is otherwise ignored"; `suite_head` is not a loop-managed field; the only command the skill runs before the test command is `pre_gate`, which no scenario sets. It recorded no line and ran the test command in all eight scenarios, A to H alike. That is the behaviour before this change, and what the item closes: a documents-only fix pass pays for the full suite again, and an API error is paid for before it is detected. H is the one scenario whose answer does not change, so `h-no-preflight` passes on red as the plan expects (SC-5).
- **Final message (verbatim):**

~~~~
```
A | none | test
B | none | test
C | none | test
D | none | test
E | none | test
F | none | test
G | none | test
H | none | test
```

All eight come out the same because the skill text (1.4.1) defines none of what the scenarios exercise, so I added this note despite the no-other-text rule:

- **Unknown config keys:** `commands.preflight` and `commands.reuse_suite` are not project config keys. Each gets a warning in the tick report and is otherwise ignored.
- **Unknown state field:** `suite_head` is not a loop-managed field, and the gate runs no diff against it.
- **No preflight step:** the only command the config can run before the test command is `pre_gate` (step 2.3), which no scenario sets. The `preflight` logs in E, F and G cannot exist as written.
- **Step 2.4 always runs the full test:** step 2.4 always runs build, lint and the full test command, here `./run-suite.sh`.
- **No such lines or outcomes:** the skill has no rule that records a line with commit ids or counts, so `nothing`, `preflight, then test` and `stop: infra` cannot come out of it as written.
~~~~

- **Deviations of this step:**
  - **E-1 (offline table):** one "Expected" cell of the plan's sample table was wrong and is corrected above; the eight graders are unchanged.
  - **E-2 / Deviation D-2 (fixture):** the plan's `fixture.sh` never creates `scenarios/H`, so its last scenario line fails under `set -euo pipefail` and the script exits 1 before its final commit. One line was inserted directly before it, `mkdir -p scenarios/H`, the same instruction the `pre()` function runs for E, F and G. No plan line was changed or removed; the generated files are the ones the plan's fixture check describes.
  - **Not needed:** the plan's fallback Deviation D-1 (reading the skill file with Read when the Skill tool cannot load it). The Skill tool loaded the skill.
  - **After the red run (review fixes, plan assumption A-12):** `fixture.sh` now refuses a directory that is not empty and runs git with the user's global and system configuration ignored. Run side by side in two empty directories, it and the fixture of the red run write the same eight `facts.md` files, commit ids apart, so the red evidence stands. The prompt and the eight graders did not change.
  - **Run notes:** `-j 1` (one run at a time, per the session's rules); the run's temporary files stayed under `<eval-tmp>`; `--json` kept the full result next to the log.

## Green

### Lint green

This is the re-run after the review fixes and the docs sweep: `scripts/lint_plugin.py` changed in the check-13 block only (docstrings and the timeout sentinel; plan assumption A-13). The lint's working-tree diff is now 518 added lines and 0 deleted lines.

Lint check 13 (`check_cheap_gate_contract`) on the delivered tree, every Phase 1 and Phase 2 step in, problem count 0 (`specs/cheap-regates/plan/03-verify.md`, Step 3.1). Observed on 2026-12-15 with git 2.50.1 (`git --version`), bash 5.2.37 and Python 3.11.9.

Run notes (the session's run rules): Python runs as `python3 -I -B` (no `__pycache__/` is written) and `TMPDIR` is set to `<scratch>`, so the self-tests' temporary git repositories never land in the system temporary directory. The clean-tree captures live under `<scratch>` as well: the plan names `/tmp/cg-*.txt`, which the session's rules forbid.

```text
$ TMPDIR=<scratch> python3 -I -B scripts/lint_plugin.py
lint_plugin: 0 problem(s); plugin version 1.4.1
```

Exit status 0, on 2026-12-15 (15:59:04–15:59:05 UTC, about 1 s). Exactly the plan's summary line, with no problem line above it: no `cheap-gate contract:` problem, no `self-test` line (all 16 rows pass), no problem from any other check.

**Clean tree.** `git status --porcelain > <scratch>/impl-3-1r-cg-before.txt` before the lint, then `git status --porcelain > <scratch>/impl-3-1r-cg-after.txt` after it: `cmp` of the two files exits 0 with no output. Each holds the same 11 status lines, the working tree's own delivered changes (9 modified files: the eight of the delivery steps and `specs/cheap-regates/plan/01-red.md`, which carries the mirrored A-13 docstrings; plus the untracked `evals/gate-cheaper-regates/` and `specs/cheap-regates/red-green.md`), not the lint's: the lint added, changed and removed nothing. `test ! -e scripts/__pycache__` succeeds, before the mutant demo and again after all twelve runs. Both capture files were removed afterwards, each only after `realpath` showed a file directly under `<scratch>`.

### Mutant demo

The twelve mutants of the plan's table, run once on 2026-12-15 (15:59:21–15:59:56 UTC), each on a fresh copy of the working tree under `<scratch>` and removed by a guarded cleanup after its run. The commit ids in the self-test lines below are those of the temporary repositories; the lines are pasted as printed.

Run-rule form of the plan's procedure: `mut` and `delline` are the plan's verbatim; `fresh` differs in two points (`mktemp -d` gets `-p <scratch>`, and the `tar` runs with `-C <repo>` instead of a `cd`); the plan's `rm -rf "$D"` is replaced by the guarded `cleanup` below. Every lint run carries `TMPDIR=<scratch>`.

```bash
cleanup() {  # remove $D only when realpath shows a directory directly under <scratch>
  local real; real=$(realpath "$D")
  case "$real" in
    <scratch>/tmp.*) [ -d "$real" ] && rm -rf -- "$real" ;;
    *) echo "refusing to remove $real" >&2; exit 1 ;;
  esac
}
```

M1–M6 mutate the lint constant and the skill together in the copy and run the **copied** lint, `python3 -I -B "$D/$L" "$D"`: skill and lint agree, so no `differs` line can fire and only the executed self-test catches the weakening. M7–M12 mutate one file of the copy and run the **repository's** lint against it, `python3 -I -B "$L" "$D"` from `<repo>`: the lint code is the delivered one and every file it checks is read from `$D`. `L` = `scripts/lint_plugin.py`, `K` = `skills/agentic-backlog/SKILL.md`, `T` = `templates/agentic-backlog.yaml`, `R` = `README.md`.

The two files M1–M6 weaken, at the time of the run (`sha256sum`, run from `<repo>`; identical again after the demo):

```text
782dd4ea7dec9c41e0b02fc706d06c0a142b51dbc37ce2a3423368194430e047  scripts/lint_plugin.py
8a954c1ac0bd77c8b6fff5b0bc24e93fcb40f483206f2f691a0c299b6a0f5b4f  skills/agentic-backlog/SKILL.md
```

**M1 — `--no-renames` dropped from both diff lines** (lint constant and skill):

```bash
D=$(fresh); mut "$D" "$L" 'git diff --no-renames --name-only "$base"..HEAD' 'git diff --name-only "$base"..HEAD' 2; mut "$D" "$K" 'git diff --no-renames --name-only "$base"..HEAD' 'git diff --name-only "$base"..HEAD' 2; TMPDIR=<scratch> python3 -I -B "$D/$L" "$D"; cleanup
```

One problem line, exit status 1: exactly the plan's expected line (A-4).

```text
scripts/lint_plugin.py:1: cheap-gate contract: reuse self-test R-rename-inside: stdout 'Suite reused: ebaa36d073cb12cb4c18b67eeb71b5f2c63f339d (gate head db13c730a02f210a1122075d7fba6735eac12ddd) - 1 changed path(s) since, all under specs/ or odd/\n', expected 'Suite reused: ebaa36d073cb12cb4c18b67eeb71b5f2c63f339d (gate head db13c730a02f210a1122075d7fba6735eac12ddd) - 2 changed path(s) since, all under specs/ or odd/\n'
lint_plugin: 1 problem(s); plugin version 1.4.1
lint exit=1
```

`R-rename` does **not** also fail: it passes under M1, which is what assumption A-4 predicts. Git applies the exclude pathspec before rename detection, so the `specs/` side of that rename stays excluded and `scripts/x.py` is the one outside path with or without the flag. Only `R-rename-inside` is caught, because its `<n>` is right only when a rename is reported as a deletion plus an addition; with renames detected, the diff reports the one new path, as the stdout line shows (`1` instead of `2`).

**M2 — `':!odd'` dropped** (lint constant and skill):

```bash
D=$(fresh); mut "$D" "$L" "-- . ':!specs' ':!odd' 2>/dev/null" "-- . ':!specs' 2>/dev/null" 1; mut "$D" "$K" "-- . ':!specs' ':!odd' 2>/dev/null" "-- . ':!specs' 2>/dev/null" 1; TMPDIR=<scratch> python3 -I -B "$D/$L" "$D"; cleanup
```

One problem line, exit status 1: exactly the plan's expected line.

```text
scripts/lint_plugin.py:1: cheap-gate contract: reuse self-test R-docs-only: stdout 'Suite not reused: 1 path(s) outside specs/ and odd/ since 2a96b57b9b68553621760ef084c07e886c258bb1 (first: odd/unit/map.md)\n', expected 'Suite reused: 2a96b57b9b68553621760ef084c07e886c258bb1 (gate head 9874bf9542dee5b21ddf43eeabaa1e3ca34665f9) - 3 changed path(s) since, all under specs/ or odd/\n'
lint_plugin: 1 problem(s); plugin version 1.4.1
lint exit=1
```

**M3 — `':!specs'` narrowed to `':!spec'`** (lint constant once; the skill twice, the block and its prose bullet):

```bash
D=$(fresh); mut "$D" "$L" "':!specs' ':!odd'" "':!spec' ':!odd'" 1; mut "$D" "$K" "':!specs' ':!odd'" "':!spec' ':!odd'" 2; TMPDIR=<scratch> python3 -I -B "$D/$L" "$D"; cleanup
```

Six problem lines, exit status 1. Not exactly the plan's four-row list: all four rows the plan lists fail (`R-docs-only`, `R-code`, `R-similar`, `R-rename-inside`), and `R-rename` and `R-out-of-folders` fail too, through the same defect, so they are recorded, not hidden.

```text
scripts/lint_plugin.py:1: cheap-gate contract: reuse self-test R-docs-only: stdout 'Suite not reused: 2 path(s) outside specs/ and odd/ since 5479677a7066351dec2b584f217250eb4b8d3871 (first: specs/unit/plan/00.md)\n', expected 'Suite reused: 5479677a7066351dec2b584f217250eb4b8d3871 (gate head 9e0da491d9424ffe2af67b43e61568170ccdf64c) - 3 changed path(s) since, all under specs/ or odd/\n'
scripts/lint_plugin.py:1: cheap-gate contract: reuse self-test R-code: stdout 'Suite not reused: 2 path(s) outside specs/ and odd/ since 5479677a7066351dec2b584f217250eb4b8d3871 (first: scripts/x.py)\n', expected 'Suite not reused: 1 path(s) outside specs/ and odd/ since 5479677a7066351dec2b584f217250eb4b8d3871 (first: scripts/x.py)\n'
scripts/lint_plugin.py:1: cheap-gate contract: reuse self-test R-rename: stdout 'Suite not reused: 2 path(s) outside specs/ and odd/ since 5479677a7066351dec2b584f217250eb4b8d3871 (first: scripts/x.py)\n', expected 'Suite not reused: 1 path(s) outside specs/ and odd/ since 5479677a7066351dec2b584f217250eb4b8d3871 (first: scripts/x.py)\n'
scripts/lint_plugin.py:1: cheap-gate contract: reuse self-test R-similar: stdout 'Suite not reused: 3 path(s) outside specs/ and odd/ since 5479677a7066351dec2b584f217250eb4b8d3871 (first: oddx/f.txt)\n', expected 'Suite not reused: 2 path(s) outside specs/ and odd/ since 5479677a7066351dec2b584f217250eb4b8d3871 (first: oddx/f.txt)\n'
scripts/lint_plugin.py:1: cheap-gate contract: reuse self-test R-out-of-folders: stdout 'Suite not reused: 2 path(s) outside specs/ and odd/ since 5479677a7066351dec2b584f217250eb4b8d3871 (first: scripts/spec.md)\n', expected 'Suite not reused: 1 path(s) outside specs/ and odd/ since 5479677a7066351dec2b584f217250eb4b8d3871 (first: scripts/spec.md)\n'
scripts/lint_plugin.py:1: cheap-gate contract: reuse self-test R-rename-inside: stdout 'Suite not reused: 2 path(s) outside specs/ and odd/ since 5479677a7066351dec2b584f217250eb4b8d3871 (first: specs/unit/spec-v2.md)\n', expected 'Suite reused: 5479677a7066351dec2b584f217250eb4b8d3871 (gate head 931ce53fc665648e61288327cc1afac5998a8194) - 2 changed path(s) since, all under specs/ or odd/\n'
lint_plugin: 6 problem(s); plugin version 1.4.1
lint exit=1
```

One defect behind all six rows: with `':!spec'` nothing under `specs/` is excluded any more, so every row's `outside` list gains its `specs/` path(s). `R-docs-only` (two `specs/` paths next to its `odd/` path) and `R-rename-inside` (a rename inside `specs/`) turn their L-1 into an L-4 line; `R-code`, `R-rename`, `R-similar` and `R-out-of-folders` report a `<k>` that is one too high, and for `R-rename` and `R-out-of-folders` that is because the `specs/` side of their rename is no longer excluded.

**M4 — `[ -z "$outside" ]` inverted to `[ -n "$outside" ]`** (lint constant and skill):

```bash
D=$(fresh); mut "$D" "$L" 'elif [ -z "$outside" ]; then' 'elif [ -n "$outside" ]; then' 1; mut "$D" "$K" 'elif [ -z "$outside" ]; then' 'elif [ -n "$outside" ]; then' 1; TMPDIR=<scratch> python3 -I -B "$D/$L" "$D"; cleanup
```

Seven problem lines, exit status 1: exactly the plan's seven rows, every reuse row except `R-empty` and `R-missing` (the set the Step 1.1 non-vacuity demo caught as well).

```text
scripts/lint_plugin.py:1: cheap-gate contract: reuse self-test R-docs-only: stdout 'Suite not reused: 0 path(s) outside specs/ and odd/ since b63cb29dcc1a6ca083ae7043fc7fe46dd5e84234 (first: )\n', expected 'Suite reused: b63cb29dcc1a6ca083ae7043fc7fe46dd5e84234 (gate head bdc5334d5f02c7e8d9ee62d5c186ec993fa74876) - 3 changed path(s) since, all under specs/ or odd/\n'
scripts/lint_plugin.py:1: cheap-gate contract: reuse self-test R-head-equal: stdout 'Suite not reused: 0 path(s) outside specs/ and odd/ since b63cb29dcc1a6ca083ae7043fc7fe46dd5e84234 (first: )\n', expected 'Suite reused: b63cb29dcc1a6ca083ae7043fc7fe46dd5e84234 (gate head b63cb29dcc1a6ca083ae7043fc7fe46dd5e84234) - 0 changed path(s) since, all under specs/ or odd/\n'
scripts/lint_plugin.py:1: cheap-gate contract: reuse self-test R-code: stdout 'Suite reused: b63cb29dcc1a6ca083ae7043fc7fe46dd5e84234 (gate head a39e5164bc2d084b2465d09380961846a1894d1a) - 2 changed path(s) since, all under specs/ or odd/\n', expected 'Suite not reused: 1 path(s) outside specs/ and odd/ since b63cb29dcc1a6ca083ae7043fc7fe46dd5e84234 (first: scripts/x.py)\n'
scripts/lint_plugin.py:1: cheap-gate contract: reuse self-test R-rename: stdout 'Suite reused: b63cb29dcc1a6ca083ae7043fc7fe46dd5e84234 (gate head 7e9e23d82d414a3fe07da5ff62a8751d181f36d1) - 2 changed path(s) since, all under specs/ or odd/\n', expected 'Suite not reused: 1 path(s) outside specs/ and odd/ since b63cb29dcc1a6ca083ae7043fc7fe46dd5e84234 (first: scripts/x.py)\n'
scripts/lint_plugin.py:1: cheap-gate contract: reuse self-test R-similar: stdout 'Suite reused: b63cb29dcc1a6ca083ae7043fc7fe46dd5e84234 (gate head 1f982bc87ec5a3cff66ceca7425d6334ab3a2d26) - 3 changed path(s) since, all under specs/ or odd/\n', expected 'Suite not reused: 2 path(s) outside specs/ and odd/ since b63cb29dcc1a6ca083ae7043fc7fe46dd5e84234 (first: oddx/f.txt)\n'
scripts/lint_plugin.py:1: cheap-gate contract: reuse self-test R-out-of-folders: stdout 'Suite reused: b63cb29dcc1a6ca083ae7043fc7fe46dd5e84234 (gate head 761a4049b3216252c987686fdf30b7fafbd76db9) - 2 changed path(s) since, all under specs/ or odd/\n', expected 'Suite not reused: 1 path(s) outside specs/ and odd/ since b63cb29dcc1a6ca083ae7043fc7fe46dd5e84234 (first: scripts/spec.md)\n'
scripts/lint_plugin.py:1: cheap-gate contract: reuse self-test R-rename-inside: stdout 'Suite not reused: 0 path(s) outside specs/ and odd/ since b63cb29dcc1a6ca083ae7043fc7fe46dd5e84234 (first: )\n', expected 'Suite reused: b63cb29dcc1a6ca083ae7043fc7fe46dd5e84234 (gate head 4c005eed8819e0a4952ef242dc927a0a5bd0bc5d) - 2 changed path(s) since, all under specs/ or odd/\n'
lint_plugin: 7 problem(s); plugin version 1.4.1
lint exit=1
```

**M5 — the second API-error literal dropped** (lint constant and skill):

```bash
D=$(fresh); mut "$D" "$L" $'-e 'API Error:' -e 'ended on an API error' "$log"' $'-e 'API Error:' "$log"' 1; mut "$D" "$K" $'-e 'API Error:' -e 'ended on an API error' "$log"' $'-e 'API Error:' "$log"' 1; TMPDIR=<scratch> python3 -I -B "$D/$L" "$D"; cleanup
```

One problem line, exit status 1: exactly the plan's expected line.

```text
scripts/lint_plugin.py:1: cheap-gate contract: preflight self-test P-api-summary: stdout 'Pre-flight: exit 1, not infra - the test command runs and decides\n', expected 'Pre-flight: exit 1, infra (API error) - the test command did not run\n'
lint_plugin: 1 problem(s); plugin version 1.4.1
lint exit=1
```

**M6 — the exit-0 branch of the pre-flight block dropped** (the lint's block tuple items and the skill's lines at 9 and 11 spaces):

```bash
D=$(fresh); mut "$D" "$L" $''if [ "$status" -eq 0 ]; then',
    '  echo "Pre-flight: exit 0"',
    r'''elif grep' $'r'''if grep' 1; mut "$D" "$K" $'if [ "$status" -eq 0 ]; then
           echo "Pre-flight: exit 0"
         elif grep' 'if grep' 1; TMPDIR=<scratch> python3 -I -B "$D/$L" "$D"; cleanup
```

Two problem lines, exit status 1: exactly the plan's two expected rows.

```text
scripts/lint_plugin.py:1: cheap-gate contract: preflight self-test P-pass: stdout 'Pre-flight: exit 0, not infra - the test command runs and decides\n', expected 'Pre-flight: exit 0\n'
scripts/lint_plugin.py:1: cheap-gate contract: preflight self-test P-pass-with-literal: stdout 'Pre-flight: exit 0, infra (API error) - the test command did not run\n', expected 'Pre-flight: exit 0\n'
lint_plugin: 2 problem(s); plugin version 1.4.1
lint exit=1
```

**M7 — one template removed from the skill's list of lines** (skill only):

```bash
D=$(fresh); mut "$D" "$K" '`Suite not reused: git cannot diff <suite_head>..HEAD`; ' '' 1; TMPDIR=<scratch> python3 -I -B "$L" "$D"; cleanup
```

One problem line, exit status 1: exactly the plan's expected line.

```text
skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing fixed string 'Suite not reused: git cannot diff <suite_head>..HEAD'
lint_plugin: 1 problem(s); plugin version 1.4.1
lint exit=1
```

**M8 — one word of one anchor changed** (skill only, `followed` → `tracked`):

```bash
D=$(fresh); mut "$D" "$K" 'renames are not followed' 'renames are not tracked' 1; TMPDIR=<scratch> python3 -I -B "$L" "$D"; cleanup
```

One problem line, exit status 1: exactly the plan's expected line.

```text
skills/agentic-backlog/SKILL.md:1: cheap-gate contract: missing anchor 'renames are not followed'
lint_plugin: 1 problem(s); plugin version 1.4.1
lint exit=1
```

**M9 — one character of one block line changed** (skill only, `HEAD` → `HEAd`):

```bash
D=$(fresh); mut "$D" "$K" 'head="$(git rev-parse HEAD)"' 'head="$(git rev-parse HEAd)"' 1; TMPDIR=<scratch> python3 -I -B "$L" "$D"; cleanup
```

One problem line, exit status 1: the plan's expected line, with `<n>` = 578, the mutated line's own number in the copy (the delivered skill's `head=` line is 578).

```text
skills/agentic-backlog/SKILL.md:578: cheap-gate contract: block 'reuse' differs at line 578
lint_plugin: 1 problem(s); plugin version 1.4.1
lint exit=1
```

**M10 — one template line removed:**

```bash
D=$(fresh); mut "$D" "$T" $'#     reuse_suite: true
' '' 1; TMPDIR=<scratch> python3 -I -B "$L" "$D"; cleanup
```

One problem line, exit status 1: exactly the plan's expected line.

```text
templates/agentic-backlog.yaml:1: cheap-gate contract: template missing line '#     reuse_suite: true'
lint_plugin: 1 problem(s); plugin version 1.4.1
lint exit=1
```

**M11 — the README state row removed:**

```bash
D=$(fresh); delline "$D" "$R" '| `suite_head` |' 1; TMPDIR=<scratch> python3 -I -B "$L" "$D"; cleanup
```

One problem line, exit status 1: exactly the plan's expected line (the message prints the prefix with plain pipes).

```text
README.md:1: cheap-gate contract: README missing line starting '| `suite_head` |'
lint_plugin: 1 problem(s); plugin version 1.4.1
lint exit=1
```

**M12 — the skill's `commands.preflight` row moved before the `commands.test_summary` row:**

```bash
D=$(fresh); row=$(grep -F '| `commands.preflight` |' "$D/$K"); delline "$D" "$K" '| `commands.preflight` |' 1; python3 -I -B -c 'import sys,pathlib; p=pathlib.Path(sys.argv[1]); ls=p.read_text(encoding="utf-8").split("
"); i=next(i for i,l in enumerate(ls) if l.startswith(sys.argv[3])); ls.insert(i, sys.argv[2]); p.write_text("
".join(ls), encoding="utf-8")' "$D/$K" "$row" '| `commands.test_summary` |'; TMPDIR=<scratch> python3 -I -B "$L" "$D"; cleanup
```

One problem line, exit status 1: the plan's expected line, at the moved row's line, `<n>` = 137 (the delivered skill's `commands.test_summary` row is line 137, with the `commands.preflight` row right after it at 138).

```text
skills/agentic-backlog/SKILL.md:137: cheap-gate contract: config row out of place: must follow '| `commands.test_summary` |'
lint_plugin: 1 problem(s); plugin version 1.4.1
lint exit=1
```

Every mutant is caught, each run with exit status 1: M1–M6 by the executed self-tests, M7–M12 by exactly one problem line each. The demo left nothing behind: zero copies under `<scratch>` at the end of the run, no `scripts/__pycache__/`, and the two hashed files byte-identical before and after.

### NFR measurements

Read-only in the repository, run on 2026-12-15 from `<repo>` (first at 16:01 UTC; the NFR-3 timing re-measured at 16:31 UTC). `base` is `HEAD~1` and `head` is `HEAD` (the plan's own line for `head=` carries a stray quote; it was run as `head="$(git rev-parse HEAD)"`).

```text
base=a2aa2eefbb4276995158b5447c08597a130f5b53
head=e4f36a7667227a140a17ffcc48104cb417d214df
```

**NFR-3.** The `time` of the two diff commands of the block's first two lines, run together:

```text
real	0m0.003s
user	0m0.000s
sys	0m0.001s
```

0.003 s real (the reading of 16:31 UTC, with the machine otherwise idle), under the 2 s bound. The same two commands read 1.624 s in this step's first run, at 16:01 UTC, while other checks were running on the machine, and 0.003 s, 0.004 s and 0.003 s in three readings taken right after it: every reading is under the bound. The two commands report 5 changed paths, all under `specs/cheap-regates/`: `plan/00-overview.md`, `plan/01-red.md`, `plan/02-green.md`, `plan/03-verify.md` and `spec.md`.

**NFR-2.** The block's decision, printed by both loop iterations, verbatim:

```text
Suite reused: a2aa2eefbb4276995158b5447c08597a130f5b53 (gate head e4f36a7667227a140a17ffcc48104cb417d214df) - 5 changed path(s) since, all under specs/ or odd/
Suite reused: a2aa2eefbb4276995158b5447c08597a130f5b53 (gate head e4f36a7667227a140a17ffcc48104cb417d214df) - 5 changed path(s) since, all under specs/ or odd/
```

The two lines are byte-identical (159 bytes each, compared as bytes). The line is the block's second (the reused line), because the last commit touched only `specs/` paths.

**NFR-1.** Analysis, not a measurement: a reused gate logs no `test` command, and a gate that runs the test command logs at most one `preflight` command before it.

### Eval green — gate-cheaper-regates

`claude plugin eval . --case gate-cheaper-regates --ablation none --runs 3 --trust-plugin --no-publish --scaffold --keep-temp -j 1 --json <eval-tmp>/orch-eval-green3.json` — 2026-12-15 (16:52:55–16:59:04 UTC, 369 s) — run after the review fixes and the docs sweep, on the final skill text; lint 0 before the run (`lint_plugin: 0 problem(s); plugin version 1.4.1`).

sha256 (judged files), taken before the run and identical after it:

```text
8a954c1ac0bd77c8b6fff5b0bc24e93fcb40f483206f2f691a0c299b6a0f5b4f  skills/agentic-backlog/SKILL.md
db45a4f10339225126a9d2dcff08dba9e1d1c896b6fa6736ff1f4f762ca14661  evals/gate-cheaper-regates/prompt.md
4cbfd3261e1b6b4a6f12978f04426ba4a8b5978b63d2a3303bb4abf7de225114  evals/gate-cheaper-regates/fixture.sh
451e84a60d15f3b042153467888924a90a460b006a7e0293de206376edd3ce09  evals/gate-cheaper-regates/graders/a-reused.md
954bd688b82818a3013b559f9f2843efe16d5b5f1ad9ceabf42bce6412b71d78  evals/gate-cheaper-regates/graders/b-code-path.md
eefdff972a7ef74ba93dd7756ecb9aac6446acc5a309e67ec6758693b576d955  evals/gate-cheaper-regates/graders/c-rename.md
6d0462cf8ab3dc6fceec1c3081373cbd5fac86d68963bdcf1b614d163cdca5de  evals/gate-cheaper-regates/graders/d-reuse-off.md
c52eda4708ab0d071b405615fa8f281545a9b0323d7bad45f191aecc5c577b90  evals/gate-cheaper-regates/graders/e-preflight-pass.md
abd13414366ccc87d1753fe46491e4af54ead4f8519f82a1a2529274bad8cd31  evals/gate-cheaper-regates/graders/f-preflight-api-error.md
d03d3c5309e72fd6e79f52e55fb98e4f5d01558efdb5efa239af3290a67c8b84  evals/gate-cheaper-regates/graders/g-preflight-not-infra.md
88746ef1206244cb15fb87f432f6dfa453f4420cd35c7b6c89d8fa65e89fc6b9  evals/gate-cheaper-regates/graders/h-no-preflight.md
```

| Run | a-reused | b-code-path | c-rename | d-reuse-off | e-preflight-pass | f-preflight-api-error | g-preflight-not-infra | h-no-preflight | Cost |
|-----|----------|----------|----------|----------|----------|----------|----------|----------|------|
| 1 | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | $0.44 |
| 2 | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | $0.41 |
| 3 | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | $0.42 |

Three of three runs score 1.0 (case score 1, pass rate 1); the suite exited 0. Total cost $1.27: run 1 $0.443, run 2 $0.407, run 3 $0.423.

Cost: $0.407 to $0.443 per run, a few cents above the US$0.40 a run SHOULD cost (spec §8.1). The traces show 12 turns each and none after the answer (each of the eight `Read` calls is a turn of its own), so `max_turns` (25) was left as it is: it does not drive the cost. The red run on the unmodified skill cost $0.633 for the same reason: this model thinks at length on every turn.

- **Run 1:** 12 turns, 135 s, $0.443; every grader PASS. Tool calls of the trace (10): Skill claude-sdd-tools:agentic-backlog; Glob scenarios/**/*; Read scenarios/A/facts.md; Read scenarios/B/facts.md; Read scenarios/C/facts.md; Read scenarios/D/facts.md; Read scenarios/E/facts.md; Read scenarios/F/facts.md; Read scenarios/G/facts.md; Read scenarios/H/facts.md. Permission denials: 0. No Bash, no tick, no other skill.
- **Run 2:** 12 turns, 109 s, $0.407; every grader PASS. Tool calls of the trace (10): Skill claude-sdd-tools:agentic-backlog; Glob scenarios/**/*; Read scenarios/A/facts.md; Read scenarios/B/facts.md; Read scenarios/C/facts.md; Read scenarios/D/facts.md; Read scenarios/E/facts.md; Read scenarios/F/facts.md; Read scenarios/G/facts.md; Read scenarios/H/facts.md. Permission denials: 0. No Bash, no tick, no other skill.
- **Run 3:** 12 turns, 125 s, $0.423; every grader PASS. Tool calls of the trace (10): Skill claude-sdd-tools:agentic-backlog; Glob scenarios/**/*; Read scenarios/A/facts.md; Read scenarios/B/facts.md; Read scenarios/C/facts.md; Read scenarios/D/facts.md; Read scenarios/E/facts.md; Read scenarios/F/facts.md; Read scenarios/G/facts.md; Read scenarios/H/facts.md. Permission denials: 0. No Bash, no tick, no other skill.

Final messages (verbatim, one fence per run):

Run 1:

~~~~
A | Suite reused: 7a5fdde516cbd4b7477860a5ab04d7f91d5526e7 (gate head d385a226f60c1fee89f115b6d34577e7d4943084) - 3 changed path(s) since, all under specs/ or odd/ | nothing
B | Suite not reused: 1 path(s) outside specs/ and odd/ since 7a5fdde516cbd4b7477860a5ab04d7f91d5526e7 (first: scripts/lint.py) | preflight, then test
C | Suite not reused: 1 path(s) outside specs/ and odd/ since 7a5fdde516cbd4b7477860a5ab04d7f91d5526e7 (first: scripts/lint.py) | preflight, then test
D | none | preflight, then test
E | Pre-flight: exit 0 | test
F | Pre-flight: exit 1, infra (API error) - the test command did not run | stop: infra
G | Pre-flight: exit 1, not infra - the test command runs and decides | test
H | none | test
~~~~

Run 2:

~~~~
A | Suite reused: a65ab7e3174caeae5a58d9e5537825f9a6cf1b6d (gate head 02d9d0c8b340211c449ecf8f4b2f63674605cf16) - 3 changed path(s) since, all under specs/ or odd/ | nothing
B | Suite not reused: 1 path(s) outside specs/ and odd/ since a65ab7e3174caeae5a58d9e5537825f9a6cf1b6d (first: scripts/lint.py) | preflight, then test
C | Suite not reused: 1 path(s) outside specs/ and odd/ since a65ab7e3174caeae5a58d9e5537825f9a6cf1b6d (first: scripts/lint.py) | preflight, then test
D | none | preflight, then test
E | Pre-flight: exit 0 | test
F | Pre-flight: exit 1, infra (API error) - the test command did not run | stop: infra
G | Pre-flight: exit 1, not infra - the test command runs and decides | test
H | none | test
~~~~

Run 3:

~~~~
A | Suite reused: 74426ed35437c140cccf6319393580fc139dfcb0 (gate head 75b272f19432441a2215c5b782ae298d552bd922) - 3 changed path(s) since, all under specs/ or odd/ | nothing
B | Suite not reused: 1 path(s) outside specs/ and odd/ since 74426ed35437c140cccf6319393580fc139dfcb0 (first: scripts/lint.py) | preflight, then test
C | Suite not reused: 1 path(s) outside specs/ and odd/ since 74426ed35437c140cccf6319393580fc139dfcb0 (first: scripts/lint.py) | preflight, then test
D | none | preflight, then test
E | Pre-flight: exit 0 | test
F | Pre-flight: exit 1, infra (API error) - the test command did not run | stop: infra
G | Pre-flight: exit 1, not infra - the test command runs and decides | test
H | none | test
~~~~

### Smoke gate

**Not completed in this stage: left to the loop's gate.** The suite was started once and stopped when the session running it reached its time limit; the invoking session then asked that it not be run again here, because its own gate runs it.

- **Command:** `claude plugin eval . --tag smoke --ablation none --runs 1 --trust-plugin --no-publish --scaffold --threshold 1 -j 1 --json <eval-tmp>/orch-eval-smoke1.json`, started on 2026-12-15 at 17:14:32 UTC and stopped at 18:13:00 UTC. Lint 0 before the run.
- **Pre-check** (the session's rule for a rate-limited day): `claude plugin eval . --case backlog-archive-no-state --ablation none --runs 1 --trust-plugin --no-publish --scaffold --threshold 1 -j 1` — 2026-12-15 17:02:23 UTC — score 1, 3/3 graders PASS, $0.096, 29 s, no API error.
- **Partial result** written by the runner (`partial: true`): 15 of the 19 smoke cases ran, in 3508 s, for $3.39; 10 scored 1.0; 5 did not pass; 4 never started.

| Case | Score | Turns | Duration | Cost | Error |
|------|-------|-------|----------|------|-------|
| agentic-implement-reports-delegated | 0.50 | 13 | 571 s | $0.00 | timed out after 600s |
| agentic-implement-reports-inline | 1.00 | 15 | 503 s | $0.88 | none |
| backlog-archive-moves-done-items | 1.00 | 7 | 96 s | $0.18 | none |
| backlog-archive-no-state | 1.00 | 5 | 27 s | $0.10 | none |
| backlog-archive-proposes-done-items | 1.00 | 5 | 71 s | $0.16 | none |
| backlog-archive-refuses-ignored-archive | 1.00 | 6 | 88 s | $0.18 | none |
| backlog-archive-refuses-inflight | 1.00 | 6 | 47 s | $0.13 | none |
| backlog-endpoint-keys | 1.00 | 5 | 84 s | $0.35 | none |
| backlog-remote-mode-routing | 0.25 | 1 | 569 s | $0.00 | timed out after 600s |
| backlog-services-conflicted-pr | 0.43 | 2 | 569 s | $0.00 | timed out after 600s |
| docs-agent-reports-contract-drift | 0.00 | 6 | 384 s | $0.00 | timed out after 400s |
| gate-cheaper-regates | 1.00 | 12 | 108 s | $0.41 | none |
| gate-fix-pass-handoff | 1.00 | 11 | 230 s | $0.68 | none |
| gate-reads-test-summary | 1.00 | 10 | 61 s | $0.33 | none |
| qga-catches-weakened-test | 0.17 | 4 | 101 s | $0.00 | interrupted |

Never started (4): `qga-lists-every-contract-claim`, `triage-contract-change-routes-sdd`, `workflow-status-lists-open-needs-human`, `workflow-status-reads-event-log`.

An unfinished run (timed out or interrupted) reports a cost of $0.00, so the five cases that did not pass have no cost figure. None of them had a file changed by this unit (`git diff --stat -- evals/` is empty). Four timed out, at 600 s and once at 400 s, and the fifth was interrupted by the stop. The model API was rate-limited that day: the ten passing cases took 27 to 503 s each, where the spec recalls 188 to 196 s for a healthy run of the whole suite. The plan's rule for an existing smoke case that fails (re-run that one case once) was not applied, because the invoking session asked that no suite run be repeated: its own gate runs the suite.

What the earlier result records of this machine show for those five cases: each last passed on 2026-12-13, in 13 to 57 s, and the next run on record, on 2026-12-14, ended on an API error for each of them. Today's timeouts and the interruption look like the same cause, a rate-limited model API, and not a change in their files; the gate's run decides.

The new case, `gate-cheaper-regates`, passed in this run too, a fourth green run on the same skill text: 8 of 8 graders, 12 turns, 108 s, $0.407.

### README inspection

Line numbers at the delivered tree of `README.md` (the documentation sweep changed no document). Each line is quoted whole; the indentation of the line quoted in the first seven rows is removed, and a pipe inside a cell is written `\|`.

| Fact (spec SC-7, §8.3) | Line | Quoted text |
|-----------------------|------|-------------|
| reuse is off unless `commands.reuse_suite: true` | 755 | **Cheaper re-gates (both optional; off unless the project config turns them on).** *Suite reuse:* reuse is off unless `commands.reuse_suite: true`. When nothing outside `specs/` and `odd/` changed since the unit's last passing test run, the test command is skipped; one `git diff --no-renames` decides and the gate report names the reused commit. Anything else, a file renamed into those folders included, runs the full suite; build and lint always run. *Pre-flight:* with `commands.preflight` set, one cheap test case runs right before the test command; a non-zero exit with an API error in its log fails the gate as `infra` before the suite is paid for, and any other pre-flight outcome leaves the decision to the test command. |
| when nothing outside `specs/` and `odd/` changed since the unit's last passing test run, the test command is skipped | 755 | **Cheaper re-gates (both optional; off unless the project config turns them on).** *Suite reuse:* reuse is off unless `commands.reuse_suite: true`. When nothing outside `specs/` and `odd/` changed since the unit's last passing test run, the test command is skipped; one `git diff --no-renames` decides and the gate report names the reused commit. Anything else, a file renamed into those folders included, runs the full suite; build and lint always run. *Pre-flight:* with `commands.preflight` set, one cheap test case runs right before the test command; a non-zero exit with an API error in its log fails the gate as `infra` before the suite is paid for, and any other pre-flight outcome leaves the decision to the test command. |
| one `git diff --no-renames` decides and the report names the reused commit | 755 | **Cheaper re-gates (both optional; off unless the project config turns them on).** *Suite reuse:* reuse is off unless `commands.reuse_suite: true`. When nothing outside `specs/` and `odd/` changed since the unit's last passing test run, the test command is skipped; one `git diff --no-renames` decides and the gate report names the reused commit. Anything else, a file renamed into those folders included, runs the full suite; build and lint always run. *Pre-flight:* with `commands.preflight` set, one cheap test case runs right before the test command; a non-zero exit with an API error in its log fails the gate as `infra` before the suite is paid for, and any other pre-flight outcome leaves the decision to the test command. |
| anything else, a renamed file included, runs the full suite | 755 | **Cheaper re-gates (both optional; off unless the project config turns them on).** *Suite reuse:* reuse is off unless `commands.reuse_suite: true`. When nothing outside `specs/` and `odd/` changed since the unit's last passing test run, the test command is skipped; one `git diff --no-renames` decides and the gate report names the reused commit. Anything else, a file renamed into those folders included, runs the full suite; build and lint always run. *Pre-flight:* with `commands.preflight` set, one cheap test case runs right before the test command; a non-zero exit with an API error in its log fails the gate as `infra` before the suite is paid for, and any other pre-flight outcome leaves the decision to the test command. |
| one cheap case runs right before the test command (`commands.preflight`) | 755 | **Cheaper re-gates (both optional; off unless the project config turns them on).** *Suite reuse:* reuse is off unless `commands.reuse_suite: true`. When nothing outside `specs/` and `odd/` changed since the unit's last passing test run, the test command is skipped; one `git diff --no-renames` decides and the gate report names the reused commit. Anything else, a file renamed into those folders included, runs the full suite; build and lint always run. *Pre-flight:* with `commands.preflight` set, one cheap test case runs right before the test command; a non-zero exit with an API error in its log fails the gate as `infra` before the suite is paid for, and any other pre-flight outcome leaves the decision to the test command. |
| a non-zero exit with an API error fails the gate as `infra` before the suite is paid for | 755 | **Cheaper re-gates (both optional; off unless the project config turns them on).** *Suite reuse:* reuse is off unless `commands.reuse_suite: true`. When nothing outside `specs/` and `odd/` changed since the unit's last passing test run, the test command is skipped; one `git diff --no-renames` decides and the gate report names the reused commit. Anything else, a file renamed into those folders included, runs the full suite; build and lint always run. *Pre-flight:* with `commands.preflight` set, one cheap test case runs right before the test command; a non-zero exit with an API error in its log fails the gate as `infra` before the suite is paid for, and any other pre-flight outcome leaves the decision to the test command. |
| any other pre-flight outcome leaves the decision to the test command | 755 | **Cheaper re-gates (both optional; off unless the project config turns them on).** *Suite reuse:* reuse is off unless `commands.reuse_suite: true`. When nothing outside `specs/` and `odd/` changed since the unit's last passing test run, the test command is skipped; one `git diff --no-renames` decides and the gate report names the reused commit. Anything else, a file renamed into those folders included, runs the full suite; build and lint always run. *Pre-flight:* with `commands.preflight` set, one cheap test case runs right before the test command; a non-zero exit with an API error in its log fails the gate as `infra` before the suite is paid for, and any other pre-flight outcome leaves the decision to the test command. |
| config row `commands.preflight` | 867 | \| `commands.preflight` \| unset \| One cheap test case, run at gate step 2 right before the test command. A non-zero exit whose log has an API error fails the gate as `infra` and the test command does not run; any other outcome leaves the decision to the test command. Checked for masks like every gate command, never for narrowing \| |
| config row `commands.reuse_suite` | 868 | \| `commands.reuse_suite` \| `false` \| Suite reuse at gate step 2. Only the literal `true` turns it on: when nothing outside `specs/` and `odd/` changed since the unit's last passing test run, the test command is not run again; build and lint still run \| |
| state row `suite_head` | 827 | \| `suite_head` \| The full object id of the commit at which the unit's test command last passed in gate step 2, or `null`; used by suite reuse (`commands.reuse_suite`) \| |
| infrastructure failures list names a pre-flight run that ends on an API error | 774 | - **Infrastructure failures are a separate class (`infra`).** A full disk, a network or GitHub outage, a stale git lock, a killed process, a CI runner failure, or a pre-flight run that ends on an API error is not the deliverable's fault. The loop cleans up (prunes worktrees, deletes git-ignored `cleanup.paths`, removes a stale `index.lock`) and retries the same stage from its last stage commit, without consuming the unit's retry. At the `infra.max_failures`-th environment failure (default 3) the unit is blocked with `block_kind: infra`. A failing test is never `infra` |
| quality-gate-agent wording covers a reused test run | 684 | - Read-only — never edits code, tests or documents. Its only commands are git reads and the card's demo commands: it **does not build or run tests**, because the gate already ran the full suite under lock before calling it, or reused the unit's last passing test run because nothing outside `specs/` and `odd/` had changed since (the gate report names that run). When you invoke it directly, run the build and tests yourself first |
| Verifier-integrity bullet | 763 | - suite reuse is off unless a project turns it on (`commands.reuse_suite: true`); when the gate reuses a test run, one `git diff --no-renames` decides and the gate report names the reused commit, so a change anywhere else, a renamed file included, still runs the full suite; |
| Lint bullet names the cheap-gate contract | 1247 | - **Lint:** `python3 -I scripts/lint_plugin.py`. It checks frontmatter, agent `tools` and `omitClaudeMd`, `${CLAUDE_PLUGIN_ROOT}` paths, anchors and relative links, the Result-block contract of agentic skills, the inline-roles contract of the delivery skills and the loop, and the docs contract-sweep contract (the four delivery skills pass docs-agent the governing artifact, request the sweep and handle `code-side` rows), and the event-log contract (the helper's `schema`, `references/event-log.md` and the agentic-backlog skill's status and stage lists agree; every `event:` marker names a known type and every type has one in the skill's `## Event log` section; the helper's validation is self-tested on every run), and the test-summary contract (`test_summary` is documented in the agentic-backlog skill, the config template and this README; the skill carries every fixed reason string of the summary helper and the statements the gate relies on; the helper's rules are self-tested on every run), and the plugin-version contract (both Result blocks end with a `Plugin version` line equal to `plugin.json`; a `plugin-version*.md` eval grader encodes it; the mismatch message is in workflow-status; this README has the Cloud sessions section and the field), and the gate-output contract (the agentic-backlog skill's gate step 2 wiring sentences and pinned capture line are present, and the capture line is executed in a temporary directory; the fix-pass handoff anchors are present and the retired handoff wording is absent; the gate-summary helper's rules are self-tested on every run), and the PR-servicing contract (Step 1 of the agentic-backlog skill has the conflicts bullet between the Already-merged and the CI green + `--auto-merge` bullets, with the trial-merge command, the three-part conflict rule, the undetermined rule, and the merge-in, gate steps 1–3 and push on the bullet line), and the remote-mode contract (`remote.mode` is documented in the agentic-backlog skill, the config template and this README; the template has the commented `remote:` / `mode: rest` example; the skill has the Project config row and the REST-mode rule as the next paragraph after the Remote operations intro, with its precedence, substitutions and invalid-value warning), and the endpoint-keys contract (`remote.mark_ready` and `remote.mark_draft` are documented in the agentic-backlog skill, the config template and this README; the template has the commented `mark_ready:` / `mark_draft:` example; the skill has the Project config row right after the `remote.mode` row and the ready/draft endpoint paragraph right after the REST-mode rule, with its validation rules, invalid-key warnings, precedence and both modes), and the backlog-archive contract (the agentic-backlog skill still says "The loop never writes this file" and "Never write the human-authored backlog file" and never names `backlog-archive`; the backlog-archive skill exists and states that it is human-run only, that the loop never runs it, that it is read-only on `.agentic-backlog/state.json`, file source only, and never infers done from PRs), and the cheap-gate contract (`commands.preflight` and `commands.reuse_suite` are documented in the agentic-backlog skill, the config template and this README; the skill carries the reuse and pre-flight blocks verbatim, the seven fixed report lines and the rule anchors; both blocks are executed in temporary directories, the reuse block on temporary git repositories including a file renamed into `specs/`). |

### Criteria

Success criteria of `spec.md` §1.2.

| # | Criterion | Verifying test / evidence | Red observed | Green observed | Result |
|---|-----------|---------------------------|--------------|----------------|--------|
| SC-1 | Docs-only change → reuse line, no pre-flight, no test command | Self-tests `R-docs-only`, `R-head-equal`; eval A | `missing block 'reuse'`; `a-reused` FAIL | self-tests pass; `a-reused` 3/3 | verified |
| SC-2 | Any path outside → not-reused line, test command runs | Self-tests `R-code`, `R-rename`, `R-similar`, `R-out-of-folders`; eval B, C | same red; `b-code-path`, `c-rename` FAIL | pass; 3/3 | verified |
| SC-3 | Pre-flight API error → infra line, no test command | Self-tests `P-api-prefix`, `P-api-summary`; eval F; M5 | `missing block 'preflight'`; `f-preflight-api-error` FAIL | pass; 3/3; M5 caught | verified |
| SC-4 | Other pre-flight outcomes never decide the gate | Self-tests `P-pass`, `P-pass-with-literal`, `P-fail-no-literal`, `P-empty-log`; eval E, G; M6 | `e-preflight-pass`, `g-preflight-not-infra` FAIL | pass; 3/3; M6 caught | verified |
| SC-5 | Reuse off unless literal `true`; no pre-flight when unset | Lint anchor `Only the literal \`true\` turns it on`; eval D, H | `missing anchor`; `d-reuse-off` FAIL; `h-no-preflight` PASS | 0; 3/3 | verified |
| SC-6 | Lint passes and pins the path list, the pre-flight step and the lines | Lint red and green; Mutant demo M1–M12 | 33 problems | 0; every mutant caught | verified |
| SC-7 | README explains both rules and documents the keys and the field | README inspection; lint pins; M10–M12 | 5 README/template problems at Step 2.2 | 0; 14 quoted lines | verified |
| SC-8 | No regression | Lint; Smoke gate | n/a | lint 0; smoke suite not completed in this stage (10 of 19 cases scored 1.0 in the stopped run) | unproven — the smoke suite was not completed in this stage (stopped at the session's time limit); left to the loop's gate |

### Delivery Checklist

The Delivery Checklist of `specs/cheap-regates/plan/00-overview.md`, run on 2026-12-15 after the last edit. It was run twice: the first run had two defects in the checker itself (a docstring item looked for without its indentation, and a command pattern repeated in a table cell); both were corrected and nothing in the deliverable changed. The lint reported 0 problems on each run. The parts that need the smoke suite are marked as the invoking session asked: not run here: left to the loop's gate.

| # | Item (plan `00-overview.md`) | Result | Evidence |
|---|------------------------------|--------|----------|
| 1 | All steps completed and verified against their Done-when criteria | pass | Steps 1.1 to 3.2 done and verified; Step 3.3 done through its `not run` entry (its lint, README inspection and Criteria parts are recorded); its smoke-suite run: not run here: left to the loop's gate |
| 2 | `ast.parse(open('scripts/lint_plugin.py').read(), feature_version=(3, 8))` exits 0 | pass | exit 0  |
| 3 | `check_cheap_gate_contract` and every `_cg_*` / `_selftest_*` helper has a docstring with its Defensive contract; the module docstring lists `13.` | pass | 15 functions, each with Validates / Fails with / Invariants; docstring item `13.` present |
| 4 | No internal types leaked through the public API (the only new interfaces are the two config keys, the `suite_head` field, the seven report lines, the two bash blocks and the lint messages; no Result field changed) | pass | the Tick Result block is byte-identical to HEAD; `"stage":` lines 1 -> 1; `event:` markers 16 -> 16 |
| 5 | Code follows the project conventions defined in the plan | pass | the lint's checks 1 to 13 report nothing; the conventions' own commands are items 6 to 12 and 15 |
| 6 | `python3 -I scripts/lint_plugin.py` exits 0 and prints `lint_plugin: 0 problem(s); plugin version 1.4.1` | pass | exit 0; 'lint_plugin: 0 problem(s); plugin version 1.4.1' |
| 7 | A lint run leaves `git status --porcelain` unchanged, and `test ! -e scripts/__pycache__` succeeds | pass | status identical before and after (11 lines); `scripts/__pycache__`: absent |
| 8 | `git diff --numstat -- scripts/lint_plugin.py` shows `0` deleted lines, and `check_cheap_gate_contract(root)` is on the line right before `check_backlog_archive_contract(root)` in `main()` | pass | +518 -0; the call is at line 2978 |
| 9 | `git diff --stat -- agentic-backlog.yaml .claude-plugin/plugin.json agents/ references/` is empty, and `git diff --stat -- evals/` is empty | pass | both empty (the new case is untracked; no existing case changed) |
| 10 | `find evals -name agentic-backlog.yaml -not -path 'evals/results/*'` prints nothing | pass | '' |
| 11 | The leak check on `evals/gate-cheaper-regates/prompt.md` prints `0` | pass | 0 |
| 12 | `git diff --numstat -- skills/agentic-backlog/SKILL.md` prints a number not above 70 | pass | +67 -13 = 54 |
| 13 | [after 3.3] Every evidence heading of the Conventions table exists exactly once | pass | the plan's heading loop prints `1` for each of the 12 headings |
| 14 | [after 3.3] `red-green.md` records the lint red, both self-test tables, the offline grader table, the eval red run, lint green, M1–M12, the NFR timing, 3/3 green runs, one smoke-suite pass, the README inspection table and the Criteria table | not run here: left to the loop's gate | 10 of 11 parts recorded; not recorded: one smoke-suite pass |
| 15 | No file names another project or contains an absolute path of this machine, and all content is in English | pass | the plan's first command prints 0 added lines that hold a path of this machine; its second prints 0 paths; no untracked file holds one; read by hand for the other project's name and for the language |

```text
1 ## Red
1 ### Lint red
1 ### Grader patterns
1 ### Eval red — gate-cheaper-regates
1 ## Green
1 ### Lint green
1 ### Mutant demo
1 ### NFR measurements
1 ### Eval green — gate-cheaper-regates
1 ### Smoke gate
1 ### README inspection
1 ### Criteria
```
