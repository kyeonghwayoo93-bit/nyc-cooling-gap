"""The analysis finds effects that exist and none where there are none."""

import numpy as np
import pandas as pd
import pytest

from nyc_cooling import gap


def summers(effect: float) -> pd.DataFrame:
    rng = np.random.default_rng(3)
    parts = []
    for summer in range(2001, 2031):
        d = pd.DataFrame({"day": pd.date_range(f"{summer}-05-01", f"{summer}-09-30")})
        d["summer"] = summer
        d["max_temp_f"] = rng.normal(84, 8, len(d)).round()
        hot = d.max_temp_f >= 90
        first = hot & (hot.cumsum() <= 5)
        d["visits"] = rng.poisson(np.exp(0.1 * (d.max_temp_f - 75)) * np.where(first, effect, 1))
        parts.append(d)
    return pd.concat(parts, ignore_index=True)


@pytest.mark.parametrize("effect", [1.0, 1.6])
def test_early_season_model_recovers_a_known_effect(effect):
    result = gap.early_season(summers(effect))
    assert result["rate_ratio"] == pytest.approx(effect, rel=0.08)


def test_law_table_adds_up_to_the_city_totals():
    law = gap.law_reach()
    assert law.renters_without_ac.sum() == 257_456
    assert law.expected_opt_in.sum() == pytest.approx(122_600, abs=5)


def test_documents_quote_the_current_results():
    import json
    s = json.loads((gap.OUT / "summary.json").read_text(encoding="utf-8"))
    text = (gap.config.ROOT / "docs" / "findings.md").read_text(encoding="utf-8")
    expected = [
        f"**{s['share_after_closing']:.0%} of heat-related",
        f"({s['share_after_closing_lowest']:.0%} to {s['share_after_closing_highest']:.0%} by summer)",
        f"{s['june_2025_wave_visits']} visits, {s['june_2025_wave_share']:.0%}",
        f"Without 2026 the figure is {s['share_after_closing_without_2026']:.0%}",
        f"{s['june_5_closing_in_ten_summers_lowest']:.0%} to {s['june_5_closing_in_ten_summers_highest']:.0%}",
        f"Only {s['share_after_if_open_to_31_august']:.0%} of visits",
        f"before June in {s['summers_with_90f_before_june']} of the last {s['summers_observed']} summers",
        f"{s['early_rate_ratio']:.1f} times the visits",
        f"interval {s['early_low']:.1f} to {s['early_high']:.1f}; between "
        f"{s['early_all_variants_lowest']:.1f} and {s['early_all_variants_highest']:.1f}",
        f"**{s['missed_outside_high_risk']:.0%} of homes without",
        f"{s['missed_low']:.0%} to {s['missed_high']:.0%}",
        f"{s['older_householders_outside_high_risk']:.0%} of householders",
        f"{s['no_ac_rate_high_risk']:.0%} of homes lack cooling",
        f"{s['no_ac_rate_elsewhere']:.0%} elsewhere",
        f"{s['renters_without_ac']:,} renter households",
        f"{s['share_outside_law_season']:.0%} of visits fall outside",
    ]
    assert [e for e in expected if e not in text] == []
