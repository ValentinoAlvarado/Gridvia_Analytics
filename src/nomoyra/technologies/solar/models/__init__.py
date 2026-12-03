"""Solar model API with lazy imports for optional ML dependencies."""
from __future__ import annotations

from importlib import import_module

_EXPORTS = {
    "SmartPersistenceModelV2": ".baselines",
    "PearsonR": ".metrics",
    "ForecastMetrics": ".metrics",
    "WalkForwardRunner": ".walkforward",
}


def __getattr__(name: str):
    module = _EXPORTS.get(name)
    if module is None:
        raise AttributeError(name)
    value = getattr(import_module(module, __name__), name)
    globals()[name] = value
    return value


__all__ = list(_EXPORTS)
