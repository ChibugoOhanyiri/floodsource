"""Curve numbers (FS-032, METHODS §5).

1. CN raster (ARC II, λ = 0.20 basis): look up each cell's land-cover class (Dynamic World) and
   hydrologic soil group in the TR-55 table (configs/cn_lookup_tr55.csv, verified in D-032).
   Masked water (data/processed/landcover/mask_final.tif) and cells outside the analysis area get 0.
2. ARC I / III: NEH Part 630 Ch. 10 Table 10-1, applied per cell to the whole-number CN
   (configs/neh630_table10_1_arc.csv). Example: 74 -> 55 (I), 88 (III).
3. Area-weighted CN per unit: CN̄ = Σ(CNᵢ × Aᵢ) / ΣAᵢ over unmasked cells (all cells are 30 m,
   so this is the mean CN).
4. CN histogram per unit: how many cells have each CN. Runoff is computed per pixel and then
   averaged (METHODS §7), and every cell with the same CN gives the same runoff, so the
   histogram is all the runoff step needs.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio

from floodsource.config import load_config
from floodsource.landcover import CLASSES
from floodsource.receipts import write_receipt

HSG_COLUMNS = {1: "A", 2: "B", 3: "C", 4: "D"}
ARC_TABLE = Path("configs/neh630_table10_1_arc.csv")


def load_lookup(path) -> np.ndarray:
    """Array lut[dw_code, hsg] -> CN (0 where not defined). hsg 1-4 = A-D."""
    df = pd.read_csv(path)
    lut = np.zeros((len(CLASSES), 5), dtype="uint8")
    for row in df.itertuples():
        k = CLASSES.index(row.dw_class)
        for g, col in HSG_COLUMNS.items():
            lut[k, g] = getattr(row, col)
    return lut


def cn_raster(labels: np.ndarray, hsg: np.ndarray, lut: np.ndarray, keep: np.ndarray) -> np.ndarray:
    """CN per cell; 0 where `keep` is False or class / soil group is unknown."""
    ok = keep & (labels < len(CLASSES)) & (hsg >= 1) & (hsg <= 4)
    out = np.zeros(labels.shape, dtype="uint8")
    out[ok] = lut[labels[ok].astype(int), hsg[ok].astype(int)]
    return out


def load_arc_table(path=ARC_TABLE) -> dict[str, np.ndarray]:
    """Arrays indexed by ARC II CN (0-100) giving the ARC I and ARC III CN.
    Only CNs printed in Table 10-1 are filled; others are 255 (not available)."""
    df = pd.read_csv(path)
    out = {}
    for level, col in (("I", "cn_arc1"), ("II", "cn_arc2"), ("III", "cn_arc3")):
        arr = np.full(101, 255, dtype="uint8")
        arr[df.cn_arc2.to_numpy()] = df[col].to_numpy()
        out[level] = arr
    return out


def arc_convert(cn: np.ndarray, level: str, table: dict[str, np.ndarray]) -> np.ndarray:
    """Convert ARC II CNs to `level` (I, II or III). 0 stays 0 (no data)."""
    out = table[level][cn.astype(int)]
    out = np.where(cn == 0, 0, out)
    if (out == 255).any():
        bad = sorted(set(cn[out == 255].tolist()))
        raise ValueError(f"CN values not in NEH Table 10-1: {bad}")
    return out.astype("uint8")


def composite_cn(cn: np.ndarray, units: np.ndarray) -> pd.Series:
    """Area-weighted mean CN per unit over cells with CN > 0 (equal-area cells)."""
    ok = (cn > 0) & (units >= 0)
    return pd.Series(cn[ok].astype(float)).groupby(units[ok]).mean().rename_axis("unit")


def histogram(cn: np.ndarray, units: np.ndarray) -> pd.DataFrame:
    """Cells per (unit, CN) over cells with CN > 0."""
    ok = (cn > 0) & (units >= 0)
    df = pd.DataFrame({"unit": units[ok], "cn": cn[ok]})
    return df.value_counts().rename("cells").reset_index().sort_values(["unit", "cn"]).reset_index(drop=True)


def run(config_path, work_dir="data/processed") -> dict:
    cfg = load_config(config_path)
    root, work = Path(cfg.outputs.root), Path(work_dir)
    read = lambda p: rasterio.open(p).read(1)  # noqa: E731
    analysis = read(work / "terrain" / "analysis_area.tif") == 1
    subs = read(work / "terrain" / "subcatchments.tif")
    units = np.where(analysis, subs, -1)
    keep = analysis & (read(work / "landcover" / "mask_final.tif") != 1)
    hsg = read(work / "soils" / "hsg_30m.tif")
    lut, arc = load_lookup(cfg.curve_number.lookup_table), load_arc_table()
    out_dir = work / "cn"
    out_dir.mkdir(parents=True, exist_ok=True)

    hists, comps, outputs, summary = [], [], [], {}
    for period in (cfg.landcover.baseline, cfg.landcover.recent):
        tag = period.name.replace("-", "_")
        lab_path = Path("data/raw/dynamicworld") / f"dw_{tag}_label.tif"
        with rasterio.open(lab_path) as src:
            labels, prof = src.read(1), src.profile
        cn2 = cn_raster(labels, hsg, lut, keep)
        path = out_dir / f"cn_{tag}_arc2.tif"
        with rasterio.open(path, "w", **dict(prof, dtype="uint8", nodata=0, compress="lzw")) as dst:
            dst.write(cn2, 1)
        outputs.append(path)
        for level in cfg.curve_number.amc_levels:
            cnl = arc_convert(cn2, level, arc)
            comps.append(composite_cn(cnl, units).rename("cn_mean").reset_index().assign(period=period.name, arc=level))
        hists.append(histogram(cn2, units).assign(period=period.name))
        summary[period.name] = {"cn_mean_analysis_area_arc2": round(float(cn2[keep].mean()), 2),
                                "cells_without_cn": int((keep & (cn2 == 0)).sum())}

    hist = pd.concat(hists, ignore_index=True)[["period", "unit", "cn", "cells"]]
    comp = pd.concat(comps, ignore_index=True)[["period", "arc", "unit", "cn_mean"]]
    hpath, cpath = root / "tables" / "cn_histogram.csv", root / "tables" / "cn_composite.csv"
    hist.to_csv(hpath, index=False)
    comp.round(3).to_csv(cpath, index=False)
    wide = comp[comp.arc == "II"].pivot(index="unit", columns="period", values="cn_mean")
    names = [cfg.landcover.baseline.name, cfg.landcover.recent.name]
    change = (wide[names[1]] - wide[names[0]])
    summary["cn_change_arc2_by_unit"] = {"min": round(float(change.min()), 2), "median": round(float(change.median()), 2),
                                         "max": round(float(change.max()), 2)}
    spath = root / "tables" / "cn_summary.json"
    spath.write_text(json.dumps(summary, indent=2) + "\n")
    write_receipt("cn", receipts_dir=root / "receipts", config_path=config_path,
                  inputs=[cfg.curve_number.lookup_table, ARC_TABLE, work / "soils" / "hsg_30m.tif",
                          work / "landcover" / "mask_final.tif"],
                  outputs=outputs + [hpath, cpath, spath], parameters={"amc_levels": list(cfg.curve_number.amc_levels)})
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="FS-032 curve numbers")
    ap.add_argument("--config", default="configs/mbo.yaml")
    print(json.dumps(run(ap.parse_args().config), indent=2))
