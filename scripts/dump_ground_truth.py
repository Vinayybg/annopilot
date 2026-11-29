"""Export the reference boxes of a project's calib and test split to /reports/gt_project<N>.json.

    Get-Content scripts\\dump_ground_truth.py | docker compose exec -T api python - 2

The file maps image sha256 to its split and reference boxes [class, x, y, w, h]. Same selection
as app.evaluate (manual, accepted annotations).
"""

import json
import sys
from pathlib import Path

from sqlalchemy import select

from app.db import SessionLocal
from app.models import Annotation, Image, LabelClass

project = int(sys.argv[1])
out = {}
with SessionLocal() as db:
    names = {c.id: c.name for c in db.scalars(select(LabelClass).where(LabelClass.project_id == project))}
    for im in db.scalars(
        select(Image)
        .where(Image.project_id == project, Image.split.in_(("calib", "test")))
        .order_by(Image.id)
    ):
        anns = db.scalars(
            select(Annotation).where(
                Annotation.image_id == im.id,
                Annotation.source == "manual",
                Annotation.status == "accepted",
            )
        ).all()
        out[im.sha256] = {
            "split": im.split,
            "boxes": [[names[a.class_id], a.bbox_x, a.bbox_y, a.bbox_w, a.bbox_h] for a in anns],
        }
Path(f"/reports/gt_project{project}.json").write_text(json.dumps(out), encoding="utf-8")
print(len(out), "images,", sum(len(v["boxes"]) for v in out.values()), "boxes")
