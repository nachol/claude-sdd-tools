# O-11 — The pilot's runs can be diagnosed, and the workflow arm finds its base

**Map:** `../map.md` · **Depends on:** O-02 · **Size:** XS

## Acceptance criteria

- **AC-1:** `run --keep-run-folder` leaves the run folder, with `stream.jsonl` and `workspace/`, and prints `bench: run folder kept: <path>` on stderr, once per run.
- **AC-2 (failure path):** with the flag, a session that fails or times out leaves its folder too.
- **AC-3:** without the flag, the run folder is removed, as before.
- **AC-4:** no result file, batch record or report holds the kept path.
- **AC-5:** the workspace of an arm with `entry` has no remote, and `refs/remotes/origin/main` and `refs/remotes/origin/HEAD` point at the start commit. An arm without `entry` has neither.

## Contract

- A kept folder is private: the stream and the workspace are what the session wrote, and the folder can hold hidden tests. The harness never deletes it; the person does.
- Out of scope: the plugin's own behaviour in a repository without `origin`.
