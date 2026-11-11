from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import geometry
from app.db import get_db
from app.models import Annotation, AnnotationEvent, Image, LabelClass, Project
from app.schemas import (
    AnnotationCreate,
    AnnotationOut,
    AnnotationUpdate,
    BulkAnnotations,
    EventOut,
)

DbSession = Annotated[Session, Depends(get_db)]

image_annotations = APIRouter(prefix="/api/images/{image_id}/annotations", tags=["annotations"])
annotations = APIRouter(prefix="/api/annotations", tags=["annotations"])
events = APIRouter(prefix="/api/projects/{project_id}/events", tags=["annotations"])


def serialize(a: Annotation) -> AnnotationOut:
    return AnnotationOut(
        id=a.id,
        image_id=a.image_id,
        class_id=a.class_id,
        bbox={"x": a.bbox_x, "y": a.bbox_y, "w": a.bbox_w, "h": a.bbox_h},
        polygon=a.polygon,
        source=a.source,
        status=a.status,
        score=a.score,
        model_name=a.model_name,
        created_at=a.created_at,
        updated_at=a.updated_at,
    )


def _image_or_404(db: Session, image_id: int) -> Image:
    image = db.get(Image, image_id)
    if image is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Image not found")
    return image


def _annotation_or_404(db: Session, annotation_id: int) -> Annotation:
    a = db.get(Annotation, annotation_id)
    if a is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Annotation not found")
    return a


def _check_class(db: Session, project_id: int, class_id: int) -> None:
    cls = db.get(LabelClass, class_id)
    if cls is None or cls.project_id != project_id:
        raise HTTPException(422, "Class does not belong to this project")


def _fit(image: Image, body) -> tuple[tuple[float, float, float, float], list | None]:
    """Return (bbox, polygon) clipped to the image; the bbox of a polygon is derived from it."""
    try:
        if body.polygon is not None:
            rings = geometry.clamp_polygon(body.polygon, image.width, image.height)
            return geometry.bbox_of_polygon(rings), [[list(p) for p in r] for r in rings]
        b = body.bbox
        return geometry.clamp_box(b.x, b.y, b.w, b.h, image.width, image.height), None
    except geometry.GeometryError as exc:
        raise HTTPException(422, str(exc)) from None


def _log(db: Session, image: Image, annotation_id, action: str, data: dict) -> None:
    db.add(
        AnnotationEvent(
            project_id=image.project_id,
            image_id=image.id,
            annotation_id=annotation_id,
            action=action,
            data=data,
        )
    )


def _build(image: Image, body: AnnotationCreate) -> Annotation:
    (x, y, w, h), polygon = _fit(image, body)
    return Annotation(
        image_id=image.id,
        class_id=body.class_id,
        bbox_x=x,
        bbox_y=y,
        bbox_w=w,
        bbox_h=h,
        polygon=polygon,
        source=body.source,
        status=body.status,
        score=body.score,
        model_name=body.model_name,
    )


@image_annotations.post("", response_model=AnnotationOut, status_code=status.HTTP_201_CREATED)
def create_annotation(image_id: int, body: AnnotationCreate, db: DbSession) -> AnnotationOut:
    image = _image_or_404(db, image_id)
    _check_class(db, image.project_id, body.class_id)
    a = _build(image, body)
    db.add(a)
    db.flush()
    out = serialize(a)
    _log(db, image, a.id, "create", {"after": out.model_dump(mode="json")})
    db.commit()
    return out


@image_annotations.post(
    "/bulk", response_model=list[AnnotationOut], status_code=status.HTTP_201_CREATED
)
def create_annotations_bulk(
    image_id: int, body: BulkAnnotations, db: DbSession
) -> list[AnnotationOut]:
    """All-or-nothing: used for model proposals and imports."""
    image = _image_or_404(db, image_id)
    created = []
    for item in body.annotations:
        _check_class(db, image.project_id, item.class_id)
        a = _build(image, item)
        db.add(a)
        created.append(a)
    db.flush()
    out = [serialize(a) for a in created]
    for a, o in zip(created, out, strict=True):
        _log(db, image, a.id, "create", {"after": o.model_dump(mode="json")})
    db.commit()
    return out


@image_annotations.get("", response_model=list[AnnotationOut])
def list_annotations(image_id: int, db: DbSession) -> list[AnnotationOut]:
    _image_or_404(db, image_id)
    rows = db.scalars(
        select(Annotation).where(Annotation.image_id == image_id).order_by(Annotation.id)
    )
    return [serialize(a) for a in rows]


@annotations.get("/{annotation_id}", response_model=AnnotationOut)
def get_annotation(annotation_id: int, db: DbSession) -> AnnotationOut:
    return serialize(_annotation_or_404(db, annotation_id))


@annotations.patch("/{annotation_id}", response_model=AnnotationOut)
def update_annotation(annotation_id: int, body: AnnotationUpdate, db: DbSession) -> AnnotationOut:
    a = _annotation_or_404(db, annotation_id)
    image = _image_or_404(db, a.image_id)
    before = serialize(a).model_dump(mode="json")

    if body.class_id is not None:
        _check_class(db, image.project_id, body.class_id)
        a.class_id = body.class_id
    if body.status is not None:
        a.status = body.status
    if body.polygon is not None:
        (x, y, w, h), polygon = _fit(image, body)
        a.bbox_x, a.bbox_y, a.bbox_w, a.bbox_h, a.polygon = x, y, w, h, polygon
    elif body.bbox is not None:
        if a.polygon is not None:
            raise HTTPException(
                422,
                "This annotation is a polygon; edit its polygon instead of the box",
            )
        (x, y, w, h), _ = _fit(image, body)
        a.bbox_x, a.bbox_y, a.bbox_w, a.bbox_h = x, y, w, h

    db.flush()
    out = serialize(a)
    _log(db, image, a.id, "update", {"before": before, "after": out.model_dump(mode="json")})
    db.commit()
    return out


@annotations.delete("/{annotation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_annotation(annotation_id: int, db: DbSession) -> Response:
    a = _annotation_or_404(db, annotation_id)
    image = _image_or_404(db, a.image_id)
    _log(db, image, a.id, "delete", {"before": serialize(a).model_dump(mode="json")})
    db.delete(a)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@events.get("", response_model=list[EventOut])
def list_events(
    project_id: int,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=1000)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[AnnotationEvent]:
    if db.get(Project, project_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Project not found")
    query = (
        select(AnnotationEvent)
        .where(AnnotationEvent.project_id == project_id)
        .order_by(AnnotationEvent.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(db.scalars(query))
