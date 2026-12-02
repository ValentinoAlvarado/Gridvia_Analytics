"""Unfinished Taylor-diagram prototype retained from the original solar refactor."""
from __future__ import annotations

from .base import Evaluator


class TaylorDiagram(Evaluator):
    def evaluate(self) -> None:
        raise NotImplementedError(
            "TaylorDiagram is a retained scaffold. Port and validate the original "
            "Taylor-statistics and plotting cells before using it."
        )
