from gridvia.core.cache import ArtifactCache


def test_cache_is_current_when_inputs_and_outputs_match(tmp_path) -> None:
    source = tmp_path / "source.csv"
    output = tmp_path / "result.parquet"
    source.write_text("source-v1", encoding="utf-8")
    output.write_bytes(b"parquet-result")

    cache = ArtifactCache(tmp_path / "cache")
    parameters = {"algorithm": "solar-cleaning-v1"}
    cache.record("generation", [output], [source], parameters)

    assert cache.is_current("generation", [output], [source], parameters)


def test_cache_invalidates_when_source_changes(tmp_path) -> None:
    source = tmp_path / "source.csv"
    output = tmp_path / "result.parquet"
    source.write_text("source-v1", encoding="utf-8")
    output.write_bytes(b"parquet-result")

    cache = ArtifactCache(tmp_path / "cache")
    cache.record("generation", [output], [source], {"version": 1})
    source.write_text("source-v2-with-different-size", encoding="utf-8")

    assert not cache.is_current("generation", [output], [source], {"version": 1})


def test_cache_invalidates_when_output_disappears(tmp_path) -> None:
    source = tmp_path / "source.csv"
    output = tmp_path / "result.parquet"
    source.write_text("source", encoding="utf-8")
    output.write_bytes(b"result")

    cache = ArtifactCache(tmp_path / "cache")
    cache.record("generation", [output], [source])
    output.unlink()

    assert not cache.is_current("generation", [output], [source])


def test_cache_invalidates_when_parameters_change(tmp_path) -> None:
    source = tmp_path / "source.csv"
    output = tmp_path / "result.parquet"
    source.write_text("source", encoding="utf-8")
    output.write_bytes(b"result")

    cache = ArtifactCache(tmp_path / "cache")
    cache.record("generation", [output], [source], {"frequency": "1h"})

    assert not cache.is_current(
        "generation", [output], [source], {"frequency": "30min"}
    )
