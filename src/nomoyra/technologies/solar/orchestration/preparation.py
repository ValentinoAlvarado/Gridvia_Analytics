"""Solar dataset consolidation, physical cleaning and preparation stages."""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pandas as pd

from nomoyra.technologies.solar.data import PhysicalCleaner, PlantConsolidator
from nomoyra.technologies.solar.features.static import StaticFeatureBuilder
from nomoyra.technologies.solar.pipelines.forecasting import SolarPreparedData
from nomoyra.technologies.solar.sources.era5 import ERA5Downloader


class SolarPreparationMixin:
    """Prepare solar datasets without coupling acquisition to training."""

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
