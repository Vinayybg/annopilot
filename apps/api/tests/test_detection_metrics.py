import pytest

from app.conformal import Item
from app.detection_metrics import average_precision, coco_map, mean_matched_iou


def gt(cls="a", x=0.0):
    return Item(cls, x, 0, 10, 10)


def pred(score, cls="a", x=0.0):
    return Item(cls, x, 0, 10, 10, score)


def test_perfect_predictions_score_one():
    images = [([pred(0.9)], [gt()]), ([pred(0.8, x=50)], [gt(x=50)])]
    r = coco_map(images)
    assert r["map"] == pytest.approx(1.0) and r["ap50"] == pytest.approx(1.0)


def test_no_predictions_score_zero():
    r = coco_map([([], [gt()])])
    assert r["map"] == 0.0 and r["ap50"] == 0.0


def test_false_positive_ranked_first_lowers_ap():
    images = [([pred(0.9, x=100), pred(0.5)], [gt()])]  # wrong box first, right box second
    assert average_precision(images, "a", 0.5) == pytest.approx(0.5)


def test_wrong_class_never_matches_and_classes_without_objects_are_skipped():
    images = [([pred(0.9, cls="b")], [gt(cls="a")])]
    r = coco_map(images)
    assert r["per_class_map"] == {"a": 0.0}  # class "b" has no ground truth, so it is not scored


def test_looser_overlap_counts_only_at_low_iou_thresholds():
    shifted = Item("a", 3, 0, 10, 10, 0.9)  # IoU = 7/13 = 0.54 with the ground truth
    images = [([shifted], [gt()])]
    assert average_precision(images, "a", 0.5) == pytest.approx(1.0)
    assert average_precision(images, "a", 0.6) == 0.0


def test_mean_matched_iou():
    shifted = Item("a", 3, 0, 10, 10, 0.9)
    r = mean_matched_iou([([shifted, pred(0.2, x=100)], [gt()])], min_score=0.3)
    assert r["matched"] == 1 and r["predictions"] == 1
    assert r["mean_iou"] == pytest.approx(7 / 13)
