"""Exposure layers: WorldPop population and Google Open Buildings (FS-041, METHODS §8).

Population: WorldPop R2025A, year from config (2026), people per pixel, native grid
(EPSG:4326, 3 arc-seconds, about 92 m). Downloaded on its native grid (no resampling), then
put on the 30 m study grid in a way that keeps the number of people:
    people per m² (native pixel count / native pixel area) x 900 m², nearest neighbour.
The total on both grids is compared and reported.

Buildings: Google Open Buildings v3 polygons over the study box, ALL confidence levels, saved as
centroid points with confidence and footprint area (the 0.75 confidence threshold is applied in
the exposure step, so it can be varied). Downloaded as one CSV table.

Writes data/raw/exposure/worldpop_<year>_native.tif, worldpop_<year>_30m.tif,
open_buildings_v3_centroids.gpkg, SOURCE.json, a summary and a receipt.

Run:  python gee/export_worldpop_buildings.py --config configs/mbo.yaml
"""

from __future__ import annotations

import argparse
import json
import urllib.request
from datetime import date
from pathlib import Path

import ee
import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio

from floodsource.config import load_config
from floodsource.gee_utils import gee_project, resave_lzw
from floodsource.population import population_to_grid
from floodsource.receipts import sha256_file, write_receipt

POP = "WorldPop/GP/100m/R2025A/v1/pop"
BLD = "GOOGLE/Research/open-buildings/v3/polygons"
OUT = Path("data/raw/exposure")


def download_native_population(year: int, bbox, out: Path) -> Path:
    w, s, e, n = bbox
    m = 0.01
    region = ee.Geometry.Rectangle([w - m, s - m, e + m, n + m])
    # One image per country per year: keep only those over the box (must be exactly one, Nigeria).
    col = ee.ImageCollection(POP).filter(ee.Filter.eq("year", year)).filterBounds(region)
    countries = col.aggregate_array("country").getInfo()
    if len(countries) != 1:
        raise RuntimeError(f"expected one WorldPop image over the box for {year}, found {countries}")
    img = col.first().select("population")
    t = img.projection().getInfo()["transform"]
    url = img.getDownloadURL({"region": region, "crs": "EPSG:4326", "crs_transform": t, "format": "GEO_TIFF"})
    raw = out.with_name(out.stem + "_ee_raw.tif")
    out.parent.mkdir(parents=True, exist_ok=True)
    urllib.request.urlretrieve(url, raw)
    resave_lzw(raw, out, nodata=-99999)  # WorldPop fills the sea with -99999 but does not tag it
    raw.unlink()
    return out


def download_buildings(bbox, out: Path) -> gpd.GeoDataFrame:
    """All Open Buildings v3 footprints touching the box, as centroid points (one CSV download)."""
    w, s, e, n = bbox
    fc = ee.FeatureCollection(BLD).filterBounds(ee.Geometry.Rectangle([w, s, e, n])).map(
        lambda f: ee.Feature(None, {
            "plus_code": f.get("full_plus_code"), "confidence": f.get("confidence"),
            "area_m2": f.get("area_in_meters"),
            "lon": ee.Geometry(f.get("longitude_latitude")).coordinates().get(0),
            "lat": ee.Geometry(f.get("longitude_latitude")).coordinates().get(1)}))
    url = fc.getDownloadURL(filetype="csv", selectors=["plus_code", "confidence", "area_m2", "lon", "lat"])
    csv = out.with_suffix(".csv")
    urllib.request.urlretrieve(url, csv)
    df = pd.read_csv(csv)
    csv.unlink()
    if df.plus_code.duplicated().any():
        raise RuntimeError("duplicate buildings in download")
    gdf = gpd.GeoDataFrame(df.drop(columns=["lon", "lat"]), geometry=gpd.points_from_xy(df.lon, df.lat), crs="EPSG:4326")
    gdf = gdf[gdf.geometry.x.between(w, e) & gdf.geometry.y.between(s, n)].reset_index(drop=True)
    gdf.to_file(out, driver="GPKG")
    return gdf


def main() -> None:
    ap = argparse.ArgumentParser(description="Export WorldPop and Open Buildings")
    ap.add_argument("--config", default="configs/mbo.yaml")
    args = ap.parse_args()
    cfg = load_config(args.config)
    ee.Initialize(project=gee_project())
    year = cfg.exposure.population_year

    native_path = download_native_population(year, cfg.site.bbox, OUT / f"worldpop_{year}_native.tif")
    with rasterio.open(Path("data/raw/dem") / f"{cfg.terrain.dem}.tif") as dem:
        prof = dict(dem.profile, dtype="float32", nodata=None, compress="lzw", count=1)
    with rasterio.open(native_path) as src:
        native, nt, ncrs, nnd = src.read(1), src.transform, src.crs, src.nodata
    pop30 = population_to_grid(native, nt, ncrs, prof, nnd)
    p30 = OUT / f"worldpop_{year}_30m.tif"
    with rasterio.open(p30, "w", **prof) as dst:
        dst.write(pop30, 1)

    # Total check: native pixels whose centres fall inside the 30 m grid extent.
    l, b, r, t = rasterio.transform.array_bounds(prof["height"], prof["width"], prof["transform"])
    from pyproj import Transformer

    rows_, cols_ = np.mgrid[0:native.shape[0], 0:native.shape[1]]
    lon, lat = rasterio.transform.xy(nt, rows_.ravel(), cols_.ravel())
    x, y = Transformer.from_crs("EPSG:4326", prof["crs"], always_xy=True).transform(lon, lat)
    inside = (np.array(x) >= l) & (np.array(x) < r) & (np.array(y) > b) & (np.array(y) <= t)
    nat = native.ravel()
    ok = inside & (nat != nnd) & np.isfinite(nat)
    native_total = float(nat[ok].sum())

    bld = download_buildings(cfg.site.bbox, OUT / "open_buildings_v3_centroids.gpkg")
    summary = {
        "population_year": year,
        "population_total_native_in_grid_extent": round(native_total, 0),
        "population_total_30m_grid": round(float(pop30.sum()), 0),
        "population_total_difference_pct": round(100 * (float(pop30.sum()) - native_total) / native_total, 2),
        "buildings_all_confidence": len(bld),
        "buildings_confidence_ge_min": int((bld.confidence >= cfg.exposure.building_confidence_min).sum()),
        "building_confidence_min": cfg.exposure.building_confidence_min,
    }
    files = {p.name: sha256_file(p) for p in (native_path, p30, OUT / "open_buildings_v3_centroids.gpkg")}
    source = {
        "population": {"gee_asset": POP, "year": year, "units": "people per pixel",
                       "regridding": "density x 900 m², nearest neighbour; totals compared"},
        "buildings": {"gee_asset": BLD, "version": "v3", "saved": "centroids, all confidence levels",
                      "note": "snapshot about 2023 (D-014)"},
        "bbox_lonlat": list(cfg.site.bbox), "access_date": date.today().isoformat(),
        "export_script": "gee/export_worldpop_buildings.py", "files": files,
    }
    (OUT / "SOURCE.json").write_text(json.dumps(source, indent=2) + "\n")
    spath = Path(cfg.outputs.root) / "tables" / "exposure_layers_summary.json"
    spath.write_text(json.dumps(summary, indent=2) + "\n")
    write_receipt("export_worldpop_buildings", receipts_dir=Path(cfg.outputs.root) / "receipts",
                  config_path=args.config, outputs=[native_path, p30, OUT / "open_buildings_v3_centroids.gpkg", spath],
                  parameters={"population": POP, "year": year, "buildings": BLD})
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
