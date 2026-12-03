"""Training-data contracts that preserve target NaNs from physical shutdown rules."""
from __future__ import annotations

import pandas as pd


class SolarTrainingDataValidator:
    COVARIATES = (
        "ghi", "t_air", "hr", "wind_speed", "pressure", "precip_mm"
    )
    REQUIRED = ("item_id", "timestamp", "potencia_mw", *COVARIATES)

    def validate_schema(self, frame: pd.DataFrame) -> None:
        missing = set(self.REQUIRED) - set(frame.columns)
        if missing:
            raise ValueError(f"Solar training dataset missing columns: {sorted(missing)}")
        if frame.empty:
            raise ValueError("Solar training dataset is empty")
        duplicates = frame.duplicated(["item_id", "timestamp"])
        if duplicates.any():
            raise ValueError(f"Duplicate item_id/timestamp keys: {int(duplicates.sum())}")
        if not pd.api.types.is_datetime64_any_dtype(frame["timestamp"]):
            raise TypeError("timestamp must be datetime64")

    def covariate_nulls(self, frame: pd.DataFrame) -> pd.DataFrame:
        self.validate_schema(frame)
        return pd.DataFrame({
            "variable": self.COVARIATES,
            "missing": [int(frame[name].isna().sum()) for name in self.COVARIATES],
            "missing_fraction": [float(frame[name].isna().mean()) for name in self.COVARIATES],
        })

    def target_nulls_last_hours(
        self, frame: pd.DataFrame, horizon_hours: int = 168
    ) -> pd.DataFrame:
        self.validate_schema(frame)
        if horizon_hours < 1:
            raise ValueError("horizon_hours must be positive")
        rows = []
        for asset, group in frame.groupby("item_id", sort=True):
            recent = group.sort_values("timestamp").tail(horizon_hours)
            rows.append({
                "item_id": asset, "horizon_hours": horizon_hours,
                "missing_target": int(recent["potencia_mw"].isna().sum()),
                "observations": len(recent),
            })
        return pd.DataFrame(rows)

    def assert_covariates_complete(self, frame: pd.DataFrame) -> None:
        report = self.covariate_nulls(frame)
        invalid = report.loc[report["missing"] > 0]
        if not invalid.empty:
            raise ValueError(f"Known covariates contain NaNs: {invalid.to_dict('records')}")
