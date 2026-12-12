# claude-sdd-tools — working on this repository

This repository is a Claude Code plugin made of markdown: skills (`skills/*/SKILL.md`), agents (`agents/*.md`), shared references (`references/`), templates (`templates/`) and the README. There is no application code and no build.

## How to test a change

- **Lint (deterministic, free):** `python3 -I scripts/lint_plugin.py` — frontmatter, agent `tools`/`omitClaudeMd`, `${CLAUDE_PLUGIN_ROOT}` paths, in-file anchors and relative links, the Result-block contract of agentic skills, and the inline-roles contract of the delivery skills and the backlog loop (`references/inline-roles.md`, the `## Inline roles` section and the `Execution` Result line), and the docs contract-sweep contract (each of the four delivery skills has one line that names `docs-agent`, the governing artifact, `references/contract-sweep.md` and `code-side`), and the event-log contract (check 9: `scripts/agentic_events.py schema` = the table and vocabularies of `references/event-log.md` = the status and stage lists of `skills/agentic-backlog/SKILL.md`; `event:` markers; helper self-tests run in a temporary directory), and the test-summary contract (check 10: `test_summary` in `skills/agentic-backlog/SKILL.md`, `templates/agentic-backlog.yaml` and `README.md`; the skill carries every fixed reason string of `scripts/agentic_test_summary.py` and the SC-4 anchors; helper self-tests run in a temporary directory). Must exit 0.
- **Evals (real Claude runs, cost money):** `claude plugin eval . --tag smoke --ablation none --runs 1 --trust-plugin --no-publish --scaffold`. Cases live in `evals/<case>/` as `prompt.md` (frontmatter: `description`, `tags`, `runs`, `max_turns`, `allowed_tools`) + `graders/*.md` (`type: regex | tool_used | file_exists | llm`), with an optional `case.yaml` whose `context.scaffold_script` builds a fixture repository (`git init`, files, branches) in the run's empty workspace. Reference: https://code.claude.com/docs/en/plugin-evals.
- **Acceptance tests for a change = new or updated eval cases.** A behaviour change in a skill or agent is covered by a case that fails before the change and passes after it. Tag a case `smoke` only if it is cheap (≤ ~$0.30, `runs: 1`) and needs no Bash.
- **Prefer deterministic graders** (`regex`, `tool_used`, `file_exists`). Use `llm` graders only when no pattern can express the check — the default judge is a small model and has rejected correct answers here.
- **No Bash in smoke cases.** On the maintainer's machine the eval Bash sandbox cannot start, so cases that need Bash (e.g. a full `agentic-backlog` tick) must be tagged `needs-bash` and are not part of the gate. Likewise, cases that need Write/Edit in `allowed_tools` are tagged `needs-write` (never `smoke`) and are run by hand (e.g. with `--allow-tools Write Edit`). Give agents pre-computed files (e.g. `git diff` output written by the scaffold) instead.

## Conventions

- All repository content is in English.
- Agentic skills read their interactive skill as the source of truth and end with a parseable Result block whose field names and enum values are always English.
- Bump `.claude-plugin/plugin.json` `version` (semver) once per release; releases are tagged `vX.Y.Z` on `main`.
- Never commit `docs/` (design notes) or `evals/results/`.
