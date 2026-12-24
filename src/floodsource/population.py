"""Put population counts on another grid without creating or losing people (FS-041).

A count per pixel cannot simply be resampled: copying a 92 m pixel's count into nine 30 m cells
would multiply the people by about nine. Instead: people per m² (count / pixel area), resampled
by nearest neighbour, times the new cell area.
"""

from __future__ import annotations

import math

import numpy as np
from rasterio.warp import Resampling, reproject

EARTH_R = 6371008.8  # mean Earth radius, m


def pixel_area_m2(transform, height: int) -> np.ndarray:
    """Area of each row of a lon/lat grid on a sphere (m²), shape (height, 1)."""
    top = transform.f + transform.e * np.arange(height)
    bottom = top + transform.e
    dlon = math.radians(abs(transform.a))
    band = np.abs(np.sin(np.radians(top)) - np.sin(np.radians(bottom)))
    return (EARTH_R**2 * dlon * band).reshape(-1, 1)


def population_to_grid(native: np.ndarray, native_transform, native_crs, dst_profile, nodata) -> np.ndarray:
    """People per native pixel -> people per destination cell, keeping totals (density x cell area)."""
    valid = (native != nodata) & np.isfinite(native)
    density = np.where(valid, native / pixel_area_m2(native_transform, native.shape[0]), np.nan).astype("float64")
    dst = np.full((dst_profile["height"], dst_profile["width"]), np.nan)
    reproject(density, dst, src_transform=native_transform, src_crs=native_crs, src_nodata=np.nan,
              dst_transform=dst_profile["transform"], dst_crs=dst_profile["crs"], dst_nodata=np.nan,
              resampling=Resampling.nearest)
    cell = abs(dst_profile["transform"].a * dst_profile["transform"].e)
    return np.where(np.isfinite(dst), dst * cell, 0.0).astype("float32")
