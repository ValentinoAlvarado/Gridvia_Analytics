"""Public solar research workflow assembled from focused orchestration phases."""
from __future__ import annotations

from pathlib import Path

from nomoyra.core.cache import ArtifactCache
from nomoyra.core.config import Config
from nomoyra.technologies.solar.orchestration import (
    SolarAcquisitionMixin,
    SolarModelingMixin,
    SolarPreparationMixin,
)
from nomoyra.technologies.solar.pipelines.forecasting import SolarForecastingPipeline


class SolarResearchWorkflow(
    SolarAcquisitionMixin, SolarPreparationMixin, SolarModelingMixin
):
    """One entry point over independently testable solar research services.

    Existing raw files, predictions and fitted predictors remain in place. Stale
    or unrecognized artifacts are preserved and cause explicit errors.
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
