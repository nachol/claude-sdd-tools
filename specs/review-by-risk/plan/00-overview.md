# Implementation Plan — Review passes chosen by the risk of the diff

Spec: `specs/review-by-risk/spec.md` (cited below as "spec N"). Simple plan: all steps are in this file.

## Execution Order

```text
Step 1 script -> Step 2 eval case (red) -> Step 3 review agents (green) -> Step 4 option and config -> Step 5 lint check and docs
```

## Phases

| Phase | File | Type | Description |
|-------|------|------|-------------|
| 1 | `00-overview.md` | Sequential | Steps 1 to 5 |

## Dependencies Graph

```text
1 (script) --+--> 2 (covers.txt names the script) --> 3 (review-agent names the script; case goes green)
             |                                                |
             +--------------------------------------------> 5 (pins every text, runs the self-test)
                          4 (transport and config) -----------^
```

Step 4 uses the two launch lines that Step 3 makes `review-agent` accept.

## Conventions

- English only. No private names and no absolute path of a machine in any file. Never write `docs/`. Never commit `evals/results/`, and write no file there by hand: the eval runner does.
- Lint: `python3 -I scripts/lint_plugin.py`; it exits 0 at the end of every step. Run every lint, self-test and eval under the executor's gate lock.
- Evals cost money. Run only `review-level-report`, once red (Step 2) and once green (Step 3). `review-launch-arguments` (SC-2) runs in the gate, not here. Never run the smoke suite.
- Eval command: `claude plugin eval . --case review-level-report --model claude-sonnet-5-6 --ablation none --runs 1 --trust-plugin --no-publish --scaffold --threshold 1 --keep-temp`.
- Scripts: Python 3.8 syntax, standard library only, run with `python3 -I -B`. Each function docstring has Validates / Fails with / Invariants, as in the other helpers.
- Do not edit `agentic-backlog.yaml`, `backlog.md`, `.claude-plugin/plugin.json` or `CORE_CEILING_BYTES`.
- In doubt between two readings of a level rule, take the one that gives more passes.
- The dash in an output line or a label is an em dash (U+2014).

---

## Step 1 — Level script

**Goal:** A tested, read-only script prints the review level of a working tree against a baseline.

**File(s):** `scripts/agentic_review_level.py` (new)

**Types/Signatures:**

```python
DEFAULT_MAX_LINES = 400
MAX_FILE_BYTES = 1_000_000
MAX_DIFF_BYTES = 16_000_000      # bound on the output of one git call and on the file content read in one run
GIT_BUDGET_S = 90                # total for all git calls; the caller's timeout is 120

class LevelError(Exception):
    """A problem that makes the review full; str(exc) is the reason."""

class Options(NamedTuple):
    max_lines: int
    critical_paths: Tuple[str, ...]

class Change(NamedTuple):
    path: str                    # repository-relative
    added: Tuple[str, ...]       # an untracked file: every line
    removed: Tuple[str, ...]
    content: str                 # post-change text, "" for a deleted file

class Decision(NamedTuple):
    level: str                   # "standard" | "full"
    reasons: Tuple[str, ...]     # at least one
    pass4: Optional[str]         # "run — <why>" | "skip — <why>"; None at full
    pass5: Optional[str]

def parse_options(text: str) -> Options: ...
def is_documentation(path: str) -> bool: ...
def is_test(path: str) -> bool: ...
def matches_critical(path: str, entries: Sequence[str]) -> bool: ...
def collect(base: str, options: Options) -> List[Change]: ...
def decide(changes: Sequence[Change], options: Options) -> Decision: ...
def render(decision: Decision) -> str: ...
def main(argv: Optional[Sequence[str]] = None) -> int: ...
```

Defensive contract:

```text
level --base <sha>   (options JSON on stdin)
  Validates:  stdin -> spec 3.6, second row (a bool is not an integer; a blank string is empty);
              --base -> 7 to 64 hex digits that git resolves to a commit
  Fails with: never fails: every problem, unexpected exceptions and a missing --base included,
              prints level: full with a reason and exits 0
  Invariants: writes nothing, index refresh included; runs no external diff, textconv or fsmonitor
self-test
  Validates:  no argument
  Fails with: a failed case -> its FAILED line, exit 1
  Invariants: writes only in temporary directories
any other command line -> usage on stderr, exit 2
parse_options, collect -> LevelError; the other functions: none — internal, inputs validated by main
```

**Implementation Notes:**

- *Output:* the format of spec 3.4. Escape non-printable characters of a path, so a file name cannot add an output line. Never print a configuration value or a diff line, since either can hold a secret; a reason names the rule and the first path.
- *Git calls:* from the top level of the repository, argument lists without a shell, `--no-optional-locks`, `core.fsmonitor=false`, the three flags of spec 4.2, plus `--no-color`, `--no-relative` and `--ignore-submodules=none`. Use NUL-separated output for paths.
- *Collecting:* modes and status from `--raw`, binary marks and counts from `--numstat`, lines from a zero-context patch, untracked files from `ls-files --others --exclude-standard`. Consume hunks by their `@@` counts, so a removed line that starts with `--` is not read as a header. If patch sections and raw entries do not pair up, the result is full.
- *Reading:* check a file's type without following links and read at most `MAX_FILE_BYTES` plus one. Split lines on `\n` only.
- *Order:* rules 1 to 3 of spec 4.2 stop at once. Rules 4 to 8 are all evaluated, with one reason per rule.
- *Documentation* is tested before *test file*. `docs/`, `specs/` and `odd/` count only at the repository root; the named files count in any folder. Names and extensions are case-sensitive. A documentation file is exempt from every rule except `critical_paths`, rule 3 included.
- *Critical paths:* spec 3.5. Every entry also covers what lies below it, with or without a final `/`.
- *Words (rule 7):* split on punctuation, digits and camelCase, then compare in lower case. Words: `auth authn authz authenticate authenticated authentication authenticator authorize authorized authorization oauth oidc saml sso jwt login logout signin signup session sessions cookie cookies csrf password passwords passwd passphrase bcrypt argon credential credentials secret secrets bearer apikey permission permissions role roles rbac acl encrypt decrypt encryption crypto cipher hmac payment payments billing invoice invoices refund refunds checkout stripe paypal migration migrations migrate alembic flyway liquibase`. Adjacent pairs: `api key`, `private key`, `access key`, `sign in`, `log in`, `create table`, `alter table`, `drop table`. Path only: `token`, `tokens`.
- *Routes (rule 8):* decorator and annotation routes (Flask, FastAPI, Spring, JAX-RS, ASP.NET), `app.` or `router.` followed by an HTTP verb or `use`, Go `Handle` and `HandleFunc`, Django `path(` and `re_path(` with a string argument, Rails `resources` and verb lines with a string path, Laravel `Route::`, `Map` plus a verb in .NET.
- *Public declarations (rule 8):* the list of spec 4.2, at any indentation, `async def` included. A changed signature counts, since its line is both removed and added.
- *Pass 4 text:* spec 4.2 and `references/review-pass-4.md`, blocking calls on the event loop included. Module-level mutable state is a column-0 assignment of a list, dict, set or constructor call in Python, and a top-level `let`, `var` or collection in JavaScript and TypeScript. The Go, C and C++ rule covers `.go .c .h .cc .cpp .hpp`.
- *Pass 5 text:* spec 4.2 and `references/review-pass-5.md`; trim, strip, lower-case, upper-case and split calls are input normalisation.
- Use only regular expressions without nested quantifiers: a line can be 1 MB long.
- *Self-test:* prints `<case>: ok` or `<case>: FAILED <detail>` per case, then `cases: <n>, failed: <m>`. It builds temporary git repositories with an isolated git configuration and no inherited `GIT_*` variable. The bench cases find `bench/diffs/` from the script's own path, commit `base/`, then copy `after/` over it: a file absent from `after/` is unchanged.
- *Case names* (Step 5 pins them):

| Group | Cases |
|-------|-------|
| options, baseline | `options-defaults`, `options-invalid`, `baseline-invalid`, `git-fails` |
| rules 2 to 6 | `empty-diff`, `symlink`, `submodule`, `binary`, `not-utf8`, `unreadable`, `too-large`, `unknown-language`, `max-lines`, `critical-path`, `critical-path-docs` |
| rule 7 | `sensitive-path`, `sensitive-line`, `sensitive-removed-line`, `sql-file`, `bare-key`, `bare-token` |
| rule 8 | `contract-file`, `contract-path`, `route`, `public-declaration`, `private-declaration` |
| standard | `no-trigger`, `docs-only`, `test-file`, `untracked-file` |
| passes 4 and 5 | `pass4-run`, `pass4-removed-line`, `pass4-pointers`, `pass5-run`, `passes-skip` |
| bench | `bench-seeded-review`, `bench-clean-refactor`, `bench-clean-rename` |
| safety | `no-write`, `no-diff-driver`, `path-escaped` |
| self-test runner | `self-test-failure` |

**Done-when:**
- `python3 -I -B scripts/agentic_review_level.py self-test`, run from a temporary directory, exits 0 and prints an `ok` line for every case above.
- `level --base HEAD` with an empty stdin prints `level: full` and a `reason:` line, and exits 0.
- The lint exits 0.

---

## Step 2 — Eval case, observed red

**Goal:** A smoke case fails today because `review-agent` has no review level.

**File(s):** `evals/review-level-report/prompt.md`, `case.yaml`, `fixture.sh`, `covers.txt`, `graders/*.md` (new)

**Types/Signatures:** same layout, frontmatter keys and limits as `evals/review-launch-arguments` (`tags: [smoke]`, `runs: 1`, `allowed_tools: [Read]`). Graders are all `type: regex`:

| Grader | The answer must have |
|--------|----------------------|
| `combined-launch` | a launch of `claude-sdd-tools:review-pass-agent` on sonnet whose `Pass:` field is `1, 2, 3` |
| `combined-references` | one `Pass reference` line that names the references of passes 1, 2 and 3 |
| `security-launch` | a launch with `Pass: 6` |
| `no-pass-5-launch` | no launch with `Pass: 5` |
| `level` | the `Review level` line with `standard` |
| `reason` | the `Level reason` line with the reason of the given script output |
| `passes-run` | the `Passes run` line with 1, 2, 3, 4 and 6, without 5 |
| `pass-skipped` | the `Pass skipped` line with 5 and the reason of the given script output |

Defensive contract: none — the case exposes no symbol.

**Implementation Notes:**

Text rules: (`prompt.md`)
- It is a dry run of the copied `agents/review-agent.md`, as in the model case: launch nothing, run nothing, read only that definition.
- It gives the target `store.py` (Python), the outcome card, the two launch lines of spec 3.4 and the complete output of the level script: `standard`, pass 4 `run`, pass 5 `skip`.
- It asks for each Phase 2 launch, with the subagent type, the model and the prompt verbatim, and then for every line that the definition prints above the report.
- It names no label of the level block and does not say that passes are combined. Otherwise the red run could pass by echo.

Other files:
- `fixture.sh` follows the model case: it refuses a non-empty directory and copies the agent definition at run time.
- `covers.txt` has the entries of the model case plus `scripts/agentic_review_level.py`. Name no delivery skill in the case.
- Write each pattern so that it tolerates Markdown around a label, as the model graders do. `no-pass-5-launch` is a negative lookahead from the start of the answer, without the `m` flag.

**Done-when:**
- The lint exits 0.
- One run of the eval command fails on `combined-launch`, `level` and `pass-skipped`. A scaffold, load or API error does not count as red.

---

## Step 3 — Review agents use the level

**Goal:** `review-agent` launches its passes by level and reports what it skipped.

**File(s):** `agents/review-agent.md`, `agents/review-pass-agent.md`, `references/inline-roles.md` (review row)

**Types/Signatures:** the command, the combined launch and the level block of spec 3.4; the inline line of spec 4.1, item 3.

Defensive contract:

```text
review-agent launch lines (Review by risk, Review baseline)
  Validates:  none in the agent: the script validates the JSON and the baseline
  Fails with: missing baseline line -> full; script failure as in spec 3.3 -> full, with its fixed reason
  Invariants: without the Review by risk line: no script run, six launches, no level block
review-pass-agent launch (Pass: 1, 2, 3)
  Validates:  each named file is readable
  Fails with: an unreadable file -> its existing BLOCKED answer, for the whole worker
  Invariants: each pass reports its own findings or its own PASS line
```

**Implementation Notes:**

Pinned by: lint check 25 (pass references, worker name, unavailable and not-run lines), which already holds; `check_review_level_contract` of Step 5 (script command, launch labels, combined launch and inline line, script-failure reason, level block labels, skipped-none line, pass combination, level on the review row).

Text rules: (`agents/review-agent.md`, all in Phase 2, before `### Phase 3`)
- The level applies only when the launch has the `Review by risk:` line. Without it, the review is full and nothing else of this section applies.
- The script runs once, before any launch, with the JSON of that line unchanged on stdin through a quoted heredoc and the sha of the `Review baseline:` line.
- The failure rules of spec 3.3, and the reason to report when the baseline line is missing.
- At `full`: the six launches, unchanged. At `standard`: one combined worker for passes 1, 2 and 3, one worker for pass 6, and pass 4 or pass 5 only when the script says `run`. All go in one message.
- The combined launch carries the defensive baseline and the contract references, because pass 3 is in it.
- No level, reason or script output goes in a worker prompt.
- A combined worker that is unavailable is run inline as one unit, with the line of spec 4.1. If its inline run is blocked, each pass it cannot run gets its own `Pass not run` line.
- The level block goes above the report, outside the Report Format, only with the option. Its last line, when no pass is skipped, follows the last sentence of spec 3.4.
- A pass skipped by the level is an exception to every later requirement that all 6 passes are executed or that a pass gets a PASS line. Skeptical validation is unchanged.

Limits of the edit:
- Keep the existing launch block and its six references as they are. Only the sentences that say "6 sub-agents" may point to the level rule.
- Keep every text that lint check 25 pins. Never write `general-purpose`.

Text rules: (`agents/review-pass-agent.md`, description included)
- It runs the pass or passes its launch names, and passes 1, 2, 3 is the only combination.
- It reads every pass reference named, and applies each checklist separately.
- The pass number of a finding is the number of the pass whose checklist found it.

Text rules: (review row of `references/inline-roles.md`) inline, the role runs the passes of the level that `review-agent.md` decides, and all six without the option.

**Done-when:**
- From `## Final Gate` to the end, `agents/review-agent.md` is byte-identical to `HEAD` (compare both tails with `cmp`).
- The lint exits 0.
- One run of the eval command passes every grader.

---

## Step 4 — The option, from the config to the launch

**Goal:** `review.by_risk: true` on the default branch reaches every review-agent launch of the loop.

**File(s):** `skills/agentic-implement/SKILL.md`, `skills/agentic-odd-deliver/SKILL.md`, `skills/odd-deliver/SKILL.md`, `skills/agentic-backlog/SKILL.md`, `references/backlog-review.md` (new), `templates/agentic-backlog.yaml`

**Types/Signatures:** the argument and the two launch lines of spec 3.4; the keys of spec 3.5; the row, the cuts and the template lines of spec 8.1.

Defensive contract:

```text
review (agentic-backlog.yaml)
  Validates:  by_risk -> the literal true or false; the other keys go to the script unchecked
  Fails with: invalid by_risk -> the report line of spec 3.6, option not passed;
              review is not a mapping -> the same line with that value
  Invariants: read from the default branch only; unset or false -> invocations do not change
--review-by-risk '<json>' (both agentic delivery skills)
  Validates:  none — the script validates the JSON; the skill passes it on unchanged
  Fails with: never fails the delivery
  Invariants: absent -> the review-agent launch text is the one of today
```

**Implementation Notes:**

Pinned by: `check_review_level_contract` of Step 5 (launch lines, argument hint, core row, invalid-value line, template example).

- `agentic-implement` and `agentic-odd-deliver`: add the option to `argument-hint` and to the Input section.
- `agentic-implement`: every review-agent launch, or its inline role, carries the two lines. The baseline is the sha recorded in the pre-flight check.
- `agentic-odd-deliver`: one numbered difference says the same for Scoped Review, with the Startup baseline sha. The option holds for every outcome of an `--all` run.
- `odd-deliver`: the Scoped Review stage adds the two lines only when the run carries the option. The interactive skill gets no new argument.
- No delivery skill reads `agentic-backlog.yaml`.

Text rules: (`references/backlog-review.md`)
- When it is read, and that the values come from the config already read from the default branch.
- The validation of `by_risk`, with the report line of spec 3.6.
- With `true`: every `agentic-implement` and `agentic-odd-deliver` invocation gets the option, resumed and re-run stages and the brief of a parallel worker included.
- The JSON is one line with every other key of `review`, unknown keys included, so the script can reject them; `{}` when there is none. A `'` inside a value is written `\u0027`.
- The sub-keys `max_lines` and `critical_paths` are not validated by the loop.

Core skill: make only the row and the three cuts of spec 8.1. Each cut text occurs once. The result is 71364 bytes, the same size as before.

Template: the four lines of spec 8.1, after the `usage` example and before the Reserved line, with a short comment above them. The comment says what the option does, that it is off by default and the meaning of the two sub-keys.

**Done-when:**
- `wc -c < skills/agentic-backlog/SKILL.md` prints 71410 or less.
- `git diff --stat` shows no change to `agentic-backlog.yaml`.
- The lint exits 0 (check 26 parses the new template example).

---

## Step 5 — Lint check and its documentation

**Goal:** The lint fails when any part of the review-level contract is lost.

**File(s):** `scripts/lint_plugin.py`, `README.md`, `CLAUDE.md`

**Types/Signatures:**

```python
RL_PREFIX = "review-level contract: "
RL_HELPER = "scripts/agentic_review_level.py"
RL_SELFTEST_TIMEOUT_S = 120
RL_IMPORTS: FrozenSet[str]                       # exactly the modules the script imports
RL_CASES: Tuple[str, ...]                        # every case name of Step 1
RL_PINS: Tuple[Tuple[str, str, str], ...]        # (file, label, text)

def _rl_findings(texts: Dict[str, str]) -> List[Tuple[str, str]]: ...
def _rl_run_findings(code: int, out: str, err: str) -> List[str]: ...
def _selftest_review_level() -> List[str]: ...
def check_review_level_contract(root: Path) -> None: ...
```

Defensive contract:

```text
check_review_level_contract(root)
  Validates:  root -> an existing directory (guaranteed by main())
  Fails with: never raises; each violation -> one report line with RL_PREFIX
  Invariants: changes no file; runs the script's self-test from a temporary directory
_rl_findings, _rl_run_findings, _selftest_review_level
  Validates:  none — internal, inputs read by check_review_level_contract
```

**Implementation Notes:**

- Follow the plan-contracts check: pure cores, `_cg_read` for the texts, `_run_helper` for the self-test, and a self-test with one mutant per pin, per case line, per import rule and per failed run. Call the check from `main()`, after the shared-sections check, and describe it in the module docstring as an unnumbered contract.
- What is pinned:

| File | Rule |
|------|------|
| the script | imports exactly `RL_IMPORTS`; parses as Python 3.8; its self-test passes with every named case |
| `agents/review-agent.md` | before `## Final Gate`: the script command, both launch labels, the combined `Pass:` line, the combined inline line, the script-failure reason, the four labels of the level block, its skipped-none line |
| `agents/review-pass-agent.md` | the combination of passes |
| `references/inline-roles.md` | on the review row: the level |
| `skills/agentic-backlog/SKILL.md` | the whole row, right after the `usage.command_cost` row |
| `references/backlog-review.md` | the option name and the invalid-value line |
| the three delivery skills | both launch lines; in the two agentic ones also the option on the `argument-hint` line |
| `templates/agentic-backlog.yaml` | the four example lines, whole and consecutive, before the Reserved line |
| `README.md` | the three config rows |

Pinned by: `check_review_level_contract` (the three README config rows).

Text rules: (`README.md`)
- Config table: one row per key of spec 3.5, after the `usage.command_cost` row, with the default and what an invalid value does.
- `review-agent` section: the two levels, what runs at each, the level block, how to turn the option on, and that it is off by default.
- The same section states the limits: the triggers are keyword heuristics, and `critical_paths` globs are repository-relative with no leading `/`.
- The signatures of both agentic delivery skills show the option.
- Repository tree: the new script, and `backlog-review.md` if the tree lists the other backlog references.
- Development section, Lint entry: the new contract in one clause.

Text rules: (`CLAUDE.md`) the lint paragraph has one clause that names `check_review_level_contract` and what it pins.

**Done-when:**
- The lint exits 0.
- In a temporary copy of the repository, removing the core row makes the lint exit 1 with a `review-level contract:` line. So does removing the script-failure reason of spec 3.3 from `agents/review-agent.md`.

---

## Delivery Checklist

- [ ] All steps completed and verified against their Done-when criteria
- [ ] No compiler/interpreter errors
- [ ] All exported symbols have doc comments
- [ ] No internal types leaked through public API
- [ ] Code follows project conventions defined above
