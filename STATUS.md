# Status

**Phase:** M4 Analysis and exposure
**Last updated:** 2026-12-24
**Freeze date:** 2027-01-10

| Milestone | Target | Status |
|---|---|---|
| M0 Setup | 22 Dec | Done (24 Dec) |
| M1 Terrain | 27 Dec | Done (24 Dec) |
| M2 Land cover | 31 Dec | Done (accuracy: D-037) |
| M3 Soils, CN, rainfall, runoff | 4 Jan | Done (24 Dec) |
| M4 Analysis and exposure | 7 Jan | In progress (FS-040, FS-041, FS-042 done; FS-043 next) |
| M5 Publish | 10 Jan | Not started |

## Next up
FS-056 owner rehearsal of LEARNING_GUIDE questions; FS-057 CV wording from the real results (release done).

## Blockers
None.

## Waiting on owner
- FS-015: review the morphometric ranking directions and whether to drop Rf (D-026).

## Notes
- 2026-12-20: Plan review done; owner decisions D-007 to D-014 recorded (λ 0.05 to verify, per-sub-catchment storms, AMC as scenario, WorldPop R2025A 2026 layer, 2016/17 check rule, own repo, Miniforge, 2025/26 "after" season).
- 2026-12-20: FS-001 done. Miniforge 26.9.4 installed via Homebrew. `conda env create -f environment.yml` and `pytest` pass (15 tests) on the owner's Mac (M5 Pro, macOS 26.5.1). Versions pinned.
- WhiteboxTools v2.4.0 is downloaded by the `whitebox` package on first use (needs internet). Record in the FS-011 receipt.
- 2026-12-20: FS-002 done. `config.py` checks every setting in `configs/*.yaml`; 34 tests pass. Branches are stacked: main → fs-001-skeleton → fs-002-config (not merged; owner to review).
- 2026-12-20: FS-003 done. `receipts.py` writes stage receipts with SHA-256 fingerprints, git commit, config hash, parameters and versions; 40 tests pass. Branch fs-003-receipts stacked on fs-002-config.
- 2026-12-20: FS-001 to FS-003 merged into main. MIT licence added. Local working notes kept out of the repo (removed from history before the first push, as in the STAC project). Public repo: https://github.com/ChibugoOhanyiri/floodsource (owner approved).
- 2026-12-24: FS-004 Earth Engine part done: owner's existing EE project (registered earlier for the STAC project) works from the floodsource environment. Test counted 26,076 tiles in `COPERNICUS/DEM/GLO30`, but that asset is deprecated; switched to `COPERNICUS/DEM/GLO30_2024_1` (D-015), 1 tile over the Mbo box. Earthdata account still to do.
- 2026-12-24: FS-004 done. Owner created a NASA Earthdata account; sign-in worked on the ORNL DAAC direct-download link, which started downloading the HYSOGs250m bundle (~545 MB) to the owner's Downloads. To be moved to `data/raw/hysogs/` with SOURCE.json in FS-030.
- 2026-12-24: HYSOGs250m bundle moved from Downloads to `data/raw/hysogs/`, unzipped, SOURCE.json with SHA-256 written (zip passed integrity test).
- 2026-12-24: FS-005 check run. Proposed box `[8.08, 4.53, 8.35, 4.81]` (D-018), owner approved; written to the config. FS-005 done. M0 complete.
- 2026-12-24: FS-010 done. `gee/export_dem.py` exports Copernicus GLO-30 (2024_1) heights + water mask and SRTM, 30 m, EPSG:32632, 1034 x 1001 cells, identical grids. Two bugs found and fixed before use: mosaic lost its grid so bilinear output was all zeros; water mask treated land (0) as no-data. Added a flat-DEM check. On land, GLO30 minus SRTM: median -2.06 m (5th-95th percentile -8.7 to 1.5 m); 11.6% of land below 5 m (GLO30).
- 2026-12-24: FS-011 done. `terrain.py` + 6 synthetic tests. Mbo run (1 km², breach): stream length by Strahler order (cells x 30 m, approximate) 1: 271.6 km, 2: 105.6 km, 3: 37.0 km, 4: 9.8 km (whole study box, `outputs/tables/terrain_summary.json`).
  - Known WhiteboxTools quirk: the outlet cell of a stream is reported one Strahler order higher (seen on a synthetic single channel). One cell per outlet; mention when comparing counts by order (FS-012).
  - One unexplained WhiteboxTools failure (fill returned 0 but wrote no file) in one test run; not reproduced in 60 direct runs or 15 test runs. Errors now include WhiteboxTools messages.
  - For FS-016 visual check: straight parallel streams on flat land north-east of the estuary (likely flat-area artefact; FS-013 mask should remove most); long east-west stripes in the DEM in the southern band (beach ridges or DEM artefact: not yet known).
- 2026-12-24: Found WhiteboxTools breaching was not repeatable with several processors; now single-processor and byte-identical on rerun (D-019). Terrain stream lengths by order now 255.5 / 97.6 / 34.0 / 8.2 km (orders 1-4, whole box, after D-023); the earlier FS-011 numbers came from one random multi-processor run.
- 2026-12-24: FS-012 done. Threshold 1 km² provisional (D-020); owner's paper compared by pattern, counts not comparable across software (D-021).
- 2026-12-24: FS-013 done. 19 order-2 sub-catchments (D-022) cover 171.1 of 350.2 km² analysis area; 179.1 km² residual. Fixed a WhiteboxTools last-cell order bug that had created 31 fake basins (D-023). Map: `outputs/maps/fs013_subcatchments.png`.
  - For FS-016: sub-catchments 41, 42, 43 (south-west) drain east along the DEM's east-west stripes (beach-ridge swales or DEM artefact?); land south-west of Mbo's border counted as draining into Mbo through the creeks: check against imagery.
- `conda init zsh` not run yet (needed to type `conda activate floodsource` in a new Terminal). Owner to decide.
- Git: FloodSource is its own repo. The portfolio repo ignores the working copy and links the public repo as a submodule under `published/floodsource`, like the STAC project.
- 2026-12-24: FS-014 done. HAND for all 350.0 km² of analysis land (`outputs/tables/hand_summary.json`, map `outputs/maps/fs014_hand.png`): HAND ≤ 2 m on 54.3 km² (15.5%), ≤ 5 m on 141.9 km² (40.6%); median 6.21 m. WhiteboxTools `ElevationAboveStream` left 10.1 km² of coastal land without HAND, so HAND is computed from our own flow directions with a coast rule (D-025). The southern east-west stripes also show in HAND: check in FS-016.
- 2026-12-24: FS-015 done. Morphometry for 19 sub-catchments (`outputs/tables/morphometry.csv`, map `outputs/maps/fs015_morphometry.png`). Compound priority top 5: basins 21, 32, 28, 40, 34. Elongation ratio and form factor are the same measure in disguise (D-026); without form factor the top 5 is 21, 40, 35, 32, 28.
- 2026-12-24: FS-020 export script built and run (grids match the DEM). Found 2025/26 has no cloud-free Dynamic World data over 84.2% of the analysis area; options measured in `outputs/tables/fs020_dw_coverage_options.csv` (D-027, owner to decide). FS-020 not closed.
- 2026-12-24: FS-030 done. Soil groups on the 30 m grid (`data/processed/soils/`, `outputs/tables/soils_summary.json`): only C and D soils over the analysis area; group D 65.1% with the undrained rule, 35.9% if drained. Gaps (1.74%) filled from the nearest cell (D-028).
- 2026-12-24: FS-033 done. Daily rainfall per sub-catchment and residual unit: CHIRPS 1991–2025 and IMERG 2001–2025 (`outputs/tables/rainfall/`), no gaps. Ready for the owner's FS-034 (annual maxima + Gumbel). Rainfall pixels are coarse: 8 unit pairs share identical IMERG series (D-029).
- 2026-12-24: FS-041 done. WorldPop 2026 (native grid and a people-preserving 30 m grid; totals agree within 0.03%) and Open Buildings v3 centroids (51,233 in the box; 39,118 with confidence ≥ 0.75) in `data/raw/exposure/`. Two bugs caught before use: the first WorldPop image picked was another country's; the sea fill value (-99999) was not tagged as no data. Ready for the owner's FS-042.
- 2026-12-24: D-027 decided (owner delegated): land-cover periods 2016–18 and 2023–25, two dry seasons pooled each; every analysis-area cell has ≥ 3 clear days in both. WorldPop moved to 2024 (303,513 people in the study box). FS-020 done. Flooded vegetation falls 21.3% → 5.1% and trees rise 70.3% → 86.7%: possibly classifier inconsistency, to be tested by the accuracy assessment.
- 2026-12-24: FS-016 done: owner reviewed the three maps, no changes requested; flags kept as limitations (D-030). M1 complete.
- 2026-12-24: FS-021 done. Change table and class shares per unit (`outputs/tables/landcover_*`); final water mask 21.57 km² of the analysis area. Built-up 15.2 → 19.8 km². 55.8 km² flooded vegetation → trees looks like classifier inconsistency; recommendation in D-031.
- 2026-12-24: FS-022 done. 100 blind sample points per period (`outputs/accuracy/`), ≥ 10 per class; grass too rare in 2023–25.
- 2026-12-24: FS-031 done. All CN values verified against TR-55 (1986); λ = 0.05 relation verified in Woodward et al. (2003), so λ = 0.05 stays; ARC I/III from NEH 630 Ch. 10 Table 10-1 instead of the Chow equations (D-032). Flooded vegetation uses the woods row (D-031).
- 2026-12-24: FS-032 done. CN rasters and per-unit CN (`outputs/tables/cn_*`). Tidal-edge cells masked (D-033); CN change per unit −0.09 to +0.86, so the land-cover effect is small.
- 2026-12-24: FS-034 done. Design storms per unit and source (`outputs/tables/design_storms.csv`): median 2-year daily storm 91.4 mm (both sources), 25-year 146.0 (CHIRPS) and 137.3 mm (IMERG).
- 2026-12-24: FS-035 done. `runoff.py`: S, Iₐ, Q, V with λ 0.20 / 0.05 (power law in inches); tests reproduce TR-55 Table 2-1 (e.g. P 5 in, CN 80 -> 2.89 in).
- 2026-12-24: FS-036 done. 72 runs × 20 units (`outputs/tables/experiments.csv`). Example (10-year storm, CHIRPS, ARC II, λ 0.20): Q 53.4–74.5 mm by unit; land-cover change adds 0 to 2.1 mm. Ranking by depth (D-034).
- 2026-12-24: FS-040 done. Rankings and hypothesis summaries (`outputs/tables/ranking_*`, D-035): runoff ranking follows the satellite rainfall gradient (south-west units 41, 43, 42 top in all runs); land-cover effect small (median 0.34 mm) and below method spread in 99.4% of cases; H1 not supported; morphometric and runoff rankings disagree (Spearman −0.71).
- 2026-12-24: FS-042 done. Exposure screening (`outputs/tables/exposure*`, D-036): 137 people and 18 buildings on HAND ≤ 2 m in and downstream of the top-5 runoff sub-catchments (0.18% of the analysis-area population); H3 not supported.
- 2026-12-25: FS-023 done by the owner (200 points labelled). FS-024 run: overall agreement 43% / 48%, area-weighted 58% / 51%; CN difference small (D-037).
- 2026-12-25: FS-051 done. 11 COGs (outputs/cog, 4.0 MB) and a self-contained STAC catalogue (outputs/stac, 12 items, schema-valid, all hrefs resolve).
- 2026-12-25: FS-052 web map built in web/ (Leaflet, opens from disk; GitHub Pages not yet switched on). References verified (docs/REFERENCES.md).
- 2026-12-25: FS-043 findings and FS-053 REPORT.md written (H1 not supported, H2 supported, H3 not supported, H4 rankings disagree).
- 2026-12-25: FS-054 README final. FS-055 reproduction check: fresh clone from GitHub + cached data/raw; 137 tests pass; scripts/run_pipeline.py ran all 15 stages; 74 output files and all 22 processed rasters identical to the originals (sub-catchment GeoPackage: identical attributes and geometry, file metadata differs; fs012 table: identical apart from line endings). Not rerun: Earth Engine downloads, accuracy-point draw, FS-012/013 option scripts.
- 2026-12-25: v1.0 released (owner approved). GitHub Pages on: https://chibugoohanyiri.github.io/floodsource/web/ . Portfolio table updated. Left: FS-056 rehearsal; FS-057 CV wording.
