# Usage log — measured time limits

Both limits of the spec, measured on 2026-12-26 with Python 3.14.

| Limit | Measured | How |
|---|---|---|
| `sync` reads 200 MB of JSONL in 15 s or less | 1.5 s | One `sync` over a synthetic transcript of 204,962,174 bytes (112,000 assistant rows, one run). The line's input tokens equal the sum over all rows |
| `self-test` alone in 5 s or less | 0.28 s | `python3 -I -B scripts/agentic_usage.py self-test`, 63 cases |
