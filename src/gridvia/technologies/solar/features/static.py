"""Build solar-plant static features from COES sheets and OSINERGMIN GIS."""
from __future__ import annotations

import re
import time

import pandas as pd
import requests


class StaticFeatureBuilder:
    def __init__(self, cfg) -> None:
        self.cfg = cfg
        self.fichas_dir = cfg.path("fichas")
        self.gis_url = cfg["fuentes"]["gis_osinergmin"]["url"]
        self.elevation_url = cfg["fuentes"]["elevacion"]["url"]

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

    @staticmethod
    def _norm(value):
        if pd.isna(value):
            return None
        value = str(value).strip()
        return None if value.lower() in {
            "no aplica", "sin datos", "n/a", "na", "", "nan", "none"
        } else value

    @classmethod
    def _to_float(cls, value):
        normalized = cls._norm(value)
        if normalized is None:
            return None
        match = re.search(r"-?\d+(?:\.\d+)?", normalized.replace(",", ""))
        return float(match.group()) if match else None

    @classmethod
    def _to_int(cls, value):
        number = cls._to_float(value)
        return int(number) if number is not None else None

    @classmethod
    def _extract_max_pct(cls, value):
        normalized = cls._norm(value)
        if normalized is None:
            return None
        match = re.search(r"(\d+(?:\.\d+)?)\s*%?", normalized)
        return float(match.group(1)) if match else None

    @staticmethod
    def _find_row(frame: pd.DataFrame, keywords: list[str]):
        for _, row in frame.iterrows():
            values = [value for value in row.values if pd.notna(value)]
            text = " ".join(str(value) for value in values).lower()
            if all(keyword.lower() in text for keyword in keywords) and values:
                return values[-1]
        return None

    def _parse_ficha(self, path) -> dict:
        workbook = pd.ExcelFile(path)
        central_sheet = next(
            (
                sheet for sheet in workbook.sheet_names
                if "CENTRAL" in sheet.upper() and "COMPONENTE" not in sheet.upper()
            ),
            None,
        )
        component_sheet = next(
            (sheet for sheet in workbook.sheet_names if "COMPONENTE" in sheet.upper()),
            None,
        )
        if central_sheet is None:
            raise ValueError(f"No CENTRALES sheet found in {path}; sheets={workbook.sheet_names}")

        central = pd.read_excel(workbook, sheet_name=central_sheet, header=None)
        component = (
            pd.read_excel(workbook, sheet_name=component_sheet, header=None)
            if component_sheet else None
        )
        result = {
            "pot_inst_mw": self._to_float(
                self._find_row(central, ["Potencia nominal de la central"])
            ),
            "tracking": self._norm(
                self._find_row(central, ["Tecnología del seguimiento"])
            ),
            "n_modulos": self._to_int(
                self._find_row(central, ["Número total de módulos"])
            ),
            "nivel_mt_kv": self._to_float(
                self._find_row(central, ["Nivel de media tensión"])
            ),
            "horas_eq_anuales": self._to_int(
                self._find_row(central, ["Horas de utilización", "anual"])
            ),
        }

        if component is not None:
            module_start = inverter_start = None
            for index, row in component.iterrows():
                text = " ".join(
                    str(value) for value in row.values if pd.notna(value)
                ).upper()
                if module_start is None and "MÓDULO" in text:
                    module_start = index
                elif module_start is not None and inverter_start is None and "INVERSOR" in text:
                    inverter_start = index
                    break
            module_frame = (
                component.iloc[module_start:inverter_start]
                if module_start is not None else component
            )
            inverter_frame = (
                component.iloc[inverter_start:]
                if inverter_start is not None else component
            )
            result.update({
                "modulo_fabricante": self._norm(
                    self._find_row(module_frame, ["Fabricante"])
                ),
                "modulo_tecnologia": self._norm(
                    self._find_row(module_frame, ["Tecnología"])
                ),
                "inversor_fabricante": self._norm(
                    self._find_row(inverter_frame, ["Fabricante"])
                ),
                "inversor_rendim_max": self._extract_max_pct(
                    self._find_row(inverter_frame, ["Rendimiento"])
                ),
            })
        else:
            result.update({
                "modulo_fabricante": None,
                "modulo_tecnologia": None,
                "inversor_fabricante": None,
                "inversor_rendim_max": None,
            })
        return result

    @staticmethod
    def _canon_tracking(value):
        if pd.isna(value):
            return None
        value = str(value).lower()
        if "fij" in value:
            return "fijo"
        if "vertical" in value:
            return "eje_vertical"
        if any(term in value for term in ("horizontal", "horiz", "1 eje", "un eje")):
            return "eje_horizontal"
        return None

    @staticmethod
    def _canon_technology(value):
        if pd.isna(value):
            return None
        value = str(value).lower()
        if "amorfo" in value:
            return "mixto_aSi_polySi"
        if "bifacial" in value:
            return "bifacial"
        if "monofacial" in value:
            return "monofacial"
        if "mono" in value:
            return "mono_si"
        if "poli" in value or "policri" in value:
            return "poly_si"
        if "tipo p" in value or "tipo_p" in value:
            return "tipo_p"
        return None

    def _obtener_elevacion(self, lat: float, lon: float, retry: int = 2):
        for attempt in range(retry + 1):
            try:
                response = requests.get(
                    self.elevation_url,
                    params={"locations": f"{lat},{lon}"},
                    timeout=20,
                )
                response.raise_for_status()
                return response.json()["results"][0]["elevation"]
            except (requests.RequestException, KeyError, IndexError, ValueError):
                if attempt == retry:
                    return None
                time.sleep(2)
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
            attributes = self._parse_ficha(candidates[0])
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
