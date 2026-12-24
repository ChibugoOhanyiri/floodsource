# FloodSource

**Where does flood water come from, and who is downstream?**
Runoff hotspots and downstream flood exposure in ungauged catchments. Case study: the coastal catchments draining Mbo, Akwa Ibom State, Nigeria.

> Status: in development. Results below will be filled in from pipeline outputs.

## Research question

Which sub-catchments draining Mbo generate the most flood-producing runoff under 2-, 10- and 25-year storms, how did land-cover change between the 2016–18 and 2023–25 dry seasons alter this, how robust is the ranking to method uncertainty, and how many people and buildings lie on low-lying ground downstream of the highest-runoff sub-catchments?

## Main findings

_To be added from `outputs/tables/` after the pipeline runs. Every number will name its source file and denominator._

## What this project is, and is not

FloodSource is a **screening tool** for places without river gauges. It ranks sub-catchments by storm runoff, tests how robust that ranking is, and counts people and buildings on low-lying ground. It does **not** predict flood extents, depths or timing, and does not claim that any place flooded.

## Data

Copernicus DEM GLO-30 · Dynamic World V1 · HYSOGs250m · CHIRPS · GPM IMERG · JRC Global Surface Water · WorldPop · Google Open Buildings. Details in [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md).

## Method (summary)

DEM-based catchments and HAND → morphometry → land cover 2016–18 and 2023–25 (two dry seasons pooled each) with accuracy assessment → SCS curve numbers → Gumbel design storms → 72 runoff runs per sub-catchment varying land cover, storm, λ, antecedent moisture and rainfall source → ranking robustness → exposure screening. Details in [docs/METHODS.md](docs/METHODS.md).

## Limitations

See [docs/RESEARCH_DESIGN.md §7](docs/RESEARCH_DESIGN.md). Results are uncalibrated and comparative.

## Reproduce

_Instructions added in M5: (1) inspect published outputs, (2) rerun from cached inputs, (3) reacquire data from Earth Engine._

## Contributions and AI assistance

Most of the code and document drafts were written with an AI coding assistant, working under my direction. The research question, study area, study design and scope are mine. I approved every recorded decision (see [docs/DECISIONS.md](docs/DECISIONS.md); where I delegated a choice, the entry says so), checked the outputs and did the land-cover point labelling. See [docs/CONTRIBUTIONS.md](docs/CONTRIBUTIONS.md).

## Related work by the author

- Lekki Flood Radar Evidence (STAC Environmental Processor): what Sentinel-1 radar recorded during the 30 June 2026 Lagos flood.
- Ohanyiri (2026), DEM-based drainage network characterisation of Mbo LGA, doi:10.56975/ijvra.v4i9.710824.
