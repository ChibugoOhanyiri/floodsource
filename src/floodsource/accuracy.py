"""Land-cover accuracy assessment (FS-024, METHODS §3).

Input: the labelled blind point files (owner_label filled from imagery, FS-023) and the key files
with the map class (sampling.py). Points labelled `unsure` or left empty are dropped and counted.
Confusion matrix: rows = map class, columns = reference (imagery) class.
  Overall accuracy OA = correct / total.
  User's accuracy UA (per map class, row) = correct / row total: "if the map says X, how often is it X".
  Producer's accuracy PA (per reference class, column) = correct / column total: "how much real X the map found".
  Cohen's kappa κ = (p_o − p_e) / (1 − p_e), p_e = Σ (row total × column total) / n².
Because the sample is stratified by map class, an area-weighted OA is also reported: each map
class's UA weighted by its share of mapped area (strata_areas.csv).
Curve-number agreement: classes that share a CN (e.g. trees and shrub on C/D soils) do not change
runoff when confused. For each point, map CN and reference CN are looked up with the point's soil
group (ARC II); the CN difference (reference − map) is summarised per map class and area-weighted.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio

from floodsource.cn import load_lookup
from floodsource.config import load_config
from floodsource.landcover import CLASSES
from floodsource.receipts import write_receipt


def confusion(map_cls, ref_cls, classes) -> pd.DataFrame:
    """Counts with rows = map class, columns = reference class, in the given class order."""
    m = pd.Categorical(map_cls, categories=classes)
    r = pd.Categorical(ref_cls, categories=classes)
    return pd.crosstab(m, r, dropna=False).reindex(index=classes, columns=classes, fill_value=0)


def metrics(cm: pd.DataFrame) -> dict:
    a = cm.to_numpy(dtype=float)
    n = a.sum()
    diag = np.diag(a)
    rows, cols = a.sum(axis=1), a.sum(axis=0)
    po = diag.sum() / n
    pe = (rows * cols).sum() / n**2
    ua = {c: (diag[i] / rows[i] if rows[i] else None) for i, c in enumerate(cm.index)}
    pa = {c: (diag[i] / cols[i] if cols[i] else None) for i, c in enumerate(cm.columns)}
    return {"n": int(n), "overall_accuracy": po, "kappa": (po - pe) / (1 - pe) if pe < 1 else None,
            "users_accuracy": ua, "producers_accuracy": pa}


def area_weighted_oa(ua: dict, area_share: dict) -> float:
    """Σ (map-class area share × UA) over classes with a UA value, re-normalised over those classes."""
    keys = [k for k, v in ua.items() if v is not None and area_share.get(k, 0) > 0]
    w = np.array([area_share[k] for k in keys])
    return float((w * np.array([ua[k] for k in keys])).sum() / w.sum())


def cn_agreement(df: pd.DataFrame, area_share: dict) -> dict:
    """df has map_cn and ref_cn per point. Area-weighted (by map-class share) mean CN difference,
    mean absolute difference, and share of points with the same CN."""
    df = df.assign(diff=df.ref_cn.astype(float) - df.map_cn.astype(float))
    g = df.groupby("map_class")["diff"]
    w = pd.Series(area_share).reindex(g.mean().index).fillna(0)
    w = w / w.sum()
    return {"points_same_cn": float((df["diff"] == 0).mean()),
            "area_weighted_mean_cn_difference": float((w * g.mean()).sum()),
            "area_weighted_mean_abs_cn_difference": float((w * g.apply(lambda x: x.abs().mean())).sum())}


def load_labels(blind_csv: Path, key_csv: Path) -> tuple[pd.DataFrame, dict]:
    df = pd.read_csv(blind_csv, dtype={"owner_label": str}).merge(pd.read_csv(key_csv), on="point_id")
    lab = df.owner_label.fillna("").str.strip().str.lower().str.replace(" ", "_")  # Numbers capitalises
    counts = {"empty": int((lab == "").sum()), "unsure": int((lab == "unsure").sum())}
    bad = sorted(set(lab[(lab != "") & (lab != "unsure") & ~lab.isin(CLASSES)]))
    if bad:
        raise ValueError(f"{blind_csv}: labels not in the class list: {bad}")
    return df[lab.isin(CLASSES)].assign(owner_label=lab[lab.isin(CLASSES)]), counts


def run(config_path, work_dir="data/processed") -> dict:
    cfg = load_config(config_path)
    acc = Path(cfg.outputs.root) / "accuracy"
    strata = pd.read_csv(acc / "strata_areas.csv")
    results, inputs = {}, [acc / "strata_areas.csv"]
    lut = load_lookup(cfg.curve_number.lookup_table)
    with rasterio.open(Path(work_dir) / "soils" / "hsg_30m.tif") as r:
        hsg_grid = r.read(1)
    for period in (cfg.landcover.baseline, cfg.landcover.recent):
        tag = period.name.replace("-", "_")
        blind, key = acc / f"points_{tag}_blind.csv", acc / f"points_{tag}_key.csv"
        inputs += [blind, key]
        df, dropped = load_labels(blind, key)
        if df.empty:
            raise ValueError(f"{blind}: no labels yet (FS-023)")
        classes = [c for c in CLASSES if c in set(df.map_class) | set(df.owner_label)]
        cm = confusion(df.map_class, df.owner_label, classes)
        cm.to_csv(acc / f"confusion_{tag}.csv")
        m = metrics(cm)
        s = strata[strata.period == period.name].set_index("map_class")["area_km2"]
        m["area_weighted_overall_accuracy"] = area_weighted_oa(m["users_accuracy"], (s / s.sum()).to_dict())
        m["dropped_points"] = dropped
        hsg = hsg_grid[df.row.astype(int), df.col.astype(int)]
        cn = df.assign(map_cn=lut[[CLASSES.index(c) for c in df.map_class], hsg],
                       ref_cn=lut[[CLASSES.index(c) for c in df.owner_label], hsg])
        if (cn.map_cn == 0).any() or (cn.ref_cn == 0).any():
            raise ValueError("a point has no CN (soil group missing)")
        m["cn_agreement_arc2"] = cn_agreement(cn, (s / s.sum()).to_dict())
        results[period.name] = m
    out = acc / "accuracy_metrics.json"
    out.write_text(json.dumps(results, indent=2, default=lambda x: round(x, 4)) + "\n")
    write_receipt("accuracy", receipts_dir=Path(cfg.outputs.root) / "receipts", config_path=config_path,
                  inputs=inputs, outputs=[out], parameters={"rows": "map", "columns": "reference",
                              "cn_lookup": str(cfg.curve_number.lookup_table), "soils": "hsg_30m.tif"})
    return results


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="FS-024 accuracy assessment")
    ap.add_argument("--config", default="configs/mbo.yaml")
    print(json.dumps(run(ap.parse_args().config), indent=2, default=lambda x: round(x, 4)))
