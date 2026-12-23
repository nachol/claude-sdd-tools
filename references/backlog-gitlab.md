# GitLab and other hosts

This file is part of the agentic-backlog skill (`skills/agentic-backlog/SKILL.md`): below, "this skill" means that skill. The tick reads it at tick-start step 1 when `origin` is on a host other than `github.com`, from [Provider](../skills/agentic-backlog/SKILL.md#provider).

The forge helper performs the GitLab form of a remote operation:

```bash
python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_forge.py" <operation> [options]
```

Run it from the repository root. It prints one JSON value on success. Each call it makes is bounded (`--timeout <1..60>`, before the operation; default 30 s).

## Provider

Decide the provider once per tick, before any state write, branch or commit.

1. When the host of `origin` is not `gitlab.com`, run `git fetch` and read `remote.mode` as in [Project config](../skills/agentic-backlog/SKILL.md#project-config).
2. Run `detect`, with `--rest` (`detect --rest`) when `remote.mode` is `rest`. It prints `{"provider", "host", "project"}`.

| Result | What the tick does |
|--------|--------------------|
| `"provider": "github"` | This skill applies as written; nothing else in this file applies |
| `"provider": "gitlab"` | Run `login`. It prints `{"login": "<login>"}`. Then follow [Operations](#operations) and [Errors](#errors) |
| `detect` or `login` fails | End the tick `STOPPED` with the helper's line as the stop reason |

The helper's line is one of:

- `forge: detect: unsupported (host <host>)`: the host is not `gitlab.com`, and `gh repo view` says that no remote points to a known GitHub host. Any other `gh` failure, a missing `gh`, a loopback proxy and `remote.mode: rest` give `github`, so the GitHub rules handle them. Self-managed GitLab hosts and GitLab host aliases are not supported.
- `forge: detect: rejected`: the `gitlab.com` project path is not `<group>/<project>` (nested groups allowed).
- `forge: detect: unavailable`: `git` could not read the remote.
- `forge: login: <class>`: `unavailable` (no `glab`), `auth`, `permission`, `not-found`, `transient` or `rejected`.

**Without `python3`:** on `gitlab.com`, end the tick `STOPPED` with stop reason "python3 unavailable". On another host apply the same rule by hand: end the tick `STOPPED` with stop reason "unsupported host <host>" only when `remote.mode` is not `rest`, the host is not loopback and `gh repo view` says that no remote points to a known GitHub host; otherwise the provider is `github`.

**On `gitlab.com`:**

- `--source github:<label>` ends the tick `STOPPED` with stop reason `github source on a gitlab.com repository`.
- `gh` is never run, anywhere in this skill, whatever `remote.mode` says. A `gh` command shown elsewhere in the skill is replaced by its row below, or is not run.
- The PR number is the MR number, and `pr` holds the MR URL.
- The PR state block, its rules and `git push` are unchanged.
- Where this skill needs the loop's own login, use the one that `login` printed.
- Under `/goal`, a tick that would return `WAITING_EXTERNAL` for an MR returns `STOPPED` with stop reason `MR state is not available on GitLab yet`: waiting cannot show a change.
- "PR for a branch" and the idempotent-create check are already filtered to loop MRs: the same project, authored by the loop's login.

## Operations

`<project>` comes from `origin`; no operation takes it as an argument. Quote every value in single quotes, writing a `'` inside a value as `'\''`.

| Operation | GitLab form |
|-----------|-------------|
| PR state | not available yet |
| PR for a branch (loop PRs only) | `pr-for-branch --branch '<branch>'` (newest first; `number`, `state` `OPEN`/`MERGED`/`CLOSED`, `isDraft`, `url`, `headRefName`, `headRefOid`, `isCrossRepository`, `author`, `mergedAt`) |
| Loop PRs | not available yet |
| PR body | `pr-body --number '<n>'` |
| Edit PR body | `pr-edit-body --number '<n>' --body-file '<file>'` |
| PR labels and comments | not available yet |
| Labels on a PR | not available yet |
| Collaborator permission | not available yet |
| CI checks | not available yet |
| Create PR | `pr-create --base '<base>' --head '<branch>' --title '<title>' --body-file '<file>'`, adding `--draft` for a draft (returns `created` and `pr`; an open loop MR of the branch is returned unchanged with `"created": false`) |
| Mark ready / back to draft | not available yet |
| Merge methods | not available yet |
| Merge | not available yet |
| List source issues | not available yet |
| Issue comments | not available yet |
| Create label | not available yet |
| Labels on an issue | not available yet |
| Comment | not available yet |
| Rerun failed CI jobs | not available yet |
| Push | `git push -u origin <branch>` |

A row marked `not available yet` is not run, and never falls back to `gh`:

- "Loop PRs" and "PR labels and comments" count as a failed trust read.
- "Create label" is recorded in the report.
- An `in-review` item stays as it is, also with `--auto-merge`, and the report says that its MR was not checked. No CI or merge watch runs.

A description line that GitLab would read as a quick action is sent with its slash escaped; the state block line is sent unchanged.

## Errors

A failed operation exits 1 with one line, `forge: <operation>: <class>`. After tick start:

| Class | What the loop does |
|-------|--------------------|
| `auth` | As `gh` not authenticated in [Git policy](../skills/agentic-backlog/SKILL.md#git-policy--scoped-exception) |
| `permission` | Report "not permitted"; for "Create PR" it is an `infra` failure |
| `transient`, `rejected`, `not-found`, `unavailable` | An [`infra` failure](../skills/agentic-backlog/SKILL.md#infra-failures), except for the trust reads |
| `unsupported (host <host>)` | End the tick `STOPPED` with the helper's line: `origin` is no longer on `gitlab.com` |

Exit 2 (`forge: <operation>: usage (<text>)`) means a wrong argument or body file, and no call was made: correct it (for example a shorter title) and run the operation again once.
