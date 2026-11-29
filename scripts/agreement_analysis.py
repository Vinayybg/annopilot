"""Does agreement between two detectors predict which boxes are right? (standard library only)

Uses the stored predictions of RF-DETR Large and OWLv2 on the TACO test split and the reference
boxes. A Large box is "right" if it matches an unused reference box of the same class at IoU >= 0.5
(greedy, highest score first). Four ways of ranking the boxes are compared by how well they put
right boxes above wrong ones (AUC) and by the precision of the top-K boxes:

    large   the score of RF-DETR Large
    owl     the best score OWLv2 gives to a box of the same class at IoU >= 0.5 (0 if none)
    min     the smaller of the two
    mean    the average of the two

    python scripts/agreement_analysis.py

Writes reports/agreement_analysis.md. No model is run; all inputs are in reports/.
"""

import json
import random
from pathlib import Path

root = Path(__file__).resolve().parent.parent
rep = root / "reports"
gt = json.loads((rep / "gt_project2.json").read_text())
large = json.loads((rep / "large" / "pred_cache_project2.json").read_text())["images"]
owl = json.loads((rep / "pred_cache_project2_openvocab.json").read_text())["images"]


def iou(a, b):
    ix = max(0.0, min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = a[2] * a[3] + b[2] * b[3] - inter
    return inter / union if union > 0 else 0.0


def build(min_score):
    per_image = []
    n_objects = 0
    for sha, g in gt.items():
        if g["split"] != "test":
            continue
        n_objects += len(g["boxes"])
        preds = sorted((p for p in large.get(sha, []) if p[1] >= min_score), key=lambda p: -p[1])
        used = set()
        rows = []
        for cls, score, x, y, w, h in preds:
            best, best_i = 0.0, None
            for i, (gc, gx, gy, gw, gh) in enumerate(g["boxes"]):
                if gc == cls and i not in used:
                    v = iou((x, y, w, h), (gx, gy, gw, gh))
                    if v > best:
                        best, best_i = v, i
            right = best >= 0.5
            if right:
                used.add(best_i)
            o = max(
                (
                    q[1]
                    for q in owl.get(sha, [])
                    if q[0] == cls and iou((x, y, w, h), (q[2], q[3], q[4], q[5])) >= 0.5
                ),
                default=0.0,
            )
            rows.append((score, o, right))
        per_image.append(rows)
    return per_image, n_objects


RANKERS = {
    "large": lambda s, o: s,
    "owl": lambda s, o: o,
    "min": lambda s, o: min(s, o),
    "mean": lambda s, o: (s + o) / 2,
}


def auc(rows, f):
    pos = sorted(f(s, o) for s, o, r in rows if r)
    neg = sorted(f(s, o) for s, o, r in rows if not r)
    if not pos or not neg:
        return float("nan")
    # probability that a right box scores above a wrong one (ties count half)
    import bisect

    total = 0.0
    for v in pos:
        lo = bisect.bisect_left(neg, v)
        hi = bisect.bisect_right(neg, v)
        total += lo + 0.5 * (hi - lo)
    return total / (len(pos) * len(neg))


def topk(rows, f, k):
    top = sorted(rows, key=lambda t: -f(t[0], t[1]))[:k]
    return sum(1 for t in top if t[2]) / len(top)


lines = [
    "# Does agreement between two detectors predict right boxes?",
    "",
    "RF-DETR Large boxes on the TACO test split, judged against the reference boxes (IoU >= 0.5, "
    "same class). 'owl' is the best score OWLv2 gives a box of the same class at IoU >= 0.5.",
]
for min_score in (0.1, 0.3):
    per_image, n_obj = build(min_score)
    rows = [r for img in per_image for r in img]
    n_right = sum(1 for r in rows if r[2])
    lines += [
        "",
        f"## Large boxes with score >= {min_score}",
        "",
        f"{len(rows)} boxes on {len(per_image)} images, {n_right} right "
        f"({100 * n_right / len(rows):.1f}%), {n_obj} reference objects.",
        "",
        "| Ranking | AUC | Precision top 100 | top 200 | top 300 | top 400 |",
        "|---|---|---|---|---|---|",
    ]
    for name, f in RANKERS.items():
        lines.append(
            f"| {name} | {auc(rows, f):.3f} | "
            + " | ".join(f"{100 * topk(rows, f, k):.1f}%" for k in (100, 200, 300, 400))
            + " |"
        )
    rng = random.Random(0)
    base = auc(rows, RANKERS["large"])
    for name in ("min", "mean"):
        diffs = []
        for _ in range(200):
            sample = [rng.choice(per_image) for _ in per_image]
            flat = [r for img in sample for r in img]
            diffs.append(auc(flat, RANKERS[name]) - auc(flat, RANKERS["large"]))
        diffs.sort()
        lines += [
            "",
            f"AUC of '{name}' minus AUC of 'large': {auc(rows, RANKERS[name]) - base:+.3f} "
            f"(95% interval {diffs[5]:+.3f} to {diffs[194]:+.3f}, 200 resamples of whole images).",
        ]
lines += [
    "",
    "Note: 'min' and 'mean' were the only combinations tried; none was tuned on this data.",
]
(rep / "agreement_analysis.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
