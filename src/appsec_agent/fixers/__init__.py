"""Fixers — one per finding type.

Each returns a `FixProposal` (diff + reasoning + cost). The router decides
which fixer + model tier to use; the fixer doesn't know about routing.
"""
from .base import FixProposal, Fixer
from .sast import SASTFixer
from .iac import IaCFixer
from .secret import SecretFixer
from .sca import SCAFixer

__all__ = ["FixProposal", "Fixer", "SASTFixer", "IaCFixer", "SecretFixer", "SCAFixer"]
