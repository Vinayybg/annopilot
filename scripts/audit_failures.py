#!/usr/bin/env python3
"""Failure-case table from the audit of one project (read only, writes a markdown report).

Run inside the API container:

    Get-Content scripts\\audit_failures.py | docker compose exec -T api python - 15

The final verdict of each audited box counts (a box that was re-judged is counted once).
Writes /reports/audit_failures.md.
"""

import sys
from collections import defaultdict
from pathlib import Path
from statistics import median

from sqlalchemy import select

from app.db import SessionLocal
from app.models import Annotation, AnnotationEvent, Image, LabelClass

project = int(sys.argv[1])
out = Path("/reports/audit_failures.md")

with SessionLocal() as db:
    events = db.scalars(
        select(AnnotationEvent)
        .where(AnnotationEvent.project_id == project, AnnotationEvent.action == "audit")
        .order_by(AnnotationEvent.id)
    ).all()
    final: dict[int, str] = {}
    for e in events:
        final[e.annotation_id] = e.data["verdict"]
    rows = []
    for ann_id, verdict in final.items():
        a = db.get(Annotation, ann_id)
        im = db.get(Image, a.image_id)
        cls = db.get(LabelClass, a.class_id).name
        rows.append((cls, verdict == "incorrect", a.score, im.filename))

per_class: dict[str, list] = defaultdict(list)
for r in rows:
    per_class[r[0]].append(r)

n_all, wrong_all = len(rows), sum(r[1] for r in rows)
lines = [
    f"# Audit failures, project {project}",
    "",
    (
        f"{n_all} audited boxes, {wrong_all} wrong ({100 * wrong_all / n_all:.1f}%). "
        "The final verdict of each box counts."
    ),
    "",
    "## Error rate per class",
    "",
    "| Class | Audited | Wrong | Error rate |",
    "|---|---|---|---|",
]
for cls in sorted(
    per_class, key=lambda c: -sum(r[1] for r in per_class[c]) / len(per_class[c])
):
    rs = per_class[cls]
    w = sum(r[1] for r in rs)
    lines.append(f"| {cls} | {len(rs)} | {w} | {100 * w / len(rs):.1f}% |")

scored = [r for r in rows if r[2] is not None]
if scored:
    wrong_s = [r[2] for r in scored if r[1]]
    right_s = [r[2] for r in scored if not r[1]]
    cut = median(r[2] for r in scored)
    low = [r for r in scored if r[2] < cut]
    high = [r for r in scored if r[2] >= cut]
    lines += [
        "",
        "## Do model scores separate right from wrong boxes?",
        "",
        "| | Boxes | Median score |",
        "|---|---|---|",
        f"| Correct | {len(right_s)} | {median(right_s):.3f} |",
        f"| Wrong | {len(wrong_s)} | {median(wrong_s):.3f} |"
        if wrong_s
        else "| Wrong | 0 | - |",
        "",
        (
            f"Split at the median score ({cut:.3f}): "
            f"{sum(r[1] for r in low)} of {len(low)} wrong below, "
            f"{sum(r[1] for r in high)} of {len(high)} wrong at or above."
        ),
    ]

lines += [
    "",
    "## The wrong boxes",
    "",
    "| Class | Score | Image |",
    "|---|---|---|",
]
for cls, bad, score, name in sorted(rows, key=lambda r: (r[0], r[3])):
    if bad:
        s = f"{score:.3f}" if score is not None else "-"
        lines.append(f"| {cls} | {s} | {name} |")
out.write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
