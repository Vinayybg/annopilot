import random

from app.conformal import Item
from app.evaluate import (
    ImageData,
    fixed_split_report,
    recall_ceiling,
    resplit_report,
    to_markdown,
)


def synthetic(n_images, rng):
    """One ground-truth box per image plus 3 detections whose chance of being right equals score."""
    images = []
    for i in range(n_images):
        gts = [Item("a", 0, 0, 10, 10)]
        preds, correct, claimed = [], [], False
        for _ in range(3):
            s = rng.random()
            ok = rng.random() < s and not claimed
            claimed = claimed or ok
            preds.append(Item("a", 0 if ok else 100, 0, 10, 10, s))
            correct.append(ok)
        images.append(ImageData(i, gts, preds, correct))
    return images


def test_reports_have_expected_shape_and_sane_values():
    rng = random.Random(1)
    images = synthetic(400, rng)
    fixed = fixed_split_report(images[:200], images[200:])
    assert set(fixed["conformal"]) == {"0.05", "0.1", "0.15", "0.2", "0.3"}
    assert fixed["n_objects"] == 200
    # Selecting more at a looser target
    assert fixed["conformal"]["0.3"]["selected"] >= fixed["conformal"]["0.05"]["selected"]
    # Higher fixed thresholds select fewer boxes
    sel = [fixed["fixed_threshold"][t]["selected"] for t in ("0.3", "0.5", "0.7", "0.9")]
    assert sel == sorted(sel, reverse=True)
    assert 0 < recall_ceiling(images) <= 1


def test_resplit_mean_error_is_near_or_below_target():
    rng = random.Random(2)
    images = synthetic(500, rng)
    rep = resplit_report(images, 200, resplits=60, seed=3)
    for alpha, o in rep.items():
        assert o["mean_error"] <= float(alpha) + 0.03
        assert 0.0 <= o["p90_error"] <= 1.0


def test_markdown_renders():
    rng = random.Random(3)
    images = synthetic(100, rng)
    fixed = fixed_split_report(images[:50], images[50:])
    rep = resplit_report(images, 50, resplits=5)
    meta = {
        "model": "m",
        "threshold": 0.1,
        "n_calib_images": 50,
        "n_test_images": 50,
        "resplits": 5,
        "recall_ceiling_test": 0.7,
        "recall_ceiling_calib": 0.66,
    }
    md = to_markdown(meta, fixed, rep)
    assert "Target error" in md and "re-splits" in md


def test_markdown_includes_detection_section():
    from app.evaluate import detection_report

    img = ImageData(1, [Item("a", 0, 0, 10, 10)], [Item("a", 0, 0, 10, 10, 0.9)], [True])
    det = detection_report([img])
    assert det["coco"]["map"] == 1.0 and det["box_quality"]["mean_iou"] == 1.0
    meta = {
        "model": "m",
        "threshold": 0.1,
        "n_calib_images": 1,
        "n_test_images": 1,
        "resplits": 1,
        "recall_ceiling_test": 1.0,
        "recall_ceiling_calib": 1.0,
    }
    fixed = fixed_split_report([img], [img])
    md = to_markdown(meta, fixed, resplit_report([img, img], 1, 1), det)
    assert "mAP@[.5:.95]: 1.000" in md and "| a | 1.000 | 1.000 |" in md
