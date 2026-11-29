"""How sure are we that the average score covers more objects than the Large score?

Two paired checks on the stored predictions (no model is run), for the same random
calibration/test splits and the same test images for both scores:

  splits  300 random calibration/test re-splits (as in agreement_conformal.py): the difference
          in objects covered (average minus Large) per re-split.
  boot    20 re-splits, and for each 20 resamples of the test images with replacement (the
          calibration images stay fixed, so calibration and test stay separate): the
          difference per resample. This adds the uncertainty from having only 300 test images.

    python scripts/agreement_conformal_ci.py splits
    python scripts/agreement_conformal_ci.py boot
    python scripts/agreement_conformal_ci.py report

The report mode writes reports/agreement_conformal_ci.md from the two result files.
"""

import json
import random
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root / "apps" / "api"))
from app.conformal import Item, iou, match_predictions, select_confident  # noqa: E402

rep = root / "reports"
ALPHAS = (0.05, 0.10, 0.20)
mode = sys.argv[1]


def load():
    gt = json.loads((rep / "gt_project2.json").read_text())
    large = json.loads((rep / "large" / "pred_cache_project2.json").read_text())[
        "images"
    ]
    owl = json.loads((rep / "pred_cache_project2_openvocab.json").read_text())["images"]
    images = []
    for sha, g in gt.items():
        gts = [Item(c, x, y, w, h) for c, x, y, w, h in g["boxes"]]
        preds = [Item(c, x, y, w, h, s) for c, s, x, y, w, h in large.get(sha, [])]
        correct = match_predictions(preds, gts)
        avg = []
        for p in preds:
            o = max(
                (
                    q[1]
                    for q in owl.get(sha, [])
                    if q[0] == p.cls
                    and iou(p, Item(q[0], q[2], q[3], q[4], q[5])) >= 0.5
                ),
                default=0.0,
            )
            avg.append((p.score + o) / 2)
        images.append(
            {
                "n_gt": len(gts),
                "large": [p.score for p in preds],
                "mean": avg,
                "correct": correct,
                "split": g["split"],
            }
        )
    return images


def flat(imgs, key):
    return [s for im in imgs for s in im[key]], [
        c for im in imgs for c in im["correct"]
    ]


def covered(calib, test, key, alpha):
    cs, cc = flat(calib, key)
    ts, tc = flat(test, key)
    n_obj = sum(im["n_gt"] for im in test)
    sel = select_confident(cs, cc, ts, alpha)
    n_sel = sum(sel)
    n_ok = sum(1 for s, c in zip(sel, tc, strict=True) if s and c)
    return n_ok / n_obj, ((n_sel - n_ok) / n_sel if n_sel else 0.0)


if mode in ("splits", "boot"):
    images = load()
    n_calib = sum(1 for im in images if im["split"] == "calib")
    rng = random.Random(1)
    pool = list(images)
    diffs = {a: [] for a in ALPHAS}
    if mode == "splits":
        for _ in range(300):
            rng.shuffle(pool)
            calib, test = pool[:n_calib], pool[n_calib:]
            for a in ALPHAS:
                diffs[a].append(
                    covered(calib, test, "mean", a)[0]
                    - covered(calib, test, "large", a)[0]
                )
    else:
        for _ in range(20):
            rng.shuffle(pool)
            calib, test = pool[:n_calib], pool[n_calib:]
            for _ in range(20):
                boot = [rng.choice(test) for _ in test]
                for a in ALPHAS:
                    diffs[a].append(
                        covered(calib, boot, "mean", a)[0]
                        - covered(calib, boot, "large", a)[0]
                    )
    (rep / f"agreement_conformal_ci_{mode}.json").write_text(
        json.dumps({str(a): v for a, v in diffs.items()}), encoding="utf-8"
    )
    print("done", mode, {a: len(v) for a, v in diffs.items()})
else:
    lines = [
        "# Is the gain from the average score real? (objects covered, average minus Large)",
        "",
        "Same splits and the same test images for both scores. Differences are in percentage "
        "points of all objects.",
        "",
        "| Check | Target error | Mean difference | 2.5% to 97.5% of the differences | Share above 0 |",
        "|---|---|---|---|---|",
    ]
    names = {
        "splits": "300 random re-splits",
        "boot": "400 resamples of the test images (20 re-splits x 20)",
    }
    for m in ("splits", "boot"):
        data = json.loads((rep / f"agreement_conformal_ci_{m}.json").read_text())
        for a in ALPHAS:
            v = sorted(data[str(a)])
            n = len(v)
            lo, hi = v[int(0.025 * (n - 1) + 0.5)], v[int(0.975 * (n - 1) + 0.5)]
            lines.append(
                f"| {names[m]} | {100 * a:.0f}% | {100 * sum(v) / n:+.1f} | "
                f"{100 * lo:+.1f} to {100 * hi:+.1f} | {100 * sum(1 for x in v if x > 0) / n:.0f}% |"
            )
    lines += [
        "",
        "The interval covers the spread between splits (first check) and between test samples "
        "(second check); it is not a guarantee for new data from other sources. The calibration "
        "images are the same 225 in the second check's resamples of each split.",
    ]
    (rep / "agreement_conformal_ci.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    print("\n".join(lines))
