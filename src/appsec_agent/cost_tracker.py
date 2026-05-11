"""Cost tracker — appends one JSON line per fix attempt. The Streamlit dashboard
reads this file. Keep the schema flat; the dashboard is the read-side."""
from __future__ import annotations

import json
import os
import time
from dataclasses import asdict
from pathlib import Path

from .fixers.base import FixProposal


def log_proposal(proposal: FixProposal, *, validation_ok: bool, validation_msg: str) -> Path:
    log_path = Path(os.environ.get("APPSEC_COST_LOG", ".cost_logs/runs.jsonl"))
    log_path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "ts": time.time(),
        "finding_id": proposal.finding_id,
        "finding_type": proposal.finding_type,
        "file_path": proposal.file_path,
        "tier": proposal.tier,
        "model": proposal.model,
        "usd_cost": proposal.usd_cost,
        "deterministic": proposal.deterministic,
        "diff_lines": proposal.diff.count("\n"),
        "reasoning": proposal.reasoning,
        "validation_ok": validation_ok,
        "validation_msg": validation_msg,
    }
    with log_path.open("a") as fh:
        fh.write(json.dumps(record) + "\n")
    return log_path


def proposal_to_dict(proposal: FixProposal) -> dict:
    return asdict(proposal)
