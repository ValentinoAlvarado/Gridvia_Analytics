"""Taylor statistics and diagram for per-plant solar forecasts."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd


@dataclass(frozen=True, slots=True)
class TaylorSummary:
    sigma_observed: float
    by_model: pd.DataFrame
    by_asset: pd.DataFrame
    observed_by_asset: pd.DataFrame


class TaylorStatistics:
    MINIMUM_PAIRS = 30

    @staticmethod
    def per_asset(
        actual: np.ndarray, predicted: np.ndarray
    ) -> tuple[float, float, float]:
        valid = np.isfinite(actual) & np.isfinite(predicted)
        y, forecast = actual[valid], predicted[valid]
        if len(y) < 2 or np.std(y) == 0 or np.std(forecast) == 0:
            raise ValueError("Taylor statistics require nonconstant paired observations")
        sigma = float(np.std(forecast, ddof=1))
        correlation = float(np.corrcoef(y, forecast)[0, 1])
        centered = float(np.sqrt(np.mean(
            ((forecast - forecast.mean()) - (y - y.mean())) ** 2
        )))
        return sigma, correlation, centered

    def calculate(
        self, predictions: pd.DataFrame, capacity_by_asset: dict[str, float],
        reference_model: str = "WeightedEnsemble",
    ) -> TaylorSummary:
        reference = predictions.loc[predictions["model"] == reference_model]
        observed = []
        observed_rows = []
        for asset, group in reference.groupby("item_id"):
            capacity = capacity_by_asset.get(str(asset))
            values = group["potencia_mw"].dropna().to_numpy(float)
            if capacity and len(values) >= 2:
                sigma_observed = float(np.std(values, ddof=1) / capacity)
                observed.append(sigma_observed)
                observed_rows.append({
                    "item_id": asset, "sigma_observed": sigma_observed,
                    "n_observed": len(values),
                })
        if not observed:
            raise ValueError(f"No observations for reference model {reference_model}")
        rows = []
        for (model, asset), group in predictions.groupby(["model", "item_id"]):
            capacity = capacity_by_asset.get(str(asset))
            if not capacity or capacity <= 0:
                continue
            actual = group["potencia_mw"].to_numpy(float) / capacity
            predicted = group["0.5"].to_numpy(float) / capacity
            valid = np.isfinite(actual) & np.isfinite(predicted)
            if valid.sum() < self.MINIMUM_PAIRS:
                continue
            sigma, corr, centered = self.per_asset(actual[valid], predicted[valid])
            rows.append({
                "model": model, "item_id": asset, "sigma_pred": sigma,
                "R": corr, "cRMSD": centered, "n": int(valid.sum()),
            })
        by_asset = pd.DataFrame(rows)
        if by_asset.empty:
            raise ValueError("No model/asset group met the Taylor sample threshold")
        by_model = by_asset.groupby("model", as_index=False).agg(
            sigma_pred=("sigma_pred", "median"), R=("R", "median"),
            cRMSD=("cRMSD", "median"), n_plantas=("item_id", "nunique"),
        )
        observed_by_asset = pd.DataFrame(observed_rows)
        return TaylorSummary(
            float(np.median(observed)), by_model, by_asset, observed_by_asset
        )


class TaylorDiagramPlotter:
    def plot(self, summary: TaylorSummary, output: str | Path) -> Path:
        import matplotlib.pyplot as plt

        destination = Path(output)
        destination.parent.mkdir(parents=True, exist_ok=True)
        figure, axis = plt.subplots(subplot_kw={"projection": "polar"}, figsize=(9, 7))
        for _, row in summary.by_model.iterrows():
            axis.scatter(
                np.arccos(np.clip(row["R"], -1, 1)), row["sigma_pred"],
                s=65, label=row["model"],
            )
        axis.scatter(0, summary.sigma_observed, marker="*", s=150, label="Observed")
        axis.set_theta_zero_location("E")
        axis.set_theta_direction(-1)
        axis.set_thetamin(0)
        axis.set_thetamax(180)
        axis.legend(loc="upper left", bbox_to_anchor=(1.02, 1))
        axis.set_title("Taylor diagram — Solar PV")
        figure.tight_layout()
        figure.savefig(destination, dpi=200, bbox_inches="tight")
        plt.close(figure)
        return destination

    def plot_by_asset(
        self, summary: TaylorSummary, output_dir: str | Path
    ) -> list[Path]:
        """Create one Taylor polar plot per plant, preserving per-plant statistics."""
        import matplotlib.pyplot as plt

        root = Path(output_dir)
        root.mkdir(parents=True, exist_ok=True)
        outputs = []
        observed = summary.observed_by_asset.set_index("item_id")
        for asset, group in summary.by_asset.groupby("item_id"):
            if asset not in observed.index:
                continue
            sigma = float(observed.loc[asset, "sigma_observed"])
            figure, axis = plt.subplots(
                figsize=(7, 6), subplot_kw={"projection": "polar"}
            )
            axis.scatter(0, sigma, marker="*", s=150, label="Observed")
            for _, row in group.iterrows():
                angle = np.arccos(np.clip(float(row["R"]), -1, 1))
                axis.scatter(
                    angle, float(row["sigma_pred"]), s=55,
                    label=str(row["model"]),
                )
            axis.set_theta_zero_location("E")
            axis.set_theta_direction(-1)
            axis.set_thetamin(0)
            axis.set_thetamax(180)
            axis.set_title(f"Taylor diagram — {asset}")
            axis.legend(loc="upper left", bbox_to_anchor=(1.02, 1), fontsize=7)
            figure.tight_layout()
            destination = root / f"taylor_{asset}.png"
            figure.savefig(destination, dpi=200, bbox_inches="tight")
            plt.close(figure)
            outputs.append(destination)
        return outputs
