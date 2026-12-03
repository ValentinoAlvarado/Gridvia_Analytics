import pandas as pd
import pytest

from nomoyra.technologies.solar.models.walkforward.data import WalkForwardDataset


def _inputs():
    timestamps = pd.date_range("2024-01-01", periods=96, freq="h")
    generation = pd.DataFrame({
        "item_id": "PV-01",
        "timestamp": timestamps,
        "potencia_mw": 1.0,
        "ghi": 500.0,
    })
    static = pd.DataFrame({
        "item_id": ["PV-01"],
        "pot_inst_mw": [2.0],
    })
    return generation, static


def test_walkforward_dataset_is_sorted_signed_and_calendar_scoped():
    generation, static = _inputs()
    dataset = WalkForwardDataset.build(generation, static, ("ghi",), 1)
    repeated = WalkForwardDataset.build(generation, static, ("ghi",), 1)

    assert dataset.data_hash == repeated.data_hash
    assert dataset.static_hash == repeated.static_hash
    assert dataset.frame["timestamp"].is_monotonic_increasing
    assert dataset.entry_dates["PV-01"] == pd.Timestamp("2024-01-02")
    assert dataset.days[0] == pd.Timestamp("2024-01-02")


def test_walkforward_dataset_rejects_missing_covariates():
    generation, static = _inputs()
    with pytest.raises(ValueError, match="missing columns"):
        WalkForwardDataset.build(
            generation.drop(columns="ghi"), static, ("ghi",), 1
        )


def test_walkforward_dataset_rejects_duplicate_keys():
    generation, static = _inputs()
    generation = pd.concat([generation, generation.iloc[[0]]], ignore_index=True)
    with pytest.raises(ValueError, match="duplicate item_id/timestamp"):
        WalkForwardDataset.build(generation, static, ("ghi",), 1)


def test_walkforward_dataset_requires_one_static_row_per_asset():
    generation, static = _inputs()
    static = pd.concat([static, static], ignore_index=True)
    with pytest.raises(ValueError, match="duplicate item_id"):
        WalkForwardDataset.build(generation, static, ("ghi",), 1)
