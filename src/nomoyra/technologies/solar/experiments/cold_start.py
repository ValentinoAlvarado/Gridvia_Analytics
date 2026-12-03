"""Cold-start inference for solar plants absent from a saved model fit."""
from __future__ import annotations

from pathlib import Path

import pandas as pd


class SolarColdStartEvaluator:
    def __init__(self, predictor_dir: str | Path) -> None:
        self.predictor_dir = Path(predictor_dir)

    def predict(
        self, history: pd.DataFrame, future_covariates: pd.DataFrame,
        static_features: pd.DataFrame, model_names: tuple[str, ...] | None = None,
    ) -> pd.DataFrame:
        from autogluon.timeseries import TimeSeriesDataFrame, TimeSeriesPredictor

        if not self.predictor_dir.is_dir():
            raise FileNotFoundError(self.predictor_dir)
        required = {"item_id", "timestamp"}
        if required - set(history) or required - set(future_covariates):
            raise ValueError("History and covariates require item_id/timestamp")
        static = static_features.set_index("item_id")
        if set(history["item_id"].unique()) != set(future_covariates["item_id"].unique()):
            raise ValueError("History/future covariates must reference the same assets")
        predictor = TimeSeriesPredictor.load(str(self.predictor_dir))
        context = TimeSeriesDataFrame.from_data_frame(
            history, id_column="item_id", timestamp_column="timestamp",
            static_features_df=static,
        )
        future = TimeSeriesDataFrame.from_data_frame(
            future_covariates, id_column="item_id", timestamp_column="timestamp",
            static_features_df=static,
        )
        results = []
        for model in model_names or tuple(predictor.model_names()):
            prediction = predictor.predict(
                context, known_covariates=future, model=model
            ).reset_index()
            prediction["model"] = model
            results.append(prediction)
        return pd.concat(results, ignore_index=True)
