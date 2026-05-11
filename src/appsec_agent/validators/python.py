"""Python validator — ast.parse is enough to catch the dumb LLM regressions."""
from __future__ import annotations

import ast


def validate_python(source: str) -> tuple[bool, str]:
    try:
        ast.parse(source)
    except SyntaxError as exc:
        return False, f"SyntaxError: {exc.msg} at line {exc.lineno}"
    return True, "ast.parse ok"
