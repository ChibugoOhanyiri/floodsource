"""FS-050 tests for the map helpers (the maps themselves are checked by eye)."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from floodsource import maps  # noqa: E402


def test_hillshade_flat_ground_is_uniform_and_keeps_gaps():
    """Flat ground lit from 45° up gives sin(45°) ≈ 0.707 everywhere; no-data stays no-data."""
    dem = np.full((5, 5), 3.0)
    dem[0, 0] = np.nan
    hs = maps.hillshade(dem, 30.0)
    assert np.isnan(hs[0, 0])
    assert np.allclose(hs[1:, 1:], np.sin(np.radians(45)))


def test_scale_bar_is_two_km_long():
    fig, ax = plt.subplots()
    maps.furniture(ax, (0, 20_000, 0, 20_000), bar_km=2)
    x = ax.lines[0].get_xdata()
    assert x[1] - x[0] == 2000
    plt.close(fig)


def test_every_credit_key_has_text():
    assert all(len(v) > 20 for v in maps.CREDITS.values())
