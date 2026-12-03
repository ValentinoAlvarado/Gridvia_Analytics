"""Software-only flexible residential load and battery state simulation."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd


@dataclass(frozen=True, slots=True)
class FlexibleLoadScenario:
    residential_peak_kw: float = 3.5
    flexible_load_kw: float = 2.0
    hysteresis_kw: float = 0.2
    battery_capacity_kwh: float = 5.0
    initial_soc_percent: float = 55.0
    minimum_soc_percent: float = 30.0
    time_step_hours: float = 0.5

    def __post_init__(self) -> None:
        if min(self.residential_peak_kw, self.flexible_load_kw, self.battery_capacity_kwh) <= 0:
            raise ValueError("Power and battery capacity must be positive")
        if not 0 <= self.initial_soc_percent <= 100:
            raise ValueError("initial_soc_percent must be in [0, 100]")
        if not 0 <= self.minimum_soc_percent <= 100:
            raise ValueError("minimum_soc_percent must be in [0, 100]")


class FlexibleLoadController:
    def __init__(self, scenario: FlexibleLoadScenario | None = None) -> None:
        self.scenario = scenario or FlexibleLoadScenario()

    @staticmethod
    def select_day(
        predictions: pd.DataFrame, asset_id: str = "CLEMESI",
        model: str = "WeightedEnsemble",
    ) -> tuple[pd.Timestamp, pd.DataFrame]:
        data = predictions.loc[
            (predictions["item_id"] == asset_id)
            & (predictions["model"] == model)
        ].copy()
        if data.empty:
            raise ValueError(f"No {model} predictions for {asset_id}")
        data["timestamp"] = pd.to_datetime(data["timestamp"])
        data["date"] = data["timestamp"].dt.normalize()
        date = data.groupby("date")["potencia_mw"].sum(min_count=1).idxmax()
        selected = data.loc[data["date"] == date].copy()
        selected = selected.set_index(selected["timestamp"].dt.hour)
        return pd.Timestamp(date), selected.reindex(range(24))

    def simulate(self, forecast_day: pd.DataFrame) -> pd.DataFrame:
        required = {"0.1", "0.5", "0.9", "potencia_mw"}
        missing = required - set(forecast_day.columns)
        if missing:
            raise ValueError(f"Forecast day missing: {sorted(missing)}")
        if len(forecast_day) != 24:
            raise ValueError(f"Expected 24 hourly rows, received {len(forecast_day)}")
        frame = forecast_day.copy().reset_index(drop=True)
        median_peak = float(frame["0.5"].max())
        if not np.isfinite(median_peak) or median_peak <= 0:
            raise ValueError("Median PV forecast must have a positive peak")
        factor = self.scenario.residential_peak_kw / median_peak
        for source, output in (
            ("0.1", "q10_kw"), ("0.5", "q50_kw"),
            ("0.9", "q90_kw"), ("potencia_mw", "observed_kw"),
        ):
            frame[output] = frame[source] * factor
        upper = self.scenario.flexible_load_kw + self.scenario.hysteresis_kw
        lower = self.scenario.flexible_load_kw - self.scenario.hysteresis_kw
        soc = np.full(24, np.nan)
        relay = np.zeros(24, dtype=int)
        soc[0], previous = self.scenario.initial_soc_percent, 0
        for hour in range(24):
            median = frame.loc[hour, "q50_kw"]
            if hour and pd.notna(median):
                load = self.scenario.flexible_load_kw if previous else 0.0
                base = soc[hour - 1] if np.isfinite(soc[hour - 1]) else soc[0]
                delta = (median - load) * self.scenario.time_step_hours
                soc[hour] = np.clip(
                    base + 100 * delta / self.scenario.battery_capacity_kwh, 5, 100
                )
            elif hour:
                soc[hour] = soc[hour - 1]
            conservative = frame.loc[hour, "q10_kw"]
            conservative = float(conservative) if pd.notna(conservative) else 0.0
            if conservative >= upper:
                current = 1
            elif conservative < lower:
                current = int(soc[hour] > self.scenario.minimum_soc_percent)
            else:
                current = previous
            relay[hour], previous = current, current
        frame["soc_percent"] = soc
        frame["relay_state"] = relay
        frame["upper_threshold_kw"] = upper
        frame["lower_threshold_kw"] = lower
        return frame

    def plot(
        self, simulation: pd.DataFrame, asset_id: str,
        date: str, output: str | Path,
    ) -> Path:
        import matplotlib.pyplot as plt

        destination = Path(output)
        destination.parent.mkdir(parents=True, exist_ok=True)
        hours = np.arange(24)
        figure, (power, state) = plt.subplots(
            2, 1, figsize=(7.2, 5.2), sharex=True,
            gridspec_kw={"height_ratios": [3, 1.1]},
        )
        power.fill_between(
            hours, simulation["q10_kw"], simulation["q90_kw"],
            alpha=0.18, label="q10–q90",
        )
        power.plot(hours, simulation["q50_kw"], label="Median")
        power.plot(hours, simulation["observed_kw"], ":", label="Observed")
        power.axhline(simulation["upper_threshold_kw"].iloc[0], linestyle="-.")
        power.axhline(simulation["lower_threshold_kw"].iloc[0], linestyle="-.")
        power.set_ylabel("Power [kW]")
        power.set_title(f"Flexible load — {asset_id} — {date}")
        power.legend()
        state.step(hours, simulation["relay_state"], where="mid", label="Relay")
        state.plot(hours, simulation["soc_percent"], label="Battery SoC [%]")
        state.set(xlabel="Hour (America/Lima)", ylabel="Relay / SoC")
        state.set_xticks(range(0, 24, 3))
        state.legend()
        figure.tight_layout()
        figure.savefig(destination, dpi=200, bbox_inches="tight")
        plt.close(figure)
        return destination
