"""FS-021 tests: change matrix, mask rule and shares, on tiny hand-made grids."""

import numpy as np
import pytest

from floodsource import landcover as lc

W, T, FV, B = 0, 1, 3, 6  # water, trees, flooded_vegetation, built


def test_change_matrix_counts_area():
    """4 cells of 0.0009 km²: trees->trees, trees->built, flooded->trees, flooded->trees."""
    before = np.array([[T, T, FV, FV]])
    after = np.array([[T, B, T, T]])
    cm = lc.change_matrix(before, after, np.ones((1, 4), bool), 0.0009)
    assert cm.loc["trees", "trees"] == pytest.approx(0.0009)
    assert cm.loc["trees", "built"] == pytest.approx(0.0009)
    assert cm.loc["flooded_vegetation", "trees"] == pytest.approx(0.0018)
    assert cm.to_numpy().sum() == pytest.approx(0.0036)
    assert "grass" not in cm.index  # classes absent in both periods are dropped


def test_change_matrix_respects_keep_and_nodata():
    before = np.array([[T, T, 255]])
    after = np.array([[B, T, T]])
    keep = np.array([[False, True, True]])
    cm = lc.change_matrix(before, after, keep, 1.0)
    assert cm.to_numpy().sum() == 1.0 and cm.loc["trees", "trees"] == 1.0


def test_mask_needs_mask_class_in_both_periods():
    """water->flooded veg is masked; flooded veg->trees is not; trees->water is not."""
    before = np.array([[W, FV, T]])
    after = np.array([[FV, T, W]])
    assert lc.mask_both(before, after, ["water", "flooded_vegetation"]).tolist() == [[True, False, False]]


def test_shares_by_unit_sum_to_one():
    units = np.array([[1, 1, 1, 2]])
    labels = np.array([[T, T, B, W]])
    s = lc.shares_by_unit(units, labels, np.ones((1, 4), bool))
    assert s.loc[1, "trees"] == pytest.approx(2 / 3)
    assert s.loc[2, "water"] == 1.0
    np.testing.assert_allclose(s.sum(axis=1), 1.0)


def test_tidal_flip_mask():
    """water->trees and flooded veg->water are tidal flips; water->built and trees->trees are not."""
    before = np.array([[W, FV, W, T]])
    after = np.array([[T, W, B, T]])
    assert lc.mask_tidal_flip(before, after).tolist() == [[True, True, False, False]]
