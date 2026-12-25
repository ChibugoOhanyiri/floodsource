"""FS-052: data for the static web map in web/ (Leaflet page, no server needed).

Writes web/data/data.js (sub-catchments as WGS84 GeoJSON plus overlay corners, loaded with a
<script> tag so the page also works when opened straight from disk) with each sub-catchment's numbers across the 72 runs,
and two transparent PNG overlays (low-lying ground; curve-number change) reprojected to Web
Mercator (EPSG:3857) so Leaflet can stretch them over its basemap without misalignment.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from PIL import Image
from rasterio.warp import Resampling, calculate_default_transform, reproject, transform_bounds

from floodsource.config import load_config
from floodsource.receipts import write_receipt


def unit_table(outputs: Path, periods: list[str]) -> pd.DataFrame:
    """One row per sub-catchment: rank stats, runoff spread, CN by period, exposure zone counts."""
    t = outputs / "tables"
    ex = pd.read_csv(t / "experiments.csv")
    q = ex.groupby("unit").Q_mm.agg(q_min="min", q_median="median", q_max="max")
    freq = pd.read_csv(t / "ranking_frequency.csv").set_index("unit")
    cn = pd.read_csv(t / "cn_composite.csv").query("arc == 'II'").pivot(index="unit", columns="period", values="cn_mean")
    cn = cn[periods].set_axis(["cn_baseline", "cn_recent"], axis=1)
    morph = pd.read_csv(t / "morphometry.csv").set_index("basin_id")[["A_km2", "priority"]]
    exp = pd.read_csv(t / "exposure.csv")
    zone = exp.pivot(index="unit", columns="hand_threshold_m", values=["people", "buildings"])
    zone.columns = [f"{a}_zone_le_{b:g}m" for a, b in zone.columns]
    df = q.join(freq).join(cn).join(morph.rename(columns={"priority": "morph_priority"})).join(zone)
    return df.round(2)


def geojson(outputs: Path, table: pd.DataFrame) -> dict:
    u = gpd.read_file(outputs / "vectors" / "subcatchments.gpkg")[["basin_id", "geometry"]]
    u = u.merge(table, left_on="basin_id", right_index=True, how="left").to_crs("EPSG:4326")
    u["geometry"] = u.geometry.simplify(0.0001)  # about 10 m: keeps the file small
    return json.loads(u.to_json(na="null"))


def overlay_png(arr: np.ndarray, src_profile: dict, colours: dict, path: Path) -> list[list[float]]:
    """Reproject a small integer class raster to EPSG:3857 and write an RGBA PNG.
    colours maps class value -> (r, g, b, a); other values are transparent. Returns [[S, W], [N, E]]."""
    crs, (h, w) = src_profile["crs"], arr.shape
    left, bottom = src_profile["transform"] * (0, h)
    right, top = src_profile["transform"] * (w, 0)
    dst_t, dw, dh = calculate_default_transform(crs, "EPSG:3857", w, h, left, bottom, right, top)
    out = np.zeros((dh, dw), arr.dtype)
    reproject(arr, out, src_transform=src_profile["transform"], src_crs=crs, dst_transform=dst_t,
              dst_crs="EPSG:3857", resampling=Resampling.nearest, src_nodata=0, dst_nodata=0)
    rgba = np.zeros((dh, dw, 4), "uint8")
    for v, c in colours.items():
        rgba[out == v] = c
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgba, "RGBA").save(path, optimize=True)
    w3, s3 = dst_t * (0, dh)
    e3, n3 = dst_t * (dw, 0)
    west, south, east, north = transform_bounds("EPSG:3857", "EPSG:4326", w3, s3, e3, n3)
    return [[round(south, 6), round(west, 6)], [round(north, 6), round(east, 6)]]


def run(config_path, processed="data/processed", web="web") -> list[Path]:
    cfg = load_config(config_path)
    processed, outputs, data = Path(processed), Path(cfg.outputs.root), Path(web) / "data"
    data.mkdir(parents=True, exist_ok=True)
    periods = [cfg.landcover.baseline.name, cfg.landcover.recent.name]
    table = unit_table(outputs, periods)
    features = geojson(outputs, table)

    with rasterio.open(processed / "terrain/hand.tif") as r:
        hand, prof = r.read(1), r.profile
    with rasterio.open(processed / "terrain/analysis_area.tif") as r:
        inside = r.read(1) == 1
    ok = inside & (hand != -9999)
    low = np.where(ok & (hand <= 2), 1, np.where(ok & (hand <= 5), 2, 0)).astype("uint8")
    bounds = {"low_ground": overlay_png(low, prof, {1: (33, 113, 181, 200), 2: (158, 202, 225, 170)},
                                        data / "low_ground.png")}
    tags = [p.replace("-", "_") for p in periods]
    with rasterio.open(processed / f"cn/cn_{tags[0]}_arc2.tif") as a, \
            rasterio.open(processed / f"cn/cn_{tags[1]}_arc2.tif") as b:
        x, y = a.read(1).astype(int), b.read(1).astype(int)
    with rasterio.open(processed / "landcover/mask_final.tif") as r:
        masked = r.read(1) == 1
    d = np.where(inside & (x > 0) & (y > 0) & ~masked, y - x, 0)
    cls = np.select([d >= 5, d > 0, d <= -5, d < 0], [1, 2, 3, 4], 0).astype("uint8")
    bounds["cn_change"] = overlay_png(cls, prof, {1: (178, 24, 43, 220), 2: (244, 165, 130, 200),
                                                  3: (33, 102, 172, 220), 4: (146, 197, 222, 200)},
                                      data / "cn_change.png")
    js = data / "data.js"
    js.write_text("// Generated by floodsource.webmap: do not edit.\n"
                  f"window.FS_UNITS = {json.dumps(features)};\nwindow.FS_OVERLAYS = {json.dumps(bounds)};\n")
    paths = [js, data / "low_ground.png", data / "cn_change.png"]
    write_receipt("webmap", receipts_dir=outputs / "receipts", config_path=config_path,
                  inputs=[outputs / "tables/experiments.csv", outputs / "tables/exposure.csv"], outputs=paths,
                  parameters={"overlay_crs": "EPSG:3857", "simplify_deg": 0.0001})
    return paths


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="FS-052 web map data")
    ap.add_argument("--config", default="configs/mbo.yaml")
    for p in run(ap.parse_args().config):
        print(p, p.stat().st_size)
