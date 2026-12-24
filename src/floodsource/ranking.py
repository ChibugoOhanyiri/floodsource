"""Rankings and hypothesis summaries (FS-040, RESEARCH_DESIGN §6, METHODS §10).

Ranks sub-catchments (the residual unit 0 is excluded) by runoff depth Q in each of the 72 runs
(rank 1 = most runoff; D-034), then reports:
- top-3 / top-5 frequency per sub-catchment across runs;
- rank agreement (Spearman) between runs that differ in ONE factor only, per factor;
- H1: share of total runoff volume from the 5 largest-volume sub-catchments vs their area share;
- H2: land-cover effect Q(recent) − Q(baseline) vs method spread (range over λ and rainfall
  source with land cover fixed at the recent period); AMC reported separately;
- H4: Spearman between morphometric priority and median runoff rank; top-5 overlap.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from floodsource.config import load_config
from floodsource.receipts import write_receipt

FACTORS = ["period", "T", "lam", "arc", "source"]


def ranks(table: pd.DataFrame, value: str = "Q_mm") -> pd.DataFrame:
    """Rank 1 = highest `value` within each run (ties share the best rank)."""
    out = table.copy()
    out["rank"] = out.groupby("run_id")[value].rank(ascending=False, method="min").astype(int)
    return out


def top_k_frequency(ranked: pd.DataFrame, ks=(3, 5)) -> pd.DataFrame:
    n_runs = ranked.run_id.nunique()
    units = sorted(ranked.unit.unique())
    out = pd.DataFrame({f"top{k}_share": (ranked[ranked["rank"] <= k].groupby("unit").size() / n_runs)
                        .reindex(units, fill_value=0.0) for k in ks})
    out["median_rank"] = ranked.groupby("unit")["rank"].median()
    out.index.name = "unit"
    return out.sort_values("median_rank")


def spearman(a: pd.Series, b: pd.Series) -> float:
    return float(a.rank().corr(b.rank()))


def factor_sensitivity(ranked: pd.DataFrame) -> pd.DataFrame:
    """For each factor: Spearman between run pairs that differ only in that factor."""
    wide = ranked.pivot(index="unit", columns="run_id", values="Q_mm")
    runs = ranked.drop_duplicates("run_id").set_index("run_id")[FACTORS]
    rows = []
    for f in FACTORS:
        others = [x for x in FACTORS if x != f]
        rhos = []
        for _, g in runs.groupby(others):
            ids = list(g.index)
            for i in range(len(ids)):
                for j in range(i + 1, len(ids)):
                    rhos.append(spearman(wide[ids[i]], wide[ids[j]]))
        if rhos:  # a factor with one level in the table has no pairs to compare
            rows.append({"factor": f, "pairs": len(rhos), "spearman_min": min(rhos),
                         "spearman_median": float(np.median(rhos))})
    return pd.DataFrame(rows)


def land_cover_effect(table: pd.DataFrame, baseline: str, recent: str) -> pd.DataFrame:
    keys = ["unit", "T", "lam", "arc", "source"]
    a = table[table.period == baseline].set_index(keys)["Q_mm"]
    b = table[table.period == recent].set_index(keys)["Q_mm"]
    d = pd.DataFrame({"dQ_mm": b - a, "dQ_pct": (b - a) / a * 100})
    return d.reset_index()


def method_spread(table: pd.DataFrame, period: str) -> pd.DataFrame:
    """Range of Q over λ and rainfall source, for each unit, T and ARC, land cover fixed."""
    t = table[table.period == period]
    g = t.groupby(["unit", "T", "arc"])["Q_mm"]
    return (g.max() - g.min()).rename("spread_mm").reset_index()


def concentration(table: pd.DataFrame, k: int = 5) -> pd.DataFrame:
    """Per run: share of total V from the k largest-V sub-catchments, and their share of area."""
    rows = []
    for rid, g in table.groupby("run_id"):
        top = g.nlargest(k, "V_m3")
        rows.append({"run_id": rid, "volume_share": top.V_m3.sum() / g.V_m3.sum(),
                     "area_share": top.area_km2.sum() / g.area_km2.sum()})
    return pd.DataFrame(rows)


def run(config_path) -> dict:
    cfg = load_config(config_path)
    root = Path(cfg.outputs.root)
    exp = pd.read_csv(root / "tables" / "experiments.csv")
    subs = exp[exp.unit != 0].copy()
    ranked = ranks(subs)
    freq = top_k_frequency(ranked)
    sens = factor_sensitivity(ranked)
    base, recent = cfg.landcover.baseline.name, cfg.landcover.recent.name
    lce = land_cover_effect(subs, base, recent)
    spread = method_spread(subs, recent)
    conc = concentration(subs)
    morph = pd.read_csv(root / "tables" / "morphometry.csv").set_index("basin_id")["priority"]
    med = freq["median_rank"].reindex(morph.index)
    top5_runoff = set(freq.nsmallest(5, "median_rank").index)
    top5_morph = set(morph.nsmallest(5).index)

    tables = root / "tables"
    freq.round(4).to_csv(tables / "ranking_frequency.csv")
    sens.round(4).to_csv(tables / "ranking_factor_sensitivity.csv", index=False)
    lce.round(4).to_csv(tables / "land_cover_effect.csv", index=False)
    spread.round(4).to_csv(tables / "method_spread.csv", index=False)
    q = lambda s: [round(float(s.quantile(p)), 2) for p in (0.05, 0.5, 0.95)]  # noqa: E731
    summary = {
        "n_subcatchments": int(subs.unit.nunique()), "n_runs": int(subs.run_id.nunique()),
        "top5_by_median_rank": [int(u) for u in freq.nsmallest(5, "median_rank").index],
        "units_always_top5": [int(u) for u in freq.index[freq.top5_share == 1.0]],
        "rank_agreement_by_factor": {r.factor: {"spearman_min": round(r.spearman_min, 3),
                                                "spearman_median": round(r.spearman_median, 3)} for r in sens.itertuples()},
        "H1_top5_volume_share_p5_p50_p95": q(conc.volume_share),
        "H1_top5_area_share_p5_p50_p95": q(conc.area_share),
        "H2_land_cover_effect_mm_p5_p50_p95": q(lce.dQ_mm),
        "H2_land_cover_effect_pct_p5_p50_p95": q(lce.dQ_pct),
        "H2_method_spread_mm_p5_p50_p95": q(spread.spread_mm),
        "H2_share_of_cases_effect_smaller_than_spread": round(float(
            (lce.groupby(["unit", "T", "arc"]).dQ_mm.apply(lambda s: s.abs().max())
             < spread.set_index(["unit", "T", "arc"]).spread_mm).mean()), 3),
        "H4_spearman_morphometric_priority_vs_median_runoff_rank": round(spearman(morph, med), 3),
        "H4_top5_overlap": sorted(int(u) for u in top5_runoff & top5_morph),
    }
    spath = tables / "ranking_summary.json"
    spath.write_text(json.dumps(summary, indent=2) + "\n")
    write_receipt("ranking", receipts_dir=root / "receipts", config_path=config_path,
                  inputs=[tables / "experiments.csv", tables / "morphometry.csv"],
                  outputs=[tables / "ranking_frequency.csv", tables / "ranking_factor_sensitivity.csv",
                           tables / "land_cover_effect.csv", tables / "method_spread.csv", spath],
                  parameters={"rank_by": "Q_mm (D-034)", "top_k": [3, 5], "residual_unit": "excluded"})
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="FS-040 rankings and hypothesis summaries")
    ap.add_argument("--config", default="configs/mbo.yaml")
    print(json.dumps(run(ap.parse_args().config), indent=2))
