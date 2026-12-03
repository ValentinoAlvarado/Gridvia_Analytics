from pathlib import Path

from nomoyra.core import Config
from nomoyra.core.config import _deep_merge

ROOT = Path(__file__).resolve().parents[2]


def test_solar_experiment_configuration_layers() -> None:
    cfg = Config.for_experiment(
        "solar",
        "forecasting_v1",
        config_root=ROOT / "conf",
    )

    assert cfg["technology"]["id"] == "solar"
    assert cfg["experiment"]["id"] == "solar_forecasting_v1"
    assert cfg["modelo"]["walkforward"]["prediction_length"] == 24
    assert cfg["limpieza"]["mode"] == "full_day_only"
    assert len(cfg.plantas) == 11
    assert cfg.path("experiments") == ROOT / "artifacts" / "experiments"
    assert cfg.path("models") == ROOT / "models"


def test_configuration_deep_merge() -> None:
    base = {"section": {"keep": 1, "replace": "base"}}
    override = {"section": {"replace": "experiment", "add": True}}
    merged = _deep_merge(base, override)

    assert merged == {
        "section": {
            "keep": 1,
            "replace": "experiment",
            "add": True,
        }
    }
