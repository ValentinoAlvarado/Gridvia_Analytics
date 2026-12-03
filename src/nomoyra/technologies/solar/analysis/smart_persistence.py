"""Audit Smart Persistence forecasts against model predictions on common samples."""
from __future__ import annotations

import numpy as np
import pandas as pd


class SmartPersistenceAudit:
    def build_baseline(
        self,
        unified: pd.DataFrame,
        static_features: pd.DataFrame,
        prediction_keys: pd.DataFrame | None = None,
    ) -> pd.DataFrame:
        """Reproduce the PV clear-sky-adjusted 24-hour persistence baseline.

        The calculation follows the original research procedure: shift measured
        generation and Ineichen clear-sky GHI by 24 rows, then scale reference
        power by the clear-sky GHI ratio. If prediction keys are supplied, only
        the common walk-forward timestamps are returned.
        """
        import pvlib

        required = {"item_id", "timestamp", "potencia_mw"}
        missing = required - set(unified.columns)
        if missing:
            raise ValueError(f"Unified solar data missing: {sorted(missing)}")
        static_required = {"item_id", "latitude", "longitude", "altitude_m"}
        missing_static = static_required - set(static_features.columns)
        if missing_static:
            raise ValueError(
                f"Solar static features missing: {sorted(missing_static)}"
            )
        static = static_features.set_index("item_id")
        frames = []
        for asset_id, group in unified.groupby("item_id", sort=True):
            if asset_id not in static.index:
                raise KeyError(f"No static coordinates for solar asset {asset_id!r}")
            row = static.loc[asset_id]
            if pd.isna(row["latitude"]) or pd.isna(row["longitude"]):
                raise ValueError(f"Missing coordinates for solar asset {asset_id!r}")
            altitude = row["altitude_m"] if pd.notna(row["altitude_m"]) else 0.0
            location = pvlib.location.Location(
                latitude=float(row["latitude"]),
                longitude=float(row["longitude"]),
                altitude=float(altitude),
            )
            frame = group.sort_values("timestamp").copy()
            frame["timestamp"] = pd.to_datetime(frame["timestamp"], errors="raise")
            frame = frame.set_index("timestamp")
            clear_sky = location.get_clearsky(frame.index, model="ineichen")
            frame["cs_ghi"] = clear_sky["ghi"]
            frame["P_ref"] = frame["potencia_mw"].shift(24)
            frame["cs_ref"] = frame["cs_ghi"].shift(24)
            frame["sp_pred"] = np.where(
                frame["cs_ref"] >= 1.0,
                (frame["P_ref"] * frame["cs_ghi"] / frame["cs_ref"]).clip(lower=0),
                frame["P_ref"].clip(lower=0),
            )
            frames.append(
                frame.reset_index()[
                    ["item_id", "timestamp", "potencia_mw", "P_ref", "cs_ref", "sp_pred"]
                ]
            )
        if not frames:
            raise ValueError("No solar assets available for Smart Persistence")
        result = pd.concat(frames, ignore_index=True)
        if prediction_keys is not None:
            keys = prediction_keys[["item_id", "timestamp"]].drop_duplicates()
            result = result.merge(
                keys, on=["item_id", "timestamp"], how="inner",
                validate="one_to_one",
            )
        return result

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
