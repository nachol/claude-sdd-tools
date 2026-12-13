# Phase 2 — Green: lint logic, helper, reference, loop, reader (Sequential)

This phase writes the contract. It starts only when Phase 1 is complete and every red observation is in `specs/decision-events/red-green.md`.

The check-9 problem count moves 13 → 10 → 3 → 12 → 0 across Steps 2.1–2.4 (overview table). Until Step 2.4 the lint exits 1 **by design**. Each step passes when the lint prints exactly the problem set its Done-when names. No eval is run in this phase; Phase 3 runs them. Append each step's lint output to `red-green.md` under `## Green` → `### Lint trajectory`.

Edits to existing files are anchored on quoted text. Do not renumber existing numbered lists. Do not change any existing Result field's name, order or enum values.

---

## Step 2.1 — Insert the check-9 logic (`scripts/lint_plugin.py`, insert-only)

**Goal:** Check 9 parses the Sources and Reasons vocabularies and the `source`/`reason` cell tokens. It also reports a status shared with another vocabulary, and a source or reason not named in the skill's `## Event log` section (SC-1). The Phase 1 logic self-tests turn green.

**File(s):** `scripts/lint_plugin.py` (modify, insert-only)

**Types/Signatures:**

Every block below is **inserted** as whole new lines at the anchor named. No existing line changes.

(1) Block header. Insert this line after the existing line `# --- Event-log contract (spec: specs/structured-event-log/spec.md) ---`:

```python
# Extended by specs/decision-events/spec.md: Sources/Reasons vocabularies, `source`/`reason` tokens.
```

(2) `EVENT_VOCAB_PREFIX`. Insert these lines after the existing line `    "stages": "- Stages:",` (before the closing `}`):

```python
    "sources": "- Sources:",
    "reasons": "- Reasons:",
```

(3) `Schema` comment. Insert this line after the existing line `# defect (already reported), so their fields are not compared a second time.`:

```python
# The reference side also carries "sources" and "reasons" (lists; [] when the line is missing).
```

(4) `_parse_event_reference`. Insert these lines after the existing line `    stages = vocab.get("stages")`:

```python
    sources = vocab.get("sources")
    reasons = vocab.get("reasons")
```

Insert these lines in the inner `expand`, between the existing lines `                values.update(stages or [])` and `            elif token == "null":`:

```python
            elif token == "source":
                values.update(sources or [])
            elif token == "reason":
                values.update(reasons or [])
```

Insert these lines after the existing line `    schema: Schema = {"types": types, "statuses": statuses, "stages": stages, "invalid": invalid}`:

```python
    schema["sources"] = sources or []
    schema["reasons"] = reasons or []
```

(5) `_event_log_compare` docstring. Insert these lines after the existing line `      (b)  every known type has a marker inside the '## Event log' section.`:

```python
      (d)  reference: statuses are disjoint from stages, sources and reasons.
      (e)  every source and reason is named as a backticked literal inside the
           '## Event log' section (specs/decision-events/spec.md).
```

(6) Disjointness check (d). Insert these lines after the end of the `if ref_schema is not None and helper_schema is not None:` block, that is after its last line `                                 f"reference {_fmt_list(ref_schema[key])}"))`, and before the blank line that precedes `    if skill_text is not None:`:

```python
    if ref_schema is not None:
        for vocab_key in ("stages", "sources", "reasons"):
            shared = sorted(set(ref_schema["statuses"]) & set(ref_schema.get(vocab_key) or []))
            if shared:
                findings.append(("reference", line_map.get("statuses", 1),
                                 f"statuses overlap {vocab_key}: {_fmt_list(shared)}"))
```

(7) Mention check (e). Insert these lines after the existing line `                                 f"type '{name}' has no 'event: {name}' marker in '{EVENT_SECTION}'"))` and before the existing line `    return findings`:

```python
        if section is not None and ref_schema is not None:
            for vocab_key, label in (("sources", "source"), ("reasons", "reason")):
                for value in ref_schema.get(vocab_key) or []:
                    if f"`{value}`" not in section[1]:
                        findings.append(("skill", section[0],
                                         f"{label} '{value}' not named in '{EVENT_SECTION}'"))
```

(8) `check_event_log_contract` docstring. Insert this line after the existing line `    helper self-tests pass.` (the line inside that function's docstring):

```python
    Also: Sources/Reasons vocabularies, their disjointness from Statuses and their mention in the section.
```

Contracts of the touched internal functions (unchanged in kind; the docstrings gain only the lines above):

```text
_parse_event_reference(text) -> (schema | None, line map, findings)
  Validates:  none — internal, input is file text read by check_event_log_contract
  Fails with: never raises; a missing '- **Sources:**' / '- **Reasons:**' line becomes a Finding
              "no '- **Sources:**' line" / "no '- **Reasons:**' line" (key "reference", line 1)
  Invariants: pure; the schema is None only when the table, Statuses or Stages is missing (unchanged);
              schema["sources"] / schema["reasons"] are lists ([] when the line is missing)

_event_log_compare(skill_text, ref_text, helper_schema) -> findings
  Validates:  none — internal, inputs read or built by the caller
  Fails with: never raises; new Findings: ("reference", <Statuses line>, "statuses overlap <vocab>: [<v>, ...]")
              and ("skill", <section heading line>, "source|reason '<v>' not named in '## Event log'")
  Invariants: pure; deterministic order (reference, helper comparison, disjointness, skill vocab,
              markers, coverage, mentions)
```

**Implementation Notes:**
- **Why each insert is safe** (spec §2.3, row 1):
  - `EVENT_VOCAB_PREFIX` is read only by `_parse_event_reference`. The missing-line message is built from `key.capitalize()`, which gives `no '- **Sources:**' line` and `no '- **Reasons:**' line` with no new code.
  - The schema stays `None` only when the table, Statuses or Stages is missing. A missing Sources/Reasons line leaves a schema whose lists are `[]`.
  - `_schema_from_helper_json` is untouched. The helper's `schema` keeps exactly three keys, and sources and reasons reach the comparison only as the expanded `from`/`to` sets of the `decision`/`needs-human` rows (compared as sets).
- **Indentation.** Insert (6) at 4 spaces, as a new top-level `if` in the function body. Insert (7) at 8 spaces, as a new `if` inside the existing `if skill_text is not None:` block, after the `if section is None: … elif known is not None: …` chain. It is never an `elif` or `else` of that chain.
- **Mention test.** Search on the raw section text `section[1]`, which keeps backticks. A value counts as named only as `` `value` ``.
- **Expected output after this step: 10 problems.**
  - The logic self-tests (L0-baseline, Le1–Le5) now pass.
  - The real reference has no Sources/Reasons lines yet.
  - The helper is unchanged.
  
  The output is exactly:
  ```
  references/event-log.md:1: event-log contract: no '- **Sources:**' line
  references/event-log.md:1: event-log contract: no '- **Reasons:**' line
  scripts/lint_plugin.py:1: event-log contract: self-test H16-decision: …
  … (one line each for H17, H18, H19, H20, H21, H22, H23)
  lint_plugin: 10 problem(s); plugin version 1.4.1
  ```
  No `self-test L0-baseline` or `self-test Le…` line is printed. No disjointness and no mention finding is printed, because the reference sources/reasons are `[]` and the real statuses and stages are disjoint.

**Done-when:**
- `python3 -I -B -c "import ast; ast.parse(open('scripts/lint_plugin.py').read(), feature_version=(3, 8))"` exits 0.
- `python3 -I scripts/lint_plugin.py` exits 1 and prints exactly the 10 problems above.
- `git diff --numstat main -- scripts/lint_plugin.py` shows `0` deleted lines. `git diff -U0 main -- scripts/lint_plugin.py | grep '^@@'` shows no hunk whose old-file start is ≤ 30.
- `git status --porcelain` is identical before and after the lint run; `test ! -e scripts/__pycache__` succeeds.
- **Non-vacuity of the new logic.** In a scratch copy of the lint (`D=$(mktemp -d ${CLAUDE_JOB_DIR:-$HOME/.cache}/tmp/decision-events/XXXX)`), delete the inserted mention-check block (7) in the copy only. Then run `python3 -I -B "$D/lint_plugin.py" .`. The output contains `self-test Le4-skill-mention: no finding contains`. Record that line in `red-green.md` under `### Lint trajectory`.

---

## Step 2.2 — The helper `scripts/agentic_events.py`: two vocabularies, two types, `--clip`

**Goal:** The helper accepts and validates `decision` and `needs-human` events and offers the optional `--clip` flag (spec §3.2, §3.4, SC-2). Every existing row, exit code and rejection reason is unchanged.

**File(s):** `scripts/agentic_events.py` (modify)

**Types/Signatures:**

```python
"""agentic_events.py — the only writer of the agentic-backlog event log.

Usage:
  python3 -I -B agentic_events.py append --file <path> --item <id> --type <type> \
      --from <value|-> --to <value|-> --ref <value|-> --tick <tick id> [--clip] <<'EOF'
  <summary, one line>
  EOF
  python3 -I -B agentic_events.py schema

'-' means null. The summary is read from stdin; one trailing newline is stripped.
With --clip, control characters become spaces and a summary over 200 characters
is cut to 199 + '…' before validation.
Exit codes: … (unchanged)
"""

# Cell-grammar tokens (spec §3.2): ANY_STATUS / ANY_STAGE / ANY_SOURCE / ANY_REASON
# expand to the whole vocabulary; None is JSON null; any other string is a literal value.
ANY_STATUS = "<status>"
ANY_STAGE = "<stage>"
ANY_SOURCE = "<source>"
ANY_REASON = "<reason>"

STATUSES: Tuple[str, ...] = (...)   # unchanged
STAGES: Tuple[str, ...] = (...)     # unchanged
# Decision sources (Advisor Consultation Protocol) and needs-human reasons.
# Statuses must stay disjoint from Stages, Sources and Reasons (lint check 9).
SOURCES: Tuple[str, ...] = ("advisor-reviewed", "self-decided", "from-input", "from-evidence")
REASONS: Tuple[str, ...] = ("assumption", "deviation", "self-decided", "known-issue", "inline-roles", "manual-step")

TYPES: Dict[str, Tuple[Tuple[Token, ...], Tuple[Token, ...], bool]] = {
    # ... the 12 existing rows, unchanged and in the same order ...
    "decision": ((ANY_STAGE, None), (ANY_SOURCE,), False),
    "needs-human": ((None,), (ANY_REASON,), False),
}


def expand(tokens: Tuple[Token, ...]) -> Set[Optional[str]]:
    """Expand cell-grammar tokens into the allowed value set: ANY_STATUS,
    ANY_STAGE, ANY_SOURCE and ANY_REASON expand to their vocabulary.

    Validates:  none — internal, tokens come from TYPES
    Fails with: never fails
    Invariants: pure
    """


def schema() -> Dict[str, object]:
    """... (existing text) ... Sources and reasons appear only as the expanded
    from/to lists of the rows that use them; the keys stay types, statuses, stages.

    Validates:  none — no input
    Fails with: never fails
    Invariants: pure; the same output on every call; exactly the keys types, statuses, stages
    """


def clip(summary: str) -> str:
    """Replace every character matching CONTROL_RE with a space, then, if the
    result is longer than SUMMARY_MAX characters, keep the first
    SUMMARY_MAX - 1 characters and append '…' (U+2026).

    Validates:  none — the result is validated by validate()
    Fails with: never fails
    Invariants: pure; len(result) <= SUMMARY_MAX when len(summary) >= 1;
                an empty string stays empty
    """


def _build_parser() -> argparse.ArgumentParser:
    # existing options unchanged, plus on the `append` subparser:
    #   app.add_argument("--clip", action="store_true",
    #                    help="replace control characters with spaces and cut the summary to 200 characters")


def main(argv: Optional[List[str]] = None) -> int:
    """... (existing text) ... With --clip, the summary is clip()ped after it is
    read and before validate().
    """
```

Defensive contract of the command-line interface (the exposed symbol; the changes are the `--clip` flag and the two types):

```text
agentic_events.py append --file F --item I --type T --from V|- --to V|- --ref R|- --tick K [--clip]  (stdin: summary)
  Validates:  as in 1.4.1, with T → one of the 14 types; for T = decision: from → a stage or '-',
              to → a source; for T = needs-human: from → '-', to → a reason;
              --clip → optional, no value; applied after reading the summary and before validation
  Fails with: missing/unknown option → exit 2; any validation failure → exit 3, stderr 'rejected: <reason>'
              with the existing reasons only ('from <v> not allowed for <t>', 'to <v> not allowed for <t>',
              'empty summary', …), nothing written; I/O failure → exit 4
  Invariants: without --clip the behaviour is byte-for-byte that of 1.4.1; with --clip a valid run stores a
              summary of 1..200 characters without control characters; an empty summary stays empty and is
              rejected ('empty summary', exit 3); exit 0 ⇒ exactly one new 8-key line

agentic_events.py schema
  Validates:  none
  Fails with: never fails (exit 0)
  Invariants: exactly the keys types, statuses, stages; 14 types; decision.to = the 4 sources,
              needs-human.from = [null], needs-human.to = the 6 reasons (sorted, as every from/to list)
```

**Implementation Notes:**
- **`main()` order:** `summary = read_summary(stream)` → `if args.clip: summary = clip(summary)` → `validate(...)` → `build_event(...)` → `append_line(...)`. `clip` runs inside the existing `try`, but it cannot raise.
- **`clip` body:** `text = CONTROL_RE.sub(" ", summary)`. Then, if `len(text) > SUMMARY_MAX`, set `text = text[:SUMMARY_MAX - 1] + "…"`. Return `text`. With `"a\tb\nc"` this gives `"a b c"`. Note that `read_summary` stripped only the final newline.
- **Stored form.** `json.dumps` keeps `ensure_ascii=True`, so `…` is stored as `…` and decodes back to U+2026. Do not change the `json.dumps` call; the writer guarantee (`", "` / `": "` separators, key order) depends on it.
- **No `choices=`** on the new flag or the existing options (exit codes 2 vs 3 must not change). `action="store_true"` works on Python 3.8.
- **Do not touch** the 12 existing `TYPES` rows, `STATUSES`, `STAGES`, `validate()`'s order and messages, `build_event`, `append_line` or the exit-code constants.
- **Lint interaction.** After this step, H16–H23 pass. The helper's `schema` now has 14 types and the reference still has 12. So the output is exactly:
  ```
  references/event-log.md:1: event-log contract: no '- **Sources:**' line
  references/event-log.md:1: event-log contract: no '- **Reasons:**' line
  references/event-log.md:<table line>: event-log contract: types differ: only in helper [decision, needs-human]; only in reference []
  lint_plugin: 3 problem(s); plugin version 1.4.1
  ```
  If a self-test fails, fix the helper. Never fix the self-test, unless it contradicts spec §3.2–§3.4 or §8.1. In that case stop and report.

**Done-when:**
- `python3 -I -B -c "import ast; ast.parse(open('scripts/agentic_events.py').read(), feature_version=(3, 8))"` exits 0. `grep -nE "^(import|from) " scripts/agentic_events.py` lists only `__future__`, `argparse`, `json`, `os`, `re`, `sys`, `datetime` and `typing`.
- `python3 -I -B scripts/agentic_events.py schema` exits 0 and prints JSON with exactly the keys `stages`, `statuses`, `types`. It has 14 types. `types.decision.to` is `["advisor-reviewed", "from-evidence", "from-input", "self-decided"]`, `types["needs-human"].from` is `[null]`, and `types["needs-human"].to` has the 6 reasons.
- `python3 -I scripts/lint_plugin.py` exits 1 and prints exactly the 3 problems above (no `self-test` line).
- **Fixture replay.** Run a scratch Python script with `python3 -I -B`. For every line of the `events.jsonl` heredoc in `evals/workflow-status-lists-open-needs-human/fixture.sh` (extract it, or run the fixture in a scratch dir), it calls `scripts/agentic_events.py append --file <scratch>/replay.jsonl --item <item> --type <type> --from <from or -> --to <to or -> --ref <ref or -> --tick <tick>` with the summary plus `\n` on stdin. All 28 calls exit 0, and `replay.jsonl` has 28 lines. Record "28/28 replayed" in `red-green.md`.
- `printf 'a\tb\n' | python3 -I -B scripts/agentic_events.py append --file <scratch>/c.jsonl --item x --type needs-human --from - --to deviation --ref - --tick 20261213T000000Z-1 --clip` exits 0 and stores the summary `a b`. The same command without `--clip` exits 3 with `rejected: summary has a control character`.
- `git status --porcelain` is identical before and after the lint run; `test ! -e scripts/__pycache__` succeeds.

---

## Step 2.3 — The schema reference `references/event-log.md`

**Goal:** The reference documents both vocabularies, both tokens, both rows, the vocabulary rule, the field semantics, `--clip`, the writer guarantee, the open rule and the snapshot rule (spec §3.2, §4.1 E, §8.1 Reference, §8.3), in the format check 9 parses.

**File(s):** `references/event-log.md` (modify)

**Types/Signatures:**

Edits, each anchored on quoted existing text:

1. **Vocabularies.** Insert these two lines right after the line that starts ``- **Stages:** `spec` ``, with no blank line between:
   ```markdown
   - **Sources:** `advisor-reviewed`, `self-decided`, `from-input`, `from-evidence`
   - **Reasons:** `assumption`, `deviation`, `self-decided`, `known-issue`, `inline-roles`, `manual-step`
   ```
   Replace the sentence `These are the item statuses and the inflight stages of the agentic-backlog skill.` with:
   > These are the item statuses and the inflight stages of the agentic-backlog skill, the decision sources of the Advisor Consultation Protocol, and the kinds of note a unit in review leaves for the human. Statuses MUST be disjoint from Stages, Sources and Reasons (lint check 9 checks it). A value MAY appear in both Sources and Reasons (`self-decided` does), so a reader MUST key on `type` and `to` together, never on `to` alone.
2. **Cell grammar.** In the `**Cell grammar:**` paragraph, change the token list to: each token is `status` (expands to every status), `stage` (every stage), `source` (every source), `reason` (every reason), `null`, or a backticked literal value (a status or a stage). The rest of the paragraph is unchanged.
3. **Rows.** Append these two rows right after the `` | `infra-retry` | stage | stage | no | `` row, with no blank line between:
   ```markdown
   | `decision` | stage, null | source | no |
   | `needs-human` | null | reason | no |
   ```
4. **Field semantics.** After the paragraph that starts `A **status-carrying event** is`, add:
   ```markdown
   **Decision and needs-human events** are not status-carrying:

   - `decision`: `from` = the stage whose Result reported the decisions, or `null` for the loop's own consultation; `to` = the source; `ref` = the artifact holding the decision log (`spec.md`, `map.md`) or the item's report path; `summary` starts with the count (`2 self-decided decisions in spec`).
   - `needs-human`: `from` = `null`; `to` = the reason; `ref` = the PR URL, or the branch when no PR exists; `summary` starts with the count (`1 known-issue note: <first issue>`).
   ```
5. **Writing an event.**
   - In the bash block, change the third line of the `append` command to `    --ref <value|-> --tick <tick id> [--clip] <<'EOF'`.
   - In the summary bullet, replace `so backticks, quotes and \`$\` are stored verbatim.` with `so backticks, quotes and \`$\` are stored verbatim (with \`--clip\`, control characters become spaces and a summary over 200 characters is cut to 199 + \`…\`).`.
   - Add this bullet after the summary bullet:
     > - `--clip` (optional) runs before validation: every control character becomes a space, then a summary longer than 200 characters keeps its first 199 characters and gets `…` (U+2026). It adds no exit code and no rejection reason; an empty summary is still rejected as `empty summary`. Without `--clip` nothing changes. The loop passes it for `decision` and `needs-human`.
   - Extend the `schema` bullet with: `Sources and reasons appear only as the expanded \`from\`/\`to\` lists of the rows that use them; the keys stay \`types\`, \`statuses\`, \`stages\`.`
6. **Reading the log.** Append these bullets after the existing last bullet (`workflow-status shows the last 10 lines …`):
   ```markdown
   - The writer prints the keys in the fixed order with `json.dumps`' default separators (`", "` and `": "`), so `"item": "<id>", "type": "<type>"` is a fixed substring of every line that a reader can Grep for.
   - **Open rule.** A `needs-human` event of item X on line L is **open** until a later line of item X is a status-carrying event whose `to` is not `in-review` (a `pr-merge`, a `block`, an `unblock`, or a `transition` of a restart or a Reconstruction to another status). Line order is time order: the log is append-only. Because Statuses are disjoint from the other vocabularies, "a later line of X whose `to` is a status other than `in-review`" is an equivalent test. No closing event exists. `decision` events are never open.
   - A `decision` event is a snapshot of one Result: each run of a stage writes its own. Never sum the events of one stage across a relaunch or a re-run.
   - workflow-status lists the open `needs-human` events of the items in review (section Needs human attention).
   ```

Defensive contract: the reference documents the persisted format. Its contract is the helper's (Step 2.2). The file exposes no symbol of its own.

**Implementation Notes:**
- **Parse format** (check 9, after Step 2.1):
  - The vocabulary lines MUST normalize to `- Sources: …` and `- Reasons: …`. Write them exactly as shown.
  - Only the first line per prefix counts, and the Vocabularies section comes first. Still, no other line may start with `- **Sources:**` or `- **Reasons:**`.
  - The two rows MUST be contiguous with the table (a blank line ends it).
  - The rows use the bare tokens `source` and `reason`, never backticked literals: the parser accepts literals only from Statuses and Stages (spec §7).
- The exit-code table is unchanged: there is no new reason.
- No relative markdown links (check 5). The existing `${CLAUDE_PLUGIN_ROOT}/scripts/agentic_events.py` paths stay.
- **Expected output after this step: 12 problems, all on `skills/agentic-backlog/SKILL.md` at the `## Event log` heading line:**
  - `type 'decision' has no 'event: decision' marker in '## Event log'`;
  - `type 'needs-human' has no 'event: needs-human' marker in '## Event log'`;
  - `source 'advisor-reviewed' not named in '## Event log'`, and the same for `self-decided`, `from-input` and `from-evidence` (4);
  - `reason 'assumption' not named in '## Event log'`, and the same for `deviation`, `self-decided`, `known-issue`, `inline-roles` and `manual-step` (6).
  
  No reference or helper finding is expected: the types and the rows are equal, and the vocabularies are disjoint from Statuses.

**Done-when:**
- `python3 -I scripts/lint_plugin.py` exits 1 and prints exactly the 12 problems above. The summary is `lint_plugin: 12 problem(s); plugin version 1.4.1`.
- `grep -c '^- \*\*Sources:\*\*' references/event-log.md` and `grep -c '^- \*\*Reasons:\*\*' references/event-log.md` each print `1`.
- `grep -c '^| `decision` | stage, null | source | no |$' references/event-log.md` and `grep -c '^| `needs-human` | null | reason | no |$' references/event-log.md` each print `1`.
- `grep -n -- '--clip' references/event-log.md` matches the command line and the `--clip` bullet. `grep -n 'Open rule' references/event-log.md` matches once.

---

## Step 2.4 — `skills/agentic-backlog/SKILL.md`: emission points 13 and 14 inside `## Event log`

**Goal:** The loop appends `decision` events from Result counts and its own consultations, and `needs-human` events on every entry into `in-review`. It stores the Spec/Map Results in the report and writes the `Unit merged:` line. All of these rules are written inside `## Event log` only (spec §4.1 A–D, SC-8, NFR-2, NFR-4).

**File(s):** `skills/agentic-backlog/SKILL.md` (modify: the `## Event log` section only)

**Types/Signatures:**

Edits, each anchored on quoted text inside `## Event log`. Every edit is an insertion; no existing line of the section changes.

1. **`--clip` bullet.** Insert this bullet after the existing bullet that starts `- Each status change emits **exactly one** status-carrying event` (it ends with `are not logged.`):
   ```markdown
   - `decision` and `needs-human` events (emission points 13 and 14) add `--clip` to the command above: their
     summaries quote Result text, and `--clip` turns control characters into spaces and cuts a summary over
     200 characters to 199 + `…`. Neither type is status-carrying, so the rule above is unchanged.
   ```
2. **Emission points 13 and 14.** Append right after the existing point `12. \`event: infra-retry\` — …` (before the blank line that precedes `### Logging failures`):

   ```markdown
   13. `event: decision` — how many decisions a stage, or the loop itself, resolved per source. Appended with `--clip`.
       - **After a stage.** Right after the `stage-end` event of stage `spec`, `map`, `refine`, `implement` or `deliver`, read that stage's Result block from the item's report: `spec` → the Agentic Spec Result's `Decisions: <total> (advisor-reviewed: <n>, self-decided: <n>, from-input: <n>, from-evidence: <n>)`; `map` and `refine` → the Agentic ODD Map Result's `Decisions` field (same format); `implement` → the Agentic Implement Result's `Escalations: <total> (advisor-reviewed: <n>, self-decided: <n>)`; `deliver` → the Agentic ODD Deliver Result's `Escalations` field (same format). For each source whose count n > 0, in the order `advisor-reviewed`, `self-decided`, `from-input`, `from-evidence`, append one event: `--type decision --from <stage> --to <source> --ref <ref> --clip`, where `<ref>` is the spec path (`spec`), the map path (`map`, `refine`) or the item's report path (`implement`, `deliver`); summary `<n> <source> decisions in <stage>` (`1 <source> decision in <stage>` when n = 1).
       - This applies to every parsable Result, `BLOCKED` and `PARTIAL` included. A field that is missing or not parsable appends nothing and never fails the unit. Stages `fix-pass`, `gate-build`, `gate-qga`, `push-pr` and `ci` append no decision event.
       - **The loop's own consultations**, after the consultation is recorded in the report: the triage consultation ([Step 3](#step-3--start-the-next-ready-item) item 1, confidence not `high`) appends `--type decision --from - --to <advisor-reviewed | self-decided> --ref <report path> --clip`, summary `1 <source> decision: triage verdict <verdict> (<confidence>)`; the pre-block consultation ([Failure handling](#failure-handling) step 2) appends the same with summary `1 <source> decision: pre-block escalation, <blocked | one targeted fix>`. A `high`-confidence triage appends nothing (no consultation took place).
       - A decision event is a **snapshot**: each run or re-run of a stage appends its own. Consumers MUST NOT sum the events of one stage across a relaunch or a re-run.
   14. `event: needs-human` — the notes a unit in review leaves for the human (the entries under **Needs human attention** in the PR body). Appended with `--clip`.
       - **Trigger.** Right after a status-carrying event that makes the item **enter `in-review`** (its `to` is `in-review` and its `from` is not `in-review`, so `pr-push` never triggers), compute the unit's notes from its [unit Results](#unit-results) and append one event per reason with a count n > 0, in the order `assumption`, `deviation`, `self-decided`, `known-issue`, `inline-roles`:

         | Unit Result field | Reason | n | Summary |
         |-------------------|--------|---|---------|
         | Spec/Map `Open questions for the requester: <count>` | `assumption` | the count | `<n> assumption notes: open questions in <spec.md or map.md>` |
         | Delivery `Deviations from plan:` / `Deviations from card:` other than `none` | `deviation` | the number of listed deviations | `<n> deviation notes: <first deviation>` |
         | Spec/Map `Decisions` self-decided count + delivery `Escalations` self-decided count | `self-decided` | the sum | `<n> self-decided notes: <first self-decided escalation line, or "decisions in <spec.md or map.md>">` |
         | Delivery `Known issues:` other than `none` | `known-issue` | the number of listed issues | `<n> known-issue notes: <first issue>` |
         | Delivery `Execution:` present and not `delegated` | `inline-roles` | 1 | `1 inline-roles note: delivered with inline roles; quality gate ran delegated` |

         Every event: `--type needs-human --from - --to <reason> --ref <PR url, or the branch when no PR exists> --clip`; n = 1 uses `note`. A block that is absent contributes nothing (e.g. the map-only refine PR of Step 2 item 3 has no delivery Result).
       - **Entries into `in-review`:**
         - `pr-open` ([Push and PR](#push-and-pr); the refine PR of Step 2 item 3; Step 1b item 4): the full set; `ref` = the PR URL.
         - `transition` → `in-review` of [Step 1b](#step-1b--resume-unblocked-items) `failed_stage: ci`: the full set, recomputed; `ref` = the state `pr`.
         - `transition` → `in-review` when no PR can be opened (no remote, or `gh` not authenticated): the full set, plus one `manual-step` event with summary `1 manual-step note: no PR opened: <reason>`; `ref` = the branch.
         - `transition` → `in-review` of [Reconstruction](#file-source): nothing (no unit Results are known).
       - **`manual-step` on a failed mark-ready.** When the loop cannot mark a PR ready (the "Mark ready / back to draft" row of [Remote operations](#remote-operations) has no REST equivalent, rule (f) of REST mode, or a configured `remote.mark_ready` request failed), records it under **Needs human attention**, and the item's status after the change is `in-review`, append one `manual-step` event with summary `1 manual-step note: PR not marked ready: <reason>` and `ref` = the PR URL, right after the entry event's needs-human events. A failed back-to-draft on a block appends nothing (the `block` event covers it).
       - Because every entry into `in-review` triggers, notes closed by a `block` are appended again when the item returns to `in-review`. A needs-human event stays **open** until a later status-carrying event of the item has a `to` other than `in-review` (the open rule of `${CLAUDE_PLUGIN_ROOT}/references/event-log.md`, Reading the log); no closing event exists.
   ```
3. **New subsection `### Unit Results`.** Insert it after the emission-points list and before `### Logging failures`:

   ```markdown
   ### Unit Results

   Emission points 13 and 14 read Result blocks from the item's report:

   - **Results in the report.** When the loop persists the outcome of stage `spec`, `map` or `refine`, it stores that skill's Result block (the Agentic Spec Result or the Agentic ODD Map Result) in the item's report, before the stage commit. The delivery Results are already stored there.
   - **`Unit merged:` line.** When the loop advances an item after its PR merged ([Step 1](#step-1--service-open-prs), merged by the loop or by a human), it appends the line `Unit merged: <PR url>` to the item's report.
   - The **unit Results** are read from the part of the item's report after its latest `Unit merged:` line (the whole report when there is none): the latest delivery Result (Agentic Implement Result or Agentic ODD Deliver Result) and the latest Agentic Spec Result or Agentic ODD Map Result. A block absent from that part contributes nothing. A report written before this rule has no `Unit merged:` line, so its whole report counts (an earlier unit's notes may repeat once).
   ```

Defensive contract of the loop's new emission behaviour (exposed: the persisted log lines and report lines):

```text
Emission point 13 (`event: decision`)
  Validates:  the counts come from the stage's Result block; a missing or unparsable field → no event;
              every event goes through agentic_events.py with --clip (the helper validates type, from, to)
  Fails with: helper failure → the existing Logging failures rule (report line `event log: decision not
              written (<reason>)`, `event log` in Fallbacks used); never fails, blocks or retries the unit
  Invariants: ≤ 4 events per stage run (+1 per loop consultation); one snapshot per run, never summed;
              not status-carrying (the exactly-one-status-carrying-event rule is unchanged)

Emission point 14 (`event: needs-human`)
  Validates:  emitted only right after a status-carrying event with to = in-review and from ≠ in-review;
              counts come from the unit Results (after the latest `Unit merged:` line); an absent block → nothing
  Fails with: helper failure → the Logging failures rule; never fails, blocks or retries the unit
  Invariants: ≤ 5 reason events per entry into review, + ≤ 1 manual-step for a missing PR or a failed mark-ready; Reconstruction emits
              none; open until a later status-carrying event of the item leaves in-review; not status-carrying

`Unit merged: <PR url>` report line, Spec/Map Results in the report
  Validates:  written when the item is advanced after a merge / when the spec, map or refine outcome is persisted
  Fails with: n/a — a report append; a missing line only widens the unit Results to the whole report (EC-17)
  Invariants: the latest `Unit merged:` line bounds the unit Results
```

**Implementation Notes:**
- **Markers.** Exactly one new marker each: `` `event: decision` `` in point 13 and `` `event: needs-human` `` in point 14. Write no other `` `event: …` `` text anywhere in the file. A placeholder with `<…>` is never a marker.
- **Mentions.** Every source and reason MUST appear as a backticked literal inside the section. Point 13 names the four sources in their order. Point 14's table and the `manual-step` bullets name the six reasons. A `<advisor-reviewed | self-decided>` placeholder does not count as a mention; the order list does.
- **The `manual-step` reason** is not in the table's emission order, because it comes only from the no-PR entry and the failed mark-ready bullet. Its total stays within NFR-4 (≤ 6 needs-human per entry, + 1 `manual-step`).
- **No heading-like lines.** Never start a line with `## Agentic … Result`: check 6 treats a line-start `## Agentic … Result` as a Result heading and requires it to be unique across the repo. The text above names the blocks in prose.
- **No `"stage":` line** and no edit to the `Loop-managed fields per item:` line (check 9 reads both).
- **Anchors used** (check 5): `#step-3--start-the-next-ready-item`, `#failure-handling`, `#unit-results` (the new subsection), `#push-and-pr`, `#step-1b--resume-unblocked-items`, `#file-source`, `#remote-operations`, `#step-1--service-open-prs`. Verify each against the headings before writing.
- **Nested table.** Indent the table in point 14 to the content column of its `**Trigger.**` bullet, as shown, with a blank line before and after it, so it renders inside that bullet and the list continues. Existing points 1–12 use a 3-space continuation indent; points 13 and 14 have two-digit numbers, so their sub-bullets start at 4 spaces.
- **Placement.** Points 13 and 14 continue the ordered list 1–12 in `### Emission points`. `### Unit Results` sits between `### Emission points` and `### Logging failures`, so it stays inside `## Event log` for `_section`.
- **Invariant walk (inspection, SC-8, NFR-4).** For each entry into `in-review` listed in point 14, confirm it names the `ref` and whether the full set or nothing is emitted. Record a short table in `red-green.md` under `## Green` → `### SC-8 emission walk`: each trigger (pr-open ×3, Step 1b ci transition, no-PR transition, Reconstruction, failed mark-ready) → `ref` → events.

**Done-when:**
- `python3 -I scripts/lint_plugin.py` exits 0 and prints `lint_plugin: 0 problem(s); plugin version 1.4.1`.
- `grep -c '`event: ' skills/agentic-backlog/SKILL.md` prints `14`.
- `git diff --numstat main -- skills/agentic-backlog/SKILL.md` shows `0` deleted lines. Every hunk of `git diff -U0 main -- skills/agentic-backlog/SKILL.md` starts at a new-file line between the line of `^## Event log$` and the line of `^## Tick start` (from `grep -n`).
- For every value `v` of the Sources and Reasons, `` grep -c "\`v\`" `` on the extracted `## Event log` section is ≥ 1. Check 9 enforces this; the lint result above proves it.
- `grep -n '^### Unit Results$' skills/agentic-backlog/SKILL.md` matches once, and `grep -n 'Unit merged: <PR url>' skills/agentic-backlog/SKILL.md` matches at least once.
- `red-green.md` contains the SC-8 emission walk.

---

## Step 2.5 — `skills/workflow-status/SKILL.md`: step 6 and the open needs-human bullet

**Goal:** `workflow-status` lists every open needs-human event of the items in review, with one Grep. The lines are fixed English, and nothing is printed when no event is open (spec §4.1 F, SC-3, SC-4, NFR-5).

**File(s):** `skills/workflow-status/SKILL.md` (modify: two insertions only)

**Types/Signatures:**

1. **Step 6 of `## Reading the event log`.** Append after point 5 (the paragraph that ends `Read that table; do not assume the list.`), before the blank line that precedes `## Inconsistency checks`:

   ```markdown
   6. **Open needs-human events.** Skip this step when the log is absent or empty.
      1. Collect the items in review. File source: the items whose `state.json` status is `in-review`. GitHub
         source: the issues labeled `agent:in-review` in the issue list already read; if `gh` was not
         available, write "open needs-human events: not checked" and skip. No item in review → skip (no Grep).
      2. Run **one** Grep on the file `.agentic-backlog/events.jsonl` itself (output mode `content`, line numbers
         on, no head limit) with the pattern
         `"item": "(<id1>|<id2>|…)", "type": "(needs-human|<status-carrying types>)"`: one alternative per item
         in review, with regex metacharacters escaped (`.` becomes `\.`), and the status-carrying types of point 5.
         The writer always puts `"item": "<id>", "type": "<type>"` next to each other with exactly these
         separators, so this one Grep finds every line the rule needs, however old.
      3. Per item, find its last line (by line number) whose `to` is a status other than `in-review`. Its
         `needs-human` lines after that line are **open**; earlier ones are closed (by a merge, a block, an
         unblock or a restart). With no such line, all its `needs-human` lines are open. `decision` events are
         never open.
      4. If the Grep output is truncated, set the Result `Status` to `PARTIAL` with
         `Error: event log needs-human events not fully read`, and list what was read.
      5. A log with no `needs-human` event gives no open event, no inconsistency and no error. Section 7 shows
         `decision` and `needs-human` rows like any other event. Neither type is status-carrying, so the event
         log vs state rule is unchanged.
   ```
2. **New last bullet of `### 2. Needs human attention`.** Insert after the existing bullet `- **Inconsistencies** from the checks above.`:

   ```markdown
   - **Open needs-human events** (step 6 of [Reading the event log](#reading-the-event-log)): one line per open event, oldest first, exactly `needs-human event open: <item> — <reason> — <summary> (<ts>)`. The phrase `needs-human event open` is fixed English whatever the report language, and it is written only on these lines: never for a closed event, never in a negation, a heading, a summary sentence or an empty state. Each open event also appears on the Result's `Needs human attention` line as `needs-human — <item> — <reason>` and counts in its `<n>`. With no open event this bullet prints nothing.
   ```

Defensive contract of the reader extension (exposed: the report lines and the Result counts):

```text
workflow-status — open needs-human events
  Validates:  only items whose status is in-review (state.json, or the agent:in-review label); each line read
              → the existing Parse rule of point 4 (8 keys); item ids escaped in the Grep pattern
  Fails with: log absent/empty or no item in review → nothing (no Grep); GitHub source without gh →
              "open needs-human events: not checked"; truncated Grep output → Status PARTIAL with
              "Error: event log needs-human events not fully read"; none of these is an error of the run
  Invariants: read-only (Read and Grep only); exactly 1 Grep per run when an item is in review, 0 otherwise;
              the fixed phrase appears only on open-event lines; the Result template is unchanged;
              a 1.4.1 log produces no open line
```

**Implementation Notes:**
- **Exactly two insertions.** Do not touch:
  - the step-1 bullets of `## What you read`;
  - the **Blocked** bullet, or any other existing bullet of section 2;
  - `### 7. Recent activity`;
  - the `## Workflow Status Result` template (the Result line's `<n>` already counts every kind; the `needs-human — <item> — <reason>` form is stated in the bullet).
  
  PR #14 edits the step-1 bullets, the Blocked bullet and adds a section 8. These two insertions are separated from those hunks by unchanged lines.
- **The status-carrying types** are taken from point 5 (the reference's type table, read at run time): `transition`, `pr-open`, `pr-push`, `pr-merge`, `block`, `unblock`. Do not hard-code the list in the skill text.
- **Grep tool parameters.** Content mode, `-n` on, and no `head_limit` (or the largest the tool allows). The path is the file itself, not the folder: the folder is git-excluded and Glob does not list it.
- **Negative-grader safety.** The wording forbids the fixed phrase for closed events and in negations. A line such as "no needs-human event open for export-pdf" would trip `closed-by-block-not-listed`.
- **Anchors.** `[Reading the event log](#reading-the-event-log)` resolves (check 5).

**Done-when:**
- `python3 -I scripts/lint_plugin.py` exits 0.
- `git diff --numstat main -- skills/workflow-status/SKILL.md` shows `0` deleted lines. `git diff -U0 main -- skills/workflow-status/SKILL.md | grep -c '^@@'` prints `2`.
- `grep -n '^6\. \*\*Open needs-human events\.\*\*' skills/workflow-status/SKILL.md` matches once. `grep -c 'needs-human event open: <item> — <reason> — <summary> (<ts>)' skills/workflow-status/SKILL.md` prints `1`. `grep -n 'open needs-human events: not checked' skills/workflow-status/SKILL.md` matches once.
- The `## Workflow Status Result` block is byte-identical to `main`: `diff <(git show main:skills/workflow-status/SKILL.md | sed -n '/^## Workflow Status Result/,/^```$/p') <(sed -n '/^## Workflow Status Result/,/^```$/p' skills/workflow-status/SKILL.md)` prints nothing.
