"""An investigation desk for the seven ScandalBench use cases and for whole company reports."""

from .cases import QUESTIONS, Case, Triplet, check, eligible, generate
from .report import evaluate, table
from .session import Desk, play, serve

__all__ = [
    "QUESTIONS",
    "Case",
    "Triplet",
    "Desk",
    "check",
    "eligible",
    "evaluate",
    "generate",
    "play",
    "serve",
    "table",
]
