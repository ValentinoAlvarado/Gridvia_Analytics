"""Riley Topographic Ruggedness Index for solar-plant coordinates."""
from __future__ import annotations

import time

import numpy as np
import pandas as pd

from nomoyra.data.sources.elevation import OpenElevationSource


class TerrainRuggednessAnalyzer:
    GRID_SIZE = 5
    BOX_KM = 9.0
    KM_PER_DEGREE = 111.0

    def __init__(
        self, source: OpenElevationSource, delay_seconds: float = 0.5
    ) -> None:
        self.source = source
        self.delay_seconds = delay_seconds

    def coordinate_grid(self, latitude: float, longitude: float) -> list[tuple[float, float]]:
        half = self.BOX_KM / 2
        dlat = half / self.KM_PER_DEGREE
        dlon = half / (self.KM_PER_DEGREE * np.cos(np.radians(latitude)))
        lats = np.linspace(latitude - dlat, latitude + dlat, self.GRID_SIZE)
        lons = np.linspace(longitude - dlon, longitude + dlon, self.GRID_SIZE)
        return [(float(lat), float(lon)) for lat in lats for lon in lons]

    @staticmethod
    def riley_tri(elevation: np.ndarray) -> float:
        grid = np.asarray(elevation, dtype=float)
        if grid.shape != (5, 5):
            raise ValueError(f"Expected 5x5 elevation grid, got {grid.shape}")
        if not np.isfinite(grid).all():
            raise ValueError("TRI grid contains missing elevations")
        local = []
        for row in range(1, 4):
            for col in range(1, 4):
                neighborhood = grid[row - 1:row + 2, col - 1:col + 2].ravel()
                neighbors = np.delete(neighborhood, 4)
                local.append(np.mean(np.abs(neighbors - grid[row, col])))
        return float(np.mean(local))

    def sample_asset(self, latitude: float, longitude: float) -> tuple[np.ndarray, float]:
        coordinates = self.coordinate_grid(latitude, longitude)
        table = self.source.lookup(coordinates)
        grid = table["altitude_m"].to_numpy(float).reshape(5, 5)
        if self.delay_seconds:
            time.sleep(self.delay_seconds)
        return grid, self.riley_tri(grid)

    def analyze(
        self, static_features: pd.DataFrame, nmae_by_asset: dict[str, float]
    ) -> pd.DataFrame:
        required = {"item_id", "latitude", "longitude"}
        missing = required - set(static_features.columns)
        if missing:
            raise ValueError(f"Static solar data missing: {sorted(missing)}")
        rows = []
        for asset in static_features.itertuples(index=False):
            if asset.item_id not in nmae_by_asset:
                continue
            _, tri = self.sample_asset(asset.latitude, asset.longitude)
            rows.append({
                "item_id": asset.item_id,
                "TRI_m": tri,
                "nMAE": nmae_by_asset[asset.item_id],
            })
        return pd.DataFrame(rows)
