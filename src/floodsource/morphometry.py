"""Morphometry per sub-catchment and the compound morphometric ranking (FS-015, METHODS §2).

Measured per sub-catchment (all from 30 m rasters):
  A  area (km²)                    number of cells x cell area
  P  perimeter (km)                outline polygon, simplified by one cell width to remove the
                                   raster "staircase" (the raw staircase length is also reported)
  Lb basin length (km)             greatest straight-line distance from the outlet cell to any
                                   cell of the sub-catchment (centre to centre)
  L  total stream length (km)      each stream cell counts the D8 step to its downstream cell
                                   (30 m straight, 42.4 m diagonal)
  N  number of stream segments     stream links (WhiteboxTools StreamLinkIdentifier) whose
                                   cells lie mostly in the sub-catchment
  H  relief (km)                   max minus min height of the original land DEM

Derived (formulas in METHODS §2): Dd, Fs, Rh, Re, Rc, Rf.
Ranking: rank 1 = highest value for every parameter (direction choices in METHODS §2, owner
reviews). Compound factor = mean of the six ranks; priority 1 = lowest compound factor.
Note: Re = (2/√π)·√Rf, so Re and Rf always give identical ranks (shape counted twice; D-026).
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import shapes
from shapely.geometry import shape
from shapely.ops import unary_union

from floodsource import terrain
from floodsource.config import load_config
from floodsource.receipts import write_receipt

PARAMS = ["Dd", "Fs", "Rh", "Re", "Rc", "Rf"]


def derived(A: float, P: float, Lb: float, L: float, N: int, H: float) -> dict:
    """The six METHODS §2 parameters. Units: A km², P km, Lb km, L km, H km."""
    return {
        "Dd": L / A,                                # km per km²
        "Fs": N / A,                                # segments per km²
        "Rh": H / Lb,                               # dimensionless
        "Re": (2.0 / Lb) * math.sqrt(A / math.pi),  # dimensionless
        "Rc": 4.0 * math.pi * A / P**2,             # dimensionless
        "Rf": A / Lb**2,                            # dimensionless
    }


def staircase_perimeter_cells(mask: np.ndarray) -> int:
    """Number of cell edges between the region and everything else (holes included)."""
    m = np.pad(mask.astype(bool), 1)
    return int((m[1:, :] != m[:-1, :]).sum() + (m[:, 1:] != m[:, :-1]).sum())


def smoothed_perimeter_m(mask: np.ndarray, transform, cell: float) -> float:
    """Outline length after simplifying the staircase outline with a one-cell tolerance."""
    geoms = [shape(g) for g, v in shapes(mask.astype("uint8"), mask=mask, transform=transform) if v == 1]
    return float(unary_union(geoms).simplify(cell, preserve_topology=True).length)


def stream_length_m(pointer: np.ndarray, streams: np.ndarray, cell: float) -> np.ndarray:
    """Per-cell stream length: the D8 step length for stream cells (cell size if no direction)."""
    out = np.where(streams, cell, 0.0)
    diagonal = np.isin(pointer, (1, 4, 16, 64)) & streams
    out[diagonal] = cell * math.sqrt(2.0)
    return out


def basin_length_m(rows: np.ndarray, cols: np.ndarray, outlet_rc: tuple[int, int], cell: float) -> float:
    """Greatest straight-line distance from the outlet cell centre to any basin cell centre."""
    return float(np.max(np.hypot(rows - outlet_rc[0], cols - outlet_rc[1])) * cell)


def segments_per_basin(links: np.ndarray, basins: np.ndarray) -> dict[int, int]:
    """Count stream links per basin; each link goes to the basin holding most of its cells."""
    on = (links > 0) & (links != terrain.NODATA)
    df = pd.DataFrame({"link": links[on].astype(int), "basin": basins[on].astype(int)})
    owner = df.groupby("link")["basin"].agg(lambda s: s.value_counts().idxmax())
    owner = owner[owner > 0]
    return owner.value_counts().astype(int).to_dict()


def rank_table(df: pd.DataFrame, params=PARAMS) -> pd.DataFrame:
    """Rank 1 = highest value for each parameter (ties share the average rank).
    compound = mean rank; priority 1 = lowest compound (ties share the best rank)."""
    out = df.copy()
    for p in params:
        out[f"rank_{p}"] = out[p].rank(ascending=False, method="average")
    out["compound"] = out[[f"rank_{p}" for p in params]].mean(axis=1)
    out["priority"] = out["compound"].rank(ascending=True, method="min").astype(int)
    return out.sort_values(["priority", "basin_id"]).reset_index(drop=True)


def measure(basins, dem, pointer, streams, links, transform, outlets: dict[int, tuple[int, int]]) -> pd.DataFrame:
    """One row per basin id in `outlets` with A, P, Lb, L, N, H and the six parameters."""
    cell = abs(transform.a)
    seg = segments_per_basin(links, basins)
    slen = stream_length_m(pointer, streams > 0, cell)
    rows = []
    for bid, rc in outlets.items():
        m = basins == bid
        rr, cc = np.nonzero(m)
        z = dem[m]
        z = z[z != terrain.NODATA]
        r = {
            "basin_id": bid,
            "A_km2": m.sum() * cell * cell / 1e6,
            "P_km": smoothed_perimeter_m(m, transform, cell) / 1000,
            "P_staircase_km": staircase_perimeter_cells(m) * cell / 1000,
            "Lb_km": basin_length_m(rr, cc, rc, cell) / 1000,
            "L_km": float(slen[m].sum()) / 1000,
            "N": int(seg.get(bid, 0)),
            "H_km": float(z.max() - z.min()) / 1000,
        }
        r.update(derived(r["A_km2"], r["P_km"], r["Lb_km"], r["L_km"], r["N"], r["H_km"]))
        rows.append(r)
    return pd.DataFrame(rows)


def run(config_path, work_dir="data/processed/terrain") -> dict:
    cfg = load_config(config_path)
    work, out_root = Path(work_dir), Path(cfg.outputs.root)
    links_path = terrain.stream_links(work / "d8_pointer.tif", work / "streams.tif", work / "stream_links.tif")
    with rasterio.open(work / "subcatchments.tif") as src:
        basins, transform = src.read(1), src.transform
    read = lambda p: rasterio.open(p).read(1)  # noqa: E731
    dem, pointer = read(work / "dem_land.tif"), read(work / "d8_pointer.tif")
    streams, links = read(work / "streams.tif"), read(links_path)

    gpkg = out_root / "vectors" / "subcatchments.gpkg"
    sub = gpd.read_file(gpkg)
    inv = ~transform
    outlets = {}
    for _, row in sub.iterrows():
        c, r = inv * (row.outlet_x, row.outlet_y)
        outlets[int(row.basin_id)] = (int(math.floor(r)), int(math.floor(c)))

    table = rank_table(measure(basins, dem, pointer, streams, links, transform, outlets))
    check = rank_table(table[["basin_id"] + PARAMS], [p for p in PARAMS if p != "Rf"])
    table = table.merge(check[["basin_id", "priority"]].rename(columns={"priority": "priority_without_Rf"}), on="basin_id")
    stair = rank_table(table[["basin_id"] + PARAMS].assign(Rc=4 * math.pi * table.A_km2 / table.P_staircase_km**2))
    table = table.merge(stair[["basin_id", "priority"]].rename(columns={"priority": "priority_staircase_P"}), on="basin_id")

    csv = out_root / "tables" / "morphometry.csv"
    table.round(4).to_csv(csv, index=False)
    rho = lambda a, b: round(float(table[a].rank().corr(table[b].rank())), 3)  # noqa: E731  Spearman
    summary = {
        "n_subcatchments": len(table),
        "top5_priority_basin_ids": table.nsmallest(5, "priority")["basin_id"].tolist(),
        "spearman_rank_Re_vs_Rf": rho("Re", "Rf"),
        "spearman_priority_vs_without_Rf": rho("priority", "priority_without_Rf"),
        "spearman_priority_vs_staircase_P": rho("priority", "priority_staircase_P"),
        "top5_without_Rf": table.nsmallest(5, "priority_without_Rf")["basin_id"].tolist(),
    }
    out_json = out_root / "tables" / "morphometry_summary.json"
    out_json.write_text(json.dumps(summary, indent=2) + "\n")
    write_receipt(
        "morphometry", receipts_dir=out_root / "receipts", config_path=config_path,
        inputs=[work / "subcatchments.tif", work / "dem_land.tif", work / "d8_pointer.tif",
                work / "streams.tif", gpkg],
        outputs=[links_path, csv, out_json],
        parameters={"rank_direction": "rank 1 = highest value, all six parameters",
                    "perimeter": "polygon simplified with one-cell tolerance",
                    "basin_length": "max outlet-to-cell distance", "relief_dem": "dem_land"},
    )
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="FS-015 morphometry and compound ranking")
    ap.add_argument("--config", default="configs/mbo.yaml")
    print(json.dumps(run(ap.parse_args().config), indent=2))
