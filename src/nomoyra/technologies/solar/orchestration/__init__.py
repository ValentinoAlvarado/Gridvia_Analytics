"""Cohesive orchestration phases for solar research."""
from .acquisition import SolarAcquisitionMixin
from .modeling import SolarModelingMixin
from .preparation import SolarPreparationMixin

__all__ = ["SolarAcquisitionMixin", "SolarModelingMixin", "SolarPreparationMixin"]
