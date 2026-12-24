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
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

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


def load_labels(blind_csv: Path, key_csv: Path) -> tuple[pd.DataFrame, dict]:
    df = pd.read_csv(blind_csv, dtype={"owner_label": str}).merge(pd.read_csv(key_csv), on="point_id")
    lab = df.owner_label.fillna("").str.strip()
    counts = {"empty": int((lab == "").sum()), "unsure": int((lab == "unsure").sum())}
    bad = sorted(set(lab[(lab != "") & (lab != "unsure") & ~lab.isin(CLASSES)]))
    if bad:
        raise ValueError(f"{blind_csv}: labels not in the class list: {bad}")
    return df[lab.isin(CLASSES)].assign(owner_label=lab[lab.isin(CLASSES)]), counts


def run(config_path) -> dict:
    cfg = load_config(config_path)
    acc = Path(cfg.outputs.root) / "accuracy"
    strata = pd.read_csv(acc / "strata_areas.csv")
    results, inputs = {}, [acc / "strata_areas.csv"]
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
        results[period.name] = m
    out = acc / "accuracy_metrics.json"
    out.write_text(json.dumps(results, indent=2, default=lambda x: round(x, 4)) + "\n")
    write_receipt("accuracy", receipts_dir=Path(cfg.outputs.root) / "receipts", config_path=config_path,
                  inputs=inputs, outputs=[out], parameters={"rows": "map", "columns": "reference"})
    return results


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="FS-024 accuracy assessment")
    ap.add_argument("--config", default="configs/mbo.yaml")
    print(json.dumps(run(ap.parse_args().config), indent=2, default=lambda x: round(x, 4)))
