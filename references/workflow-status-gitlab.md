# Workflow status on GitLab

The workflow-status skill (`skills/workflow-status/SKILL.md`) reads this file, before its "What you read" list, when the host of `origin` is `gitlab.com`. "The skill" below means that skill.

Run the forge helper from the repository root; it prints one JSON value on success:

```bash
python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_forge.py" <operation> [options]
```

| Needed | Operation |
|--------|-----------|
| The current login | `login` |
| The loop's MRs, in every state | `loop-prs` |
| One MR that the list does not have | `pr-state --number '<n>'` (`<n>` is the last path segment of `pr`) |
| The PR state block | `pr-body --number '<n>'`, only for an MR of `loop-prs` |
| CI of an open MR | `ci-state --number '<n>' --head '<headRefOid>'` |
| The open MRs with their queue labels, only when the project config has a `merge_queue` key | `open-prs` |

Run no other operation of the helper: the others can write or are not needed here

## Reading

1. Run `login`, then `loop-prs`. When `login` fails, or there is no `python3`, make no more calls: every MR and CI field is "not checked: <reason>", and so is the Result `PRs` line.
2. `loop-prs` lists only MRs opened by the current login: say so in the report, and never read an absent MR as "no MR".
3. An item with no `pr` (null, empty or absent) has no MR: make no call, show `—` and print no "not checked" line for it. For each other item, use the listed MR whose `url` equals `pr`. If there is none, and the item is not `done`, run `pr-state`; the `url` it returns must equal `pr`. Make no call when the last path segment of `pr` is not a number. For a `done` item that is not listed, show "not checked" without a call.
4. For each open MR, run `ci-state`. `state` is `green`, `red`, `pending` or `none`; show `reason` for `none` and for `other-commit`.
5. The review decision is always "not checked"; this alone does not change the Result `Status`.
6. **Merge queue.** Only when the project config has a `merge_queue` key, run `open-prs`. It prints the open MRs of every author with `labels` and `baseRefName`, and takes the place of the output of `gh pr list` in the skill's **Merge queue** rules: its two lines and its Result line apply as written, without the limit of 100 entries.
7. **PR ready to merge.** In place of the skill's rule, such an event is out of date when `loop-prs` or `pr-state` shows that the MR of its `ref` is not `OPEN`, or when `open-prs` lists that MR without the label `queue:ready`. Otherwise it is listed, also after a failed `open-prs`.

## Not checked

A failed call (`not-found` included), a non-empty `pr` with no number or a `url` that differs is reported with these fixed English lines, with the reason in place of the helper's line when there is none:

- `MR not checked: <item> — <the helper's line>`
- `CI not checked: <item> — <the helper's line>`
- `Merge queue not checked: <the helper's line>`, when `open-prs` failed; the report then has none of the merge queue lines

Put each line under **Needs human attention** and in the Result `Error`, and set the Result `Status` to `PARTIAL`. The rest of the report continues. If `loop-prs` failed, the Result `PRs` line is `not checked: <the helper's line>`.

Never guess the state or the CI of an MR that was not read

## Differences from the skill

- **State blocks:** the skill's File source rule applies, with `loop-prs` in place of its author and fork checks. After a failed `login`, `loop-prs` or `pr-body`, an item with no state entry is "not checked", never "ready"; leave it out of the `ready` count. After successful calls, an item with no state entry and no listed MR is "ready (no MR by the current login)".
- **Source:** `--source github:<label>` gives "backlog not checked: github source on a gitlab.com repository" and `PARTIAL`. With no `--source` and no `backlog.md`, there is no backlog section.
- **Inconsistencies:** a missing branch is normal when its MR is `MERGED`. A `not-found` MR is "not checked", not a missing PR.
- **Unblock action by comment:** `/unblock <guidance>` from a member with Developer access or higher; the label works as on GitHub.
