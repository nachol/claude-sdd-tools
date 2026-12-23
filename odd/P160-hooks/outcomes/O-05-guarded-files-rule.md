# O-05 — Rule 4: the backlog file and the project config

**Map:** `../map.md`   **Depends on:** O-01   **Risk:** low

## 1. Outcome

While a stage of the backlog loop is running in a repository, a `Write` or `Edit` of its human-authored backlog file or of its root `agentic-backlog.yaml` is rejected before it runs (exit 2, stderr `loop_guard: blocked: guarded-files`). Every other write passes, and so does every write when no stage is running.

## 2. Acceptance Criteria

Harness: `python3 -I -B scripts/loop_guard_selftest.py <repo>`. Edge runner (new): `python3 -I -B odd/P160-hooks/outcomes/evidence/files_hook_contract.py <repo> <scratch>`. Both run under `python3 -I scripts/lint_plugin.py` (check 18).

"Live stage" means a `state.json` whose `inflight` entry has a running owner process and a heartbeat of now.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 (failure path) | **Given** a live stage **When** `Write` or `Edit` targets the backlog file, at `backlog.md` or at another path (`docs/items.md`), by an absolute path, a relative path or one with `..` **Then** exit 2, empty stdout, stderr exactly `loop_guard: blocked: guarded-files` | Test: harness › `B-files-backlog`; edge runner › `backlog-*` |
| AC-2 (failure path) | **Given** a live stage **When** `Write` or `Edit` targets the root `agentic-backlog.yaml`, existing or not **Then** the same rejection | Test: harness › `B-files-config`; edge runner › `config-*` |
| AC-3 | **Given** the same live stage **When** the loop writes any other file (a report, `.agentic-backlog/state.json`, `.agentic-backlog/inputs/<id>.md` that holds a copy of the item, `templates/agentic-backlog.yaml`, a document that quotes items the state does not know, a file of a nested worktree) **Then** exit 0, no output | Test: harness › `A-files-other` (also gates the latency, NFR-1); edge runner › `other-*` |
| AC-4 | **Given** the backlog file and the config of AC-1 and AC-2 **When** no stage is running (`inflight: []` with a leftover `tick`; owner process gone; its pid reused, so `pid_start` differs; heartbeat 7200 s old or older; no `.agentic-backlog/state.json`) **Then** exit 0, no output | Test: harness › `A-files-no-stage`; edge runner › `idle-*` |
| AC-5 (failure path) | **Given** a state that cannot be read as expected (invalid JSON, not an object, `inflight` or `items` of another type, an entry without `owner` or `heartbeat_at`, no `ps` on `PATH`) or an odd `file_path` (missing, not a string, with a NUL, longer than 4096 characters) **When** the guard runs **Then** exit 0, no output, no traceback | Test: edge runner › `odd-*` |
| AC-6 | **Given** the finished change **When** `--status` and the lint run **Then** the banner is exactly `loop_guard active; allow-by-default; rules: home-path, pycache, git-history, guarded-files`, and the lint fails if a rule-4 fixture, the edge runner, the word `files` on the skill's hook line, or a rule name in the README `### Hook` section is missing | Test: harness › `--status`; `scripts/lint_plugin.py` › check 18 |

Test notes:

- No masked passes (map D-10): each allow row of AC-3 to AC-5 differs in one fact from a row that is blocked, in the same scratch repository. Allow rows pass on the unchanged guard, so red evidence comes from the `B-*`, `backlog-*` and `config-*` rows only.
- A fixture is static JSON and cannot name a live process. The harness replaces the tokens `@OWNER_PID@`, `@OWNER_START@` and `@NOW@` in `staged_files` values with its own pid, its own `ps -o lstart=` output and the current UTC time.
- For the dead-owner row, use the pid of a child that has already exited and been waited for.

## 3. Scope

**In:** `scripts/loop_guard.py`; harness (tokens, banner); fixtures `B-files-backlog`, `B-files-config`, `A-files-other`, `A-files-no-stage`; the edge runner; check 18; README `### Hook`; the check 18 text in `CLAUDE.md`.

**Out:**
- The loop skill: its hook line already says `files`.
- Writes through `Bash` (`sed -i`, `>`, `git checkout`), and `NotebookEdit`.
- The parts of a tick with no `inflight` entry (tick start, triage, end of tick): the state has no trustworthy mark for them (J-1).
- Loop files under `.agentic-backlog/`.

**Applies from the map:** R-1, R-2, the hard constraint on the tick's own actions, NFR-1 to NFR-3, Q-2, D-10 (no masked passes, fast edge runner in lint), D-12, the conventions of 2.5.

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Behavioral contract | A tick is running when an `inflight` entry has a live owner: `ps -o lstart= -p <owner.pid>` equals `owner.pid_start` (whitespace normalized) | `tick` is written at tick start and never cleared, so it proves nothing. `inflight` has no other lock. This is the skill's own same-host live-owner test, so a crashed session stops blocking at once. An owner on another host never matches and passes | decided |
| J-2 | Edge cases | In addition, `heartbeat_at` must be less than 7200 s old (the default of `inflight.stale_after_s`; the hook does not read the YAML) | After `Esc` or an API error the dead stage stays in `inflight` and its session is still alive, so J-1 alone would block the human until the next tick. The bound limits that to 2 hours. A shorter bound is unsafe: live stages were seen with heartbeats 22 and 45 minutes old. Cost: a stage with no heartbeat for 2 hours is not guarded | decided (self-decided) |
| J-3 | Internal mapping | The backlog file is recognized by its format, at any path outside `.agentic-backlog/`: a level-2 section whose first fenced block is a `yaml` block with an `id:` that is a key of `items` in the state | The path comes from `--source file:<path>` and is not stored anywhere, and D-12 rules out a skill change. Tried on every tracked file of this repository: `backlog.md` matches; specs, cards, the template and eval fixtures have item blocks too, but with ids the state does not know. The loop's own `inputs/<id>.md` copies an item, hence the excluded folder. Cost: a document that quotes a real item in full is blocked during a stage | decided (self-decided) |
| J-4 | Edge cases | The repository is the nearest folder above the target that holds `.agentic-backlog/state.json`; no git call, and the payload `cwd` only resolves a relative path | Scopes the rule to loop repositories (stricter than the markers of rule 1, because without a state there is no tick) and is right from a subfolder or a nested worktree | decided |
| J-5 | Error model | Anything that cannot be read passes | The hook is best-effort (map 2.4); a broken state must not lock the human out | decided |
| J-6 | Behavioral contract | Any session is blocked during a live stage, not only the loop's own | This is the rule as the backlog item states it. The payload does not identify the loop's session, and the state does not store a session id | decided |

## 5. Contract

`scripts/loop_guard.py`. The CLI keeps its exit statuses and message format.

```python
RULES = ("home-path", "pycache", "git-history", "guarded-files")

STATE_FILE = os.path.join(".agentic-backlog", "state.json")
CONFIG_FILE = "agentic-backlog.yaml"
HEARTBEAT_MAX_S = 7200          # J-2
MAX_PATH_CHARS = 4096
MAX_READ_CHARS = 4_000_000      # per file; a longer state is unreadable, a longer backlog is cut
PS_TIMEOUT_S = 2

# J-3: a "## " section whose first fenced block is a yaml block with an id. No line of the match
# may start another section or fence, which also keeps the search linear.
BACKLOG_ITEM_RE = re.compile(
    r"^## [^\n]*\n(?:(?!## |[ \t]*```)[^\n]*\n)*[ \t]*```ya?ml[ \t]*\n"
    r"(?:(?!## |[ \t]*```)[^\n]*\n)*?id:[ \t]*[\"']?([^\s\"'#]+)",
    re.MULTILINE)


def _stage_running(state: dict) -> bool:
    """True iff an inflight entry has a live owner process and a recent heartbeat."""


def _guarded_file(path: str, cwd: str) -> bool:
    """True iff `path` is the backlog file or the project config of a repository in which a
    stage of the loop is running."""


def _blocking_rule(payload: dict) -> Optional[str]:
    """Write and Edit: guarded-files or None. Bash: unchanged."""
```

### Defensive contract

```text
_stage_running(state)
  Validates:  inflight -> list; entry -> dict; owner -> dict; owner.pid -> decimal digits (int or
              string); owner.pid_start -> non-empty string; heartbeat_at -> UTC
              YYYY-MM-DDTHH:MM:SS..., less than HEARTBEAT_MAX_S away from now
  Fails with: never fails; an invalid entry, a missing ps, a ps error or timeout -> not running
  Invariants: read-only; ps runs without a shell, bounded by PS_TIMEOUT_S, and only for an entry
              whose other fields are valid

_guarded_file(path, cwd)
  Validates:  path -> at most MAX_PATH_CHARS; a relative path needs a non-empty cwd
  Fails with: never fails; OSError, ValueError or RecursionError while reading -> False
  Invariants: read-only; no git; at most two files read, MAX_READ_CHARS each; ps runs only when
              the path is already known to be guarded

_blocking_rule(payload)
  Validates:  Write/Edit -> file_path is a string, cwd is a string or ignored; Bash unchanged
  Fails with: never fails; a rule name or None
  Invariants: rules 1-3 never apply to Write or Edit; rule 4 never applies to Bash
```

README `### Hook`: a table row for `guarded-files` replaces the sentence "A fourth rule, ... is not enforced yet". The section also states what the rule misses (section 3, Out) and what to do when a stage was interrupted: run the loop again, edit the file outside Claude Code, or wait for the 2-hour bound (J-2).

## 6. Steps

### Step 1 — Guard rule

**Goal:** `loop_guard.py` rejects the guarded writes and nothing else (AC-1 to AC-5, banner of AC-6).

**File(s):** `scripts/loop_guard.py`

**Types/Signatures:** the code block of section 5.

**Implementation Notes:**
- `_guarded_file`, cheapest check first: join a relative path to `cwd` and `os.path.normpath` it; walk up to the folder that holds `STATE_FILE` (none: `False`); parse the state; stop if `inflight` is empty; stop if the relative path is inside `.agentic-backlog/`; then test the path (`CONFIG_FILE`, or an existing regular file with a `BACKLOG_ITEM_RE` id in `items`); call `_stage_running` last. An ordinary write thus never starts `ps` (about 15 ms).
- The config is matched by its path relative to the repository, so `templates/agentic-backlog.yaml` passes. It does not have to exist.
- Read text as UTF-8 with `errors="replace"`; check `os.path.isfile` before opening, so a FIFO is never opened.
- Parse the heartbeat with `calendar.timegm(time.strptime(value[:19], "%Y-%m-%dT%H:%M:%S"))` and compare the absolute difference, so a wrong clock cannot extend the block.
- Pass `ps` the unchanged environment: the time zone affects `lstart`, and the loop wrote it from the same environment. Do not add a host check: a pid of another host does not have the same start time.
- Update the module and function docstrings that say rule 4 is pending or that every `Write` and `Edit` is allowed.

**Done-when:** the harness and the edge runner exit 0 (`files: ok`), and the `wired`, `pycache --core` and `history` runners still print their ok lines.

### Step 2 — Pins and text

**Goal:** the lint keeps rule 4, its tests and its documentation together (AC-6).

**File(s):** `scripts/lint_plugin.py`, `README.md`, `CLAUDE.md`

**Types/Signatures:**

```python
HOOK_RULE4_IDS = {"B-files-backlog", "B-files-config", "A-files-other", "A-files-no-stage"}
HOOK_SKILL_RULE4 = "files"               # on the skill line that names scripts/loop_guard.py
HOOK_RULE_NAMES = ("home-path", "pycache", "git-history", "guarded-files")   # each as `name` in README ### Hook
FILES_RUNNER_REL = os.path.join("odd", "P160-hooks", "outcomes", "evidence",
                                "files_hook_contract.py")
```

**Implementation Notes:**
- Extend `check_hook_contract` in the way rule 1 did: fixture ids in the semantic gate, one skill-line pin, and one gate that runs the edge runner in a temporary directory outside the repository and requires exit 0 and `files: ok`.
- Messages: `loop skill does not name the files rule`, `README hook section does not name <rule>`, `files edge gate: <first failure>`.
- Update the check 18 text in the lint docstring and in `CLAUDE.md`, and the README as section 5 says.
- Do not change `skills/agentic-backlog/SKILL.md`.

**Done-when:** `python3 -I scripts/lint_plugin.py` prints 0 problems; it reports a problem when one rule-4 fixture, the edge runner, or the README row is removed from a copy of the repository; `git diff --name-only` lists nothing under `skills/`, `agents/`, `references/` or `evals/`.

## 7. Delivery Record

**Baseline:** `5b7feb0`  **Status:** delivered.

**Done:** steps 1 and 2.

**Tests:** red first: 27 edge rows, the two `B-files-*` fixtures and the `--status` banner failed on the unchanged guard. Scoped command: `python3 -I -B scripts/loop_guard_selftest.py .` — 21 passed, 0 failed; `files_hook_contract.py` — 102 rows, 0 failed — lint: `python3 -I scripts/lint_plugin.py` — exit 0.

**Review:** 5 findings, 5 fixed: a nested worktree's backlog was blocked; prose before the block left a backlog unguarded; a quadratic regex on indented fences; a BOM hid a first-line item; the README lint bullet omitted rule 4.

**Deviations:** J-3 now means the first fenced block of a section; the lookup stops at a working-tree boundary with no loop state.
