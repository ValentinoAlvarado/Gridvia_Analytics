"""Legacy solar model namespace with lazy re-exports from Nomoyra."""
from __future__ import annotations

from importlib import import_module

_EXPORTS = {
    "SmartPersistenceModelV2": "nomoyra.technologies.solar.models.baselines",
    "PearsonR": "nomoyra.technologies.solar.models.metrics",
    "ForecastMetrics": "nomoyra.technologies.solar.models.metrics",
    "WalkForwardRunner": "nomoyra.technologies.solar.models.walkforward",
}


def __getattr__(name: str):
    module = _EXPORTS.get(name)
    if module is None:
        raise AttributeError(name)
    value = getattr(import_module(module), name)
    globals()[name] = value
    return value


__all__ = list(_EXPORTS)
