"""Run the audit: tables to results/audit, chart to figures/."""

from __future__ import annotations

import json

import pandas as pd

from nyc_cooling import config, style
from nyc_cooling.audit import experiments as ex
from nyc_cooling.audit import features as ft

OUT = config.RESULTS / "audit"
PARTS = ("scores", "curve", "submission")
MODEL, COPY = "original 20 features", "no model: copy the nearest reading"


def _save(table: pd.DataFrame, name: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    table.round(4).to_csv(OUT / f"{name}.csv", index=False)
    print(f"\n{name}\n{table.round(3).to_string(index=False)}", flush=True)


def run(part: str | None = None) -> bool:
    """Run one part or all of them. Returns False when the private inputs are missing."""
    if not ft.inputs_available():
        print("Audit skipped: challenge files not found. Published results in results/audit stay "
              "as they are. Set NYC_COOLING_CHALLENGE_DIR to rebuild them.")
        return False
    config.ensure_folders()
    if part in (None, "scores"):
        _save(ex.random_split_scores(), "random_split_scores")
        _save(ex.neighbour_facts(), "neighbour_facts")
    if part in (None, "curve"):
        _save(ex.distance_curve(), "distance_curve")
    if part in (None, "submission"):
        table = ex.submission_scores()
        _save(table, "submission_scores")
        _save(pd.DataFrame(table.attrs["facts"].items(), columns=["fact", "value"]),
              "submission_facts")
    if part is None:
        summarise()
    return True


def read(name: str) -> pd.DataFrame:
    return pd.read_csv(OUT / f"{name}.csv")


def curve_summary() -> pd.DataFrame:
    return (read("distance_curve").groupby(["input", "block_m"], sort=False)
            .agg(distance_m=("median_distance_m", "mean"), r2=("r2", "mean"),
                 low=("r2", "min"), high=("r2", "max"), hit_rate=("hit_rate_top10", "mean"))
            .reset_index())


def summarise() -> dict:
    """Write the headline numbers and the chart from the saved tables. Needs no private file."""
    split = read("random_split_scores").groupby("input")["r2"]
    facts = read("neighbour_facts").set_index("fact")["value"]
    submission = read("submission_scores").set_index("prediction")
    curve = curve_summary()
    far = curve[curve.block_m == 1500].set_index("input")
    summary = {
        "original_test_r2": round(split.mean()[MODEL], 3),
        "copy_nearest_r2_same_test": round(split.mean()[COPY], 3),
        "median_distance_m_same_test":
            round(facts["median distance to nearest training reading (m)"], 1),
        "submitted_r2": round(submission.r2["submitted final file"], 3),
        "fault_removed_r2": round(submission.r2["rebuild, row-order features removed"], 3),
        "unmeasured_area_r2": round(far.r2[MODEL], 3),
        "unmeasured_area_distance_m": round(far.distance_m[MODEL]),
        "hit_rate_submitted": round(submission.hit_rate_top10["submitted final file"], 3),
        "hit_rate_fault_removed":
            round(submission.hit_rate_top10["rebuild, row-order features removed"], 3),
        "hit_rate_unmeasured_area": round(far.hit_rate[MODEL], 3),
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    draw(curve, summary)
    print(json.dumps(summary, indent=2))
    return summary


def draw(curve: pd.DataFrame, summary: dict) -> None:
    figure, axis = style.new_figure(
        "The original score measured closeness to the training data",
        "R² when test areas are moved further from the training readings. Shading: range over repeated splits.",
    )
    start = summary["median_distance_m_same_test"]
    first = {MODEL: summary["original_test_r2"], COPY: summary["copy_nearest_r2_same_test"]}
    for name, colour, order in ((COPY, style.CONTEXT, 2), (MODEL, style.BLUE, 3)):
        line = curve[curve.input == name].sort_values("distance_m")
        x = [start, *line.distance_m]
        axis.fill_between(x, [first[name], *line.low], [first[name], *line.high],
                          color=colour, alpha=0.10, linewidth=0, zorder=order - 1)
        axis.plot(x, [first[name], *line.r2], color=colour, linewidth=2, marker="o",
                  markersize=7, markeredgecolor=style.SURFACE, markeredgewidth=1.5, zorder=order,
                  label="Original model" if name == MODEL else "No model: copy the nearest reading")
    axis.axhline(0, color=style.MUTED, linewidth=1.5, dashes=(4, 2.7), zorder=1)
    axis.set_xscale("log")
    ticks = [10, 30, 100, 300, 1000]
    axis.set_xticks(ticks, [f"{t:,} m" for t in ticks])
    axis.minorticks_off()
    axis.set_xlim(start * 0.85, 1100)
    axis.set_ylim(-0.33, 1.06)
    axis.set_yticks([-0.25, 0, 0.25, 0.5, 0.75, 1])
    axis.set_xlabel("Median distance from a test point to the nearest training reading (log scale)")
    axis.annotate(f"Original test: {first[MODEL]:.2f}", (start, first[MODEL]),
                  xytext=(14, -26), textcoords="offset points", fontsize=10.5)
    axis.text(start * 0.9, -0.05, "0 = no better than guessing the average", fontsize=9.5,
              color=style.MUTED, va="top")
    handles, labels = axis.get_legend_handles_labels()
    axis.legend(handles[::-1], labels[::-1], frameon=False, loc="upper right", fontsize=10)
    style.save(figure, config.FIGURES / "audit_score_vs_distance.png")
