"""Build solar static features from COES sheets, GIS and cached elevation."""
from __future__ import annotations

import time

import pandas as pd
import requests

from nomoyra.data.sources.elevation import OpenElevationSource

from .normalization import SolarMetadataNormalizer
from .sheet_parser import COESTechnicalSheetParser


class StaticFeatureBuilder(SolarMetadataNormalizer):
    """Build the static feature table required by solar forecasting models."""

    def __init__(self, cfg) -> None:
        self.cfg = cfg
        self.fichas_dir = cfg.path("fichas")
        self.gis_url = cfg["fuentes"]["gis_osinergmin"]["url"]
        self.elevation_url = cfg["fuentes"]["elevacion"]["url"]
        self.sheet_parser = COESTechnicalSheetParser()
        self.elevation_source = OpenElevationSource(
            cfg.path("raw") / "elevation_cache"
        )

    def _fetch_gis(self) -> dict:
        params = {
            "where": "TIPO_CENTRAL='CENTRAL SOLAR'",
            "outFields": "EMPRESA,NOMBRE,POT_INST,LATITUD,LONGITUD,PUEST_OPER",
            "returnGeometry": "false",
            "f": "json",
        }
        response = requests.get(self.gis_url, params=params, timeout=60)
        response.raise_for_status()
        payload = response.json()
        if "features" not in payload:
            raise ValueError("OSINERGMIN GIS response does not contain 'features'")
        return {
            feature["attributes"]["NOMBRE"]: feature["attributes"]
            for feature in payload["features"]
        }

    def _obtener_elevacion(self, lat: float, lon: float):
        try:
            response = self.elevation_source.lookup([(lat, lon)])
            return float(response.iloc[0]["altitude_m"])
        except (OSError, RuntimeError, ValueError, KeyError, IndexError):
            return None

    def build(
        self,
        largo: pd.DataFrame,
        meteo_input: pd.DataFrame | None = None,
    ) -> pd.DataFrame:
        """Return static features, reusing the GIS-derived meteo input when supplied."""
        if meteo_input is None:
            gis = self._fetch_gis()
            source_rows = []
            for plant in self.cfg.plantas:
                name = plant.get("nombre_gis")
                attributes = gis.get(name)
                if attributes is None:
                    raise KeyError(
                        f"Solar plant {plant['item_id']} not found in OSINERGMIN GIS: {name}"
                    )
                group = largo.loc[largo["item_id"] == plant["item_id"]]
                if group.empty:
                    continue
                source_rows.append({
                    "item_id": plant["item_id"],
                    "lat": attributes.get("LATITUD"),
                    "lon": attributes.get("LONGITUD"),
                    "pot_inst_mw": attributes.get("POT_INST"),
                    "inicio_csv": pd.to_datetime(group["timestamp"]).min(),
                    "fin_csv": pd.to_datetime(group["timestamp"]).max(),
                })
            meteo_input = pd.DataFrame(source_rows)
        else:
            required = {"item_id", "lat", "lon", "pot_inst_mw"}
            missing = required - set(meteo_input.columns)
            if missing:
                raise ValueError(f"meteo_input is missing columns: {sorted(missing)}")
            meteo_input = meteo_input.copy()
        if meteo_input.empty:
            raise ValueError("No configured solar plants matched the generation dataset")

        rows = []
        missing_sheets = []
        for _, plant in meteo_input.iterrows():
            item_id = plant["item_id"]
            candidates = sorted(self.fichas_dir.glob(f"{item_id}.xls*"))
            if not candidates:
                missing_sheets.append(item_id)
                continue
            attributes = self.sheet_parser.parse(candidates[0])
            attributes.update({
                "item_id": item_id,
                "latitude": float(plant["lat"]),
                "longitude": float(plant["lon"]),
                "altitude_m": self._obtener_elevacion(
                    float(plant["lat"]), float(plant["lon"])
                ),
            })
            rows.append(attributes)
            time.sleep(0.5)

        if missing_sheets:
            raise FileNotFoundError(
                f"COES technical sheets missing for solar plants: {missing_sheets}"
            )
        static = pd.DataFrame(rows)
        static["tracking"] = static["tracking"].apply(self._canon_tracking)
        static["modulo_tecnologia"] = static["modulo_tecnologia"].apply(
            self._canon_technology
        )
        ordered = [
            "item_id", "pot_inst_mw", "tracking", "n_modulos",
            "modulo_tecnologia", "inversor_rendim_max",
            "latitude", "longitude", "altitude_m",
        ]
        return static[ordered]
