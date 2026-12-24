# Architecture

## Principles

Small, readable, config-driven, reproducible. Each stage reads files and writes files plus a receipt. Any stage can be rerun alone.

## Repository layout

```
floodsource/
├── LICENSE                  # MIT
├── README.md
├── REPORT.md                  # written in M5
├── STATUS.md
├── environment.yml
├── configs/
│   ├── mbo.yaml               # case study
│   └── test_synthetic.yaml    # tiny synthetic catchment for tests and reuse demo
├── scripts/                   # one-off checks (e.g. fs005_bbox_check.py)
├── gee/                       # Earth Engine export scripts (Python API)
│   ├── export_dem.py
│   ├── export_jrc.py
│   ├── export_dynamicworld.py  # dry-season mode composites + clear-day counts
│   ├── export_rainfall.py      # daily CHIRPS / IMERG per sub-catchment
│   └── export_worldpop_buildings.py  # population (people-preserving 30 m) + building centroids
├── src/floodsource/
│   ├── __init__.py
│   ├── config.py              # load + validate YAML (pydantic)
│   ├── receipts.py            # write stage receipts with hashes
│   ├── terrain.py             # conditioning, flow, streams, Strahler, links (WhiteboxTools)
│   ├── catchments.py          # analysis area, sub-catchments, water mask
│   ├── hand.py                # HAND (height above nearest drainage), own D8 + coast rule
│   ├── morphometry.py         # parameters + compound ranking
│   ├── landcover.py           # reclassify DW, change stats
│   ├── sampling.py            # stratified random points for the accuracy check (blind)
│   ├── accuracy.py            # [CHIBUGO] confusion matrix, OA, PA, UA, Kappa
│   ├── population.py          # people-preserving regridding of population counts
│   ├── soils.py               # HSG resample, dual-group handling
│   ├── cn.py                  # [CHIBUGO] CN raster, AMC conversion, area-weighting
│   ├── rainfall_freq.py       # [CHIBUGO] annual maxima, Gumbel fit
│   ├── runoff.py              # [CHIBUGO] S, Ia, Q, volume, lambda handling
│   ├── experiments.py         # factorial runs, results table
│   ├── ranking.py             # top-k frequency, Spearman
│   ├── exposure.py            # [CHIBUGO] population + building counts on low HAND
│   ├── maps.py                # static maps (matplotlib)
│   ├── stac_out.py            # STAC catalogue of outputs (pystac)
│   └── cli.py                 # `floodsource run --config configs/mbo.yaml --stage all`
├── tests/
├── data/                      # git-ignored raw/ and processed/
├── outputs/
│   ├── receipts/
│   ├── tables/
│   ├── maps/
│   ├── cogs/
│   └── stac/
├── web/                       # static 2D map (Leaflet), GitHub Pages
└── docs/
```

## Pipeline stages

| Stage | Inputs | Outputs |
|---|---|---|
| `terrain` | DEM | conditioned DEM, flow dir, flow acc, streams, Strahler, sub-catchments (GeoPackage), mask, HAND |
| `morphometry` | streams, sub-catchments, DEM | `morphometry.csv`, compound ranks |
| `landcover` | DW composites | CN-group rasters 2016–18 and 2023–25, change matrix |
| `accuracy` | owner's labelled points (CSV) | confusion matrices, metrics JSON |
| `soils` | HYSOGs | HSG raster aligned to DEM grid |
| `cn` | CN groups, HSG, lookup table | CN rasters (AMC I/II/III, both years), sub-catchment CN̄ |
| `rainfall` | CHIRPS/IMERG daily series | AMS, design storms table |
| `runoff` | CN rasters, design storms | Q rasters (selected), per-sub-catchment Q and V for all 72 runs |
| `ranking` | runoff results, morphometry | robustness table, Spearman matrix |
| `exposure` | HAND, sub-catchments, WorldPop, buildings | exposure table |
| `publish` | outputs | maps, COGs, STAC catalogue, web data |

## Config schema (example in `configs/mbo.yaml`)

Study area (bbox or polygon), CRS, DEM source, stream threshold, sub-catchment order, mask rules, land-cover windows, CN lookup table path, λ values, AMC levels, rainfall sources and years, return periods, HAND thresholds, exposure datasets, output paths.

## Receipts

`outputs/receipts/<stage>.json`: stage, timestamp, git commit, config hash, input files with SHA-256, parameters, output files with SHA-256, software versions.

## Testing

- Unit tests per calculation module with hand-calculated values (see LEARNING_GUIDE worked examples).
- Synthetic catchment test: tiny DEM where the correct basins and HAND are known.
- Integration test: full pipeline on `test_synthetic.yaml` in < 1 minute.
- STAC test: every asset href resolves.

## Web map

Static Leaflet page: basemap; layers for sub-catchments (coloured by runoff rank), CN change, HAND ≤ 2 m / ≤ 5 m, exposure points summary; a side panel showing each sub-catchment's numbers and uncertainty range; a visible limitations note.
