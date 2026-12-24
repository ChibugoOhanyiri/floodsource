"""FS-030 tests: dual-group rule and nearest-neighbour regridding."""

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

from floodsource import soils


def test_undrained_rule_makes_dual_groups_d():
    codes = np.array([[1, 2, 3, 4, 11, 12, 13, 14, 255]], dtype="uint8")
    assert soils.apply_dual_rule(codes, "undrained").tolist() == [[1, 2, 3, 4, 4, 4, 4, 4, 255]]


def test_drained_rule_keeps_first_letter():
    codes = np.array([[11, 12, 13, 14, 3]], dtype="uint8")
    assert soils.apply_dual_rule(codes, "drained").tolist() == [[1, 2, 3, 4, 3]]


def test_unknown_rule_rejected():
    with pytest.raises(ValueError):
        soils.apply_dual_rule(np.array([[1]], dtype="uint8"), "sometimes")


def test_regrid_is_nearest_neighbour(tmp_path):
    """A 2 x 2 lon/lat raster with codes 3, 4, 13, 14 regridded onto a finer grid inside it:
    only the original codes may appear (no averaged values like 8.5)."""
    src = tmp_path / "src.tif"
    with rasterio.open(src, "w", driver="GTiff", width=2, height=2, count=1, dtype="uint8", nodata=255,
                       crs="EPSG:4326", transform=from_origin(8.0, 5.0, 0.5, 0.5)) as d:
        d.write(np.array([[3, 4], [13, 14]], dtype="uint8"), 1)
    prof = {"height": 20, "width": 20, "crs": "EPSG:4326", "transform": from_origin(8.0, 5.0, 0.05, 0.05)}
    out = soils.to_grid(src, (8.0, 4.0, 9.0, 5.0), prof, margin_deg=0)
    assert set(np.unique(out)) == {3, 4, 13, 14}
    assert out[0, 0] == 3 and out[0, 19] == 4 and out[19, 0] == 13 and out[19, 19] == 14


def test_fill_nearest_only_on_land():
    """Gap at (0,1) on land takes its nearest neighbour's code; the sea gap at (0,3) stays empty."""
    codes = np.array([[3, 255, 14, 255]], dtype="uint8")
    land = np.array([[True, True, True, False]])
    out, filled = soils.fill_nearest(codes, land)
    assert out[0, 1] in (3, 14) and out[0, 3] == 255
    assert filled.tolist() == [[False, True, False, False]]
