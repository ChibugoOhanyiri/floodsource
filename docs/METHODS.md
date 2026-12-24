# Methods (equations, assumptions, units)

Every equation here has a worked example in `docs/LEARNING_GUIDE.md`. Verify each formula against the cited source before implementing.

## 1. Terrain and catchments  [CLAUDE, owner reviews]

1. Reproject Copernicus GLO-30 DEM to EPSG:32632, 30 m.
2. Hydrologically condition with WhiteboxTools `BreachDepressionsLeastCost` (fallback `FillDepressions`); record which.
3. D8 flow direction and flow accumulation.
4. Stream extraction with a flow-accumulation threshold (start at 1 km² contributing area; test 0.5 and 2 km²; record choice).
5. Strahler order; compare stream network with owner's SRTM-based paper (count by order, visual overlay).
6. Analysis area: every cell whose water flows into or through Mbo LGA. Sub-catchments: Strahler order-2 basins (the land draining to the downstream end of each order-2 stream), kept if at least half lies in the analysis area (D-022). Land in no basin is one "residual" unit (reported, not ranked). The last cell of each stream has its Strahler order recomputed (D-023).
7. Mask: cells with JRC Global Surface Water occurrence > 50% or Dynamic World `flooded_vegetation`/`water` dominant in both periods, or water in one period and trees/flooded vegetation in the other (tidal edge, D-033), plus any area where flow directions are unreliable (documented visual check). Report masked area.

## 2. Morphometry per sub-catchment  [CLAUDE, owner reviews]

A = area (km²), P = perimeter (km), Lb = basin length (km), L = total stream length (km), N = number of stream segments, H = relief (max − min elevation, km).

How each is measured (`morphometry.py`, 30 m rasters): A = cells × 900 m²; P = outline polygon simplified with a one-cell (30 m) tolerance to remove the raster staircase (raw staircase length also reported); Lb = greatest straight-line distance from the outlet cell to any cell of the sub-catchment (so Re can exceed 1 when the outlet sits in the middle of a broad edge); L = sum of D8 step lengths of stream cells (30 m straight, 42.4 m diagonal); N = stream links (WhiteboxTools `StreamLinkIdentifier`) assigned to the sub-catchment holding most of their cells; H from the original land DEM (`dem_land`). Dd and Fs depend strongly on the stream threshold (1 km²), so they compare sub-catchments with each other, not with studies using other thresholds.

- Drainage density Dd = L / A (km/km²)
- Stream frequency Fs = N / A (per km²)
- Relief ratio Rh = H / Lb
- Elongation ratio Re = (2 / Lb) × √(A / π)
- Circularity ratio Rc = 4πA / P²
- Form factor Rf = A / Lb²

Compound ranking: rank each parameter across sub-catchments. Linear/relief parameters (Dd, Fs, Rh): higher value = higher flood potential = rank 1. Shape parameters (Re, Rc, Rf): higher value = more compact = higher peak potential = rank 1. Compound factor = mean rank. (Document the direction choices; literature varies.) Re = (2/√π)·√Rf, so Re and Rf always rank identically and shape is counted twice; a check ranking without Rf is reported alongside (D-026). The residual unit is not ranked.

## 3. Land cover  [CLAUDE exports; CHIBUGO assesses]

- Dynamic World V1, dry-season composites (1 Nov – 31 Mar) for two periods, each pooling two dry seasons (D-027): 2016–18 (1 Nov 2016 – 31 Mar 2017 and 1 Nov 2017 – 31 Mar 2018) and 2023–25 (1 Nov 2023 – 31 Mar 2024 and 1 Nov 2024 – 31 Mar 2025). Images from the same day are merged first (daily mosaics). Per pixel: mode of `label` over clear days at 10 m, then majority to 30 m. Every analysis-area cell has at least 3 clear days in both periods (median 6). Record valid-observation counts.
- Reclassify to CN groups (see table in §5): one Dynamic World class = one TR-55 cover group (`landcover.py`). Outputs: from→to change table in km² over the analysis area, class shares per unit, final mask (JRC > 50% or water/flooded vegetation in both periods).
- **Accuracy assessment [CHIBUGO]:** stratified random sample, ~100 points per year (minimum 10 per class), labelled by the owner using high-resolution imagery (Google Earth historical imagery) for the matching season. Points (`sampling.py`, seed in config): each class with ≥ 10 cells gets 10, the rest in proportion to area; labelling is blind (map class kept in a separate key file). Classes with fewer than 10 cells are not assessed (grass in 2023–25). How-to: `outputs/accuracy/README.md`. Confusion matrix, overall accuracy, producer's and user's accuracy, Cohen's Kappa. Report honestly.

## 4. Hydrologic soil groups  [CLAUDE]

HYSOGs250m (Ross et al., 2018). Dual groups (A/D, B/D, C/D, D/D): use the undrained group (D) as default; test drained group in a sensitivity note if time allows. Resample to 30 m with nearest neighbour. Codes (from the R script shipped with the data): 1–4 = A–D; 11–14 = A/D, B/D, C/D, D/D. Land cells with no HYSOGs value take the nearest cell's code (D-028).

## 5. Curve numbers  [CHIBUGO writes the CN raster function]

Lookup from TR-55 tables (AMC II), mapped from Dynamic World classes. All values verified against TR-55 (1986), Tables 2-2a to 2-2c (D-032); table in `configs/cn_lookup_tr55.csv`:

| Dynamic World class | TR-55 cover used | A | B | C | D |
|---|---|---|---|---|---|
| trees | Woods, good condition | 30 | 55 | 70 | 77 |
| shrub_and_scrub | Brush, fair | 35 | 56 | 70 | 77 |
| grass | Pasture/grassland, fair | 49 | 69 | 79 | 84 |
| crops | Row crops, straight row, good | 67 | 78 | 85 | 89 |
| built | Urban, 65% impervious (1/8 acre lots) | 77 | 85 | 90 | 92 |
| bare | Newly graded / bare soil | 77 | 86 | 91 | 94 |
| flooded_vegetation | Woods, good (mangrove / swamp forest; D-031). Masked where water or flooded vegetation in both periods | 30 | 55 | 70 | 77 |
| water | Impervious, 98 (masked where water or flooded vegetation in both periods) | 98 | 98 | 98 | 98 |
| snow_and_ice | not present | — | — | — | — |

Area-weighted CN per sub-catchment: CN̄ = Σ(CNᵢ × Aᵢ) / ΣAᵢ (excluding masked cells). `cn.py` writes the ARC II CN rasters, CN̄ per unit for ARC I/II/III, and the number of cells per CN value in each unit (used for per-pixel runoff).

Antecedent runoff condition (ARC/AMC) I and III: NEH Part 630 Chapter 10 (July 2004), Table 10-1, applied per cell to the whole-number ARC II CN (`configs/neh630_table10_1_arc.csv`). Example: CN 74 → 55 (I) and 88 (III). The Chow et al. (1988) equations in the original plan are not used (D-032).

## 6. Design storms  [CHIBUGO writes the Gumbel fit]

- Sub-catchment-mean daily rainfall from CHIRPS (1991–2025) and IMERG (2001–2025, aggregated to daily, Lagos local day), one series per sub-catchment (D-008), plus one for the residual unit. Area-weighted mean by sampling the rainfall grid at 1 km inside each unit. IMERG daily total = sum of half-hourly rates (mm/hr) × 0.5 h over the Lagos local day (23:00–23:00 UTC). Series: `outputs/tables/rainfall/` (`gee/export_rainfall.py`). Rainfall pixels (CHIRPS ~5.5 km, IMERG ~11 km) are larger than many sub-catchments, so neighbouring series are highly correlated, and with IMERG some are identical (D-029).
- Annual maximum series (AMS) per sub-catchment per source.
- Gumbel (EV1), method of moments: x_T = μ + K_T σ, with K_T = −(√6/π) [0.5772 + ln(ln(T / (T − 1)))].
- T = 2, 10, 25 years. Report sample size and note that 25-year estimates from ~25–35 years of data are uncertain.
- Note: catchment-mean satellite rainfall smooths local extremes; design storms are indicative.
- Annual maxima are calendar-year maxima of daily totals (`rainfall_freq.py`). Results across 20 units (median, min–max): CHIRPS T2 91.4 (86.0–101.5) mm, T10 127.4 (115.4–142.2), T25 146.0 (130.1–163.4); IMERG T2 91.4 (85.7–109.5), T10 122.6 (114.0–144.0), T25 137.3 (126.7–161.4) (`outputs/tables/design_storms_summary.json`).

## 7. Runoff  [CHIBUGO writes the runoff function]

Units: millimetres.

- S = 25400 / CN − 254
- Iₐ = λ S
- Q = (P − Iₐ)² / (P − Iₐ + S) if P > Iₐ, else Q = 0
- Volume V (m³) = Q (mm) / 1000 × A (m²)

λ = 0.05 requires adjusting S because published CN tables assume λ = 0.20. The relation is a power law, S₀.₀₅ = 1.33 × S₀.₂₀^1.15 with S in **inches** (Woodward et al., 2003, eq. 8; verified, D-032). Because it is a power law, the constant changes if S is in mm: compute S in inches from CN (S = 1000/CN − 10), apply, convert to mm (× 25.4). Order: ARC conversion first (Table 10-1 assumes λ = 0.20), then λ conversion. The 1.42 linear factor is withdrawn (D-007).

Compute Q per pixel, then area-average per sub-catchment (do not compute Q from the average CN; record this choice and optionally compare).

## 8. HAND and exposure  [CLAUDE computes HAND; CHIBUGO writes exposure counts]

- HAND (height above nearest drainage) = a cell's height minus the height of the first drainage cell its water reaches. Computed in `hand.py` from the conditioned DEM and the project's own D8 flow directions (the same ones used for streams and sub-catchments). Drainage = streams (1 km² threshold) plus open water (DEM water-body mask ocean/lake/river, JRC occurrence > 50%). Land cells on the edge of masked water have no D8 direction; if they touch open water they drain into the lowest touching drainage cell (D-025). Negative values (land lower than the water beside it) are set to 0.
- Low-lying ground: HAND ≤ 2 m and HAND ≤ 5 m (two thresholds).
- Downstream zone of a sub-catchment: stream cells and their HAND-defined low ground from the sub-catchment outlet to the coast/estuary, following the flow network. (Simpler fallback: low ground within the sub-catchment and the next downstream sub-catchment; record which.)
- Exposure: sum of WorldPop population and count of Google Open Buildings (centroid inside, confidence ≥ 0.75) within low ground, per sub-catchment, per threshold, per land-cover year (population on the 30 m grid as people per m² × 900 m², so totals are kept: 303,513 vs 303,635 people over the study box in 2024, 0.04% apart, `outputs/tables/exposure_layers_summary.json`; buildings saved at all confidence levels as centroid points, threshold applied in `exposure.py`; buildings and population are fixed layers: WorldPop R2025A 2024 layer (D-027), Google Open Buildings v3 ~2023 snapshot; report both years).

## 9. Optional — satellite check  [PAIR, only if time]

Find the highest CHIRPS daily rainfall date with a Sentinel-1 acquisition over Mbo within 0–2 days. Compare VV backscatter change versus a dry reference on low-HAND versus high-HAND ground. Report as a plausibility check only.

## 10. Uncertainty and ranking analysis  [PAIR]

For each sub-catchment and run: Q (mm), V (m³). Summaries:
- Land-cover effect distribution (across storms, λ, AMC, rainfall source).
- Method spread (λ, rainfall source) for 2023–25 land cover; AMC scenarios reported separately.
- Top-3 / top-5 frequency per sub-catchment across all runs.
- Spearman rank correlation matrix between runs; between morphometric and runoff rankings.
