# Backlog

Tags: **[CLAUDE]** Claude implements · **[CHIBUGO]** owner writes (Claude hints/reviews only) · **[PAIR]** owner drives.
Estimates are owner hours (for [CLAUDE] tickets: owner review time).

## M0 — Setup (target 22 Dec)

- [x] **FS-001 [CLAUDE]** Repo skeleton per ARCHITECTURE, `environment.yml` pinned, `pytest` running, `.gitignore`. *AC:* `conda env create` + `pytest` pass on owner's Mac. (0.5 h)
- [x] **FS-002 [CLAUDE]** `config.py` with pydantic validation; `configs/mbo.yaml` and `test_synthetic.yaml`. *AC:* invalid config gives clear error; tests. (0.5 h)
- [x] **FS-003 [CLAUDE]** `receipts.py` (hashes, git commit, params). *AC:* receipt written for a dummy stage; test. (0.3 h)
- [x] **FS-004 [PAIR]** Earth Engine authentication and project; Earthdata login for HYSOGs. *AC:* owner can run a 1-line GEE test. (1 h)
- [x] **FS-005 [PAIR]** Define analysis bbox around Mbo with margin to capture contributing catchments; record in DECISIONS. *AC:* bbox in config; map preview. (0.5 h)

## M1 — Terrain (target 27 Dec)

- [x] **FS-010 [CLAUDE]** `gee/export_dem.py` (GLO-30 + SRTM). *AC:* rasters in `data/raw/` with SOURCE.json. (0.3 h)
- [x] **FS-011 [CLAUDE]** `terrain.py`: conditioning, D8, accumulation, streams, Strahler. *AC:* synthetic test passes; Mbo outputs produced. (1 h)
- [x] **FS-012 [PAIR]** Choose stream threshold (0.5/1/2 km²) and compare network with owner's SRTM paper (counts by order + overlay). *AC:* decision recorded with figure. (1.5 h)
- [x] **FS-013 [CLAUDE]** Outlets, sub-catchments, tidal/mangrove mask. *AC:* GeoPackage of sub-catchments; masked area reported. (1 h)
- [x] **FS-014 [CLAUDE]** HAND (`ElevationAboveStream`). *AC:* HAND raster; synthetic test with known values. (0.5 h)
- [x] **FS-015 [CLAUDE]** `morphometry.py` + compound ranking. *AC:* CSV; unit tests on a known polygon. Owner reviews ranking directions. (1 h)
- [x] **FS-016 [PAIR]** Visual quality check of streams and basins in flat zones; apply pivot if needed. *AC:* notes + screenshots in DECISIONS. (1 h)

## M2 — Land cover (target 31 Dec)

- [x] **FS-020 [CLAUDE]** `gee/export_dynamicworld.py` dry-season mode composites + valid-observation counts. *AC:* two rasters + count rasters. (0.3 h)
- [x] **FS-021 [CLAUDE]** `landcover.py` reclassification + change matrix. *AC:* change table (km²). (0.5 h)
- [x] **FS-022 [CLAUDE]** Generate stratified random sample points (~100/year, ≥10/class) as CSV/KML for labelling. (0.3 h)
- [ ] **FS-023 [CHIBUGO]** Label sample points in Google Earth historical imagery. *AC:* labelled CSVs. (4–5 h)
- [ ] **FS-024 [CHIBUGO]** `accuracy.py`: confusion matrix, OA, PA, UA, Kappa + tests. *AC:* metrics JSON; tests with a textbook confusion matrix. (2 h)

## M3 — Soils, CN, rainfall, runoff (target 4 Jan)

- [x] **FS-030 [CLAUDE]** `soils.py`: HYSOGs clip, resample, dual-group rule. (0.5 h)
- [ ] **FS-031 [CHIBUGO]** Verify CN lookup table against TR-55; record in DECISIONS. (1 h)
- [ ] **FS-032 [CHIBUGO]** `cn.py`: CN raster from groups × HSG, AMC conversions, area-weighted CN̄ + tests. *AC:* tests with hand-calculated values. (3 h)
- [x] **FS-033 [CLAUDE]** `gee/export_rainfall.py`: catchment-mean daily CHIRPS and IMERG series. (0.5 h)
- [ ] **FS-034 [CHIBUGO]** `rainfall_freq.py`: annual maxima + Gumbel (method of moments) + tests. *AC:* matches a worked example. (2–3 h)
- [ ] **FS-035 [CHIBUGO]** `runoff.py`: S, Iₐ, Q, V, λ handling + tests. *AC:* textbook values reproduced; Q = 0 when P ≤ Iₐ. (2 h)
- [x] **FS-036 [CLAUDE]** `experiments.py`: 72-run factorial per sub-catchment → results table. (1 h)

## M4 — Analysis and exposure (target 7 Jan)

- [ ] **FS-040 [PAIR]** `ranking.py`: top-k frequency, Spearman, morphometric vs runoff. (1.5 h)
- [x] **FS-041 [CLAUDE]** `gee/export_jrc.py` + `gee/export_worldpop_buildings.py`. (0.3 h)
- [ ] **FS-042 [CHIBUGO]** `exposure.py`: people and buildings on HAND ≤ 2 m / ≤ 5 m downstream of top sub-catchments + tests. (3 h)
- [ ] **FS-043 [PAIR]** Interpret results against H1–H4; draft findings. (2 h)
- [ ] **FS-044 [PAIR] optional** Sentinel-1 plausibility check. (2–3 h, skip if behind)

## M5 — Publish (target 10 Jan)

- [ ] **FS-050 [CLAUDE]** `maps.py`: 5 publication maps (consistent style, scale bar, north arrow, source credits). (1 h review)
- [ ] **FS-051 [CLAUDE]** `stac_out.py` + COGs + test that all hrefs resolve. (0.5 h)
- [ ] **FS-052 [CLAUDE]** Static web map in `web/`, GitHub Pages. (0.5 h)
- [ ] **FS-053 [PAIR]** REPORT.md (5–8 pages): question, data, method, results, limitations, contributions. (4 h)
- [ ] **FS-054 [PAIR]** README final with results table and figure. (1 h)
- [ ] **FS-055 [CLAUDE]** Clean-clone reproduction check from cached inputs; fix gaps. (0.5 h)
- [ ] **FS-056 [CHIBUGO]** Rehearse LEARNING_GUIDE questions aloud without notes. (2 h)
- [ ] **FS-057 [PAIR]** Release v1.0, update CV wording from real results. (0.5 h)

**Estimated owner time:** ~45–50 h including review. If behind on 5 Jan: drop FS-044, IMERG (keep CHIRPS only), and FS-052.

## Definition of done (per ticket)

Tests pass · receipt written (pipeline stages) · STATUS.md and CONTRIBUTIONS.md updated · no new numbers without a source file · plain-English summary given to owner.
