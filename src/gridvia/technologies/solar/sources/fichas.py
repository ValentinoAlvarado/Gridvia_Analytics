"""COES technical-sheet downloader for photovoltaic plant metadata."""
from __future__ import annotations

import time
from pathlib import Path

import pandas as pd
import requests

from gridvia.data.sources.base import DataSource


class FichaDownloader(DataSource):
    """Download the COES technical-sheet Excel files for configured solar plants."""

    native_resolution = "static"
    output_resolution = "static"

    def __init__(self, cfg) -> None:
        self.cfg = cfg
        source = cfg["fuentes"]["coes_fichas"]
        super().__init__(cfg.path("fichas"))
        self.base_url = source["base_url"].rstrip("/")
        self.ids = source["ids"]
        self.id_ficha = str(source.get("id_ficha", "35"))
        self.url_export = f"{self.base_url}/ExportarFichaTecnica"
        self.url_download = f"{self.base_url}/DescargarExcel"
        self.url_detail = f"{self.base_url}/IndexDetalle"

    @staticmethod
    def _make_session() -> requests.Session:
        session = requests.Session()
        session.headers.update({
            "User-Agent": "Mozilla/5.0",
            "Origin": "https://www.coes.org.pe",
            "X-Requested-With": "XMLHttpRequest",
        })
        return session

    @staticmethod
    def _is_excel(response: requests.Response) -> bool:
        return (
            response.status_code == 200
            and len(response.content) >= 2_000
            and response.content[:2] in (b"PK", b"\xd0\xcf")
        )

    def _bajar_ficha(
        self, session: requests.Session, id_elemento: int
    ) -> tuple[requests.Response | None, str | None]:
        session.headers["Referer"] = (
            f"{self.url_detail}?idFicha={self.id_ficha}&idElemento={id_elemento}"
        )
        form_headers = {
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"
        }
        payload = {
            "idFicha": self.id_ficha,
            "idElemento": str(id_elemento),
            "opcionComentario": "2",
        }
        response = session.post(
            self.url_export, headers=form_headers, data=payload, timeout=120
        )
        if response.status_code != 200:
            return None, f"export request returned HTTP {response.status_code}"
        try:
            server_file, suggested_name = response.json()
        except (ValueError, TypeError) as exc:
            return None, f"export response was not the expected JSON pair: {exc}"

        downloaded = session.get(
            self.url_download,
            params={"archivo": server_file, "nombre": suggested_name},
            timeout=120,
        )
        return downloaded, None

    def download(self) -> pd.DataFrame:
        session = self._make_session()
        records = []
        for plant, element_id in self.ids.items():
            existing = list(self.raw_dir.glob(f"{plant}.xls*"))
            if existing and max(path.stat().st_size for path in existing) >= 2_000:
                records.append({"item_id": plant, "path": str(existing[0]), "cached": True})
                continue

            try:
                session.get(
                    self.url_detail,
                    params={"idFicha": self.id_ficha, "idElemento": element_id},
                    timeout=60,
                )
                response, error = self._bajar_ficha(session, int(element_id))
                if error or response is None or not self._is_excel(response):
                    records.append({
                        "item_id": plant,
                        "path": None,
                        "cached": False,
                        "error": error or "response was not a valid Excel workbook",
                    })
                else:
                    extension = "xlsx" if response.content[:2] == b"PK" else "xls"
                    destination = self.raw_dir / f"{plant}.{extension}"
                    destination.write_bytes(response.content)
                    records.append({
                        "item_id": plant, "path": str(destination), "cached": False
                    })
            except requests.RequestException as exc:
                records.append({
                    "item_id": plant, "path": None, "cached": False, "error": str(exc)
                })
            time.sleep(1.5)

        return pd.DataFrame(records)

    def validate(self) -> None:
        missing = [
            plant for plant in self.ids
            if not list(self.raw_dir.glob(f"{plant}.xls*"))
        ]
        if missing:
            raise FileNotFoundError(f"Missing COES technical sheets: {missing}")
