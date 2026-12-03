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

class _ManifestCache:
    def __init__(self, *, current=False, manifested=False):
        self.current = current
        self.manifested = manifested

    def is_current(self, *args, **kwargs):
        return self.current

    def has_manifest(self, *args, **kwargs):
        return self.manifested


def test_unmanifested_predictor_is_preserved_without_loading(tmp_path):
    from nomoyra.technologies.solar.models.walkforward.fitting import (
        WalkForwardFitManager,
    )

    fit_dir = tmp_path / "fits"
    fit_path = fit_dir / "fit_20240102"
    fit_path.mkdir(parents=True)
    predictor_file = fit_path / "predictor.pkl"
    predictor_file.write_bytes(b"unverified predictor bytes")
    manager = WalkForwardFitManager(
        fit_dir,
        _ManifestCache(),
        prediction_length=24,
        eval_metric="SQL",
        seasonal_period=24,
        frequency="h",
        covariates=("ghi",),
        preset="default",
        time_limit=60,
    )

    with pytest.raises(RuntimeError, match="no Nomoyra provenance manifest"):
        manager.load_or_fit(
            pd.Timestamp("2024-01-02"),
            pd.DataFrame(),
            pd.DataFrame(),
            "data-hash",
            "static-hash",
        )
    assert predictor_file.read_bytes() == b"unverified predictor bytes"


def test_unmanifested_prediction_is_preserved_without_reuse(tmp_path):
    from nomoyra.technologies.solar.models.walkforward.predictions import (
        DailyPredictionWriter,
    )

    prediction_dir = tmp_path / "predictions"
    prediction_dir.mkdir()
    day = pd.Timestamp("2024-01-02")
    output_path = prediction_dir / "20240102.parquet"
    original = b"unverified prediction bytes"
    output_path.write_bytes(original)
    writer = DailyPredictionWriter(
        prediction_dir,
        _ManifestCache(),
        ("ghi",),
        prediction_length=24,
    )

    with pytest.raises(RuntimeError, match="no Nomoyra provenance manifest"):
        writer.write(
            day,
            pd.DataFrame(),
            [],
            pd.DataFrame(),
            predictor=None,
            model_names=[],
            active_fit_path=tmp_path / "fit",
            data_hash="data-hash",
            static_hash="static-hash",
        )
    assert output_path.read_bytes() == original
