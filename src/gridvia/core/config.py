"""Layered YAML configuration for Gridvia experiments.

Configuration precedence is: base -> technology -> experiment.
Values remain plain mappings so scientific parameters are explicit and serializable.
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import yaml

_ENV_PATTERN = re.compile(r"\$\{([A-Z0-9_]+)(?::([^}]*))?\}")


def _read_yaml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"Configuration file does not exist: {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Configuration root must be a mapping: {path}")
    return data


def _deep_merge(left: dict[str, Any], right: dict[str, Any]) -> dict[str, Any]:
    merged = dict(left)
    for key, value in right.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def _expand_environment(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _expand_environment(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_expand_environment(v) for v in value]
    if isinstance(value, str):
        def replace(match: re.Match[str]) -> str:
            name, default = match.group(1), match.group(2)
            return os.environ.get(name, default if default is not None else "")
        return _ENV_PATTERN.sub(replace, value)
    return value


class Config:
    """Read-only-by-convention configuration mapping with project-relative paths."""

    def __init__(self, data: dict[str, Any], project_root: str | Path = ".") -> None:
        self._data = _expand_environment(data)
        self.project_root = Path(project_root).resolve()

    def __getitem__(self, key: str) -> Any:
        return self._data[key]

    def get(self, key: str, default: Any = None) -> Any:
        return self._data.get(key, default)

    def __contains__(self, key: str) -> bool:
        return key in self._data

    @classmethod
    def from_files(
        cls,
        base_path: str | Path,
        technology_path: str | Path,
        experiment_path: str | Path,
        project_root: str | Path | None = None,
    ) -> "Config":
        base_path = Path(base_path).resolve()
        technology_path = Path(technology_path).resolve()
        experiment_path = Path(experiment_path).resolve()
        data = _deep_merge(_read_yaml(base_path), _read_yaml(technology_path))
        data = _deep_merge(data, _read_yaml(experiment_path))
        root = Path(project_root).resolve() if project_root else base_path.parent.parent
        return cls(data, root)

    @classmethod
    def for_experiment(
        cls,
        technology: str,
        experiment: str,
        config_root: str | Path = "conf",
    ) -> "Config":
        root = Path(config_root).resolve()
        return cls.from_files(
            root / "base.yaml",
            root / "technologies" / f"{technology}.yaml",
            root / "experiments" / technology / f"{experiment}.yaml",
            project_root=root.parent,
        )

    @classmethod
    def load(cls, path: str | Path = "conf/config.yaml") -> "Config":
        """Load the former single-file + sibling-YAML layout during migration."""
        path = Path(path).resolve()
        data = _read_yaml(path)
        for name in ("plantas", "fuentes", "modelo"):
            extra = path.parent / f"{name}.yaml"
            if extra.exists():
                data = _deep_merge(data, {name: _read_yaml(extra)})
        return cls(data, path.parent.parent)

    @property
    def plantas(self) -> list[dict[str, Any]]:
        return self._data["plantas"]["plantas"]

    @property
    def coords(self) -> dict[str, tuple[float, float]]:
        return {
            row["item_id"]: (row["lat"], row["lon"])
            for row in self.plantas
            if row.get("lat") is not None and row.get("lon") is not None
        }

    @property
    def item_ids(self) -> list[str]:
        return [row["item_id"] for row in self.plantas]

    def path(self, key: str) -> Path:
        """Resolve a named path from paths.* relative to the repository root."""
        try:
            value = Path(self._data["paths"][key]).expanduser()
        except KeyError as exc:
            raise KeyError(f"Unknown configured path: paths.{key}") from exc
        return value if value.is_absolute() else self.project_root / value
