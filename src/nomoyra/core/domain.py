"""Technology-neutral energy assets, variables and experiment definitions."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class TechnologyCode(StrEnum):
    SOLAR_PV = "solar"
    WIND = "wind"
    HYDROELECTRIC = "hydro"
    THERMOELECTRIC = "thermoelectric"


class VariableRole(StrEnum):
    TARGET = "target"
    OBSERVED = "observed"
    KNOWN_COVARIATE = "known_covariate"
    PAST_COVARIATE = "past_covariate"
    STATIC = "static"
    EXOGENOUS = "exogenous"


@dataclass(frozen=True, slots=True)
class GeoLocation:
    latitude: float
    longitude: float
    elevation_m: float | None = None

    def __post_init__(self) -> None:
        if not -90 <= self.latitude <= 90:
            raise ValueError("latitude must be in [-90, 90]")
        if not -180 <= self.longitude <= 180:
            raise ValueError("longitude must be in [-180, 180]")


@dataclass(frozen=True, slots=True)
class EnergyAsset:
    asset_id: str
    technology: TechnologyCode
    name: str
    nominal_capacity_mw: float
    location: GeoLocation
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.asset_id.strip():
            raise ValueError("asset_id cannot be empty")
        if self.nominal_capacity_mw <= 0:
            raise ValueError("nominal_capacity_mw must be positive")


@dataclass(frozen=True, slots=True)
class VariableSpec:
    name: str
    unit: str
    role: VariableRole
    description: str
    physical_domain: str
    frequency: str | None = None

    def __post_init__(self) -> None:
        if not self.name or not self.unit or not self.physical_domain:
            raise ValueError("name, unit and physical_domain are required")


@dataclass(frozen=True, slots=True)
class ExperimentSpec:
    experiment_id: str
    technology: TechnologyCode
    objective: str
    target: VariableSpec
    covariates: tuple[VariableSpec, ...]
    static_variables: tuple[VariableSpec, ...] = ()
    timezone: str = "UTC"
    frequency: str = "1h"
    parameters: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.experiment_id:
            raise ValueError("experiment_id cannot be empty")
        if self.target.role != VariableRole.TARGET:
            raise ValueError("target VariableSpec must use role=TARGET")
        names = [v.name for v in (*self.covariates, *self.static_variables)]
        if len(names) != len(set(names)) or self.target.name in names:
            raise ValueError("variable names must be unique within an experiment")
