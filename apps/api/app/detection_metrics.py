"""COCO-style detection metrics, implemented here so the evaluation needs no extra library.

AP of a class at an IoU threshold follows the COCO protocol: predictions of the class are
ranked by score across all images, each is a true positive when it overlaps a still-unmatched
ground-truth box of that class with IoU >= threshold (best overlap first), and the precision
envelope is sampled at 101 recall points. mAP averages over IoU 0.50, 0.55, ..., 0.95 and over
the classes that occur in the ground truth.
"""

from __future__ import annotations

import random

from app.conformal import Item, iou

IOU_THRESHOLDS = tuple(round(0.5 + 0.05 * i, 2) for i in range(10))


def average_precision(
    images: list[tuple[list[Item], list[Item]]], cls: str, iou_threshold: float
) -> float | None:
    """AP of one class; None when the class has no ground-truth box. images = (preds, gts)."""
    gts = [[g for g in gt if g.cls == cls] for _, gt in images]
    n_gt = sum(len(g) for g in gts)
    if n_gt == 0:
        return None
    ranked = sorted(
        (
            (p.score or 0.0, i, p)
            for i, (preds, _) in enumerate(images)
            for p in preds
            if p.cls == cls
        ),
        key=lambda t: -t[0],
    )
    taken = [[False] * len(g) for g in gts]
    tp: list[int] = []
    for _, i, p in ranked:
        best, best_iou = None, iou_threshold
        for k, g in enumerate(gts[i]):
            if taken[i][k]:
                continue
            v = iou(p, g)
            if v >= best_iou:
                best, best_iou = k, v
        if best is None:
            tp.append(0)
        else:
            taken[i][best] = True
            tp.append(1)
    precision, recall, hits = [], [], 0
    for n, t in enumerate(tp, 1):
        hits += t
        precision.append(hits / n)
        recall.append(hits / n_gt)
    for k in range(len(precision) - 2, -1, -1):  # monotone precision envelope
        precision[k] = max(precision[k], precision[k + 1])
    total = 0.0
    for r in (j / 100 for j in range(101)):
        # first rank whose recall reaches r; recall never reached counts as precision 0
        total += next((p for p, rec in zip(precision, recall, strict=True) if rec >= r), 0.0)
    return total / 101


def coco_map(images: list[tuple[list[Item], list[Item]]]) -> dict:
    classes = sorted({g.cls for _, gts in images for g in gts})
    per_class: dict[str, dict[float, float]] = {}
    for c in classes:
        per_class[c] = {t: average_precision(images, c, t) or 0.0 for t in IOU_THRESHOLDS}

    def mean(vals: list[float]) -> float:
        return sum(vals) / len(vals) if vals else 0.0

    return {
        "map": mean([mean(list(v.values())) for v in per_class.values()]),
        "ap50": mean([v[0.5] for v in per_class.values()]),
        "ap75": mean([v[0.75] for v in per_class.values()]),
        "per_class_map": {c: mean(list(v.values())) for c, v in per_class.items()},
        "per_class_ap50": {c: v[0.5] for c, v in per_class.items()},
        "n_objects": sum(len(g) for _, g in images),
    }


def mean_matched_iou(
    images: list[tuple[list[Item], list[Item]]], min_score: float, iou_threshold: float = 0.5
) -> dict:
    """Box quality: mean IoU of the predictions (score >= min_score) that match an object."""
    ious: list[float] = []
    n_pred = 0
    for preds, gts in images:
        taken: set[int] = set()
        for p in sorted(
            (p for p in preds if (p.score or 0.0) >= min_score), key=lambda p: -p.score
        ):
            n_pred += 1
            best, best_iou = None, iou_threshold
            for k, g in enumerate(gts):
                if k in taken or g.cls != p.cls:
                    continue
                v = iou(p, g)
                if v >= best_iou:
                    best, best_iou = k, v
            if best is not None:
                taken.add(best)
                ious.append(best_iou)
    return {
        "min_score": min_score,
        "predictions": n_pred,
        "matched": len(ious),
        "mean_iou": sum(ious) / len(ious) if ious else None,
    }


def _percentile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(q * (len(ordered) - 1) + 0.5))]


def bootstrap_map(images: list[tuple[list[Item], list[Item]]], n: int = 200, seed: int = 0) -> dict:
    """95% interval of mAP@[.5:.95] from resampling whole images with replacement."""
    rng = random.Random(seed)
    stats = []
    for _ in range(n):
        sample = [images[rng.randrange(len(images))] for _ in images]
        stats.append(coco_map(sample)["map"])
    return {"lo": _percentile(stats, 0.025), "hi": _percentile(stats, 0.975), "n_boot": n}


def paired_bootstrap_map(
    a: list[tuple[list[Item], list[Item]]],
    b: list[tuple[list[Item], list[Item]]],
    n: int = 200,
    seed: int = 0,
) -> dict:
    """mAP(a) - mAP(b) on the same images, with a 95% interval over resampled images.

    `a` and `b` hold the predictions of two models for the same images, in the same order. If the
    interval contains 0, the difference is not significant at this sample size.
    """
    if len(a) != len(b):
        raise ValueError("both models need predictions for the same images")
    rng = random.Random(seed)
    diffs = []
    for _ in range(n):
        idx = [rng.randrange(len(a)) for _ in a]
        diffs.append(coco_map([a[i] for i in idx])["map"] - coco_map([b[i] for i in idx])["map"])
    lo, hi = _percentile(diffs, 0.025), _percentile(diffs, 0.975)
    return {
        "diff": coco_map(a)["map"] - coco_map(b)["map"],
        "lo": lo,
        "hi": hi,
        "significant": lo > 0 or hi < 0,
        "n_boot": n,
    }
