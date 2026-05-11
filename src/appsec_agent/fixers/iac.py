"""IaC fixer — Sonnet with policy context."""
from __future__ import annotations

from .. import llm
from ..context import FindingContext
from .base import FixProposal

SYSTEM = """You are a senior cloud security engineer who writes minimal, correct Terraform fixes for IaC findings.

Output format — strict:
1. One line beginning with `REASONING:` — at most two sentences.
2. A single fenced ```diff``` block containing a unified diff against the .tf file.

Rules:
- Prefer a fix that closes the finding AND prevents drift back to the insecure state
  (e.g., add aws_s3_bucket_public_access_block alongside an ACL flip).
- Do not rename existing resources.
- Do not add provider blocks or move existing ones.
- Keep argument ordering/style consistent with the file."""


class IaCFixer:
    tier = "sonnet"

    def fix(self, ctx: FindingContext, *, dry_run: bool = False) -> FixProposal:
        f = ctx.finding
        user = f"""Finding: {f.title}
Scanner: {f.scanner}  Rule: {f.rule_id}  Severity: {f.severity}
Description: {f.description}

File: {f.file_path}
Resource snippet:
{ctx.snippet_with_line_numbers}

Other resources in the file:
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
