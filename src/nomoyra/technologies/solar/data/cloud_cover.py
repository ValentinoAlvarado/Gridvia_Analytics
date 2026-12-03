"""Reader for ERA5 total-cloud-cover NetCDF and ZIP files."""
from __future__ import annotations

import tempfile
import zipfile
from pathlib import Path

import pandas as pd


class ERA5CloudCoverReader:
    VARIABLES = ("tcc", "total_cloud_cover")

    def _open(self, path: Path):
        import xarray as xr

        if zipfile.is_zipfile(path):
            with tempfile.TemporaryDirectory(prefix="nomoyra-tcc-") as directory:
                with zipfile.ZipFile(path) as archive:
                    archive.extractall(directory)
                candidates = sorted(Path(directory).rglob("*.nc"))
                if not candidates:
                    raise ValueError(f"No NetCDF found inside {path}")
                return xr.open_dataset(candidates[0]).load()
        errors = []
        for engine in ("netcdf4", "h5netcdf", "scipy"):
            try:
                return xr.open_dataset(path, engine=engine).load()
            except Exception as exc:
                errors.append(f"{engine}: {exc}")
        raise OSError(f"Cannot read {path}: {'; '.join(errors)}")

    def read_asset(self, path: str | Path, asset_id: str) -> pd.DataFrame:
        file_path = Path(path)
        if not file_path.is_file():
            raise FileNotFoundError(file_path)
        with self._open(file_path) as dataset:
            variable = next(
                (name for name in self.VARIABLES if name in dataset.data_vars),
                None,
            )
            if variable is None:
                raise KeyError(f"No total-cloud-cover variable in {file_path}")
            frame = dataset[[variable]].to_dataframe().reset_index()
        time_col = next((name for name in ("valid_time", "time") if name in frame), None)
        if time_col is None:
            raise KeyError("ERA5 TCC data has no time coordinate")
        frame = frame.rename(columns={time_col: "timestamp", variable: "tcc"})
        frame["timestamp"] = pd.to_datetime(frame["timestamp"])
        if frame["timestamp"].dt.tz is not None:
            frame["timestamp"] = (
                frame["timestamp"].dt.tz_convert("America/Lima").dt.tz_localize(None)
            )
        frame = frame[["timestamp", "tcc"]].dropna().drop_duplicates("timestamp")
        frame["item_id"] = asset_id
        return frame.sort_values("timestamp").reset_index(drop=True)

    def read_directory(self, directory: str | Path) -> pd.DataFrame:
        root = Path(directory)
        files = sorted(root.glob("*_tcc.nc")) + sorted(root.glob("*_tcc.zip"))
        frames = [
            self.read_asset(
                path,
                path.name.removesuffix("_tcc.nc").removesuffix("_tcc.zip"),
            )
            for path in files
        ]
        if not frames:
            raise FileNotFoundError(f"No TCC NetCDF/ZIP files in {root}")
        return pd.concat(frames, ignore_index=True)
