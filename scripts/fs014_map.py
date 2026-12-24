"""FS-014 map: HAND classes over the analysis area (for checking, not the final map style)."""

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.patches import Patch

base = "data/processed/terrain"
src = rasterio.open(f"{base}/hand.tif")
hand = src.read(1)
analysis = rasterio.open(f"{base}/analysis_area.tif").read(1) == 1
dem = rasterio.open(f"{base}/dem_land.tif").read(1).astype(float)
dem[dem == -9999] = np.nan
l, b, r, t = rasterio.transform.array_bounds(*hand.shape, src.transform)
ext = (l, r, b, t)
mbo = gpd.read_file("data/raw/boundaries/mbo_geoboundaries_adm2.geojson").to_crs(src.crs)
sub = gpd.read_file("outputs/vectors/subcatchments.gpkg")

classes = np.where(analysis & (hand != -9999), np.digitize(hand, [2, 5, 10]), -1).astype(float)
classes[classes < 0] = np.nan
cmap = ListedColormap(["#08306b", "#4292c6", "#c6dbef", "#f7f7f7"])
fig, ax = plt.subplots(figsize=(10, 10))
ax.imshow(dem, extent=ext, cmap="Greys_r", vmin=0, vmax=50)
ax.imshow(classes, extent=ext, cmap=cmap, norm=BoundaryNorm([-0.5, 0.5, 1.5, 2.5, 3.5], 4), interpolation="nearest")
sub.boundary.plot(ax=ax, color="black", linewidth=0.4)
mbo.boundary.plot(ax=ax, color="red", linewidth=1.2)
labels = ["HAND ≤ 2 m", "2–5 m", "5–10 m", "> 10 m"]
ax.legend(handles=[Patch(color=c, label=s) for c, s in zip(cmap.colors, labels)], loc="lower left")
ax.set_xlim(l, r), ax.set_ylim(b, t)
ax.set_title("FS-014: HAND over the analysis area (grey = outside); black = sub-catchments; red = Mbo LGA")
fig.savefig("outputs/maps/fs014_hand.png", dpi=120, bbox_inches="tight")
