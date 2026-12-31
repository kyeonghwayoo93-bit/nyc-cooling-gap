"""One look for every static chart in the project."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

INK, MUTED, GRID, AXIS, SURFACE = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#ffffff"
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
CONTEXT = "#9a9a9a"  # comparison series that is not the point of the chart


def new_figure(title: str, subtitle: str, width: float = 8.6, height: float = 5.0):
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["Segoe UI", "Helvetica Neue", "Arial", "DejaVu Sans"],
        "font.size": 10.5, "text.color": INK, "axes.labelcolor": MUTED,
        "xtick.color": MUTED, "ytick.color": MUTED,
    })
    figure, axis = plt.subplots(figsize=(width, height), facecolor=SURFACE)
    figure.subplots_adjust(left=0.09, right=0.965, top=0.80, bottom=0.14)
    # Fixed distances from the top edge, so tall and short charts get the same header.
    figure.text(0.03, 1 - 0.28 / height, title, fontsize=14.5, fontweight="semibold", va="center")
    figure.text(0.03, 1 - 0.58 / height, subtitle, fontsize=10.5, color=MUTED, va="center")
    axis.set_facecolor(SURFACE)
    for side in ("top", "right", "left"):
        axis.spines[side].set_visible(False)
    axis.spines["bottom"].set_color(AXIS)
    axis.grid(axis="y", color=GRID, linewidth=0.8)
    axis.set_axisbelow(True)
    axis.tick_params(length=0)
    return figure, axis


def save(figure, path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=180, facecolor=SURFACE, metadata={"Software": None})
    plt.close(figure)
