"""Terrain stage (FS-011): condition the DEM, flow direction, flow accumulation, streams, Strahler order.

Uses WhiteboxTools. All rasters share the DEM grid (EPSG:32632, 30 m).
Order of steps:
1. mask_ocean      sea cells (water-body mask WBM = 1) become no-data, so flow stops at the coast
2. condition_dem   remove false pits: least-cost breaching (default) or filling (fallback)
3. d8_pointer      each cell drains to its steepest downhill neighbour (D8)
4. flow_accum      how many cells drain through each cell
5. streams         cells with at least `stream_threshold_km2` draining through them
6. strahler        stream order (two order-1 streams meet -> order 2, etc.)

Run:  python -m floodsource.terrain --config configs/mbo.yaml
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import rasterio
import whitebox

from floodsource.config import load_config
from floodsource.receipts import write_receipt

NODATA = -9999.0


_MESSAGES: list[str] = []


def _wbt() -> whitebox.WhiteboxTools:
    """A WhiteboxTools runner whose messages are kept (not printed), so failures can be explained."""
    _MESSAGES.clear()
    wbt = whitebox.WhiteboxTools()
    wbt.set_verbose_mode(True)
    # One processor only: with several, BreachDepressionsLeastCost gave a different result on
    # every run (17% of stream cells moved between two runs on Mbo, 2026-12-24). See D-019.
    wbt.set_max_procs(1)
    wbt.default_callback = _MESSAGES.append
    return wbt


def _check(ret: int, out: str | Path, tool: str) -> None:
    """WhiteboxTools can fail quietly; stop with a clear error (and its last messages) if it did."""
    if ret != 0 or not Path(out).is_file():
        tail = "\n".join(_MESSAGES[-10:])
        raise RuntimeError(f"WhiteboxTools {tool} failed (return code {ret}); no output at {out}\n{tail}")


def mask_ocean(dem_path, wbm_path, out_path, ocean_value: int = 1) -> Path:
    """Copy the DEM with ocean cells (WBM == ocean_value) set to no-data."""
    with rasterio.open(dem_path) as d, rasterio.open(wbm_path) as w:
        if d.shape != w.shape or d.transform != w.transform:
            raise ValueError("DEM and water mask grids differ")
        dem, prof = d.read(1).astype("float32"), d.profile
        dem[w.read(1) == ocean_value] = NODATA
    prof.update(dtype="float32", nodata=NODATA, compress="lzw")
    with rasterio.open(out_path, "w", **prof) as dst:
        dst.write(dem, 1)
    return Path(out_path)


def condition_dem(dem_path, out_path, method: str = "breach_least_cost") -> Path:
    """Remove false pits so water can flow out. `method`: breach_least_cost or fill."""
    wbt, dem, out = _wbt(), str(Path(dem_path).resolve()), str(Path(out_path).resolve())
    if method == "breach_least_cost":
        # dist = longest breach channel in cells; fill=True fills any pit it cannot breach.
        ret = wbt.breach_depressions_least_cost(dem, out, dist=100, fill=True)
    elif method == "fill":
        ret = wbt.fill_depressions(dem, out, fix_flats=True)
    else:
        raise ValueError(f"Unknown conditioning method: {method}")
    _check(ret, out, method)
    return Path(out_path)


def d8_pointer(dem_path, out_path) -> Path:
    wbt, out = _wbt(), str(Path(out_path).resolve())
    _check(wbt.d8_pointer(str(Path(dem_path).resolve()), out), out, "D8Pointer")
    return Path(out_path)


def flow_accumulation(pointer_path, out_path) -> Path:
    """Number of upstream cells (including the cell itself) draining through each cell."""
    wbt, out = _wbt(), str(Path(out_path).resolve())
    ret = wbt.d8_flow_accumulation(str(Path(pointer_path).resolve()), out, out_type="cells", pntr=True)
    _check(ret, out, "D8FlowAccumulation")
    return Path(out_path)


def threshold_cells(threshold_km2: float, cell_size_m: float) -> int:
    """Convert a contributing-area threshold (km²) to a cell count. 1 km² at 30 m -> 1112 cells (rounded up)."""
    return int(np.ceil(threshold_km2 * 1e6 / cell_size_m**2))


def extract_streams(accum_path, out_path, n_cells: int) -> Path:
    wbt, out = _wbt(), str(Path(out_path).resolve())
    ret = wbt.extract_streams(str(Path(accum_path).resolve()), out, threshold=n_cells, zero_background=True)
    _check(ret, out, "ExtractStreams")
    return Path(out_path)


# WhiteboxTools D8 codes -> (row step, column step)
D8_STEPS = {1: (-1, 1), 2: (0, 1), 4: (1, 1), 8: (1, 0), 16: (1, -1), 32: (0, -1), 64: (-1, -1), 128: (-1, 0)}


def downstream(pointer: np.ndarray, r: int, c: int) -> tuple[int, int] | None:
    """The cell that (r, c) drains to, or None at an outlet or the grid edge."""
    step = D8_STEPS.get(int(pointer[r, c]))
    if step is None:
        return None
    rr, cc = r + step[0], c + step[1]
    if 0 <= rr < pointer.shape[0] and 0 <= cc < pointer.shape[1]:
        return rr, cc
    return None


def fix_terminal_orders(pointer: np.ndarray, order: np.ndarray) -> tuple[np.ndarray, int]:
    """Recompute the Strahler order of each stream's last cell (where it leaves the stream network).

    WhiteboxTools labels that last cell one order too high (seen on synthetic tests, 2026-12-24).
    Rule used: no stream cells flow in -> 1; two or more inflows share the highest order m -> m + 1;
    otherwise m. Returns the corrected grid and how many cells changed.
    """
    order = order.copy()
    stream = order > 0
    inflow: dict[tuple[int, int], list[int]] = {}
    terminal = []
    for r, c in zip(*np.nonzero(stream)):
        d = downstream(pointer, r, c)
        if d is None or not stream[d]:
            terminal.append((int(r), int(c)))
        else:
            inflow.setdefault(d, []).append((int(r), int(c)))
    changed = 0
    for cell in terminal:
        ups = [order[u] for u in inflow.get(cell, [])]
        if not ups:
            new = 1
        else:
            m = max(ups)
            new = m + 1 if ups.count(m) >= 2 else m
        if order[cell] != new:
            order[cell] = new
            changed += 1
    return order, changed


def strahler_order(pointer_path, streams_path, out_path) -> Path:
    """Strahler order with WhiteboxTools, then the last cell of each stream corrected (fix_terminal_orders)."""
    wbt, out = _wbt(), str(Path(out_path).resolve())
    ret = wbt.strahler_stream_order(
        str(Path(pointer_path).resolve()), str(Path(streams_path).resolve()), out, zero_background=True
    )
    _check(ret, out, "StrahlerStreamOrder")
    with rasterio.open(pointer_path) as r:
        pointer = r.read(1)
    with rasterio.open(out) as r:
        order, prof = r.read(1), r.profile
    fixed, _ = fix_terminal_orders(pointer, order)
    with rasterio.open(out, "w", **prof) as dst:
        dst.write(fixed.astype(prof["dtype"]), 1)
    return Path(out_path)


def stream_links(pointer_path, streams_path, out_path) -> Path:
    """Give each stream link (the stretch between two junctions) its own ID number."""
    wbt, out = _wbt(), str(Path(out_path).resolve())
    ret = wbt.stream_link_identifier(
        str(Path(pointer_path).resolve()), str(Path(streams_path).resolve()), out, zero_background=True
    )
    _check(ret, out, "StreamLinkIdentifier")
    return Path(out_path)


def links_by_order(links: np.ndarray, order: np.ndarray, keep: np.ndarray | None = None) -> dict[int, int]:
    """Count stream links per Strahler order.

    A link's order is the most common order among its cells. If `keep` (a True/False grid)
    is given, only links with at least half of their cells inside it are counted.
    """
    counts: dict[int, int] = {}
    ids = links[links > 0].astype(int)
    if ids.size == 0:
        return counts
    ords = order[links > 0].astype(int)
    inside = keep[links > 0] if keep is not None else np.ones_like(ids, dtype=bool)
    for link_id in np.unique(ids):
        sel = ids == link_id
        if inside[sel].mean() < 0.5:
            continue
        values, n = np.unique(ords[sel], return_counts=True)
        k = int(values[np.argmax(n)])
        counts[k] = counts.get(k, 0) + 1
    return dict(sorted(counts.items()))


def stream_summary(order_path) -> dict:
    """Stream cells and approximate length (km) by Strahler order (length = cells x cell size)."""
    with rasterio.open(order_path) as r:
        order, cell = r.read(1), abs(r.transform.a)
    out = {}
    for k in sorted(int(v) for v in np.unique(order) if v > 0 and v != r.nodata):
        n = int((order == k).sum())
        out[str(k)] = {"cells": n, "approx_length_km": round(n * cell / 1000, 1)}
    return out


def run(config_path: str | Path, work_dir: str | Path = "data/processed/terrain") -> dict:
    """Run all terrain steps for a config. Returns the summary written to outputs/tables/terrain_summary.json."""
    cfg = load_config(config_path)
    t = cfg.terrain
    work = Path(work_dir)
    work.mkdir(parents=True, exist_ok=True)
    raw = Path("data/raw/dem")
    dem, wbm = raw / f"{t.dem}.tif", raw / f"{t.dem}_wbm.tif"

    land = mask_ocean(dem, wbm, work / "dem_land.tif")
    cond = condition_dem(land, work / "dem_conditioned.tif", t.conditioning)
    pntr = d8_pointer(cond, work / "d8_pointer.tif")
    acc = flow_accumulation(pntr, work / "flow_accum_cells.tif")
    with rasterio.open(dem) as r:
        cell = abs(r.transform.a)
    n = threshold_cells(t.stream_threshold_km2, cell)
    streams = extract_streams(acc, work / "streams.tif", n)
    order = strahler_order(pntr, streams, work / "strahler.tif")

    summary = {
        "conditioning": t.conditioning,
        "whitebox_max_procs": 1,
        "cell_size_m": cell,
        "stream_threshold_km2": t.stream_threshold_km2,
        "stream_threshold_cells": n,
        "streams_by_strahler_order": stream_summary(order),
    }
    tables = Path(cfg.outputs.root) / "tables"
    tables.mkdir(parents=True, exist_ok=True)
    out_json = tables / "terrain_summary.json"
    out_json.write_text(json.dumps(summary, indent=2) + "\n")
    write_receipt(
        "terrain",
        receipts_dir=Path(cfg.outputs.root) / "receipts",
        config_path=config_path,
        inputs=[dem, wbm],
        outputs=[land, cond, pntr, acc, streams, order, out_json],
        parameters={k: v for k, v in summary.items() if k != "streams_by_strahler_order"},
    )
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="FS-011 terrain stage")
    ap.add_argument("--config", default="configs/mbo.yaml")
    print(json.dumps(run(ap.parse_args().config), indent=2))
