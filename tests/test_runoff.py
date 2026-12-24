"""FS-035 tests: SCS-CN runoff against TR-55 Table 2-1 and hand calculations."""

import numpy as np
import pandas as pd
import pytest

from floodsource import runoff as ro
from floodsource.cn import load_arc_table

IN = 25.4


@pytest.mark.parametrize("P_in, cn, q_in", [(5.0, 80, 2.89), (5.0, 70, 2.04), (2.0, 60, 0.06), (6.0, 98, 5.76)])
def test_tr55_table_2_1(P_in, cn, q_in):
    """TR-55 (1986) Table 2-1, p. 2-3: runoff depth (in) for rainfall P (in) and CN (λ = 0.20)."""
    assert ro.runoff_mm(P_in * IN, cn, 0.20) / IN == pytest.approx(q_in, abs=0.006)


def test_retention_lambda_020():
    """CN 80: S = 25400/80 − 254 = 63.5 mm (= 2.5 in)."""
    assert ro.retention_mm(80, 0.20) == pytest.approx(63.5)


def test_retention_lambda_005_power_law_in_inches():
    """CN 70: S₀.₂₀ = 1000/70 − 10 = 4.2857 in; S₀.₀₅ = 1.33 × 4.2857^1.15 = 7.0902 in = 180.09 mm.
    Doing the power law in mm instead would give a different (wrong) value."""
    assert ro.retention_mm(70, 0.05) == pytest.approx(1.33 * (1000 / 70 - 10) ** 1.15 * IN, rel=1e-9)
    assert ro.retention_mm(70, 0.05) == pytest.approx(180.09, abs=0.05)
    wrong = 1.33 * ro.retention_mm(70, 0.20) ** 1.15
    assert abs(wrong - ro.retention_mm(70, 0.05)) > 100


def test_lambda_conversion_matches_woodward_eq9():
    """Eq. 9: CN₀.₀₅ = 100 / (1.879 [100/CN₀.₂₀ − 1]^1.15 + 1). Same S either way."""
    cn20 = 70.0
    cn05 = 100 / (1.879 * (100 / cn20 - 1) ** 1.15 + 1)
    s_from_eq9 = (1000 / cn05 - 10) * IN
    assert ro.retention_mm(cn20, 0.05) == pytest.approx(s_from_eq9, rel=2e-3)


def test_no_runoff_when_rain_below_initial_abstraction():
    """CN 70, λ 0.20: S = 108.86 mm, Iₐ = 21.77 mm. P = 20 mm -> Q = 0; P = Iₐ exactly -> 0."""
    S = ro.retention_mm(70, 0.20)
    assert ro.runoff_mm(20.0, 70, 0.20) == 0.0
    assert ro.runoff_mm(0.20 * S, 70, 0.20) == 0.0


def test_hand_worked_example_mm():
    """P = 100 mm, CN 77, λ 0.20: S = 25400/77 − 254 = 75.870 mm, Iₐ = 15.174 mm,
    Q = (84.826)² / (84.826 + 75.870) = 44.777 mm. Volume over 1 km² = 44,777 m³."""
    q = ro.runoff_mm(100.0, 77, 0.20)
    assert q == pytest.approx(44.777, abs=0.01)
    assert ro.volume_m3(q, 1e6) == pytest.approx(44777, abs=10)


def test_unknown_lambda_rejected():
    with pytest.raises(ValueError):
        ro.retention_mm(70, 0.10)


def test_unit_runoff_is_area_weighted_per_pixel():
    """2 cells CN 77 and 1 cell CN 92, P = 100 mm, ARC II, λ 0.20:
    Q(77) = 44.777, Q(92) = (100 − 4.417)² / (100 − 4.417 + 22.087) = 77.646.
    Mean = (2 × 44.777 + 77.646) / 3 = 55.733 mm. This differs from Q at the mean CN (82)."""
    hist = pd.DataFrame({"cn": [77, 92], "cells": [2, 1]})
    r = ro.unit_runoff(hist, 100.0, 0.20, "II", load_arc_table(), 900.0)
    assert r["Q_mm"] == pytest.approx(55.733, abs=0.01)
    assert r["area_m2"] == 2700.0
    assert r["Q_mm"] != pytest.approx(float(ro.runoff_mm(100.0, 82, 0.20)), abs=0.1)


def test_unit_runoff_applies_arc_first():
    """ARC III turns CN 74 into 88 (NEH Table 10-1) before runoff."""
    hist = pd.DataFrame({"cn": [74], "cells": [1]})
    r = ro.unit_runoff(hist, 100.0, 0.20, "III", load_arc_table(), 900.0)
    assert r["cn_mean"] == 88.0
    assert r["Q_mm"] == pytest.approx(float(ro.runoff_mm(100.0, 88, 0.20)))
    assert np.isfinite(r["V_m3"])
