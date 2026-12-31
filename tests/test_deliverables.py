"""The READMEs and the brief quote the saved results, and their links work."""

import json
import re

import pandas as pd
import pytest
from pypdf import PdfReader

from nyc_cooling import brief, config

READMES = ("README.md", "README.ko.md")


def load(step):
    return json.loads((config.RESULTS / step / "summary.json").read_text(encoding="utf-8"))


def read(name):
    return (config.ROOT / name).read_text(encoding="utf-8").replace("**", "")


def option_rows(separator):
    table = pd.read_csv(config.RESULTS / "options" / "options.csv")
    return [separator.join([f"{r.units:,}", f"${r.cost / 1e6:.1f}M", f"{r.deaths_avoided:.1f}",
                            f"${r.cost_per_death / 1e6:.1f}M"])
            for r in table[table.scenario == "Central"].itertuples()]


def missing(expected, text):
    return [e for e in expected if e not in text]


@pytest.mark.parametrize("name", READMES)
def test_readme_quotes_the_current_results(name):
    g, s, a = load("gap"), load("options"), load("audit")
    equal = brief.same_budget(s)
    gap = pd.read_csv(config.RESULTS / "gap" / "protection_gap.csv").set_index("summer")
    expected = option_rows(" | ") + [
        f"{g['share_after_closing']:.0%}", f"{g['june_2025_wave_share']:.0%}",
        f"{gap.share_after_aid_closed['2026']:.0%}", f"{g['early_rate_ratio']:.1f}",
        f"{g['missed_outside_high_risk']:.0%}", f"{equal['deaths_avoided']:.1f}", f"{equal['more_than_today']:.0%}",
        f"${s['favorable_D'] / 1e6:.1f}M", f"${s['cautious_D'] / 1e6:.0f}M",
        f"{brief._units_in_plan(pd.read_csv(config.RESULTS / 'options' / 'options.csv')) / g['homes_without_ac']:.0%}",
        str(a["submitted_r2"]), f"{a['copy_nearest_r2_same_test']:.2f}", f"{a['fault_removed_r2']:.2f}",
        f"{a['unmeasured_area_r2']:.2f}", str(a["median_distance_m_same_test"]),
    ]
    thousands = [round(g[k] / 1000) for k in ("law_opt_in", "renters_without_ac", "law_left_without")]
    extra = (s["cost_D"] - s["cost_A"]) / 1e6
    if name == "README.md":
        expected += [f"{t},000" for t in thousands]
        expected += [f"${s['cost_D'] / 1e6:.0f} million", f"${s['cost_A'] / 1e6:.0f} million", f"${extra:.0f} million more"]
    else:
        expected += [f"{t // 10}만 {t % 10}천" for t in thousands]
        expected += [f"{s['cost_D'] / 1e6:.0f}00만 달러".replace("5600", "5,600"),
                     f"{s['cost_A'] / 1e6:.0f}00만 달러".replace("2500", "2,500"), f"약 {round(extra) * 100:,}만 달러"]
    assert missing(expected, read(name)) == []


@pytest.mark.parametrize("name", [*READMES, *(f"docs/{p.name}" for p in (config.ROOT / "docs").glob("*.md"))])
def test_relative_links_exist(name):
    folder = (config.ROOT / name).parent
    links = [x.split("#")[0] for x in re.findall(r"\]\(([^)]+)\)", read(name)) if not x.startswith("http")]
    assert [x for x in links if x and not (folder / x).exists()] == []


def test_brief_is_two_pages_and_quotes_the_current_results():
    g, s = load("gap"), load("options")
    pdf = PdfReader(brief.PATH)
    assert len(pdf.pages) == 2
    text = " ".join(" ".join(page.extract_text() for page in pdf.pages).split())
    equal = brief.same_budget(s)
    assert missing(option_rows(" ") + [
        f"{g['share_after_closing']:.0%} of heat-related", f"{g['early_rate_ratio']:.1f} times",
        f"{g['missed_outside_high_risk']:.0%} of homes", f"{equal['deaths_avoided']:.1f} deaths, "
        f"{equal['more_than_today']:.0%} more", f"${s['cautious_D'] / 1e6:.0f}M per death",
        "Hult International Business School"], text) == []


def test_business_case_quotes_the_same_budget_result():
    equal = brief.same_budget(load("options"))
    assert f"about {equal['deaths_avoided']:.1f} deaths, {equal['more_than_today']:.0%} more" in read("docs/business_case.md")


@pytest.mark.parametrize("name", READMES)
def test_reflection_quotes_the_figures_in_use(name):
    f = pd.read_csv(config.ROOT / "data" / "reference" / "official_figures.csv").set_index("key").value
    e = pd.read_csv(config.ROOT / "data" / "reference" / "input_evidence.csv").set_index("key").value
    text = read(name)
    assert f"{f.nyc_heap_applications:,.0f}" in text
    assert f"{f.nyc_heap_applications / f.nyc_heap_approved:.1f}" in text
    assert f"({e.getcool_no_ac_before:.0%})" in text


@pytest.mark.parametrize("name", [*READMES, "docs/business_case.md"])
def test_full_life_gain_is_quoted(name):
    s = load("options")
    gain = s["full_life_cost_per_death_A_central"] / s["full_life_cost_per_death_D_central"] - 1
    assert f"{gain:.0%}" in read(name)
