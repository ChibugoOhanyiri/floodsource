"""FS-011 tests on synthetic DEMs where the right answer is known."""

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

from floodsource import terrain

CELL = 30.0


def _write(path, arr, nodata=terrain.NODATA, dtype="float32"):
    prof = dict(driver="GTiff", width=arr.shape[1], height=arr.shape[0], count=1, dtype=dtype,
                crs="EPSG:32632", transform=from_origin(400000, 520000, CELL, CELL), nodata=nodata)
    with rasterio.open(path, "w", **prof) as dst:
        dst.write(arr.astype(dtype), 1)
    return path


def _read(path):
    with rasterio.open(path) as r:
        return r.read(1)


def v_valley(rows=21, cols=21):
    """A valley along the middle column, sloping down to the bottom row. Every cell drains to the bottom-middle cell."""
    r, c = np.mgrid[0:rows, 0:cols]
    centre = cols // 2
    return 100.0 + 2.0 * np.abs(c - centre) + 0.5 * (rows - 1 - r)


def test_threshold_cells_textbook():
    # 1 km² = 1,000,000 m²; one 30 m cell = 900 m²; 1e6 / 900 = 1111.1 -> 1112 cells
    assert terrain.threshold_cells(1.0, 30.0) == 1112
    assert terrain.threshold_cells(0.5, 30.0) == 556


@pytest.mark.parametrize("method", ["breach_least_cost", "fill"])
def test_v_valley_accumulation_and_streams(tmp_path, method):
    dem = v_valley()
    rows, cols = dem.shape
    p = _write(tmp_path / "dem.tif", dem)
    cond = terrain.condition_dem(p, tmp_path / "cond.tif", method)
    pntr = terrain.d8_pointer(cond, tmp_path / "pntr.tif")
    acc = _read(terrain.flow_accumulation(pntr, tmp_path / "acc.tif"))

    # The outlet (bottom-middle) collects every cell in the grid.
    assert acc[rows - 1, cols // 2] == pytest.approx(rows * cols)
    assert np.unravel_index(np.argmax(acc), acc.shape) == (rows - 1, cols // 2)

    # With a threshold of 20 cells, streams lie only on the middle column.
    streams = _read(terrain.extract_streams(tmp_path / "acc.tif", tmp_path / "s.tif", 20))
    stream_cols = set(np.nonzero(streams > 0)[1])
    assert stream_cols == {cols // 2}

    order = _read(terrain.strahler_order(pntr, tmp_path / "s.tif", tmp_path / "o.tif"))
    channel = order[:, cols // 2]  # the whole channel, outlet included
    assert set(np.unique(channel)) == {1}  # one channel, no tributaries -> order 1 (outlet corrected)


def test_strahler_at_a_junction(tmp_path):
    """Hand-drawn flow directions: two branches meet at the centre, then flow south.

    WhiteboxTools D8 codes: 2 = east, 4 = south-east, 8 = south, 16 = south-west, 32 = west, 0 = outlet.
    Branch A: (0,0) -> (1,1) -> (2,2). Branch B: (0,4) -> (1,3) -> (2,2). Trunk: (2,2) -> (3,2) -> (4,2) -> (5,2).
    Expected Strahler order: branches 1, trunk 2.
    """
    pntr = np.zeros((7, 5), dtype="int16")
    pntr[0, 0] = pntr[1, 1] = 4
    pntr[0, 4] = pntr[1, 3] = 16
    pntr[2, 2] = pntr[3, 2] = pntr[4, 2] = pntr[5, 2] = 8
    streams = np.zeros_like(pntr)
    for rc in [(0, 0), (1, 1), (0, 4), (1, 3), (2, 2), (3, 2), (4, 2), (5, 2), (6, 2)]:
        streams[rc] = 1
    p = _write(tmp_path / "p.tif", pntr, nodata=-32768, dtype="int16")
    s = _write(tmp_path / "s.tif", streams, nodata=0, dtype="int16")
    order = _read(terrain.strahler_order(p, s, tmp_path / "o.tif"))
    assert order[0, 0] == order[1, 1] == order[0, 4] == order[1, 3] == 1
    assert order[2, 2] == order[3, 2] == order[4, 2] == order[5, 2] == 2
    assert order[6, 2] == 2  # the last cell is corrected (WhiteboxTools alone reports 3)


def test_fix_terminal_orders_rules():
    """Last-cell rule: two equal inflows -> +1; unequal inflows -> keep the higher; none -> 1."""
    pntr = np.zeros((3, 3), dtype="int16")
    pntr[0, 0] = 4  # (0,0) -> (1,1) south-east
    pntr[0, 2] = 16  # (0,2) -> (1,1) south-west
    order = np.zeros((3, 3), dtype="int16")
    order[0, 0], order[0, 2], order[1, 1] = 2, 2, 9  # (1,1) is a last cell with a wrong label
    order[2, 0] = 5  # an isolated one-cell stream
    fixed, changed = terrain.fix_terminal_orders(pntr, order)
    assert fixed[1, 1] == 3 and fixed[2, 0] == 1 and changed == 2
    order[0, 2] = 1  # unequal inflows 2 and 1 -> stays 2
    assert terrain.fix_terminal_orders(pntr, order)[0][1, 1] == 2


def test_links_at_a_junction(tmp_path):
    """Same hand-drawn junction: three links (two branches + trunk); branches order 1, trunk order 2."""
    pntr = np.zeros((7, 5), dtype="int16")
    pntr[0, 0] = pntr[1, 1] = 4
    pntr[0, 4] = pntr[1, 3] = 16
    pntr[2, 2] = pntr[3, 2] = pntr[4, 2] = pntr[5, 2] = 8
    streams = np.zeros_like(pntr)
    for rc in [(0, 0), (1, 1), (0, 4), (1, 3), (2, 2), (3, 2), (4, 2), (5, 2), (6, 2)]:
        streams[rc] = 1
    p = _write(tmp_path / "p.tif", pntr, nodata=-32768, dtype="int16")
    s = _write(tmp_path / "s.tif", streams, nodata=0, dtype="int16")
    links = _read(terrain.stream_links(p, s, tmp_path / "l.tif"))
    order = _read(terrain.strahler_order(p, s, tmp_path / "o.tif"))
    assert len(np.unique(links[links > 0])) == 3
    assert terrain.links_by_order(links, order) == {1: 2, 2: 1}
    # Only keep the left half of the grid: the left branch is inside, the trunk (column 2) is not
    keep = np.zeros(links.shape, dtype=bool)
    keep[:, :2] = True
    assert terrain.links_by_order(links, order, keep) == {1: 1}


def test_mask_ocean(tmp_path):
    dem = np.full((3, 3), 5.0)
    wbm = np.array([[0, 0, 0], [0, 3, 0], [1, 1, 1]], dtype="uint8")
    d = _write(tmp_path / "d.tif", dem)
    w = _write(tmp_path / "w.tif", wbm, nodata=255, dtype="uint8")
    out = _read(terrain.mask_ocean(d, w, tmp_path / "land.tif"))
    assert (out[2] == terrain.NODATA).all()  # ocean row removed
    assert out[1, 1] == 5.0  # river cell (WBM 3) kept


def test_unknown_method(tmp_path):
    with pytest.raises(ValueError):
        terrain.condition_dem(tmp_path / "x.tif", tmp_path / "y.tif", "magic")
