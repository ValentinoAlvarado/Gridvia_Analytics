"""Audit Smart Persistence forecasts against model predictions on common samples."""
from __future__ import annotations

import numpy as np
import pandas as pd


class SmartPersistenceAudit:
    def compare(
        self, ensemble: pd.DataFrame, baseline: pd.DataFrame,
        capacities: dict[str, float], minimum_samples: int = 100,
    ) -> tuple[pd.DataFrame, dict[str, float]]:
        required_a = {"item_id", "timestamp", "potencia_mw", "0.5"}
        required_b = {"item_id", "timestamp", "sp_pred"}
        if required_a - set(ensemble) or required_b - set(baseline):
            raise ValueError("Missing Smart Persistence comparison columns")
        left = ensemble[
            ["item_id", "timestamp", "potencia_mw", "0.5"]
        ].rename(columns={"0.5": "ensemble"})
        joined = left.merge(
            baseline[["item_id", "timestamp", "sp_pred"]],
            on=["item_id", "timestamp"], how="inner", validate="one_to_one",
        ).dropna()
        rows = []
        for asset, group in joined.groupby("item_id"):
            capacity = capacities.get(str(asset))
            if not capacity or capacity <= 0 or len(group) < minimum_samples:
                continue
            actual = group["potencia_mw"].to_numpy(float)
            ensemble_pred = group["ensemble"].to_numpy(float)
            smart = group["sp_pred"].to_numpy(float)
            rows.append({
                "item_id": asset,
                "nmae_ensemble": np.mean(np.abs(actual - ensemble_pred)) / capacity,
                "nmae_smart_persistence": np.mean(np.abs(actual - smart)) / capacity,
                "nrmse_ensemble": np.sqrt(np.mean((actual - ensemble_pred) ** 2)) / capacity,
                "nrmse_smart_persistence": np.sqrt(np.mean((actual - smart) ** 2)) / capacity,
                "n_pairs": len(group),
            })
        result = pd.DataFrame(rows)
        if result.empty:
            raise ValueError("No plants met the Smart Persistence sample requirement")
        baseline_mae = result["nmae_smart_persistence"].median()
        baseline_rmse = result["nrmse_smart_persistence"].median()
        summary = {
            "skill_nmae": float(1 - result["nmae_ensemble"].median() / baseline_mae)
            if baseline_mae > 0 else float("nan"),
            "skill_nrmse": float(1 - result["nrmse_ensemble"].median() / baseline_rmse)
            if baseline_rmse > 0 else float("nan"),
            "n_assets": int(result["item_id"].nunique()),
            "n_pairs": int(result["n_pairs"].sum()),
        }
        return result, summary
