"""LLM Router — the prototype's PM thesis in code.

`route()` answers ONE question: given a finding, which fixer (and which model tier)
should handle it? This is the function that gets the slide in the interview."""
from __future__ import annotations

from .context import FindingContext
from .fixers import Fixer, IaCFixer, SASTFixer, SCAFixer, SecretFixer

# Heuristics that escalate a SAST finding from Sonnet → Opus.
# Real product would learn this from the per-team accept/reject signal.
_OPUS_SAST_KEYWORDS = (
    "taint", "auth bypass", "deserialization", "ssrf", "race condition",
    "use after free", "memory corruption",
)


def route(ctx: FindingContext) -> Fixer:
    f = ctx.finding
    ftype = f.finding_type.lower()

    if ftype == "secret":
        return SecretFixer()

    if ftype == "sca":
        return SCAFixer()

    if ftype == "iac":
        return IaCFixer()

    if ftype == "sast":
        text = (f.title + " " + f.description).lower()
        if any(k in text for k in _OPUS_SAST_KEYWORDS) or f.severity.lower() == "critical":
            return SASTFixer(tier="opus")
        return SASTFixer(tier="sonnet")

    raise ValueError(f"No fixer registered for finding_type={f.finding_type!r}")
