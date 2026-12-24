"""FS-015 tests: morphometry on known shapes, and the compound ranking."""

import math

import numpy as np
import pandas as pd
import pytest
from rasterio.transform import from_origin

from floodsource import morphometry as mo

T = from_origin(400000, 520000, 30, 30)


def test_square_basin_known_values():
    """10 x 10 cells of 30 m: A = 0.09 km², P = 1.2 km, so Rc = 4π·0.09/1.2² = π/4 ≈ 0.785."""
    m = np.zeros((14, 14), dtype=bool)
    m[2:12, 2:12] = True
    assert mo.staircase_perimeter_cells(m) == 40
    assert mo.smoothed_perimeter_m(m, T, 30) == pytest.approx(1200)
    p = mo.derived(A=0.09, P=1.2, Lb=0.3, L=0.3, N=1, H=0.01)
    assert p["Rc"] == pytest.approx(math.pi / 4)
    assert p["Rf"] == pytest.approx(1.0)
    assert p["Dd"] == pytest.approx(0.3 / 0.09)
    assert p["Rh"] == pytest.approx(0.01 / 0.3)


def test_elongation_is_a_function_of_form_factor():
    """Re = (2/√π)·√Rf for any basin, so the two always rank basins identically."""
    for A, Lb in [(5.0, 4.0), (20.0, 3.0), (1.2, 2.5)]:
        p = mo.derived(A=A, P=10, Lb=Lb, L=1, N=1, H=0.01)
        assert p["Re"] == pytest.approx(2 / math.sqrt(math.pi) * math.sqrt(p["Rf"]))


def test_staircase_perimeter_counts_holes():
    """3 x 3 block with the centre cell missing: 12 outer edges + 4 hole edges."""
    m = np.ones((3, 3), dtype=bool)
    m[1, 1] = False
    assert mo.staircase_perimeter_cells(m) == 16


def test_stream_length_diagonal_steps():
    """Straight step = 30 m, diagonal step = 30·√2 m, non-stream = 0."""
    pointer = np.array([[2, 4, 8]])
    streams = np.array([[True, True, False]])
    np.testing.assert_allclose(mo.stream_length_m(pointer, streams, 30), [[30, 30 * math.sqrt(2), 0]])


def test_basin_length_from_outlet():
    """Outlet at (0, 0); farthest cell at (3, 4) is 5 cells = 150 m away."""
    rr, cc = np.array([0, 1, 3]), np.array([0, 1, 4])
    assert mo.basin_length_m(rr, cc, (0, 0), 30) == pytest.approx(150)


def test_segments_assigned_to_majority_basin():
    """Link 1 has 2 cells in basin 5 and 1 in basin 6 -> basin 5. Link 2 lies in basin 6."""
    links = np.array([[1, 1, 1, 2]])
    basins = np.array([[5, 5, 6, 6]])
    assert mo.segments_per_basin(links, basins) == {5: 1, 6: 1}


def test_rank_table_compound_and_priority():
    """Basin 1 is highest on every parameter -> all ranks 1, compound 1, priority 1."""
    df = pd.DataFrame({"basin_id": [1, 2, 3], **{p: [3.0, 2.0, 1.0] for p in mo.PARAMS}})
    df.loc[2, "Dd"] = 2.0  # tie on Dd between basins 2 and 3 -> both rank 2.5
    t = mo.rank_table(df)
    assert t.loc[t.basin_id == 1, "compound"].item() == 1.0
    assert t.loc[t.basin_id == 2, "rank_Dd"].item() == 2.5
    assert t.basin_id.tolist() == [1, 2, 3]
    assert t.priority.tolist() == [1, 2, 3]
