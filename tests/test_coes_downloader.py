from __future__ import annotations

import pandas as pd

from src.sources.coes import COESDownloader


class FakeConfig(dict):
    def __init__(self, root, resolution="15min"):
        super().__init__(
            paths={"coes_csv": str(root)},
            periodo={"inicio": "2024-01-01", "fin": "2024-01-31"},
            resolucion={"coes_salida": resolution},
            credenciales={"cookie_coes": str(root / "cookie.txt")},
            fuentes={"coes": {}},
        )


def test_coes_consolidates_parallel_circuits(tmp_path):
    cfg = FakeConfig(tmp_path)
    downloader = COESDownloader(cfg)
    (tmp_path / "solar_2024_01.csv").write_text(
        "Fecha,Medidor - RUBI_CIRCUITO_1-5,Medidor - RUBI_CIRCUITO_6-10\n"
        "01/01/2024 00:15,1.0,2.0\n"
        "01/01/2024 00:30,1.5,2.5\n",
        encoding="utf-8",
    )

    result = downloader.consolidar()

    assert list(result.columns) == ["timestamp", "item_id", "potencia_mw"]
    assert result["item_id"].unique().tolist() == ["RUBI"]
    assert result["potencia_mw"].tolist() == [3.0, 4.0]


def test_coes_hourly_output_uses_right_closed_bins(tmp_path):
    cfg = FakeConfig(tmp_path, resolution="1h")
    downloader = COESDownloader(cfg)
    (tmp_path / "solar_2024_01.csv").write_text(
        "Fecha,Medidor - RUBI_CIRCUITO_1-5\n"
        "01/01/2024 00:15,1.0\n"
        "01/01/2024 00:30,3.0\n"
        "01/01/2024 00:45,5.0\n"
        "01/01/2024 01:00,7.0\n",
        encoding="utf-8",
    )

    result = downloader.consolidar()

    assert result["timestamp"].tolist() == [pd.Timestamp("2024-01-01 01:00")]
    assert result["potencia_mw"].tolist() == [4.0]
