"""Deterministic solar-generation cleaning using the final documented P-vs-GHI rule."""
from __future__ import annotations

import pandas as pd


class PhysicalCleaner:
    """Mark physically implausible or full-day shutdown observations as missing.

    The notebook's later corrected full-day procedure resets the pointwise mask
    before applying the daily rule. The default therefore reproduces that final
    procedure (full_day_only), while pointwise and combined alternatives remain
    explicit options.
    """

    def __init__(self, cfg, nominal: dict[str, float]) -> None:
        limits = cfg["limpieza"]
        self.nominal = nominal
        self.umbral_gen = float(limits.get("umbral_gen", 0.05))
        self.umbral_meses = float(limits.get("umbral_meses", 18))
        self.ghi_alto = float(limits.get("ghi_alto", 200.0))
        self.ghi_cero = float(limits.get("ghi_cero", 0.001))
        self.pct_nominal = float(limits.get("pct_nominal_min", 0.01))
        self.pct_horas = float(limits.get("pct_horas_min", 0.80))
        self.mode = limits.get("mode", "full_day_only")

    def filter_inclusion(self, largo: pd.DataFrame) -> pd.DataFrame:
        """Retain plants with at least umbral_meses of operating history.

        Preserve the original notebook criterion: duration in hours divided by
        730, rounded to one decimal, then compared with the configured threshold.
        """
        required = {"item_id", "timestamp", "potencia_mw"}
        missing = required - set(largo.columns)
        if missing:
            raise ValueError(f"Input is missing required columns: {sorted(missing)}")

        frame = largo.copy()
        frame["timestamp"] = pd.to_datetime(frame["timestamp"], errors="raise")
        included = []
        for item_id, group in frame.groupby("item_id", sort=False):
            operating = group.loc[group["potencia_mw"] > self.umbral_gen, "timestamp"]
            if operating.empty:
                continue
            hours = (operating.max() - operating.min()).total_seconds() / 3600 + 1
            operating_months = round(hours / 730, 1)
            if operating_months >= self.umbral_meses:
                included.append(item_id)
        return frame.loc[frame["item_id"].isin(included)].reset_index(drop=True)

    def _nominal_threshold(self, frame: pd.DataFrame) -> pd.Series:
        nominal = frame["item_id"].map(self.nominal)
        return nominal * self.pct_nominal

    def mark_pointwise(self, frame: pd.DataFrame) -> pd.DataFrame:
        """Apply the exploratory pointwise P-vs-GHI mask from notebook cell 24."""
        result = frame.copy()
        threshold = self._nominal_threshold(result)
        stopped_with_sun = (
            (result["potencia_mw"] < threshold) & (result["ghi"] >= self.ghi_alto)
        )
        generation_without_sun = (
            (result["potencia_mw"] >= threshold) & (result["ghi"] < self.ghi_cero)
        )
        result.loc[stopped_with_sun | generation_without_sun, "potencia_mw"] = float("nan")
        return result

    def mark_full_day(self, frame: pd.DataFrame) -> pd.DataFrame:
        """Mark every hour of a plant-day when >= pct_horas of sunny hours are off."""
        result = frame.copy()
        result["timestamp"] = pd.to_datetime(result["timestamp"], errors="raise")
        result["_date"] = result["timestamp"].dt.normalize()
        result["_threshold"] = self._nominal_threshold(result)
        sunny = result.loc[result["ghi"] >= self.ghi_alto].copy()

        if sunny.empty:
            return result.drop(columns=["_date", "_threshold"])

        sunny["_off"] = sunny["potencia_mw"] < sunny["_threshold"]
        daily = sunny.groupby(["item_id", "_date"], sort=False)["_off"].agg(["sum", "count"])
        stopped = daily.index[(daily["sum"] / daily["count"]) >= self.pct_horas]
        if len(stopped):
            keys = pd.MultiIndex.from_frame(result[["item_id", "_date"]])
            result.loc[keys.isin(stopped), "potencia_mw"] = float("nan")
        return result.drop(columns=["_date", "_threshold"])

    def clean(self, largo_unificado: pd.DataFrame, mode: str | None = None) -> pd.DataFrame:
        """Apply full_day_only (default), pointwise, or combined cleaning explicitly."""
        selected = mode or self.mode
        if selected == "full_day_only":
            return self.mark_full_day(largo_unificado)
        if selected == "pointwise":
            return self.mark_pointwise(largo_unificado)
        if selected == "combined":
            return self.mark_full_day(self.mark_pointwise(largo_unificado))
        raise ValueError(
            f"Unknown solar cleaning mode {selected!r}; use full_day_only, pointwise or combined"
        )
