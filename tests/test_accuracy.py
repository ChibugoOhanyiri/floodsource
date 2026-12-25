"""FS-024 tests: accuracy metrics on a hand-calculated confusion matrix."""

import pandas as pd
import pytest

from floodsource import accuracy as ac


def _cm():
    """Rows = map, columns = reference. 100 points:
                 ref trees  ref built
    map trees        45          5
    map built        10         40
    OA = 85/100 = 0.85. Row totals 50, 50; column totals 55, 45.
    p_e = (50×55 + 50×45) / 100² = 0.5, so κ = (0.85 − 0.5) / (1 − 0.5) = 0.70.
    UA trees = 45/50 = 0.90, UA built = 40/50 = 0.80; PA trees = 45/55 = 0.818, PA built = 40/45 = 0.889."""
    m = ["trees"] * 50 + ["built"] * 50
    r = ["trees"] * 45 + ["built"] * 5 + ["trees"] * 10 + ["built"] * 40
    return ac.confusion(m, r, ["trees", "built"])


def test_confusion_counts():
    assert _cm().to_numpy().tolist() == [[45, 5], [10, 40]]


def test_metrics_hand_calculated():
    m = ac.metrics(_cm())
    assert m["n"] == 100
    assert m["overall_accuracy"] == pytest.approx(0.85)
    assert m["kappa"] == pytest.approx(0.70)
    assert m["users_accuracy"]["trees"] == pytest.approx(0.90)
    assert m["producers_accuracy"]["trees"] == pytest.approx(45 / 55)
    assert m["producers_accuracy"]["built"] == pytest.approx(40 / 45)


def test_area_weighted_oa():
    """Trees cover 90% of the map, built 10%: 0.9 × 0.90 + 0.1 × 0.80 = 0.89."""
    assert ac.area_weighted_oa({"trees": 0.9, "built": 0.8}, {"trees": 0.9, "built": 0.1}) == pytest.approx(0.89)


def test_load_labels_drops_unsure_and_rejects_typos(tmp_path):
    pd.DataFrame({"point_id": ["a", "b", "c"], "owner_label": ["trees", "unsure", None]}).to_csv(tmp_path / "b.csv", index=False)
    pd.DataFrame({"point_id": ["a", "b", "c"], "map_class": ["trees", "built", "water"]}).to_csv(tmp_path / "k.csv", index=False)
    df, dropped = ac.load_labels(tmp_path / "b.csv", tmp_path / "k.csv")
    assert len(df) == 1 and dropped == {"empty": 1, "unsure": 1}
    pd.DataFrame({"point_id": ["a"], "owner_label": ["tree"]}).to_csv(tmp_path / "b2.csv", index=False)
    with pytest.raises(ValueError):
        ac.load_labels(tmp_path / "b2.csv", tmp_path / "k.csv")


def test_cn_agreement_area_weighted():
    """Map trees (90% of area): 2 points, one also trees (diff 0), one shrub (CN 77 vs 77, diff 0).
    Map built (10%): 2 points, one bare (94 − 92 = +2), one built (0). Mean diff: 0.9×0 + 0.1×1 = 0.1."""
    df = pd.DataFrame({"map_class": ["trees", "trees", "built", "built"],
                       "map_cn": [77, 77, 92, 92], "ref_cn": [77, 77, 94, 92]})
    r = ac.cn_agreement(df, {"trees": 0.9, "built": 0.1})
    assert r["points_same_cn"] == 0.75
    assert r["area_weighted_mean_cn_difference"] == pytest.approx(0.1)
    assert r["area_weighted_mean_abs_cn_difference"] == pytest.approx(0.1)
