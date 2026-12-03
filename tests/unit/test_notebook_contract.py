import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAX_CODE_LINES = 10


def test_solar_notebook_keeps_the_original_91_cell_structure():
    path = ROOT / "notebooks" / "solar" / "solar_generation_forecasting.ipynb"
    notebook = json.loads(path.read_text(encoding="utf-8"))
    cells = notebook["cells"]
    assert len(cells) == 91
    assert sum(cell["cell_type"] == "code" for cell in cells) == 81
    assert sum(cell["cell_type"] == "markdown" for cell in cells) == 10


def test_every_active_notebook_is_a_thin_orchestrator():
    paths = sorted((ROOT / "notebooks").rglob("*.ipynb"))
    assert paths
    for path in paths:
        notebook = json.loads(path.read_text(encoding="utf-8"))
        for index, cell in enumerate(notebook["cells"]):
            if cell["cell_type"] != "code":
                continue
            source = "".join(cell.get("source", []))
            lines = source.splitlines()
            assert len(lines) <= MAX_CODE_LINES, (
                f"{path.relative_to(ROOT)} cell {index} has {len(lines)} lines"
            )
            assert not re.search(r"^\s*(?:async\s+)?def\s+|^\s*class\s+", source, re.M), (
                f"{path.relative_to(ROOT)} cell {index} defines local logic"
            )
            assert not re.search(r"\b(?:exec|eval)\s*\(", source), (
                f"{path.relative_to(ROOT)} cell {index} hides inline logic"
            )
            assert ";" not in source, (
                f"{path.relative_to(ROOT)} cell {index} may contain compressed statements"
            )
            for line in lines:
                statement = line.strip()
                if statement.startswith(("import ", "from ")):
                    assert statement.startswith(("import nomoyra", "from nomoyra")), (
                        f"{path.relative_to(ROOT)} cell {index} has non-Nomoyra import: "
                        f"{statement}"
                    )


def test_one_notebook_per_solar_research_problem():
    notebooks = list((ROOT / "notebooks" / "solar").rglob("*.ipynb"))
    assert notebooks == [
        ROOT / "notebooks" / "solar" / "solar_generation_forecasting.ipynb"
    ]
