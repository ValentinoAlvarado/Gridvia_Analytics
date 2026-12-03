"""ERA5/Open-Meteo/MBCn three-condition evaluation on saved predictions."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
from scipy.stats import wilcoxon

from nomoyra.evaluation.metrics.forecasting import ForecastMetrics


class ThreeConditionExperiment:
    CONDITIONS = ("era5", "om_crudo", "om_corr")

    def __init__(
        self, metrics: ForecastMetrics, capacity_by_asset: dict[str, float]
    ) -> None:
        self.metrics = metrics
        self.capacity = capacity_by_asset

    def evaluate_files(self, files: dict[str, str | Path]) -> pd.DataFrame:
        missing = set(self.CONDITIONS) - set(files)
        if missing:
            raise ValueError(f"Missing meteorological conditions: {sorted(missing)}")
        frames = []
        for condition in self.CONDITIONS:
            path = Path(files[condition])
            if not path.is_file():
                raise FileNotFoundError(path)
            frame = pd.read_parquet(path)
            frame["fuente"] = condition
            frames.append(frame)
        combined = pd.concat(frames, ignore_index=True)
        rows = []
        for (condition, model, asset), group in combined.groupby(
            ["fuente", "model", "item_id"]
        ):
            capacity = self.capacity.get(str(asset))
            if not capacity or capacity <= 0:
                continue
            metrics = self.metrics.evaluate(group, capacity)
            rows.append({
                "fuente": condition, "model": model, "item_id": asset,
                "nMAE": metrics.normalized_mae,
                "nRMSE": metrics.normalized_rmse,
                "WQL": metrics.wql, "n": metrics.n_observations,
            })
        return pd.DataFrame(rows)

    @staticmethod
    def paired_wilcoxon(
        results: pd.DataFrame, baseline: str = "era5",
        alternatives: tuple[str, ...] = ("om_crudo", "om_corr"),
        metric: str = "nMAE",
    ) -> pd.DataFrame:
        pivot = results.pivot_table(
            index=["model", "item_id"], columns="fuente",
            values=metric, aggfunc="first",
        )
        rows = []
        for alternative in alternatives:
            pair = pivot[[baseline, alternative]].dropna()
            x, y = pair[baseline], pair[alternative]
            if len(pair) < 2 or (x == y).all():
                statistic, pvalue = float("nan"), float("nan")
            else:
                test = wilcoxon(x, y)
                statistic, pvalue = float(test.statistic), float(test.pvalue)
            rows.append({
                "baseline": baseline, "comparison": alternative,
                "n_pairs": len(pair), "statistic": statistic, "p_value": pvalue,
            })
        return pd.DataFrame(rows)
