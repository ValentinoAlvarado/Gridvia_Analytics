"""ERA5 total-cloud-cover acquisition with per-plant resumability."""
from __future__ import annotations

import os
from pathlib import Path

import pandas as pd

from nomoyra.data.sources.base import DataSource


class ERA5CloudCoverDownloader(DataSource):
    DATASET = "reanalysis-era5-single-levels-timeseries"

    def __init__(
        self, raw_dir: str | Path, credential_file: str | Path = ".cdsapirc",
        minimum_bytes: int = 10_000,
    ) -> None:
        super().__init__(raw_dir)
        self.credential_file = Path(credential_file)
        self.minimum_bytes = minimum_bytes

    def _client(self):
        try:
            import cdsapi
        except ImportError as exc:
            raise ImportError("Install the solar extra to download ERA5 TCC") from exc
        if not self.credential_file.is_file():
            raise FileNotFoundError(self.credential_file)
        values = {}
        for line in self.credential_file.read_text(encoding="utf-8").splitlines():
            key, separator, value = line.partition(":")
            if separator:
                values[key.strip()] = value.strip()
        if not values.get("url") or not values.get("key"):
            raise RuntimeError(f"Invalid CDS credentials in {self.credential_file}")
        return cdsapi.Client(url=values["url"], key=values["key"])

    def download(self, meteo_input: pd.DataFrame) -> pd.DataFrame:
        required = {"item_id", "lat", "lon", "inicio_csv", "fin_csv"}
        missing = required - set(meteo_input.columns)
        if missing:
            raise ValueError(f"TCC source table missing columns: {sorted(missing)}")
        client = None
        rows = []
        for plant in meteo_input.itertuples(index=False):
            destination = self.raw_dir / f"{plant.item_id}_tcc.nc"
            if destination.is_file() and destination.stat().st_size > self.minimum_bytes:
                rows.append({"item_id": plant.item_id, "path": str(destination), "cached": True})
                continue
            if client is None:
                client = self._client()
            temporary = destination.with_name(f"{destination.stem}.tmp.nc")
            date_range = (
                f"{pd.Timestamp(plant.inicio_csv):%Y-%m-%d}/"
                f"{pd.Timestamp(plant.fin_csv):%Y-%m-%d}"
            )
            try:
                client.retrieve(
                    self.DATASET,
                    {
                        "variable": ["total_cloud_cover"],
                        "location": {
                            "longitude": float(plant.lon),
                            "latitude": float(plant.lat),
                        },
                        "date": [date_range],
                        "data_format": "netcdf",
                    },
                    str(temporary),
                )
                if not temporary.is_file() or temporary.stat().st_size <= self.minimum_bytes:
                    raise RuntimeError(f"CDS returned incomplete TCC data for {plant.item_id}")
                os.replace(temporary, destination)
                rows.append({"item_id": plant.item_id, "path": str(destination), "cached": False})
            except Exception:
                temporary.unlink(missing_ok=True)
                raise
        return pd.DataFrame(rows)
