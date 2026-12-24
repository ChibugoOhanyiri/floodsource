"""Design storms: annual maxima and Gumbel (EV1) by the method of moments (FS-034, METHODS §6).

For each unit and rainfall source:
  annual maximum series (AMS) = the largest daily total in each calendar year;
  x_T = μ + K_T σ, with K_T = −(√6/π) [0.5772 + ln(ln(T / (T − 1)))],
  μ = mean of the AMS, σ = sample standard deviation (n − 1).
Input: outputs/tables/rainfall/<source>_daily_mm.csv (gee/export_rainfall.py).
Output: outputs/tables/design_storms.csv (source, unit, T, P_mm, n_years, ams_mean, ams_sd).
Note: 25-year values from 25-35 years of data are uncertain; satellite daily totals smooth
local extremes, so design storms are indicative.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from floodsource.config import load_config
from floodsource.receipts import write_receipt

EULER = 0.5772  # Euler-Mascheroni constant, as rounded in METHODS §6


def frequency_factor(T: float) -> float:
    """Gumbel frequency factor K_T for return period T (years), method of moments."""
    if T <= 1:
        raise ValueError("return period must be greater than 1 year")
    return -(math.sqrt(6) / math.pi) * (EULER + math.log(math.log(T / (T - 1))))


def gumbel_quantile(ams, T: float) -> float:
    """x_T = mean + K_T × sample standard deviation of the annual maxima."""
    ams = np.asarray(ams, dtype=float)
    if ams.size < 2:
        raise ValueError("need at least two annual maxima")
    return float(ams.mean() + frequency_factor(T) * ams.std(ddof=1))


def annual_maxima(daily: pd.DataFrame) -> pd.DataFrame:
    """Largest daily total per calendar year for each column. Index: year."""
    d = daily.copy()
    d.index = pd.to_datetime(d.index)
    days = d.groupby(d.index.year).size()
    expected = pd.Series({y: 366 if pd.Timestamp(year=y, month=12, day=31).day_of_year == 366 else 365 for y in days.index})
    if (days != expected).any():
        raise ValueError(f"incomplete years: {days[days != expected].to_dict()}")
    return d.groupby(d.index.year).max()


def design_storms(daily: pd.DataFrame, return_periods) -> pd.DataFrame:
    ams = annual_maxima(daily)
    rows = []
    for col in ams.columns:
        for T in return_periods:
            rows.append({"unit": int(col.replace("unit_", "")), "T": T, "P_mm": gumbel_quantile(ams[col], T),
                         "n_years": len(ams), "ams_mean": ams[col].mean(), "ams_sd": ams[col].std(ddof=1)})
    return pd.DataFrame(rows)


def run(config_path) -> dict:
    cfg = load_config(config_path)
    root = Path(cfg.outputs.root)
    frames, inputs = [], []
    for source in cfg.rainfall.sources:
        path = root / "tables" / "rainfall" / f"{source}_daily_mm.csv"
        inputs.append(path)
        daily = pd.read_csv(path, index_col="date")
        frames.append(design_storms(daily, cfg.rainfall.return_periods).assign(source=source))
    table = pd.concat(frames, ignore_index=True)[["source", "unit", "T", "P_mm", "n_years", "ams_mean", "ams_sd"]]
    out = root / "tables" / "design_storms.csv"
    table.round(2).to_csv(out, index=False)
    summary = {f"{s}_T{t}": {"min": round(g.P_mm.min(), 1), "median": round(g.P_mm.median(), 1), "max": round(g.P_mm.max(), 1)}
               for (s, t), g in table.groupby(["source", "T"])}
    spath = root / "tables" / "design_storms_summary.json"
    spath.write_text(json.dumps(summary, indent=2) + "\n")
    write_receipt("rainfall_freq", receipts_dir=root / "receipts", config_path=config_path, inputs=inputs,
                  outputs=[out, spath], parameters={"return_periods": list(cfg.rainfall.return_periods),
                                                    "method": "Gumbel EV1, method of moments, calendar-year maxima"})
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="FS-034 design storms")
    ap.add_argument("--config", default="configs/mbo.yaml")
    print(json.dumps(run(ap.parse_args().config), indent=2))
