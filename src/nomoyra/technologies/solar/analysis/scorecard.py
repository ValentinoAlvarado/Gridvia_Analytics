"""Research scorecard for the original solar walk-forward metric definitions."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True, slots=True)
class SolarScorecard:
    by_asset: pd.DataFrame
    mean_by_model: pd.DataFrame
    median_by_model: pd.DataFrame


class SolarForecastScorecard:
    """Reproduce the notebook's nMAE, nRMSE, WQL, SQL and Pearson-R procedure."""

    def evaluate(
        self,
        predictions: pd.DataFrame,
        capacity_by_asset: dict[str, float],
        quantiles: tuple[float, ...],
    ) -> SolarScorecard:
        required = {
            "model", "item_id", "potencia_mw", "0.5", "mean",
            *(str(value) for value in quantiles),
        }
        missing = required - set(predictions.columns)
        if missing:
            raise ValueError(f"Prediction data missing scorecard columns: {sorted(missing)}")
        rows = []
        for (model, asset), group in predictions.groupby(["model", "item_id"]):
            capacity = capacity_by_asset.get(str(asset))
            if capacity is None or capacity <= 0:
                continue
            actual = group["potencia_mw"].to_numpy(float)
            median = group["0.5"].to_numpy(float)
            mean_forecast = group["mean"].to_numpy(float)
            valid = np.isfinite(actual) & np.isfinite(median)
            if not valid.any():
                continue
            observed, predicted = actual[valid], median[valid]
            predicted_mean = mean_forecast[valid]
            mae = float(np.mean(np.abs(observed - predicted)))
            rmse = float(np.sqrt(np.mean((predicted_mean - observed) ** 2)))
            pinballs = []
            for quantile in quantiles:
                forecast = group[str(quantile)].to_numpy(float)[valid]
                loss = np.where(
                    observed >= forecast,
                    quantile * (observed - forecast),
                    (1 - quantile) * (forecast - observed),
                )
                pinballs.append(float(np.mean(loss)))
            wql = 2 * float(np.mean(pinballs)) / (float(np.mean(observed)) + 1e-8)
            naive = group["potencia_mw"].shift(24).to_numpy()[valid]
            valid_naive = np.isfinite(naive)
            scale = (
                float(np.mean(np.abs(observed[valid_naive] - naive[valid_naive])))
                + 1e-8
            )
            sql = 2 * float(np.mean(pinballs)) / scale
            correlation = (
                float(np.corrcoef(observed, predicted)[0, 1])
                if len(observed) > 1 else float("nan")
            )
            rows.append({
                "model": model,
                "item_id": asset,
                "nMAE": mae / capacity,
                "nRMSE": rmse / capacity,
                "WQL": wql,
                "SQL": sql,
                "R": correlation,
                "n": int(valid.sum()),
            })
        by_asset = pd.DataFrame(rows)
        if by_asset.empty:
            raise ValueError("No valid model/asset groups for solar forecast scorecard")
        metric_columns = ["nMAE", "nRMSE", "WQL", "SQL", "R"]
        mean = by_asset.groupby("model")[metric_columns].mean().sort_values("nMAE")
        median = by_asset.groupby("model")[metric_columns].median().sort_values("nMAE")
        return SolarScorecard(by_asset, mean, median)
