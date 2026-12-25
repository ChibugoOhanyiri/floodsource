"""FS-051 tests: bounding boxes and the 'every href resolves' check."""

from pathlib import Path

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

from floodsource import stac_out

CATALOG = Path("outputs/stac/catalog.json")


def _raster(path):
    """10 × 10 cells of 30 m at UTM 32N easting 400000, northing 520000 (about 8.1° E, 4.7° N)."""
    prof = {"driver": "GTiff", "width": 10, "height": 10, "count": 1, "dtype": "uint8", "crs": "EPSG:32632",
            "transform": from_origin(400000, 520000, 30, 30)}
    with rasterio.open(path, "w", **prof) as r:
        r.write(np.ones((10, 10), "uint8"), 1)


def test_bbox_is_lon_lat_near_mbo(tmp_path):
    _raster(tmp_path / "a.tif")
    w, s, e, n = stac_out.bbox_wgs84(tmp_path / "a.tif")
    assert 8.0 < w < e < 8.2 and 4.6 < s < n < 4.8


def test_cog_and_item_hrefs_resolve(tmp_path):
    _raster(tmp_path / "a.tif")
    stac_out.to_cog(tmp_path / "a.tif", tmp_path / "cog" / "a.tif")
    item = stac_out.raster_item(tmp_path / "cog" / "a.tif", "a", "A", "test", "2020-01-01", "2020-12-31", "flag")
    assert Path(item.assets["data"].href).exists()
    assert item.properties["proj:epsg"] == 32632 if "proj:epsg" in item.properties else item.properties["proj:code"] == "EPSG:32632"


@pytest.mark.skipif(not CATALOG.exists(), reason="catalogue not built (run python -m floodsource.stac_out)")
def test_published_catalogue_has_no_broken_hrefs():
    assert stac_out.broken_hrefs(CATALOG) == []
