"""FS-005: check that the study-area box captures every catchment draining into or through Mbo.

Steps
1. Read the Mbo LGA boundary (geoBoundaries ADM2, saved by the owner-approved FS-005 step).
2. Download a coarse Copernicus GLO-30 (2024_1) DEM around it from Earth Engine,
   with the ocean (water-body mask WBM = 1) set to no-data so flow stops at the coast.
3. With WhiteboxTools: fill depressions, D8 flow direction, then label every cell
   whose flow path reaches a Mbo cell ("drains into or through Mbo").
4. Propose a box = bounds of (Mbo + contributing land) + a margin, rounded outward.
5. Save a map preview, a JSON summary and a receipt.

This is a quick screening check at coarse resolution, not the final terrain analysis (FS-011).

Run:  python scripts/fs005_bbox_check.py --config configs/mbo.yaml
"""

from __future__ import annotations

import argparse
import json
import math
import os
import urllib.request
from pathlib import Path

import ee
import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from rasterio.features import rasterize
from shapely.geometry import box
import whitebox

from floodsource.config import load_config
from floodsource.receipts import write_receipt

DEM_ASSET = "COPERNICUS/DEM/GLO30_2024_1"  # D-015


def gee_project() -> str:
    """Earth Engine project from GEE_PROJECT or the git-ignored .env (D-016)."""
    if os.environ.get("GEE_PROJECT"):
        return os.environ["GEE_PROJECT"]
    env = Path(".env")
    if env.is_file():
        for line in env.read_text().splitlines():
            if line.startswith("GEE_PROJECT="):
                return line.split("=", 1)[1].strip()
    raise RuntimeError("Set GEE_PROJECT or add GEE_PROJECT=<id> to .env")


def download_dem(bounds, crs: str, scale_m: float, out: Path) -> None:
    """Download the GLO-30 DEM (ocean masked) for lon/lat `bounds` as a GeoTIFF."""
    region = ee.Geometry.Rectangle(list(bounds))
    coll = ee.ImageCollection(DEM_ASSET).filterBounds(region)
    dem = coll.select("DEM").mosaic()
    ocean = coll.select("WBM").mosaic().eq(1)
    dem = dem.updateMask(ocean.Not()).unmask(-9999).toFloat()
    url = dem.getDownloadURL({"region": region, "crs": crs, "scale": scale_m, "format": "GEO_TIFF"})
    raw = out.with_name(out.stem + "_ee.tif")
    urllib.request.urlretrieve(url, raw)
    # Earth Engine writes a compression WhiteboxTools cannot read; re-save with LZW
    # and mark -9999 (ocean) as no-data.
    with rasterio.open(raw) as src:
        data, prof = src.read(1), src.profile
    prof.update(compress="lzw", nodata=-9999)
    with rasterio.open(out, "w", **prof) as dst:
        dst.write(data, 1)


def round_out(b, step: float):
    """Round a (lon_min, lat_min, lon_max, lat_max) box outward to multiples of `step` degrees."""
    return (
        math.floor(b[0] / step) * step,
        math.floor(b[1] / step) * step,
        math.ceil(b[2] / step) * step,
        math.ceil(b[3] / step) * step,
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", default="configs/mbo.yaml")
    ap.add_argument("--boundary", default="data/raw/boundaries/mbo_geoboundaries_adm2.geojson")
    ap.add_argument("--search-margin-deg", type=float, default=0.3, help="area searched around Mbo")
    ap.add_argument("--box-margin-deg", type=float, default=0.02, help="margin added to the proposed box")
    ap.add_argument("--scale-m", type=float, default=90.0, help="coarse DEM cell size for this check")
    args = ap.parse_args()

    cfg = load_config(args.config)
    work = Path("data/interim/fs005")
    work.mkdir(parents=True, exist_ok=True)
    out_map = Path(cfg.outputs.root) / "maps" / "fs005_bbox_check.png"
    out_json = Path(cfg.outputs.root) / "tables" / "fs005_bbox_check.json"

    # 1. Boundary
    mbo = gpd.read_file(args.boundary).to_crs("EPSG:4326")
    mb = mbo.total_bounds
    m = args.search_margin_deg
    search = (mb[0] - m, mb[1] - m, mb[2] + m, mb[3] + m)

    # 2. DEM
    ee.Initialize(project=gee_project())
    dem_path = work / "dem_coarse.tif"
    download_dem(search, cfg.site.crs, args.scale_m, dem_path)

    # 3. Flow tracing
    wbt = whitebox.WhiteboxTools()
    wbt.set_verbose_mode(False)
    wd = str(work.resolve())
    filled, pntr, pour, shed = (f"{wd}/{n}.tif" for n in ("filled", "d8", "mbo_cells", "drains_to_mbo"))
    wbt.fill_depressions(str(dem_path.resolve()), filled)
    wbt.d8_pointer(filled, pntr)
    with rasterio.open(dem_path) as src:
        prof, transform, shape, crs = src.profile, src.transform, src.shape, src.crs
        dem = src.read(1)
    mbo_proj = mbo.to_crs(crs)
    cells = rasterize(mbo_proj.geometry, out_shape=shape, transform=transform, fill=0, default_value=1, dtype="int32")
    prof.update(dtype="int32", nodata=0)
    with rasterio.open(pour, "w", **prof) as dst:
        dst.write(cells, 1)
    wbt.watershed(pntr, pour, shed)
    with rasterio.open(shed) as src:
        drains = src.read(1)
    drains = (drains > 0) & (dem != -9999)
    outside = drains & (cells == 0)

    # Does the contributing land touch the edge of the searched area? Then search wider.
    touches_edge = bool(drains[0, :].any() or drains[-1, :].any() or drains[:, 0].any() or drains[:, -1].any())

    # 4. Proposed box from the cells that drain into/through Mbo
    rows, cols = np.nonzero(drains)
    xs, ys = rasterio.transform.xy(transform, rows, cols)
    pts = gpd.GeoSeries(gpd.points_from_xy(xs, ys), crs=crs).to_crs("EPSG:4326")
    tb = pts.total_bounds
    bm = args.box_margin_deg
    proposed = round_out((tb[0] - bm, tb[1] - bm, tb[2] + bm, tb[3] + bm), 0.01)
    proposed = tuple(round(v, 2) for v in proposed)

    cell_km2 = abs(transform.a * transform.e) / 1e6
    summary = {
        "mbo_bounds_lonlat": [round(v, 4) for v in mb],
        "mbo_area_km2_raster": round(float(cells.sum()) * cell_km2, 1),
        "contributing_area_outside_mbo_km2": round(float(outside.sum()) * cell_km2, 1),
        "total_area_draining_into_or_through_mbo_km2": round(float(drains.sum()) * cell_km2, 1),
        "contributing_land_touches_search_edge": touches_edge,
        "current_config_bbox": list(cfg.site.bbox),
        "proposed_bbox": list(proposed),
        "settings": {"dem": DEM_ASSET, "scale_m": args.scale_m, "search_margin_deg": m,
                     "box_margin_deg": bm, "conditioning": "fill_depressions (coarse check only)"},
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(summary, indent=2) + "\n")

    # 5. Map preview
    out_map.parent.mkdir(parents=True, exist_ok=True)
    left, bottom, right, top = rasterio.transform.array_bounds(*shape, transform)
    fig, ax = plt.subplots(figsize=(8, 8))
    shown = np.where(dem == -9999, np.nan, dem)
    im = ax.imshow(shown, extent=(left, right, bottom, top), cmap="terrain", vmin=0, vmax=np.nanpercentile(shown, 99))
    ax.imshow(np.where(outside, 1, np.nan), extent=(left, right, bottom, top), cmap="autumn", alpha=0.5)
    mbo_proj.boundary.plot(ax=ax, color="black", linewidth=1.5)
    for b, colour, label in [(cfg.site.bbox, "grey", "current box"), (proposed, "blue", "proposed box")]:
        gpd.GeoSeries([box(*b)], crs="EPSG:4326").to_crs(crs).boundary.plot(ax=ax, color=colour, linestyle="--", linewidth=1.5, label=label)
    ax.set_title("FS-005: land draining into or through Mbo (orange), coarse 90 m check")
    ax.set_xlabel("Easting (m, UTM 32N)")
    ax.set_ylabel("Northing (m, UTM 32N)")
    ax.legend(loc="lower left")
    fig.colorbar(im, ax=ax, shrink=0.6, label="Height above EGM2008 geoid (m)")
    fig.text(0.01, 0.01, "Contains modified Copernicus DEM data; boundary: geoBoundaries ADM2 (licence to be checked)", fontsize=7)
    fig.savefig(out_map, dpi=150, bbox_inches="tight")

    write_receipt(
        "fs005_bbox_check",
        receipts_dir=Path(cfg.outputs.root) / "receipts",
        config_path=args.config,
        inputs=[args.boundary, dem_path],
        outputs=[out_json, out_map],
        parameters=summary["settings"],
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
