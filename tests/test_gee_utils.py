"""FS-010 tests for the Earth Engine helpers (no internet needed)."""

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

from floodsource.gee_utils import gee_project, resave_lzw


def test_gee_project_from_env_var(monkeypatch, tmp_path):
    monkeypatch.setenv("GEE_PROJECT", "my-project")
    assert gee_project(tmp_path / "none.env") == "my-project"


def test_gee_project_from_env_file(monkeypatch, tmp_path):
    monkeypatch.delenv("GEE_PROJECT", raising=False)
    f = tmp_path / ".env"
    f.write_text("OTHER=1\nGEE_PROJECT=from-file\n")
    assert gee_project(f) == "from-file"


def test_gee_project_missing(monkeypatch, tmp_path):
    monkeypatch.delenv("GEE_PROJECT", raising=False)
    with pytest.raises(RuntimeError, match="GEE_PROJECT"):
        gee_project(tmp_path / "none.env")


def test_resave_lzw_keeps_values_and_sets_nodata(tmp_path):
    src = tmp_path / "in.tif"
    data = np.array([[1.5, 2.0], [-9999.0, 4.0]], dtype="float32")
    profile = dict(driver="GTiff", width=2, height=2, count=1, dtype="float32",
                   crs="EPSG:32632", transform=from_origin(400000, 520000, 30, 30))
    with rasterio.open(src, "w", **profile) as dst:
        dst.write(data, 1)
    out = tmp_path / "out.tif"
    resave_lzw(src, out, nodata=-9999.0)
    with rasterio.open(out) as r:
        assert r.profile["compress"].lower() == "lzw"
        assert r.nodata == -9999.0
        assert r.crs.to_epsg() == 32632
        np.testing.assert_array_equal(r.read(1), data)
