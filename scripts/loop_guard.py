#!/usr/bin/env python3
"""Allow-by-default read-only PreToolUse guard (O-01 walking skeleton).

CLI:
  loop_guard.py --status              print the active banner, exit 0
  loop_guard.py                       read one PreToolUse JSON payload on stdin:
                                        valid   -> exit 0, no stdout (allow)
                                        malformed -> exit 2, stderr 'loop_guard: malformed input: <reason>'
No rule blocks yet (O-02..O-05 add them). Never writes state; read-only over the payload.
"""
import json
import sys
from typing import Dict, Optional

GUARD_NAME = "loop_guard"
REQUIRED_TOOLS = ("Bash", "Write", "Edit")          # the wired matcher surface (J-1)

def main() -> int:
    if len(sys.argv) == 2 and sys.argv[1] == "--status":
        print(f"{GUARD_NAME} active; allow-by-default; rules: none")
        return 0
    if len(sys.argv) != 1:
        print(f"{GUARD_NAME}: usage: loop_guard.py [--status]", file=sys.stderr)
        return 2
    payload = sys.stdin.read()
    if not _is_valid_payload(payload):
        print(f"{GUARD_NAME}: malformed input: not a valid PreToolUse JSON object", file=sys.stderr)
        return 2                                   # deny, safe default (DP6)
    return 0                                        # allow, silent

def _is_valid_payload(raw: str) -> bool:
    """True iff raw is a JSON object with a non-empty str 'tool_name' and a dict 'tool_input'."""
    try:
        obj = json.loads(raw)
    except (ValueError, RecursionError):
        return False
    return (isinstance(obj, dict)
            and isinstance(obj.get("tool_name"), str) and len(obj["tool_name"]) > 0
            and isinstance(obj.get("tool_input"), dict))

if __name__ == "__main__":
    sys.exit(main())