"""Solar plots from existing datasets and prediction artifacts."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


class SolarVisualization:
    def __init__(self, output_dir: str | Path) -> None:
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def correlation_eda(
        self, frame: pd.DataFrame,
        variables: tuple[str, ...] = (
            "potencia_mw", "ghi", "t_air", "hr",
            "wind_speed", "pressure", "precip_mm",
        ),
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
        import matplotlib.pyplot as plt
        import seaborn as sns

        selected = frame.loc[frame["ghi"] > 0]
        matrices, rows = [], []
        for asset_id, group in selected.groupby("item_id"):
            complete = group[list(variables)].dropna()
            if complete.empty:
                continue
            matrix = complete.corr(method="spearman")
            matrices.append(matrix.to_numpy())
            for variable in variables[1:]:
                rows.append({
                    "item_id": asset_id,
                    "covariable": variable,
                    "rho": matrix.loc["potencia_mw", variable],
                })
        if not matrices:
            raise ValueError("No complete solar observations with GHI > 0")
        median = pd.DataFrame(
            np.median(np.stack(matrices), axis=0),
            index=variables, columns=variables,
        )
        distribution = pd.DataFrame(rows)
        summary = distribution.groupby("covariable")["rho"].agg(
            ["median", "mean", "std", "min", "max"]
        )
        fig, axis = plt.subplots(figsize=(8, 7))
        sns.heatmap(
            median, annot=True, fmt=".2f", cmap="RdBu_r", center=0,
            vmin=-1, vmax=1, square=True, ax=axis,
        )
        axis.set_title("Median plant Spearman correlation — GHI > 0 W/m²")
        fig.tight_layout()
        fig.savefig(self.output_dir / "solar_spearman_heatmap.png", dpi=200)
        plt.close(fig)
        fig, axis = plt.subplots(figsize=(11, 7))
        sns.violinplot(
            data=distribution, y="covariable", x="rho", inner=None, cut=0, ax=axis
        )
        sns.boxplot(
            data=distribution, y="covariable", x="rho", width=0.25,
            showfliers=False, ax=axis,
        )
        sns.stripplot(
            data=distribution, y="covariable", x="rho",
            color="black", size=4, jitter=0.08, ax=axis,
        )
        axis.axvline(0, linestyle="--", alpha=0.5)
        axis.set_title("Plant-level Spearman correlation distribution")
        fig.tight_layout()
        fig.savefig(self.output_dir / "solar_spearman_distribution.png", dpi=200)
        plt.close(fig)
        return median, summary

    def forecast_day(
        self, predictions: pd.DataFrame, asset_id: str, day: str | None = None
    ) -> Path:
        import matplotlib.pyplot as plt

        frame = predictions.loc[predictions["item_id"] == asset_id].copy()
        frame["timestamp"] = pd.to_datetime(frame["timestamp"])
        if day is not None:
            start = pd.Timestamp(day).normalize()
            frame = frame.loc[
                (frame["timestamp"] >= start)
                & (frame["timestamp"] < start + pd.Timedelta(days=1))
            ]
        if frame.empty:
            raise ValueError(f"No forecasts for asset {asset_id}")
        date = frame["timestamp"].dt.normalize().max()
        models = sorted(frame["model"].unique())
        fig, axes = plt.subplots(
            len(models), 1, figsize=(12, max(3, 3 * len(models))),
            sharex=True, squeeze=False,
        )
        for axis, model in zip(axes.ravel(), models, strict=False):
            group = frame.loc[frame["model"] == model].sort_values("timestamp")
            axis.plot(group["timestamp"], group["potencia_mw"], label="Observed")
            axis.plot(group["timestamp"], group["0.5"], label="Median forecast")
            if {"0.1", "0.9"}.issubset(group.columns):
                axis.fill_between(
                    group["timestamp"], group["0.1"], group["0.9"],
                    alpha=0.2, label="q10–q90",
                )
            axis.set_title(model)
            axis.legend()
            axis.grid(alpha=0.25)
        fig.suptitle(f"{asset_id} — {date.date()}")
        fig.tight_layout()
        path = self.output_dir / f"forecast_{asset_id}_{date:%Y%m%d}.png"
        fig.savefig(path, dpi=200, bbox_inches="tight")
        plt.close(fig)
        return path
