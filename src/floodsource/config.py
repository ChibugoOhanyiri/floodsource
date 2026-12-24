"""Load and check a FloodSource study-area config (configs/<site>.yaml).

Every setting the pipeline uses comes from this file, so mistakes are caught
here, before any data is downloaded. `load_config` returns a `Config` object;
if anything is wrong it raises `ConfigError` with one line per problem.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator
from pyproj import CRS
from pyproj.exceptions import CRSError


class ConfigError(ValueError):
    """Raised when a config file is missing, unreadable or invalid."""


class _Strict(BaseModel):
    # extra="forbid": a misspelt setting name is an error, not silently ignored.
    model_config = ConfigDict(extra="forbid", frozen=True)


class Site(_Strict):
    name: str = Field(min_length=1)
    bbox: tuple[float, float, float, float]  # lon_min, lat_min, lon_max, lat_max (degrees)
    crs: str

    @field_validator("bbox")
    @classmethod
    def _bbox_valid(cls, v):
        lon_min, lat_min, lon_max, lat_max = v
        if not (-180 <= lon_min < lon_max <= 180):
            raise ValueError("longitudes must satisfy -180 <= lon_min < lon_max <= 180")
        if not (-90 <= lat_min < lat_max <= 90):
            raise ValueError("latitudes must satisfy -90 <= lat_min < lat_max <= 90")
        return v

    @field_validator("crs")
    @classmethod
    def _crs_projected(cls, v):
        try:
            crs = CRS.from_user_input(v)
        except CRSError as exc:
            raise ValueError(f"not a recognised CRS: {v!r}") from exc
        if not crs.is_projected:
            raise ValueError(f"{v} is not projected; areas and lengths need a CRS in metres (e.g. EPSG:32632)")
        return v


class Mask(_Strict):
    jrc_occurrence_min: float = Field(ge=0, le=100)  # percent
    dynamic_world_classes: list[str]


class Terrain(_Strict):
    dem: str
    comparison_dem: str | None = None
    conditioning: Literal["breach_least_cost", "fill"]
    stream_threshold_km2: float = Field(gt=0)
    subcatchment_order: int = Field(ge=1)
    mask: Mask


def _check_window(v: tuple[date, date]) -> tuple[date, date]:
    if v[0] >= v[1]:
        raise ValueError("window start must be before window end")
    return v


class Period(_Strict):
    """A land-cover period: a name and one or more date windows pooled together (D-027)."""
    name: str
    windows: list[tuple[date, date]] = Field(min_length=1)

    @field_validator("windows")
    @classmethod
    def _windows(cls, v):
        return [_check_window(w) for w in v]


class AccuracySample(_Strict):
    """Stratified random sample for the owner's accuracy assessment (FS-022/FS-023)."""
    points_per_period: int = Field(gt=0)
    min_per_class: int = Field(gt=0)
    seed: int


class LandCover(_Strict):
    product: str
    baseline: Period
    recent: Period
    composite: Literal["mode"]
    accuracy_sample: AccuracySample

    @model_validator(mode="after")
    def _baseline_first(self):
        if max(w[1] for w in self.baseline.windows) >= min(w[0] for w in self.recent.windows):
            raise ValueError("every baseline window must end before the first recent window starts")
        return self


class Soils(_Strict):
    product: str
    dual_group_rule: Literal["undrained", "drained"]


class CurveNumber(_Strict):
    lookup_table: Path  # existence is checked by the cn stage, not here (FS-031 creates it)
    amc_levels: list[Literal["I", "II", "III"]] = Field(min_length=1)
    lambdas: list[float] = Field(min_length=1)

    @field_validator("lambdas")
    @classmethod
    def _lambda_range(cls, v):
        if any(not 0 < x < 1 for x in v):
            raise ValueError("each lambda must be between 0 and 1")
        return v


def _check_years(v: tuple[int, int]) -> tuple[int, int]:
    if v[0] > v[1]:
        raise ValueError("first year must not be after last year")
    return v


class Rainfall(_Strict):
    sources: list[Literal["chirps", "imerg"]] = Field(min_length=1)
    chirps_years: tuple[int, int]
    imerg_years: tuple[int, int]
    local_timezone: str
    return_periods: list[int] = Field(min_length=1)

    _chirps = field_validator("chirps_years")(_check_years)
    _imerg = field_validator("imerg_years")(_check_years)

    @field_validator("return_periods")
    @classmethod
    def _return_periods(cls, v):
        if any(t <= 1 for t in v):
            raise ValueError("return periods must be greater than 1 year")
        return v


class Exposure(_Strict):
    hand_thresholds_m: list[float] = Field(min_length=1)
    population: str
    population_year: int
    buildings: str
    building_confidence_min: float = Field(ge=0, le=1)
    top_k_subcatchments: int = Field(ge=1)

    @field_validator("hand_thresholds_m")
    @classmethod
    def _positive(cls, v):
        if any(x <= 0 for x in v):
            raise ValueError("HAND thresholds must be greater than 0 m")
        return v


class Outputs(_Strict):
    root: Path


class Config(_Strict):
    site: Site
    terrain: Terrain
    landcover: LandCover
    soils: Soils
    curve_number: CurveNumber
    rainfall: Rainfall
    exposure: Exposure
    outputs: Outputs


def load_config(path: str | Path) -> Config:
    """Read a YAML config and check it. Raises ConfigError with readable messages."""
    path = Path(path)
    if not path.is_file():
        raise ConfigError(f"Config file not found: {path}")
    try:
        raw = yaml.safe_load(path.read_text())
    except yaml.YAMLError as exc:
        raise ConfigError(f"{path} is not valid YAML: {exc}") from exc
    if not isinstance(raw, dict):
        raise ConfigError(f"{path} must contain settings (a YAML mapping), not {type(raw).__name__}")
    try:
        return Config.model_validate(raw)
    except ValidationError as exc:
        lines = [f"{path} is invalid:"]
        for err in exc.errors():
            where = ".".join(str(p) for p in err["loc"]) or "(top level)"
            lines.append(f"  - {where}: {err['msg']}")
        raise ConfigError("\n".join(lines)) from None
