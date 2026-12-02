"""Unfinished SHAP prototype retained from the original solar refactor."""
from __future__ import annotations

from .base import Evaluator


class ShapAnalyzer(Evaluator):
    def __init__(self, cfg, df_static, largo_unificado):
        super().__init__(cfg, df_static)
        self.largo = largo_unificado
        self.lags = cfg["modelo"]["shap"]["lags"]
        self.fit_dir = (
            cfg.path("experiments")
            / "solar"
            / cfg.get("experiment", {}).get("id", "solar_forecasting")
            / "models"
            / "walkforward_v1"
            / "fits"
        )

    def evaluate(self) -> None:
        raise NotImplementedError(
            "ShapAnalyzer is a retained scaffold. Port and validate the original "
            "AutoGluon model-introspection cells before using it."
        )
