"""Registries with explicit one-object-per-identifier cardinality."""
from __future__ import annotations

from typing import Generic, TypeVar

from .contracts import ForecastModel, SourceAdapter, TechnologyModule
from .domain import TechnologyCode

ModelT = TypeVar("ModelT", bound=ForecastModel)
SourceT = TypeVar("SourceT", bound=SourceAdapter)


class SourceRegistry(Generic[SourceT]):
    def __init__(self) -> None:
        self._sources: dict[str, SourceT] = {}

    def register(self, source: SourceT) -> None:
        key = source.source_id
        if not key or key in self._sources:
            raise ValueError(f"Duplicate or empty source ID: {key!r}")
        self._sources[key] = source

    def get(self, source_id: str) -> SourceT:
        return self._sources[source_id]

    def available(self) -> tuple[str, ...]:
        return tuple(sorted(self._sources))


class ModelRegistry(Generic[ModelT]):
    def __init__(self) -> None:
        self._models: dict[str, ModelT] = {}

    def register(self, model_id: str, model: ModelT) -> None:
        if not model_id.strip() or model_id in self._models:
            raise ValueError(f"Duplicate or empty model ID: {model_id!r}")
        self._models[model_id] = model

    def get(self, model_id: str) -> ModelT:
        return self._models[model_id]

    def available(self) -> tuple[str, ...]:
        return tuple(sorted(self._models))


class TechnologyRegistry:
    """Exactly one active technology module per registered technology code."""

    def __init__(self) -> None:
        self._modules: dict[str, TechnologyModule] = {}

    def register(self, module: TechnologyModule) -> None:
        key = module.technology_id
        if not key or key in self._modules:
            raise ValueError(f"Duplicate or empty technology ID: {key!r}")
        self._modules[key] = module

    def get(self, technology: TechnologyCode | str) -> TechnologyModule:
        key = technology.value if isinstance(technology, TechnologyCode) else technology
        try:
            return self._modules[key]
        except KeyError as exc:
            raise KeyError(f"No implementation registered for {key!r}") from exc

    def available(self) -> tuple[str, ...]:
        return tuple(sorted(self._modules))
