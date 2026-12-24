"""Sub-catchments and mask (FS-013).

- analysis area: every cell whose water flows into or through the site boundary (e.g. Mbo LGA)
- sub-catchments: Strahler order-k basins (default k = 3): the land draining to the downstream end
  of each order-k stream. Land in no order-k basin is "residual" (reported, not ranked).
- mask: open water (JRC occurrence > threshold). Dynamic World classes are added in M2.

Uses rasters from the terrain stage (data/processed/terrain).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.features import rasterize, shapes
from shapely.geometry import shape

from floodsource import terrain
from floodsource.config import load_config
from floodsource.receipts import write_receipt

downstream = terrain.downstream  # one D8 step downhill (defined in terrain.py)


def basin_outlets(pointer: np.ndarray, order: np.ndarray, k: int) -> list[tuple[int, int]]:
    """Cells of order k whose downstream cell is not order k (the end of each order-k stream)."""
    outlets = []
    for r, c in zip(*np.nonzero(order == k)):
        d = downstream(pointer, r, c)
        if d is None or order[d] != k:
            outlets.append((int(r), int(c)))
    return outlets


def _write_like(path, arr, profile, dtype, nodata):
    prof = dict(profile)
    prof.update(dtype=dtype, nodata=nodata, compress="lzw", count=1)
    with rasterio.open(path, "w", **prof) as dst:
        dst.write(arr.astype(dtype), 1)
    return Path(path)


def label_watersheds(pointer_path, points: list[tuple[int, int]], out_path) -> np.ndarray:
    """Label every cell with the ID (1, 2, ...) of the pour point it drains to (0 = none)."""
    with rasterio.open(pointer_path) as r:
        prof, shp = r.profile, r.shape
    pts = np.zeros(shp, dtype="int32")
    for i, (rr, cc) in enumerate(points, start=1):
        pts[rr, cc] = i
    pts_path = Path(out_path).with_name(Path(out_path).stem + "_pour_points.tif")
    _write_like(pts_path, pts, prof, "int32", 0)
    wbt, out = terrain._wbt(), str(Path(out_path).resolve())
    terrain._check(wbt.watershed(str(Path(pointer_path).resolve()), str(pts_path.resolve()), out), out, "Watershed")
    with rasterio.open(out) as r:
        lab = r.read(1)
        lab = np.where((lab == r.nodata) | (lab < 0), 0, lab)
    return lab.astype("int32")


def run(config_path, boundary_path, work_dir="data/processed/terrain", k: int | None = None) -> dict:
    cfg = load_config(config_path)
    k = k or cfg.terrain.subcatchment_order
    work = Path(work_dir)
    with rasterio.open(work / "d8_pointer.tif") as r:
        pointer, prof, transform, crs = r.read(1), r.profile, r.transform, r.crs
    order = rasterio.open(work / "strahler.tif").read(1)
    land = rasterio.open(work / "dem_land.tif").read(1) != terrain.NODATA
    jrc = rasterio.open("data/raw/jrc/jrc_occurrence.tif").read(1)
    cell_km2 = abs(transform.a * transform.e) / 1e6

    site = gpd.read_file(boundary_path).to_crs(crs)
    site_cells = rasterize(site.geometry, out_shape=pointer.shape, transform=transform, fill=0, default_value=1).astype(bool)
    site_cells &= land
    # Analysis area: cells draining into or through the site (each site cell is its own pour point)
    site_pts = [(int(r), int(c)) for r, c in zip(*np.nonzero(site_cells))]
    analysis = (label_watersheds(work / "d8_pointer.tif", site_pts, work / "drains_to_site.tif") > 0) | site_cells
    analysis &= land

    water = jrc > cfg.terrain.mask.jrc_occurrence_min  # open water more than half the time (METHODS §1.7)
    outlets = basin_outlets(pointer, order, k)
    basins = label_watersheds(work / "d8_pointer.tif", outlets, work / f"order{k}_basins.tif")

    rows, keep_ids = [], []
    for i, (rr, cc) in enumerate(outlets, start=1):
        cells = basins == i
        n = int(cells.sum())
        if n == 0:
            continue
        share = float((cells & analysis).sum()) / n
        if share < 0.5:
            continue
        keep_ids.append(i)
        x, y = rasterio.transform.xy(transform, rr, cc)
        rows.append({
            "basin_id": i, "area_km2": round(n * cell_km2, 2),
            "share_in_analysis_area": round(share, 3),
            "area_in_site_km2": round(float((cells & site_cells).sum()) * cell_km2, 2),
            "water_masked_km2": round(float((cells & water).sum()) * cell_km2, 3),
            "outlet_x": round(x, 1), "outlet_y": round(y, 1),
        })
    kept = np.isin(basins, keep_ids) & (basins > 0)
    sub = np.where(kept, basins, 0).astype("int32")
    sub_path = _write_like(work / "subcatchments.tif", sub, prof, "int32", 0)
    mask_path = _write_like(work / "mask_water.tif", (water & land).astype("uint8"), prof, "uint8", 255)
    analysis_path = _write_like(work / "analysis_area.tif", analysis.astype("uint8"), prof, "uint8", 255)

    polys = [{"basin_id": int(v), "geometry": shape(g)} for g, v in shapes(sub, mask=sub > 0, transform=transform)]
    gdf = gpd.GeoDataFrame(polys, crs=crs).dissolve(by="basin_id", as_index=False)
    vec_dir = Path(cfg.outputs.root) / "vectors"
    vec_dir.mkdir(parents=True, exist_ok=True)
    gpkg = vec_dir / "subcatchments.gpkg"
    gdf.merge(gpd.pd.DataFrame(rows), on="basin_id").to_file(gpkg, driver="GPKG")

    summary = {
        "subcatchment_order": k,
        "stream_threshold_km2": cfg.terrain.stream_threshold_km2,
        "n_subcatchments": len(rows),
        "analysis_area_km2": round(float(analysis.sum()) * cell_km2, 1),
        "site_land_area_km2": round(float(site_cells.sum()) * cell_km2, 1),
        "in_subcatchments_km2": round(float((kept & analysis).sum()) * cell_km2, 1),
        "residual_km2": round(float((analysis & ~kept).sum()) * cell_km2, 1),
        "water_masked_in_analysis_km2": round(float((analysis & water).sum()) * cell_km2, 2),
        "subcatchments": rows,
    }
    tables = Path(cfg.outputs.root) / "tables"
    out_json = tables / "subcatchments_summary.json"
    out_json.write_text(json.dumps(summary, indent=2) + "\n")
    write_receipt("subcatchments", receipts_dir=Path(cfg.outputs.root) / "receipts", config_path=config_path,
                  inputs=[work / "d8_pointer.tif", work / "strahler.tif", work / "dem_land.tif",
                          "data/raw/jrc/jrc_occurrence.tif", boundary_path],
                  outputs=[sub_path, mask_path, analysis_path, gpkg, out_json],
                  parameters={"subcatchment_order": k, "jrc_occurrence_gt": cfg.terrain.mask.jrc_occurrence_min,
                              "min_share_in_analysis_area": 0.5})
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="FS-013 sub-catchments and mask")
    ap.add_argument("--config", default="configs/mbo.yaml")
    ap.add_argument("--boundary", default="data/raw/boundaries/mbo_geoboundaries_adm2.geojson")
    s = run(ap.parse_args().config, ap.parse_args().boundary)
    print(json.dumps({k: v for k, v in s.items() if k != "subcatchments"}, indent=2))
    for row in s["subcatchments"]:
        print(row)
