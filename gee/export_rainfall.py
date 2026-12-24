"""Daily rainfall per sub-catchment from CHIRPS and IMERG (FS-033, METHODS §6, D-008).

Units: the order-2 sub-catchments (outputs/vectors/subcatchments.gpkg, column basin_id) plus the
residual unit (analysis area outside every sub-catchment, unit 0).

  CHIRPS (UCSB-CHG/CHIRPS/DAILY, band precipitation, mm/day, ~5.5 km): one value per day as provided.
  IMERG  (NASA/GPM_L3/IMERG_V07, band precipitation, mm/hr, ~11 km, half-hourly): a Lagos local
         day (UTC+1, no daylight saving) runs from 23:00 UTC the day before to 23:00 UTC;
         daily total = sum of the half-hourly rates x 0.5 h. The number of half-hours found is kept
         (48 = complete).
Per day and unit: area-weighted mean, by sampling the rainfall grid at 1 km in EPSG:32632 inside
the unit (nearest neighbour), so each rainfall pixel counts by how much of the unit it covers.

Writes outputs/tables/rainfall/<source>_daily_mm.csv (date, unit_0, unit_20, ...) and, for IMERG,
imerg_halfhours_per_day.csv. Years are cached in data/interim/rainfall/ so a rerun resumes.
No annual maxima or frequency analysis here: that is FS-034 (owner).

Run:  python gee/export_rainfall.py --config configs/mbo.yaml [--source chirps|imerg]
"""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

import ee
import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import shapes
from shapely.geometry import mapping, shape
from shapely.ops import unary_union

from floodsource.config import load_config
from floodsource.gee_utils import gee_project
from floodsource.receipts import write_receipt

CHIRPS, IMERG = "UCSB-CHG/CHIRPS/DAILY", "NASA/GPM_L3/IMERG_V07"
CACHE, OUT = Path("data/interim/rainfall"), Path("outputs/tables/rainfall")
SCALE_M = 1000


def units(gpkg="outputs/vectors/subcatchments.gpkg", analysis_tif="data/processed/terrain/analysis_area.tif",
          sub_tif="data/processed/terrain/subcatchments.tif") -> gpd.GeoDataFrame:
    """Sub-catchments plus the residual unit (id 0), in EPSG:4326, simplified to 60 m."""
    sub = gpd.read_file(gpkg)[["basin_id", "geometry"]].rename(columns={"basin_id": "unit"})
    with rasterio.open(analysis_tif) as a, rasterio.open(sub_tif) as s:
        resid = (a.read(1) == 1) & (s.read(1) == 0)
        geoms = [shape(g) for g, v in shapes(resid.astype("uint8"), mask=resid, transform=a.transform) if v == 1]
        crs = a.crs
    resid_gdf = gpd.GeoDataFrame({"unit": [0]}, geometry=[unary_union(geoms)], crs=crs)
    allu = pd.concat([resid_gdf, sub.to_crs(crs)], ignore_index=True)
    allu["geometry"] = allu.geometry.simplify(60)
    return allu.to_crs("EPSG:4326")


def to_ee(gdf: gpd.GeoDataFrame) -> ee.FeatureCollection:
    return ee.FeatureCollection([ee.Feature(ee.Geometry(mapping(g)), {"unit": int(u)})
                                 for u, g in zip(gdf.unit, gdf.geometry)])


def chirps_days(year: int) -> ee.ImageCollection:
    return (ee.ImageCollection(CHIRPS).filterDate(f"{year}-01-01", f"{year + 1}-01-01").select("precipitation")
            .map(lambda im: im.set("day", ee.Date(im.get("system:time_start")).format("YYYY-MM-dd"), "n", 1)))


def imerg_days(year: int) -> ee.ImageCollection:
    col = ee.ImageCollection(IMERG).select("precipitation")
    start = ee.Date(f"{year}-01-01T00:00:00", "Africa/Lagos")
    n = ee.Date(f"{year + 1}-01-01T00:00:00", "Africa/Lagos").difference(start, "day").round()

    def day(i):
        d0 = start.advance(i, "day")
        day_col = col.filterDate(d0, d0.advance(1, "day"))
        return (day_col.sum().multiply(0.5).rename("precipitation")
                .set("day", d0.format("YYYY-MM-dd", "Africa/Lagos"), "n", day_col.size()))

    return ee.ImageCollection(ee.List.sequence(0, n.subtract(1)).map(day))


def reduce_year(days: ee.ImageCollection, fc: ee.FeatureCollection) -> pd.DataFrame:
    """One request per year: the days are stacked as bands (one band per day) and each unit is
    reduced once. Returns long rows: day, n (images in the day), unit, mm."""
    labels = days.aggregate_array("day")
    counts = days.aggregate_array("n")
    stack = days.toBands().rename(labels)
    res = stack.reduceRegions(fc, ee.Reducer.mean(), scale=SCALE_M, crs="EPSG:32632").getInfo()
    info = ee.Dictionary.fromLists(labels, counts).getInfo()
    rows = []
    for f in res["features"]:
        p = f["properties"]
        rows += [{"day": d, "n": info[d], "unit": p["unit"], "mm": p.get(d)} for d in info]
    return pd.DataFrame(rows)


def export(source: str, years: tuple[int, int], fc) -> pd.DataFrame:
    CACHE.mkdir(parents=True, exist_ok=True)
    frames = []
    for y in range(years[0], years[1] + 1):
        cache = CACHE / f"{source}_{y}.csv"
        if not cache.exists():
            days = chirps_days(y) if source == "chirps" else imerg_days(y)
            reduce_year(days, fc).to_csv(cache, index=False)
            print(source, y, "done", flush=True)
        frames.append(pd.read_csv(cache))
    return pd.concat(frames, ignore_index=True)


def similarity(wide: pd.DataFrame) -> dict:
    """How different the units' daily series are: pairwise Pearson correlation of daily totals."""
    c = wide.corr().to_numpy()
    off = c[~np.eye(len(c), dtype=bool)]
    return {"pairwise_daily_correlation_min": round(float(off.min()), 3),
            "pairwise_daily_correlation_median": round(float(np.median(off)), 3),
            "identical_pairs": int((off > 0.9999).sum() // 2)}


def main() -> None:
    ap = argparse.ArgumentParser(description="Export per-unit daily rainfall")
    ap.add_argument("--config", default="configs/mbo.yaml")
    ap.add_argument("--source", choices=["chirps", "imerg"], action="append")
    args = ap.parse_args()
    cfg = load_config(args.config)
    ee.Initialize(project=gee_project())
    fc = to_ee(units())
    OUT.mkdir(parents=True, exist_ok=True)
    summary, outputs = {}, []
    for source in args.source or cfg.rainfall.sources:
        years = cfg.rainfall.chirps_years if source == "chirps" else cfg.rainfall.imerg_years
        long = export(source, tuple(years), fc)
        wide = long.pivot(index="day", columns="unit", values="mm").sort_index()
        wide.columns = [f"unit_{int(u)}" for u in wide.columns]
        wide.index.name = "date"
        path = OUT / f"{source}_daily_mm.csv"
        wide.round(3).to_csv(path)
        outputs.append(path)
        s = {"years": list(years), "days": len(wide), "missing_values": int(wide.isna().sum().sum()),
             "mean_annual_total_mm_all_units": round(float(wide.mean(axis=1).sum() / (years[1] - years[0] + 1)), 0)}
        s.update(similarity(wide))
        if source == "imerg":
            n = long.drop_duplicates("day").set_index("day")["n"].sort_index()
            npath = OUT / "imerg_halfhours_per_day.csv"
            n.rename("halfhours").to_csv(npath)
            outputs.append(npath)
            s["days_with_fewer_than_48_halfhours"] = int((n < 48).sum())
        summary[source] = s
    spath = OUT / "rainfall_summary.json"
    old = json.loads(spath.read_text()) if spath.exists() else {}
    old.update(summary)
    old["access_date"] = date.today().isoformat()
    spath.write_text(json.dumps(old, indent=2) + "\n")
    write_receipt("export_rainfall", receipts_dir=Path(cfg.outputs.root) / "receipts", config_path=args.config,
                  inputs=[Path("outputs/vectors/subcatchments.gpkg")], outputs=outputs + [spath],
                  parameters={"chirps": CHIRPS, "imerg": IMERG, "scale_m": SCALE_M, "local_day": "Africa/Lagos"})
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
