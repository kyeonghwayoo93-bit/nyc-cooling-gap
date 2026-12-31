"""Checks that would have caught the original model's faults. They need no private data."""

import numpy as np
import pandas as pd
import pytest

from nyc_cooling.audit import experiments as ex
from nyc_cooling.audit import features as ft


@pytest.fixture
def bands():
    rng = np.random.default_rng(0)
    return pd.DataFrame(rng.uniform(1200, 3000, (300, len(ft.BANDS))), columns=list(ft.BANDS))


def shuffled_and_restored(bands):
    order = np.random.default_rng(1).permutation(len(bands))
    shuffled = ft.original_features(bands.iloc[order].reset_index(drop=True))
    shuffled.index = order
    return shuffled.sort_index()


def test_satellite_features_do_not_depend_on_row_order(bands):
    pd.testing.assert_frame_equal(ft.original_features(bands)[ft.SATELLITE],
                                  shuffled_and_restored(bands)[ft.SATELLITE])


def test_the_same_check_exposes_the_original_distance_features(bands):
    before, after = ft.original_features(bands), shuffled_and_restored(bands)
    for name in ft.ROW_ORDER:
        assert not np.allclose(before[name], after[name]), name


def test_distance_without_a_match_is_just_the_row_number():
    result = ft.row_distance(np.zeros(500, dtype=bool))
    assert np.allclose(np.diff(result[1:]), 10)


def test_no_location_or_row_number_among_the_honest_features():
    banned = {"longitude", "latitude", "east", "north", "row_number", *map(str.lower, ft.ROW_ORDER)}
    assert not banned & {name.lower() for name in ft.SATELLITE}


@pytest.mark.parametrize("size", [100, 1500])
def test_a_block_is_never_split_between_training_and_test(size):
    position = np.random.default_rng(2).uniform(-8000, 8000, (4000, 2))
    fold = ex.block_folds(position, size, seed=0)
    blocks = pd.DataFrame(np.floor(position / size)).assign(fold=fold)
    assert (blocks.groupby([0, 1]).fold.nunique() == 1).all()
    assert set(fold) == set(range(ex.FOLDS))


def test_hit_rate():
    truth = np.arange(100)
    assert ex.hottest_hit_rate(truth, truth) == 1
    assert ex.hottest_hit_rate(truth, -truth) == 0
