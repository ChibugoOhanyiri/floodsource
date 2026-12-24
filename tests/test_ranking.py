"""FS-040 tests: ranks, top-k frequency, factor sensitivity, land-cover effect, concentration."""

import pandas as pd
import pytest

from floodsource import ranking as rk


def _table():
    """3 units, 4 runs: two rainfall sources × two periods. Source 'b' swaps units 1 and 2."""
    rows = []
    rid = 0
    for period in ("p0", "p1"):
        for source in ("a", "b"):
            q = {1: 30.0, 2: 20.0, 3: 10.0} if source == "a" else {1: 20.0, 2: 30.0, 3: 10.0}
            for u, v in q.items():
                rows.append(dict(run_id=rid, unit=u, period=period, T=10, lam=0.2, arc="II", source=source,
                                 Q_mm=v + (1.0 if period == "p1" else 0.0), V_m3=v * 1000, area_km2=1.0))
            rid += 1
    return pd.DataFrame(rows)


def test_ranks_highest_is_one():
    r = rk.ranks(_table())
    assert r[(r.run_id == 0) & (r.unit == 1)]["rank"].item() == 1
    assert r[(r.run_id == 1) & (r.unit == 2)]["rank"].item() == 1


def test_top_k_frequency():
    f = rk.top_k_frequency(rk.ranks(_table()), ks=(1,))
    assert f.loc[1, "top1_share"] == 0.5 and f.loc[2, "top1_share"] == 0.5 and f.loc[3, "top1_share"] == 0.0


def test_factor_sensitivity_finds_the_rank_changing_factor():
    """Changing period keeps ranks (Spearman 1); changing source swaps two units (Spearman 0.5)."""
    s = rk.factor_sensitivity(rk.ranks(_table())).set_index("factor")
    assert s.loc["period", "spearman_min"] == pytest.approx(1.0)
    assert s.loc["source", "spearman_min"] == pytest.approx(0.5)


def test_land_cover_effect_is_recent_minus_baseline():
    e = rk.land_cover_effect(_table(), "p0", "p1")
    assert (e.dQ_mm == 1.0).all()
    row = e[(e.unit == 3) & (e.source == "a")].iloc[0]
    assert row.dQ_pct == pytest.approx(10.0)


def test_method_spread_over_source():
    s = rk.method_spread(_table(), "p1").set_index("unit")
    assert s.loc[1, "spread_mm"] == 10.0 and s.loc[3, "spread_mm"] == 0.0


def test_concentration_top1():
    c = rk.concentration(_table(), k=1)
    assert c.volume_share.iloc[0] == pytest.approx(30 / 60) and c.area_share.iloc[0] == pytest.approx(1 / 3)
