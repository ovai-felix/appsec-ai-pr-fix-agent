"""Offline smoke tests — no network, no real LLM. Run with:

    PYTHONPATH=src python3 -m unittest tests/test_smoke.py
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from appsec_agent.cli import main as cli_main  # noqa: E402
from appsec_agent.context import build_context  # noqa: E402
from appsec_agent.finding import Finding  # noqa: E402
from appsec_agent.router import route  # noqa: E402
from appsec_agent.validators import validate  # noqa: E402


FIXTURES = ROOT / "fixtures"


class RoutingTests(unittest.TestCase):
    def setUp(self):
        self.repo = FIXTURES / "repo"

    def _ctx(self, fname: str):
        f = Finding.from_json_path(FIXTURES / "findings" / fname)
        return build_context(f, self.repo)

    def test_secret_to_deterministic(self):
        self.assertEqual(route(self._ctx("secret_hardcoded_key.json")).tier, "deterministic")

    def test_sca_to_haiku(self):
        self.assertEqual(route(self._ctx("sca_outdated_dep.json")).tier, "haiku")

    def test_sast_to_sonnet(self):
        self.assertEqual(route(self._ctx("sast_sql_injection.json")).tier, "sonnet")

    def test_iac_critical_to_sonnet(self):
        # critical IaC stays on sonnet (the opus-escalation keywords don't match).
        self.assertEqual(route(self._ctx("iac_public_s3.json")).tier, "sonnet")


class FixerOutputTests(unittest.TestCase):
    """Each fixer produces a non-empty, syntactically applicable diff in dry-run."""

    def setUp(self):
        self.repo = FIXTURES / "repo"
        self.tmp = Path(tempfile.mkdtemp(prefix="appsec-smoke-"))
        os.environ["APPSEC_COST_LOG"] = str(self.tmp / "runs.jsonl")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _run_fix(self, fname: str) -> int:
        # Use a fresh sandbox copy so --apply doesn't dirty the fixture.
        sandbox = self.tmp / f"sb-{fname}"
        shutil.copytree(self.repo, sandbox)
        return cli_main([
            "fix",
            str(FIXTURES / "findings" / fname),
            "--repo", str(sandbox),
            "--apply",
            "--dry-run",
        ])

    def test_sast(self):
        self.assertEqual(self._run_fix("sast_sql_injection.json"), 0)

    def test_iac(self):
        self.assertEqual(self._run_fix("iac_public_s3.json"), 0)

    def test_secret(self):
        self.assertEqual(self._run_fix("secret_hardcoded_key.json"), 0)

    def test_sca(self):
        self.assertEqual(self._run_fix("sca_outdated_dep.json"), 0)


class ValidatorTests(unittest.TestCase):
    def test_python_ok(self):
        ok, _ = validate("a.py", "x = 1\n")
        self.assertTrue(ok)

    def test_python_bad(self):
        ok, msg = validate("a.py", "def broken(:\n")
        self.assertFalse(ok)
        self.assertIn("SyntaxError", msg)

    def test_terraform_balanced_brace_fallback(self):
        ok, _ = validate("a.tf", 'resource "x" "y" { foo = "bar" }\n')
        self.assertTrue(ok)


class CostLogShapeTest(unittest.TestCase):
    def test_log_after_batch(self):
        tmp_log = Path(tempfile.mkdtemp(prefix="appsec-log-")) / "runs.jsonl"
        os.environ["APPSEC_COST_LOG"] = str(tmp_log)
        rc = cli_main([
            "batch", str(FIXTURES / "findings"),
            "--repo", str(FIXTURES / "repo"),
            "--dry-run",
        ])
        self.assertEqual(rc, 0)
        self.assertTrue(tmp_log.exists())
        records = [json.loads(l) for l in tmp_log.read_text().splitlines() if l.strip()]
        self.assertEqual(len(records), 4)
        # All four tiers represented.
        tiers = {r["tier"] for r in records}
        self.assertIn("deterministic", tiers)
        self.assertIn("sonnet", tiers)
        self.assertTrue(any(t.startswith("haiku") for t in tiers))


if __name__ == "__main__":
    unittest.main()
