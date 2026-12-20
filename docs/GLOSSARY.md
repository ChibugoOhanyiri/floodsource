# Glossary

Plain-English meanings of the terms used in FloodSource. Equations and units are in [METHODS.md](METHODS.md).

## Terrain

- **DEM (digital elevation model):** a grid of cells (here 30 m) where each cell holds a ground height. Copernicus GLO-30 is a surface model, so trees and buildings raise some heights.
- **Catchment:** all the land that drains to one point on a stream. Rain falling anywhere in it flows past that point.
- **Sub-catchment:** a smaller catchment inside a larger one. FloodSource ranks these.
- **Conditioning (breaching):** removing false pits in the DEM by cutting short channels, so water can flow downhill without getting stuck.
- **Flow direction (D8):** for each cell, which of its eight neighbours is steepest downhill.
- **Flow accumulation:** how many upstream cells drain through a cell. High values mark streams.
- **Stream threshold:** the contributing area (km²) at which a flow path is counted as a stream.
- **Strahler order:** a stream numbering system. Two order-1 streams join to make order 2, two order-2 streams make order 3, and so on.
- **HAND (height above nearest drainage):** how many metres a cell sits above the stream cell it drains to. Low HAND means low-lying ground near a stream.
- **Mask:** areas left out of the analysis, such as tidal water and mangroves, where DEM flow directions are not meaningful.

## Catchment shape (morphometry)

- **Drainage density (Dd):** total stream length divided by area (km/km²).
- **Stream frequency (Fs):** number of stream segments per km².
- **Relief ratio (Rh):** height difference divided by basin length.
- **Elongation ratio (Re), circularity ratio (Rc), form factor (Rf):** measures of how compact or elongated a sub-catchment is. Compact basins tend to deliver runoff to the outlet at about the same time.
- **Compound rank:** the mean of a sub-catchment's ranks across all shape parameters.

## Land cover and soils

- **Land cover:** what covers the ground (trees, grass, crops, built-up, bare, water), from Dynamic World.
- **Dry-season composite:** the most common land-cover label per cell over November–March, when there are fewer clouds.
- **Hydrologic soil group (A–D):** how fast soil takes in water. A is sandy and fast; D is clay-rich and slow.
- **Accuracy assessment:** comparing the land-cover map with reference labels at random sample points.
- **Overall accuracy:** the share of sample points the map labels correctly.
- **Producer's and user's accuracy:** per-class accuracy, seen from the reference side and the map side.
- **Cohen's Kappa:** agreement between map and reference after removing the agreement expected by chance.

## Runoff

- **Curve number (CN):** a value from about 30 to 100 that combines land cover and soil group to describe how much rainfall becomes runoff. Values come from USDA TR-55 tables.
- **Potential retention (S, mm):** the most water the ground could hold back in a storm. A high CN means a small S.
- **Initial abstraction (Iₐ, mm):** rain held back before runoff starts (interception, surface storage, early infiltration). Iₐ = λS.
- **Initial abstraction ratio (λ):** the fraction of S held back at the start. The standard value is 0.20; FloodSource also tests 0.05, if the conversion is verified (see DECISIONS D-007).
- **Runoff depth (Q, mm):** the depth of storm rainfall that runs off, from the SCS curve number equation.
- **Runoff volume (V, m³):** runoff depth multiplied by area.
- **Antecedent moisture condition (AMC I, II, III):** how wet the ground is before the storm: dry, normal or wet. Treated as a scenario, not as method uncertainty.
- **Area-weighted mean:** an average where larger areas count more.

## Rainfall

- **Annual maximum series:** the largest daily rainfall in each year of record.
- **Return period (T):** a T-year storm has a 1-in-T chance of being equalled or exceeded in any one year. It does not mean "once every T years".
- **Design storm:** the estimated rainfall depth for a given return period.
- **Gumbel (EV1) distribution:** a statistical curve commonly fitted to annual maxima to estimate design storms.
- **CHIRPS / IMERG:** two satellite-based daily rainfall products, at about 5 km and 10 km resolution.

## Analysis and exposure

- **Factorial runs:** every combination of land-cover year, storm, λ, AMC and rainfall source, run for every sub-catchment.
- **Ranking robustness:** how often a sub-catchment stays in the top 3 or top 5 across runs.
- **Spearman rank correlation:** a score from −1 to 1 showing how similar two rankings are.
- **Exposure screening:** counting people (WorldPop) and buildings (Google Open Buildings) on low-lying ground (HAND ≤ 2 m or ≤ 5 m). It shows who is located near streams on low ground. It does not show that anyone flooded or will flood.

## Data and software

- **CRS / UTM zone 32N (EPSG:32632):** the map coordinate system used. It measures positions in metres.
- **COG (Cloud-Optimised GeoTIFF):** a raster file format that can be read efficiently over the internet.
- **STAC (SpatioTemporal Asset Catalog):** a standard way to describe and list geospatial files.
- **Receipt:** a JSON record written by each pipeline stage, listing inputs, parameters, outputs, code version and time.
- **Hash (SHA-256):** a fingerprint of a file. If the file changes, the hash changes.
