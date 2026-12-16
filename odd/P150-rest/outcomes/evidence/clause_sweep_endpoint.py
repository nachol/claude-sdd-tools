#!/usr/bin/env python3
"""Clause-deletion sweep for card O-02 (P150-rest) section 5.2: the ready/draft endpoint paragraph.

Splits the ready/draft endpoint paragraph line (after `**Ready/draft endpoint.** `) into clauses at
each sentence end (`. ` followed by a capital letter or `(`) and at each `; `, deletes each clause in
turn on a scratch copy and runs the lint. Every deletion must produce an `endpoint-keys contract: `
line; no clause is deliberately unpinned. Exit status 1 if any clause is not caught or any lint run
timed out (a TIMEOUT counts as a failure).

usage: python3 -I -B clause_sweep_endpoint.py <repo> <scratch dir>
"""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

if len(sys.argv) != 3:
    sys.exit("usage: clause_sweep_endpoint.py <repo> <scratch-dir>")
REPO = Path(sys.argv[1]).resolve()
TMP = Path(sys.argv[2]).resolve()
TMP.mkdir(parents=True, exist_ok=True)
PY = shutil.which("python3") or sys.executable
SKILL, PARA, PFX = "skills/agentic-backlog/SKILL.md", "**Ready/draft endpoint.** ", "endpoint-keys contract: "
TIMEOUT = 300


def main() -> int:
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
        idx = [i for i, ln in enumerate(lines) if ln.startswith(PARA.strip())]
        assert len(idx) == 1, f"expected one paragraph line, found {len(idx)}"
        body = lines[idx[0]][len(PARA):]
        # split after sentence ends (". " + capital or "(") and after "; "
        parts = re.split(r"(?<=\. )(?=[A-Z(])|(?<=; )", body)
        assert "".join(parts) == body
        caught = timeouts = 0
        missed = []
        for n, part in enumerate(parts, 1):
            mutated = list(lines)
            mutated[idx[0]] = PARA + "".join(parts[:n - 1] + parts[n:])
            (tpl / SKILL).write_text("\n".join(mutated), encoding="utf-8")
            try:
                out = subprocess.run([PY, "-I", "-B", str(tpl / "scripts/lint_plugin.py"), str(tpl)],
                                     capture_output=True, text=True, timeout=TIMEOUT).stdout
            except subprocess.TimeoutExpired:
                timeouts += 1
                print(f"TIMEOUT   clause {n:02d}/{len(parts)}: {part.strip()[:90]}")
                continue
            hit = [ln for ln in out.split("\n") if PFX in ln]
            if hit:
                caught += 1
                print(f"CAUGHT    clause {n:02d}/{len(parts)}: {part.strip()[:90]}")
                print(f"            {hit[0].strip()[:150]}")
            else:
                missed.append(part.strip())
                print(f"MISSED    clause {n:02d}/{len(parts)}: {part.strip()[:90]}")
        print(f"clauses: {len(parts)}; caught: {caught}; not caught: {len(missed)}; timeouts: {timeouts}")
        return 1 if missed or timeouts else 0
    finally:
        shutil.rmtree(tpl, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
