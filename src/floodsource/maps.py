"""FS-050: five publication maps with one shared style (PRD §deliverables 2).

1. Sub-catchments and streams          2. Land cover 2016-18 vs 2023-25
3. Curve-number change (ARC II)        4. Runoff screening: how often each sub-catchment is in the top 5
5. Low-lying ground (HAND) and exposure screening downstream of the top 5

Every map has a scale bar, a north arrow and a source-credits line. Coordinates are UTM zone 32N
(EPSG:32632), so grid north is used for the arrow (it differs from true north by well under 1°
here). Wording follows RESEARCH_DESIGN §8: these maps show screening results, not flood extents.
"""

from __future__ import annotations

import argparse
import json
import textwrap
from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import rasterio  # noqa: E402
from matplotlib.colors import BoundaryNorm, ListedColormap  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

from floodsource.config import load_config  # noqa: E402
from floodsource.landcover import CLASSES  # noqa: E402
from floodsource.receipts import write_receipt  # noqa: E402

# Dynamic World's own published class colours, in label order 0-8.
DW_COLOURS = ["#419bdf", "#397d49", "#88b053", "#7a87c6", "#e49635", "#dfc35a", "#c4281b", "#a59b8f", "#b39fe1"]
CREDITS = {
    "dem": "Copernicus DEM GLO-30: produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence "
           "and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved",
    "lga": "Mbo LGA line: geoBoundaries (www.geoboundaries.org), CC BY 4.0, source GRID3",
    "dw": "Land cover: Dynamic World V1, produced for the Dynamic World Project by Google in partnership with National "
          "Geographic Society and the World Resources Institute, CC BY 4.0; contains modified Copernicus Sentinel data",
    "soil": "Soil groups: HYSOGs250m (ORNL DAAC)",
    "rain": "Rainfall: CHIRPS and IMERG",
    "jrc": "Water: Source: EC JRC/Google",
    "pop": "Population: WorldPop (www.worldpop.org) R2025A 2024, CC BY 4.0",
    "bld": "Buildings: Google Open Buildings v3, CC BY 4.0",
}


class Base:
    """Shared rasters and vectors, cropped to the analysis area plus a margin."""

    def __init__(self, processed: Path, outputs: Path, raw: Path, margin_m: float = 1500):
        t = processed / "terrain"
        with rasterio.open(t / "analysis_area.tif") as r:
            self.analysis = r.read(1) == 1
            self.crs, self.transform, self.shape = r.crs, r.transform, r.shape
        rows, cols = np.nonzero(self.analysis)
        x0, y1 = self.transform * (cols.min(), rows.min())
        x1, y0 = self.transform * (cols.max() + 1, rows.max() + 1)
        self.view = (x0 - margin_m, x1 + margin_m, y0 - margin_m, y1 + margin_m)
        l, b, rr, tt = rasterio.transform.array_bounds(*self.shape, self.transform)
        self.extent = (l, rr, b, tt)
        dem = self.read(t / "dem_land.tif").astype(float)
        self.dem = np.where(dem == -9999, np.nan, dem)
        self.hillshade = hillshade(self.dem, self.transform.a)
        self.units = gpd.read_file(outputs / "vectors" / "subcatchments.gpkg")
        self.lga = gpd.read_file(raw / "boundaries" / "mbo_geoboundaries_adm2.geojson").to_crs(self.crs)

    @staticmethod
    def read(path) -> np.ndarray:
        with rasterio.open(path) as r:
            return r.read(1)

    def frame(self, ax, title: str):
        ax.imshow(self.hillshade, extent=self.extent, cmap="Greys_r", vmin=0, vmax=1, alpha=0.9)
        ax.set_xlim(self.view[:2]), ax.set_ylim(self.view[2:])
        ax.set_xticks([]), ax.set_yticks([])
        ax.set_title(title, fontsize=10)

    def show(self, ax, arr, **kw):
        ax.imshow(np.ma.masked_invalid(arr), extent=self.extent, interpolation="nearest", **kw)

    def outlines(self, ax, units=None, labels=True, lw=0.6, colour="black"):
        u = self.units if units is None else self.units[self.units.basin_id.isin(units)]
        u.boundary.plot(ax=ax, color=colour, linewidth=lw)
        if labels:
            for _, row in u.iterrows():
                p = row.geometry.representative_point()
                ax.annotate(str(row.basin_id), (p.x, p.y), fontsize=6, ha="center", va="center")
        self.lga.boundary.plot(ax=ax, color="#7a0177", linewidth=0.9, linestyle="--")


def hillshade(dem: np.ndarray, cell: float, azimuth=315.0, altitude=45.0, z=4.0) -> np.ndarray:
    """Standard hillshade (Horn-style gradient via numpy); z exaggerates the flat coastal relief."""
    d = np.where(np.isnan(dem), np.nanmin(dem), dem) * z
    dy, dx = np.gradient(d, cell)
    slope = np.arctan(np.hypot(dx, dy))
    aspect = np.arctan2(-dx, dy)
    az, alt = np.radians(360 - azimuth + 90), np.radians(altitude)
    hs = np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(az - aspect)
    return np.where(np.isnan(dem), np.nan, np.clip(hs, 0, 1))


def furniture(ax, view, bar_km=2.0):
    """Scale bar (bottom left) and north arrow (top right) in map units (metres)."""
    x0, x1, y0, y1 = view
    w, h = x1 - x0, y1 - y0
    bx, by = x0 + 0.05 * w, y0 + 0.05 * h
    ax.plot([bx, bx + bar_km * 1000], [by, by], color="black", linewidth=3, solid_capstyle="butt")
    ax.text(bx + bar_km * 500, by + 0.015 * h, f"{bar_km:g} km", ha="center", fontsize=7)
    ax.annotate("N", xy=(x1 - 0.06 * w, y1 - 0.05 * h), xytext=(x1 - 0.06 * w, y1 - 0.14 * h),
                ha="center", fontsize=9, fontweight="bold", arrowprops=dict(arrowstyle="-|>", color="black"))


def finish(fig, axes, view, credits: list[str], note: str, path: Path, gap: float = 0.01):
    axes = np.atleast_1d(axes)
    for ax in axes:
        furniture(ax, view)
        ax.set_xlabel(""), ax.set_ylabel("")
    text = note + " UTM zone 32N (EPSG:32632), 30 m grid. Sources: " + "; ".join(CREDITS[c] for c in credits) + "."
    width = int(150 * fig.get_figwidth() / 7)
    y = min(ax.get_position().y0 for ax in axes) - gap
    fig.text(0.02, y, textwrap.fill(text, width), fontsize=5.5, va="top")
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def map_catchments(b: Base, processed: Path, path: Path):
    streams = b.read(processed / "terrain" / "streams.tif") == 1
    fig, ax = plt.subplots(figsize=(7, 7.6))
    b.frame(ax, "Sub-catchments and streams draining Mbo (delineated from the DEM)")
    b.show(ax, np.where(b.analysis, 1.0, np.nan), cmap="Greens", vmin=0, vmax=4, alpha=0.35)
    b.show(ax, np.where(streams, 1.0, np.nan), cmap="Blues", vmin=0, vmax=1.2)
    b.outlines(ax)
    ax.legend(handles=[Patch(color="#c7e9c0", label="Analysis area (land, tidal water masked)"),
                       Patch(color="#2171b5", label="Streams"), Patch(fill=False, label="Sub-catchment (ID)"),
                       Patch(fill=False, edgecolor="#7a0177", linestyle="--", label="Mbo LGA (administrative)")],
              loc="lower right", fontsize=6.5)
    finish(fig, ax, b.view, ["dem", "lga"], f"{len(b.units)} sub-catchments; the LGA line is for location only "
           "and is not a catchment boundary.", path)


def map_landcover(b: Base, raw: Path, periods: list[str], path: Path):
    cmap = ListedColormap(DW_COLOURS)
    norm = BoundaryNorm(np.arange(-0.5, 9.5), 9)
    fig, axes = plt.subplots(1, 2, figsize=(12, 6.8))
    for ax, name in zip(axes, periods):
        lab = b.read(raw / "dynamicworld" / f"dw_{name.replace('-', '_')}_label.tif").astype(float)
        lab[(lab == 255) | ~b.analysis] = np.nan
        b.frame(ax, f"Land cover {name} (pooled dry seasons)")
        b.show(ax, lab, cmap=cmap, norm=norm)
        b.outlines(ax, labels=False, lw=0.4)
    present = [i for i, c in enumerate(CLASSES) if c != "snow_and_ice"]
    fig.legend(handles=[Patch(color=DW_COLOURS[i], label=CLASSES[i].replace("_", " ")) for i in present],
               loc="upper center", ncol=8, fontsize=7,
               bbox_to_anchor=(0.5, axes[0].get_position().y0 - 0.005))
    finish(fig, axes, b.view, ["dw", "dem", "lga"], "Dynamic World mode composites, analysis area only. "
           "Map accuracy is assessed separately (accuracy points, FS-023/FS-024).", path, gap=0.07)


def map_cn_change(b: Base, processed: Path, periods: list[str], mask, path: Path):
    a, c = (b.read(processed / "cn" / f"cn_{p.replace('-', '_')}_arc2.tif").astype(float) for p in periods)
    d = np.where(b.analysis & (a > 0) & (c > 0) & ~mask, c - a, np.nan)
    fig, ax = plt.subplots(figsize=(7, 7.6))
    b.frame(ax, f"Curve-number change, {periods[0]} to {periods[1]} (ARC II)")
    lim = 20
    b.show(ax, np.where(d == 0, np.nan, d), cmap="RdBu_r", vmin=-lim, vmax=lim)
    b.outlines(ax, lw=0.4)
    sm = plt.cm.ScalarMappable(cmap="RdBu_r", norm=plt.Normalize(-lim, lim))
    fig.colorbar(sm, ax=ax, shrink=0.6, label="CN change (CN units; red = more runoff-prone)")
    same = np.sum(d == 0) / np.sum(~np.isnan(d))
    finish(fig, ax, b.view, ["dw", "soil", "dem", "lga"], f"Unchanged cells ({same:.0%} of compared "
           "analysis-area cells) are not coloured. Tidal water and water/vegetation flips are masked (D-033).", path)


def map_hotspots(b: Base, freq: pd.DataFrame, n_runs: int, path: Path):
    u = b.units.merge(freq, left_on="basin_id", right_on="unit", how="left")
    fig, ax = plt.subplots(figsize=(7, 7.6))
    b.frame(ax, "Runoff screening: share of runs in which each sub-catchment ranks in the top 5")
    u.plot(ax=ax, column="top5_share", cmap="YlOrRd", vmin=0, vmax=1, alpha=0.8, edgecolor="black", linewidth=0.5,
           legend=True, legend_kwds={"shrink": 0.6, "label": f"Share of the {n_runs} runs in the top 5 (by depth Q)"})
    for _, row in u.iterrows():
        p = row.geometry.representative_point()
        ax.annotate(f"{row.basin_id}\n(r{row.median_rank:g})", (p.x, p.y), fontsize=5.5, ha="center", va="center")
    b.lga.boundary.plot(ax=ax, color="#7a0177", linewidth=0.9, linestyle="--")
    finish(fig, ax, b.view, ["dw", "soil", "rain", "dem", "lga"], "Labels: sub-catchment ID and (median rank). "
           f"{n_runs} runs = 2 land-cover periods × 3 return periods × 2 λ × 3 ARC × 2 rainfall sources. "
           "A screening ranking of storm runoff depth, not a flood prediction.", path)


def map_exposure(b: Base, processed: Path, raw: Path, summary: dict, conf_min: float, path: Path):
    hand = b.read(processed / "terrain" / "hand.tif")
    units = b.read(processed / "terrain" / "subcatchments.tif")
    top = summary["top_subcatchments"]
    low = np.where(b.analysis & (hand != -9999), np.where(hand <= 2, 2.0, np.where(hand <= 5, 5.0, np.nan)), np.nan)
    in_top = np.isin(units, top)
    zone = np.zeros(hand.shape, bool)
    for t in (2, 5):
        zone |= b.read(processed / "exposure" / f"downstream_zones_top_le_{t}m.tif") == 1
        zone |= in_top & b.analysis & (hand != -9999) & (hand <= t)
    bld = gpd.read_file(raw / "exposure" / "open_buildings_v3_centroids.gpkg")
    bld = bld[bld.confidence >= conf_min].to_crs(b.crs)
    fig, ax = plt.subplots(figsize=(7, 7.6))
    b.frame(ax, "Exposure screening: low-lying ground (HAND) and the top-5 runoff sub-catchments")
    b.show(ax, low, cmap=ListedColormap(["#6baed6", "#c6dbef"]), norm=BoundaryNorm([0, 3, 6], 2), alpha=0.8)
    b.show(ax, np.where(zone, 1.0, np.nan), cmap=ListedColormap(["#d94801"]), alpha=0.85)
    bld.plot(ax=ax, markersize=0.15, color="black", alpha=0.5)
    b.outlines(ax, units=top, lw=1.2, colour="#d94801")
    ax.legend(handles=[Patch(color="#6baed6", label="HAND ≤ 2 m"), Patch(color="#c6dbef", label="HAND 2–5 m"),
                       Patch(color="#d94801", label="Screening zone of the top 5 (≤ 5 m)"),
                       Patch(color="black", label=f"Buildings (confidence ≥ {conf_min:g})")],
              loc="upper left", fontsize=6.5)
    s = summary
    note = (f"At HAND ≤ 2 m the zones hold {s['union_top_people_le_2m']:,.0f} people and "
            f"{s['union_top_buildings_le_2m']} buildings ({s['H3_share_people_in_top_zones_le_2m_of_analysis_area']:.2%}"
            f" of the {s['people_analysis_area']:,.0f} people in the analysis area); at ≤ 5 m, "
            f"{s['union_top_people_le_5m']:,.0f} people and {s['union_top_buildings_le_5m']} buildings. "
            "Low-lying ground is not a flood extent.")
    finish(fig, ax, b.view, ["dem", "jrc", "pop", "bld", "lga"], note, path)


def run(config_path, processed="data/processed", raw="data/raw") -> list[Path]:
    cfg = load_config(config_path)
    processed, raw, outputs = Path(processed), Path(raw), Path(cfg.outputs.root)
    out = outputs / "maps"
    out.mkdir(parents=True, exist_ok=True)
    periods = [cfg.landcover.baseline.name, cfg.landcover.recent.name]
    b = Base(processed, outputs, raw)
    mask = Base.read(processed / "landcover" / "mask_final.tif") == 1
    freq = pd.read_csv(outputs / "tables" / "ranking_frequency.csv")
    n_runs = len(pd.read_csv(outputs / "tables" / "experiments.csv").groupby(["period", "T", "lam", "arc", "source"]))
    summary = json.loads((outputs / "tables" / "exposure_summary.json").read_text())
    paths = [out / f"map{i}_{n}.png" for i, n in enumerate(["catchments", "landcover", "cn_change", "runoff_hotspots",
                                                              "exposure"], start=1)]
    map_catchments(b, processed, paths[0])
    map_landcover(b, raw, periods, paths[1])
    map_cn_change(b, processed, periods, mask, paths[2])
    map_hotspots(b, freq, n_runs, paths[3])
    map_exposure(b, processed, raw, summary, summary["building_confidence_min"], paths[4])
    write_receipt("maps", receipts_dir=outputs / "receipts", config_path=config_path,
                  inputs=[outputs / "tables" / "ranking_frequency.csv", outputs / "tables" / "exposure_summary.json"],
                  outputs=paths, parameters={"credits": CREDITS})
    return paths


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="FS-050 publication maps")
    ap.add_argument("--config", default="configs/mbo.yaml")
    for p in run(ap.parse_args().config):
        print(p)
