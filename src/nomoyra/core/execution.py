"""Dependency-ordered pipeline execution with idempotent artifact checks."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Any

from .cache import ArtifactCache
from .domain import ExperimentSpec


class StepStatus(StrEnum):
    BUILT = "built"
    CACHED = "cached"


@dataclass(slots=True)
class ExperimentContext:
    spec: ExperimentSpec
    project_root: Path
    cache: ArtifactCache
    values: dict[str, Any] = field(default_factory=dict)
    outputs: dict[str, tuple[Path, ...]] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class StepResult:
    step_id: str
    status: StepStatus
    outputs: tuple[Path, ...]


class PipelineStep(ABC):
    step_id: str
    dependencies: tuple[str, ...] = ()
    version: str = "1"

    @abstractmethod
    def input_paths(self, context: ExperimentContext) -> tuple[Path, ...]:
        raise NotImplementedError

    @abstractmethod
    def output_paths(self, context: ExperimentContext) -> tuple[Path, ...]:
        raise NotImplementedError

    @abstractmethod
    def parameters(self, context: ExperimentContext) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def execute(self, context: ExperimentContext) -> None:
        raise NotImplementedError

    def run(self, context: ExperimentContext) -> StepResult:
        inputs, outputs = self.input_paths(context), self.output_paths(context)
        parameters = {"step_version": self.version, **self.parameters(context)}
        if context.cache.is_current(self.step_id, outputs, inputs, parameters):
            context.outputs[self.step_id] = outputs
            return StepResult(self.step_id, StepStatus.CACHED, outputs)
        self.execute(context)
        missing = [path for path in outputs if not path.is_file() or not path.stat().st_size]
        if missing:
            raise RuntimeError(f"{self.step_id} did not produce valid outputs: {missing}")
        context.cache.record(self.step_id, outputs, inputs, parameters)
        context.outputs[self.step_id] = outputs
        return StepResult(self.step_id, StepStatus.BUILT, outputs)


class PipelineRegistry:
    def __init__(self) -> None:
        self._steps: dict[str, PipelineStep] = {}

    def register(self, step: PipelineStep) -> None:
        if not step.step_id or step.step_id in self._steps:
            raise ValueError(f"Duplicate or empty pipeline step: {step.step_id!r}")
        self._steps[step.step_id] = step

    def ordered(self, selected: tuple[str, ...] | None = None) -> tuple[PipelineStep, ...]:
        requested = set(selected or self._steps)
        unknown = requested - self._steps.keys()
        if unknown:
            raise KeyError(f"Unknown pipeline steps: {sorted(unknown)}")
        closure = set(requested)
        frontier = list(requested)
        while frontier:
            step_id = frontier.pop()
            for dependency in self._steps[step_id].dependencies:
                if dependency not in self._steps:
                    raise KeyError(
                        f"{step_id} depends on unregistered step {dependency!r}"
                    )
                if dependency not in closure:
                    closure.add(dependency)
                    frontier.append(dependency)
        pending, resolved, result = set(closure), set(), []
        while pending:
            ready = sorted(
                name for name in pending
                if set(self._steps[name].dependencies).issubset(resolved)
            )
            if not ready:
                raise ValueError(f"Pipeline dependency cycle: {sorted(pending)}")
            for name in ready:
                result.append(self._steps[name])
                resolved.add(name)
                pending.remove(name)
        return tuple(result)


class PipelineRunner:
    def __init__(self, registry: PipelineRegistry) -> None:
        self.registry = registry

    def run(
        self, context: ExperimentContext,
        selected: tuple[str, ...] | None = None,
    ) -> tuple[StepResult, ...]:
        return tuple(
            step.run(context) for step in self.registry.ordered(selected)
        )
