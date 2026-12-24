"""FS-014 tests: HAND on small synthetic grids with known answers."""

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

from floodsource import hand, terrain
from floodsource.terrain import NODATA

E, S, W, N, SE = 2, 8, 32, 128, 4  # Whitebox D8 codes


def test_v_valley_hand_equals_side_height(tmp_path):
    """Valley down the middle column. With Whitebox's own D8 pointer, each side cell drains
    straight across to the channel, so HAND = 2 m per cell from the channel."""
    rows, cols = 21, 21
    r, c = np.mgrid[0:rows, 0:cols]
    dem = (100.0 + 2.0 * np.abs(c - 10) + 0.5 * (rows - 1 - r)).astype("float32")
    prof = dict(driver="GTiff", width=cols, height=rows, count=1, dtype="float32",
                crs="EPSG:32632", transform=from_origin(400000, 520000, 30, 30), nodata=NODATA)
    with rasterio.open(tmp_path / "d.tif", "w", **prof) as dst:
        dst.write(dem, 1)
    pointer = rasterio.open(terrain.d8_pointer(tmp_path / "d.tif", tmp_path / "p.tif")).read(1)
    h = hand.hand_from_pointer(dem, pointer, c == 10)
    np.testing.assert_allclose(h[1:-1, 1:-1], (2.0 * np.abs(c - 10))[1:-1, 1:-1], atol=1e-4)


def test_hand_follows_path_to_first_drainage():
    """Hand-made 1 x 5 strip draining east: heights 9, 7, 6, 4(stream), 1(stream).
    HAND is measured to the FIRST drainage cell reached (4 m), not the lowest one."""
    dem = np.array([[9.0, 7.0, 6.0, 4.0, 1.0]], dtype="float32")
    pointer = np.array([[E, E, E, E, 0]])
    drainage = np.array([[False, False, False, True, True]])
    np.testing.assert_allclose(hand.hand_from_pointer(dem, pointer, drainage), [[5.0, 3.0, 2.0, 0.0, 0.0]])


def test_edge_cell_without_direction_drains_into_lowest_touching_water():
    """Coast rule: the land cell at (1,1) has no D8 direction (0) but touches water cells of
    height 0.5 and 0.2; it drains into the lower one, so HAND = 2.2 - 0.2 = 2.0.
    The cell to its west drains into it, so HAND = 3.2 - 0.2 = 3.0."""
    dem = np.array([[NODATA, NODATA, 0.5],
                    [3.2, 2.2, 0.2],
                    [NODATA, NODATA, NODATA]], dtype="float32")
    pointer = np.array([[0, 0, 0], [E, 0, 0], [0, 0, 0]])
    drainage = np.array([[False, False, True], [False, False, True], [False, False, False]])
    h = hand.hand_from_pointer(dem, pointer, drainage)
    assert h[1, 1] == pytest.approx(2.0)
    assert h[1, 0] == pytest.approx(3.0)
    assert h[0, 0] == NODATA  # no height: stays no-data


def test_cell_that_never_reaches_drainage_is_nodata():
    """An inland outlet with no drainage nearby gets no HAND (we do not guess)."""
    dem = np.array([[5.0, 4.0, 3.0]], dtype="float32")
    pointer = np.array([[E, E, 0]])
    drainage = np.zeros((1, 3), dtype=bool)
    assert (hand.hand_from_pointer(dem, pointer, drainage) == NODATA).all()


def test_long_path_converges():
    """A 1 x 300 strip draining east to one stream cell: pointer jumping must still reach it."""
    n = 300
    dem = np.arange(n, 0, -1, dtype="float32").reshape(1, n)  # 300 ... 1
    pointer = np.full((1, n), E)
    pointer[0, -1] = 0
    drainage = np.zeros((1, n), dtype=bool)
    drainage[0, -1] = True
    np.testing.assert_allclose(hand.hand_from_pointer(dem, pointer, drainage)[0], np.arange(n - 1, -1, -1))


def test_drainage_inputs_adds_water():
    """A masked water cell gets its raw height back and counts as drainage."""
    cond = np.array([[5.0, 3.0, NODATA]], dtype="float32")
    raw = np.array([[5.0, 3.0, 0.4]], dtype="float32")
    streams = np.zeros((1, 3), dtype="uint8")
    water = np.array([[False, False, True]])
    dem, drain = hand.drainage_inputs(cond, raw, streams, water)
    assert dem[0, 2] == pytest.approx(0.4)
    assert drain.tolist() == [[False, False, True]]
