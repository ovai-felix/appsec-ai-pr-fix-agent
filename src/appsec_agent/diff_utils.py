"""Diff helpers — generate a unified diff between two strings (Phase 2 use)
and apply a unified diff to a working tree (Phase 3 use)."""
from __future__ import annotations

import difflib
import re
from pathlib import Path


def make_unified_diff(old: str, new: str, rel_path: str) -> str:
    return "".join(
        difflib.unified_diff(
            old.splitlines(keepends=True),
            new.splitlines(keepends=True),
            fromfile=f"a/{rel_path}",
            tofile=f"b/{rel_path}",
        )
    )


_HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def apply_unified_diff(diff_text: str, repo_root: Path) -> list[Path]:
    """Apply a unified diff (single or multi-file) to files under repo_root.

    A small, dependency-free implementation. It does NOT handle every edge case
    of `patch(1)` — it's good enough for the small diffs we generate here.

    Returns the list of paths modified.
    """
    if not diff_text.strip():
        return []

    files_changed: list[Path] = []
    lines = diff_text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.startswith("--- "):
            i += 1
            continue
        old_header = line
        if i + 1 >= len(lines) or not lines[i + 1].startswith("+++ "):
            raise ValueError(f"Malformed diff near line {i}: missing +++ after {old_header}")
        new_header = lines[i + 1]
        rel_path = _strip_prefix(new_header[4:].strip())
        target = (repo_root / rel_path).resolve()
        if not target.exists():
            raise FileNotFoundError(f"Target file does not exist: {target}")
        original = target.read_text().splitlines()

        i += 2
        new_lines: list[str] = []
        cursor = 0  # index into `original`
        while i < len(lines) and lines[i].startswith("@@"):
            m = _HUNK.match(lines[i])
            if not m:
                raise ValueError(f"Bad hunk header: {lines[i]!r}")
            old_start = int(m.group(1))
            # copy unchanged lines from the cursor up to the hunk start
            new_lines.extend(original[cursor : old_start - 1])
            cursor = old_start - 1
            i += 1
            while i < len(lines) and not lines[i].startswith(("@@", "--- ")):
                hl = lines[i]
                if hl.startswith("-"):
                    cursor += 1
                elif hl.startswith("+"):
                    new_lines.append(hl[1:])
                elif hl.startswith(" "):
                    if cursor < len(original):
                        new_lines.append(original[cursor])
                        cursor += 1
                # blank line in the diff body — treat as context space line
                elif hl == "":
                    if cursor < len(original):
                        new_lines.append(original[cursor])
                        cursor += 1
                i += 1
        # tail
        new_lines.extend(original[cursor:])
        target.write_text("\n".join(new_lines) + ("\n" if not new_lines or new_lines[-1] != "" else ""))
        files_changed.append(target)
    return files_changed


def _strip_prefix(p: str) -> str:
    if p.startswith(("a/", "b/")):
        return p[2:]
    return p
