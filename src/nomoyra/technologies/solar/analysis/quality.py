"""Solar operational-history and GHI threshold quality diagnostics."""
from __future__ import annotations

import numpy as np
import pandas as pd


class SolarDataQuality:
    OPERATING_THRESHOLD_MW = 0.05
    MINIMUM_OPERATING_MONTHS = 18
    HOURS_PER_MONTH = 730
    VARIABLES = (
        "potencia_mw", "ghi", "t_air", "hr",
        "wind_speed", "pressure", "precip_mm",
    )
    GHI_THRESHOLDS = (0, 5, 10, 50, 100)

    def operational_history(self, generation: pd.DataFrame) -> pd.DataFrame:
        rows = []
        for asset_id, group in generation.groupby("item_id", sort=True):
            active = group.loc[
                group["potencia_mw"] > self.OPERATING_THRESHOLD_MW, "timestamp"
            ]
            start, end = active.min(), active.max()
            hours = (
                (end - start).total_seconds() / 3600 + 1
                if pd.notna(start) else 0.0
            )
            rows.append({
                "item_id": asset_id,
                "inicio_real": start,
                "fin_real": end,
                "meses_operativos": round(hours / self.HOURS_PER_MONTH, 1),
            })
        return pd.DataFrame(rows)

    def split_operating_history(
        self, generation: pd.DataFrame
    ) -> tuple[pd.DataFrame, list[str], list[str]]:
        report = self.operational_history(generation)
        included = report.loc[
            report["meses_operativos"] >= self.MINIMUM_OPERATING_MONTHS, "item_id"
        ].tolist()
        excluded = report.loc[
            report["meses_operativos"] < self.MINIMUM_OPERATING_MONTHS, "item_id"
        ].tolist()
        return (
            generation.loc[generation["item_id"].isin(included)].reset_index(drop=True),
            included, excluded,
        )

    @staticmethod
    def valid_days(frame: pd.DataFrame) -> pd.DataFrame:
        data = frame.copy()
        data["date"] = pd.to_datetime(data["timestamp"]).dt.date
        rows = []
        for asset_id, group in data.groupby("item_id", sort=True):
            daily = group.groupby("date")["potencia_mw"]
            total = daily.ngroups
            clean = int(daily.apply(lambda values: values.notna().all()).sum())
            any_valid = int(daily.apply(lambda values: values.notna().any()).sum())
            rows.append({
                "item_id": asset_id, "dias_totales": total,
                "dias_limpios": clean, "dias_con_alguna_NaN": total - clean,
                "dias_todo_NaN": total - any_valid,
                "horas_validas": int(group["potencia_mw"].notna().sum()),
                "horas_NaN": int(group["potencia_mw"].isna().sum()),
                "pct_dias_limpios": 100 * clean / total if total else np.nan,
            })
        return pd.DataFrame(rows).sort_values(
            "dias_totales", ascending=False
        ).reset_index(drop=True)

    def ghi_threshold_sensitivity(
        self,
        unified: pd.DataFrame,
        thresholds: tuple[float, ...] = GHI_THRESHOLDS,
    ) -> tuple[pd.DataFrame, pd.Series]:
        missing = set(self.VARIABLES) - set(unified.columns)
        if missing:
            raise ValueError(f"Unified data missing columns: {sorted(missing)}")
        covariates = self.VARIABLES[1:]
        output, counts = {}, {}
        for threshold in thresholds:
            selected = unified.loc[unified["ghi"] > threshold]
            counts[threshold] = len(selected)
            matrices = []
            for _, group in selected.groupby("item_id"):
                valid = group[list(self.VARIABLES)].dropna()
                if len(valid) >= 100:
                    matrices.append(
                        valid.corr(method="spearman")
                        .loc["potencia_mw", list(covariates)].to_numpy()
                    )
            if not matrices:
                raise ValueError(f"No plant has 100 complete rows for GHI > {threshold}")
            output[threshold] = np.median(np.asarray(matrices), axis=0)
        result = pd.DataFrame(output, index=covariates).round(3)
        result.columns = [f"GHI>{threshold}" for threshold in thresholds]
        return result, pd.Series(counts, name="rows")
