"""Conformal auto-accept with the Large score versus the average of the Large and OWLv2 scores.

Same procedure as app.evaluate (calibration and test images pooled, 300 random re-splits with the
original calibration size, Benjamini-Hochberg at several target error levels), but run on the
stored predictions in reports/, once with the Large score and once with the average score as the
conformal score. No model is run.

    python scripts/agreement_conformal.py

Writes reports/agreement_conformal.md.
"""

import json
import random
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root / "apps" / "api"))
from app.conformal import Item, iou, match_predictions, select_confident  # noqa: E402

rep = root / "reports"
gt = json.loads((rep / "gt_project2.json").read_text())
large = json.loads((rep / "large" / "pred_cache_project2.json").read_text())["images"]
owl = json.loads((rep / "pred_cache_project2_openvocab.json").read_text())["images"]
ALPHAS = (0.05, 0.10, 0.20)
RESPLITS = 300


def per_image(sha):
    gts = [Item(c, x, y, w, h) for c, x, y, w, h in gt[sha]["boxes"]]
    preds = [Item(c, x, y, w, h, s) for c, s, x, y, w, h in large.get(sha, [])]
    correct = match_predictions(preds, gts)
    avg = []
    for p in preds:
        o = max(
            (
                q[1]
                for q in owl.get(sha, [])
                if q[0] == p.cls and iou(p, Item(q[0], q[2], q[3], q[4], q[5])) >= 0.5
            ),
            default=0.0,
        )
        avg.append((p.score + o) / 2)
    return {"n_gt": len(gts), "large": [p.score for p in preds], "mean": avg, "correct": correct}


images = [per_image(sha) for sha in gt]
n_calib = sum(1 for v in gt.values() if v["split"] == "calib")
print(len(images), "images,", n_calib, "calibration size", flush=True)


def flat(imgs, key):
    return [s for im in imgs for s in im[key]], [c for im in imgs for c in im["correct"]]


results = {}
for key in ("large", "mean"):
    rng = random.Random(0)
    pool = list(images)
    runs = {a: [] for a in ALPHAS}
    for _ in range(RESPLITS):
        rng.shuffle(pool)
        calib, test = pool[:n_calib], pool[n_calib:]
        cs, cc = flat(calib, key)
        ts, tc = flat(test, key)
        n_obj = sum(im["n_gt"] for im in test)
        for a in ALPHAS:
            sel = select_confident(cs, cc, ts, a)
            n_sel = sum(sel)
            n_ok = sum(1 for s, c in zip(sel, tc, strict=True) if s and c)
            runs[a].append(((n_sel - n_ok) / n_sel if n_sel else 0.0, n_ok / n_obj, n_sel))
    results[key] = runs

lines = [
    "# Conformal auto-accept: Large score versus average of Large and OWLv2",
    "",
    f"{len(images)} TACO images ({n_calib} calibration size), {RESPLITS} random re-splits "
    "(same seed for both scores, same re-splits). Error = share of wrong boxes among the "
    "auto-accepted ones; covered = right auto-accepted boxes as a share of all objects.",
    "",
    "| Target error | Score | Mean error | Runs above target | Mean objects covered |",
    "|---|---|---|---|---|",
]
for a in ALPHAS:
    for key, name in (("large", "Large"), ("mean", "average")):
        v = results[key][a]
        err = sum(e for e, _, _ in v) / len(v)
        above = sum(1 for e, _, _ in v if e > a) / len(v)
        cov = sum(c for _, c, _ in v) / len(v)
        lines.append(f"| {100 * a:.0f}% | {name} | {100 * err:.1f}% | {100 * above:.0f}% | {100 * cov:.1f}% |")
lines += [
    "",
    "The average score needs OWLv2 as well, which costs about 8 s more per image on a CPU.",
]
(rep / "agreement_conformal.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
