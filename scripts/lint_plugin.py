#!/usr/bin/env python3
"""Deterministic lint for the claude-sdd-tools plugin.

Checks, with the standard library only:
  1. .claude-plugin/plugin.json parses and has name + semver version.
  2. Every skills/*/SKILL.md and agents/*.md has YAML frontmatter with the
     required keys (skills: name, description; agents: name, description, model)
     and an agent's `name` matches its file name (a skill's name may differ from
     its folder, e.g. spec-implement is invoked as `implement`).
  3. Agent `tools:` lists only known tool names; `omitClaudeMd` is a boolean.
  4. Every ${CLAUDE_PLUGIN_ROOT}/<path> reference resolves to an existing file.
  5. Every in-file markdown anchor link (#anchor) resolves to a heading in the
     same file (GitHub slug rules), and every relative file link exists.
  6. Result-block contract: each agentic skill has a "## Rules" section with the
     bilingual-safe rule, and its Result block heading is unique in the repo.
  7. Inline-roles contract: the delivery skills, references/inline-roles.md and
     the agentic-backlog loop carry the inline-execution contract (D-9).
  8. Docs contract-sweep contract: the four delivery skills pass docs-agent the
     governing artifact, request the contract sweep and handle code-side rows (O-02).

Exit 0 when clean, 1 when any check fails. Output: one line per problem,
"<file>:<line>: <message>", then a summary line.

Usage: python3 -I scripts/lint_plugin.py [repo root, default: script's parent]
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

KNOWN_TOOLS = {
    "Read", "Write", "Edit", "Glob", "Grep", "Bash", "Agent", "Skill",
    "WebSearch", "WebFetch", "NotebookEdit", "ScheduleWakeup", "TaskCreate",
    "TaskUpdate", "TaskList", "TaskGet", "Monitor",
}
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
PLUGIN_ROOT_REF = re.compile(r"\$\{CLAUDE_PLUGIN_ROOT\}/([A-Za-z0-9_./-]+[A-Za-z0-9_-])")
LINK = re.compile(r"\]\(([^)\s]+)\)")
HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
FENCE = re.compile(r"^\s*(```|~~~)")

problems: list[str] = []


def report(path: Path, line: int, msg: str, root: Path) -> None:
    problems.append(f"{path.relative_to(root)}:{line}: {msg}")


def parse_frontmatter(text: str) -> tuple[dict[str, str], int] | None:
    """Return (flat key -> raw value, end line) for a leading --- block, or None."""
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return None
    fields: dict[str, str] = {}
    for i, raw in enumerate(lines[1:], start=2):
        if raw.strip() == "---":
            return fields, i
        m = re.match(r"^([A-Za-z][\w-]*):\s*(.*)$", raw)
        if m:
            fields[m.group(1)] = m.group(2).strip()
    return None


def slug(heading: str) -> str:
    """GitHub-style anchor slug."""
    h = re.sub(r"`", "", heading.strip().lower())
    h = re.sub(r"[^\w\- ]", "", h)
    return h.replace(" ", "-")


def headings_and_lines(text: str) -> tuple[set[str], list[tuple[int, str]]]:
    """Collect heading slugs (with -1, -2 suffixes for duplicates) outside fences,
    and the non-fenced lines for link scanning."""
    slugs: dict[str, int] = {}
    out: set[str] = set()
    lines: list[tuple[int, str]] = []
    in_fence = False
    for n, line in enumerate(text.split("\n"), start=1):
        if FENCE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        lines.append((n, line))
        m = HEADING.match(line)
        if m:
            s = slug(m.group(2))
            count = slugs.get(s, 0)
            out.add(s if count == 0 else f"{s}-{count}")
            slugs[s] = count + 1
    return out, lines


def check_manifest(root: Path) -> str | None:
    p = root / ".claude-plugin" / "plugin.json"
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        report(p, 1, f"plugin.json unreadable: {e}", root)
        return None
    if not data.get("name"):
        report(p, 1, "plugin.json has no name", root)
    version = data.get("version", "")
    if not SEMVER.match(str(version)):
        report(p, 1, f"plugin.json version is not semver: {version!r}", root)
    return str(version)


def check_frontmatter(root: Path) -> None:
    for skill in sorted((root / "skills").glob("*/SKILL.md")):
        fm = parse_frontmatter(skill.read_text(encoding="utf-8"))
        if fm is None:
            report(skill, 1, "missing or unterminated frontmatter", root)
            continue
        fields, _ = fm
        for key in ("name", "description"):
            if not fields.get(key):
                report(skill, 1, f"frontmatter has no {key}", root)
    for agent in sorted((root / "agents").glob("*.md")):
        fm = parse_frontmatter(agent.read_text(encoding="utf-8"))
        if fm is None:
            report(agent, 1, "missing or unterminated frontmatter", root)
            continue
        fields, _ = fm
        for key in ("name", "description", "model"):
            if not fields.get(key):
                report(agent, 1, f"frontmatter has no {key}", root)
        if fields.get("name") and fields["name"] != agent.stem:
            report(agent, 1, f"name {fields['name']!r} != file {agent.stem!r}", root)
        if "tools" in fields:
            for tool in [t.strip() for t in fields["tools"].strip("[]").split(",") if t.strip()]:
                if tool not in KNOWN_TOOLS and not tool.startswith("mcp__"):
                    report(agent, 1, f"unknown tool in tools: {tool!r}", root)
        if "omitClaudeMd" in fields and fields["omitClaudeMd"] not in ("true", "false"):
            report(agent, 1, f"omitClaudeMd must be true|false, got {fields['omitClaudeMd']!r}", root)


def markdown_files(root: Path) -> list[Path]:
    files = [root / "README.md"]
    for pattern in ("skills/*/SKILL.md", "agents/*.md", "references/*.md", "templates/*.md"):
        files.extend(sorted(root.glob(pattern)))
    return [f for f in files if f.exists()]


def check_refs_and_links(root: Path) -> None:
    for f in markdown_files(root):
        text = f.read_text(encoding="utf-8")
        anchors, lines = headings_and_lines(text)
        for n, line in enumerate(text.split("\n"), start=1):
            for m in PLUGIN_ROOT_REF.finditer(line):
                target = m.group(1).rstrip(".")
                if "<" in target or "*" in target:
                    continue
                if not (root / target).exists():
                    report(f, n, f"${{CLAUDE_PLUGIN_ROOT}}/{target} does not exist", root)
        for n, line in lines:
            # Ignore inline code spans when scanning links.
            scan = re.sub(r"`[^`]*`", "", line)
            for m in LINK.finditer(scan):
                href = m.group(1)
                if href.startswith(("http://", "https://", "mailto:")):
                    continue
                if href.startswith("#"):
                    if href[1:] not in anchors:
                        report(f, n, f"broken anchor {href}", root)
                    continue
                path = href.split("#", 1)[0]
                if path and not (f.parent / path).exists():
                    report(f, n, f"broken relative link {href}", root)


BILINGUAL = "Bilingual-safe"
RESULT_HEADING = re.compile(r"^## (Agentic [A-Za-z ]+ Result|Workflow Status Result)\s*$")


def check_result_contract(root: Path) -> None:
    seen: dict[str, Path] = {}
    for skill in sorted((root / "skills").glob("*/SKILL.md")):
        name = skill.parent.name
        if not (name.startswith("agentic-") or name == "workflow-status"):
            continue
        text = skill.read_text(encoding="utf-8")
        rules_at = text.rfind("\n## Rules")
        if rules_at < 0:
            report(skill, 1, "agentic skill has no '## Rules' section", root)
        elif BILINGUAL.lower() not in text[rules_at:].lower() and "bilingual" not in text[rules_at:].lower():
            report(skill, 1, "Rules section lacks the bilingual-safe Result rule", root)
        for n, line in enumerate(text.split("\n"), start=1):
            m = RESULT_HEADING.match(line)
            if m:
                heading = m.group(1)
                if heading in seen and seen[heading] != skill:
                    report(skill, n, f"Result heading {heading!r} also used by {seen[heading].relative_to(root)}", root)
                seen.setdefault(heading, skill)


# --- Inline-roles contract (spec: specs/inline-delivery-roles/spec.md, D-9) ---

# Delivery skill folder name -> heading of its Result block (inside a fenced block).
INLINE_SKILLS: dict[str, str] = {
    "agentic-implement": "Agentic Implement Result",
    "agentic-odd-deliver": "Agentic ODD Deliver Result",
}
INLINE_REF = "references/inline-roles.md"
INLINE_REF_SECTIONS = ["Trigger", "Deciding the mode", "Roles", "Reporting"]
INLINE_HEADING = "## Inline roles"
EXECUTION_LINE = "- Execution: delegated | inline"          # normalized form
STATUS_PREFIX = "- Status:"                                  # normalized form
STOP_REASON_PREFIX = "- Stop reason:"                        # normalized form
CANONICAL_SENTENCE = (
    "Inline execution alone is not a deviation: it never by itself produces "
    "COMPLETE_WITH_DEVIATIONS, an escalation, or a deviation entry."
)
AGENT_STOP_REASON = "agent tool unavailable — the loop cannot launch quality-gate-agent"
AGENT_STOP_REASON_SHORT = "agent tool unavailable"
ABSENT_DEFAULT = "absent means delegated"                    # compared lower-case
INLINE_PREFIX = "inline contract: "


def normalize(text: str) -> str:
    """Normalize markdown for contract matching: drop backticks and '*',
    turn '\\|' into '|', collapse every whitespace run to one space, strip.

    Validates:  none — internal, input is file text read by the caller
    Fails with: never fails
    Invariants: pure; normalize(normalize(x)) == normalize(x)
    """
    text = text.replace("`", "").replace("*", "").replace("\\|", "|")
    return re.sub(r"\s+", " ", text).strip()


def _section(text: str, heading: str) -> tuple[int, str] | None:
    """Return (1-based line of `heading`, raw text up to the next level-1/2 heading
    outside fences) for the first line whose stripped value equals `heading`
    outside fenced blocks; None when absent.

    Validates:  none — internal, inputs from check_inline_contract
    Fails with: never fails
    Invariants: pure
    """
    start = 0
    body: list[str] = []
    in_fence = False
    for n, line in enumerate(text.split("\n"), start=1):
        fence = bool(FENCE.match(line))
        if start:
            m = HEADING.match(line)
            if not in_fence and not fence and m and len(m.group(1)) <= 2:
                break
            body.append(line)
        elif not in_fence and not fence and line.strip() == heading:
            start = n
        if fence:
            in_fence = not in_fence
    return (start, "\n".join(body)) if start else None


def _check_delivery_skill(root: Path, skill: Path, result_heading: str) -> None:
    """Inline contract of one delivery skill: '## Inline roles' section that
    references references/inline-roles.md; Result block line
    '- **Execution:** delegated | inline' directly after '- **Status:**';
    the canonical not-a-deviation sentence anywhere in the file.

    Validates:  none — internal, called only from check_inline_contract
    Fails with: never raises; a missing file is reported as a problem
    Invariants: only appends to `problems`
    """
    if not skill.exists():
        report(skill, 1, INLINE_PREFIX + "file does not exist", root)
        return
    text = skill.read_text(encoding="utf-8")
    section = _section(text, INLINE_HEADING)
    if section is None:
        report(skill, 1, INLINE_PREFIX + "no '## Inline roles' section", root)
    elif INLINE_REF not in normalize(section[1]):
        report(skill, section[0], INLINE_PREFIX + f"'## Inline roles' does not reference {INLINE_REF}", root)

    lines = text.split("\n")
    heading_at = next((i for i, ln in enumerate(lines) if ln.strip() == f"## {result_heading}"), None)
    if heading_at is None:
        report(skill, 1, INLINE_PREFIX + f"Result block '## {result_heading}' not found", root)
    else:
        exec_at = None
        for i in range(heading_at + 1, len(lines)):
            if FENCE.match(lines[i]):
                break
            if normalize(lines[i]) == EXECUTION_LINE:
                exec_at = i
                break
        if exec_at is None:
            report(skill, heading_at + 1, INLINE_PREFIX + "Result block has no '- **Execution:** delegated | inline' line", root)
        elif not normalize(lines[exec_at - 1]).startswith(STATUS_PREFIX):
            report(skill, exec_at + 1, INLINE_PREFIX + "'- **Execution:**' is not the line right after '- **Status:**'", root)

    if CANONICAL_SENTENCE not in normalize(text):
        report(skill, 1, INLINE_PREFIX + "missing the canonical not-a-deviation sentence", root)


def _check_inline_reference(root: Path) -> None:
    """references/inline-roles.md exists and its level-2 headings (outside
    fences) are exactly INLINE_REF_SECTIONS, in order.

    Validates:  none — internal
    Fails with: never raises; missing file / wrong sections are reported
    Invariants: only appends to `problems`
    """
    ref = root / INLINE_REF
    if not ref.exists():
        report(ref, 1, INLINE_PREFIX + f"{INLINE_REF} does not exist", root)
        return
    found: list[str] = []
    in_fence = False
    for line in ref.read_text(encoding="utf-8").split("\n"):
        if FENCE.match(line):
            in_fence = not in_fence
            continue
        m = HEADING.match(line)
        if not in_fence and m and len(m.group(1)) == 2:
            found.append(m.group(2))
    if found != INLINE_REF_SECTIONS:
        report(
            ref, 1,
            INLINE_PREFIX + f"level-2 sections are {', '.join(found)}; expected {', '.join(INLINE_REF_SECTIONS)}",
            root,
        )


def _check_backlog_inline(root: Path) -> None:
    """skills/agentic-backlog/SKILL.md carries the loop side: AGENT_STOP_REASON
    somewhere in the file; ABSENT_DEFAULT (case-insensitive) somewhere in the
    file; the tick Result's '- **Stop reason:**' line lists AGENT_STOP_REASON_SHORT.

    Validates:  none — internal
    Fails with: never raises; a missing file is reported as a problem
    Invariants: only appends to `problems`
    """
    backlog = root / "skills" / "agentic-backlog" / "SKILL.md"
    if not backlog.exists():
        report(backlog, 1, INLINE_PREFIX + "file does not exist", root)
        return
    text = backlog.read_text(encoding="utf-8")
    flat = normalize(text)
    if AGENT_STOP_REASON not in flat:
        report(backlog, 1, INLINE_PREFIX + f"missing stop reason '{AGENT_STOP_REASON}'", root)
    if ABSENT_DEFAULT not in flat.lower():
        report(backlog, 1, INLINE_PREFIX + f"missing '{ABSENT_DEFAULT}' (default of the Execution field)", root)
    stop_at, stop_line = 1, ""
    for n, line in enumerate(text.split("\n"), start=1):
        if normalize(line).startswith(STOP_REASON_PREFIX):
            stop_at, stop_line = n, normalize(line)
            break
    if AGENT_STOP_REASON_SHORT not in stop_line:
        report(backlog, stop_at, INLINE_PREFIX + f"tick Result 'Stop reason' line does not list '{AGENT_STOP_REASON_SHORT}'", root)


def check_inline_contract(root: Path) -> None:
    """Check 7 — inline-roles contract of the delivery skills and the loop.
    Runs _check_delivery_skill for each INLINE_SKILLS entry,
    _check_inline_reference, and _check_backlog_inline.

    Validates:  root → an existing directory (guaranteed by main())
    Fails with: never raises; every violation becomes one `report(...)` line
    Invariants: additive — reads files only, appends to `problems`, never
                alters the behaviour of checks 1–6
    """
    for name, result_heading in INLINE_SKILLS.items():
        _check_delivery_skill(root, root / "skills" / name / "SKILL.md", result_heading)
    _check_inline_reference(root)
    _check_backlog_inline(root)


# --- Docs contract-sweep contract (outcome map odd/P141-contract, O-02) ---

# Delivery skill folders whose docs-agent launch must pass the governing artifact,
# request the contract sweep and say how code-side rows are handled.
DOCS_SWEEP_SKILLS: tuple[str, ...] = (
    "odd-deliver", "agentic-odd-deliver", "spec-implement", "agentic-implement",
)
# Every token must appear on one normalized, lower-cased line.
DOCS_SWEEP_TOKENS: tuple[str, ...] = (
    "docs-agent", "governing artifact", "references/contract-sweep.md", "code-side",
)
DOCS_SWEEP_PREFIX = "docs-sweep contract: "


def check_docs_sweep_contract(root: Path) -> None:
    """Check 8 — each DOCS_SWEEP_SKILLS skill has one line that names
    docs-agent, the governing artifact, references/contract-sweep.md and
    code-side.

    Validates:  root → an existing directory (guaranteed by main())
    Fails with: never raises; a missing skill file, or a skill with no line
                carrying all DOCS_SWEEP_TOKENS, becomes one report(...) line
    Invariants: additive — reads files only, appends to `problems`, never
                alters the behaviour of checks 1–7
    """
    for name in DOCS_SWEEP_SKILLS:
        path = root / "skills" / name / "SKILL.md"
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            report(path, 1, DOCS_SWEEP_PREFIX + "file does not exist", root)
            continue
        first_docs_agent = 0
        found = False
        for n, line in enumerate(text.split("\n"), start=1):
            norm = normalize(line).lower()
            if not first_docs_agent and "docs-agent" in norm:
                first_docs_agent = n
            if all(tok in norm for tok in DOCS_SWEEP_TOKENS):
                found = True
                break
        if not found:
            report(path, first_docs_agent or 1,
                   DOCS_SWEEP_PREFIX + "no line names docs-agent, the governing artifact, "
                   "references/contract-sweep.md and code-side", root)


def main() -> int:
    root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
    version = check_manifest(root)
    check_frontmatter(root)
    check_refs_and_links(root)
    check_result_contract(root)
    check_inline_contract(root)
    check_docs_sweep_contract(root)
    for p in problems:
        print(p)
    print(f"lint_plugin: {len(problems)} problem(s); plugin version {version or 'unknown'}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
