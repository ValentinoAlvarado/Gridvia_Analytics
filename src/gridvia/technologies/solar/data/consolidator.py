"""Consolidate monthly COES generation exports into a canonical long table."""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path

import pandas as pd


class PlantConsolidator:
    """Normalize COES labels and build [item_id, timestamp, potencia_mw]."""

    MAPEO = {
        "RUBI_CIRCUITO_1-5": "RUBI",
        "RUBI_CIRCUITO_6-10": "RUBI",
        "GTSMAJES": "MAJES",
        "MOQUEGUA_SOLAR": "MOQUEGUA_FV",
        "PANAM_SOLAR": "PANAMERICANA",
        "GTSREPAR": "REPARTICION",
        "TACNA_SOLAR": "TACNA",
        "YARUCAYA": "YARUCAYA",
        "INTIPAMPA_SOLAR": "INTIPAMPA",
        "EXPANSION_INTIPAMPA": "EXPANSION_INTIPAMPA",
        "COENERGY": "COENERGY",
        "MATARANI": "MATARANI",
        "SAN_MARTIN_SOLAR-BL1": "SAN_MARTIN",
        "SAN_MARTIN_SOLAR-BL2": "SAN_MARTIN",
        "SUNNY-BL1": "SUNNY",
        "SUNNY-BL2": "SUNNY",
        "SUNNY_EXPANSION-BL1": "SUNNY_EXPANSION",
        "SUNNY_EXPANSION-BL2": "SUNNY_EXPANSION",
        "CARHUAQUERO_CS": "CARHUAQUERO",
        "CLEMESI": "CLEMESI",
    }

    def __init__(self, cfg) -> None:
        self.cfg = cfg
        self.raw_dir = cfg.path("coes_csv")
        self.output_frequency = cfg.get("resolucion", {}).get("coes_salida", "1h")

    @staticmethod
    def normalize_label(column: str) -> str:
        label = column.split(" -", 1)[-1].strip().upper()
        label = "".join(
            char
            for char in unicodedata.normalize("NFD", label)
            if unicodedata.category(char) != "Mn"
        )
        label = re.sub(r"\s+", "_", label)
        return re.sub(r"_+", "_", label)

    def _read_month(self, path: str | Path) -> pd.DataFrame:
        errors = []
        frame = None
        for encoding in ("utf-8", "latin-1"):
            try:
                frame = pd.read_csv(path, encoding=encoding, skipinitialspace=True)
                break
            except (UnicodeDecodeError, pd.errors.ParserError) as exc:
                errors.append(f"{encoding}: {exc}")
        if frame is None:
            raise OSError(f"Could not read COES CSV {path}: {'; '.join(errors)}")
        if frame.empty or len(frame.columns) < 2:
            raise ValueError(f"COES CSV has no usable generation columns: {path}")

        frame.columns = [str(column).strip() for column in frame.columns]
        time_column = frame.columns[0]
        timestamps = pd.to_datetime(frame.pop(time_column), dayfirst=True, errors="coerce")
        frame.index = timestamps
        frame.index.name = "timestamp"
        frame = frame.loc[frame.index.notna()]

        mapped: dict[str, pd.Series] = {}
        for column in frame.columns:
            canonical = self.MAPEO.get(self.normalize_label(str(column)))
            if canonical is None:
                continue
            values = pd.to_numeric(frame[column], errors="coerce")
            mapped[canonical] = (
                mapped[canonical].add(values, fill_value=0)
                if canonical in mapped
                else values
            )
        if not mapped:
            raise ValueError(f"No COES columns matched the configured solar mapping in {path}")
        return pd.DataFrame(mapped, index=frame.index).sort_index()

    def consolidate(self) -> pd.DataFrame:
        files = sorted(self.raw_dir.glob("*.csv"))
        if not files:
            raise FileNotFoundError(f"No monthly COES CSV files found in {self.raw_dir}")

        wide = pd.concat((self._read_month(path) for path in files)).sort_index()
        wide = wide.loc[~wide.index.duplicated(keep="first")]
        wide = wide.resample(self.output_frequency, label="right", closed="right").mean()

        try:
            configured_ids = self.cfg.item_ids
        except (AttributeError, KeyError):
            configured_ids = []
        if configured_ids:
            missing_plants = [plant for plant in configured_ids if plant not in wide.columns]
            if missing_plants:
                raise ValueError(
                    "COES data is missing configured solar plant series: "
                    f"{missing_plants}"
                )
            wide = wide.loc[:, configured_ids]

        if wide.empty:
            raise ValueError("COES consolidation produced an empty time series")
        full_index = pd.date_range(wide.index.min(), wide.index.max(), freq=self.output_frequency)
        wide = wide.reindex(full_index)
        wide.index.name = "timestamp"

        return (
            wide.reset_index()
            .melt(id_vars="timestamp", var_name="item_id", value_name="potencia_mw")
            .sort_values(["item_id", "timestamp"])
            .reset_index(drop=True)
        )
