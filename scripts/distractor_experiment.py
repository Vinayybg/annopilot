"""Do "confuser" labels remove look-alike errors? (read only, writes /reports files)

Idea: the open-vocabulary model only knows the label names it is given. If a look-alike object
(a ukulele next to the label "guitar") has no label of its own, the model assigns the nearest
label. Adding the look-alike as an extra label gives it somewhere else to go.

For every audited box of a project the script re-runs OWLv2 on its image with the project labels
plus the confuser labels, finds the predictions that overlap the audited box (IoU >= 0.5) and
records the best score per label. The rule is applied offline in the report: a box is dropped
if the best overlapping label is a confuser.

    Get-Content scripts\\distractor_experiment.py | docker compose exec -T api python - 15

Writes /reports/distractor_raw.json and /reports/distractor_experiment.md.
"""

import json
import os
import sys
from collections import defaultdict
from pathlib import Path

import httpx
from sqlalchemy import select

from app.db import SessionLocal
from app.models import Annotation, AnnotationEvent, Image, LabelClass
from app.storage import get_storage

CONFUSERS = ["ukulele", "banjo", "toucan", "sandwich", "shoe"]
project = int(sys.argv[1])
base = os.environ.get("MODEL_URL", "http://model:8001")
storage = get_storage()


def iou(a, b):
    ix = max(0.0, min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = a[2] * a[3] + b[2] * b[3] - inter
    return inter / union if union > 0 else 0.0


with SessionLocal() as db:
    verdicts = {}
    for e in db.scalars(
        select(AnnotationEvent)
        .where(AnnotationEvent.project_id == project, AnnotationEvent.action == "audit")
        .order_by(AnnotationEvent.id)
    ):
        verdicts[e.annotation_id] = e.data["verdict"]
    labels = [c.name for c in db.scalars(select(LabelClass).where(LabelClass.project_id == project))]
    boxes = []
    for ann_id, verdict in verdicts.items():
        a = db.get(Annotation, ann_id)
        im = db.get(Image, a.image_id)
        boxes.append(
            {
                "annotation": ann_id,
                "verdict": verdict,
                "class": db.get(LabelClass, a.class_id).name,
                "score": a.score,
                "bbox": [a.bbox_x, a.bbox_y, a.bbox_w, a.bbox_h],
                "image": im.filename,
                "path": str(storage.image_path(im.project_id, im.sha256, im.ext)),
            }
        )

by_image = defaultdict(list)
for b in boxes:
    by_image[b["path"]].append(b)

all_labels = labels + CONFUSERS
print(f"{len(boxes)} boxes on {len(by_image)} images; labels: {all_labels}", flush=True)
with httpx.Client(timeout=300) as client:
    for n, (path, bs) in enumerate(by_image.items(), 1):
        r = client.post(
            f"{base}/predict",
            params=[("model", "open-vocab"), ("threshold", "0.05")]
            + [("labels", x) for x in all_labels],
            files={"file": (Path(path).name, Path(path).read_bytes())},
        )
        r.raise_for_status()
        dets = r.json()["detections"]
        for b in bs:
            best = {}
            for d in dets:
                bb = d["bbox"]
                if iou(b["bbox"], [bb["x"], bb["y"], bb["w"], bb["h"]]) >= 0.5:
                    best[d["class_name"]] = max(best.get(d["class_name"], 0.0), d["score"])
            b["overlapping"] = best
        print(f"{n}/{len(by_image)}", flush=True)
for b in boxes:
    b.pop("path")
Path("/reports/distractor_raw.json").write_text(json.dumps(boxes, indent=1), encoding="utf-8")


def won_by_confuser(b, allowed):
    ov = b["overlapping"]
    if not ov:
        return False
    top = max(ov, key=ov.get)
    return top in allowed


def row(allowed):
    dropped = [b for b in boxes if won_by_confuser(b, allowed)]
    dw = sum(1 for b in dropped if b["verdict"] == "incorrect")
    dc = len(dropped) - dw
    wrong = sum(1 for b in boxes if b["verdict"] == "incorrect")
    left = len(boxes) - len(dropped)
    return dw, dc, (wrong - dw), left


lines = [
    "# Confuser labels on the audited boxes",
    "",
    f"{len(boxes)} audited boxes. A box is dropped when the best-scoring overlapping prediction "
    "(IoU >= 0.5) carries a confuser label instead of a project label.",
    "",
    "| Confuser labels | Wrong boxes dropped | Correct boxes dropped | Wrong left | Boxes left | Error rate after |",
    "|---|---|---|---|---|---|",
    f"| none (as audited) | 0 | 0 | {row(set())[2]} | {row(set())[3]} | "
    f"{100 * row(set())[2] / row(set())[3]:.1f}% |",
]
for allowed in [{c} for c in CONFUSERS] + [set(CONFUSERS)]:
    dw, dc, wl, left = row(allowed)
    name = ", ".join(sorted(allowed)) if len(allowed) == 1 else "all five"
    lines.append(f"| {name} | {dw} | {dc} | {wl} | {left} | {100 * wl / left:.1f}% |")
lines += [
    "",
    "Caveat: the confuser labels were chosen after seeing the audit errors, so the result is "
    "optimistic. It shows that the idea can work, not how much it would help on new data.",
]
Path("/reports/distractor_experiment.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
