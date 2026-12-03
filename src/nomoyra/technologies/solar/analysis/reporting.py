"""Table rendering for solar scientific reports."""
from __future__ import annotations

from pathlib import Path

import pandas as pd


class ResearchTableRenderer:
    def __init__(self, output_dir: str | Path) -> None:
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def render(self, frame: pd.DataFrame, name: str, title: str) -> tuple[Path, Path]:
        import matplotlib.pyplot as plt

        if frame.empty:
            raise ValueError(f"Cannot render empty table: {name}")
        csv_path = self.output_dir / f"{name}.csv"
        png_path = self.output_dir / f"{name}.png"
        frame.to_csv(csv_path, index=False)
        fig, axis = plt.subplots(
            figsize=(max(8, frame.shape[1] * 1.4), max(2.5, frame.shape[0] * 0.38))
        )
        axis.axis("off")
        table = axis.table(
            cellText=frame.round(4).values, colLabels=frame.columns, loc="center"
        )
        table.auto_set_font_size(False)
        table.set_fontsize(8)
        table.scale(1, 1.3)
        axis.set_title(title)
        fig.tight_layout()
        fig.savefig(png_path, dpi=200, bbox_inches="tight")
        plt.close(fig)
        return csv_path, png_path
