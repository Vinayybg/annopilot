"""Audit of auto-accepted annotations: a human checks a random sample and the observed error
rate (with a Wilson interval) is compared with the target error of the auto-label run."""

from __future__ import annotations

import math

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Annotation, AnnotationEvent, Image, Job


def wilson(errors: int, n: int, z: float = 1.96) -> tuple[float, float] | None:
    if n == 0:
        return None
    p = errors / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, centre - half), min(1.0, centre + half)


def verdicts(db: Session, project_id: int) -> dict[int, str]:
    """Latest audit verdict per annotation id."""
    out: dict[int, str] = {}
    rows = db.scalars(
        select(AnnotationEvent)
        .where(AnnotationEvent.project_id == project_id, AnnotationEvent.action == "audit")
        .order_by(AnnotationEvent.id)
    )
    for e in rows:
        if e.annotation_id is not None and e.data:
            out[e.annotation_id] = e.data["verdict"]
    return out


def summary(db: Session, project_id: int) -> dict:
    v = verdicts(db, project_id)
    n = len(v)
    errors = sum(1 for x in v.values() if x == "incorrect")
    job = db.scalar(
        select(Job)
        .where(Job.project_id == project_id, Job.kind == "auto_label", Job.status == "done")
        .order_by(Job.id.desc())
        .limit(1)
    )
    target = job.result["alpha"] if job and job.result else None
    ci = wilson(errors, n)
    auto_total = len(
        list(
            db.scalars(
                select(Annotation.id)
                .join(Image, Image.id == Annotation.image_id)
                .where(Image.project_id == project_id, Annotation.source == "model")
                .where(Annotation.status.in_(("auto_accepted",)) | Annotation.id.in_(list(v)))
            )
        )
    )
    return {
        "target_error": target,
        "audited": n,
        "incorrect": errors,
        "observed_error": (errors / n) if n else None,
        "ci95": list(ci) if ci else None,
        "auto_accepted_total": auto_total,
    }
