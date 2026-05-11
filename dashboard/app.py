"""Streamlit dashboard — the slide that makes Ashwin lean forward.

Reads the JSONL cost log written by `cost_tracker.log_proposal` and renders
the portfolio economics: per-tier mix, per-finding cost, validation pass rate.

Run:
    streamlit run dashboard/app.py
"""
from __future__ import annotations

import json
import os
from collections import Counter, defaultdict
from pathlib import Path

import streamlit as st


LOG_PATH = Path(os.environ.get("APPSEC_COST_LOG", ".cost_logs/runs.jsonl"))


def _load(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows: list[dict] = []
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows


def main() -> None:
    st.set_page_config(page_title="AppSec PR-Fix Agent — Portfolio", layout="wide")
    st.title("AppSec → AI PR-Fix Agent")
    st.caption("Portfolio economics for fix automation. The PM thesis in one screen.")

    rows = _load(LOG_PATH)

    if not rows:
        st.warning(
            f"No runs found at `{LOG_PATH}`. Run the CLI first:\n\n"
            "```bash\npython -m appsec_agent.cli batch fixtures/findings --repo fixtures/repo --dry-run\n```"
        )
        return

    # ---- KPIs --------------------------------------------------------------
    total_cost = sum(r.get("usd_cost", 0.0) for r in rows)
    n = len(rows)
    n_ok = sum(1 for r in rows if r.get("validation_ok"))
    n_det = sum(1 for r in rows if r.get("deterministic"))

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Findings processed", n)
    c2.metric("Total LLM spend", f"${total_cost:.4f}")
    c3.metric("Avg cost / finding", f"${(total_cost / n if n else 0):.4f}")
    c4.metric("Validation pass rate", f"{(100 * n_ok / n if n else 0):.0f}%")

    st.markdown(
        f"**Free tier (deterministic) handled {n_det}/{n} findings "
        f"({(100 * n_det / n if n else 0):.0f}%).** "
        "That's the unit-economics story."
    )

    # ---- Tier mix ----------------------------------------------------------
    st.subheader("Model tier mix")
    tier_counts = Counter(r.get("tier", "?") for r in rows)
    tier_costs: dict[str, float] = defaultdict(float)
    for r in rows:
        tier_costs[r.get("tier", "?")] += r.get("usd_cost", 0.0)
    tier_table = [
        {
            "tier": t,
            "count": tier_counts[t],
            "share": f"{(100 * tier_counts[t] / n):.0f}%",
            "total_cost_usd": round(tier_costs[t], 6),
            "avg_cost_usd": round(tier_costs[t] / tier_counts[t], 6),
        }
        for t in sorted(tier_counts)
    ]
    st.dataframe(tier_table, hide_index=True, use_container_width=True)

    # Bar chart of cost-per-tier — Streamlit-native, no matplotlib dep.
    st.bar_chart({"cost_usd": dict((t, round(tier_costs[t], 6)) for t in tier_counts)})

    # ---- Per-finding table -------------------------------------------------
    st.subheader("Per-finding")
    detail = [
        {
            "finding_id": r.get("finding_id"),
            "type": r.get("finding_type"),
            "tier": r.get("tier"),
            "model": r.get("model"),
            "cost_usd": round(r.get("usd_cost", 0.0), 6),
            "diff_lines": r.get("diff_lines"),
            "valid?": "✅" if r.get("validation_ok") else "❌",
            "validation": r.get("validation_msg", ""),
        }
        for r in rows
    ]
    st.dataframe(detail, hide_index=True, use_container_width=True)

    # ---- The interview slide -----------------------------------------------
    st.subheader("Why this is a portfolio problem, not a model problem")
    st.markdown(
        """
- **Secret rotation** is mechanical → deterministic rule, $0.
- **SCA bumps** are mechanical edits with a one-line LLM summary → Haiku, ~$0.0001.
- **SAST + IaC** need code-aware reasoning → Sonnet, ~$0.005-0.01.
- **The long tail** (taint flows, auth bypass) → Opus, $0.20-0.50, rare.

If you priced this product on average cost you'd lose money on the long tail and
leave money on the table on the head. The product decision is **price by tier and
earn margin on the volume distribution.**
        """
    )

    with st.expander("Raw log path"):
        st.code(str(LOG_PATH))


if __name__ == "__main__":
    main()
