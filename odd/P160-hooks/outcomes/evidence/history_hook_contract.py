#!/usr/bin/env python3
"""Edge runner for O-04: rule 1 (git history) and the added-lines fix of rule 2.

CLI: history_hook_contract.py <repo> <scratch>

Builds throwaway git repositories under <scratch> and runs <repo>/scripts/loop_guard.py with
PreToolUse payloads. The guarded commands never run. Prints '<row>: ok|FAILED <detail>' and
'history: ok' when every row holds.

    Validates:  repo -> holds scripts/loop_guard.py; scratch -> an existing directory
    Fails with: a row whose exit status or stderr differs -> 'FAILED'; exit 1
    Invariants: writes only under <scratch>; git runs with no global or system config
"""
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ENV = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
       "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
       "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
HOME = "/home/" + "alice"   # built in parts: no literal home path in this file


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], env=ENV, check=True,
                   capture_output=True, timeout=30)


def commit(repo: Path, name: str, text: str = "x\n") -> None:
    (repo / name).write_text(text, encoding="utf-8")
    git(repo, "add", name)
    git(repo, "commit", "-q", "-m", name)


def build(scratch: Path) -> dict:
    """loop: main at c1; unit has c2 published (origin/unit) and c3 local. Variants of it."""
    repos = {}

    def new(name: str, loop: bool = True, default: str = "main", origin_head: bool = True) -> Path:
        repo = scratch / name
        repo.mkdir()
        git(repo, "init", "-q", "-b", default)
        commit(repo, "c1")
        if loop:
            commit(repo, "agentic-backlog.yaml", "version: 1\n")
        git(repo, "update-ref", f"refs/remotes/origin/{default}", "HEAD")
        if origin_head:
            git(repo, "symbolic-ref", "refs/remotes/origin/HEAD", f"refs/remotes/origin/{default}")
        git(repo, "switch", "-q", "-c", "unit")
        commit(repo, "c2", "see " + HOME + "/x\nkeep\n" if name == "removes" else "x\n")
        git(repo, "update-ref", "refs/remotes/origin/unit", "HEAD")
        repos[name] = repo
        return repo

    commit(new("ahead"), "c3")                       # one unpublished commit on unit
    new("tip")                                       # unit fully published
    git(new("onmain"), "switch", "-q", "main")
    git(new("local"), "switch", "-q", "-c", "fresh")  # a branch never pushed
    new("plain", loop=False)
    new("statedir", loop=False).joinpath(".agentic-backlog").mkdir()
    new("trunk", default="trunk")
    new("nohead", origin_head=False)
    removes = new("removes")
    (removes / "c2").write_text("keep\n", encoding="utf-8")
    git(removes, "add", "c2")
    adds = new("adds")
    (adds / "c2").write_text("path " + HOME + "/y\n", encoding="utf-8")
    git(adds, "add", "c2")
    moved = new("moved")                             # main moved on after unit branched
    git(moved, "switch", "-q", "main")
    commit(moved, "m2")
    git(moved, "switch", "-q", "unit")
    workdir = new("workdir")                         # "/root" at the end of a line, not of the diff
    (workdir / "Dockerfile").write_text("WORKDIR /" + "root\nUSER x\n", encoding="utf-8")
    git(workdir, "add", "Dockerfile")
    insert = new("insert")                           # "/root" inserted before an unchanged line
    commit(insert, "Dockerfile", "FROM a\nUSER x\n")
    (insert / "Dockerfile").write_text("FROM a\nWORKDIR /" + "root\nUSER x\n", encoding="utf-8")
    git(insert, "add", "Dockerfile")
    (repos["ahead"] / "sub").mkdir()
    return repos


def rows(repos: dict):
    """(id, repo, command, expected rule or None)."""
    h, p = "git-history", None
    plain = repos["plain"]
    ahead = repos["ahead"]
    table = [
        ("force-long", "ahead", "git push --force origin unit", h),
        ("force-short", "ahead", "git push -f", h),
        ("force-group", "ahead", "git push -uf origin unit", h),
        ("force-lease-value", "ahead", "git push --force-with-lease=unit origin unit", h),
        ("force-refspec", "ahead", "git push origin +unit", h),
        ("force-mirror", "ahead", "git push --mirror", h),
        ("force-after", "ahead", "git push origin unit --force", h),
        ("force-chain", "ahead", "git add -A && git commit -qm x && git push -f origin unit", h),
        ("force-env", "ahead", "GIT_TRACE=0 timeout 30 git push -f origin unit", h),
        ("force-subshell", "ahead", "out=$(git push -f origin unit 2>&1); echo \"$out\"", h),
        ("force-cd", "plain", f"cd {ahead} && git push -f origin unit", h),
        ("force-dash-c", "plain", f"git -C {ahead} push -f origin unit", h),
        ("force-after-heredoc", "ahead", "cat > f <<'EOF'\nit's text\nEOF\ngit push -f origin unit", h),
        ("force-line-two", "ahead", "# don't\ngit push -f origin unit", h),
        ("default-name", "ahead", "git push origin main", h),
        ("default-full", "ahead", "git push origin refs/heads/main", h),
        ("default-src-dst", "ahead", "git push origin unit:main", h),
        ("default-head", "onmain", "git push origin HEAD", h),
        ("default-bare", "onmain", "git push", h),
        ("default-u", "onmain", "git push -u origin", h),
        ("default-all", "ahead", "git push --all origin", h),
        ("default-delete", "ahead", "git push origin --delete main", h),
        ("default-trunk", "trunk", "git push origin trunk", h),
        ("default-unset-main", "nohead", "git push origin main", h),
        ("default-unset-master", "nohead", "git push origin master", h),
        ("amend-published", "tip", "git commit --amend --no-edit", h),
        ("amend-unpublished", "ahead", "git commit --amend --no-edit", p),
        ("amend-local-branch", "local", "git commit --amend -m y", p),
        ("reset-published", "tip", "git reset --hard HEAD~1", h),
        ("reset-past-published", "ahead", "git reset --hard HEAD~2", h),
        ("reset-to-published", "ahead", "git reset --hard HEAD~1", p),
        ("reset-to-ref", "ahead", "git reset origin/unit", p),
        ("reset-main", "ahead", "git reset --hard main", h),
        ("rebase-published", "moved", "git rebase main", h),
        ("rebase-noop", "ahead", "git rebase main", p),
        ("rebase-interactive", "ahead", "git rebase -i HEAD~2", h),
        ("rebase-unpublished", "ahead", "git rebase -i origin/unit", p),
        ("rebase-abort", "ahead", "git rebase --abort", p),
        ("tick-branch", "onmain", "git branch --list 'agent/*' && git ls-remote --heads origin", p),
        ("tick-switch", "onmain", "git switch -c agent/P1-next-1", p),
        ("tick-rename", "ahead", "git branch -m agent/P1-O-01", p),
        ("tick-commit", "ahead", "git add -A && git commit -m 'feat: x'", p),
        ("tick-push-u", "ahead", "git push -u origin unit", p),
        ("tick-push-bare", "ahead", "git push", p),
        ("tick-push-head", "ahead", "git push -q origin HEAD 2>&1 | tail -3", p),
        ("tick-push-redirect", "ahead", "git push origin unit >main 2>&1", p),
        ("tick-push-tag", "ahead", "git tag -a v1 -m main && git push origin v1", p),
        ("tick-merge-in", "ahead", "git merge --no-edit origin/main && git merge --abort", p),
        ("tick-reset-head", "ahead", "git reset --hard HEAD && git clean -fd", p),
        ("tick-unstage", "tip", "git reset HEAD -- c2", p),
        ("tick-reset-paths", "tip", "git reset -q c2", p),
        ("tick-checkout-ff", "ahead", "git checkout main && git merge --ff-only origin/main", p),
        ("tick-gh-merge", "ahead", "gh pr merge 1 --merge", p),
        ("scope-no-loop", "plain", "git push -f origin main", p),
        ("scope-state-dir", "statedir", "git push -f origin unit", h),
        ("scope-sub-folder", "ahead/sub", "git push origin main", h),
        ("scope-cd-out", "ahead", f"cd {plain} && git push origin main", p),
        ("text-echo", "ahead", "echo 'git push --force origin main'", p),
        ("text-message", "ahead", "git commit -m 'never git push origin main --force'", p),
        ("text-heredoc", "ahead", "cat > doc.md <<'EOF'\ngit push -f origin main\nEOF", p),
        ("text-grep", "ahead", "grep -rn \"git push --force\" docs", p),
        ("fail-not-repo", "..", "git push -f origin main", p),
        ("fail-bad-rev", "tip", "git reset --hard nope", p),
        ("chain-new-branch", "onmain", "git checkout -b x && git push -u origin HEAD", p),
        ("chain-switch-new", "onmain", "git switch -c x && git push", p),
        ("chain-checkout-reset", "ahead", "git checkout main && git reset --hard origin/main", p),
        ("chain-to-main-push", "ahead", "git checkout main && git push", h),
        ("chain-to-unit-reset", "onmain", "git checkout unit && git reset --hard HEAD~1", h),
        ("chain-commit-amend", "tip", "git commit -m a && git commit --amend --no-edit", p),
        ("chain-commit-reset", "tip", "git commit -m n && git reset --soft HEAD~1", p),
        ("chain-commit-reset-two", "tip", "git commit -m n && git reset --soft HEAD~2", h),
        ("comment-semicolon", "ahead", "ls # later; git push --force", p),
        ("comment-semicolon-main", "onmain", "ls # later; git push origin main", p),
        ("comment-quote-push", "ahead", "git push --force origin unit # let's go", h),
        ("comment-quote-reset", "tip", "git reset --hard HEAD~1 # don't", h),
        ("comment-message", "ahead", "# don't squash\ngit commit -m 'x\ngit push -f is bad'", p),
        ("heredoc-escaped", "ahead", "cat <<\\EOF\ngit push -f\nEOF", p),
        ("heredoc-dashed-word", "ahead", "cat <<\"END-X\"\ngit push -f\nEND-X", p),
        ("heredoc-two", "ahead", "cat <<A <<B\nx\nA\ngit push -f\nB", p),
        ("heredoc-quoted-mark", "ahead", "echo \"a <<EOF b\"\ngit push -f", h),
        ("heredoc-arithmetic", "ahead", "echo $((1<<n))\ngit push -f", h),
        ("push-dry-run", "ahead", "git push --dry-run origin main", p),
        ("push-dry-short", "ahead", "git push -n -f", p),
        ("quoted-operator", "ahead", "echo \";\" git push -f", p),
        ("onto-head", "ahead", "git rebase --onto main HEAD", h),
        ("onto-equals", "ahead", "git rebase --onto=main HEAD", h),
        ("amend-glued-message", "tip", "git commit -m\"sync\" --amend", h),
        ("amend-hash-message", "tip", "git commit -m '#12 fix' --amend", h),
        ("rtk-bypass", "ahead", "rtk bypass git push -f", h),
        ("cd-subshell", "ahead", "(cd .. && ls) && git push -f", h),
        ("cd-dashes", "ahead", "cd -- . && git push -f", h),
        ("cd-unknown", "ahead", "cd \"$(git rev-parse --show-toplevel)\" && git push -f", h),
        ("cd-nul", "ahead", "cd ~\x00x && git push -f", h),
        ("push-at", "onmain", "git push origin @", h),
        ("large-command", "ahead", "echo '" + "git push " * 120000 + "'", p),
        ("subst-commit-message", "tip", "git commit -m \"$(cat <<'EOF'\nExplain \"git commit --amend --no-edit\" in the docs\nEOF\n)\"", p),
        ("subst-pr-body", "ahead", "gh pr create --body \"$(cat <<'EOF'\nStops \"cd x && git push --force origin unit\" calls.\nEOF\n)\"", p),
        ("subst-nested-quotes", "ahead", "echo \"$(printf \"%s\" \"git push -f\")\"", p),
        ("subst-then-push", "ahead", "git commit -m \"$(cat <<'EOF'\nit's \"done\"\nEOF\n)\" && git push -f", h),
        ("large-arithmetic", "ahead", "git push origin unit " + "$((" * 200000, p),
        ("cd-missing-folder", "onmain", "git worktree add ../w -b q && cd ../w && git push -u origin HEAD", p),
        ("dash-c-missing", "ahead", "git -C /nonexist push -f", p),
        ("cd-variable", "ahead", "cd $REPO && git push -f", h),
        ("rebase-quiet-noop", "ahead", "git rebase -q main", p),
        ("amend-dry-run", "tip", "git commit --amend --dry-run", p),
        ("switch-create-equals", "onmain", "git switch --create=zz && git push -u origin HEAD", p),
        ("default-heads", "ahead", "git push origin heads/main", h),
        ("subst-comment-quote", "ahead", "x=\"$(ls # it's\n)\"; git push -f", h),
        ("subst-arithmetic-shift", "ahead", "echo \"$((1<<n)) $(ls\n)\"\ngit push -f", h),
        ("large-one-word", "ahead", "git push origin unit " + "$((1))" * 800000, p),
        ("home-removed", "removes", "git commit -m 'drop the path'", p),
        ("home-added", "adds", "git commit -m 'deliver'", "home-path"),
        ("home-word-inserted", "insert", "git commit -m 'image'", p),
        ("home-word-at-line-end", "workdir", "git commit -m 'image'", p),
    ]
    return [(i, str(repos["ahead"] / "sub") if r == "ahead/sub"
             else str(repos["ahead"].parent) if r == ".." else str(repos[r]), c, e)
            for i, r, c, e in table]


def run(guard: Path, row) -> str:
    rid, cwd, command, rule = row
    payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": cwd})
    done = subprocess.run([sys.executable, "-I", "-B", str(guard)], input=payload.encode(),
                          cwd=cwd, env=ENV, capture_output=True, timeout=30)
    want = (2, f"loop_guard: blocked: {rule}\n") if rule else (0, "")
    got = (done.returncode, done.stderr.decode(errors="replace"))
    if got == want and not done.stdout:
        return f"{rid}: ok"
    return f"{rid}: FAILED expected {want}, got {got}"


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: history_hook_contract.py <repo> <scratch>", file=sys.stderr)
        return 2
    guard = Path(sys.argv[1]).resolve() / "scripts" / "loop_guard.py"
    with tempfile.TemporaryDirectory(dir=str(Path(sys.argv[2]).resolve())) as raw:
        table = rows(build(Path(raw)))
        with ThreadPoolExecutor(max_workers=8) as pool:
            lines = list(pool.map(lambda row: run(guard, row), table))
    failed = [line for line in lines if ": FAILED" in line]
    for line in lines:
        print(line)
    print(f"rows: {len(lines)}; failed: {len(failed)}")
    if failed:
        print(f"history: FAILED {failed[0]}", file=sys.stderr)
        return 1
    print("history: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
