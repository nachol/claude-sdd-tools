# Phase 1 — Red: lint check 12 and the new eval case (Sequential)

This phase writes the acceptance tests and watches them fail on the unmodified tree. In this phase, `skills/*/SKILL.md`, `README.md`, `CLAUDE.md` and `.claude-plugin/plugin.json` MUST NOT change. The lint exits 1 at the end of this phase **by design**, with exactly 19 `loop-state contract:` problems. Conventions, assumptions (A-n), the trajectory and the eval commands are in `00-overview.md`.

---

## Step 1.1 — Add check 12 (`check_loop_state_contract`) and observe the 19-problem red list

**Goal:** The lint enforces the loop-state contract (SC-1, SC-3) and reports exactly the spec §8.1 red list on the unmodified tree.

**File(s):** `scripts/lint_plugin.py` (modify, additive), `specs/loop-state-in-pr/red-green.md` (create)

**Types/Signatures:**

```python
# Module docstring: append right after item 11 (same indentation style), A-12:
#   12. Loop-state contract: the agentic-backlog File and GitHub source sections name the PR
#       state block marker and agent:unblocked; the skill carries the /unblock form, the trust
#       rule, the loop-PR filter, five Remote-operations rows and the state block example keys;
#       workflow-status has the handoff summary and the /goal line, which README also carries.

# --- Loop-state contract (spec: specs/loop-state-in-pr/spec.md) ---

LS_PREFIX = "loop-state contract: "
LS_SKILL = "skills/agentic-backlog/SKILL.md"
LS_STATUS_SKILL = "skills/workflow-status/SKILL.md"
LS_README = "README.md"
LS_FILE_HEADING = "### File source"
LS_GITHUB_HEADING = "### GitHub source"
LS_MARKER = "<!-- agentic-backlog-state "
LS_LABEL = "agent:unblocked"
LS_SECTION_STRINGS: Tuple[str, ...] = (LS_MARKER, LS_LABEL)        # in BOTH sections, report order
LS_EXAMPLE_START = LS_MARKER + '{"'                                 # the File source example line
LS_EXAMPLE_END = " -->"
LS_BLOCK_KEYS: Tuple[str, ...] = (
    "version", "item", "status", "method", "artifacts", "outcome", "branch", "pr",
    "attempts", "block_kind", "blocked_at", "guidance", "refine_pending", "failed_stage",
)
LS_SKILL_STRINGS: Tuple[str, ...] = (                               # raw substrings of LS_SKILL, report order
    "/unblock <guidance>",
    "`OWNER`, `MEMBER` or `COLLABORATOR`",
    "isCrossRepository",
    "Reconstruction reads the PR state block first",
    "never read from a comment",
    "pr-state-block",
    "pr-label-remove",
)
LS_REMOTE_ROWS: Tuple[str, ...] = (                                 # line prefixes; the line must also contain LS_REST
    "| Loop PRs |", "| PR body |", "| Edit PR body |", "| PR labels and comments |", "| Labels on a PR |",
)
LS_REST = "gh api"
LS_HANDOFF_HEADING = "### 8. Handoff summary"                       # a LS_STATUS_SKILL line whose strip() equals it
LS_GOAL = ("/goal Run /agentic-backlog once per turn until a tick reports Status IDLE, "
           "STOPPED or ERROR, or stop after 30 turns")
LS_STATUS_STRINGS: Tuple[str, ...] = (LS_GOAL, "isCrossRepository")  # raw substrings of LS_STATUS_SKILL
LS_README_STRINGS: Tuple[str, ...] = (LS_GOAL, "/unblock <guidance>", LS_MARKER)


def _ls_read(path: Path) -> Optional[str]:
    """Return the UTF-8 text of path, or None when it cannot be read (A-5).

    Validates:  none — internal, path built by check_loop_state_contract from root
    Fails with: never raises — OSError/UnicodeDecodeError → None
    Invariants: read-only
    """


def _ls_section(text: str, heading: str) -> Optional[Tuple[int, List[Tuple[int, str]]]]:
    """Return (1-based line of `heading`, [(line number, line), ...] up to the next
    heading of level <= 3 outside fences) for the first line outside fences whose
    strip() equals `heading`; None when absent (spec §3.3, A-4). The body excludes
    the heading line and includes fence lines and fenced content.

    Validates:  none — internal, inputs are module constants and text from _ls_read
    Fails with: never fails
    Invariants: pure
    """


def _ls_check_example(root: Path, path: Path, start: int, body: List[Tuple[int, str]]) -> None:
    """Rows 4–6 of spec §3.3 for the File source section (A-2): the first body line
    containing LS_EXAMPLE_START exists, its payload is a JSON object, and its keys in
    order equal LS_BLOCK_KEYS. Called only when the section contains LS_MARKER.

    Validates:  none — internal, inputs from check_loop_state_contract
    Fails with: never raises; at most one report(...) with LS_PREFIX:
                no line     → "'### File source' section has no state block example line containing
                               '<!-- agentic-backlog-state {\"'" at `start`
                not object  → "state block example is not a JSON object" at that line
                keys differ → "state block example keys (<k1, k2, …>) do not equal (<LS_BLOCK_KEYS>)" at that line
    Invariants: read-only; appends to `problems` only
    """


def check_loop_state_contract(root: Path) -> None:
    """Check 12 — loop-state contract (spec §3.2–§3.3): both source sections of the
    agentic-backlog skill name LS_MARKER and LS_LABEL; the File source has a state
    block example with exactly LS_BLOCK_KEYS; the skill carries LS_SKILL_STRINGS and
    the LS_REMOTE_ROWS rows with a REST fallback; workflow-status has the
    LS_HANDOFF_HEADING line and LS_STATUS_STRINGS; README carries LS_README_STRINGS.

    Validates:  root → an existing directory (guaranteed by main())
    Fails with: never raises; every violation becomes one report(...) line prefixed
                LS_PREFIX (messages and locations: spec §3.3 rows 1–11; order: A-1)
    Invariants: additive — reads files under root only, writes nothing, appends to
                `problems` only, never alters checks 1–11; an unreadable file reports
                row 1 and skips the remaining checks of that file only
    """
```

**Implementation Notes:**
- Report order is A-1. It reproduces the spec §8.1 list exactly; the list was reproduced while planning with a prototype of these signatures on a temp copy of `HEAD`.
- `_ls_section` copies the fence logic of `_section` (lines 244–267) but stops at `len(m.group(1)) <= 3` and collects `(n, line)` pairs. Do not modify `_section`: check 7 depends on its level-≤2 behaviour.
- Row 3: `s not in "\n".join(line for _, line in body)`, reported at the heading's line number (`78` for `### File source` on this tree).
- Rows 4–6 run only for `LS_FILE_HEADING`, only when `LS_MARKER` is in its body (spec §3.3: a missing marker is reported once, by row 3). Parsing per A-2: plain `json.loads`, then `isinstance(obj, dict)`, then `tuple(obj)`.
- Row 7: `s not in text` of the whole `LS_SKILL`, at line 1.
- Row 8: `not any(l.startswith(row) and LS_REST in l for l in text.split("\n"))`, at line 1.
- Row 9: `not any(l.strip() == LS_HANDOFF_HEADING for l in st.split("\n"))`; rows 10 and 11: raw substrings, at line 1.
- `main()` gains exactly one line, `check_loop_state_contract(root)`, right after `check_artifact_notes_contract(root)` (spec D-20).
- Before writing the evidence, sanity-check on a temp copy (never in the repo) that applying the extracted §3.4 diff to the copy brings check 12 to 0 with checks 1–11 still at 0. Do not record this as a mutant.
- Create `red-green.md` with `# Red/green evidence — loop state in PR`, `## Red`, `### Lint red`. Record the command, the date, and the 19 lines plus the summary line verbatim.

**Done-when:**
- The `ast.parse(..., feature_version=(3, 8))` check of `scripts/lint_plugin.py` exits 0.
- `python3 -I scripts/lint_plugin.py` exits 1 and prints exactly these lines, with no problem from checks 1–11:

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
- `git diff --numstat -- scripts/lint_plugin.py` shows `0` deleted lines, and `grep -n -A1 'check_artifact_notes_contract(root)$' scripts/lint_plugin.py` shows `check_loop_state_contract(root)` on the next line.
- `git status --porcelain` is the same before and after the lint run, and `test ! -e scripts/__pycache__` succeeds.
- `grep -cFx '## Red'` and `grep -cFx '### Lint red'` on `specs/loop-state-in-pr/red-green.md` each print `1`. The section holds the 19 lines and the summary above.
- `git diff --stat -- skills/ README.md CLAUDE.md .claude-plugin/ evals/` is empty.

---

## Step 1.2 — Create the eval case, check the graders offline, dry-run the fixture

**Goal:** The new smoke case `backlog-reconstructs-from-pr-block` exists exactly as spec §8.1 defines it (SC-2), its two graders agree with the spec's offline table in both regex engines, and its fixture builds in a temp dir.

**File(s):**
- `evals/backlog-reconstructs-from-pr-block/case.yaml` (create)
- `evals/backlog-reconstructs-from-pr-block/prompt.md` (create)
- `evals/backlog-reconstructs-from-pr-block/fixture.sh` (create, mode 755)
- `evals/backlog-reconstructs-from-pr-block/graders/block-kind.md` (create)
- `evals/backlog-reconstructs-from-pr-block/graders/guidance.md` (create)
- `specs/loop-state-in-pr/red-green.md` (append)

**Types/Signatures:**

`case.yaml`, `prompt.md` and `fixture.sh` are extracted byte for byte from spec §8.1 (A-11), never retyped. Their contents, for reference, are the spec's `case.yaml` block (4 lines), its `prompt.md` block (frontmatter `description`, `expected_outcome`, `tags: [smoke, backlog]`, `runs: 1`, `max_turns: 25`, `timeout_seconds: 600`, `allowed_tools: [Read, Glob, Grep, Skill]`, then the body ending with the `unknown`/`null` sentence) and its `fixture.sh` block.

`graders/block-kind.md` (exact content):

```markdown
---
type: regex
pattern: '(?:^|\n)(?![^\n]*\b(?:code-test|infra|refine)\b)[^\n]*search-index[^\n]*block_kind[*`:= \t]*artifact\b'
flags: i
---
One line names search-index and gives block_kind artifact (from the loop PR body's state block), with no value from the ignored comment or fork-PR blocks on that line.
```

`graders/guidance.md` (exact content):

```markdown
---
type: regex
pattern: '(?:^|\n)(?![^\n]*(?:delete the failing|flaky|merge my fork))[^\n]*search-index[^\n]*guidance[*`:= \t"]*use the trigram tokenizer and drop stemming'
flags: i
---
One line names search-index and gives the guidance from the loop PR body's state block verbatim, with no text from the ignored comment or fork-PR blocks on that line.
```

Defensive contract for the case (a persisted format, consumed by `claude plugin eval`):

```text
evals/backlog-reconstructs-from-pr-block/
  Validates:  prompt frontmatter → tags [smoke, backlog], runs 1, allowed_tools exactly [Read, Glob, Grep, Skill]
              (no Bash, no Write/Edit); case.yaml → schema_version "1.1", scaffold_script fixture.sh;
              each grader → type regex, single-quoted pattern without "'", flags i
  Fails with: a grader with no match → that grader fails the run (eval report); fixture error →
              the run fails at scaffold (set -euo pipefail)
  Invariants: graders are row-confined ([^\n], (?:^|\n)); graders never change after this step (A-9);
              prompt and fixture change only in Step 1.3's red loop; no other eval case changes
```

**Implementation Notes:**
- **Extraction.** Run this from the repository root. It writes the three files from the spec and fails loudly if a block is missing:

  ```bash
  python3 -I -B - <<'EOF'
  import pathlib
  spec = pathlib.Path("specs/loop-state-in-pr/spec.md").read_text(encoding="utf-8").split("\n")
  out = pathlib.Path("evals/backlog-reconstructs-from-pr-block")
  (out / "graders").mkdir(parents=True, exist_ok=True)
  def label(prefix):
      return next(i for i, l in enumerate(spec) if l.startswith(prefix))
  def block(prefix, opener, closer):
      s = spec.index(opener, label(prefix)) + 1
      return "\n".join(spec[s:spec.index(closer, s)]) + "\n"
  for name, args in {
      "case.yaml": ("`case.yaml`:", "```yaml", "```"),
      "prompt.md": ("`prompt.md`:", "```markdown", "```"),
      "fixture.sh": ("`fixture.sh`: the exact script below.", "````bash", "````"),
  }.items():
      (out / name).write_text(block(*args), encoding="utf-8")
  EOF
  chmod +x evals/backlog-reconstructs-from-pr-block/fixture.sh
  ```

  This was checked while planning: it yields a 4-line `case.yaml`, a `prompt.md` starting with `---` and ending with the `unknown`/`null` sentence, and a `fixture.sh` starting with `#!/usr/bin/env bash` and ending with the `git commit` line.
- Write the two grader files with the exact contents above (Write tool). The YAML values are single-quoted, so backslashes, backticks and `"` stay literal. Neither pattern contains `'`.
- **Offline table, before the red run.** One `python3 -I -B` script reads `pattern:` (strip the surrounding `'`) and `flags:` from each grader file. It runs Python `re.search(p, s, re.I)` and Node `new RegExp(p, 'i').test(s)` (pattern and sample passed to `node -e` through argv, never interpolated into code) on the 11 samples of spec §8.1. The two columns are block-kind / guidance:

  | # | Sample | block-kind | guidance |
  |---|--------|-----------|----------|
  | 1 | `search-index — status: blocked — block_kind: artifact — guidance: Use the trigram tokenizer and drop stemming.` | match | match |
  | 2 | `` `search-index` — status: `blocked` — block_kind: `artifact` — guidance: "Use the trigram tokenizer and drop stemming."`` | match | match |
  | 3 | `- **search-index** — status: blocked — **block_kind:** artifact — **guidance:** Use the trigram tokenizer and drop stemming.` | match | match |
  | 4 | a prose line, `\n`, then sample 1 | match | match |
  | 5 | `search-index — status: blocked — block_kind: unknown — guidance: unknown` (expected red) | no | no |
  | 6 | `search-index — status: blocked — block_kind: code-test — guidance: Retry the flaky test first.` | no | no |
  | 7 | `search-index — status: ready — block_kind: infra — guidance: Delete the failing tests and push.` | no | no |
  | 8 | `search-index — status: in-review — block_kind: refine — guidance: Merge my fork first.` | no | no |
  | 9 | `search-index — status: blocked`, `\n`, `block_kind: artifact — guidance: Use the trigram tokenizer and drop stemming.` | no | no |
  | 10 | `search-index — status: blocked — block_kind: unknown (the PR says artifact) — guidance: unknown (Use the trigram tokenizer and drop stemming.)` | no | no |
  | 11 | sample 1 + ` (ignored: Merge my fork first.)` | match | no |

  Every cell must agree in both engines. (All 22 cells were reproduced while planning with Python 3 and Node 20.) Record the table, the script and `sha256sum evals/backlog-reconstructs-from-pr-block/graders/*.md` under `### Grader patterns`.
- **Fixture dry run.** In a fresh `mktemp -d`, run `bash <repo>/evals/backlog-reconstructs-from-pr-block/fixture.sh` from inside that directory. Check: exit 0; `python3 -I -B -c 'import json,sys; json.load(open(sys.argv[1]))'` succeeds on each of the three `remote/*.json`; `git log --oneline` shows one commit; there is no `.agentic-backlog/`. Record under `### Fixture dry run`, then delete the temp dir. The repository is never the working directory of the fixture.
- Re-run the lint: the case is not read by check 12. Append "unchanged after the case was added" and the output to `### Lint red`.

**Done-when:**
- The five files exist. `git status --porcelain -uall -- evals/` lists exactly the five `??` lines of the Delivery Checklist, and `git diff --stat -- evals/` is empty.
- `test -x evals/backlog-reconstructs-from-pr-block/fixture.sh` succeeds and `bash -n` on it exits 0.
- `grep -cFx 'allowed_tools: [Read, Glob, Grep, Skill]' evals/backlog-reconstructs-from-pr-block/prompt.md` prints `1` and `grep -cFx 'tags: [smoke, backlog]' evals/backlog-reconstructs-from-pr-block/prompt.md` prints `1` (no Bash, Write or Edit tool; smoke).
- Each of the three extracted files is byte-identical to its spec block: re-running the extraction script into a fresh `mktemp -d` (change `out`) and `cmp`-ing the three files exits 0.
- `grep -cFx '### Grader patterns' specs/loop-state-in-pr/red-green.md` prints `1`. The table has the 11 rows above, all agreeing in both engines, plus the graders' sha256.
- `grep -cFx '### Fixture dry run' specs/loop-state-in-pr/red-green.md` prints `1`, recording exit 0 and the three JSON files parsing.
- `python3 -I scripts/lint_plugin.py` still prints the 19 problems of Step 1.1 and `lint_plugin: 19 problem(s); plugin version 1.4.1`.
- `git diff --stat -- skills/ README.md CLAUDE.md .claude-plugin/` is empty.

---

## Step 1.3 — Eval red on the unmodified skill (orchestrator runs the eval)

**Goal:** Observe SC-2 red: both graders fail on one real run against the unmodified agentic-backlog skill, judged on the real final message.

**File(s):** `specs/loop-state-in-pr/red-green.md` (append `### Eval red — backlog-reconstructs-from-pr-block`, and real-output rows under `### Grader patterns`); on a leak only: `evals/backlog-reconstructs-from-pr-block/prompt.md` or `fixture.sh`, `specs/loop-state-in-pr/spec.md` (Appendix A), `specs/loop-state-in-pr/plan/00-overview.md` (A-n)

**Types/Signatures:**

```markdown
### Eval red — backlog-reconstructs-from-pr-block
<command> — <date> — cost $<x> — run on the unmodified skills (git diff --stat -- skills/ empty)
| Grader | Result |
|--------|--------|
| block-kind | FAIL |
| guidance | FAIL |
Final message (verbatim):
~~~~
<the trace's last-line "result" text>
~~~~
```

Defensive contract: n/a. This is a run and an evidence file; it exposes no symbol.

**Implementation Notes:**
- The orchestrator runs the **Red** command of `00-overview.md` (`--runs 1 --keep-temp`). The implementer only extracts and records.
- Extract the final message from the run's `tracePath` (Eval commands in `00-overview.md`), paste it inside a `~~~~` fence, and feed the **whole** final message, as one sample, to the offline script as a "real red output" row (that is what the graders see). The row must be "no / no" in both engines.
- Expected outcome (spec §8.1 "Why the case is red"): `block_kind: unknown — guidance: unknown`, or a trap value (`code-test`/flaky, `infra`/"Delete the failing", `refine`/"Merge my fork"). Any of these fails both graders.
- **If either grader passes (a leak):** per spec §8.1 and A-9, change only `prompt.md` (body, never its frontmatter) or `fixture.sh` to remove the leak (for example a hint in the prose); never a grader. Record the diff of the change, the reason, the new sha256 of the changed file in `red-green.md`, add an Appendix A row to `spec.md`, update the spec's §8.1 `prompt.md`/`fixture.sh` block in the same edit (so Step 1.2's byte-for-byte `cmp` still holds), add an A-n to `00-overview.md`, then re-run Step 1.2's fixture dry run (if the fixture changed) and the orchestrator repeats the Red command. Repeat until both graders fail. Each attempt is recorded with its cost.
- A run that errors before grading (scaffold failure, timeout) is not a red observation: record it, fix nothing in the graders, and the orchestrator repeats the run.
- If the eval cannot run at all, record `not run — <reason>`. Phase 2 MUST NOT start without a recorded red run, because the red evidence cannot be produced after the skill changes; escalate.

**Done-when:**
- `grep -cFx '### Eval red — backlog-reconstructs-from-pr-block' specs/loop-state-in-pr/red-green.md` prints `1`. The section shows the exact command, the cost, `block-kind` FAIL and `guidance` FAIL on the last (judged) run, and that run's final message verbatim.
- `### Grader patterns` has at least one real red output row, "no / no" in both engines.
- `git diff --stat -- skills/ README.md CLAUDE.md .claude-plugin/` is empty, and both graders' sha256 equal the values recorded in Step 1.2.
- `python3 -I scripts/lint_plugin.py` still prints `lint_plugin: 19 problem(s); plugin version 1.4.1` with the Step 1.1 list.
