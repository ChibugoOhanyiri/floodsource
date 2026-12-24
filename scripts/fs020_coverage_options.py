"""FS-020 / D-011 check: clear-day coverage of Dynamic World for candidate dry-season periods.

For each candidate (one or more 1 Nov - 31 Mar windows pooled), counts per 30 m cell the days
with a valid Dynamic World label (daily mosaics, as in gee/export_dynamicworld.py) and reports,
over the analysis area: share with 0 clear days, share with fewer than 3, and the median.
Writes outputs/tables/fs020_dw_coverage_options.csv. Needs Earth Engine.
"""

import sys
from pathlib import Path

import ee
import numpy as np
import pandas as pd
import rasterio

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gee"))
from export_dynamicworld import daily_mosaics  # noqa: E402

from floodsource.config import load_config  # noqa: E402
from floodsource.gee_utils import download_image, gee_project  # noqa: E402

SEASONS = {y: (f"{y}-11-01", f"{y + 1}-03-31") for y in range(2016, 2026)}
CANDIDATES = {
    "2016/17": [2016], "2017/18": [2017], "2016/17+2017/18": [2016, 2017],
    "2023/24": [2023], "2024/25": [2024], "2025/26": [2025],
    "2023/24+2024/25": [2023, 2024], "2024/25+2025/26": [2024, 2025],
    "2023/24+2024/25+2025/26": [2023, 2024, 2025],
}

cfg = load_config("configs/mbo.yaml")
ee.Initialize(project=gee_project())
region, crs = ee.Geometry.Rectangle(list(cfg.site.bbox)), cfg.site.crs
analysis = rasterio.open("data/processed/terrain/analysis_area.tif").read(1) == 1
tmp = Path("data/interim/dw_coverage")
rows = []
for name, years in CANDIDATES.items():
    daily = None
    for y in years:
        d = daily_mosaics(region, *SEASONS[y])[1]
        daily = d if daily is None else daily.merge(d)
    count = (daily.count().setDefaultProjection(ee.Projection(crs).atScale(10))
             .reduceResolution(ee.Reducer.mean(), maxPixels=64).reproject(crs=crs, scale=30)
             .round().unmask(0).toUint16())
    path = download_image(count, cfg.site.bbox, crs, 30.0, tmp / f"{name.replace('/', '_').replace('+', '-')}.tif")
    c = rasterio.open(path).read(1)[analysis]
    rows.append({"period": name, "distinct_days": daily.size().getInfo(),
                 "pct_analysis_area_0_days": round(100 * float((c == 0).mean()), 1),
                 "pct_analysis_area_lt3_days": round(100 * float((c < 3).mean()), 1),
                 "median_days": float(np.median(c))})
    print(rows[-1])
pd.DataFrame(rows).to_csv("outputs/tables/fs020_dw_coverage_options.csv", index=False)
