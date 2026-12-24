# Contributions

Honest record of who did what. Updated after every ticket. Reviewers may read this.

## Summary (fill in at release)

- **Chibugo Ohanyiri:** research question, study design and scope decisions (with planning support), [list owner-written modules], accuracy assessment and point labelling, CN table verification, interpretation, report.
- **Claude (AI assistant):** project scaffolding, Earth Engine export scripts, terrain processing wrapper, morphometry, experiment runner, maps, STAC output, web map, documentation drafts, code review and tutoring on owner-written modules.

## By ticket

| Ticket | Description | Written by | Reviewed by | Notes |
|---|---|---|---|---|
| (planning) | Plan review: flagged λ 1.42 factor, uniform-storm ranking issue, AMC framing, WorldPop 2020 limit, 2017 data risk | Claude | Chibugo | Owner made decisions D-007 to D-013 |
| (docs) | Recorded D-007 to D-013; updated H2, METHODS §6/§7/§10, DATA_SOURCES, PRD, config to match | Claude | Chibugo (to review) | Decisions are the owner's |
| (docs) | `docs/GLOSSARY.md` (public glossary) | Claude | Chibugo (to review) | Owner suggested a public glossary |
| (docs) | D-014: switch to 2016/17 and 2025/26 naming across README, PRD, METHODS, RESEARCH_DESIGN, ARCHITECTURE, DATA_SOURCES, config; Open Buildings limitation | Claude | Chibugo (to review) | Decision is the owner's |
| (docs) | LEARNING_GUIDE §4 plain-English explanations | Claude | Chibugo (to review) | Written at owner's request |
| FS-001 | Repo skeleton, `.gitignore`, `environment.yml` (pinned), `pyproject.toml`, smoke tests; Miniforge install; own git repo | Claude | Chibugo (to review) | Owner approved brew install and repo layout |
| FS-002 | `config.py` (pydantic checks, readable errors), `configs/test_synthetic.yaml`, `tests/test_config.py` | Claude | Chibugo (to review) | |
| FS-003 | `receipts.py` (SHA-256, git state, versions), `tests/test_receipts.py` | Claude | Chibugo (to review) | |
| (repo) | MIT licence, public GitHub repo, portfolio link | Claude | Chibugo | Owner approved publishing |
| FS-004 (part) | Earth Engine: owner checked her existing project; Claude ran the test, found the deprecated DEM asset and its replacement (D-015) | Chibugo + Claude | Chibugo | PAIR ticket |
| FS-004 (part) | Earthdata account created and sign-in tested | Chibugo | Claude (guided) | Owner did all steps |
| FS-005 (part) | `scripts/fs005_bbox_check.py`, map and summary; HYSOGs files organised | Claude | Chibugo (to judge the box) | PAIR ticket: owner decides the final box |
| FS-005 | Final box chosen | Claude (proposal) | Chibugo approved | |
| FS-010 | `gee/export_dem.py`, `src/floodsource/gee_utils.py`, `tests/test_gee_utils.py` | Claude | Chibugo (to review) | Two export bugs caught by value checks |
| FS-011 | `src/floodsource/terrain.py`, `tests/test_terrain.py` | Claude | Chibugo (to review) | |
| FS-012 | Threshold comparison and paper replication scripts, stream links, single-processor fix (D-019 to D-021) | Claude | Chibugo (delegated the choice) | PAIR ticket; owner asked Claude to proceed |
| FS-013 | `src/floodsource/catchments.py`, `gee/export_jrc.py`, option comparison and map scripts, Strahler last-cell fix, tests | Claude | Chibugo (to review) | D-022 to D-024 |
| FS-014 | `src/floodsource/hand.py`, `tests/test_hand.py`, `scripts/fs014_map.py`; found and fixed the coastal no-HAND gap (D-025) | Claude | Chibugo (to review) | |
| FS-015 | `src/floodsource/morphometry.py`, `tests/test_morphometry.py`, `scripts/fs015_map.py`; Re/Rf duplication check (D-026) | Claude | Chibugo (to review ranking directions) | |
| FS-020 (part) | `gee/export_dynamicworld.py`, `scripts/fs020_coverage_options.py`; found the 2025/26 cloud gap (D-027) | Claude | Chibugo (to decide periods) | Not closed |
| FS-030 | `src/floodsource/soils.py`, `tests/test_soils.py`; gap fill and dual-rule effect (D-028) | Claude | Chibugo (to review) | |
| FS-033 | `gee/export_rainfall.py`; daily series per unit; pixel-size check (D-029) | Claude | Chibugo (to review) | No annual maxima (FS-034 is owner's) |
| FS-041 | `gee/export_worldpop_buildings.py`, `src/floodsource/population.py`, `tests/test_population.py` | Claude | Chibugo (to review) | JRC part done earlier (FS-013) |
| FS-020 | Pooled-period export, config change (D-027 option chosen on data quality) | Claude | Chibugo (delegated the choice) | |
| FS-016 | Visual check of terrain maps | Chibugo (review) + Claude (maps, flags) | — | Owner requested no changes (D-030) |
| FS-021 | `src/floodsource/landcover.py`, `tests/test_landcover.py`; flagged the flooded-vegetation flip (D-031) | Claude | Chibugo (to review) | No CN values set (owner's FS-031/032) |
| FS-022 | `src/floodsource/sampling.py`, `tests/test_sampling.py`, labelling how-to | Claude | Chibugo (labels in FS-023) | Blind design |
