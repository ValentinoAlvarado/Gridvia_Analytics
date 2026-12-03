"""Technology-neutral Open-Elevation client with coordinate-level caching."""
from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Iterable
from pathlib import Path

import pandas as pd
import requests


class OpenElevationSource:
    URL = "https://api.open-elevation.com/api/v1/lookup"

    def __init__(
        self, cache_dir: str | Path = "data/raw/elevation",
        timeout: int = 30, batch_size: int = 100,
    ) -> None:
        self.cache_dir = Path(cache_dir).expanduser()
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.timeout = timeout
        self.batch_size = batch_size

    @staticmethod
    def _key(points: list[tuple[float, float]]) -> str:
        value = json.dumps(points, separators=(",", ":"), sort_keys=True)
        return hashlib.sha256(value.encode()).hexdigest()

    def lookup(self, coordinates: Iterable[tuple[float, float]]) -> pd.DataFrame:
        points = [(round(float(a), 6), round(float(b), 6)) for a, b in coordinates]
        columns = ["latitude", "longitude", "altitude_m"]
        if not points:
            return pd.DataFrame(columns=columns)
        cache = self.cache_dir / f"{self._key(points)}.json"
        if cache.is_file():
            rows = json.loads(cache.read_text(encoding="utf-8"))
            if len(rows) == len(points) and all(row.get("altitude_m") is not None for row in rows):
                return pd.DataFrame(rows, columns=columns)
        rows = []
        for start in range(0, len(points), self.batch_size):
            batch = points[start:start + self.batch_size]
            locations = "|".join(f"{lat},{lon}" for lat, lon in batch)
            response = requests.get(
                self.URL, params={"locations": locations}, timeout=self.timeout
            )
            response.raise_for_status()
            results = response.json().get("results", [])
            if len(results) != len(batch):
                raise ValueError("Open-Elevation response count differs from request")
            rows.extend(
                {"latitude": point[0], "longitude": point[1],
                 "altitude_m": float(result["elevation"])}
                for point, result in zip(batch, results, strict=True)
            )
        temporary = cache.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(rows, indent=2), encoding="utf-8")
        os.replace(temporary, cache)
        return pd.DataFrame(rows, columns=columns)
