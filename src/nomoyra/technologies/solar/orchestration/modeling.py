"""Solar model execution, bias-correction and prediction-artifact access."""
from __future__ import annotations

import pandas as pd

from nomoyra.technologies.solar.experiments.mbcn import SolarMBCnExperiment


class SolarModelingMixin:
    """Run explicitly requested model/experiment stages and load predictions."""

    def correct_meteorology(self) -> dict:
        self.prepare()
        self.acquire_openmeteo()
        bias_config = self.config.get("bias_correction", {})
        runner = SolarMBCnExperiment(
            output_dir=self.models / "biascorr_v1",
            cache=self.cache,
            minimum_overlap=int(
                bias_config.get("minimum_overlap", 2_000)
            ),
            iterations=int(bias_config.get("iterations", 30)),
            seed=int(bias_config.get("seed", 1)),
        )
        return runner.run(
            self.pipeline.prepared.unified,
            self.raw_openmeteo,
            self.processed / "generation_weather_clean.parquet",
        )

    def run_walkforward(self) -> dict:
        if self.pipeline.prepared is None:
            self.prepare()
        return self.pipeline.fit_walkforward()

    def load_predictions(self) -> pd.DataFrame:
        directory = self.models / "walkforward_v1" / "preds"
        files = sorted(directory.glob("*.parquet"))
        if not files:
            raise FileNotFoundError(f"No walk-forward forecasts in {directory}")
        frames = []
        for path in files:
            frame = pd.read_parquet(path)
            required = {"item_id", "timestamp", "model", "potencia_mw", "0.5"}
            if required - set(frame.columns):
                raise ValueError(f"Invalid daily prediction file preserved: {path}")
            frames.append(frame)
        return pd.concat(frames, ignore_index=True)
