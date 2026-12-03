"""Canonical normalization helpers shared by COES PV metadata parsers."""
from __future__ import annotations

import re

import pandas as pd


class SolarMetadataNormalizer:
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
