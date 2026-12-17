#!/usr/bin/env python3
"""Verbatim check for card O-02 (P160-context-diet), AC-5 (a)-(d).

Compares the branch with the baseline commit (`git show c60f4f2:<path>`):
  ref-body   Ref lines from `1. **Result block validation.**` to the end equal baseline
             lines 503-670 (link substitution J-4), baseline 523-531 replaced by the one
             pointer line of card section 5.1 (J-2); Ref ends with one newline
  ref-head   Ref lines before that are the title, blank, bridge paragraph and blank
  core-diff  core = baseline with baseline 502-671 replaced by: blank, trigger sentence,
             blank, lead-in, blank, baseline 523-531 minus their first 6 spaces, blank
  pins-kept  23 lint pin constants equal the baseline constants entry for entry

usage: python3 -I -B verbatim_quality_gate.py <repo> <scratch dir>
"""
import importlib.util
import subprocess
import sys
import tempfile
from pathlib import Path

if len(sys.argv) != 3:
    sys.exit("usage: verbatim_quality_gate.py <repo> <scratch-dir>")
REPO = Path(sys.argv[1]).resolve()
TMP = Path(sys.argv[2]).resolve()
TMP.mkdir(parents=True, exist_ok=True)

BASE = "c60f4f2"
CORE = "skills/agentic-backlog/SKILL.md"
REF = "references/backlog-quality-gate.md"
LINT = "scripts/lint_plugin.py"
OLD_LINK, NEW_LINK = "](#", "](../skills/agentic-backlog/SKILL.md#"
SELF_LINK = "](#quality-gate)"
FIRST_MOVED = "1. **Result block validation.**"

# Section 5.1 of the card: the only new text.
TITLE = "# Quality gate"
BRIDGE = ("This file is part of the agentic-backlog skill (`skills/agentic-backlog/SKILL.md`) and holds the "
          "steps of its [Quality gate](../skills/agentic-backlog/SKILL.md#quality-gate) section. That section "
          "keeps the gate's opening paragraph (when the gate runs, stopping at the first failure, and the "
          "`inflight` stages `gate-build` and `gate-qga`) and the rule on masked or narrowed gate commands, "
          "which tick start also applies. The loop reads this file when the trigger sentence of that section "
          "applies.")
POINTER = ("      - **Gate commands must not be masked or narrowed.** This rule stays in the "
           "[Quality gate](../skills/agentic-backlog/SKILL.md#quality-gate) section of the skill, because tick "
           "start step 3 applies it on every tick: apply it from there, including its **Inside the gate** fact.")
TRIGGER = ("Before running any step of this gate, read `${CLAUDE_PLUGIN_ROOT}/references/backlog-quality-gate.md`: "
           "on a committed delivery stage (Steps 1b, 2 and 3), on every re-gate (after a fix pass under "
           "[Failure handling](#failure-handling), a merge-in of the default branch or a red CI in Step 1), when "
           "a `gate-build`, `gate-qga` or `push-pr` stage is relaunched, before handing a gate failure to a fix pass, and at "
           "tick start step 3 when the project config on `origin/<default>` leaves `commands.build`, "
           "`commands.lint` or `commands.test` unset, because it holds the detection of those commands and the "
           "gate's steps in order: step 1, Result block validation; step 2, the up-to-date, fresh build, lint "
           "and full test suite (verifier integrity, `pre_gate`, gate logs and summary, test summary, suite "
           "reuse, pre-flight and the fix-pass handoff); step 3, `quality-gate-agent`; step 4, PR CI.")
LEAD_IN = ("Tick start step 3 applies the following rule of gate step 2.2 to the gate commands on every tick, "
           "so it stays in this file:")

PIN_NAMES = ("TEST_SUMMARY_REASONS", "TS_ANCHORS", "GO_SECTION", "GO_SECTION_END", "GO_CAPTURE_LINE",
             "GO_SENTENCES", "GO_FILE_ANCHORS", "GO_HANDOFF_ANCHORS", "GO_HANDOFF_RETIRED", "CG_REUSE_BLOCK",
             "CG_PREFLIGHT_BLOCK", "CG_LINES", "CG_ANCHORS", "SV_BACKLOG_PINS", "ABSENT_DEFAULT",
             "AGENT_STOP_REASON", "AN_STEP3_START", "AN_STEP4_START", "AN_STEP3_PIN", "AN_PR_LINE", "AN_PR_PIN",
             "BA_NAME", "BA_LOOP_PINS")


def git_show(path: str) -> str:
    return subprocess.run(["git", "show", f"{BASE}:{path}"], cwd=REPO, capture_output=True, text=True,
                          check=True, encoding="utf-8").stdout


def read(rel: str):
    try:
        return (REPO / rel).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def substitute(line: str) -> str:
    """J-4: every `](#` becomes `](../skills/agentic-backlog/SKILL.md#`, except the self links."""
    return line.replace(OLD_LINK, NEW_LINK).replace(NEW_LINK + "quality-gate)", SELF_LINK)


base_core = git_show(CORE).split("\n")            # baseline line n is base_core[n - 1]
assert base_core[502].startswith(FIRST_MOVED) and base_core[669].startswith("4. **PR CI.**"), \
    "baseline layout changed"
assert base_core[522].startswith("      - **Gate commands must not be masked or narrowed.**"), "baseline layout changed"
core_text, ref_text = read(CORE), read(REF)
core = core_text.split("\n") if core_text is not None else []
ref = ref_text.split("\n") if ref_text is not None else None


def first_difference(have, want):
    for i, (a, b) in enumerate(zip(have, want)):
        if a != b:
            return f"first difference at line {i + 1}: have {a[:70]!r}, want {b[:70]!r}"
    return f"{len(have)} lines, expected {len(want)}"


def ref_start():
    return next((i for i, ln in enumerate(ref) if ln.startswith(FIRST_MOVED)), None)


def check_ref_body():
    if ref is None:
        return False, f"Ref '{REF}' does not exist"
    start = ref_start()
    if start is None:
        return False, f"Ref has no line starting '{FIRST_MOVED}'"
    moved = [substitute(ln) for ln in base_core[502:522]] + [POINTER] + [substitute(ln) for ln in base_core[531:670]]
    want = moved + [""]                               # one newline after the line from baseline 670
    have = ref[start:]
    if have == want:
        return True, f"Ref body equals baseline 503-670 ({len(moved)} lines, pointer line for 523-531)"
    return False, first_difference(have, want)


def check_ref_head():
    if ref is None:
        return False, f"Ref '{REF}' does not exist"
    start = ref_start()
    if start is None:
        return False, f"Ref has no line starting '{FIRST_MOVED}'"
    want = [TITLE, "", BRIDGE, ""]
    if ref[:start] == want:
        return True, "Ref head is the title, the bridge paragraph and their blank lines"
    return False, first_difference(ref[:start], want)


def dedent(line: str) -> str:
    if line == "":
        return ""
    assert line.startswith(" " * 6), f"baseline line does not start with 6 spaces: {line[:40]!r}"
    return line[6:]


def check_core_diff():
    if core_text is None:
        return False, f"core '{CORE}' is unreadable"
    expected = (base_core[:501] + ["", TRIGGER, "", LEAD_IN, ""] + [dedent(ln) for ln in base_core[522:531]]
                + [""] + base_core[671:])
    if core == expected:
        return True, f"core equals the baseline with only the stub change ({len(core)} lines)"
    return False, first_difference(core, expected)


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def as_value(v):
    return list(v) if isinstance(v, (list, tuple)) else v


def check_pins_kept():
    with tempfile.TemporaryDirectory(prefix="verbatim-", dir=TMP) as d:
        old_path = Path(d) / "lint_baseline.py"
        old_path.write_text(git_show(LINT), encoding="utf-8")
        old = load(old_path, "lint_baseline")
        new = load(REPO / LINT, "lint_branch")
    bad = []
    for name in PIN_NAMES:
        if not hasattr(old, name):
            bad.append(f"{name}: not a baseline constant")
            continue
        want, have = as_value(getattr(old, name)), as_value(getattr(new, name, None))
        if have == want:
            continue
        if isinstance(want, list) and isinstance(have, list):
            if len(have) != len(want):
                bad.append(f"{name}: {len(have)} entries, baseline has {len(want)}")
            else:
                bad.append(f"{name}: entries {[i + 1 for i, (a, b) in enumerate(zip(have, want)) if a != b]} "
                           "differ from the baseline")
        else:
            bad.append(f"{name}: differs from the baseline")
    return (not bad), ("; ".join(bad) or f"{len(PIN_NAMES)} constants equal the baseline entry for entry")


def scrub(text: str) -> str:
    return text.replace(str(REPO), "<repo>").replace(str(TMP), "<scratch>")


def main() -> int:
    ok = True
    for name, fn in (("ref-body", check_ref_body), ("ref-head", check_ref_head),
                     ("core-diff", check_core_diff), ("pins-kept", check_pins_kept)):
        try:
            good, detail = fn()
        except Exception as error:
            good, detail = False, f"{type(error).__name__}: {error}"
        ok = ok and good
        print(scrub(f"{name}: {'ok' if good else 'FAILED'} \u2014 {detail}"))
    print("verbatim: ok" if ok else "verbatim: FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
