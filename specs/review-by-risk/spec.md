# Spec — Review passes chosen by the risk of the diff

## 1. Problem Statement

`review-agent` launches six `review-pass-agent` workers for every change, and each one reads the same code, whatever the size or risk of the change. The plugin user pays for six reads on a three-line change.

### 1.1 Constraints

- **Hard:** off by default; without the option every review is full. The loop reads the option from the config on the default branch and passes it in the launch; no skill or agent reads `agentic-backlog.yaml` itself. In doubt, more passes: input the script cannot read or classify (an unreadable file, an unknown language, a git failure, invalid options or baseline) gives `full`. This is not a rule for reading the detection lists of 4.2, which are closed.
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
| D-4 | Public contract | contract files, and the route registrations and public declarations listed in 4.2.3, added or removed | a changed contract needs all six passes | advisor-reviewed |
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

The diff is `git diff <base>` against the working tree (with `--no-ext-diff --no-textconv --no-renames`) plus untracked files that git does not ignore. It covers the whole repository, so it includes every other uncommitted change there, which can change the result: for example, an unrelated documentation edit turns an empty diff from `full` into `standard` (unless a path matches `critical_paths`).

**Documentation:** a file named README, CHANGELOG, CONTRIBUTING, ARCHITECTURE, LICENSE, NOTICE, SECURITY or CODE_OF_CONDUCT (no extension, or `.md`, `.rst`, `.txt`, `.adoc`), or such an extension below `docs/`, `specs/` or `odd/`. It is not reviewed: only `critical_paths` applies to it. Every other `.md` file is an unknown language.

**Test file:** a path with a `test`, `tests`, `__tests__` or `testdata` folder, or a name `test_*`, `*_test.*`, `*.test.*`, `*.spec.*`, `*Test.java`, `*Test.kt`, `conftest.py`. Path rules, size and language apply to it; content rules and pass 4/5 detection do not.

**Full** when any of:

1. invalid options or baseline, or git fails;
2. the diff is empty;
3. a changed file is a symlink, a submodule, binary, not UTF-8, unreadable or larger than 1 MB, or the content read from the changed non-documentation files totals more than 16 MB;
4. a changed non-documentation file has an extension outside `.py .js .jsx .ts .tsx .mjs .cjs .go .java .kt .kts .rs .rb .php .c .h .cc .cpp .hpp .cs .swift .scala .sh .bash .sql .proto .graphql .gql .thrift .avsc`;
5. the changed lines exceed `max_lines`;
6. a path matches `critical_paths`;
7. authentication, authorization, secrets, payments or migrations: a word of the path, or of an added or removed line, is in the script's list (words are split on punctuation, digits and camelCase; each unsplit run of letters and each listed pair of adjacent words count too); a `.sql` file. A bare `key` is never a trigger, and a bare `token` only in a path;
8. public contracts: a contract file (`.proto .graphql .gql .thrift .avsc .d.ts .h .hpp`) or a path word `openapi`, `swagger`, `api`, `proto`, `schema`, `schemas`, `contract`, `contracts`, `sdk`, `public`; or, in a non-test file, an added or removed line that is a route registration or a public declaration by the closed patterns of 4.2.3.

A change of documentation only is `standard` with both extra passes skipped, unless a path matches `critical_paths`.

The patterns named below are the script's regular expressions (Python `re`), copied literally: in each block a name is followed by its pattern on one line. They are case-sensitive except inside `(?i:...)`. "Searched" means anywhere in the line; "matched" means from the start of the line. These lists are closed: the named patterns and the conditions written here decide, and the pass reference files do not define detection. Any other form is `skip` for passes 4 and 5, and is not a route or a public declaration for rule 8, by design. The other full rules still apply.

#### 4.2.1 Pass 4

Pass 4 and pass 5 are decided only at `standard`, over each reviewable (non-documentation, non-test) changed file: every line of its post-change content (split on line feeds; none for a deleted file) and every removed line, comments and strings included. A pass runs when one line of one such file meets one of its conditions.

Pass 4 runs for a reviewable file with the extension `.go .c .h .cc .cpp .hpp` (pointers), whatever its lines. Otherwise:

| Pattern | Extensions | Applied |
|---------|------------|---------|
| `CONCURRENCY_RE` | all | searched |
| `PYTHON_STATE_RE` | `.py` | matched |
| `SCRIPT_STATE_RE` | `.js .jsx .ts .tsx .mjs .cjs` | matched |
| `SWIFT_STATE_RE` | `.swift` | matched |
| `RUBY_STATE_RE` | `.rb` | matched |
| `KOTLIN_STATE_RE` | `.kt .kts .scala` | searched |
| `SHELL_BACKGROUND_RE` | `.sh .bash` | searched |

```text
CONCURRENCY_RE
[Tt]hread|[Mm]utex|\b[Ll]ock|Lock\b|_lock\b|[Aa]tomic|\basync\b|\bawait\b|asyncio|multiprocessing|subprocess|[Cc]oncurren|[Pp]arallel|[Ss]emaphore|\bchan\b|[Cc]hannel|goroutine|synchroniz|volatile|[Ss]ingleton|runBlocking|GlobalScope|Dispatch|[Cc]oroutine|\bsuspend\b|Promise\b|[Ww]orker|Executor|Future\b|\bspawn|\bactor\b|\bArc\b|RefCell|\bstatic\b|\bglobal\b|\b[Ss]hared\b|mutable[A-Z]|@@|\bflock\b|@(?:Service|Component|Controller|RestController|Bean|Repository)\b|Sync\(|JSON\.(?:parse|stringify)
PYTHON_STATE_RE
[A-Za-z_]\w*[ \t]*(?::[^=]{0,200})?=[ \t]*(?:\[|\{|[\w.]{1,200}\()
SCRIPT_STATE_RE
(?:export[ \t]+)?(?:(?:let|var)\b|const\b[^=]{1,200}=[ \t]*(?:\[|\{|new[ \t]+(?:Weak)?(?:Map|Set|Array)\b))
SWIFT_STATE_RE
(?:(?:private|public|fileprivate|internal)[ \t]+)?var\b
RUBY_STATE_RE
[ \t]*(?:\$\w+[ \t]*=|[A-Z]\w*[ \t]*(?:\|\|)?=[ \t]*(?:\[|\{|(?:::)?[A-Z][\w:]{0,200}\.new\b))
KOTLIN_STATE_RE
\b(?:var|object)\b
SHELL_BACKGROUND_RE
(?<!&)&[ \t]*$|\bwait\b
```

#### 4.2.2 Pass 5

Pass 5 runs when `WIRING_RE`, searched, matches a line of a file of any extension, or when the line meets the condition of the file's extension below. No other extension has a condition of its own.

| Extensions | Condition |
|------------|-----------|
| `.kt .kts .swift .scala` | `TYPED_DEFAULT_RE` searched |
| `.php .cs .cc .cpp` | `CLOSING_DEFAULT_RE` searched; or `LOOP_OR_BRANCH_RE` does not match, and either `PAREN_DEFAULT_RE` is searched, or `OPEN_DEFAULT_RE` matches and the line without trailing whitespace does not end in `;` |
| `.rb` | `RUBY_DEFAULT_RE` searched |
| `.sh .bash` | `SHELL_DEFAULT_RE` searched |
| `.js .jsx .ts .tsx .mjs .cjs` | `SCRIPT_DEFAULT_RE` searched; or `PARAMETER_LINE_RE` matches and the line, or its text before the first `//`, ends in `,` (trailing whitespace ignored) |
| `.py` | `ANNOTATED_DEFAULT_RE` matches; or `PARAMETER_LINE_RE` matches and the line, or its text before the first `#`, ends in `,` (trailing whitespace ignored) |

```text
WIRING_RE
(?i:middleware|interceptor|pool|default|builder|config|settings|options|transaction|normali[sz])|(?:\.|::|&:)\w{0,40}(?i:lower|upper|trim|strip|split)|(?i:lower|upper|trim|strip|split)\w{0,40}\(|(?:\.|::|&:)(?:casefold|downcase|upcase|Fields)\b|\bexplode\(|\basync\b|\.use\(|__init__|\bconstructor\b|\bfunc New|getenv|environ\b|process\.env|\bdef[ \t]+\w{1,100}\([^)=]{0,200}=
TYPED_DEFAULT_RE
\w[ \t]{0,20}\??:[^:;]{0,200}?(?<![!<>=])=(?![=>])
CLOSING_DEFAULT_RE
(?<![!<>=+\-*/.%&|^])=(?![=>])[^();=]{0,200}\)[ \t]{0,20};
LOOP_OR_BRANCH_RE
[ \t}]*(?:for|foreach|while|if|elseif|else)\b
PAREN_DEFAULT_RE
[(,][^(),=;]{0,200}(?<![!<>=+\-*/.%&|^])=(?![=>])
OPEN_DEFAULT_RE
[^=;]{0,300}(?<![!<>=+\-*/.%&|^])=(?![=>])
RUBY_DEFAULT_RE
\bdef[ \t]+[\w.?!]{1,100}[ \t(][^#]{0,200}?(?:=|\w:[ \t]{0,20}[^ \t,):])|^[ \t]+\w{1,100}:[ \t]{0,20}[^ \t,#][^#]{0,200},[ \t]{0,20}(?:#|$)
SHELL_DEFAULT_RE
\$\{\w{1,100}:?[-=]
SCRIPT_DEFAULT_RE
\?\?|\|\|=?[ \t]{0,20}(?:[-+]?\d|[\"'`\[{]|(?:true|false|null|undefined)\b)|\bfunction\b[^()]{0,200}\([^()=;]{0,200}(?<![!<>])=(?![=>])|\([^()=;]{0,200}(?<![!<>])=(?![=>])[^();]{0,200}\)[ \t]{0,20}(?::[^=();{]{0,100})?(?:=>|\{)
PARAMETER_LINE_RE
[ \t]+\w{1,100}\??[ \t]*(?::[^=]{0,200})?=(?![=>])
ANNOTATED_DEFAULT_RE
[ \t]+(?!(?:else|try|finally|except)\b)\w{1,100}[ \t]*:[ \t]*[^= \t][^=]{0,200}(?<![!<>])=(?!=)
```

#### 4.2.3 Routes and public declarations (rule 8)

Rule 8 reads the added and removed lines of each non-documentation, non-test changed file. A line counts when `ROUTE_RE`, searched, matches it in a file of any extension, or when it meets the condition of the file's extension below. The "code part" of a line is the line without leading whitespace; when that starts with `/*` or `*`, only the text after the first `*/`, without leading whitespace; and nothing when the result starts with `//`.

| Extensions | Condition |
|------------|-----------|
| `.py` | `PYTHON_PUBLIC_RE` matches |
| `.rb` | `RAILS_ROUTE_RE` matches; or the line, without leading whitespace, does not start with `#` and `RUBY_CLASS_RE` or `RUBY_DEF_RE` is searched |
| `.go` | `GO_PUBLIC_RE` matches the code part |
| `.rs` | `RUST_PUBLIC_RE` is searched in the code part |
| `.js .jsx .mjs .cjs` | `EXPORT_RE` is searched in the code part |
| `.ts .tsx` | `EXPORT_RE` is searched in the code part, or `PUBLIC_RE` in the line |
| `.kt .kts` | `KOTLIN_DECLARATION_RE` is searched in the code part and no whitespace-separated word before that match is `private`; or `PUBLIC_RE` is searched in the line |
| `.java .cs .php .swift .scala .c .h .cc .cpp .hpp` | `PUBLIC_RE` is searched in the line |

```text
ROUTE_RE
@[\w.]{0,200}\.(?:route|api_route|websocket|get|post|put|patch|delete|head|options)\s*\(|@(?:Request|Get|Post|Put|Delete|Patch)Mapping\b|@(?:GET|POST|PUT|DELETE|PATCH|HEAD|OPTIONS|Path|Get|Post|Put|Delete|Patch)\b|\[(?:Http(?:Get|Post|Put|Delete|Patch|Head|Options)|Route)\b|\b(?:app|router)\.(?i:get|post|put|patch|delete|head|options|all|any|use|route)\s*\(|\b(?:Handle|HandleFunc)\s*\(|\b(?:re_)?path\(\s*[rRfFbBuU]{0,2}[\"']|\bRoute::|\bMap(?:Get|Post|Put|Patch|Delete)\s*[(<]
PYTHON_PUBLIC_RE
\s*(?:(?:async\s+)?def|class)\s+(?!_)\w
RAILS_ROUTE_RE
\s*(?:resources?\b|(?:get|post|put|patch|delete|match)\b\s*\(?\s*[\"'])
RUBY_CLASS_RE
(?:^|;)\s*class\s+(?:::)?[A-Za-z]
RUBY_DEF_RE
\bdef\s+(?!(?:self\.)?_)[^\s_]
GO_PUBLIC_RE
\s*(?:func\s+(?:\([^)]*\)\s*)?[A-Z]|type\s+[A-Z]|[A-Z]\w*\s+(?:struct|interface)\b)
RUST_PUBLIC_RE
\bpub\b
EXPORT_RE
\bexport\b|\bmodule\.exports\b|\bexports\.
PUBLIC_RE
\bpublic\b
KOTLIN_DECLARATION_RE
\b(?:fun|class|object|interface)\b
```

#### 4.2.4 Examples

Each row is one line of a file with that extension, and its verdict for that pass or rule only: the same added line can still make the review `full` by another rule (`session.commit()` does, by rule 7). The text between the backticks is the line, leading spaces included; `\|` in a cell stands for `|`. For rule 8, `public` means that the line counts for the rule (a route or a public declaration) and `not public` that it does not.

| Pass or rule | Extensions | Example line | Verdict |
|--------------|------------|--------------|---------|
| pass 4 | `.py` | `import threading` | run |
| pass 4 | `.py` | `fcntl.flock(handle, 2)` | run |
| pass 4 | `.sh` | `flock -n 9 \|\| exit 1` | run |
| pass 4 | `.py` | `CACHE = {}` | run |
| pass 4 | `.py` | `    cache = {}` | skip |
| pass 4 | `.ts` | `let total = 0;` | run |
| pass 4 | `.js` | `const seen = new Set();` | run |
| pass 4 | `.ts` | `const limit = 3;` | skip |
| pass 4 | `.swift` | `var total = 0` | run |
| pass 4 | `.swift` | `fileprivate var cache: [String: Int] = [:]` | run |
| pass 4 | `.swift` | `    var total = 0` | skip |
| pass 4 | `.swift` | `let total = 0` | skip |
| pass 4 | `.kt` | `    var count = 0` | run |
| pass 4 | `.scala` | `object Registry` | run |
| pass 4 | `.kt` | `    val count = 0` | skip |
| pass 4 | `.rb` | `  ITEMS \|\|= []` | run |
| pass 4 | `.rb` | `$total = 0` | run |
| pass 4 | `.rb` | `LIMIT = 3` | skip |
| pass 4 | `.sh` | `sleep 1 &` | run |
| pass 4 | `.sh` | `make && make install` | skip |
| pass 4 | `.java` | `synchronized void add() {` | run |
| pass 4 | `.go` | `total := 0` | run |
| pass 4 | `.c` | `int total;` | run |
| pass 4 | `.cpp` | `int total = 0;` | run |
| pass 4 | `.py` | `session.commit()` | skip |
| pass 5 | `.py` | `app.use(logger)` | run |
| pass 5 | `.java` | `this.pool = pool;` | run |
| pass 5 | `.rs` | `let y = x.to_lowercase();` | run |
| pass 5 | `.py` | `y = os.getenv(name)` | run |
| pass 5 | `.py` | `def retry(times=3):` | run |
| pass 5 | `.py` | `    timeout: int = 30` | run |
| pass 5 | `.py` | `    retries=3,` | run |
| pass 5 | `.py` | `    retries=3` | skip |
| pass 5 | `.py` | `timeout: int = 30` | skip |
| pass 5 | `.ts` | `const f = (a, b = 2) => a;` | run |
| pass 5 | `.js` | `x = a ?? b;` | run |
| pass 5 | `.js` | `if (a !== b) {` | skip |
| pass 5 | `.kt` | `private fun load(n: Int = 3)` | run |
| pass 5 | `.swift` | `init(retries: Int = 3)` | run |
| pass 5 | `.scala` | `private class Job(n: Int = 3)` | run |
| pass 5 | `.php` | `public function __construct($retries = 3)` | run |
| pass 5 | `.cs` | `    int retries = 3)` | run |
| pass 5 | `.cpp` | `       int b = 2);` | run |
| pass 5 | `.cs` | `for (int i = 0; i < n; i++) {` | skip |
| pass 5 | `.py` | `    else: x = 1` | skip |
| pass 5 | `.go` | `x := 1` | skip |
| pass 5 | `.rs` | `fn load(n: u32) {` | skip |
| pass 5 | `.rb` | `def load(retries: 3)` | run |
| pass 5 | `.rb` | `    retries: 3,` | run |
| pass 5 | `.sh` | `: "${RETRIES:-3}"` | run |
| pass 5 | `.sh` | `echo "${HOME}"` | skip |
| pass 5 | `.java` | `    int a = 3;` | skip |
| pass 5 | `.py` | `session.commit()` | skip |
| rule 8 | `.py` | `@app.get('/items')` | public |
| rule 8 | `.go` | `http.HandleFunc("/items", h)` | public |
| rule 8 | `.rb` | `  resources :items` | public |
| rule 8 | `.py` | `    async def run(self):` | public |
| rule 8 | `.py` | `class Store:` | public |
| rule 8 | `.py` | `def _run():` | not public |
| rule 8 | `.rb` | `private def run` | public |
| rule 8 | `.rb` | `class Store` | public |
| rule 8 | `.rb` | `def _run` | not public |
| rule 8 | `.go` | `func (s *Store) Run() {` | public |
| rule 8 | `.go` | `    Reader interface {` | public |
| rule 8 | `.go` | `func run() {` | not public |
| rule 8 | `.rs` | `pub(crate) fn run() {}` | public |
| rule 8 | `.rs` | `fn run() {}` | not public |
| rule 8 | `.ts` | `export const limit = 3;` | public |
| rule 8 | `.js` | `module.exports = run;` | public |
| rule 8 | `.ts` | `  public run(): void {}` | public |
| rule 8 | `.js` | `  public run() {}` | not public |
| rule 8 | `.ts` | `// export const limit = 3;` | not public |
| rule 8 | `.kt` | `data class Item(val id: Int)` | public |
| rule 8 | `.kt` | `private fun run() = 1` | not public |
| rule 8 | `.java` | `  public int size;` | public |
| rule 8 | `.java` | `  int size;` | not public |
| rule 8 | `.swift` | `public func run()` | public |
| rule 8 | `.swift` | `func run()` | not public |
| rule 8 | `.scala` | `def run(): Unit` | not public |
| rule 8 | `.cs` | `    public int Size;` | public |
| rule 8 | `.php` | `public function run()` | public |
| rule 8 | `.cpp` | ` public:` | public |
| rule 8 | `.c` | `int add(int a, int b);` | not public |
| rule 8 | `.sh` | `run() {` | not public |

The script MUST give `seeded-review` of `bench/diffs/` `standard` with both passes `run`, `clean-refactor` `standard`, and `clean-rename` `full`.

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
| README | config rows, the two levels, how to turn it on, the keyword heuristic and the closed detection lists as limits | config table, `review-agent` section, repository tree |
| CLAUDE.md | the new lint check | lint paragraph |

## 9. Spec Validation Checklist

- [x] Requirements have a verification method; parameters have defaults and ranges
- [x] Errors and edge cases are stated; alternatives have rejection reasons
- [x] No TBDs

## Appendix A. Decision Log

D-1 to D-7 of 2.2 (two advisor consultations; amendments adopted: narrower keyword matching, whole-file scan for passes 4 and 5, public declarations kept as added or removed).

D-8 (source: from-input). The requester's decision, which amends 4.2: "Amend spec 4.2 so pass 4, pass 5 and rule 8 list the forms detected per language, and say anything else is skip or standard by design. Then fix Swift global var, flock and the Python dataclass default."

## Appendix B. Open Questions for the Requester

1. Closed by D-8: the trigger word lists and the detection patterns are closed lists, and an unlisted form is not detected by design.
2. `max_lines` 400 is an assumed default. Impact: tune per project.
3. Added public declarations count as a contract change, so `standard` may be rare in Java or Go code. Impact: narrow to removed declarations after the bench run.
