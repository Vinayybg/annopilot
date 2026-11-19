import random

from app.conformal import (
    Item,
    benjamini_hochberg,
    conformal_pvalues,
    iou,
    match_predictions,
    select_confident,
)


def gt(cls, x, y, w=10, h=10):
    return Item(cls, x, y, w, h)


def pred(cls, score, x, y, w=10, h=10):
    return Item(cls, x, y, w, h, score)


def test_iou_basics():
    assert iou(gt("a", 0, 0), gt("a", 0, 0)) == 1.0
    assert iou(gt("a", 0, 0), gt("a", 20, 20)) == 0.0
    assert abs(iou(gt("a", 0, 0), gt("a", 5, 0)) - 1 / 3) < 1e-9


def test_match_requires_class_and_iou():
    gts = [gt("bottle", 0, 0)]
    preds = [pred("can", 0.9, 0, 0), pred("bottle", 0.8, 0, 8), pred("bottle", 0.7, 1, 1)]
    # wrong class; IoU too low (overlap 2/18); the third matches
    assert match_predictions(preds, gts) == [False, False, True]


def test_each_ground_truth_is_claimed_once_highest_score_first():
    gts = [gt("a", 0, 0)]
    preds = [pred("a", 0.5, 0, 0), pred("a", 0.9, 0, 0)]
    assert match_predictions(preds, gts) == [False, True]


def test_pvalues_follow_incorrect_calibration_scores():
    scores = [0.2, 0.4, 0.6, 0.8]
    correct = [False, False, True, True]
    p = conformal_pvalues(scores, correct, [0.1, 0.5, 0.9])
    # wrong scores = {0.2, 0.4}; n=4 -> (1 + count(wrong >= s)) / 5
    assert p == [(1 + 2) / 5, (1 + 0) / 5, (1 + 0) / 5]


def test_bh_selects_nothing_when_pvalues_are_large():
    assert benjamini_hochberg([0.9, 0.8, 0.7], 0.1) == [False, False, False]


def test_bh_cutoff_includes_ties():
    mask = benjamini_hochberg([0.01, 0.01, 0.5, 0.9], 0.1)
    assert mask == [True, True, False, False]


def test_error_rate_is_controlled_on_average():
    """Synthetic detector: P(correct | score) = score. Mean false-discovery proportion <= alpha."""
    rng = random.Random(0)

    def draw(n):
        scores = [rng.random() for _ in range(n)]
        return scores, [rng.random() < s for s in scores]

    alpha, fdps = 0.1, []
    for _ in range(200):
        cs, cc = draw(400)
        ts, tc = draw(400)
        sel = select_confident(cs, cc, ts, alpha)
        n = sum(sel)
        fdps.append(sum(1 for s, ok in zip(sel, tc, strict=True) if s and not ok) / n if n else 0.0)
    mean = sum(fdps) / len(fdps)
    assert mean <= alpha + 0.02
    assert mean > 0.02  # it is not trivially selecting nothing


def test_suppress_overlaps_keeps_the_best_box_per_object():
    from app.conformal import suppress_overlaps
    from app.model_client import Prediction

    wrapper = Prediction("bag_wrapper", 0.43, 100, 100, 50, 50)
    carton = Prediction("carton_paper", 0.64, 102, 98, 52, 50)  # same object, other class
    other = Prediction("bottle", 0.40, 300, 300, 40, 40)  # a different object
    kept = suppress_overlaps([wrapper, carton, other])
    assert kept == [carton, other]  # input order preserved, lower-scored duplicate dropped
    assert suppress_overlaps([]) == []
