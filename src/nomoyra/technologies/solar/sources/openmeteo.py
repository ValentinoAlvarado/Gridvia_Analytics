"""Resumable Open-Meteo Historical Forecast acquisition for solar plants."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import pandas as pd

from nomoyra.data.sources.base import DataSource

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


class OpenMeteoHistoricalDownloader(DataSource):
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

    def _valid_cache(
        self, path: Path, latitude: float, longitude: float
    ) -> bool:
        if not path.is_file() or path.stat().st_size < 2_000:
            return False
        try:
            frame = pd.read_parquet(path)
            if frame.empty or not set(OUTPUT_COLUMNS).issubset(frame.columns):
                return False
            timestamps = pd.to_datetime(frame["timestamp"], errors="coerce")
            if timestamps.isna().any():
                return False
            start = pd.Timestamp(self.start_date)
            end = pd.Timestamp(self.end_date) + pd.Timedelta(hours=23)
            metadata_path = path.with_suffix(".metadata.json")
            if metadata_path.is_file():
                metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
                same_location = (
                    abs(float(metadata["latitude"]) - latitude) < 1e-5
                    and abs(float(metadata["longitude"]) - longitude) < 1e-5
                )
                coverage_start = pd.Timestamp(metadata["coverage_start"])
                coverage_end = pd.Timestamp(metadata["coverage_end"])
                return (
                    same_location and metadata.get("wind_speed_unit") == "m/s"
                    and coverage_start <= start and coverage_end >= end
                )
            # A legacy file can be adopted only when its full temporal coverage
            # matches the current request. Incomplete files need explicit review.
            return timestamps.min() <= start and timestamps.max() >= end
        except (OSError, ValueError, TypeError, KeyError, ImportError):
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
                f"static_features missing Open-Meteo fields: {sorted(missing)}"
            )
        pending, records = [], []
        for _, plant in static_features.iterrows():
            item_id = str(plant["item_id"])
            latitude = float(plant["latitude"])
            longitude = float(plant["longitude"])
            destination = self.raw_dir / f"{item_id}.parquet"
            metadata_path = destination.with_suffix(".metadata.json")
            if destination.is_file() and metadata_path.is_file():
                metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
                if (
                    abs(float(metadata["latitude"]) - latitude) >= 1e-5
                    or abs(float(metadata["longitude"]) - longitude) >= 1e-5
                ):
                    raise RuntimeError(
                        f"Open-Meteo cache coordinates changed for {item_id}; "
                        "the existing Parquet was preserved."
                    )
            if self._valid_cache(destination, latitude, longitude):
                if not metadata_path.is_file():
                    frame = pd.read_parquet(destination)
                    times = pd.to_datetime(frame["timestamp"])
                    metadata_path.write_text(json.dumps({
                        "latitude": latitude,
                        "longitude": longitude,
                        "start_date": self.start_date,
                        "end_date": self.end_date,
                        "coverage_start": times.min().strftime("%Y-%m-%d"),
                        "coverage_end": times.max().strftime("%Y-%m-%d"),
                        "wind_speed_unit": "m/s",
                        "adopted_legacy": True,
                    }, indent=2), encoding="utf-8")
                records.append({
                    "item_id": item_id, "path": str(destination), "cached": True,
                })
            else:
                if destination.is_file() and not metadata_path.is_file():
                    raise RuntimeError(
                        f"Legacy Open-Meteo cache for {item_id} does not cover "
                        "the requested date range and has no coordinate metadata. "
                        "The file was preserved; archive it explicitly before retrying."
                    )
                pending.append((item_id, latitude, longitude, destination))
        if not pending:
            return pd.DataFrame(records)

        client = self._client()
        for item_id, latitude, longitude, destination in pending:
            temporary = destination.with_name(f"{destination.stem}.tmp.parquet")
            params = {
                "latitude": latitude,
                "longitude": longitude,
                "start_date": self.start_date,
                "end_date": self.end_date,
                "hourly": HOURLY_VARIABLES,
                "timezone": "America/Lima",
            }
            try:
                response = client.weather_api(self.URL, params=params)[0]
                downloaded = self._to_frame(response)
                if downloaded.empty:
                    raise ValueError(f"Open-Meteo returned an empty series for {item_id}")
                if destination.is_file():
                    old = pd.read_parquet(destination)
                    if not set(OUTPUT_COLUMNS).issubset(old.columns):
                        raise RuntimeError(
                            f"Existing Open-Meteo Parquet is malformed: {destination}"
                        )
                    downloaded = pd.concat(
                        [old[OUTPUT_COLUMNS], downloaded[OUTPUT_COLUMNS]],
                        ignore_index=True,
                    )
                    downloaded = (
                        downloaded.drop_duplicates("timestamp", keep="last")
                        .sort_values("timestamp").reset_index(drop=True)
                    )
                downloaded.to_parquet(temporary, index=False)
                os.replace(temporary, destination)
                timestamps = pd.to_datetime(downloaded["timestamp"])
                sidecar_tmp = destination.with_suffix(".metadata.json.tmp")
                sidecar_tmp.write_text(json.dumps({
                    "latitude": latitude,
                    "longitude": longitude,
                    "start_date": self.start_date,
                    "end_date": self.end_date,
                    "coverage_start": timestamps.min().strftime("%Y-%m-%d"),
                    "coverage_end": timestamps.max().strftime("%Y-%m-%d"),
                    "wind_speed_unit": "m/s",
                    "merged_previous_range": destination.exists(),
                }, indent=2), encoding="utf-8")
                os.replace(sidecar_tmp, destination.with_suffix(".metadata.json"))
                records.append({
                    "item_id": item_id, "path": str(destination), "cached": False,
                })
            except Exception:
                temporary.unlink(missing_ok=True)
                raise
        return pd.DataFrame(records)
