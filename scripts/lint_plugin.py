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


def main() -> int:
    root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
    version = check_manifest(root)
    check_frontmatter(root)
    check_refs_and_links(root)
    check_result_contract(root)
    for p in problems:
        print(p)
    print(f"lint_plugin: {len(problems)} problem(s); plugin version {version or 'unknown'}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
