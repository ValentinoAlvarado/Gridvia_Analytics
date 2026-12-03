"""Resumable Open-Meteo Historical Forecast acquisition for solar plants."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pandas as pd


HOURLY_VARIABLES = [
    "shortwave_radiation",
    "temperature_2m",
    "relative_humidity_2m",
    "wind_speed_10m",
    "surface_pressure",
    "precipitation",
]
OUTPUT_COLUMNS = [
    "timestamp",
    "ghi",
    "t_air",
    "hr",
    "wind_speed",
    "pressure",
    "precip_mm",
]


class OpenMeteoHistoricalDownloader:
    """Download hourly Open-Meteo data, skipping valid local Parquet caches."""

    URL = "https://historical-forecast-api.open-meteo.com/v1/forecast"

    def __init__(
        self,
        raw_dir: str | Path,
        start_date: str = "2022-01-01",
        end_date: str = "2026-05-31",
        cache_path: str | Path = ".om_cache",
    ) -> None:
        self.raw_dir = Path(raw_dir).expanduser()
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        self.start_date = start_date
        self.end_date = end_date
        self.cache_path = Path(cache_path).expanduser()

    @staticmethod
    def _valid_cache(path: Path) -> bool:
        if not path.is_file() or path.stat().st_size < 2_000:
            return False
        try:
            frame = pd.read_parquet(path)
            return (
                not frame.empty
                and set(OUTPUT_COLUMNS).issubset(frame.columns)
                and frame["timestamp"].notna().all()
            )
        except (OSError, ValueError, ImportError):
            return False

    def _client(self):
        try:
            import openmeteo_requests
            import requests_cache
            from retry_requests import retry
        except ImportError as exc:
            raise ImportError(
                "Open-Meteo acquisition requires the solar extras: "
                "pip install -e '.[solar]'"
            ) from exc

        session = requests_cache.CachedSession(
            str(self.cache_path), expire_after=-1
        )
        return openmeteo_requests.Client(
            session=retry(session, retries=5, backoff_factor=0.3)
        )

    @staticmethod
    def _to_frame(response: Any) -> pd.DataFrame:
        hourly = response.Hourly()
        timestamps = pd.date_range(
            start=pd.to_datetime(hourly.Time(), unit="s", utc=True),
            end=pd.to_datetime(hourly.TimeEnd(), unit="s", utc=True),
            freq=pd.Timedelta(seconds=hourly.Interval()),
            inclusive="left",
        )
        values = {
            name: hourly.Variables(index).ValuesAsNumpy()
            for index, name in enumerate(OUTPUT_COLUMNS[1:])
        }
        frame = pd.DataFrame({"timestamp": timestamps, **values})
        frame["timestamp"] = (
            frame["timestamp"]
            .dt.tz_convert("America/Lima")
            .dt.tz_localize(None)
        )
        # Open-Meteo reports wind speed in km/h; ERA5 covariates use m/s.
        frame["wind_speed"] = frame["wind_speed"] / 3.6
        return frame[OUTPUT_COLUMNS]

    def download(self, static_features: pd.DataFrame) -> pd.DataFrame:
        required = {"item_id", "latitude", "longitude"}
        missing = required - set(static_features.columns)
        if missing:
            raise ValueError(
                "static_features is missing Open-Meteo coordinates: "
                f"{sorted(missing)}"
            )

        pending = []
        records = []
        for _, plant in static_features.iterrows():
            item_id = str(plant["item_id"])
            destination = self.raw_dir / f"{item_id}.parquet"
            if self._valid_cache(destination):
                records.append({
                    "item_id": item_id,
                    "path": str(destination),
                    "cached": True,
                })
            else:
                pending.append((
                    item_id,
                    float(plant["latitude"]),
                    float(plant["longitude"]),
                ))

        if not pending:
            return pd.DataFrame(records)

        client = self._client()
        for item_id, latitude, longitude in pending:
            params = {
                "latitude": latitude,
                "longitude": longitude,
                "start_date": self.start_date,
                "end_date": self.end_date,
                "hourly": HOURLY_VARIABLES,
                "timezone": "America/Lima",
            }
            destination = self.raw_dir / f"{item_id}.parquet"
            temporary = destination.with_name(f"{destination.stem}.tmp.parquet")
            try:
                response = client.weather_api(self.URL, params=params)[0]
                frame = self._to_frame(response)
                if frame.empty:
                    raise ValueError("Open-Meteo returned an empty hourly series")
                frame.to_parquet(temporary, index=False)
                os.replace(temporary, destination)
                records.append({
                    "item_id": item_id,
                    "path": str(destination),
                    "cached": False,
                })
            except Exception:
                temporary.unlink(missing_ok=True)
                raise

        return pd.DataFrame(records)
