"""Read prepared solar datasets and produce data-quality summaries."""
from __future__ import annotations

import pandas as pd

from nomoyra.technologies.solar.analysis.quality import SolarDataQuality


class SolarDataAccessMixin:
    """Expose prepared datasets and solar-specific data-quality reports."""

    def predictions(self) -> pd.DataFrame:
        return self.research.load_predictions()

    def unified(self) -> pd.DataFrame:
        return self.research.prepare().unified

    def static_features(self) -> pd.DataFrame:
        return self.research.build_static_features()

    def capacities(self) -> dict[str, float]:
        return self.static_features().set_index("item_id")["pot_inst_mw"].to_dict()

    def quality_reports(self) -> tuple[pd.DataFrame, pd.DataFrame]:
        generation = self.research.consolidate_generation()
        quality = SolarDataQuality()
        operating = quality.operational_history(generation)
        valid_days = quality.valid_days(self.unified())
        operating.to_csv(self.output_dir / "operational_history.csv", index=False)
        valid_days.to_csv(self.output_dir / "valid_days_by_plant.csv", index=False)
        return operating, valid_days

    def ghi_threshold_sensitivity(self) -> tuple[pd.DataFrame, pd.Series]:
        table, sizes = SolarDataQuality().ghi_threshold_sensitivity(self.unified())
        table.to_csv(self.output_dir / "ghi_threshold_spearman.csv")
        sizes.to_csv(self.output_dir / "ghi_threshold_sample_sizes.csv")
        return table, sizes

    def correlation_eda(self) -> tuple[pd.DataFrame, pd.DataFrame]:
        return self.plots.correlation_eda(self.unified())

    def alignment_samples(self) -> dict[str, pd.DataFrame]:
        """Return the three fixed visual-alignment examples from the original notebook."""
        frame = self.unified()
        scenarios = {
            "RUBI — 2023-01-15": ("RUBI", "2023-01-15"),
            "CARHUAQUERO — 2024-08-15": ("CARHUAQUERO", "2024-08-15"),
            "YARUCAYA — 2022-11-20": ("YARUCAYA", "2022-11-20"),
        }
        output = {}
        for label, (asset, day) in scenarios.items():
            start = pd.Timestamp(day)
            selected = frame.loc[
                (frame["item_id"] == asset)
                & (frame["timestamp"] >= start)
                & (frame["timestamp"] < start + pd.Timedelta(days=1)),
                ["timestamp", "potencia_mw", "ghi", "t_air", "hr"],
            ]
            output[label] = selected.reset_index(drop=True)
        return output

    def stopped_day_diagnostics(self):
        """Recreate the notebook's ≥80%-of-sunny-hours full-day shutdown inspection."""
        from nomoyra.technologies.solar.analysis.plotting import SolarForecastPlotter

        return SolarForecastPlotter(self.output_dir).stopped_day_diagnostics(
            self.research.filter_operating_history(),
            self.unified(),
            self.capacities(),
            ghi_threshold=200.0,
            minimum_sunny_off_fraction=0.80,
        )

    def openmeteo_summary(self, asset_id: str = "TACNA") -> pd.DataFrame:
        """Describe a cached historical Open-Meteo series without downloading data."""
        path = self.research.raw_openmeteo / f"{asset_id}.parquet"
        if not path.is_file():
            raise FileNotFoundError(f"Open-Meteo cache not found: {path}")
        frame = pd.read_parquet(path)
        required = {
            "timestamp", "ghi", "t_air", "hr", "wind_speed", "pressure", "precip_mm"
        }
        missing = required - set(frame.columns)
        if missing:
            raise ValueError(f"Open-Meteo cache misses columns: {sorted(missing)}")
        summary = frame.drop(columns="timestamp").describe().T
        summary.insert(0, "asset_id", asset_id)
        summary.insert(1, "coverage_start", pd.to_datetime(frame["timestamp"]).min())
        summary.insert(2, "coverage_end", pd.to_datetime(frame["timestamp"]).max())
        return summary
