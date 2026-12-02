"""Base class retained for the unfinished legacy evaluator scaffolds."""
from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

import pandas as pd


class Evaluator(ABC):
    """Shared loading/output paths for legacy solar reporting prototypes."""

    def __init__(self, cfg, df_static: pd.DataFrame) -> None:
        self.cfg = cfg
        self.static = df_static
        experiment_id = cfg.get("experiment", {}).get("id", "solar_forecasting")
        experiment_dir = cfg.path("experiments") / "solar" / experiment_id
        self.pred_dir = experiment_dir / "models" / "walkforward_v1" / "preds"
        self.out_dir = cfg.path("figures") / "solar" / experiment_id
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.quantiles = cfg["modelo"]["quantiles"]

    def _load_preds(self) -> pd.DataFrame:
        files = sorted(self.pred_dir.glob("*.parquet"))
        if not files:
            raise FileNotFoundError(f"No walk-forward Parquet predictions found in {self.pred_dir}")
        return pd.concat([pd.read_parquet(path) for path in files], ignore_index=True)

    @abstractmethod
    def evaluate(self) -> None:
        """Implement the evaluator before using it in a research run."""
