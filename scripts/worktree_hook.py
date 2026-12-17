#!/usr/bin/env python3
"""Claude Code WorktreeCreate / WorktreeRemove hook: keep every worktree in
<repo>/.worktrees/<name>, the same place plain `git worktree add` uses here,
so the layout does not depend on the harness.

Usage: worktree_hook.py create|remove, with the hook's JSON on stdin.
create: makes branch <name> from HEAD in .worktrees/<name> and prints the
absolute path as the last stdout line (the hook contract). The post-checkout
hook then copies the files named in .worktreeinclude.
remove: `git worktree remove` (refuses a dirty worktree), then a safe
`git branch -d` that keeps unmerged branches.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


def git(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    # Git's own output goes to stderr: stdout is reserved for the path.
    return subprocess.run(["git", *args], check=check, stdout=sys.stderr, text=True)


def main_tree() -> Path:
    out = subprocess.run(
        ["git", "worktree", "list", "--porcelain"], check=True, capture_output=True, text=True
    ).stdout
    return Path(out.split("\n")[0].split(" ", 1)[1])


def create(data: dict) -> int:
    name = str(data.get("name", ""))
    if not NAME.match(name) or ".." in name:
        print(f"worktree_hook: refusing name {name!r}", file=sys.stderr)
        return 1
    path = main_tree() / ".worktrees" / name
    git("worktree", "add", "-b", name, str(path), "HEAD")
    print(path)
    return 0


def remove(data: dict) -> int:
    path = Path(str(data.get("worktree_path", ""))).resolve()
    if path.parent != main_tree() / ".worktrees":
        print(f"worktree_hook: {path} is not under .worktrees/", file=sys.stderr)
        return 1
    branch = subprocess.run(
        ["git", "-C", str(path), "branch", "--show-current"], capture_output=True, text=True
    ).stdout.strip()
    git("worktree", "remove", str(path))
    if branch:
        git("branch", "-d", branch, check=False)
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
