"""Local-first artifact storage with optional Google Drive for desktop archival.

This module does not use Google APIs. Drive must be mounted/synchronized locally
by Google Drive for desktop and exposed through NOMOYRA_DRIVE_ROOT.
Training should write to the local experiment directory; archive only after success.
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import tempfile
import zipfile
from pathlib import Path

_SAFE_PART = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,99}$")


def _safe_part(value: str) -> str:
    if not _SAFE_PART.fullmatch(value) or value in {".", ".."}:
        raise ValueError(f"Unsafe artifact path component: {value!r}")
    return value


class ArtifactStore:
    """Manage local experiment artifacts and archive completed runs to Drive."""

    def __init__(
        self,
        local_root: str | Path = "artifacts/experiments",
        drive_root: str | Path | None = None,
    ) -> None:
        self.local_root = Path(local_root).expanduser().resolve()
        configured_drive = (
            drive_root
            or os.environ.get("NOMOYRA_DRIVE_ROOT")
            or os.environ.get("GRIDVIA_DRIVE_ROOT")
        )
        self.drive_root = (
            Path(configured_drive).expanduser().resolve()
            if configured_drive
            else None
        )

    def experiment_dir(
        self, technology: str, experiment: str, create: bool = True
    ) -> Path:
        path = self.local_root / _safe_part(technology) / _safe_part(experiment)
        if create:
            path.mkdir(parents=True, exist_ok=True)
        return path

    def archive_experiment(self, technology: str, experiment: str) -> Path:
        """Zip a completed local run and atomically copy it into the Drive sync folder."""
        if self.drive_root is None:
            raise RuntimeError(
                "NOMOYRA_DRIVE_ROOT is not configured; set it to your Google Drive "
                "for desktop synchronized folder."
            )
        source = self.experiment_dir(technology, experiment, create=False)
        if not source.is_dir():
            raise FileNotFoundError(f"Local experiment directory not found: {source}")
        if not any(source.iterdir()):
            raise ValueError(f"Refusing to archive an empty experiment: {source}")

        destination_dir = self.drive_root / "Nomoyra_Analytics" / _safe_part(technology)
        destination_dir.mkdir(parents=True, exist_ok=True)
        destination = destination_dir / f"{_safe_part(experiment)}.zip"

        with tempfile.TemporaryDirectory(prefix="nomoyra-archive-") as temp_dir:
            temp_archive = Path(temp_dir) / destination.name
            with zipfile.ZipFile(
                temp_archive, "w", compression=zipfile.ZIP_DEFLATED
            ) as archive:
                for file_path in sorted(source.rglob("*")):
                    if file_path.is_file():
                        archive.write(file_path, file_path.relative_to(source))

            digest = hashlib.sha256()
            with temp_archive.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)

            pending = destination.with_suffix(destination.suffix + ".uploading")
            shutil.copy2(temp_archive, pending)
            pending.replace(destination)

        destination.with_suffix(destination.suffix + ".sha256").write_text(
            f"{digest.hexdigest()}  {destination.name}\n", encoding="utf-8"
        )
        return destination
