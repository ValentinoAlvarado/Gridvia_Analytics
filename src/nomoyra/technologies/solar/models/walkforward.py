"""Expanding-window day-ahead backtesting using AutoGluon TimeSeries."""
from __future__ import annotations

import hashlib
import logging
import os
import shutil
from pathlib import Path

import pandas as pd

from nomoyra.core.cache import ArtifactCache


class WalkForwardRunner:
    """Monthly refit / daily forecast runner that resumes established local fits."""

    def __init__(self, cfg) -> None:
        workflow = cfg["modelo"]["walkforward"]
        self.cfg = cfg
        self.prediction_length = int(workflow["prediction_length"])
        self.hist_min_dias = int(workflow["hist_min_dias"])
        self.stride_dias = int(workflow["stride_dias"])
        self.time_limit_fit = workflow.get("time_limit_fit")
        self.eval_metric = workflow.get("eval_metric", "SQL")
        self.eval_metric_seasonal_period = int(workflow.get("eval_metric_seasonal_period", 24))
        self.preset = workflow.get("preset", "default")
        self.memory_limit = workflow.get("memory_limit_mb")
        self.covariates = list(cfg["modelo"]["covariables"])
        raw_frequency = cfg.get("resolucion", {}).get("coes_salida", "1h")
        self.frequency = "h" if raw_frequency in {"1h", "60min"} else raw_frequency

        # This path deliberately preserves the pre-refactor model store.
        # Existing fit_YYYYMMDD predictors and daily Parquets are reused here.
        self.experiment_dir = cfg.path("models")
        self.wf_dir = self.experiment_dir / "walkforward_v1"
        self.fit_dir = self.wf_dir / "fits"
        self.pred_dir = self.wf_dir / "preds"
        self.artifact_cache = ArtifactCache(self.wf_dir / ".artifact_cache")

    @staticmethod
    def _tsdf(frame: pd.DataFrame, static: pd.DataFrame):
        from autogluon.timeseries import TimeSeriesDataFrame

        item_ids = set(frame["item_id"].unique())
        indexed = static.set_index("item_id")
        missing = item_ids - set(indexed.index)
        if missing:
            raise ValueError(f"Static features missing item_ids: {sorted(missing)}")
        selected_static = indexed.loc[sorted(item_ids)].copy()
        return TimeSeriesDataFrame.from_data_frame(
            frame,
            id_column="item_id",
            timestamp_column="timestamp",
            static_features_df=selected_static,
        )

    @staticmethod
    def _release_and_remove(path: Path) -> None:
        """Close predictor log handlers before deleting a partial fit (Windows)."""
        for logger in [logging.getLogger(), *logging.Logger.manager.loggerDict.values()]:
            for handler in list(getattr(logger, "handlers", [])):
                base_filename = str(getattr(handler, "baseFilename", ""))
                if isinstance(handler, logging.FileHandler) and path.name in base_filename:
                    handler.close()
                    logger.removeHandler(handler)
        shutil.rmtree(path, ignore_errors=True)

    def run(self, largo_unificado: pd.DataFrame, df_static: pd.DataFrame) -> dict:
        """Run/resume expanding-window refits and daily forecasts.

        Existing predictors are loaded from models/walkforward_v1/fits and
        existing daily prediction Parquets are skipped.
        """
        required = {"item_id", "timestamp", "potencia_mw", *self.covariates}
        missing = required - set(largo_unificado.columns)
        if missing:
            raise ValueError(f"Walk-forward input is missing columns: {sorted(missing)}")
        if df_static.empty or "item_id" not in df_static:
            raise ValueError("df_static must contain at least one item_id row")
        if self.hist_min_dias <= 0 or self.stride_dias <= 0:
            raise ValueError("hist_min_dias and stride_dias must be positive")

        base = largo_unificado.copy()
        base["timestamp"] = pd.to_datetime(base["timestamp"], errors="raise")
        base = base.sort_values(["item_id", "timestamp"]).reset_index(drop=True)
        if base.empty:
            raise ValueError("Walk-forward input is empty")

        self.fit_dir.mkdir(parents=True, exist_ok=True)
        self.pred_dir.mkdir(parents=True, exist_ok=True)
        data_hash = hashlib.sha256(
            pd.util.hash_pandas_object(base, index=True).values.tobytes()
        ).hexdigest()
        static_hash = hashlib.sha256(
            pd.util.hash_pandas_object(
                df_static.sort_values("item_id").reset_index(drop=True),
                index=True,
            ).values.tobytes()
        ).hexdigest()

        if self.memory_limit is not None:
            os.environ["AUTOGLUON_MEMORY_LIMIT_MB"] = str(self.memory_limit)
        os.environ.setdefault("HF_HUB_OFFLINE", "1")

        from autogluon.timeseries import TimeSeriesPredictor
        from autogluon.timeseries.configs.hyperparameter_presets import (
            get_hyperparameter_presets,
        )

        presets = get_hyperparameter_presets()
        if self.preset not in presets:
            raise ValueError(
                f"Unknown AutoGluon preset {self.preset!r}; available: {sorted(presets)}"
            )
        hyperparameters = presets[self.preset]

        min_time = base["timestamp"].min().normalize()
        max_time = base["timestamp"].max().normalize()
        days = pd.date_range(
            min_time + pd.Timedelta(days=self.hist_min_dias),
            max_time - pd.Timedelta(days=1),
            freq="D",
        )
        entry_dates = (
            base.groupby("item_id")["timestamp"].min().dt.normalize()
            + pd.Timedelta(days=self.hist_min_dias)
        )

        predictor = None
        last_refit = None
        model_names = []
        predictions_written = 0
        fits_loaded = 0
        fits_trained = 0

        for day in days:
            eligible = entry_dates[entry_dates <= day].index
            if len(eligible) == 0:
                continue

            should_refit = (
                predictor is None
                or last_refit is None
                or (day - last_refit).days >= self.stride_dias
            )
            if should_refit:
                fit_path = self.fit_dir / f"fit_{day:%Y%m%d}"
                predictor_file = fit_path / "predictor.pkl"
                context = base[
                    (base["timestamp"] < day) & base["item_id"].isin(eligible)
                ]

                context_hash = hashlib.sha256(
                    pd.util.hash_pandas_object(context, index=True).values.tobytes()
                ).hexdigest()
                fit_stage = f"fit_{day:%Y%m%d}"
                fit_parameters = {
                    "implementation": "nomoyra-walkforward-v2",
                    "data_hash": data_hash,
                    "static_hash": static_hash,
                    "context_hash": context_hash,
                    "training_cutoff": day.isoformat(),
                    "prediction_length": self.prediction_length,
                    "frequency": self.frequency,
                    "known_covariates": self.covariates,
                    "preset": self.preset,
                    "eval_metric": self.eval_metric,
                    "seasonal_period": self.eval_metric_seasonal_period,
                }
                fit_current = self.artifact_cache.is_current(
                    fit_stage, [fit_path], [], fit_parameters
                )

                if fit_path.exists():
                    if self.artifact_cache.has_manifest(fit_stage) and not fit_current:
                        raise RuntimeError(
                            f"Existing fit is stale and was preserved: {fit_path}. "
                            "Use a new experiment ID after archiving the old fit."
                        )
                    if not predictor_file.is_file():
                        raise RuntimeError(
                            f"Existing fit is not a recognized AutoGluon predictor: "
                            f"{fit_path}; it was preserved."
                        )
                    try:
                        predictor = TimeSeriesPredictor.load(str(fit_path))
                    except Exception as exc:
                        raise RuntimeError(
                            f"Existing predictor could not be loaded and was preserved: "
                            f"{fit_path}"
                        ) from exc
                    if not fit_current:
                        self.artifact_cache.record(
                            fit_stage, [fit_path], [], fit_parameters
                        )
                    fits_loaded += 1
                else:
                    predictor = TimeSeriesPredictor(
                        prediction_length=self.prediction_length,
                        target="potencia_mw",
                        eval_metric=self.eval_metric,
                        eval_metric_seasonal_period=self.eval_metric_seasonal_period,
                        known_covariates_names=self.covariates,
                        freq=self.frequency,
                        path=str(fit_path),
                        verbosity=1,
                    )
                    predictor.fit(
                        train_data=self._tsdf(context, df_static),
                        hyperparameters=hyperparameters,
                        num_val_windows="auto",
                        refit_every_n_windows="auto",
                        time_limit=self.time_limit_fit,
                        enable_ensemble=True,
                    )
                    if not predictor_file.is_file():
                        raise RuntimeError(
                            f"AutoGluon did not create predictor.pkl in {fit_path}"
                        )
                    self.artifact_cache.record(
                        fit_stage, [fit_path], [], fit_parameters
                    )
                    fits_trained += 1

                last_refit = day
                model_names = predictor.model_names()
                active_fit_path = fit_path

            output_path = self.pred_dir / f"{day:%Y%m%d}.parquet"
            prediction_stage = f"prediction_{day:%Y%m%d}"
            prediction_parameters = {
                "implementation": "nomoyra-walkforward-v2",
                "data_hash": data_hash,
                "static_hash": static_hash,
                "date": day.date().isoformat(),
                "models": list(model_names),
                "prediction_length": self.prediction_length,
                "covariates": self.covariates,
            }
            prediction_inputs = [active_fit_path]
            prediction_current = self.artifact_cache.is_current(
                prediction_stage, [output_path], prediction_inputs,
                prediction_parameters,
            )
            if prediction_current:
                continue
            if output_path.is_file():
                if self.artifact_cache.has_manifest(prediction_stage):
                    raise RuntimeError(
                        f"Daily prediction is stale and was preserved: {output_path}"
                    )
                existing = pd.read_parquet(output_path)
                expected = {
                    "item_id", "timestamp", "model", "potencia_mw", "0.5"
                }
                if existing.empty or not expected.issubset(existing.columns):
                    raise RuntimeError(
                        f"Legacy prediction schema is invalid and was preserved: "
                        f"{output_path}"
                    )
                self.artifact_cache.record(
                    prediction_stage, [output_path], prediction_inputs,
                    prediction_parameters,
                )
                continue

            context = base[
                (base["timestamp"] < day) & base["item_id"].isin(eligible)
            ]
            future = base[
                (base["timestamp"] >= day)
                & (base["timestamp"] < day + pd.Timedelta(days=1))
                & base["item_id"].isin(eligible)
            ]
            if future.empty:
                continue

            context_ts = self._tsdf(context, df_static)
            future_covariates = self._tsdf(
                future[["item_id", "timestamp", *self.covariates]], df_static
            )
            actual = future[["item_id", "timestamp", "potencia_mw"]]
            daily_predictions = []

            for model_name in model_names:
                try:
                    prediction = predictor.predict(
                        context_ts,
                        known_covariates=future_covariates,
                        model=model_name,
                    ).reset_index()
                    prediction["model"] = model_name
                    daily_predictions.append(prediction)
                except Exception as exc:
                    logging.getLogger(__name__).warning(
                        "%s model %s failed: %s", day.date(), model_name, exc
                    )

            if daily_predictions:
                combined = pd.concat(daily_predictions, ignore_index=True).merge(
                    actual,
                    on=["item_id", "timestamp"],
                    how="left",
                    validate="many_to_one",
                )
                combined["dia"] = day
                temporary = output_path.with_name(
                    f"{output_path.stem}.tmp.parquet"
                )
                combined.to_parquet(temporary, index=False)
                temporary.replace(output_path)
                self.artifact_cache.record(
                    prediction_stage, [output_path], prediction_inputs,
                    prediction_parameters,
                )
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
