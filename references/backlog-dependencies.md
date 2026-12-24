# Backlog dependencies

This file is part of the agentic-backlog skill (`skills/agentic-backlog/SKILL.md`): below, "Step" names a step of its [Tick algorithm](../skills/agentic-backlog/SKILL.md#tick-algorithm--one-unit-of-work-first-applicable). It applies to the [file source](../skills/agentic-backlog/SKILL.md#file-source), in a tick whose Grep of the backlog file found a `depends_on` or `depends-on` line, or failed. Where this file differs from the skill, this file wins; whatever it does not mention is unchanged.

A script decides what is eligible. Never work out dependencies, cycles or the map yourself, and never write the backlog file.

## Command

Run it from the repository root, with `<path>` the backlog file of `--source`:

```bash
timeout 120 python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_backlog_deps.py" check --backlog "<path>" --state .agentic-backlog/state.json
```

This is the **check**. The **map run** is the same command with ` --map .agentic-backlog/map.md` at its end.

| Line | Meaning |
|------|---------|
| `deps: eligible <id>` | Every dependency is finished |
| `deps: waiting <id> on <dep> (<status>), …` | At least one dependency is unfinished |
| `deps: error …` | An unknown id, a cycle, bad syntax, or a file that cannot be read |
| `deps: map not written (<reason>)` | The map could not be written; the exit status does not change |

Exit status: 0 no error, 3 dependency errors, 4 the backlog or state file cannot be read, 2 usage.

## Step 3 with dependencies

Whenever the tick reaches Step 3, run the check first, even when the header scan gives no item. Do not run it in a tick that does not reach Step 3: dependencies gate only the start of an item, so Steps 1, 1b and 2 are never re-checked.

Before the check, first write to `state.json` every status that this tick has changed: the script reads that file, not what you know.

- **Exit 0.** Copy every `deps: waiting` line into the response text, before the Result block. Then take the first item of `eligible_items()` that has a `deps: eligible` line. The header scan and `state.json` stay authoritative: the check only removes items and never changes their order. Name an item of `eligible_items()` that has no `deps:` line in the response text and do not start it. With no item to take, go to Step 4, which is unchanged.
- **Anything else** (another exit status, a timeout, no `python3`). It never means "no dependencies". Start no item. Copy the `deps:` lines into the response text, or the line `dependency check failed (exit <n>)` when there is none. Go to [End of tick](../skills/agentic-backlog/SKILL.md#end-of-tick) with status `STOPPED` and the first copied line as the stop reason.

## Map

Do the map run right after every write of `state.json` that changes an item's status or the `inflight` stage, in any step, and once more at End of tick, after its item 3, also when the tick ends `STOPPED` in Step 3. Status changes made before this file was read are covered by the next map run.

When a map run exits with a status other than 0, or prints `deps: map not written`, put its `deps:` error or "not written" lines (or `dependency map failed (exit <n>)` when there is none) in the tick report and go on. A map run never fails, blocks or retries a unit, never stops the loop and never decides what is eligible.

The map is for people: never read it as input.
