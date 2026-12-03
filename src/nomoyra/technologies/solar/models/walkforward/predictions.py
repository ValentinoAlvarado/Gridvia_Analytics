"""Idempotent daily prediction persistence for walk-forward experiments."""
from __future__ import annotations

import logging

import pandas as pd

from nomoyra.technologies.solar.models.walkforward.data import to_timeseries_frame


class DailyPredictionWriter:
    """Write one day's forecasts without overwriting valid or unrecognized output."""

    REQUIRED_COLUMNS = {
        "item_id", "timestamp", "model", "potencia_mw", "0.5"
    }

    def __init__(
        self, prediction_dir, artifact_cache, covariates: tuple[str, ...],
        prediction_length: int,
    ):
        self.prediction_dir = prediction_dir
        self.artifact_cache = artifact_cache
        self.covariates = covariates
        self.prediction_length = prediction_length

    def write(
        self,
        day: pd.Timestamp,
        base: pd.DataFrame,
        eligible_assets,
        static_features: pd.DataFrame,
        predictor,
        model_names: list[str],
        active_fit_path,
        data_hash: str,
        static_hash: str,
    ) -> bool:
        output_path = self.prediction_dir / f"{day:%Y%m%d}.parquet"
        stage = f"prediction_{day:%Y%m%d}"
        parameters = {
            "implementation": "nomoyra-walkforward-v2",
            "data_hash": data_hash,
            "static_hash": static_hash,
            "date": day.date().isoformat(),
            "models": list(model_names),
            "prediction_length": self.prediction_length,
            "covariates": list(self.covariates),
        }
        inputs = [active_fit_path]
        current = self.artifact_cache.is_current(
            stage, [output_path], inputs, parameters
        )
        if current:
            return False
        if output_path.is_file():
            if self.artifact_cache.has_manifest(stage):
                raise RuntimeError(
                    f"Daily prediction is stale and was preserved: {output_path}"
                )
            existing = pd.read_parquet(output_path)
            if existing.empty or not self.REQUIRED_COLUMNS.issubset(existing.columns):
                raise RuntimeError(
                    f"Legacy prediction schema is invalid and was preserved: "
                    f"{output_path}"
                )
            self.artifact_cache.record(stage, [output_path], inputs, parameters)
            return False

        context = base[
            (base["timestamp"] < day) & base["item_id"].isin(eligible_assets)
        ]
        future = base[
            (base["timestamp"] >= day)
            & (base["timestamp"] < day + pd.Timedelta(days=1))
            & base["item_id"].isin(eligible_assets)
        ]
        if future.empty:
            return False

        context_ts = to_timeseries_frame(context, static_features)
        future_covariates = to_timeseries_frame(
            future[["item_id", "timestamp", *self.covariates]],
            static_features,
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

        if not daily_predictions:
            return False
        combined = pd.concat(daily_predictions, ignore_index=True).merge(
            actual,
            on=["item_id", "timestamp"],
            how="left",
            validate="many_to_one",
        )
        combined["dia"] = day
        temporary = output_path.with_name(f"{output_path.stem}.tmp.parquet")
        combined.to_parquet(temporary, index=False)
        temporary.replace(output_path)
        self.artifact_cache.record(stage, [output_path], inputs, parameters)
        return True
