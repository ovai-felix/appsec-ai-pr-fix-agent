"""CLI entry point — `python -m appsec_agent.cli ...`."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .context import build_context
from .cost_tracker import log_proposal
from .diff_utils import apply_unified_diff
from .finding import Finding
from .fixers.base import FixProposal
from .pr_writer import open_pr
from .router import route
from .validators import validate


# ---------------------------------------------------------------------------
# Subcommands
# ---------------------------------------------------------------------------

def cmd_fix(args: argparse.Namespace) -> int:
    finding = Finding.from_json_path(Path(args.finding))
    repo = Path(args.repo).resolve()
    proposal = _process_one(finding, repo, dry_run=args.dry_run)

    _print_proposal(proposal)

    if args.apply or args.pr:
        files_changed = apply_unified_diff(proposal.diff, repo)
        ok, msg = _validate_changed(files_changed, repo)
        print(f"\n[validate] {'OK' if ok else 'FAIL'}: {msg}")
        if not ok:
            print("Aborting — proposal failed validation.", file=sys.stderr)
            return 2
        if args.pr:
            result = open_pr(proposal, repo, files_changed, base_branch=args.base, dry_run=args.dry_run)
            print("\n[pr]", json.dumps(result, indent=2))
    return 0


def cmd_batch(args: argparse.Namespace) -> int:
    findings_dir = Path(args.findings_dir)
    repo = Path(args.repo).resolve()
    proposals: list[FixProposal] = []
    for fp in sorted(findings_dir.glob("*.json")):
        finding = Finding.from_json_path(fp)
        try:
            p = _process_one(finding, repo, dry_run=args.dry_run)
        except Exception as exc:  # noqa: BLE001 — show the failure, keep going
            print(f"[skip] {fp.name}: {exc}", file=sys.stderr)
            continue
        proposals.append(p)
        _print_proposal(p, brief=True)
    print()
    _print_portfolio(proposals)
    return 0


def cmd_route(args: argparse.Namespace) -> int:
    """Just show what tier each finding would land on — debugging aid."""
    findings_dir = Path(args.findings_dir)
    repo = Path(args.repo).resolve()
    print(f"{'finding':40s} {'type':8s} {'sev':10s} {'tier':18s}")
    print("-" * 80)
    for fp in sorted(findings_dir.glob("*.json")):
        finding = Finding.from_json_path(fp)
        ctx = build_context(finding, repo)
        fixer = route(ctx)
        print(f"{finding.finding_id:40s} {finding.finding_type:8s} {finding.severity:10s} {fixer.tier:18s}")
    return 0


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _process_one(finding: Finding, repo: Path, *, dry_run: bool) -> FixProposal:
    ctx = build_context(finding, repo)
    fixer = route(ctx)
    proposal = fixer.fix(ctx, dry_run=dry_run)
    # Best-effort offline validation — applies the diff in-memory only.
    ok, msg = _preview_validate(proposal, ctx.file_text)
    log_proposal(proposal, validation_ok=ok, validation_msg=msg)
    return proposal


def _preview_validate(proposal: FixProposal, original_text: str) -> tuple[bool, str]:
    """Apply the diff to a *string copy* of the file and run the validator. No I/O."""
    if not proposal.diff:
        return True, "no diff (deterministic no-op)"
    try:
        new_text = _apply_diff_in_memory(proposal.diff, original_text)
    except Exception as exc:  # noqa: BLE001
        return False, f"diff would not apply: {exc}"
    return validate(proposal.file_path, new_text)


def _apply_diff_in_memory(diff_text: str, original: str) -> str:
    """Re-implements just enough of patch(1) to validate a single-file diff in-memory."""
    import re

    hunk_re = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
    src = original.splitlines()
    out: list[str] = []
    lines = diff_text.splitlines()
    cursor = 0
    i = 0
    # Skip headers
    while i < len(lines) and not lines[i].startswith("@@"):
        i += 1
    while i < len(lines):
        m = hunk_re.match(lines[i])
        if not m:
            i += 1
            continue
        old_start = int(m.group(1))
        out.extend(src[cursor : old_start - 1])
        cursor = old_start - 1
        i += 1
        while i < len(lines) and not lines[i].startswith("@@"):
            hl = lines[i]
            if hl.startswith("-"):
                cursor += 1
            elif hl.startswith("+"):
                out.append(hl[1:])
            elif hl.startswith(" "):
                if cursor < len(src):
                    out.append(src[cursor])
                    cursor += 1
            i += 1
    out.extend(src[cursor:])
    return "\n".join(out) + ("\n" if original.endswith("\n") else "")


def _validate_changed(files: list[Path], repo: Path) -> tuple[bool, str]:
    msgs = []
    overall_ok = True
    for fp in files:
        ok, msg = validate(str(fp), fp.read_text())
        msgs.append(f"{fp.relative_to(repo)}: {msg}")
        overall_ok = overall_ok and ok
    return overall_ok, " | ".join(msgs)


def _print_proposal(p: FixProposal, *, brief: bool = False) -> None:
    bar = "─" * 78
    print(f"\n{bar}")
    print(f" Finding   : {p.finding_id} [{p.finding_type}]")
    print(f" File      : {p.file_path}")
    print(f" Tier      : {p.tier}    Model: {p.model}    Cost: ${p.usd_cost:.4f}")
    print(f" Reasoning : {p.reasoning}")
    if brief:
        print(f" Diff lines: {p.diff.count(chr(10))}")
    else:
        print(f"{bar}\n{p.diff if p.diff else '(no diff — deterministic no-op or failure)'}")
    print(bar)


def _print_portfolio(proposals: list[FixProposal]) -> None:
    if not proposals:
        print("(no proposals)")
        return
    print("PORTFOLIO ECONOMICS")
    print(f"{'finding':38s} {'type':6s} {'tier':18s} {'cost($)':>9s}")
    print("─" * 78)
    total = 0.0
    for p in proposals:
        total += p.usd_cost
        print(f"{p.finding_id:38s} {p.finding_type:6s} {p.tier:18s} {p.usd_cost:>9.4f}")
    print("─" * 78)
    print(f"{'TOTAL':38s} {'':6s} {'':18s} {total:>9.4f}")
    print(f"\n{len(proposals)} findings → ${total:.4f} total LLM spend  "
          f"(avg ${total / len(proposals):.4f}/finding)")


# ---------------------------------------------------------------------------
# argparse
# ---------------------------------------------------------------------------

def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="appsec-agent", description="AppSec → AI PR-Fix Agent")
    sub = p.add_subparsers(dest="cmd", required=True)

    f = sub.add_parser("fix", help="Fix a single finding")
    f.add_argument("finding", help="Path to finding JSON")
    f.add_argument("--repo", required=True, help="Path to the repo root")
    f.add_argument("--dry-run", action="store_true", help="Use canned LLM responses; no API call")
    f.add_argument("--apply", action="store_true", help="Apply the diff to the working tree")
    f.add_argument("--pr", action="store_true", help="Apply + commit + gh pr create (implies --apply)")
    f.add_argument("--base", default="main", help="Base branch for PR (default: main)")
    f.set_defaults(func=cmd_fix)

    b = sub.add_parser("batch", help="Process every finding in a directory")
    b.add_argument("findings_dir", help="Directory of finding JSON files")
    b.add_argument("--repo", required=True, help="Path to the repo root")
    b.add_argument("--dry-run", action="store_true")
    b.set_defaults(func=cmd_batch)

    r = sub.add_parser("route", help="Show how each finding would be routed (no fix)")
    r.add_argument("findings_dir", help="Directory of finding JSON files")
    r.add_argument("--repo", required=True, help="Path to the repo root")
    r.set_defaults(func=cmd_route)

    return p


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
