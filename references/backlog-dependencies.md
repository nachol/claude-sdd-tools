# Backlog dependencies

This file is part of the agentic-backlog skill (`skills/agentic-backlog/SKILL.md`): below, "Step" names a step of its [Tick algorithm](../skills/agentic-backlog/SKILL.md#tick-algorithm--one-unit-of-work-first-applicable). It applies to the [file source](../skills/agentic-backlog/SKILL.md#file-source), in a tick whose Grep of the backlog file found a `depends_on` or `depends-on` line, or failed, and to the [GitHub source](#github-source) when the Dependencies trigger of `backlog-github-source.md` fires. Where this file differs from the skill, this file wins; whatever it does not mention is unchanged.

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
| `deps: waiting <id> on <dep> (<status>), …` | At least one dependency is unfinished; `, proposed` after a status marks a dependency that triage named |
| `deps: unanalyzed <id>` | Follows the `eligible` line of an item that declares nothing and has no recorded proposal, while other items declare: see [Proposals](#proposals) |
| `deps: proposal ignored <id> on <dep> (cycle)` | The proposed dependency would close a cycle, so it does not count |
| `deps: error …` | An unknown id, a cycle, bad syntax, or a file that cannot be read |
| `deps: map not written (<reason>)` | The map could not be written; the exit status does not change |

Exit status: 0 no error, 3 dependency errors, 4 the backlog, issues or state file cannot be read, 2 usage.

## Step 3 with dependencies

Whenever the tick reaches Step 3, run the check first, even when the header scan gives no item. Do not run it in a tick that does not reach Step 3: dependencies gate only the start of an item, so Steps 1, 1b and 2 are never re-checked.

Before the check, first write to `state.json` every status that this tick has changed: the script reads that file, not what you know.

- **Exit 0.** Copy every `deps: waiting` line into the response text, before the Result block, and every `deps: proposal ignored` line too. Then take the first item of `eligible_items()` that has a `deps: eligible` line. The header scan and `state.json` stay authoritative: the check only removes items and never changes their order. Name an item of `eligible_items()` that has no `deps:` line in the response text and do not start it. With no item to take, go to Step 4, which is unchanged. When the item taken also has a `deps: unanalyzed` line, follow [Proposals](#proposals).
- **Anything else** (another exit status, a timeout, no `python3`). It never means "no dependencies". Start no item. Copy the `deps:` lines into the response text, or the line `dependency check failed (exit <n>)` when there is none. Go to [End of tick](../skills/agentic-backlog/SKILL.md#end-of-tick) with status `STOPPED` and the first copied line as the stop reason.

## Proposals

A proposal is the list of dependencies that triage names for an item that declares none. It makes the item wait until a person confirms or rejects it, or until those dependencies are finished. In order:

1. Only when the item taken has a `deps: unanalyzed` line, add to the prompt of `triage-agent` a list headed `Dependency candidates:` with the id and title of every other listed item that is neither finished nor done (GitHub: open issues only), in backlog order, the first 50. File source: titles come from the `## ` headers of the header scan; do not read the backlog file for them.
2. Handle the `Missing dependency` field of the Triage Result after the advisor step of triage and before anything is persisted. Keep only ids that were candidates. With the verdict `NEEDS_INPUT`, no field, `n/a` or no candidate id left, go on as the skill says.
3. Otherwise write `"dep_proposals": {"<id>": ["<dep>"]}` at the top level of `state.json` (ids as strings, issue numbers too), set no status and create no item entry, append the Triage Result to the report, and put this sentence in the response text, before the Result block: `dependency proposed: <id> on <dep>, … — confirm by writing depends_on in the item ([] rejects)`.
4. Rerun the check. If the item is still `deps: eligible`, continue Step 3 with this Triage Result. Do not triage it again. Otherwise take the next eligible item; the rerun follows the same exit rules as the first check.
5. Never remove a `dep_proposals` entry. A field written later replaces it by itself.

## GitHub source

With `github:<label>` the script reads a list of the issues instead of a backlog file, and everything above applies with these differences.

**Fetch.** Before every check and map run, write the list anew; never reuse an older file:

```bash
gh issue list --label "<label>" --state all --limit 1000 --json number,title,state,labels > .agentic-backlog/issues.json
```

When it fails, and directly in REST mode (`remote.mode: rest`), use `gh api "repos/{o}/{r}/issues?labels=<label>&state=all&per_page=100" --paginate > .agentic-backlog/issues.json`, with the label URL-encoded. A failed fetch counts as a failed check: do not run the script on the file. For a map run it counts as a failed map run.

**Commands.** The check is:

```bash
timeout 120 python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_backlog_deps.py" check --issues .agentic-backlog/issues.json --state .agentic-backlog/state.json
```

The map run adds the same `--map` option to it.

**Status.** Where this file speaks of a status written to `state.json`, read: the `agent:*` label set on the issue. Set it before the fetch.

**Proposals.** The titles of the candidates come from the fetched list. `inflight` items in `state.json` are strings. The sentence of step 3 reads `dependency proposed: <id> on <dep>, … — confirm by labelling the issue depends-on:<n> (depends-on:none rejects)`; also post it once, with the Triage Result, as a comment on the issue. The loop must never set a `depends-on:` label; only a person does.

## Map

Do the map run right after every write of `state.json` that changes an item's status or the `inflight` stage, in any step, and once more at End of tick, after its item 3, also when the tick ends `STOPPED` in Step 3. Status changes made before this file was read are covered by the next map run.

When a map run exits with a status other than 0, or prints `deps: map not written`, put its `deps:` error or "not written" lines (or `dependency map failed (exit <n>)` when there is none) in the tick report and go on. A map run never fails, blocks or retries a unit, never stops the loop and never decides what is eligible.

The map is for people: never read it as input.
