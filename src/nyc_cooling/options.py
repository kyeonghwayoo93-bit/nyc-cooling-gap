"""Step 4: cost of each option per heat death avoided, summers 2027 to 2029.

The same model is written twice: here in Python, and as live formulas in the Excel workbook
(see workbook.py). A test compares the two.
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
from matplotlib.ticker import FuncFormatter

from nyc_cooling import config, database, style

OUT = config.RESULTS / "options"
BENCHMARK = 14_200_000


def _evidence() -> dict:
    """Inputs with no direct count, worked out from published figures. See docs/assumptions.md."""
    e = pd.read_csv(config.ROOT / "data" / "reference" / "input_evidence.csv").set_index("key").value
    prices = e.cpi_2026 / e.cpi_2016
    letter, helped = e.enrolled_letter - e.enrolled_no_outreach, e.enrolled_letter_and_help - e.enrolled_no_outreach
    today, precedent = e.ny_cooling_aid_older_member, e.getcool_aged_60
    return {
        "use": (round(1 - e.no_use_for_cost_rent_stabilized, 2), 0.86, e.use_among_aided_high),
        "additional": (e.low_income_area_no_ac, e.getcool_no_ac_before, e.getcool_all_without_working_ac),
        "older_deaths": tuple(round(float((e.deaths_65_plus + part * e.deaths_55_to_64) / e.deaths_all_ages), 2)
                              for part in (0, 0.5, 1)),
        "older_today": (today, today, today),
        "older_records": (today, round((today + precedent) / 2, 2), precedent),
        "outreach": tuple(round(float(cost * prices)) for cost in (
            e.outreach_letter_and_help / letter, e.outreach_letter_and_help / helped, e.outreach_letter / letter)),
    }


EVIDENCE = _evidence()
# name: (cautious, central, favorable, unit, confidence, basis)
INPUTS = {
    "deaths": (51, 88, 489, "deaths a year", "high",
               "City heat report 2026. Cautious: low end for extreme heat events. Central: extreme heat "
               "events only. Favorable: all heat-related deaths, including ordinary hot days"),
    "odds": (0.60, 0.23, 0.23, "odds ratio", "medium",
             "Meta-analysis of heat-wave deaths, PubMed 17698676. Cautious: upper confidence limit"),
    "use": (*EVIDENCE["use"], "share of units run when needed", "medium",
            "Central: 14% of city adults limit use because of cost (city heat report); 87% of people given a unit by the "
            "city in 2020 used it at least half the time. Cautious: 34% of rent-stabilized households went without "
            "because of cost. Favorable: upper limit of the 87%"),
    "additional": (*EVIDENCE["additional"], "share of units going to homes with none", "medium",
                   "Central: 57% of people given a unit by the city in 2020 had none the summer before. Cautious: 29%, the "
                   "share without one in the city's lowest-access neighborhoods. Favorable: every unit goes to a home "
                   "without a working one, as that program's rule required"),
    "older_deaths": (*EVIDENCE["older_deaths"], "share of deaths aged 60+", "medium",
                     "New York City deaths in 2023 by age, without accidents, violence and nursing homes. Assumes heat raises "
                     "deaths at the same rate at every age. Range: how many of those aged 55 to 64 are 60 or over"),
    "older_today": (*EVIDENCE["older_today"], "share of units, options A and B", "medium",
                    "37% of New York households on federal cooling aid had a member aged 60+ (fiscal year 2022)"),
    "older_records": (*EVIDENCE["older_records"], "share of units, options C to E", "medium",
                      "Favorable: 92%, reached by the city's 2020 program, which enrolled largely from benefit records. "
                      "Cautious: no better than today. Central: halfway between"),
    "unit_cost": (850, 800, 743, "USD per unit installed", "high",
                  "City upper estimate; program maximum; GetCool average"),
    "outreach": (*EVIDENCE["outreach"], "USD per household found from records", "medium",
                 "Randomized trial of outreach to people aged 60+ found from benefit records, at 2026 prices. Central: letter "
                 "and help to apply. Cautious: same cost, but only the response to a letter. Favorable: letter alone"),
}
SCENARIOS = ("Cautious", "Central", "Favorable")
OPTIONS = {
    # name: (units 2027, 2028, 2029, arrival pattern, found from records)
    "A. Stay at the 2026 level": (None, None, None, "closing", 0),
    "B. Fund 2024 demand, open to August 31": (21225, 21225, 21225, "august", 0),
    "C. B, but found from records and in place by June 1": (21225, 21225, 21225, "june", 1),
    "D. C, with 2029 units moved up to 2028": (21225, 42450, 0, "june", 1),
}
LEAD_DAYS = 42  # 30 business days
UNIT_LIFE = 5   # summers; the state replaces units once they are five years old


def facts() -> dict:
    """Numbers taken from data and official figures, not judgment."""
    f = pd.read_csv(config.ROOT / "data" / "reference" / "official_figures.csv").set_index("key").value
    with database.connect() as connection:
        homes, no_ac, older, occupied = connection.sql(
            "select sum(households), sum(no_ac), sum(householders_60_plus), sum(occupied) from mart_tract").fetchall()[0]
        daily = connection.sql("select day, summer, visits from mart_daily where aid_closed_on is not null").df()
    label, visits = daily.day.dt.day_of_year - daily.day.dt.is_leap_year.astype(int), daily.visits

    def share_after(day_of_year: int) -> float:
        return float(visits[label >= day_of_year].sum() / visits.sum())

    def spread(last: str) -> float:
        applied = pd.date_range("2027-04-15", f"2027-{last}")
        return float(np.mean([share_after(d.day_of_year + LEAD_DAYS) for d in applied]))

    return {
        "homes": homes, "homes_without_ac": no_ac, "older_householders": older / occupied,
        "nyc_share": f.nyc_heap_approved / f.state_heap_served_2024,
        "status_quo_units": round(f.state_heap_expected_2026 * f.nyc_heap_approved / f.state_heap_served_2024),
        "first_summer": {"closing": spread("06-05"), "august": spread("08-31"),
                         "june": share_after(pd.Timestamp("2027-06-01").day_of_year)},
    }


def plan(option: str, known: dict) -> tuple[list[int], float, int]:
    a, b, c, pattern, records = OPTIONS[option]
    units = [known["status_quo_units"]] * 3 if a is None else [a, b, c]
    return units, known["first_summer"][pattern], records


def evaluate(option: str, values: dict, known: dict, credit: bool = False) -> dict:
    units, first, records = plan(option, known)
    older = values["older_records" if records else "older_today"]
    p, q = known["homes_without_ac"] / known["homes"], known["older_householders"]
    deaths_without_ac = values["deaths"] * p / (p + (1 - p) * values["odds"])
    risk = deaths_without_ac / known["homes_without_ac"]
    mix = older * values["older_deaths"] / q + (1 - older) * (1 - values["older_deaths"]) / (1 - q)
    use = 1.0 if credit else values["use"]
    per_unit_summer = risk * (1 - values["odds"]) * use * values["additional"] * mix
    protected = sum(n * (first + 2 - i) for i, n in enumerate(units))
    cost = sum(units) * (values["unit_cost"] + records * values["outreach"])
    if credit:
        cost += 300 * sum(n * (3 - i) for i, n in enumerate(units))
    avoided = per_unit_summer * protected
    return {"units": sum(units), "protected_summers": protected, "cost": cost,
            "deaths_avoided": avoided, "cost_per_death": cost / avoided}


def full_life_cost(option: str, values: dict, known: dict) -> float:
    """Cost per death avoided when every unit counts for its whole life, not only to 2029."""
    result, (units, first, _) = evaluate(option, values, known), plan(option, known)
    summers = sum(units) * (first + UNIT_LIFE - 1)
    return result["cost_per_death"] * result["protected_summers"] / summers


def scenario(name: str) -> dict:
    return {k: v[SCENARIOS.index(name)] for k, v in INPUTS.items()}


def compare(known: dict) -> pd.DataFrame:
    rows = [{"option": o, "scenario": s, **evaluate(o, scenario(s), known)}
            for o in OPTIONS for s in SCENARIOS]
    last = list(OPTIONS)[-1]
    rows += [{"option": "E. D, plus a $300 summer bill credit", "scenario": s,
              **evaluate(last, scenario(s), known, credit=True)} for s in SCENARIOS]
    return pd.DataFrame(rows)


def sensitivity(known: dict) -> pd.DataFrame:
    """Move one input at a time from its cautious to its favorable value. Option D."""
    option, rows = list(OPTIONS)[-1], []
    for name in INPUTS:
        if name == "older_today":  # not used by option D
            continue
        low, high = (evaluate(option, scenario("Central") | {name: scenario(s)[name]}, known)["cost_per_death"]
                     for s in ("Cautious", "Favorable"))
        rows.append({"input": name, "cautious": low, "favorable": high})
    return pd.DataFrame(rows).sort_values("cautious", ascending=False, ignore_index=True)


def stress_tests(known: dict) -> dict:
    """Where does the answer change?"""
    a, b, _, d = OPTIONS
    central = scenario("Central")

    def cost(option, **change):
        return evaluate(option, central | change, known)["cost_per_death"]

    as_many = {"older_today": central["older_records"]}
    cautious = scenario("Cautious")
    a_cautious = evaluate(a, cautious, known)["cost_per_death"]
    d_free = evaluate(d, cautious | {"outreach": 0}, known)["cost_per_death"]
    grid = np.arange(0.05, 1, 0.001)
    return {
        "D_if_records_find_no_more_older_people": round(cost(d, older_records=central["older_today"])),
        "A_if_it_already_reaches_as_many_older": round(cost(a, **as_many)),
        "B_if_it_reaches_as_many_older": round(cost(b, **as_many)),
        "outreach_cost_at_which_A_overtakes_D_in_the_cautious_case":
            round(cautious["unit_cost"] * (a_cautious / d_free - 1)),
        "highest_odds_ratio_that_meets_benchmark_D":
            round(float(max(o for o in grid if cost(d, odds=o) <= BENCHMARK)), 2),
        "lowest_additional_share_that_meets_benchmark_D":
            round(float(min(s for s in grid if cost(d, additional=s) <= BENCHMARK)), 2),
    }


def _millions(value, _=None) -> str:
    return f"${value / 1e6:,.1f}M" if value < 9.995e7 else f"${value / 1e6:,.0f}M"


def draw(table: pd.DataFrame) -> None:
    figure, axis = style.new_figure(
        "Finding older people first beats a longer window, but the case rests on key assumptions",
        "Program cost per heat death avoided, summers 2027 to 2029 (log scale). Dot: central case. Line: favorable to cautious.",
        width=9.6, height=4.7)
    figure.subplots_adjust(left=0.40, right=0.96, top=0.79, bottom=0.12)
    options = list(dict.fromkeys(table.option))
    for row, name in enumerate(reversed(options)):
        cost = table[table.option == name].set_index("scenario").cost_per_death
        axis.plot([cost.Favorable, cost.Cautious], [row, row], color=style.BLUE, linewidth=2, alpha=0.45)
        axis.plot(cost.Central, row, "o", color=style.BLUE, markersize=10, markeredgecolor=style.SURFACE,
                  markeredgewidth=1.5)
        axis.annotate(_millions(cost.Central), (cost.Central, row), xytext=(-5, 9),
                      textcoords="offset points", ha="center", fontsize=10.5,
                      bbox={"facecolor": style.SURFACE, "edgecolor": "none", "pad": 1})
    axis.axvline(BENCHMARK, color=style.MUTED, linewidth=1.5, dashes=(4, 2.7), zorder=0)
    axis.annotate("US safety benchmark: $14.2M", (BENCHMARK, len(options) - 0.42), xytext=(6, 0),
                  textcoords="offset points", fontsize=9.5, color=style.MUTED, va="center")
    axis.set_xscale("log")
    axis.set_xticks([3e5, 1e6, 3e6, 1e7, 3e7, 1e8], ["$0.3M", "$1M", "$3M", "$10M", "$30M", "$100M"])
    axis.minorticks_off()
    axis.set_yticks(range(len(options)), list(reversed(options)))
    axis.tick_params(axis="y", colors=style.INK)
    axis.set_ylim(-0.5, len(options) - 0.2)
    axis.grid(axis="y", visible=False)
    axis.grid(axis="x", color=style.GRID, linewidth=0.8)
    style.save(figure, config.FIGURES / "cost_per_death_avoided.png")


def run() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    known = facts()
    table, tornado = compare(known), sensitivity(known)
    table.round(4).to_csv(OUT / "options.csv", index=False)
    tornado.round(0).to_csv(OUT / "sensitivity.csv", index=False)
    central = table[table.scenario == "Central"].set_index("option")
    d = list(OPTIONS)[-1]
    by_letter = {name[0]: row for name, row in central.iterrows()}
    credit_cost = by_letter["E"].cost - by_letter["D"].cost
    summary = {
        **{f"cost_per_death_{k}": round(float(v.cost_per_death)) for k, v in by_letter.items()},
        **{f"deaths_avoided_{k}": round(float(v.deaths_avoided), 1) for k, v in by_letter.items()},
        **{f"cost_{k}": round(float(v.cost)) for k, v in by_letter.items()},
        "status_quo_units": known["status_quo_units"], "nyc_share": round(known["nyc_share"], 3),
        "first_summer": {k: round(v, 3) for k, v in known["first_summer"].items()},
        "break_even_deaths_in_scope_D":
            round(scenario("Central")["deaths"] * by_letter["D"].cost_per_death / BENCHMARK, 1),
        "extra_cost_per_death_of_credit":
            round(credit_cost / (by_letter["E"].deaths_avoided - by_letter["D"].deaths_avoided)),
        "credit_only_for_those_who_limit_use": round(
            credit_cost * (1 - scenario("Central")["use"])
            / (by_letter["E"].deaths_avoided - by_letter["D"].deaths_avoided)),
        **stress_tests(known),
        **{f"full_life_cost_per_death_{name[0]}_{s.lower()}": round(full_life_cost(name, scenario(s), known))
           for name in OPTIONS for s in SCENARIOS},
        "older_homes_without_ac": round(known["homes_without_ac"] * known["older_householders"]),
        "older_homes_targeted_D": round(central.units[d] * scenario("Central")["older_records"]),
        "cautious_D": round(float(table[(table.option == d) & (table.scenario == "Cautious")].cost_per_death.iloc[0])),
        "favorable_D": round(float(table[(table.option == d) & (table.scenario == "Favorable")].cost_per_death.iloc[0])),
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    draw(table)
    return summary
