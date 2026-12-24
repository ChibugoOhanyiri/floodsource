"""The 72-run factorial runoff experiment per unit (FS-036, RESEARCH_DESIGN §6).

Factors: land-cover period (2) × design storm T (3) × λ (2) × ARC/AMC (3) × rainfall source (2)
= 72 runs per unit. Units: the sub-catchments plus the residual unit 0 (reported, not ranked).
Each run: the unit's design storm P (its own series, D-008), its CN histogram for the period
(cn.py), converted to the ARC level, runoff per CN with λ, area-averaged (runoff.py).
Output: outputs/tables/experiments.csv, one row per unit and run.
"""

from __future__ import annotations

import argparse
import itertools
import json
from pathlib import Path

import pandas as pd

from floodsource.cn import load_arc_table
from floodsource.config import load_config
from floodsource.receipts import write_receipt
from floodsource.runoff import unit_runoff

CELL_M2 = 900.0  # 30 m grid


def factorial(periods, return_periods, lambdas, arcs, sources) -> list[dict]:
    return [dict(period=p, T=t, lam=l, arc=a, source=s)
            for p, t, l, a, s in itertools.product(periods, return_periods, lambdas, arcs, sources)]


def run_all(hist: pd.DataFrame, storms: pd.DataFrame, runs: list[dict], arc_table) -> pd.DataFrame:
    """hist: period, unit, cn, cells. storms: source, unit, T, P_mm."""
    P = storms.set_index(["source", "unit", "T"])["P_mm"]
    groups = {k: g for k, g in hist.groupby(["period", "unit"])}
    rows = []
    for (period, unit), g in groups.items():
        for r in (x for x in runs if x["period"] == period):
            p = float(P[(r["source"], unit, r["T"])])
            res = unit_runoff(g[["cn", "cells"]], p, r["lam"], r["arc"], arc_table, CELL_M2)
            rows.append({**r, "unit": int(unit), "P_mm": p, **res})
    out = pd.DataFrame(rows)
    out["run_id"] = out.groupby(["period", "T", "lam", "arc", "source"]).ngroup()
    return out


def run(config_path) -> dict:
    cfg = load_config(config_path)
    root = Path(cfg.outputs.root)
    hist = pd.read_csv(root / "tables" / "cn_histogram.csv")
    storms = pd.read_csv(root / "tables" / "design_storms.csv")
    periods = [cfg.landcover.baseline.name, cfg.landcover.recent.name]
    runs = factorial(periods, cfg.rainfall.return_periods, cfg.curve_number.lambdas,
                     cfg.curve_number.amc_levels, cfg.rainfall.sources)
    table = run_all(hist, storms, runs, load_arc_table())
    table["area_km2"] = table.pop("area_m2") / 1e6
    cols = ["run_id", "unit", "period", "T", "lam", "arc", "source", "P_mm", "cn_mean", "Q_mm", "V_m3", "area_km2"]
    out = root / "tables" / "experiments.csv"
    table[cols].sort_values(["unit", "run_id"]).round(4).to_csv(out, index=False)
    summary = {"runs_per_unit": len(runs), "units": int(table.unit.nunique()), "rows": len(table),
               "Q_mm_range_all_runs": [round(table.Q_mm.min(), 1), round(table.Q_mm.max(), 1)]}
    spath = root / "tables" / "experiments_summary.json"
    spath.write_text(json.dumps(summary, indent=2) + "\n")
    write_receipt("experiments", receipts_dir=root / "receipts", config_path=config_path,
                  inputs=[root / "tables" / "cn_histogram.csv", root / "tables" / "design_storms.csv"],
                  outputs=[out, spath], parameters={"factors": "period x T x lambda x ARC x source"})
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="FS-036 72-run factorial experiment")
    ap.add_argument("--config", default="configs/mbo.yaml")
    print(json.dumps(run(ap.parse_args().config), indent=2))
