# Backlog source — GitHub issues

This file is part of the agentic-backlog skill (`skills/agentic-backlog/SKILL.md`) and holds the body of its [GitHub source](../skills/agentic-backlog/SKILL.md#github-source) section: how the `github:<label>` source implements the [State and sources](../skills/agentic-backlog/SKILL.md#state-and-sources) contract. Step names (Step 1b, Step 2, Step 3) are [Tick algorithm](../skills/agentic-backlog/SKILL.md#tick-algorithm--one-unit-of-work-first-applicable) steps of that skill. The loop reads this file at the start of every tick whose `--source` is `github:<label>`.

## GitHub source

- Items are open issues with the given label (default `agent-ready`), oldest first. Title = issue title; description = issue body; links = URLs in the body.
- State lives in GitHub, not in `state.json`: status is mirrored as labels `agent:triaged | agent:in-progress | agent:in-review | agent:done | agent:blocked | agent:needs-input | agent:split | agent:unblocked` (create missing labels with `gh label create`). Exactly one `agent:*` status label is on an item at any time; replace it on every transition. Other loop-managed fields live in a hidden JSON block `<!-- agentic-backlog-state {...} -->` inside the latest loop comment on the issue; triage results, gate reports, consultations and PR links are posted as issue comments.
- Eligible (new): labeled with the source label and carrying no `agent:*` status label. Items labeled `agent:triaged` are ODD items between outcomes (handled by Step 2, never by Step 3).
- Unblock: a human replaces `agent:blocked` with `agent:unblocked`, optionally adding guidance as an issue comment; the loop resumes it on its existing branch ([Step 1b](../skills/agentic-backlog/SKILL.md#step-1b--resume-unblocked-items)), like state `status: ready` for the file source. Resume from `needs-input`: ODD item with a map → replace `agent:needs-input` with `agent:triaged` (guidance in a comment); triage `NEEDS_INPUT` → edit the issue and remove the `agent:*` label to re-triage.
- SPLIT: create child issues with the source label, each body linking the parent (child IDs are the new issue numbers); comment on the parent with the children and add `agent:split`.
- `consecutive_blocked`, `inflight` and each item's `infra_attempts` are kept in `.agentic-backlog/state.json` (local), because they describe this machine's run, not the item.
- If `gh auth status` fails, end the tick immediately with status `ERROR` and no side effects.
