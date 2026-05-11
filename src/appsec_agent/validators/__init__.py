"""Validators — applied AFTER a diff is staged, BEFORE a PR is opened."""
from .python import validate_python
from .terraform import validate_terraform


def validate(file_path: str, file_text: str) -> tuple[bool, str]:
    """Dispatch to the right validator. Returns (ok, message)."""
    if file_path.endswith(".py"):
        return validate_python(file_text)
    if file_path.endswith(".tf"):
        return validate_terraform(file_text)
    return True, "no validator registered (skipped)"


__all__ = ["validate", "validate_python", "validate_terraform"]
