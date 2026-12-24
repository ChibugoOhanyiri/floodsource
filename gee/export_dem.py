"""FS-010: download the DEMs for the study box from Earth Engine.

Writes to data/raw/dem/ (git-ignored):
- copernicus_glo30.tif      Copernicus GLO-30 heights (release 2024_1, D-015), bilinear resampling
- copernicus_glo30_wbm.tif  its water-body mask (0 land, 1 ocean, 2 lake, 3 river), nearest neighbour
- srtm_1arcsec.tif          SRTM heights, only for comparison with the owner's paper (FS-012)
plus SOURCE.json and a receipt in outputs/receipts/export_dem.json.

All rasters: the config CRS (EPSG:32632), 30 m, same box, so they line up cell for cell.

Run:  python gee/export_dem.py --config configs/mbo.yaml
"""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

import ee
import numpy as np
import rasterio

from floodsource.config import load_config
from floodsource.gee_utils import download_image, gee_project
from floodsource.receipts import sha256_file, write_receipt

NODATA = -9999.0
SCALE_M = 30.0

# Config name -> (Earth Engine asset, band, is it an ImageCollection?)
DEM_ASSETS = {
    "copernicus_glo30": ("COPERNICUS/DEM/GLO30_2024_1", "DEM", True),
    "srtm_1arcsec": ("USGS/SRTMGL1_003", "elevation", False),
}


def dem_image(name: str, bounds):
    """Return (ee.Image, asset id) for a DEM named in the config."""
    if name not in DEM_ASSETS:
        raise ValueError(f"Unknown DEM {name!r}; known: {sorted(DEM_ASSETS)}")
    asset, band, is_collection = DEM_ASSETS[name]
    if is_collection:
        coll = ee.ImageCollection(asset).filterBounds(ee.Geometry.Rectangle(list(bounds))).select(band)
        # A mosaic loses the native grid; restore it so bilinear resampling works (bug found in FS-010).
        img = coll.mosaic().setDefaultProjection(coll.first().projection())
    else:
        img = ee.Image(asset).select(band)
    return img, asset


def check_not_flat(path: Path, nodata: float = NODATA) -> None:
    """Stop if a downloaded DEM has one value everywhere (e.g. all zeros), which means a failed export."""
    with rasterio.open(path) as r:
        a = r.read(1)
    valid = a[a != nodata]
    if valid.size == 0 or float(np.ptp(valid)) == 0.0:
        raise RuntimeError(f"{path} is flat or empty: the export went wrong")


def main() -> None:
    ap = argparse.ArgumentParser(description="FS-010: export DEMs")
    ap.add_argument("--config", default="configs/mbo.yaml")
    args = ap.parse_args()
    cfg = load_config(args.config)
    bounds, crs = cfg.site.bbox, cfg.site.crs
    out_dir = Path("data/raw/dem")
    ee.Initialize(project=gee_project())

    outputs, assets = [], {}
    names = [cfg.terrain.dem] + ([cfg.terrain.comparison_dem] if cfg.terrain.comparison_dem else [])
    for name in names:
        img, asset = dem_image(name, bounds)
        img = img.resample("bilinear").toFloat().unmask(NODATA)
        outputs.append(download_image(img, bounds, crs, SCALE_M, out_dir / f"{name}.tif", nodata=NODATA))
        check_not_flat(outputs[-1])
        assets[name] = asset
        if name == "copernicus_glo30":
            wbm = ee.ImageCollection(DEM_ASSETS[name][0]).filterBounds(ee.Geometry.Rectangle(list(bounds))).select("WBM").mosaic()
            # 0 means land in WBM, so no-data must be a different value (255).
            wbm = wbm.unmask(255).toByte()
            outputs.append(download_image(wbm, bounds, crs, SCALE_M, out_dir / f"{name}_wbm.tif", nodata=255))

    source = {
        "datasets": assets,
        "bands": {"copernicus_glo30": "DEM (+ WBM water-body mask)", "srtm_1arcsec": "elevation"},
        "bbox_lonlat": list(bounds),
        "crs": crs,
        "scale_m": SCALE_M,
        "resampling": "bilinear for heights, nearest neighbour for the water mask (Earth Engine default)",
        "nodata": NODATA,
        "vertical_datum": "Copernicus: EGM2008 geoid; SRTM: EGM96 geoid",
        "attribution": "Copernicus DEM: check required notice on the Earth Engine catalogue page before publishing maps",
        "export_script": "gee/export_dem.py",
        "access_date": date.today().isoformat(),
        "files": {p.name: sha256_file(p) for p in outputs},
    }
    (out_dir / "SOURCE.json").write_text(json.dumps(source, indent=2) + "\n")
    write_receipt(
        "export_dem",
        receipts_dir=Path(cfg.outputs.root) / "receipts",
        config_path=args.config,
        outputs=outputs,
        parameters={"assets": assets, "scale_m": SCALE_M, "bbox": list(bounds), "crs": crs},
    )
    print(json.dumps(source["files"], indent=2))


if __name__ == "__main__":
    main()
