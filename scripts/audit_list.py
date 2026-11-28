"""List the audit verdicts of a project (read only). Run inside the API container:

    Get-Content scripts\\audit_list.py | docker compose exec -T api python - 15
"""

import sys

from sqlalchemy import select

from app.db import SessionLocal
from app.models import Annotation, AnnotationEvent, Image, LabelClass

project = int(sys.argv[1])
with SessionLocal() as db:
    events = db.scalars(
        select(AnnotationEvent)
        .where(AnnotationEvent.project_id == project, AnnotationEvent.action == "audit")
        .order_by(AnnotationEvent.id)
    ).all()
    for n, e in enumerate(events, 1):
        a = db.get(Annotation, e.annotation_id)
        im = db.get(Image, a.image_id)
        cls = db.get(LabelClass, a.class_id).name
        print(
            f"{n:2d} event={e.id} annotation={a.id} {e.data['verdict']:9s} "
            f"{cls:26s} {im.filename} status={a.status}"
        )
