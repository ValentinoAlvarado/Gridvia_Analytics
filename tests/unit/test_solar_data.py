import pandas as pd
import pytest

from nomoyra.core.config import Config
from nomoyra.technologies.solar.data import (
    PhysicalCleaner,
    PlantConsolidator,
    TemporalValidator,
)


def _cleaner(mode="full_day_only"):
    cfg = Config({
        "limpieza": {
            "umbral_gen": 0.05,
            "umbral_meses": 18,
            "ghi_alto": 200.0,
            "ghi_cero": 0.001,
            "pct_nominal_min": 0.01,
            "pct_horas_min": 0.80,
            "mode": mode,
        }
    })
    return PhysicalCleaner(cfg, {"PLANT_A": 100.0})


def test_full_day_cleaner_marks_all_hours_after_sunny_shutdown() -> None:
    timestamps = pd.date_range("2025-01-01", periods=24, freq="h")
    frame = pd.DataFrame({
        "item_id": ["PLANT_A"] * 24,
        "timestamp": timestamps,
        "potencia_mw": [0.0] * 24,
        "ghi": [300.0] * 20 + [0.0] * 4,
    })

    cleaned = _cleaner().clean(frame)

    assert cleaned["potencia_mw"].isna().all()


def test_pointwise_cleaner_keeps_other_observations() -> None:
    frame = pd.DataFrame({
        "item_id": ["PLANT_A", "PLANT_A"],
        "timestamp": pd.date_range("2025-01-01", periods=2, freq="h"),
        "potencia_mw": [0.0, 10.0],
        "ghi": [500.0, 0.0],
    })

    cleaned = _cleaner("pointwise").clean(frame)

    assert pd.isna(cleaned.loc[0, "potencia_mw"])
    assert pd.isna(cleaned.loc[1, "potencia_mw"])


def test_temporal_validator_reports_missing_steps() -> None:
    frame = pd.DataFrame({
        "item_id": ["PLANT_A", "PLANT_A"],
        "timestamp": pd.to_datetime(["2025-01-01 00:00", "2025-01-01 02:00"]),
        "potencia_mw": [1.0, 2.0],
        "ghi": [100.0, 200.0],
    })

    with pytest.raises(ValueError, match="missing_timestamps=1"):
        TemporalValidator("1h").validate(frame)


def test_temporal_unification_preserves_missing_generation() -> None:
    generation = pd.DataFrame({
        "item_id": ["PLANT_A"],
        "timestamp": pd.to_datetime(["2025-01-01 00:00"]),
        "potencia_mw": [1.0],
    })
    weather = pd.DataFrame({
        "item_id": ["PLANT_A", "PLANT_A"],
        "timestamp": pd.to_datetime(["2025-01-01 00:00", "2025-01-01 01:00"]),
        "ghi": [100.0, 200.0],
    })

    unified = TemporalValidator("1h").unify(generation, weather)

    assert len(unified) == 2
    assert pd.isna(unified.loc[1, "potencia_mw"])


def test_coes_consolidator_normalizes_labels(tmp_path) -> None:
    raw_dir = tmp_path / "raw" / "coes_csv"
    raw_dir.mkdir(parents=True)
    pd.DataFrame({
        "Fecha": ["01/01/2020 00:00", "01/01/2020 01:00"],
        "Central - RUBI_CIRCUITO_1-5": [1.0, 2.0],
    }).to_csv(raw_dir / "solar_2020_01.csv", index=False)

    cfg = Config(
        {"paths": {"coes_csv": "raw/coes_csv"}, "resolucion": {"coes_salida": "1h"}},
        project_root=tmp_path,
    )
    consolidated = PlantConsolidator(cfg).consolidate()

    assert consolidated["item_id"].unique().tolist() == ["RUBI"]
    assert consolidated["potencia_mw"].tolist() == [1.0, 2.0]
