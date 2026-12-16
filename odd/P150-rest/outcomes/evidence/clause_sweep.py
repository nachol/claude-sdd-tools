#!/usr/bin/env python3
"""Clause-deletion sweep for card O-01 (P150-rest) section 5.2.

Splits the REST-mode rule line (after `**REST mode.** `) into clauses at each sentence end
(`. ` followed by a capital letter or `(`) and at each `; `, deletes each clause in turn on a
scratch copy and runs the lint. Every deletion must produce a `remote-mode contract: ` line,
except the clause listed as deliberately unpinned.

usage: python3 -I -B clause_sweep.py <repo> <scratch dir>
"""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

if len(sys.argv) != 3:
    sys.exit("usage: clause_sweep.py <repo> <scratch-dir>")
REPO = Path(sys.argv[1]).resolve()
TMP = Path(sys.argv[2]).resolve()
TMP.mkdir(parents=True, exist_ok=True)
PY = shutil.which("python3") or sys.executable
SKILL, RULE, PFX = "skills/agentic-backlog/SKILL.md", "**REST mode.** ", "remote-mode contract: "
UNPINNED = "This mirrors the buckets of `gh pr checks`"
TIMEOUT = 300

tpl = Path(tempfile.mkdtemp(prefix="sweep-", dir=TMP))
try:
    files = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=REPO,
                           capture_output=True, text=True, check=True).stdout.split("\0")
    for f in files:
        src = REPO / f
        if not f or "__pycache__" in f or not src.is_file() or src.resolve().is_relative_to(TMP):
            continue
        (tpl / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, tpl / f)
    lines = (tpl / SKILL).read_text(encoding="utf-8").split("\n")
    idx = [i for i, ln in enumerate(lines) if ln.startswith(RULE.strip())]
    assert len(idx) == 1, f"expected one rule line, found {len(idx)}"
    line = lines[idx[0]]
    body = line[len(RULE):]
    # split after sentence ends (". " + capital or "(") and after "; "
    parts = re.split(r"(?<=\. )(?=[A-Z(])|(?<=; )", body)
    assert "".join(parts) == body
    caught = 0
    unpinned = []
    for n, part in enumerate(parts, 1):
        mutated = list(lines)
        mutated[idx[0]] = RULE + "".join(parts[:n - 1] + parts[n:])
        (tpl / SKILL).write_text("\n".join(mutated), encoding="utf-8")
        try:
            out = subprocess.run([PY, "-I", "-B", str(tpl / "scripts/lint_plugin.py"), str(tpl)],
                                 capture_output=True, text=True, timeout=TIMEOUT).stdout
        except subprocess.TimeoutExpired:
            print(f"TIMEOUT  clause {n}/{len(parts)}: {part.strip()[:90]}")
            continue
        hit = [ln for ln in out.split("\n") if PFX in ln]
        if hit:
            caught += 1
            print(f"CAUGHT    clause {n:02d}/{len(parts)}: {part.strip()[:90]}")
            print(f"            {hit[0].strip()[:150]}")
        else:
            unpinned.append(part.strip())
            print(f"UNPINNED  clause {n:02d}/{len(parts)}: {part.strip()[:90]}")
    print(f"clauses: {len(parts)}; caught: {caught}; not caught: {len(unpinned)}")
    expected = [u for u in unpinned if u.startswith(UNPINNED)]
    print(f"deliberately unpinned (expected): {len(expected)}; unexpected not caught: {len(unpinned) - len(expected)}")
finally:
    shutil.rmtree(tpl, ignore_errors=True)
