#!/usr/bin/env python3
"""Copy the gitignored files named in .worktreeinclude from the main checkout
into the current worktree. Run by .githooks/post-checkout after
`git worktree add`; safe to run by hand. Existing files are never overwritten.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path


def git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout


def main() -> int:
    here = Path(git(Path.cwd(), "rev-parse", "--show-toplevel").strip())
    # The first entry of the porcelain list is always the main worktree.
    main_tree = Path(git(here, "worktree", "list", "--porcelain").split("\n")[0].split(" ", 1)[1])
    include = main_tree / ".worktreeinclude"
    if here == main_tree or not include.is_file():
        return 0

    def untracked(*exclude: str) -> set[str]:
        out = git(main_tree, "ls-files", "--others", "--ignored", "-z", *exclude)
        return {p for p in out.split("\0") if p}

    # Matches .worktreeinclude AND is gitignored, with git's own pattern rules.
    wanted = untracked(f"--exclude-from={include}") & untracked("--exclude-standard")
    for rel in sorted(wanted):
        target = here / rel
        if target.exists():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(main_tree / rel, target)
        print(f"worktree-include: copied {rel}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
