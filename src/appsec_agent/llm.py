"""Anthropic SDK wrapper with --dry-run canned-response fallback.

The dry-run path is what makes the demo robust: no API key, no network, still
runs end-to-end against the four fixtures.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

# Pricing in USD per 1M tokens. Round numbers — used for the portfolio table,
# not for billing. Update when Anthropic ships new tiers.
PRICING = {
    "haiku":  {"in": 1.0,  "out": 5.0},
    "sonnet": {"in": 3.0,  "out": 15.0},
    "opus":   {"in": 15.0, "out": 75.0},
}

DEFAULT_MODELS = {
    "haiku":  os.environ.get("APPSEC_MODEL_HAIKU",  "claude-haiku-4-5-20251001"),
    "sonnet": os.environ.get("APPSEC_MODEL_SONNET", "claude-sonnet-4-6"),
    "opus":   os.environ.get("APPSEC_MODEL_OPUS",   "claude-opus-4-7"),
}

CANNED_DIR = Path(__file__).resolve().parents[2] / "fixtures" / "canned_responses"


@dataclass
class LLMResult:
    tier: str
    model: str
    text: str
    input_tokens: int
    output_tokens: int
    usd_cost: float
    dry_run: bool = False

    @property
    def reasoning(self) -> str:
        for line in self.text.splitlines():
            if line.startswith("REASONING:"):
                return line[len("REASONING:") :].strip()
        return ""

    @property
    def diff(self) -> str:
        in_block = False
        buf: list[str] = []
        for line in self.text.splitlines():
            if line.strip().startswith("```diff"):
                in_block = True
                continue
            if in_block and line.strip().startswith("```"):
                break
            if in_block:
                buf.append(line)
        return "\n".join(buf)


def call(
    tier: str,
    system: str,
    user: str,
    *,
    finding_id: str | None = None,
    dry_run: bool = False,
    max_tokens: int = 2000,
) -> LLMResult:
    """Call the Anthropic API at the given tier, or load a canned response in dry-run."""
    model = DEFAULT_MODELS[tier]

    if dry_run:
        text = _load_canned(finding_id)
        # Estimate tokens for the cost table demo — rough but consistent.
        in_tok = max(1, len(system + user) // 4)
        out_tok = max(1, len(text) // 4)
        return LLMResult(
            tier=tier,
            model=model + " (dry-run)",
            text=text,
            input_tokens=in_tok,
            output_tokens=out_tok,
            usd_cost=_price(tier, in_tok, out_tok),
            dry_run=True,
        )

    # Lazy import so the dry-run path works without the SDK installed.
    from anthropic import Anthropic  # type: ignore

    client = Anthropic()
    resp = client.messages.create(
        model=model,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    text = "".join(
        block.text for block in resp.content if getattr(block, "type", "") == "text"
    )
    in_tok = resp.usage.input_tokens
    out_tok = resp.usage.output_tokens
    return LLMResult(
        tier=tier,
        model=model,
        text=text,
        input_tokens=in_tok,
        output_tokens=out_tok,
        usd_cost=_price(tier, in_tok, out_tok),
        dry_run=False,
    )


def _price(tier: str, in_tok: int, out_tok: int) -> float:
    p = PRICING[tier]
    return round((in_tok * p["in"] + out_tok * p["out"]) / 1_000_000, 6)


def _load_canned(finding_id: str | None) -> str:
    if not finding_id:
        return "REASONING: dry-run stub.\n\n```diff\n```\n"
    # Map finding_id prefix → canned file (keeps mapping cheap).
    mapping = {
        "semgrep-py-sql-injection": "sast_sql_injection.txt",
        "checkov-tf-s3-public":     "iac_public_s3.txt",
        "snyk-sca":                 "sca_outdated_dep.txt",
    }
    for prefix, fname in mapping.items():
        if finding_id.startswith(prefix):
            path = CANNED_DIR / fname
            if path.exists():
                return path.read_text()
    return "REASONING: no canned response on file for this finding.\n\n```diff\n```\n"
