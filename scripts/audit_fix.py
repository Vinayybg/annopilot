"""Correct one audit verdict that was clicked by mistake (adds a new event; the log keeps both).

    Get-Content scripts\\audit_fix.py | docker compose exec -T api python - 3416 correct
"""

import sys

from app.db import SessionLocal
from app.models import Annotation, AnnotationEvent, Image

annotation_id, verdict = int(sys.argv[1]), sys.argv[2]
assert verdict in ("correct", "incorrect")
with SessionLocal() as db:
    a = db.get(Annotation, annotation_id)
    im = db.get(Image, a.image_id)
    db.add(
        AnnotationEvent(
            project_id=im.project_id,
            image_id=a.image_id,
            annotation_id=a.id,
            action="audit",
            data={"verdict": verdict, "note": "correction of a mis-click"},
        )
    )
    a.status = "auto_accepted" if verdict == "correct" else "rejected"
    db.commit()
    print(f"annotation {a.id} on {im.filename}: verdict {verdict}, status {a.status}")
