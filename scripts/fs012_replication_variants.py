"""FS-012 follow-up: why does the WhiteboxTools replication of the owner's paper differ from it?

Replicates Ohanyiri (2026): SRTM clipped to Mbo LGA, fill, 300-cell threshold, with four variants:
flat-area fixing on/off (WhiteboxTools fix_flats) x open water (WBM ocean or river) kept/masked.
Prints stream links per Strahler order (orders 1-7) and the largest flow accumulation inside Mbo.

Run:  python scripts/fs012_replication_variants.py > outputs/tables/fs012_replication_variants.txt
"""
import sys; sys.path.insert(0, "scripts")
import numpy as np, rasterio, geopandas as gpd, whitebox, os
from pathlib import Path
from rasterio.features import rasterize
from floodsource import terrain
from fs012_threshold_comparison import _read
raw = Path("data/raw/dem"); work = Path("data/interim/fs012_variants"); work.mkdir(parents=True, exist_ok=True)
with rasterio.open(raw/"srtm_1arcsec.tif") as r: dem, prof = r.read(1).astype("float32"), r.profile
wbm = rasterio.open(raw/"copernicus_glo30_wbm.tif").read(1)
mbo = gpd.read_file("data/raw/boundaries/mbo_geoboundaries_adm2.geojson").to_crs(prof["crs"])
clip = rasterize(mbo.geometry, out_shape=dem.shape, transform=prof["transform"], fill=0, default_value=1).astype(bool)
prof.update(dtype="float32", nodata=-9999.0, compress="lzw")
def run(name, mask_water, fix_flats):
    d = dem.copy(); d[~clip] = -9999.0
    if mask_water: d[(wbm == 1) | (wbm == 3)] = -9999.0
    src = work/f"{name}_dem.tif"
    with rasterio.open(src, "w", **prof) as o: o.write(d, 1)
    w = whitebox.WhiteboxTools(); w.set_verbose_mode(False); w.set_max_procs(1)
    cond = str((work/f"{name}_cond.tif").resolve())
    w.fill_depressions(str(src.resolve()), cond, fix_flats=fix_flats)
    p = terrain.d8_pointer(cond, work/f"{name}_p.tif"); a = terrain.flow_accumulation(p, work/f"{name}_a.tif")
    s = terrain.extract_streams(a, work/f"{name}_s.tif", 300); o = terrain.strahler_order(p, s, work/f"{name}_o.tif")
    l = terrain.stream_links(p, s, work/f"{name}_l.tif")
    c = terrain.links_by_order(_read(l)[0], _read(o)[0], clip)
    print(f"{name:<34} {[c.get(k,0) for k in range(1,8)]} total={sum(c.values())} maxacc={int(_read(a)[0][clip].max())}")
run("fix_flats, water kept (as before)", False, True)
run("no fix_flats, water kept", False, False)
run("fix_flats, water masked", True, True)
run("no fix_flats, water masked", True, False)
print("paper                              [151, 58, 38, 9, 1] total=257 maxacc=98530")
