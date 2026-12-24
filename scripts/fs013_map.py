"""FS-013 map: sub-catchments, streams, analysis area and Mbo LGA (for checking, not the final map style)."""

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import rasterio

base = "data/processed/terrain"
order = rasterio.open(f"{base}/strahler.tif")
o = order.read(1)
dem = rasterio.open(f"{base}/dem_land.tif").read(1).astype(float)
dem[dem == -9999] = np.nan
analysis = rasterio.open(f"{base}/analysis_area.tif").read(1)
l, b, r, t = rasterio.transform.array_bounds(*o.shape, order.transform)
ext = (l, r, b, t)
sub = gpd.read_file("outputs/vectors/subcatchments.gpkg")
mbo = gpd.read_file("data/raw/boundaries/mbo_geoboundaries_adm2.geojson").to_crs(order.crs)

fig, ax = plt.subplots(figsize=(10, 10))
ax.imshow(dem, extent=ext, cmap="Greys_r", vmin=0, vmax=50)
ax.imshow(np.where(analysis == 1, 1.0, np.nan), extent=ext, cmap="Greens", vmin=0, vmax=3, alpha=0.35)
sub.plot(ax=ax, column="basin_id", cmap="tab20", alpha=0.55, edgecolor="black", linewidth=0.6)
for _, row in sub.iterrows():
    p = row.geometry.representative_point()
    ax.annotate(str(row.basin_id), (p.x, p.y), fontsize=7, ha="center")
ax.imshow(np.where(o >= 2, 1.0, np.nan), extent=ext, cmap="Blues", vmin=0, vmax=1, interpolation="nearest")
mbo.boundary.plot(ax=ax, color="red", linewidth=1.2)
ax.set_xlim(l, r), ax.set_ylim(b, t)
ax.set_title(f"FS-013: {len(sub)} order-2 sub-catchments (1 km² threshold); green = analysis area; red = Mbo LGA")
fig.savefig("outputs/maps/fs013_subcatchments.png", dpi=120, bbox_inches="tight")
