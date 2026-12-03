"""Focused plots for solar forecast diagnostics and physical-quality inspection."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


class SolarForecastPlotter:
    """Render forecast, cloud-regime, shutdown and terrain diagnostics."""

    def __init__(self, output_dir: str | Path) -> None:
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def model_asset_heatmap(
        self, predictions: pd.DataFrame, capacity_by_asset: dict[str, float]
    ) -> Path:
        import matplotlib.pyplot as plt
        import seaborn as sns

        rows = []
        for (model, asset), group in predictions.groupby(["model", "item_id"]):
            capacity = capacity_by_asset.get(str(asset))
            if not capacity or capacity <= 0:
                continue
            actual = group["potencia_mw"].to_numpy(float)
            forecast = group["0.5"].to_numpy(float)
            valid = np.isfinite(actual) & np.isfinite(forecast)
            if valid.any():
                rows.append({
                    "model": model,
                    "item_id": asset,
                    "nMAE": float(np.mean(np.abs(actual[valid] - forecast[valid])) / capacity),
                })
        scores = pd.DataFrame(rows)
        if scores.empty:
            raise ValueError("No valid model/asset pairs for the nMAE heatmap")
        pivot = scores.pivot(index="model", columns="item_id", values="nMAE")
        order = (
            "WeightedEnsemble", "DirectTabular", "Chronos2",
            "Chronos2SmallFineTuned", "ChronosWithRegressor[bolt_small]",
            "TemporalFusionTransformer", "DeepAR", "RecursiveTabular",
            "SeasonalNaive", "AutoETS", "DynamicOptimizedTheta",
        )
        selected = [name for name in order if name in pivot.index]
        pivot = pivot.reindex(selected + [name for name in pivot.index if name not in selected])
        fig, axis = plt.subplots(
            figsize=(max(7, 0.8 * pivot.shape[1] + 2), max(4, 0.5 * pivot.shape[0] + 1.5)),
            facecolor="white",
        )
        sns.heatmap(
            pivot, cmap="YlOrRd", annot=True, fmt=".3f",
            annot_kws={"size": 8}, linewidths=0.4, linecolor="white",
            cbar_kws={"label": "nMAE"}, ax=axis,
        )
        axis.set_title("nMAE by model and solar plant — walk-forward")
        fig.tight_layout()
        path = self.output_dir / "heatmap_nmae_modelos_plantas.png"
        fig.savefig(path, dpi=200, bbox_inches="tight")
        fig.savefig(path.with_suffix(".pdf"), bbox_inches="tight")
        plt.close(fig)
        scores.to_csv(self.output_dir / "nmae_by_model_and_plant.csv", index=False)
        return path

    def reliability(self, frame: pd.DataFrame) -> Path:
        import matplotlib.pyplot as plt

        if frame.empty:
            raise ValueError("Reliability table is empty")
        figure, axis = plt.subplots(figsize=(7, 6))
        for model, group in frame.groupby("model"):
            group = group.sort_values("quantile")
            axis.plot(group["quantile"], group["coverage"], marker="o", label=model)
        axis.plot([0, 1], [0, 1], linestyle="--", color="black", label="Ideal calibration")
        axis.set(xlim=(0, 1), ylim=(0, 1), xlabel="Nominal quantile", ylabel="Empirical coverage")
        axis.set_title("Quantile reliability — solar day-ahead forecasts")
        axis.grid(alpha=0.25)
        axis.legend(fontsize=7)
        figure.tight_layout()
        path = self.output_dir / "calibracion_cuantilica.png"
        figure.savefig(path, dpi=200, bbox_inches="tight")
        figure.savefig(path.with_suffix(".pdf"), bbox_inches="tight")
        plt.close(figure)
        return path

    def hourly_error(self, frame: pd.DataFrame) -> Path:
        import matplotlib.pyplot as plt

        if frame.empty:
            raise ValueError("Hourly error table is empty")
        figure, axis = plt.subplots(figsize=(10, 5))
        for model, group in frame.groupby("model"):
            group = group.sort_values("hour")
            axis.plot(group["hour"], group["nMAE"], marker="o", label=model)
        axis.set(xlabel="Hour of day", ylabel="nMAE", xticks=range(24))
        axis.set_title("Normalized forecast error by hour")
        axis.grid(alpha=0.25)
        axis.legend(fontsize=7)
        figure.tight_layout()
        path = self.output_dir / "error_por_hora.png"
        figure.savefig(path, dpi=200, bbox_inches="tight")
        figure.savefig(path.with_suffix(".pdf"), bbox_inches="tight")
        plt.close(figure)
        return path

    def cloud_regimes(self, frame: pd.DataFrame) -> tuple[Path, Path]:
        import matplotlib.pyplot as plt
        import seaborn as sns

        if frame.empty:
            raise ValueError("Cloud-regime score table is empty")
        labels = ["Despejado", "Parc. Nublado", "Muy Nublado"]
        pivot = frame.pivot(index="model", columns="regime", values="nMAE")
        columns = [name for name in labels if name in pivot.columns]
        pivot = pivot.reindex(columns=columns)
        figure, axis = plt.subplots(figsize=(7, 5.5), facecolor="white")
        sns.heatmap(
            pivot * 100, cmap="YlOrRd", annot=True, fmt=".2f",
            linewidths=0.4, linecolor="white",
            cbar_kws={"label": "nMAE (%)"}, ax=axis,
        )
        axis.set_title("nMAE by model and ERA5 total-cloud-cover regime")
        figure.tight_layout()
        heatmap = self.output_dir / "heatmap_nmae_nubosidad.png"
        figure.savefig(heatmap, dpi=200, bbox_inches="tight")
        figure.savefig(heatmap.with_suffix(".pdf"), bbox_inches="tight")
        plt.close(figure)

        top = pivot.mean(axis=1).nsmallest(3).index
        selected = frame.loc[frame["model"].isin(top)].copy()
        selected["regime"] = pd.Categorical(
            selected["regime"], categories=labels, ordered=True
        )
        figure, axis = plt.subplots(figsize=(8, 5), facecolor="white")
        width = 0.22
        x = np.arange(len(labels))
        for index, model in enumerate(top):
            values = (
                selected.loc[selected["model"] == model]
                .set_index("regime")["nMAE"].reindex(labels) * 100
            )
            offset = (index - (len(top) - 1) / 2) * width
            axis.bar(x + offset, values.to_numpy(), width, label=model)
        axis.set_xticks(x, labels)
        axis.set_ylabel("nMAE (%)")
        axis.set_title("Three best models by cloud-cover regime")
        axis.legend(fontsize=8)
        axis.grid(axis="y", alpha=0.25)
        figure.tight_layout()
        bars = self.output_dir / "barras_nmae_nubosidad_top3.png"
        figure.savefig(bars, dpi=200, bbox_inches="tight")
        figure.savefig(bars.with_suffix(".pdf"), bbox_inches="tight")
        plt.close(figure)
        return heatmap, bars

    def stopped_day_diagnostics(
        self,
        raw_generation: pd.DataFrame,
        unified: pd.DataFrame,
        capacity_by_asset: dict[str, float],
        ghi_threshold: float = 200.0,
        minimum_sunny_off_fraction: float = 0.80,
        output_dir: str | Path | None = None,
    ) -> tuple[pd.DataFrame, list[Path]]:
        import matplotlib.pyplot as plt

        required = {"item_id", "timestamp", "potencia_mw"}
        if required - set(raw_generation.columns):
            raise ValueError("Raw generation must contain item_id, timestamp and potencia_mw")
        weather = unified.drop(columns=["potencia_mw"], errors="ignore")
        frame = weather.merge(
            raw_generation[["item_id", "timestamp", "potencia_mw"]],
            on=["item_id", "timestamp"], how="inner", validate="one_to_one",
        )
        frame["timestamp"] = pd.to_datetime(frame["timestamp"], errors="raise")
        frame["date"] = frame["timestamp"].dt.normalize()
        frame["capacity_mw"] = frame["item_id"].map(capacity_by_asset)
        sunny = frame.loc[frame["ghi"] >= ghi_threshold].copy()
        sunny["off"] = sunny["potencia_mw"] < sunny["capacity_mw"] * 0.01
        daily = sunny.groupby(["item_id", "date"], as_index=False).agg(
            sunny_hours=("off", "size"), off_hours=("off", "sum")
        )
        daily["off_fraction"] = daily["off_hours"] / daily["sunny_hours"]
        stopped = daily.loc[
            daily["off_fraction"] >= minimum_sunny_off_fraction
        ].copy()
        root = Path(output_dir) if output_dir else self.output_dir
        root.mkdir(parents=True, exist_ok=True)
        figures = []
        variables = (
            ("potencia_mw", "Generation"),
            ("ghi", "GHI"),
            ("t_air", "Air temperature"),
            ("hr", "Relative humidity"),
            ("wind_speed", "Wind speed"),
        )
        for asset, group in stopped.groupby("item_id"):
            dates = sorted(group["date"].tolist())
            target = dates[0]
            start, end = target - pd.Timedelta(days=3), target + pd.Timedelta(days=4)
            sample = frame.loc[
                (frame["item_id"] == asset)
                & (frame["timestamp"] >= start)
                & (frame["timestamp"] < end)
            ].sort_values("timestamp")
            if sample.empty:
                continue
            figure, axis = plt.subplots(figsize=(14, 5.5))
            for column, label in variables:
                series = sample[column].astype(float)
                low, high = series.min(), series.max()
                normalized = (series - low) / (high - low) if high > low else series * 0
                axis.plot(sample["timestamp"], normalized, label=label)
            for date in dates:
                axis.axvspan(
                    pd.Timestamp(date), pd.Timestamp(date) + pd.Timedelta(days=1),
                    color="red", alpha=0.15,
                )
            axis.set_ylim(-0.05, 1.05)
            axis.set_ylabel("Locally normalized [0, 1]")
            axis.set_title(f"{asset} — first suspected full-day shutdown: {target.date()}")
            axis.legend(ncol=5, fontsize=8)
            axis.grid(alpha=0.25)
            figure.tight_layout()
            path = root / f"stopped_day_{asset}_{target:%Y%m%d}.png"
            figure.savefig(path, dpi=200, bbox_inches="tight")
            plt.close(figure)
            figures.append(path)
        stopped.to_csv(root / "stopped_days_by_plant.csv", index=False)
        return stopped, figures

    def terrain_association(
        self, frame: pd.DataFrame, statistics: dict[str, float]
    ) -> Path:
        import matplotlib.pyplot as plt

        if len(frame) < 3:
            raise ValueError("TRI association requires at least three plant records")
        figure, axis = plt.subplots(figsize=(5.5, 4.5))
        axis.scatter(frame["TRI_m"], frame["nMAE"] * 100, s=32)
        for _, row in frame.iterrows():
            axis.annotate(
                str(row.get("item_id", row.get("planta", ""))),
                (row["TRI_m"], row["nMAE"] * 100),
                fontsize=7, xytext=(3, 2), textcoords="offset points",
            )
        if statistics["pearson_p"] < 0.10:
            slope, intercept = np.polyfit(frame["TRI_m"], frame["nMAE"] * 100, 1)
            x_values = np.linspace(frame["TRI_m"].min(), frame["TRI_m"].max(), 50)
            axis.plot(x_values, slope * x_values + intercept, linestyle="--")
        axis.set(xlabel="Riley terrain ruggedness index (m)", ylabel="nMAE (%)")
        axis.set_title("Terrain ruggedness versus solar forecast error")
        figure.tight_layout()
        path = self.output_dir / "tri_vs_nmae.png"
        figure.savefig(path, dpi=200, bbox_inches="tight")
        figure.savefig(self.output_dir / "tri_vs_nmae.pdf", bbox_inches="tight")
        plt.close(figure)
        return path

    def permutation_importance(self, frame: pd.DataFrame) -> Path:
        import matplotlib.pyplot as plt

        if frame.empty:
            raise ValueError("Permutation-importance table is empty")
        models = list(frame["model"].drop_duplicates())
        columns = 3
        rows = int(np.ceil(len(models) / columns))
        figure, axes = plt.subplots(
            rows, columns, figsize=(5.5 * columns, 4 * rows),
            squeeze=False, facecolor="white",
        )
        for axis, model in zip(axes.ravel(), models, strict=False):
            selected = frame.loc[frame["model"] == model].sort_values("importance")
            axis.barh(
                selected["feature"], selected["importance"],
                color=np.where(selected["importance"] >= 0, "steelblue", "firebrick"),
                edgecolor="black", linewidth=0.5,
            )
            axis.axvline(0, color="black", linewidth=0.7)
            axis.set_title(model, fontsize=9)
            axis.set_xlabel("Change in validation score")
        for axis in axes.ravel()[len(models):]:
            axis.set_visible(False)
        figure.suptitle("Meteorological permutation importance by model")
        figure.tight_layout()
        path = self.output_dir / "perm_importance_por_modelo.png"
        figure.savefig(path, dpi=200, bbox_inches="tight")
        figure.savefig(path.with_suffix(".pdf"), bbox_inches="tight")
        plt.close(figure)
        return path
