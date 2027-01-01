# Spec — Review passes chosen by the risk of the diff

## 1. Problem Statement

`review-agent` launches six `review-pass-agent` workers for every change, and each one reads the same code, whatever the size or risk of the change. The plugin user pays for six reads on a three-line change.

### 1.1 Constraints

- **Hard:** off by default; without the option every review is full. The loop reads the option from the config on the default branch and passes it in the launch; no skill or agent reads `agentic-backlog.yaml` itself. In doubt, more passes.
- **Hard:** `skills/agentic-backlog/SKILL.md` stays at or below `CORE_CEILING_BYTES` (71410; 46 bytes free before this change).
- **Hard:** in `agents/review-agent.md`, everything from `## Final Gate` to the end stays byte-identical.
- **Soft:** script in the house form (`timeout N python3 -I -B`, Python 3.8, standard library).

### 1.2 Success Criteria

| # | Criterion | Metric | Verification |
|---|-----------|--------|--------------|
| SC-1 | The script is tested for each trigger, a diff with no trigger, an unknown language and an unreadable diff | `self-test` exits 0, one named case per rule of 4.2 | test (run by the lint) |
| SC-2 | Without the option every review launches the 6 passes | the `review-launch-arguments` graders still pass; Phase 2 states the rule | test (eval) and inspection |
| SC-3 | The report lists skipped passes with their reason | smoke case `review-level-report` | test (eval) |

## 2. Chosen Solution

`review-agent` runs `scripts/agentic_review_level.py` when, and only when, its launch carries the option. The script diffs the baseline against the working tree and prints the level. `standard` launches one correctness worker (passes 1, 2, 3) and one security worker (pass 6), plus pass 4 and pass 5 when the script says `run`. `full` launches the six workers as today.

### 2.1 Why This Solution

The decision is deterministic and testable, and it lives in one place for delegated and inline execution.

### 2.2 Key Design Decisions

| # | Decision | Choice | Rationale | Source |
|---|----------|--------|-----------|--------|
| D-1 | Who runs the script | `review-agent` | one definition for both execution modes | advisor-reviewed |
| D-2 | Transport | `--review-by-risk '<json>'` on the delivery skills, then two launch lines | the item requires the launch | advisor-reviewed |
| D-3 | Sub-key validation | only the script; the loop checks the literal `true` | one validator; invalid means full | advisor-reviewed |
| D-4 | Public contract | contract files, route registrations, added or removed public declarations | in doubt, more passes | advisor-reviewed |
| D-5 | Pass 4/5 detection | whole post-change content plus removed lines | shared state and removed calls sit outside hunks | advisor-reviewed |
| D-6 | Core size | one row, three explanatory clauses cut | no rule is lost | advisor-reviewed |
| D-7 | Documentation files | ignored for language, size and content; not for `critical_paths` | the review skips them | advisor-reviewed |

### 2.3 Decision Validation Table

| Assumption | Evidence / Source | How to falsify | Impact if wrong |
|------------|-------------------|----------------|-----------------|
| Both loop launchers have a baseline sha | `agentic-implement` Startup, `odd-deliver` baseline | read the skills | full (safe) |
| The YAML subset accepts the `review` block | the `usage` example has the same shape | lint check 26 | lint fails |
| Keyword triggers still allow `standard` | `bench/diffs/seeded-review` has no sensitive token | self-test fixture | the level is never exercised |

## 3. Public API Contract

### 3.1 Module Structure

```text
scripts/agentic_review_level.py   level and self-test sub-commands (new)
references/backlog-review.md      the loop's rule for the review key (new)
agents/review-agent.md            Phase 2: review level
agents/review-pass-agent.md       accepts the combined passes 1, 2, 3
skills/{agentic-implement,agentic-odd-deliver,odd-deliver}/SKILL.md   forward the option
skills/agentic-backlog/SKILL.md   one config row, three cuts
references/inline-roles.md        review row: the passes of the level
templates/agentic-backlog.yaml    commented example
evals/review-level-report/        smoke case (new)
scripts/lint_plugin.py            review-level contract (new check)
README.md, CLAUDE.md
```

### 3.2 Types and Enums

Level: `standard` | `full`. Pass verdict: `run` | `skip`.

### 3.3 Error Model

The script never fails a review. Every problem it meets gives `level: full` with a `reason:` line, exit 0. When the command cannot run, times out, exits non-zero or prints no `level:` line, `review-agent` MUST use `full` with the reason `level script failed`. A missing `Review baseline:` line means `full`.

### 3.4 Primary API

```bash
timeout 120 python3 -I -B "${CLAUDE_PLUGIN_ROOT}/scripts/agentic_review_level.py" level --base <sha> <<'EOF'
{"max_lines":400,"critical_paths":["src/billing/**"]}
EOF
```

Output, one item per line:

```text
level: standard
reason: no full trigger (12 changed lines, limit 400)
pass 4: run — concurrency or shared state in store.py
pass 5: skip — no wiring, default or normalisation code in the changed files
```

A `full` output has `level: full` and one or more `reason:` lines, and no `pass` lines.

Delivery skills: `agentic-implement <plan folder> [--phases <list>] [--review-by-risk '<json>']` and `agentic-odd-deliver <map> [O-id|--next|--all] [--review-by-risk '<json>']`. With the option, the review-agent launch MUST carry:

```text
Review by risk: <json>
Review baseline: <the run's baseline sha>
```

Combined worker launch (no level reason and no script output goes in any worker prompt):

```text
Pass: 1, 2, 3
Pass reference: <pass 1 path>, <pass 2 path>, <pass 3 path>
Target files: <paths>
Languages: <languages>
Defensive baseline: ${CLAUDE_PLUGIN_ROOT}/references/defensive-programming.md
Contract references: <paths, or none>
```

Level block, printed above the report, only with the option:

```text
Review level: <standard|full>
Level reason: <one line per reason>
Passes run: <numbers>
Pass skipped: <N> — <why>
```

At `full`, and when no pass is skipped, the last line is `Pass skipped: none`.

### 3.5 Configuration

| Parameter | Type | Default | Valid Range | Description |
|-----------|------|---------|-------------|-------------|
| `review.by_risk` | boolean | `false` | the literal `true` turns it on | review by risk |
| `review.max_lines` | integer | `400` | 1 or more | changed lines (added plus removed, documentation not counted) above which the review is full |
| `review.critical_paths` | list of strings | `[]` | non-empty repository-relative globs: no surrounding whitespace, no leading `/` or `./`, no `..` segment | paths that force full |

A `critical_paths` entry is matched with `fnmatch.fnmatchcase` against the repository-relative path (`*` also matches `/`); every entry also matches everything below it (`src/billing` matches `src/billing/x.py`, with or without a final `/`); a leading `**/` also matches at the root.

### 3.6 Configuration Validation Rules

| Check | Result |
|-------|--------|
| `by_risk` set to anything but `true` or `false` | the loop reports `config: invalid review.by_risk (<value>); using false` and passes no option |
| options are not a JSON object, unknown key, `max_lines` not an integer of 1 or more, `critical_paths` not a list of non-empty strings, or an entry with surrounding whitespace, a leading `/` or `./`, or a `..` segment | the script prints `full` with the reason |

### 3.7 Configuration Logging Format

N/A — the level block of 3.4 is the only output.

## 4. Behavioral Contract

### 4.1 Core Flows

1. The loop reads `review` from the default branch. With `by_risk: true` it adds `--review-by-risk '<json of the other review keys>'` to every `agentic-implement` and `agentic-odd-deliver` invocation, in a worker's brief too.
2. The delivery skill adds the two launch lines to the review-agent launch (or to its inline role).
3. `review-agent` runs the script, then launches by level. A combined worker that cannot be launched or returns `BLOCKED` is run inline with `Inline pass: 1, 2, 3 — worker unavailable: <reason>`. Each of passes 1, 2 and 3 reports its findings or its own PASS line.
4. A pass skipped by the level is an exception to every later requirement that all 6 passes are executed. Skeptical validation is unchanged.

### 4.2 Level rules

The diff is `git diff <base>` against the working tree (with `--no-ext-diff --no-textconv --no-renames`) plus untracked files that git does not ignore. It covers the whole repository: other uncommitted changes can only add passes.

**Documentation:** a file named README, CHANGELOG, CONTRIBUTING, ARCHITECTURE, LICENSE, NOTICE, SECURITY or CODE_OF_CONDUCT (no extension, or `.md`, `.rst`, `.txt`, `.adoc`), or such an extension below `docs/`, `specs/` or `odd/`. It is not reviewed: only `critical_paths` applies to it. Every other `.md` file is an unknown language.

**Test file:** a path with a `test`, `tests`, `__tests__` or `testdata` folder, or a name `test_*`, `*_test.*`, `*.test.*`, `*.spec.*`, `*Test.java`, `*Test.kt`, `conftest.py`. Path rules, size and language apply to it; content rules and pass 4/5 detection do not.

**Full** when any of:

1. invalid options or baseline, or git fails;
2. the diff is empty;
3. a changed file is a symlink, a submodule, binary, not UTF-8, unreadable or larger than 1 MB, or the content read from the changed non-documentation files totals more than 16 MB;
4. a changed non-documentation file has an extension outside `.py .js .jsx .ts .tsx .mjs .cjs .go .java .kt .kts .rs .rb .php .c .h .cc .cpp .hpp .cs .swift .scala .sh .bash .sql .proto .graphql .gql .thrift .avsc`;
5. the changed lines exceed `max_lines`;
6. a path matches `critical_paths`;
7. authentication, authorization, secrets, payments or migrations: a whole word of the path (split on punctuation and camelCase), or of an added or removed line, is in the script's list; a `.sql` file. A bare `key` is never a trigger, and a bare `token` only in a path;
8. public contracts: a contract file (`.proto .graphql .gql .thrift .avsc .d.ts .h .hpp`) or a path word `openapi`, `swagger`, `api`, `proto`, `schema(s)`, `contract(s)`, `sdk`, `public`; an added or removed route registration; an added or removed public declaration (`export`, Rust `pub`, Go capitalised `func`/`type`, `public`, a Python or Ruby `def`/`class` whose name has no leading underscore, Kotlin `fun`/`class`/`object`/`interface` without `private`).

A change of documentation only is `standard` with both extra passes skipped.

**Pass 4** runs when a reviewable (non-documentation, non-test) changed file's post-change content, or a removed line, has concurrency or shared state as `review-pass-4.md` describes it (threads, locks, atomics, async, channels, module-level mutable state, singletons); always for Go, C and C++ (pointers). **Pass 5** runs on the same text for the subjects of `review-pass-5.md` (middleware, pools, defaults, builders and configuration, input normalisation, transactions, async handlers). The script MUST give `seeded-review` of `bench/diffs/` `standard` with both passes `run`, `clean-refactor` `standard`, and `clean-rename` `full`.

### 4.3 Concurrency and Thread Safety

N/A — a read-only script.

### 4.4 Shutdown and Lifecycle

N/A.

## 5. Non-Functional Requirements

| # | Category | Requirement | Threshold | Verification |
|---|----------|-------------|-----------|--------------|
| NFR-1 | Safety | The script MUST NOT write to the repository or run a diff driver | no write | inspection |
| NFR-2 | Core size | The core skill MUST NOT exceed the ceiling | ≤ 71410 bytes | lint |

## 6. Internal Mapping

N/A — no dependency.

## 7. Explored and Discarded

- **The delivery skill runs the script** — discarded: direct and inline review would diverge.
- **The model chooses the level** — discarded: the item requires a script.
- **Registering the reference in `OD_SECTIONS`** — discarded: that registry is for sections moved out of the core.

## 8. Implementation Notes

### 8.1 Critical Behaviors

- Core row, right after `usage.command_cost`: ``| `review` | unset | Review by risk: when set, read `${CLAUDE_PLUGIN_ROOT}/references/backlog-review.md` right after this config |``. Cut exactly `, so it is source-agnostic`, ` so every tick runs with the same configuration` and `, so item branches never touch it and never conflict on it`. Measure with `wc -c`; do not raise the ceiling.
- Template example, after the `usage` block and before the Reserved line: `# review:`, `#   by_risk: true`, `#   max_lines: 400`, `#   critical_paths: ["src/billing/**"]`. Do not edit this repository's `agentic-backlog.yaml`.
- The launch text without the option does not change.

### 8.2 Dependency Initialization

N/A.

### 8.3 Documentation Deliverables

| Document | Content | Location |
|----------|---------|----------|
| README | config rows, the two levels, how to turn it on, the keyword heuristic as a limit | config table, `review-agent` section, repository tree |
| CLAUDE.md | the new lint check | lint paragraph |

## 9. Spec Validation Checklist

- [x] Requirements have a verification method; parameters have defaults and ranges
- [x] Errors and edge cases are stated; alternatives have rejection reasons
- [x] No TBDs

## Appendix A. Decision Log

D-1 to D-7 of 2.2 (two advisor consultations; amendments adopted: narrower keyword matching, whole-file scan for passes 4 and 5, public declarations kept as added or removed).

## Appendix B. Open Questions for the Requester

1. The trigger word lists are heuristic. Assumption: a wrong `full` only costs tokens; a wrong `standard` is measured by the seeded-bug run a person does before keeping the option on. Impact if wrong: narrow or widen the lists.
2. `max_lines` 400 is an assumed default. Impact: tune per project.
3. Added public declarations count as a contract change, so `standard` may be rare in Java or Go code. Impact: narrow to removed declarations after the bench run.
