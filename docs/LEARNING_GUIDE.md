# Learning guide (for Chibugo)

Goal: by 10 January you can explain every step and answer every question below **without notes or AI**.

## 1. Concepts in plain English

- **Catchment:** all the land that drains to one point on a stream. Rain falling anywhere in it ends up flowing past that point.
- **Flow accumulation:** for each cell, how many upstream cells drain into it. High values = streams.
- **Curve number (CN):** a number from about 30 to 98 that says how much of a storm runs off rather than soaking in. Forest on sandy soil ≈ low CN; concrete or wet clay ≈ high CN.
- **S (potential retention):** the most water the ground could hold back, in mm. High CN → small S.
- **Iₐ (initial abstraction):** rain caught before any runoff starts (puddles, leaves, first infiltration). Iₐ = λS.
- **AMC:** how wet the ground already is. Wet ground (AMC III) produces more runoff.
- **Return period:** a 10-year storm has a 1-in-10 chance of being equalled or exceeded in any year. It does not mean "once every 10 years exactly".
- **HAND:** how many metres a spot sits above the nearest stream it drains to. Low HAND = water reaches it easily when streams rise.
- **Exposure:** people or buildings located on low-lying ground. Not the same as flooding or vulnerability.

## 2. Worked examples (use these as your unit tests)

**Runoff (λ = 0.2).** CN = 80, P = 100 mm.
S = 25400/80 − 254 = 317.5 − 254 = 63.5 mm. Iₐ = 0.2 × 63.5 = 12.7 mm.
Q = (100 − 12.7)² / (100 − 12.7 + 63.5) = 87.3² / 150.8 = 7621.29 / 150.8 ≈ 50.5 mm.

**No runoff case.** CN = 60, P = 20 mm. S = 169.3 mm, Iₐ = 33.9 mm. P < Iₐ → Q = 0.

**AMC conversion.** CN(II) = 80.
CN(I) = 4.2×80 / (10 − 0.058×80) = 336 / 5.36 ≈ 62.7.
CN(III) = 23×80 / (10 + 0.13×80) = 1840 / 20.4 ≈ 90.2.

**Area-weighted CN.** 3 km² at CN 70 and 1 km² at CN 90 → (70×3 + 90×1)/4 = 75.

**Gumbel.** Annual maxima mean μ = 120 mm, standard deviation σ = 30 mm, T = 10.
ln(10/9) = 0.10536; ln(0.10536) = −2.2504; K₁₀ = −(√6/π)(0.5772 − 2.2504) = −0.7797 × (−1.6732) ≈ 1.305.
x₁₀ = 120 + 1.305 × 30 ≈ 159.1 mm.
(Check: K₂ ≈ −0.164, K₂₅ ≈ 2.044.)

**Volume.** Q = 50 mm over 12 km²: V = 0.050 m × 12,000,000 m² = 600,000 m³.

**Accuracy.** Confusion matrix 2×2: [[40, 10],[5, 45]] (rows = map, columns = reference). OA = 85/100 = 0.85. Expected agreement pₑ = (50×45 + 50×55)/100² = (2250 + 2750)/10000 = 0.50. Kappa = (0.85 − 0.50)/(1 − 0.50) = 0.70.

## 3. Questions you must be able to answer

1. What question does FloodSource answer, in one sentence?
2. Why not use the Mbo LGA boundary as the study area?
3. Why does flat coastal land make the DEM and HAND uncertain, and what did you do about it?
4. What is a curve number and where do the values come from?
5. Walk through the runoff equation with numbers.
6. Why did you test λ = 0.05 as well as 0.2?
7. How did you separate the effect of land-cover change from rainfall and method assumptions?
8. How accurate was your land cover, and how do you know?
9. What is a 10-year storm, and why is your 25-year estimate uncertain?
10. Why is "people on low-lying ground" not the same as "people affected by floods"?
11. Your results are uncalibrated. Why are they still useful?
12. Which parts did you write yourself, and which did the AI assistant write?
13. How would someone rerun this for another catchment?
14. How does this project connect to your Lekki radar project, and why does that lead you to WAVES (or GEM/CDE/GeoTech)?
15. What would you do with discharge data or more time?

## 4. Plain-English explanations (terms, formulas and why)

Written with an AI assistant on 2026-12-20 from the plan docs and standard sources. Simple on purpose: read this first, then the worked examples in §2 and the equations in METHODS.md.

### Where all this came from

The years, the 72 runs and the formulas were already in the plan docs (PRD, METHODS, RESEARCH_DESIGN). The formulas are standard ones from the US Department of Agriculture runoff manuals (TR-55, National Engineering Handbook Part 630) and the textbook Applied Hydrology (Chow, Maidment and Mays, 1988). The AI assistant checked the arithmetic in the worked examples (correct) and spotted problems in the plan. The "whys" below are general knowledge of these methods. References still need checking line by line before they go in the report.

### Why the 2016–18 and 2023–25 dry seasons?

Two photos of the same place, "before" and "after", to see what changed.

- The plan was one season each: 2016/17 and 2025/26. But clouds spoiled it. In 2025/26, 84% of the area had not one cloud-free satellite picture (D-027). Even 2016/17 had too few clear days in parts.
- So each "photo" now combines two dry seasons: before = 2016/17 + 2017/18 ("2016–18"), after = 2023/24 + 2024/25 ("2023–25"). Then every spot has at least 3 clear days in both (usually 6).
- The periods were chosen by data quality and time gap, not by how much change they show. Choosing years to get a bigger change would be cherry-picking.
- Dry season only: clouds hide the ground in the rainy season.
- About seven years apart: long enough for real change (new houses, cleared farms) to show.
- Same map product both years: otherwise you can't tell real change from two mapmakers disagreeing.
- People and buildings: WorldPop uses its 2024 layer, the middle of the after period. Google Open Buildings is a snapshot from about 2023, so it may miss the newest buildings.

### Why 72 runs?

We are unsure of some things, so we try every combination and see if the answer holds up.

- Land-cover period: 2016–18, 2023–25 (the question itself)
- Storm size: 2-, 10-, 25-year (small, medium, big)
- λ: 0.20, 0.05 (scientists disagree)
- Ground wetness (AMC): dry, normal, wet (a scenario, D-009)
- Rainfall source: CHIRPS, IMERG (two satellites measure differently)

2 × 3 × 2 × 3 × 2 = 72. If λ = 0.05 cannot be verified (D-007): 36.

Why stop at 25 years: we only have about 25–35 years of rain records. Guessing a 100-year storm from 30 years is like guessing the tallest person in a city from one classroom.

### Terrain

- DEM: a grid of 30 m squares, each with a height number. A height map.
- Catchment: all land where raindrops flow to the same spot. A funnel.
- Sub-catchment: a smaller funnel inside the big one.
- Why not the LGA boundary: water ignores government lines; it follows downhill.
- Flow direction: which neighbour square is most downhill.
- Flow accumulation: how many uphill squares send water through this one. Big number = stream.
- Stream threshold (1 km²): "it's a stream once 1 km² drains into it". Smaller = more tiny streams.
- Strahler order: two 1s make a 2, two 2s make a 3. A family tree of rivers.
- Conditioning (breaching): cuts small channels through fake pits so water keeps flowing.
- HAND: metres a spot sits above the stream it drains to. Low = water reaches it easily.
- Mask: areas we ignore (mangroves, tidal water) where "downhill" means little.

### Shape numbers (morphometry)

- Drainage density Dd = stream length ÷ area. Packed streams = water leaves fast.
- Stream frequency Fs = number of streams ÷ area.
- Relief ratio Rh = height drop ÷ basin length. Steeper = faster.
- Elongation Re, circularity Rc, form factor Rf: how round the funnel is. Round funnels deliver water all at once = bigger rush.
- Compound rank: rank each funnel on each number, average the ranks.
- Why: older studies near Mbo ranked flood-prone areas this way; we compare (H4).

### Land and soil

- Land cover: trees, grass, farms, buildings, bare soil, water.
- Soil group A–D: how fast soil drinks water. A = sandy sponge, D = clay plate.
- Accuracy assessment: check ~100 random spots against Google Earth photos.
- Overall accuracy: share of spots right.
- Kappa: how much better than lucky guessing. 85% right, 50% by luck → (0.85 − 0.50) ÷ (1 − 0.50) = 0.70.

### Runoff

- Curve number (CN), about 30–100: how much rain runs off instead of soaking in. Forest on sand ≈ 30; concrete ≈ 98. From US TR-55 tables built from experiments.
- S = 25400 ÷ CN − 254 (mm): how much the ground can hold back. Original in inches: S = 1000 ÷ CN − 10; × 25.4 gives mm. CN = 100 → S = 0.
- Iₐ = λ × S: rain caught first (leaves, puddles, first soaking). λ = 0.20 from 1950s US data; later work suggests 0.05 often fits better.
- Q = (P − Iₐ)² ÷ (P − Iₐ + S) if P > Iₐ, else 0. Comes from one idea: "how full the sponge is" = "how much of the remaining rain has run off", plus "all rain goes somewhere". Do the algebra and this formula comes out.
  Example: CN 80, P = 100 mm → S = 63.5, Iₐ = 12.7, Q = 87.3² ÷ 150.8 ≈ 50.5 mm.
- Volume V = Q × area: 50 mm over 12 km² = 600,000 m³.
- AMC: how wet the ground already is. Fitted textbook formulas: CN 80 → about 63 dry, about 90 wet.
- Area-weighted average: 3 km² at CN 70 + 1 km² at CN 90 → (210 + 90) ÷ 4 = 75.

### Rain statistics

- Annual maximum: the biggest rain day each year.
- Return period: a 10-year storm has a 1-in-10 chance in any year. Not "exactly once every 10 years".
- Design storm: best guess of the 2-, 10-, 25-year storm size.
- Gumbel: x = average + K × spread. K for T = 10 ≈ 1.3. 0.5772 is Euler's constant; √6 ÷ π comes from Gumbel's maths.
  Example: average 120 mm, spread 30 mm → 10-year storm ≈ 159 mm.
- CHIRPS (~5 km squares) and IMERG (~10 km squares): two satellite rain products.

### Checking and counting

- Ranking robustness: does the same funnel stay near the top in most runs?
- Spearman correlation: −1 to 1; do two rankings put things in the same order?
- Exposure: people and buildings on low ground (HAND ≤ 2 m or ≤ 5 m). Not "flooded"; it means "near the river".
- WorldPop: computer estimate of where people live. Google Open Buildings: AI-drawn building outlines.

### Engineering words

- CRS / UTM 32N: coordinate system that flattens the Earth into a metre grid.
- COG: a map image file that's quick to open online.
- STAC: a library catalogue card for map files.
- Receipt and hash: a note per step of what went in and out; the hash is a file fingerprint.
