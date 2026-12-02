"""Solar meteorological bias-correction algorithms."""
from .mbcn import COVARS, MBCn, corregir_planta

__all__ = ["COVARS", "MBCn", "corregir_planta"]
