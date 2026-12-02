"""Base interface for external data sources."""
from __future__ import annotations

from pathlib import Path

import pandas as pd


class DataSource:
    """Minimal local-cache-aware base class.

    Both legacy Spanish descargar and English download method names are
    accepted during migration. Concrete adapters implement one of them.
    """

    def __init__(self, raw_dir: str | Path) -> None:
        self.raw_dir = Path(raw_dir)
        self.raw_dir.mkdir(parents=True, exist_ok=True)

    def cache_path(self, name: str) -> Path:
        return self.raw_dir / name

    def cache_exists(self, name: str, min_bytes: int = 2_000) -> bool:
        path = self.cache_path(name)
        return path.is_file() and path.stat().st_size >= min_bytes

    def _existe_cache(self, nombre: str, min_bytes: int = 2_000) -> bool:
        return self.cache_exists(nombre, min_bytes)

    def download(self, *args, **kwargs):
        method = type(self).__dict__.get("descargar")
        if method is not None:
            return method(self, *args, **kwargs)
        raise NotImplementedError(f"{type(self).__name__} must implement download()")

    def descargar(self, *args, **kwargs):
        method = type(self).__dict__.get("download")
        if method is not None:
            return method(self, *args, **kwargs)
        raise NotImplementedError(f"{type(self).__name__} must implement descargar()")
