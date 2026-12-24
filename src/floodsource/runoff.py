"""SCS-CN storm runoff (FS-035, METHODS §7). Units: millimetres unless stated.

S (potential maximum retention):
  λ = 0.20: S = 25400 / CN − 254                       (= 25.4 × (1000/CN − 10))
  λ = 0.05: S₀.₀₅ = 1.33 × S₀.₂₀^1.15 with S in INCHES (Woodward et al. 2003, eq. 8; D-032),
            so: S₀.₂₀ in inches = 1000/CN − 10 -> apply -> × 25.4 to mm.
Iₐ = λ S;   Q = (P − Iₐ)² / (P − Iₐ + S) if P > Iₐ, else 0;   V (m³) = Q / 1000 × A (m²).

Per unit: runoff is computed for every CN value present (after the ARC conversion, NEH Table 10-1)
and averaged by area (per-pixel runoff, then area average; METHODS §7).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from floodsource.cn import arc_convert

MM_PER_INCH = 25.4


def retention_mm(cn, lam: float) -> np.ndarray:
    """S in mm for CN (ARC already applied) and initial abstraction ratio λ (0.20 or 0.05)."""
    cn = np.asarray(cn, dtype=float)
    if np.any((cn <= 0) | (cn > 100)):
        raise ValueError("CN must be in (0, 100]")
    s20_in = 1000.0 / cn - 10.0
    if np.isclose(lam, 0.20):
        s_in = s20_in
    elif np.isclose(lam, 0.05):
        s_in = 1.33 * s20_in**1.15
    else:
        raise ValueError(f"no verified S conversion for λ = {lam} (only 0.20 and 0.05)")
    return s_in * MM_PER_INCH


def runoff_mm(P, cn, lam: float) -> np.ndarray:
    """Direct runoff depth Q (mm) for rainfall P (mm)."""
    P = np.asarray(P, dtype=float)
    S = retention_mm(cn, lam)
    Ia = lam * S
    excess = np.maximum(P - Ia, 0.0)
    with np.errstate(invalid="ignore", divide="ignore"):
        q = np.where(P > Ia, excess**2 / (excess + S), 0.0)
    return q


def volume_m3(q_mm, area_m2) -> np.ndarray:
    return np.asarray(q_mm, dtype=float) / 1000.0 * np.asarray(area_m2, dtype=float)


def unit_runoff(hist: pd.DataFrame, P: float, lam: float, arc: str, arc_table, cell_m2: float) -> dict:
    """Area-averaged runoff for one unit.

    hist: rows of (cn, cells) at ARC II for the unit. Each CN is converted to `arc`, runoff is
    computed per CN, and averaged by cell count. Returns Q_mm, V_m3, area_m2 and the area-weighted
    CN used (for reporting only).
    """
    cn2 = hist["cn"].to_numpy()
    cells = hist["cells"].to_numpy(dtype=float)
    cnl = arc_convert(cn2, arc, arc_table).astype(float)
    q = runoff_mm(P, cnl, lam)
    area = cells.sum() * cell_m2
    q_mean = float((q * cells).sum() / cells.sum())
    return {"Q_mm": q_mean, "V_m3": float(volume_m3(q_mean, area)), "area_m2": float(area),
            "cn_mean": float((cnl * cells).sum() / cells.sum())}
