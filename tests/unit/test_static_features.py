from nomoyra.technologies.solar.features.static_features.normalization import (
    SolarMetadataNormalizer,
)


def test_solar_metadata_normalization_preserves_coes_semantics():
    normalizer = SolarMetadataNormalizer()
    assert normalizer._norm("N/A") is None
    assert normalizer._to_float("1,200.5 MW") == 1200.5
    assert normalizer._to_int("120 módulos") == 120
    assert normalizer._canon_tracking("Seguimiento fijo") == "fijo"
    assert normalizer._canon_technology("Monocristalino") == "mono_si"
