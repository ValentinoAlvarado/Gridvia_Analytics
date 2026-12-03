"""Configurable expanding-window day-ahead solar forecast orchestration."""
from __future__ import annotations

import os

import pandas as pd

from nomoyra.core.cache import ArtifactCache
from nomoyra.technologies.solar.models.walkforward.data import WalkForwardDataset
from nomoyra.technologies.solar.models.walkforward.fitting import WalkForwardFitManager
from nomoyra.technologies.solar.models.walkforward.predictions import DailyPredictionWriter


class WalkForwardRunner:
    """Monthly refit / daily forecast runner that resumes recognized local fits."""

    def __init__(self, cfg) -> None:
        workflow = cfg["modelo"]["walkforward"]
        self.cfg = cfg
        self.prediction_length = int(workflow["prediction_length"])
        self.hist_min_dias = int(workflow["hist_min_dias"])
        self.stride_dias = int(workflow["stride_dias"])
        self.time_limit_fit = workflow.get("time_limit_fit")
        self.eval_metric = workflow.get("eval_metric", "SQL")
        self.eval_metric_seasonal_period = int(
            workflow.get("eval_metric_seasonal_period", 24)
        )
        self.preset = workflow.get("preset", "default")
        self.memory_limit = workflow.get("memory_limit_mb")
        self.covariates = tuple(cfg["modelo"]["covariables"])
        raw_frequency = cfg.get("resolucion", {}).get("coes_salida", "1h")
        self.frequency = "h" if raw_frequency in {"1h", "60min"} else raw_frequency
        self.experiment_dir = cfg.path("models")
        self.wf_dir = self.experiment_dir / "walkforward_v1"
        self.fit_dir = self.wf_dir / "fits"
        self.pred_dir = self.wf_dir / "preds"
        self.artifact_cache = ArtifactCache(self.wf_dir / ".artifact_cache")

    def run(self, largo_unificado: pd.DataFrame, df_static: pd.DataFrame) -> dict:
        """Run/resume expanding-window refits and daily predictions."""
        dataset = WalkForwardDataset.build(
            largo_unificado, df_static, self.covariates, self.hist_min_dias
        )
        self.fit_dir.mkdir(parents=True, exist_ok=True)
        self.pred_dir.mkdir(parents=True, exist_ok=True)
        if self.memory_limit is not None:
            os.environ["AUTOGLUON_MEMORY_LIMIT_MB"] = str(self.memory_limit)
        os.environ.setdefault("HF_HUB_OFFLINE", "1")

        fitter = WalkForwardFitManager(
            self.fit_dir,
            self.artifact_cache,
            prediction_length=self.prediction_length,
            eval_metric=self.eval_metric,
            seasonal_period=self.eval_metric_seasonal_period,
            frequency=self.frequency,
            covariates=self.covariates,
            preset=self.preset,
            time_limit=self.time_limit_fit,
        )
        writer = DailyPredictionWriter(
            self.pred_dir,
            self.artifact_cache,
            self.covariates,
            self.prediction_length,
        )
        predictor = None
        last_refit = None
        model_names: list[str] = []
        active_fit_path = None
        predictions_written = 0
        fits_loaded = 0
        fits_trained = 0

        for day in dataset.days:
            eligible = dataset.entry_dates[dataset.entry_dates <= day].index
            if len(eligible) == 0:
                continue
            should_refit = (
                predictor is None
                or last_refit is None
                or (day - last_refit).days >= self.stride_dias
            )
            if should_refit:
                context = dataset.frame[
                    (dataset.frame["timestamp"] < day)
                    & dataset.frame["item_id"].isin(eligible)
                ]
                (
                    predictor,
                    model_names,
                    active_fit_path,
                    loaded,
                    trained,
                ) = fitter.load_or_fit(
                    day,
                    context,
                    dataset.static_features,
                    dataset.data_hash,
                    dataset.static_hash,
                )
                fits_loaded += int(loaded)
                fits_trained += int(trained)
                last_refit = day

            if writer.write(
                day,
                dataset.frame,
                eligible,
                dataset.static_features,
                predictor,
                model_names,
                active_fit_path,
                dataset.data_hash,
                dataset.static_hash,
            ):
                predictions_written += 1

        return {
            "experiment_directory": str(self.experiment_dir),
            "fit_directory": str(self.fit_dir),
            "prediction_directory": str(self.pred_dir),
            "fits_loaded": fits_loaded,
            "fits_trained": fits_trained,
            "prediction_days_written": predictions_written,
            "models": model_names,
        }
