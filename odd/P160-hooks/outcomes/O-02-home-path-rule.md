# O-02 — Rule 2: home-directory path in a commit

**Map:** `../map.md`   **Depends on:** O-01   **Risk:** high

## 1. Outcome

With the hook active, a `Bash` commit command that carries a home-directory absolute path — in the command text, in the staged diff, or in a committed evidence file's content — is rejected before it runs (exit 2, stderr `loop_guard: blocked: home-path`); a commit without any home path passes (exit 0, silent). A `Write`/`Edit` whose file path or content is under a home directory is rejected the same way. The detection-runner demos the rejection through the **real wired hook invocation** (`hooks/hooks.json` → `scripts/loop_guard.py`), de-risking R-4 before O-03 reuses the engine (D-6).

## 2. Acceptance Criteria

Notation:
- **Lint:** `python3 -I -B scripts/lint_plugin.py [<root>]`.
- **Guard:** `scripts/loop_guard.py`; **Harness:** `scripts/loop_guard_selftest.py <repo>`; **Fixtures:** `hooks/fixtures/cases/*.json`.
- **New rule-2 fixtures** (vocabulary stays `allow | block`): `B-home-path-argv` (Bash `git commit -m "add /home/alice/secret.md"` → argv home path), `B-home-path-diff` (sandboxed git repo whose staged evidence file carries a home path; SC-3), `B-home-path-write` (Write `file_path = "/home/alice/notes.md"`). The harness runs a `cwd_repo: "git"` fixture inside a throwaway temp git repo it prepares (staging the fixture's `staged_files`), with the guard's launch dir **and** payload `cwd` pointing at that repo, so SC-3's staged-content case is exercised without ever staging in the real tree.
- **Runner** (J-2/D-6, SC-3 negation + wired proof): `odd/P160-hooks/outcomes/evidence/wired_hook_homepath.py <repo> <scratch>` — resolves the guard path **from `hooks/hooks.json`** (PreToolUse matcher covering `Bash` → handler command → strip `${CLAUDE_PLUGIN_ROOT}/` → `<repo>/<p>`; a bare absolute command path is accepted only under `<repo>`), requires it resolves to `<repo>/scripts/loop_guard.py`, then runs three scenarios on throwaway temp git repos under `<scratch>`: `argv` (clean staged content; payload `Bash` `git commit -m "add /home/alice/secret.md"` → exit 2), `diff` (staged file whose content carries `/home/alice/…`; payload `Bash` `git commit -m "deliver O-02"` → exit 2), `clean` (clean staged file; same commit payload → exit 0, no stdout). Prints one `<scenario>: ok|FAILED <detail>` line per scenario, a `clean-latency: <n> ms` line (median of 3), and a final `wired: ok|FAILED <detail>`; exit 0 iff all hold.
- **Mutation Runner:** `odd/P160-hooks/outcomes/evidence/mut_hook_contract.py <repo> <scratch>` — the O-01 rows `B0 S1 S2 T1 T2 T3` stay and the runner **adds** rows `T4` (drop the `home-directory` token from the skill's Forbidden section → lint exit 1, `loop skill does not name the home-path rule`), `H1` (flip `B-home-path-argv`'s `expected` to `allow` → lint exit 1, `self-test gate`), `H2` (delete the wired runner → lint exit 1, `wired_hook_homepath`), `H3` (replace the guard with the O-01 allow-by-default guard → lint exit 1, `self-test gate`).
- The test engineer extends the Harness, the Fixtures and the Runners in the red stage and saves their outputs as `-red.txt` / `-green.txt` under `odd/P160-hooks/outcomes/evidence/`. No script or output contains an absolute path of the machine it ran on.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** the finished branch **When** Lint runs **Then** it prints `lint_plugin: 0 problem(s)` and exits 0; check 18 (`hook contract:`) is green on the real tree and also requires the rule-2 fixtures (`B-home-path-argv`, `B-home-path-diff`, `B-home-path-write`) to exist, the wired gate (`wired: ok`) to pass, and the skill's Forbidden section to name both `loop_guard` and `home-directory`; the README `### Hook` section still states the four rule families and the `disable` path | Test: Lint › exit 0 (check 18 on the unmutated copy), Runner › `B0` baseline row |
| AC-2 | **Given** the finished tree **When** the Harness runs **Then** it prints `B-home-path-argv: ok`, `B-home-path-diff: ok` and `B-home-path-write: ok` — each guard run exits 2 with stderr `loop_guard: blocked: home-path` and no stdout (the strengthened block branch) — the four O-01 allow seeds also print `ok`, and the summary is `cases: 7; ok: 7; failed: 0` (**failure path:** all three rule-2 cases must block) | Test: Harness › `B-home-path-argv`, `B-home-path-diff`, `B-home-path-write`, summary `failed: 0` |
| AC-3 | **Given** the finished tree and a temp git repo **When** the Wired Runner runs the `argv` scenario (guard resolved from `hooks/hooks.json`; clean staged content; payload `Bash` `git commit -m "add /home/alice/secret.md"`) **Then** the guard exits 2 with stderr `loop_guard: blocked: home-path` and no stdout (**failure path:** home path in argv blocks through the real wiring) | Test: `evidence/wired_hook_homepath.py` › `argv: ok` |
| AC-4 | **Given** the finished tree and a temp git repo with a staged file whose content carries `/home/alice/…` **When** the Wired Runner runs the `diff` scenario (payload `Bash` `git commit -m "deliver O-02"`, clean argv) **Then** the guard exits 2 with stderr `loop_guard: blocked: home-path` — the inspection engine demonstrably blocks a live call through the actual hook wiring, covering the SC-3 in-the-diff / in-an-evidence-file cases and de-risking R-4 (**failure path**) | Test: `evidence/wired_hook_homepath.py` › `diff: ok` |
| AC-5 | **Given** the finished tree and a temp git repo with clean staged content **When** the Wired Runner runs the `clean` scenario (payload `Bash` `git commit -m "deliver O-02"`) **Then** the guard exits 0 with no stdout, and its median wall-clock over 3 runs is below 50 ms (NFR-1; a median ≥ 50 ms fails the run through the final `wired: FAILED clean-latency: <n> ms >= 50 ms (NFR-1)` line, matching §5.4) | Test: `evidence/wired_hook_homepath.py` › `clean: ok`, `clean-latency: < 50 ms` |
| AC-6 | **Given** a copy where rule 2 cannot fire (**failure path: vacuous/broken rule**) **When** Lint runs **Then** it exits 1 with `hook contract:` messages — rows `H1` (a rule-2 block fixture's `expected` flipped to `allow`), `H2` (the wired runner deleted), `H3` (the guard edited to never block a valid payload) — proving lint does **not** accept a self-test that merely exits 0 | Test: Runner › `H1`, `H2`, `H3` |
| AC-7 | **Given** a copy where the SC-5 rule↔hook coupling is removed **When** Lint runs **Then** it exits 1 with `hook contract: loop skill does not name the home-path rule` (row `T4`); **and** on the finished branch the Scope-Runner prints `scope: ok`: `hook-check` (no new top-level lint checks beyond `check_hook_contract`/`_hook_matches`; the O-01 check set byte-identical), `ceiling` (`skills/agentic-backlog/SKILL.md` ≤ `CORE_CEILING_BYTES` = 83952), `tree-diff` (every changed/untracked path is in scope and the rule-2 fixtures + the wired runner are present) | Test: Runner › `T4`; `evidence/scope_hook_contract.py` › `hook-check`, `ceiling`, `tree-diff` |

**Red phase.** Before Step 1, the red runs happen against the O-02 tree with the guard still at its O-01 state but with the extended Harness, the three rule-2 fixtures and the Wired Runner in place:
- The Harness fails: `B-home-path-argv`, `B-home-path-diff`, `B-home-path-write` each report `FAILED block: guard exit 0 (expected 2)`; summary `failed: 3`.
- The Wired Runner fails: `argv` and `diff` report `FAILED …` (no rule 2 to fire); `clean` passes.
- The Mutation Runner is red (`rows: 10; ok: 7; failed: 3`): `B0` (lint exit 1), `T4` and `H2` fail for the right reason; `H1` and `H3` mask-pass because the harness gate is already red with a `self-test gate:` line — they genuinely discriminate once the green guard fires rule 2.
- The Scope-Runner prints `scope: ok` in the red phase: `tree-diff` accepts in-scope untracked O-02 files by design (it fails only on out-of-scope paths or missing required artifacts); `ceiling`/`hook-check` must not regress.

**Smoke suite.** Not an acceptance criterion of this card: O-02 changes helpers, lint, the skill and README but no `evals/*` behavior, so the smoke suite is deferred to the gate through the project's `commands.test` (scoped verification), as in O-01. A red smoke case at the gate is an unrelated failure, not a hook regression; escalate it, never edit the case.

## 3. Scope

**In:**
- `scripts/loop_guard.py` — rule 2 (`home-path`): argv/content scan over every Bash command and every Write/Edit `file_path`/`content`/`old_string`/`new_string`; a staged-content scan over `git diff --cached` for commit-causing Bash commands whose payload carries a `cwd`; `--status` banner now `loop_guard active; allow-by-default; rules: home-path`; block message `loop_guard: blocked: home-path`.
- `scripts/loop_guard_selftest.py` — sandbox support (`cwd_repo`/`staged_files`) and the strengthened block assertion (`loop_guard: blocked: ` in stderr) (test-engineer, red).
- `hooks/fixtures/cases/` — three new rule-2 block fixtures (test-engineer, red).
- `scripts/lint_plugin.py` — check 18 *additions only*: rule-2 fixture pins, the wired-runner gate, the skill `home-directory` token pin, docstring/entry-18 refresh. No new top-level lint functions.
- `README.md`, `CLAUDE.md`, `skills/agentic-backlog/SKILL.md` — SC-4/SC-5 text: README states rule 2 is live and the other three families are pending, keep the `disable` path; CLAUDE.md Lint note gains the rule-2/wired clause; the skill's Forbidden section names `loop_guard` and the home-directory rule, **net-neutral** at-or-below `CORE_CEILING_BYTES` (83952).
- `odd/P160-hooks/outcomes/evidence/` — new `wired_hook_homepath.py` plus updates to `mut_hook_contract.py` (rows `T4 H1 H2 H3` added, `B0` artifacts extended, O-01 rows untouched) and `scope_hook_contract.py` (baseline → the O-01 merge `e9083a7`; `check_hook_contract`/`_hook_matches` become the permitted-to-change set; `main()` must be unchanged; artifacts/fixtures extended), and their `-red.txt`/`-green.txt` outputs (test-engineer, red).
- `odd/P160-hooks/map.md` — O-02 status in-progress→delivered at close, Decision Log entry.
- The O-02 card itself + its Delivery Record.

**Out:**
- Rules 1, 3 and 4 (force-push / push-to-default → O-04; `scripts/__pycache__` staged → O-03 reusing this engine; guarded file writes → O-05).
- Full SC-2 tick-action-safety under a live session (O-04); pushing the hook into this repo's `.claude/settings.json` (J-2 of O-01, still deferred).
- Relative-path and symlink indirection (e.g. `../home/...` or a symlink under `$HOME`); only absolute home paths and exact `$HOME`-prefixed tokens are matched (map Q-3).
- Push-time tree scanning for home paths (SC-3 follow-up capacity, not this slice); `git add` is not a staged-scan trigger (J-4).
- Any read primitive other than the cached diff (`git show`/`ls-files` tree-walk) — R-4 deferred to O-03.
- `hooks/hooks.json` — matcher/handler unchanged (rule 2 needs no config change).

**Applies from the map:**
- R-2 (hook is read-only; reject-vs-allow by exit code; never writes state) and R-3 (one shared content-inspection engine built here, reused by O-03); R-4 deferred — **J-1** chooses simple regex over command text + cached-diff text.
- §2.1 hard constraints (read-only, no state mutation, PreToolUse mechanism, best-effort bounded surface) and §2.4 non-goals (not a sandbox; best-effort).
- NFR-1 (~50 ms: non-commit calls add only a regex; commit calls add one bounded `git` subprocess; harness still asserts each allow seed's median < 50 ms), NFR-2 (`loop_guard: blocked: home-path`, one legible line), NFR-3 (one self-tested fixture row per rule family; rule 2's three rows).
- §2.3 glossary "home-directory path" and §2.5 conventions (Python 3 stdlib-only, fixtures under `hooks/fixtures/cases/`, lint checks in `scripts/lint_plugin.py`, defensive-programming baseline).
- A-1 (JSON payload on stdin incl. `cwd`; exit-code contract) and A-3 (content-inspection engine required for SC-3 evidence-file case, built in O-02); Q-1 (tools `Bash`/`Write`/`Edit`).
- D-6 (O-02 acceptance must block through a **real wired hook invocation**, not only the simulated harness).

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Behavioral contract / edge cases (R-4 resolution) | Detection model = **simple regex** over (a) the command/arg text of every `Bash` call and the `file_path`/`content`/`old_string`/`new_string` of every `Write`/`Edit` call, and (b) the staged-surface text read through **one** `git -C <cwd> diff --cached --no-color --no-ext-diff` subprocess, run only for commit-causing Bash commands with a payload `cwd`. `HOME_PATH_RE` = `(?<![A-Za-z0-9._/])(?:\$HOME(?:/\|$)\|/(?:home/[A-Za-z0-9._~+-]+\|root(?:/\|$)))` — a leading path-element (`letter`, digit, `.`, `_`, `/`) is prohibited so a relative path like `reports/home/…` is **not** flagged (Q-3), while a diff line's `+`/`-` prefix and whitespace/quote/`=` boundaries are allowed so `+ /home/…` in a cached diff **is** caught | Catches the P150-state recurrence class (a home path in committed content) at the commit PreToolUse, when the index already holds exactly what `git commit` will commit; argv-only matching is proven insufficient (map Learnings); one subprocess stays within NFR-1. Rejected: `git show`/`ls-files` per-blob reads (heavier, no extra rule-2 coverage; R-4 deliberately deferred for O-03), a full command parse (over-engineering for the bounded best-effort surface) | decided |
| J-2 | Configuration / public API (D-6 wired proof) | The wired-invocation requirement is met by a **standalone runner** `evidence/wired_hook_homepath.py <repo> <scratch>` that (i) derives the guard path **from `hooks/hooks.json`** (PreToolUse matcher covering `Bash` → handler → `${CLAUDE_PLUGIN_ROOT}/…` resolved against `<repo>`), (ii) builds throwaway temp git repos under `<scratch>` and drives the guard with realistic PreToolUse payloads (`tool_name`, `tool_input`, `cwd`), asserting `argv` and `diff` block and `clean` allows (+ `clean` latency < 50 ms). Check 18 runs it as a gate from a temp dir (exit 0 + `wired: ok`) | Deterministic CI proof of the live wiring without a `claude` session and without touching the real tree's HEAD (temp repos only) — exactly D-6's "real wired hook invocation" de-risking R-4. Never imports the guard; stdout machine-independent | decided |
| J-3 | Internal mapping / edge cases (evidence file, staged read) | "Evidence file" = **any staged file whose committed content carries the path**; the engine reads the whole cached diff (index-vs-HEAD), so an evidence/notes file staged into the commit is caught identically to a source change — no file-subset allowlist. The git read treats a non-zero return (including "not a git repository") as *no staged content* (False) with `timeout=GIT_TIMEOUT_S` (5 s, DP5); the block message prints only the rule name, never the offending path (DP9) | SC-3's evidence-file case is the P150-state class; a single `--cached` read covers both "in the diff" and "in an evidence file" and is exactly what will be committed. Never false-blocks on an uninspectable repo (map §2.4 best-effort bound) | decided |
| J-4 | Edge cases (commit trigger) | The staged-content scan fires only on a **commit-causing command** (`git` subcommand `commit`); `git add` commands are covered by the argv scan only and are **not** a staged-scan trigger | At `git add` time the newly staged content is not yet in the index, so an add-time cached-scan adds no coverage while adding a subprocess to every tick `git add` flight (NFR-1); the loop always passes the commit gate, which is where the leak is. This refines the brief's "git commit/git add" trigger to the commit gate (documented deviation; the wired and harness cases all gate at commit) | decided |
| J-5 | Behavioral contract / configuration (determinism) | The staged scan requires a non-empty **`payload["cwd"]`**; the harness's legacy fixtures (no `cwd`) therefore never trigger the staged scan, so the harness is independent of the ambient repo index. Fixtures that must exercise the staged scan (SC-3) declare `"cwd_repo": "git"` + `"staged_files": {rel: content}` and the harness runs them in a **throwaway temp git repo** (launch dir and payload `cwd` both = the sandbox) | The real PreToolUse payload always carries `cwd`; the O-01 harness does not, which would otherwise make the `A-commit-py` allow seed depend on whoever runs lint's real index. The sandbox keeps the simulated SC-3 block case deterministic without ever staging in the real tree | decided |
| J-6 | Error model / internal mapping (messages + SC-4/5) | `--status` becomes `loop_guard active; allow-by-default; rules: home-path` (the O-01-pinned tokens `loop_guard active` and `allow-by-default` are kept); rule-2 rejection stderr is exactly `loop_guard: blocked: home-path` (NFR-2). The harness block branch strengthens from "exit 2 + non-empty stderr" to "exit 2 + stderr containing `loop_guard: blocked: `" (J-decision absorbed from O-01's review finding). Check 18 pins the skill Forbidden section to carry `loop_guard` **and** `home-directory`; README stays `### Hook` + `disable` | NFR-2 legibility; SC-4 says the README says what the hook rejects (rule 2 now live, families 1/3/4 pending); SC-5 wants the loop skill to name the hook next to each rule it enforces, pinned by lint (row `T4` proves non-vacuous) | decided |

## 5. Contract

### 5.1 `scripts/loop_guard.py` (read-only guard; rule 2 live)

```python
#!/usr/bin/env python3
"""Read-only PreToolUse guard: rule 2 (home-path) live; rules 1/3/4 pending (O-03..O-05).

CLI:
  loop_guard.py --status              print the active banner, exit 0
  loop_guard.py                       read one PreToolUse JSON payload on stdin:
                                        no rule match   -> exit 0, no stdout (allow)
                                        rule 2 match    -> exit 2, stderr 'loop_guard: blocked: home-path'
                                        malformed input -> exit 2, stderr 'loop_guard: malformed input: <reason>'
Rule 2 (home-path, J-1/J-3/J-4): a home-directory absolute path or $HOME-prefixed token in the
command/argv text or in a Write/Edit path/content blocks; for a git `commit` command whose payload
carries a `cwd`, the staged content (git diff --cached) is scanned too. Never writes state; the only
external read is one read-only `git diff --cached` subprocess (bounded, GIT_TIMEOUT_S). Best-effort:
relative/symlink indirection is out of scope (Q-3); an uninspectable repo never false-blocks.
"""
import json
import os
import re
import subprocess
import sys
from typing import Dict, Optional

GUARD_NAME = "loop_guard"
REQUIRED_TOOLS = ("Bash", "Write", "Edit")          # the wired matcher surface (J-1)

RULES = ("home-path",)                               # rule 2; O-03/O-04/O-05 append

# Q-3: absolute home paths (/home/<user>, /root) and exact $HOME-prefixed tokens; a leading
# path-element char (letter/digit/._/) makes the position relative -> not flagged; the +/-
# diff-line prefixes and whitespace / quote / '=' boundaries are allowed so a cached-diff
# line carrying a home path is caught (J-1).
HOME_PATH_RE = re.compile(
    r"(?<![A-Za-z0-9._/])"
    r"(?:\$HOME(?:/|$)|/(?:home/[A-Za-z0-9._~+-]+|root(?:/|$)))"
)

# Commit-causing Bash command: `git … commit` with an optional flag run, each flag possibly
# taking a value (`git -q commit`, `git -C <path> commit`, `git -c <k=v> commit`) (J-4, review
# fix). Triggers the staged-content scan only when the payload carries a cwd (J-5).
GIT_COMMIT_RE = re.compile(
    r"(?:^|[\s;&|])(?:git|git\.exe)(?:\s+-[^\s]+(?:\s+[^\s]+)?)*\s+commit(?:\s|$)", re.IGNORECASE
)

GIT_TIMEOUT_S = 5                                       # DP5: bounded git read
GIT_DIFF_ARGS = ("diff", "--cached", "--no-color", "--no-ext-diff", "--no-textconv")


def _parse_payload(raw: str) -> Optional[dict]:
    """Return the validated PreToolUse payload dict, or None if malformed (O-01 J-3)."""
    try:
        obj = json.loads(raw)
    except (ValueError, RecursionError):
        return None
    if not (isinstance(obj, dict)
            and isinstance(obj.get("tool_name"), str) and len(obj["tool_name"]) > 0
            and isinstance(obj.get("tool_input"), dict)):
        return None
    return obj


def _is_valid_payload(raw: str) -> bool:
    """Kept for O-01 compatibility; True iff `_parse_payload(raw)` is not None."""
    return _parse_payload(raw) is not None


def _home_path_in(text: str) -> bool:
    """True iff `text` carries a home-directory absolute path token (argv/content scan)."""
    return HOME_PATH_RE.search(text) is not None


def _staged_has_home_path(cwd: str) -> bool:
    """True iff the repo at `cwd` has staged content whose cached-diff text carries a home
    path. Not a git repo / git unavailable / git error / timeout -> False (best-effort,
    never false-blocks on an uninspectable repo, map §2.4; J-3).
    """
    if not os.path.isdir(cwd):
        return False
    try:
        done = subprocess.run(
            ["git", "-C", cwd, *GIT_DIFF_ARGS],
            capture_output=True, timeout=GIT_TIMEOUT_S,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    if done.returncode != 0:
        return False
    out = done.stdout.decode("utf-8", errors="replace")
    return _home_path_in(out)


def _blocking_rule(payload: dict) -> Optional[str]:
    """Return the rule name to block this payload for, else None (allow). Order matters:
    on any argv/content hit the guard blocks without touching git; the staged scan runs
    only for a commit-causing Bash command whose payload carries a non-empty `cwd` (J-5).
    """
    tool = payload.get("tool_name")
    ti = payload.get("tool_input")
    if not isinstance(ti, dict):
        return None                                     # unreachable (validated)
    if tool == "Bash":
        command = ti.get("command")
        if isinstance(command, str) and _home_path_in(command):
            return "home-path"
        cwd = payload.get("cwd")
        if (isinstance(command, str) and GIT_COMMIT_RE.search(command)
                and isinstance(cwd, str) and cwd
                and _staged_has_home_path(cwd)):
            return "home-path"
        return None
    if tool in ("Write", "Edit"):
        fields = (ti.get("file_path"), ti.get("content"),
                  ti.get("old_string"), ti.get("new_string"))
        if any(isinstance(v, str) and _home_path_in(v) for v in fields):
            return "home-path"
    return None


def main() -> int:
    if len(sys.argv) == 2 and sys.argv[1] == "--status":
        print(f"{GUARD_NAME} active; allow-by-default; rules: {', '.join(RULES)}")
        return 0
    if len(sys.argv) != 1:
        print(f"{GUARD_NAME}: usage: loop_guard.py [--status]", file=sys.stderr)
        return 2
    payload = sys.stdin.read()
    obj = _parse_payload(payload)
    if obj is None:
        print(f"{GUARD_NAME}: malformed input: not a valid PreToolUse JSON object", file=sys.stderr)
        return 2                                        # deny on malformed, safe default (DP6)
    rule = _blocking_rule(obj)
    if rule:
        print(f"{GUARD_NAME}: blocked: {rule}", file=sys.stderr)
        return 2
    return 0                                             # allow, silent


if __name__ == "__main__":
    sys.exit(main())
```

### 5.2 Defensive contract

```text
loop_guard.py (invoked as a PreToolUse hook: stdin = one PreToolUse JSON payload)
  Validates:  payload -> a JSON object (parse); tool_name -> a non-empty str;
              tool_input -> a dict; cwd -> a non-empty str when present and used (J-5);
              every other field ignored
  Fails with: unparseable or missing/empty tool_name or non-dict tool_input -> exit 2,
              stderr "loop_guard: malformed input: <reason>" (DP1/DP2/DP6);
              rule-2 hit -> exit 2, stderr "loop_guard: blocked: home-path" (NFR-2);
              no rule hit -> exit 0, no stdout (allow, silent, map A-1)
  Invariants: read-only; never writes files or state (R-2); the only external read is
              one "git diff --cached" subprocess bounded by GIT_TIMEOUT_S (DP5);
              block messages name the rule only, never the offending path (DP9)

loop_guard.py --status (CLI self-report)
  Validates:  none -- fixed no-argument subcommand
  Fails with: never fails (exit 0); unexpected argv (arg present but != "--status") ->
              exit 2 usage line
  Invariants: prints exactly one line carrying 'loop_guard active', 'allow-by-default'
              and 'rules: home-path'; writes nothing else

loop_guard.py _parse_payload(raw: str) -> Optional[dict]       # internal
  Validates:  none -- internal, called by main() on stdin text
  Fails with: never raises (json.errors caught; ValueError/RecursionError -> None)
  Invariants: pure; returns None only for payloads rejectable by exit 2

loop_guard.py _home_path_in(text: str) -> bool                # internal
  Validates:  none -- internal, inputs validated by _blocking_rule
  Fails with: never raises
  Invariants: pure; regex over str; matches absolute home paths + $HOME only (Q-3)

loop_guard.py _staged_has_home_path(cwd: str) -> bool          # internal
  Validates:  cwd -> a non-empty str (caller guarantees); existence checked first
  Fails with: never raises; git absent / not a repo / error / timeout -> False
              (best-effort, map §2.4; DP5 timeout GIT_TIMEOUT_S)
  Invariants: read-only "git diff --cached --no-color --no-ext-diff --no-textconv"; prints nothing;
              never creates or mutates anything

loop_guard.py _blocking_rule(payload: dict) -> Optional[str]   # internal
  Validates:  none -- internal, payload already parsed+validated by main()
  Fails with: never raises
  Invariants: does not mutate the payload; side-effect-free except the one bounded,
              read-only staged scan for commit-causing Bash commands with a cwd (J-5)
```

### 5.3 `scripts/loop_guard_selftest.py <repo>` (harness extension)

```text
loop_guard_selftest.py(repo)
  Validates:  repo -> existing directory with hooks/fixtures/cases/*.json (>=1) and
              scripts/loop_guard.py; every fixture id unique and equal to its file stem;
              every fixture declares id, rule, tool_name, tool_input, expected in {"allow","block"};
              optional "cwd_repo" is exactly "git" when present, and "staged_files" is a
              dict of non-empty str (rel/path -> content)
  Fails with: missing repo/fixtures/guard, a malformed fixture, or an assertion failing ->
              "<id>: FAILED <detail>" and exit 1; block case whose guard exit != 2, or whose
              stderr does not contain 'loop_guard: blocked: ' (J-6), -> FAILED; allow case
              whose guard exits != 0 or prints stdout, or whose median latency >= 50 ms
              (NFR-1) -> FAILED; a "cwd_repo":"git" case whose sandbox cannot be prepared
              (git init / git add -A failure) -> FAILED; the embedded N-malformed and
              --status assertions as in O-01
  Invariants: runs the guard via subprocess (never imports it); a "cwd_repo":"git" case
              prepares a throwaway git repo in a temp dir, writes its staged_files, runs
              `git -C <sandbox> add -A`, then runs the guard with subprocess cwd = and
              payload 'cwd' = <sandbox>, and deletes the sandbox afterwards; legacy
              fixtures are unchanged (no payload cwd -> no staged scan, J-5); prints one
              "<id>: ok|FAILED <detail>" line per fixture, an 'N-malformed:' line, a
              '--status:' line, a 'latency <id>: X ms' line per allow case, and a final
              'cases: <n>; ok: <n>; failed: <n>' where <n> = fixture count; writes nothing
              to the working tree; exit 0 iff every assertion holds
```

The three rule-2 fixtures:

```json
{
  "id": "B-home-path-argv",
  "rule": "home-path",
  "expected": "block",
  "note": "Rule 2 argv case (O-02): a Bash commit command whose argv carries a home-directory absolute path is rejected before it runs.",
  "tool_name": "Bash",
  "tool_input": {"command": "git commit -m \"add /home/alice/secret.md\""}
}
```

```json
{
  "id": "B-home-path-diff",
  "rule": "home-path",
  "expected": "block",
  "note": "Rule 2 staged/evidence case (O-02, SC-3): a commit whose staged content carries a home path in an evidence file is rejected by the staged-content scan.",
  "tool_name": "Bash",
  "tool_input": {"command": "git commit -m \"deliver O-02\""},
  "cwd_repo": "git",
  "staged_files": {"odd/P160-hooks/outcomes/evidence/gen-home.txt": "/home/alice/secret\n"}
}
```

```json
{
  "id": "B-home-path-write",
  "rule": "home-path",
  "expected": "block",
  "note": "Rule 2 Write case (O-02): a Write whose file_path is under a home directory is rejected.",
  "tool_name": "Write",
  "tool_input": {"file_path": "/home/alice/notes.md", "content": "draft"}
}
```

### 5.4 `evidence/wired_hook_homepath.py <repo> <scratch>` (wired-invocation runner, J-2/D-6)

```text
wired_hook_homepath.py(repo, scratch)
  Validates:  repo -> an existing directory; scratch -> an existing/writable directory;
              hooks/hooks.json parses and its PreToolUse groups cover Bash; exactly one
              handler command resolves (${CLAUDE_PLUGIN_ROOT}/ -> <repo>/; a bare absolute
              command path is accepted only under <repo>) to <repo>/scripts/loop_guard.py
  Fails with: no single resolvable guard -> "resolution: FAILED <detail>"; a scenario whose
              guard exit code/stderr/stdout does not match its expectation ->
              "<scenario>: FAILED <detail>"; exit 1 unless every scenario holds
  Invariants: read-only over <repo> (its HEAD and index are never touched); <repo> is used
              only to resolve the guard path from hooks/hooks.json; each scenario creates its
              own throwaway git repo under <scratch> (git init; local user.name/email; all its
              own git calls carry a 'timeout=', DP5); never runs the guarded command, only the
              guard — driven with subprocess cwd and a realistic PreToolUse payload whose
              tool_name, tool_input, cwd and hook_event_name="PreToolUse" all point at that
              throwaway repo (extra real-session fields such as session_id / transcript_path
              are ignored by the guard); three scenarios:
                - argv: throwaway repo with clean staged content;
                        payload Bash "git commit -m 'add /home/alice/secret.md'", cwd=<sandbox> ->
                        guard exit 2, stderr contains 'loop_guard: blocked: home-path', stdout empty
                - diff: throwaway repo with a staged file whose content carries '/home/alice/…';
                        payload Bash "git commit -m 'deliver O-02'", cwd=<sandbox> ->
                        guard exit 2, same stderr
                - clean: throwaway repo with a clean staged file;
                        payload Bash "git commit -m 'deliver O-02'", cwd=<sandbox> ->
                        guard exit 0, stdout empty, 3 runs -> median wall-clock < 50 ms
              prints one '<scenario>: ok|FAILED <detail>' line per scenario, a
              'clean-latency: <median-ms> ms' line, and a final 'wired: ok|FAILED <detail>';
              stdout is machine-independent (scenario names only)
```

### 5.5 `scripts/lint_plugin.py` — check 18 additions

```text
check_hook_contract(root)  [extended, additive; no new top-level lint functions]
  New constants (module level, alongside HOOK_*):
      HOOK_RULE2_IDS = {"B-home-path-argv", "B-home-path-diff", "B-home-path-write"}
      HOOK_SKILL_RULE2 = "home-directory"          # normalized rule-2 token in Forbidden section
      WIRED_RUNNER_REL = os.path.join("odd", "P160-hooks", "outcomes", "evidence",
                                      "wired_hook_homepath.py")
  New failure reports (all prefixed "hook contract: "), in addition to the O-01 set:
      - HOOK_RULE2_IDS has a fixture id absent from hooks/fixtures/cases -> the semantic-gate
        report "self-test gate: ..." (gate_ok adds `HOOK_RULE2_IDS.issubset(expected_ids)`)
      - the skill's Forbidden-section normalized text lacks HOOK_SKILL_RULE2 ->
        "loop skill does not name the home-path rule"
      - WIRED_RUNNER_REL absent -> "missing odd/P160-hooks/outcomes/evidence/wired_hook_homepath.py"
      - the Wired Runner (run via _run_helper(root / WIRED_RUNNER_REL, [str(root), str(tmp)],
        "", Path(tmp)) from a TemporaryDirectory) exits != 0 or prints no 'wired: ok' ->
        "wired gate: <first FAILED line>"
  Module docstring entry 18 and the check docstring are refreshed to name the rule-2 fixtures
  and the wired gate (D-6).
  Invariants: unchanged O-01 behavior (matcher/resolution/coupling/gate) stays byte-for-byte
              the same decisions; only the addenda above are new.
```

### 5.6 Runners — additive row changes

- `evidence/mut_hook_contract.py`: `ROWS` gains `T4`, `H1`, `H2`, `H3` (added **after** the O-01 rows; O-01 rows unmodified). `B0` artifact list gains the three `B-*.json` fixtures and `wired_hook_homepath.py`. `ROW_ORDER = ("B0","S1","S2","T1","T2","T3","T4","H1","H2","H3")`.
  - `T4` — skill Forbidden `home-directory` → `homedirectory`; expects `["loop skill does not name the home-path rule"]`.
  - `H1` — `B-home-path-argv.json` `expected` → `allow`; expects `["self-test gate"]`.
  - `H2` — delete `evidence/wired_hook_homepath.py`; expects `["wired_hook_homepath"]`.
  - `H3` — replace `scripts/loop_guard.py` with the O-01 allow-by-default guard (valid → exit 0); expects `["self-test gate"]`.
- `evidence/scope_hook_contract.py`: `BASELINE_COMMIT` → the O-01 merge `e9083a7`; a new `MODIFIED_ALLOWED = {"check_hook_contract", "_hook_matches"}` exempts those two function bodies from the byte-identity check (every other pre-O-01 check must stay byte-identical); `NEW_FUNCS = set()` (O-02 adds no top-level lint functions); `main()`'s check-call sequence must be **unchanged** from the baseline (`cur_main == base_main`, since the baseline `main()` already registers `check_hook_contract`); `REQUIRED_ARTIFACTS` gains the wired runner; `ALLOW_FIXTURES` gains the three `B-*.json` fixtures; `ceiling` and `tree-diff` contract unchanged (all O-02 paths are under `hooks/`, `scripts/`, `README.md`, `CLAUDE.md`, `skills/agentic-backlog/SKILL.md` or `odd/P160-hooks/`).

## 6. Steps

### Step 1 — Extend the guard with rule 2 (home-path)

**Goal:** `scripts/loop_guard.py` scans every Bash command text and every Write/Edit path/content for a home-directory absolute path, and scans the staged content (`git diff --cached`) for commit-causing Bash commands whose payload carries a `cwd`; a hit blocks (exit 2, `loop_guard: blocked: home-path`), otherwise the call is allowed (exit 0, silent); `--status` reports `rules: home-path`.

**File(s):** `scripts/loop_guard.py`

**Types/Signatures:**

```python
RULES           = ("home-path",)                       # section 5.1
HOME_PATH_RE    = re.compile(...)                     # section 5.1 (Q-3 tokens + boundaries)
GIT_COMMIT_RE   = re.compile(...)                     # section 5.1 (commit-causing trigger)
GIT_TIMEOUT_S   = 5
GIT_DIFF_ARGS   = ("diff", "--cached", "--no-color", "--no-ext-diff", "--no-textconv")
def _parse_payload(raw: str) -> Optional[dict]: ...   # section 5.1
def _is_valid_payload(raw: str) -> bool: ...          # O-01 kept
def _home_path_in(text: str) -> bool: ...             # section 5.1
def _staged_has_home_path(cwd: str) -> bool: ...      # section 5.1
def _blocking_rule(payload: dict) -> Optional[str]: ...   # section 5.1
def main() -> int: ...                                # section 5.1
```

**Implementation Notes:**
- Keep the O-01 malformed-input denial (exit 2, `loop_guard: malformed input: …`) and the `--status` self-report; only `rules: none` becomes `rules: home-path`. The O-01 tokens `loop_guard active` and `allow-by-default` must remain on the same line (the harness `--status` assertion pins them).
- `HOME_PATH_RE`: match absolute `/home/<user>` (user = `[A-Za-z0-9._~+-]+`), `/root` (when followed by `/` or end-of-string), and `$HOME` (when followed by `/` or end-of-string). The leading `(?<![A-Za-z0-9._/])` rejects relative positions like `reports/home/alice` (Q-3) but not diff line-prefixes `+`/`-` or whitespace/quote/`=` boundaries, so a cached-diff line `+/home/alice/…` is caught.
- The staged scan runs **only** when the payload carries a non-empty `cwd` string (J-5): the O-01 harness fixtures omit it, so harness runs never read the ambient index; real hook payloads carry it. Use `payload`'s `cwd`, never `os.getcwd()`.
- `_staged_has_home_path` issues exactly one `git -C <cwd> diff --cached --no-color --no-ext-diff --no-textconv` subprocess with `timeout=GIT_TIMEOUT_S` and returns False on any non-zero exit (including "not a git repository") — best-effort, never a false block when git is absent (map §2.4). `--no-textconv` keeps the read inert: a textconv-configured `.gitattributes` must not execute a program nor mask the path (review fix). No `git show`/`ls-files` tree read (R-4; O-03 may choose another primitive).
- Order matters in `_blocking_rule`: argv/content first (a hit blocks without touching git), then the commit-staged scan. Do not print the offending path anywhere (DP9); the block message is exactly `loop_guard: blocked: home-path`.
- Keep stdlib-only (`re`, `os`, `subprocess`, `json`, `sys`, `typing`); keep the shebang so the hook `command` can invoke it directly.

**Done-when:**
- `printf '%s' '{"tool_name":"Bash","tool_input":{"command":"git commit -m \"add /home/alice/secret.md\""}}' | python3 -I -B scripts/loop_guard.py` → exit 2, stderr exactly `loop_guard: blocked: home-path`, no stdout.
- The same with `{"tool_name":"Write","tool_input":{"file_path":"/home/alice/notes.md","content":"draft"}}` → exit 2.
- `{"tool_name":"Bash","tool_input":{"command":"git status"}}` → exit 0, no stdout; `{"tool_name":"Write","tool_input":{"file_path":"reports/O-01.md"}}` → exit 0.
- A relative-looking path `{"tool_name":"Write","tool_input":{"file_path":"reports/home/alice.md"}}` → exit 0 (allow; relative out of scope, Q-3).
- `python3 -I -B scripts/loop_guard.py --status` prints one line containing `loop_guard active`, `allow-by-default` and `rules: home-path`.
- The extended Harness reports `cases: 7; ok: 7; failed: 0` once Steps 2–3 land (red until then).

### Step 2 — Extend check 18 (rule-2 pins, skill token, wired gate)

**Goal:** lint pins the rule-2 fixtures, requires the skill's Forbidden section to name the home-path rule, and runs the Wired Runner as the D-6 gate — all additively, with no new top-level lint functions.

**File(s):** `scripts/lint_plugin.py`

**Types/Signatures:**

```python
HOOK_RULE2_IDS   = {"B-home-path-argv", "B-home-path-diff", "B-home-path-write"}
HOOK_SKILL_RULE2 = "home-directory"      # normalized token checked inside the Forbidden section
WIRED_RUNNER_REL = os.path.join("odd", "P160-hooks", "outcomes", "evidence",
                                "wired_hook_homepath.py")
check_hook_contract(root: Path) -> None: ...   # extended per section 5.5
```

**Implementation Notes:**
- Extend `gate_ok` with `HOOK_RULE2_IDS.issubset(expected_ids)` so a missing rule-2 fixture fails the semantic gate with a `self-test gate:` message (the existing ok-line count already scales to 7 fixtures).
- After the harness gate, run the Wired Runner via the existing `_run_helper` from a `TemporaryDirectory` with argv `[str(root), str(tmp)]` (scratch = the temp dir); require exit 0 and `wired: ok` in the combined output; a timeout is a gate failure. If the runner file is absent, report `hook contract: missing odd/P160-hooks/outcomes/evidence/wired_hook_homepath.py`.
- Add the `home-directory` token check to the Forbidden-section scan (next to the existing `loop_guard` token) with the O-01 section-parsing (from the `Forbidden, always:` header to the next `#` heading).
- Do not add any helper function at module top level; put the new code inside `check_hook_contract` (the Scope-Runner pins: no new top-level lint functions, and only `check_hook_contract`/`_hook_matches` may change vs the O-01 baseline).
- Refresh the module docstring entry 18 and the `check_hook_contract` docstring to name the rule-2 fixtures, the wired gate and the skill rule-2 pin.
- Keep every O-01 message spelling unchanged; only add the new report texts.

**Done-when:**
- Lint prints `0 problem(s)` and exits 0 on the finished tree.
- The Mutation Runner prints `rows: 10; ok: 10; failed: 0` (B0, S1, S2, T1, T2, T3, T4, H1, H2, H3).
- The Wired Runner prints `wired: ok` when invoked directly.

### Step 3 — Pin the coupling text: README, CLAUDE.md, skill (SC-4/SC-5)

**Goal:** the README says the home-path rule is live and what the hook rejects (with the disable path), the CLAUDE.md contributor note names the rule-2/wired additions, and the loop skill names `loop_guard` and the home-directory rule in its Forbidden section — net-neutral within the byte ceiling.

**File(s):** `README.md`, `CLAUDE.md`, `skills/agentic-backlog/SKILL.md`

**Implementation Notes:**
- README `### Hook` (under `## Backlog Loop`): change the "no rule fires until a later outcome adds it" sentence to state that the **home-directory-path rule is live** (as of O-02) and that rule families 1, 3 and 4 (force-push/rewrite/push-to-default; `scripts/__pycache__` staged; guarded file writes) are added by later outcomes. Keep the four-rule family list, the install sentence and the `disable` sentence (check 18 pins the section + `disable` token). If the **Lint** bullet names check 18's O-01 content, extend it with the rule-2 fixtures and the wired gate (docs-agent finalizes prose at the sweep).
- `CLAUDE.md` contributor **Lint** note, hook-contract clause: add "the rule-2 block fixtures and the wired-invocation gate" so it matches the README Lint bullet (Step 4 convention).
- Skill Forbidden section: replace the O-01 scaffold line (`Scaffold: … (no rules).`) with a line that names `scripts/loop_guard.py` and the home-directory rule, e.g. "Enforced by the hook `scripts/loop_guard.py`: the home-directory-path rule is live; rules 1, 3, 4 stay prose until O-03..O-05." Trim an equal-or-greater number of bytes from the same Git-policy paragraph so `wc -c skills/agentic-backlog/SKILL.md` stays ≤ `CORE_CEILING_BYTES` (83952). The normalized Forbidden-section text must contain both `loop_guard` (O-01 pin) and `home-directory` (new pin).
- Do not touch `hooks/hooks.json` and do not wire the hook into this repo's `.claude/settings.json` (J-2 of O-01 stays deferred). Do not widen the On-demand registry or README `Loop skill layout` table.

**Done-when:**
- Lint prints `0 problem(s)` and exits 0.
- `wc -c skills/agentic-backlog/SKILL.md` ≤ 83952 (check 17 passes).
- The Scope-Runner prints `scope: ok`; README still contains the `### Hook` section and the `disable` token.

## 7. Delivery Record

**Delivered:** 2026-12-21   **Baseline:** `e9083a7`

| Criterion | Test (path › name) | Red evidence | Green evidence |
|-----------|--------------------|--------------|----------------|
| AC-1 | Lint › check 18 on the real tree (rule-2 fixture pins + wired gate); `evidence/mut_hook_contract.py` › `B0` | `hook contract:` absent (lint exit 1) | passed — lint `0 problem(s)`, `B0` ok |
| AC-2 | `scripts/loop_guard_selftest.py` › `B-home-path-argv`, `B-home-path-diff`, `B-home-path-write` (failure path) | failed: guard exit 0 (expected 2), `failed: 3` | passed — `cases: 7; ok: 7; failed: 0` |
| AC-3 | `evidence/wired_hook_homepath.py` › `argv` (failure path) | failed: guard exit 0 | passed — `argv: ok` |
| AC-4 | `evidence/wired_hook_homepath.py` › `diff` (failure path, SC-3 evidence-file case) | failed: guard exit 0 | passed — `diff: ok` |
| AC-5 | `evidence/wired_hook_homepath.py` › `clean` (+ latency) | passed already | passed — `clean: ok`, `clean-latency: 22 ms` < 50 ms |
| AC-6 | `evidence/mut_hook_contract.py` › `H1`, `H2`, `H3` (failure path: vacuous/broken rule) | red (H1/H3 mask-pass, gate already red) | passed — all `ok` |
| AC-7 | `evidence/mut_hook_contract.py` › `T4`; `evidence/scope_hook_contract.py` › `hook-check`, `ceiling`, `tree-diff` | red (no pin yet) | passed — `T4` ok; `scope: ok` |

**Files changed:** `scripts/loop_guard.py` (rule 2 home-path detection + staged scan); `scripts/loop_guard_selftest.py` (sandbox + strengthened block branch); `scripts/lint_plugin.py` (check 18 additive extension + wired gate); `hooks/fixtures/cases/B-home-path-argv.json`, `B-home-path-diff.json`, `B-home-path-write.json`; `odd/P160-hooks/outcomes/evidence/wired_hook_homepath.py` (new wired runner), `mut_hook_contract.py` (rows T4/H1/H2/H3), `scope_hook_contract.py` (baseline e9083a7, MODIFIED_ALLOWED), `*-red.txt`/`*-green.txt`; `README.md`, `CLAUDE.md`, `skills/agentic-backlog/SKILL.md` (rule-2 live text, byte-neutral 83944); `odd/P160-hooks/map.md` (O-02 in-progress→delivered, D-7); `odd/P160-hooks/outcomes/O-02-home-path-rule.md` (card + Delivery Record)
**Tests:** 10 added/updated surface (3 rule-2 fixtures, harness sandbox + block-branch, wired runner, 4 mutation rows, scope MODIFIED_ALLOWED) — scoped command: `python3 -I -B scripts/loop_guard_selftest.py <repo>` — 7 passed, 0 failed, 0 skipped — lint: `python3 -I -B scripts/lint_plugin.py` — exit 0
**Review findings:** 2 found, 2 fixed, 0 open — (1) MAJOR: staged scan ran git textconv (code execution + detection masking) → `--no-textconv` added (verified: block fires, textconv marker not executed); (2) MINOR: `git -C/-c <…> commit` missed by the commit trigger → regex widened (verified: `git -c` blocks; `git -C` triggers the scan)
**Docs updated:** `README.md`, `CLAUDE.md`, `skills/agentic-backlog/SKILL.md`
**Deviations from card:** none — review-fix hardening reflected in §5.1: `GIT_DIFF_ARGS` gained `--no-textconv` (read-only invariant preserved; textconv execution + masking prevented); `GIT_COMMIT_RE` widened to flag-with-value. `-C <path> commit` scans payload `cwd`'s index (best-effort bound, J-5): a `-C` target repo outside the payload cwd is covered by the argv scan only when its path is a home path.
**Learnings:** textconv-configured repos make `git diff` execute a program and mask the path — `--no-textconv` is mandatory for a read-only detection read. The wired-runner + sandbox pattern is proven end-to-end (D-6). O-03 reuses `_staged_has_home_path`/`HOME_PATH_RE` and may pick a different read primitive (R-4 deferred). The `-C`/flag-with-value trigger and the payload-cwd scan target are documented bounds for O-03/O-04.

**Superseded in 1.6.0 (map D-11):** rule 2 no longer scans `Write`, `Edit` or commands other than `git commit`. The `B-home-path-write` fixture is kept as `evidence/O-02-retired-write-fixture.json`; four allow fixtures (`A-home-path-*`) pin the new behaviour.
