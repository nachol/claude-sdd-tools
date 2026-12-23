# O-01 — GitLab MR and host stop

**Map:** `../map.md`   **Depends on:** none   **Risk:** high

## 1. Outcome

On a repository whose `origin` is on gitlab.com, one tick takes a file-source item to an open MR whose description carries the state block, without calling `gh`; on an unsupported host, or without a working `glab` login, the tick ends `STOPPED` at start with a one-line reason and creates no branch or commit.

## 2. Acceptance Criteria

Self-test: `scripts/agentic_forge_selftest.py`, run by `python3 -I scripts/lint_plugin.py` (check 20). It puts a fake `glab` and a fake `gh` first on `PATH`; both log every call (argv and stdin).

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** temporary repositories with different `origin` values **When** `detect` runs **Then** gitlab.com (https, https with credentials, scp-style, `ssh://` with a port, nested groups, trailing `.git` or `/`) gives provider `gitlab` with the full project path; `github.com`, no `origin`, a local path, `file://`, and another host with `--rest` (J-1) give `github`; none of these calls `gh` or `glab`, and no output contains the URL credentials | Test: `scripts/agentic_forge_selftest.py` › `detect-gitlab-*`, `detect-github-*`, `detect-local-*`, `detect-rest-*` |
| AC-2 (failure path) | **Given** an `origin` on another host **When** `detect` runs **Then** it gives `github` if the fake `gh repo view` succeeds; it exits 1 with `forge: detect: unsupported (host <host>)` only when `gh` says the host is not a known GitHub host (any other failure, a hang, a missing `gh` or a loopback host give `github`), and the branches, `HEAD` and working tree of the repository are unchanged | Test: same file › `detect-other-*`, `detect-foreign-*` |
| AC-3 (failure path) | **Given** a `glab` that is missing, answers 401, 403, 404 or 5xx, or hangs, and that writes a token to stderr **When** `login` runs **Then** it exits 1 with exactly `forge: login: <class>` (`unavailable`, `auth`, `permission`, `not-found`, `transient`), a hanging call ends within its timeout, and the token is in neither stdout nor stderr | Test: same file › `login-*` |
| AC-4 | **Given** a logged-in fake `glab` **When** `pr-create` runs **Then** exactly one POST is sent, with only the source branch, target branch, title and description (title starting with `Draft: ` when `--draft` is given); the result has the normalized fields; an already open loop MR for the branch is returned with no POST; a POST that fails with a 5xx or a 409 is never sent twice and succeeds only if a re-read finds the loop MR; `gh` is never called | Test: same file › `create-*` |
| AC-5 | **Given** an MR description **When** a body with the state block line is written with `pr-edit-body` and read with `pr-body` **Then** the block line is identical; a body line that starts with a GitLab quick action (such as `/merge`) is sent with its slash escaped; an empty, non-UTF-8 or oversized body file is refused before any call | Test: same file › `body-roundtrip`, `body-quick-action`, `body-invalid-*` |
| AC-6 (failure path) | **Given** two pages of MRs that include a fork MR and an MR by another author **When** `pr-for-branch` runs **Then** only loop MRs of both pages are returned; a non-JSON answer, a missing field or an unknown MR state exits 1 with `forge: pr-for-branch: rejected` instead of returning a partial list | Test: same file › `branch-two-pages`, `branch-loop-only`, `branch-invalid-*` |
| AC-7 | **Given** the loop skill **When** lint runs **Then** tick-start step 1 routes to the `### Provider` section, its trigger, the reference file and the README layout row agree, the reference names every helper operation, and the skill is within the unchanged ceiling; and the GitHub command table is byte-identical to the base branch | Test: `python3 -I scripts/lint_plugin.py` › checks 16, 17 and 20 (0 problems). Demo for the last clause, because a comparison with the base commit cannot be a lasting test: the command below prints only `same` |

AC-7 demo:

```bash
T='/^| Operation | Primary |/,/^$/p'; F=skills/agentic-backlog/SKILL.md
diff <(git show "$(git merge-base origin/main HEAD):$F" | sed -n "$T") <(sed -n "$T" "$F") && echo same
```

The end-to-end sandbox tick of SC-1 (a `gh` on `PATH` that fails) is run by the orchestrator and recorded, sanitized, in the Delivery Record.

## 3. Scope

**In:**
- Helper operations `detect`, `login`, `pr-for-branch`, `pr-create`, `pr-body`, `pr-edit-body`, `commands`; their self-test; lint check 20.
- `references/backlog-gitlab.md`, and the routing text in the loop skill, paid for by cutting existing text.

**Out:**
- PR state servicing, merge detection, "Loop PRs" and reconstruction from blocks (O-02); CI (O-03); merge (O-04); ready/draft toggle, labels and notes (O-05); `workflow-status` and `backlog-archive` (O-06).
- GitLab host aliases (`altssh.gitlab.com`, SSH config aliases): they stop as unsupported.
- New eval cases; no eval can run the helper.

**Applies from the map:** R-1 to R-4 and R-6; NFR-1, NFR-3; SC-1, SC-5, SC-6, SC-7; the privacy, ceiling and unchanged-GitHub constraints of 2.1; conventions 2.5; non-goals 2.4.

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Behavioral contract | With `remote.mode: rest`, a host other than gitlab.com is `github` without a probe (`detect --rest`) | R-4 probes with `gh repo view`, which the REST-mode rule forbids and which fails in the proxied environments that mode exists for, so the literal R-4 would stop loops that work today | decided (D-11) |
| J-2 | Behavioral contract | The skill itself recognizes no `origin`, a local path and `github.com`, and reads nothing more. The helper runs only for other hosts | GitHub users keep today's behavior without a new `python3` requirement | decided |
| J-3 | Behavioral contract | Detection is in tick-start step 1, before state is read | SC-6; the GitHub source would call `gh` in step 2 | decided |
| J-4 | Internal mapping | The login check is `GET user`, not `glab auth status` | R-2; one call gives both the validity of the token and the login that the loop-MR filter needs | decided |
| J-5 | Error model | One stdout JSON object on success; on failure exit 1, empty stdout and one stderr line `forge: <operation>: <class>`; exit 2 for wrong usage. Text from `glab` or `gh` is never printed | R-6, NFR-1 | decided |
| J-6 | Edge cases | A failed POST is never repeated: the helper re-reads and accepts an open loop MR. A transient GET is retried once | The skill's idempotent-create rule | decided |
| J-7 | Edge cases | In a description, a line that starts with optional blanks, `/` and a letter gets a backslash before the slash | GitLab documents that descriptions run quick actions; `/merge` in a report would break SC-5. The state block line starts with `<`, so it is not touched | decided |
| J-8 | Internal mapping | `opened` and `locked` map to `OPEN`, `merged` to `MERGED`, `closed` to `CLOSED`; any other value is `rejected` | `locked` is GitLab's short state during a merge | decided |
| J-9 | Configuration | Every `glab api` call passes `--hostname gitlab.com` | A `GITLAB_HOST` variable or another default host must not redirect the call. Checked on glab 1.53.0 | decided |
| J-10 | Behavioral contract | An operation without a GitLab form yet is not run and never falls back to `gh`; the reference says what the loop does instead | O-02 to O-05 fill the rows | decided |

## 5. Contract

```text
python3 -I -B scripts/agentic_forge.py [--timeout <1..60>] <operation>     (cwd: the repository; default timeout 30 s per call)

  detect [--rest]                        {"provider": "github"|"gitlab", "host": <str|null>, "project": <str|null>}
  login                                  {"login": <str>}
  pr-for-branch --branch <branch>        [<MR>, ...]          newest first
  pr-create --base <b> --head <b> --title <t> --body-file <f> [--draft]
                                         {"created": <bool>, "pr": <MR>}
  pr-body --number <n>                   {"body": <str>}
  pr-edit-body --number <n> --body-file <f>
                                         {"number": <int>, "url": <str>}
  commands                               one operation name per line, in the order of OPERATIONS

  <MR> = {"number", "state", "isDraft", "url", "headRefName", "headRefOid",
          "isCrossRepository", "author": {"login"}, "mergedAt"}

Exit 0: the output above. Exit 1: stderr has exactly one line, stdout is empty:
  forge: <operation>: <class>                 class: unavailable | auth | permission | not-found | transient | rejected
  forge: <operation>: unsupported (host <host>)          <host> is `none` without an origin host
Exit 2: usage or input error, `forge: <operation>: usage (<fixed text>)`, no call made.
```

```python
OPERATIONS: Tuple[str, ...] = ("detect", "login", "pr-for-branch", "pr-create", "pr-body", "pr-edit-body")
GITLAB_HOST = "gitlab.com"
GITHUB_HOST = "github.com"
DEFAULT_TIMEOUT_S, MAX_TIMEOUT_S = 30, 60
PER_PAGE, MAX_PAGES = 100, 10
MAX_TITLE_CHARS, MAX_BODY_CHARS = 255, 1_000_000
DRAFT_PREFIX = "Draft: "
STATES: Dict[str, str] = {"opened": "OPEN", "locked": "OPEN", "merged": "MERGED", "closed": "CLOSED"}


class ForgeError(Exception):
    """A failed operation; `kind` is one of the classes of the CLI contract, and
    `detail` is "" or a text built by this file, never text from a child process."""
    def __init__(self, kind: str, detail: str = "") -> None: ...


class UsageError(Exception):
    """A wrong argument or body file; str(exc) is a fixed text."""


class Origin(NamedTuple):
    host: Optional[str]       # lower case, no user or port; None: no origin or a local path
    path: str                 # no leading or trailing "/", no ".git"; "" when host is None


def parse_origin(url: str) -> Origin:
    """Read scheme://[user@]host[:port]/path, [user@]host:path, file:// or a local path."""

def detect(rest: bool, timeout: int) -> Dict[str, Optional[str]]:
    """Decide the provider from `origin` (R-4)."""

def api(method: str, path: str, payload: Optional[Dict[str, object]], timeout: int) -> object:
    """One `glab api` call; returns the parsed JSON or raises ForgeError."""

def normalize(mr: object) -> Dict[str, object]:
    """Convert one GitLab MR to <MR>, or raise ForgeError("rejected")."""

def escape_quick_actions(body: str) -> str:
    """Escape the slash of every line that GitLab could read as a quick action (J-7)."""

def main(argv: Sequence[str]) -> int: ...
```

### Defensive contract

```text
CLI (all operations)
  Validates:  operation → one of OPERATIONS or `commands`; --timeout → 1..60; --number → 1..2147483647;
              --branch, --base, --head → 1..255 characters, no blanks or control characters, no leading "-";
              --title → one line, 1..255 characters with the draft prefix;
              --body-file → a regular UTF-8 file, not blank, ≤ MAX_BODY_CHARS after escaping
  Fails with: invalid input → exit 2; every other failure → exit 1 with one class line
  Invariants: never prints a token, an origin URL or child output; writes no file; changes no ref;
              sends no field and no call that merges an MR or sets it to merge later

parse_origin
  Validates:  url → any text
  Fails with: never fails; `detect` shows "?" for each unsafe character of a host
  Invariants: pure; credentials are dropped

detect
  Validates:  a gitlab.com path → at least two segments of [A-Za-z0-9_.-]+, none "." or ".."
  Fails with: `git` missing or not a repository → unavailable; a bad gitlab.com path → rejected;
              another host, not loopback and without --rest, that `gh` calls unknown → unsupported
  Invariants: read-only; calls no network tool for gitlab.com, github.com, no origin or a local path

api
  Validates:  none for its arguments — internal, validated by the CLI; the answer must be JSON
  Fails with: `glab` missing → unavailable; 401 → auth; 403 → permission; 404 → not-found;
              429, 5xx, no HTTP status, timeout → transient; any other status or invalid JSON → rejected
  Invariants: argument list, no shell; --hostname gitlab.com; a GET is retried once when transient, a write never

pr-for-branch
  Validates:  each MR has every field that normalize reads, with its type
  Fails with: the classes of api; a bad MR, or more than MAX_PAGES pages → rejected
  Invariants: returns only MRs with source project = target project and author = the `GET user` login;
              all pages or an error, never a partial list

pr-create
  Validates:  the CLI rules
  Fails with: the classes of api; 409 without an open loop MR on re-read → rejected
  Invariants: at most one POST; an existing open loop MR is returned unchanged with "created": false

pr-body / pr-edit-body
  Validates:  the MR's `description` → text, or null (read as ""); the edited MR's `iid` and `web_url`
  Fails with: the classes of api
  Invariants: an edit changes the description only; the state block line is sent unchanged

commands
  Validates:  no arguments
  Fails with: never fails
  Invariants: prints OPERATIONS
```

## 6. Steps

### Step 1 — Detection, transport and login

**Goal:** The helper decides the provider and proves the `glab` login with bounded, leak-free calls.

**File(s):** `scripts/agentic_forge.py`

**Types/Signatures:**

```python
def parse_origin(url: str) -> Origin: ...
def detect(rest: bool, timeout: int) -> Dict[str, Optional[str]]: ...
def api(method: str, path: str, payload: Optional[Dict[str, object]], timeout: int) -> object: ...
def main(argv: Sequence[str]) -> int: ...
```

**Implementation Notes:**
- Standard library only, Python ≥ 3.8, in the style of `scripts/agentic_affected_cases.py` (docstring contract blocks, `subprocess.run` with an argument list).
- Read the remote names with `git remote` first, so that "no origin" is not confused with a failed `git`; then `git remote get-url origin`, which applies `insteadOf`.
- A text with no scheme is scp-style only when a `:` comes before the first `/`; otherwise it is a local path. Compare hosts exactly and in lower case: `gitlab.com.example.org` is not gitlab.com.
- For another host, run `gh repo view --json nameWithOwner` and use only its exit status. With `--rest`, return `github` with no call (J-1).
- Call `glab api --hostname gitlab.com --method <M> <path>`; for a payload add `-H "Content-Type: application/json" --input -`. The status is the last `(HTTP <nnn>)` on stderr (format checked on 1.53.0: `glab: 401 Unauthorized (HTTP 401)`; a connection error has none).
- Replace argparse's own error output: it echoes the argument, which breaks the fixed line.
- Implements the CLI, `parse_origin`, `detect` and `api` blocks.

**Done-when:** `detect-*` and `login-*` pass, and lint has no new problem.

### Step 2 — MR operations

**Goal:** The helper finds, creates, reads and edits the loop's MR with the field names the loop already reads.

**File(s):** `scripts/agentic_forge.py`

**Types/Signatures:**

```python
def normalize(mr: object) -> Dict[str, object]: ...
def escape_quick_actions(body: str) -> str: ...
def pr_for_branch(project: str, branch: str, timeout: int) -> List[Dict[str, object]]: ...
def pr_create(project: str, base: str, head: str, title: str, body: str, draft: bool,
              timeout: int) -> Dict[str, object]: ...
def pr_body(project: str, number: int, timeout: int) -> Dict[str, object]: ...
def pr_edit_body(project: str, number: int, body: str, timeout: int) -> Dict[str, object]: ...
```

**Implementation Notes:**
- `project` comes from the same origin reading as `detect`; when the provider is not `gitlab`, these operations and `login` end `unsupported`. In the path it is `urllib.parse.quote(project, safe="")`; query values are quoted too.
- List with `state=all`, `source_branch`, `per_page=100` and an explicit `page`, until a page has fewer than 100 items. Apply the loop-MR filter locally, whatever the server filtered.
- Fields read: `iid`, `state`, `draft`, `web_url`, `source_branch`, `sha`, `source_project_id`, `target_project_id`, `author.username`, `merged_at` (may be null).
- `pr-create`: look for an open loop MR, then POST once. On `transient` or HTTP 409, look again; if none is found, raise the original class.
- The POST body has exactly `source_branch`, `target_branch`, `title`, `description`. The PUT body has exactly `description`.
- Implements the `pr-*` blocks.

**Done-when:** `create-*`, `body-*` and `branch-*` pass, and the fake `gh` log is empty in all of them.

### Step 3 — GitLab reference

**Goal:** A loop on a non-`github.com` host finds in one file what to run, when to stop, and what is not available yet.

**File(s):** `references/backlog-gitlab.md`

**Types/Signatures:**

```markdown
# GitLab and other hosts
## Provider        detect (with --rest when `remote.mode` is `rest`), the result for each provider, the stop reasons
## Operations      | Operation | GitLab form |   rows named exactly as in Remote operations
## Errors          class → what the loop does
```

**Implementation Notes:**
- **Provider.** Run `git fetch` and read `remote.mode` as in Project config when the host is not gitlab.com. `github` → the skill applies as written. `gitlab` → run `login`. Any failure of `detect` or `login` → the tick ends `STOPPED` with the helper's line as the stop reason, before any state write, branch or commit. If `python3` is missing: on gitlab.com stop with that reason; on another host apply the same rule by hand with `gh repo view`.
- **GitLab.** `--source github:<label>` stops with the reason `github source on a gitlab.com repository`. `gh` is never run, anywhere in the skill. The PR number is the MR number; `pr` holds the MR URL. The state block, its rules and `git push` are unchanged. "PR for a branch" and the idempotent-create check are already filtered to loop MRs.
- **Operations.** Rows with a form: "PR for a branch", "Create PR" (with `--draft`), "PR body", "Edit PR body"; the loop's login is `login`. Quote every value. Every other row is `not available yet` and is not run: "Loop PRs" and "PR labels and comments" count as a failed trust read; "Create label" is recorded in the report; an `in-review` item stays as it is, also with `--auto-merge`, and the report says that its MR was not checked.
- **Errors.** `auth` after tick start → as `gh` not authenticated in Git policy; `permission` → "not permitted", and for "Create PR" an `infra` failure; `transient`, `rejected`, `not-found`, `unavailable` → an `infra` failure, except for the trust reads. Exit 2 → correct the argument (for example a shorter title) and run it again once.
- Use `<group>/<project>` in every example.

**Done-when:** Lint reports no broken path or link; `grep -nE 'glab (mr|ci|auth)' references/backlog-gitlab.md` prints nothing.

### Step 4 — Routing and lint pins

**Goal:** The skill routes to the reference at tick start without growing, and lint keeps the parts in step.

**File(s):** `skills/agentic-backlog/SKILL.md`, `scripts/lint_plugin.py`, `README.md` (the layout row only)

**Types/Signatures:**

```markdown
### Provider

When `origin` is on a host other than `github.com` (a missing `origin` or a local path has none), read `${CLAUDE_PLUGIN_ROOT}/references/backlog-gitlab.md` before any other tick step, because it holds which hosts count as GitHub, as GitLab or stop the tick, the login check, and the GitLab form of the operations above. On gitlab.com never run `gh`.
```

```python
# scripts/lint_plugin.py
FG_PREFIX = "forge contract: "
FG_HELPER = "scripts/agentic_forge.py"
FG_SELFTEST = "scripts/agentic_forge_selftest.py"
FG_REF = "references/backlog-gitlab.md"
FG_STEP1 = "Then settle the [provider](#provider) from `git remote get-url origin`."       # on the tick-start step 1 line
FG_CASE_PREFIXES: Tuple[str, ...] = ("detect-", "login-", "create-", "body-", "branch-")

def _forge_findings(skill: str, reference: str, operations: Tuple[str, ...]) -> List[Tuple[str, str]]:
    """Pure core of check 20: (file, message) pairs, [] when clean."""

def _selftest_forge() -> List[str]:
    """In-memory mutants of a clean fixture: each must give its finding."""

def check_forge_contract(root: Path) -> None:
    """Check 20: self-test green, step 1 routed, reference complete."""
```

```text
agentic_forge_selftest.py <repo>     prints '<case>: ok|FAILED <detail>' per case, then 'cases: <n>; ok: <n>; failed: <n>'

check_forge_contract
  Validates:  root → an existing directory (guaranteed by main())
  Fails with: never raises; each violation → one report line with FG_PREFIX
  Invariants: read-only; runs the self-test and `commands` through _run_helper from a temporary directory
```

**Implementation Notes:**
- Put `### Provider` right after the Remote operations table, and append the `FG_STEP1` sentence to the end of tick-start step 1. Change nothing in the table.
- Pay for it by deleting two texts that repeat others and that no lint pin or eval names: the paragraph that starts "The loop is built to survive unattended runs" (its four links lead to the sections that hold the rules), and the `WAITING_BACKGROUND` bullet of "Status rules" (the last paragraph of Pacing says the same). Result: 83785 bytes; ceiling 83952, not raised. If the text changes, keep it within that size.
- Add an `OnDemandSection` with heading `### Provider`, `FG_REF`, the trigger above, and `when`: "At tick-start step 1, when `origin` is on a host other than `github.com`". Add the matching README row in registry order.
- Check 20 requires: self-test exit 0, `failed: 0`, and at least one `ok` case per `FG_CASE_PREFIXES` entry; `FG_STEP1` on the step 1 line; every name printed by `commands` in the reference; no `glab mr` or `glab ci` in the reference or the helper.
- `_run_helper` has a 30 s limit: the self-test uses `--timeout 1` for its hanging cases.

**Done-when:** `python3 -I scripts/lint_plugin.py` prints 0 problems, `wc -c` of the skill is ≤ 83952, and the AC-7 comparison prints `same`.

## 7. Delivery Record

**Delivered:** 2026-12-23   **Baseline:** `9b45567`

| Criterion | Test (`scripts/agentic_forge_selftest.py` › group) | Red evidence | Green evidence |
|-----------|-----------------------------------------------------|--------------|----------------|
| AC-1 | `detect-gitlab-*`, `detect-github-*`, `detect-local-*`, `detect-rest-*` | failed: helper not implemented | passed |
| AC-2 | `detect-other-*`, `detect-foreign-*` | failed: helper not implemented | passed |
| AC-3 | `login-*` | failed: helper not implemented | passed |
| AC-4 | `create-*` | failed: helper not implemented | passed |
| AC-5 | `body-*` | failed: helper not implemented | passed |
| AC-6 | `branch-*` | failed: helper not implemented | passed |
| AC-7 | lint checks 16, 17, 20 and the table comparison | not run red (lint wiring is part of step 4) | 0 problems; `same` |

**Files changed:** `scripts/agentic_forge.py` — forge helper; `scripts/agentic_forge_selftest.py` — its cases; `references/backlog-gitlab.md` — GitLab rules; `skills/agentic-backlog/SKILL.md` — routing; `scripts/lint_plugin.py` — check 20; `README.md`, `CLAUDE.md` — descriptions.
**Tests:** 72 added — command: `python3 -I -B scripts/agentic_forge_selftest.py .` — result: 72 passed, 0 failed; lint: `python3 -I scripts/lint_plugin.py` — exit 0.
**Sandbox check (helper only, sanitized):** against a private gitlab.com project: `detect`, `login`, `pr-create` twice (second returned `"created": false`), `pr-body` (block line identical), `pr-edit-body`; `/close` and `/label` lines did not run; a `gh` stub on `PATH` was never called.
**End-to-end tick (SC-1, sanitized):** one `agentic-backlog` run (Sonnet) with this branch as the plugin, against a private gitlab.com project: SDD item to an open MR with the state block as its last line, not merged and not set to merge later; `detect`, `login` and `pr-create` went through the helper; no tool call of the loop or its agents ran `gh` (the two `gh pr view --json url` calls seen on a `PATH` stub come from the Claude Code CLI after a `git push`, reproduced with a push-only session).
**Smoke evals:** `--tag smoke` on the committed code — 29 of 29 cases at 1.00.
**Review findings:** 5 found, 5 fixed, 0 open — probe failure stopped working GitHub loops; MR of a deleted fork blocked a branch; odd host forms refused even with `--rest`; `/goal` spun on GitLab; carriage return bypassed the quick-action escape.
**Docs updated:** `README.md`, `CLAUDE.md`
**Deviations from card:** the four steps ran in one implementer pass; `_` added to host characters; detection stops only when `gh` says the host is unknown (D-13); review fixes applied by the orchestrator.
**Learnings:** the live `gh` message is the only safe evidence of a foreign host; a proxy with a non-loopback host name needs `remote.mode: rest`; O-05 must apply the quick-action escape to notes too.
