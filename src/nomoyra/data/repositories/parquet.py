"""Local Parquet repository implementing the shared DatasetRepository contract."""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

from nomoyra.core.contracts import DatasetRepository

_DATASET_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,119}$")


class ParquetDatasetRepository(DatasetRepository):
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, dataset_id: str) -> Path:
        if not _DATASET_ID.fullmatch(dataset_id):
            raise ValueError(f"Invalid dataset ID: {dataset_id!r}")
        return self.root / f"{dataset_id}.parquet"

    def load(self, dataset_id: str) -> pd.DataFrame:
        path = self._path(dataset_id)
        if not path.is_file():
            raise FileNotFoundError(path)
        return pd.read_parquet(path)

    def save(self, dataset_id: str, frame: pd.DataFrame) -> Path:
        path = self._path(dataset_id)
        if path.exists():
            raise FileExistsError(path)
        if frame.empty:
            raise ValueError("Refusing to persist an empty dataset")
        temporary = path.with_name(f"{path.stem}.tmp.parquet")
        frame.to_parquet(temporary, index=False)
        temporary.replace(path)
        return path
