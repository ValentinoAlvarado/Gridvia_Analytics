"""Public solar analysis facade composed from independently testable services."""
from __future__ import annotations

from nomoyra.technologies.solar.analysis.reporting import ResearchTableRenderer
from nomoyra.technologies.solar.analysis.services import (
    SolarDataAccessMixin,
    SolarExperimentAnalysisMixin,
    SolarExplainabilityMixin,
    SolarForecastAnalysisMixin,
    SolarPlottingMixin,
)
from nomoyra.technologies.solar.analysis.visualization import SolarVisualization


class SolarAnalysisWorkflow(
    SolarDataAccessMixin,
    SolarForecastAnalysisMixin,
    SolarExplainabilityMixin,
    SolarExperimentAnalysisMixin,
    SolarPlottingMixin,
):
    """Coordinate focused analysis services over saved solar research artifacts."""

    def __init__(self, research: object) -> None:
        self.research = research
        self.config = research.config
        self.output_dir = research.analysis_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.tables = ResearchTableRenderer(self.output_dir)
        self.plots = SolarVisualization(self.output_dir)
