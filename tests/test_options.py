"""The Excel model agrees with Python, and the documents agree with both."""

import json

import openpyxl
import pytest

from nyc_cooling import config, database, options, workbook

if not database.DATABASE.exists():
    pytest.skip("run `python -m nyc_cooling data` first", allow_module_level=True)


@pytest.fixture(scope="module")
def table():
    return options.compare(options.facts())


def test_excel_matches_python(table):
    book = openpyxl.load_workbook(workbook.PATH, data_only=True)
    if book["Scenarios"]["B6"].value is None:
        pytest.skip("workbook not recalculated yet; see scripts/recalculate_workbook.ps1")
    assert not [c.coordinate for s in book for row in s for c in row if str(c.value).startswith("#")]
    for row in book["Scenarios"].iter_rows(min_row=6, max_row=10, values_only=True):
        for scenario, value in zip(options.SCENARIOS, row[2:5]):
            expected = table[(table.option == row[0]) & (table.scenario == scenario)].cost_per_death.item()
            assert value == pytest.approx(expected, rel=1e-9)


def test_workbook_calculates_with_formulas_not_typed_results():
    sheet = openpyxl.load_workbook(workbook.PATH)["Engine"]
    for row in sheet.iter_rows(min_row=6, min_col=2, values_only=True):
        assert all(str(v).startswith("=") for v in row if v is not None)


def test_option_d_ranks_first_in_every_scenario(table):
    best = table.loc[table.groupby("scenario").cost_per_death.idxmin()].option
    assert best.str.startswith("D.").all()


def test_ranking_over_the_full_life_of_a_unit():
    known = options.facts()
    a, _, c, d = options.OPTIONS
    for name in options.SCENARIOS:
        cost = {o: options.full_life_cost(o, options.scenario(name), known) for o in (a, c, d)}
        assert cost[c] == pytest.approx(cost[d])
        assert (cost[a] < cost[d]) == (name == "Cautious")


def test_more_protection_never_costs_more_per_death():
    known, central = options.facts(), options.scenario("Central")
    d = list(options.OPTIONS)[-1]
    base = options.evaluate(d, central, known)["cost_per_death"]
    assert options.evaluate(d, central | {"odds": 0.4}, known)["cost_per_death"] > base
    assert options.evaluate(d, central | {"unit_cost": 900}, known)["cost_per_death"] > base
    assert options.evaluate(d, central | {"additional": 0.9}, known)["cost_per_death"] < base


def test_business_case_quotes_the_current_results(table):
    s = json.loads((options.OUT / "summary.json").read_text(encoding="utf-8"))
    text = (config.ROOT / "docs" / "business_case.md").read_text(encoding="utf-8")
    central = table[table.scenario == "Central"].set_index("option")
    expected = [f"{r.units:,} | ${r.cost / 1e6:.1f}M | {r.deaths_avoided:.1f} | ${r.cost_per_death / 1e6:.1f}M"
                for _, r in central.iterrows()]
    c, d = central.protected_summers.iloc[2], central.protected_summers.iloc[3]
    slip = 21225 * (s["first_summer"]["june"] - s["first_summer"]["closing"]) / d
    expected += [
        f"gives {d / c - 1:.0%} more protected summers",
        f"tie at ${s['full_life_cost_per_death_D_central'] / 1e6:.1f} million",
        f"2026 level at ${s['full_life_cost_per_death_A_central'] / 1e6:.1f} million", f"falls by only {slip:.0%}",
        f"${s['extra_cost_per_death_of_credit'] / 1e6:.0f} million per extra death",
        f"about ${s['credit_only_for_those_who_limit_use'] / 1e6:.0f} million",
        f"less than {1 - s['highest_odds_ratio_that_meets_benchmark_D']:.0%} (the central",
        f"Fewer than {s['lowest_additional_share_that_meets_benchmark_D']:.0%} of units",
        f"costs more than ${s['outreach_cost_at_which_A_overtakes_D_in_the_cautious_case']}",
        f"D costs ${s['cautious_D'] / 1e6:.0f} million per death",
        f"D costs ${s['D_if_records_find_no_more_older_people'] / 1e6:.1f} million",
        f"level costs ${s['A_if_it_already_reaches_as_many_older'] / 1e6:.1f} million",
    ]
    plain = text.replace("**", "")
    assert [e for e in expected if e not in plain] == []


def test_assumptions_document_shows_the_values_in_use():
    text = (config.ROOT / "docs" / "assumptions.md").read_text(encoding="utf-8")
    for name in ("use", "additional", "older_deaths", "older_records"):
        assert " | ".join(f"{v:.0%}" for v in options.EVIDENCE[name]) in text, name
    assert " | ".join(f"${v}" for v in options.EVIDENCE["outreach"]) in text
    assert f"{options.EVIDENCE['older_today'][1]:.0%} in every case" in text


def test_every_piece_of_evidence_has_a_source():
    import pandas as pd
    table = pd.read_csv(config.ROOT / "data" / "reference" / "input_evidence.csv")
    assert table.notna().all().all() and table.source_url.str.startswith("https://").all()
