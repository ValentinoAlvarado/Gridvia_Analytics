import numpy as np
import pandas as pd

from nomoyra.technologies.solar.analysis.scorecard import SolarForecastScorecard


def test_scorecard_preserves_notebook_metrics_and_plant_aggregations():
    quantiles = (0.1, 0.5, 0.9)
    rows = []
    for asset, offset, capacity in (("A", 0.0, 2.0), ("B", 0.2, 4.0)):
        for hour in range(48):
            actual = float(hour % 12) / 10 + offset
            row = {
                "item_id": asset,
                "timestamp": pd.Timestamp("2025-01-01") + pd.Timedelta(hours=hour),
                "model": "WeightedEnsemble",
                "potencia_mw": actual,
                "mean": actual + 0.03,
                "0.5": actual + 0.05,
            }
            for quantile, error in ((0.1, 0.12), (0.5, 0.05), (0.9, 0.08)):
                row[str(quantile)] = actual + error
            rows.append(row)

    scorecard = SolarForecastScorecard().evaluate(
        pd.DataFrame(rows), {"A": 2.0, "B": 4.0}, quantiles
    )
    assert set(scorecard.by_asset.columns) == {
        "model", "item_id", "nMAE", "nRMSE", "WQL", "SQL", "R", "n"
    }
    assert scorecard.by_asset["n"].eq(48).all()
    assert np.isfinite(scorecard.by_asset[["nMAE", "nRMSE", "WQL", "SQL", "R"]]).all().all()
    assert len(scorecard.mean_by_model) == 1
    assert len(scorecard.median_by_model) == 1
