import zipfile

from nomoyra.core.storage import ArtifactStore


def test_archive_completed_experiment(tmp_path) -> None:
    local = tmp_path / "local"
    drive = tmp_path / "drive"
    store = ArtifactStore(local_root=local, drive_root=drive)

    run_dir = store.experiment_dir("solar", "forecasting_v1")
    (run_dir / "metrics.json").write_text('{"nmae": 0.05}', encoding="utf-8")

    archived = store.archive_experiment("solar", "forecasting_v1")

    assert archived.is_file()
    assert archived.parent == drive / "Nomoyra_Analytics" / "solar"
    assert archived.with_suffix(".zip.sha256").is_file()
    with zipfile.ZipFile(archived) as archive:
        assert archive.namelist() == ["metrics.json"]


def test_archive_requires_configured_drive(tmp_path) -> None:
    store = ArtifactStore(local_root=tmp_path / "local")
    run_dir = store.experiment_dir("solar", "exp1")
    (run_dir / "result.bin").write_bytes(b"result")

    try:
        store.archive_experiment("solar", "exp1")
    except RuntimeError as exc:
        assert "NOMOYRA_DRIVE_ROOT" in str(exc)
    else:
        raise AssertionError("Expected missing Drive configuration to fail")
