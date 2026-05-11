"""Context Builder — extracts the snippet, neighbors, and a tiny dependency hint
for the LLM. Kept deliberately small: real Cortex Cloud would do call-graph,
runtime alert join, etc. — out of scope for the prototype."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .finding import Finding

WINDOW_LINES = 25


@dataclass
class FindingContext:
    finding: Finding
    file_path: Path
    file_text: str
    snippet: str
    snippet_with_line_numbers: str
    neighbors: str  # nearby symbols / imports — cheap heuristic


def build_context(finding: Finding, repo_root: Path) -> FindingContext:
    file_path = (repo_root / finding.file_path).resolve()
    if not file_path.exists():
        raise FileNotFoundError(
            f"Finding {finding.finding_id} references missing file {file_path}"
        )

    text = file_path.read_text()
    lines = text.splitlines()
    start = max(0, finding.start_line - 1)
    end = min(len(lines), finding.end_line)
    snippet = "\n".join(lines[start:end])

    win_start = max(0, start - WINDOW_LINES)
    win_end = min(len(lines), end + WINDOW_LINES)
    numbered = []
    for i in range(win_start, win_end):
        marker = ">" if start <= i < end else " "
        numbered.append(f"{marker} {i + 1:5d}  {lines[i]}")
    snippet_with_line_numbers = "\n".join(numbered)

    neighbors = _neighbors(lines, finding.file_path)

    return FindingContext(
        finding=finding,
        file_path=file_path,
        file_text=text,
        snippet=snippet,
        snippet_with_line_numbers=snippet_with_line_numbers,
        neighbors=neighbors,
    )


def _neighbors(lines: list[str], rel_path: str) -> str:
    """Cheap heuristic: top imports + first 5 def/resource lines."""
    if rel_path.endswith(".py"):
        prefixes = ("import ", "from ", "def ", "class ")
    elif rel_path.endswith(".tf"):
        prefixes = ("resource ", "variable ", "module ", "provider ", "data ")
    else:
        prefixes = ("import ", "require ", "from ")
    picked: list[str] = []
    for line in lines:
        if any(line.lstrip().startswith(p) for p in prefixes):
            picked.append(line.rstrip())
        if len(picked) >= 12:
            break
    return "\n".join(picked)
