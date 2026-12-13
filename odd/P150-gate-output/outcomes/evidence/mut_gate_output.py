#!/usr/bin/env python3
"""Mutant runner for card O-01 section 5.2 (incl. deviation E-1 rows).

Each mutant is applied to a fresh copy C of the working tree and run as
`python3 -I -B C/scripts/lint_plugin.py C`; the expected substrings must appear.
"""
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(sys.argv[1]).resolve()  # usage: python3 -I -B mut_e1.py <repo> <scratch dir>
TMP = Path(sys.argv[2]).resolve()
PY = shutil.which("python3") or sys.executable
PY = os.path.realpath(PY) if False else PY

spec = importlib.util.spec_from_file_location("lintmod", REPO / "scripts/lint_plugin.py")
lint = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lint)
SENTENCES = list(lint.GO_SENTENCES)
CAPLINE = lint.GO_CAPTURE_LINE
SECTION, SECTION_END = lint.GO_SECTION, lint.GO_SECTION_END
ANCHOR = lint.GO_FILE_ANCHORS[0]

SKILL = "skills/agentic-backlog/SKILL.md"
LINT = "scripts/lint_plugin.py"
HELPER = "scripts/agentic_gate_summary.py"
PFX = "gate-output contract: "


def build_template() -> Path:
    t = Path(tempfile.mkdtemp(prefix="mut-tpl-", dir=TMP))
    files = subprocess.run(["git", "ls-files"], cwd=REPO, capture_output=True, text=True, check=True).stdout.split("\n")
    files = [f for f in files if f] + [HELPER]
    for f in files:
        src = REPO / f
        if not src.is_file():
            continue
        dst = t / f
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    return t


def rep(path: str, old: str, new: str, count: int = 1):
    def f(c: Path):
        p = c / path
        text = p.read_text(encoding="utf-8")
        assert text.count(old) >= 1, f"anchor missing in {path}: {old!r}"
        p.write_text(text.replace(old, new, count) if count else text.replace(old, new), encoding="utf-8")
    return f


def delete_file(path: str):
    return lambda c: (c / path).unlink()


def span_bounds(lines):
    start = next(i for i, ln in enumerate(lines) if SECTION in ln)
    end = next((i for i in range(start + 1, len(lines)) if SECTION_END in lines[i]), len(lines))
    return start, end


def drop_in_span(sentence: str, move_outside: bool = False):
    def f(c: Path):
        p = c / SKILL
        lines = p.read_text(encoding="utf-8").split("\n")
        start, end = span_bounds(lines)
        hit = False
        for i in range(start, end):
            if sentence in lines[i]:
                lines[i] = lines[i].replace(sentence, "")
                hit = True
        assert hit, f"sentence not in span: {sentence!r}"
        if move_outside:
            lines.append("moved: " + sentence)
        p.write_text("\n".join(lines), encoding="utf-8")
    return f


def delete_line_containing(path: str, needle: str):
    def f(c: Path):
        p = c / path
        lines = p.read_text(encoding="utf-8").split("\n")
        keep = [ln for ln in lines if needle not in ln]
        assert len(keep) < len(lines), f"line missing: {needle!r}"
        p.write_text("\n".join(keep), encoding="utf-8")
    return f


def chain(*fs):
    def f(c: Path):
        for g in fs:
            g(c)
    return f


def move_block_after_test_summary(c: Path):
    p = c / SKILL
    lines = p.read_text(encoding="utf-8").split("\n")
    start = next(i for i, ln in enumerate(lines) if SECTION in ln)
    end = next(i for i in range(start + 1, len(lines)) if SECTION_END in lines[i])
    block = lines[start:end]
    rest = lines[:start] + lines[end:]
    ts = next(i for i, ln in enumerate(rest) if SECTION_END in ln)
    heading = next(i for i in range(ts + 1, len(rest)) if rest[i].startswith(("## ", "### ")))
    p.write_text("\n".join(rest[:heading] + block + rest[heading:]), encoding="utf-8")


# rows: (name, mutate_fn, [expected substrings], extra run options)
ROWS = []


def row(name, fn, *expected, env=None):
    ROWS.append((name, fn, list(expected), env))


row("baseline (no mutation)", lambda c: None, "lint_plugin: 0 problem(s)")
row("helper missing", delete_file(HELPER), PFX + "scripts/agentic_gate_summary.py does not exist")
row("skill missing", delete_file(SKILL), SKILL + ":1: " + PFX + "file does not exist")
row("section missing", rep(SKILL, SECTION, "Gate logs and summary.", 0), PFX + "missing section")
for i, s in enumerate(SENTENCES):
    row(f"sentence {i + 1:02d}/15", drop_in_span(s, move_outside=(i == 4)), PFX + f"missing sentence '{s}'")
row("mkdir sentence", drop_in_span(lint.GO_MKDIR_SENTENCE),
    PFX + "missing sentence 'Before the first command of step 2.3 or 2.4, run `mkdir -p .agentic-backlog/gate`.'")
row("mkdir exec", rep(LINT, 'GO_MKDIR_CMD = "mkdir -p .agentic-backlog/gate"', 'GO_MKDIR_CMD = "mkdir -p .agentic-backlog"'),
    "capture self-test C-exit0: status 1, expected 0", PFX + "missing sentence 'Before the first command")
row("capture line (no 2>&1)", rep(SKILL, CAPLINE, CAPLINE.replace(" 2>&1", "")), PFX + "missing capture line")
row("capture line (|| true)", rep(SKILL, CAPLINE, CAPLINE + " || true"), PFX + "missing capture line")
row("block moved after Test summary", move_block_after_test_summary, PFX + "section not before")
row("file anchor", delete_line_containing(SKILL, ANCHOR), PFX + "missing anchor")
row("capture exec, stderr", rep(LINT, "<name>.log 2>&1'", "<name>.log'"), "capture self-test C-exit0: log")
row("capture exec, status", rep(LINT, "<name>.log 2>&1'", "<name>.log 2>&1; true'"),
    "capture self-test C-exit3: status 0, expected 3")
row("bash missing", lambda c: None, "capture self-test: bash not found", env={"PATH": "/nonexistent"})
row("failure bound", rep(HELPER, "MAX_FAILURES = 10", "MAX_FAILURES = 11"), "self-test G-bounds:")
row("tail bound", rep(HELPER, "TAIL_LINES = 10", "TAIL_LINES = 11"), "self-test G-bounds:")
row("tail condition (exit==0 prints tail)", rep(HELPER, "if exit_code != 0:", "if True:"), "self-test G-pass:")
row("tail when no match", rep(HELPER, "if exit_code != 0:", "if exit_code != 0 and matched > 0:"), "self-test G-tail-only:")
row("truncation (TEXT_MAX=201)", rep(HELPER, "TEXT_MAX = 200", "TEXT_MAX = 201"), "self-test G-truncate:")
row("file truncation", rep(HELPER, 'to_ascii(found.group("file"))[:TEXT_MAX]', 'to_ascii(found.group("file"))'),
    "self-test G-truncate-file:")
row("truncation (summary cut)", rep(HELPER, "to_ascii(log_path))]", "to_ascii(log_path))[:200]]"), "self-test G-long-path:")
row("window", rep(HELPER, "window = text[:MATCH_WINDOW]", "window = text"), "self-test G-window:")
row("regex", rep(HELPER, r"\.[A-Za-z][A-Za-z0-9]*)", r"\.[A-Za-z0-9]+)"), "self-test G-noise:")
row("normalization (no to_ascii)",
    rep(HELPER, 'if __name__ == "__main__":', 'def to_ascii(text):\n    return text\n\n\nif __name__ == "__main__":'),
    "self-test G-normalize:")
row("normalization (no ANSI removal)", rep(HELPER, 'ANSI_CSI.sub("", text)', "text"), "self-test G-normalize:")
row("name charset", rep(HELPER, 'NAME_RE = re.compile(r"[A-Za-z0-9_.-]{1,40}")', 'NAME_RE = re.compile(r".{0,41}")'),
    "self-test E-name-space:")
row("exit-code check (plain int)",
    rep(HELPER, "if not EXIT_CODE_RE.fullmatch(args.exit_code) or int(args.exit_code) > 255:", "if False:"),
    "self-test E-exit-256:", "self-test E-exit-plus:")
row("io error",
    rep(HELPER, '        sys.stderr.write("io error: {}\\n".format(error))\n        return EXIT_IO',
        '        sys.stdout.write("".join(l + "\\n" for l in summarize(args.name, args.log, exit_code, [])))\n        return EXIT_OK'),
    "self-test E-io-missing:")
row("never writes",
    rep(HELPER, '    sys.stdout.write("".join(line + "\\n" for line in lines))\n    return EXIT_OK',
        '    sys.stdout.write("".join(line + "\\n" for line in lines))\n    open(args.log + ".seen", "w").write("x")\n    return EXIT_OK'),
    "self-test W-no-writes:")
row("empty log", rep(HELPER, '    lines = ["gate summary: {}', '    total = total or 1\n    lines = ["gate summary: {}'),
    "self-test G-empty:")
row("name upper bound", rep(HELPER, 'NAME_RE = re.compile(r"[A-Za-z0-9_.-]{1,40}")', 'NAME_RE = re.compile(r"[A-Za-z0-9_.-]{1,39}")'),
    "self-test G-name-max:")
row("required --log", rep(HELPER, '"--log", required=True', '"--log", default="/dev/null"'), "self-test E-no-log:")
row("required subcommand", rep(HELPER, "sub.required = True", "pass"), "self-test E-no-sub:")
row("exit-code digits (E-1)", rep(HELPER, 'EXIT_CODE_RE = re.compile(r"[0-9]{1,3}")', 'EXIT_CODE_RE = re.compile(r"[0-9]{1,4}")'),
    "self-test E-exit-4digit:")
row("exit-code upper bound (E-1)", rep(HELPER, "> 255", "> 254"), "self-test G-exit-255:")
row("required --name (E-1)", rep(HELPER, '"--name", required=True', '"--name", default="unit"'), "self-test E-no-name:")
row("required --exit-code (E-1)", rep(HELPER, '"--exit-code", required=True', '"--exit-code", default="0"'),
    "self-test E-no-exit:")
row("unknown option (E-1)", rep(HELPER, "args = parser.parse_args(argv)", "args, _ = parser.parse_known_args(argv)"),
    "self-test E-opt-unknown:")
row("helper stderr on success",
    rep(HELPER, '    sys.stdout.write("".join(line + "\\n" for line in lines))\n    return EXIT_OK',
        '    sys.stdout.write("".join(line + "\\n" for line in lines))\n    sys.stderr.write("note\\n")\n    return EXIT_OK'),
    "self-test G-pass: stderr 'note', expected empty")
row("io error message prefix", rep(HELPER, '"io error: {}\\n"', '"IO error: {}\\n"'),
    "self-test E-io-missing: stderr", "expected prefix 'io error: '")
row("helper timeout", rep(LINT, "EVENT_HELPER_TIMEOUT_S = 30", "EVENT_HELPER_TIMEOUT_S = 1e-06"),
    "self-test G-pass: exit -1, expected 0")
row("mkdir status", rep(LINT, 'GO_MKDIR_CMD = "mkdir -p .agentic-backlog/gate"', 'GO_MKDIR_CMD = "mkdir -p /proc/x/y"'),
    "capture self-test C-exit0: mkdir status 1")
row("capture stdout", rep(LINT, "GO_CAPTURE_LINE = 'bash", "GO_CAPTURE_LINE = 'echo x; bash"),
    "capture self-test C-exit0: stdout b'x\\n', expected empty")
row("capture log missing", rep(LINT, 'f"T1-{name}.log"', 'f"T1-{name}.txt"'), "capture self-test C-exit0: log missing")
row("capture timeout", rep(LINT, "GO_CAPTURE_TIMEOUT_S = 30", "GO_CAPTURE_TIMEOUT_S = 1e-06"),
    "capture self-test C-exit0: exception Command", "timed out after 1e-06 seconds")


# --- O-02 handoff rows (card O-02 section 5.2, AC-4). Pending until the skill text carries the anchors:
# on the base text the anchor rows cannot show a change (the anchor is already missing).
def delete_first(path: str, needle: str):
    def f(c: Path):
        p = c / path
        text = p.read_text(encoding="utf-8")
        assert needle in text, f"anchor missing in {path}: {needle!r}"
        p.write_text(text.replace(needle, "", 1), encoding="utf-8")
    return f


def append_line(path: str, line: str):
    def f(c: Path):
        p = c / path
        text = p.read_text(encoding="utf-8")
        p.write_text(text + ("" if text.endswith("\n") else "\n") + line + "\n", encoding="utf-8")
    return f


for i, a in enumerate(lint.GO_HANDOFF_ANCHORS):
    row(f"handoff anchor {i + 1}/6", delete_first(SKILL, a), PFX + f"missing handoff anchor '{a}'")
HANDOFF_RETIRED_LINES = (
    "   Fail on any non-zero exit, and keep the failing output (trimmed) for the fix pass.",
    "the fix pass receives the `check` line plus the last 50 lines of the captured log.",
    "Give it the failure output or gate report as the step to fix.",
)
for i, (r, line) in enumerate(zip(lint.GO_HANDOFF_RETIRED, HANDOFF_RETIRED_LINES)):
    row(f"handoff retired {i + 1}/3", append_line(SKILL, line), PFX + f"retired handoff wording '{r}'")


def run_row(args):
    tpl, (name, fn, expected, env) = args
    c = Path(tempfile.mkdtemp(prefix="mut-c-", dir=TMP))
    try:
        shutil.copytree(tpl, c, dirs_exist_ok=True)
        try:
            fn(c)
        except Exception as error:  # mutation could not be applied
            return name, False, [f"MUTATION FAILED: {error}"], ""
        run_env = dict(os.environ)
        if env:
            run_env.update(env)
        proc = subprocess.run([PY, "-I", "-B", str(c / "scripts/lint_plugin.py"), str(c)],
                              capture_output=True, text=True, env=run_env, timeout=300)
        out = proc.stdout
        missing = [e for e in expected if e not in out]
        return name, not missing, missing, out.strip().split("\n")[-1]
    finally:
        shutil.rmtree(c, ignore_errors=True)


def main() -> int:
    tpl = build_template()
    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(run_row, [(tpl, r) for r in ROWS]))
    finally:
        shutil.rmtree(tpl, ignore_errors=True)
    bad = 0
    for name, ok, missing, last in results:
        print(f"{'KILLED' if ok else 'SURVIVED'}  {name}  [{last}]")
        if not ok:
            bad += 1
            for m in missing:
                print(f"    missing: {m}")
    print(f"rows: {len(results)}; ok: {len(results) - bad}; failed: {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
