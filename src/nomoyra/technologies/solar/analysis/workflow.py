"""Reusable solar analytics over cached Parquet outputs and saved predictors."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from nomoyra.applications.energy_management.flexible_load import FlexibleLoadController
from nomoyra.data.sources.elevation import OpenElevationSource
from nomoyra.technologies.solar.analysis.diagnostics import SolarForecastDiagnostics
from nomoyra.technologies.solar.analysis.importance import (
    SolarPermutationImportance,
    SolarShapAnalyzer,
)
from nomoyra.technologies.solar.analysis.mbcn_diagnostics import MBCnDiagnostics
from nomoyra.technologies.solar.analysis.quality import SolarDataQuality
from nomoyra.technologies.solar.analysis.reporting import ResearchTableRenderer
from nomoyra.technologies.solar.analysis.smart_persistence import SmartPersistenceAudit
from nomoyra.technologies.solar.analysis.taylor import (
    TaylorDiagramPlotter,
    TaylorStatistics,
)
from nomoyra.technologies.solar.analysis.visualization import SolarVisualization
from nomoyra.technologies.solar.data.cloud_cover import ERA5CloudCoverReader
from nomoyra.technologies.solar.experiments.cold_start import SolarColdStartEvaluator
from nomoyra.technologies.solar.experiments.conditions import ThreeConditionExperiment
from nomoyra.technologies.solar.experiments.statistical_tests import PairedForecastTests
from nomoyra.technologies.solar.experiments.terrain import TerrainRuggednessAnalyzer


class SolarAnalysisWorkflow:
    """Analysis-only façade. It never calls source downloads or model training."""

    def __init__(self, research: object) -> None:
        self.research = research
        self.config = research.config
        self.output_dir = research.analysis_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.tables = ResearchTableRenderer(self.output_dir)
        self.plots = SolarVisualization(self.output_dir)

    def predictions(self) -> pd.DataFrame:
        return self.research.load_predictions()

    def unified(self) -> pd.DataFrame:
        return self.research.prepare().unified

    def static_features(self) -> pd.DataFrame:
        return self.research.build_static_features()

    def capacities(self) -> dict[str, float]:
        return self.static_features().set_index("item_id")["pot_inst_mw"].to_dict()

    def quality_reports(self) -> tuple[pd.DataFrame, pd.DataFrame]:
        generation = self.research.consolidate_generation()
        quality = SolarDataQuality()
        operating = quality.operational_history(generation)
        valid_days = quality.valid_days(self.unified())
        operating.to_csv(self.output_dir / "operational_history.csv", index=False)
        valid_days.to_csv(self.output_dir / "valid_days_by_plant.csv", index=False)
        return operating, valid_days

    def ghi_threshold_sensitivity(self) -> tuple[pd.DataFrame, pd.Series]:
        table, sizes = SolarDataQuality().ghi_threshold_sensitivity(self.unified())
        table.to_csv(self.output_dir / "ghi_threshold_spearman.csv")
        sizes.to_csv(self.output_dir / "ghi_threshold_sample_sizes.csv")
        return table, sizes

    def correlation_eda(self) -> tuple[pd.DataFrame, pd.DataFrame]:
        return self.plots.correlation_eda(self.unified())

    def leaderboard(self) -> pd.DataFrame:
        result = SolarForecastDiagnostics(self.capacities()).leaderboard(
            self.predictions()
        )
        result.to_csv(self.output_dir / "leaderboard_by_asset.csv", index=False)
        self.tables.render(
            result,
            "leaderboard_by_asset",
            "Walk-forward normalized errors by model and plant",
        )
        return result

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

    def taylor(self):
        result = TaylorStatistics().calculate(
            self.predictions(), self.capacities()
        )
        result.by_model.to_csv(self.output_dir / "taylor_summary.csv", index=False)
        result.by_asset.to_csv(self.output_dir / "taylor_by_plant.csv", index=False)
        TaylorDiagramPlotter().plot(
            result, self.output_dir / "taylor_diagram.png"
        )
        return result

    def forecast_day(self, asset_id: str, day: str | None = None) -> Path:
        return self.plots.forecast_day(self.predictions(), asset_id, day)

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

    def mbcn_diagnostics(self) -> pd.DataFrame:
        from nomoyra.technologies.solar.bias_correction.mbcn import COVARS

        era5 = self.unified()
        raw_dir = self.research.raw_openmeteo
        corrected_dir = self.research.models / "biascorr_v1"
        per_asset = {}
        for asset_id in sorted(era5["item_id"].unique()):
            raw_path = raw_dir / f"{asset_id}.parquet"
            corrected_path = corrected_dir / f"{asset_id}_corr.parquet"
            if not raw_path.is_file() or not corrected_path.is_file():
                continue
            reference = era5.loc[
                era5["item_id"] == asset_id
            ].set_index("timestamp")
            raw = pd.read_parquet(raw_path).set_index("timestamp")
            corrected = pd.read_parquet(corrected_path)
            per_asset[str(asset_id)] = MBCnDiagnostics().compare(
                reference[COVARS], raw, corrected
            )
        result = MBCnDiagnostics.median_summary(per_asset)
        result.to_csv(self.output_dir / "mbcn_distribution_diagnostics.csv", index=False)
        return result

    def permutation_importance(self) -> pd.DataFrame:
        from autogluon.timeseries import TimeSeriesDataFrame, TimeSeriesPredictor

        fits = sorted(
            (self.research.models / "walkforward_v1" / "fits").glob("fit_*/predictor.pkl")
        )
        if not fits:
            raise FileNotFoundError("No saved AutoGluon predictor fits")
        predictor = TimeSeriesPredictor.load(str(fits[-1].parent))
        unified = self.unified()
        columns = [
            "item_id", "timestamp", "potencia_mw",
            *self.config["modelo"]["covariables"],
        ]
        test = TimeSeriesDataFrame.from_data_frame(
            unified[columns].dropna(),
            id_column="item_id",
            timestamp_column="timestamp",
            static_features_df=self.static_features().set_index("item_id"),
        )
        return SolarPermutationImportance().run(
            predictor, test, self.output_dir, subsample_size=500
        )

    def shap(self) -> dict:
        from autogluon.timeseries import TimeSeriesPredictor

        fits = sorted(
            (self.research.models / "walkforward_v1" / "fits").glob("fit_*/predictor.pkl")
        )
        if not fits:
            raise FileNotFoundError("No saved AutoGluon predictor fits")
        predictor = TimeSeriesPredictor.load(str(fits[-1].parent))
        return SolarShapAnalyzer().run(
            predictor,
            self.unified(),
            self.static_features(),
            self.research.models / "autogluon_v1",
        )

    def smart_persistence_audit(
        self, predictions: pd.DataFrame | str | Path
    ) -> tuple[pd.DataFrame, dict[str, float]]:
        baseline = (
            pd.read_parquet(predictions)
            if isinstance(predictions, (str, Path))
            else predictions
        )
        ensemble = self.predictions()
        ensemble = ensemble.loc[ensemble["model"] == "WeightedEnsemble"]
        result, summary = SmartPersistenceAudit().compare(
            ensemble, baseline, self.capacities()
        )
        result.to_csv(self.output_dir / "smart_persistence_audit.csv", index=False)
        pd.Series(summary).to_json(
            self.output_dir / "smart_persistence_audit_summary.json", indent=2
        )
        return result, summary

    def three_conditions(
        self, prediction_files: dict[str, str | Path]
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
        from nomoyra.evaluation.metrics.forecasting import ForecastMetrics

        metric = ForecastMetrics(
            tuple(self.config["modelo"]["quantiles"]), seasonal_period=24
        )
        experiment = ThreeConditionExperiment(metric, self.capacities())
        results = experiment.evaluate_files(prediction_files)
        tests = experiment.paired_wilcoxon(results)
        results.to_csv(self.output_dir / "three_condition_results.csv", index=False)
        tests.to_csv(self.output_dir / "three_condition_wilcoxon.csv", index=False)
        return results, tests

    def cold_start(
        self,
        predictor_dir: str | Path,
        history: pd.DataFrame,
        future_covariates: pd.DataFrame,
        static_features: pd.DataFrame,
    ) -> pd.DataFrame:
        result = SolarColdStartEvaluator(predictor_dir).predict(
            history, future_covariates, static_features
        )
        destination = (
            self.research.models / "coldstart_extra" / "coldstart_predictions.parquet"
        )
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists():
            raise FileExistsError(f"Cold-start output preserved: {destination}")
        result.to_parquet(destination, index=False)
        return result

    def terrain(self) -> tuple[pd.DataFrame, dict[str, float]]:
        nmae = self.config["analysis"]["terrain_nmae_table1"]
        source = OpenElevationSource(
            self.config.path("raw") / "elevation_cache"
        )
        result = TerrainRuggednessAnalyzer(source).analyze(
            self.static_features(), nmae
        )
        result.to_csv(self.output_dir / "tri_vs_nmae.csv", index=False)
        if len(result) < 3:
            raise ValueError("TRI association requires at least three plant records")
        from scipy.stats import pearsonr, spearmanr

        rho, p_s = spearmanr(result["TRI_m"], result["nMAE"])
        r_value, p_p = pearsonr(result["TRI_m"], result["nMAE"])
        return result, {
            "spearman_rho": float(rho), "spearman_p": float(p_s),
            "pearson_r": float(r_value), "pearson_p": float(p_p),
        }

    def flexible_load(
        self, asset_id: str = "CLEMESI", day: str | None = None
    ) -> pd.DataFrame:
        predictions = self.predictions()
        if day is None:
            selected_day, forecast = FlexibleLoadController.select_day(
                predictions, asset_id
            )
        else:
            selected_day = pd.Timestamp(day).normalize()
            selected = predictions.loc[
                (predictions["item_id"] == asset_id)
                & (predictions["model"] == "WeightedEnsemble")
            ].copy()
            selected["timestamp"] = pd.to_datetime(selected["timestamp"])
            selected = selected.loc[
                selected["timestamp"].dt.normalize() == selected_day
            ]
            forecast = selected.set_index(
                selected["timestamp"].dt.hour
            ).reindex(range(24))
        controller = FlexibleLoadController()
        simulation = controller.simulate(forecast)
        simulation.insert(0, "hour", range(24))
        controller.plot(
            simulation,
            asset_id,
            str(selected_day.date()),
            self.output_dir / f"flexible_load_{asset_id}_{selected_day:%Y%m%d}.png",
        )
        simulation.to_csv(
            self.output_dir / f"flexible_load_{asset_id}_{selected_day:%Y%m%d}.csv",
            index=False,
        )
        return simulation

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
