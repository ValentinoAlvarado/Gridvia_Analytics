"""Distribution diagnostics for ERA5 versus raw/corrected Open-Meteo series."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import ks_2samp


class MBCnDiagnostics:
    CONTINUOUS = ("ghi", "t_air", "hr", "wind_speed", "pressure")

    @staticmethod
    def _indexed(frame: pd.DataFrame) -> pd.DataFrame:
        result = frame.set_index("timestamp") if "timestamp" in frame else frame.copy()
        result.index = pd.to_datetime(result.index)
        return result

    def compare(
        self, era5: pd.DataFrame, raw: pd.DataFrame, corrected: pd.DataFrame
    ) -> dict[str, dict[str, float]]:
        reference, raw_frame, corrected_frame = map(
            self._indexed, (era5, raw, corrected)
        )
        common = (
            reference.index.intersection(raw_frame.index)
            .intersection(corrected_frame.index)
        )
        if common.empty:
            raise ValueError("No common ERA5/Open-Meteo timestamps")
        reference, raw_frame, corrected_frame = (
            frame.loc[common] for frame in (reference, raw_frame, corrected_frame)
        )
        report = {}
        for variable in self.CONTINUOUS:
            report[variable] = {
                "ks_raw": float(ks_2samp(
                    raw_frame[variable].dropna(), reference[variable].dropna()
                ).statistic),
                "ks_corrected": float(ks_2samp(
                    corrected_frame[variable].dropna(), reference[variable].dropna()
                ).statistic),
            }
        reference_wet = reference.loc[
            reference["precip_mm"] > 0.1, "precip_mm"
        ].dropna()
        raw_wet = raw_frame.loc[
            raw_frame["precip_mm"] > 0.1, "precip_mm"
        ].dropna()
        corrected_wet = corrected_frame.loc[
            corrected_frame["precip_mm"] > 0.1, "precip_mm"
        ].dropna()
        report["precip_mm"] = {
            "dry_fraction_error_raw": float(abs(
                (raw_frame["precip_mm"] <= 0.1).mean()
                - (reference["precip_mm"] <= 0.1).mean()
            )),
            "dry_fraction_error_corrected": float(abs(
                (corrected_frame["precip_mm"] <= 0.1).mean()
                - (reference["precip_mm"] <= 0.1).mean()
            )),
            "ks_wet_intensity_raw": float(
                ks_2samp(raw_wet, reference_wet).statistic
            ) if len(raw_wet) and len(reference_wet) else float("nan"),
            "ks_wet_intensity_corrected": float(
                ks_2samp(corrected_wet, reference_wet).statistic
            ) if len(corrected_wet) and len(reference_wet) else float("nan"),
        }
        return report

    @staticmethod
    def median_summary(
        per_asset: dict[str, dict[str, dict[str, float]]]
    ) -> pd.DataFrame:
        rows = []
        variables = sorted({var for asset in per_asset.values() for var in asset})
        for variable in variables:
            metrics = {
                key for asset in per_asset.values()
                if variable in asset for key in asset[variable]
            }
            for metric in metrics:
                values = [
                    asset[variable][metric] for asset in per_asset.values()
                    if variable in asset and np.isfinite(asset[variable][metric])
                ]
                rows.append({
                    "variable": variable, "metric": metric,
                    "median": float(np.median(values)) if values else float("nan"),
                    "n_assets": len(values),
                })
        return pd.DataFrame(rows)
