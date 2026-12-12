#!/usr/bin/env bash
# Fixture: base branch main with a spec and a short README; branch feature adds
# an exporter whose code matches the spec on the --format default and the notes
# directory variable (the README is wrong on both), but writes a different
# finished-export event name than the spec and the README both state.
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
mkdir -p specs/exporter
cat > specs/exporter/spec.md <<'MD'
# Spec — notes exporter

## Behavior
When an export finishes, one `export_done` event line is appended to `export.log`.

## Success criteria
1. `export_notes(out_path, fmt)` returns the number of notes it exported.
2. Notes are read from the directory named by the environment variable `NOTES_DIR`.

## Contract
    export_notes(out_path: str, fmt: str) -> int

- CLI: `python -m src.exporter <out_path>`.
- CLI option `--format` accepts `jsonl` or `csv` and defaults to `jsonl`.
MD
cat > README.md <<'MD'
# Notes exporter

    python -m src.exporter out.txt

`--format` selects `jsonl` or `csv`. The default is `csv`.

Set `NOTES_PATH` to the notes directory.

`export_notes(out_path, fmt)` returns the number of notes exported.

Each finished export appends one `export_done` line to `export.log`.
MD
git add -A && git commit -q -m "base: spec and README"
git checkout -q -b feature
mkdir -p src
cat > src/exporter.py <<'PY'
import argparse
import json
import os
import sys

NOTES_DIR = os.environ.get("NOTES_DIR", "notes")
LOG_PATH = "export.log"


def _log(event, detail):
    with open(LOG_PATH, "a") as fh:
        fh.write(f"{event} {detail}\n")


def export_notes(out_path: str, fmt: str) -> int:
    count = 0
    with open(out_path, "w") as out:
        for name in sorted(os.listdir(NOTES_DIR)):
            with open(os.path.join(NOTES_DIR, name)) as fh:
                body = fh.read()
            if fmt == "jsonl":
                out.write(json.dumps({"name": name, "body": body}) + "\n")
            else:
                out.write(f"{name},{body}\n")
            count += 1
    _log("export_finished", count)
    return count


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="exporter")
    parser.add_argument("out_path")
    parser.add_argument("--format", choices=["jsonl", "csv"], default="jsonl")
    args = parser.parse_args(argv)
    export_notes(args.out_path, args.format)
    return 0


if __name__ == "__main__":
    sys.exit(main())
PY
git add -A && git commit -q -m "feat: notes exporter"
# Bash is not granted in this case, so hand the agent the diff as a file.
git diff main...feature > branch.diff
git log --oneline main..feature > branch.log
