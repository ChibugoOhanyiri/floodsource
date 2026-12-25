# Research design

## 1. Research question

> Which sub-catchments draining Mbo generate the most flood-producing runoff under 2-, 10- and 25-year storms, how did land-cover change between the 2016–18 and 2023–25 dry seasons alter this, how robust is the ranking to method uncertainty, and how many people and buildings lie on low-lying ground downstream of the highest-runoff sub-catchments?

## 2. Hypotheses (each can be supported or rejected; both are findings)

- **H1 — Concentration.** A small number of sub-catchments generate most of the flood-producing runoff.
- **H2 — Land-cover effect vs method uncertainty.** Land-cover change between 2016–18 and 2023–25 increased storm runoff, but the effect may be smaller than the spread caused by method uncertainty (the initial abstraction ratio λ and the rainfall source). Antecedent moisture (AMC) is reported separately as a dry/normal/wet scenario, not as method uncertainty (D-009).
- **H3 — Exposure.** A substantial share of people and buildings in the study catchments sit on low-HAND ground downstream of the top-ranked runoff sub-catchments.
- **H4 — Agreement.** The runoff ranking and the morphometric ranking agree only partly.

## 3. Context and prior work (verify each before citing in the report)

- Curve-number studies of land-cover change in Nigeria, e.g. Ofu River catchment (Alfa et al., 2018, J. Degraded and Mining Lands Management 5(3):1161–1169, doi:10.15243/jdmlm.2018.053.1161), which combined Landsat land cover for 1987, 2001 and 2016 with soil data and 35 years of daily rainfall.
- Land-cover change and flood susceptibility using SCS-CN in the Karadua River Basin, Katsina State, 2017–2023 (Science World Journal; authors to be confirmed from the article).
- A calibrated, watershed-specific SCS-CN method for the Kainji Dam watershed (Yerima et al., 2024), reporting a calibrated CN of 59 (λ = 0.056) versus 65 under the conventional λ = 0.2.
- Morphometric flood prioritisation in the Cross River Basin: Efiong & Ebukanson (2025), Nigerian Journal of Hydrological Sciences 12(1); Ogarekpe et al. (2020), Geomatics, Natural Hazards and Risk 11(1):1378–1403, doi:10.1080/19475705.2020.1785954.
- Owner's prior work: Ohanyiri, C. G. (2026). DEM-Based Drainage Network Characterization and Strahler Stream Order Analysis of Mbo Local Government Area, Akwa Ibom State, Nigeria. International Journal of Versatile Research and Analysis 4(9), c446–c460, doi:10.56975/ijvra.v4i9.710824 (verified 2026-12-24; SRTM 30 m, ArcGIS, 300-cell threshold, DEM clipped to the LGA).
- Data/method references: Ross et al. (2018) HYSOGs250m, Scientific Data 5:180091, doi:10.1038/sdata.2018.91; USDA NRCS TR-55 (1986) and National Engineering Handbook Part 630; Chow, Maidment & Mays (1988) Applied Hydrology; Nobre et al. (2011) HAND, Journal of Hydrology 404:13–29; Brown et al. (2022) Dynamic World, Scientific Data 9:251; Funk et al. (2015) CHIRPS, Scientific Data 2:150066; Woodward et al. (2003) on the initial abstraction ratio. (Mark UNVERIFIED until checked.)

## 4. Research gap

1. Morphometric studies in the Cross River region rank flood-prone sub-basins without land cover or runoff.
2. Curve-number studies in Nigeria typically report one runoff estimate, although calibration work (Kainji) shows the default assumptions can shift results substantially.
3. No comparable runoff or exposure screening exists for Mbo's coastal catchments beyond the owner's own drainage paper.

State the gap modestly in the report ("we found no study that…"), not as an absolute.

## 5. Study area

Catchments draining Mbo LGA, Akwa Ibom State: low-relief coastal plain with estuarine creeks, mangroves and wetlands near the coast. The analysis boundary is the set of DEM-derived catchments that drain into or through Mbo, not the LGA boundary. Tidal/mangrove zones where flow direction is not meaningful are masked and reported.

## 6. Experimental design

Full factorial runoff runs per sub-catchment:

| Factor | Levels |
|---|---|
| Land cover (dry seasons) | 2016–18, 2023–25 |
| Design storm | 2-, 10-, 25-year 24 h (daily) rainfall |
| Initial abstraction ratio λ | 0.20, 0.05 (with S conversion; see METHODS) |
| Antecedent moisture (scenario, not uncertainty) | AMC I (dry), II (normal), III (wet) |
| Rainfall source | CHIRPS, IMERG |

2 × 3 × 2 × 3 × 2 = 72 runs per sub-catchment.

- **Land-cover effect** = Q(2023–25) − Q(2016–18), all other factors held fixed. Report as mm and %.
- **Method uncertainty** = range of Q when only λ or rainfall source changes, land cover fixed.
- **Moisture scenario** = Q under AMC I, II, III, reported separately (D-009).
- **Ranking robustness** = how often each sub-catchment is in the top 3 / top 5 across all runs; Spearman rank correlation between runs. λ and AMC mainly scale runoff and barely change ranks; robustness is tested mainly by rainfall source and land-cover year (D-008). Say so in the results.
- **Morphometric vs runoff agreement** = Spearman correlation and top-5 overlap.

## 7. Limitations (must appear in README and REPORT)

- No discharge observations: results are uncalibrated and comparative, not predictive.
- SCS-CN estimates event runoff depth only: no routing, timing, peak flow or inundation.
- Copernicus DEM is a surface model (includes canopy and buildings); low relief makes flow paths and HAND uncertain.
- Tides, backwater, drainage infrastructure and wetland storage are not modelled.
- Input resolutions are coarse: soils 250 m, CHIRPS ~5 km, IMERG ~10 km.
- Mapping Dynamic World classes to curve numbers involves judgement; all choices documented.
- Design storms use daily totals as a proxy for 24-hour storms.
- WorldPop is modelled population, not a census; the 2024 layer is a model estimate, not a count.
- Google Open Buildings v3 is a snapshot from about 2023 and may miss newer or small buildings.
- Each land-cover period pools two dry seasons because single recent seasons are too cloudy for Dynamic World (D-027); change is between two two-season periods, not two single years.
- Dynamic World shows a large shift from flooded vegetation (21.3% of the analysis area in 2016–18) to trees (86.7% in 2023–25, from 70.3%). In mangrove and swamp forest this may be classifier inconsistency rather than real change; the accuracy assessment tests it. Cropland is almost absent in Dynamic World although the area is farmed.
- Exposure screening identifies people and buildings on low ground near streams; it does not establish that they flooded or will flood.

## 8. Vocabulary (use consistently)

| Use | Avoid |
|---|---|
| storm runoff, runoff depth, flood-generating runoff | flood prediction, flood forecast |
| runoff hotspot / high-runoff sub-catchment | flood zone |
| low-lying ground (low HAND) | flood plain (unless defined), flooded area |
| exposure screening; people/buildings on low-lying ground | people at risk, flooded buildings, victims |
| design storm (return period estimate) | guaranteed storm |
| uncertainty range across runs | confidence interval (unless statistically computed) |
