"""Solar generation forecasting models and model runners."""
from .baselines import SmartPersistenceModelV2
from .metrics import PearsonR
from .walkforward import WalkForwardRunner

__all__ = ["SmartPersistenceModelV2", "PearsonR", "WalkForwardRunner"]
