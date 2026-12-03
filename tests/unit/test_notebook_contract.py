import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_solar_notebook_keeps_the_original_91_research_cells():
    path = ROOT / "notebooks" / "solar" / "solar_generation_forecasting.ipynb"
    notebook = json.loads(path.read_text(encoding="utf-8"))
    assert len(notebook["cells"]) == 91
    assert sum(cell["cell_type"] == "code" for cell in notebook["cells"]) == 81
    assert sum(cell["cell_type"] == "markdown" for cell in notebook["cells"]) == 10


def test_one_notebook_per_solar_research_problem():
    notebooks = list((ROOT / "notebooks" / "solar").rglob("*.ipynb"))
    assert notebooks == [
        ROOT / "notebooks" / "solar" / "solar_generation_forecasting.ipynb"
    ]
