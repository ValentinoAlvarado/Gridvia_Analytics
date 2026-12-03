"""Abstract service contracts shared across renewable-energy technology domains."""
from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Generic, TypeVar

import pandas as pd

from .domain import EnergyAsset, ExperimentSpec, VariableSpec

RequestT = TypeVar("RequestT")
ResultT = TypeVar("ResultT")


class SourceAdapter(ABC, Generic[RequestT, ResultT]):
    source_id: str

    @abstractmethod
    def fetch(self, request: RequestT) -> ResultT:
        raise NotImplementedError

    @abstractmethod
    def cache_key(self, request: RequestT) -> str:
        raise NotImplementedError


class DatasetRepository(ABC):
    @abstractmethod
    def load(self, dataset_id: str) -> pd.DataFrame:
        raise NotImplementedError

    @abstractmethod
    def save(self, dataset_id: str, frame: pd.DataFrame) -> Path:
        raise NotImplementedError


class FeatureEngineer(ABC):
    @property
    @abstractmethod
    def output_schema(self) -> tuple[VariableSpec, ...]:
        raise NotImplementedError

    @abstractmethod
    def transform(
        self, observations: pd.DataFrame, assets: list[EnergyAsset]
    ) -> pd.DataFrame:
        raise NotImplementedError


class ForecastModel(ABC):
    @abstractmethod
    def fit(
        self, train: pd.DataFrame, assets: list[EnergyAsset], **kwargs: Any
    ) -> None:
        raise NotImplementedError

    @abstractmethod
    def predict(
        self, history: pd.DataFrame, horizon: int,
        known_future: pd.DataFrame | None = None,
    ) -> pd.DataFrame:
        raise NotImplementedError


class TechnologyModule(ABC):
    @property
    @abstractmethod
    def technology_id(self) -> str:
        raise NotImplementedError

    @property
    @abstractmethod
    def variable_schema(self) -> tuple[VariableSpec, ...]:
        raise NotImplementedError

    @abstractmethod
    def validate_assets(self, assets: list[EnergyAsset]) -> None:
        raise NotImplementedError

    @abstractmethod
    def create_experiment_spec(
        self, parameters: dict[str, Any]
    ) -> ExperimentSpec:
        raise NotImplementedError
