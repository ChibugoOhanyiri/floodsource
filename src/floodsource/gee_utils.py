"""Small helpers for Earth Engine downloads.

- `gee_project()` finds the Earth Engine Cloud project (GEE_PROJECT or the git-ignored .env, D-016).
- `download_image()` downloads an ee.Image for a lon/lat box as a GeoTIFF and re-saves it
  with LZW compression, because Earth Engine uses a compression WhiteboxTools cannot read.
"""

from __future__ import annotations

import os
import urllib.request
from pathlib import Path

import rasterio


def gee_project(env_file: str | Path = ".env") -> str:
    """Return the Earth Engine project ID from GEE_PROJECT or GEE_PROJECT=<id> in `env_file`."""
    if os.environ.get("GEE_PROJECT"):
        return os.environ["GEE_PROJECT"]
    env = Path(env_file)
    if env.is_file():
        for line in env.read_text().splitlines():
            if line.startswith("GEE_PROJECT="):
                value = line.split("=", 1)[1].strip()
                if value:
                    return value
    raise RuntimeError("No Earth Engine project: set GEE_PROJECT or add GEE_PROJECT=<id> to .env")


def resave_lzw(src_path: str | Path, dst_path: str | Path, nodata: float | None = None) -> None:
    """Copy a single- or multi-band GeoTIFF with LZW compression, optionally setting no-data."""
    with rasterio.open(src_path) as src:
        data, profile = src.read(), src.profile
    profile.update(compress="lzw", driver="GTiff")
    if nodata is not None:
        profile.update(nodata=nodata)
    with rasterio.open(dst_path, "w", **profile) as dst:
        dst.write(data)


def download_image(image, bounds_lonlat, crs: str, scale_m: float, out: str | Path, nodata: float | None = None) -> Path:
    """Download `image` (an ee.Image) clipped to `bounds_lonlat` as an LZW GeoTIFF at `out`.

    The image is reprojected by Earth Engine to `crs` at `scale_m` metres. Earth Engine's
    direct download is limited in size (about 32 million cells), which is enough for one study area.
    """
    import ee  # imported here so the rest of the package works without Earth Engine

    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    region = ee.Geometry.Rectangle(list(bounds_lonlat))
    url = image.getDownloadURL({"region": region, "crs": crs, "scale": scale_m, "format": "GEO_TIFF"})
    raw = out.with_name(out.stem + "_ee_raw.tif")
    urllib.request.urlretrieve(url, raw)
    resave_lzw(raw, out, nodata)
    raw.unlink()
    return out
