"""Solar-specific external data adapters."""
from .coes import COESDownloader
from .era5 import ERA5Downloader
from .fichas import FichaDownloader

__all__ = ["COESDownloader", "ERA5Downloader", "FichaDownloader"]
