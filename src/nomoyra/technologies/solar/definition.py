"""Solar PV variable schema and technology module."""
from __future__ import annotations

from typing import Any

from nomoyra.core.contracts import TechnologyModule
from nomoyra.core.domain import (
    EnergyAsset,
    ExperimentSpec,
    TechnologyCode,
    VariableRole,
    VariableSpec,
)

SOLAR_VARIABLES = (
    VariableSpec(
        "potencia_mw", "MW", VariableRole.TARGET,
        "Active generation", "solar_pv",
    ),
    VariableSpec(
        "ghi", "W/m2", VariableRole.KNOWN_COVARIATE,
        "Global horizontal irradiance", "solar_radiation",
    ),
    VariableSpec(
        "t_air", "degC", VariableRole.KNOWN_COVARIATE,
        "Air temperature", "meteorology",
    ),
    VariableSpec(
        "hr", "%", VariableRole.KNOWN_COVARIATE,
        "Relative humidity", "meteorology",
    ),
    VariableSpec(
        "wind_speed", "m/s", VariableRole.KNOWN_COVARIATE,
        "Wind speed", "meteorology",
    ),
    VariableSpec(
        "pressure", "hPa", VariableRole.KNOWN_COVARIATE,
        "Surface pressure", "meteorology",
    ),
    VariableSpec(
        "precip_mm", "mm", VariableRole.KNOWN_COVARIATE,
        "Precipitation", "meteorology",
    ),
    VariableSpec(
        "latitude", "deg", VariableRole.STATIC,
        "Plant latitude", "geography",
    ),
    VariableSpec(
        "longitude", "deg", VariableRole.STATIC,
        "Plant longitude", "geography",
    ),
    VariableSpec(
        "altitude_m", "m", VariableRole.STATIC,
        "Plant elevation", "geography",
    ),
)


class SolarPVModule(TechnologyModule):
    @property
    def technology_id(self) -> str:
        return TechnologyCode.SOLAR_PV.value

    @property
    def variable_schema(self) -> tuple[VariableSpec, ...]:
        return SOLAR_VARIABLES

    def validate_assets(self, assets: list[EnergyAsset]) -> None:
        invalid = [
            asset.asset_id
            for asset in assets
            if asset.technology != TechnologyCode.SOLAR_PV
        ]
        if invalid:
            raise ValueError(f"Non-solar assets in PV experiment: {invalid}")

    def create_experiment_spec(self, parameters: dict[str, Any]) -> ExperimentSpec:
        target = next(v for v in SOLAR_VARIABLES if v.role == VariableRole.TARGET)
        covariates = tuple(
            v for v in SOLAR_VARIABLES
            if v.role == VariableRole.KNOWN_COVARIATE
        )
        static = tuple(v for v in SOLAR_VARIABLES if v.role == VariableRole.STATIC)
        return ExperimentSpec(
            experiment_id=str(parameters["experiment_id"]),
            technology=TechnologyCode.SOLAR_PV,
            objective="day_ahead_power_forecasting",
            target=target,
            covariates=covariates,
            static_variables=static,
            timezone=str(parameters.get("timezone", "America/Lima")),
            frequency=str(parameters.get("frequency", "1h")),
            parameters=parameters,
        )
