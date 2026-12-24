"""FS-013 follow-up: how many sub-catchments, covering how much of the analysis area, for each scheme?

Schemes: Strahler order-k basins (k = 2, 3) at stream thresholds 0.5 and 1 km², and
"terminal basins": all land draining to one outlet at the coast/estuary/no-data edge, keeping basins >= 1 km².
Uses the 1 km² terrain run for the analysis area (cells draining into or through Mbo).

Run:  python scripts/fs013_subcatchment_options.py > outputs/tables/fs013_subcatchment_options.txt
"""

from pathlib import Path

import numpy as np
import rasterio

from floodsource import catchments, terrain

work = Path("data/interim/fs013_options")
work.mkdir(parents=True, exist_ok=True)
base = Path("data/processed/terrain")
analysis = rasterio.open(base / "analysis_area.tif").read(1) == 1
pointer = rasterio.open(base / "d8_pointer.tif").read(1)
cell_km2 = 0.0009
total = analysis.sum() * cell_km2
print(f"analysis area {total:.1f} km2")


def report(name, labels, min_km2=0.0):
    ids, counts = np.unique(labels[(labels > 0)], return_counts=True)
    keep = []
    for i, n in zip(ids, counts):
        cells = labels == i
        if (cells & analysis).sum() / n >= 0.5 and n * cell_km2 >= min_km2:
            keep.append(i)
    kept = np.isin(labels, keep)
    sizes = sorted([round(float((labels == i).sum()) * cell_km2, 1) for i in keep], reverse=True)
    cov = (kept & analysis).sum() * cell_km2
    print(f"{name:<40} n={len(keep):<3} coverage={cov:6.1f} km2 ({100*cov/total:4.1f}%)  sizes km2: {sizes[:12]}{' ...' if len(sizes) > 12 else ''}")


for km2 in (0.5, 1.0):
    acc = base / "flow_accum_cells.tif"
    s = terrain.extract_streams(acc, work / f"s_{km2}.tif", terrain.threshold_cells(km2, 30.0))
    o = rasterio.open(terrain.strahler_order(base / "d8_pointer.tif", s, work / f"o_{km2}.tif")).read(1)
    for k in (2, 3):
        outlets = catchments.basin_outlets(pointer, o, k)
        lab = catchments.label_watersheds(base / "d8_pointer.tif", outlets, work / f"b_{km2}_{k}.tif")
        report(f"order-{k} basins, {km2} km2 threshold", lab)

# Terminal basins: every cell whose downstream is None (outlet or edge) and that is land
land = rasterio.open(base / "dem_land.tif").read(1) != terrain.NODATA
term = [(int(r), int(c)) for r, c in zip(*np.nonzero(land)) if catchments.downstream(pointer, r, c) is None
        or not land[catchments.downstream(pointer, r, c)]]
lab = catchments.label_watersheds(base / "d8_pointer.tif", term, work / "terminal.tif")
report("terminal basins >= 1 km2", lab, min_km2=1.0)
