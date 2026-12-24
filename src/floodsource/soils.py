"""Hydrologic soil groups on the 30 m study grid (FS-030, METHODS §4).

Source: HYSOGs250m (Ross et al. 2018), one global GeoTIFF in EPSG:4326 at 1/480 degree (about
250 m). Codes, from the R script shipped with the data (comp/HYSOGs250m_SciDat.R):
1 = A, 2 = B, 3 = C, 4 = D; a shallow water table (< 0.60 m) makes a dual group by adding 10:
11 = A/D, 12 = B/D, 13 = C/D, 14 = D/D. 255 = no data.

Steps: read the study box (with a margin), reproject to the DEM grid with nearest neighbour
(categories must not be averaged); give land cells (per the DEM) with no HYSOGs value the code of
the nearest cell that has one (D-028; the filled share is reported); then apply the dual-group rule from the config:
  undrained (default): a dual group becomes D (4).
  drained:             a dual group becomes its first letter (11 -> 1, 12 -> 2, 13 -> 3, 14 -> 4).
Outputs: data/processed/soils/hysogs_codes_30m.tif (raw codes, kept for the drained check)
and hsg_30m.tif (1-4, 255 = no data), a summary JSON and a receipt.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import rasterio
from rasterio.warp import Resampling, reproject
from rasterio.windows import from_bounds
from scipy import ndimage

from floodsource.config import load_config
from floodsource.receipts import write_receipt

NODATA = 255
LETTERS = {1: "A", 2: "B", 3: "C", 4: "D", 11: "A/D", 12: "B/D", 13: "C/D", 14: "D/D"}
HYSOGS = Path("data/raw/hysogs/Global_Hydrologic_Soil_Group_1566/data/HYSOGs250m.tif")


def apply_dual_rule(codes: np.ndarray, rule: str) -> np.ndarray:
    """Turn HYSOGs codes into single groups 1-4 (A-D). Unknown codes become no data."""
    out = np.full(codes.shape, NODATA, dtype="uint8")
    single = np.isin(codes, (1, 2, 3, 4))
    dual = np.isin(codes, (11, 12, 13, 14))
    out[single] = codes[single]
    if rule == "undrained":
        out[dual] = 4
    elif rule == "drained":
        out[dual] = codes[dual] - 10
    else:
        raise ValueError(f"unknown dual-group rule: {rule!r}")
    return out


def to_grid(src_path, bbox_lonlat, dst_profile, margin_deg: float = 0.02) -> np.ndarray:
    """Read the box (plus a margin) and reproject to the destination grid by nearest neighbour."""
    w, s, e, n = bbox_lonlat
    with rasterio.open(src_path) as src:
        win = from_bounds(w - margin_deg, s - margin_deg, e + margin_deg, n + margin_deg, src.transform)
        win = win.round_offsets().round_lengths()
        data = src.read(1, window=win)
        src_transform, src_crs = src.window_transform(win), src.crs
    dst = np.full((dst_profile["height"], dst_profile["width"]), NODATA, dtype="uint8")
    reproject(data, dst, src_transform=src_transform, src_crs=src_crs, src_nodata=NODATA,
              dst_transform=dst_profile["transform"], dst_crs=dst_profile["crs"], dst_nodata=NODATA,
              resampling=Resampling.nearest)
    return dst


def fill_nearest(codes: np.ndarray, land: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Give land cells with no data the code of the nearest cell that has data.
    Returns (filled codes, mask of cells that were filled)."""
    missing = codes == NODATA
    if missing.all():
        raise ValueError("no soil data at all on this grid")
    _, (rr, cc) = ndimage.distance_transform_edt(missing, return_indices=True)
    fill = missing & land
    out = codes.copy()
    out[fill] = codes[rr[fill], cc[fill]]
    return out, fill


def _shares(values: np.ndarray, labels: dict) -> dict:
    n = values.size
    return {labels.get(int(v), "no data"): round(float(c) / n, 4)
            for v, c in zip(*np.unique(values, return_counts=True))}


def run(config_path, out_dir="data/processed/soils") -> dict:
    cfg = load_config(config_path)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    with rasterio.open(Path("data/raw/dem") / f"{cfg.terrain.dem}.tif") as dem:
        prof = dem.profile
    prof.update(dtype="uint8", nodata=NODATA, compress="lzw", count=1)
    land = rasterio.open("data/processed/terrain/dem_land.tif").read(1) != -9999
    codes, filled = fill_nearest(to_grid(HYSOGS, cfg.site.bbox, prof), land)
    hsg = apply_dual_rule(codes, cfg.soils.dual_group_rule)
    paths = {"codes": out_dir / "hysogs_codes_30m.tif", "hsg": out_dir / "hsg_30m.tif"}
    for key, arr in (("codes", codes), ("hsg", hsg)):
        with rasterio.open(paths[key], "w", **prof) as dst:
            dst.write(arr, 1)

    analysis = rasterio.open("data/processed/terrain/analysis_area.tif").read(1) == 1
    summary = {
        "dual_group_rule": cfg.soils.dual_group_rule,
        "share_of_analysis_area_filled_from_nearest": round(float(filled[analysis].mean()), 4),
        "share_of_analysis_area_by_code": _shares(codes[analysis], LETTERS),
        "share_of_analysis_area_by_group": _shares(hsg[analysis], LETTERS),
        "share_of_analysis_area_by_group_if_drained": _shares(apply_dual_rule(codes, "drained")[analysis], LETTERS),
    }
    out_json = Path(cfg.outputs.root) / "tables" / "soils_summary.json"
    out_json.write_text(json.dumps(summary, indent=2) + "\n")
    write_receipt("soils", receipts_dir=Path(cfg.outputs.root) / "receipts", config_path=config_path,
                  inputs=[HYSOGS], outputs=[paths["codes"], paths["hsg"], out_json],
                  parameters={"resampling": "nearest", "dual_group_rule": cfg.soils.dual_group_rule})
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="FS-030 hydrologic soil groups on the study grid")
    ap.add_argument("--config", default="configs/mbo.yaml")
    print(json.dumps(run(ap.parse_args().config), indent=2))
