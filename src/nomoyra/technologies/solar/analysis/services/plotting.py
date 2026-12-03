"""Render modular visual outputs from solar analysis tables."""
from __future__ import annotations

import pandas as pd

from nomoyra.technologies.solar.analysis.plotting import SolarForecastPlotter


class SolarPlottingMixin:
    """Keep plot creation separate from diagnostic calculation."""

    def reliability_plot(self) -> str:
        reliability, _ = self.reliability_and_hourly_error()
        return str(SolarForecastPlotter(self.output_dir).reliability(reliability))

    def hourly_error_plot(self) -> str:
        _, hourly = self.reliability_and_hourly_error()
        return str(SolarForecastPlotter(self.output_dir).hourly_error(hourly))

    def model_asset_heatmap(self) -> str:
        return str(SolarForecastPlotter(self.output_dir).model_asset_heatmap(
            self.predictions(), self.capacities()
        ))

    def cloud_regime_plots(self, regimes: pd.DataFrame | None = None):
        table = regimes if regimes is not None else self.cloud_regimes()
        return SolarForecastPlotter(self.output_dir).cloud_regimes(table)

    def terrain_plot(self, result: pd.DataFrame, statistics: dict[str, float]) -> str:
        return str(SolarForecastPlotter(self.output_dir).terrain_association(
            result, statistics
        ))

    def export_research_tables(self) -> dict[str, tuple[str, str]]:
        outputs = {}
        leaderboard = self.leaderboard()
        scorecard = self.scorecard()
        outputs["leaderboard_mean"] = tuple(map(str, self.tables.render(
            scorecard.mean_by_model.reset_index(),
            "tabla_leaderboard_media",
            "Walk-forward leaderboard — mean across solar plants",
        )))
        outputs["leaderboard_median"] = tuple(map(str, self.tables.render(
            scorecard.median_by_model.reset_index(),
            "tabla_leaderboard_mediana",
            "Walk-forward leaderboard — median across solar plants",
        )))
        importance_path = self.output_dir / "permutation_importance.parquet"
        if importance_path.is_file():
            importance = pd.read_parquet(importance_path)
            outputs["permutation_importance"] = tuple(map(str, self.tables.render(
                importance, "tabla_perm_importance",
                "Meteorological permutation importance",
            )))
        cloud_path = self.output_dir / "nmae_by_cloud_regime.csv"
        if cloud_path.is_file():
            cloud = pd.read_csv(cloud_path)
            outputs["cloud_regime"] = tuple(map(str, self.tables.render(
                cloud, "tabla_nmae_nubosidad",
                "Solar forecast error by cloud regime",
            )))
        return outputs
