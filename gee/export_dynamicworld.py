"""Export Dynamic World dry-season land cover for both periods (FS-020).

For each window in configs (2016/17 and 2025/26 dry seasons):
  1. Take all Dynamic World V1 images over the study box in the window (end date included).
  2. Merge images from the same day into one ("daily mosaic"), so that places where two
     Sentinel-2 tiles overlap are not counted twice.
  3. label  = the most common class per 10 m pixel over the daily mosaics (mode).
     count  = number of days with a valid (cloud-free) label per 10 m pixel.
  4. Aggregate to the 30 m DEM grid: label by majority (mode) of the 10 m pixels,
     count by the mean of the 10 m pixels (rounded).
Writes data/raw/dynamicworld/dw_<period>_label.tif and dw_<period>_count.tif, SOURCE.json and
a receipt. The grid is checked against the DEM grid after download.

Dynamic World classes: 0 water, 1 trees, 2 grass, 3 flooded_vegetation, 4 crops,
5 shrub_and_scrub, 6 built, 7 bare, 8 snow_and_ice. 255 = no valid observation.

Run:  python gee/export_dynamicworld.py --config configs/mbo.yaml
"""

from __future__ import annotations

import argparse
import json
from datetime import date, timedelta
from pathlib import Path

import ee
import rasterio

from floodsource.config import load_config
from floodsource.gee_utils import download_image, gee_project
from floodsource.receipts import sha256_file, write_receipt

ASSET = "GOOGLE/DYNAMICWORLD/V1"
CLASSES = ["water", "trees", "grass", "flooded_vegetation", "crops", "shrub_and_scrub", "built", "bare", "snow_and_ice"]
OUT_DIR = Path("data/raw/dynamicworld")


def period_name(window) -> str:
    """'2016-11-01'..'2017-03-31' -> '2016_17'."""
    return f"{window[0][:4]}_{window[1][2:4]}"


def daily_mosaics(region, start: str, end_inclusive: str):
    end = (date.fromisoformat(end_inclusive) + timedelta(days=1)).isoformat()
    col = ee.ImageCollection(ASSET).filterBounds(region).filterDate(start, end).select("label")
    days = col.aggregate_array("system:time_start").map(
        lambda t: ee.Date(t).format("YYYY-MM-dd")).distinct()

    def mosaic(d):
        d = ee.Date.parse("YYYY-MM-dd", d)
        return col.filterDate(d, d.advance(1, "day")).mosaic().set("system:time_start", d.millis())

    return col, ee.ImageCollection(days.map(mosaic)), days


def composites(region, window, crs: str):
    col, daily, days = daily_mosaics(region, window[0], window[1])
    p10 = ee.Projection(crs).atScale(10)
    label = daily.reduce(ee.Reducer.mode()).setDefaultProjection(p10)
    count = daily.count().setDefaultProjection(p10)
    label30 = label.reduceResolution(ee.Reducer.mode(), maxPixels=64).reproject(crs=crs, scale=30)
    count30 = count.reduceResolution(ee.Reducer.mean(), maxPixels=64).reproject(crs=crs, scale=30)
    return label30.unmask(255).toByte(), count30.round().unmask(0).toUint16(), col.size(), days.size()


def check_grid(path: Path, dem_path: Path) -> None:
    with rasterio.open(path) as a, rasterio.open(dem_path) as b:
        if (a.crs, a.transform, a.shape) != (b.crs, b.transform, b.shape):
            raise RuntimeError(f"{path} is not on the DEM grid: {a.transform} {a.shape} vs {b.transform} {b.shape}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Export Dynamic World dry-season composites")
    ap.add_argument("--config", default="configs/mbo.yaml")
    args = ap.parse_args()
    cfg = load_config(args.config)
    ee.Initialize(project=gee_project())
    region = ee.Geometry.Rectangle(list(cfg.site.bbox))
    dem_path = Path("data/raw/dem") / f"{cfg.terrain.dem}.tif"

    files, periods = {}, {}
    for window in (cfg.landcover.baseline_window, cfg.landcover.recent_window):
        window = [str(d) for d in window]  # config gives dates; ISO text 'YYYY-MM-DD'
        name = period_name(window)
        label, count, n_images, n_days = composites(region, window, cfg.site.crs)
        lp = download_image(label, cfg.site.bbox, cfg.site.crs, 30.0, OUT_DIR / f"dw_{name}_label.tif", nodata=255)
        cp = download_image(count, cfg.site.bbox, cfg.site.crs, 30.0, OUT_DIR / f"dw_{name}_count.tif")
        for p in (lp, cp):
            check_grid(p, dem_path)
            files[p.name] = sha256_file(p)
        periods[name] = {"window": list(window), "images": n_images.getInfo(), "distinct_days": n_days.getInfo()}

    source = {
        "dataset": "Dynamic World V1 (Brown et al. 2022)", "gee_asset": ASSET, "band": "label",
        "classes": dict(enumerate(CLASSES)), "nodata": 255,
        "method": "daily mosaics; per-pixel mode over days at 10 m; 30 m by majority (label) and mean (count)",
        "periods": periods, "bbox_lonlat": list(cfg.site.bbox), "crs": cfg.site.crs, "scale_m": 30.0,
        "export_script": "gee/export_dynamicworld.py", "access_date": date.today().isoformat(), "files": files,
    }
    (OUT_DIR / "SOURCE.json").write_text(json.dumps(source, indent=2) + "\n")
    write_receipt("export_dynamicworld", receipts_dir=Path(cfg.outputs.root) / "receipts", config_path=args.config,
                  outputs=sorted(OUT_DIR.glob("dw_*.tif")), parameters={"asset": ASSET, "periods": periods})
    print(json.dumps(periods, indent=2))


if __name__ == "__main__":
    main()
