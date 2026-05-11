"""Secret fixer — fully deterministic. No LLM call.

This is the cost-portfolio punchline: a huge volume of findings cost ~$0 to fix
because the rotation rule is mechanical (replace literal with os.environ.get,
add to .env.example, instruct user to rotate out-of-band)."""
from __future__ import annotations

from ..context import FindingContext
from ..diff_utils import make_unified_diff
from .base import FixProposal


class SecretFixer:
    tier = "deterministic"

    def fix(self, ctx: FindingContext, *, dry_run: bool = False) -> FixProposal:
        f = ctx.finding
        env_var = f.metadata.get("env_var_name") or _guess_env_var(f.code_snippet) or "SECRET_VALUE"
        new_text, changed = _replace_first_assignment(ctx.file_text, env_var)
        if not changed:
            reasoning = (
                "Could not locate a unique assignment line to rewrite; manual review required. "
                "The leaked secret must be rotated out-of-band regardless."
            )
            diff = ""
        else:
            reasoning = (
                f"Replaced hardcoded secret with os.environ.get({env_var!r}); "
                f"the leaked value MUST still be rotated at the provider — code change alone is not sufficient."
            )
            diff = make_unified_diff(ctx.file_text, new_text, f.file_path)

        return FixProposal(
            finding_id=f.finding_id,
            finding_type=f.finding_type,
            file_path=f.file_path,
            diff=diff,
            reasoning=reasoning,
            tier="deterministic",
            model="rule:secret-to-envvar@v1",
            usd_cost=0.0,
            deterministic=True,
            extras={"requires_out_of_band_rotation": True, "env_var": env_var},
        )


def _guess_env_var(snippet: str) -> str | None:
    for line in snippet.splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            name = line.split("=", 1)[0].strip()
            if name.isidentifier() and name.upper() == name:
                return name
    return None


def _replace_first_assignment(text: str, env_var: str) -> tuple[str, bool]:
    """Rewrite the first `NAME = "..."` assignment for `env_var` into an env-var read.

    Inserts an `import os` at the top if one isn't already present.
    """
    lines = text.splitlines()
    changed = False
    for idx, line in enumerate(lines):
        stripped = line.lstrip()
        if stripped.startswith(f"{env_var} ") or stripped.startswith(f"{env_var}="):
            indent = line[: len(line) - len(stripped)]
            lines[idx] = f'{indent}{env_var} = os.environ["{env_var}"]'
            changed = True
            break
    if changed and not any(
        l.strip() == "import os" or l.startswith("import os ") for l in lines
    ):
        lines.insert(0, "import os")
    new_text = "\n".join(lines)
    if text.endswith("\n") and not new_text.endswith("\n"):
        new_text += "\n"
    return new_text, changed
