"""FS-012: compare stream networks across thresholds and DEMs, and against the owner's 2026 paper.

Runs
- "paper_replication": SRTM, clipped to Mbo LGA BEFORE processing, fill, 300-cell threshold
  (the method in Ohanyiri 2026, IJVRA 4(9), done in ArcGIS 10.x; here with WhiteboxTools, so only approximate).
- FloodSource method for each DEM (copernicus_glo30, srtm_1arcsec) and each threshold
  (0.27, 0.5, 1, 2 km²): whole study box, ocean masked, least-cost breaching.

For every run: stream links ("segments") per Strahler order, counted for links with at least half
their cells inside Mbo LGA, and approximate stream length inside Mbo (cells x 30 m).

Run:  python scripts/fs012_threshold_comparison.py --config configs/mbo.yaml
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from matplotlib.colors import ListedColormap
from rasterio.features import rasterize

from floodsource import terrain
from floodsource.config import load_config
from floodsource.receipts import write_receipt

PAPER = {"counts": {1: 151, 2: 58, 3: 38, 4: 9, 5: 1}, "max_accum_cells": 98530, "threshold_cells": 300}
THRESHOLDS_KM2 = [0.27, 0.5, 1.0, 2.0]


def _read(path):
    with rasterio.open(path) as r:
        return r.read(1), r.profile


def network(dem_path, work: Path, method: str, n_cells: int, wbm_path=None, clip_mask=None) -> dict:
    """Build one stream network and return its rasters (as arrays)."""
    work.mkdir(parents=True, exist_ok=True)
    dem, prof = _read(dem_path)
    dem = dem.astype("float32")
    if wbm_path is not None:
        wbm, _ = _read(wbm_path)
        dem[wbm == 1] = terrain.NODATA
    if clip_mask is not None:
        dem[~clip_mask] = terrain.NODATA
    prof.update(dtype="float32", nodata=terrain.NODATA, compress="lzw")
    src = work / "dem.tif"
    with rasterio.open(src, "w", **prof) as dst:
        dst.write(dem, 1)
    cond = terrain.condition_dem(src, work / "cond.tif", method)
    pntr = terrain.d8_pointer(cond, work / "pntr.tif")
    acc = terrain.flow_accumulation(pntr, work / "acc.tif")
    streams = terrain.extract_streams(acc, work / "streams.tif", n_cells)
    order = terrain.strahler_order(pntr, streams, work / "order.tif")
    links = terrain.stream_links(pntr, streams, work / "links.tif")
    return {"order": _read(order)[0], "links": _read(links)[0], "acc": _read(acc)[0]}


def summarise(name, dem, method, n_cells, net, mbo_mask, cell_m, mbo_km2) -> dict:
    counts = terrain.links_by_order(net["links"], net["order"], mbo_mask)
    in_mbo = (net["order"] > 0) & mbo_mask
    acc_in = net["acc"][mbo_mask]
    length_km = float(in_mbo.sum()) * cell_m / 1000
    return {
        "run": name,
        "dem": dem,
        "conditioning": method,
        "threshold_cells": n_cells,
        "threshold_km2": round(n_cells * cell_m**2 / 1e6, 3),
        "highest_order": max(counts) if counts else 0,
        **{f"links_order_{k}": counts.get(k, 0) for k in range(1, 7)},
        "links_total": sum(counts.values()),
        "stream_length_in_mbo_km_approx": round(length_km, 1),
        "stream_length_per_km2_mbo_approx": round(length_km / mbo_km2, 3),
        "max_accum_cells_in_mbo": int(acc_in.max()),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="FS-012 threshold comparison")
    ap.add_argument("--config", default="configs/mbo.yaml")
    ap.add_argument("--boundary", default="data/raw/boundaries/mbo_geoboundaries_adm2.geojson")
    args = ap.parse_args()
    cfg = load_config(args.config)
    raw, work = Path("data/raw/dem"), Path("data/interim/fs012")

    with rasterio.open(raw / "copernicus_glo30.tif") as r:
        shape, transform, crs, cell_m = r.shape, r.transform, r.crs, abs(r.transform.a)
    mbo = gpd.read_file(args.boundary).to_crs(crs)
    mbo_mask = rasterize(mbo.geometry, out_shape=shape, transform=transform, fill=0, default_value=1).astype(bool)
    mbo_km2 = float(mbo.area.sum()) / 1e6

    rows, nets = [], {}
    rep = network(raw / "srtm_1arcsec.tif", work / "paper_replication", "fill", PAPER["threshold_cells"], clip_mask=mbo_mask)
    rows.append(summarise("paper_replication", "srtm_1arcsec", "fill (clipped to LGA first)", PAPER["threshold_cells"], rep, mbo_mask, cell_m, mbo_km2))
    nets["Paper replication (SRTM, LGA clip, fill, 300 cells)"] = rep
    for dem in ["copernicus_glo30", "srtm_1arcsec"]:
        for km2 in THRESHOLDS_KM2:
            n = terrain.threshold_cells(km2, cell_m) if km2 != 0.27 else PAPER["threshold_cells"]
            name = f"{dem}_{km2}km2"
            net = network(raw / f"{dem}.tif", work / name, "breach_least_cost", n, wbm_path=raw / "copernicus_glo30_wbm.tif")
            rows.append(summarise(name, dem, "breach_least_cost (whole box, ocean masked)", n, net, mbo_mask, cell_m, mbo_km2))
            if dem == "copernicus_glo30" and km2 in (0.5, 1.0, 2.0):
                nets[f"FloodSource GLO-30, {km2} km²"] = net

    tables, maps = Path(cfg.outputs.root) / "tables", Path(cfg.outputs.root) / "maps"
    tables.mkdir(parents=True, exist_ok=True)
    maps.mkdir(parents=True, exist_ok=True)
    out_csv = tables / "fs012_threshold_comparison.csv"
    with open(out_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    out_json = tables / "fs012_paper_reference.json"
    out_json.write_text(json.dumps({
        "source": "Ohanyiri (2026), IJVRA 4(9) c446-c460, doi:10.56975/ijvra.v4i9.710824, Table 1 and section 4.1.2",
        "dem": "SRTM 30 m, clipped to Mbo LGA before processing; ArcGIS 10.x Fill; threshold 300 cells (0.27 km²)",
        "links_by_order": PAPER["counts"], "links_total": 257, "max_accum_cells": PAPER["max_accum_cells"],
        "mbo_lga_area_km2_geoboundaries": round(mbo_km2, 1),
    }, indent=2) + "\n")

    l, b, r_, t = rasterio.transform.array_bounds(*shape, transform)
    colours = ListedColormap(["#c6dbef", "#6baed6", "#2171b5", "#08306b", "#e6550d", "#a63603"])
    fig, axes = plt.subplots(2, 2, figsize=(12, 12))
    for ax, (title, net) in zip(axes.ravel(), nets.items()):
        o = np.where(net["order"] > 0, net["order"], np.nan)
        im = ax.imshow(o, extent=(l, r_, b, t), cmap=colours, vmin=0.5, vmax=6.5, interpolation="nearest")
        mbo.boundary.plot(ax=ax, color="red", linewidth=0.8)
        ax.set_title(title, fontsize=10)
        ax.set_xticks([]), ax.set_yticks([])
    fig.colorbar(im, ax=axes, shrink=0.5, label="Strahler order", ticks=range(1, 7))
    fig.suptitle("FS-012: stream networks (red = Mbo LGA, geoBoundaries)")
    out_png = maps / "fs012_networks.png"
    fig.savefig(out_png, dpi=130, bbox_inches="tight")

    write_receipt("fs012_threshold_comparison", receipts_dir=Path(cfg.outputs.root) / "receipts",
                  config_path=args.config,
                  inputs=[raw / "copernicus_glo30.tif", raw / "srtm_1arcsec.tif", raw / "copernicus_glo30_wbm.tif", args.boundary],
                  outputs=[out_csv, out_json, out_png],
                  parameters={"thresholds_km2": THRESHOLDS_KM2, "paper_threshold_cells": PAPER["threshold_cells"]})
    for row in rows:
        print(row)


if __name__ == "__main__":
    main()
