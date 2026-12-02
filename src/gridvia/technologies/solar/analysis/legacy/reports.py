"""Unfinished reporting prototype retained from the original solar refactor."""
from __future__ import annotations

from .base import Evaluator


class MetricsReporter(Evaluator):
    """Placeholder for metrics/reliability/error-by-hour/cloud-regime reports."""

    def evaluate(self) -> None:
        raise NotImplementedError(
            "MetricsReporter is a retained scaffold. Migrate and validate the "
            "corresponding analysis cells from the legacy solar notebook first."
        )
