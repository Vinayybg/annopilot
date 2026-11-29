from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app import geometry, prediction_cache
from app.conformal import suppress_overlaps
from app.db import get_db
from app.model_choice import ModelChoiceError, choose
from app.model_client import (
    ModelClient,
    ModelInfo,
    ModelUnavailable,
    NoObjectFound,
    get_model_client,
)
from app.models import Annotation, Image, LabelClass, Project
from app.routers.annotations import _log, serialize
from app.schemas import (
    Box,
    ClassOut,
    ModelEntryOut,
    ModelInfoOut,
    PointBoxOut,
    PointIn,
    SuggestResult,
)
from app.storage import Storage, get_storage

DbSession = Annotated[Session, Depends(get_db)]
StorageDep = Annotated[Storage, Depends(get_storage)]
ModelDep = Annotated[ModelClient, Depends(get_model_client)]

router = APIRouter(prefix="/api", tags=["model"])

COLORS = [
    "#e6194b", "#3cb44b", "#4363d8", "#f58231", "#911eb4",
    "#42d4f4", "#f032e6", "#bfef45", "#fabed4",
]  # fmt: skip


def _info_out(info: ModelInfo) -> ModelInfoOut:
    return ModelInfoOut(
        loaded=info.loaded,
        model_name=info.model_name,
        class_names=info.class_names,
        models=[ModelEntryOut(id=m.id, name=m.name, open_vocab=m.open_vocab) for m in info.models],
    )


@router.get("/model/info", response_model=ModelInfoOut)
def model_info(model: ModelDep) -> ModelInfoOut:
    return _info_out(model.info())


@router.post("/projects/{project_id}/classes/from-model", response_model=list[ClassOut])
def import_model_classes(project_id: int, db: DbSession, model: ModelDep) -> list[LabelClass]:
    """Create any of the model's classes this project does not have yet (by name)."""
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(404, "Project not found")
    info = model.info()
    if not info.loaded:
        raise HTTPException(503, "No model is available")
    have = {c.name.lower() for c in project.classes}
    for name in info.class_names:
        if name.lower() not in have:
            db.add(
                LabelClass(
                    project_id=project.id,
                    name=name,
                    color=COLORS[len(have) % len(COLORS)],
                    position=len(have),
                )
            )
            have.add(name.lower())
            db.flush()
    db.commit()
    db.refresh(project)
    return list(project.classes)


@router.post("/images/{image_id}/suggest", response_model=SuggestResult)
def suggest(
    image_id: int,
    db: DbSession,
    storage: StorageDep,
    model: ModelDep,
    threshold: Annotated[float, Query(ge=0.0, le=1.0)] = 0.1,
    model_choice: Annotated[str, Query(alias="model")] = "auto",
) -> SuggestResult:
    """Run the detector and store its boxes as `proposed` annotations.

    Boxes whose class name matches no class of the project are not stored; they are counted
    in `unmapped` so the UI can tell the user instead of silently dropping them.
    """
    image = db.get(Image, image_id)
    if image is None:
        raise HTTPException(404, "Image not found")
    labels = [
        c.name
        for c in db.scalars(
            select(LabelClass)
            .where(LabelClass.project_id == image.project_id)
            .order_by(LabelClass.position, LabelClass.id)
        )
    ]
    try:
        choice = choose(model.info(), model_choice, labels)
    except ModelChoiceError as exc:
        raise HTTPException(503, str(exc)) from exc
    model_name = choice.name
    try:
        if threshold < prediction_cache.CACHE_THRESHOLD:
            path = storage.image_path(image.project_id, image.sha256, image.ext)
            _, preds = model.predict(
                image.filename, path.read_bytes(), threshold, choice.model_id, choice.labels
            )
        else:
            preds = [
                p
                for p in prediction_cache.get_predictions(
                    db, model, storage, image, choice.cache_key, choice.model_id, choice.labels
                )
                if p.score >= threshold
            ]
    except ModelUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
    preds = suppress_overlaps(preds)  # one box per object, not one per candidate class

    classes = {
        c.name.lower(): c.id
        for c in db.scalars(select(LabelClass).where(LabelClass.project_id == image.project_id))
    }

    # A new run replaces the previous, still-unreviewed proposals of this image.
    stale = list(
        db.scalars(
            select(Annotation).where(
                Annotation.image_id == image.id,
                Annotation.source == "model",
                Annotation.status == "proposed",
            )
        )
    )
    for a in stale:
        _log(
            db,
            image,
            a.id,
            "delete",
            {"before": serialize(a).model_dump(mode="json"), "reason": "resuggest"},
        )
    if stale:
        db.execute(delete(Annotation).where(Annotation.id.in_([a.id for a in stale])))

    created: list[Annotation] = []
    unmapped: dict[str, int] = {}
    for p in preds:
        class_id = classes.get(p.class_name.lower())
        if class_id is None:
            unmapped[p.class_name] = unmapped.get(p.class_name, 0) + 1
            continue
        try:
            x, y, w, h = geometry.clamp_box(p.x, p.y, p.w, p.h, image.width, image.height)
        except geometry.GeometryError:
            continue
        created.append(
            Annotation(
                image_id=image.id,
                class_id=class_id,
                bbox_x=x,
                bbox_y=y,
                bbox_w=w,
                bbox_h=h,
                source="model",
                status="proposed",
                score=min(max(p.score, 0.0), 1.0),
                model_name=model_name[:100],
            )
        )
    db.add_all(created)
    db.flush()
    out = [serialize(a) for a in created]
    for a, o in zip(created, out, strict=True):
        _log(db, image, a.id, "create", {"after": o.model_dump(mode="json")})
    db.commit()
    return SuggestResult(model_name=model_name, created=out, unmapped=unmapped)


@router.post("/images/{image_id}/point-box", response_model=PointBoxOut)
def point_box(
    image_id: int, point: PointIn, db: DbSession, storage: StorageDep, model: ModelDep
) -> PointBoxOut:
    """Box around the object at a clicked point. Nothing is stored: the editor shows the box and
    the person saves it like a drawn one (a click is a deliberate action, the box is checked on
    screen), so it counts as human-made."""
    image = db.get(Image, image_id)
    if image is None:
        raise HTTPException(404, "Image not found")
    if not (0 <= point.x < image.width and 0 <= point.y < image.height):
        raise HTTPException(422, "The point is outside the image")
    path = storage.image_path(image.project_id, image.sha256, image.ext)
    try:
        name, (x, y, w, h), score = model.segment(
            image.filename, path.read_bytes(), point.x, point.y
        )
    except NoObjectFound as exc:
        raise HTTPException(404, "No object found at this point") from exc
    except ModelUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
    try:
        x, y, w, h = geometry.clamp_box(x, y, w, h, image.width, image.height)
    except geometry.GeometryError as exc:
        raise HTTPException(404, "No object found at this point") from exc
    return PointBoxOut(
        model_name=name, bbox=Box(x=x, y=y, w=w, h=h), score=min(max(score, 0.0), 1.0)
    )
