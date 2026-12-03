"""Paired statistical tests for solar model/condition comparisons."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import wilcoxon


class PairedForecastTests:
    @staticmethod
    def compare(
        frame: pd.DataFrame, reference: str, alternatives: tuple[str, ...],
        condition_column: str = "fuente", asset_column: str = "item_id",
        value_column: str = "nMAE", strata: tuple[str, ...] = (),
    ) -> pd.DataFrame:
        pivot = frame.pivot_table(
            index=[*strata, asset_column], columns=condition_column,
            values=value_column, aggfunc="first",
        )
        if reference not in pivot:
            raise KeyError(f"Reference missing: {reference}")
        rows = []
        for alternative in alternatives:
            if alternative not in pivot:
                raise KeyError(f"Alternative missing: {alternative}")
            pair = pivot[[reference, alternative]].dropna()
            x, y = pair[reference].to_numpy(), pair[alternative].to_numpy()
            if len(pair) < 2 or np.allclose(x, y):
                statistic, pvalue = float("nan"), float("nan")
            else:
                test = wilcoxon(x, y)
                statistic, pvalue = float(test.statistic), float(test.pvalue)
            rows.append({
                "reference": reference, "alternative": alternative,
                "n_pairs": len(pair), "statistic": statistic, "p_value": pvalue,
            })
        return pd.DataFrame(rows)
