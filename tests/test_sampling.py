"""FS-022 tests: point allocation and drawing."""

import numpy as np
import pytest

from floodsource import sampling


def test_allocate_minimum_then_proportional():
    """100 points, minimum 10, three classes with 800/150/50 cells:
    30 go as minimums, 70 shared 56/10.5/3.5 -> 66, 20 (or 21), 14 (or 13); total 100."""
    plan = sampling.allocate({1: 800, 3: 150, 6: 50}, 100, 10)
    assert sum(plan.values()) == 100
    assert plan[1] == 66 and min(plan.values()) >= 10


def test_allocate_skips_rare_classes():
    plan = sampling.allocate({1: 1000, 7: 4}, 50, 10)
    assert 7 not in plan and plan[1] == 50


def test_allocate_impossible_raises():
    with pytest.raises(ValueError):
        sampling.allocate({1: 100, 2: 100, 3: 100}, 20, 10)


def test_draw_gives_planned_counts_and_valid_cells():
    labels = np.array([[1, 1, 1, 6], [6, 6, 1, 1]])
    keep = np.ones_like(labels, bool)
    df = sampling.draw(labels, keep, {1: 3, 6: 2}, np.random.default_rng(0))
    assert (df.map_class == "trees").sum() == 3 and (df.map_class == "built").sum() == 2
    assert not df.duplicated(["row", "col"]).any()
    for r in df.itertuples():
        assert {"trees": 1, "built": 6}[r.map_class] == labels[r.row, r.col]


def test_draw_is_repeatable_with_seed():
    labels = np.ones((20, 20), int)
    a = sampling.draw(labels, labels > 0, {1: 5}, np.random.default_rng(7))
    b = sampling.draw(labels, labels > 0, {1: 5}, np.random.default_rng(7))
    assert a.equals(b)
