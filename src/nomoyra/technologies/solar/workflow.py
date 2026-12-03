"""Solar research orchestration with resumable acquisition and preparation stages."""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pandas as pd

from nomoyra.core.cache import ArtifactCache
from nomoyra.core.config import Config
from nomoyra.technologies.solar.data import PhysicalCleaner, PlantConsolidator
from nomoyra.technologies.solar.experiments.mbcn import SolarMBCnExperiment
from nomoyra.technologies.solar.features.static import StaticFeatureBuilder
from nomoyra.technologies.solar.pipelines.forecasting import (
    SolarForecastingPipeline,
    SolarPreparedData,
)
from nomoyra.technologies.solar.sources.coes import COESDownloader
from nomoyra.technologies.solar.sources.era5 import ERA5Downloader
from nomoyra.technologies.solar.sources.fichas import FichaDownloader
from nomoyra.technologies.solar.sources.openmeteo import OpenMeteoHistoricalDownloader


class SolarResearchWorkflow:
    """One entry point for the PV forecasting research problem.

    Existing raw files and model outputs remain in place. Legacy Parquets without
    manifests are adopted only after schema checks. Stale manifest-backed files
    are preserved and cause a clear error rather than being overwritten.
    """

    def __init__(self, config: Config) -> None:
        self.config = config
        self.experiment_id = str(config["experiment"]["id"])
        self.project_root = config.project_root
        self.raw_coes = config.path("coes_csv")
        self.raw_openmeteo = config.path("openmeteo")
        self.raw_era5 = config.path("era5_land")
        self.raw_tcc = config.path("era5_tcc")
        self.raw_fichas = config.path("fichas")
        self.processed = (
            config.path("processed") / "solar" / self.experiment_id
        )
        self.models = config.path("models")
        self.analysis_dir = self.models / "walkforward_v1" / "analysis"
        for directory in (
            self.processed, self.models, self.analysis_dir, self.raw_coes,
            self.raw_openmeteo, self.raw_tcc, self.raw_fichas,
        ):
            directory.mkdir(parents=True, exist_ok=True)
        self.cache = ArtifactCache(
            self.models / ".stage_cache" / self.experiment_id
        )
        self.pipeline = SolarForecastingPipeline(config)

    def _frame_stage(
        self,
        stage: str,
        destination: Path,
        inputs: list[Path],
        parameters: dict,
        builder: Callable[[], pd.DataFrame],
        required_columns: set[str],
    ) -> pd.DataFrame:
        if self.cache.is_current(stage, [destination], inputs, parameters):
            return pd.read_parquet(destination)
        if destination.is_file():
            if self.cache.has_manifest(stage):
                raise RuntimeError(
                    f"Stage output is stale and was preserved: {destination}. "
                    "Use a new experiment ID before rebuilding."
                )
            legacy = pd.read_parquet(destination)
            if not legacy.empty and required_columns.issubset(legacy.columns):
                self.cache.record(stage, [destination], inputs, parameters)
                return legacy
            raise RuntimeError(
                f"Existing legacy Parquet is invalid and was preserved: {destination}"
            )
        frame = builder()
        if frame.empty or not required_columns.issubset(frame.columns):
            raise ValueError(
                f"{stage} produced an empty frame or missed columns "
                f"{sorted(required_columns - set(frame.columns))}"
            )
        temporary = destination.with_name(f"{destination.stem}.tmp.parquet")
        frame.to_parquet(temporary, index=False)
        temporary.replace(destination)
        self.cache.record(stage, [destination], inputs, parameters)
        return frame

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

    def consolidate_generation(self) -> pd.DataFrame:
        inputs = self.acquire_coes()
        destination = self.processed / "generation.parquet"
        return self._frame_stage(
            "solar_coes_consolidation_v1",
            destination,
            inputs,
            {
                "mapping": "coes-solar-map-v1",
                "frequency": self.config["resolucion"]["coes_salida"],
            },
            lambda: PlantConsolidator(self.config).consolidate(),
            {"item_id", "timestamp", "potencia_mw"},
        )

    def filter_operating_history(self) -> pd.DataFrame:
        generation_path = self.processed / "generation.parquet"
        generation = self.consolidate_generation()
        destination = self.processed / "generation_operational.parquet"
        cleaner = PhysicalCleaner(self.config, {})
        return self._frame_stage(
            "solar_operating_history_v1",
            destination,
            [generation_path],
            {
                "generation_threshold_mw": self.config["limpieza"]["umbral_gen"],
                "minimum_operating_months": self.config["limpieza"]["umbral_meses"],
                "hours_per_month": 730,
            },
            lambda: cleaner.filter_inclusion(generation),
            {"item_id", "timestamp", "potencia_mw"},
        )

    def build_meteo_input(self) -> pd.DataFrame:
        generation = self.filter_operating_history()
        generation_path = self.processed / "generation_operational.parquet"
        destination = self.processed / "meteo_input.parquet"
        downloader = ERA5Downloader(project_dir=str(self.project_root))
        return self._frame_stage(
            "solar_meteo_input_v1",
            destination,
            [generation_path],
            {
                "gis_layer": 11,
                "minimum_generation_mw": self.config["limpieza"]["umbral_gen"],
                "coordinate_mapping": "osinergmin-solar-v1",
            },
            lambda: downloader.tabla_insumo(generation),
            {"item_id", "lat", "lon", "pot_inst_mw", "inicio_csv", "fin_csv"},
        )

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

    def process_era5(self) -> pd.DataFrame:
        meteo_input = self.build_meteo_input()
        files = self.acquire_era5()
        input_path = self.processed / "meteo_input.parquet"
        destination = self.processed / "meteorology.parquet"
        downloader = ERA5Downloader(project_dir=str(self.project_root))
        return self._frame_stage(
            "solar_era5_processing_v1",
            destination,
            [input_path, *files],
            {
                "timezone": "America/Lima",
                "utc_offset_hours": -5,
                "derived_variables": "era5-pv-weather-v1",
            },
            lambda: downloader.procesar(meteo_input),
            {
                "item_id", "timestamp", "ghi", "t_air", "hr",
                "wind_speed", "pressure", "precip_mm",
            },
        )

    def acquire_fichas(self) -> pd.DataFrame:
        downloader = FichaDownloader(self.config)
        report = downloader.download()
        downloader.validate()
        return report

    def build_static_features(self) -> pd.DataFrame:
        meteo_input = self.build_meteo_input()
        report = self.acquire_fichas()
        files = [
            Path(path) for path in report["path"].dropna()
            if Path(path).is_file()
        ]
        if not files:
            files = sorted(self.raw_fichas.glob("*.xls*"))
        destination = self.processed / "static_features.parquet"
        generation = pd.read_parquet(
            self.processed / "generation_operational.parquet"
        )
        builder = StaticFeatureBuilder(self.config)
        return self._frame_stage(
            "solar_static_features_v1",
            destination,
            [self.processed / "meteo_input.parquet", *files],
            {
                "technical_sheet_parser": "coes-pv-sheet-v1",
                "static_schema": "solar-static-v1",
                "elevation_provider": self.config["fuentes"]["elevacion"]["url"],
            },
            lambda: builder.build(generation, meteo_input),
            {
                "item_id", "pot_inst_mw", "tracking", "n_modulos",
                "modulo_tecnologia", "inversor_rendim_max",
                "latitude", "longitude", "altitude_m",
            },
        )

    def prepare(self) -> SolarPreparedData:
        generation = self.filter_operating_history()
        meteorology = self.process_era5()
        static = self.build_static_features()
        destination = self.processed / "generation_weather_clean.parquet"
        inputs = [
            self.processed / "generation_operational.parquet",
            self.processed / "meteorology.parquet",
            self.processed / "static_features.parquet",
        ]
        parameters = {
            "cleaning_mode": self.config["limpieza"]["mode"],
            "physical_cleaning": "pv-p-vs-ghi-v1",
            "frequency": self.config["resolucion"]["coes_salida"],
        }
        if self.cache.is_current(
            "solar_unified_dataset_v1", [destination], inputs, parameters
        ):
            unified = pd.read_parquet(destination)
            self.pipeline.prepared = SolarPreparedData(
                generation, meteorology, static, unified
            )
            return self.pipeline.prepared
        if destination.is_file():
            if self.cache.has_manifest("solar_unified_dataset_v1"):
                raise RuntimeError(
                    f"Unified solar dataset is stale and was preserved: {destination}"
                )
            unified = pd.read_parquet(destination)
            required = {
                "item_id", "timestamp", "potencia_mw",
                "ghi", "t_air", "hr", "wind_speed", "pressure", "precip_mm",
            }
            if not unified.empty and required.issubset(unified.columns):
                self.cache.record(
                    "solar_unified_dataset_v1", [destination], inputs, parameters
                )
                self.pipeline.prepared = SolarPreparedData(
                    generation, meteorology, static, unified
                )
                return self.pipeline.prepared
            raise RuntimeError(
                f"Legacy unified solar dataset is invalid and was preserved: {destination}"
            )
        prepared = self.pipeline.prepare(generation, meteorology, static)
        temporary = destination.with_name("generation_weather_clean.tmp.parquet")
        prepared.unified.to_parquet(temporary, index=False)
        temporary.replace(destination)
        self.cache.record(
            "solar_unified_dataset_v1", [destination], inputs, parameters
        )
        return prepared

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

    def correct_meteorology(self) -> dict:
        self.prepare()
        self.acquire_openmeteo()
        bias_config = self.config.get("bias_correction", {})
        runner = SolarMBCnExperiment(
            output_dir=self.models / "biascorr_v1",
            cache=self.cache,
            minimum_overlap=int(
                bias_config.get("minimum_overlap", 2_000)
            ),
            iterations=int(bias_config.get("iterations", 30)),
            seed=int(bias_config.get("seed", 1)),
        )
        return runner.run(
            self.pipeline.prepared.unified,
            self.raw_openmeteo,
            self.processed / "generation_weather_clean.parquet",
        )

    def acquire_cloud_cover(self):
        from nomoyra.technologies.solar.sources.era5_cloud import ERA5CloudCoverDownloader

        return ERA5CloudCoverDownloader(
            self.raw_tcc, self.project_root / ".cdsapirc"
        ).download(self.build_meteo_input())

    def run_walkforward(self) -> dict:
        if self.pipeline.prepared is None:
            self.prepare()
        return self.pipeline.fit_walkforward()

    def load_predictions(self) -> pd.DataFrame:
        directory = self.models / "walkforward_v1" / "preds"
        files = sorted(directory.glob("*.parquet"))
        if not files:
            raise FileNotFoundError(f"No walk-forward forecasts in {directory}")
        frames = []
        for path in files:
            frame = pd.read_parquet(path)
            required = {"item_id", "timestamp", "model", "potencia_mw", "0.5"}
            if required - set(frame.columns):
                raise ValueError(f"Invalid daily prediction file preserved: {path}")
            frames.append(frame)
        return pd.concat(frames, ignore_index=True)
