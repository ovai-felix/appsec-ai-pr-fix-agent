"""Finding schema — narrow on purpose. Real Cortex Cloud has more fields; this is enough."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class Finding:
    finding_id: str
    scanner: str
    rule_id: str
    finding_type: str  # sast | iac | secret | sca
    severity: str
    title: str
    description: str
    file_path: str
    start_line: int
    end_line: int
    code_snippet: str = ""
    cwe: str = ""
    commit_sha: str = "HEAD"
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_json_path(cls, path: Path) -> "Finding":
        data = json.loads(path.read_text())
        return cls(
            finding_id=data["finding_id"],
            scanner=data["scanner"],
            rule_id=data["rule_id"],
            finding_type=data["finding_type"],
            severity=data["severity"],
            title=data["title"],
            description=data["description"],
            file_path=data["file_path"],
            start_line=int(data["start_line"]),
            end_line=int(data["end_line"]),
            code_snippet=data.get("code_snippet", ""),
            cwe=data.get("cwe", ""),
            commit_sha=data.get("commit_sha", "HEAD"),
            metadata=data.get("metadata", {}) or {},
        )
