import importlib.util
import tomllib
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_only_nomoyra_is_distributed():
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    included = pyproject["tool"]["setuptools"]["packages"]["find"]["include"]
    assert included == ["nomoyra*"]
    assert importlib.util.find_spec("nomoyra") is not None
    assert importlib.util.find_spec("gridvia") is None


def test_nomoyra_package_branding():
    from nomoyra import __project_name__, __version__

    assert __project_name__ == "Nomoyra Analytics"
    assert __version__ == "0.2.0"
