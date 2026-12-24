"""FS-013 tests: D8 stepping, basin outlets and watershed labels on hand-drawn grids."""

import numpy as np
import rasterio
from rasterio.transform import from_origin

from floodsource import catchments


def _junction():
    """Two order-1 branches join at (2,2); the order-2 trunk flows south to (6,2), an outlet."""
    pntr = np.zeros((7, 5), dtype="int16")
    pntr[0, 0] = pntr[1, 1] = 4
    pntr[0, 4] = pntr[1, 3] = 16
    pntr[2, 2] = pntr[3, 2] = pntr[4, 2] = pntr[5, 2] = 8
    order = np.zeros_like(pntr)
    for rc in [(0, 0), (1, 1), (0, 4), (1, 3)]:
        order[rc] = 1
    for rc in [(2, 2), (3, 2), (4, 2), (5, 2), (6, 2)]:
        order[rc] = 2
    return pntr, order


def test_downstream_steps():
    pntr, _ = _junction()
    assert catchments.downstream(pntr, 0, 0) == (1, 1)  # south-east
    assert catchments.downstream(pntr, 0, 4) == (1, 3)  # south-west
    assert catchments.downstream(pntr, 5, 2) == (6, 2)  # south
    assert catchments.downstream(pntr, 6, 2) is None  # outlet
    edge = np.array([[128]], dtype="int16")  # points north, off the grid
    assert catchments.downstream(edge, 0, 0) is None


def test_basin_outlets():
    pntr, order = _junction()
    assert catchments.basin_outlets(pntr, order, 2) == [(6, 2)]
    assert sorted(catchments.basin_outlets(pntr, order, 1)) == [(1, 1), (1, 3)]  # each branch ends at the junction


def test_label_watersheds(tmp_path):
    pntr, _ = _junction()
    p = tmp_path / "p.tif"
    prof = dict(driver="GTiff", width=5, height=7, count=1, dtype="int16", crs="EPSG:32632",
                transform=from_origin(400000, 520000, 30, 30), nodata=-32768)
    with rasterio.open(p, "w", **prof) as dst:
        dst.write(pntr, 1)
    lab = catchments.label_watersheds(p, [(1, 1), (1, 3)], tmp_path / "w.tif")
    assert lab[0, 0] == 1 and lab[1, 1] == 1  # left branch drains to point 1
    assert lab[0, 4] == 2 and lab[1, 3] == 2  # right branch drains to point 2
    assert lab[6, 2] == 0  # the trunk is below both points
