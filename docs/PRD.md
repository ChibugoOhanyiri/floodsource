# PRD — FloodSource

**Full title:** FloodSource: Runoff Hotspots and Downstream Flood Exposure in Ungauged Catchments — Case study: Mbo, Akwa Ibom State, Nigeria
**Owner:** Chibugo Gods-Favour Ohanyiri
**Status:** Planning
**Target freeze:** 10 January 2027 (applications due 15 January 2027)

## 1. Problem

In much of Nigeria, rivers are not gauged. Nobody measures how much water flows in them. Local and state agencies therefore cannot easily tell which upstream areas produce the most flood water, whether land clearing and building are making it worse, or which communities sit in the path.

Existing studies near Mbo rank sub-basins by drainage shape alone, without land cover or runoff. Curve-number runoff studies in Nigeria usually report a single runoff figure without testing how much it depends on the method's assumptions. Nothing comparable exists for Mbo's coastal catchments beyond the owner's own drainage-network paper.

## 2. What we are building

A small, reusable Python pipeline that, for any catchment defined in a config file:

1. Delineates catchments and sub-catchments from a DEM.
2. Computes drainage morphometry and a morphometric flood ranking.
3. Builds curve-number maps from satellite land cover and soil groups for two years.
4. Derives design storms from satellite rainfall.
5. Estimates storm runoff for every combination of land-cover year, storm, and method assumption.
6. Ranks sub-catchments by runoff and reports how stable that ranking is.
7. Maps low-lying ground (HAND) and counts people and buildings on it downstream of the highest-runoff sub-catchments.
8. Publishes maps, a results table, a STAC catalogue of outputs and a simple 2D web map.

Mbo is the first case study.

## 3. Users and what they need

| User | Need |
|---|---|
| Scholarship and admissions reviewers (WAVES, GEM, CDE, GeoTech, Lund) | A clear research question, sound method, honest limitations, readable code, working links |
| Interviewers | The owner can explain and defend every step |
| Hypothetical local planner | A ranked list: which sub-catchments to watch, which communities sit below them |
| Another analyst | Can rerun the pipeline on a new catchment by editing one config file |

## 4. Goals and success metrics

| Goal | Measure of success |
|---|---|
| Answer the research question | Results table with runoff per sub-catchment, for both land-cover years, all storms, all uncertainty runs |
| Quantify uncertainty | Land-cover effect compared against the spread from λ, AMC and rainfall source |
| Exposure screening | People and building counts on low-HAND ground, across two HAND thresholds and both years |
| Reproducibility | A stranger can regenerate all outputs from cached inputs with documented commands; tests pass |
| Reuse | Changing `configs/<site>.yaml` is enough to run a new catchment (demonstrated with a dry run on a second small test area or synthetic DEM) |
| Ownership | All [CHIBUGO] tickets written by the owner and recorded in CONTRIBUTIONS.md |
| Communication | README understandable in 60 seconds; report of 5–8 pages; maps publication-quality |

## 5. Non-goals (explicitly out of scope)

- Flood inundation mapping, flood depth, or flood timing/peak discharge.
- Calibrated hydrological modelling (no discharge data exists).
- Tidal, backwater or coastal surge modelling.
- 3D visualisation, digital twin, React front end, CesiumJS.
- Deep learning or custom land-cover classifiers.
- Any claim that specific places flooded.

## 6. Deliverables

1. GitHub repository `floodsource` with code, tests, configs, README, docs.
2. Maps (PNG + COG): catchments and streams; land cover 2016–18 vs 2023–25; CN change; runoff hotspots; HAND with exposure.
3. Results table (`outputs/tables/subcatchment_results.csv`) and uncertainty table.
4. Research report (`REPORT.md`, 5–8 pages).
5. STAC catalogue of output rasters.
6. 2D interactive web map (Leaflet or MapLibre, static, GitHub Pages).
7. Learning record: owner can answer every question in `docs/LEARNING_GUIDE.md`.

## 7. Milestones

| ID | Milestone | Target date |
|---|---|---|
| M0 | Repo, environment, config, data access working | 22 Dec |
| M1 | Terrain: catchments, streams, morphometry, HAND | 27 Dec |
| M2 | Land cover 2016–18 and 2023–25 + owner accuracy assessment | 31 Dec |
| M3 | Soils, CN maps, design storms, runoff runs | 4 Jan |
| M4 | Uncertainty analysis, rankings, exposure | 7 Jan |
| M5 | Report, maps, STAC, web map, release, clean-clone check | 10 Jan |

## 8. Risks and planned pivots

| Risk | Signal | Pivot |
|---|---|---|
| DEM flow paths unreliable in flat coastal/mangrove land | Streams run parallel, loop, or cross the estuary | Mask tidal/mangrove zone (JRC water + Dynamic World flooded vegetation); analyse only inland sub-catchments; record in DECISIONS |
| Too few sub-catchments to rank meaningfully | < 6 sub-catchments after masking | Use stream-order-2 sub-catchments or a fixed flow-accumulation threshold |
| Cloud gaps in Dynamic World | > 20% of area with fewer than 3 clear days | Happened (2025/26: 98%); resolved by pooling two dry seasons per period (D-027) |
| Owner accuracy assessment shows poor land cover (< 70% OA) | Confusion matrix | Merge confused classes into CN-relevant groups; report it honestly |
| HYSOGs download blocked or slow | Earthdata access fails | Derive HSG from SoilGrids texture using the HYSOGs rules; record in DECISIONS |
| Time overrun | M3 not done by 5 Jan | Drop IMERG comparison and web map; keep core runoff + exposure + report |
| WorldPop year mismatch | Resolved (D-010, D-027): R2025A 2024 layer, middle of the 2023–25 period | If R2025A fails, use latest available year; state it; exposure is relative screening |

## 9. Definition of done (project)

- All M0–M5 tickets closed, tests passing.
- Every number in README and REPORT traceable to a file.
- Limitations section complete.
- CONTRIBUTIONS.md accurate.
- Clean clone reproduces outputs from cached inputs.
- Owner has rehearsed `docs/LEARNING_GUIDE.md` questions without notes.
