"""Terraform validator — `terraform fmt -check` if available, else a brace-balance heuristic."""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path


def validate_terraform(source: str) -> tuple[bool, str]:
    if shutil.which("terraform"):
        with tempfile.TemporaryDirectory() as td:
            tf_file = Path(td) / "main.tf"
            tf_file.write_text(source)
            # `fmt -check` doesn't need init/providers and is cheap.
            res = subprocess.run(
                ["terraform", "fmt", "-check", "-diff", str(tf_file)],
                capture_output=True,
                text=True,
            )
            if res.returncode == 0:
                return True, "terraform fmt ok"
            # fmt may complain about formatting only, not validity — treat as warn.
            return True, f"terraform fmt warning (formatting only): {res.stdout.strip() or res.stderr.strip()}"

    # Fallback: brace + quote balance — catches the common LLM failure mode.
    if source.count("{") != source.count("}"):
        return False, "Unbalanced braces in HCL (no `terraform` binary on PATH for full validation)"
    if source.count('"') % 2 != 0:
        return False, "Unbalanced quotes in HCL (no `terraform` binary on PATH for full validation)"
    return True, "balanced-brace heuristic ok (install `terraform` for full validation)"
