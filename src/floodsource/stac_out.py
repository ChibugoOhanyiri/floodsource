"""FS-051: Cloud-Optimised GeoTIFFs (COGs) of the main rasters and a STAC catalogue of all outputs.

COGs go to outputs/cog/, the catalogue to outputs/stac/ (self-contained: every href is relative,
so the folder works after cloning or downloading). One STAC item per raster layer, one item for
the vector and result tables. Dates: land-cover layers use their pooled dry-season windows; terrain
layers the Copernicus DEM acquisition years (about 2011-2015); exposure layers the population year.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pystac
import rasterio
from pystac.extensions.projection import ProjectionExtension
from rasterio.shutil import copy as rio_copy
from rasterio.warp import transform_bounds

from floodsource.config import load_config
from floodsource.receipts import write_receipt

LICENCE = "various"  # each source licence is linked in the collection; derived outputs MIT (see LICENSE)


def utc(s: str) -> datetime:
    return datetime.fromisoformat(s).replace(tzinfo=timezone.utc)


def to_cog(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    rio_copy(src, dst, driver="COG", compress="DEFLATE")


def array_to_cog(arr: np.ndarray, profile: dict, dst: Path, nodata) -> None:
    tmp = dst.with_suffix(".tmp.tif")
    p = profile | {"driver": "GTiff", "dtype": arr.dtype.name, "count": 1, "nodata": nodata}
    with rasterio.open(tmp, "w", **p) as out:
        out.write(arr, 1)
    to_cog(tmp, dst)
    tmp.unlink()


def bbox_wgs84(path: Path) -> list[float]:
    with rasterio.open(path) as r:
        return [round(v, 6) for v in transform_bounds(r.crs, "EPSG:4326", *r.bounds)]


def raster_item(cog: Path, item_id: str, title: str, description: str, start: str, end: str,
                unit: str) -> pystac.Item:
    with rasterio.open(cog) as r:
        epsg, shape, transform = r.crs.to_epsg(), list(r.shape), list(r.transform)[:6]
    b = bbox_wgs84(cog)
    geom = {"type": "Polygon", "coordinates": [[[b[0], b[1]], [b[2], b[1]], [b[2], b[3]], [b[0], b[3]], [b[0], b[1]]]]}
    item = pystac.Item(item_id, geom, b, None, {"title": title, "description": description, "unit": unit},
                       start_datetime=utc(start), end_datetime=utc(end))
    proj = ProjectionExtension.ext(item, add_if_missing=True)
    proj.epsg, proj.shape, proj.transform = epsg, shape, transform
    item.add_asset("data", pystac.Asset(str(cog.resolve()), title=title, media_type=pystac.MediaType.COG,
                                        roles=["data"]))
    return item


def layers(cfg, processed: Path, raw: Path):
    """(source path or array, id, title, description, start, end, unit) for every COG."""
    b, r = cfg.landcover.baseline, cfg.landcover.recent
    span = {p.name: (str(p.windows[0][0]), str(p.windows[-1][1])) for p in (b, r)}
    tag = {p.name: p.name.replace("-", "_") for p in (b, r)}
    dem_years = ("2011-01-01", "2015-12-31")
    pop = (f"{cfg.exposure.population_year}-01-01", f"{cfg.exposure.population_year}-12-31")
    out = [
        (processed / "terrain/hand.tif", "hand", "Height above nearest drainage (HAND)",
         "Metres above the nearest stream, creek or coast cell (D-025).", *dem_years, "m"),
        (processed / "terrain/subcatchments.tif", "subcatchments", "Sub-catchment IDs",
         "Strahler order-2 basins at the 1 km² threshold (D-022); 0 = outside.", *dem_years, "id"),
        (processed / "terrain/analysis_area.tif", "analysis_area", "Analysis area",
         "1 = land cells draining into or through Mbo, tidal water masked.", *dem_years, "flag"),
        (processed / "landcover/mask_final.tif", "water_mask", "Masked water",
         "1 = masked (JRC > 50%, water in both periods or a tidal water/vegetation flip, D-033).", *dem_years, "flag"),
    ]
    for p in (b, r):
        out.append((raw / f"dynamicworld/dw_{tag[p.name]}_label.tif", f"landcover_{tag[p.name]}",
                    f"Land cover {p.name}", "Dynamic World mode composite of two dry seasons (D-027); "
                    "classes 0-8 in Dynamic World order.", *span[p.name], "class"))
        out.append((processed / f"cn/cn_{tag[p.name]}_arc2.tif", f"cn_{tag[p.name]}", f"Curve number {p.name} (ARC II)",
                    "TR-55 curve number from land cover and soil group (D-031, D-032); 0 = not computed.",
                    *span[p.name], "CN"))
    for t in (2, 5):
        out.append((processed / f"exposure/downstream_zones_top_le_{t}m.tif", f"downstream_zones_le_{t}m",
                    f"Downstream screening zones, HAND ≤ {t} m",
                    "Low-lying ground along the flow path below the top-5 runoff sub-catchments (D-036).", *pop, "flag"))
    return out, (b, r), tag, span


def run(config_path, processed="data/processed", raw="data/raw") -> Path:
    cfg = load_config(config_path)
    processed, raw, outputs = Path(processed), Path(raw), Path(cfg.outputs.root)
    cog_dir, stac_dir = outputs / "cog", outputs / "stac"
    items = []
    spec, (b, r), tag, span = layers(cfg, processed, raw)
    for src, iid, title, desc, start, end, unit in spec:
        dst = cog_dir / f"{iid}.tif"
        to_cog(src, dst)
        items.append(raster_item(dst, iid, title, desc, start, end, unit))
    with rasterio.open(processed / f"cn/cn_{tag[b.name]}_arc2.tif") as a, \
            rasterio.open(processed / f"cn/cn_{tag[r.name]}_arc2.tif") as c:
        x, y, profile = a.read(1).astype("int16"), c.read(1).astype("int16"), a.profile
    change = np.where((x > 0) & (y > 0), y - x, -128).astype("int16")
    array_to_cog(change, profile, cog_dir / "cn_change.tif", -128)
    items.append(raster_item(cog_dir / "cn_change.tif", "cn_change", f"Curve-number change {b.name} to {r.name}",
                             "CN(recent) − CN(baseline), ARC II; −128 = not computed.", span[b.name][0],
                             span[r.name][1], "CN"))

    tables = pystac.Item("results_tables", items[0].geometry, items[0].bbox, None,
                         {"title": "Sub-catchments and result tables",
                          "description": "Vector sub-catchments and the tables behind every reported number."},
                         start_datetime=utc(span[b.name][0]), end_datetime=utc(span[r.name][1]))
    files = {"subcatchments": (outputs / "vectors/subcatchments.gpkg", "application/geopackage+sqlite3"),
             "experiments": (outputs / "tables/experiments.csv", "text/csv"),
             "ranking_frequency": (outputs / "tables/ranking_frequency.csv", "text/csv"),
             "ranking_summary": (outputs / "tables/ranking_summary.json", pystac.MediaType.JSON),
             "exposure": (outputs / "tables/exposure.csv", "text/csv"),
             "exposure_summary": (outputs / "tables/exposure_summary.json", pystac.MediaType.JSON),
             "accuracy_metrics": (outputs / "accuracy/accuracy_metrics.json", pystac.MediaType.JSON),
             "design_storms": (outputs / "tables/design_storms.csv", "text/csv")}
    for key, (path, media) in files.items():
        tables.add_asset(key, pystac.Asset(str(path.resolve()), media_type=media, roles=["data"]))
    items.append(tables)

    bboxes = np.array([i.bbox for i in items])
    extent = pystac.Extent(
        pystac.SpatialExtent([[*bboxes[:, :2].min(0).tolist(), *bboxes[:, 2:].max(0).tolist()]]),
        pystac.TemporalExtent([[utc("2011-01-01"), utc(span[r.name][1])]]))
    col = pystac.Collection("floodsource-mbo", "FloodSource outputs for the catchments draining Mbo LGA, Akwa Ibom, "
                            "Nigeria: runoff screening and exposure screening layers (not flood extents).",
                            extent, license=LICENCE, title="FloodSource: Mbo runoff and exposure screening")
    for link, title in [("https://developers.google.com/earth-engine/datasets/catalog/COPERNICUS_DEM_GLO30",
                         "Copernicus DEM GLO-30 terms"),
                        ("https://developers.google.com/earth-engine/datasets/catalog/GOOGLE_DYNAMICWORLD_V1",
                         "Dynamic World V1 (CC BY 4.0)")]:
        col.add_link(pystac.Link("license", link, title=title))
    col.add_items(items)
    cat = pystac.Catalog("floodsource", "FloodSource STAC catalogue", title="FloodSource")
    cat.add_child(col)
    cat.normalize_hrefs(str(stac_dir.resolve()))
    cat.make_all_asset_hrefs_relative()
    cat.save(catalog_type=pystac.CatalogType.SELF_CONTAINED)
    root = stac_dir / "catalog.json"
    write_receipt("stac", receipts_dir=outputs / "receipts", config_path=config_path, inputs=[],
                  outputs=[root, *sorted(cog_dir.glob("*.tif"))], parameters={"cog": "DEFLATE", "items": len(items)})
    return root


def broken_hrefs(catalog_path: Path) -> list[str]:
    """Every asset and link href in the catalogue that does not point to an existing file."""
    cat = pystac.Catalog.from_file(str(catalog_path))
    bad = []
    for _, _, items in cat.walk():
        for item in items:
            bad += [a.get_absolute_href() for a in item.assets.values() if not Path(a.get_absolute_href()).exists()]
    return bad


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="FS-051 COGs and STAC catalogue")
    ap.add_argument("--config", default="configs/mbo.yaml")
    root = run(ap.parse_args().config)
    print(root, "broken hrefs:", broken_hrefs(root))
    print(json.dumps({"items": sum(len(list(c.get_items())) for c in pystac.Catalog.from_file(str(root)).get_children())}))
