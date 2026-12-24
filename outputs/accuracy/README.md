# Accuracy points: how to label (FS-023, owner)

Files to label: `points_2016_18_blind.csv` and `points_2023_25_blind.csv` (100 points each).
The `.kml` files show the same points in Google Earth Pro.

1. Open a `.kml` file in Google Earth Pro (File > Open).
2. Turn on historical imagery (clock icon) and move to imagery inside the dates in the
   `imagery_dates` column (dry season, 1 Nov to 31 Mar). If there is none, use the closest date
   and write the date you used in `owner_note`.
3. Look at the 30 m square around the point. Write the class that covers most of it in
   `owner_label`, using exactly one of: water, trees, grass, flooded_vegetation, crops,
   shrub_and_scrub, built, bare. If you cannot tell, write `unsure` and say why in `owner_note`.
4. Do not open `points_*_key.csv` (the map's answers) until all points are labelled.
   Labelling without seeing the map keeps the check honest.

`strata_areas.csv` holds the mapped area of each class, needed for area-weighted accuracy (FS-024).
