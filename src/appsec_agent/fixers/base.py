from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from ..context import FindingContext


@dataclass
class FixProposal:
    finding_id: str
    finding_type: str
    file_path: str
    diff: str
    reasoning: str
    tier: str
    model: str
    usd_cost: float
    deterministic: bool = False
    raw_llm_output: str = ""
    extras: dict = field(default_factory=dict)


class Fixer(Protocol):
    tier: str  # "haiku" | "sonnet" | "opus" | "deterministic"

    def fix(self, ctx: FindingContext, *, dry_run: bool = False) -> FixProposal: ...
