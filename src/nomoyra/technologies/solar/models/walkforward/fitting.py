"""Safe loading or creation of one walk-forward predictor fit."""
from __future__ import annotations

import hashlib

import pandas as pd

from nomoyra.technologies.solar.models.walkforward.data import to_timeseries_frame


class WalkForwardFitManager:
    """Reuse recognized fits; never delete or replace an existing predictor folder."""

    def __init__(
        self,
        fit_dir,
        artifact_cache,
        *,
        prediction_length: int,
        eval_metric: str,
        seasonal_period: int,
        frequency: str,
        covariates: tuple[str, ...],
        preset: str,
        time_limit: float | None,
    ) -> None:
        self.fit_dir = fit_dir
        self.artifact_cache = artifact_cache
        self.prediction_length = prediction_length
        self.eval_metric = eval_metric
        self.seasonal_period = seasonal_period
        self.frequency = frequency
        self.covariates = covariates
        self.preset = preset
        self.time_limit = time_limit

    def load_or_fit(
        self,
        day: pd.Timestamp,
        context: pd.DataFrame,
        static_features: pd.DataFrame,
        data_hash: str,
        static_hash: str,
    ):
        fit_path = self.fit_dir / f"fit_{day:%Y%m%d}"
        predictor_file = fit_path / "predictor.pkl"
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
            "known_covariates": list(self.covariates),
            "preset": self.preset,
            "eval_metric": self.eval_metric,
            "seasonal_period": self.seasonal_period,
        }
        fit_current = self.artifact_cache.is_current(
            fit_stage, [fit_path], [], fit_parameters
        )

        loaded = trained = False
        if fit_path.exists():
            if not self.artifact_cache.has_manifest(fit_stage):
                raise RuntimeError(
                    f"Existing fit has no Nomoyra provenance manifest and was "
                    f"preserved without loading: {fit_path}"
                )
            if not fit_current:
                raise RuntimeError(
                    f"Existing fit is stale and was preserved: {fit_path}. "
                    "Use a new experiment ID after archiving the old fit."
                )
            if not predictor_file.is_file():
                raise RuntimeError(
                    f"Manifested fit has no predictor.pkl and was preserved: {fit_path}"
                )
            from autogluon.timeseries import TimeSeriesPredictor

            try:
                predictor = TimeSeriesPredictor.load(str(fit_path))
            except Exception as exc:
                raise RuntimeError(
                    f"Existing predictor could not be loaded and was preserved: "
                    f"{fit_path}"
                ) from exc
            loaded = True
        else:
            from autogluon.timeseries import TimeSeriesPredictor
            from autogluon.timeseries.configs.hyperparameter_presets import (
                get_hyperparameter_presets,
            )

            presets = get_hyperparameter_presets()
            if self.preset not in presets:
                raise ValueError(
                    f"Unknown AutoGluon preset {self.preset!r}; "
                    f"available: {sorted(presets)}"
                )
            predictor = TimeSeriesPredictor(
                prediction_length=self.prediction_length,
                target="potencia_mw",
                eval_metric=self.eval_metric,
                eval_metric_seasonal_period=self.seasonal_period,
                known_covariates_names=list(self.covariates),
                freq=self.frequency,
                path=str(fit_path),
                verbosity=1,
            )
            predictor.fit(
                train_data=to_timeseries_frame(context, static_features),
                hyperparameters=presets[self.preset],
                num_val_windows="auto",
                refit_every_n_windows="auto",
                time_limit=self.time_limit,
                enable_ensemble=True,
            )
            if not predictor_file.is_file():
                raise RuntimeError(
                    f"AutoGluon did not create predictor.pkl in {fit_path}"
                )
            self.artifact_cache.record(
                fit_stage, [fit_path], [], fit_parameters
            )
            trained = True

        return predictor, list(predictor.model_names()), fit_path, loaded, trained
