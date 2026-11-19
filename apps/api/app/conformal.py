"""Conformal labeling for detection boxes.

A model prediction is *correct* when it has the same class as a ground-truth object and
IoU >= 0.5 with it (each ground-truth object can be claimed once, highest score first).

Given a human-labeled calibration set, a conformal p-value for a new prediction with score s is

    p = (1 + #{incorrect calibration predictions with score >= s}) / (n_calibration + 1)

Small p means "an incorrect prediction would rarely score this high". Benjamini-Hochberg over
the p-values of a pool of new predictions selects a set whose expected share of incorrect
predictions (false discovery rate) is at most alpha, if calibration and pool are exchangeable.
"""

from __future__ import annotations

from bisect import bisect_left
from dataclasses import dataclass

IOU_THRESHOLD = 0.5


@dataclass(frozen=True)
class Item:
    """A box with a class; `score` is None for ground truth."""

    cls: str
    x: float
    y: float
    w: float
    h: float
    score: float | None = None


def iou(a: Item, b: Item) -> float:
    ix = max(0.0, min(a.x + a.w, b.x + b.w) - max(a.x, b.x))
    iy = max(0.0, min(a.y + a.h, b.y + b.h) - max(a.y, b.y))
    inter = ix * iy
    union = a.w * a.h + b.w * b.h - inter
    return inter / union if union > 0 else 0.0


def suppress_overlaps(preds: list, iou_threshold: float = IOU_THRESHOLD) -> list:
    """Keep one box per object: highest score first, drop boxes that overlap a kept one.

    The detector often returns the same object twice with different classes (a wrapper as
    "bag_wrapper" and "carton_paper"). Review time goes into rejecting such duplicates, so
    the lower-scored one is dropped regardless of class. `preds` need x, y, w, h and score;
    the input order of the kept boxes is preserved.
    """
    kept: list[int] = []
    for i in sorted(range(len(preds)), key=lambda i: -preds[i].score):
        a = Item("", preds[i].x, preds[i].y, preds[i].w, preds[i].h)
        if all(
            iou(a, Item("", preds[j].x, preds[j].y, preds[j].w, preds[j].h)) < iou_threshold
            for j in kept
        ):
            kept.append(i)
    return [preds[i] for i in sorted(kept)]


def match_predictions(
    preds: list[Item], gts: list[Item], iou_threshold: float = IOU_THRESHOLD
) -> list[bool]:
    """Correctness of each prediction (same order as `preds`)."""
    correct = [False] * len(preds)
    taken: set[int] = set()
    order = sorted(range(len(preds)), key=lambda i: -(preds[i].score or 0.0))
    for i in order:
        best, best_iou = None, iou_threshold
        for g, gt in enumerate(gts):
            if g in taken or gt.cls != preds[i].cls:
                continue
            v = iou(preds[i], gt)
            if v >= best_iou:
                best, best_iou = g, v
        if best is not None:
            taken.add(best)
            correct[i] = True
    return correct


def conformal_pvalues(
    calib_scores: list[float], calib_correct: list[bool], test_scores: list[float]
) -> list[float]:
    wrong = sorted(s for s, ok in zip(calib_scores, calib_correct, strict=True) if not ok)
    n = len(calib_scores)
    out = []
    for s in test_scores:
        n_wrong_at_least_s = len(wrong) - bisect_left(wrong, s)
        out.append((1 + n_wrong_at_least_s) / (n + 1))
    return out


def benjamini_hochberg(pvalues: list[float], alpha: float) -> list[bool]:
    """Selection mask; rejects every p-value up to the largest k with p_(k) <= alpha * k / m."""
    m = len(pvalues)
    ordered = sorted(pvalues)
    cutoff = None
    for k in range(m, 0, -1):
        if ordered[k - 1] <= alpha * k / m:
            cutoff = ordered[k - 1]
            break
    if cutoff is None:
        return [False] * m
    return [p <= cutoff for p in pvalues]


def select_confident(
    calib_scores: list[float],
    calib_correct: list[bool],
    test_scores: list[float],
    alpha: float,
) -> list[bool]:
    if not test_scores:
        return []
    return benjamini_hochberg(conformal_pvalues(calib_scores, calib_correct, test_scores), alpha)
