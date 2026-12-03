"""File-backed stage cache for idempotent research pipelines."""
from __future__ import annotations

import hashlib
import json
import os
import re
from collections.abc import Iterable
from pathlib import Path
from typing import Any


_STAGE_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,119}$")


def _safe_stage(stage: str) -> str:
    if not _STAGE_PATTERN.fullmatch(stage) or stage in {".", ".."}:
        raise ValueError(f"Invalid cache stage name: {stage!r}")
    return stage


def _file_records(paths: Iterable[str | Path]) -> list[dict[str, Any]]:
    files: set[Path] = set()
    missing: list[str] = []
    for value in paths:
        path = Path(value).expanduser().resolve()
        if path.is_file():
            files.add(path)
        elif path.is_dir():
            files.update(item.resolve() for item in path.rglob("*") if item.is_file())
        else:
            missing.append(str(path))

    records = []
    for path in sorted(files, key=str):
        stat = path.stat()
        records.append({
            "path": str(path),
            "size": stat.st_size,
            "mtime_ns": stat.st_mtime_ns,
        })
    records.extend({"path": path, "missing": True} for path in sorted(missing))
    return records


class ArtifactCache:
    """Invalidate a stage when any input, parameter or output changes.

    The cache stores metadata only. It never deletes or rewrites source datasets.
    Inputs are identified by path, size and modification time; outputs must exist
    and have non-zero size. Include a stage version in parameters after changing
    the scientific implementation.
    """

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _signature(
        inputs: Iterable[str | Path], parameters: dict[str, Any]
    ) -> str:
        payload = {
            "inputs": _file_records(inputs),
            "parameters": parameters,
        }
        encoded = json.dumps(
            payload, sort_keys=True, separators=(",", ":"), default=str
        ).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

    def has_manifest(self, stage: str) -> bool:
        """Return whether a prior manifest exists, even if it is stale."""
        return (self.root / f"{_safe_stage(stage)}.json").is_file()

    def is_current(
        self,
        stage: str,
        outputs: Iterable[str | Path],
        inputs: Iterable[str | Path],
        parameters: dict[str, Any] | None = None,
    ) -> bool:
        manifest = self.root / f"{_safe_stage(stage)}.json"
        if not manifest.is_file():
            return False
        try:
            saved = json.loads(manifest.read_text(encoding="utf-8"))
            current_outputs = _file_records(outputs)
            if not current_outputs or any(
                row.get("missing") or row.get("size", 0) <= 0
                for row in current_outputs
            ):
                return False
            return (
                saved.get("signature")
                == self._signature(inputs, parameters or {})
                and saved.get("outputs") == current_outputs
            )
        except (OSError, ValueError, TypeError):
            return False

    def record(
        self,
        stage: str,
        outputs: Iterable[str | Path],
        inputs: Iterable[str | Path],
        parameters: dict[str, Any] | None = None,
    ) -> Path:
        output_records = _file_records(outputs)
        if not output_records or any(
            row.get("missing") or row.get("size", 0) <= 0
            for row in output_records
        ):
            raise ValueError(
                f"Cannot mark stage {stage!r} complete: outputs are missing or empty"
            )

        manifest = self.root / f"{_safe_stage(stage)}.json"
        payload = {
            "stage": stage,
            "signature": self._signature(inputs, parameters or {}),
            "outputs": output_records,
        }
        temporary = manifest.with_suffix(".json.tmp")
        temporary.write_text(
            json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8"
        )
        os.replace(temporary, manifest)
        return manifest
