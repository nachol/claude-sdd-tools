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

These are the item statuses and the inflight stages of the agentic-backlog skill.

## Types

**Cell grammar:** the `from` and `to` cells are a comma-separated list of tokens; each token is `status` (expands to every status), `stage` (expands to every stage), `null`, or a backticked literal value. The cell's allowed set is the union of its tokens' expansions. `status_carrying` is `yes` or `no`.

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

A **status-carrying event** is an event whose type has `yes` in `status_carrying`; its `to` is the item's new status. Each status change emits exactly one status-carrying event. Where each type is emitted is defined in the agentic-backlog skill, section `## Event log`.

## Writing an event

```bash
python3 -I -B ${CLAUDE_PLUGIN_ROOT}/scripts/agentic_events.py append \
    --file <path> --item <id> --type <type> --from <value|-> --to <value|-> \
    --ref <value|-> --tick <tick id> <<'EOF'
<summary, one line>
EOF
python3 -I -B ${CLAUDE_PLUGIN_ROOT}/scripts/agentic_events.py schema
```

- `-` means `null`.
- The summary goes on stdin as a quoted heredoc (`<<'EOF'`), never through `echo`, so backticks, quotes and `$` are stored verbatim. One trailing newline is stripped.
- The helper never creates the parent directory; a missing directory is exit 4.
- One write call on a file opened in append mode (best effort: a full disk can still leave a truncated line). A non-empty file without a final newline first gets one, so a truncated earlier line never swallows the new event.
- Stdlib only, Python ≥ 3.8.
- `schema` prints one JSON document with sorted keys: `{"types": {...}, "statuses": [...], "stages": [...]}`; each type has `from`, `to` (allowed strings plus `null` where the table allows it) and `status_carrying`.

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
