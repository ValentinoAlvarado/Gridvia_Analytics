"""Solar-specific source adapters."""
from nomoyra.data.sources.coes_generation import COESDownloader

from .era5 import ERA5Downloader
from .era5_cloud import ERA5CloudCoverDownloader
from .fichas import FichaDownloader
from .openmeteo import OpenMeteoHistoricalDownloader

__all__ = [
    "COESDownloader",
    "ERA5CloudCoverDownloader",
    "ERA5Downloader",
    "FichaDownloader",
    "OpenMeteoHistoricalDownloader",
]
