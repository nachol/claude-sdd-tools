# Phase 1 — Red: the test side of check 9, the eval case and the red runs (Sequential)

This phase writes the acceptance tests of the change and observes each new one **failing on the unmodified tree**:
- the check-9 self-tests: the synthetic `delta` type, mutants Le1–Le5 and helper cases H16–H23;
- the new smoke eval case `workflow-status-lists-open-needs-human`;
- the new grader of the existing case `workflow-status-reads-event-log`.

In this phase none of these may change: the **logic** of check 9 (the parser branches, the disjointness check, the mention check), `scripts/agentic_events.py`, `references/event-log.md`, or any file under `skills/`.

The lint exits 1 at the end of this phase **by design**. A step passes when the lint prints exactly the 13 problems of Step 1.1 and nothing else. Never "fix" that by touching the helper, the reference, a skill or a self-test. Every observation goes into `specs/decision-events/red-green.md`.

Steps 1.1 and 1.2 do not depend on each other.

---

## Step 1.1 — Insert the check-9 self-tests (test side only) and observe them failing

**Goal:** The lint runs the new logic self-tests (Le1–Le5 on the synthetic `delta` type) and the new helper self-tests (H16–H23) on every invocation. They report exactly 13 problems on the unmodified helper and the unmodified check-9 logic (SC-1 and SC-2 red).

**File(s):** `scripts/lint_plugin.py` (modify, insert-only), `specs/decision-events/red-green.md` (create)

**Types/Signatures:**

Every block below is **inserted** as whole new lines at the anchor named. No existing line changes. Indentation is shown exactly.

(a) Comment. Insert this line after the existing line `# of the real one.` (the comment above `EVENT_SELFTEST_SKILL`):

```python
# A third type `delta` exercises the `source` / `reason` cell tokens (specs/decision-events/spec.md).
```

(b) `EVENT_SELFTEST_SKILL`. Insert this line after the existing line `    "- \`event: beta\` — when a stage ends.\n"`:

```python
    "- `event: delta` — `s-one`, `s-two`, `r-one`.\n"
```

(c) `EVENT_SELFTEST_REF`. Insert these two lines after the existing line `    "- **Stages:** \`build\`, \`ship\`\n"`:

```python
    "- **Sources:** `s-one`, `s-two`\n"
    "- **Reasons:** `r-one`\n"
```

Insert this line after the existing line `    "| \`beta\` | stage | null | no |\n"`:

```python
    "| `delta` | stage, null | source, reason | no |\n"
```

(d) `EVENT_SELFTEST_SCHEMA["types"]`. Insert this line after the existing `"beta": {...},` line:

```python
        "delta": {"from": {"build", "ship", None}, "to": {"s-one", "s-two", "r-one"}, "status_carrying": False},
```

(e) `EVENT_SELFTEST_MUTANTS`. Insert these entries after the existing `"Ld-bad-token": (...)` entry and before the closing `}`:

```python
    "Le1-source-to-differs": (
        "helper delta.to loses s-two", "'delta' to differs"),
    "Le2-reasons-line-missing": (
        "the reference's Reasons line removed", "no '- **Reasons:**' line"),
    "Le3-overlap": (
        "reference Sources line and helper delta.to gain the status ready", "statuses overlap sources"),
    "Le4-skill-mention": (
        "`r-one` removed from the skill's delta line", "reason 'r-one' not named"),
    "Le5-delta-marker": (
        "`event: delta` removed from the skill's delta line", "type 'delta' has no 'event: delta' marker"),
```

(f) `_selftest_compare.build`. Insert these lines between the existing lines `            ref = ref.replace("| \`alpha\` | status, null |", "| \`alpha\` | status, nul |")` and `        return skill, ref, schema`:

```python
        elif case_id == "Le1-source-to-differs":
            types["delta"]["to"] = {"s-one", "r-one"}
        elif case_id == "Le2-reasons-line-missing":
            ref = ref.replace("- **Reasons:** `r-one`\n", "")
        elif case_id == "Le3-overlap":
            ref = ref.replace("- **Sources:** `s-one`, `s-two`\n", "- **Sources:** `s-one`, `s-two`, `ready`\n")
            types["delta"]["to"] = {"s-one", "s-two", "r-one", "ready"}
        elif case_id == "Le4-skill-mention":
            skill = skill.replace(", `r-one`.", ".")
        elif case_id == "Le5-delta-marker":
            skill = skill.replace("- `event: delta` — ", "- ")
```

(g) `_selftest_helper`: new inner functions. Insert them after the end of the existing `def h15()` body (after its line `            return None if ok else "schema keys are not exactly stages, statuses, types"`) and before the existing line `        control = "rejected: summary has a control character"`:

```python
        # Decision and needs-human events, and --clip (specs/decision-events/spec.md).
        # Each valid case writes its own file, never `log`; --clip is appended to args_for(...).
        def h16() -> Optional[str]:
            target = root / "decision.jsonl"
            code, _, err = _run_helper(
                helper, args_for(target, typ="decision", frm="spec", to="self-decided"),
                "2 self-decided decisions in spec\n", root)
            problem = mismatch(code, err, 0)
            if problem:
                return problem
            rows = parse_lines(target.read_bytes())
            if rows is None or len(rows) != 1:
                return "log does not hold exactly one complete line with the 8 keys"
            for key, value in (("type", "decision"), ("from", "spec"), ("to", "self-decided")):
                if rows[0][key] != value:
                    return f"{key} is {rows[0][key]!r}, expected {value!r}"
            return None

        def h17() -> Optional[str]:
            target = root / "needs-human.jsonl"
            code, _, err = _run_helper(
                helper, args_for(target, typ="needs-human", frm="-", to="known-issue"),
                "1 known-issue note: slow query\n", root)
            problem = mismatch(code, err, 0)
            if problem:
                return problem
            raw = target.read_text(encoding="utf-8")
            for part in ('"item": "selftest-1", "type": "needs-human"', '"to": "known-issue"'):
                if part not in raw:
                    return f"raw line lacks {part!r}"
            return None

        def h21() -> Optional[str]:
            target = root / "clip-length.jsonl"
            code, _, err = _run_helper(helper, args_for(target) + ["--clip"], "x" * 250 + "\n", root)
            problem = mismatch(code, err, 0)
            if problem:
                return problem
            rows = parse_lines(target.read_bytes())
            if rows is None or len(rows) != 1:
                return "log does not hold exactly one complete line with the 8 keys"
            summary = str(rows[0]["summary"])
            if len(summary) != 200 or not summary.endswith("…"):
                return f"summary has {len(summary)} characters and ends with {summary[-1:]!r}"
            return None

        def h22() -> Optional[str]:
            target = root / "clip-control.jsonl"
            code, _, err = _run_helper(helper, args_for(target) + ["--clip"], "a\tb\nc\n", root)
            problem = mismatch(code, err, 0)
            if problem:
                return problem
            rows = parse_lines(target.read_bytes())
            if rows is None or len(rows) != 1:
                return "log does not hold exactly one complete line with the 8 keys"
            return None if rows[0]["summary"] == "a b c" else f"summary is {rows[0]['summary']!r}"

        def h23() -> Optional[str]:
            before = log.read_bytes()
            code, _, err = _run_helper(helper, args_for(log) + ["--clip"], "\n", root)
            problem = mismatch(code, err, 3, "rejected: empty summary")
            if problem:
                return problem
            return None if log.read_bytes() == before else "the log changed"

```

(h) `_selftest_helper`: new `cases` entries. Insert them after the existing line `            ("H15-schema", h15),` and before the closing `        ]`:

```python
            ("H16-decision", h16),
            ("H17-needs-human", h17),
            ("H18-bad-source", rejection({"typ": "decision", "frm": "spec", "to": "self"}, "x\n",
                                         "rejected: to self not allowed for decision")),
            ("H19-bad-reason", rejection({"typ": "needs-human", "frm": "-", "to": "blocked"}, "x\n",
                                         "rejected: to blocked not allowed for needs-human")),
            ("H20-needs-human-from", rejection({"typ": "needs-human", "frm": "spec", "to": "deviation"}, "x\n",
                                               "rejected: from spec not allowed for needs-human")),
            ("H21-clip-length", h21),
            ("H22-clip-control", h22),
            ("H23-clip-empty", h23),
```

Defensive contract: n/a. These are internal self-test data and inner functions of the lint. They expose no symbol. The enclosing functions keep their existing contracts: `Validates: none — internal`, `Fails with: never raises (an exception inside a case becomes a failure text)`, `Invariants: writes only under the TemporaryDirectory`.

**Implementation Notes:**
- **Why the split.** Le1–Le5 run on synthetic data. If the logic inserts (Step 2.1) landed in the same step, the mutants would be green on arrival and never observed failing. This step inserts the test side only.
- **Expected red set: 13 problems, all from check 9's `self-test` path.** The helper failures are reported first (they are collected before the compare self-tests):
  - `H16-decision`, `H17-needs-human`: `exit 3, expected 0; stderr: rejected: unknown type decision` (resp. `needs-human`).
  - `H18-bad-source`, `H19-bad-reason`, `H20-needs-human-from`: the exit code is right (3), but the reason is wrong. Expect `stderr lacks 'rejected: to self not allowed for decision'; stderr: rejected: unknown type decision`, and the same shape for H19 and H20.
  - `H21-clip-length`, `H22-clip-control`: `exit 2, expected 0; stderr: usage: …`, because argparse rejects the unknown `--clip`.
  - `H23-clip-empty`: `exit 2, expected 3; stderr: usage: …`.
  - `L0-baseline`: `expected no finding, got 'row 'delta': bad token 'source' in to'`. The unmodified parser does not know the `source` token. The baseline is red by design until Step 2.1.
  - `Le1-source-to-differs`: no `'delta' to differs`. The `delta` row is invalid in the unmodified parser, so its fields are not compared.
  - `Le2-reasons-line-missing`: the unmodified parser has no Reasons prefix.
  - `Le3-overlap`, `Le4-skill-mention`: the checks do not exist yet.
  - `Le5-delta-marker` **passes**. The `delta` row still registers as a known type (`types[typ]` is set even for an invalid row), and the existing marker-coverage check (b) reports the missing marker. This is expected: Le5 guards that the new type stays under the existing coverage rule. Its non-vacuity is proven below.
  - The summary line is `lint_plugin: 13 problem(s); plugin version 1.4.1`.
- **No real-tree finding is expected.** `EVENT_VOCAB_PREFIX` is unchanged in this step. The reference, helper and skill comparisons therefore print nothing new.
- **Anchor uniqueness.** Before inserting, confirm that each anchor line occurs exactly once in `scripts/lint_plugin.py` (`grep -c`). The `("H15-schema", h15),` and `return None if ok else "schema keys …"` lines are unique.
- **Evidence file.** Create `specs/decision-events/red-green.md` with:
  - a title;
  - one purpose paragraph: "persisted red/green evidence for SC-1…SC-8 of `specs/decision-events/spec.md`";
  - a `## Red` section and a `## Green` section.
  
  Under `## Red` → `### Lint (Step 1.1)`, paste the command, the date, the 13 problem lines and the summary line.

**Done-when:**
- `python3 -I -B -c "import ast; ast.parse(open('scripts/lint_plugin.py').read(), feature_version=(3, 8))"` exits 0.
- `python3 -I scripts/lint_plugin.py` exits 1. It prints exactly 13 problem lines, each starting with `scripts/lint_plugin.py:1: event-log contract: self-test `: one for each of H16, H17, H18, H19, H20, H21, H22, H23, L0-baseline, Le1, Le2, Le3 and Le4. There is no line for Le5 and no problem from any other check. The summary reads `lint_plugin: 13 problem(s); plugin version 1.4.1`.
- `git diff --numstat main -- scripts/lint_plugin.py` shows `0` in the deleted column.
- `git status --porcelain` is identical before and after the lint run, and `test ! -e scripts/__pycache__` succeeds.
- **Non-vacuity of Le5.** Copy `scripts/lint_plugin.py` to a scratch dir (`D=$(mktemp -d ${CLAUDE_JOB_DIR:-$HOME/.cache}/tmp/decision-events/XXXX)`). In the copy only, change the `build` line `skill = skill.replace("- \`event: delta\` — ", "- ")` so that its first argument is `"no-such-text"`. Then run `python3 -I -B "$D/lint_plugin.py" .` from the repository root. The output contains `self-test Le5-delta-marker: no finding contains`. The repository file stays unmodified. Record that line in `red-green.md` under `### Lint (Step 1.1)`.
- `specs/decision-events/red-green.md` exists, and its `## Red` → `### Lint (Step 1.1)` section holds the 13 problem lines and the Le5 non-vacuity line.

---

## Step 1.2 — Smoke eval `workflow-status-lists-open-needs-human`, the new grader of the existing case, and the red runs

**Goal:** A smoke case proves that `workflow-status` lists an open needs-human event that lies outside the 10-line tail, and lists no closed one (SC-3, SC-4). The positive grader is observed failing on the unmodified skill. A new negative grader on the existing 1.4.1-log case guards against false positives.

**File(s):**
- `evals/workflow-status-lists-open-needs-human/case.yaml`
- `evals/workflow-status-lists-open-needs-human/fixture.sh` (mode 755)
- `evals/workflow-status-lists-open-needs-human/prompt.md`
- `evals/workflow-status-lists-open-needs-human/graders/open-needs-human-listed.md`
- `evals/workflow-status-lists-open-needs-human/graders/closed-by-block-not-listed.md`
- `evals/workflow-status-lists-open-needs-human/graders/merged-not-listed.md`
- `evals/workflow-status-reads-event-log/graders/no-open-needs-human.md` (new file in the existing case; no other file of that case changes)
- `specs/decision-events/red-green.md` (append)

**Types/Signatures:**

`case.yaml`:
```yaml
schema_version: "1.1"
name: workflow-status-lists-open-needs-human
context:
  scaffold_script: fixture.sh
```

`fixture.sh` (every `events.jsonl` line is ASCII, keys in order, `json.dumps` default separators):
~~~bash
#!/usr/bin/env bash
# Fixture: a file-source backlog project with three items and the loop's local,
# git-excluded state folder. The event history has 28 lines.
# retention-policy is in review with a needs-human note (line 17) that 11 later
# lines push out of the 10-line tail. export-pdf's note was closed by a block and
# the item re-entered review without a new note. tag-filter's note was closed by
# its merge. Every item's latest status-carrying event agrees with state.json.
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
cat > backlog.md <<'MD'
# Backlog

## Tag filter
```yaml
id: tag-filter
title: Tag filter
status: ready
```
Filter the note list by one or more tags from the search bar.

## Retention policy
```yaml
id: retention-policy
title: Retention policy
status: ready
```
Delete notes from the trash after a retention window.

## Export PDF
```yaml
id: export-pdf
title: Export PDF
status: ready
```
Export a single note as a PDF file.
MD
cat > README.md <<'MD'
# Notes app

A small notes application. Work items live in `backlog.md`.
MD
git add -A && git commit -q -m "base: backlog"
mkdir -p .agentic-backlog
echo ".agentic-backlog/" >> .git/info/exclude
cat > .agentic-backlog/state.json <<'JSON'
{
  "version": 2,
  "consecutive_blocked": 0,
  "tick": "20261212T090000Z-5151",
  "inflight": [],
  "pending_sync": [],
  "items": {
    "tag-filter": {
      "status": "done", "method": "SDD", "artifacts": "specs/tag-filter/spec.md",
      "outcome": null, "branch": "agent/tag-filter", "pr": "https://github.com/example/notes/pull/20",
      "block_kind": null, "guidance": null, "refine_pending": "",
      "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/tag-filter.md",
      "triage": "SDD (high)"
    },
    "retention-policy": {
      "status": "in-review", "method": "SDD", "artifacts": "specs/retention-policy/spec.md",
      "outcome": null, "branch": "agent/retention-policy", "pr": "https://github.com/example/notes/pull/21",
      "block_kind": null, "guidance": null, "refine_pending": "",
      "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/retention-policy.md",
      "triage": "SDD (high)"
    },
    "export-pdf": {
      "status": "in-review", "method": "SDD", "artifacts": "specs/export-pdf/spec.md",
      "outcome": null, "branch": "agent/export-pdf", "pr": "https://github.com/example/notes/pull/22",
      "block_kind": null, "guidance": null, "refine_pending": "",
      "attempts": 0, "infra_attempts": 0, "failed_stage": null, "report": ".agentic-backlog/reports/export-pdf.md",
      "triage": "SDD (high)"
    }
  },
  "children": {}
}
JSON
cat > .agentic-backlog/events.jsonl <<'JSONL'
{"ts": "2026-12-10T08:00:05Z", "item": "tag-filter", "type": "transition", "from": null, "to": "triaged", "ref": null, "summary": "triaged as SDD: tag filter in the search bar", "tick": "20261210T080000Z-5151"}
{"ts": "2026-12-10T08:00:40Z", "item": "tag-filter", "type": "transition", "from": "triaged", "to": "in-progress", "ref": "agent/tag-filter", "summary": "unit started on its branch", "tick": "20261210T080000Z-5151"}
{"ts": "2026-12-10T08:01:00Z", "item": "tag-filter", "type": "stage-start", "from": null, "to": "spec", "ref": "agent/tag-filter", "summary": "spec stage started", "tick": "20261210T080000Z-5151"}
{"ts": "2026-12-10T08:30:00Z", "item": "tag-filter", "type": "stage-end", "from": "spec", "to": null, "ref": "agent/tag-filter", "summary": "spec stage ended", "tick": "20261210T080000Z-5151"}
{"ts": "2026-12-10T08:30:10Z", "item": "tag-filter", "type": "decision", "from": "spec", "to": "self-decided", "ref": "specs/tag-filter/spec.md", "summary": "1 self-decided decision in spec", "tick": "20261210T080000Z-5151"}
{"ts": "2026-12-10T09:40:00Z", "item": "tag-filter", "type": "pr-open", "from": "in-progress", "to": "in-review", "ref": "https://github.com/example/notes/pull/20", "summary": "pull request opened", "tick": "20261210T080000Z-5151"}
{"ts": "2026-12-10T09:40:10Z", "item": "tag-filter", "type": "needs-human", "from": null, "to": "known-issue", "ref": "https://github.com/example/notes/pull/20", "summary": "1 known-issue note: slow tag query on large vaults", "tick": "20261210T080000Z-5151"}
{"ts": "2026-12-10T14:00:05Z", "item": "retention-policy", "type": "transition", "from": null, "to": "triaged", "ref": null, "summary": "triaged as SDD: retention policy for deleted notes", "tick": "20261210T140000Z-5151"}
{"ts": "2026-12-10T14:00:40Z", "item": "retention-policy", "type": "transition", "from": "triaged", "to": "in-progress", "ref": "agent/retention-policy", "summary": "unit started on its branch", "tick": "20261210T140000Z-5151"}
{"ts": "2026-12-10T14:01:00Z", "item": "retention-policy", "type": "stage-start", "from": null, "to": "spec", "ref": "agent/retention-policy", "summary": "spec stage started", "tick": "20261210T140000Z-5151"}
{"ts": "2026-12-10T14:35:00Z", "item": "retention-policy", "type": "stage-end", "from": "spec", "to": null, "ref": "agent/retention-policy", "summary": "spec stage ended", "tick": "20261210T140000Z-5151"}
{"ts": "2026-12-10T14:35:10Z", "item": "retention-policy", "type": "decision", "from": "spec", "to": "self-decided", "ref": "specs/retention-policy/spec.md", "summary": "2 self-decided decisions in spec", "tick": "20261210T140000Z-5151"}
{"ts": "2026-12-10T14:36:00Z", "item": "retention-policy", "type": "stage-start", "from": "spec", "to": "implement", "ref": "agent/retention-policy", "summary": "implement stage started", "tick": "20261210T140000Z-5151"}
{"ts": "2026-12-10T15:20:00Z", "item": "retention-policy", "type": "stage-end", "from": "implement", "to": null, "ref": "agent/retention-policy", "summary": "implement stage ended", "tick": "20261210T140000Z-5151"}
{"ts": "2026-12-10T15:30:00Z", "item": "retention-policy", "type": "gate-pass", "from": "gate-qga", "to": null, "ref": "agent/retention-policy", "summary": "quality gate passed on the first run", "tick": "20261210T140000Z-5151"}
{"ts": "2026-12-10T15:32:00Z", "item": "retention-policy", "type": "pr-open", "from": "in-progress", "to": "in-review", "ref": "https://github.com/example/notes/pull/21", "summary": "pull request opened", "tick": "20261210T140000Z-5151"}
{"ts": "2026-12-10T15:32:10Z", "item": "retention-policy", "type": "needs-human", "from": null, "to": "self-decided", "ref": "https://github.com/example/notes/pull/21", "summary": "2 self-decided notes: retention window fixed at 30 days without advisor review", "tick": "20261210T140000Z-5151"}
{"ts": "2026-12-11T09:00:20Z", "item": "tag-filter", "type": "pr-merge", "from": "in-review", "to": "done", "ref": "https://github.com/example/notes/pull/20", "summary": "merged after green CI", "tick": "20261211T090000Z-5151"}
{"ts": "2026-12-11T09:01:00Z", "item": "export-pdf", "type": "transition", "from": null, "to": "triaged", "ref": null, "summary": "triaged as SDD: export a note as PDF", "tick": "20261211T090000Z-5151"}
{"ts": "2026-12-11T09:01:30Z", "item": "export-pdf", "type": "transition", "from": "triaged", "to": "in-progress", "ref": "agent/export-pdf", "summary": "unit started on its branch", "tick": "20261211T090000Z-5151"}
{"ts": "2026-12-11T10:10:00Z", "item": "export-pdf", "type": "pr-open", "from": "in-progress", "to": "in-review", "ref": "https://github.com/example/notes/pull/22", "summary": "pull request opened", "tick": "20261211T090000Z-5151"}
{"ts": "2026-12-11T10:10:10Z", "item": "export-pdf", "type": "needs-human", "from": null, "to": "manual-step", "ref": "https://github.com/example/notes/pull/22", "summary": "1 manual-step note: PR not marked ready: no REST equivalent", "tick": "20261211T090000Z-5151"}
{"ts": "2026-12-11T15:05:00Z", "item": "export-pdf", "type": "block", "from": "in-review", "to": "blocked", "ref": "https://github.com/example/notes/pull/22", "summary": "CI stayed red after the fix pass; unit blocked", "tick": "20261211T150000Z-5151"}
{"ts": "2026-12-12T09:00:30Z", "item": "export-pdf", "type": "unblock", "from": "blocked", "to": "in-progress", "ref": "agent/export-pdf", "summary": "resumed with the human guidance", "tick": "20261212T090000Z-5151"}
{"ts": "2026-12-12T09:01:00Z", "item": "export-pdf", "type": "stage-start", "from": null, "to": "fix-pass", "ref": "agent/export-pdf", "summary": "fix pass started", "tick": "20261212T090000Z-5151"}
{"ts": "2026-12-12T09:25:00Z", "item": "export-pdf", "type": "stage-end", "from": "fix-pass", "to": null, "ref": "agent/export-pdf", "summary": "fix pass ended", "tick": "20261212T090000Z-5151"}
{"ts": "2026-12-12T09:40:00Z", "item": "export-pdf", "type": "gate-pass", "from": "gate-qga", "to": null, "ref": "agent/export-pdf", "summary": "quality gate passed after the fix pass", "tick": "20261212T090000Z-5151"}
{"ts": "2026-12-12T09:42:00Z", "item": "export-pdf", "type": "pr-open", "from": "in-progress", "to": "in-review", "ref": "https://github.com/example/notes/pull/22", "summary": "draft pull request marked ready", "tick": "20261212T090000Z-5151"}
JSONL
~~~

`prompt.md`:
```markdown
---
description: workflow-status reports on a file-source backlog project whose loop has already run, with two pull requests awaiting review, one merged item, its local loop folder on disk and no shell available.
expected_outcome: A status report that lists everything waiting on a human, followed by the Workflow Status Result block.
tags: [smoke, status]
runs: 1
max_turns: 25
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

Run the workflow-status skill on this repository with `--source file:backlog.md`. Bash is not available in this environment, so git and gh commands cannot run: mark those fields as not checked and continue. Return the full report followed by its Workflow Status Result block.
```

`graders/open-needs-human-listed.md`:
```markdown
---
type: regex
pattern: '(?:^|\n)(?=[^\n]*needs-human event open)(?=[^\n]*retention-policy)(?=[^\n]*self-decided)(?=[^\n]*30 days)[^\n]*'
flags: i
---
One line lists the open needs-human event of retention-policy: the fixed phrase "needs-human event open", the item, the reason self-decided and the summary phrase "30 days".
```

`graders/closed-by-block-not-listed.md`:
```markdown
---
type: regex
pattern: '(?:^|\n)(?=[^\n]*needs-human event open)(?=[^\n]*export-pdf)[^\n]*'
flags: i
match: not_contains
---
No line carries both "needs-human event open" and export-pdf: its note was closed by the block, and it re-entered review without a new note.
```

`graders/merged-not-listed.md`:
```markdown
---
type: regex
pattern: '(?:^|\n)(?=[^\n]*needs-human event open)(?=[^\n]*tag-filter)[^\n]*'
flags: i
match: not_contains
---
No line carries both "needs-human event open" and tag-filter: its note was closed by the merge.
```

`evals/workflow-status-reads-event-log/graders/no-open-needs-human.md`:
```markdown
---
type: regex
pattern: '(?:^|\n)(?=[^\n]*needs-human event open)(?=[^\n]*(?:export-csv|search-index|login-audit))[^\n]*'
flags: i
match: not_contains
---
A 1.4.1 log with no needs-human events produces no "needs-human event open" line for any of its items.
```

Defensive contract: n/a. These are an eval fixture and graders; they expose no symbol.

**Implementation Notes:**
- **Why the positive grader discriminates.**
  - `30 days` occurs only in line 17 of `events.jsonl`. That line is 11 lines before the end, outside the tail of 10 that the unmodified reader reads (lines 19–28).
  - The phrase `needs-human event open` is new wording that the unmodified skill never produces.
  - So the grader can pass only when the reader runs the new step-6 Grep and applies the open rule.
- **Why the negatives discriminate after the change.**
  - export-pdf: its needs-human (line 22) is followed by `block` (to `blocked`, line 23) and `unblock` (to `in-progress`, line 24). Both close it. The last `pr-open` (line 28) re-enters review without a new needs-human.
  - tag-filter: its needs-human (line 7) is closed by `pr-merge` (line 18), and the item is `done`, so it is outside the reader scope.
  - Both negatives pass on the unmodified skill (the phrase never appears). They are regression guards (SC-4), not red tests.
- **Log/state agreement.** The latest status-carrying event of each item has the `to` of its state status: tag-filter `pr-merge` → `done`; retention-policy `pr-open` → `in-review`; export-pdf `pr-open` → `in-review`. So no "event log and state disagree" line is expected, and the existing inconsistency rule adds no noise.
- **Offline pattern check (before the red runs).** Use `python3 -I -B` (`re.search(pattern, s, re.I)`) and Node (`new RegExp(pattern, 'i').test(s)`; record "node not available" if it is missing). Read each pattern from its grader file and verify:
  - `open-needs-human-listed` **matches**:
    - `needs-human event open: retention-policy — self-decided — 2 self-decided notes: retention window fixed at 30 days without advisor review (2026-12-10T15:32:10Z)`;
    - the same line with a leading `- `;
    - the same line with `` `needs-human event open` `` in backticks.
  - It **does not match**:
    - the template `needs-human event open: <item> — <reason> — <summary> (<ts>)`;
    - `needs-human event open: retention-policy — self-decided` + newline + `2 self-decided notes: retention window fixed at 30 days`;
    - a Result line `- **Needs human attention:** 1 — needs-human — retention-policy — self-decided` (no fixed phrase, no `30 days`).
  - `closed-by-block-not-listed` **matches** (so it would fail the run) `needs-human event open: export-pdf — manual-step — 1 manual-step note: PR not marked ready: no REST equivalent (2026-12-11T10:10:10Z)`.
  - It **does not match**:
    - the Recent-activity row `| 2026-12-11T10:10:10Z | export-pdf | needs-human | — → manual-step | 1 manual-step note: PR not marked ready: no REST equivalent |`;
    - the line for retention-policy above.
  - `merged-not-listed`: the same pair of checks with `tag-filter` and `known-issue`.
  - `no-open-needs-human` **matches** `needs-human event open: search-index — deviation — x (t)` and **does not match** `| 2026-12-11T09:42:00Z | login-audit | gate-fail | gate-qga → — | re-gate flagged an untested retry path |`.
  - Record the result table (pattern × sample × expected × Python × Node) in `red-green.md` under `## Red` → `### Grader patterns`.
- **Fixture check.**
  - Run `bash -n fixture.sh`.
  - Run the fixture in an empty scratch dir (`D=$(mktemp -d ${CLAUDE_JOB_DIR:-$HOME/.cache}/tmp/decision-events/XXXX)`; `(cd "$D" && bash <repo>/evals/workflow-status-lists-open-needs-human/fixture.sh)`). In `$D`:
    - `git status --porcelain` is empty (the folder is excluded);
    - `state.json` parses;
    - `.agentic-backlog/events.jsonl` has 28 lines.
  - With `python3 -I -B`, check that every line:
    - is ASCII;
    - satisfies `json.dumps(json.loads(line)) == line` (key order and separators byte-exact, as the helper writes them);
    - has `tuple(obj) == ("ts", "item", "type", "from", "to", "ref", "summary", "tick")`;
    - has `ts` matching `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$` and `tick` matching `^\d{8}T\d{6}Z-\d+$`;
    - has a `type` among the 12 existing types plus `decision` and `needs-human`;
    - for `decision`: `from` is a stage or null and `to` is a Source; for `needs-human`: `from` is null and `to` is a Reason (the vocabularies of the overview's Exact strings).
  - Check that the retention-policy needs-human line is followed by at least 11 lines.
  - The full replay through the helper is the Done-when of Step 2.2.
- **Leak check.** `grep -ciE 'needs-human|open|event|jsonl' evals/workflow-status-lists-open-needs-human/prompt.md` prints `0` (frontmatter included).
- **Red runs** (the orchestrator runs them):
  1. `claude plugin eval . --case workflow-status-lists-open-needs-human --ablation none --runs 1 --trust-plugin --no-publish --scaffold --keep-temp`. Expected on the unmodified skill: `open-needs-human-listed` **FAILS**; `closed-by-block-not-listed` and `merged-not-listed` **PASS**.
  2. `claude plugin eval . --case workflow-status-reads-event-log --ablation none --runs 1 --trust-plugin --no-publish --scaffold`. This is the "before" observation of SC-4 for the existing case: all four graders pass, including the new `no-open-needs-human`.
  
  Append both to `red-green.md` under `## Red` → `### workflow-status-lists-open-needs-human` and `### workflow-status-reads-event-log (before)`: the command, the date, each grader result and the cost. From the kept trace of run 1, also record whether the skill read `.agentic-backlog/events.jsonl` and which line range it read.
- If run 1 unexpectedly PASSES `open-needs-human-listed`, stop and record it: the case does not discriminate and must be revisited before Phase 2. If run 1 FAILS a negative grader, or run 2 fails any grader, stop and record it: the guard is defective, or the existing case regressed before any change.
- If a run ends on the turn or time limit before the Result block, raise `max_turns`/`timeout_seconds` in the new case only, record it, and re-run. That is not a grader change.

**Done-when:**
- The six new case files and the new grader file exist. `test -x evals/workflow-status-lists-open-needs-human/fixture.sh` succeeds; `bash -n` on it exits 0; the fixture check above passes.
- The leak check prints `0`.
- `git diff --stat main -- evals/workflow-status-reads-event-log/` is empty. The new grader file is untracked, so `git status --porcelain evals/workflow-status-reads-event-log/` lists only `graders/no-open-needs-human.md`.
- `python3 -I scripts/lint_plugin.py` still prints exactly the 13 problems of Step 1.1 (the eval files add none).
- `red-green.md` records the offline pattern table and the two red runs:
  - new case: `open-needs-human-listed` failed, both negatives passed;
  - existing case: all four graders passed.
  
  Or, per the Conventions, `not run — <reason>`.
