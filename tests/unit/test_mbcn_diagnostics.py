import numpy as np
import pandas as pd

from nomoyra.technologies.solar.analysis.mbcn_diagnostics import MBCnDiagnostics


def test_mbcn_diagnostics_separate_dry_frequency_and_wet_intensity():
    timestamps = pd.date_range("2025-01-01", periods=24, freq="h")
    reference = pd.DataFrame({
        "timestamp": timestamps,
        "ghi": np.arange(24, dtype=float),
        "t_air": 20.0, "hr": 50.0, "wind_speed": 2.0, "pressure": 1000.0,
        "precip_mm": np.where(np.arange(24) % 2 == 0, 0.0, 1.0),
    })
    raw = reference.copy()
    corrected = reference.copy()
    raw["precip_mm"] = raw["precip_mm"] * 2
    result = MBCnDiagnostics().compare(reference, raw, corrected)
    assert "dry_fraction_error_raw" in result["precip_mm"]
    assert "ks_wet_intensity_raw" in result["precip_mm"]
    assert result["precip_mm"]["ks_wet_intensity_corrected"] == 0.0
