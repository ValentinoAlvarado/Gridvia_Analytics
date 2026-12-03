"""Solar forecast diagnostics from saved model predictions."""
from __future__ import annotations

import numpy as np
import pandas as pd


class SolarForecastDiagnostics:
    def __init__(self, capacity_by_asset: dict[str, float]) -> None:
        self.capacity = capacity_by_asset

    def leaderboard(self, predictions: pd.DataFrame) -> pd.DataFrame:
        rows = []
        for (model, asset), group in predictions.groupby(["model", "item_id"]):
            capacity = self.capacity.get(str(asset))
            if capacity is None or capacity <= 0:
                continue
            actual, predicted = (
                group["potencia_mw"].to_numpy(float),
                group["0.5"].to_numpy(float),
            )
            valid = np.isfinite(actual) & np.isfinite(predicted)
            if valid.any():
                error = actual[valid] - predicted[valid]
                rows.append({
                    "model": model, "item_id": asset,
                    "nMAE": float(np.mean(np.abs(error)) / capacity),
                    "nRMSE": float(np.sqrt(np.mean(error ** 2)) / capacity),
                    "n": int(valid.sum()),
                })
        return pd.DataFrame(rows)

    @staticmethod
    def reliability(
        predictions: pd.DataFrame,
        quantiles: tuple[float, ...] = (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9),
    ) -> pd.DataFrame:
        rows = []
        for model, group in predictions.groupby("model"):
            actual = group["potencia_mw"].to_numpy(float)
            for q in quantiles:
                column = str(q)
                if column not in group:
                    continue
                predicted = group[column].to_numpy(float)
                valid = np.isfinite(actual) & np.isfinite(predicted)
                rows.append({
                    "model": model, "quantile": q,
                    "coverage": float(np.mean(actual[valid] <= predicted[valid]))
                    if valid.any() else float("nan"),
                    "n": int(valid.sum()),
                })
        return pd.DataFrame(rows)

    def hourly_error(self, predictions: pd.DataFrame) -> pd.DataFrame:
        frame = predictions.copy()
        frame["timestamp"] = pd.to_datetime(frame["timestamp"])
        frame["hour"] = frame["timestamp"].dt.hour
        frame["capacity_mw"] = frame["item_id"].map(self.capacity)
        frame["nMAE"] = (
            frame["potencia_mw"] - frame["0.5"]
        ).abs() / frame["capacity_mw"]
        return frame.groupby(["model", "hour"], as_index=False)["nMAE"].mean()

    def cloud_regimes(
        self,
        predictions: pd.DataFrame,
        cloud_cover: pd.DataFrame,
        bins: tuple[float, ...] = (-0.01, 0.2, 0.6, 1.01),
        labels: tuple[str, ...] = ("Despejado", "Parc. Nublado", "Muy Nublado"),
    ) -> pd.DataFrame:
        required = {"item_id", "timestamp", "tcc"}
        if required - set(cloud_cover.columns):
            raise ValueError("Cloud-cover table requires item_id, timestamp and tcc")
        frame = predictions.merge(
            cloud_cover[list(required)], on=["item_id", "timestamp"],
            how="inner", validate="many_to_one",
        )
        frame["capacity_mw"] = frame["item_id"].map(self.capacity)
        frame = frame.loc[frame["capacity_mw"] > 0].copy()
        frame["regime"] = pd.cut(frame["tcc"], bins=bins, labels=labels)
        frame["nMAE"] = (
            frame["potencia_mw"] - frame["0.5"]
        ).abs() / frame["capacity_mw"]
        return frame.groupby(
            ["model", "regime"], observed=False
        )["nMAE"].mean().reset_index()
