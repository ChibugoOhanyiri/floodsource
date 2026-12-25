# FloodSource

**Where does storm runoff come from, and who lives on low-lying ground below it?**
Runoff screening and exposure screening in ungauged catchments, from free satellite and global data. Case study: the coastal catchments draining Mbo, Akwa Ibom State, Nigeria.

Full write-up: [REPORT.md](REPORT.md) · Web map: [web/index.html](web/index.html) · Data catalogue (STAC): [outputs/stac/catalog.json](outputs/stac/catalog.json)

![Share of 72 runs in which each sub-catchment ranks in the top 5 for runoff depth](outputs/maps/map4_runoff_hotspots.png)

## Research question

Which sub-catchments draining Mbo generate the most flood-producing runoff under 2-, 10- and 25-year storms? How did land-cover change between the 2016–18 and 2023–25 dry seasons alter this? How robust is the ranking to method uncertainty? And how many people and buildings lie on low-lying ground downstream of the highest-runoff sub-catchments?

## Main findings

19 sub-catchments (171.1 km² of a 350.2 km² analysis area), 72 runs each: 2 land-cover periods × 3 storms × 2 λ × 3 moisture conditions × 2 rainfall products.

| Hypothesis | Result | Key numbers (source) |
|---|---|---|
| H1: a few sub-catchments give most runoff | Not supported | The top 5 by volume give 46% of volume from 49% of the sub-catchment area (`ranking_summary.json`) |
| H2: land-cover change matters less than method choice | Supported | Land-cover effect median +0.34 mm (+0.59%); method spread median 6.72 mm; effect smaller in 99.4% of cases (`ranking_summary.json`) |
| H3: many people live below the top 5 | Not supported | HAND ≤ 2 m: 137 people and 18 buildings, 0.18% of 75,858 people and 0.15% of 12,194 buildings in the analysis area (`exposure_summary.json`) |
| H4: runoff and shape-based rankings agree only partly | Stronger: they disagree | Spearman −0.143; no shared top-5 sub-catchment (`ranking_summary.json`) |

- **Stable top three.** Sub-catchments 41, 43 and 42 (south-west coast) are in the top 5 in all 72 runs.
- **Rainfall drives the ranking.** Runoff follows design-storm rainfall (Spearman 0.92) far more than the curve number (0.14). The rainfall product (CHIRPS vs IMERG) changes the ranking most (median Spearman 0.776).
- **Land-cover map accuracy.** The land-cover map agreed with a 200-point photo check at 43% (2016–18) and 48% (2023–25) of points. Many confusions, such as trees versus shrub, do not change the curve number: the mean difference is 2.0–2.6 curve-number units. This is enough to leave the direction of the land-cover effect unconfirmed, but not to change H2 (`outputs/accuracy/accuracy_metrics.json`, D-037).

## What this project is, and is not

FloodSource is a **screening tool** for places without river gauges. It ranks sub-catchments by storm runoff, tests how robust that ranking is, and counts people and buildings on low-lying ground. It does **not** predict flood extents, depths or timing, and does not claim that any place flooded.

## Data

Copernicus DEM GLO-30 · Dynamic World V1 · HYSOGs250m · CHIRPS · GPM IMERG · JRC Global Surface Water · WorldPop R2025A · Google Open Buildings v3 · geoBoundaries. Licences and required credits: [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md). References: [docs/REFERENCES.md](docs/REFERENCES.md).

## Method (summary)

The pipeline runs in this order:
1. DEM-based catchments and HAND (height above the nearest drainage).
2. Morphometry (basin shape and drainage indices).
3. Land cover for 2016–18 and 2023–25 (two dry seasons pooled each), with an accuracy check.
4. SCS curve numbers.
5. Gumbel design storms.
6. 72 runoff runs per sub-catchment.
7. Ranking robustness.
8. Exposure screening.

Details are in [docs/METHODS.md](docs/METHODS.md), and every judgement call is in [docs/DECISIONS.md](docs/DECISIONS.md).

## Limitations

- There are no discharge observations, so results are uncalibrated and comparative.
- Runoff depth only: no routing, timing or inundation.
- The DEM is a surface model, which makes HAND uncertain on flat ground.
- Rainfall pixels are 5–11 km wide.
- Land-cover agreement with the photo check was 43–48%.
- Population is a model estimate.

The full list is in [REPORT.md §8](REPORT.md#8-limitations).

## Reproduce

1. **Look at the results without installing anything.** The maps are in `outputs/maps/`, the tables in `outputs/tables/`, the Cloud-Optimised GeoTIFFs in `outputs/cog/`, and the web map opens from `web/index.html`.
2. **Set up the environment and run the tests:**
   ```bash
   conda env create -f environment.yml
   conda activate floodsource
   pip install -e .
   pytest
   ```
3. **Rerun the analysis from cached inputs.** Copy the inputs into `data/raw/` (they are not in git because of their size), then:
   ```bash
   python scripts/run_pipeline.py
   ```
   This runs every stage in order and writes a receipt for each in `outputs/receipts/`. It does not redraw the accuracy points, which would overwrite the labels.
4. **Download the data again.** Set `GEE_PROJECT` (your Earth Engine project) in your environment, then run the `gee/export_*.py` scripts. HYSOGs250m is a manual download from the ORNL DAAC (NASA Earthdata login); see [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md).

## Contributions and AI assistance

Most of the code and document drafts were written with an AI coding assistant, working under my direction. The research question, study area, study design and scope are mine. I approved every recorded decision (see [docs/DECISIONS.md](docs/DECISIONS.md); where I delegated a choice, the entry says so), checked the outputs and did the land-cover point labelling. See [docs/CONTRIBUTIONS.md](docs/CONTRIBUTIONS.md).

## Licence

Code: MIT ([LICENSE](LICENSE)). Data products derived from the sources above keep their source licences and credits.

## Related work by the author

- Lekki Flood Radar Evidence (STAC Environmental Processor): what Sentinel-1 radar recorded during the 30 June 2026 Lagos flood.
- Ohanyiri (2026), DEM-based drainage network characterisation of Mbo LGA, doi:10.56975/ijvra.v4i9.710824.
