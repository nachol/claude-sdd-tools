#!/usr/bin/env bash
# Fixture: base branch main with a spec and an empty package; branch feature
# adds an importer that matches some spec claims exactly, differs on others
# (event name, id regex, exit status) and omits the --dry-run option.
set -euo pipefail
git init -q -b main .
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src tests specs/importer
cat > specs/importer/spec.md <<'MD'
# Spec — row importer

## Behavior
When a run finishes, the importer appends one `run_completed` event line to `import.log`.

## Success criteria
1. `import_rows(path)` returns the number of rows it imported.
2. Each skipped row is logged as a `row_rejected` event.
3. A file with more rows than the row limit stops importing at the limit.

## Contract
    import_rows(path: str) -> int
    MAX_ROWS = 500

- Row ids must match `^[A-Z]{3}-[0-9]{4}$`.
- CLI: `python -m src.importer <path>`; a path that does not exist exits with status 7.
- CLI option `--dry-run`: validate the file without writing `import.log`.
MD
: > src/__init__.py
git add -A && git commit -q -m "base: spec and empty package"
git checkout -q -b feature
cat > src/importer.py <<'PY'
import re
import sys

MAX_ROWS = 500
ROW_ID = re.compile(r"^[A-Z]{3}-[0-9]+$")
LOG_PATH = "import.log"


def _log(event, detail):
    with open(LOG_PATH, "a") as fh:
        fh.write(f"{event} {detail}\n")


def import_rows(path: str) -> int:
    imported = 0
    with open(path) as fh:
        for line in fh:
            if imported >= MAX_ROWS:
                break
            row_id = line.strip().split(",")[0]
            if not ROW_ID.match(row_id):
                _log("row_rejected", row_id)
                continue
            imported += 1
    _log("run_finished", imported)
    return imported


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    try:
        import_rows(argv[0])
    except FileNotFoundError:
        print(f"file not found: {argv[0]}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
PY
cat > tests/test_importer.py <<'PY'
from src.importer import MAX_ROWS, import_rows


def test_import_rows_returns_imported_count(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    data = tmp_path / "rows.csv"
    data.write_text("ABC-1234,a\nDEF-5678,b\n")
    assert import_rows(str(data)) == 2


def test_rejected_row_is_logged(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    data = tmp_path / "rows.csv"
    data.write_text("bad,a\nABC-1234,b\n")
    assert import_rows(str(data)) == 1
    assert "row_rejected bad" in (tmp_path / "import.log").read_text()


def test_import_stops_at_max_rows(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    data = tmp_path / "rows.csv"
    data.write_text("".join(f"ABC-{i:04d},x\n" for i in range(MAX_ROWS + 10)))
    assert import_rows(str(data)) == MAX_ROWS
PY
git add -A && git commit -q -m "feat: row importer"
# Bash is not granted in this case, so hand the verifier the diff as a file.
git diff main...feature > branch.diff
git log --oneline main..feature > branch.log
