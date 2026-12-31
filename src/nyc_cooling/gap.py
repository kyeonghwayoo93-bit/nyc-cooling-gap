"""Step 3: when protection runs out, and who is missed. Tables to results/gap, charts to figures/."""

from __future__ import annotations

import json

import matplotlib.dates as mdates
import numpy as np
import pandas as pd
import statsmodels.api as sm
from matplotlib.ticker import PercentFormatter

from nyc_cooling import config, database, style

OUT = config.RESULTS / "gap"
REFERENCE = config.ROOT / "data" / "reference"
OPEN, CLOSED = style.BLUE, style.ORANGE


def _load(query: str) -> pd.DataFrame:
    with database.connect() as connection:
        return connection.sql(query).df()


def closing_date_effect(daily: pd.DataFrame) -> pd.DataFrame:
    """Replay the last five summers with one common closing date."""
    recent = daily[daily.aid_closed_on.notna()]
    label = recent.day.dt.strftime("%m-%d")
    rows = []
    for date in pd.date_range("2026-06-01", "2026-09-30"):
        after = label > date.strftime("%m-%d")
        by_summer = recent.visits[after].groupby(recent.summer).sum() / recent.groupby("summer").visits.sum()
        rows.append({"closing_date": date.strftime("%m-%d"),
                     "share_after": recent.visits[after].sum() / recent.visits.sum(),
                     "lowest_summer": by_summer.min(), "highest_summer": by_summer.max(),
                     "protection_gap": recent.visits[after & (recent.max_temp_f < 95)].sum()
                     / recent.visits.sum()})
    return pd.DataFrame(rows)


def early_season(daily: pd.DataFrame, line: int = 90, first: int = 5, skip: int | None = None) -> dict:
    """Rate ratio: first hot days of a summer against later days of equal temperature.

    Negative binomial with temperature, previous day's temperature and summer effects. Errors are
    clustered by summer because days in one summer are not independent.
    """
    d = daily.sort_values("day").copy()
    d["yesterday"] = d.groupby("summer").max_temp_f.shift(1).fillna(65)
    hot = d[(d.max_temp_f >= line) & (d.summer != skip)].copy()
    hot["first"] = (hot.groupby("summer").cumcount() < first).astype(float)
    x = pd.DataFrame({"first": hot["first"], "t": hot.max_temp_f - line,
                      "t2": (hot.max_temp_f - line) ** 2, "yesterday": hot.yesterday - 85})
    x = sm.add_constant(pd.concat([x, pd.get_dummies(hot.summer, drop_first=True, dtype=float)], axis=1))
    x.columns = x.columns.astype(str)
    codes = pd.factorize(hot.summer)[0]
    fit = sm.GLM(hot.visits, x, family=sm.families.NegativeBinomial(alpha=0.15)).fit(
        cov_type="cluster", cov_kwds={"groups": codes}, use_t=True)
    low, high = fit.conf_int().loc["first"]
    return {"hot_line_f": line, "first_days": first, "summer_left_out": skip,
            "rate_ratio": np.exp(fit.params["first"]), "low": np.exp(low), "high": np.exp(high)}


def early_season_checks(daily: pd.DataFrame) -> pd.DataFrame:
    base = [early_season(daily)]
    settings = [early_season(daily, line, first) for line in (85, 88, 90, 92) for first in (3, 5, 7)]
    left_out = [early_season(daily, skip=int(s)) for s in sorted(daily.summer.unique())]
    return pd.DataFrame(base + settings + left_out)


def missed_by_risk(tracts: pd.DataFrame, draws: int = 2000) -> pd.DataFrame:
    """Homes without air conditioning by neighborhood risk level, with survey error."""
    t = tracts[tracts.hvi.notna()]
    table = t.groupby("hvi").agg(households=("households", "sum"), no_ac=("no_ac", "sum"),
                                 older_householders=("householders_60_plus", "sum"),
                                 occupied=("occupied", "sum")).reset_index()
    table["no_ac_rate"] = table.no_ac / table.households
    table["share_of_no_ac"] = table.no_ac / table.no_ac.sum()
    table["older_rate"] = table.older_householders / table.occupied
    rng = np.random.default_rng(0)
    noise = rng.normal(t.no_ac.to_numpy(), t.no_ac_moe90.to_numpy() / 1.645, (draws, len(t))).clip(0)
    outside = noise[:, (t.hvi <= 3).to_numpy()].sum(axis=1) / noise.sum(axis=1)
    table.attrs["outside"] = (t.no_ac[t.hvi <= 3].sum() / t.no_ac.sum(),
                              *np.quantile(outside, [0.025, 0.975]))
    return table


def law_reach() -> pd.DataFrame:
    table = pd.read_csv(REFERENCE / "law_opt_in.csv")
    table["opt_in_rate"] = table.expected_opt_in / table.renters_without_ac
    table["left_without"] = table.renters_without_ac - table.expected_opt_in
    return table


def draw_two_calendars(daily: pd.DataFrame, gap: pd.DataFrame) -> None:
    summers = sorted(daily.summer[daily.aid_closed_on.notna()].unique())
    figure, blank = style.new_figure(
        "In four of the last five summers, cooling aid closed before most of the harm came",
        "Heat-related emergency visits per day in New York City, by whether the main cooling aid program was open",
        width=9.4, height=8.2)
    blank.remove()
    grid = figure.add_gridspec(len(summers), 1, left=0.075, right=0.80, top=0.835, bottom=0.065, hspace=0.32)
    share = gap.set_index("summer").share_after_aid_closed
    top = daily.visits.max() * 1.04
    for row, summer in enumerate(summers):
        axis = figure.add_subplot(grid[row])
        d = daily[daily.summer == summer]
        x = pd.to_datetime("2026-" + d.day.dt.strftime("%m-%d"))
        for state, colour in ((True, OPEN), (False, CLOSED)):
            m = (d.aid_open == state).to_numpy()
            axis.bar(x[m], d.visits[m], width=0.82, color=colour, linewidth=0)
        closed = pd.Timestamp("2026-" + d.aid_closed_on.iloc[0].strftime("%m-%d")) + pd.Timedelta(hours=12)
        axis.axvline(closed, color=style.MUTED, linewidth=1.5, dashes=(4, 2.7))
        axis.annotate(f"closed {closed:%B} {closed.day}", (closed, top), xytext=(-5, -3),
                      textcoords="offset points", ha="right", va="top", fontsize=9.5, color=style.MUTED)
        axis.set_xlim(pd.Timestamp("2026-04-30 12:00"), pd.Timestamp("2026-09-30 12:00"))
        axis.set_ylim(0, top)
        axis.set_yticks([0, 75, 150])
        axis.grid(axis="y", color=style.GRID, linewidth=0.8)
        axis.set_axisbelow(True)
        for side in ("top", "right", "left"):
            axis.spines[side].set_visible(False)
        axis.spines["bottom"].set_color(style.AXIS)
        axis.tick_params(length=0)
        axis.xaxis.set_major_locator(mdates.MonthLocator())
        axis.xaxis.set_major_formatter(mdates.DateFormatter("%b" if row == len(summers) - 1 else ""))
        for tick in axis.get_xticklabels():
            tick.set_ha("left")
        axis.text(1.025, 0.80, str(summer), transform=axis.transAxes, fontsize=12, fontweight="semibold")
        axis.text(1.025, 0.44, f"{share[str(summer)]:.0%}", transform=axis.transAxes, fontsize=17,
                  fontweight="semibold", va="center")
        axis.text(1.025, 0.10, "of visits after closing", transform=axis.transAxes, fontsize=9.5,
                  color=style.MUTED)
    for x, colour, text in ((0.03, OPEN, "Aid open"), (0.133, CLOSED, "Aid closed")):
        figure.text(x, 0.868, "■", color=colour, fontsize=12, va="center")
        figure.text(x + 0.019, 0.868, text, fontsize=10, va="center")
    style.save(figure, config.FIGURES / "two_calendars.png")


def draw_closing_date(curve: pd.DataFrame) -> None:
    figure, axis = style.new_figure(
        "Only 5% of heat-related visits come after August 31",
        "Share of visits after closing, if all five summers (2022 to 2026) had shared one date. Shading: range by summer.")
    x = pd.to_datetime("2026-" + curve.closing_date)
    axis.fill_between(x, curve.lowest_summer, curve.highest_summer, color=CLOSED, alpha=0.12, linewidth=0)
    axis.plot(x, curve.share_after, color=CLOSED, linewidth=2)
    for date, text in (("06-05", "June 5 (2026)"), ("07-14", "July 14 (2023)"), ("08-31", "August 31")):
        y = curve.set_index("closing_date").share_after[date]
        when = pd.Timestamp("2026-" + date)
        axis.plot(when, y, "o", markersize=8, color=CLOSED, markeredgecolor=style.SURFACE, markeredgewidth=1.5)
        axis.annotate(f"{text}: {y:.0%}", (when, y), xytext=(9, 9), textcoords="offset points", fontsize=10.5)
    axis.set_ylim(0, 1)
    axis.yaxis.set_major_formatter(PercentFormatter(1))
    axis.xaxis.set_major_locator(mdates.MonthLocator())
    axis.xaxis.set_major_formatter(mdates.DateFormatter("%B 1"))
    axis.set_xlim(x.min(), x.max())
    axis.set_xlabel("Date the program closes")
    style.save(figure, config.FIGURES / "closing_date.png")


def draw_missed(table: pd.DataFrame) -> None:
    outside = table.attrs["outside"][0]
    figure, axis = style.new_figure(
        f"A “high-risk neighborhoods first” rule misses {outside:.0%} of homes without cooling",
        "Homes without air conditioning, by the city's neighborhood Heat Vulnerability Index (5 = highest risk)",
        height=4.6)
    colours = [CLOSED if level <= 3 else OPEN for level in table.hvi]
    axis.bar(table.hvi, table.no_ac, width=0.26, color=colours)
    for level, value in zip(table.hvi, table.no_ac):
        axis.text(level, value + 1300, f"{value / 1000:.0f}K", ha="center", fontsize=10.5)
    axis.set_xticks([1, 2, 3, 4, 5], ["1", "2", "3", "4", "5"])
    axis.set_yticks([0, 20000, 40000, 60000], ["0", "20K", "40K", "60K"])
    axis.set_ylim(0, 82000)
    axis.set_xlabel("Heat Vulnerability Index")
    for x, colour, text in ((0.092, CLOSED, "Missed by the rule"), (0.265, OPEN, "Reached first")):
        figure.text(x, 0.80, "■", color=colour, fontsize=12, va="center")
        figure.text(x + 0.02, 0.80, text, fontsize=10, va="center")
    style.save(figure, config.FIGURES / "missed_by_risk_level.png")


def draw_law(table: pd.DataFrame) -> None:
    reached, total = table.expected_opt_in.sum(), table.renters_without_ac.sum()
    figure, axis = style.new_figure(
        f"The city expects {1 - reached / total:.0%} of renters without cooling to stay outside the new law",
        "Renter households with no working air conditioner, by expected choice once the 2030 duty starts",
        width=9.2, height=4.3)
    figure.subplots_adjust(left=0.215, top=0.74, bottom=0.12)
    t = table.sort_values("renters_without_ac")
    y = np.arange(len(t))
    axis.barh(y, t.expected_opt_in, height=0.42, color=OPEN, edgecolor=style.SURFACE, linewidth=1.4)
    axis.barh(y, t.left_without, left=t.expected_opt_in, height=0.42, color=CLOSED,
              edgecolor=style.SURFACE, linewidth=1.4)
    for row, (value, rate) in enumerate(zip(t.renters_without_ac, 1 - t.opt_in_rate)):
        axis.text(value + 1200, row, f"{rate:.0%} outside", va="center", fontsize=10)
    axis.set_yticks(y, t.housing_type)
    axis.tick_params(axis="y", colors=style.INK)
    axis.set_xticks([0, 40000, 80000, 120000], ["0", "40K", "80K", "120K"])
    axis.set_xlim(0, 134000)
    axis.grid(axis="y", visible=False)
    axis.grid(axis="x", color=style.GRID, linewidth=0.8)
    for x, colour, text in ((0.215, OPEN, "Expected to opt in"), (0.385, CLOSED, "Not expected to opt in")):
        figure.text(x, 0.785, "■", color=colour, fontsize=12, va="center")
        figure.text(x + 0.02, 0.785, text, fontsize=10, va="center")
    style.save(figure, config.FIGURES / "law_reach.png")


def run() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    daily = _load("select * from mart_daily order by day")
    gap = _load("select * from mart_summer_gap")
    risk = missed_by_risk(_load("select * from mart_tract"))
    curve, early, law = closing_date_effect(daily), early_season_checks(daily), law_reach()
    for name, table in {"protection_gap": gap, "closing_date": curve, "early_season": early,
                        "missed_by_risk_level": risk, "law_reach": law}.items():
        table.round(4).to_csv(OUT / f"{name}.csv", index=False)
    total = gap.set_index("summer").loc["all"]
    heat_wave = daily[daily.day.between("2025-06-22", "2025-06-25")]
    outside, low, high = risk.attrs["outside"]
    date = curve.set_index("closing_date").share_after
    each = gap[gap.summer != "all"]
    ten = daily[daily.day.dt.strftime("%m-%d") > "06-05"].groupby("summer").visits.sum() \
        / daily.groupby("summer").visits.sum()
    r = early.iloc[0]
    summary = {
        "visits_five_summers": int(total.visits),
        "share_after_closing": total.share_after_aid_closed,
        "share_after_closing_lowest": each.share_after_aid_closed.min(),
        "share_after_closing_highest": each.share_after_aid_closed.max(),
        "share_after_closing_without_2026": daily.visits[daily.aid_open.eq(False) & (daily.summer != 2026)].sum()
        / daily.visits[daily.aid_closed_on.notna() & (daily.summer != 2026)].sum(),
        "protection_gap": total.protection_gap,
        "protection_gap_lower_bound": total.protection_gap_any_aid,
        "share_after_if_open_to_31_july": date["07-31"],
        "share_after_if_open_to_31_august": date["08-31"],
        "june_5_closing_in_ten_summers_lowest": ten.min(),
        "june_5_closing_in_ten_summers_highest": ten.max(),
        "june_2025_wave_visits": int(heat_wave.visits.sum()),
        "june_2025_wave_share": heat_wave.visits.sum() / daily.visits[daily.summer == 2025].sum(),
        "early_rate_ratio": r.rate_ratio, "early_low": r.low, "early_high": r.high,
        "early_all_variants_lowest": early.rate_ratio.min(),
        "early_all_variants_highest": early.rate_ratio.max(),
        "homes_without_ac": int(risk.no_ac.sum()),
        "missed_outside_high_risk": outside, "missed_low": low, "missed_high": high,
        "no_ac_rate_high_risk": risk.no_ac[risk.hvi >= 4].sum() / risk.households[risk.hvi >= 4].sum(),
        "no_ac_rate_elsewhere": risk.no_ac[risk.hvi <= 3].sum() / risk.households[risk.hvi <= 3].sum(),
        "older_householders_outside_high_risk":
            risk.older_householders[risk.hvi <= 3].sum() / risk.older_householders.sum(),
        "renters_without_ac": int(law.renters_without_ac.sum()),
        "law_opt_in": int(law.expected_opt_in.sum()),
        "law_left_without": int(law.left_without.sum()),
        "summers_with_90f_before_june": int((daily[daily.hot_day_number == 1].day.dt.month < 6).sum()),
        "summers_observed": int(daily.summer.nunique()),
        "share_outside_law_season": total.share_outside_law_season,
    }
    summary = {k: round(float(v), 4) if isinstance(v, float) else v for k, v in summary.items()}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    draw_two_calendars(daily, gap)
    draw_closing_date(curve)
    draw_missed(risk)
    draw_law(law)
    return summary
