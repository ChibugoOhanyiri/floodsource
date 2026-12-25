"""Rerun every processing stage, in order, from the cached inputs in data/raw/.

    python scripts/run_pipeline.py                 # all stages
    python scripts/run_pipeline.py --from cn       # from one stage onwards

The Earth Engine downloads (gee/export_*.py) and the accuracy-point draw (floodsource.sampling) are
NOT run: downloads need an Earth Engine account, and redrawing the points would overwrite the
owner's labels in outputs/accuracy/. Each stage writes its own receipt in outputs/receipts/.
"""

import argparse
import subprocess
import sys

STAGES = ["terrain", "catchments", "hand", "morphometry", "soils", "landcover", "cn", "rainfall_freq",
          "experiments", "ranking", "exposure", "accuracy", "maps", "stac_out", "webmap"]

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", default="configs/mbo.yaml")
    ap.add_argument("--from", dest="start", choices=STAGES, default=STAGES[0])
    args = ap.parse_args()
    for stage in STAGES[STAGES.index(args.start):]:
        print(f"== {stage}", flush=True)
        done = subprocess.run([sys.executable, "-m", f"floodsource.{stage}", "--config", args.config])
        if done.returncode != 0:
            sys.exit(f"stage {stage} failed (exit {done.returncode})")
    print("all stages finished")
