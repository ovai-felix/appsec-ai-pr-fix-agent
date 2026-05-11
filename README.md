# AppSec → AI PR-Fix Agent

A prototype that proves the wedge **Cortex Cloud AppSec is missing**: AI-generated remediation
PRs for Semgrep / Snyk / IaC / secret findings, routed across model tiers so the
unit economics actually work.

> Cortex Cloud Application Security ingests findings from many scanners but the loop ends at
> *finding identified*. This prototype closes the loop: finding → diff → PR.

## Why this exists

This is interview leverage for a Cortex Cloud Principal PM conversation. The point isn't
that the agent is production-ready — it's that:

1. The AppSec auto-remediation gap is documented and named.
2. Different finding types deserve different model tiers (the **Fintellect** insight applied to AppSec).
3. Fix automation is a **portfolio cost problem**, not a "throw GPT-4 at it" problem.

## Phases

| Phase | Scope | Status |
|-------|-------|--------|
| 1 | One-language SAST (Python) → Sonnet → unified diff | ✅ |
| 2 | Multi-finding (SAST/IaC/secrets/SCA) + LLM router (Haiku/Sonnet/Opus) | ✅ |
| 3 | Validators (`ast.parse`, `terraform validate`) + `gh pr create` | ✅ |
| 4 | Streamlit cost dashboard (portfolio economics) | ✅ |

## Quickstart

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # add ANTHROPIC_API_KEY

# Phase 1 — single SAST fix to stdout
python -m appsec_agent.cli fix fixtures/findings/sast_sql_injection.json --repo fixtures/repo

# Phase 2 — run all four fixture findings, show cost portfolio
python -m appsec_agent.cli batch fixtures/findings/ --repo fixtures/repo

# Phase 3 — apply + open a PR (requires gh auth + a real repo)
python -m appsec_agent.cli fix fixtures/findings/sast_sql_injection.json \
  --repo /path/to/your/git/repo --apply --pr

# Phase 4 — cost dashboard
streamlit run dashboard/app.py
```

### Offline / no-API-key mode

Every command supports `--dry-run` which uses canned LLM responses from
`fixtures/canned_responses/` so the demo runs without network.

```bash
python -m appsec_agent.cli batch fixtures/findings/ --repo fixtures/repo --dry-run
```

## Architecture

```
[finding JSON] → [Context Builder] → [LLM Router] → [Fixer] → [Validator] → [PR Writer]
                                          │
                                  ┌───────┼────────┐
                                Haiku   Sonnet   Opus
                              (cheap)  (default) (rare/hard)
                                  │
                          deterministic fixers
                          (secrets / SCA bumps)
```

## Anti-goals (what this is NOT)

- Not a SaaS — local CLI + a Streamlit page.
- Not integrated with real Cortex Cloud APIs — fixture JSON is sufficient.
- Not a multi-language fix engine — Python + Terraform + one JS example.
- Not an evaluation harness — "syntactically valid + tests still pass" is the bar.

## What Ashwin should see in 90 seconds

Three findings flow in. Three different model tiers handle them. A unified-diff PR
comes out the other end. The cost table shows secret rotation costs ~$0, SAST costs
~$0.10, the long-tail Opus cases cost ~$0.50. **That's the slide**: auto-remediation
priced by tier, margin earned on the volume distribution.
