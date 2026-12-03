"""Immutable, validated input preparation for solar walk-forward forecasts."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib

import pandas as pd


@dataclass(frozen=True, slots=True)
class WalkForwardDataset:
    """Validated, ordered data and deterministic signatures for a backtest."""

    frame: pd.DataFrame
    static_features: pd.DataFrame
    data_hash: str
    static_hash: str
    days: pd.DatetimeIndex
    entry_dates: pd.Series

    @classmethod
    def build(
        cls,
        generation_weather: pd.DataFrame,
        static_features: pd.DataFrame,
        covariates: tuple[str, ...],
        minimum_history_days: int,
    ) -> "WalkForwardDataset":
        required = {"item_id", "timestamp", "potencia_mw", *covariates}
        missing = required - set(generation_weather.columns)
        if missing:
            raise ValueError(
                f"Walk-forward input is missing columns: {sorted(missing)}"
            )
        if static_features.empty or "item_id" not in static_features:
            raise ValueError("static_features must contain at least one item_id row")
        if static_features["item_id"].duplicated().any():
            raise ValueError("static_features contains duplicate item_id rows")
        if minimum_history_days <= 0:
            raise ValueError("minimum_history_days must be positive")

        base = generation_weather.copy()
        base["timestamp"] = pd.to_datetime(base["timestamp"], errors="raise")
        base = base.sort_values(["item_id", "timestamp"]).reset_index(drop=True)
        if base.empty:
            raise ValueError("Walk-forward input is empty")
        if base.duplicated(["item_id", "timestamp"]).any():
            raise ValueError("Walk-forward input contains duplicate item_id/timestamp keys")

        static = static_features.copy()
        missing_static = set(base["item_id"].unique()) - set(static["item_id"])
        if missing_static:
            raise ValueError(
                f"Static features missing item_ids: {sorted(missing_static)}"
            )

        data_hash = hashlib.sha256(
            pd.util.hash_pandas_object(base, index=True).values.tobytes()
        ).hexdigest()
        static_hash = hashlib.sha256(
            pd.util.hash_pandas_object(
                static.sort_values("item_id").reset_index(drop=True),
                index=True,
            ).values.tobytes()
        ).hexdigest()
        minimum_time = base["timestamp"].min().normalize()
        maximum_time = base["timestamp"].max().normalize()
        days = pd.date_range(
            minimum_time + pd.Timedelta(days=minimum_history_days),
            maximum_time - pd.Timedelta(days=1),
            freq="D",
        )
        entry_dates = (
            base.groupby("item_id")["timestamp"].min().dt.normalize()
            + pd.Timedelta(days=minimum_history_days)
        )
        return cls(base, static, data_hash, static_hash, days, entry_dates)


def to_timeseries_frame(frame: pd.DataFrame, static: pd.DataFrame):
    """Convert a frame using only the matching asset-level static features."""
    from autogluon.timeseries import TimeSeriesDataFrame

    item_ids = set(frame["item_id"].unique())
    indexed = static.set_index("item_id")
    missing = item_ids - set(indexed.index)
    if missing:
        raise ValueError(f"Static features missing item_ids: {sorted(missing)}")
    selected_static = indexed.loc[sorted(item_ids)].copy()
    return TimeSeriesDataFrame.from_data_frame(
        frame,
        id_column="item_id",
        timestamp_column="timestamp",
        static_features_df=selected_static,
    )
