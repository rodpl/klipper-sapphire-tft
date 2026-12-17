#!/usr/bin/env python3
"""Stop private data from reaching this public repository.

Checks every tracked file (default) or the staged versions of staged files
(--staged, used by the pre-commit hook) for:

- generic patterns: personal home paths, e-mail addresses, private IPv4
  addresses, mDNS host names (*.local), MAC addresses;
- JPEG files that still carry EXIF metadata (camera, GPS);
- words from a private denylist kept outside the repository, one per line,
  case-insensitive: $KST_DENYLIST or ~/.config/klipper-sapphire-tft/denylist.txt.
  CI has no denylist; the list itself would leak what it protects.

A line that is a false positive can be kept by adding the marker
"privacy-allow" to it. Only the standard library is used.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

ALLOW_MARKER = "privacy-allow"

# Third-party content: only the private denylist applies there.
VENDORED_PREFIXES = ("_bmad/", ".agents/", ".claude/skills/")

# This file describes the patterns and would match itself.
SELF = "scripts/check_privacy.py"

GENERIC_HOME_USERS = {"pi", "user", "username", "runner", "klipper", "mks", "biqu", "orangepi"}
ALLOWED_EMAIL_SUFFIXES = (
    "@anthropic.com",
    "@users.noreply.github.com",
    "@example.com",
    "@example.org",
    "@example.net",
)

PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("home path", re.compile(r"(?:/Users|/home)/([A-Za-z0-9._-]+)")),
    ("e-mail", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    (
        "private IPv4",
        re.compile(r"\b(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b"),
    ),
    # Not followed by more name characters: settings.local.json is a file name.
    ("mDNS host", re.compile(r"\b[A-Za-z0-9-]+\.local(?![\w.-])")),
    ("MAC address", re.compile(r"\b(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\b")),
]


def git(*args: str) -> bytes:
    return subprocess.run(["git", *args], check=True, capture_output=True).stdout


def list_files(staged: bool) -> list[str]:
    if staged:
        out = git("diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z")
    else:
        out = git("ls-files", "-z")
    return [p for p in out.decode().split("\0") if p]


def read(path: str, staged: bool) -> bytes:
    if staged:
        return git("show", f":{path}")
    return Path(path).read_bytes()


def load_denylist() -> list[str]:
    path = Path(
        os.environ.get("KST_DENYLIST")
        or Path.home() / ".config" / "klipper-sapphire-tft" / "denylist.txt"
    )
    if not path.is_file():
        return []
    words = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            words.append(line.lower())
    return words


def generic_hit(name: str, match: re.Match[str]) -> bool:
    text = match.group(0)
    if name == "home path":
        return match.group(1).lower() not in GENERIC_HOME_USERS
    if name == "e-mail":
        return not text.lower().endswith(ALLOWED_EMAIL_SUFFIXES)
    return True


def has_exif(data: bytes) -> bool:
    # JPEG APP1 segment with an Exif header, searched in the first 64 KiB.
    return data[:2] == b"\xff\xd8" and b"Exif\x00\x00" in data[:65536]


def check_file(path: str, data: bytes, denylist: list[str]) -> list[str]:
    problems: list[str] = []
    if path.lower().endswith((".jpg", ".jpeg")) and has_exif(data):
        problems.append(f"{path}: JPEG carries EXIF metadata, strip it (e.g. exiftool -all=)")
    if b"\0" in data[:8192]:
        return problems  # other binary files: nothing to read
    text = data.decode("utf-8", errors="replace")
    generic = path != SELF and not path.startswith(VENDORED_PREFIXES)
    for lineno, line in enumerate(text.splitlines(), 1):
        if ALLOW_MARKER in line:
            continue
        if generic:
            for name, pattern in PATTERNS:
                for match in pattern.finditer(line):
                    if generic_hit(name, match):
                        problems.append(f"{path}:{lineno}: {name}: {match.group(0)}")
        lowered = line.lower()
        for word in denylist:
            if word in lowered:
                # Do not echo the word: CI logs and terminals may be shared.
                problems.append(f"{path}:{lineno}: denylist word")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--staged", action="store_true", help="check staged content only")
    args = parser.parse_args()

    os.chdir(git("rev-parse", "--show-toplevel").decode().strip())
    denylist = load_denylist()
    problems: list[str] = []
    for path in list_files(args.staged):
        try:
            data = read(path, args.staged)
        except (OSError, subprocess.CalledProcessError):
            continue  # deleted in the work tree, a submodule, etc.
        problems.extend(check_file(path, data, denylist))

    for problem in problems:
        print(problem, file=sys.stderr)
    if problems:
        print(
            f"\n{len(problems)} possible private data finding(s). "
            f"Remove them, or mark a false positive with '{ALLOW_MARKER}'.",
            file=sys.stderr,
        )
        return 1
    source = "denylist + generic patterns" if denylist else "generic patterns (no denylist)"
    print(f"privacy check passed: {source}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
