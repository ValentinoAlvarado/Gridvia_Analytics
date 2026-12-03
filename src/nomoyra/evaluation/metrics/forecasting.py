"""Technology-neutral forecast metric calculations."""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True, slots=True)
class ForecastMetricSet:
    mae: float
    rmse: float
    normalized_mae: float
    normalized_rmse: float
    wql: float
    pearson_r: float
    n_observations: int


class ForecastMetrics:
    def __init__(self, quantiles: Iterable[float], seasonal_period: int = 24) -> None:
        self.quantiles = tuple(float(q) for q in quantiles)
        self.seasonal_period = int(seasonal_period)
        if not self.quantiles or any(q <= 0 or q >= 1 for q in self.quantiles):
            raise ValueError("Quantiles must be in (0, 1)")
        if self.seasonal_period < 1:
            raise ValueError("seasonal_period must be positive")

    def evaluate(
        self, frame: pd.DataFrame, capacity_mw: float,
        target: str = "potencia_mw", point: str = "0.5",
    ) -> ForecastMetricSet:
        required = {target, point, *(str(q) for q in self.quantiles)}
        missing = required - set(frame.columns)
        if missing:
            raise ValueError(f"Forecast data missing columns: {sorted(missing)}")
        if capacity_mw <= 0:
            raise ValueError("capacity_mw must be positive")
        ordered = frame.sort_values("timestamp") if "timestamp" in frame else frame
        actual, predicted = ordered[target].to_numpy(float), ordered[point].to_numpy(float)
        valid = np.isfinite(actual) & np.isfinite(predicted)
        y, yhat = actual[valid], predicted[valid]
        if not len(y):
            raise ValueError("No finite actual/prediction pairs")
        error = y - yhat
        mae = float(np.mean(np.abs(error)))
        rmse = float(np.sqrt(np.mean(error ** 2)))
        pinball = []
        for q in self.quantiles:
            forecast = ordered[str(q)].to_numpy(float)[valid]
            residual = y - forecast
            pinball.append(float(np.mean(np.maximum(q * residual, (q - 1) * residual))))
        wql = 2 * float(np.mean(pinball)) / (float(np.mean(np.abs(y))) + 1e-8)
        corr = (
            float(np.corrcoef(y, yhat)[0, 1])
            if len(y) > 1 and np.std(y) > 0 and np.std(yhat) > 0
            else float("nan")
        )
        return ForecastMetricSet(
            mae, rmse, mae / capacity_mw, rmse / capacity_mw,
            wql, corr, int(valid.sum()),
        )
