"""Resumable plant-by-plant MBCn correction for solar meteorological covariates."""
from __future__ import annotations

import os
import pickle
from pathlib import Path

import pandas as pd

from nomoyra.core.cache import ArtifactCache
from nomoyra.technologies.solar.bias_correction.mbcn import COVARS, corregir_planta


class SolarMBCnExperiment:
    def __init__(
        self, output_dir: str | Path, cache: ArtifactCache,
        minimum_overlap: int = 2_000, iterations: int = 30, seed: int = 1,
    ) -> None:
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.cache = cache
        self.minimum_overlap = minimum_overlap
        self.iterations = iterations
        self.seed = seed

    def run(
        self, era5: pd.DataFrame, openmeteo_dir: str | Path,
        era5_input_path: str | Path,
    ) -> dict[str, dict]:
        source_dir = Path(openmeteo_dir)
        diagnostics = {}
        for asset_id in sorted(era5["item_id"].unique()):
            source = source_dir / f"{asset_id}.parquet"
            output = self.output_dir / f"{asset_id}_corr.parquet"
            diag_path = self.output_dir / f"{asset_id}_diagnostics.pkl"
            stage = f"mbcn_{str(asset_id).lower()}"
            parameters = {
                "algorithm": "MBCn",
                "variables": list(COVARS),
                "iterations": self.iterations,
                "seed": self.seed,
                "minimum_overlap": self.minimum_overlap,
            }
            inputs = [Path(era5_input_path), source]
            if not source.is_file():
                continue
            if self.cache.is_current(stage, [output], inputs, parameters):
                if diag_path.is_file():
                    with diag_path.open("rb") as stream:
                        diagnostics[asset_id] = pickle.load(stream)
                continue
            if output.is_file():
                if self.cache.has_manifest(stage):
                    raise RuntimeError(
                        f"Stale MBCn output preserved for {asset_id}: {output}"
                    )
                legacy = pd.read_parquet(output)
                if not legacy.empty and set(COVARS).issubset(legacy.columns):
                    self.cache.record(stage, [output], inputs, parameters)
                    if diag_path.is_file():
                        with diag_path.open("rb") as stream:
                            diagnostics[asset_id] = pickle.load(stream)
                    continue
                raise RuntimeError(
                    f"Invalid MBCn output preserved for {asset_id}: {output}"
                )

            era = era5.loc[
                era5["item_id"] == asset_id, ["timestamp", *COVARS]
            ].set_index("timestamp")
            om = pd.read_parquet(source).set_index("timestamp")
            era.index, om.index = pd.to_datetime(era.index), pd.to_datetime(om.index)
            common = era.index.intersection(om.index)
            if len(common) < self.minimum_overlap:
                continue
            era_pair = era.loc[common].copy()
            om_pair = om.loc[common, COVARS].copy()
            era_pair["hour"], om_pair["hour"] = common.hour, common.hour
            valid = (
                era_pair[COVARS].notna().all(axis=1)
                & om_pair[COVARS].notna().all(axis=1)
            )
            era_pair, om_pair = era_pair.loc[valid], om_pair.loc[valid]
            if len(era_pair) < self.minimum_overlap:
                continue
            corrected, stats = corregir_planta(
                era_pair, om_pair, n_iter=self.iterations, seed=self.seed
            )
            temporary = output.with_name(f"{output.stem}.tmp.parquet")
            corrected.to_parquet(temporary)
            temporary.replace(output)
            temporary_diag = diag_path.with_suffix(".pkl.tmp")
            with temporary_diag.open("wb") as stream:
                pickle.dump(stats, stream)
            os.replace(temporary_diag, diag_path)
            self.cache.record(stage, [output], inputs, parameters)
            diagnostics[asset_id] = stats
        return diagnostics
