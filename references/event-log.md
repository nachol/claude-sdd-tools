# Event log

`.agentic-backlog/events.jsonl` at the repository root is the append-only, machine-readable history of what the agentic-backlog loop did to each item. It is advisory: `.agentic-backlog/state.json` stays authoritative. The only writer is `${CLAUDE_PLUGIN_ROOT}/scripts/agentic_events.py`, and its constants are the only executable copy of the schema. Lint check 9 keeps this file, the helper and the agentic-backlog skill identical. The folder is git-excluded, so the log is local to one machine (also for the GitHub source).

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
- **Sources:** `advisor-reviewed`, `self-decided`, `from-input`, `from-evidence`
- **Reasons:** `assumption`, `deviation`, `self-decided`, `known-issue`, `inline-roles`, `manual-step`

These are the item statuses and the inflight stages of the agentic-backlog skill, the decision sources of the Advisor Consultation Protocol, and the kinds of note a unit in review leaves for the human. Statuses MUST be disjoint from Stages, Sources and Reasons (lint check 9 checks it). A value MAY appear in both Sources and Reasons (`self-decided` does), so a reader MUST key on `type` and `to` together, never on `to` alone.

## Types

**Cell grammar:** the `from` and `to` cells are a comma-separated list of tokens; each token is `status` (expands to every status), `stage` (every stage), `source` (every source), `reason` (every reason), `null`, or a backticked literal value (a status or a stage). The cell's allowed set is the union of its tokens' expansions. `status_carrying` is `yes` or `no`.

| type | from | to | status_carrying |
|------|------|----|-----------------|
| `transition` | status, null | status | yes |
| `stage-start` | stage, null | stage | no |
| `stage-end` | stage | null | no |
| `gate-pass` | `gate-build`, `gate-qga` | null | no |
| `gate-fail` | `implement`, `deliver`, `fix-pass`, `gate-build`, `gate-qga`, `ci` | null | no |
| `pr-open` | `in-progress`, `blocked` | `in-review` | yes |
| `pr-push` | `in-review` | `in-review` | yes |
| `pr-merge` | `in-review` | `done`, `triaged` | yes |
| `block` | status | `blocked` | yes |
| `unblock` | `blocked`, `needs-input` | status | yes |
| `relaunch` | stage | stage | no |
| `infra-retry` | stage | stage | no |
| `decision` | stage, null | source | no |
| `needs-human` | null | reason | no |

A **status-carrying event** is an event whose type has `yes` in `status_carrying`; its `to` is the item's new status. Each status change emits exactly one status-carrying event. Where each type is emitted is defined in the agentic-backlog skill, section `## Event log`.

**Decision and needs-human events** are not status-carrying:

- `decision`: `from` = the stage whose Result reported the decisions, or `null` for the loop's own consultation; `to` = the source; `ref` = the artifact holding the decision log (`spec.md`, `map.md`) or the item's report path; `summary` starts with the count (`2 self-decided decisions in spec`).
- `needs-human`: `from` = `null`; `to` = the reason; `ref` = the PR URL, or the branch when no PR exists; `summary` starts with the count (`1 known-issue note: <first issue>`).

## Writing an event

```bash
python3 -I -B ${CLAUDE_PLUGIN_ROOT}/scripts/agentic_events.py append \
    --file <path> --item <id> --type <type> --from <value|-> --to <value|-> \
    --ref <value|-> --tick <tick id> [--clip] <<'EOF'
<summary, one line>
EOF
python3 -I -B ${CLAUDE_PLUGIN_ROOT}/scripts/agentic_events.py schema
```

- `-` means `null`.
- The summary goes on stdin as a quoted heredoc (`<<'EOF'`), never through `echo`, so backticks, quotes and `$` are stored verbatim (with `--clip`, control characters become spaces and a summary over 200 characters is cut to 199 + `…`). One trailing newline is stripped.
- `--clip` (optional) runs before validation: every control character becomes a space, then a summary longer than 200 characters keeps its first 199 characters and gets `…` (U+2026). It adds no exit code and no rejection reason; an empty summary is still rejected as `empty summary`. Without `--clip` nothing changes. The loop passes it for `decision` and `needs-human`.
- The helper never creates the parent directory; a missing directory is exit 4.
- One write call on a file opened in append mode (best effort: a full disk can still leave a truncated line). A non-empty file without a final newline first gets one, so a truncated earlier line never swallows the new event.
- Stdlib only, Python ≥ 3.8.
- `schema` prints one JSON document with sorted keys: `{"types": {...}, "statuses": [...], "stages": [...]}`; each type has `from`, `to` (allowed strings plus `null` where the table allows it) and `status_carrying`. Sources and reasons appear only as the expanded `from`/`to` lists of the rows that use them; the keys stay `types`, `statuses`, `stages`.

## Exit codes

| Exit | Meaning | Output |
|------|---------|--------|
| 0 | appended exactly one line (`append`), or printed the schema (`schema`) | stdout: nothing (`append`) / JSON (`schema`) |
| 2 | usage error (argparse) | stderr: usage |
| 3 | validation rejected; nothing written | stderr: `rejected: <reason>` where reason ∈ `both from and to are null`, `unknown type <t>`, `from <v> not allowed for <t>`, `to <v> not allowed for <t>`, `empty summary`, `summary has a control character`, `summary longer than 200`, `bad item <v>`, `bad tick <v>` |
| 4 | I/O error (cannot open or write the file) | stderr: `io error: <message>` |

The loop treats any non-zero exit, and a missing `python3`, as a logging failure.

## Reading the log

- Skip a line that is not a JSON object with exactly the 8 keys (a crash can truncate the last line) and count it as malformed.
- Newest events are at the end.
- The log may be incomplete: a logging failure never stops the loop, and human edits of `state.json` write no events. A disagreement with `state.json` is reported, never "fixed".
- workflow-status shows the last 10 lines (section Recent activity) and applies one inconsistency rule.
- The writer prints the keys in the fixed order with `json.dumps`' default separators (`", "` and `": "`), so `"item": "<id>", "type": "<type>"` is a fixed substring of every line that a reader can Grep for.
- **Open rule.** A `needs-human` event of item X on line L is **open** until a later line of item X is a status-carrying event whose `to` is not `in-review` (a `pr-merge`, a `block`, an `unblock`, or a `transition` of a restart or a Reconstruction to another status). Line order is time order: the log is append-only. Because Statuses are disjoint from the other vocabularies, "a later line of X whose `to` is a status other than `in-review`" is an equivalent test. No closing event exists. `decision` events are never open.
- A `decision` event is a snapshot of one Result: each run of a stage writes its own. Never sum the events of one stage across a relaunch or a re-run.
- workflow-status lists the open `needs-human` events of the items in review (section Needs human attention).
