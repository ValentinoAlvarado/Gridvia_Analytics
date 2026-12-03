"""Resumable monthly COES CSV acquisition for solar-generation meters."""
from __future__ import annotations

import calendar
import time
from pathlib import Path

import requests

from nomoyra.data.sources.base import DataSource

BASE_URL = "https://www.coes.org.pe/Portal/mediciones/medidoresgeneracion"

EMPRESAS = (
    "14260,69,15214,11772,12439,11777,10481,12056,12362,13196,12896,10628,15707,"
    "10420,12708,13165,10901,15571,12584,11095,17,11153,58,19,10684,30,27,40,11228,23,24,2,"
    "11389,11129,14173,11412,206,11544,11058,12097,10552,11429,12884,15624,15392,10725,11527,"
    "10647,14973,11981,11840,11841,12974,10974,11258,11644,11444,11940,12364,11149,11528,12634,"
    "12624,13726,12479,14807,11185,13,10916,13965,67,108,11217,12480,15259,11102,13120,11218,"
    "11063,149,11323,13966,15009,61,10913,10587,8,138,12758,11103,15080,10,15683,14342,13984,"
    "167,10422,180,11146,15014,4,5,9,76,11563,10636,11509,12096,11395,13783,18,48,10582,11064,"
    "47,11100,10755,12190,11053,10984,11101,11486,6,11567,10767,11894"
)

class COESDownloader(DataSource):
    """Download monthly generation CSVs only; consolidation belongs to data/consolidator."""

    def __init__(
        self,
        raw_dir: str | Path = "data/raw/coes_csv",
        anio_ini: int = 2018,
        mes_ini: int = 1,
        anio_fin: int = 2026,
        mes_fin: int = 5,
        cookie_path: str | Path = "cookie.txt",
        base_url: str = BASE_URL,
    ) -> None:
        super().__init__(raw_dir)
        self.anio_ini, self.mes_ini = int(anio_ini), int(mes_ini)
        self.anio_fin, self.mes_fin = int(anio_fin), int(mes_fin)
        self.cookie_path = Path(cookie_path)
        self.base_url = base_url.rstrip("/")
        if not 1 <= self.mes_ini <= 12 or not 1 <= self.mes_fin <= 12:
            raise ValueError("COES month values must be between 1 and 12")
        if (self.anio_ini, self.mes_ini) > (self.anio_fin, self.mes_fin):
            raise ValueError("COES download start must be earlier than or equal to end")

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
        session.get(self.base_url, timeout=60)
        return session

    @staticmethod
    def _payload(start_date: str, end_date: str) -> dict[str, str]:
        return {
            "fechaInicial": start_date,
            "fechaFinal": end_date,
            "empresas": EMPRESAS,
            "tiposGeneracion": "3",
            "central": "1",
            "parametros": "1",
            "tipo": "3",
        }

    @staticmethod
    def _is_csv(response: requests.Response) -> bool:
        content_type = response.headers.get("Content-Type", "").lower()
        accepted_type = any(
            token in content_type
            for token in ("csv", "octet-stream", "vnd.ms-excel", "text/plain")
        )
        if response.status_code != 200 or len(response.content) <= 2_000:
            return False
        if not accepted_type or "text/html" in content_type:
            return False

        sample = response.content[:8_192].decode("utf-8-sig", errors="replace").lstrip()
        if sample.lower().startswith(("<!doctype html", "<html", "{", "[")):
            return False
        candidate_rows = [line for line in sample.splitlines()[:10] if line.strip()]
        return any(
            any(delimiter in line for delimiter in (",", ";", "\\t"))
            for line in candidate_rows
        )

    def _download_month(
        self, session: requests.Session, first_day: str, last_day: str
    ) -> requests.Response:
        headers = {
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"
        }
        payload = self._payload(first_day, last_day)
        session.post(
            f"{self.base_url}/validarexportacion",
            headers=headers,
            data=payload,
            timeout=120,
        )
        session.post(
            f"{self.base_url}/exportar",
            headers=headers,
            data=payload,
            timeout=120,
        )
        return session.get(
            f"{self.base_url}/descargar",
            params={"tipo": "3"},
            timeout=120,
        )

    def download_month(self, year: int, month: int) -> Path:
        """Download one month for a controlled connectivity/data-format check.

        Existing non-empty files are reused. Existing incomplete files are
        preserved and raise an error; this method never overwrites artifacts.
        """
        year, month = int(year), int(month)
        if not 1 <= month <= 12:
            raise ValueError("COES month must be between 1 and 12")
        destination = self.raw_dir / f"solar_{year}_{month:02d}.csv"
        if destination.exists():
            if destination.is_file() and destination.stat().st_size > 2_000:
                return destination
            raise RuntimeError(
                f"Existing COES monthly file is incomplete and was preserved: {destination}"
            )
        last_day = calendar.monthrange(year, month)[1]
        session = self._make_session()
        response = self._download_month(
            session, f"01/{month:02d}/{year}", f"{last_day:02d}/{month:02d}/{year}"
        )
        if not self._is_csv(response):
            raise RuntimeError(
                f"COES did not return a valid CSV for {year}-{month:02d}; "
                f"status={response.status_code}, bytes={len(response.content)}"
            )
        temporary = destination.with_name(f"{destination.name}.tmp")
        temporary.write_bytes(response.content)
        temporary.replace(destination)
        return destination

    def download(self) -> list[Path]:
        session = self._make_session()
        downloaded = []
        year, month = self.anio_ini, self.mes_ini
        while (year, month) <= (self.anio_fin, self.mes_fin):
            destination = self.raw_dir / f"solar_{year}_{month:02d}.csv"
            if self.cache_exists(destination.name):
                downloaded.append(destination)
            else:
                last_day = calendar.monthrange(year, month)[1]
                try:
                    response = self._download_month(
                        session,
                        f"01/{month:02d}/{year}",
                        f"{last_day:02d}/{month:02d}/{year}",
                    )
                    if self._is_csv(response):
                        destination.write_bytes(response.content)
                        downloaded.append(destination)
                    else:
                        session = self._make_session()
                except requests.RequestException:
                    session = self._make_session()
                time.sleep(2.5)

            month += 1
            if month > 12:
                month, year = 1, year + 1
        return downloaded

    def descargar(self) -> list[Path]:
        """Backward-compatible Spanish method name."""
        return self.download()
