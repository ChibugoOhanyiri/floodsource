"""FS-002 tests: configs load, and bad configs give clear errors."""

from pathlib import Path

import pytest
import yaml

from floodsource.config import ConfigError, load_config

ROOT = Path(__file__).resolve().parents[1]
MBO = ROOT / "configs" / "mbo.yaml"
SYNTH = ROOT / "configs" / "test_synthetic.yaml"


def _write_modified(tmp_path, change):
    """Copy mbo.yaml, apply `change` to the parsed dict, write it to tmp, return the path."""
    data = yaml.safe_load(MBO.read_text())
    change(data)
    out = tmp_path / "bad.yaml"
    out.write_text(yaml.safe_dump(data))
    return out


def test_mbo_config_loads():
    cfg = load_config(MBO)
    assert cfg.site.name == "mbo"
    assert cfg.site.crs == "EPSG:32632"
    assert str(cfg.landcover.recent.windows[0][0]) == "2023-11-01"
    assert cfg.landcover.baseline.name == "2016-18"
    assert cfg.curve_number.lambdas == [0.20, 0.05]
    assert cfg.exposure.population_year == 2024


def test_synthetic_config_loads():
    assert load_config(SYNTH).site.name == "test_synthetic"


def test_missing_file():
    with pytest.raises(ConfigError, match="not found"):
        load_config(ROOT / "configs" / "does_not_exist.yaml")


def test_not_a_mapping(tmp_path):
    p = tmp_path / "list.yaml"
    p.write_text("- just\n- a list\n")
    with pytest.raises(ConfigError, match="mapping"):
        load_config(p)


@pytest.mark.parametrize(
    "change, where",
    [
        (lambda d: d["site"].update(bbox=[8.45, 4.50, 8.15, 4.85]), "site.bbox"),  # lon swapped
        (lambda d: d["site"].update(crs="EPSG:4326"), "site.crs"),  # degrees, not metres
        (lambda d: d["site"].update(crs="EPSG:999999"), "site.crs"),  # not a CRS
        (lambda d: d["terrain"].update(stream_threshold_km2=0), "terrain.stream_threshold_km2"),
        (lambda d: d["terrain"].update(conditioning="magic"), "terrain.conditioning"),
        (lambda d: d["landcover"]["recent"].update(windows=[["2024-03-31", "2023-11-01"]]), "landcover.recent.windows"),
        (lambda d: d["landcover"]["baseline"].update(windows=[["2023-11-01", "2024-03-31"]]), "landcover"),
        (lambda d: d["landcover"]["recent"].update(windows=[]), "landcover.recent.windows"),
        (lambda d: d["curve_number"].update(lambdas=[0.2, 1.5]), "curve_number.lambdas"),
        (lambda d: d["curve_number"].update(amc_levels=["IV"]), "curve_number.amc_levels"),
        (lambda d: d["rainfall"].update(return_periods=[1, 10]), "rainfall.return_periods"),
        (lambda d: d["rainfall"].update(chirps_years=[2025, 1991]), "rainfall.chirps_years"),
        (lambda d: d["exposure"].update(building_confidence_min=75), "exposure.building_confidence_min"),
        (lambda d: d["exposure"].update(hand_thresholds_m=[-2]), "exposure.hand_thresholds_m"),
        (lambda d: d["site"].update(bbx=[0, 0, 1, 1]), "site.bbx"),  # misspelt key
        (lambda d: d.pop("soils"), "soils"),  # missing section
    ],
)
def test_invalid_config_names_the_setting(tmp_path, change, where):
    bad = _write_modified(tmp_path, change)
    with pytest.raises(ConfigError) as info:
        load_config(bad)
    message = str(info.value)
    assert str(bad) in message  # names the file
    assert f"- {where}" in message  # names the setting
