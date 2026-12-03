"""Forecast diagnostics, scorecards, Taylor statistics and paired tests."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from nomoyra.technologies.solar.analysis.diagnostics import SolarForecastDiagnostics
from nomoyra.technologies.solar.analysis.plotting import SolarForecastPlotter
from nomoyra.technologies.solar.analysis.smart_persistence import SmartPersistenceAudit
from nomoyra.technologies.solar.analysis.taylor import TaylorDiagramPlotter, TaylorStatistics
from nomoyra.technologies.solar.data.cloud_cover import ERA5CloudCoverReader
from nomoyra.technologies.solar.experiments.statistical_tests import PairedForecastTests


class SolarForecastAnalysisMixin:
    """Compute diagnostics from persisted forecast outputs."""

    def scorecard(self):
        from nomoyra.technologies.solar.analysis.scorecard import SolarForecastScorecard

        return SolarForecastScorecard().evaluate(
            self.predictions(),
            self.capacities(),
            tuple(self.config["modelo"]["quantiles"]),
        )

    def leaderboard(self) -> pd.DataFrame:
        scorecard = self.scorecard()
        scorecard.by_asset.to_csv(
            self.output_dir / "leaderboard_by_asset.csv", index=False
        )
        scorecard.mean_by_model.to_csv(
            self.output_dir / "leaderboard_mean_by_model.csv"
        )
        scorecard.median_by_model.to_csv(
            self.output_dir / "leaderboard_median_by_model.csv"
        )
        self.tables.render(
            scorecard.median_by_model.reset_index(),
            "leaderboard_by_asset",
            "Walk-forward metrics — median across plants",
        )
        return scorecard.by_asset

    def reliability_and_hourly_error(self) -> tuple[pd.DataFrame, pd.DataFrame]:
        diagnostics = SolarForecastDiagnostics(self.capacities())
        predictions = self.predictions()
        reliability = diagnostics.reliability(
            predictions, tuple(self.config["modelo"]["quantiles"])
        )
        hourly = diagnostics.hourly_error(predictions)
        reliability.to_csv(self.output_dir / "quantile_reliability.csv", index=False)
        hourly.to_csv(self.output_dir / "nmae_by_hour.csv", index=False)
        return reliability, hourly

    def taylor(self, include_smart_persistence: bool = True):
        predictions = self.predictions()
        if include_smart_persistence:
            ensemble = predictions.loc[
                predictions["model"] == "WeightedEnsemble"
            ]
            baseline = SmartPersistenceAudit().build_baseline(
                self.unified(), self.static_features(),
                ensemble[["item_id", "timestamp"]],
            )
            baseline["model"] = "SmartPersistence"
            baseline = baseline.rename(columns={"sp_pred": "0.5"})
            predictions = pd.concat(
                [predictions, baseline], ignore_index=True, sort=False
            )
        result = TaylorStatistics().calculate(
            predictions, self.capacities()
        )
        result.by_model.to_csv(self.output_dir / "taylor_summary.csv", index=False)
        result.by_asset.to_csv(self.output_dir / "taylor_by_plant.csv", index=False)
        TaylorDiagramPlotter().plot(
            result, self.output_dir / "taylor_diagram.png"
        )
        return result

    def forecast_day(self, asset_id: str, day: str | None = None) -> Path:
        return self.plots.forecast_day(self.predictions(), asset_id, day)

    def taylor_by_asset(self, summary) -> list[Path]:
        return TaylorDiagramPlotter().plot_by_asset(
            summary, self.output_dir / "taylor_by_asset"
        )

    def cloud_regimes(self) -> pd.DataFrame:
        self.research.acquire_cloud_cover()
        cloud = ERA5CloudCoverReader().read_directory(
            self.config.path("era5_tcc")
        )
        config = self.config["modelo"]["nubosidad"]
        result = SolarForecastDiagnostics(self.capacities()).cloud_regimes(
            self.predictions(),
            cloud,
            bins=tuple(config["bins"]),
            labels=tuple(config["labels"]),
        )
        result.to_csv(self.output_dir / "nmae_by_cloud_regime.csv", index=False)
        return result

    def smart_persistence_audit(
        self, predictions: pd.DataFrame | str | Path | None = None
    ) -> tuple[pd.DataFrame, dict[str, float]]:
        ensemble = self.predictions()
        ensemble = ensemble.loc[ensemble["model"] == "WeightedEnsemble"]
        if predictions is None:
            baseline = SmartPersistenceAudit().build_baseline(
                self.unified(), self.static_features(),
                ensemble[["item_id", "timestamp"]],
            )
        else:
            baseline = (
                pd.read_parquet(predictions)
                if isinstance(predictions, (str, Path))
                else predictions
            )
        result, summary = SmartPersistenceAudit().compare(
            ensemble, baseline, self.capacities()
        )
        result.to_csv(self.output_dir / "smart_persistence_audit.csv", index=False)
        pd.Series(summary).to_json(
            self.output_dir / "smart_persistence_audit_summary.json", indent=2
        )
        return result, summary

    def paired_model_tests(self) -> pd.DataFrame:
        predictions = self.predictions()
        rows = []
        quantiles = tuple(self.config["modelo"]["quantiles"])
        for (asset_id, model), group in predictions.groupby(["item_id", "model"]):
            if model not in {"WeightedEnsemble", "DirectTabular", "Chronos2"}:
                continue
            ordered = group.sort_values("timestamp")
            actual = ordered["potencia_mw"].to_numpy(float)
            pinballs = []
            for quantile in quantiles:
                forecast = ordered[str(quantile)].to_numpy(float)
                valid = np.isfinite(actual) & np.isfinite(forecast)
                if not valid.any():
                    pinballs = []
                    break
                error = actual[valid] - forecast[valid]
                pinballs.append(float(np.mean(np.maximum(
                    quantile * error, (quantile - 1) * error
                ))))
            naive = pd.Series(actual).shift(24).to_numpy()
            valid_naive = np.isfinite(actual) & np.isfinite(naive)
            if not pinballs or not valid_naive.any():
                score = float("nan")
            else:
                scale = float(np.mean(np.abs(actual[valid_naive] - naive[valid_naive])))
                score = (
                    2 * float(np.mean(pinballs)) / scale
                    if scale > 0 else float("nan")
                )
            rows.append({"item_id": asset_id, "model": model, "SQL": score})
        results = pd.DataFrame(rows)
        results.to_csv(self.output_dir / "sql_by_asset_model.csv", index=False)
        tests = PairedForecastTests.compare(
            results,
            "WeightedEnsemble",
            ("DirectTabular", "Chronos2"),
            condition_column="model",
            value_column="SQL",
        )
        tests.to_csv(self.output_dir / "sql_wilcoxon.csv", index=False)
        return tests

    def model_asset_heatmap(self) -> Path:
        return SolarForecastPlotter(self.output_dir).model_asset_heatmap(
            self.predictions(), self.capacities()
        )

    def reliability_plot(self) -> Path:
        reliability, _ = self.reliability_and_hourly_error()
        return SolarForecastPlotter(self.output_dir).reliability(reliability)

    def hourly_error_plot(self) -> Path:
        _, hourly = self.reliability_and_hourly_error()
        return SolarForecastPlotter(self.output_dir).hourly_error(hourly)

    def cloud_regime_plots(self, regimes: pd.DataFrame | None = None):
        table = regimes if regimes is not None else self.cloud_regimes()
        return SolarForecastPlotter(self.output_dir).cloud_regimes(table)

    def permutation_importance_plot(self) -> Path:
        path = self.output_dir / "permutation_importance.parquet"
        if not path.is_file():
            raise FileNotFoundError(path)
        return SolarForecastPlotter(self.output_dir).permutation_importance(
            pd.read_parquet(path)
        )

    def smart_persistence_coverage(self) -> pd.DataFrame:
        ensemble = self.predictions()
        ensemble = ensemble.loc[ensemble["model"] == "WeightedEnsemble"]
        baseline = SmartPersistenceAudit().build_baseline(
            self.unified(), self.static_features(),
            ensemble[["item_id", "timestamp"]],
        )
        rows = []
        for asset, group in ensemble.groupby("item_id"):
            base = baseline.loc[baseline["item_id"] == asset]
            rows.append({
                "item_id": asset,
                "ensemble_rows": len(group),
                "baseline_rows": len(base),
                "common_rows": len(
                    group.merge(
                        base.drop(columns=["potencia_mw"]),
                        on=["item_id", "timestamp"], how="inner"
                    )
                ),
                "valid_common_rows": len(
                    group.merge(
                        base.drop(columns=["potencia_mw"]),
                        on=["item_id", "timestamp"], how="inner"
                    ).dropna(subset=["potencia_mw", "0.5", "sp_pred"])
                ),
            })
        result = pd.DataFrame(rows)
        result.to_csv(self.output_dir / "smart_persistence_coverage.csv", index=False)
        return result
