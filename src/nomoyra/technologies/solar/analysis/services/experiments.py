"""Research experiments beyond the core forecast scorecard."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from nomoyra.applications.energy_management.flexible_load import FlexibleLoadController
from nomoyra.data.sources.elevation import OpenElevationSource
from nomoyra.technologies.solar.experiments.cold_start import SolarColdStartEvaluator
from nomoyra.technologies.solar.experiments.conditions import ThreeConditionExperiment
from nomoyra.technologies.solar.experiments.terrain import TerrainRuggednessAnalyzer


class SolarExperimentAnalysisMixin:
    """Run explicit solar research experiments and save their outputs."""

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

    def cached_three_condition_results(self) -> pd.DataFrame:
        """Load the historical three-condition cache without retraining predictors."""
        import pickle

        path = self.research.models / "tres_condiciones_v1" / "nmae_3cond.pkl"
        if not path.is_file():
            raise FileNotFoundError(
                f"Three-condition result cache is not available: {path}"
            )
        with path.open("rb") as stream:
            result = pickle.load(stream)
        if not isinstance(result, pd.DataFrame):
            raise TypeError(f"Three-condition cache must contain a DataFrame: {type(result)}")
        required = {"fuente", "model", "item_id", "nMAE"}
        missing = required - set(result.columns)
        if missing:
            raise ValueError(
                f"Three-condition cache is missing columns: {sorted(missing)}"
            )
        return result

    def three_condition_tests(self, results: pd.DataFrame | None = None) -> pd.DataFrame:
        """Run the original paired ERA5/raw-OM/corrected-OM Wilcoxon comparisons."""
        frame = results if results is not None else self.cached_three_condition_results()
        tests = ThreeConditionExperiment.paired_wilcoxon(frame)
        tests.to_csv(self.output_dir / "three_condition_wilcoxon.csv", index=False)
        return tests
