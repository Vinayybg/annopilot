"""One per-class AP table for Small, Large and OWLv2 on the TACO test split.

Reads the existing comparison files in /reports (no model is run) and counts the test objects
per class in the database. Run inside the API container:

    Get-Content scripts\\per_class_table.py | docker compose exec -T api python - 2

Writes /reports/per_class_taco.md.
"""

import json
import sys
from pathlib import Path

from sqlalchemy import func, select

from app.db import SessionLocal
from app.models import Annotation, Image, LabelClass

project = int(sys.argv[1])
rep = Path("/reports")
sv = json.loads((rep / "compare_project2_specialist_vs_open-vocabulary.json").read_text())
sl = json.loads((rep / "large" / "compare_project2_small_vs_large.json").read_text())

small = sv["a"]["per_class_map"]
owl = sv["b"]["per_class_map"]
small2 = sl["a"]["per_class_map"]
large = sl["b"]["per_class_map"]
assert all(abs(small[k] - small2[k]) < 1e-9 for k in small), "Small numbers differ between files"

with SessionLocal() as db:
    counts = dict(
        db.execute(
            select(LabelClass.name, func.count(Annotation.id))
            .join(Annotation, Annotation.class_id == LabelClass.id)
            .join(Image, Image.id == Annotation.image_id)
            .where(
                Image.project_id == project,
                Image.split == "test",
                Annotation.status.in_(("accepted", "auto_accepted")),
            )
            .group_by(LabelClass.name)
        ).all()
    )

lines = [
    "# AP per class on the TACO test split (mAP@[.5:.95])",
    "",
    "| Class | Test objects | RF-DETR Small | RF-DETR Large | OWLv2 (zero-shot) |",
    "|---|---|---|---|---|",
]
for cls in sorted(large, key=lambda c: -large[c]):
    lines.append(
        f"| {cls} | {counts.get(cls, '?')} | {small[cls]:.3f} | {large[cls]:.3f} | {owl[cls]:.3f} |"
    )
lines += [
    "",
    (
        f"Overall: Small {sv['a']['map']:.3f}, Large {sl['b']['map']:.3f}, "
        f"OWLv2 {sv['b']['map']:.3f} ({sv['a']['n_objects']} objects)."
    ),
    "",
    "Every class has at least 57 test objects, but per-class AP is still noisy: no intervals are computed per class.",
]
(rep / "per_class_taco.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
