from nomoyra.core.cache import ArtifactCache
from nomoyra.core.domain import (
    ExperimentSpec,
    TechnologyCode,
    VariableRole,
    VariableSpec,
)
from nomoyra.core.execution import (
    ExperimentContext,
    PipelineRegistry,
    PipelineRunner,
    PipelineStep,
    StepStatus,
)


class WriteStep(PipelineStep):
    def __init__(self, step_id, output, dependencies=()):
        self.step_id = step_id
        self.output = output
        self.dependencies = dependencies
        self.executions = 0

    def input_paths(self, context):
        return tuple(context.outputs[name][0] for name in self.dependencies)

    def output_paths(self, context):
        return (self.output,)

    def parameters(self, context):
        return {"step_id": self.step_id}

    def execute(self, context):
        self.executions += 1
        self.output.parent.mkdir(parents=True, exist_ok=True)
        self.output.write_text(self.step_id, encoding="utf-8")


def make_context(root):
    spec = ExperimentSpec(
        "test", TechnologyCode.SOLAR_PV, "test",
        VariableSpec("power", "MW", VariableRole.TARGET, "Power", "solar"),
        (),
    )
    return ExperimentContext(spec, root, ArtifactCache(root / "cache"))


def test_pipeline_resolves_dependencies_and_caches_stages(tmp_path):
    registry = PipelineRegistry()
    preparation = WriteStep("prepare", tmp_path / "prepare.dat")
    forecast = WriteStep("forecast", tmp_path / "forecast.dat", ("prepare",))
    registry.register(forecast)
    registry.register(preparation)
    runner = PipelineRunner(registry)

    first = runner.run(make_context(tmp_path), selected=("forecast",))
    assert [row.step_id for row in first] == ["prepare", "forecast"]
    assert [row.status for row in first] == [StepStatus.BUILT, StepStatus.BUILT]
    assert preparation.executions == forecast.executions == 1

    second = runner.run(make_context(tmp_path), selected=("forecast",))
    assert [row.status for row in second] == [StepStatus.CACHED, StepStatus.CACHED]
    assert preparation.executions == forecast.executions == 1


def test_pipeline_detects_dependency_cycles(tmp_path):
    registry = PipelineRegistry()
    registry.register(WriteStep("first", tmp_path / "first.dat", ("second",)))
    registry.register(WriteStep("second", tmp_path / "second.dat", ("first",)))
    try:
        registry.ordered()
    except ValueError as exc:
        assert "cycle" in str(exc).lower()
    else:
        raise AssertionError("Expected dependency cycle to fail")


def test_pipeline_rejects_unknown_dependencies(tmp_path):
    registry = PipelineRegistry()
    registry.register(WriteStep("forecast", tmp_path / "forecast.dat", ("missing",)))
    try:
        registry.ordered()
    except KeyError as exc:
        assert "unregistered" in str(exc).lower()
    else:
        raise AssertionError("Expected unknown dependency to fail")
