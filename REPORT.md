# FloodSource: runoff and exposure screening of the catchments draining Mbo, Akwa Ibom State, Nigeria

Chibugo Ohanyiri · December 2026 · Code, data receipts and decisions: this repository

## Summary

The project asks which sub-catchments draining Mbo produce the most storm runoff, how robust that ranking is, and how many people and buildings sit on low-lying ground below the highest-runoff sub-catchments. It uses only free satellite and global data, because no river-flow records exist for these catchments. It is a screening study: it ranks and counts, and does not predict flood extents, depths or timing.

Nineteen sub-catchments were delineated from the Copernicus 30 m digital elevation model (DEM). Storm runoff was estimated with the SCS curve-number method in a 72-run factorial experiment: 2 land-cover periods × 3 design storms × 2 initial-abstraction ratios × 3 antecedent-moisture conditions × 2 satellite rainfall products.

Main findings:

1. **The ranking is stable but mostly reflects rainfall.** Three south-western coastal sub-catchments (41, 43, 42) are in the top 5 in all 72 runs. Across sub-catchments, runoff depth follows design-storm rainfall (Spearman 0.92) far more than the curve number (0.14). The rainfall product changes the ranking most (median Spearman 0.776 between CHIRPS and IMERG runs).
2. **Runoff is not concentrated (H1 not supported).** The five highest-volume sub-catchments give 46% of the runoff volume from 49% of the sub-catchment area.
3. **Land-cover change matters less than method choice (H2 supported).** The land-cover effect on runoff depth (median +0.34 mm, +0.59%) is smaller than the spread caused by method choices (median 6.72 mm) in 99.4% of cases. An accuracy check of the land-cover map shows that even the direction of the land-cover effect cannot be confirmed.
4. **Few people live below the top-ranked sub-catchments (H3 not supported).** On ground at most 2 m above the nearest drainage, the screening zones of the top 5 hold 137 people and 18 buildings: 0.18% of the 75,858 people and 0.15% of the 12,194 buildings in the analysis area.
5. **Shape-based and runoff rankings disagree (H4).** The morphometric priority ranking and the runoff ranking are slightly negatively correlated (Spearman −0.143), and their top-5 lists share no sub-catchment.

## 1. Question and hypotheses

Research question: in ungauged coastal catchments, which sub-catchments generate the most flood-producing storm runoff, how robust is that ranking to land-cover change and method uncertainty, and how much population and building stock lies on low-lying ground downstream of them?

- **H1, concentration.** A small number of sub-catchments generate most of the runoff.
- **H2, land cover versus method.** Land-cover change between 2016–18 and 2023–25 increased storm runoff, but the effect may be smaller than the spread from method uncertainty (initial abstraction ratio λ and rainfall source).
- **H3, exposure.** A substantial share of people and buildings sit on low-lying ground downstream of the top-ranked sub-catchments.
- **H4, agreement.** The runoff ranking and the morphometric ranking agree only partly.

A rejected hypothesis is a finding, and is reported as one.

## 2. Context and gap

Curve-number studies in Nigeria have combined land-cover change with soil and rainfall data, for example on the Ofu River (Alfa et al., 2018) and the Karadua River Basin (Samaila et al., 2024), usually reporting one runoff estimate per scenario. Calibration work on the Kainji Dam watershed found a calibrated curve number of 59 at λ = 0.056 against 65 under the conventional λ = 0.2 (Yerima et al., 2024), showing that default assumptions can shift results. In the Cross River region, flood prioritisation has used basin shape and drainage (morphometric) indices without land cover or runoff (Ogarekpe et al., 2020; Efiong and Ebukanson, 2025). For Mbo, the only prior analysis we found is the owner's drainage-network paper (Ohanyiri, 2026). We found no study that ranks Mbo's sub-catchments by runoff, tests the ranking across method choices, or links it to exposure.

## 3. Study area

The analysis area is the set of DEM-derived catchments that drain into or through Mbo Local Government Area (LGA), not the LGA boundary itself, because administrative boundaries are not catchments. It covers 350.2 km² of land on a low-relief coastal plain with estuarine creeks, mangrove and swamp forest. Nineteen sub-catchments (Strahler order-2 basins, 1 km² stream threshold) cover 171.1 km² (49%). The remaining 179.1 km² drains straight into tidal creeks or the estuary; it was modelled as one residual unit but is not ranked. Map 1 shows the layout.

![Map 1: sub-catchments and streams](outputs/maps/map1_catchments.png)

## 4. Data

All inputs are free and global; every download writes a receipt with source, version, access date and file hash (`outputs/receipts/`).

- **Terrain:** Copernicus DEM GLO-30, release 2024_1. It is a surface model, so canopy and buildings raise elevations.
- **Land cover:** Dynamic World V1 (Brown et al., 2022), as the most common class over two pooled dry seasons per period (Nov–Mar 2016/17 and 2017/18; Nov–Mar 2023/24 and 2024/25). Single recent seasons were too cloudy: in 2025/26, 84.2% of the area had no clear observation (D-027).
- **Soils:** HYSOGs250m hydrologic soil groups (Ross et al., 2018). The area is groups C and D only. Dual groups (C/D, D/D) were treated as undrained, giving 65.1% D (D-028).
- **Rainfall:** CHIRPS daily, 1991–2025 (Funk et al., 2015), and IMERG Final V07 half-hourly, 2001–2025 (Huffman et al., 2023), averaged over each sub-catchment.
- **Water:** the DEM water-body mask and JRC Global Surface Water occurrence (Pekel et al., 2016).
- **Exposure:** WorldPop R2025A population for 2024 (Bondarenko et al., 2025) and Google Open Buildings v3 at confidence ≥ 0.75 (Sirko et al., 2021).

## 5. Methods

Full equations are in `docs/METHODS.md`; every judgement call is in `docs/DECISIONS.md`.

**Terrain.** The DEM was conditioned by least-cost breaching. D8 flow directions and accumulation give streams (1 km² threshold) and Strahler orders. WhiteboxTools ran on one processor, because multi-processor runs were not repeatable (D-019). Height above nearest drainage (HAND; Nobre et al., 2011) was computed with the project's own D8 pointer plus a coast/creek-edge rule, because the standard tool left 10.1 km² of coastal land without a value (D-025).

**Curve numbers.** Dynamic World classes were mapped to TR-55 cover types (USDA SCS, 1986), with every value checked against the TR-55 tables (D-032). Flooded vegetation (mangrove, swamp forest) was given the woods curve number (D-031). Cells that were water in both periods, or switched between water and vegetation with the tide, were masked (30.25 km², D-033). Dry (ARC I) and wet (ARC III) values come from NEH Part 630 Chapter 10, Table 10-1 (USDA NRCS, 2004).

**Design storms.** Annual maxima of daily rainfall per sub-catchment were fitted with a Gumbel distribution by the method of moments: x_T = μ + K_T σ, with K_T = −(√6/π)[0.5772 + ln(ln(T/(T−1)))]. For T = 10, K_T = 1.305; so a unit with mean annual maximum 94.1 mm and standard deviation 22.4 mm has a 10-year storm of 94.1 + 1.305 × 22.4 ≈ 123.4 mm. Across units, the median 2-, 10- and 25-year storms were 91.4, 127.4 and 146.0 mm (CHIRPS) and 91.4, 122.6 and 137.3 mm (IMERG). The 25-year values rest on 25–35 years of data and are uncertain.

**Runoff.** Runoff depth was computed per cell and area-averaged per sub-catchment: S = 25400/CN − 254 (mm), Iₐ = λS, Q = (P − Iₐ)² / (P − Iₐ + S) for P > Iₐ. For λ = 0.05, S was converted with S₀.₀₅ = 1.33 S₀.₂₀^1.15, in inches (Woodward et al., 2003). Worked example: with CN 77 and a 91.4 mm storm at λ = 0.20, S = 75.9 mm, Iₐ = 15.2 mm and Q = 38.2 mm. The code reproduces the TR-55 Table 2-1 runoff values. Sub-catchments were ranked by runoff depth, so that large basins do not rank high only because of their size (D-034).

**Experiment.** Each of the 20 units (19 sub-catchments plus the residual) was run 72 times. The **land-cover effect** is Q(2023–25) − Q(2016–18) with everything else fixed. **Method spread** is the range of Q across λ and rainfall source with land cover, storm and moisture fixed. Robustness is measured by how often each sub-catchment is in the top 3 and top 5, and by Spearman rank correlation between runs that differ in one factor.

**Exposure.** For each of the top 5 sub-catchments, the screening zone is the flow path from its outlet to open water, plus low ground (HAND ≤ 2 m or ≤ 5 m) draining onto that path. For three of the five (41, 46, 33), the path ends at the outlet because they drain straight into a creek or the estuary. Following the method's fallback, H3 therefore also counts low ground inside the top 5 (D-036). People and buildings were counted inside the union of these zones.

**Land-cover accuracy.** Two blind samples of 100 points, stratified by map class (at least 10 per class), were labelled by the owner from Google Earth historical imagery for each period's dates, without seeing the map class. Overall agreement, user's and producer's accuracy, Cohen's kappa (Cohen, 1960) and area-weighted overall accuracy were computed. Because some classes share a curve number, agreement was also measured in curve-number units.

## 6. Results

### 6.1 Ranking and its robustness

![Map 4: share of runs in the top 5](outputs/maps/map4_runoff_hotspots.png)

Runoff depth across all units and runs ranged from 8.7 to 127.0 mm. Sub-catchments 41, 43 and 42 are in the top 5 in all 72 runs, and 41 is in the top 3 in all 72. Sub-catchments 46 and 33 complete the top 5 by median rank and appear in it in 64% and 68% of runs. No other sub-catchment is in the top 5 in more than 32% of runs.

Median Spearman correlations between runs that differ in only one factor:

| Factor changed | Median | Minimum |
|---|---|---|
| Rainfall source (CHIRPS vs IMERG) | 0.776 | 0.693 |
| Moisture condition (ARC) | 0.962 | 0.851 |
| Design storm (T) | 0.961 | 0.882 |
| Land-cover period | 0.989 | 0.974 |
| Initial abstraction ratio λ | 0.996 | 0.982 |

The rainfall product is the main source of ranking change; λ and land-cover period barely change ranks. At the 10-year storm (CHIRPS, ARC II, λ 0.20, 2023–25), Spearman correlation between sub-catchment runoff and rainfall is 0.92, against 0.14 with the curve number (D-035). Satellite rainfall pixels are 5–11 km wide (D-029), wider than most sub-catchments, so the ranking largely reflects a smooth regional rainfall gradient towards the south-west coast, not fine differences in land surface.

### 6.2 H1: concentration

The five highest-volume sub-catchments produce 46% of the runoff volume (5th–95th percentile across runs 45–48%) and cover 49% of the sub-catchment area. Runoff volume follows area. **H1 is not supported.**

### 6.3 H2: land-cover change versus method uncertainty

![Map 2: land cover in both periods](outputs/maps/map2_landcover.png)

Dynamic World shows a large shift in the 350.2 km² analysis area: trees from 246.1 to 303.7 km², flooded vegetation from 74.7 to 17.8 km², open water from 11.5 to 4.0 km², and built-up land from 15.2 to 19.8 km². 77.5% of the area is in the same class in both periods. Because flooded vegetation and trees share a curve number, most of this shift does not change runoff: the mean curve number (ARC II) rose only from 75.39 to 75.63 (Map 3).

![Map 3: curve-number change](outputs/maps/map3_cn_change.png)

The land-cover effect on runoff depth had a median of +0.34 mm (+0.59%), with a 5th–95th percentile range of −0.12 to +1.7 mm. Method spread had a median of 6.72 mm (2.08 to 17.27 mm). The land-cover effect was smaller than the method spread in 99.4% of unit, storm and moisture combinations. **The part of H2 saying the effect is smaller than method uncertainty is supported.**

**Land-cover accuracy.** Map class and owner label agreed at 43% of 98 usable points for 2016–18 (2 were unclear) and 48% of 100 points for 2023–25. Kappa was 0.32 and 0.37, and area-weighted overall accuracy 58% and 51%. With 100 points, each overall figure is uncertain by roughly ±10 percentage points. The main confusions were:
- map trees that looked like shrub (9 of 31 and 11 of 36 points);
- map water that looked like flooded vegetation in 2016–18 (8 of 11);
- the small classes (crops, bare, shrub, built), which mostly disagreed.

The owner also found trees, crops and grass hard to tell apart in the imagery. Many of these confusions do not change runoff, because on C and D soils trees, shrub and flooded vegetation share one curve number. In curve-number terms, map and reference gave the same value at 57% and 64% of points, with an area-weighted mean absolute difference of 2.0 and 2.6 curve-number units. For scale: at P = 91.4 mm and λ = 0.20, raising CN from 77 to 79 raises Q from 38.2 to 41.7 mm, about half the median method spread. Two conclusions follow:
- The mapped curve-number increase between periods (+0.24) is smaller than the map's own curve-number error, so **the direction of the land-cover effect cannot be confirmed** (D-037).
- The conclusion that land cover matters less than method choice still holds.

### 6.4 H3: exposure

![Map 5: low-lying ground and screening zones](outputs/maps/map5_exposure.png)

HAND is at most 2 m on 54.3 km² (15.5%) of the analysis land and at most 5 m on 141.9 km² (40.6%). Of the 75,858 people (WorldPop 2024) in the analysis area, 4,664 live on ground with HAND ≤ 2 m.

| Threshold | People in top-5 zones | Buildings in top-5 zones | Share of people in analysis area | Share of buildings in analysis area |
|---|---|---|---|---|
| HAND ≤ 2 m | 137 | 18 | 0.18% | 0.15% |
| HAND ≤ 5 m | 431 | 35 | 0.57% | 0.29% |

The zones hold 2.9% of the people living on ground with HAND ≤ 2 m. The highest-runoff sub-catchments lie in the sparsely settled south-west; 97% of the people on ground with HAND ≤ 2 m live elsewhere in the analysis area. **H3 is not supported.**

### 6.5 H4: morphometric versus runoff ranking

The morphometric compound ranking (drainage density, stream frequency, relief, elongation, circularity and form factors) puts sub-catchments 21, 32, 28, 40 and 34 first. The runoff top 5 is 41, 43, 42, 46 and 33. The lists share no sub-catchment, and the Spearman correlation between the two rankings is −0.143. **H4 is supported in a stronger form than stated:** the two rankings do not agree even partly. Shape indices describe how quickly a basin may deliver water; the runoff ranking here mostly describes where the most rain falls.

## 7. Discussion

Three points matter most for anyone using these results.

First, in this setting the satellite rainfall gradient, not land cover, drives the runoff ranking, and the two rainfall products disagree about it more than any other factor changes it. A runoff ranking is only as good as the rainfall input. Where rain-gauge records exist, they would be the most valuable addition.

Second, the land-cover change reported by Dynamic World is large in area (most of the flooded vegetation became trees) but small in runoff terms, and partly uncertain. The accuracy check suggests that part of the apparent change in mangrove and swamp forest may come from classifier inconsistency rather than real change on the ground. The study cannot settle this; it can show that it does not change the conclusions.

Third, a morphometric ranking alone would have pointed to different sub-catchments. Choosing a method is itself a decision with consequences, which is why the study reports results across runs rather than one best estimate.

## 8. Limitations

- There are no discharge observations, so results are uncalibrated and comparative, not predictive.
- SCS-CN estimates event runoff depth only: no routing, timing, peak flow or inundation.
- The Copernicus DEM is a surface model that includes canopy and buildings. In low relief, this makes flow paths and HAND uncertain.
- Tides, backwater, drainage infrastructure and wetland storage are not modelled.
- Inputs are coarse: soils at 250 m, CHIRPS about 5 km, IMERG about 10 km.
- Mapping Dynamic World classes to curve numbers involves judgement; all choices are documented.
- The land-cover map agreed with the photo check at 43–48% of points. The reference is the owner's visual interpretation, not field data.
- Each land-cover period pools two dry seasons (D-027), so change is between two two-season periods.
- Design storms use daily totals as a proxy for 24-hour storms. The 25-year values rest on 25–35 years of data.
- The 19 ranked sub-catchments cover 49% of the analysis area; the rest drains directly to tidal water and is not ranked.
- WorldPop 2024 is a model estimate, not a census. Open Buildings v3 is a snapshot from about 2023 and may miss newer or small buildings.
- Exposure screening identifies people and buildings on low ground near streams. It does not establish that they flooded or will flood.

## 9. Reproducibility

Settings come from `configs/mbo.yaml`. Each stage writes a receipt with inputs, hashes, parameters and code version. The test suite (`pytest`) checks the calculations against textbook values, including TR-55 Table 2-1. Outputs are published as Cloud-Optimised GeoTIFFs with a STAC catalogue (`outputs/stac/catalog.json`), and as a web map (`web/index.html`).

## 10. Contributions

The research question, choice of study area, study design and scope are the owner's. She approved every recorded decision (delegated choices are marked in `docs/DECISIONS.md`), checked the outputs, and labelled the 200 accuracy points. Most of the code and document drafts were written with an AI coding assistant working under her direction.

## References

See `docs/REFERENCES.md` for full citations with DOIs, checked on 2026-12-25.

Alfa et al. (2018); Bondarenko et al. (2025); Brown et al. (2022); Cohen (1960); Efiong and Ebukanson (2025); Funk et al. (2015); Huffman et al. (2023); Nobre et al. (2011); Ogarekpe et al. (2020); Ohanyiri (2026); Pekel et al. (2016); Ross et al. (2018); Samaila et al. (2024); Sirko et al. (2021); USDA NRCS (2004); USDA SCS (1986); Woodward et al. (2003); Yerima et al. (2024).
