"""Exposure screening: people and buildings on low-lying ground downstream (FS-042, METHODS §8).

Downstream zone of a sub-catchment (METHODS §8): follow the flow path from its outlet down to
where it ends (open water, i.e. the estuary or the sea). The zone is the path cells plus the
low-lying ground (HAND <= threshold) whose water first reaches drainage ON that path, excluding
cells of the sub-catchment itself (reported separately as "inside").
Top sub-catchments: the `top_k_subcatchments` best by median runoff rank (ranking.py, D-034).
People: WorldPop R2025A 2024 on the 30 m grid (people-preserving, FS-041).
Buildings: Google Open Buildings v3 centroids with confidence >= the config threshold.
Many top sub-catchments drain straight into a tidal creek or the estuary, so their flow path ends
at the outlet and the downstream zone is empty. METHODS §8 fallback (D-036): the H3 figure uses
the union of downstream zones AND low-lying ground inside the top sub-catchments.
Union totals count each cell once when zones overlap. Shares use the analysis area as denominator.
Screening only: this counts people and buildings on low-lying ground; it does not say they flood.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio

from floodsource.config import load_config
from floodsource.hand import drainage_target, load_inputs, next_cell
from floodsource.receipts import write_receipt


def downstream_path(nxt: np.ndarray, start: int, max_steps: int = 10_000_000) -> np.ndarray:
    """Flat indices from `start` following `nxt` (flat next-cell array, −1 = end)."""
    path, seen, cur = [], set(), start
    while cur != -1 and cur not in seen and len(path) < max_steps:
        path.append(cur)
        seen.add(cur)
        cur = int(nxt[cur])
    return np.array(path, dtype=np.int64)


def zone_mask(target: np.ndarray, path: np.ndarray, hand: np.ndarray, threshold: float,
              exclude: np.ndarray) -> np.ndarray:
    """Cells on the path, or draining onto it with HAND <= threshold; minus `exclude`."""
    on_path = np.zeros(target.size, dtype=bool)
    on_path[path] = True
    t = target.ravel()
    drains_to_path = (t >= 0) & on_path[np.where(t >= 0, t, 0)]
    low = (hand.ravel() <= threshold) & (hand.ravel() >= 0)
    z = on_path | (drains_to_path & low)
    return (z.reshape(target.shape)) & ~exclude


def building_counts(rows: np.ndarray, cols: np.ndarray, shape) -> np.ndarray:
    """Number of building centroids per grid cell."""
    ok = (rows >= 0) & (rows < shape[0]) & (cols >= 0) & (cols < shape[1])
    counts = np.zeros(shape, dtype=np.int32)
    np.add.at(counts, (rows[ok], cols[ok]), 1)
    return counts


def run(config_path, work_dir="data/processed") -> dict:
    cfg = load_config(config_path)
    root, work = Path(cfg.outputs.root), Path(work_dir)
    d = load_inputs(cfg, work / "terrain")
    prof, analysis, water = d["profile"], d["analysis"], d["water"]
    nxt = next_cell(d["pointer"], d["dem"], d["drainage"])
    target = drainage_target(d["dem"], d["pointer"], d["drainage"])
    hand = rasterio.open(work / "terrain" / "hand.tif").read(1)
    subs = rasterio.open(work / "terrain" / "subcatchments.tif").read(1)
    year = cfg.exposure.population_year
    pop = rasterio.open(Path("data/raw/exposure") / f"worldpop_{year}_30m.tif").read(1).astype("float64")
    bld = gpd.read_file("data/raw/exposure/open_buildings_v3_centroids.gpkg")
    bld = bld[bld.confidence >= cfg.exposure.building_confidence_min].to_crs(prof["crs"])
    r, c = rasterio.transform.rowcol(prof["transform"], bld.geometry.x.to_numpy(), bld.geometry.y.to_numpy())
    bcount = building_counts(np.asarray(r), np.asarray(c), hand.shape)

    freq = pd.read_csv(root / "tables" / "ranking_frequency.csv")
    top = freq.nsmallest(cfg.exposure.top_k_subcatchments, "median_rank")["unit"].astype(int).tolist()
    gpkg = gpd.read_file(root / "vectors" / "subcatchments.gpkg").set_index("basin_id")
    inv = ~prof["transform"]

    land_a = analysis & ~water
    totals = {"people_analysis_area": float(pop[land_a].sum()), "buildings_analysis_area": int(bcount[land_a].sum())}
    rows, unions = [], {}
    for t in cfg.exposure.hand_thresholds_m:
        union = np.zeros(hand.shape, dtype=bool)  # downstream zones only
        union_all = np.zeros(hand.shape, dtype=bool)  # downstream zones + inside low ground (H3)
        low_all = land_a & (hand >= 0) & (hand <= t)
        totals[f"people_low_ground_le_{t:g}m"] = float(pop[low_all].sum())
        totals[f"buildings_low_ground_le_{t:g}m"] = int(bcount[low_all].sum())
        for u in top:
            cc, rr = inv * (gpkg.loc[u, "outlet_x"], gpkg.loc[u, "outlet_y"])
            start = int(np.floor(rr)) * hand.shape[1] + int(np.floor(cc))
            path = downstream_path(nxt, start)
            own = subs == u
            z = zone_mask(target, path, hand, t, own) & ~water
            inside = own & (hand >= 0) & (hand <= t) & ~water
            union |= z
            union_all |= z | inside
            rows.append({"unit": u, "hand_threshold_m": t, "path_km": round(len(path) * 0.03, 2),
                         "zone_km2": z.sum() * 9e-4, "people": float(pop[z].sum()), "buildings": int(bcount[z].sum()),
                         "inside_low_km2": inside.sum() * 9e-4, "inside_people": float(pop[inside].sum()),
                         "inside_buildings": int(bcount[inside].sum())})
        unions[t] = union_all
        totals[f"downstream_only_people_le_{t:g}m"] = float(pop[union].sum())
        totals[f"downstream_only_buildings_le_{t:g}m"] = int(bcount[union].sum())
        totals[f"union_top_people_le_{t:g}m"] = float(pop[union_all].sum())
        totals[f"union_top_buildings_le_{t:g}m"] = int(bcount[union_all].sum())
        totals[f"union_top_area_km2_le_{t:g}m"] = round(float(union_all.sum()) * 9e-4, 2)

    table = pd.DataFrame(rows)
    out = root / "tables" / "exposure.csv"
    table.round(2).to_csv(out, index=False)
    out_dir = work / "exposure"
    out_dir.mkdir(parents=True, exist_ok=True)
    zpaths = []
    for t, u in unions.items():
        zp = out_dir / f"downstream_zones_top_le_{t:g}m.tif"
        with rasterio.open(zp, "w", **dict(prof, dtype="uint8", nodata=255, compress="lzw")) as dst:
            dst.write(u.astype("uint8"), 1)
        zpaths.append(zp)
    summary = {"top_subcatchments": top, "population_year": year,
               "building_confidence_min": cfg.exposure.building_confidence_min,
               **{k: round(v, 0) if isinstance(v, float) else v for k, v in totals.items()}}
    for t in cfg.exposure.hand_thresholds_m:
        summary[f"H3_share_people_in_top_zones_le_{t:g}m_of_low_ground"] = round(
            totals[f"union_top_people_le_{t:g}m"] / totals[f"people_low_ground_le_{t:g}m"], 4)
        summary[f"H3_share_people_in_top_zones_le_{t:g}m_of_analysis_area"] = round(
            totals[f"union_top_people_le_{t:g}m"] / totals["people_analysis_area"], 4)
        summary[f"H3_share_buildings_in_top_zones_le_{t:g}m_of_analysis_area"] = round(
            totals[f"union_top_buildings_le_{t:g}m"] / totals["buildings_analysis_area"], 4)
    spath = root / "tables" / "exposure_summary.json"
    spath.write_text(json.dumps(summary, indent=2) + "\n")
    write_receipt("exposure", receipts_dir=root / "receipts", config_path=config_path,
                  inputs=[work / "terrain" / "hand.tif", root / "tables" / "ranking_frequency.csv",
                          Path("data/raw/exposure") / f"worldpop_{year}_30m.tif",
                          Path("data/raw/exposure/open_buildings_v3_centroids.gpkg")],
                  outputs=[out, spath] + zpaths,
                  parameters={"hand_thresholds_m": list(cfg.exposure.hand_thresholds_m), "top_k": cfg.exposure.top_k_subcatchments,
                              "zone": "outlet flow path + low ground draining onto it, excluding the sub-catchment",
                              "H3_union": "downstream zones + low ground inside the top sub-catchments (D-036)"})
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="FS-042 exposure screening")
    ap.add_argument("--config", default="configs/mbo.yaml")
    print(json.dumps(run(ap.parse_args().config), indent=2))
