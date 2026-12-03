"""MBCn distribution checks and model feature-attribution analyses."""
from __future__ import annotations

import pandas as pd

from nomoyra.technologies.solar.analysis.importance import (
    SolarPermutationImportance,
    SolarShapAnalyzer,
)
from nomoyra.technologies.solar.analysis.mbcn_diagnostics import MBCnDiagnostics


class SolarExplainabilityMixin:
    """Run interpretability diagnostics against saved data and predictors."""

    def mbcn_diagnostics(self) -> pd.DataFrame:
        from nomoyra.technologies.solar.bias_correction.mbcn import COVARS

        era5 = self.unified()
        raw_dir = self.research.raw_openmeteo
        corrected_dir = self.research.models / "biascorr_v1"
        per_asset = {}
        for asset_id in sorted(era5["item_id"].unique()):
            raw_path = raw_dir / f"{asset_id}.parquet"
            corrected_path = corrected_dir / f"{asset_id}_corr.parquet"
            if not raw_path.is_file() or not corrected_path.is_file():
                continue
            reference = era5.loc[
                era5["item_id"] == asset_id
            ].set_index("timestamp")
            raw = pd.read_parquet(raw_path).set_index("timestamp")
            corrected = pd.read_parquet(corrected_path)
            per_asset[str(asset_id)] = MBCnDiagnostics().compare(
                reference[COVARS], raw, corrected
            )
        result = MBCnDiagnostics.median_summary(per_asset)
        result.to_csv(self.output_dir / "mbcn_distribution_diagnostics.csv", index=False)
        return result

    def permutation_importance(self) -> pd.DataFrame:
        from autogluon.timeseries import TimeSeriesDataFrame, TimeSeriesPredictor

        fits = sorted(
            (self.research.models / "walkforward_v1" / "fits").glob("fit_*/predictor.pkl")
        )
        if not fits:
            raise FileNotFoundError("No saved AutoGluon predictor fits")
        predictor = TimeSeriesPredictor.load(str(fits[-1].parent))
        unified = self.unified()
        columns = [
            "item_id", "timestamp", "potencia_mw",
            *self.config["modelo"]["covariables"],
        ]
        test = TimeSeriesDataFrame.from_data_frame(
            unified[columns].dropna(),
            id_column="item_id",
            timestamp_column="timestamp",
            static_features_df=self.static_features().set_index("item_id"),
        )
        return SolarPermutationImportance().run(
            predictor, test, self.output_dir, subsample_size=500
        )

    def shap(self) -> dict:
        from autogluon.timeseries import TimeSeriesPredictor

        fits = sorted(
            (self.research.models / "walkforward_v1" / "fits").glob("fit_*/predictor.pkl")
        )
        if not fits:
            raise FileNotFoundError("No saved AutoGluon predictor fits")
        predictor = TimeSeriesPredictor.load(str(fits[-1].parent))
        return SolarShapAnalyzer().run(
            predictor,
            self.unified(),
            self.static_features(),
            self.research.models / "autogluon_v1",
        )

    def mbcn_daylight_ghi(self) -> pd.DataFrame:
        """Compare daylight GHI distributions after joining each source by timestamp."""
        from scipy.stats import ks_2samp

        reference = self.unified()
        raw_dir = self.research.raw_openmeteo
        corrected_dir = self.research.models / "biascorr_v1"
        rows = []
        for asset in sorted(reference["item_id"].unique()):
            raw_path = raw_dir / f"{asset}.parquet"
            corrected_path = corrected_dir / f"{asset}_corr.parquet"
            if not raw_path.is_file() or not corrected_path.is_file():
                continue
            era5 = reference.loc[
                reference["item_id"] == asset, ["timestamp", "ghi"]
            ].rename(columns={"ghi": "ghi_era5"})
            raw = pd.read_parquet(raw_path)[["timestamp", "ghi"]].rename(
                columns={"ghi": "ghi_raw"}
            )
            corrected = pd.read_parquet(corrected_path)[
                ["timestamp", "ghi"]
            ].rename(columns={"ghi": "ghi_corrected"})
            aligned = era5.merge(raw, on="timestamp", how="inner", validate="one_to_one")
            aligned = aligned.merge(
                corrected, on="timestamp", how="inner", validate="one_to_one"
            )
            daylight = aligned.loc[
                (aligned["ghi_era5"] > 0) & (aligned["ghi_raw"] > 0)
                & (aligned["ghi_corrected"] > 0)
            ].dropna()
            if daylight.empty:
                continue
            rows.append({
                "item_id": asset,
                "n_daylight": len(daylight),
                "ks_raw": float(ks_2samp(
                    daylight["ghi_raw"], daylight["ghi_era5"]
                ).statistic),
                "ks_corrected": float(ks_2samp(
                    daylight["ghi_corrected"], daylight["ghi_era5"]
                ).statistic),
            })
        result = pd.DataFrame(rows)
        if result.empty:
            raise ValueError("No timestamp-aligned daylight GHI overlap is available")
        result.to_csv(self.output_dir / "mbcn_daylight_ghi_ks.csv", index=False)
        return result
