"""HAND: Height Above Nearest Drainage (FS-014).

HAND of a cell = its height minus the height of the first drainage cell its water reaches,
following the project's own D8 flow directions (data/processed/terrain/d8_pointer.tif), so that
HAND, streams and sub-catchments all use the same flow paths.

"Drainage" = extracted streams PLUS open water (DEM water-body mask ocean/lake/river, and JRC
occurrence above the mask threshold). Without the water, land beside the creeks and the sea would
reach no drainage and get no HAND, although it is the lowest-lying land.

Coast/creek-edge rule (D-025): the D8 tool gives land cells on the edge of masked water no
direction (code 0), because their lower neighbour is masked. Such an edge cell that touches open
water drains into the lowest touching drainage cell. Without this rule, 11,202 cells (about
10 km²) of the Mbo analysis area got no HAND (checked 2026-12-24).

Low-lying ground for exposure screening: HAND <= thresholds in config (2 m and 5 m).
We do not use WhiteboxTools ElevationAboveStream: it recomputes its own flow directions from the
DEM, which did not match ours at the coast (see D-025).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import rasterio

from floodsource.config import load_config
from floodsource.receipts import write_receipt
from floodsource.terrain import D8_STEPS, NODATA

_NEIGHBOURS = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]


def drainage_inputs(conditioned_dem, raw_dem, streams, water) -> tuple[np.ndarray, np.ndarray]:
    """Return (dem_for_hand, drainage).

    dem_for_hand: the conditioned DEM, with open-water cells given their raw DEM height
    (the conditioned DEM has no heights on masked ocean).
    drainage: True where there is a stream or open water with a height.
    """
    dem = conditioned_dem.astype("float32").copy()
    fill = water & (dem == NODATA) & (raw_dem != NODATA)
    dem[fill] = raw_dem[fill]
    drainage = ((streams > 0) | water) & (dem != NODATA)
    return dem, drainage


def next_cell(pointer: np.ndarray, dem: np.ndarray, drainage: np.ndarray) -> np.ndarray:
    """Flat index of the cell each cell drains to; -1 where the path stops.

    Follows the D8 pointer. A cell with no direction that touches drainage drains into the
    lowest touching drainage cell (the coast/creek-edge rule).
    """
    rows, cols = pointer.shape
    idx = np.arange(rows * cols).reshape(rows, cols)
    nxt = np.full(rows * cols, -1, dtype=np.int64)
    for code, (dr, dc) in D8_STEPS.items():
        r, c = np.nonzero(pointer == code)
        r2, c2 = r + dr, c + dc
        ok = (r2 >= 0) & (r2 < rows) & (c2 >= 0) & (c2 < cols)
        nxt[idx[r[ok], c[ok]]] = idx[r2[ok], c2[ok]]

    # Edge rule: valid, non-drainage cells with no downstream cell.
    stuck = (nxt.reshape(rows, cols) == -1) & ~drainage & (dem != NODATA)
    best_z = np.full((rows, cols), np.inf, dtype="float64")
    best_i = np.full((rows, cols), -1, dtype=np.int64)
    pad_z = np.pad(np.where(drainage, dem, np.inf).astype("float64"), 1, constant_values=np.inf)
    pad_i = np.pad(idx, 1, constant_values=-1)
    for dr, dc in _NEIGHBOURS:
        z = pad_z[1 + dr : 1 + dr + rows, 1 + dc : 1 + dc + cols]
        better = stuck & (z < best_z)
        best_z[better] = z[better]
        best_i[better] = pad_i[1 + dr : 1 + dr + rows, 1 + dc : 1 + dc + cols][better]
    use = stuck & (best_i >= 0)
    nxt[idx[use]] = best_i[use]
    return nxt


def drainage_target(dem: np.ndarray, pointer: np.ndarray, drainage: np.ndarray) -> np.ndarray:
    """Flat index of the drainage cell where each cell's flow path ends; -1 if it never reaches one.

    Method ("pointer jumping"): every cell first points to the cell it drains to; drainage cells
    point to themselves. Repeatedly replacing each pointer by its target's pointer doubles how far
    each cell "sees" downstream, so after about log2(longest path) rounds every cell points to the
    drainage cell where its path ends.
    """
    n = dem.size
    flat_drain = drainage.ravel()
    sentinel = n  # an extra "nowhere" cell that points to itself
    target = next_cell(pointer, dem, drainage)
    target[target == -1] = sentinel
    target[flat_drain] = np.nonzero(flat_drain)[0]
    target = np.append(target, sentinel)
    for _ in range(64):
        new = target[target]
        if np.array_equal(new, target):
            break
        target = new
    end = target[:n]
    reached = (end != sentinel) & (dem.ravel() != NODATA)
    reached &= flat_drain[np.where(end == sentinel, 0, end)]
    return np.where(reached, end, -1).reshape(dem.shape)


def hand_from_pointer(dem: np.ndarray, pointer: np.ndarray, drainage: np.ndarray) -> np.ndarray:
    """HAND in metres; NODATA where the flow path never reaches drainage or the DEM has no value."""
    end = drainage_target(dem, pointer, drainage).ravel()
    ok = end >= 0
    hand = np.full(dem.size, NODATA, dtype="float32")
    z = dem.ravel()
    hand[ok] = z[ok] - z[end[ok]]
    return hand.reshape(dem.shape)


def _read(path):
    with rasterio.open(path) as r:
        return r.read(1), r.profile


def load_inputs(cfg, work: Path) -> dict:
    """Arrays HAND needs (also used by exposure.py): dem, drainage, pointer, water, analysis, profile."""
    raw_dir = Path("data/raw/dem")
    cond, prof = _read(work / "dem_conditioned.tif")
    raw, _ = _read(raw_dir / f"{cfg.terrain.dem}.tif")
    wbm, _ = _read(raw_dir / f"{cfg.terrain.dem}_wbm.tif")
    jrc, _ = _read("data/raw/jrc/jrc_occurrence.tif")
    streams, _ = _read(work / "streams.tif")
    pointer, _ = _read(work / "d8_pointer.tif")
    analysis = _read(work / "analysis_area.tif")[0] == 1
    water = np.isin(wbm, (1, 2, 3)) | ((jrc > cfg.terrain.mask.jrc_occurrence_min) & (jrc != 255))
    dem, drainage = drainage_inputs(cond, raw, streams, water)
    return {"dem": dem, "drainage": drainage, "pointer": pointer, "water": water, "analysis": analysis,
            "profile": prof}


def run(config_path, work_dir="data/processed/terrain") -> dict:
    cfg = load_config(config_path)
    work, raw_dir = Path(work_dir), Path("data/raw/dem")
    d = load_inputs(cfg, work)
    dem, drainage, pointer, water, analysis, prof = (d[k] for k in ("dem", "drainage", "pointer", "water", "analysis", "profile"))
    raw_hand = hand_from_pointer(dem, pointer, drainage)
    valid = raw_hand != NODATA
    negative = valid & (raw_hand < 0)
    hand = np.where(negative, 0.0, raw_hand).astype("float32")  # land below the water beside it

    hand_path = work / "hand.tif"
    with rasterio.open(hand_path, "w", **dict(prof, dtype="float32", nodata=NODATA, compress="lzw")) as dst:
        dst.write(hand, 1)

    land = analysis & ~water  # stream cells stay in (HAND 0); open water is not ground
    ok = land & valid
    cell_km2 = abs(prof["transform"].a * prof["transform"].e) / 1e6
    land_km2 = float(land.sum()) * cell_km2
    summary = {
        "drainage_definition": "streams (threshold %g km²) + open water (WBM ocean/lake/river, JRC > %g%%)"
        % (cfg.terrain.stream_threshold_km2, cfg.terrain.mask.jrc_occurrence_min),
        "flow_directions": "project D8 pointer + coast/creek-edge rule (D-025)",
        "analysis_land_km2": round(land_km2, 1),
        "analysis_land_without_hand_km2": round(float((land & ~valid).sum()) * cell_km2, 2),
        "negative_hand_set_to_0_cells": int((land & negative).sum()),
        "hand_m_percentiles_analysis_land": {
            str(p): round(float(np.percentile(hand[ok], p)), 2) for p in (5, 25, 50, 75, 95)
        },
    }
    for t in cfg.exposure.hand_thresholds_m:
        km2 = float((ok & (hand <= t)).sum()) * cell_km2
        summary[f"area_hand_le_{t:g}m_km2"] = round(km2, 1)
        summary[f"share_hand_le_{t:g}m_of_analysis_land"] = round(km2 / land_km2, 3)

    out_json = Path(cfg.outputs.root) / "tables" / "hand_summary.json"
    out_json.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    write_receipt(
        "hand", receipts_dir=Path(cfg.outputs.root) / "receipts", config_path=config_path,
        inputs=[work / "dem_conditioned.tif", work / "d8_pointer.tif", work / "streams.tif",
                work / "analysis_area.tif", raw_dir / f"{cfg.terrain.dem}.tif",
                raw_dir / f"{cfg.terrain.dem}_wbm.tif", Path("data/raw/jrc/jrc_occurrence.tif")],
        outputs=[hand_path, out_json],
        parameters={"hand_thresholds_m": list(cfg.exposure.hand_thresholds_m),
                    "drainage": summary["drainage_definition"],
                    "flow_directions": summary["flow_directions"], "negative_hand": "set to 0"},
    )
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="FS-014 HAND (height above nearest drainage)")
    ap.add_argument("--config", default="configs/mbo.yaml")
    print(json.dumps(run(ap.parse_args().config), indent=2, ensure_ascii=False))
