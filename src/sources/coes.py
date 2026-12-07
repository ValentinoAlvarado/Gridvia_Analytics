"""
COESDownloader: adquisición reanudable y consolidación de generación solar COES.

Conserva el procedimiento validado del notebook:
- exportación mensual mediante validar -> exportar -> descargar;
- caché mensual para reanudar ejecuciones;
- normalización y mapeo de medidores/circuitos a plantas;
- suma de bloques que pertenecen a una misma planta;
- deduplicación de timestamps y remuestreo configurable.

La resolución nativa declarada por COES es 15 min. La salida por defecto
permanece en 1 h para exp01; exp02 puede solicitar 15 min.
"""
from __future__ import annotations

import calendar
import glob
import os
import re
import time
import unicodedata
from pathlib import Path

import pandas as pd
import requests

from .base import DataSource


BASE_URL = "https://www.coes.org.pe/Portal/mediciones/medidoresgeneracion"

EMPRESAS = (
    "14260,69,15214,11772,12439,11777,10481,12056,12362,13196,12896,10628,"
    "15707,10420,12708,13165,10901,15571,12584,11095,17,11153,58,19,10684,"
    "30,27,40,11228,23,24,2,11389,11129,14173,11412,206,11544,11058,12097,"
    "10552,11429,12884,15624,15392,10725,11527,10647,14973,11981,11840,"
    "11841,12974,10974,11258,11644,11444,11940,12364,11149,11528,12634,"
    "12624,13726,12479,14807,11185,13,10916,13965,67,108,11217,12480,15259,"
    "11102,13120,11218,11063,149,11323,13966,15009,61,10913,10587,8,138,"
    "12758,11103,15080,10,15683,14342,13984,167,10422,180,11146,15014,4,5,"
    "9,76,11563,10636,11509,12096,11395,13783,18,48,10582,11064,47,11100,"
    "10755,12190,11053,10984,11101,11486,6,11567,10767,11894"
)

class COESDownloader(DataSource):
    """Descarga y consolida mediciones de generación solar del COES."""

    native_resolution = "15min"

    def __init__(self, cfg, output_resolution: str | None = None):
        self.cfg = cfg
        paths = cfg["paths"]
        super().__init__(paths["coes_csv"])
        periodo = cfg["periodo"]
        inicio = pd.Timestamp(periodo["inicio"])
        fin = pd.Timestamp(periodo["fin"])
        self.anio_ini, self.mes_ini = inicio.year, inicio.month
        self.anio_fin, self.mes_fin = fin.year, fin.month
        self.output_resolution = output_resolution or cfg["resolucion"]["coes_salida"]
        self.base_url = cfg.get("fuentes", {}).get("coes", {}).get("base_url", BASE_URL)
        self.cookie_path = Path(cfg.get("credenciales", {}).get("cookie_coes", "cookie.txt"))
        self.empresas = EMPRESAS

    def _make_session(self) -> requests.Session:
        session = requests.Session()
        session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Origin": "https://www.coes.org.pe",
            "Referer": self.base_url,
            "X-Requested-With": "XMLHttpRequest",
        })
        if self.cookie_path.is_file():
            cookie = self.cookie_path.read_text(encoding="utf-8").strip()
            if cookie:
                session.headers["Cookie"] = cookie
        response = session.get(self.base_url, timeout=60)
        response.raise_for_status()
        return session

    def _payload(self, fecha_inicial: str, fecha_final: str) -> dict:
        return {
            "fechaInicial": fecha_inicial,
            "fechaFinal": fecha_final,
            "empresas": self.empresas,
            "tiposGeneracion": "3",
            "central": "1",
            "parametros": "1",
            "tipo": "3",
        }

    @staticmethod
    def _es_csv(response: requests.Response) -> bool:
        content_type = response.headers.get("Content-Type", "").lower()
        return (
            response.status_code == 200
            and len(response.content) > 2000
            and any(token in content_type for token in ("csv", "text", "octet"))
        )

    def _bajar_mes(self, session: requests.Session, fi: str, ff: str) -> requests.Response:
        headers = {"Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"}
        payload = self._payload(fi, ff)
        validation = session.post(
            f"{self.base_url}/validarexportacion",
            headers=headers, data=payload, timeout=120,
        )
        validation.raise_for_status()
        export = session.post(
            f"{self.base_url}/exportar",
            headers=headers, data=payload, timeout=120,
        )
        export.raise_for_status()
        return session.get(
            f"{self.base_url}/descargar", params={"tipo": "3"}, timeout=120,
        )

    def descargar(self):
        """Descarga meses faltantes; conserva intactos los archivos en caché."""
        session = self._make_session()
        year, month = self.anio_ini, self.mes_ini

        while (year, month) <= (self.anio_fin, self.mes_fin):
            filename = f"solar_{year}_{month:02d}.csv"
            if self._existe_cache(filename):
                print(f"COES {year}-{month:02d}: caché encontrada")
            else:
                last_day = calendar.monthrange(year, month)[1]
                fi = f"01/{month:02d}/{year}"
                ff = f"{last_day:02d}/{month:02d}/{year}"
                try:
                    response = self._bajar_mes(session, fi, ff)
                    if self._es_csv(response):
                        target = self.raw_dir / filename
                        temporary = target.with_suffix(".csv.part")
                        temporary.write_bytes(response.content)
                        temporary.replace(target)
                        print(f"COES {year}-{month:02d}: descargado ({len(response.content)} bytes)")
                    else:
                        raise RuntimeError(
                            f"Respuesta COES no válida: HTTP {response.status_code}, "
                            f"Content-Type={response.headers.get('Content-Type')!r}, "
                            f"bytes={len(response.content)}"
                        )
                except Exception as exc:
                    print(f"COES {year}-{month:02d}: ERROR: {exc}")
                    session.close()
                    session = self._make_session()
                time.sleep(2.5)

            month += 1
            if month > 12:
                month, year = 1, year + 1

        session.close()
        return self

    @staticmethod
    def _normalizar_etiqueta(col: str) -> str:
        value = col.split(" -", 1)[-1].strip().upper()
        value = "".join(
            char for char in unicodedata.normalize("NFD", value)
            if unicodedata.category(char) != "Mn"
        )
        value = re.sub(r"\\s+", "_", value)
        return re.sub(r"_+", "_", value)

    def _mapeo(self) -> dict[str, str]:
        # Mantener un único registro de equivalencias en consolidator.py.
        from ..data.consolidator import PlantConsolidator
        return PlantConsolidator.MAPEO

    def _leer_csv_mes(self, path: str | Path) -> pd.DataFrame:
        frame = None
        last_error = None
        for encoding in ("utf-8", "latin-1"):
            try:
                frame = pd.read_csv(path, encoding=encoding, skipinitialspace=True)
                break
            except Exception as exc:
                last_error = exc
        if frame is None:
            raise OSError(f"No se pudo leer {path}: {last_error}")

        frame.columns = [str(column).strip() for column in frame.columns]
        time_column = frame.columns[0]
        frame[time_column] = pd.to_datetime(
            frame[time_column], dayfirst=True, errors="coerce"
        )
        frame = frame.loc[frame[time_column].notna()].set_index(time_column)
        frame.index.name = "timestamp"

        output: dict[str, pd.Series] = {}
        mapping = self._mapeo()
        for column in frame.columns:
            item_id = mapping.get(self._normalizar_etiqueta(column))
            if item_id is None:
                continue
            values = pd.to_numeric(frame[column], errors="coerce")
            output[item_id] = output[item_id].add(values, fill_value=0) if item_id in output else values
        return pd.DataFrame(output)

    def consolidar(self) -> pd.DataFrame:
        """Consolida la caché mensual a formato largo y resolución solicitada."""
        files = sorted(glob.glob(str(self.raw_dir / "solar_*.csv")))
        if not files:
            raise FileNotFoundError(
                f"No hay CSV COES en {self.raw_dir}. Ejecuta descargar() primero."
            )

        parts = [self._leer_csv_mes(path) for path in files]
        wide = pd.concat(parts).sort_index()
        wide = wide.loc[~wide.index.duplicated(keep="first")]

        if self.output_resolution == "15min":
            output = wide
        elif self.output_resolution == "1h":
            output = wide.resample("1h", label="right", closed="right").mean()
        else:
            output = wide.resample(self.output_resolution, label="right", closed="right").mean()

        return (
            output.rename_axis("timestamp")
            .reset_index()
            .melt(id_vars="timestamp", var_name="item_id", value_name="potencia_mw")
            .dropna(subset=["potencia_mw"])
            .sort_values(["item_id", "timestamp"])
            .reset_index(drop=True)
        )

    def run(self) -> pd.DataFrame:
        """Ejecuta adquisición reanudable y entrega datos consolidados."""
        self.descargar()
        return self.consolidar()
