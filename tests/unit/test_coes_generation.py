from types import SimpleNamespace

import pytest

from nomoyra.data.sources.coes_generation import COESDownloader


def test_download_month_writes_and_reuses_a_valid_month(tmp_path, monkeypatch):
    downloader = COESDownloader(raw_dir=tmp_path, cookie_path=tmp_path / "cookie.txt")
    response = SimpleNamespace(
        status_code=200,
        headers={"Content-Type": "text/csv"},
        content=b"timestamp,power\n" + b"2020-01-01,1.0\n" * 200,
    )
    calls = []
    monkeypatch.setattr(downloader, "_make_session", lambda: object())
    monkeypatch.setattr(
        downloader, "_download_month",
        lambda session, first, last: calls.append((first, last)) or response,
    )

    destination = downloader.download_month(2020, 1)
    assert destination.read_bytes() == response.content
    assert calls == [("01/01/2020", "31/01/2020")]
    assert downloader.download_month(2020, 1) == destination
    assert len(calls) == 1


def test_download_month_preserves_an_existing_incomplete_file(tmp_path, monkeypatch):
    downloader = COESDownloader(raw_dir=tmp_path, cookie_path=tmp_path / "cookie.txt")
    destination = tmp_path / "solar_2020_01.csv"
    destination.write_bytes(b"partial")
    monkeypatch.setattr(
        downloader, "_make_session",
        lambda: pytest.fail("must not start a request for a preserved partial file"),
    )

    with pytest.raises(RuntimeError, match="preserved"):
        downloader.download_month(2020, 1)
    assert destination.read_bytes() == b"partial"


def test_download_month_rejects_non_csv_response_without_writing(tmp_path, monkeypatch):
    downloader = COESDownloader(raw_dir=tmp_path, cookie_path=tmp_path / "cookie.txt")
    response = SimpleNamespace(
        status_code=200,
        headers={"Content-Type": "text/html"},
        content=b"<html>" + b"x" * 3000,
    )
    monkeypatch.setattr(downloader, "_make_session", lambda: object())
    monkeypatch.setattr(downloader, "_download_month", lambda *args: response)

    with pytest.raises(RuntimeError, match="valid CSV"):
        downloader.download_month(2020, 1)
    assert not (tmp_path / "solar_2020_01.csv").exists()
