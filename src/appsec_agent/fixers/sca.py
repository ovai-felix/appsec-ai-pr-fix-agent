"""SCA fixer — deterministic version pin bump + Haiku breaking-change explainer.

The actual fix is mechanical (text replace in requirements.txt). The Haiku call
is just to write a 1-2 sentence "what to test after upgrading" note for the PR
description. That's the slot Haiku belongs in: cheap, narrow, summary work."""
from __future__ import annotations

import re

from .. import llm
from ..context import FindingContext
from ..diff_utils import make_unified_diff
from .base import FixProposal

SYSTEM = """You are a release-notes summarizer. Given a package, current version, and target version,
write ONE line beginning with `REASONING:` that says whether the upgrade has known breaking changes
for typical use, and what to test after upgrade. Be conservative — say so if you don't know."""


class SCAFixer:
    tier = "haiku"

    def fix(self, ctx: FindingContext, *, dry_run: bool = False) -> FixProposal:
        f = ctx.finding
        package = f.metadata.get("package", "")
        current = f.metadata.get("current_version", "")
        target = f.metadata.get("fixed_version", "")
        ecosystem = f.metadata.get("ecosystem", "pip")

        new_text, changed = _bump_version(ctx.file_text, package, current, target, ecosystem)
        if not changed:
            return FixProposal(
                finding_id=f.finding_id,
                finding_type=f.finding_type,
                file_path=f.file_path,
                diff="",
                reasoning=f"Could not locate {package}=={current} pin to bump.",
                tier="deterministic",
                model="rule:sca-bump@v1",
                usd_cost=0.0,
                deterministic=True,
            )

        diff = make_unified_diff(ctx.file_text, new_text, f.file_path)

        # LLM is only summarizing — Haiku tier.
        user = (
            f"Package: {package}\nEcosystem: {ecosystem}\n"
            f"Upgrade: {current} → {target}\n"
            f"Vulnerability: {f.title}\n{f.description}"
        )
        result = llm.call(
            self.tier, SYSTEM, user, finding_id=f.finding_id, dry_run=dry_run
        )

        return FixProposal(
            finding_id=f.finding_id,
            finding_type=f.finding_type,
            file_path=f.file_path,
            diff=diff,
            reasoning=result.reasoning or f"Bumped {package} {current} → {target}.",
            tier="haiku+rule",
            model=f"rule:sca-bump@v1 + {result.model}",
            usd_cost=result.usd_cost,
            deterministic=False,
            raw_llm_output=result.text,
            extras={"package": package, "current": current, "target": target},
        )


def _bump_version(
    text: str, package: str, current: str, target: str, ecosystem: str
) -> tuple[str, bool]:
    if ecosystem == "pip":
        # Match `package==current` (case-insensitive on package name).
        pattern = re.compile(
            rf"^({re.escape(package)})\s*==\s*{re.escape(current)}\s*$",
            re.IGNORECASE | re.MULTILINE,
        )
        new_text, n = pattern.subn(rf"\1=={target}", text)
        return new_text, n > 0
    return text, False
