"""External data acquisition responsibilities for the solar domain."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from nomoyra.data.sources.coes_generation import COESDownloader
from nomoyra.technologies.solar.sources.era5 import ERA5Downloader
from nomoyra.technologies.solar.sources.fichas import FichaDownloader
from nomoyra.technologies.solar.sources.openmeteo import OpenMeteoHistoricalDownloader


class SolarAcquisitionMixin:
    """Acquire provider data; processing and model fitting live elsewhere."""

    def acquire_coes(self) -> list[Path]:
        period = self.config["periodo"]
        start = pd.Timestamp(period["inicio"])
        end = pd.Timestamp(period["fin"])
        months = pd.period_range(start, end, freq="M")
        expected = [
            self.raw_coes / f"solar_{month.year}_{month.month:02d}.csv"
            for month in months
        ]
        missing = [
            path for path in expected
            if not path.is_file() or path.stat().st_size <= 2_000
        ]
        if missing:
            COESDownloader(
                raw_dir=self.raw_coes,
                anio_ini=start.year,
                mes_ini=start.month,
                anio_fin=end.year,
                mes_fin=end.month,
                cookie_path=self.project_root / "cookie.txt",
            ).download()
        invalid = [
            path for path in expected
            if not path.is_file() or path.stat().st_size <= 2_000
        ]
        if invalid:
            raise RuntimeError(f"COES monthly exports are missing/incomplete: {invalid}")
        return expected

    def acquire_era5(self) -> list[Path]:
        meteo_input = self.build_meteo_input()
        downloader = ERA5Downloader(project_dir=str(self.project_root))
        downloader.descargar(meteo_input)
        files = [
            self.raw_era5 / f"{asset_id}.nc"
            for asset_id in meteo_input["item_id"].astype(str)
        ]
        missing = [
            path for path in files
            if not path.is_file() or path.stat().st_size <= 10_000
        ]
        if missing:
            raise RuntimeError(f"ERA5-Land files are missing/incomplete: {missing}")
        return files

    def acquire_fichas(self) -> pd.DataFrame:
        downloader = FichaDownloader(self.config)
        report = downloader.download()
        downloader.validate()
        return report

    def acquire_openmeteo(self) -> pd.DataFrame:
        static = self.build_static_features()
        period = self.config["periodo"]
        start = max(pd.Timestamp("2022-01-01"), pd.Timestamp(period["inicio"]))
        end = pd.Timestamp(period["fin"])
        downloader = OpenMeteoHistoricalDownloader(
            raw_dir=self.raw_openmeteo,
            start_date=start.strftime("%Y-%m-%d"),
            end_date=end.strftime("%Y-%m-%d"),
            cache_path=self.project_root / ".om_cache",
        )
        return downloader.download(static)

    def acquire_cloud_cover(self):
        from nomoyra.technologies.solar.sources.era5_cloud import ERA5CloudCoverDownloader

        return ERA5CloudCoverDownloader(
            self.raw_tcc, self.project_root / ".cdsapirc"
        ).download(self.build_meteo_input())
