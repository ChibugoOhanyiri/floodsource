"""FS-015 map: morphometric priority of each sub-catchment (1 = highest; for checking, not final style)."""

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio

base = "data/processed/terrain"
src = rasterio.open(f"{base}/dem_land.tif")
dem = src.read(1).astype(float)
dem[dem == -9999] = np.nan
l, b, r, t = rasterio.transform.array_bounds(*dem.shape, src.transform)
sub = gpd.read_file("outputs/vectors/subcatchments.gpkg").merge(
    pd.read_csv("outputs/tables/morphometry.csv")[["basin_id", "priority"]], on="basin_id")
mbo = gpd.read_file("data/raw/boundaries/mbo_geoboundaries_adm2.geojson").to_crs(src.crs)

fig, ax = plt.subplots(figsize=(10, 10))
ax.imshow(dem, extent=(l, r, b, t), cmap="Greys_r", vmin=0, vmax=50)
sub.plot(ax=ax, column="priority", cmap="viridis", edgecolor="black", linewidth=0.6, legend=True,
         legend_kwds={"label": "morphometric priority (1 = highest)", "shrink": 0.6})
for _, row in sub.iterrows():
    p = row.geometry.representative_point()
    ax.annotate(f"{row.basin_id}\n#{row.priority}", (p.x, p.y), fontsize=7, ha="center", color="white")
mbo.boundary.plot(ax=ax, color="red", linewidth=1.2)
ax.set_xlim(l, r), ax.set_ylim(b, t)
ax.set_title("FS-015: compound morphometric priority (label: basin id, #priority); red = Mbo LGA")
fig.savefig("outputs/maps/fs015_morphometry.png", dpi=120, bbox_inches="tight")
