"""FS-034 tests: Gumbel frequency factors and quantiles, hand-calculated."""

import math

import numpy as np
import pandas as pd
import pytest

from floodsource import rainfall_freq as rf


def test_frequency_factor_known_values():
    """K_5 = −0.7797 × (0.5772 + ln ln 1.25) = −0.7797 × (0.5772 − 1.4999) = 0.7195.
    K_100 = −0.7797 × (0.5772 − 4.6001) = 3.1367. K_2 = −0.7797 × (0.5772 − 0.3665) = −0.1643."""
    assert rf.frequency_factor(5) == pytest.approx(0.7195, abs=1e-3)
    assert rf.frequency_factor(100) == pytest.approx(3.1367, abs=1e-3)
    assert rf.frequency_factor(2) == pytest.approx(-0.1643, abs=1e-3)


def test_gumbel_quantile_worked_example():
    """Maxima 50, 60, 70, 80, 90 mm: mean 70, sd (n−1) = √250 = 15.811.
    K_10 = −0.7797 × (0.5772 + ln(ln(10/9))) = −0.7797 × (0.5772 − 2.2504) = 1.3046.
    x_10 = 70 + 1.3046 × 15.811 = 90.63 mm."""
    assert rf.gumbel_quantile([50, 60, 70, 80, 90], 10) == pytest.approx(90.63, abs=0.02)


def test_return_period_must_exceed_one():
    with pytest.raises(ValueError):
        rf.frequency_factor(1)


def test_annual_maxima_per_calendar_year():
    idx = pd.date_range("2001-01-01", "2002-12-31", freq="D")
    df = pd.DataFrame({"unit_7": np.zeros(len(idx))}, index=idx.strftime("%Y-%m-%d"))
    df.loc["2001-06-15", "unit_7"] = 120.0
    df.loc["2002-09-01", "unit_7"] = 80.0
    ams = rf.annual_maxima(df)
    assert ams.loc[2001, "unit_7"] == 120.0 and ams.loc[2002, "unit_7"] == 80.0


def test_annual_maxima_rejects_incomplete_year():
    idx = pd.date_range("2001-01-01", "2001-12-30", freq="D")
    with pytest.raises(ValueError):
        rf.annual_maxima(pd.DataFrame({"unit_1": 1.0}, index=idx.strftime("%Y-%m-%d")))


def test_design_storms_table_shape():
    idx = pd.date_range("2001-01-01", "2003-12-31", freq="D")
    rng = np.random.default_rng(1)
    df = pd.DataFrame({"unit_0": rng.gamma(1, 5, len(idx)), "unit_20": rng.gamma(1, 5, len(idx))},
                      index=idx.strftime("%Y-%m-%d"))
    t = rf.design_storms(df, [2, 10, 25])
    assert len(t) == 6 and set(t.unit) == {0, 20} and (t.n_years == 3).all()
    g = t[t.unit == 0].set_index("T").P_mm
    assert g[2] < g[10] < g[25]
    assert math.isfinite(g[25])
