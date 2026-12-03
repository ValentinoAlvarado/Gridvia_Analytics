"""Merge solar generation and meteorological covariates; validate temporal integrity."""
from __future__ import annotations

import pandas as pd


class TemporalValidator:
    def __init__(self, freq: str = "1h") -> None:
        self.freq = freq

    def unify(self, largo: pd.DataFrame, largo_meteo: pd.DataFrame) -> pd.DataFrame:
        """Outer-join generation and weather on item_id/timestamp, retaining missing targets."""
        keys = ["item_id", "timestamp"]
        for name, frame in (("generation", largo), ("meteorology", largo_meteo)):
            missing = set(keys) - set(frame.columns)
            if missing:
                raise ValueError(f"{name} frame is missing keys: {sorted(missing)}")
            if frame.duplicated(keys).any():
                examples = frame.loc[frame.duplicated(keys, keep=False), keys].head(5)
                raise ValueError(f"{name} has duplicate item_id/timestamp keys:\n{examples}")

        left = largo.copy()
        right = largo_meteo.copy()
        left["timestamp"] = pd.to_datetime(left["timestamp"], errors="raise")
        right["timestamp"] = pd.to_datetime(right["timestamp"], errors="raise")
        overlap = (set(left.columns) & set(right.columns)) - set(keys)
        if overlap:
            right = right.drop(columns=sorted(overlap))
        return left.merge(right, on=keys, how="outer", validate="one_to_one").sort_values(
            ["item_id", "timestamp"]
        ).reset_index(drop=True)

    def validate(self, largo_unificado: pd.DataFrame) -> pd.DataFrame:
        """Fail with a plant-level diagnostic if duplicate or missing time steps exist."""
        required = {"item_id", "timestamp"}
        missing = required - set(largo_unificado.columns)
        if missing:
            raise ValueError(f"Unified frame is missing columns: {sorted(missing)}")

        frame = largo_unificado.copy()
        frame["timestamp"] = pd.to_datetime(frame["timestamp"], errors="raise")
        if frame.duplicated(["item_id", "timestamp"]).any():
            raise ValueError("Unified frame contains duplicate (item_id, timestamp) keys")

        delta = pd.Timedelta(self.freq)
        problems = []
        for item_id, group in frame.groupby("item_id", sort=False):
            stamps = pd.DatetimeIndex(group["timestamp"].sort_values())
            if len(stamps) < 2:
                continue
            gaps = stamps.to_series().diff().dropna()
            irregular = gaps[gaps != delta]
            expected = pd.date_range(stamps.min(), stamps.max(), freq=self.freq)
            missing_count = len(expected.difference(stamps))
            if len(irregular) or missing_count:
                problems.append(
                    (
                        f"{item_id}: irregular_steps={len(irregular)}, "
                        f"missing_timestamps={missing_count}"
                    )
                )
        if problems:
            raise ValueError(
                "Temporal grid validation failed at frequency "
                f"{self.freq!r}:\n- " + "\n- ".join(problems)
            )
        return frame
