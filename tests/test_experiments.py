"""FS-036 tests: the factorial has 72 runs and each row matches a direct runoff calculation."""

import pandas as pd
import pytest

from floodsource import experiments as ex
from floodsource.cn import load_arc_table
from floodsource.runoff import runoff_mm


def test_factorial_has_72_runs():
    runs = ex.factorial(["a", "b"], [2, 10, 25], [0.20, 0.05], ["I", "II", "III"], ["chirps", "imerg"])
    assert len(runs) == 72
    assert len({tuple(r.values()) for r in runs}) == 72


def test_run_all_matches_direct_calculation():
    hist = pd.DataFrame({"period": ["a", "a", "b"], "unit": [5, 5, 5], "cn": [77, 92, 77], "cells": [2, 1, 3]})
    storms = pd.DataFrame({"source": ["chirps"], "unit": [5], "T": [10], "P_mm": [100.0]})
    runs = ex.factorial(["a", "b"], [10], [0.20], ["II"], ["chirps"])
    t = ex.run_all(hist, storms, runs, load_arc_table())
    a = t[t.period == "a"].iloc[0]
    expected = (2 * runoff_mm(100.0, 77, 0.20) + runoff_mm(100.0, 92, 0.20)) / 3
    assert a.Q_mm == pytest.approx(float(expected))
    assert a.area_m2 == 2700.0 and a.V_m3 == pytest.approx(float(expected) / 1000 * 2700)
    b = t[t.period == "b"].iloc[0]
    assert b.Q_mm == pytest.approx(float(runoff_mm(100.0, 77, 0.20)))
    assert t.run_id.nunique() == 2
