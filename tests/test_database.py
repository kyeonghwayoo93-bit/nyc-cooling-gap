"""Recompute the headline numbers in pandas, straight from the raw files, and compare with SQL."""

import pandas as pd
import pytest

from nyc_cooling import config, database

if not database.DATABASE.exists():
    pytest.skip("run `python -m nyc_cooling data` first", allow_module_level=True)


@pytest.fixture(scope="module")
def connection():
    with database.connect() as c:
        yield c


@pytest.fixture(scope="module")
def daily():
    raw = pd.concat(pd.read_csv(config.RAW / f) for f in ("ed_previous_years.csv", "ed_2026.csv"))
    raw.columns = ["day", "visits", "temp"]
    raw["day"] = pd.to_datetime(raw["day"])
    windows = pd.read_csv(config.ROOT / "data/reference/program_windows.csv",
                          parse_dates=["opened", "closed"])
    closed = windows[windows.program == "HEAP cooling"].set_index("summer").closed
    raw["closed"] = raw.day.dt.year.map(closed)
    return raw.dropna(subset=["closed"])


def test_quality_checks_pass(connection):
    assert not database.failed_checks(connection)


def test_protection_gap_matches(connection, daily):
    sql = connection.sql("select * from mart_summer_gap").df().set_index("summer")
    after = daily.day > daily.closed
    for name, days in {"all": daily.index == daily.index,
                       **{str(y): daily.day.dt.year == y for y in range(2022, 2027)}}.items():
        total = daily.visits[days].sum()
        assert sql.loc[name, "visits"] == total
        assert sql.loc[name, "share_after_aid_closed"] == pytest.approx(
            daily.visits[days & after].sum() / total)
        assert sql.loc[name, "protection_gap"] == pytest.approx(
            daily.visits[days & after & (daily.temp < 95)].sum() / total)


def test_homes_without_ac_by_risk_level_match(connection):
    lace = pd.read_csv(config.RAW / "lace_tract.csv", dtype=str)
    lace["tract"] = lace.GEO_ID.str[-11:]
    lace["no_ac"] = pd.to_numeric(lace.NO_AC_E, errors="coerce").clip(lower=0)
    nta = pd.read_csv(config.RAW / "tract_to_nta.csv", dtype=str).set_index("geoid").ntacode
    hvi = pd.read_csv(config.RAW / "hvi_nta.csv").drop_duplicates("NTACode").set_index("NTACode")
    level = lace.tract.map(nta).map(hvi.HVI_RANK)
    share = lace.no_ac.groupby(level).sum() / lace.no_ac.sum()
    sql = connection.sql("select hvi, share_of_no_ac from mart_hvi where hvi is not null").df()
    assert sql.set_index("hvi").share_of_no_ac.to_dict() == pytest.approx(share.to_dict())


def test_every_published_figure_has_a_source():
    figures = pd.read_csv(config.ROOT / "data/reference/official_figures.csv")
    assert figures.key.is_unique
    assert figures.source_url[figures.confidence != "low"].notna().all()
