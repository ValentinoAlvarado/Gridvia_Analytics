"""Orchestrate already-acquired solar datasets without embedding notebook logic."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from gridvia.technologies.solar.data import PhysicalCleaner, TemporalValidator
from gridvia.technologies.solar.models.walkforward import WalkForwardRunner


@dataclass
class SolarPreparedData:
    generation: pd.DataFrame
    meteorology: pd.DataFrame
    static_features: pd.DataFrame
    unified: pd.DataFrame


class SolarForecastingPipeline:
    """Prepare, validate and model the solar generation dataset.

    Acquisition is intentionally separate: source adapters are run by the
    notebook or another orchestration layer, then their DataFrames are passed
    here. This keeps credentials/network access out of model-training logic.
    """

    def __init__(self, cfg) -> None:
        self.cfg = cfg
        self.prepared: SolarPreparedData | None = None

    def prepare(
        self,
        generation: pd.DataFrame,
        meteorology: pd.DataFrame,
        static_features: pd.DataFrame,
    ) -> SolarPreparedData:
        if "item_id" not in static_features or static_features.empty:
            raise ValueError("static_features must contain plant item_id values")
        generation_ids = set(generation["item_id"].unique())
        static_ids = set(static_features["item_id"].unique())
        missing_static = sorted(generation_ids - static_ids)
        if missing_static:
            raise ValueError(
                "Static solar metadata is missing for generation series: "
                f"{missing_static}"
            )

        nominal = static_features.set_index("item_id")["pot_inst_mw"].to_dict()
        cleaner = PhysicalCleaner(self.cfg, nominal)
        generation = cleaner.filter_inclusion(generation)
        included_ids = set(generation["item_id"].unique())
        if not included_ids:
            raise ValueError(
                "No solar plants satisfy the configured minimum operating-history criterion"
            )
        meteorology = meteorology.loc[
            meteorology["item_id"].isin(included_ids)
        ].copy()
        static_features = static_features.loc[
            static_features["item_id"].isin(included_ids)
        ].copy()

        frequency = self.cfg.get("resolucion", {}).get("coes_salida", "1h")
        validator = TemporalValidator(freq=frequency)
        unified = validator.unify(generation, meteorology)
        unified = cleaner.clean(unified)
        unified = validator.validate(unified)

        self.prepared = SolarPreparedData(
            generation=generation,
            meteorology=meteorology,
            static_features=static_features,
            unified=unified,
        )
        return self.prepared

    def fit_walkforward(self) -> dict:
        if self.prepared is None:
            raise RuntimeError(
                "Call prepare() with validated datasets before fit_walkforward()"
            )
        return WalkForwardRunner(self.cfg).run(
            self.prepared.unified, self.prepared.static_features
        )
