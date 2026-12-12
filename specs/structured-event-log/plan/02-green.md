# Phase 2 — Green: helper, reference, loop, reader (Sequential)

This phase writes the event-log contract. It starts only when Phase 1 is complete and both red observations are in `specs/structured-event-log/red-green.md`. The check-9 problem count falls from 3 to 0 across Steps 2.1–2.3 (2 → 1 → 0). Until Step 2.3 the lint exits 1 **by design**, and each step passes when the lint prints exactly the problem set its Done-when names. No eval is run in this phase (Phase 3 runs them).

Edits to existing files are anchored on quoted text. Do not renumber existing numbered lists. Do not change any existing Result field's name, order or enum values. Do not touch the `status` enumeration on the "Loop-managed fields per item:" line or the `"stage":` line of the inflight block (check 9 reads them).

---

## Step 2.1 — The helper `scripts/agentic_events.py`

**Goal:** One stdlib-only executable that is the only writer of `.agentic-backlog/events.jsonl` and the only executable copy of the schema (spec §2, §3.2–§3.4, SC-3).

**File(s):** `scripts/agentic_events.py` (create, mode 755)

**Types/Signatures:**

```python
#!/usr/bin/env python3
"""agentic_events.py — the only writer of the agentic-backlog event log.

Usage:
  python3 -I -B agentic_events.py append --file <path> --item <id> --type <type> \
      --from <value|-> --to <value|-> --ref <value|-> --tick <tick id> <<'EOF'
  <summary, one line>
  EOF
  python3 -I -B agentic_events.py schema

'-' means null. The summary is read from stdin; one trailing newline is stripped.
Exit codes: 0 appended one line / printed the schema; 2 usage error (argparse);
3 rejected, nothing written (stderr 'rejected: <reason>'); 4 I/O error
(stderr 'io error: <message>'). Schema reference: references/event-log.md.
Standard library only; Python >= 3.8.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from typing import BinaryIO, Dict, List, Optional, Set, Tuple

# Cell-grammar tokens (spec §3.2): ANY_STATUS / ANY_STAGE expand to the whole
# vocabulary; None is JSON null; any other string is a literal value.
ANY_STATUS = "<status>"
ANY_STAGE = "<stage>"

STATUSES: Tuple[str, ...] = (
    "ready", "triaged", "in-progress", "in-review", "done", "blocked", "needs-input", "split",
)
STAGES: Tuple[str, ...] = (
    "spec", "map", "refine", "deliver", "implement", "fix-pass", "gate-build", "gate-qga", "push-pr", "ci",
)

Token = Optional[str]
# type -> (from tokens, to tokens, status_carrying). Must equal the table in
# references/event-log.md; lint check 9 compares them.
TYPES: Dict[str, Tuple[Tuple[Token, ...], Tuple[Token, ...], bool]] = {
    "transition": ((ANY_STATUS, None), (ANY_STATUS,), True),
    "stage-start": ((ANY_STAGE, None), (ANY_STAGE,), False),
    "stage-end": ((ANY_STAGE,), (None,), False),
    "gate-pass": (("gate-build", "gate-qga"), (None,), False),
    "gate-fail": (("implement", "deliver", "fix-pass", "gate-build", "gate-qga", "ci"), (None,), False),
    "pr-open": (("in-progress", "blocked"), ("in-review",), True),
    "pr-push": (("in-review",), ("in-review",), True),
    "pr-merge": (("in-review",), ("done", "triaged"), True),
    "block": ((ANY_STATUS,), ("blocked",), True),
    "unblock": (("blocked", "needs-input"), (ANY_STATUS,), True),
    "relaunch": ((ANY_STAGE,), (ANY_STAGE,), False),
    "infra-retry": ((ANY_STAGE,), (ANY_STAGE,), False),
}

EVENT_KEYS: Tuple[str, ...] = ("ts", "item", "type", "from", "to", "ref", "summary", "tick")
ITEM_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")      # fullmatch
TICK_RE = re.compile(r"\d{8}T\d{6}Z-\d+", re.ASCII)          # fullmatch; ASCII digits only
SUMMARY_MAX = 200
CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]")
EXIT_OK, EXIT_USAGE, EXIT_REJECTED, EXIT_IO = 0, 2, 3, 4


class Rejected(Exception):
    """A validation rejection; str(exc) is the reason after 'rejected: '."""


def expand(tokens: Tuple[Token, ...]) -> Set[Optional[str]]:
    """Expand cell-grammar tokens into the allowed value set.

    Validates:  none — internal, tokens come from TYPES
    Fails with: never fails
    Invariants: pure
    """


def schema() -> Dict[str, object]:
    """The schema as printed by `schema`: {"types": {t: {"from": [...],
    "to": [...], "status_carrying": bool}}, "statuses": [...], "stages": [...]}.
    Each from/to list holds the allowed strings sorted ascending, then null
    last when the type allows it.

    Validates:  none — no input
    Fails with: never fails
    Invariants: pure; the same output on every call
    """


def read_summary(stream: BinaryIO) -> str:
    """Read stdin bytes, decode UTF-8 (errors='replace': an invalid byte becomes
    U+FFFD and is stored, not rejected), strip exactly one trailing '\\n'.

    Validates:  none — the result is validated by validate()
    Fails with: OSError on a read failure (main() maps it to exit 4)
    Invariants: never strips more than one newline; never strips spaces
    """


def validate(item: str, type_name: str, from_v: Optional[str], to_v: Optional[str],
             summary: str, tick: str) -> None:
    """Validate one event, in this order (the first failure wins):
    item, tick, type, both-null, from, to, summary (empty, control char, length).

    Validates:  item → ITEM_RE fullmatch; tick → TICK_RE fullmatch;
                type_name → a key of TYPES; from_v/to_v → not both None, each in
                expand() of its cell; summary → 1..SUMMARY_MAX chars, no char in
                U+0000–U+001F or U+007F
    Fails with: Rejected("bad item <v>") | Rejected("bad tick <v>") |
                Rejected("unknown type <t>") | Rejected("both from and to are null") |
                Rejected("from <v> not allowed for <t>") | Rejected("to <v> not allowed for <t>") |
                Rejected("empty summary") | Rejected("summary has a control character") |
                Rejected("summary longer than 200")
                (<v> for a null from/to is the word 'null')
    Invariants: pure; no I/O
    """


def build_event(item: str, type_name: str, from_v: Optional[str], to_v: Optional[str],
                ref: Optional[str], summary: str, tick: str) -> Dict[str, Optional[str]]:
    """The event dict, keys in EVENT_KEYS order, `ts` = now in UTC as
    '%Y-%m-%dT%H:%M:%SZ' (datetime.now(timezone.utc)).

    Validates:  none — internal, inputs validated by validate()
    Fails with: never fails
    Invariants: exactly the 8 keys, in order
    """


def append_line(path: str, line: str) -> None:
    """Append `line` + '\\n' with ONE write() on a file opened in append mode
    (encoding utf-8). If the file exists, is non-empty and its last byte is not
    '\\n', the written data starts with '\\n' (truncated-line repair). Never
    creates the parent directory.

    Validates:  none — internal, line built by build_event + json.dumps
    Fails with: OSError (missing directory, permission, disk full) → main() exit 4
    Invariants: at most one write() call on the log; nothing else is touched
    """


def main(argv: Optional[List[str]] = None) -> int:
    """Entry point. Subcommands `append` and `schema` (argparse, subparsers
    required). Returns the exit code; prints 'rejected: <reason>' or
    'io error: <message>' on stderr.

    Validates:  argv → argparse (missing/unknown option → SystemExit(2));
                append values → validate()
    Fails with: 2 usage | 3 Rejected (nothing written) | 4 OSError
    Invariants: exit 0 for `append` means exactly one line was appended and
                stdout is empty; any non-zero exit means the log is unchanged
                (exit 4: best effort — a full disk can still leave a truncated line)
    """


if __name__ == "__main__":
    sys.exit(main())
```

Defensive contract of the command-line interface (the exposed symbol):

```text
agentic_events.py append --file F --item I --type T --from V|- --to V|- --ref R|- --tick K  (stdin: summary)
  Validates:  I → ^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$; K → ^\d{8}T\d{6}Z-\d+$ (ASCII digits);
              T → one of the 12 types; V (from/to) → not both '-', each in the type's cell set;
              summary → UTF-8 decoded, one trailing newline stripped, 1..200 chars, no U+0000–U+001F/U+007F;
              R → any string or '-' (null); F → any path (its directory must exist)
  Fails with: missing/unknown option → exit 2 (argparse usage on stderr);
              any validation failure → exit 3, stderr 'rejected: <reason>' (spec §3.3 reasons), nothing written;
              cannot open/read/write F → exit 4, stderr 'io error: <message>'
  Invariants: exit 0 ⇒ exactly one new line, a JSON object with exactly the 8 keys in order; stdout empty;
              a non-empty F not ending in '\n' gets a '\n' before the new line; the directory is never created

agentic_events.py schema
  Validates:  none — no arguments
  Fails with: never fails (exit 0)
  Invariants: stdout is one JSON document, json.dumps(schema(), sort_keys=True); identical on every run
```

**Implementation Notes:**
- **argparse traps.** No `choices=` on `--type`, `--from` or `--to`: argparse would exit 2, and the spec requires exit 3 with `unknown type <t>` / `from <v> not allowed…`. `--from` needs `dest="from_v"` (`from` is a keyword); use `dest="to_v"` for symmetry. Mark every `append` option `required=True`. `add_subparsers(dest="cmd", required=True)` is fine on 3.7+. A lone `-` is accepted by argparse as an option value. Values starting with `-` followed by letters are not; the loop's values never start with `-`.
- **Null mapping.** `-` → `None` for `--from`, `--to`, `--ref`. The literal string `null` is NOT null: `--to null` is rejected as `to null not allowed for <t>`.
- **Flow of `append`.** `summary = read_summary(sys.stdin.buffer)` → `validate(...)` → `line = json.dumps(build_event(...))` (default separators `", "`/`": "`, `ensure_ascii=True`, no `sort_keys`: insertion order is the key order) → `append_line(args.file, line)`. Catch `Rejected` → stderr `rejected: <reason>`, return 3. Catch `OSError` (from the read or the write) → stderr `io error: <message>`, return 4. Validation completes before the file is opened, so a rejection writes nothing.
- **Repair check.** In `append_line`: if `os.path.exists(path)`, open it `"rb"`, `seek(0, os.SEEK_END)`; when `tell() > 0`, `seek(-1, os.SEEK_END)` and read one byte; the prefix is `"\n"` when that byte is not `b"\n"`, else `""`. Then open `"a"` and do `fh.write(prefix + line + "\n")` once. A missing directory raises `FileNotFoundError` at the `"a"` open → exit 4 (EC-1).
- **Regex anchoring.** Use `re.fullmatch` (a `$` anchor would accept a trailing newline). `TICK_RE` uses `re.ASCII` so `\d` means `[0-9]`, the reading of spec §3.2.
- **`schema` output** is `json.dumps(schema(), sort_keys=True)` + newline on stdout. The from/to lists are sorted strings, then `null`; `statuses` and `stages` are in vocabulary order. Check 9 compares from/to as sets and the vocabularies as ordered lists.
- **3.8 compatibility.** See the Conventions in `00-overview.md`. `datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")` works on 3.8.
- **Lint interaction.** After this step check 9 runs `schema` (no reference yet → no comparison) and the 17 helper self-tests of Step 1.1. All must pass. If a self-test fails, fix the helper, never the self-test, unless the self-test contradicts spec §3.2–§3.4. In that case stop and report.

**Done-when:**
- `python3 -I -B -c "import ast; ast.parse(open('scripts/agentic_events.py').read(), feature_version=(3, 8))"` exits 0, and `grep -nE "^(import|from) " scripts/agentic_events.py` lists only standard-library modules (`__future__`, `argparse`, `json`, `os`, `re`, `sys`, `datetime`, `typing`).
- `python3 -I -B scripts/agentic_events.py schema` exits 0 and prints JSON with 12 types, 8 statuses and 10 stages.
- `python3 -I scripts/lint_plugin.py` exits 1 and prints exactly these 2 problems (no `self-test` line):
  ```
  references/event-log.md:1: event-log contract: references/event-log.md does not exist
  skills/agentic-backlog/SKILL.md:1: event-log contract: no '## Event log' section
  ```
- `git status --porcelain` is identical before and after the lint run; `test ! -e scripts/__pycache__` succeeds.

---

## Step 2.2 — The schema reference `references/event-log.md`

**Goal:** The one human-readable definition of the event line, vocabularies, type table, write command, exit codes and reading rules (spec §8.3), in the format check 9 parses.

**File(s):** `references/event-log.md` (create)

**Types/Signatures:**

Required structure — exactly these level-2 sections, in this order:

~~~markdown
# Event log

<2–3 sentences: `.agentic-backlog/events.jsonl` at the repository root is the append-only, machine-readable
history of what the agentic-backlog loop did to each item. It is advisory: `.agentic-backlog/state.json`
stays authoritative. The only writer is `${CLAUDE_PLUGIN_ROOT}/scripts/agentic_events.py`. Its constants are
the only executable copy of the schema. Lint check 9 keeps this file, the helper and the agentic-backlog
skill identical. The folder is git-excluded, so the log is local to one machine (also for the GitHub source).>

## Event line

One JSON object per line, keys in this order, no other keys:

```json
{"ts": "2026-12-12T17:05:00Z", "item": "P141-events", "type": "stage-start", "from": null, "to": "spec", "ref": "agent/P141-events", "summary": "spec stage started", "tick": "20261212T170455Z-178828"}
```

| Field | Rule |
|-------|------|
| `ts` | set by the helper, UTC, `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$` |
| `item` | `^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$` |
| `type` | one of the types below |
| `from`, `to` | string or `null`; never both `null`; values per the type table |
| `ref` | string or `null` — branch, PR URL, commit sha or report path |
| `summary` | 1–200 characters, no control characters (U+0000–U+001F, U+007F) |
| `tick` | the tick id `YYYYMMDDTHHMMSSZ-<pid>`, `^\d{8}T\d{6}Z-\d+$` |

## Vocabularies

- **Statuses:** `ready`, `triaged`, `in-progress`, `in-review`, `done`, `blocked`, `needs-input`, `split`
- **Stages:** `spec`, `map`, `refine`, `deliver`, `implement`, `fix-pass`, `gate-build`, `gate-qga`, `push-pr`, `ci`

<one sentence: these are the item statuses and the inflight stages of the agentic-backlog skill.>

## Types

**Cell grammar:** <verbatim from spec §3.2: comma-separated tokens; `status`, `stage`, `null`, or a backticked literal; union; `status_carrying` is `yes` or `no`.>

| type | from | to | status_carrying |
|------|------|----|-----------------|
<the 12 rows of spec §3.2, verbatim>

A **status-carrying event** is an event whose type has `yes` in `status_carrying`; its `to` is the item's new status.
Each status change emits exactly one status-carrying event. Where each type is emitted is defined in the
agentic-backlog skill, section `## Event log`.

## Writing an event

```bash
python3 -I -B ${CLAUDE_PLUGIN_ROOT}/scripts/agentic_events.py append \
    --file <path> --item <id> --type <type> --from <value|-> --to <value|-> \
    --ref <value|-> --tick <tick id> <<'EOF'
<summary, one line>
EOF
python3 -I -B ${CLAUDE_PLUGIN_ROOT}/scripts/agentic_events.py schema
```

<bullets, from spec §3.4: `-` means null; the summary goes on stdin as a quoted heredoc, never through `echo`,
so backticks, quotes and `$` are stored verbatim; one trailing newline is stripped; the helper never creates the
directory; one write in append mode, and a non-empty file without a final newline first gets one; stdlib only,
Python ≥ 3.8. `schema` prints one JSON document with sorted keys: {"types": {...}, "statuses": [...], "stages": [...]}.>

## Exit codes

| Exit | Meaning | Output |
|------|---------|--------|
<the 4 rows of spec §3.3, verbatim, including the full list of rejection reasons>

## Reading the log

<bullets: skip a line that is not a JSON object with exactly the 8 keys (a crash can truncate the last line) and
count it as malformed; newest events are at the end; the log may be incomplete (a logging failure never stops the
loop, and human edits of state.json write no events), so a disagreement with state.json is reported, never
"fixed"; workflow-status shows the last 10 lines (section Recent activity) and applies one inconsistency rule.>
~~~

Defensive contract: the reference documents the persisted format; its contract is the helper's (Step 2.1). The file exposes no symbol of its own.

**Implementation Notes:**
- The vocabulary lines and the table header must match check 9's parse format exactly (`- **Statuses:**`, `- **Stages:**`, `| type | from | to | status_carrying |`). Copy the 12 rows from spec §3.2 character for character (backticked literals, bare `status`/`stage`/`null`).
- The two `${CLAUDE_PLUGIN_ROOT}/scripts/agentic_events.py` paths are checked by lint check 4; the helper exists since Step 2.1.
- No relative markdown links (check 5 would scan them). Plain text names for the skill and its section.
- Keep it short (≤ ~90 lines). It is the schema reference, not a tutorial.

**Done-when:**
- `python3 -I scripts/lint_plugin.py` exits 1 and prints exactly 1 problem:
  ```
  skills/agentic-backlog/SKILL.md:1: event-log contract: no '## Event log' section
  ```
  (no comparison problem: helper ↔ reference ↔ skill vocabularies agree; no `self-test` line).
- `grep -c '^| `' references/event-log.md` counts the 12 type rows plus the field table rows; `grep -n '^- \*\*Statuses:\*\*' references/event-log.md` and `grep -n '^- \*\*Stages:\*\*' references/event-log.md` each match once.

---

## Step 2.3 — `skills/agentic-backlog/SKILL.md`: tick id, `## Event log` section, Fallbacks used

**Goal:** The loop computes a tick id, appends one event through the helper at each of the 12 emission points (spec §4.1 flows A–C, SC-5), and reports a logging failure without failing the unit.

**File(s):** `skills/agentic-backlog/SKILL.md` (modify)

**Types/Signatures:**

Edits, each anchored on quoted existing text:

1. **Global field.** In the paragraph that starts `Loop-managed fields per item:`, replace
   `Also keep, globally: \`consecutive_blocked\` (for the circuit breaker) and \`inflight\` (the write-ahead record of the stage being run — see [Inflight registry](#inflight-registry)).`
   with the same sentence plus `, and \`tick\` (the current tick id — see [Event log](#event-log))` before the final period. Do not touch the `status` enumeration earlier on that line.
2. **File source.** After the bullet that starts `- Loop-managed state lives in **\`.agentic-backlog/state.json\`**`, append to that bullet the sentence: `The [event log](#event-log) is **\`.agentic-backlog/events.jsonl\`** (also for the GitHub source).`
3. **state.json shape.** In the `state.json` JSON example, insert the line `"tick": "20261212T170455Z-178828",` right after `"consecutive_blocked": 0,`.
4. **Missing tick.** After the bullet that starts `- **Version 1 files**`, add the bullet:
   `- **\`tick\`** (global) is the id of the running tick, written at tick start ([Event log](#event-log)). A file without it is read as "no tick id"; the version stays 2.`
5. **Tick id (flow A).** In tick-start step 3, the list after `After this check the tick may write:` gets a new **first** bullet (the existing bullets keep their order and text):
   `- compute the tick id \`YYYYMMDDTHHMMSSZ-<pid>\` — this tick's UTC start time (\`date -u +%Y%m%dT%H%M%SZ\`, taken once when the tick starts) and the owner pid of the [Inflight registry](#inflight-registry) — and write it to \`state.json\` as \`tick\`. Every event of this tick reads it from there;`
6. **New section** `## Event log`, inserted after the `## Stage commits` section and before `## Tick start — reconciliation and preconditions`. Content below.
7. **Result.** Replace the line
   `- **Fallbacks used:** <REST fallbacks used this tick, or "none">`
   with
   `- **Fallbacks used:** <REST fallbacks used this tick, and "event log" when an event could not be written, or "none">`
8. **Rules.** Add one bullet after `- **Record every stage in \`inflight\` before starting it**…`:
   `- **Write the event log only through \`agentic_events.py\`**, never by hand. A logging failure never fails, blocks or retries a unit ([Event log](#event-log)).`

New section (structure and required content; wording may be tightened, but every marker, rule and emission point stays):

~~~markdown
## Event log

Every item-level change is appended to **`.agentic-backlog/events.jsonl`**, an append-only history that
dashboards read. It is advisory: `state.json` stays authoritative. The schema (fields, vocabularies, the
type table, exit codes) is `${CLAUDE_PLUGIN_ROOT}/references/event-log.md`. Never write the file yourself:
append only through the helper, which validates every event and rejects malformed ones.

```bash
python3 -I -B ${CLAUDE_PLUGIN_ROOT}/scripts/agentic_events.py append \
  --file "$(git rev-parse --show-toplevel)/.agentic-backlog/events.jsonl" \
  --item <id> --type <type> --from <value|-> --to <value|-> --ref <value|-> \
  --tick <tick from state.json> <<'EOF'
<summary: one line, at most 200 characters, no tabs>
EOF
```

- `-` means null. `--tick` is the `tick` written at tick-start step 3. Pass the summary only as the quoted
  heredoc above (never `echo "…"`), so backticks, quotes and `$` are stored as written.
- Append **after** the change is persisted in `state.json` (or the label is written), so the log never
  records a change that did not happen.
- Each status change emits **exactly one** status-carrying event, typed by its cause (below). Tick-level
  facts (IDLE, STOPPED, the circuit breaker) are not logged.

### Emission points

1. `event: transition` — every item status change not covered by a more specific type:
   - triage ([Step 3](#step-3--start-the-next-ready-item) item 1): `from` null → the status triage leaves: `triaged`, `needs-input` or `split`;
   - the start of a unit (Step 2 item 1, Step 3 SDD/ODD item 1): `triaged` → `in-progress`;
   - [Reconstruction](#file-source): `from` null → the reconstructed status;
   - any other change, e.g. Step 2 item 3 `in-progress` → `needs-input`, or Step 1b `failed_stage: ci` `in-progress` → `in-review`.
2. `event: stage-start` — when an `inflight` entry is written or moved to a new stage ([Inflight registry](#inflight-registry)); `from` = the previous stage or null, `to` = the new stage. A relaunch or an infra retry emits `relaunch` / `infra-retry` instead.
3. `event: stage-end` — when a non-gate stage's outcome is persisted (`spec`, `map`, `refine`, `deliver`, `implement`, `fix-pass`, `push-pr`, `ci`); `from` = the stage, `to` null.
4. `event: gate-pass` — [gate](#quality-gate) step 2 or 3 passed; `from` = `gate-build` / `gate-qga`. Gate step 1 passing and a green CI emit no event.
5. `event: gate-fail` — gate step 2 or 3 failed (`from` = `gate-build` / `gate-qga`); gate step 1 failed (`from` = the delivery stage whose Result was judged: `implement`, `deliver` or `fix-pass`); a red PR CI (`from` = `ci`).
6. `event: pr-open` — a PR is created ([Push and PR](#push-and-pr), the map-only refine PR of Step 2 item 3), or Step 1b item 4 marks the existing draft PR ready: `in-progress` → `in-review`, `ref` = the PR URL. The draft PR opened on a block is part of `block`.
7. `event: pr-push` — a fix or a re-gate pushed to an existing open PR ([Step 1](#step-1--service-open-prs)): `in-review` → `in-review`.
8. `event: pr-merge` — the loop merged, or detected a human merge (Step 1): `in-review` → the advanced status (`done` or `triaged`).
9. `event: block` — the unit becomes `blocked` ([Failure handling](#failure-handling) step 2, [Infra failures](#infra-failures) step 3, a CI rerun not permitted, tick-start step 5.1 "branch lost", tick-start step 6 orphans): `from` = the previous status, `ref` = the draft PR URL when one is opened (no separate `pr-open`).
10. `event: unblock` — the loop resumes an item a human set back to `ready` ([Step 1b](#step-1b--resume-unblocked-items)). `from` follows Step 1b's own rule: an existing `branch` means it was `blocked`; no `branch`, `method: ODD` and a map in `artifacts` means it was `needs-input`. `from` is never the `ready` the human wrote; `to` = the status the loop sets (`in-progress` or `triaged`).
11. `event: relaunch` — reconciliation relaunches a dead stage (tick-start step 5.4): `from` = `to` = the stage.
12. `event: infra-retry` — an infra failure is retried ([Infra failures](#infra-failures) step 2, or a CI rerun): `from` = `to` = the stage.

### Logging failures

If `python3` is not found, or the helper exits non-zero (3 = rejected, 4 = I/O error), append one line
`event log: <type> not written (<reason>)` to the item's report, add `event log` to the tick Result's
`Fallbacks used`, and continue. A logging failure never fails, blocks or retries a unit, and is never a
precondition: the tick goes on exactly as if the event had been written.
~~~

Defensive contract of the loop's event-log behaviour (exposed: the persisted `tick` field and the log lines):

```text
tick (global field of .agentic-backlog/state.json)
  Validates:  written only at tick-start step 3, after the live-owner and Agent-tool checks pass;
              format YYYYMMDDTHHMMSSZ-<pid> (^\d{8}T\d{6}Z-\d+$), UTC start time + owner pid
  Fails with: a state file without `tick` → read as "no tick id" (no error; version stays 2);
              an append with a missing/invalid tick → helper exit 3 → handled as a logging failure
  Invariants: one value per tick; every event of the tick carries it

Event emission (`## Event log` section)
  Validates:  every event goes through agentic_events.py (the helper validates fields and vocabularies);
              appended only after the change is persisted in state.json / labels
  Fails with: python3 missing or helper exit ≠ 0 → report line `event log: <type> not written (<reason>)`
              + `event log` in the tick Result's `Fallbacks used`; the tick continues
  Invariants: a logging failure never fails, blocks or retries a unit and is never a precondition;
              each status change emits exactly one status-carrying event; no tick-level events
```

**Implementation Notes:**
- **Markers.** Each of the 12 list items carries exactly one `` `event: <type>` `` marker with a real type name. Do not write a marker anywhere else in the file: check 9 validates markers file-wide. A placeholder with `<…>` is never a marker.
- **Anchors used in the new section** must resolve (check 5): `#step-3--start-the-next-ready-item`, `#file-source`, `#inflight-registry`, `#quality-gate`, `#push-and-pr`, `#step-1--service-open-prs`, `#failure-handling`, `#infra-failures`, `#step-1b--resume-unblocked-items`, and `#event-log` for the new heading (used by edits 1, 2, 4, 5, 8). Verify each against the existing headings before writing. The lint reports any broken anchor.
- **Placement.** The new section sits between `## Stage commits` and `## Tick start — reconciliation and preconditions`, so `_section` ends it at `## Tick start…`. The `###` subsections stay inside it.
- **Do not renumber** tick-start steps or Step items. The tick-id bullet is added inside step 3's existing "may write" list, not as a new numbered step.
- **Invariant check (inspection, SC-5).** Walk each status assignment in the skill (`status: in-progress`, `in-review`, `blocked`, `needs-input`, `triaged`, `split`, `done`) and confirm exactly one emission point covers it. Record the walk as a short table in `red-green.md` under `## Green` → `### SC-5 emission coverage` (status assignment → section/step → event type).

**Done-when:**
- `python3 -I scripts/lint_plugin.py` exits 0 and prints `lint_plugin: 0 problem(s); plugin version 1.4.0`.
- `grep -c '`event: ' skills/agentic-backlog/SKILL.md` prints `12`.
- `grep -n 'Fallbacks used:\*\* <REST fallbacks used this tick, and "event log"' skills/agentic-backlog/SKILL.md` matches once; `grep -n 'event log: <type> not written' skills/agentic-backlog/SKILL.md` matches once; `grep -n '"tick": ' skills/agentic-backlog/SKILL.md` matches once.
- `git diff -- skills/agentic-backlog/SKILL.md` shows no removed line other than the three lines that edits 1, 2 and 7 extend or replace (the `Loop-managed fields per item:` line, the `Loop-managed state lives in` bullet, the `Fallbacks used` line); the inline-roles lines checked by check 7 are unchanged.
- `red-green.md` contains the SC-5 emission coverage table.

---

## Step 2.4 — `skills/workflow-status/SKILL.md`: the event-log reader

**Goal:** `workflow-status` reads the event log, shows a Recent-activity section and applies one log/state inconsistency rule, while staying read-only (spec §4.1 flow D, SC-2, EC-5–EC-8).

**File(s):** `skills/workflow-status/SKILL.md` (modify)

**Types/Signatures:**

Edits, each anchored on quoted existing text:

1. **What you read, item 1 (Backlog loop).** In the `File source:` bullet, after `` and `.agentic-backlog/salvage/` (patches saved from dead stages).``, append:
   `` The event log `.agentic-backlog/events.jsonl` (format: `${CLAUDE_PLUGIN_ROOT}/references/event-log.md`) is read as described in [Reading the event log](#reading-the-event-log), for both sources: it is a local file. ``
2. **New section** `## Reading the event log`, inserted after `## Implementation status of SDD work` and before `## Inconsistency checks`:

~~~markdown
## Reading the event log

The loop appends one JSON line per item-level change to `.agentic-backlog/events.jsonl`. The folder is
git-excluded, so do not rely on Glob to list it: address the file by its path.

1. **Exists?** Read `.agentic-backlog/events.jsonl` (repository root) with limit 1. The Read fails because
   the file does not exist → the log is absent. The file has no content → the log is empty.
2. **Count.** Run Grep with pattern `.`, output mode `count`, and as its path the file
   `.agentic-backlog/events.jsonl` itself (not the folder).
3. **Tail.** Read the file with offset `max(1, count − 9)` and limit 10 (the whole file when it has 10 lines
   or fewer). If Grep gave no count although the file exists, Read the whole file from line 1 and keep its
   last 10 lines.
4. **Parse.** Keep each line that is a JSON object with exactly the keys `ts, item, type, from, to, ref,
   summary, tick`. Skip any other line (a crash can truncate the last one) and count it as malformed.
5. **Status-carrying events** are those whose `type` has `yes` in the `status_carrying` column of the type
   table in `${CLAUDE_PLUGIN_ROOT}/references/event-log.md`. Read that table; do not assume the list.
~~~

3. **Inconsistency checks.** Append this bullet at the end of the list (after the `agentic-backlog.yaml` bullet):
   `- **Event log vs state** (file source only — for the GitHub source a human moves labels directly, so this rule is not applied): for each item with a state entry and at least one status-carrying event among the lines read, if the latest of those events has a \`to\` different from the state \`status\`, report "event log and state disagree: <item> — log says <to> (<ts>), state says <status>; the log may be incomplete". This message is fixed English whatever the report language, and it appears verbatim on the Result's \`Inconsistencies\` line. Only status-carrying events are evidence for this rule; other events (\`gate-fail\`, \`stage-*\`, \`relaunch\`, \`infra-retry\`) are never reported as a log/state inconsistency. Not reported: no log file; an item with no status-carrying event among the lines read; an item with no state entry; state \`ready\` when that event's \`to\` is \`blocked\` or \`needs-input\` (the documented human unblock). It counts in \`Inconsistencies\`.`
4. **Report.** After the `### 6. Recommended next actions` section (its paragraph included), add:

~~~markdown
### 7. Recent activity
The lines read from the event log, newest first, as a table `ts | item | type | from → to | summary`
(null shown as `—`). Add "skipped <n> malformed lines" when n > 0. Log absent: "no event log". Log empty:
"no events yet".
~~~

5. **Result block:** unchanged (no new field; the disagreement is counted in `Inconsistencies`).

Defensive contract of the reader (exposed: the report section and the inconsistency line):

```text
workflow-status — event-log reader
  Validates:  each line read → a JSON object with exactly the keys ts, item, type, from, to, ref, summary, tick;
              any other line (truncated, not JSON, wrong keys) is skipped and counted as malformed
  Fails with: log absent → "no event log"; log empty → "no events yet"; n malformed lines → "skipped <n>
              malformed lines"; Grep gives no count → whole-file Read fallback; none of these is an error
  Invariants: strictly read-only (Read and Grep only); the `## Workflow Status Result` block is unchanged;
              a log/state disagreement counts in `Inconsistencies`; the rule is never applied to the GitHub source
```

**Implementation Notes:**
- **Existence test.** Spec §4.1 D.1 names Grep for the count and Read for the tail. The extra `Read … limit 1` first step makes the existence decision on Read of the fixed path, the behaviour the Step 1.2 red probe can observe, instead of on a Grep call on a git-excluded file that no red trace exercises. Grep stays the line counter, as the spec says.
- **Tail scope (decision on a spec gap).** Spec §4.1 D.1 reads the last 10 lines, but D.4 speaks of "the latest status-carrying event". The rule is applied to the lines read. This is sound: the newest status-carrying event of an item that appears in the tail is its newest overall, so the rule never reports a false disagreement. It can only miss an item whose last status-carrying event is older than the tail, and that item is then treated as having none. The eval fixture puts its disagreeing event inside the tail. Report this decision as a spec gap.
- **Read-only is preserved.** Grep and Read only; nothing is written. The `allowed-tools` frontmatter already has `Read, Glob, Grep`, so it does not change.
- **No schema copy.** The status-carrying types are read from the reference at run time (point 5 of the new section), so the skill holds no fourth copy of the type table.
- **Anchors.** `[Reading the event log](#reading-the-event-log)` resolves to the new heading (check 5).
- **Section numbering.** `### 7. Recent activity` is appended after section 6. The order line "Sections, in this order:" stays true. Do not renumber sections 1–6.
- **EC-8.** The Recent-activity section applies to both sources (the file is local). The inconsistency rule says "file source only".

**Done-when:**
- `python3 -I scripts/lint_plugin.py` exits 0.
- `grep -n '^### 7. Recent activity' skills/workflow-status/SKILL.md`, `grep -n '^## Reading the event log' skills/workflow-status/SKILL.md` and `grep -n 'event log and state disagree: <item> — log says <to> (<ts>), state says <status>; the log may be incomplete' skills/workflow-status/SKILL.md` each match once.
- `git diff -- skills/workflow-status/SKILL.md` removes no line (only additions; edit 1 extends an existing line, which shows as one removed and one added line — that line only).
- The `## Workflow Status Result` block is byte-identical to before (`git diff` shows no change inside it).
