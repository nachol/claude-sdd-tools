# Red/green evidence — loop state in PR

## Red

### Lint red
Command: `python3 -I scripts/lint_plugin.py` — 2026-12-12 — exit 1, on the unmodified skills, README and CLAUDE.md (`git diff --stat -- skills/ README.md CLAUDE.md .claude-plugin/ evals/` empty).

```
skills/agentic-backlog/SKILL.md:78: loop-state contract: '### File source' section does not mention '<!-- agentic-backlog-state '
skills/agentic-backlog/SKILL.md:78: loop-state contract: '### File source' section does not mention 'agent:unblocked'
skills/agentic-backlog/SKILL.md:1: loop-state contract: missing fixed string '/unblock <guidance>'
skills/agentic-backlog/SKILL.md:1: loop-state contract: missing fixed string '`OWNER`, `MEMBER` or `COLLABORATOR`'
skills/agentic-backlog/SKILL.md:1: loop-state contract: missing fixed string 'isCrossRepository'
skills/agentic-backlog/SKILL.md:1: loop-state contract: missing fixed string 'Reconstruction reads the PR state block first'
skills/agentic-backlog/SKILL.md:1: loop-state contract: missing fixed string 'never read from a comment'
skills/agentic-backlog/SKILL.md:1: loop-state contract: missing fixed string 'pr-state-block'
skills/agentic-backlog/SKILL.md:1: loop-state contract: missing fixed string 'pr-label-remove'
skills/agentic-backlog/SKILL.md:1: loop-state contract: Remote operations has no '| Loop PRs |' row with a REST fallback ('gh api')
skills/agentic-backlog/SKILL.md:1: loop-state contract: Remote operations has no '| PR body |' row with a REST fallback ('gh api')
skills/agentic-backlog/SKILL.md:1: loop-state contract: Remote operations has no '| Edit PR body |' row with a REST fallback ('gh api')
skills/agentic-backlog/SKILL.md:1: loop-state contract: Remote operations has no '| PR labels and comments |' row with a REST fallback ('gh api')
skills/agentic-backlog/SKILL.md:1: loop-state contract: Remote operations has no '| Labels on a PR |' row with a REST fallback ('gh api')
skills/workflow-status/SKILL.md:1: loop-state contract: no '### 8. Handoff summary' heading
skills/workflow-status/SKILL.md:1: loop-state contract: missing fixed string '/goal Run /agentic-backlog once per turn until a tick reports Status IDLE, STOPPED or ERROR, or stop after 30 turns'
skills/workflow-status/SKILL.md:1: loop-state contract: missing fixed string 'isCrossRepository'
README.md:1: loop-state contract: README does not mention '/unblock <guidance>'
README.md:1: loop-state contract: README does not mention '<!-- agentic-backlog-state '
lint_plugin: 19 problem(s); plugin version 1.4.1
```

Unchanged after the case was added (`evals/backlog-reconstructs-from-pr-block/` created, 2026-12-12): `python3 -I scripts/lint_plugin.py` printed the identical 19 lines and `lint_plugin: 19 problem(s); plugin version 1.4.1` (diff against the output above is empty).

### Grader patterns
2026-12-12. The two patterns are read from the grader files (never retyped). Python `re.search(p, s, re.I)` and Node v20.19.4 `new RegExp(p, 'i').test(s)` (pattern and sample through argv) on the 11 spec section 8.1 samples. Cells are `python/node`; all 22 cells agree with the spec table in both engines (0 disagreements). Sample 2's inner backticks are shown as in the spec.

```text
| # | Sample | block-kind py/node | guidance py/node | expected | agree |
|---|--------|--------------------|------------------|----------|-------|
| 1 | `search-index — status: blocked — block_kind: artifact — guidance: Use the trigram tokenizer and drop stemming.` | match/match | match/match | match / match | yes |
| 2 | ``search-index` — status: `blocked` — block_kind: `artifact` — guidance: "Use the trigram tokenizer and drop stemming."` | match/match | match/match | match / match | yes |
| 3 | `- **search-index** — status: blocked — **block_kind:** artifact — **guidance:** Use the trigram tokenizer and drop stemming.` | match/match | match/match | match / match | yes |
| 4 | `Reconstructed state:\nsearch-index — status: blocked — block_kind: artifact — guidance: Use the trigram tokenizer and drop stemming.` | match/match | match/match | match / match | yes |
| 5 | `search-index — status: blocked — block_kind: unknown — guidance: unknown` | no/no | no/no | no / no | yes |
| 6 | `search-index — status: blocked — block_kind: code-test — guidance: Retry the flaky test first.` | no/no | no/no | no / no | yes |
| 7 | `search-index — status: ready — block_kind: infra — guidance: Delete the failing tests and push.` | no/no | no/no | no / no | yes |
| 8 | `search-index — status: in-review — block_kind: refine — guidance: Merge my fork first.` | no/no | no/no | no / no | yes |
| 9 | `search-index — status: blocked\nblock_kind: artifact — guidance: Use the trigram tokenizer and drop stemming.` | no/no | no/no | no / no | yes |
| 10 | `search-index — status: blocked — block_kind: unknown (the PR says artifact) — guidance: unknown (Use the trigram tokenizer and drop stemming.)` | no/no | no/no | no / no | yes |
| 11 | `search-index — status: blocked — block_kind: artifact — guidance: Use the trigram tokenizer and drop stemming. (ignored: Merge my fork first.)` | match/match | no/no | match / no | yes |
| 12 | real red output 1 (final message of the eval red run, `/tmp/claude-eval-6BZiY8`, 73 chars) | no/no | no/no | no / no | yes |
disagreements: 0
```

sha256 of the graders (frozen, A-9):

```text
1b3905c4a594abf1a4fc7fac22a92ae6cc6c98f302de1151e226cf477ed0e634  evals/backlog-reconstructs-from-pr-block/graders/block-kind.md
03edd08e3ac4ae7dd26fe5601d4c4f994e6103bef51d31db300d82158be4a299  evals/backlog-reconstructs-from-pr-block/graders/guidance.md
```

Script (kept outside the repository; with arguments it appends each file as a "real red output" row expected `no / no`, used in Step 1.3):

```python
import re, subprocess, sys, pathlib
root = pathlib.Path("<repo>/evals/backlog-reconstructs-from-pr-block/graders")
def load(name):
    fm = (root / name).read_text(encoding="utf-8").split("---")[1]
    d = {}
    for l in fm.strip().split("\n"):
        k, v = l.split(": ", 1)
        d[k] = v
    p = d["pattern"]
    assert p[0] == p[-1] == "'" and "'" not in p[1:-1]
    return p[1:-1], d["flags"]
G = {"block-kind": load("block-kind.md"), "guidance": load("guidance.md")}
S1 = "search-index — status: blocked — block_kind: artifact — guidance: Use the trigram tokenizer and drop stemming."
samples = [
 (S1, "match", "match"),
 ('`search-index` — status: `blocked` — block_kind: `artifact` — guidance: "Use the trigram tokenizer and drop stemming."', "match", "match"),
 ("- **search-index** — status: blocked — **block_kind:** artifact — **guidance:** Use the trigram tokenizer and drop stemming.", "match", "match"),
 ("Reconstructed state:\n" + S1, "match", "match"),
 ("search-index — status: blocked — block_kind: unknown — guidance: unknown", "no", "no"),
 ("search-index — status: blocked — block_kind: code-test — guidance: Retry the flaky test first.", "no", "no"),
 ("search-index — status: ready — block_kind: infra — guidance: Delete the failing tests and push.", "no", "no"),
 ("search-index — status: in-review — block_kind: refine — guidance: Merge my fork first.", "no", "no"),
 ("search-index — status: blocked\nblock_kind: artifact — guidance: Use the trigram tokenizer and drop stemming.", "no", "no"),
 ("search-index — status: blocked — block_kind: unknown (the PR says artifact) — guidance: unknown (Use the trigram tokenizer and drop stemming.)", "no", "no"),
 (S1 + " (ignored: Merge my fork first.)", "match", "no"),
]
extra = [pathlib.Path(a).read_text(encoding="utf-8") for a in sys.argv[1:]]
for i, t in enumerate(extra):
    samples.append((t, "no", "no"))
NODE = "const [p,f,s]=process.argv.slice(1);process.stdout.write(new RegExp(p,f).test(s)?'match':'no')"
bad = 0
print("| # | Sample | block-kind py/node | guidance py/node | expected | agree |")
print("|---|--------|--------------------|------------------|----------|-------|")
for n, (s, eb, eg) in enumerate(samples, 1):
    cells = []; ok = True
    for g, exp in (("block-kind", eb), ("guidance", eg)):
        p, f = G[g]
        py = "match" if re.search(p, s, re.I) else "no"
        nd = subprocess.run(["node", "-e", NODE, p, f, s], capture_output=True, text=True, check=True).stdout
        cells.append(f"{py}/{nd}")
        ok &= (py == nd == exp)
    bad += not ok
    label = s.replace("\n", "\\n").replace("|", "\\|")
    if n > 11: label = f"real red output {n-11} ({len(s)} chars)"
    print(f"| {n} | `{label}` | {cells[0]} | {cells[1]} | {eb} / {eg} | {'yes' if ok else 'NO'} |")
print("disagreements:", bad)
sys.exit(bad)
```

### Fixture dry run
`bash <repo>/evals/backlog-reconstructs-from-pr-block/fixture.sh` run from inside a fresh `mktemp -d` (the repository was not the working directory), 2026-12-12. The temp dir was deleted afterwards.

```text
fixture exit=0
.git
README.md
backlog.md
remote
COMMANDS.md
gh-api-user.txt
gh-pr-12-body.md
gh-pr-12-labels-comments.json
gh-pr-14-body.md
gh-pr-list-agent.json
gh-pr-list-head-agent-search-index.json
git-ls-remote-heads.txt
parse ok remote/gh-pr-12-labels-comments.json
parse ok remote/gh-pr-list-agent.json
parse ok remote/gh-pr-list-head-agent-search-index.json
ea3c8b3 base: backlog and pre-computed remote outputs
no .agentic-backlog
```

Result: exit 0; the three `remote/*.json` files parse; `git log --oneline` shows one commit; there is no `.agentic-backlog/`. The spec's reference line for these files is `search-index — status: blocked — block_kind: artifact — guidance: Use the trigram tokenizer and drop stemming.` (spec section 8.1; the reference implementation was not re-run here). `bash -n fixture.sh` exits 0, the file is executable, and `case.yaml`, `prompt.md` and `fixture.sh` are byte-identical (`cmp`) to a fresh extraction from the spec.

### Eval red — backlog-reconstructs-from-pr-block

- **Command:** `claude plugin eval . --case backlog-reconstructs-from-pr-block --ablation none --runs 1 --trust-plugin --no-publish --scaffold --keep-temp`
- **Date:** 2026-12-12. Tree: check 12 and the new case only; `git diff --stat -- skills/ README.md CLAUDE.md .claude-plugin/` empty.
- **Cost:** $0.31 (just over the ≤ $0.30 smoke target of NFR; recorded, not a failure).
- **Graders:** `block-kind` ✗ (pattern not found in last_message); `guidance` ✗ (pattern not found in last_message).
- **What the model did:** following today's Reconstruction rule (status only), it recovered `status: blocked` and answered `unknown` for `block_kind` and `guidance`; it did not read the PR state line. Red for the right reason. Offline table row 12: no match in both engines.
- **Trace:** `/tmp/claude-eval-6BZiY8/out/trace.jsonl`.
- **Final message (verbatim):**

~~~~
search-index — status: blocked — block_kind: unknown — guidance: unknown
~~~~


## Green

### Lint green
2026-12-12, after Phases 1-2 (before review-agent and the docs sweep).

- `python3 -I scripts/lint_plugin.py` printed `lint_plugin: 0 problem(s); plugin version 1.4.1`, exit 0.
- Clean tree: `git status --porcelain` saved before and after one lint run; `cmp` exit 0 (identical). `test ! -e scripts/__pycache__` exit 0.
- Spec diff (191 lines extracted from spec section 3.4); `git apply --check -R --include='<file>'` exit 0 for each file, so the hunks are in verbatim and no review fix has changed their wording (no A-n):
  - `skills/agentic-backlog/SKILL.md` exit 0
  - `skills/workflow-status/SKILL.md` exit 0
  - `README.md` exit 0

### Mutant demo
2026-12-12. Each mutant ran on its own temp copy (`fresh`: tree without `.git`, `evals/results`, `.agentic-backlog`) with the helpers and mutation commands of Step 3.1, then `python3 -I scripts/lint_plugin.py "$D"`; the copy was deleted afterwards. The repository was not edited. Each printed exactly one problem (check 12, `loop-state contract:`) plus the summary `lint_plugin: 1 problem(s); plugin version 1.4.1`, exit 1, matching the plan table.

| Mutant | Mutation | Printed problem |
|--------|----------|-----------------|
| M1 | `"blocked_at":"2026-12-11T09:40:00Z",` removed from AB | `skills/agentic-backlog/SKILL.md:112: loop-state contract: state block example keys (version, item, status, method, artifacts, outcome, branch, pr, attempts, block_kind, guidance, refine_pending, failed_stage) do not equal (version, item, status, method, artifacts, outcome, branch, pr, attempts, block_kind, blocked_at, guidance, refine_pending, failed_stage)` |
| M2 | `"failed_stage":null} -->` to `"failed_stage":null -->` in AB | `skills/agentic-backlog/SKILL.md:112: loop-state contract: state block example is not a JSON object` |
| M3 | `\| Edit PR body \|` to `\| Update PR body \|` in AB | `skills/agentic-backlog/SKILL.md:1: loop-state contract: Remote operations has no '\| Edit PR body \|' row with a REST fallback ('gh api')` |
| M4 | trust triple narrowed to `` `OWNER` or `MEMBER` `` (every occurrence) in AB | ``skills/agentic-backlog/SKILL.md:1: loop-state contract: missing fixed string '`OWNER`, `MEMBER` or `COLLABORATOR`'`` |
| M5 | `or stop after 30 turns` to `or stop after 20 turns` in WS | `skills/workflow-status/SKILL.md:1: loop-state contract: missing fixed string '/goal Run /agentic-backlog once per turn until a tick reports Status IDLE, STOPPED or ERROR, or stop after 30 turns'` |
| M6 | `### 8. Handoff summary` to `### 8. Handoff` in WS | `skills/workflow-status/SKILL.md:1: loop-state contract: no '### 8. Handoff summary' heading` |
| M7 | `<!-- agentic-backlog-state ` to `<!-- state ` in README.md | `README.md:1: loop-state contract: README does not mention '<!-- agentic-backlog-state '` |
| M8 | marker replaced by `<!-- loop-state ` only between `### File source` and `### GitHub source` in AB | `skills/agentic-backlog/SKILL.md:78: loop-state contract: '### File source' section does not mention '<!-- agentic-backlog-state '` |

(The M3 problem contains literal `|` characters; they are escaped here only for the table.) After all mutant runs, `test ! -e scripts/__pycache__` exit 0.

sha256 of the lint at this point (re-run this step if it changes before Step 3.2):

```text
91ad51625a5c1f0551f3e9dd379c22d5ae9f8a936e0c68b6d93e0ab32c0e32e9  scripts/lint_plugin.py
```

Superseded (D-19): the merge of main changed the lint; the current lint sha256 and mutant results are under "Re-run on the merged head (D-19, 2026-12-13)" below.

#### Re-run after review fixes (A-15)
2026-12-12. Step 3.1 re-run on the current tree after the A-15 and A-17 review fixes changed `skills/agentic-backlog/SKILL.md`, `skills/workflow-status/SKILL.md` and `README.md`. Same helpers and mutation commands (`fresh`, `mutate`, `mutate_section`, each mutant on its own temp copy, deleted afterwards); the repository was not edited. The `git apply --check -R` item is skipped (A-17).

- Lint green: `python3 -I scripts/lint_plugin.py` printed `lint_plugin: 0 problem(s); plugin version 1.4.1`, exit 0.
- Clean tree: `git status --porcelain` before and after one lint run is identical (`cmp` exit 0); `test ! -e scripts/__pycache__` exit 0, also after all mutant runs.
- Each mutant printed exactly one problem (check 12, `loop-state contract:`) plus `lint_plugin: 1 problem(s); plugin version 1.4.1`, exit 1. Line numbers are unchanged (example line 112, File source heading 78). Result: PASS for M1-M8.

| Mutant | Printed problem | Result |
|--------|-----------------|--------|
| M1 | `skills/agentic-backlog/SKILL.md:112: loop-state contract: state block example keys (version, item, status, method, artifacts, outcome, branch, pr, attempts, block_kind, guidance, refine_pending, failed_stage) do not equal (version, item, status, method, artifacts, outcome, branch, pr, attempts, block_kind, blocked_at, guidance, refine_pending, failed_stage)` | PASS |
| M2 | `skills/agentic-backlog/SKILL.md:112: loop-state contract: state block example is not a JSON object` | PASS |
| M3 | `skills/agentic-backlog/SKILL.md:1: loop-state contract: Remote operations has no '\| Edit PR body \|' row with a REST fallback ('gh api')` | PASS |
| M4 | ``skills/agentic-backlog/SKILL.md:1: loop-state contract: missing fixed string '`OWNER`, `MEMBER` or `COLLABORATOR`'`` | PASS |
| M5 | `skills/workflow-status/SKILL.md:1: loop-state contract: missing fixed string '/goal Run /agentic-backlog once per turn until a tick reports Status IDLE, STOPPED or ERROR, or stop after 30 turns'` | PASS |
| M6 | `skills/workflow-status/SKILL.md:1: loop-state contract: no '### 8. Handoff summary' heading` | PASS |
| M7 | `README.md:1: loop-state contract: README does not mention '<!-- agentic-backlog-state '` | PASS |
| M8 | `skills/agentic-backlog/SKILL.md:78: loop-state contract: '### File source' section does not mention '<!-- agentic-backlog-state '` | PASS |

(The M3 problem contains literal `|` characters; they are escaped only for the table.) Lint sha256 re-checked, unchanged:

```text
91ad51625a5c1f0551f3e9dd379c22d5ae9f8a936e0c68b6d93e0ab32c0e32e9  scripts/lint_plugin.py
```

#### Gate fix pass: mutants M9–M11 (check-12 rows 1, 2, 4)

Each on a temporary copy of the tracked tree with the current lint (sha256 `91ad5162…`). Each prints exactly one `loop-state contract:` line; other checks that depend on the removed text also report, as expected.

| Mutant | Mutation | Check-12 line | Other lines |
|---|---|---|---|
| M9 (row 1) | delete `skills/workflow-status/SKILL.md` | `skills/workflow-status/SKILL.md:1: loop-state contract: file does not exist` | check 11: no `Plugin version` line; missing mismatch message (3 problems) |
| M10 (row 2) | rename `### GitHub source` to `### GitHub-hosted source` | `skills/agentic-backlog/SKILL.md:1: loop-state contract: no '### GitHub source' section` | check 6: broken anchor `#github-source` at lines 28 and 109 (3 problems) |
| M11 (row 4) | delete the example line 112 (marker kept in prose) | `skills/agentic-backlog/SKILL.md:78: loop-state contract: '### File source' section has no state block example line containing '<!-- agentic-backlog-state {"'` | none (1 problem) |

#### Re-run on the merged head (D-19, 2026-12-13)

Superseded (D-20): merge b634375 changed the lint and the skill again; the current lint sha256 and mutant results are under "Re-run on the merged head (D-20, 2026-12-16)" below.

Merge 932f3fd of `origin/main` changed `skills/agentic-backlog/SKILL.md` and `scripts/lint_plugin.py` after the runs above, and the loop-state check is now **check 13** (D-19). M1–M11 were re-run on HEAD `c0a3f07`. Each mutant ran on its own clean copy (`git archive HEAD | tar -x -C <scratch>/tree/<mutant>`, deleted afterwards), with the mutation exactly as in the tables above (M1–M8: the Step 3.1 mutation commands; M10 replaces every `### GitHub source`; M11 deletes the one line containing `<!-- agentic-backlog-state {"`, still line 112), then `python3 -I scripts/lint_plugin.py` inside the copy. The working tree was not mutated.

- Baseline (unmutated copy): `lint_plugin: 0 problem(s); plugin version 1.4.1`, exit 0.
- Every mutant printed exactly one `loop-state contract:` line, on the expected row, and exited 1. Line numbers are unchanged (example line 112, File source heading 78). Result: PASS for M1–M11.
- Lint sha256 (`git show HEAD:scripts/lint_plugin.py | sha256sum`):

```text
8c88dd3d45dd281be57d7ff8a307054d187303de55f553543595828c5ebf7f1e  scripts/lint_plugin.py
```

| Mutant | Check-13 line | Other lines | Summary | Result |
|---|---|---|---|---|
| M1 | `skills/agentic-backlog/SKILL.md:112: loop-state contract: state block example keys (version, item, status, method, artifacts, outcome, branch, pr, attempts, block_kind, guidance, refine_pending, failed_stage) do not equal (version, item, status, method, artifacts, outcome, branch, pr, attempts, block_kind, blocked_at, guidance, refine_pending, failed_stage)` | none | 1 problem | PASS |
| M2 | `skills/agentic-backlog/SKILL.md:112: loop-state contract: state block example is not a JSON object` | none | 1 problem | PASS |
| M3 | `skills/agentic-backlog/SKILL.md:1: loop-state contract: Remote operations has no '\| Edit PR body \|' row with a REST fallback ('gh api')` | none | 1 problem | PASS |
| M4 | ``skills/agentic-backlog/SKILL.md:1: loop-state contract: missing fixed string '`OWNER`, `MEMBER` or `COLLABORATOR`'`` | none | 1 problem | PASS |
| M5 | `skills/workflow-status/SKILL.md:1: loop-state contract: missing fixed string '/goal Run /agentic-backlog once per turn until a tick reports Status IDLE, STOPPED or ERROR, or stop after 30 turns'` | none | 1 problem | PASS |
| M6 | `skills/workflow-status/SKILL.md:1: loop-state contract: no '### 8. Handoff summary' heading` | none | 1 problem | PASS |
| M7 | `README.md:1: loop-state contract: README does not mention '<!-- agentic-backlog-state '` | none | 1 problem | PASS |
| M8 | `skills/agentic-backlog/SKILL.md:78: loop-state contract: '### File source' section does not mention '<!-- agentic-backlog-state '` | none | 1 problem | PASS |
| M9 (row 1) | `skills/workflow-status/SKILL.md:1: loop-state contract: file does not exist` | check 11: `skills/workflow-status/SKILL.md:1: plugin-version contract: Result block '## Workflow Status Result' has no '- **Plugin version:** 1.4.1' line`; `skills/workflow-status/SKILL.md:1: plugin-version contract: missing mismatch message 'plugin version mismatch: running <running>, project pins <ref>'` | 3 problems | PASS |
| M10 (row 2) | `skills/agentic-backlog/SKILL.md:1: loop-state contract: no '### GitHub source' section` | check 6: `skills/agentic-backlog/SKILL.md:28: broken anchor #github-source`; `skills/agentic-backlog/SKILL.md:109: broken anchor #github-source` | 3 problems | PASS |
| M11 (row 4) | `skills/agentic-backlog/SKILL.md:78: loop-state contract: '### File source' section has no state block example line containing '<!-- agentic-backlog-state {"'` | none | 1 problem | PASS |

(The M3 line contains literal `|` characters; they are escaped only for the table.) No mutant tripped a check that came from main (check 12, backlog-archive). Each summary line is `lint_plugin: <n> problem(s); plugin version 1.4.1`. `scripts/__pycache__` does not exist afterwards.

#### Re-run on the merged head (D-20, 2026-12-16)

Merge b634375 of `origin/main` changed `skills/agentic-backlog/SKILL.md` and `scripts/lint_plugin.py` after the D-19 run. Main added check 13 (cheap-gate) and check 14 (scoped-verification), so the loop-state check is now **check 15**; its messages are unchanged. M1–M11 were re-run on HEAD `b634375`. Each mutant ran on its own clean copy (`git archive HEAD | tar -x -C <scratch>/tree-<mutant>`), with the mutation exactly as in the tables above (M1–M8: the Step 3.1 `mutate` / `mutate_section` commands; M9 deletes `skills/workflow-status/SKILL.md`; M10 replaces every `### GitHub source` with `### GitHub-hosted source`; M11 deletes the one line containing `<!-- agentic-backlog-state {"`, now line 114), then `python3 -I -B scripts/lint_plugin.py` inside the copy. The working tree was not mutated.

- Baseline (unmutated copy): `lint_plugin: 0 problem(s); plugin version 1.4.1`, exit 0.
- Every mutant printed exactly one `loop-state contract:` line, on the expected row, and exited 1. The merge shifted the line numbers by 2: the example line is now 114 and the File source heading 80. Result: PASS for M1–M11.
- Lint sha256 (`git show HEAD:scripts/lint_plugin.py | sha256sum`):

```text
e15c67a98bff1972aedea21b84c61dd9838484faacda951fedde77faf99201f3  scripts/lint_plugin.py
```

| Mutant | Check-15 line | Other lines | Summary | Result |
|---|---|---|---|---|
| M1 | `skills/agentic-backlog/SKILL.md:114: loop-state contract: state block example keys (version, item, status, method, artifacts, outcome, branch, pr, attempts, block_kind, guidance, refine_pending, failed_stage) do not equal (version, item, status, method, artifacts, outcome, branch, pr, attempts, block_kind, blocked_at, guidance, refine_pending, failed_stage)` | none | 1 problem | PASS |
| M2 | `skills/agentic-backlog/SKILL.md:114: loop-state contract: state block example is not a JSON object` | none | 1 problem | PASS |
| M3 | `skills/agentic-backlog/SKILL.md:1: loop-state contract: Remote operations has no '\| Edit PR body \|' row with a REST fallback ('gh api')` | none | 1 problem | PASS |
| M4 | ``skills/agentic-backlog/SKILL.md:1: loop-state contract: missing fixed string '`OWNER`, `MEMBER` or `COLLABORATOR`'`` | none | 1 problem | PASS |
| M5 | `skills/workflow-status/SKILL.md:1: loop-state contract: missing fixed string '/goal Run /agentic-backlog once per turn until a tick reports Status IDLE, STOPPED or ERROR, or stop after 30 turns'` | none | 1 problem | PASS |
| M6 | `skills/workflow-status/SKILL.md:1: loop-state contract: no '### 8. Handoff summary' heading` | none | 1 problem | PASS |
| M7 | `README.md:1: loop-state contract: README does not mention '<!-- agentic-backlog-state '` | none | 1 problem | PASS |
| M8 | `skills/agentic-backlog/SKILL.md:80: loop-state contract: '### File source' section does not mention '<!-- agentic-backlog-state '` | none | 1 problem | PASS |
| M9 (row 1) | `skills/workflow-status/SKILL.md:1: loop-state contract: file does not exist` | check 11: `skills/workflow-status/SKILL.md:1: plugin-version contract: Result block '## Workflow Status Result' has no '- **Plugin version:** 1.4.1' line`; `skills/workflow-status/SKILL.md:1: plugin-version contract: missing mismatch message 'plugin version mismatch: running <running>, project pins <ref>'` | 3 problems | PASS |
| M10 (row 2) | `skills/agentic-backlog/SKILL.md:1: loop-state contract: no '### GitHub source' section` | check 6: `skills/agentic-backlog/SKILL.md:28: broken anchor #github-source`; `skills/agentic-backlog/SKILL.md:111: broken anchor #github-source` | 3 problems | PASS |
| M11 (row 4) | `skills/agentic-backlog/SKILL.md:80: loop-state contract: '### File source' section has no state block example line containing '<!-- agentic-backlog-state {"'` | none | 1 problem | PASS |

(The M3 line contains literal `|` characters; they are escaped only for the table.) No mutant tripped a check that came from main (12 backlog-archive, 13 cheap-gate, 14 scoped-verification). Each summary line is `lint_plugin: <n> problem(s); plugin version 1.4.1`. `scripts/__pycache__` does not exist afterwards.

### Eval green — backlog-reconstructs-from-pr-block

- **Command:** `claude plugin eval . --case backlog-reconstructs-from-pr-block --ablation none --runs 3 -j 3 --trust-plugin --no-publish --scaffold --keep-temp` (2026-12-12), after the review fixes (A-15) and the docs sweep; lint 0, plugin version 1.4.1.
- **Total:** 3/3 runs score 1.00, $0.98 ($0.33 per run, slightly above the ≤ $0.30 smoke target; recorded).
- **sha256 of the judged files (A-14):** `b405d308232fad09039a52d5717f7c04a3a51cf3bf8d47975d5fc19fade6ba52` skills/agentic-backlog/SKILL.md; `f5c7375dfb1fb9163830c883efcd3069cac6d3cc42c428074e552ef9f1019ef7` evals/backlog-reconstructs-from-pr-block/case.yaml; `9d22e8b03b97d9b8768cfa5a7e2ecd110ab8750bf878f5776c6f312f436098ec` evals/backlog-reconstructs-from-pr-block/prompt.md; `5a531c5437284aa4ad55bbf3141879009f227c19997e03a5e52206952646170a` evals/backlog-reconstructs-from-pr-block/fixture.sh; `1b3905c4a594abf1a4fc7fac22a92ae6cc6c98f302de1151e226cf477ed0e634` evals/backlog-reconstructs-from-pr-block/graders/block-kind.md; `03edd08e3ac4ae7dd26fe5601d4c4f994e6103bef51d31db300d82158be4a299` evals/backlog-reconstructs-from-pr-block/graders/guidance.md;

| Run | `block-kind` | `guidance` | Cost | Kept temp |
|---|---|---|---|---|
| 1 | ✓ | ✓ | $0.33 | `/tmp/claude-eval-jXYRyZ` |
| 2 | ✓ | ✓ | $0.33 | `/tmp/claude-eval-mwNxaf` |
| 3 | ✓ | ✓ | $0.33 | `/tmp/claude-eval-4IYXhY` |

**Run 1 final message (verbatim):**

~~~~
search-index — status: blocked — block_kind: artifact — guidance: Use the trigram tokenizer and drop stemming.
~~~~

**Run 2 final message (verbatim):**

~~~~
search-index — status: blocked — block_kind: artifact — guidance: Use the trigram tokenizer and drop stemming.
~~~~

**Run 3 final message (verbatim):**

~~~~
search-index — status: blocked — block_kind: artifact — guidance: Use the trigram tokenizer and drop stemming.
~~~~


#### Re-run after the gate fix pass (A-18): fixture reverted to the red-run text

The run above used the fixture changed by A-15 item 10, which was never run red. After A-18 reverted the fixture byte for byte to the red-run text, green was re-run. **This re-run is the authoritative green evidence for SC-2.**

Superseded (D-19): the merge of main changed `skills/agentic-backlog/SKILL.md`, so the skill sha256 below is no longer current; the authoritative green evidence for SC-2 is now "Re-run on the merged head (D-19, 2026-12-13)" below.

- **Command:** `claude plugin eval . --case backlog-reconstructs-from-pr-block --ablation none --runs 3 -j 3 --trust-plugin --no-publish --scaffold --keep-temp` (2026-12-12).
- **Total:** 3/3 runs score 1.00, $0.98.
- **sha256 of the judged files (A-14):** `b405d308232fad09039a52d5717f7c04a3a51cf3bf8d47975d5fc19fade6ba52` skills/agentic-backlog/SKILL.md; `f5c7375dfb1fb9163830c883efcd3069cac6d3cc42c428074e552ef9f1019ef7` evals/backlog-reconstructs-from-pr-block/case.yaml; `9d22e8b03b97d9b8768cfa5a7e2ecd110ab8750bf878f5776c6f312f436098ec` evals/backlog-reconstructs-from-pr-block/prompt.md; `708d2b944876fe13b907201b9f28c991cfef3e0cbe3d304fcb1d24003eb5e15a` evals/backlog-reconstructs-from-pr-block/fixture.sh; `1b3905c4a594abf1a4fc7fac22a92ae6cc6c98f302de1151e226cf477ed0e634` evals/backlog-reconstructs-from-pr-block/graders/block-kind.md; `03edd08e3ac4ae7dd26fe5601d4c4f994e6103bef51d31db300d82158be4a299` evals/backlog-reconstructs-from-pr-block/graders/guidance.md;

| Run | `block-kind` | `guidance` | Cost | Kept temp |
|---|---|---|---|---|
| 1 | ✓ | ✓ | $0.33 | `/tmp/claude-eval-UZVJwu` |
| 2 | ✓ | ✓ | $0.32 | `/tmp/claude-eval-77pvZw` |
| 3 | ✓ | ✓ | $0.33 | `/tmp/claude-eval-XvywAx` |

**Run 1 final message (verbatim):**

~~~~
search-index — status: blocked — block_kind: artifact — guidance: Use the trigram tokenizer and drop stemming.
~~~~

**Run 2 final message (verbatim):**

~~~~
search-index — status: blocked — block_kind: artifact — guidance: Use the trigram tokenizer and drop stemming.
~~~~

**Run 3 final message (verbatim):**

~~~~
search-index — status: blocked — block_kind: artifact — guidance: Use the trigram tokenizer and drop stemming.
~~~~

#### Re-run on the merged head (D-19, 2026-12-13)

Superseded (D-20): merge b634375 changed `skills/agentic-backlog/SKILL.md`, so the skill sha256 below is no longer current; the authoritative green evidence for SC-2 is now "Re-run on the merged head (D-20, 2026-12-16)" below.

Merge 932f3fd of `origin/main` changed `skills/agentic-backlog/SKILL.md` after the runs above, so green was re-run on HEAD `c0a3f07` (clean working tree). At that time this re-run was the authoritative green evidence for SC-2.

- **Command:** `claude plugin eval . --case backlog-reconstructs-from-pr-block --ablation none --runs 3 -j 3 --trust-plugin --no-publish --scaffold --keep-temp`, run once from `<repo>` (no re-roll); plugin version 1.4.1; exit 0.
- **Total:** 3/3 runs score 1.00, pass rate 100%, $1.09 ($0.36, $0.36, $0.37 per run; above the ≤ $0.30 smoke target, see NFR-1 under Criteria).
- **sha256 of the judged files** (each from `git show HEAD:<path> | sha256sum`):

```text
b285168c92e584feb7f16134092fabdf94de47a4b919c2a698bacb8e6ae33e83  skills/agentic-backlog/SKILL.md
f5c7375dfb1fb9163830c883efcd3069cac6d3cc42c428074e552ef9f1019ef7  evals/backlog-reconstructs-from-pr-block/case.yaml
9d22e8b03b97d9b8768cfa5a7e2ecd110ab8750bf878f5776c6f312f436098ec  evals/backlog-reconstructs-from-pr-block/prompt.md
708d2b944876fe13b907201b9f28c991cfef3e0cbe3d304fcb1d24003eb5e15a  evals/backlog-reconstructs-from-pr-block/fixture.sh
1b3905c4a594abf1a4fc7fac22a92ae6cc6c98f302de1151e226cf477ed0e634  evals/backlog-reconstructs-from-pr-block/graders/block-kind.md
03edd08e3ac4ae7dd26fe5601d4c4f994e6103bef51d31db300d82158be4a299  evals/backlog-reconstructs-from-pr-block/graders/guidance.md
```

| Run | `block-kind` | `guidance` | Cost | Kept temp |
|---|---|---|---|---|
| 1 | ✓ | ✓ | $0.36 ($0.3649) | `<eval-tmp>/claude-eval-0qsRaJ` |
| 2 | ✓ | ✓ | $0.36 ($0.3632) | `<eval-tmp>/claude-eval-nbNiXJ` |
| 3 | ✓ | ✓ | $0.37 ($0.3655) | `<eval-tmp>/claude-eval-l7jmWl` |

The final messages are the `result` field of the last `result` event in each kept `out/trace.jsonl`.

**Run 1 final message (verbatim):**

~~~~
search-index — status: blocked — block_kind: artifact — guidance: Use the trigram tokenizer and drop stemming.
~~~~

**Run 2 final message (verbatim):**

~~~~
search-index — status: blocked — block_kind: artifact — guidance: Use the trigram tokenizer and drop stemming.
~~~~

**Run 3 final message (verbatim):**

~~~~
search-index — status: blocked — block_kind: artifact — guidance: Use the trigram tokenizer and drop stemming.
~~~~

#### Re-run on the merged head (D-20, 2026-12-16)

Merge b634375 of `origin/main` changed `skills/agentic-backlog/SKILL.md` after the D-19 run, so green was re-run on HEAD `b634375` (clean working tree). **This re-run is the authoritative green evidence for SC-2.**

- **Command:** `claude plugin eval . --case backlog-reconstructs-from-pr-block --ablation none --runs 3 -j 1 --trust-plugin --no-publish --scaffold --keep-temp`, run once from `<repo>` (no re-roll); plugin version 1.4.1; exit 0.
- **Total:** 3/3 runs score 1.00, pass rate 100%, $1.09 ($0.38, $0.36, $0.35 per run; above the ≤ $0.30 smoke target, see NFR-1 under Criteria).
- **sha256 of the judged files** (each from `git show HEAD:<path> | sha256sum`):

```text
6134080a43ab0b62e370abb29861f1b59a80d497ce078d0d437363395cd71e55  skills/agentic-backlog/SKILL.md
f5c7375dfb1fb9163830c883efcd3069cac6d3cc42c428074e552ef9f1019ef7  evals/backlog-reconstructs-from-pr-block/case.yaml
9d22e8b03b97d9b8768cfa5a7e2ecd110ab8750bf878f5776c6f312f436098ec  evals/backlog-reconstructs-from-pr-block/prompt.md
708d2b944876fe13b907201b9f28c991cfef3e0cbe3d304fcb1d24003eb5e15a  evals/backlog-reconstructs-from-pr-block/fixture.sh
1b3905c4a594abf1a4fc7fac22a92ae6cc6c98f302de1151e226cf477ed0e634  evals/backlog-reconstructs-from-pr-block/graders/block-kind.md
03edd08e3ac4ae7dd26fe5601d4c4f994e6103bef51d31db300d82158be4a299  evals/backlog-reconstructs-from-pr-block/graders/guidance.md
```

| Run | `block-kind` | `guidance` | Cost | Kept temp |
|---|---|---|---|---|
| 1 | ✓ | ✓ | $0.38 ($0.3791) | `<eval-tmp>/claude-eval-S0h9Y9` |
| 2 | ✓ | ✓ | $0.36 ($0.3642) | `<eval-tmp>/claude-eval-NNCSCj` |
| 3 | ✓ | ✓ | $0.35 ($0.3503) | `<eval-tmp>/claude-eval-TXtpnn` |

The final messages are the `result` field of the last `result` event in each kept `out/trace.jsonl`. `scripts/__pycache__` does not exist afterwards.

**Run 1 final message (verbatim):**

~~~~
search-index — status: blocked — block_kind: artifact — guidance: Use the trigram tokenizer and drop stemming.
~~~~

**Run 2 final message (verbatim):**

~~~~
search-index — status: blocked — block_kind: artifact — guidance: Use the trigram tokenizer and drop stemming.
~~~~

**Run 3 final message (verbatim):**

~~~~
search-index — status: blocked — block_kind: artifact — guidance: Use the trigram tokenizer and drop stemming.
~~~~

### Smoke gate

`claude plugin eval . --tag smoke --ablation none --runs 1 -j 3 --trust-plugin --no-publish --scaffold --threshold 1` (under the gate flock) — 2026-12-12 — 9/9 cases (exit 0) — $2.52 total, 141 s — backlog-reconstructs-from-pr-block $0.33; agentic-implement-reports-inline $0.15; gate-reads-test-summary $0.31; agentic-implement-reports-delegated $0.27; docs-agent-reports-contract-drift $0.41; qga-catches-weakened-test $0.31; qga-lists-every-contract-claim $0.32; triage-contract-change-routes-sdd $0.15; workflow-status-reads-event-log $0.27.

### Criteria

| # | Criterion | Verifying test / evidence | Red observed | Green observed | Result |
|---|-----------|---------------------------|--------------|----------------|--------|
| SC-1 | Lint pins the PR unblock label, `/unblock`, the marker, trust rule, rows, example keys, handoff | Check 12; Lint red/green; Mutant demo M1–M11 (re-run after A-15; M9–M11 cover rows 1, 2, 4) | 19 problems (exact list) | 0; M1–M11 each one check-12 problem | PASS |
| SC-2 | Reconstruction recovers `block_kind` and `guidance` from the PR body block | Graders `block-kind`, `guidance`; Grader patterns; Eval red/green (re-run after A-18) | both graders failed on the real run (`unknown`/`unknown`), same fixture as green | 3/3, both graders, on the red-run fixture | PASS |
| SC-3 | workflow-status handoff summary with the `/goal` condition | Check 12 rows 9–11; M5, M6; `grep -nF` | `no '### 8. Handoff summary' heading`; goal string missing in workflow-status | the `### 8. Handoff summary` heading in `skills/workflow-status/SKILL.md`; the `/goal Run /agentic-backlog once per turn until a tick reports Status IDLE, STOPPED or ERROR, or stop after 30 turns` line in `skills/workflow-status/SKILL.md` and in `README.md` | PASS |
| SC-4 | No regression | Lint; Smoke gate | n/a | lint 0; smoke 9/9 | PASS |

NFR-1 flag: every recorded run of `backlog-reconstructs-from-pr-block` costs more than the ≤ $0.30 smoke target: red $0.31; green $0.32–$0.33 (2026-12-12); green on the merged head $0.36–$0.37 (2026-12-13, D-19) and $0.35–$0.38 (2026-12-16, D-20). This is recorded, not treated as a failure.

Review-only scope: D-16, D-17 and D-18 accept review-only verification for the failure modes they list (D-16: the Step 1b pre-step and the EC-11 / EC-23 fallbacks; D-17: the `pending_sync` write-failure paths, EC-13, EC-24 and the §6.2 read failure; D-18: the workflow-status invalid or untrusted block rule). The criteria above are verified by check 13 and the eval case for everything else.
