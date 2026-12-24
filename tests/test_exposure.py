"""FS-042 tests: downstream path, zone selection and building counts on hand-made grids."""

import numpy as np

from floodsource import exposure as ex


def test_downstream_path_follows_next_cells():
    nxt = np.array([1, 2, 3, -1, 3])  # 0 -> 1 -> 2 -> 3 (end); 4 joins at 3
    assert ex.downstream_path(nxt, 0).tolist() == [0, 1, 2, 3]
    assert ex.downstream_path(nxt, 4).tolist() == [4, 3]


def test_downstream_path_stops_on_loop():
    assert ex.downstream_path(np.array([1, 0]), 0).tolist() == [0, 1]


def test_zone_mask_low_ground_draining_to_path_only():
    """1 x 5 grid. Path = cells 2, 3. Cell 0 drains to 2 with HAND 1 m (in at 2 m);
    cell 1 drains to 2 with HAND 4 m (out at 2 m, in at 5 m); cell 4 drains elsewhere."""
    target = np.array([[2, 2, 2, 3, 4]])
    hand = np.array([[1.0, 4.0, 0.0, 0.0, 0.5]])
    path = np.array([2, 3])
    none = np.zeros((1, 5), bool)
    assert ex.zone_mask(target, path, hand, 2, none).tolist() == [[True, False, True, True, False]]
    assert ex.zone_mask(target, path, hand, 5, none).tolist() == [[True, True, True, True, False]]


def test_zone_mask_excludes_own_subcatchment():
    target = np.array([[1, 1, 1]])
    hand = np.zeros((1, 3))
    own = np.array([[True, False, False]])
    assert ex.zone_mask(target, np.array([1]), hand, 2, own).tolist() == [[False, True, True]]


def test_building_counts_per_cell():
    c = ex.building_counts(np.array([0, 0, 1, 5]), np.array([1, 1, 0, 0]), (2, 2))
    assert c.tolist() == [[0, 2], [1, 0]]  # the point at row 5 is off the grid
