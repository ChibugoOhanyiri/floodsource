"""Land cover: cover groups, change table and the final water mask (FS-021, METHODS §1.7 and §3).

Input: Dynamic World label rasters for the two periods (gee/export_dynamicworld.py, D-027), on the
30 m study grid. Dynamic World classes map one-to-one to the TR-55 cover groups of METHODS §5
(the curve numbers themselves are the owner's FS-031/FS-032).

Outputs:
- outputs/tables/landcover_change_km2.csv: from (2016-18, rows) -> to (2023-25, columns), km²,
  over the analysis area.
- outputs/tables/landcover_shares_by_unit.csv: share of each class per unit (sub-catchments and
  the residual unit 0) and period, and the change in percentage points.
- data/processed/landcover/mask_final.tif: 1 = masked water. A cell is masked if JRC occurrence
  is above the threshold (catchments.py) OR a mask class (config: water, flooded_vegetation) is
  the label in BOTH periods (METHODS §1.7), OR the cell flips between water and woody wetland
  (trees or flooded vegetation) between periods: a tidal edge where the label depends on the tide
  or on canopy versus open water, not on real change (D-033).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio

from floodsource.config import load_config
from floodsource.receipts import write_receipt

CLASSES = ["water", "trees", "grass", "flooded_vegetation", "crops", "shrub_and_scrub", "built", "bare", "snow_and_ice"]
TR55_COVER = {  # METHODS §5 starting table; owner verifies values in FS-031
    "trees": "Woods, good condition", "shrub_and_scrub": "Brush, fair", "grass": "Pasture/grassland, fair",
    "crops": "Row crops, straight row, good", "built": "Urban, 65% impervious", "bare": "Newly graded / bare soil",
    "flooded_vegetation": "undecided (masked or CN 98)", "water": "water (CN 98 or masked)", "snow_and_ice": "not present",
}
NODATA = 255


def change_matrix(before: np.ndarray, after: np.ndarray, keep: np.ndarray, cell_km2: float) -> pd.DataFrame:
    """km² moving from each class (rows) to each class (columns) inside `keep`."""
    ok = keep & (before != NODATA) & (after != NODATA)
    n = len(CLASSES)
    counts = np.bincount(before[ok].astype(int) * n + after[ok].astype(int), minlength=n * n).reshape(n, n)
    df = pd.DataFrame(counts * cell_km2, index=CLASSES, columns=CLASSES)
    present = (df.sum(axis=1) > 0) | (df.sum(axis=0) > 0)
    return df.loc[present, present]


def mask_both(before: np.ndarray, after: np.ndarray, classes: list[str]) -> np.ndarray:
    """True where a mask class is the label in both periods (it need not be the same class)."""
    codes = [CLASSES.index(c) for c in classes]
    return np.isin(before, codes) & np.isin(after, codes)


def mask_tidal_flip(before: np.ndarray, after: np.ndarray) -> np.ndarray:
    """True where one period says water and the other says trees or flooded vegetation (D-033)."""
    w = CLASSES.index("water")
    woody = [CLASSES.index("trees"), CLASSES.index("flooded_vegetation")]
    return ((before == w) & np.isin(after, woody)) | ((after == w) & np.isin(before, woody))


def shares_by_unit(units: np.ndarray, labels: np.ndarray, keep: np.ndarray) -> pd.DataFrame:
    """Share of each class per unit (rows: unit, columns: class), over cells in `keep`."""
    ok = keep & (labels != NODATA)
    df = pd.crosstab(units[ok], labels[ok], normalize="index")
    df.columns = [CLASSES[int(c)] for c in df.columns]
    df.index.name = "unit"
    return df


def run(config_path, work_dir="data/processed") -> dict:
    cfg = load_config(config_path)
    root = Path(cfg.outputs.root)
    read = lambda p: rasterio.open(p).read(1)  # noqa: E731
    names = [cfg.landcover.baseline.name, cfg.landcover.recent.name]
    paths = [Path("data/raw/dynamicworld") / f"dw_{n.replace('-', '_')}_label.tif" for n in names]
    before, after = read(paths[0]), read(paths[1])
    terrain = Path(work_dir) / "terrain"
    analysis = read(terrain / "analysis_area.tif") == 1
    subs = read(terrain / "subcatchments.tif")
    units = np.where(analysis, subs, -1)  # 0 = residual unit inside the analysis area
    jrc_mask = read(terrain / "mask_water.tif") == 1
    with rasterio.open(paths[0]) as src:
        prof, cell_km2 = src.profile, abs(src.transform.a * src.transform.e) / 1e6

    dw_mask = mask_both(before, after, list(cfg.terrain.mask.dynamic_world_classes))
    flip = mask_tidal_flip(before, after)
    final = (jrc_mask | dw_mask | flip) & analysis
    out_dir = Path(work_dir) / "landcover"
    out_dir.mkdir(parents=True, exist_ok=True)
    mask_path = out_dir / "mask_final.tif"
    with rasterio.open(mask_path, "w", **dict(prof, dtype="uint8", nodata=NODATA, compress="lzw")) as dst:
        dst.write(final.astype("uint8"), 1)

    tables = root / "tables"
    cm = change_matrix(before, after, analysis, cell_km2)
    cm.index.name = f"{names[0]} \\ {names[1]}"
    cm.round(3).to_csv(tables / "landcover_change_km2.csv")
    keep = analysis & ~final
    sb, sa = shares_by_unit(units, before, keep), shares_by_unit(units, after, keep)
    cols = sorted(set(sb.columns) | set(sa.columns), key=CLASSES.index)
    sb, sa = sb.reindex(columns=cols, fill_value=0.0), sa.reindex(columns=cols, fill_value=0.0)
    table = pd.concat({names[0]: sb, names[1]: sa, "change_pct_points": (sa - sb) * 100}, axis=1)
    table.round(4).to_csv(tables / "landcover_shares_by_unit.csv")

    area = float(analysis.sum()) * cell_km2
    total = lambda lab: {CLASSES[k]: round(float(((lab == k) & analysis).sum()) * cell_km2, 2)  # noqa: E731
                         for k in range(len(CLASSES)) if ((lab == k) & analysis).any()}
    summary = {
        "periods": names, "analysis_area_km2": round(area, 1),
        "class_km2": {names[0]: total(before), names[1]: total(after)},
        "unchanged_share": round(float(np.trace(cm.to_numpy())) / float(cm.to_numpy().sum()), 3),
        "masked_km2": {"jrc": round(float((jrc_mask & analysis).sum()) * cell_km2, 2),
                       "dynamic_world_both_periods": round(float((dw_mask & analysis).sum()) * cell_km2, 2),
                       "tidal_flip": round(float((flip & analysis).sum()) * cell_km2, 2),
                       "final": round(float(final.sum()) * cell_km2, 2)},
        "tr55_cover_groups": TR55_COVER,
    }
    out_json = tables / "landcover_summary.json"
    out_json.write_text(json.dumps(summary, indent=2) + "\n")
    write_receipt("landcover", receipts_dir=root / "receipts", config_path=config_path,
                  inputs=paths + [terrain / "analysis_area.tif", terrain / "subcatchments.tif", terrain / "mask_water.tif"],
                  outputs=[mask_path, tables / "landcover_change_km2.csv", tables / "landcover_shares_by_unit.csv", out_json],
                  parameters={"mask_classes_both_periods": list(cfg.terrain.mask.dynamic_world_classes)})
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="FS-021 land-cover change and mask")
    ap.add_argument("--config", default="configs/mbo.yaml")
    print(json.dumps(run(ap.parse_args().config), indent=2))
