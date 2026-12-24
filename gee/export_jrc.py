"""Download JRC Global Surface Water 'occurrence' for the study box (used for the water mask, FS-013).

occurrence = percentage of valid observations (1984-2021) in which the cell was water, 0-100.
Cells never seen as water are 0. Written to data/raw/jrc/jrc_occurrence.tif on the DEM grid
(EPSG:32632, 30 m, nearest-neighbour), with SOURCE.json and a receipt.

Run:  python gee/export_jrc.py --config configs/mbo.yaml
"""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

import ee

from floodsource.config import load_config
from floodsource.gee_utils import download_image, gee_project
from floodsource.receipts import sha256_file, write_receipt

ASSET = "JRC/GSW1_4/GlobalSurfaceWater"


def main() -> None:
    ap = argparse.ArgumentParser(description="Export JRC surface-water occurrence")
    ap.add_argument("--config", default="configs/mbo.yaml")
    args = ap.parse_args()
    cfg = load_config(args.config)
    ee.Initialize(project=gee_project())
    img = ee.Image(ASSET).select("occurrence").unmask(0).toByte()
    out = download_image(img, cfg.site.bbox, cfg.site.crs, 30.0, Path("data/raw/jrc/jrc_occurrence.tif"), nodata=255)
    source = {
        "dataset": "JRC Global Surface Water, occurrence band",
        "gee_asset": ASSET,
        "years": "1984-2021 (version 1.4)",
        "bbox_lonlat": list(cfg.site.bbox), "crs": cfg.site.crs, "scale_m": 30.0,
        "resampling": "nearest neighbour (Earth Engine default)",
        "export_script": "gee/export_jrc.py",
        "access_date": date.today().isoformat(),
        "files": {out.name: sha256_file(out)},
    }
    (out.parent / "SOURCE.json").write_text(json.dumps(source, indent=2) + "\n")
    write_receipt("export_jrc", receipts_dir=Path(cfg.outputs.root) / "receipts", config_path=args.config,
                  outputs=[out], parameters={"asset": ASSET, "band": "occurrence"})


if __name__ == "__main__":
    main()
