"""Solar photovoltaic research domain with lazy workflow construction."""
from __future__ import annotations

from importlib import import_module

from .definition import SolarPVModule


def __getattr__(name: str):
    if name != "SolarResearchWorkflow":
        raise AttributeError(name)
    value = getattr(import_module(".workflow", __name__), name)
    globals()[name] = value
    return value


__all__ = ["SolarPVModule", "SolarResearchWorkflow"]
