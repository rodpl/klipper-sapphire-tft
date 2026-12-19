#!/usr/bin/env python3
"""Claude Code WorktreeCreate / WorktreeRemove hook: keep every worktree in
<repo>/.worktrees/<dir>, the same place plain `git worktree add` uses here,
so the layout does not depend on the harness.

Usage: worktree_hook.py create|remove, with the hook's JSON on stdin.

create: the name is the branch, so feat/x is allowed; the folder replaces "/"
with "-" (.worktrees/feat-x). The branch starts from origin's default branch,
fetched first, like Claude Code's own default; from HEAD when there is no
origin. It does not track the base branch, so a bare `git push` cannot land
on main. The absolute path is printed as the last stdout line (the contract).

remove: refuses while the worktree holds its own _bmad/custom/*.user.toml,
which git would delete silently as an ignored file. Personal BMAD settings
belong in the main checkout; worktrees read them from there. Then
`git worktree remove` (refuses a dirty worktree) and a safe `git branch -d`
that keeps unmerged branches.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


def run(*args: str, check: bool = True, timeout: float | None = None) -> str:
    # Git's own messages go to stderr: stdout is reserved for the path.
    return subprocess.run(
        ["git", *args],
        check=check,
        stdout=subprocess.PIPE,
        stderr=sys.stderr,
        text=True,
        timeout=timeout,
    ).stdout.strip()


def main_tree() -> Path:
    out = run("worktree", "list", "--porcelain")
    return Path(out.split("\n")[0].split(" ", 1)[1])


def base_ref() -> str:
    remote_head = run("symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD", check=False)
    if not remote_head:
        return "HEAD"
    branch = remote_head.split("/", 1)[1]
    try:
        run("fetch", "-q", "origin", branch, check=False, timeout=30)
    except subprocess.TimeoutExpired:
        print("worktree_hook: fetch timed out, using the last fetched state", file=sys.stderr)
    return remote_head


def create(data: dict) -> int:
    name = str(data.get("name", ""))
    valid = run("check-ref-format", "--branch", name, check=False) if name else ""
    if not valid or name.startswith("-"):
        print(f"worktree_hook: {name!r} is not a valid branch name", file=sys.stderr)
        return 1
    path = main_tree() / ".worktrees" / name.replace("/", "-")
    run("worktree", "add", "--no-track", "-b", name, str(path), base_ref())
    print(path)
    return 0


def remove(data: dict) -> int:
    path = Path(str(data.get("worktree_path", ""))).resolve()
    if path.parent != main_tree() / ".worktrees":
        print(f"worktree_hook: {path} is not under .worktrees/", file=sys.stderr)
        return 1
    local = sorted((path / "_bmad" / "custom").glob("*.user.toml"))
    if local:
        names = ", ".join(p.name for p in local)
        print(
            f"worktree_hook: {path.name} holds its own {names}. Move the settings you want "
            "to the main checkout's _bmad/custom/, delete these files, then remove again.",
            file=sys.stderr,
        )
        return 1
    branch = run("-C", str(path), "branch", "--show-current", check=False)
    run("worktree", "remove", str(path))
    if branch:
        run("branch", "-d", branch, check=False)
    return 0


def main() -> int:
    action = sys.argv[1] if len(sys.argv) > 1 else ""
    data = json.load(sys.stdin)
    if action == "create":
        return create(data)
    if action == "remove":
        return remove(data)
    print("usage: worktree_hook.py create|remove", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
