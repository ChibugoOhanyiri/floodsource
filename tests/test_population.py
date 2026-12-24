"""FS-041 tests: pixel areas and people-preserving regridding."""

import math

import numpy as np
import pytest
from pyproj import Transformer
from rasterio.transform import from_origin

from floodsource.population import EARTH_R, pixel_area_m2, population_to_grid


def test_pixel_area_at_equator():
    """A 1 x 1 degree cell centred on the equator ≈ (π R / 180)² (spherical Earth), about 12,364 km²."""
    a = pixel_area_m2(from_origin(0, 0.5, 1, 1), 1)[0, 0]
    assert a == pytest.approx((math.pi * EARTH_R / 180) ** 2, rel=1e-4)


def test_pixel_area_shrinks_with_latitude():
    """Same 1-degree cell at 60° N is about half the equator one (cos 60° = 0.5)."""
    eq = pixel_area_m2(from_origin(0, 0.5, 1, 1), 1)[0, 0]
    north = pixel_area_m2(from_origin(0, 60.5, 1, 1), 1)[0, 0]
    assert north / eq == pytest.approx(0.5, rel=0.01)


def test_regridding_keeps_total_people():
    """1 person in each of 20 x 20 pixels (3 arc-seconds) near Mbo = 400 people. On a 30 m UTM
    grid covering the block with a margin, the total stays within 2% (edge effects only)."""
    native = np.ones((20, 20), dtype="float32")
    step = 1 / 1200
    nt = from_origin(8.2, 4.7, step, step)
    to_utm = Transformer.from_crs("EPSG:4326", "EPSG:32632", always_xy=True)
    x0, y1 = to_utm.transform(8.2, 4.7)
    x1, y0 = to_utm.transform(8.2 + 20 * step, 4.7 - 20 * step)
    left, top = math.floor(min(x0, x1) / 30) * 30 - 300, math.ceil(max(y0, y1) / 30) * 30 + 300
    w = int((max(x0, x1) - left) / 30) + 20
    h = int((top - min(y0, y1)) / 30) + 20
    prof = {"height": h, "width": w, "crs": "EPSG:32632", "transform": from_origin(left, top, 30, 30)}
    out = population_to_grid(native, nt, "EPSG:4326", prof, nodata=-99999)
    assert out.sum() == pytest.approx(400, rel=0.02)


def test_nodata_is_zero_people():
    native = np.array([[-99999.0, 5.0]], dtype="float32")
    nt = from_origin(8.2, 4.7, 1 / 1200, 1 / 1200)
    prof = {"height": 1, "width": 1, "crs": "EPSG:4326", "transform": from_origin(8.2, 4.7, 1 / 1200, 1 / 1200)}
    assert population_to_grid(native, nt, "EPSG:4326", prof, nodata=-99999).sum() == 0
