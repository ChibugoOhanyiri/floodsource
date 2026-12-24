"""FS-032 tests: CN lookup, ARC conversion and area weighting, with hand-calculated values."""

import numpy as np
import pytest

from floodsource import cn

LUT = cn.load_lookup("configs/cn_lookup_tr55.csv")
ARC = cn.load_arc_table()
T, B, W, FV = 1, 6, 0, 3  # trees, built, water, flooded_vegetation


def test_lookup_matches_tr55_rows():
    """TR-55 Table 2-2c woods good: C 70, D 77; Table 2-2a 1/8-acre residential: D 92; water 98."""
    assert LUT[T, 3] == 70 and LUT[T, 4] == 77
    assert LUT[B, 4] == 92
    assert LUT[W, 1] == 98
    assert LUT[FV, 4] == LUT[T, 4]  # D-031: flooded vegetation uses the woods row


def test_cn_raster_with_mask_and_unknown_soil():
    labels = np.array([[T, B, T, T]])
    hsg = np.array([[4, 3, 255, 3]])
    keep = np.array([[True, True, True, False]])
    assert cn.cn_raster(labels, hsg, LUT, keep).tolist() == [[77, 90, 0, 0]]


def test_arc_conversion_neh_table_10_1():
    """NEH 630 Ch. 10 Table 10-1 (and its worked example 10-2): CN 74 -> 55 (ARC I), 88 (ARC III)."""
    x = np.array([[74, 98, 0]])
    assert cn.arc_convert(x, "I", ARC).tolist() == [[55, 94, 0]]
    assert cn.arc_convert(x, "III", ARC).tolist() == [[88, 99, 0]]
    assert cn.arc_convert(x, "II", ARC).tolist() == [[74, 98, 0]]


def test_arc_conversion_rejects_values_not_in_table():
    with pytest.raises(ValueError):
        cn.arc_convert(np.array([[27]]), "I", ARC)  # table jumps 30 -> 25


def test_composite_cn_is_area_weighted_mean():
    """Unit 5: two cells CN 77 and one cell CN 92 -> (77 + 77 + 92) / 3 = 82.0.
    Unit 6: one cell 98; the 0 cell (masked) is ignored."""
    cnv = np.array([[77, 77, 92, 98, 0]])
    units = np.array([[5, 5, 5, 6, 6]])
    s = cn.composite_cn(cnv, units)
    assert s[5] == pytest.approx(82.0) and s[6] == 98.0


def test_histogram_counts_cells_per_cn():
    h = cn.histogram(np.array([[77, 77, 92, 0]]), np.array([[5, 5, 5, -1]]))
    assert h.to_dict("records") == [{"unit": 5, "cn": 77, "cells": 2}, {"unit": 5, "cn": 92, "cells": 1}]
