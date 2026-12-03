"""Shared forecast metrics with optional AutoGluon scorer loaded lazily."""
from __future__ import annotations

from importlib import import_module

from .forecasting import ForecastMetricSet, ForecastMetrics


def __getattr__(name: str):
    if name != "PearsonR":
        raise AttributeError(name)
    value = getattr(import_module(".pearson", __name__), name)
    globals()[name] = value
    return value


__all__ = ["ForecastMetricSet", "ForecastMetrics", "PearsonR"]
