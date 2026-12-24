"""Stratified random sample points for the land-cover accuracy assessment (FS-022).

For each period, the strata are the mapped Dynamic World classes inside the analysis area.
Each class with at least `min_per_class` cells gets `min_per_class` points; the rest of the
`points_per_period` are shared out in proportion to class area (largest remainders). Cells are
drawn at random without replacement (fixed seed, so the sample can be re-created).

Blind labelling: the owner labels from imagery WITHOUT seeing the map class, so the files to
label (`*_blind.csv`, `*_blind.kml`) hold only point id and location, in shuffled order. The map
class and stratum areas (needed for area-weighted accuracy) are in `*_key.csv` and
`strata_areas.csv`; open those only after labelling.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from xml.sax.saxutils import escape

import numpy as np
import pandas as pd
import rasterio
from pyproj import Transformer

from floodsource.config import load_config
from floodsource.landcover import CLASSES, NODATA
from floodsource.receipts import write_receipt


def allocate(cell_counts: dict[int, int], total: int, minimum: int) -> dict[int, int]:
    """Points per class: `minimum` each, the rest in proportion to cell count (largest remainder).
    Classes with fewer than `minimum` cells are left out (too rare to assess)."""
    eligible = {k: n for k, n in cell_counts.items() if n >= minimum}
    spare = total - minimum * len(eligible)
    if spare < 0:
        raise ValueError(f"{total} points cannot give {minimum} to each of {len(eligible)} classes")
    area = sum(eligible.values())
    exact = {k: spare * n / area for k, n in eligible.items()}
    out = {k: minimum + int(np.floor(v)) for k, v in exact.items()}
    left = total - sum(out.values())
    for k in sorted(exact, key=lambda k: exact[k] - np.floor(exact[k]), reverse=True)[:left]:
        out[k] += 1
    return {k: min(v, eligible[k]) for k, v in out.items()}


def draw(labels: np.ndarray, keep: np.ndarray, plan: dict[int, int], rng) -> pd.DataFrame:
    """Random cells per class (without replacement); returns row, col, map class, in shuffled order."""
    rows = []
    for k, n in plan.items():
        rr, cc = np.nonzero(keep & (labels == k))
        pick = rng.choice(len(rr), size=n, replace=False)
        rows.append(pd.DataFrame({"row": rr[pick], "col": cc[pick], "map_class": CLASSES[k]}))
    df = pd.concat(rows, ignore_index=True)
    return df.iloc[rng.permutation(len(df))].reset_index(drop=True)


def write_kml(df: pd.DataFrame, path: Path, title: str) -> None:
    marks = "".join(
        f"<Placemark><name>{escape(r.point_id)}</name><Point><coordinates>{r.lon:.6f},{r.lat:.6f},0"
        f"</coordinates></Point></Placemark>" for r in df.itertuples())
    path.write_text('<?xml version="1.0" encoding="UTF-8"?>\n<kml xmlns="http://www.opengis.net/kml/2.2">'
                    f"<Document><name>{escape(title)}</name>{marks}</Document></kml>\n")


def run(config_path) -> dict:
    cfg = load_config(config_path)
    s = cfg.landcover.accuracy_sample
    out = Path(cfg.outputs.root) / "accuracy"
    out.mkdir(parents=True, exist_ok=True)
    analysis = rasterio.open("data/processed/terrain/analysis_area.tif").read(1) == 1
    summary, outputs, strata = {}, [], []
    for i, period in enumerate((cfg.landcover.baseline, cfg.landcover.recent)):
        tag = period.name.replace("-", "_")
        with rasterio.open(Path("data/raw/dynamicworld") / f"dw_{tag}_label.tif") as src:
            labels, transform, crs = src.read(1), src.transform, src.crs
        keep = analysis & (labels != NODATA)
        counts = {int(k): int(n) for k, n in zip(*np.unique(labels[keep], return_counts=True))}
        cell_km2 = abs(transform.a * transform.e) / 1e6
        strata += [{"period": period.name, "map_class": CLASSES[k], "cells": n, "area_km2": round(n * cell_km2, 3)}
                   for k, n in counts.items()]
        plan = allocate(counts, s.points_per_period, s.min_per_class)
        df = draw(labels, keep, plan, np.random.default_rng(s.seed + i))
        x, y = rasterio.transform.xy(transform, df.row, df.col)
        lon, lat = Transformer.from_crs(crs, "EPSG:4326", always_xy=True).transform(x, y)
        df["lon"], df["lat"] = np.round(lon, 6), np.round(lat, 6)
        df["point_id"] = [f"{tag}_{j + 1:03d}" for j in range(len(df))]
        seasons = "; ".join(f"{a} to {b}" for a, b in period.windows)
        blind = df[["point_id", "lon", "lat"]].assign(period=period.name, imagery_dates=seasons, owner_label="", owner_note="")
        paths = [out / f"points_{tag}_blind.csv", out / f"points_{tag}_blind.kml", out / f"points_{tag}_key.csv"]
        blind.to_csv(paths[0], index=False)
        write_kml(blind, paths[1], f"FloodSource accuracy points {period.name} (label from imagery: {seasons})")
        df[["point_id", "map_class", "row", "col"]].to_csv(paths[2], index=False)
        outputs += paths
        summary[period.name] = {"points": len(df), "per_class": {CLASSES[k]: v for k, v in plan.items()},
                                "classes_too_rare": [CLASSES[k] for k, n in counts.items() if n < s.min_per_class]}
    strata_path = out / "strata_areas.csv"
    pd.DataFrame(strata).to_csv(strata_path, index=False)
    (out / "sample_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    write_receipt("sampling", receipts_dir=Path(cfg.outputs.root) / "receipts", config_path=config_path,
                  inputs=[Path("data/processed/terrain/analysis_area.tif")],
                  outputs=outputs + [strata_path, out / "sample_summary.json"],
                  parameters=s.model_dump())
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="FS-022 accuracy sample points")
    ap.add_argument("--config", default="configs/mbo.yaml")
    print(json.dumps(run(ap.parse_args().config), indent=2))
