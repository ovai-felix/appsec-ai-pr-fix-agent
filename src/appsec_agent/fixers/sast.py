"""SAST fixer — Sonnet by default, Opus for high-complexity (taint flows etc.)."""
from __future__ import annotations

from .. import llm
from ..context import FindingContext
from .base import FixProposal

SYSTEM = """You are a senior application security engineer who writes minimal, correct fixes for SAST findings.

Output format — strict:
1. One line beginning with `REASONING:` — at most two sentences explaining what was wrong and how the fix addresses it.
2. A single fenced ```diff``` block containing a unified diff against the file.

Rules:
- Touch only what the finding requires. No incidental cleanup.
- Use parameterized APIs (cursor.execute(query, params), prepared statements) for SQL injection.
- Preserve the existing behavior on non-malicious inputs.
- Do not add new dependencies unless strictly needed.
- The diff must use exact `--- a/<path>` and `+++ b/<path>` headers and include sufficient context lines."""


class SASTFixer:
    tier = "sonnet"

    def __init__(self, tier: str = "sonnet") -> None:
        self.tier = tier

    def fix(self, ctx: FindingContext, *, dry_run: bool = False) -> FixProposal:
        f = ctx.finding
        user = f"""Finding: {f.title}
Scanner: {f.scanner}  Rule: {f.rule_id}  CWE: {f.cwe}  Severity: {f.severity}
Description: {f.description}

File: {f.file_path}  (lines {f.start_line}-{f.end_line})

Surrounding code (the `>` marker shows the offending lines):
{ctx.snippet_with_line_numbers}

Module-level neighbors (imports + top-level defs):
{ctx.neighbors}

Produce REASONING + a unified diff that fixes ONLY this finding."""

        result = llm.call(
            self.tier, SYSTEM, user, finding_id=f.finding_id, dry_run=dry_run
        )
        return FixProposal(
            finding_id=f.finding_id,
            finding_type=f.finding_type,
            file_path=f.file_path,
            diff=result.diff,
            reasoning=result.reasoning,
            tier=result.tier,
            model=result.model,
            usd_cost=result.usd_cost,
            raw_llm_output=result.text,
        )
