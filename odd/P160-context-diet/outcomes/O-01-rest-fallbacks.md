# O-01 — REST fallbacks on demand (walking skeleton)

**Map:** `../map.md`   **Depends on:** none   **Risk:** high

## 1. Outcome

A tick that runs only primary `gh` commands no longer loads the REST-fallback material, because that material now lives in `references/backlog-rest-fallbacks.md`. A tick in `remote.mode: rest`, with a ready/draft endpoint key set, or with a failed primary command reads that file through a lint-pinned trigger sentence in the "Remote operations" stub, and plans the same commands as before. Lint also enforces a core-size ceiling that may only go down.

## 2. Acceptance Criteria

Notation:
- **Baseline:** commit `826f388`. Its core is `skills/agentic-backlog/SKILL.md`, 126,717 bytes.
- **Core:** `skills/agentic-backlog/SKILL.md` on the branch.
- **Ref:** `references/backlog-rest-fallbacks.md`.
- **Lint:** `python3 -I -B scripts/lint_plugin.py [<root>]`.
- **Runner:** `odd/P160-context-diet/outcomes/evidence/mut_rest_fallbacks.py`, invoked as `python3 -I -B <runner> <repo> <scratch dir>`. It follows the pattern of `odd/P150-behind/outcomes/evidence/mut_pr_servicing.py`: for each row it applies one mutation to a fresh copy C of the working tree, runs `python3 -I -B C/scripts/lint_plugin.py C`, and requires exit 1 plus the row's expected substring. It reads the pin constants from the branch's lint module. It prints `rows: <n>; ok: <n>; failed: <n>`.
- **Verbatim script:** `odd/P160-context-diet/outcomes/evidence/verbatim_rest_fallbacks.py`, which compares the branch with `git show 826f388:<path>`.
- Both scripts are written by the test engineer in the red stage. Their output is saved next to them as `.txt` files.

| ID | Given / When / Then | Verification |
|----|---------------------|--------------|
| AC-1 | **Given** the finished branch **When** Lint runs on the repository **Then** it prints `lint_plugin: 0 problem(s)` and exits 0. Also, `CORE_CEILING_BYTES` in `scripts/lint_plugin.py` equals `wc -c < skills/agentic-backlog/SKILL.md`, which is below 126,717. The ceiling check only tests `>`, so this equality is checked here, not by the lint | Test: Runner › row `B0 baseline` (0 problems on the unmutated copy) and row `B1 ceiling equals size` (reads `lint.CORE_CEILING_BYTES` and compares it with the byte size of the core) |
| AC-2 | **Given** a copy of the finished tree with one on-demand mutation (**failure path: contract text missing**) **When** Lint runs on it **Then** it exits 1 and prints the expected `on-demand contract: ` message for each row:<br>• T1: trigger sentence deleted from the core → `stub '## Remote operations' has no trigger sentence for 'references/backlog-rest-fallbacks.md'`<br>• T2: trigger sentence moved below `## Inflight registry` → same message as T1<br>• T3: stub heading renamed to `## Remote ops` → `no stub heading '## Remote operations'`<br>• T4: Ref deleted → `reference file 'references/backlog-rest-fallbacks.md' does not exist`<br>• T5: README layout row deleted → `README layout table missing row '`<br>• T6: one extra README layout row `\| X \| \`references/backlog-x.md\` \| never \|` → `README layout table has unexpected row '` | Test: Runner › rows `T1 trigger removed` to `T6 README extra row` |
| AC-3 | **Given** a copy of the finished tree whose core has one byte more than `CORE_CEILING_BYTES` (one `x` appended) (**failure path: limit exceeded**) **When** Lint runs **Then** it exits 1 and prints `core-ceiling contract: <ceiling + 1> bytes, above the ceiling CORE_CEILING_BYTES = <ceiling>`. On the unmutated copy, no `core-ceiling contract:` line appears | Test: Runner › row `C1 core one byte above ceiling` (row `B0 baseline` gives the clean side) |
| AC-4 | **Given** a copy of the finished tree with one retargeted-pin mutation in Ref or the core (**failure path: contract text missing or out of place**) **When** Lint runs **Then** it exits 1 with the existing message of the existing check:<br>• P1: a paragraph `X` inserted between Ref's intro line and its `**REST mode.**` line → `remote-mode contract: rule out of place: must be the next paragraph after 'Every git-remote and GitHub operation goes through this table.'`<br>• P2: a paragraph `X` inserted between Ref's `**REST mode.**` and `**Ready/draft endpoint.**` lines → `endpoint-keys contract: paragraph out of place`<br>• P3-k: one row per `RM_PHRASES` entry (44 rows), with that phrase deleted from Ref's REST-mode line → `remote-mode contract: rule missing phrase '<phrase>'`<br>• P4-k: one row per `EK_PHRASES` entry (26 rows), with that phrase deleted from Ref's endpoint line → `endpoint-keys contract: paragraph missing phrase '<phrase>'`<br>• P5-k: one row per `LS_REMOTE_ROWS` entry (5 rows), with every `gh api` on that Ref row replaced by `gh xpi` → `loop-state contract: Remote operations has no '<row>' row with a REST fallback ('gh api')`<br>• P6: the `remote.mode` config row deleted from the core → `remote-mode contract: missing config row`; P7: a blank line inserted between the `remote.mode` row and the `remote.mark_ready` / `remote.mark_draft` row of the core → `endpoint-keys contract: config row out of place`<br>• P8: the core's `\| Loop PRs \|` row deleted → `loop-state contract: Remote operations has no '\| Loop PRs \|' row` (at the core:1)<br>• L1: in Ref, `#ci-failures` of a link to the core changed to `#zz-nope` → `broken anchor ../skills/agentic-backlog/SKILL.md#zz-nope` | Test: Runner › rows `P1 rule not next after intro`, `P2 endpoint not next after rule`, `P3-1`…`P3-44`, `P4-1`…`P4-26`, `P5-1`…`P5-5`, `P6 mode row removed`, `P7 endpoint row moved`, `P8 core Loop PRs row removed`, `L1 reference anchor broken` |
| AC-5 | **Given** the finished branch **When** the Verbatim script runs **Then** every check below holds, and it prints `verbatim: ok`:<br>(a) In Ref, the intro, REST-mode and endpoint lines equal baseline lines 177, 179 and 181 byte for byte once every `](../skills/agentic-backlog/SKILL.md#` is replaced by `](#`.<br>(b) For each of the 20 operations of baseline lines 193–212, `\| <op> \| <core Primary cell> \| <Ref REST fallback cell> \|` equals the baseline row byte for byte, in the same order.<br>(c) The core equals the baseline with only these changes: baseline lines 177–182 (three paragraphs and their blank lines) become exactly four lines: stub sentence, blank, trigger sentence, blank. Baseline line 183 follows them. The table header and separator lines change, and the 20 rows change. Every other line, including 183, 185, 187 and 189, is unchanged and in order.<br>(d) After the same link substitution, the branch `RM_PHRASES`, `EK_PHRASES`, `RM_ROW_PHRASES`, `EK_ROW_PHRASES` and `LS_REMOTE_ROWS` equal the baseline constants entry for entry. No assertion was dropped | Test: Verbatim script › checks `ref-paragraphs`, `table-rows`, `core-diff`, `pins-kept` |
| AC-6 | **Given** the finished branch, and `git diff --exit-code 826f388 -- evals/` exits 0 (no case file changed) **When** these cases run: `backlog-remote-mode-routing` and `backlog-endpoint-keys` with `--runs 3` each (map §3.1, to test A-2), and `backlog-reconstructs-from-pr-block` with `--runs 1` **Then** every grader passes in every run, and each run costs ≤ ~$0.30 (NFR-2) or no more than the measured cost accepted by map D-17 | Test: `evals/backlog-remote-mode-routing/graders/*`, `evals/backlog-endpoint-keys/graders/*`, `evals/backlog-reconstructs-from-pr-block/graders/*`. Command: `claude plugin eval . --case <name> --ablation none --runs <n> --trust-plugin --no-publish --scaffold`. Results go in the Delivery Record |

The Runner also has rows `U1`–`U3` (unreadable core or README, run in-process), added by the test stage; it has 93 rows in total. Rows `N-*` (pin-count guards) are added only on a pin-count mismatch, so a green run has none.

**Red phase.** The red runs happen before Step 1, against the baseline tree plus the two new scripts:
- Runner on baseline: rows T1–T6, C1, B1 and P1–P5 report a `PENDING`/failed state, because Ref, the registry and the ceiling do not exist yet. Row B0 shows the baseline's 0 problems. Rows P6 and P7 mutate core config rows that are already pinned, so they are `ok` on baseline: they are regression rows, not red evidence.
- Verbatim script on baseline: fails with Ref missing.

The eval cases are regression cases (they pass on the baseline), so they have no red run. Their first run is after Step 3.

**If an eval case is red after Step 3:** never edit the case. This includes `max_turns`, `allowed_tools`, graders and prompt (map D-13). There are two options:
- Strengthen the stub's trigger wording, through a card change request that keeps every pin and the registry trigger in sync.
- Escalate to refine mode, because A-2 is falsified.

## 3. Scope

**In:**
- New `references/backlog-rest-fallbacks.md` holds baseline lines 177, 179 and 181 (links rewritten) and the REST fallback column of the Remote operations table.
- `skills/agentic-backlog/SKILL.md`, section `## Remote operations` only:
  - Lines 177, 179 and 181 are replaced by the stub sentence and the trigger sentence.
  - The table loses its REST fallback column.
  - Lines 183, 185, 187 and 189 stay unchanged.
- `scripts/lint_plugin.py`:
  - Retarget `check_remote_mode_contract`, `check_endpoint_keys_contract` and the REST-row loop of `check_loop_state_contract`.
  - Rewrite the six link-bearing phrase constants (link targets only).
  - Extend check 5 to cross-file anchors.
  - Add `check_on_demand_contract` (docstring check 16) and `check_core_ceiling_contract` (docstring check 17), with their self-tests.
- `README.md`: a new `### Loop skill layout` subsection with the layout table and its first row.
- `README.md`: the `Cloud sessions` REST-mode pointer (one sentence naming `references/backlog-rest-fallbacks.md`).
- Test artifacts (test engineer, red stage): the Runner, the Verbatim script and their `.txt` outputs under `odd/P160-context-diet/outcomes/evidence/`.
- Docs stage (docs-agent, contract sweep):
  - README's **Lint** bullet: the remote-mode and endpoint-keys clauses say the REST-mode rule and the endpoint paragraph are in `references/backlog-rest-fallbacks.md`, and the on-demand and core-ceiling contracts are added.
  - CLAUDE.md's lint bullet: the remote-mode and endpoint-keys clauses name the reference file, and the on-demand and core-ceiling contracts are added. This is the smallest clause edit. The one-sentence rewrite is O-07.

**Out:**
- Every other section of the core. That includes the Project config rows `remote.mode` and `remote.mark_ready` / `remote.mark_draft`, which stay byte-identical. Their "(the REST-mode rule there)" and "(the ready/draft endpoint paragraph there)" still point to `#remote-operations`, and the stub there names the file.
- The text of the "Creating is idempotent", "Unsynced GitHub writes" and "Reads that gate trust" paragraphs and the `{o}/{r}` line. They stay in the core (J-1).
- Numbering the unnumbered contracts in the docstring, and `references/lint-contracts.md` (O-07).
- Any eval case change (map D-13) or new eval case.
- Any rewording of a moved rule (map non-goal). Text moves verbatim except the link substitution of J-4 and the stub and trigger lines of J-2.
- Later moved sections (O-02 to O-05) and lowering the ceiling past this outcome's size.
- No `plugin.json` version bump.

**Applies from the map:**
- R-1 (one `references/backlog-<topic>.md` per moved section).
- R-2 (stub heading plus trigger sentence; eval prompts unchanged).
- R-3 (retarget with every assertion kept; registry-driven on-demand check).
- R-4 (UTF-8 bytes, `CORE_CEILING_BYTES` ratchet).
- Hard constraints of §2.1 (thinnest slice; pins moved, never dropped; existing evals not loosened; core keeps arguments, tick algorithm and Result block; repository rules).
- NFR-1 to NFR-3.
- Non-goals of §2.4.
- Conventions of §2.5 (lint is standard library only and must exit 0; self-tests on mutants in a temporary directory; defensive baseline).
- Decisions D-11, D-12 and D-13.

## 4. Just-in-time Decisions

| ID | Area | Decision | Rationale | Status |
|----|------|----------|-----------|--------|
| J-1 | Internal mapping (split boundary) | **Move:** baseline line 177 (the fallback-retry intro, with the auth `ERROR`, 403 "not permitted" and "Record every fallback" rules), line 179 (`**REST mode.**`), line 181 (`**Ready/draft endpoint.**`) and the third table column. **Keep in the core:** lines 183 (Creating is idempotent), 185 (Unsynced GitHub writes), 187 (Reads that gate trust), 189 (`{o}/{r}`), and the Operation and Primary columns | The kept paragraphs apply on every tick under `auto`: idempotent creates, `pending_sync` retries at tick start, and trust-gated reads in Reconstruction and Step 1b. `backlog-reconstructs-from-pr-block` runs purely on the primary path and needs "Reads that gate trust" and the primary `isCrossRepository` filters. Everything moved is needed only when the trigger fires. A dry run on a temporary copy showed that only the remote-mode and endpoint-keys contracts (unnumbered) and check 15 (loop-state) pin the moved text (8 problems), at ~117 KB | decided |
| J-2 | Behavioral contract (trigger) | The stub has two lines, placed right under `## Remote operations` and before line 183 (section 5.1):<br>(1) the stub sentence;<br>(2) the trigger sentence, which is also the registry `trigger` string.<br>The trigger sentence fires on:<br>• `remote.mode` set to any value other than `auto`, including an invalid value (its warning line moved);<br>• `remote.mark_ready` or `remote.mark_draft` set, valid or not (their warning lines moved);<br>• any failed Primary command, including an authentication failure or a 403 (their rules moved).<br>It also carries the timing clause "Before the tick's first GitHub call (when [Reconstruction](#file-source) needs one, run `git fetch` and read the [project config](#project-config) first)". That clause used to be on the REST-mode line, which moves, and without it a REST-only tick would run porcelain before it knows the mode.<br>The map row's wording "`remote.mode` is not `gh`" is read as "not `auto`", because `gh` is not a value of the key | Map R-2: place the trigger where the tick first needs it. The eval prompts send the model to "Remote operations", so the first lines of that section are where it is read. The fixtures set `mode: rest` (both REST cases) and both endpoint keys (`backlog-endpoint-keys`), so the trigger fires in both. `auto` is the documented default, and an unknown value is treated as `auto` with a warning that lives in the moved text | decided |
| J-3 | Internal mapping (reference shape) | Ref has this layout (section 5.1):<br>1. Title `# Remote operations — REST fallbacks`.<br>2. One bridging paragraph. It says that "this skill" means the agentic-backlog skill, and that "this table" means the core's Primary table plus Ref's REST table, matched by operation name.<br>3. `## Fallback rules and REST mode`, followed by the three moved lines as consecutive paragraphs, with nothing between them.<br>4. `## REST fallback of each operation`, followed by a two-column table `\| Operation \| REST fallback \|` with all 20 rows in baseline order. Each row keeps its Operation cell and its REST fallback cell verbatim | The moved text keeps its wording (non-goal). The bridge resolves "this table" and "this skill" without editing a pinned phrase. A REST-only table does not duplicate the ~5 KB of primaries, which the model has already read in the core when the trigger fires. `LS_REMOTE_ROWS` prefixes (`\| Loop PRs \|` …) match Ref's rows, which contain `gh api` | decided |
| J-4 | Internal mapping (links) | In the three moved lines, every `](#` becomes `](../skills/agentic-backlog/SKILL.md#`. The anchor is unchanged, and every target still exists in the core. The same substitution is applied to the phrase constants that contain `](#`: `RM_PHRASES` entries 1, 15, 26 and 39, and `EK_PHRASES` entries 1 and 25. This edits link text only, and drops no assertion (section 5.3). No other phrase changes. Check 5 (`check_refs_and_links`) now also validates the anchor of a relative link to a `.md` file (review finding 5-1: the moved links lost the in-file anchor guard) | This is the map's deferred link rewrite. AC-5(a) and (d) prove that the anchors are unchanged, and check 5 keeps them resolving (AC-4 row L1) |
| J-5 | Internal mapping (lint retarget) | One new constant, `RM_REF = "references/backlog-rest-fallbacks.md"`.<br>**remote-mode:** the key mention, template lines and config row stay on `RM_SKILL`. The intro and rule lookups, `RM_PHRASES` and the next-paragraph rule read `RM_REF`.<br>**endpoint-keys:** the key mention, template, README prefixes, config row and row-after-`RM_ROW` stay on their files. The rule and paragraph lookups, `EK_PHRASES` and the next-paragraph rule read `RM_REF`.<br>**loop-state:** only the `LS_REMOTE_ROWS` loop changes. It reads both files: each of the five rows must exist in the core (any line starting with the row prefix; message `loop-state contract: Remote operations has no '<row>' row` at the core:1), and the Ref row must still contain `gh api` (`LS_REST_FILE = RM_REF`, unchanged message text).<br>A missing or unreadable `RM_REF` gives `<prefix>file does not exist` / `cannot read file (<Error>)` at `RM_REF`:1, the existing per-file pattern. The core-row presence assertion restores what the baseline check enforced on the core (review finding 3-LS); no other assertion is added, such as row parity between the two tables (map non-goal) | Smallest change that keeps every assertion and its order (map R-3, A-6). The section 5.3 table is the full inventory |
| J-6 | Configuration (registry and check 16) | **Registry:** `OD_SECTIONS`, a tuple of the `NamedTuple` `OnDemandSection(heading, reference, trigger, when)`, with one entry in O-01.<br>**Check 16 `check_on_demand_contract`** requires, per entry:<br>(a) a line outside fences in the core whose strip equals `heading`;<br>(b) `trigger` as a substring of a line inside that stub section, from the heading up to the next heading of the same or higher level outside fences;<br>(c) `reference` exists under root;<br>(d) the registry entry is consistent: `trigger` contains `${CLAUDE_PLUGIN_ROOT}/<reference>`, and `reference` matches `references/backlog-[a-z0-9-]+\.md`.<br>For README, the table under the line `### Loop skill layout` (header `\| Section \| Reference file \| When the loop reads it \|`) has rows equal to the registry rows `\| <heading without '## '> \| \`<reference>\` \| <when> \|` as a multiset. Each missing row and each unexpected row is reported. The README subsection sits between `### Project config (\`agentic-backlog.yaml\`)` and `### Requirements for the loop` | One registry gives a single source for SC-2 and SC-5 (R-3). The section-scoped trigger is stronger than "anywhere in the core" and still lets a later card put a stub on a subsection. There is no order rule: with one row it could not be self-tested, and SC-5 asks for a match, not an order |
| J-7 | Configuration (check 17) | `CORE_SKILL = "skills/agentic-backlog/SKILL.md"`, `CORE_BASELINE_BYTES = 126717`, and `CORE_CEILING_BYTES` = the exact `wc -c` of the core after Steps 1–2, measured by the implementer in Step 3. Lint reports when the byte size is `> CORE_CEILING_BYTES`, and when `CORE_CEILING_BYTES > CORE_BASELINE_BYTES` (a ceiling above the 1.5.0 size). A comment beside the constant says that an outcome may only lower it (R-4) | Map R-4 and D-9. The baseline guard is the only part of the ratchet that can be checked without git history |
| J-8 | Edge cases (self-tests) | Both new checks self-test on every run, in the artifact-notes pattern: pure findings functions, mutants, a clean fixture, and failures reported at `scripts/lint_plugin.py`:1 as `<prefix>self-test: <label> not detected`.<br>• Check 16 mutants run on a known-good fixture built from `OD_SECTIONS` (not the real texts); a fixture with findings gives `self-test: fixture not clean`. A faulty real tree therefore yields only the real findings, never a self-test line (review finding 3-1). Mutants: `stub`, `trigger`, `trigger-outside`, `reference` (the existence callback returns False), `row-missing`, `row-extra`, `readme-table`, `registry-reference`, `registry-trigger`.<br>• Check 17: a temporary file of ceiling + 1 bytes must give the finding (`padded`), and one of exactly ceiling bytes must not (`at-ceiling`); `ceiling-above-baseline` (ceiling > baseline must give the finding) and `ceiling-at-baseline` (ceiling = baseline must not).<br>The retargeted checks get no new self-tests, because the Runner covers them (AC-4) | Map §2.5 (checks that take strings from skill text self-test on mutants in a temporary directory), and SC-1 / SC-2 ("lint self-test") |
| J-9 | Docstring numbering | Add entries 16 (on-demand contract) and 17 (core-ceiling contract) right after entry 15, before the unnumbered artifact-notes paragraph. Existing entries are not renumbered. `check_on_demand_contract` and `check_core_ceiling_contract` are called last in `main()`, in that order | Follows D-4 and R-5 without doing O-07's work |

## 5. Contract

### 5.1 Skill text

Core, section `## Remote operations` after the change. `⟨…⟩` marks unchanged baseline text. Each block is one line:

```markdown
## Remote operations

Every git-remote and GitHub operation runs the Primary command of its row in the table below, unless the file named in the next paragraph says otherwise.

Before the tick's first GitHub call (when [Reconstruction](#file-source) needs one, run `git fetch` and read the [project config](#project-config) first), read `${CLAUDE_PLUGIN_ROOT}/references/backlog-rest-fallbacks.md` if the project config sets `remote.mode` to any value other than `auto` or sets `remote.mark_ready` or `remote.mark_draft` (valid or not), and read it before retrying, classifying or reporting any failed Primary command of the table below, because it holds the retry and error rules, the REST-mode rule, the ready/draft endpoint paragraph and the REST fallback of every operation.

⟨baseline line 183: **Creating is idempotent.** …⟩

⟨baseline line 185: **Unsynced GitHub writes.** …⟩

⟨baseline line 187: **Reads that gate trust.** …⟩

⟨baseline line 189: `{o}/{r}` is the repository's …⟩

| Operation | Primary |
|-----------|---------|
⟨20 rows: for baseline rows 193–212, `| <Operation cell> | <Primary cell> |`, cells verbatim⟩
```

How to split a cell: split each baseline row on `|` characters that are not preceded by `\`. The first and last pieces are empty. Pieces 1, 2 and 3 are Operation, Primary and REST fallback, each keeping its surrounding spaces. An escaped `\|` stays inside its cell (rows 194, 195, 198 and 205).

Ref, `references/backlog-rest-fallbacks.md`:

```markdown
# Remote operations — REST fallbacks

This file is part of the agentic-backlog skill (`skills/agentic-backlog/SKILL.md`): below, "this skill" means that skill, and "this table" means its [Remote operations](../skills/agentic-backlog/SKILL.md#remote-operations) table of Primary commands together with the REST fallback table at the end of this file, matched by operation name. The loop reads this file when the trigger sentence of that section applies.

## Fallback rules and REST mode

⟨baseline line 177, with every `](#` replaced by `](../skills/agentic-backlog/SKILL.md#`⟩

⟨baseline line 179, same substitution⟩

⟨baseline line 181, same substitution⟩

## REST fallback of each operation

| Operation | REST fallback |
|-----------|---------------|
⟨20 rows: for baseline rows 193–212, `| <Operation cell> | <REST fallback cell> |`, cells verbatim⟩
```

README, a new subsection inserted right before `### Requirements for the loop`, after the blank line that follows "Reserved for later versions: …":

```markdown
### Loop skill layout

The loop's core skill (`skills/agentic-backlog/SKILL.md`) keeps the heading of every section. A moved section keeps a stub with one trigger sentence, and its text lives in a reference file that the loop reads only when the trigger applies. The lint keeps this table, the stubs and the files in step.

| Section | Reference file | When the loop reads it |
|---------|----------------|------------------------|
| Remote operations | `references/backlog-rest-fallbacks.md` | Before the tick's first GitHub call when the project config sets `remote.mode` to a value other than `auto` or sets `remote.mark_ready` or `remote.mark_draft`; before retrying, classifying or reporting a failed Primary command |
```

### 5.2 Lint additions (`scripts/lint_plugin.py`)

```python
from typing import NamedTuple  # added to the existing typing import line

# Remote-operations REST fallbacks moved out of the core (card: odd/P160-context-diet/outcomes/O-01-rest-fallbacks.md).
RM_REF = "references/backlog-rest-fallbacks.md"
LS_REST_FILE = RM_REF   # the file whose rows LS_REMOTE_ROWS must match (with LS_REST)


# --- On-demand contract, check 16 (map: odd/P160-context-diet/map.md, R-2/R-3) ---

OD_PREFIX = "on-demand contract: "
OD_CORE = "skills/agentic-backlog/SKILL.md"
OD_README = "README.md"
OD_README_HEADING = "### Loop skill layout"                                   # exact stripped line
OD_README_HEADER = "| Section | Reference file | When the loop reads it |"   # exact stripped line
OD_REFERENCE = re.compile(r"references/backlog-[a-z0-9-]+\.md")             # fullmatch


class OnDemandSection(NamedTuple):
    """One moved section of the core skill.

    heading:   the stub heading line in OD_CORE, exact stripped text (e.g. "## Remote operations")
    reference: the repo-relative file that holds the moved text
    trigger:   the trigger sentence, verbatim; must appear inside the stub section
               and name "${CLAUDE_PLUGIN_ROOT}/" + reference
    when:      the README layout table's third cell, verbatim
    """
    heading: str
    reference: str
    trigger: str
    when: str


OD_SECTIONS: Tuple[OnDemandSection, ...] = (
    OnDemandSection(
        heading="## Remote operations",
        reference=RM_REF,
        trigger=("Before the tick's first GitHub call (when [Reconstruction](#file-source) needs one, run "
                 "`git fetch` and read the [project config](#project-config) first), read "
                 "`${CLAUDE_PLUGIN_ROOT}/references/backlog-rest-fallbacks.md` if the project config sets "
                 "`remote.mode` to any value other than `auto` or sets `remote.mark_ready` or "
                 "`remote.mark_draft` (valid or not), and read it before retrying, classifying or reporting "
                 "any failed Primary command of the table below, because it holds the retry and error rules, "
                 "the REST-mode rule, the ready/draft endpoint paragraph and the REST fallback of every operation."),
        when=("Before the tick's first GitHub call when the project config sets `remote.mode` to a value "
              "other than `auto` or sets `remote.mark_ready` or `remote.mark_draft`; before retrying, "
              "classifying or reporting a failed Primary command"),
    ),
)


def _od_row(section: OnDemandSection) -> str:
    """The README layout row of `section`: "| <heading minus leading '#'s and one space> | `<reference>` | <when> |"."""


def _od_findings(core: str, readme: str, exists: Callable[[str], bool],
                 sections: Tuple[OnDemandSection, ...] = OD_SECTIONS) -> List[Tuple[str, str]]:
    """Pure core of check 16. Returns (repo-relative file, message) pairs, in
    registry order then README order; [] when clean. Messages (without OD_PREFIX):
      (OD_CORE)   "registry entry '<heading>': reference '<reference>' is not references/backlog-<topic>.md"
      (OD_CORE)   "registry entry '<heading>': trigger does not name '${CLAUDE_PLUGIN_ROOT}/<reference>'"
      (OD_CORE)   "no stub heading '<heading>'"
      (OD_CORE)   "stub '<heading>' has no trigger sentence for '<reference>'"
      (reference) "reference file '<reference>' does not exist"
      (OD_README) "README has no '### Loop skill layout' table"
      (OD_README) "README layout table missing row '<row>'"
      (OD_README) "README layout table has unexpected row '<row>'"
    """


def _selftest_on_demand() -> List[str]:
    """Takes no arguments: runs on a known-good fixture built from OD_SECTIONS, not on the real texts.
    The fixture must give []; each mutant (stub,
    trigger, trigger-outside, reference, row-missing, row-extra, readme-table,
    registry-reference, registry-trigger) must yield its expected message.
    Returns "self-test: <label> not detected" (or "... (<ExceptionName>)") per failure,
    and "self-test: fixture not clean" when the fixture has findings. A faulty real
    tree therefore yields only the real findings, never a self-test line."""


def check_on_demand_contract(root: Path) -> None:
    """Check 16 — on-demand contract: every OD_SECTIONS entry has its stub heading
    and trigger sentence in the core, its reference file, and its README layout row;
    the README table has no other row; self-tested on every run."""


# --- Core-ceiling contract, check 17 (map: R-4) ---

CC_PREFIX = "core-ceiling contract: "
CORE_SKILL = "skills/agentic-backlog/SKILL.md"
CORE_BASELINE_BYTES = 126717   # v1.5.0 size (map A-1); never changes
# Ratchet (map R-4): an outcome may only LOWER this, to the core's new `wc -c`. Never raise it.
CORE_CEILING_BYTES = 0         # placeholder: Step 3 sets the exact post-O-01 byte size


def _core_size(path: Path) -> Optional[int]:
    """UTF-8 byte count of the file (len(path.read_bytes())), or None when unreadable."""


def _ceiling_findings(size: int, ceiling: int = CORE_CEILING_BYTES,
                      baseline: int = CORE_BASELINE_BYTES) -> List[str]:
    """Pure core of check 17. Messages (without CC_PREFIX):
      "<size> bytes, above the ceiling CORE_CEILING_BYTES = <ceiling>"     when size > ceiling
      "CORE_CEILING_BYTES = <ceiling> is above the 1.5.0 size <baseline>"  when ceiling > baseline
    """


def _selftest_core_ceiling() -> List[str]:
    """In a fresh tempfile.TemporaryDirectory(): a file of CORE_CEILING_BYTES + 1
    bytes must give the size finding ("padded"); a file of exactly
    CORE_CEILING_BYTES bytes must not ("at-ceiling"). Returns
    "self-test: <label> not detected" per failure."""


def check_core_ceiling_contract(root: Path) -> None:
    """Check 17 — core-ceiling contract: the core skill is at most
    CORE_CEILING_BYTES bytes, and the ceiling is not above the 1.5.0 size;
    self-tested on every run."""
```

Module docstring, inserted after entry 15:

```text
  16. On-demand contract: for every moved section of the agentic-backlog skill (registry
      OD_SECTIONS), the core keeps the stub heading with the trigger sentence inside it, the
      reference file exists, and README's Loop skill layout table has exactly the registry's rows;
      self-tested on every run.
  17. Core-ceiling contract: skills/agentic-backlog/SKILL.md is at most CORE_CEILING_BYTES bytes
      (a ratchet that outcomes only lower), never above the 1.5.0 size; self-tested on every run.
```

`main()` gains `check_on_demand_contract(root)` and then `check_core_ceiling_contract(root)`, right after `check_backlog_scan_contract(root)`.

### 5.3 Retargeted pins (every assertion kept)

| Assertion | Constant(s) | File read, before | File read, after |
|-----------|-------------|-------------------|------------------|
| `remote.mode` mentioned | `RM_KEY`, `RM_KEY_FILES` | core, template, README | unchanged |
| Template lines | `RM_TEMPLATE_LINES`, `EK_TEMPLATE_LINES` | template | unchanged |
| `remote.mode` config row and its phrases | `RM_ROW`, `RM_ROW_PHRASES` | core | unchanged (core) |
| Intro paragraph present | `RM_INTRO` | core | **Ref** |
| REST-mode rule present, with 44 phrases | `RM_RULE`, `RM_PHRASES` (entries 1, 15, 26, 39 link-rewritten) | core | **Ref** |
| Rule is the next paragraph after the intro | `RM_INTRO`, `RM_RULE` | core | **Ref** |
| Endpoint keys mentioned | `EK_KEYS`, `RM_KEY_FILES` | core, template, README | unchanged |
| README row and bullet prefixes | `EK_README_PREFIXES` | README | unchanged |
| Endpoint config row, phrases, right after `RM_ROW` | `EK_ROW`, `EK_ROW_PHRASES` | core | unchanged (core) |
| Endpoint paragraph present, with 26 phrases | `EK_PARA`, `EK_PHRASES` (entries 1, 25 link-rewritten) | core | **Ref** |
| Endpoint paragraph is the next paragraph after the rule | `RM_RULE`, `EK_PARA` | core | **Ref** |
| Five operation rows with `gh api` | `LS_REMOTE_ROWS`, `LS_REST` | core | core (row present) + **Ref** (row with `gh api`, `LS_REST_FILE`) |
| All other loop-state assertions | `LS_*` | core, workflow-status, README | unchanged |

Rewritten phrase strings:

```python
# RM_PHRASES[0]   (entry 1)
"With `remote.mode: rest` in the [project config](../skills/agentic-backlog/SKILL.md#project-config)"
# RM_PHRASES[14]  (entry 15)
"when [Reconstruction](../skills/agentic-backlog/SKILL.md#file-source) needs one, run `git fetch` and read the project config first"
# RM_PHRASES[25]  (entry 26)
"for the file source it is handled as `gh` not being authenticated under [Git policy](../skills/agentic-backlog/SKILL.md#git-policy--scoped-exception)"
# RM_PHRASES[38]  (entry 39)
"counts as failing past its fallback for [Unsynced GitHub writes](../skills/agentic-backlog/SKILL.md#remote-operations) and [Failure handling](../skills/agentic-backlog/SKILL.md#failure-handling)"
# EK_PHRASES[0]   (entry 1)
"The [project config](../skills/agentic-backlog/SKILL.md#project-config) keys `remote.mark_ready` and `remote.mark_draft`"
# EK_PHRASES[24]  (entry 25)
"a real authentication failure is caught on the next tick (by (c) in `rest` mode, by the [Remote operations](../skills/agentic-backlog/SKILL.md#remote-operations) authentication rule (`gh auth status`) under `auto`)"
```

Messages that change from "skill" to the reference file: the report location becomes `references/backlog-rest-fallbacks.md:<line>`. The message texts stay unchanged. The docstrings of the three checks name the file each assertion reads.

### Defensive contract

```text
OD_SECTIONS (module constant)
  Validates:  each entry by _od_findings at run time: reference fullmatches OD_REFERENCE;
              trigger contains "${CLAUDE_PLUGIN_ROOT}/" + reference
  Fails with: an inconsistent entry → "registry entry '<heading>': …" finding (lint exit 1); never raises
  Invariants: immutable tuple; one entry per moved section; README rows derive from it via _od_row

_od_findings(core, readme, exists, sections)
  Validates:  none — internal, texts read by check_on_demand_contract (unreadable text arrives as "")
  Fails with: never raises; every violation → one (file, message) pair from the list in its docstring
  Invariants: pure apart from calling `exists`; output order is registry order, then README order

_selftest_on_demand()
  Validates:  none — internal, called by check_on_demand_contract only
  Fails with: never raises; a missed mutant → "self-test: <label> not detected"; an exception in a
              case → "self-test: <label> not detected (<ExceptionName>)"; findings on the
              known-good fixture → "self-test: fixture not clean"
  Invariants: writes no file; mutants are in-memory copies of a fixture built from OD_SECTIONS,
              never of the real texts, so a faulty real tree gives no self-test line

check_on_demand_contract(root)
  Validates:  root → an existing directory (guaranteed by main())
  Fails with: never raises; unreadable core or README → "cannot read file (<ExceptionName>)" at that
              file:1 and that text is treated as ""; each finding → report(root / file, 1,
              OD_PREFIX + message); each self-test failure → report(scripts/lint_plugin.py, 1, …)
  Invariants: reads OD_CORE, OD_README and checks existence of each reference only; appends to
              `problems` only; never alters other checks

CORE_CEILING_BYTES / CORE_BASELINE_BYTES (module constants)
  Validates:  CORE_CEILING_BYTES <= CORE_BASELINE_BYTES, checked by _ceiling_findings
  Fails with: ceiling above baseline → "CORE_CEILING_BYTES = <c> is above the 1.5.0 size <b>" (exit 1)
  Invariants: ratchet — an outcome only lowers CORE_CEILING_BYTES; CORE_BASELINE_BYTES never changes

_core_size(path)
  Validates:  none — internal, path built from root
  Fails with: OSError → None; never raises
  Invariants: read-only; counts bytes, not characters or lines

_ceiling_findings(size, ceiling, baseline)
  Validates:  none — internal, size from _core_size (non-negative int)
  Fails with: never raises; returns the messages listed in its docstring
  Invariants: pure; size == ceiling gives no size finding (strict `>`)

_selftest_core_ceiling()
  Validates:  none — internal
  Fails with: never raises; missed case → "self-test: <padded|at-ceiling> not detected"; temporary
              directory unavailable → "self-test: temporary directory unavailable (<ExceptionName>)"
  Invariants: writes only inside a fresh tempfile.TemporaryDirectory(), removed on exit

check_core_ceiling_contract(root)
  Validates:  root → an existing directory (guaranteed by main())
  Fails with: never raises; unreadable core → "cannot read file" at CORE_SKILL:1; each finding →
              report(root / CORE_SKILL, 1, CC_PREFIX + message); self-test failures at
              scripts/lint_plugin.py:1
  Invariants: reads CORE_SKILL only; appends to `problems` only; never alters other checks

check_remote_mode_contract(root)  [retargeted]
  Validates:  root → an existing directory (guaranteed by main())
  Fails with: never raises; RM_REF missing → "file does not exist" at RM_REF:1, unreadable →
              "cannot read file (<ExceptionName>)"; in both cases the intro, rule and next-paragraph
              checks are skipped, as for a missing skill today; all other messages unchanged, located
              in the file of section 5.3
  Invariants: every pre-O-01 assertion still evaluated (section 5.3); appends to `problems` only

check_endpoint_keys_contract(root)  [retargeted]
  Validates:  root → an existing directory (guaranteed by main())
  Fails with: never raises; RM_REF missing or unreadable → same messages with EK_PREFIX, and the
              paragraph checks are skipped; all other messages unchanged
  Invariants: as check_remote_mode_contract

check_loop_state_contract(root)  [retargeted: LS_REMOTE_ROWS loop only]
  Validates:  root → an existing directory (guaranteed by main())
  Fails with: never raises; a row missing from the core → "Remote operations has no '<row>' row"
              at the core:1; LS_REST_FILE missing or unreadable → "file does not exist" at
              LS_REST_FILE:1, and the Ref row loop is skipped; the Ref row message text is unchanged
  Invariants: every other loop-state assertion reads the same file as before
```

The behavioral contract of the moved rules is not changed. The stub sentence and the trigger sentence are the only new loop text. The stub sentence defers to the file ("unless the file named in the next paragraph says otherwise"), so the REST-mode rule's precedence still holds. The trigger fails safe: when in doubt (any failure, any non-`auto` mode, any endpoint key), the loop reads the file.

## 6. Steps

### Step 1 — Move the REST material and retarget its pins

**Goal:** The REST-fallback material lives in Ref, the core has the stub, and lint is green with every pre-existing assertion now read from the right file.

**File(s):** `references/backlog-rest-fallbacks.md` (new), `skills/agentic-backlog/SKILL.md`, `scripts/lint_plugin.py`

**Types/Signatures:**

```python
RM_REF = "references/backlog-rest-fallbacks.md"
LS_REST_FILE = RM_REF
# RM_PHRASES entries 1, 15, 26, 39 and EK_PHRASES entries 1, 25: exactly the strings of section 5.3
def check_remote_mode_contract(root: Path) -> None: ...      # signature unchanged
def check_endpoint_keys_contract(root: Path) -> None: ...    # signature unchanged
def check_loop_state_contract(root: Path) -> None: ...       # signature unchanged
```

**Implementation Notes:**
- Build both files by script from `git show 826f388:skills/agentic-backlog/SKILL.md`, not by retyping. Use the section 5.1 layout, the cell split rule and the J-4 substitution. The stub sentence, the trigger sentence, Ref's title, bridge paragraph and two `##` headings are the only new text. Copy them exactly from section 5.1.
- Baseline lines 177–182 become exactly four lines: stub sentence, blank, trigger sentence, blank. Baseline line 183 follows (AC-5(c)).
- In `check_remote_mode_contract`:
  - Read `RM_REF` after the `RM_KEY_FILES` loop, with the same error handling and `RM_PREFIX`.
  - The `intro`, `rule`, `RM_PHRASES` and next-paragraph lookups use the Ref lines and report at `root / RM_REF`.
  - The `RM_ROW` lookups keep using the core lines.
  - Keep the message texts and the report order.
- In `check_endpoint_keys_contract`, do the same: `rule` and `para` and their phrases and position use Ref; `mode_row` and `row` use the core.
- In `check_loop_state_contract`, only the `for row in LS_REMOTE_ROWS` loop changes: each row must start a line of the core (reported at the core:1), and the Ref row, read from `LS_REST_FILE` (through `_ls_read`), must contain `gh api` (reported there). Everything else is unchanged.
- Update the three docstrings to say which file each assertion reads. Keep their Validates, Fails with and Invariants blocks in the section 5 form.
- Do not touch any other check, and do not add new assertions (J-5).

**Done-when:**
- `python3 -I -B scripts/lint_plugin.py` prints `0 problem(s)`.
- The Verbatim script's checks `ref-paragraphs`, `table-rows`, `core-diff` and `pins-kept` pass.
- Runner rows P1–P7 are `ok`.
- `git diff --stat 826f388 -- evals/` is empty.

### Step 2 — On-demand check 16 and the README layout table

**Goal:** Lint pins the stub, the trigger sentence, the reference file and the README row of every moved section through one registry, and it self-tests that check.

**File(s):** `scripts/lint_plugin.py`, `README.md`

**Types/Signatures:** (full constants, registry values and docstrings in section 5.2)

```python
from typing import NamedTuple
OD_PREFIX = "on-demand contract: "
OD_CORE = "skills/agentic-backlog/SKILL.md"
OD_README = "README.md"
OD_README_HEADING = "### Loop skill layout"
OD_README_HEADER = "| Section | Reference file | When the loop reads it |"
OD_REFERENCE = re.compile(r"references/backlog-[a-z0-9-]+\.md")
class OnDemandSection(NamedTuple):
    heading: str
    reference: str
    trigger: str
    when: str
OD_SECTIONS: Tuple[OnDemandSection, ...]
def _od_row(section: OnDemandSection) -> str: ...
def _od_findings(core: str, readme: str, exists: Callable[[str], bool],
                 sections: Tuple[OnDemandSection, ...] = OD_SECTIONS) -> List[Tuple[str, str]]: ...
def _selftest_on_demand() -> List[str]: ...
def check_on_demand_contract(root: Path) -> None: ...
```

Docstring entry 16: the text in section 5.2.

**Implementation Notes:**
- `OD_SECTIONS[0].trigger` must equal the core's trigger sentence of section 5.1 character for character. `when` must equal the README cell.
- `_od_findings` does the following:
  - It finds the stub heading by an exact stripped-line match outside fences, using the existing `FENCE`/`HEADING` regexes.
  - The section ends at the next heading, outside fences, whose level is ≤ the stub's level.
  - The trigger is searched as a substring of the section's lines.
  - The README table starts at the first line after `OD_README_HEADING` whose strip equals `OD_README_HEADER`. The next line is the separator. Rows are the following lines that start with `|`, up to the first line that does not.
  - Rows are compared as multisets with `_od_row` (strip each line).
  - A missing heading or header gives the "README has no … table" finding, and no row findings.
- `exists` is `lambda rel: (root / rel).is_file()` in the check. In the self-test, the `reference` mutant uses `lambda rel: False`.
- Self-test mutants (J-8) are built from a known-good fixture derived from `OD_SECTIONS`, never from the real texts (the full mutant list is in J-8):
  - `stub`: heading text replaced.
  - `trigger`: the sentence deleted.
  - `trigger-outside`: the sentence deleted and then appended after a new `\n## Zz\n` line.
  - `row-missing`: the row line deleted.
  - `row-extra`: the line `| X | \`references/backlog-x.md\` | never |` inserted after the row.
- README: insert the section 5.1 subsection verbatim before `### Requirements for the loop`.
- Add docstring entry 16. Call the check from `main()` after `check_backlog_scan_contract(root)`.

**Done-when:**
- Lint prints `0 problem(s)`.
- Runner rows T1–T6 are `ok`.
- Temporarily deleting the trigger in a scratch copy shows both the real finding and no self-test failure. This is checked by row T1.

### Step 3 — Core-ceiling check 17 at the post-O-01 size

**Goal:** Lint fails when the core grows past its measured post-O-01 byte size, and it self-tests that check.

**File(s):** `scripts/lint_plugin.py`

**Types/Signatures:** (full docstrings in section 5.2)

```python
CC_PREFIX = "core-ceiling contract: "
CORE_SKILL = "skills/agentic-backlog/SKILL.md"
CORE_BASELINE_BYTES = 126717
CORE_CEILING_BYTES = <measured wc -c of the core>   # ratchet: only lowered by later outcomes
def _core_size(path: Path) -> Optional[int]: ...
def _ceiling_findings(size: int, ceiling: int = CORE_CEILING_BYTES,
                      baseline: int = CORE_BASELINE_BYTES) -> List[str]: ...
def _selftest_core_ceiling() -> List[str]: ...
def check_core_ceiling_contract(root: Path) -> None: ...
```

Docstring entry 17: the text in section 5.2.

**Implementation Notes:**
- Run this step last, after Steps 1–2 are final. Measure `wc -c < skills/agentic-backlog/SKILL.md` and set `CORE_CEILING_BYTES` to exactly that integer. The expected value is ≈ 117–118 KB; use the measured value, not this estimate. Any later edit to the core in this outcome (for example a card change request for the trigger wording) means re-measuring and re-setting the constant.
- `_selftest_core_ceiling` writes `b"x" * (CORE_CEILING_BYTES + 1)` and `b"x" * CORE_CEILING_BYTES` inside a `tempfile.TemporaryDirectory()`, measures each with `_core_size` and passes the size to `_ceiling_findings`.
- Add docstring entry 17. Call the check from `main()` right after `check_on_demand_contract(root)`.

**Done-when:**
- Lint prints `0 problem(s)` and exits 0.
- Runner rows B0, B1 and C1 are `ok`, and the Runner prints `failed: 0` over all rows.
- The Verbatim script prints `verbatim: ok`.
- `git diff --exit-code 826f388 -- evals/` exits 0.
- **Scoped verification:**
  - lint as above;
  - the three eval cases of AC-6 (`backlog-remote-mode-routing` and `backlog-endpoint-keys` with `--runs 3`, `backlog-reconstructs-from-pr-block` with `--runs 1`), every grader passing, with costs recorded.
- The full smoke suite is **deferred to gate** (the loop's quality gate runs it once for the unit).

## 7. Delivery Record

**Delivered:** 2026-12-17   **Baseline:** `826f388`

| Criterion | Test (path › name) | Red evidence | Green evidence |
|-----------|--------------------|--------------|----------------|
| AC-1 | `outcomes/evidence/mut_rest_fallbacks.py` › `B0 baseline`, `B1 ceiling equals size` | B0 ok (regression row); B1 PENDING: `CORE_CEILING_BYTES` did not exist | passed (`CORE_CEILING_BYTES = 117821` = `wc -c` of the core) |
| AC-2 | `outcomes/evidence/mut_rest_fallbacks.py` › `T1`–`T6` | PENDING: registry `OD_SECTIONS` did not exist | passed (6/6) |
| AC-3 | `outcomes/evidence/mut_rest_fallbacks.py` › `C1 core one byte above ceiling` | PENDING: `CORE_CEILING_BYTES` did not exist | passed |
| AC-4 | `outcomes/evidence/mut_rest_fallbacks.py` › `P1`, `P2`, `P3-1`…`P3-44`, `P4-1`…`P4-26`, `P5-1`…`P5-5`, `P6`, `P7`, `P8`, `L1` | P1–P5 PENDING: Ref did not exist; P6/P7 ok (regression rows); P8/L1 added at review | passed (all rows) |
| AC-5 | `outcomes/evidence/verbatim_rest_fallbacks.py` › `ref-paragraphs`, `table-rows`, `core-diff`, `pins-kept` | failed: Ref missing; core line 177 still the baseline paragraph; six phrase constants not link-rewritten | passed (`verbatim: ok`) |
| AC-6 | `evals/backlog-remote-mode-routing/graders/*` (3 runs), `evals/backlog-endpoint-keys/graders/*` (3 runs), `evals/backlog-reconstructs-from-pr-block/graders/*` (1 run) | regression cases (pass on baseline); no red run | passed: 3/3, 3/3, 1/1, every grader; $0.33–$0.37 per run (baseline history $0.31–$0.36); over the NFR-2 threshold, accepted by map D-17 — `outcomes/evidence/eval-green.txt` |

Runner totals: red `rows: 88; ok: 3; failed: 85` (`mut_rest_fallbacks-red.txt`); green `rows: 93; ok: 93; failed: 0` (`mut_rest_fallbacks-green.txt`, includes U1–U3 unreadable-file rows added at the test stage, P8 and L1 added at review; N-* pin-count guards appear only on a pin-count mismatch, so the green run has none).

**Files changed:**
- `references/backlog-rest-fallbacks.md` — new: the retry intro, REST-mode rule, ready/draft endpoint paragraph (links rewritten to the core) and the REST fallback table.
- `skills/agentic-backlog/SKILL.md` — Remote operations becomes the stub sentence, the trigger sentence and a Primary-only table (126,717 → 117,821 bytes).
- `scripts/lint_plugin.py` — remote-mode, endpoint-keys and loop-state pins retargeted with every assertion kept; check 5 validates anchors of relative `.md` links; check 16 (on-demand) and check 17 (core ceiling), both self-tested.
- `README.md` — `### Loop skill layout` table; Lint bullet and Cloud sessions REST-mode pointer updated.
- `CLAUDE.md` — lint bullet clause edits (reference file, checks 16–17, cross-file anchors).
- `odd/P160-context-diet/outcomes/evidence/*` — Runner, Verbatim script and their red/green outputs, eval summary.

**Tests:** 2 acceptance scripts added (93 Runner rows, 4 Verbatim checks), 14 lint self-test cases added (9 on-demand mutants + fixture, 4 core-ceiling cases), 0 updated — scoped command: `python3 -I -B odd/P160-context-diet/outcomes/evidence/mut_rest_fallbacks.py . <scratch>` and `python3 -I -B odd/P160-context-diet/outcomes/evidence/verbatim_rest_fallbacks.py . <scratch>` — result: 93 passed, 0 failed; verbatim ok — lint: `python3 -I -B scripts/lint_plugin.py` — exit 0. Full smoke suite: deferred to gate.
**Review findings:** 3 found, 3 fixed, 0 open — (1) MEDIUM: the core's five loop-state Primary rows lost their pin when the row loop moved to Ref; restored (row P8); (2) LOW: links moved into Ref lost the in-file anchor guard; check 5 now validates cross-file `.md` anchors (row L1); (3) LOW: the check 16 self-test reported false failures on a faulty real tree; mutants now run on a fixture built from `OD_SECTIONS`. Docs contract sweep: one code-side row (card signature of `_selftest_on_demand`), fixed in the card.
**Docs updated:** README.md, CLAUDE.md
**Deviations from card:** (1) J-5: the loop-state row loop also asserts each row in the core (review 3-LS), restoring the baseline pin. (2) J-4: check 5 extended to cross-file anchors (review 5-1). (3) J-8: `_selftest_on_demand()` takes no arguments and mutates a fixture; "baseline not clean" became "fixture not clean" (review 3-1). (4) Test stage added self-test cases and Runner rows N-*, U1–U3. All recorded in the card by change request.
**Learnings:** (a) A-2 holds for this section: with the stub and trigger, the REST-mode and endpoint-key cases passed 6/6 runs and the reconstruction case 1/1, unchanged and within `max_turns`; the graders require text that exists only in Ref. (b) A-6 holds only partly: positional pins could not be retargeted by swapping one constant; each check needed a per-assertion file split, and a pin on a row or link that spans core and reference needs both sides kept (review 3-LS, 5-1). O-02's gate-output and cheap-gate pins should expect the same. (c) Moving in-file links to a reference silently drops anchor checking unless check 5 validates cross-file anchors (now done). (d) The three cases cost $0.31–$0.36 per run before this outcome, already above NFR-2's ~$0.30; after it they cost $0.33–$0.37. (e) The O-01 backlog row's "`remote.mode` is not `gh`" means "not `auto`" (card J-2). (f) Self-tests built from the real tree report false self-test failures when the tree is faulty; build mutants from a fixture.
