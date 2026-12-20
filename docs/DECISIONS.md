# Decisions log

Format: ID · date · decision · reason · alternatives considered · who decided.

- **D-001 · 2026-12-20 · Project scope is runoff and exposure screening, not flood modelling.** No discharge data exists; calibrated modelling and inundation are out of scope. Alternatives: SWAT+/HEC-HMS (rejected: calibration data and time). Owner + planning.
- **D-002 · 2026-12-20 · SCS-CN with full factorial uncertainty runs.** Simple, transparent, standard in Nigerian literature; uncertainty testing is the contribution. Owner + planning.
- **D-003 · 2026-12-20 · Dynamic World for both land-cover years.** Same classifier for 2017 and 2025 makes change comparable. Alternatives: ESA WorldCover (no 2017), custom Landsat classification (time). Owner + planning.
- **D-004 · 2026-12-20 · Catchments delineated from Copernicus GLO-30, not the LGA boundary.** Hydrology follows terrain. Owner + planning.
- **D-005 · 2026-12-20 · Owner-written modules:** accuracy, CN raster, Gumbel fit, runoff, exposure, plus point labelling and CN table verification. Interview defensibility and honest contribution. Owner.
- **D-006 · 2026-12-20 · No 3D, React, digital twin, or deep learning before 15 January.** Owner.

- **D-007 · 2026-12-20 · λ = 0.05 conversion: the "S₀.₀₅ ≈ 1.42 × S₀.₂₀" factor is withdrawn.** The published relation is believed to be a power law (S₀.₀₅ = 1.33 × S₀.₂₀^1.15, S in inches — UNVERIFIED), so a single linear factor is wrong and units matter. Use it only after verifying against the primary source (Hawkins et al. 2002; NEH Part 630 Ch. 10) with correct inch/mm handling. If not verified before M3, drop λ = 0.05 and record that here. Owner.
- **D-008 · 2026-12-20 · Design storms per sub-catchment.** Each sub-catchment gets its own design storms from its own CHIRPS and IMERG series, not one storm for the whole area. Reason: with one uniform storm, λ, AMC and rainfall source only scale runoff and the ranking test would be close to automatic. Results must state that λ and AMC mainly scale runoff and barely change ranks; rank robustness is tested mainly by rainfall source and land-cover year. Owner.
- **D-009 · 2026-12-20 · AMC is a scenario factor (dry/normal/wet), not method uncertainty.** AMC describes how wet the ground already is, a physical condition, not a modelling assumption. H2 updated. Owner.
- **D-010 · 2026-12-20 · WorldPop switched to `WorldPop/GP/100m/R2025A/v1/pop`, 2025 layer.** The planned `WorldPop/GP/100m/pop` ends in 2020; R2025A covers 2015–2030 (checked in the GEE catalogue on 2026-12-20). Matches the 2025 land-cover year. Owner approved.
- **D-011 · 2026-12-20 · 2017 baseline check rule.** At FS-020, check valid-observation counts first. If more than 20% of the area is poorly covered, move the baseline to the 2017/18 dry season or 2018 and record it here. Owner.
- **D-012 · 2026-12-20 · FloodSource is its own git repository.** `mbo_floodsource/` gets its own repo and is ignored by the parent `geospatial-portfolio` repo. Goes to the owner's personal GitHub only; nothing is pushed until the owner says so. Owner.
- **D-013 · 2026-12-20 · Conda via Miniforge (Homebrew).** Needed for `environment.yml`; installed with `brew install miniforge`. Owner.
- **D-014 · 2026-12-20 · "After" land cover moved to the 2025/26 dry season (1 Nov 2025 – 31 Mar 2026).** It is the most recent complete dry season. Periods are named "2016/17" and "2025/26" everywhere. WorldPop R2025A uses the 2026 layer to match (replaces the 2025 layer in D-010). Google Open Buildings v3 stays a ~2023 snapshot; noted in limitations. Rainfall record years (CHIRPS 1991–2025, IMERG 2001–2025) are unchanged: they are complete calendar years. Owner.

Pending decisions (record when made): CRS confirmation; stream threshold; sub-catchment level; mask rules; flooded-vegetation CN; dual HSG rule; λ = 0.05 verification (D-007); downstream-zone definition.
