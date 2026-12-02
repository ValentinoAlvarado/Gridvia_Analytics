"""Pearson correlation scorer for AutoGluon time-series predictors."""
from __future__ import annotations

import numpy as np
from autogluon.timeseries.metrics import TimeSeriesScorer


class PearsonR(TimeSeriesScorer):
    """Mean per-series Pearson correlation over point predictions.

    This is a reporting metric (e.g. Taylor-diagram input), not the primary
    optimization metric. Constant or undersized series are skipped.
    """

    needs_quantile = False
    greater_is_better_internal = True
    optimum = 1.0

    def compute_metric(self, data_future, predictions, target, **kwargs) -> float:
        y_true = data_future[target]
        prediction_column = "mean" if "mean" in predictions else "0.5"
        y_pred = predictions[prediction_column]
        correlations = []

        for item_id in y_true.index.get_level_values("item_id").unique():
            actual = y_true.loc[item_id].to_numpy(dtype=float)
            predicted = y_pred.loc[item_id].to_numpy(dtype=float)
            valid = np.isfinite(actual) & np.isfinite(predicted)
            if valid.sum() < 2:
                continue
            actual = actual[valid]
            predicted = predicted[valid]
            if np.std(actual) == 0 or np.std(predicted) == 0:
                continue
            correlations.append(float(np.corrcoef(actual, predicted)[0, 1]))

        return float(np.mean(correlations)) if correlations else 0.0
