import random
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import audit, dataset_check, effort
from app.db import get_db
from app.models import Annotation, AnnotationEvent, Image, Project
from app.routers.annotations import serialize
from app.schemas import AnnotationOut

DbSession = Annotated[Session, Depends(get_db)]
router = APIRouter(tags=["audit"])


class ReviewItem(BaseModel):
    image_id: int
    filename: str
    proposed: int


class Verdict(BaseModel):
    verdict: Literal["correct", "incorrect"]


def _project(db: Session, project_id: int) -> Project:
    p = db.get(Project, project_id)
    if p is None:
        raise HTTPException(404, "Project not found")
    return p


@router.get("/api/projects/{project_id}/review-queue", response_model=list[ReviewItem])
def review_queue(project_id: int, db: DbSession) -> list[ReviewItem]:
    _project(db, project_id)
    rows = db.execute(
        select(Image.id, Image.filename, Annotation.id)
        .join(Annotation, Annotation.image_id == Image.id)
        .where(Image.project_id == project_id, Annotation.status == "proposed")
        .order_by(Image.id)
    ).all()
    counts: dict[int, ReviewItem] = {}
    for image_id, filename, _ in rows:
        item = counts.setdefault(
            image_id, ReviewItem(image_id=image_id, filename=filename, proposed=0)
        )
        item.proposed += 1
    return list(counts.values())


@router.get("/api/projects/{project_id}/audit")
def audit_summary(project_id: int, db: DbSession) -> dict:
    _project(db, project_id)
    return audit.summary(db, project_id)


@router.post("/api/projects/{project_id}/audit/sample", response_model=list[AnnotationOut])
def audit_sample(
    project_id: int, db: DbSession, k: Annotated[int, Query(ge=1, le=200)] = 30
) -> list[AnnotationOut]:
    _project(db, project_id)
    done = set(audit.verdicts(db, project_id))
    pool = [
        a
        for a in db.scalars(
            select(Annotation)
            .join(Image, Image.id == Annotation.image_id)
            .where(Image.project_id == project_id, Annotation.status == "auto_accepted")
        )
        if a.id not in done
    ]
    return [serialize(a) for a in random.sample(pool, min(k, len(pool)))]


@router.post("/api/annotations/{annotation_id}/audit", response_model=AnnotationOut)
def audit_verdict(annotation_id: int, body: Verdict, db: DbSession) -> AnnotationOut:
    a = db.get(Annotation, annotation_id)
    if a is None:
        raise HTTPException(404, "Annotation not found")
    if a.status != "auto_accepted" and a.id not in _audited_ids(db, a):
        raise HTTPException(409, "Only auto-accepted annotations can be audited")
    image = db.get(Image, a.image_id)
    assert image is not None
    if body.verdict == "incorrect":
        a.status = "rejected"  # keep the exported dataset clean
    db.add(
        AnnotationEvent(
            project_id=image.project_id,
            image_id=a.image_id,
            annotation_id=a.id,
            action="audit",
            data={"verdict": body.verdict},
        )
    )
    db.commit()
    return serialize(a)


def _audited_ids(db: Session, a: Annotation) -> set[int]:
    image = db.get(Image, a.image_id)
    return set(audit.verdicts(db, image.project_id)) if image else set()


@router.get("/api/projects/{project_id}/effort")
def effort_summary(project_id: int, db: DbSession) -> dict:
    _project(db, project_id)
    return effort.summary(db, project_id)


@router.get("/api/projects/{project_id}/dataset-check")
def dataset_check_summary(project_id: int, db: DbSession) -> dict:
    _project(db, project_id)
    return dataset_check.check(db, project_id)
