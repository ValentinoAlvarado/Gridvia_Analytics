"""Parse photovoltaic plant and equipment attributes from COES workbooks."""
from __future__ import annotations

import pandas as pd

from .normalization import SolarMetadataNormalizer


class COESTechnicalSheetParser(SolarMetadataNormalizer):
    """Extract the plant and module/inverter data from the original COES sheets."""

    @staticmethod
    def _find_row(frame: pd.DataFrame, keywords: list[str]):
        for _, row in frame.iterrows():
            values = [value for value in row.values if pd.notna(value)]
            text = " ".join(str(value) for value in values).lower()
            if all(keyword.lower() in text for keyword in keywords) and values:
                return values[-1]
        return None

    def parse(self, path) -> dict:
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
