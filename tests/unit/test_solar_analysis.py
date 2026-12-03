import numpy as np
import pandas as pd

from nomoyra.applications.energy_management.flexible_load import FlexibleLoadController
from nomoyra.technologies.solar.analysis.quality import SolarDataQuality
from nomoyra.technologies.solar.analysis.taylor import TaylorStatistics
from nomoyra.technologies.solar.experiments.terrain import TerrainRuggednessAnalyzer


def test_taylor_statistics_are_finite_for_nonconstant_series():
    actual = np.linspace(1, 10, 40)
    predicted = actual * 0.95
    sigma, correlation, centered = TaylorStatistics.per_asset(actual, predicted)
    assert sigma > 0
    assert correlation > 0.99
    assert centered >= 0


def test_ghi_sensitivity_preserves_source_thresholds():
    rows = []
    for asset_id in ("A", "B"):
        for hour in range(240):
            ghi = float(hour % 120) * 5
            rows.append({
                "item_id": asset_id,
                "timestamp": pd.Timestamp("2025-01-01") + pd.Timedelta(hours=hour),
                "potencia_mw": ghi * 0.001,
                "ghi": ghi, "t_air": 20 + hour % 5, "hr": 60,
                "wind_speed": 2, "pressure": 1000, "precip_mm": 0,
            })
    table, sizes = SolarDataQuality().ghi_threshold_sensitivity(pd.DataFrame(rows))
    assert table.columns.tolist() == ["GHI>0", "GHI>5", "GHI>10", "GHI>50", "GHI>100"]
    assert list(sizes.index) == [0, 5, 10, 50, 100]


def test_riley_tri_is_zero_for_flat_dem():
    assert TerrainRuggednessAnalyzer.riley_tri(np.full((5, 5), 100.0)) == 0


def test_riley_tri_is_positive_for_rough_dem():
    grid = np.zeros((5, 5))
    grid[2, 2] = 100
    assert TerrainRuggednessAnalyzer.riley_tri(grid) > 0


def test_flexible_load_simulation_has_24_hour_state_sequence():
    frame = pd.DataFrame({
        "timestamp": pd.date_range("2025-01-01", periods=24, freq="h"),
        "0.1": np.full(24, 0.003), "0.5": np.full(24, 0.004),
        "0.9": np.full(24, 0.0045), "potencia_mw": np.full(24, 0.0035),
    })
    result = FlexibleLoadController().simulate(frame)
    assert len(result) == 24
    assert result["relay_state"].isin([0, 1]).all()
    assert result["soc_percent"].between(5, 100).all()


def test_operating_history_uses_original_005_mw_and_730_hours():
    times = pd.date_range("2024-01-01", periods=18 * 730, freq="h")
    frame = pd.DataFrame({
        "item_id": ["A"] * len(times),
        "timestamp": times,
        "potencia_mw": [0.06] * len(times),
    })
    result = SolarDataQuality().operational_history(frame)
    assert result.loc[0, "meses_operativos"] == 18.0
